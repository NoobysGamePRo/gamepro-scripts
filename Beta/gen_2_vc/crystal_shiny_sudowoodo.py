"""
Crystal - Shiny Sudowoodo
Game: Pokemon Crystal (3DS Virtual Console)

Soft-resets for the shiny Sudowoodo static encounter on Route 36.

Ported from VC_Crystal_Shiny_Sudowoodo_2.0.cpp.

How it works:
  The C++ original uses LDR timing — it measures the delay from using the
  SquirtBottle to the battle intro text appearing. Shiny encounters are longer.

  This Python version uses avg_rgb comparison on the battle sprite region.

Setup:
  - Save on Route 36, standing directly in front of (facing) the odd tree
    (Sudowoodo), with the SquirtBottle in your Pack. Each attempt presses A at
    the tree and answers Yes to "Use SquirtBottle?", so no menus are opened.
  - On first run, use the SquirtBottle and let the battle start, then draw a
    region over Sudowoodo's sprite.
  - To recalibrate, delete crystal_shiny_sudowoodo.json from the calibration
    folder (next to GamePRo, or %LOCALAPPDATA%\\GamePRo\\calibration if Windows
    wouldn't allow saving next to GamePRo). The log shows which one is used.
"""

import json
import os
import random
import sys
import time
from scripts.base_script import BaseScript


CAL_NAME = 'crystal_shiny_sudowoodo.json'


def _writable(folder: str) -> bool:
    try:
        os.makedirs(folder, exist_ok=True)
        probe = os.path.join(folder, '.write_test')
        with open(probe, 'w') as f:
            f.write('ok')
        os.remove(probe)
        return True
    except OSError:
        return False


def _cal_path() -> str:
    """calibration/ next to GamePRo as before; if Windows won't let us write there (e.g. GamePRo is in
    Program Files), use %LOCALAPPDATA%\\GamePRo\\calibration instead."""
    if getattr(sys, 'frozen', False):
        base = os.path.dirname(sys.executable)
    else:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cal_dir = os.path.join(base, 'calibration')
    if os.path.isfile(os.path.join(cal_dir, CAL_NAME)) or _writable(cal_dir):
        return os.path.join(cal_dir, CAL_NAME)
    user_dir = os.path.join(os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'), 'GamePRo', 'calibration')
    os.makedirs(user_dir, exist_ok=True)
    return os.path.join(user_dir, CAL_NAME)


class CrystalShinySudowoodo(BaseScript):
    NAME = "Crystal - Shiny Sudowoodo"
    DESCRIPTION = "Soft-resets for shiny Sudowoodo on Route 36 (Crystal VC)."

    # ── Timing (seconds) ─────────────────────────────────────────────────────
    SOFT_RESET_WAIT    = 5.0    # after Z reset for VC to reload
    MENU_A_DELAY       = 1.4    # between A presses through title/continue
    # Use the SquirtBottle by pressing A at the tree, as the C++ original did:
    # "It's a weird tree. Use SquirtBottle?" (Yes is selected) -> watering text -> "The weird tree
    # doesn't like the SquirtBottle!" -> battle. (The first port opened the menu with X, Down, A, which in
    # Crystal lands on POKEMON, not PACK.)
    TREE_A_DELAYS      = (2.0, 2.5, 3.5, 1.3, 1.3, 1.3)   # after each A, from VC_Crystal_Shiny_Sudowoodo_2.0
    JITTER             = 0.1    # up to +0.1 s random on each wait, as in the C++
    BATTLE_LOAD_WAIT   = 7.0    # wait for battle to load after interaction
    SHINY_RECHECK_WAIT = 3.0    # wait before confirming suspected shiny

    COLOUR_TOLERANCE   = 15     # ±tolerance per channel

    def run(self, controller, frame_grabber, stop_event, log, request_calibration):
        log("Crystal - Shiny Sudowoodo started.")

        cal = self._load_calibration()
        if cal is None:
            log("No calibration found — starting first-run setup.")
            log("Use the SquirtBottle on Sudowoodo manually, let the battle "
                "start, then draw a region over its sprite.")
            cal = self._calibrate(
                controller, frame_grabber, stop_event, log, request_calibration
            )
            if stop_event.is_set() or cal is None:
                return
            self._save_calibration(cal)
            log("Calibration saved.")
        else:
            log(f"Calibration loaded from {_cal_path()}")

        x, y, w, h = cal['region']
        br, bg, bb = cal['baseline']
        tolerance  = cal.get('tolerance', self.COLOUR_TOLERANCE)

        log(f"Sudowoodo region: x={x} y={y} w={w} h={h} | tolerance ±{tolerance}")
        log("Starting soft reset loop. Press Stop at any time.")

        sr_count = 0

        controller.soft_reset_z()
        if not self.wait(self.SOFT_RESET_WAIT, stop_event):
            return

        while not stop_event.is_set():

            # ── Title / continue (4 A presses) ───────────────────────────
            for _ in range(4):
                if stop_event.is_set(): break
                controller.press_a()
                if not self.wait(self.MENU_A_DELAY + random.uniform(0, self.JITTER), stop_event): break
            if stop_event.is_set(): break

            # ── Press A at the tree: use SquirtBottle (Yes) and through the text ──
            for delay in self.TREE_A_DELAYS:
                if stop_event.is_set(): break
                controller.press_a()
                if not self.wait(delay + random.uniform(0, self.JITTER), stop_event): break
            if stop_event.is_set(): break

            # ── Battle loads ──────────────────────────────────────────────
            if not self.wait(self.BATTLE_LOAD_WAIT, stop_event): break

            # ── Shiny check ───────────────────────────────────────────────
            frame = frame_grabber.get_latest_frame()
            shiny_found = False

            if frame is not None:
                r, g, b = self.avg_rgb(frame, x, y, w, h)

                if (abs(r - br) > tolerance or
                        abs(g - bg) > tolerance or
                        abs(b - bb) > tolerance):

                    if not self.wait(self.SHINY_RECHECK_WAIT, stop_event): break
                    frame = frame_grabber.get_latest_frame()
                    if frame is not None:
                        r2, g2, b2 = self.avg_rgb(frame, x, y, w, h)
                        if (abs(r2 - br) > tolerance or
                                abs(g2 - bg) > tolerance or
                                abs(b2 - bb) > tolerance):
                            log(
                                f"*** SHINY SUDOWOODO! "
                                f"R:{r2:.0f} G:{g2:.0f} B:{b2:.0f}  "
                                f"(baseline R:{br:.0f} G:{bg:.0f} B:{bb:.0f}) ***"
                            )
                            log(f"Soft resets before shiny: {sr_count}")
                            shiny_found = True

            if stop_event.is_set(): break

            if shiny_found:
                log("Script paused — catch your shiny! Press Stop when done.")
                stop_event.wait()
                break

            sr_count += 1
            log(f"No shiny. Soft reset #{sr_count}...")
            controller.soft_reset_z()
            if not self.wait(self.SOFT_RESET_WAIT, stop_event): break

        log("Crystal - Shiny Sudowoodo stopped.")

    # ── Calibration ───────────────────────────────────────────────────────────

    def _calibrate(self, controller, frame_grabber, stop_event,
                   log, request_calibration):
        log("With the Sudowoodo battle active, draw a region over its sprite.")

        region = request_calibration("Draw region over Sudowoodo's battle sprite")
        if stop_event.is_set():
            return None

        x, y, w, h = region
        time.sleep(0.1)
        frame = frame_grabber.get_latest_frame()
        if frame is None:
            log("No frame available — ensure webcam is connected.")
            return None

        r, g, b = self.avg_rgb(frame, x, y, w, h)
        log(f"Sudowoodo baseline — R:{r:.1f}  G:{g:.1f}  B:{b:.1f}")
        log("Calibration complete. Default tolerance ±15 applied.")
        log(f"Edit {_cal_path()} to change 'tolerance'.")
        return {'region': [x, y, w, h], 'baseline': [r, g, b], 'tolerance': 15}

    # ── Persistence ───────────────────────────────────────────────────────────

    def _load_calibration(self):
        path = _cal_path()
        if not os.path.isfile(path):
            return None
        try:
            with open(path, 'r') as f:
                return json.load(f)
        except Exception:
            return None

    def _save_calibration(self, cal: dict):
        with open(_cal_path(), 'w') as f:
            json.dump(cal, f, indent=2)
