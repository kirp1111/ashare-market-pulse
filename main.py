"""Summarize daily market breadth and risk using offline CSV snapshots."""

import argparse
from pathlib import Path

from reporting import cards, chart, day, number, read_csv, report, table, write_csv

REQUIRED = ["date", "advancing", "declining", "unchanged", "turnover"]
OPTIONAL = ["limit_up", "limit_down", "failed_limit_up", "prior_limit_up",
            "prior_limit_up_advanced", "prior_limit_up_avg_return_pct", "heaven_to_earth"]
RULES = {
    "R1": "Limit-down count >= 30",
    "R2": "Failed limit-up share > 35%",
    "R3": "Prior limit-up cohort mean return < 0%",
    "R4": "Prior limit-up cohort advance rate < 20%",
    "R5": "Heaven-to-earth event count > 0",
    "R6": "Turnover decline > 15% vs prior session",
    "R7": "Declining share >= 80% (prototype assumption)",
}
METRICS = ["failed_share_pct", "advance_rate_pct", "turnover_change_pct",
           "declining_share_pct", "risk_count", "unknown_count", "gate"]


def load(path):
    data = []
    seen = set()
    for raw in read_csv(path, REQUIRED):
        row = {key: number(raw.get(key), key, key in OPTIONAL) for key in REQUIRED[1:] + OPTIONAL}
        row["date"] = day(raw["date"])
        if row["date"] in seen:
            raise ValueError("duplicate date")
        seen.add(row["date"])
        for key, value in row.items():
            if key in ("date", "prior_limit_up_avg_return_pct") or value is None:
                continue
            if value < 0:
                raise ValueError(f"negative {key}")
            if key != "turnover" and not value.is_integer():
                raise ValueError(f"non-integer {key}")
        if row["turnover"] <= 0:
            raise ValueError("turnover must be positive")
        total = row["advancing"] + row["declining"] + row["unchanged"]
        if total <= 0:
            raise ValueError("zero market universe")
        limits = (
            ("limit_up", row["advancing"]),
            ("limit_down", row["declining"]),
            ("prior_limit_up_advanced", row["prior_limit_up"]),
            ("failed_limit_up", total - (row["limit_up"] or 0)),
            ("heaven_to_earth", total),
        )
        for field, cap in limits:
            if row[field] is not None and cap is not None and row[field] > cap:
                raise ValueError(f"inconsistent count for {field}")
        data.append(row)
    return sorted(data, key=lambda row: row["date"])


def ratio(numerator, denominator):
    if numerator is None or denominator is None or denominator <= 0:
        return None
    return numerator / denominator


def compare(value, predicate):
    return None if value is None else predicate(value)


def assess(rows, asof):
    asof = day(asof)
    history = [row for row in rows if row["date"] <= asof]
    if not history or history[-1]["date"] != asof:
        raise ValueError("as-of date not in data")
    results = []
    for index, row in enumerate(history):
        closed, failed = row["limit_up"], row["failed_limit_up"]
        attempted = closed + failed if closed is not None and failed is not None else None
        fail_rate = ratio(failed, attempted)
        advance_rate = ratio(row["prior_limit_up_advanced"], row["prior_limit_up"])
        cohort_return = row["prior_limit_up_avg_return_pct"] if row["prior_limit_up"] != 0 else None
        change = row["turnover"] / history[index - 1]["turnover"] - 1 if index else None
        universe = row["advancing"] + row["declining"] + row["unchanged"]
        declining = row["declining"] / universe
        risk = {
            "R1": compare(row["limit_down"], lambda x: x >= 30),
            "R2": compare(fail_rate, lambda x: x > 0.35),
            "R3": compare(cohort_return, lambda x: x < 0),
            "R4": compare(advance_rate, lambda x: x < 0.20),
            "R5": compare(row["heaven_to_earth"], lambda x: x > 0),
            "R6": compare(change, lambda x: x < -0.15 - 1e-12),
            "R7": compare(declining, lambda x: x >= 0.80),
        }
        count = sum(status is True for status in risk.values())
        unknown = sum(status is None for status in risk.values())
        gate = "PAUSE" if count >= 2 else "UNKNOWN" if unknown else "BELOW_THRESHOLD"
        results.append(dict(
            row, failed_share_pct=None if fail_rate is None else 100 * fail_rate,
            advance_rate_pct=None if advance_rate is None else 100 * advance_rate,
            turnover_change_pct=None if change is None else 100 * change,
            declining_share_pct=100 * declining, risk_count=count, unknown_count=unknown,
            gate=gate, **risk,
        ))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--csv", type=Path)
    source.add_argument("--demo", action="store_true")
    parser.add_argument("--as-of", required=True)
    parser.add_argument("--out", type=Path, default=Path("output"))
    args = parser.parse_args()
    try:
        data = assess(load(Path(__file__).parent / "data/demo.csv" if args.demo else args.csv), args.as_of)
        latest = data[-1]
        write_csv(args.out / "risk.csv", data, REQUIRED + OPTIONAL + METRICS + list(RULES))
        labels = {None: "UNKNOWN", True: "TRIGGERED", False: "NOT TRIGGERED"}
        statuses = [
            {"rule": code, "definition": definition, "status": labels[latest[code]]}
            for code, definition in RULES.items()
        ]
        recent_fields = ["date", "advancing", "declining", "turnover_change_pct",
                         "failed_share_pct", "advance_rate_pct", "risk_count", "gate"]
        report(args.out / "index.html", "Market Pulse",
               f"Market breadth and rule-based risk monitoring | {latest['date']}", [
                   ("Risk status", cards([
                       ("Gate", latest["gate"]), ("Triggered", latest["risk_count"]),
                       ("Unknown", latest["unknown_count"]), ("Declining share %", latest["declining_share_pct"]),
                   ])),
                   ("Market breadth", chart([
                       ("Advancing", [row["advancing"] for row in data]),
                       ("Declining", [row["declining"] for row in data]),
                   ], "Session counts, chronological")),
                   ("Turnover", chart([("Turnover", [row["turnover"] for row in data])],
                                      "Input turnover units, chronological")),
                   ("Rule evidence", table(statuses, [
                       ("rule", "Rule"), ("definition", "Definition"), ("status", "Status"),
                   ])),
                   ("Recent sessions", table(data[-12:], [
                       (key, key.replace("_", " ").title()) for key in recent_fields
                   ])),
               ], args.demo)
    except (ValueError, OSError) as exc:
        parser.exit(2, f"error: {exc}\n")
    print(f'{latest["gate"]}: {latest["risk_count"]} triggered, {latest["unknown_count"]} unknown')


if __name__ == "__main__":
    main()
