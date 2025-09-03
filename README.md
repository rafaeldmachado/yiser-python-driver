# Yiser J6 macOS Controller

Use a Yiser‑J6 Bluetooth ring controller to trigger native macOS key and media events. This repo provides a ready‑to‑run driver plus a low‑level inspector you can use to debug, extend, or remap the device’s buttons.

## Features
- Maps the ring’s 7 buttons (BTN1, BTN2, UP, DOWN, LEFT, RIGHT, PLAY) to macOS keys and media controls.
- macOS‑native events via Quartz (keyboard) and NX SystemDefined events (media keys).
- Low‑level tail tool that prints live HID bytes, recognizes fixed button sequences, and can emit events.
- Configurable buffer size and verbose/debug output to help you calibrate new patterns.

## Requirements
- macOS 12+ (tested on recent macOS versions)
- Python 3.9+
- Python packages: `hid` (hidapi), `pyobjc`
- Accessibility permission for the terminal/python process (to post key events)

Install packages:
```
python3 -m venv .venv && source .venv/bin/activate
pip install --upgrade pip
pip install hid pyobjc
```
If `hid` fails to import, install hidapi system‑wide (e.g., `brew install hidapi`) and retry `pip install hid`.

Grant permission: System Settings → Privacy & Security → Accessibility (and Input Monitoring, if needed). Add your terminal and/or the Python app that runs the scripts.

## Tools

### 1) Driver: `yiser_bt_driver.py`
Runs a focused driver that reads the Yiser‑J6 HID stream and posts native macOS actions per button. Intended for everyday use.

Run:
```
python3 yiser_bt_driver.py
```
Notes:
- Requires the ring to be paired and awake.
- Ensure Accessibility permission is granted.

### 2) Tail + Emitter: `yiser_tail54.py`
Low‑level inspector that streams raw bytes from the device, maintains a sliding window (default 200 bytes), recognizes fixed sequences, and (optionally) emits events.

Common flags:
- `--product <substr>`: Device product substring match (default: `yiser-j6`).
- `-b, --buffer-size N`: Sliding window size (bytes). Default: 200.
- `-v` / `-vv` or `--debug`: Verbose printing; `-vv` also shows raw bytes and matched labels.
- `--no-events` / `--dry-run`: Detect and print only (do not emit macOS events).

Examples:
```
# Inspect bytes and matches without emitting events
python3 yiser_tail54.py -vv --no-events

# Run with a larger buffer and print fired actions
python3 yiser_tail54.py -b 300 -v
```

### 3) Utilities
- `hid_sanity.py`: Quick HID discovery + blocking reads (sanity check).
- `smoke_test.py`: Posts a Play/Pause media event via AppKit/NX to verify permissions.

## Mappings (overview)
- BTN2: Spacebar (press/hold with synthetic repeats). Tail tool exposes BTN2_PRESS/BTN2_UP.
- LEFT/RIGHT: Short → arrow keys; Long → media Previous/Next.
- PLAY: Short → Return; Long → Play/Pause.
- UP/DOWN: Short → Volume Up/Down; Long → repeats from the device.

The tail tool uses a unified `rules` dictionary (pattern + label + action). You can extend or change rules to support variants or new mappings.

## Troubleshooting
- No events: Verify `pyobjc` is installed and the process has Accessibility permission.
- Device not found: Wake the ring and ensure it’s paired (Bluetooth), then rerun.
- `ImportError: hid`: Install `hid` and, if needed, `hidapi` via Homebrew.

## Contributing
Issues and pull requests are welcome! If you add support for a new device pattern, include a short capture (with `-vv --no-events`) and a brief description of the mapping you implemented.

## Security & Privacy
This tool posts local input events. Only run trusted code, and remove Accessibility permission when not needed.

## License
Choose and add a license file before publishing (e.g., MIT or Apache‑2.0) to ensure others know how they may use and contribute to the project.
