import unittest
from datetime import date, timedelta
from decimal import Decimal
from alerts import generate_alerts


def make_data(latencies, errors=None):
    records = []

    for i, latency in enumerate(latencies):
        records.append({
            "date": date(2026, 9, 1) + timedelta(days=i),
            "endpoint": "/v1/payments",
            "p95_ms": Decimal(str(latency)),
            "error_rate": Decimal(str(errors[i])) if errors else Decimal("0")
        })

    return records


class TestAlerts(unittest.TestCase):

    def test_sla_breach(self):
        records = make_data([180, 310, 325, 340])

        rules = [{
            "id": "1",
            "endpoint": "/v1/payments",
            "type": "sla_breach",
            "max_ms": 300,
            "consecutive_days": 2,
            "cooldown_days": 3
        }]

        alerts = generate_alerts(records, rules)

        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0][0], date(2026, 9, 3))


    def test_pct_spike(self):
        records = make_data([200, 200, 200, 200, 200, 250])

        rules = [{
            "id": "2",
            "endpoint": "/v1/payments",
            "type": "pct_spike",
            "window_days": 5,
            "increase_pct": 25,
            "min_baseline_ms": 200
        }]

        alerts = generate_alerts(records, rules)

        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0][0], date(2026, 9, 6))


    def test_error_budget_burn(self):
        records = make_data([200] * 7, [0.02] * 7)

        rules = [{
            "id": "3",
            "endpoint": "/v1/payments",
            "type": "error_budget_burn",
            "window_days": 7,
            "max_avg_error_rate": Decimal("0.015")
        }]

        alerts = generate_alerts(records, rules)

        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0][0], date(2026, 9, 7))


    def test_p95_volatility(self):
        records = make_data([180, 240, 310, 220])

        rules = [{
            "id": "4",
            "endpoint": "/v1/payments",
            "type": "p95_volatility",
            "window_days": 4,
            "max_range_ms": 120
        }]

        alerts = generate_alerts(records, rules)

        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0][0], date(2026, 9, 4))


    def test_exact_threshold(self):
        records = make_data([300, 300, 300])

        rules = [{
            "id": "1",
            "endpoint": "/v1/payments",
            "type": "sla_breach",
            "max_ms": 300,
            "consecutive_days": 2,
            "cooldown_days": 3
        }]

        self.assertEqual(generate_alerts(records, rules), [])


    def test_cooldown(self):
        records = make_data([310, 320, 180, 310, 320, 330])

        rules = [{
            "id": "1",
            "endpoint": "/v1/payments",
            "type": "sla_breach",
            "max_ms": 300,
            "consecutive_days": 2,
            "cooldown_days": 4
        }]

        alerts = generate_alerts(records, rules)

        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0][0], date(2026, 9, 2))


    def test_insufficient_data(self):
        records = make_data([200, 200, 400])

        rules = [{
            "id": "2",
            "endpoint": "/v1/payments",
            "type": "pct_spike",
            "window_days": 5,
            "increase_pct": 25,
            "min_baseline_ms": 200
        }]

        self.assertEqual(generate_alerts(records, rules), [])


    def test_missing_date(self):
        records = make_data([310, 320])

        records[1]["date"] = date(2026, 9, 3)

        rules = [{
            "id": "1",
            "endpoint": "/v1/payments",
            "type": "sla_breach",
            "max_ms": 300,
            "consecutive_days": 2,
            "cooldown_days": 3
        }]

        self.assertEqual(generate_alerts(records, rules), [])


if __name__ == "__main__":
    unittest.main()