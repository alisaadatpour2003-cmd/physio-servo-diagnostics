"""Summarize likely exchanges in a classic PCAN-View TRC 2.0 trace."""
from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
import json
import math
from pathlib import Path
from statistics import median


DEMO_TRACE = """\
;$FILEVERSION=2.0
;$COLUMNS=N,O,T,I,d,l,D
1 0.000 DT 0141 Rx 8 9C 00 00 00 00 00 00 00
2 0.250 DT 0141 Rx 8 9C 19 00 00 00 00 01 00
3 10.000 DT 0141 Rx 8 A2 00 00 00 10 27 00 00
4 10.300 DT 0141 Rx 8 A2 1A 02 00 61 00 03 00
5 20.000 DT 0141 Rx 8 A2 00 00 00 20 4E 00 00
6 22.000 DT 0141 Rx 8 A1 1A 01 00 00 00 03 00
7 22.280 DT 0141 Rx 8 A1 19 02 00 00 00 04 00
"""


@dataclass(frozen=True)
class Frame:
    time_ms: float
    arbitration_id: int
    direction: str
    payload: bytes


def parse_trace(lines: Iterable[str]) -> list[Frame]:
    previous_time = -math.inf
    frames = []
    for line_number, raw in enumerate(lines, start=1):
        line = raw.strip()
        if not line or line.startswith(";"):
            continue
        fields = line.split()
        if len(fields) >= 3 and fields[2] != "DT":
            continue
        try:
            number, offset, _, hex_id, direction, dlc, *octets = fields
            int(number)
            time_ms = float(offset)
            arbitration_id = int(hex_id, 16)
            size = int(dlc)
            payload = bytes.fromhex(" ".join(octets))
        except ValueError as error:
            raise ValueError(f"Line {line_number}: invalid PCAN data row") from error

        if not math.isfinite(time_ms) or time_ms < previous_time or time_ms < 0:
            raise ValueError(f"Line {line_number}: invalid or out-of-order offset")
        if not 0 <= arbitration_id <= 0x1FFFFFFF or direction not in {"Rx", "Tx"}:
            raise ValueError(f"Line {line_number}: invalid CAN ID or direction")
        if size != len(octets) or size != len(payload) or not 0 <= size <= 8:
            raise ValueError(f"Line {line_number}: DLC and payload must agree")
        previous_time = time_ms
        frames.append(Frame(time_ms, arbitration_id, direction, payload))
    return frames


def summarize(frames: list[Frame], target_id: int, max_gap_ms: float) -> dict:
    selected = [frame for frame in frames if frame.arbitration_id == target_id]
    counts: Counter[int] = Counter()
    gaps = []
    index = 0
    while index + 1 < len(selected):
        first, second = selected[index], selected[index + 1]
        gap = second.time_ms - first.time_ms
        if first.payload and second.payload and first.payload[0] == second.payload[0] and gap <= max_gap_ms:
            counts[first.payload[0]] += 1
            gaps.append(gap)
            index += 2
        else:
            index += 1

    duration_s = (selected[-1].time_ms - selected[0].time_ms) / 1000 if selected else 0
    return {
        "can_id": f"0x{target_id:03X}",
        "frames": len(selected),
        "directions": dict(Counter(frame.direction for frame in selected)),
        "duration_s": round(duration_s, 6),
        "paired_exchanges": len(gaps),
        "unpaired_frames": len(selected) - 2 * len(gaps),
        "pair_counts": {f"0x{opcode:02X}": count for opcode, count in counts.most_common()},
        "gap_ms": {
            "min": round(min(gaps), 6),
            "median": round(median(gaps), 6),
            "max": round(max(gaps), 6),
        } if gaps else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", nargs="?", type=Path, help="Local PCAN-View TRC 2.0 file")
    parser.add_argument("--demo", action="store_true", help="Run the embedded synthetic example")
    parser.add_argument("--can-id", type=lambda value: int(value, 0), default=0x141)
    parser.add_argument("--max-gap-ms", type=float, default=1.0)
    args = parser.parse_args()
    if (args.trace is None) == (not args.demo):
        parser.error("provide a trace path or --demo")
    if not 0 <= args.can_id <= 0x1FFFFFFF:
        parser.error("--can-id must be a valid CAN arbitration ID")
    if not math.isfinite(args.max_gap_ms) or args.max_gap_ms <= 0:
        parser.error("--max-gap-ms must be positive and finite")

    try:
        if args.demo:
            frames = parse_trace(DEMO_TRACE.splitlines())
        else:
            with args.trace.open(encoding="utf-8-sig", errors="replace") as stream:
                frames = parse_trace(stream)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(summarize(frames, args.can_id, args.max_gap_ms), indent=2))


if __name__ == "__main__":
    main()

