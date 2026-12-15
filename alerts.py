import csv
import json
import sys
from datetime import date
from decimal import Decimal

def read_telemetry(filename):
    with open(filename) as file:
        records = list(csv.DictReader(file))

    for row in records:
        row["date"] = date.fromisoformat(row["date"])
        row["p95_ms"] = Decimal(row["p95_ms"])
        row["error_rate"] = Decimal(row["error_rate"])

    return sorted(records, key=lambda r: r["date"])


def full_window(window, days):
    return len(window) == days and all(
        (window[i]["date"] - window[i-1]["date"]).days == 1
        for i in range(1, len(window))
    )


def check_rule(records, rule):
    alerts = []
    count = 0
    previous = False
    last_fired = None

    for i, row in enumerate(records):
        today = row["date"]
        latency = row["p95_ms"]
        condition = False

        if i > 0 and (today - records[i-1]["date"]).days != 1:
            count = 0
            previous = False

        if rule["type"] == "sla_breach":
            limit = rule["max_ms"]
            days = rule["consecutive_days"]

            if latency > limit:
                count += 1
            else:
                count = 0

            condition = count >= days
            message = f"sla_breach > {limit}ms ({days}d)"

        elif rule["type"] == "pct_spike":
            days = rule["window_days"]
            pct = rule["increase_pct"]
            window = records[max(0, i-days):i]

            if full_window(window + [row], days + 1):
                total = sum(r["p95_ms"] for r in window)

                condition = (
                    total > 0
                    and total >= rule["min_baseline_ms"] * days
                    and latency * days * 100 >= total * (100 + pct)
                )

            message = f"pct_spike >= {pct}% ({days}d)"

        elif rule["type"] == "error_budget_burn":
            days = rule["window_days"]
            limit = rule["max_avg_error_rate"]
            window = records[max(0, i-days+1):i+1]

            if full_window(window, days):
                total = sum(r["error_rate"] for r in window)
                condition = total > limit * days

            message = f"error_budget_burn > {limit} ({days}d)"

        elif rule["type"] == "p95_volatility":
            days = rule["window_days"]
            limit = rule["max_range_ms"]
            window = records[max(0, i-days+1):i+1]

            if full_window(window, days):
                values = [r["p95_ms"] for r in window]
                condition = max(values) - min(values) > limit

            message = f"p95_volatility > {limit}ms ({days}d)"

        else:
            raise ValueError("Unknown rule type")

        if condition and not previous:
            if (
                rule["type"] != "sla_breach"
                or last_fired is None
                or (today - last_fired).days >= rule["cooldown_days"]
            ):
                alerts.append(
                    (today, rule["id"], rule["endpoint"], message)
                )
                last_fired = today

        previous = condition

    return alerts


def generate_alerts(records, rules):
    alerts = []

    for rule in rules:
        data = [
            row for row in records
            if row["endpoint"] == rule["endpoint"]
        ]

        alerts.extend(check_rule(data, rule))

    return sorted(alerts, key=lambda a: (a[0], a[1]))


if __name__ == "__main__":
    records = read_telemetry(sys.argv[1])

    with open(sys.argv[2]) as file:
        rules = json.load(file, parse_float=Decimal)

    for day, rule_id, endpoint, message in generate_alerts(records, rules):
        print(f"{day}  {rule_id}  {endpoint}  {message}")