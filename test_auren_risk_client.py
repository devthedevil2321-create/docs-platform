#!/usr/bin/env python3
"""Offline tests for auren_risk_client. No network access required."""

import json
import unittest

import auren_risk_client as client

VALID = {
    "score": 50,
    "level": "Medium",
    "normalized_weights": {"NVDA": 0.35, "AAPL": 0.3, "MSFT": 0.2, "BTC-USD": 0.15},
    "reasons": [
        "Largest holding is 35% (over 30%)",
        "Behaves like only 3.6 assets",
        "85% sits in one sector",
    ],
    "hits": [[20, "Largest holding is 35% (over 30%)"], [15, "Behaves like only 3.6 assets"]],
    "dates": ["2024-12-04", "2024-12-05"],
}


class FakeTransport:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def __call__(self, url, payload, timeout):
        self.calls.append((url, payload, timeout))
        return self.response


class AnalyzeTests(unittest.TestCase):
    def test_sends_weights_and_returns_validated_payload(self):
        transport = FakeTransport(VALID)
        result = client.analyze(
            {"NVDA": 35, "AAPL": 30, "MSFT": 20, "BTC-USD": 15},
            transport=transport,
        )
        self.assertEqual(result["score"], 50)
        self.assertEqual(transport.calls[0][0], client.API_URL)
        self.assertEqual(
            transport.calls[0][1],
            {"weights": {"NVDA": 35.0, "AAPL": 30.0, "MSFT": 20.0, "BTC-USD": 15.0}},
        )

    def test_rejects_empty_weights(self):
        with self.assertRaises(ValueError):
            client.analyze({}, transport=FakeTransport(VALID))

    def test_rejects_negative_weight(self):
        with self.assertRaises(ValueError):
            client.analyze({"NVDA": -1}, transport=FakeTransport(VALID))

    def test_rejects_all_zero_weights(self):
        with self.assertRaises(ValueError):
            client.analyze({"NVDA": 0}, transport=FakeTransport(VALID))

    def test_rejects_missing_score(self):
        bad = dict(VALID)
        bad.pop("score")
        with self.assertRaises(ValueError):
            client.analyze({"NVDA": 100}, transport=FakeTransport(bad))

    def test_rejects_score_out_of_range(self):
        bad = dict(VALID, score=101)
        with self.assertRaises(ValueError):
            client.analyze({"NVDA": 100}, transport=FakeTransport(bad))

    def test_rejects_unknown_level(self):
        bad = dict(VALID, level="Extreme")
        with self.assertRaises(ValueError):
            client.analyze({"NVDA": 100}, transport=FakeTransport(bad))

    def test_rejects_non_list_reasons(self):
        bad = dict(VALID, reasons="because")
        with self.assertRaises(ValueError):
            client.analyze({"NVDA": 100}, transport=FakeTransport(bad))


class FormatTests(unittest.TestCase):
    def test_report_contains_score_level_and_weights(self):
        report = client.format_report(VALID)
        self.assertIn("50/100 (Medium)", report)
        self.assertIn("NVDA", report)
        self.assertIn("35.00%", report)
        self.assertIn("Largest holding is 35%", report)
        self.assertIn("2024-12-04 to 2024-12-05 (2 days)", report)

    def test_json_output_is_serializable(self):
        encoded = json.dumps(VALID, sort_keys=True)
        self.assertIn('"score": 50', encoded)


if __name__ == "__main__":
    unittest.main(verbosity=2)
