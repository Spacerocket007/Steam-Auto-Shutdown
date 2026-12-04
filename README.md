[![Maintenance](https://img.shields.io/badge/Maintained%3F-yes-green.svg)](https://github.com/Spacerocket007/Steam-Auto-Shutdown/commits)
[![made-with-python](https://img.shields.io/badge/Made%20with-Python-1f425f.svg)](https://www.python.org/)
[![GitHub license](https://img.shields.io/github/license/Spacerocket007/Steam-Auto-Shutdown.svg)](https://github.com/Spacerocket007/Steam-Auto-Shutdown/blob/main/LICENSE)

# Steam Auto Shutdown

A small, lightweight app that shuts down your computer once your Steam downloads finish.

Unlike other tools, it doesn't guess from your internet traffic. It watches Steam's own `downloading` folder, so it knows exactly when Steam is done.

Works on **Windows** and **Linux**, and should work on macOS too.

![Example](Example.png)

---

## Features

- **Shuts down after your downloads finish.** Start your downloads, press one button and walk away.
- **Finds Steam by itself.** It detects the Steam download folder automatically, including extra Steam libraries on other drives and Flatpak or Snap installs on Linux. You can still pick a folder yourself with **Change folder…**.
- **Shows what's downloading.** Games are listed by name.
- **Clear status light.** It stays one colour for each state and doesn't blink. A "Checked hh:mm:ss" time shows the app is still working.

  | Colour | Meaning |
  |---|---|
  | Grey | Auto shutdown is off |
  | Blue | On, waiting for a download to start |
  | Green | On, downloads in progress |
  | Amber | Downloads look finished, double-checking |
  | Red | Countdown to shutdown, or a problem |

- **Safe by design.**
  - It waits until the download folder has been empty for 3 checks in a row (about 15 seconds), so a short gap between queued downloads doesn't trigger a shutdown.
  - It never shuts down if nothing was downloading when you turned it on.
  - Before shutting down, it shows a 60-second countdown on top of your other windows with a big **Cancel shutdown** button.

---

## Requirements

- Python 3.8 or newer
- tkinter
  - **Windows:** included with Python from [python.org](https://www.python.org/downloads/)
  - **Linux (Ubuntu/Debian):** `sudo apt install python3-tk`

No other packages are needed.

---

## Installation

1. Download the latest release (or **Code → Download ZIP**).
2. Extract it somewhere you can easily find it again.

The whole app is one file, `Steam-Auto-Shutdown.pyw`, for every system.

### Windows

Double-click `Steam-Auto-Shutdown.pyw`, or run it from a terminal:

```
python Steam-Auto-Shutdown.pyw
```

### Linux

```
cd Steam-Auto-Shutdown
python3 Steam-Auto-Shutdown.pyw
```

---

## How to use

1. Start your downloads in Steam and put everything you want into the **queue**.
2. Open Steam Auto Shutdown. You'll see the games that are downloading.
3. Click **Shut down when downloads finish**. The light turns green.
4. That's it! :D When everything is done, a 60-second countdown appears. Click **Cancel shutdown** if you're still using the computer.

If the app says it can't find Steam, click **Change folder…** and select your Steam folder. Its `steamapps` folder or the `downloading` folder itself also works.

### Notes

- Downloads must be in Steam's queue. A paused download that isn't queued will still count as downloading.
- Workshop downloads aren't detected.

---

## Files

```
Steam-Auto-Shutdown/
└── Steam-Auto-Shutdown.pyw       the app (Windows and Linux)
.github/ISSUE_TEMPLATE/           bug report and feature request templates
Example.png                       screenshot
LICENSE                           MIT
```

---

## Changelog

- **December 2026: v3.0**
  - New design
  - Fixed the status indicator blinking and flipping between On and Off
  - Finds the Steam download folder automatically, including extra libraries
  - Shows the names of the games that are downloading
  - Safer shutdown: waits for 3 empty checks and shows a 60-second countdown you can cancel
  - One file for Windows and Linux (Steam-Auto-Shutdown-Linux.py is gone)
- January 1st, 2022: changed Toggle On/Off to Shutdown On/Off and fixed bugs
- October 5th, 2021: added a small note to the code
- July 18th, 2021: added background
- July 17th, 2021: changed design (see release v2.0)
- July 16th, 2021: added Linux version

---

Any ideas to make it better? Feedback, problems, feature suggestions or questions?
Feel free to [open an issue](https://github.com/Spacerocket007/Steam-Auto-Shutdown/issues)!
