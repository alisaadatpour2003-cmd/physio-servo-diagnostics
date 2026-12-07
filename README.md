# Physio Servo Diagnostics

A motor commissioning case study with a read-only PCAN trace analyzer. The diagnostics focused on the frame mix, recurring request/response-like exchanges, and timing that could help identify a servo protocol before deeper bench testing.

## Recorded observations

A classic-CAN capture contained 12,560 eight-byte data frames on standard ID `0x141` over 250.451 seconds. All 12,560 were marked `Rx` by the capture software. Pairing successive frames with the same opcode within 1 ms produced 6,280 pairs, with a median separation of 0.253 ms and a range of 0.235–0.379 ms.

| Opcode | Observed pairs | Candidate interpretation |
| --- | ---: | --- |
| `0xA2` | 4,946 | Speed command and feedback |
| `0x9C` | 870 | Status query and feedback |
| `0xA1` | 387 | Torque command and feedback |
| Other | 77 | Four other opcodes |

The frame layout is compatible with the documented RMD/MyActuator protocol family. Identifying which node emitted each frame would require source-address or transmit-side evidence. The capture alone supports neither a specific motor model nor a validated speed-tracking result. A separate set of Delta ASDA-A2 commissioning records documents parameter configuration. Its relationship to the captured device is unknown. [RMD-series protocol reference](https://cdn.robotshop.com/media/m/mya/rbc-mya-04/pdf/rmd_servo_motor_control_protocol.pdf#page=29)

## Replay the analysis

Python 3.10 or later is sufficient. The built-in synthetic trace contains known paired and unpaired frames.

```sh
python analyze_trace.py --demo
python analyze_trace.py path/to/a-local.trc --can-id 0x141 --max-gap-ms 1
```

The analyzer supports classic data frames in PCAN-View TRC 2.0 files with columns `N,O,T,I,d,l,D`. It selects the requested arbitration ID, then groups adjacent matching opcodes within the specified time window. The JSON summary exposes the frame count, duration, pair counts, unpaired frames and observed timing. It reads files locally and does not connect to a device. The included fixture is synthetic. The recorded observations above are aggregate counts and timings.

