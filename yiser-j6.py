#!/usr/bin/env python3
import sys
import argparse
from collections import deque

try:
    import hid  # pip install hid
except Exception as e:
    print("hid module not available: install with 'pip install hid'", file=sys.stderr)
    sys.exit(1)


PRODUCT_SUBSTR = "yiser-j6"


def open_yiser():
    dev = next(
        (d for d in hid.enumerate() if PRODUCT_SUBSTR in ((d.get("product_string") or "").lower())),
        None,
    )
    if not dev:
        raise RuntimeError("Yiser-J6 device not found. Pair/wake it and retry.")
    h = hid.device()
    h.open_path(dev["path"])  # blocking reads
    return h


def main():
    global PRODUCT_SUBSTR
    parser = argparse.ArgumentParser(description="Emit macOS events on matches from BT packets from Yiser-J6 device")
    parser.add_argument("--product", default=PRODUCT_SUBSTR, help="Substring to match device product string (default: yiser-j6)")
    parser.add_argument("-v", "--verbose", action="count", default=0, help="Print fired events (-v), add -vv or --debug to also print raw bytes/matches")
    parser.add_argument("--debug", action="store_true", help="Debug mode (equivalent to -vv)")
    parser.add_argument("-b", "--buffer-size", type=int, default=200, help="Sliding window size (bytes), default: 200")
    parser.add_argument("--no-events", dest="no_events", action="store_true", help="Do not emit macOS events (print only)")
    parser.add_argument("--dry-run", dest="dry_run", action="store_true", help="Alias for --no-events")
    args = parser.parse_args()

    verbosity = 2 if args.debug else min(args.verbose, 2)
    emit_events = not (args.no_events or args.dry_run)

    PRODUCT_SUBSTR = args.product.lower()
    buffer_size = max(72, args.buffer_size)

    h = open_yiser()
    window = deque(maxlen=buffer_size)
    # macOS event posting helpers
    try:
        from Quartz import CGEventCreateKeyboardEvent, CGEventPost, kCGHIDEventTap
        from AppKit import NSEvent, NSEventTypeSystemDefined, NSApplicationLoad
        from objc import autorelease_pool
    except Exception as e:
        print("pyobjc not available; install with 'pip install pyobjc' to emit events", file=sys.stderr)
        NSEvent = None

    def key_down(vk: int):
        CGEventPost(kCGHIDEventTap, CGEventCreateKeyboardEvent(None, vk, True))

    def key_up(vk: int):
        CGEventPost(kCGHIDEventTap, CGEventCreateKeyboardEvent(None, vk, False))

    def key_tap(vk: int):
        key_down(vk); key_up(vk)

    # macOS VK codes
    VK_LEFT = 123
    VK_RIGHT = 124
    VK_RETURN = 36
    VK_SPACE = 49
    VK_B = 11

    # NX media
    NX_SUBTYPE_AUX_CONTROL_BUTTONS = 8
    NX_KEYTYPE_SOUND_UP = 0
    NX_KEYTYPE_SOUND_DOWN = 1
    NX_KEYTYPE_PLAY = 16
    NX_KEYTYPE_NEXT = 17
    NX_KEYTYPE_PREVIOUS = 18

    if NSEvent:
        NSApplicationLoad()

    def nx_event(key_type: int, is_down: bool):
        data1 = (key_type << 16) | ((0xA if is_down else 0xB) << 8)
        with autorelease_pool():
            return NSEvent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_(
                NSEventTypeSystemDefined, (0.0, 0.0), 0, 0, 0, None,
                NX_SUBTYPE_AUX_CONTROL_BUTTONS, data1, 0
            )

    def post_media_key(key_type: int):
        evd = nx_event(key_type, True)
        if evd is not None:
            CGEventPost(kCGHIDEventTap, evd.CGEvent())
        evu = nx_event(key_type, False)
        if evu is not None:
            CGEventPost(kCGHIDEventTap, evu.CGEvent())
    # Define exact suffix patterns (end-of-window) to match
    def b(*xs):
        return bytes(xs)

    BTN1_A = b(0x03,0x00,0x00,0x01, 0x03,0x00,0x00,0x00)
    BTN1_B = b(0x03,0x00,0x80,0x00, 0x03,0x00,0x00,0x00)

    BTN2 = b(
        0x01,0x03,0xA4,0x01,0x52,0x03,
        0x01,0x00,0xA4,0x01,0x52,0x03,
    )

    BTN2_PRESS = b(
        0x01,0x03,0xA4,0x01,0x52,0x03,
    )

    BTN2_UP = b(
        0x01,0x00,0xA4,0x01,0x52,0x03,
    )

    # Pointer-frame patterns (each frame is 6 bytes: [0x01, flags, xlo, xhi, ylo, yhi])
    UP_S = b(
        0x01,0x03,0x2C,0x01,0xC8,0x00,
        0x01,0x03,0x18,0x01,0x2C,0x01,
        0x01,0x03,0x2C,0x01,0x90,0x01,
        0x01,0x03,0x18,0x01,0xF4,0x01,
        0x01,0x03,0x2C,0x01,0x58,0x02,
        0x01,0x03,0x18,0x01,0xBC,0x02,
        0x01,0x03,0x22,0x01,0x84,0x03,
        0x01,0x00,0x22,0x01,0xE7,0x03,
        0x01,0x00,0x22,0x01,0xE7,0x03,
    )
    DOWN_S = b(
        0x01,0x03,0x2C,0x01,0x20,0x03,
        0x01,0x03,0x18,0x01,0xBC,0x02,
        0x01,0x03,0x2C,0x01,0x58,0x02,
        0x01,0x03,0x18,0x01,0xF4,0x01,
        0x01,0x03,0x2C,0x01,0x90,0x01,
        0x01,0x03,0x18,0x01,0x2C,0x01,
        0x01,0x03,0x22,0x01,0x64,0x00,
        0x01,0x00,0x22,0x01,0x00,0x00,
        0x01,0x00,0x22,0x01,0x00,0x00,
    )
    LEFT_S = b(
        0x01,0x03,0x96,0x00,0x86,0x01,
        0x01,0x03,0xC8,0x00,0x90,0x01,
        0x01,0x03,0xFA,0x00,0x86,0x01,
        0x01,0x03,0x2C,0x01,0x90,0x01,
        0x01,0x03,0x5E,0x01,0x86,0x01,
        0x01,0x03,0x90,0x01,0x90,0x01,
        0x01,0x03,0xC2,0x01,0x86,0x01,
        0x01,0x00,0xC2,0x01,0x90,0x01,
    )
    RIGHT_S = b(
        0x01,0x03,0x90,0x01,0x86,0x01,
        0x01,0x03,0x5E,0x01,0x90,0x01,
        0x01,0x03,0x2C,0x01,0x86,0x01,
        0x01,0x03,0xC8,0x00,0x90,0x01,
        0x01,0x03,0x96,0x00,0x86,0x01,
        0x01,0x03,0x64,0x00,0x90,0x01,
        0x01,0x03,0x32,0x00,0x86,0x01,
        0x01,0x00,0x32,0x00,0x90,0x01,
    )
    PLAY_S = b(
        0x01,0x03,0x2C,0x01,0xF4,0x01,
        0x01,0x00,0x2C,0x01,0xF4,0x01,
    )

    # Consumer pairs (RID=3): [0x03, b0, b1, b2]
    UP_L = b(0x03,0x00,0x80,0x00, 0x03,0x00,0x00,0x00)
    DOWN_L = b(0x03,0x00,0x00,0x01, 0x03,0x00,0x00,0x00)
    LEFT_L = b(0x03,0x00,0x08,0x00, 0x03,0x00,0x00,0x00)
    RIGHT_L = b(0x03,0x00,0x10,0x00, 0x03,0x00,0x00,0x00)
    PLAY_L = b(0x03,0x00,0x40,0x00, 0x03,0x00,0x00,0x00)

    # Unified rules: pattern + label + action (type, code)
    rules = {
        "BTN1_DBL_A": {"pattern": BTN1_A,     "label": "Button 1 press - 'B'",   "action_type": "tap",  "action_code": VK_B,                      "preceded_by": [BTN1_B]},
        "BTN1_DBL_B": {"pattern": BTN1_B,     "label": "Button 1 press - 'B'",   "action_type": "tap",  "action_code": VK_B,                      "preceded_by": [BTN1_A]},
        "BTN2":       {"pattern": BTN2,       "label": "Nothing",                "action_type": "noop", "action_code": None},
        "BTN2_PRESS": {"pattern": BTN2_PRESS, "label": "Spacebar key down",      "action_type": "down", "action_code": VK_SPACE},
        "BTN2_UP":    {"pattern": BTN2_UP,    "label": "Spacebar key up",        "action_type": "up",   "action_code": VK_SPACE},
        "UP_S":       {"pattern": UP_S,       "label": "Volume Up",              "action_type": "media","action_code": NX_KEYTYPE_SOUND_UP},
        "DOWN_S":     {"pattern": DOWN_S,     "label": "Volume Down",            "action_type": "media","action_code": NX_KEYTYPE_SOUND_DOWN},
        "LEFT_S":     {"pattern": LEFT_S,     "label": "Left arrow",             "action_type": "tap",  "action_code": VK_LEFT},
        "RIGHT_S":    {"pattern": RIGHT_S,    "label": "Right arrow",            "action_type": "tap",  "action_code": VK_RIGHT},
        "PLAY_S":     {"pattern": PLAY_S,     "label": "Return",                 "action_type": "tap",  "action_code": VK_RETURN},
        "UP_L":       {"pattern": UP_L,       "label": "Volume Up",              "action_type": "media","action_code": NX_KEYTYPE_SOUND_UP,   "preceded_by": [UP_S, UP_L]},
        "DOWN_L":     {"pattern": DOWN_L,     "label": "Volume Down",            "action_type": "media","action_code": NX_KEYTYPE_SOUND_DOWN, "preceded_by": [DOWN_S, DOWN_L]},
        "LEFT_L":     {"pattern": LEFT_L,     "label": "Previous media",         "action_type": "media","action_code": NX_KEYTYPE_PREVIOUS},
        "RIGHT_L":    {"pattern": RIGHT_L,    "label": "Next media",             "action_type": "media","action_code": NX_KEYTYPE_NEXT},
        "PLAY_L":     {"pattern": PLAY_L,     "label": "Play/Pause",             "action_type": "media","action_code": NX_KEYTYPE_PLAY},
    }
    try:
        while True:
            pkt = h.read(64, 250)  # up to 64 bytes, 250 ms timeout
            if not pkt:
                continue
            for by in pkt:
                window.append(by & 0xFF)
                hexline = " ".join(f"{x:02X}" for x in window)
                matches = []
                wb = bytes(window)
                fired_labels = []
                for name, rule in rules.items():
                    preceded_by = rule.get("preceded_by", [b()])
                    patt = rule["pattern"]
                    if len(wb) >= len(patt) and any([wb.endswith(p + patt) for p in preceded_by]):
                        matches.append(name)
                        # Emit mapped action
                        kind = rule.get("action_type", "noop")
                        code = rule.get("action_code")
                        try:
                            if emit_events:
                                if kind == "tap":
                                    key_tap(code)
                                elif kind == "down":
                                    key_down(code)
                                elif kind == "up":
                                    key_up(code)
                                elif kind == "media":
                                    post_media_key(code)
                            if kind != "noop":
                                fired_labels.append(rule.get("label", name))
                        except Exception:
                            # Ignore emit errors (e.g., pyobjc missing)
                            pass
                # Output based on verbosity
                if verbosity >= 2:
                    if matches:
                        print(f"{hexline}  {','.join(matches)}", flush=True)
                    else:
                        print(hexline, flush=True)
                elif verbosity >= 1 and fired_labels:
                    print("fired:" + ",".join(fired_labels), flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            h.close()
        except Exception:
            pass


if __name__ == "__main__":
    main()
