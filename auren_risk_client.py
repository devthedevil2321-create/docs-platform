#!/usr/bin/env python3
"""External client for the AUREN Risk API.

Calls ``POST /risk`` on the public AUREN endpoint, validates the response
contract, and prints a compact risk report. Standard library only.

Example:
    python3 auren_risk_client.py --weights '{"NVDA":35,"AAPL":30,"MSFT":20,"BTC-USD":15}'
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from typing import Any, Callable, Mapping

API_URL = "https://auren-api-8yrq.onrender.com/risk"
LEVELS = {"Low", "Medium", "High"}

# A transport receives (url, payload, timeout) and returns the decoded JSON.
Transport = Callable[[str, Mapping[str, Any], float], Any]


def http_post(url: str, payload: Mapping[str, Any], timeout: float = 60.0) -> Any:
    """POST JSON to *url* and decode the JSON response."""
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def normalize_weights(weights: Mapping[str, Any]) -> dict[str, float]:
    """Validate and copy a weight mapping without changing its values."""
    if not isinstance(weights, Mapping) or not weights:
        raise ValueError("weights must be a non-empty object")
    result: dict[str, float] = {}
    for ticker, value in weights.items():
        if not isinstance(ticker, str) or not ticker.strip():
            raise ValueError("every ticker must be a non-empty string")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"weight for {ticker!r} must be a number")
        if value < 0:
            raise ValueError(f"weight for {ticker!r} must not be negative")
        result[ticker] = float(value)
    if sum(result.values()) <= 0:
        raise ValueError("weights must sum to a positive value")
    return result


def validate_response(data: Any) -> None:
    """Raise ValueError if *data* does not match the documented contract."""
    if not isinstance(data, dict):
        raise ValueError("response must be a JSON object")

    score = data.get("score")
    if isinstance(score, bool) or not isinstance(score, int) or not 0 <= score <= 100:
        raise ValueError("score must be an integer between 0 and 100")

    if data.get("level") not in LEVELS:
        raise ValueError("level must be one of Low, Medium, High")

    normalized = data.get("normalized_weights")
    if not isinstance(normalized, dict) or not normalized:
        raise ValueError("normalized_weights must be a non-empty object")

    if not isinstance(data.get("reasons"), list):
        raise ValueError("reasons must be a list")

    hits = data.get("hits")
    if not isinstance(hits, list):
        raise ValueError("hits must be a list")


def analyze(
    weights: Mapping[str, Any],
    *,
    url: str = API_URL,
    timeout: float = 60.0,
    transport: Transport = http_post,
) -> dict[str, Any]:
    """Send *weights* to the AUREN Risk API and return the validated response."""
    payload = {"weights": normalize_weights(weights)}
    data = transport(url, payload, timeout)
    validate_response(data)
    return data


def format_report(data: Mapping[str, Any]) -> str:
    """Render a human-readable report from a validated response."""
    lines = [
        f"Risk score: {data['score']}/100 ({data['level']})",
        "",
        "Normalized weights:",
    ]
    for ticker, weight in sorted(
        data["normalized_weights"].items(), key=lambda item: (-float(item[1]), item[0])
    ):
        lines.append(f"  {ticker:<10} {float(weight) * 100:6.2f}%")

    lines.append("")
    lines.append("Risk drivers:")
    reasons = data.get("reasons") or []
    if reasons:
        for reason in reasons:
            lines.append(f"  - {reason}")
    else:
        lines.append("  (none reported)")

    hits = data.get("hits") or []
    if hits:
        lines.append("")
        lines.append("Score contributions:")
        for hit in hits:
            if isinstance(hit, (list, tuple)) and len(hit) == 2:
                lines.append(f"  +{hit[0]}  {hit[1]}")
            else:
                lines.append(f"  {hit}")

    dates = data.get("dates") or []
    if dates:
        lines.append("")
        lines.append(f"Lookback: {dates[0]} to {dates[-1]} ({len(dates)} days)")
    return "\n".join(lines)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Call the AUREN Risk API.")
    parser.add_argument(
        "--weights",
        default='{"NVDA":35,"AAPL":30,"MSFT":20,"BTC-USD":15}',
        help="JSON object mapping tickers to weights",
    )
    parser.add_argument("--url", default=API_URL, help="Risk API endpoint")
    parser.add_argument("--timeout", type=float, default=60.0, help="HTTP timeout in seconds")
    parser.add_argument("--json", action="store_true", help="print the raw JSON response")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        weights = json.loads(args.weights)
    except json.JSONDecodeError as exc:
        print(f"invalid --weights JSON: {exc}", file=sys.stderr)
        return 2

    try:
        data = analyze(weights, url=args.url, timeout=args.timeout)
    except (ValueError, urllib.error.URLError, TimeoutError) as exc:
        print(f"request failed: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(data, indent=2, sort_keys=True))
    else:
        print(format_report(data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
