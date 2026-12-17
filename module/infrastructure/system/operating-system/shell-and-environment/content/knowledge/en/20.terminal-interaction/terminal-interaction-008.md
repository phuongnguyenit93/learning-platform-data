# Colors, Control Characters, and Terminal Width

## 1. The terminal is not just a place to print plain text

A command-line program can print the same message in two ways: plain text for another program to read, or a richly styled screen with colors, progress bars, and layout tailored to the window width. The catch is that **a terminal does not merely display characters; it also interprets certain byte sequences as control commands**.

For example, `ESC[31m` can instruct a terminal to turn text red, yet it is not business data. When redirected to a file or piped downstream, those control bytes can remain intact; a human opening the file sees stray glyphs, or a parser misreads the value.

This lesson belongs to the **Terminal Interaction** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module: mastering the command-line environment via the shell, paths, quoting, environment variables, stdin/stdout/stderr, pipelines, and exit codes; practicing scripting, process management, PATH, and distinguishing Bash from PowerShell for safe, testable automation.

Upon completing this lesson, you will be able to:

1. Distinguish the terminal, shell, TTY/PTY, and stdout/stderr streams.
2. Understand escape sequences, SGR, basic ANSI colors, 256-color mode, and true color.
3. Reset terminal attributes properly to avoid "color bleeding" into the prompt or subsequent output.
4. Distinguish CR, LF, tab, backspace, cursor movement, and line-clearing controls.
5. Detect interactive capability rather than assuming a program always runs in a terminal.
6. Read terminal width, respond to resize events, and adapt output layout cleanly.
7. Distinguish byte length, code point count, grapheme clusters, and Unicode display width.
8. Use Bash and PowerShell to emit readable UI while keeping CI/logs safe.
9. Prevent terminal escape injection from untrusted data.

## 2. Four layers to distinguish

```mermaid
flowchart TD
    A["CLI / application"] --> B["Shell: Bash or PowerShell"]
    B --> C["Stream: stdout / stderr"]
    C --> D{"Where does output go?"}
    D -->|"TTY / PTY"| E["Terminal emulator interprets text + control sequences"]
    D -->|"Pipe / file"| F["Consumer receives bytes / objects / text"]
    E --> G["Renders character cells, colors, and cursor position"]
    F --> H["Log, parser, file, another application"]
```

- **Shell** reads commands and launches programs; it is not the terminal emulator.
- **Terminal emulator/host** renders display output, captures keyboard input, and interprets control sequences.
- **TTY/PTY** provides the terminal device interface or virtual terminal pair. A process can have stdin attached to a TTY while stdout is redirected to a file.
- **Stream** is the data path. For native Unix commands, stdout FD 1 and stderr FD 2 can point to different targets. In PowerShell, the pipeline success stream carries objects and converts to text/bytes only at formatting/output boundaries.

Therefore, *running a program inside a terminal* **does not guarantee all of its streams are connected to a terminal**. That determines whether emitting escape sequences or colored layouts is safe.

## 3. Control bytes differ from printable characters

Several ASCII bytes carry control meanings:

| Name | Common notation | Hex code | Possible effect |
|---|---|---|---|
| ESC | `\033`, `\x1b` | `1B` | Begins many escape sequences |
| BEL | `\a` | `07` | Bell/notification depending on terminal |
| BS | `\b` | `08` | Moves cursor backward one cell |
| HT | `\t` | `09` | Advances to next tab stop |
| LF | `\n` | `0A` | Line feed / newline |
| CR | `\r` | `0D` | Carriage return to start of current line |
| DEL | often written `\x7f` | `7F` | Control byte with varying handling |

**Distinguish source-code notation from actual bytes.** The four-character literal text `\033` in a file is not automatically an ESC byte; `printf` or an escape parser converts that notation into a single `0x1B` byte.

Bash example showing two distinct outputs:

```bash
# Prints literal text: the four characters \ 0 3 3.
printf '%s\n' '\033'

# Prints a real ESC byte, followed by [31m.
printf '\033[31m'
printf 'red\n'
printf '\033[0m'
```

The second snippet changes text color if the terminal recognizes the sequence; when redirected to a file, the file stores those exact control bytes. Do not use `echo -e` as a portable API to emit escapes: `echo` behavior varies across shells and environments.

## 4. What are ANSI/ECMA-48 and CSI?

A common family of control sequences follows the pattern:

```text
ESC [ <parameters> <final-byte>
```

The `ESC[` prefix is called **CSI** (*Control Sequence Introducer*). Parameters are typically numbers separated by `;`. The final byte determines the operation, for example:

| Display form | Group | Common effect |
|---|---|---|
| `ESC[31m` | SGR | Sets foreground text color to red |
| `ESC[0m` | SGR | Resets display attributes |
| `ESC[2K` | EL | Erases the entire current line |
| `ESC[0K` | EL | Erases from cursor to end of line |
| `ESC[1A` | CUU | Moves cursor up one line |
| `ESC[1G` | CHA | Moves cursor horizontally to column 1 |
| `ESC[2J` | ED | Clears screen per control scope |

**Not every terminal supports every control sequence identically.** ANSI/ECMA-48 specifies a control language, while terminal emulators implement subsets and custom extensions. On Windows, behavior also depends on the terminal host, VT mode, and runtime version.

For instance, `ESC[2J` can wipe visible screen history, so **never emit it by default** in scripts or use it to "clean logs". Prefer minimal UI over wiping a user's terminal screen state.

## 5. SGR: color is simply renderer state

**SGR** stands for *Select Graphic Rendition*, ending with the letter `m`. It normally controls color, weight, underline, and presentation attributes.

```text
ESC[ 1 ; 31 m  → bold + red foreground
ESC[ 0 m       → reset all display attributes
```

Common parameters:

| SGR | Common meaning |
|---|---|
| `0` | Reset all graphic attributes |
| `1` | Bold / increased intensity (rendering varies by terminal) |
| `2` | Faint / decreased intensity |
| `4` | Underline |
| `7` | Reverse video |
| `22` | Normal intensity (clears bold/faint) |
| `24` | Clears underline |
| `27` | Clears reverse video |
| `39` | Resets foreground to default |
| `49` | Resets background to default |

Do not assume "bold" always selects a bold font weight: terminals may switch to a bright palette color, a different font, or ignore it. Similarly, reverse video or underline can hurt legibility across dark/light themes.

**Reset with the right scope:** `SGR 0` resets everything; `39` and `49` reset only foreground or background color. Always reset right after a styled segment so attributes do not bleed into the prompt or later output.

## 6. Basic ANSI, bright, and background colors

Common SGR color table:

| Group | Foreground | Background |
|---|---|---|
| Black → white (8 colors) | `30`–`37` | `40`–`47` |
| Bright variants | `90`–`97` | `100`–`107` |
| Default | `39` | `49` |

Example on an SGR-capable terminal:

```bash
printf '\033[31m%s\033[0m\n' 'This is red text'
printf '\033[1;32m%s\033[0m\n' 'Bold green message'
printf '\033[33;44m%s\033[0m\n' 'Yellow text on blue background'
```

Actual **rendered colors** depend on the terminal's palette and theme. `31` does not guarantee a specific RGB hex value. White text on a light theme or black text on a dark theme may become unreadable; color must never be the sole indicator of success or failure.

Accessible layouts always include text labels:

```text
[OK]     Connected
[WARN]   Low storage space
[ERROR]  Cannot read file
```

Even when all color is stripped, every line remains unambiguous.

## 7. 256-color extension

Many modern terminals support SGR **indexed color**:

```text
ESC[38;5;<index>m  → foreground at color index
ESC[48;5;<index>m  → background at color index
```

Indices typically range from `0` to `255`. Bash example:

```bash
printf '\033[38;5;208m%s\033[0m\n' 'Message using index 208'
printf '\033[48;5;24m%s\033[0m\n' 'Background using index 24'
```

Exact appearance depends on the terminal's palette. **Never rely on color index numbers for guaranteed contrast across themes.** Where 256-color mode is unsupported, a terminal may ignore, approximate, or misinterpret the sequence.

Environment values like `TERM=xterm-256color` hint at advertised terminfo capabilities, not guaranteed proof that the active screen supports every effect.

## 8. True color: RGB values still need a fallback

24-bit SGR color typically uses:

```text
ESC[38;2;R;G;Bm   → RGB foreground
ESC[48;2;R;G;Bm   → RGB background
```

Each `R`, `G`, `B` component ranges from `0` to `255`. Example:

```bash
printf '\033[38;2;230;145;55m%s\033[0m\n' 'RGB orange'
printf '\033[48;2;20;45;90m%s\033[0m\n' 'RGB dark blue background'
```

Many modern terminals support true color, though not all do. `COLORTERM=truecolor` or `24bit` is a widespread hint, **not an absolute verification standard**. For broad compatibility, support graceful degradation from RGB → 256 colors → 8 colors → no color.

Never assume identical RGB values look identical across machines: rendering engines, themes, color profiles, and accessibility settings all alter appearance.

## 9. Color state can "bleed" onto subsequent lines

SGR changes remain active in the renderer until another sequence resets them. Pattern **to avoid**:

```bash
# AVOID omitting the reset:
# printf '\033[31mERROR: Something went wrong\n'
```

If you forget `ESC[0m`, the shell prompt or subsequent lines may stay red. Wrap **prefix + content + reset** together in one emission:

```bash
printf '\033[31m%s\033[0m\n' '[ERROR] Cannot open report'
```

When scripts generate logs, disable color via TTY checks rather than hoping a trailing reset runs at the end. An error or signal can interrupt execution before the final reset; resetting right after **each colored unit** is far safer.

Never embed escape sequences into user data prior to JSON/CSV serialization: color belongs to the presentation layer, never the data protocol.

## 10. CR and LF: two distinct control bytes

`LF` (`\n`) is line feed; `CR` (`\r`) moves the cursor back to the beginning of the current line in many terminals. Under certain terminal/TTY modes, LF can also reset horizontal position; do not assume every OS handles them identically.

Bash example showing a **brief** progress line:

```bash
printf 'Processing: 10%%\r'
printf 'Processing: 80%%\r'
printf 'Processing: 100%%\n'
```

In an interactive terminal, those three writes appear as **one updating line**, yet when redirected to a file, the literal CR bytes remain present. That is why progress animations belong on a **TTY-attached stderr**, switching to normal line-by-line logs when no terminal is present.

Note that `printf` requires `%%` to emit a literal percent sign in a format string. If a new progress line is **shorter than the previous one**, leftover characters from the previous line remain visible unless you erase to end-of-line with EL where supported.

## 11. Backspace and tab are unreliable for layout alignment

`BS` (`\b`) usually moves the cursor back one cell, without necessarily "deleting" the previous character. With double-width glyphs, combining marks, and emoji, moving back one cell can land mid-character.

`HT` (`\t`) jumps to the next tab stop. Tab stops can be customized by the terminal; they are not always fixed at eight columns.

```bash
printf 'Name\tStatus\n'
printf 'alpha\tOK\n'
printf 'very-long-name\tWARN\n'
```

This example **does not guarantee aligned columns**, because long names can cross a tab stop. To align tables properly, pad according to **display cell count** instead of inserting tabs.

## 12. Cursor movement and line clearing: useful in moderation

Selected cursor-control sequences:

| Sequence | Common meaning |
|---|---|
| `ESC[1A` | Move cursor up 1 line |
| `ESC[1B` | Move cursor down 1 line |
| `ESC[1C` | Move cursor right 1 column |
| `ESC[1D` | Move cursor left 1 column |
| `ESC[1G` | Move cursor to column 1 of current line |
| `ESC[0K` | Clear from cursor to end of line |
| `ESC[2K` | Clear the entire current line |
| `ESC[H` | Move cursor to home position |
| `ESC[2J` | Clear screen within standard scope |

Progress updates can combine `CR + EL`:

```bash
printf '\r\033[0K%s' 'Processing: 40%'
printf '\r\033[0K%s\n' 'Completed.'
```

**Never emit screen-clearing or multi-line cursor-movement sequences into CI logs or text pipelines.** They belong strictly to interactive UIs, not data streams. Full-screen apps like editors/TUIs should rely on terminal libraries handling redraws, resizes, and state restoration instead of hand-rolling complex raw sequences.

## 13. Conditional coloring: check the right file descriptor

In Bash, `[[ -t FD ]]` tests whether a file descriptor refers to a terminal device.

```bash
if [[ -t 1 ]]; then
  printf 'stdout is a TTY\n'
else
  printf 'stdout is a pipe, file, or other non-TTY\n'
fi

if [[ -t 2 ]]; then
  printf 'stderr is a TTY\n' >&2
else
  printf 'stderr is not a TTY\n' >&2
fi
```

If UI messages go to stderr, you must check `-t 2`. Invoking `command > data.json` redirects stdout to a file while leaving stderr attached to the terminal.

```bash
should_color_stderr() {
  [[ -t 2 ]] &&
  [[ -z ${NO_COLOR-} ]] &&
  [[ ${TERM:-dumb} != dumb ]]
}

if should_color_stderr; then
  printf '\033[32m%s\033[0m\n' '[OK] Checks complete' >&2
else
  printf '%s\n' '[OK] Checks complete' >&2
fi

unset -f should_color_stderr
```

`-t` verifies a TTY exists, yet **does not guarantee the renderer supports any specific escape sequence**. When capabilities are uncertain, a colorless fallback must stay completely readable.

## 14. `TERM` describes the terminal; it does not upgrade it

`TERM` names a terminal profile that Unix programs use to look up capabilities.

```bash
printf 'TERM=<%s>\n' "${TERM-}"
```

| Value | Approximate meaning |
|---|---|
| `xterm` | Basic xterm-compatible capabilities |
| `xterm-256color` | Profile advertising 256 indexed colors |
| `screen`/`screen-256color` | Terminal multiplexer intermediary |
| `tmux-256color` | tmux capability profile |
| `linux` | Linux console |
| `dumb` | Constrained terminal with minimal capabilities |

**Never set `TERM=xterm-256color` to force colors** if the real terminal lacks support. `TERM` may be misconfigured by a runner or user; it never replaces checking TTY status and real capabilities. Windows Console and PowerShell hosts do not rely on Unix terminfo by default.

## 15. `terminfo` and `tput`

`terminfo` is the terminal capability database. On many Unix systems, `tput` queries attributes for the current terminal:

```bash
if command -v tput >/dev/null 2>&1 && [[ -n ${TERM-} ]]; then
  cols="$(tput cols 2>/dev/null)" || cols=''
  colors="$(tput colors 2>/dev/null)" || colors=''
  printf 'columns=<%s> colors=<%s>\n' "$cols" "$colors"
else
  printf 'tput unavailable or TERM unset\n'
fi
```

`tput colors` reports the palette size advertised by terminfo; it **does not verify true color** or actual theme rendering. `tput cols` can fail if `TERM` is invalid or terminfo data is missing.

You can retrieve color prefixes and resets via capabilities:

```bash
if [[ -t 2 && -z ${NO_COLOR-} && ${TERM:-dumb} != dumb ]] &&
   command -v tput >/dev/null 2>&1; then
  green="$(tput setaf 2 2>/dev/null)" || green=''
  reset="$(tput sgr0 2>/dev/null)" || reset=''
  if [[ -n $green && -n $reset ]]; then
    printf '%s%s%s\n' "$green" '[OK] Done' "$reset" >&2
  else
    printf '%s\n' '[OK] Done' >&2
  fi
else
  printf '%s\n' '[OK] Done' >&2
fi
```

`setaf` selects an indexed palette color mapped for the terminal, not an arbitrary RGB triple. If capabilities cannot be queried, **do not emit arbitrary ANSI codes anyway**.

## 16. `NO_COLOR` and explicit color flags

By convention, a **non-empty** `NO_COLOR` environment variable tells CLIs **not to emit color automatically**:

```bash
NO_COLOR=1 my-command
```

Not every program supports `NO_COLOR`. When designing your own CLI, document precedence clearly:

1. Explicit `--color=never`: always plain output.
2. Explicit `--color=always`: emit color even when redirected, noting control bytes enter files/pipes.
3. Default `--color=auto`: check `NO_COLOR`, TTY status of **the target stream**, and terminal capability.
4. Machine-readable JSON/CSV modes: omit colors by default.

`CLICOLOR`, `CLICOLOR_FORCE`, `FORCE_COLOR`, and `COLORTERM` have varying semantics across tools; there is no single universal precedence rule. Define yours explicitly and test conflicting combinations.

## 17. Separating stdout data from stderr UI

```bash
# Data for downstream parsers on stdout.
printf '%s\n' '{"id":42,"state":"done"}'

# User diagnostics on stderr.
printf '%s\n' '[INFO] Wrote 1 record' >&2
```

A downstream JSON parser reading stdout will not see the INFO line. For progress animations using CR or ANSI, emit them only when **stderr is a TTY**; when stderr goes to a log file, write normal line-by-line status updates instead of redrawing.

Callers using `2>&1` merge both streams, which can break strict JSON. CLIs should consider `--quiet` or dedicated logging options for machine-readable pipelines.

In PowerShell, `Write-Output` sends **objects down the success stream**, whereas `Write-Host` displays to the host (tied to the Information stream in modern versions) and must not be used to return structured data to callers.

## 18. SSH, multiplexers, containers, and CI alter TTY behavior

| Environment | What you may encounter | Choice |
|---|---|---|
| Desktop terminal | stdout/stderr attached to TTY | Auto-color per FD |
| SSH command without PTY | No TTY | Plain text |
| SSH with PTY allocated | Virtual terminal | Check capabilities |
| `tmux`/`screen` | Intermediary terminal layer | Capabilities must match both layers |
| CI runner | Streams usually piped | No default animations |
| Container without `-t` | No TTY | Plain logs |
| Container with `-t` | Has PTY, though possibly no human viewer | Make configurable |
| Redirect `> result.txt` | stdout is a file; stderr may still be TTY | Check each stream separately |

**`CI=true` is not universal across all runners**, and running in a container does not by itself prove whether a terminal exists. Design fallbacks and explicit flags to disable effects.

## 19. Terminal width is measured in display cells, not bytes

A terminal grid consists of **rows** and **columns**. Each column corresponds to one **display cell**, not one byte or one arbitrary Unicode character.

```text
Terminal width: 40 columns

|1234567890123456789012345678901234567890|
|[OK] Report is ready                    |
|[WARN] Long content needs wrapping      |
```

Text containing color escape sequences has extra bytes, yet **escape codes occupy zero display columns**. Meanwhile, a character like `中` typically takes 2 columns, whereas a combining mark can add 0 extra columns.

Therefore:

- **UTF-8 byte length** does not equal column count.
- **Unicode code point count** does not reliably equal column count.
- **Grapheme cluster count** also does not equal column count.
- Terminal emulators can differ on emoji and East Asian Ambiguous character widths.

Never truncate a padded table line by byte offset—you could slice mid-UTF-8 character and corrupt the output.

## 20. Bash: `tput cols`, `stty size`, and `COLUMNS`

```bash
printf 'COLUMNS=<%s>\n' "${COLUMNS-}"

if command -v tput >/dev/null 2>&1; then
  tput cols 2>/dev/null || :
fi

# stty size typically returns "rows columns" when a controlling terminal exists.
if [[ -r /dev/tty ]]; then
  stty size </dev/tty 2>/dev/null || :
fi
```

These three sources do not always agree:

| Source | Characteristics | Limitations |
|---|---|---|
| `tput cols` | Queries terminal width/capabilities per environment | Fails if `TERM` is invalid/missing |
| `stty size` | Queries the terminal device dimensions | Requires a real TTY device |
| `COLUMNS` | Variable maintained by some shells | Can be stale or overridden by user |
| Configured fallback | Hardcoded default chosen by app | Does not reflect actual window size |

Setting `COLUMNS=120` does not resize the actual terminal window. Bash's `checkwinsize` option updates `LINES`/`COLUMNS` after commands in interactive contexts, yet **does not replace live terminal queries** in continuously resizing UIs.

For output directed to a file or pipe, you can **skip terminal-width wrapping altogether** rather than forcing 80 columns.

## 21. Safe Bash width helper with fallback

```bash
get_terminal_width() {
  local cols=''

  # Assumes UI goes to stderr while stdout carries data.
  if [[ -t 2 ]] && command -v tput >/dev/null 2>&1; then
    cols="$(tput cols 2>/dev/null)" || cols=''
  fi

  if [[ $cols =~ ^[0-9]+$ ]] && (( 10#$cols > 0 )); then
    printf '%s\n' "$cols"
  else
    printf '%s\n' 80
  fi
}

width="$(get_terminal_width)"
printf 'Planned layout width: %s columns\n' "$width"
unset -f get_terminal_width
```

This returns fallback `80` when width cannot be queried. That is a **CLI design choice**, not a measurement of the real screen. A production tool might switch to a `key: value` layout without a TTY to avoid truncating fields.

Notice the regex validation before entering Bash arithmetic (`10#$cols` forces base-10). When accepting `--width=...` from users, validate bounds, upper limits, and allocation impact; **never** pass raw user strings directly into Bash arithmetic.

## 22. Window resizing and the `SIGWINCH` signal

On Unix terminals, resizing rows or columns can deliver `SIGWINCH` to the process. That means **"recalculate layout"**, not a termination request like INT/TERM.

Illustrative Bash handler pattern:

```bash
show_resize() {
  local cols=''
  cols="$(tput cols 2>/dev/null)" || cols=''
  if [[ $cols =~ ^[0-9]+$ ]] && (( 10#$cols > 0 )); then
    printf 'Width changed to %s\n' "$cols" >&2
  fi
}

# Do not source this trap into a shared interactive shell.
if [[ -t 2 ]] && command -v tput >/dev/null 2>&1; then
  trap 'show_resize' WINCH
fi

# In real scripts, restore prior traps/handlers on exit if needed.
```

Bash running in CI or containers will not receive WINCH the way an interactive terminal does. Trap execution can also be delayed until the shell reaches a safe point. Full-screen TUIs must coordinate screen redraws, cursor restoration, and input synchronization—use a dedicated terminal library rather than a bare trap.

## 23. Responsive layouts by column count

An **illustrative** layout policy:

| Observed width | Suitable presentation |
|---|---|
| Under 60 columns | One `key: value` block per record across lines |
| 60–99 columns | Compact table with fewer columns |
| 100+ columns | Multi-column table with annotations |
| Unknown width | Plain text or structured schema output |

```text
Wide:
NAME                 STATE       DURATION
daily report         OK          12s

Narrow:
Name:     daily report
State:    OK
Duration: 12s
```

**Never alter machine-readable output schemas just because the terminal shrank.** JSON, CSV, and signed/hashed strings must stay exact; only the human presentation layer may adapt its layout.

In interactive mode, re-measure before each render or react to resize events if supported. For one-shot commands, querying width once before printing the report suffices.

## 24. UTF-8 bytes, code points, graphemes, and display cells

Consider these strings:

```text
A         → ASCII: typically 1 byte, 1 code point, 1 cell
é         → may be 1 code point or e + combining accent
中        → 1 code point, yet typically 2 cells
🙂        → emoji typically takes 2 cells
👩‍💻       → multiple code points with ZWJ; usually one glyph
```

**Four distinct concepts**:

1. **Bytes:** encoded storage size; UTF-8 uses 1–4 bytes per code point.
2. **Code points:** abstract Unicode scalar/character units.
3. **Grapheme clusters:** user-perceived character units, potentially spanning multiple code points.
4. **Display cells:** terminal grid columns occupied as rendered.

In Bash:

```bash
text_value='中A'
bytes="$(printf '%s' "$text_value" | wc -c)"

printf 'Byte count=%s\n' "$bytes"
printf 'Bash string length=%s\n' "${#text_value}"
```

In UTF-8, `中A` typically takes 4 bytes and roughly 3 display cells. Bash `${#text_value}` may return 2 under a multibyte locale—**not the display cell count**. Under other locales or encodings, character counts can change further.

## 25. Combining marks, ZWJ emoji, and East Asian Ambiguous characters

Multilingual text and emoji complicate column alignment far beyond ASCII:

- **Wide/fullwidth:** many CJK characters have width 2.
- **Combining marks:** overlay onto the preceding character, usually adding 0 cells.
- **Emoji variation selectors:** can switch symbols to color emoji presentation, changing width.
- **Zero-width joiner (ZWJ):** combines multiple code points into a single glyph.
- **East Asian Ambiguous:** certain symbols render as 1 or 2 cells depending on terminal and locale.

| Example | What to check |
|---|---|
| `ABC` | Usually 3 display cells |
| `中A` | Usually 3 cells, not 2 |
| `e\u0301` | Letter `e` + combining accent, usually 1 cell |
| `👩‍💻` | ZWJ emoji: multiple code points, renderer-dependent width |
| `🧑🏽‍💻` | Skin tone + ZWJ; code point count is not width |

`\u0301` above denotes a combining code point conceptually; passed as literal text, it stays literal rather than rendering an accent.

**Avoid rolling your own width calculator with `wc -m` or string length.** For strict Unicode table alignment, use Unicode `wcwidth`/grapheme-aware libraries paired with ANSI awareness, and test against your target terminals and Unicode versions.

## 26. Padding, truncation, and ellipsis must count display cells

For a 12-cell column, proper rendering must:

1. Exclude ANSI control sequences from width calculations while preserving active styling/resets.
2. Split text along **grapheme cluster** boundaries, never mid-UTF-8 byte sequence.
3. Sum display cells per cluster per the chosen renderer rules.
4. When exceeding the limit, truncate at a cell boundary reserving room for an ellipsis of known width.
5. Pad with spaces based on **remaining display cells**.
6. Emit a color reset if any SGR style remained open at the cut point.

```text
12-cell column (conceptual)
"alpha"       → 5 cells + 7 spaces
"中A"         → typically 3 cells + 9 spaces
"very long.." → must truncate by real cell width, not byte count
```

Never slice an ANSI-colored string at byte 12: you might slice right inside `ESC[38;2;...m`, leaving broken escape fragments or dangling colors. If your CLI formats tables frequently, adopt an ANSI/Unicode-aware table renderer instead of brittle regexes.

## 27. ANSI bytes take zero columns yet remain in the data

```bash
plain='status'
styled="$(printf '\033[32m%s\033[0m' "$plain")"

printf 'Plain byte count: '
printf '%s' "$plain" | wc -c

printf 'Styled byte count: '
printf '%s' "$styled" | wc -c
```

`styled` contains **more bytes** even though the terminal displays the same six characters `status`. That is why comparing raw string lengths or slicing with `cut -c` on ANSI-styled text breaks alignment and corrupts escapes.

Never treat a regex like "strip `ESC[...m`" as a complete **terminal sanitizer**: it only catches one subset of SGR sequences while leaving CSI, OSC, and other control bytes intact. For untrusted input, escape/encode all control syntax or avoid rendering it directly.

## 28. PowerShell: host colors vs. object data

PowerShell separates the **Success stream** carrying objects from direct host display commands. Never mix the two:

```powershell
# Structured object for pipeline consumers:
[pscustomobject]@{
    Name = 'report'
    State = 'OK'
}

# Human-facing host display:
Write-Host '[OK] Report processed.' -ForegroundColor Green
```

`Write-Host` accepts `-ForegroundColor` and `-BackgroundColor` in Windows PowerShell 5.1 and PowerShell 7+. Appearance depends on the terminal/host. In modern PowerShell, `Write-Host` writes to the Information stream; **never use it to return business objects to callers**.

Use `Write-Output` or bare expressions for data objects; use `Write-Warning`, `Write-Information`, and `Write-Verbose` for appropriate messages. Never embed ANSI codes inside IDs, JSON fields, or stored values.

## 29. PowerShell 7.2+: `$PSStyle` for generating ANSI

Starting in PowerShell 7.2, `$PSStyle` exposes helpers for ANSI styling and output rendering:

```powershell
if ($PSVersionTable.PSVersion -ge [version]'7.2') {
    $green = $PSStyle.Foreground.Green
    $reset = $PSStyle.Reset
    Write-Host ("{0}[OK]{1} Done" -f $green, $reset)
}
else {
    Write-Host '[OK] Done' -ForegroundColor Green
}
```

`$PSStyle.Foreground.Green` yields the foreground color sequence; `$PSStyle.Reset` yields the reset sequence. **Windows PowerShell 5.1 does not have `$PSStyle`.** Being able to generate an ANSI sequence does not prove the target terminal renders it.

In non-interactive hosts or when `NO_COLOR` is set, default to plain text. How automatically runtimes honor `NO_COLOR` varies; CLIs should define explicit rules.

## 30. `$PSStyle.OutputRendering` is not a security filter

PowerShell 7.2+ provides `$PSStyle.OutputRendering` with modes such as:

| Mode | Approximate meaning |
|---|---|
| `Ansi` | Permits ANSI codes on supported output paths |
| `PlainText` | Strips/avoids ANSI formatting on relevant rendering paths |
| `Host` | Behavior can vary between interactive host and redirected/piped output |

Exact behavior depends on the host, formatter, and version; **never rely on this preference as a security sanitizer stripping escape injection from untrusted data**.

If you temporarily alter the preference, restore it afterward:

```powershell
if ($PSVersionTable.PSVersion -ge [version]'7.2') {
    $previous = $PSStyle.OutputRendering
    try {
        $PSStyle.OutputRendering = 'PlainText'
        Write-Host 'This displays in plain rendering mode.'
    }
    finally {
        $PSStyle.OutputRendering = $previous
    }
}
```

Imported modules should not mutate session-wide preferences without restoring them, as doing so alters UI behavior for other code.

## 31. PowerShell: width via `RawUI.WindowSize`

Many console hosts expose `$Host.UI.RawUI.WindowSize.Width`:

```powershell
$width = $null

try {
    $width = [int]$Host.UI.RawUI.WindowSize.Width
}
catch {
    $width = $null
}

if ($null -eq $width -or $width -le 0) {
    $width = 80
}

Write-Output "Layout width=$width"
```

This reports the width supplied by the **PowerShell host** when available. Not every host implements RawUI: CI, remote runspaces, IDEs, and custom hosts may throw exceptions.

Do not confuse `$Host.UI.RawUI.BufferSize.Width` with `WindowSize.Width`: the scrollback buffer can be wider than the visible viewport. Fallback `80` is merely a layout choice, not proof of an 80-column window.

## 32. `[Console]::WindowWidth` may be unavailable

.NET provides `[Console]::WindowWidth` and `[Console]::IsOutputRedirected`, yet in some PowerShell hosts, console streams/handles differ from the host UI.

```powershell
try {
    $redirected = [Console]::IsOutputRedirected
    $columns = [Console]::WindowWidth

    Write-Output "Redirected=$redirected"
    Write-Output "Console columns=$columns"
}
catch {
    Write-Output 'Host does not permit reading console dimensions.'
}
```

Inspect actual streams and provide a fallback when no console exists. Never let a data-processing task fail merely because terminal width could not be queried.

## 33. `Write-Progress` is not a record in the success pipeline

PowerShell provides `Write-Progress` for hosts with progress UI support:

```powershell
for ($step = 1; $step -le 3; $step++) {
    $percent = [int](($step / 3.0) * 100)
    Write-Progress -Activity 'Processing report' -Status "Step $step/3" -PercentComplete $percent
}

Write-Progress -Activity 'Processing report' -Completed
Write-Output 'Data result: OK'
```

Across terminals and IDEs, progress may render differently or stay hidden. It is never a result object. In CI, emit paced log lines rather than rapid redraws or noisy progress updates.

## 34. PowerShell tables can truncate on narrow terminals

`Format-Table` is for **human presentation**, not data storage:

```powershell
$items = @(
    [pscustomobject]@{ Name='report-a'; State='OK'; Duration=12 }
    [pscustomobject]@{ Name='very-long-report-name-with-text'; State='WARN'; Duration=5 }
)

$items | Format-Table Name, State, Duration
```

When the host is narrow, the formatter can truncate values or omit columns. Never feed formatted table output into `ConvertTo-Json` or downstream object filters.

```powershell
# For machines: keep objects, serialize schema.
$items | ConvertTo-Json -Depth 3

# For humans: adapts to display width.
$items | Format-Table -AutoSize
```

`-AutoSize` buffers objects before computing widths, making it unsuitable for infinite pipelines or massive datasets. Narrow layouts should fall back to vertical records rather than silently truncating critical values.

## 35. Differences across PowerShell 5.1/7+ and Windows terminals

Key points to remember:

- Windows PowerShell 5.1 **lacks `$PSStyle`**; `Write-Host -ForegroundColor` is widely used.
- PowerShell 7.2+ adds `$PSStyle` and finer output-rendering controls.
- Modern Windows Terminal / console hosts normally support ANSI/VT, whereas legacy hosts or embedded apps may differ.
- Native commands can write raw ANSI directly to byte streams; display/redirection behavior depends on host, runtime, and configuration.
- `$OutputEncoding`, `[Console]::OutputEncoding`, and `-Encoding` govern **character encoding**, not display cell width.
- `RawUI.WindowSize`, `[Console]::WindowWidth`, and actual output streams can reflect different views.

Shared libraries should not toggle global VT modes or session colors without an explicit host contract. Keep formatting minimal, support fallbacks, and keep success-pipeline objects free of ANSI escapes.

## 36. Comparing Bash and PowerShell

| Goal | Bash/Unix | PowerShell |
|---|---|---|
| Emit SGR | `printf '\033[31m...'` | Raw ANSI if supported or `$PSStyle` |
| Host color | `tput setaf` | `Write-Host -ForegroundColor` |
| Reset | `ESC[0m`, `tput sgr0` | `$PSStyle.Reset` on 7.2+ |
| Is stdout a TTY? | `[[ -t 1 ]]` | `[Console]::IsOutputRedirected` when host allows |
| Is stderr a TTY? | `[[ -t 2 ]]` | Check Console/host stream accordingly |
| Query width | `tput cols`, `stty size` | `$Host.UI.RawUI.WindowSize.Width` |
| Resize | `SIGWINCH` when supported | Host/console-specific resize |
| Progress UI | Conditional `\r`, EL | `Write-Progress` |
| Machine-readable data | Plain/structured stdout bytes | Object pipeline / clean serialization |
| Disable color | `NO_COLOR`, TTY/capabilities | CLI/host policy and `$PSStyle` |
| No terminal | Plain text | Do not require RawUI or host progress |

The two shells use different output models: Bash operates on byte streams, whereas PowerShell passes objects between cmdlets. Identify where objects serialize to text and where terminal controls apply.

## 37. Terminal control goes beyond SGR: CSI and OSC

SGR color codes are only a small subset. Modern terminals also process:

- **CSI cursor/mode controls:** move cursor, clear lines/screen, hide or show cursor.
- **Alternate screen:** a secondary buffer for full-screen apps that must be exited/restored cleanly.
- **OSC 0/2:** requests setting the window/tab title in many terminals.
- **OSC 8:** represents clickable hyperlinks in supporting terminals.
- **OSC 52:** supported by some terminals for clipboard interaction via control sequences.
- **Device status/query sequences:** can cause terminals to reply or change I/O behavior.

OSC sequences generally begin with `ESC ]` and end with BEL or `ESC \` per protocol. That is **symbolic notation**, not runnable OSC code.

Never emit raw OSC sequences from user-supplied filenames, URLs, or external logs. If emitting clickable hyperlinks, validate URI schemes, escape control bytes, cap lengths, provide plain-URL fallbacks, and never embed untrusted URLs inside control sequences.

## 38. Terminal escape injection from untrusted data

A filename, build output, or external log can contain `ESC`, `CR`, `BS`, bidirectional formatting characters, or control-like sequences. Printing it verbatim to a terminal can let an attacker **make the user see text different from the underlying bytes**, spoof prompts, hide warnings, alter colors, or trigger supported terminal features.

```bash
# Simulated untrusted data containing an ESC byte.
untrusted=$'user\033[31m'

# Do not print unescaped to a terminal:
# printf '%s\n' "$untrusted"

# Bash-specific: %q renders a shell-escaped form for diagnostics.
printf 'Escaped value: %q\n' "$untrusted"
```

`printf '%q'` is a Bash diagnostic formatting utility, not a portable POSIX `sh` or cross-language sanitizer. It avoids executing certain raw control bytes in **debug output**; production audit/logs still need schema escaping and handling of Unicode formatting controls.

In PowerShell, you can produce a **JSON-escaped representation** rather than printing raw values:

```powershell
$untrusted = 'user' + [char]27 + '[31m'
$encoded = ConvertTo-Json -InputObject $untrusted -Compress
Write-Output "Escaped data=$encoded"
```

JSON serialization escapes ASCII control characters like `ESC`, though it does not automatically strip visual spoofing characters like bidirectional controls. For strict security, use domain-specific sanitization libraries and render visible escaped text.

**Appending a trailing color reset is not sufficient defense:** untrusted data can inject non-SGR control sequences before your reset ever runs.

## 39. Preventing log spoofing and terminal state corruption

Treat three output categories differently:

| Source | Emit raw ANSI? | Approach |
|---|---|---|
| App-generated UI, fixed sequences | Conditionally | TTY/capability check + reset |
| User data, filenames, external responses | Not by default | Escape control/bidi bytes and encode schema |
| Machine JSON/CSV/artifacts | Never | Never mix presentation bytes |
| CI audit logs | Minimally | Plain text, timestamps, structured fields |

If a log contains `\r`, multiple messages can visually overwrite one another in a viewer even though the raw file holds all bytes. When verifying logs, inspect escaped representations or safe hex dumps rather than trusting raw terminal rendering.

Never rely on a pattern removing only `ESC[...m` as a security boundary; CSI, OSC, C0/C1 controls, and invisible formatting characters remain. Different terminal emulators recognize different sequences, so **sanitization rules must be stricter than coloring rules**.

## 40. Accessibility: never rely solely on color or animations

CLIs must remain usable when operators:

- Use light, dark, or custom color palettes.
- Have color-vision deficiencies.
- Use screen readers or non-ANSI terminals.
- Read redirected logs in a text editor.
- Work in a 40-column pane or remote session.
- View logs in tools that do not interpret CR/ANSI like a terminal.

Best practices:

1. Pair colors with clear labels like `[OK]`, `[WARN]`, `[ERROR]`.
2. Support `--no-color`/`NO_COLOR` in CLIs you design.
3. Avoid blinking text, rapid animations, and millisecond-rate redraws.
4. Provide normal **line-by-line progress** mode.
5. Never truncate critical fields without a clear indicator or full view.
6. Never hide the cursor or enter alternate screens without reliable exit restoration where reachable.

Good plain-text output should be fully self-explanatory without any color.

## 41. Schema-driven text must stay independent of color and width

Consider a business record:

```text
id=42
state=failed
reason=input invalid
```

For humans, the UI might color `state=failed` red and align columns to width. Yet **canonical data** must stay independent of presentation.

```powershell
$record = [pscustomobject]@{
    Id = 42
    State = 'failed'
    Reason = 'input invalid'
}

# Machine-readable:
$record | ConvertTo-Json -Compress

# Human-readable:
Write-Host ("[ERROR] {0}: {1}" -f $record.Id, $record.Reason) -ForegroundColor Red
```

Never parse `Format-Table`/`Write-Host` output back into JSON expecting original objects. Parsers relying on column offsets, ANSI codes, or terminal width create fragile APIs.

## 42. Practice A — Bash: coloring only when stderr is a TTY

Standalone Bash exercise—writes no files and alters no terminal settings:

```bash
print_status() {
  local label=${1-}

  if [[ -t 2 && -z ${NO_COLOR-} && ${TERM:-dumb} != dumb ]]; then
    printf '\033[32m%s\033[0m\n' "$label" >&2
  else
    printf '%s\n' "$label" >&2
  fi
}

print_status '[OK] Test step complete'

NO_COLOR=1 print_status '[OK] Colorless mode'

unset -f print_status
```

**Expected:** the first call renders green when terminal and environment permit; the second **adds no color codes**. When `stderr` is redirected or piped, both calls take the plain-text branch.

**Self-check:** why did this exercise test `-t 2` instead of `-t 1`? If stdout is redirected to `data.json` while stderr remains a TTY, should both streams have identical color behavior?

## 43. Practice B — Bash: progress with CI fallback

```bash
report_progress() {
  local percent=${1-}
  local message=${2-}

  # Accept only integers 0..100; never inject raw input into control codes.
  if [[ ! $percent =~ ^[0-9]+$ ]] || (( 10#$percent > 100 )); then
    printf 'Invalid percent\n' >&2
    return 2
  fi

  if [[ -t 2 && -z ${NO_COLOR-} && ${TERM:-dumb} != dumb ]]; then
    printf '\r\033[0K%s: %d%%' "$message" "$percent" >&2
  else
    printf '%s: %d%%\n' "$message" "$percent" >&2
  fi
}

report_progress 10 'Processing'
report_progress 75 'Processing'
report_progress 100 'Processing'

# End interactive line with LF when drawn inline.
if [[ -t 2 && -z ${NO_COLOR-} && ${TERM:-dumb} != dumb ]]; then
  printf '\n' >&2
fi

unset -f report_progress
```

**Key point:** `CR + EL` is purely UI; without a TTY, log readers receive **three clean labeled lines**. This brief snippet omits refresh timers and full screen management.

**Caution:** `message` in this example must be a trusted application string. If `message` originates from files or users, **escape control bytes** before printing, even in plain mode.

## 44. Practice C — Bash: bytes vs. characters vs. columns

```bash
demo='中A'

printf 'Text=<%s>\n' "$demo"
printf 'Bytes='
printf '%s' "$demo" | wc -c
printf 'Bash length=%s\n' "${#demo}"

printf 'Byte count of SGR-styled text='
styled="$(printf '\033[32m%s\033[0m' "$demo")"
printf '%s' "$styled" | wc -c
```

Under a UTF-8 locale, `中A` typically takes **4 bytes**, Bash length **2**, and roughly **3 display cells**. Adding SGR increases byte count while display width stays essentially the same.

Never deduce column width from `wc -c` or `${#demo}` alone; test with a display-width library or your target terminal renderer. When written to a file viewed as plain text, `styled` holds raw control bytes that pollute the text.

## 45. Practice D — testing narrow/wide layouts without resizing a real terminal

Supply three simulated widths and pick layouts via shell logic:

```bash
render_demo() {
  local width=${1-}

  if [[ ! $width =~ ^[0-9]+$ ]]; then
    printf 'Invalid width\n' >&2
    return 2
  fi

  if (( 10#$width < 60 )); then
    printf '%s\n' 'Name: daily-report' 'State: OK'
  elif (( 10#$width < 100 )); then
    printf '%s\n' 'daily-report  OK'
  else
    printf '%s\n' 'NAME           STATE          DURATION' \
      'daily-report   OK             12s'
  fi
}

render_demo 40
render_demo 80
render_demo 120

unset -f render_demo
```

This does not resize the terminal; it simulates width decisions. That is **presentation-layer logic**, never changing underlying business data.

With real Unicode or ANSI strings, never assume `printf %-20s` aligns every character: printf field width differs from display-cell width. Tables meant for CSV/JSON consumption need dedicated serializers, never terminal-width layouts.

## 46. Practice E — PowerShell: returning objects separately from colored notices

Runs on Windows PowerShell 5.1 and PowerShell 7+:

```powershell
function Get-SampleReport {
    Write-Host '[INFO] Fetching report.' -ForegroundColor Cyan

    [pscustomobject]@{
        Id = 42
        State = 'OK'
        Count = 3
    }
}

$report = Get-SampleReport

Write-Output "Result type: $($report.GetType().Name)"
$report | ConvertTo-Json -Compress

Remove-Item Function:Get-SampleReport
```

**Expected:** `$report` is an object with properties `Id`, `State`, and `Count`. The `Write-Host` line targets the host and does not become an object in the pipeline.

When an API must emit JSON for machines, **never use `Write-Host` to output JSON**. In log-sensitive automation, switch notices to `Write-Information` or appropriate streams and respect quiet modes.

## 47. Practice F — PowerShell: fallback when RawUI is absent

```powershell
function Get-DisplayWidth {
    try {
        $value = [int]$Host.UI.RawUI.WindowSize.Width
        if ($value -gt 0) {
            return $value
        }
    }
    catch {
        # RawUI unavailable in current host.
    }

    return 80
}

$width = Get-DisplayWidth

if ($width -lt 60) {
    Write-Output 'Name: report'
    Write-Output 'State: OK'
}
else {
    Write-Output 'report    OK'
}

Remove-Item Function:Get-DisplayWidth
```

In PowerShell, `return $value` emits a value to the **Success stream** rather than setting a process exit code like Bash `return N`. This verifies width detection with a fallback without requiring an interactive terminal.

When output moves to another machine, still emit structured schema objects rather than host-width-truncated tables.

## 48. Practice G — safely displaying data containing ESC

Bash: construct an ESC string **in memory**, printing only the escaped view:

```bash
untrusted=$'log-entry\033[31m'
printf 'Safe view: %q\n' "$untrusted"
```

PowerShell: convert control characters into a JSON-escaped string view:

```powershell
$untrusted = 'log-entry' + [char]27 + '[31m'
$escaped = ConvertTo-Json -InputObject $untrusted -Compress
Write-Output "Safe view: $escaped"
```

**Do not print raw `$untrusted`** assuming a trailing `ESC[0m` neutralizes all risk. This exercise illustrates escaping one control byte; real logs may include bidi controls, OSC sequences, and invisible characters requiring dedicated sanitization policies.

## 49. Hiding the cursor and using the alternate screen

Terminals support sequences to **hide/show the cursor** or switch to an **alternate screen**. They are useful for full-screen TUIs, yet risky if an app exits abnormally without restoring terminal state.

```text
Illustrative notation (do not emit directly):
ESC[?25l   → hide cursor
ESC[?25h   → show cursor
ESC[?1049h → switch to alternate screen on supporting terminals
ESC[?1049l → return to main screen on supporting terminals
```

**Never enable these modes in shell libraries or CI logs.** Real TUIs must run cleanup/restore on exit paths they can intercept (e.g., `finally` or signal handlers) and document recovery steps when killed uncatchably.

Terminals offer reset sequences, yet blindly sending an unverified "reset-all" is not a safe cure-all across arbitrary terminals or active sessions.

## 50. Diagnostic table for color, control character, and width issues

| Symptom | Common cause | Resolution |
|---|---|---|
| Log file contains `^[[31m` or stray glyphs | App emitted ANSI into redirected output | Check TTY; disable color/animation for files |
| Prompt stays red after command finishes | Missing SGR reset | Reset after each segment; clean up on exit |
| `TERM=dumb` yet app still emits colors | Hardcoded escapes or ignored capability | Enforce plain text when TERM is constrained |
| `NO_COLOR=1` has no effect | App lacks support or has an override | Check CLI docs; pass `--color=never` if supported |
| `tput` fails | Missing/wrong TERM or absent terminfo | Use fallback; never fake TERM |
| Progress leaves many `^M` glyphs in logs | `\r` saved as literal bytes instead of redraw | Disable animation when non-TTY |
| Shorter progress line leaves trailing chars | CR only moves cursor to column 1 | Use conditional EL or pad with spaces |
| Vietnamese/emoji tables misalign | Counted bytes/code points instead of display cells | Use a cell-width/grapheme library |
| `printf %-20s` misaligns `中` | Field width ignores renderer cell width | Avoid aligning Unicode via strlen |
| Truncating ANSI string leaks colors | Sliced mid-SGR sequence | Truncate by cell and emit reset |
| CI output loses error lines | Control chars overwrite lines in viewer | Log plain/escaped lines; avoid redraws |
| App leaves terminal without cursor | TUI forgot to restore on error | Clean up terminal modes; use TUI library |
| `stty size` errors | No controlling TTY | Skip feature or fall back |
| `COLUMNS` mismatches window | Stale or overridden variable | Re-query terminal/host |
| Resizing window leaves UI unchanged | Width not re-measured / handler missing | Redraw on resize where supported |
| PowerShell `$PSStyle` is null | Windows PowerShell 5.1 / pre-7.2 | Guard version; use Write-Host fallback |
| `RawUI.WindowSize` throws error | Host/remote runspace lacks RawUI | Try/catch and fall back to plain output |
| PowerShell pipeline contains banner text | Mixed UI logs into data output | Keep success object stream clean |
| Colors unreadable on light/dark themes | Theme/contrast unchecked | Add text labels; allow disabling colors |
| Filenames containing ESC corrupt logs | Untrusted input printed verbatim | Escape/sanitize control characters |
| `grep`/tools inject colors into pipelines | Tool forced color mode | Pass `--color=never` if available; check TTY |
| Windows terminal mangles raw ANSI | Incompatible host or VT mode | Use host APIs/fallbacks; don't force raw ANSI |
| Full-screen TUI breaks layout after cancel | Failed to restore cursor/screen/mode | Add cleanup/restore and recovery plan |

A useful debugging sequence: confirm whether **output goes to a TTY, pipe, or file** → check `TERM`/host and `NO_COLOR` → inspect raw data for escape/control bytes → check real dimensions and Unicode widths → confirm reset/restore on errors → verify plain-text fallback.

## 51. Pre-release checklist for colored and responsive CLI output

1. **Separate data and UI.** JSON, CSV, and objects must never unexpectedly embed SGR, CR, or progress notices.
2. **Check the exact target stream.** Bash `-t 1` for stdout, `-t 2` for stderr; PowerShell inspects the appropriate Console/host stream.
3. **Provide a colorless fallback.** Emit plain text when `TERM=dumb`, `NO_COLOR`, or no TTY exists.
4. **Support explicit user color flags.** E.g., `--color=auto/always/never`, with documented precedence.
5. **Never emit animations into CI logs.** When redirected, emit labeled line updates instead of CR/EL.
6. **Reset styling after every segment.** Never let color, underline, or reverse attributes bleed into prompts or adjacent records.
7. **Avoid screen-disrupting sequences** like screen clear, alternate screen, and cursor hiding unless clearly building a TUI.
8. **Query capabilities rather than guessing** when portability matters; `TERM`/`tput` still require fallbacks.
9. **Do not treat `COLUMNS` as absolute truth.** Query the actual terminal/host and validate numbers.
10. **Design narrow layouts.** Use vertical records or fewer columns so auto-wrapping does not break field relationships.
11. **Distinguish UTF-8 bytes, code points, graphemes, and display cells.**
12. **Never slice strings at arbitrary byte offsets.** Preserve Unicode code points/graphemes and ANSI resets.
13. **Never align Unicode tables solely with `strlen`/`wc -m`.** Use dedicated display-width libraries.
14. **Never print untrusted input with raw control codes.** Escape CR/ESC/OSC and consider bidi controls.
15. **Never treat regex stripping `ESC[...m` as complete terminal sanitization.**
16. **Never rely solely on color to convey errors.** Always pair with clear text labels and messages.
17. **Never turn a missing terminal into a business failure.** CI runs must succeed when UI is unnecessary.
18. **Guard PowerShell versions.** `$PSStyle` requires 7.2+, and `RawUI` is absent in some hosts.
19. **Keep PowerShell output objects clean.** `Write-Host` and `Write-Progress` are presentation tools, not data pipeline replacements.
20. **Test 40/80/120 columns, narrow/resize transitions, light/dark themes, and Unicode.**
21. **Test redirection, pipes, SSH, containers, and CI.** Output must never corrupt parsers or logs.
22. **Clean up terminal state on exit.** Restore cursor and screen modes when leaving a TUI, while acknowledging forced-kill limits.

## 52. Self-check questions

1. Are the shell and terminal emulator the same program?
2. When a command runs inside a terminal, is its stdout guaranteed to be a TTY?
3. Why shouldn't ANSI SGR sequences be embedded inside JSON data?
4. What is byte `0x1B`, and how does it differ from the text string `\033`?
5. What do `ESC[31m` and `ESC[0m` mean?
6. Why is `printf` usually more reliable than `echo -e` when emitting ESC?
7. How do 8-color, 256-color, and true-color modes differ in SGR parameters?
8. How do `ESC[39m` and `ESC[0m` differ in reset scope?
9. How do CR and LF differ when rendering progress updates?
10. Why can a shorter updated progress line leave leftover characters?
11. Do tabs and backspaces guarantee accurate Unicode column alignment?
12. What do `[[ -t 1 ]]` and `[[ -t 2 ]]` test?
13. When `NO_COLOR=1` is set, does every program automatically turn off colors?
14. Why doesn't `TERM=xterm-256color` prove the real terminal supports 256 colors?
15. Which two aspects do `tput cols` and `tput colors` query?
16. Over PTY-less SSH and in CI logs, which UI format should you choose?
17. Does `COLUMNS=120` resize the actual window?
18. Why can a character like `中` occupy two display cells?
19. How does a grapheme cluster differ from a Unicode code point?
20. Why can't ZWJ emoji be aligned accurately using code point counts alone?
21. Does the byte length of an ANSI-styled string reflect its display width?
22. When truncating a colored string, why must you emit a reset sequence?
23. What does `SIGWINCH` normally signal?
24. Does `$Host.UI.RawUI.WindowSize.Width` always exist in PowerShell?
25. Starting from which PowerShell version is `$PSStyle` generally available?
26. How do `Write-Host` and `Write-Output` differ for pipeline consumers?
27. Is `Write-Progress` business data on the success stream?
28. Why shouldn't `Format-Table` precede JSON serialization?
29. What can OSC sequences do beyond coloring text?
30. Why isn't stripping `ESC[...m` a complete terminal sanitizer?
31. Name one mechanism to prevent raw ESC injection in Bash and one in PowerShell.
32. Why does a UI still need `[ERROR]` labels even when printed in red?
33. When a TUI hides the cursor, what must it do on normal exit paths?
34. Describe minimal test cases for a 40-column terminal, file redirection, and emoji data.

**Hints:** (1) no; (2) no, stdout can be redirected; (3) breaks schema; (4) ESC is a byte while `\033` can be unparsed literal text; (5) red and reset; (6) explicit, consistent formatting; (7) 30–37, 38;5;n, 38;2;R;G;B; (8) foreground-only vs. full reset; (9) return to line start vs. new line; (10) CR does not erase trailing chars; (11) no; (12) stdout and stderr respectively; (13) no; (14) variable may be wrong; (15) width and palette capability; (16) plain text / line-by-line logs; (17) no; (18) East Asian wide; (19) a grapheme can span multiple code points; (20) contains ZWJ/variation/modifiers; (21) no; (22) prevent style bleed; (23) terminal resize; (24) no; (25) from 7.2; (26) data objects vs. host UI; (27) no; (28) formatted records differ from objects; (29) title/hyperlink/clipboard per terminal; (30) CSI/OSC/CR and other controls remain; (31) `printf %q` or JSON-escaped view plus control/Unicode sanitization; (32) color alone fails accessibility and plain logs; (33) restore cursor/screen modes; (34) check widths, fallbacks, no-color/pipes, and display cells.

**Takeaway:** A terminal is an **interpreting environment**, not simply a passive receiver of plain text. SGR colors and CSI/OSC sequences belong to the display layer; width is measured in **display cells**, not bytes; Bash and PowerShell expose different capabilities and host models. A reliable CLI separates data from UI, honors TTY state and colorless modes, sanitizes control sequences, handles Unicode properly, and adapts to resizes with fallbacks so it keeps working cleanly across CI, pipelines, and narrow terminals.