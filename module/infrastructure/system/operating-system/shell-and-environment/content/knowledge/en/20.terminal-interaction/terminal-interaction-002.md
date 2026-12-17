# Line Mode and Character Mode Input

When a script asks `Username:`, you usually type an entire line and press **Enter**. But if a program needs to react immediately when you press `q` to quit, arrow keys to navigate, or a button in a terminal UI, waiting for Enter produces the wrong experience. This difference relates to **line-oriented input mode (canonical/line mode)** and **character-oriented input mode (noncanonical/character-oriented mode)**, as well as how shells and operating systems receive data from the terminal.

Within the **Terminal Interaction** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson explains how a terminal delivers bytes/characters to a process, how Bash reads lines or immediate keystrokes, how PowerShell uses `Read-Host` or `[Console]::ReadKey()`, and why identical programs can behave differently across interactive terminals, IDEs, SSH, WSL, CI/CD, and redirected stdin.

Learning objectives:

- Distinguish **edited input lines** from **bytes delivered immediately as input arrives**, without confusing them with individual physical key presses.
- Understand the role of the **line discipline**, `ICANON`, `ECHO`, `ISIG`, and `VMIN`/`VTIME` parameters on POSIX terminals.
- Use Bash `read -r`, `IFS= read -r`, `read -n`, `read -N`, `read -s`, `read -t`, and `stty` in the right context.
- Distinguish **stdin** from the **controlling terminal** and handle pipes, EOF, and missing TTYs.
- Know how to restore terminal modes after exiting, interruption, or errors to avoid leaving a terminal without echo.
- Distinguish noncanonical mode from **raw mode** and navigation-key escape sequences.
- Write host-appropriate PowerShell interaction and recognize the limitations of `Read-Host`, `ReadKey`, encoding, and redirection.
- Design CLIs with both interactive and non-interactive modes, prioritizing safety in automation and testing.

## 1. Which layers does a key press pass through?

Character input is not simply reading data from a file. In an interactive terminal, there are multiple processing layers:

```text
Keyboard / terminal emulator
        |
        v
Key -> byte or escape sequence via terminal/PTY
        |
        v
Operating system line discipline (Unix TTY/PTY)
    - canonical input?
    - echo?
    - signal processing?
        |
        v
stdin / file descriptor / program console API
        |
        v
Input library or read / Read-Host / ReadKey command
        |
        v
Application logic: wait for a full line or react immediately?
```

For POSIX terminals, **canonical mode** typically buffers and edits input into **lines** before handing it to the process. **Noncanonical mode** removes the requirement to complete a line; the process can receive data earlier according to configured thresholds and timeouts.

Not all of these layers exist identically on Windows. PowerShell can run in Windows Console/ConPTY, Windows Terminal, VS Code, SSH, or other hosts. Therefore, you must separate the **application's intended semantics** from the **APIs actually provided by the platform**.

## 2. Canonical mode: the user composes a line before sending

In a typical Unix terminal configuration, canonical mode works as follows:

1. The user types `Linh` and can delete characters with Backspace.
2. The terminal/line discipline handles certain editing keys and echo depending on settings.
3. When the user presses Enter, the **complete line** becomes readable by the program through stdin.
4. The read operation sees a line with a conventional line terminator, rather than separate physical key events.

Bash example:

```bash
#!/usr/bin/env bash

printf 'Enter name then press Enter: ' >&2
IFS= read -r name
status=$?

if (( status != 0 )); then
    printf 'Did not receive a complete line\n' >&2
    exit 1
fi

printf 'Hello, <%s>\n' "$name"
```

Here `read` waits for a line from **stdin**; it does not inherently read from the keyboard. If stdin is a file or pipe, data comes from there.

Keys like Backspace, Ctrl+U, or Ctrl+D behave differently depending on the line discipline configuration and library/host. Never assume every terminal on every OS applies the exact same editing key table.

## 3. Line input mode is not synonymous with the `read` command

**Line mode** describes how the terminal supplies data. **`read`** is a Bash builtin that reads from a file descriptor into variables. The two are related, not identical.

For example, `read` can be used without any terminal:

```bash
printf 'alpha\nbeta\n' |
while IFS= read -r line; do
    printf 'Read: <%s>\n' "$line"
done
```

Output:

```text
Read: <alpha>
Read: <beta>
```

This is data from a **pipe**, with no Enter key pressed during execution. Similarly, `read` from a file waits for a line-ending character or EOF per read rules, not a user action.

An interactive prompt should clearly define **which input sources are permitted**: pipeline stdin, the controlling terminal, or an already-provided CLI argument. Simply printing a prompt on screen does not redirect `read` to the keyboard.

## 4. Bash `IFS= read -r`: preserving line contents

The Bash idiom:

```bash
IFS= read -r line
```

is useful when you want to preserve line contents:

- `IFS=` temporarily sets `IFS` to empty for the `read` command, preventing leading/trailing whitespace trimming under default word-splitting rules.
- `-r` tells Bash not to treat backslashes as escape characters in `read`.
- `line` is the variable receiving the content; the trailing newline used to terminate the line is normally excluded from the variable.

Try:

```bash
printf '  C:\\Temp\\work  \n' |
while IFS= read -r line; do
    printf 'Preserved: <%s>\n' "$line"
done
```

Omitting `-r` can cause backslashes to act as escapes or line continuations in certain cases. For **textual input data**, default to `read -r` unless you explicitly want backslash processing.

`read` remains a **text-reading** tool: Bash variables cannot hold NUL bytes, and arbitrary binary data requires appropriate byte/format-reading tools.

## 5. EOF, last lines without a newline, and Ctrl+D

In a canonical Unix terminal, Ctrl+D is typically configured as the special character signaling end-of-input/EOF; exact behavior also depends on whether the user has already typed characters into the current line.

In a file or pipe, EOF occurs when no data remains. A plain line-reading loop:

```bash
while IFS= read -r line; do
    printf '<%s>\n' "$line"
done < input.txt
```

can skip a **final line that has content but does not end with a newline**, because `read` may return nonzero status upon hitting EOF after receiving that data.

A common Bash/POSIX pattern to handle the final line as well:

```bash
while IFS= read -r line || [[ -n $line ]]; do
    printf '<%s>\n' "$line"
done < input.txt
```

`[[ ... ]]` is Bash syntax. In POSIX `sh`, replace the test with `[ -n "$line" ]`; pay attention to `read` behavior and variable state at EOF in the target shell.

**Do not confuse EOF with a newline.** A newline terminates a line record; EOF indicates the data source has no more bytes. Ctrl+D does not necessarily send a `^D` character into the string received by the application, especially when handled by the line discipline.

## 6. `-t 0` and `[ -t 0 ]`: is stdin a terminal?

Bash provides the test:

```bash
if [[ -t 0 ]]; then
    printf 'stdin is connected to a terminal\n' >&2
else
    printf 'stdin is not a terminal\n' >&2
fi
```

`0` is the stdin file descriptor. This test **does not mean data is already available to read**; it only indicates whether stdin is connected to a terminal device.

In POSIX `sh`, many environments support `[ -t 0 ]` via `test`, though actual availability/options should be verified if targeting ultra-minimal systems.

Comparison example:

```bash
# Interactive terminal (when stdin is genuinely a TTY):
bash ./ask-name.sh

# Piped into stdin:
printf 'Linh\n' | bash ./ask-name.sh

# File redirection:
bash ./ask-name.sh < names.txt
```

In the last two cases, `read` still receives content, but **not from the keyboard**. This is an important design factor for tools that operate both interactively and automatically.

## 7. Noncanonical mode: input without waiting for Enter

On a POSIX TTY, when the `ICANON` flag is turned off, input **no longer has to wait for a full line** before being delivered to the program. This mode is suitable when a menu needs immediate `y`/`n` input, when handling arrow keys, or in full-screen applications.

However, **character mode does not mean one keystroke = one byte**. A Unicode character may span multiple UTF-8 bytes; arrow keys may emit escape sequences; a single read call can also return multiple bytes. A terminal produces a **byte stream**, not cross-platform KeyDown/KeyUp objects.

| Behavior | Canonical | Noncanonical |
| --- | --- | --- |
| Requires completing a line to supply input? | Usually yes | No |
| Line editing by line discipline? | Usually yes | Not via canonical editing |
| Can read bytes before Enter? | Not via normal canonical reads | Yes |
| Guarantees one byte equals one key? | No | No |
| Echo/signal generation is a separate setting? | Yes | Yes |

## 8. `ICANON`, `ECHO`, and `ISIG` are three separate settings

In a POSIX terminal:

- **`ICANON`** controls line buffering and line-oriented input editing.
- **`ECHO`** controls whether the terminal automatically displays typed characters.
- **`ISIG`** controls handling of special characters that can generate signals such as `SIGINT`.

Disabling `ICANON` **does not automatically disable `ECHO` or `ISIG`**. You can read characters immediately while still seeing echo, or Ctrl+C can still send a signal.

Conversely, reading a line **without echo** is suitable for secret input without needing to disable canonical input. Three distinct needs:

1. Enter a whole line and allow editing.
2. Enter a whole line without showing sensitive content.
3. Receive input before Enter is pressed.

Do not lump all three together as "raw mode".

## 9. Inspecting the terminal with `stty` before modifying it

On Unix-like systems, `stty` typically inspects/changes settings of the terminal connected to **stdin**:

```bash
stty -a
```

You may see `icanon`/`-icanon`, `echo`/`-echo`, `isig`/`-isig`, and `min`/`time` fields. The exact output format varies across Linux, macOS/BSD, and TTY drivers.

Saving a restorable state:

```bash
old_settings=$(stty -g) || exit 1
printf 'Saved terminal configuration\n' >&2
```

`stty -g` outputs a representation of the terminal state that can be reused within the same environment. If stdin is a pipe or file, `stty -g` typically errors because **there is no terminal**. Check `[[ -t 0 ]]` before applying it.

**Important:** `stty` modifies the live terminal state; if a script exits without restoring it, subsequent commands in the interactive session may be affected.

## 10. What does `stty -icanon min 1 time 0` mean?

On a POSIX TTY, an immediate-input configuration:

```bash
stty -icanon min 1 time 0
```

- `-icanon`: disables waiting for a full line.
- `min 1`: sets the threshold related to the minimum number of bytes needed for a noncanonical read.
- `time 0`: sets the timer to 0; `VTIME` is normally measured in **tenths of a second**.

When `VMIN=1` and `VTIME=0`, reading from the TTY usually blocks until at least one byte is available. A single syscall can return **multiple bytes**; there is no rule that one read corresponds to one keystroke.

**Never run `stty -icanon` and leave the terminal session in that state.** Save the previous state and ensure a restoration mechanism runs even if a function fails or the user cancels.

## 11. `VMIN` and `VTIME`: read rules are not an application-wide timer

In noncanonical mode, POSIX describes typical behaviors:

| `VMIN` | `VTIME` | Typical read behavior |
| ---: | ---: | --- |
| `0` | `0` | Non-blocking; returns available bytes or zero bytes |
| `0` | Greater than 0 | Waits for incoming bytes up to the timeout, then may return 0 bytes |
| Greater than 0 | `0` | Waits until the byte threshold for the call is satisfied |
| Greater than 0 | Greater than 0 | Inter-byte timer after the first byte, per driver rules |

`VTIME` is not an overall deadline clock for a workflow; it governs noncanonical terminal read mechanics. If an application needs strict overall time limits, use `select`/`poll` or an event loop/timeout API with a clear contract.

## 12. Bash `read -n 1`: receiving input before Enter

Bash supports a **non-POSIX** option:

```bash
#!/usr/bin/env bash

if [[ ! -t 0 ]]; then
    printf 'ERROR: stdin is not a TTY\n' >&2
    exit 2
fi

printf 'Press y/n (no Enter needed): ' >&2
if IFS= read -r -n 1 answer; then
    printf '\n' >&2
    case $answer in
        y|Y) printf 'Approved\n' ;;
        n|N) printf 'Declined\n' ;;
        *) printf 'Unsupported key: <%s>\n' "$answer" >&2 ;;
    esac
else
    printf '\nNo valid key received\n' >&2
    exit 1
fi
```

When stdin is a terminal, Bash `read -n 1` can receive input before Enter thanks to how Bash manages input during the read. **You do not need to call `stty -icanon` manually** just to implement this example.

Note: `-n` is a Bash option, not a POSIX `read` option. Reading Unicode characters, escape sequences, or special keys requires additional checks; `read` is not a full key-event API.

## 13. How does `read -n` differ from `read -N`?

In Bash, the two flags have different goals:

- `read -n N` can return after receiving **at most N characters**, or earlier at a delimiter/end-of-input per `read` rules.
- `read -N N` aims to read **exactly N characters** per Bash semantics (barring EOF or timeout); delimiters do not make it finish early the way `-n` does.

Example when reading input containing a newline:

```bash
printf 'ab\ncd' | {
    IFS= read -r -n 4 a
    printf 'read -n 4: <%s>\n' "$a"
}

printf 'ab\ncd' | {
    IFS= read -r -N 4 b
    printf 'read -N 4: <%s>\n' "$b"
}
```

`-N 4` can place the **newline** into the variable under appropriate conditions, whereas `-n 4` is not designed to force reading past the delimiter like that. Each pipeline runs in its own context; do not rely on variables `a`/`b` outside the braces to infer results.

**Reading characters is not reading bytes:** when working with UTF-8, a visible character can consist of multiple code points/bytes. Cases such as combining marks or complex emoji require an appropriate Unicode parser/library.

## 14. Bash `read -s`: hiding typed input

When a value should not appear on the terminal, Bash offers `-s` (*silent*):

```bash
#!/usr/bin/env bash

if [[ ! -t 0 ]]; then
    printf 'ERROR: refusing to prompt for secret when stdin is not a TTY\n' >&2
    exit 2
fi

if IFS= read -r -s -p 'Enter test code: ' secret; then
    printf '\nReceived %d characters (value not printed)\n' "${#secret}"
else
    printf '\nFailed to read input\n' >&2
    exit 1
fi

unset secret
```

In this example, `-s` prevents Bash from displaying typed characters **when reading from a terminal**; the program still normally waits for Enter, because `-s` does not imply `-n` or raw mode.

`-p` displays a prompt in appropriate interactive cases; Bash's `read` prompt is typically sent to stderr. The string is stored in a shell variable and **does not automatically become encrypted secret memory**. Do not print the value to stdout/stderr, do not enable `set -x` tracing, and do not pass secrets via CLI arguments if a safer secret-passing API exists.

In real applications, use dedicated password prompts, secret managers, or library APIs. Do not treat `unset` as guaranteed proof that sensitive content has been wiped from every memory region.

## 15. Combining `-n 1` with `-s` for a single-key menu

When you want a menu that takes a single choice **without echoing the key**:

```bash
#!/usr/bin/env bash

[[ -t 0 ]] || {
    printf 'ERROR: run this mode only on a terminal\n' >&2
    exit 2
}

printf 'Press [y] to accept or [n] to cancel: ' >&2
if IFS= read -r -s -n 1 choice; then
    printf '\n' >&2
    case $choice in
        y|Y) printf 'accepted\n' ;;
        n|N) printf 'cancelled\n' ;;
        *) printf 'unknown choice\n' >&2; exit 2 ;;
    esac
else
    printf '\nCancelled or no key received\n' >&2
    exit 1
fi
```

This is a **UI control choice**, not a user authentication mechanism. Distinguish `choice=''` caused by EOF/timeout/signal from valid keystrokes, and ensure dangerous actions do not proceed if input is ambiguous.

For menus with many options, navigation, and special keys, use a TUI library instead of chaining multiple `read -n 1` calls without managing terminal state.

## 16. Bash `read -t`: avoiding infinite waits for input

In interactive scripts, sometimes the user does not respond. Bash supports a timeout:

```bash
#!/usr/bin/env bash

[[ -t 0 ]] || {
    printf 'ERROR: stdin is not interactive\n' >&2
    exit 2
}

printf 'Enter confirmation code within 5 seconds: ' >&2
if IFS= read -r -t 5 answer; then
    printf 'Received: <%s>\n' "$answer"
else
    status=$?
    printf '\nNo complete line received (code %s)\n' "$status" >&2
    exit 1
fi
```

`-t` is a **Bash option**, not part of POSIX `read`. On timeout, Bash may return a nonzero status (per Bash documentation, timeout status is typically greater than 128). However, a nonzero status can also come from EOF or other interruptions; do not rely solely on a single number to deduce the cause across all platforms.

`read -t` is not an application-wide deadline: with regular file input or complex interactions it can behave differently; verify the input source and target Bash version conditions.

For confirming dangerous actions, **timeout = cancel by default**; never assume no response means `yes`.

## 17. Noncanonical is not raw mode yet

Raw mode typically means disabling **multiple** terminal processing features, not just `ICANON`. For instance, `stty raw` implementations on common systems may turn off certain signal processing, echo, newline translation, special characters, or input/output flags.

Comparison:

| Goal | Approach |
| --- | --- |
| Read a line and allow editing | Keep canonical mode |
| Read a single character before Enter | Use `read -n 1` or managed noncanonical mode |
| Suppress echo when reading a line | `read -s` or secret-input API |
| Full handling of bytes and navigation keys | TUI/console library, controlled raw mode |

**Avoid `stty raw` in scripts that only need a `y/n` choice**: you would have to manually handle behaviors that were disabled, such as Ctrl+C, newlines, echo, and escape sequences. If the app fails to restore state properly, the terminal may become hard to use.

Do not assume raw mode disables every layer of terminal emulator processing: some shortcuts are intercepted by the terminal/OS before bytes ever reach the application.

## 18. Bash pattern for managing `stty` with `trap EXIT`

The following example is for a **real Unix terminal only** and uses a single ASCII character for illustration:

```bash
#!/usr/bin/env bash

if [[ ! -t 0 ]]; then
    printf 'ERROR: stdin must be a TTY\n' >&2
    exit 2
fi

saved_tty=$(stty -g) || exit 1
restore_tty() {
    local status=$?
    trap - EXIT
    stty "$saved_tty" || printf 'WARNING: failed to restore TTY\n' >&2
    return "$status"
}

trap restore_tty EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

stty -icanon -echo min 1 time 0 || exit 1
printf 'Press an ASCII key to continue: ' >&2

if IFS= read -r -N 1 key; then
    printf '\nYou selected: <%s>\n' "$key"
else
    printf '\nNo input received\n' >&2
    exit 1
fi
```

Workflow:

1. **Check TTY first**, so you do not alter settings of a pipe or file.
2. **Save the previous state** with `stty -g`.
3. Register `trap EXIT` before switching to noncanonical mode.
4. On normal exit or caught errors, restore terminal state.
5. Check `read`'s exit status; never assume input is always received.

This pattern keeps `ISIG` at its original setting, so signal characters like Ctrl+C retain terminal signal handling. It **cannot run cleanup on `SIGKILL`, power loss, or termination outside trap handling**. If the restore command fails, the application must log a warning; in the terminal, the user may need to run `stty sane` to restore common settings.

Note that `stty sane` **does not promise to restore every custom prior setting**. Thus, when a saved snapshot is available, restoring via `stty "$saved_tty"` is the proper approach, while `stty sane` is only a fallback when no snapshot exists.

## 19. stdin vs. controlling terminal `/dev/tty`

A program may receive primary data via **stdin** while still wanting to ask an operator via the **controlling terminal**:

```bash
cat data.txt | some_command
```

If `some_command` calls `read` from stdin, it reads **data from the pipe**, not from the user. That can drop part of the data or cause the program to misinterpret it.

On Unix-like systems, when a process has a controlling terminal, `/dev/tty` typically provides a path to access that terminal **independently of stdin**:

```bash
#!/usr/bin/env bash

if [[ ! -r /dev/tty ]]; then
    printf 'ERROR: no terminal available to ask confirmation\n' >&2
    exit 2
fi

printf 'Press Enter to continue: ' > /dev/tty
IFS= read -r reply < /dev/tty || {
    printf 'No confirmation received\n' >&2
    exit 1
}
```

`/dev/tty` is not guaranteed to be openable: CI, daemons, containers without a PTY, or SSH without TTY allocation may **lack a controlling terminal**.

**Do not use `/dev/tty` as a workaround to bypass non-interactive CI requirements.** If a tool can run automatically, support CLI options or explicit input mechanisms instead of secretly opening prompts.

## 20. Reading from a TTY via a dedicated file descriptor

When stdin is a pipe but a controlling terminal still exists, Bash can open a dedicated file descriptor for interaction:

```bash
#!/usr/bin/env bash

# Run only when a controlling TTY is definitely available.
exec 3<>/dev/tty || exit 2

printf 'Press y/n at the terminal: ' >&3
if IFS= read -r -n 1 -u 3 key; then
    printf '\n' >&3
    case $key in
        y|Y) printf 'accepted\n' ;;
        n|N) printf 'cancelled\n' ;;
        *) printf 'invalid choice\n' >&2; exit 2 ;;
    esac
else
    printf '\nNo key received\n' >&3
    exit 1
fi

exec 3>&-
```

`exec 3<>/dev/tty` opens descriptor `3` for reading and writing, and `read -u 3` reads from that descriptor. This **does not consume stdin data** intended for the main pipeline.

Limitations:

- `-u` is a Bash option, not part of POSIX `read`.
- If the script exits early, the OS closes the descriptor when the process ends, but inside a sourced function in the current shell you may need explicit **descriptor cleanup**.
- The terminal may echo input; if silent/single-key mode is needed, configure and restore settings **on the right descriptor**, not the stdin pipe.
- Failing to open `/dev/tty` is normal in automated environments; the script must have a fallback or error policy.

If stdin carries machine-readable data, keep **stdout for results**, and put prompts/diagnostics on stderr or directly on the terminal. Never write interactive questions to stdout if downstream parses JSON/CSV.

## 21. Arrow keys are not simple single characters

Many xterm-compatible terminals encode arrow keys as escape sequences. Common examples:

| Key | Example byte sequence in some terminals |
| --- | --- |
| Up | `ESC [ A` |
| Down | `ESC [ B` |
| Right | `ESC [ C` |
| Left | `ESC [ D` |

The `ESC` byte has hexadecimal value `1b`. These sequences are **only common examples**, not a contract across all terminals, keyboard layouts, or application modes.

If you call `read -n 1`, the first read may receive only **ESC**. The `[` and `A` bytes may arrive later; an "Up key" event is not automatically assembled into an object.

There is also ambiguity: pressing the physical Esc key itself sends an ESC byte, identical to the first byte of an escape sequence. Terminal applications that support special keys typically need a **state machine, inter-byte timeouts, awareness of terminal capabilities**, and handling for sequences whose lengths vary by environment.

**Do not hand-roll an arrow-key parser assuming every machine sends exactly three bytes.** For larger menus, use `ncurses`/`curses` or an appropriate TUI library that handles terminal abstraction and cleanup.

## 22. Unicode, bytes, code points, and visible characters

Suppose the user types `é`. It can be represented as:

- One precomposed Unicode code point `U+00E9`, UTF-8 encoded into multiple bytes.
- Two code points: `e` plus combining acute accent `U+0301`.

Both representations can **look virtually identical** while differing in counts and comparisons. Emoji can also consist of multiple code points joined into one grapheme cluster.

Therefore:

| Unit | Example meaning |
| --- | --- |
| Byte | Data unit transmitted over terminal/PTY |
| Unicode code point | Abstract character unit such as `U+00E9` |
| Grapheme cluster | One user-perceived character, possibly spanning multiple code points |
| Key event | Hardware/OS action that may not map 1:1 to a character |

Reading "1 character" in an API does not necessarily mean "1 grapheme" or "1 key press". If an application requires multilingual text input, IME support, or emoji handling, prefer an **appropriate UI library** instead of manual byte-by-byte processing.

Shell encoding and locale rules also affect how characters are handled; verify the target environment, especially over SSH or in containers without a configured UTF-8 locale.

## 23. PowerShell `Read-Host`: line input via the host interface

In PowerShell:

```powershell
$name = Read-Host -Prompt 'Enter name'
Write-Output "Hello, <$name>"
```

`Read-Host` is a **cmdlet that communicates with the PowerShell host**, not a detail-for-detail equivalent of Bash `read` or POSIX `termios`. In an interactive terminal, the user typically types a line and presses Enter, though behavior still depends on the actual host.

`Read-Host` can be unavailable or cause a script to wait indefinitely when run in CI, a service, a background job, or a host that does not support prompts. For automation tools, CLI parameters and configuration are the **primary** input sources; prompt interactively only when a human operator is actually present.

## 24. PowerShell `[Console]::ReadKey()` reads a key without waiting for Enter

The .NET `[Console]::ReadKey()` API reads a single key directly in a supported console:

```powershell
if ([Console]::IsInputRedirected) {
    throw 'Console input is redirected; cannot prompt for a key'
}

Write-Host -NoNewline 'Press y or n: '
try {
    $key = [Console]::ReadKey($true)
}
catch [System.InvalidOperationException] {
    throw 'Host does not support Console.ReadKey'
}
Write-Host ''

switch ($key.Key) {
    ([ConsoleKey]::Y) { Write-Output 'accepted' }
    ([ConsoleKey]::N) { Write-Output 'cancelled' }
    default { throw 'Unsupported key' }
}
```

`ReadKey($true)` requests **no echo** of the key. The result is a `ConsoleKeyInfo` object with `Key`, `KeyChar`, and modifiers, unlike a line-oriented text string.

Limitations:

- When input is redirected or the host lacks a compatible console, `ReadKey` can throw an exception.
- `IsInputRedirected` is helpful but **does not guarantee ReadKey will succeed**; always handle exceptions.
- PowerShell ISE, remoting, notebooks, and some embedded terminals may not support console APIs as expected.
- For navigation keys, `Key` is usually more useful than `KeyChar`; with Unicode/IME, a single `ReadKey` call is not guaranteed to be a complete grapheme.

**Never let CI wait on `ReadKey`**; all automated choices should be supplied via parameters or configuration.

## 25. `[Console]::KeyAvailable` only observes current status

`[Console]::KeyAvailable` indicates whether a key press is currently queued in the console:

```powershell
try {
    if ([Console]::KeyAvailable) {
        $key = [Console]::ReadKey($true)
        Write-Output "Key: $($key.Key)"
    }
    else {
        Write-Output 'No key yet'
    }
}
catch [System.InvalidOperationException] {
    Write-Error 'Host has no console to check for keys'
}
```

This is **not a general timeout mechanism**. A busy loop `while (-not [Console]::KeyAvailable) { }` will spin continuously and consume CPU; use sleep intervals, a deadline, or an event API.

`KeyAvailable=$false` only means **no key is queued at that instant**, not that the user declined. Hosts without a console can throw an exception instead of returning false.

## 26. PowerShell `$Host.UI.RawUI.ReadKey()` differs from the Console API

PowerShell also has an API to read key events via the **host UI**:

```powershell
try {
    $keyInfo = $Host.UI.RawUI.ReadKey('NoEcho,IncludeKeyDown')
    Write-Output "VirtualKeyCode: $($keyInfo.VirtualKeyCode)"
}
catch {
    Write-Warning 'Host does not support reading keys via RawUI'
}
```

`RawUI` is an abstraction implemented by the **PowerShell host**. One host may support it while another may not implement it or handle it differently.

Do not assume `RawUI.ReadKey()` and `Console.ReadKey()` return the same result types or identical key details. For programs running across multiple hosts, check capabilities first, provide a fallback, and consider an appropriate UI library.

## 27. PowerShell: reading secrets is not toggling `ICANON`

In PowerShell:

```powershell
$secret = Read-Host -Prompt 'Enter secret' -AsSecureString
try {
    Write-Output 'Received input via host interface'
}
finally {
    $secret = $null
}
```

`-AsSecureString` asks the host to collect input as a `SecureString`, usually without showing typed characters. This is **completely different** from toggling POSIX `ICANON`.

`SecureString` has protection limitations and varies across runtimes/platforms; do not treat it as an impenetrable secret vault. Do not print secrets to stdout/stderr, do not convert them to plaintext strings for logging, and do not pass them via command-line arguments if safer mechanisms exist.

In CI, prefer a secret manager or runner-provided secret variables. Even an un-echoed prompt can still leak through tracing, memory dumps, or mishandled code.

## 28. PowerShell is not synonymous with Windows Console

PowerShell 7+ runs on Windows, Linux, and macOS; Windows PowerShell 5.1 is primarily on Windows. However, the **PowerShell host**, **terminal emulator**, and **OS console API** are distinct components.

| Environment | What to watch for |
| --- | --- |
| Windows Terminal running `pwsh` | Usually has an interactive console; still test key combos and Unicode |
| Integrated IDE terminal | May use PTY/ConPTY; host and console APIs have differences |
| SSH with PTY allocated | May have a remote controlling terminal |
| SSH without PTY | Stdin is usually a pipe; do not assume key-input APIs work |
| CI runner or background job | Usually no interactive operator; avoid prompts |
| PowerShell ISE or custom host | Certain console/RawUI APIs have limitations |
| WSL | Linux programs use POSIX TTY/PTY, not the Win32 console |

**The shell name does not guarantee an input mode.** When single-key mode is needed, verify TTY/host conditions and always provide a non-interactive path or clear error message.

## 29. When to use line mode vs. character mode?

Choose based on the **interaction contract**, not because one feels more modern:

| Problem | Appropriate approach | Reason |
| --- | --- | --- |
| Entering a name, path, or URL | **Line mode** | Users need to edit before Enter |
| Reading parameters from pipe/file | **Conventional line reading** | No human typing; must handle EOF |
| Asking `yes/no` with an explicit action name | Line mode or **single key** with TTY check | Clarity first; never guess choices |
| Entering a secret | Supported hidden-input API | No echo; still requires secret management |
| Arrow-key menus, full-screen UI | TUI/console library | Must handle escapes, Unicode, redraw, resize |
| Automated tasks in CI | **Arguments/config** | Prompts can hang or consume pipeline data |
| Long-running in a service/daemon | Control API or config | No stable controlling terminal |

For example, a script can support two modes:

```text
app --input data.txt --non-interactive
app --input data.txt --confirm
```

This is an **illustrative interface**, not an existing program. The CLI author must clearly define when prompting is allowed and when passed options apply.

## 30. Bash scenario: single-key menu, timeout, and safe default

Suppose a tool needs confirmation for a **simulated** operation without actually deleting files. Create `confirm-demo.bash`:

```bash
#!/usr/bin/env bash
set -u

if (( $# > 1 )); then
    printf 'Usage: %s [--yes]\n' "$0" >&2
    exit 2
fi

if [[ ${1-} == --yes ]]; then
    confirmed='yes'
elif (( $# == 0 )); then
    if [[ ! -t 0 ]]; then
        printf 'ERROR: --yes is required when no terminal is present\n' >&2
        exit 2
    fi

    printf 'Confirm simulated action [y/N], 8 seconds: ' >&2
    if IFS= read -r -s -n 1 -t 8 key; then
        printf '\n' >&2
        case $key in
            y|Y) confirmed='yes' ;;
            *) confirmed='no' ;;
        esac
    else
        printf '\nNo valid confirmation received\n' >&2
        exit 1
    fi
else
    printf 'ERROR: unsupported option: %s\n' "$1" >&2
    exit 2
fi

if [[ $confirmed == yes ]]; then
    printf 'RESULT=approved (demo only)\n'
else
    printf 'RESULT=cancelled (demo only)\n'
    exit 1
fi
```

Rules demonstrated by this example:

- Without a TTY stdin, **do not attempt to wait for a key**; the operator must supply `--yes` explicitly.
- Timeout, EOF, signals, or any key other than `y/Y` **do not authorize the action**.
- The script only prints `RESULT=...` and executes no deletion command; you can test the logic without affecting real data.
- `--yes` is an **application-defined** mechanism. For real dangerous actions, combine it with permissions, scope limits, and organizational policy; a command-line flag alone is not authentication.

Note that `read -t` and `read -n` are Bash features. If a script must run under POSIX `sh` without them, use line-oriented `read -r` or another appropriate tool instead of merely changing the shebang while keeping Bash syntax.

## 31. Scenario where pipeline data is misread as confirmation

Consider a tool that receives records from stdin while also wanting to ask the user:

```bash
printf 'yes\nrecord2\n' | bash ./some-script.sh
```

If `some-script.sh` calls `read answer` from stdin for a question, it may **consume the first data line** `yes` and mistake it for confirmation. This is very dangerous when `yes` authorizes writing or deleting data.

The design should separate:

1. **Stdin** containing data passed from upstream.
2. **CLI arguments** carrying explicit intent.
3. **Controlling terminal** used for prompting only after checking capability and policy.

For a CLI supporting both pipes and interaction, a clear policy is: if stdin is not a TTY, **never read stdin to ask for confirmation**; require `--yes` or switch to the declared non-interactive mode.

Do not rely on stdout showing `Proceed?` as proof that a real human confirmed. The input bytes could have come from a file, network stream, pipe, or another program.

## 32. PowerShell scenario: key confirmation or explicit option

An illustrative PowerShell function:

```powershell
function Confirm-DemoAction {
    param([switch]$Yes)

    if ($Yes.IsPresent) {
        return $true
    }

    if ([Console]::IsInputRedirected) {
        throw 'Cannot prompt for key when input is redirected; provide -Yes'
    }

    Write-Host -NoNewline 'Confirm simulated action [y/N]: '
    try {
        $key = [Console]::ReadKey($true)
    }
    catch [System.InvalidOperationException] {
        throw 'Host does not support key interaction'
    }
    finally {
        Write-Host ''
    }

    return ($key.Key -eq [ConsoleKey]::Y)
}

if (Confirm-DemoAction) {
    Write-Output 'RESULT=approved (demo only)'
}
else {
    Write-Output 'RESULT=cancelled (demo only)'
}
```

This function only simulates a decision. In real implementations, check CLI/host conditions, handle errors in the appropriate scope, and ensure state-changing commands run **only after confirmation is accepted**. Do not read keys directly from a process that does not own a console or from a background PowerShell job.

## 33. Common pitfalls when changing terminal modes

| Symptom | Common cause | Remedy |
| --- | --- | --- |
| Typed commands are invisible | `ECHO` was disabled and never restored | Check TTY; try `stty sane` for recovery |
| Program waits for Enter despite wanting one key | Still in canonical mode or using line-input API | Use `read -n`/console key API or managed noncanonical mode |
| Arrow keys print as `^[[A` | Escape bytes are displayed as text | Terminal-capability parser / TUI library |
| `stty: Inappropriate ioctl for device` | Operating on stdin that is a pipe or file | Check TTY or target `/dev/tty` properly |
| Bash `read -n` fails on `/bin/sh` | Using a Bash-specific feature | Change runtime contract or use POSIX approach |
| PowerShell `ReadKey` throws an error | No compatible console / input redirected | Use CLI args/config and handle exceptions |
| Script hangs in CI | Waiting for a human in a headless environment | Do not prompt; require args or timeout |
| Vietnamese characters truncated or miscounted | Confusing bytes, Unicode code points, and graphemes | Choose proper encoding and Unicode library |
| Esc key misinterpreted as an arrow key | Not distinguishing lone ESC from sequences | State machine and timeout; TUI library |
| Saved `stty -g` but restoration fails | Restoring on a different TTY or trap overwritten | Save and restore **the same terminal**, single cleanup owner |

For a terminal stuck without echo or in a strange input mode, on many Unix systems a user can try:

```bash
stty sane
```

This only attempts to restore **several familiar settings**; it does not preserve custom configurations and cannot fix a program that is still actively changing the TTY. If newlines also stop working normally, the user may need to run recovery from another terminal or open a new session.

## 34. Terminal interaction and accessibility

Single-key interfaces can create barriers for:

- Users relying on assistive tools, screen readers, or custom keyboard setups.
- Users typing through IMEs and alternative language input methods.
- Remote terminals with high latency, dropped connections, or different escape sequences.
- Users who need to edit their response or review input before confirming.
- Automation tools without an input device.

Good design usually provides **at least one alternative**:

1. Clear CLI options and configuration for automation.
2. Line-input mode or prompts with complete instructions.
3. A way to exit/cancel with no side effects and clear status messages.

Do not turn `Esc` or Ctrl+C into an **approve** choice. On input errors, the safe default should be **cancel**. For tools requiring multilingual input, do not apply single-key APIs where users need to enter longer answers.

## 35. Debugging workflow for "key presses are not received"

Proceed in order:

1. **Identify the runtime:** Bash, POSIX `sh`, `pwsh` 7+, Windows PowerShell 5.1, or another language?
2. **Identify the input source:** is stdin actually a TTY, file, pipe, socket, or `/dev/tty` descriptor?
3. **Identify the read mechanism:** line `read`, `read -n`, noncanonical `stty`, `Read-Host`, or `Console.ReadKey`?
4. **Check echo and signals:** does the terminal have `ECHO` and `ISIG` enabled? Is Ctrl+C generating a signal or arriving as a byte?
5. **Check state restoration:** was `stty -g` saved before changes and restored on the right terminal?
6. **Check EOF and timeouts:** did input end? Did `read` return nonzero? Does the script fall back safely?
7. **Check escapes/Unicode:** does one key produce multiple bytes or multiple code points? Is an IME or SSH over another terminal involved?
8. **Check the PowerShell host:** do `[Console]::IsInputRedirected`, `RawUI`, and `ReadKey` actually work here?
9. **Check output streams:** are prompts on stderr/host and data on stdout? Is anything polluting pipeline JSON/CSV?
10. **Check CI/IDE:** are PTY, CWD, locale, encoding, and `/dev/tty` permissions the same as in your local test terminal?
11. **Check side effects:** when cancelled, did no write/delete command run due to an invalid answer?
12. **Check security:** are tracing/logs exposing secrets? Do secrets pass through argv or stdout?

When inspecting input bytes, use **non-sensitive** test data and byte-inspection tools like `od`/`xxd` where available, rather than dumping real passwords or private data into logs.

## 36. Design principles for safe interactive CLIs

A CLI serving both humans and scripts should have a **clear contract**:

- **Prompts are not the only input source:** allow passing arguments/configuration for non-interactive execution.
- **Do not misread pipelines:** if stdin is data, never use it as an unintended source of confirmation.
- **Never auto-approve on timeout/EOF/error:** the safe choice is to cancel or return an error.
- **Support mixed workflows:** options like `--non-interactive`, `--yes`, or equivalents must have concrete semantics rather than vague flags.
- **Keep stdout clean:** send prompts/progress to stderr or host UI, while JSON/CSV goes to stdout per schema.
- **Restore the TTY:** if changing `stty`, save state and restore via cleanup; avoid `stty raw` when unnecessary.
- **Check permissions independently:** a user pressing `y` does not prove they are authorized or permitted to perform the change.
- **Do not generalize from a single run:** test on a terminal, pipe, IDE, SSH, CI, and target OS/runtime.

A slick key-driven menu that hangs CI or leaves a terminal without echo is an incomplete interface design.

## 37. Practice exercises

**Exercise 1 — Line input.** Write a Bash script that asks for a name with `IFS= read -r name`. Test entering a name with spaces, `\` characters, and Vietnamese characters; explain why `IFS=` and `-r` are important.

**Exercise 2 — Data source.** Run a line-reading script interactively and with `printf 'Linh\n' | bash ./script.sh`. Where did `read` obtain its data in each run?

**Exercise 3 — EOF.** Create a test file with two lines where the final line lacks a trailing newline. Compare `while IFS= read -r line` against `while IFS= read -r line || [[ -n $line ]]`.

**Exercise 4 — TTY.** Use `[[ -t 0 ]]` to print `TTY` or `PIPE/FILE` to stderr. Test when run from a terminal and when stdin is redirected. Why doesn't `-t 0` guarantee the user is about to type input?

**Exercise 5 — From line to key.** Write a Bash script using `read -r -n 1 key` to react to `y/n` without waiting for Enter. Explain why this snippet is not portable to every `/bin/sh`.

**Exercise 6 — Echo.** Test `read -r -s` with a non-sensitive test value. How does it differ from `read -r -n 1`? Do you need to disable canonical mode just to hide typed content?

**Exercise 7 — Silent key.** Write a `read -r -s -n 1` menu. When any character other than `y/Y` is received, the tool must cancel and perform no action.

**Exercise 8 — Timeout.** Use `read -r -t 5` to prompt the user for a line. Test doing nothing until timeout and test sending EOF. Why should neither case be treated as approval?

**Exercise 9 — `read -n` vs. `read -N`.** Use `printf 'ab\ncd'` as in Section 13 to observe the difference around newlines. Explain why `-N` is not a "single keystroke" API.

**Exercise 10 — Canonical vs. noncanonical.** Trace the path of a key from the terminal to stdin. At which layer is `ICANON` processed and what does it do?

**Exercise 11 — Echo and signals.** Fill in a table for `ICANON`/`ECHO`/`ISIG`. Why does disabling `ECHO` not automatically make input arrive before Enter? Why does disabling `ICANON` not disable Ctrl+C?

**Exercise 12 — `VMIN`/`VTIME`.** Compare `VMIN=1,VTIME=0` and `VMIN=0,VTIME=0`. Which case can return immediately without receiving any bytes?

**Exercise 13 — Save/restore TTY.** In an **experimental** Unix terminal, save `stty -g` and use the `trap EXIT` pattern from Section 18. Test normal exit and interruption; confirm terminal settings are restored before running other commands.

**Exercise 14 — Lost echo incident.** Explain why running `stty -echo` and exiting without cleanup can make a terminal session hard to use. How does `stty sane` differ from restoring an exact snapshot?

**Exercise 15 — `/dev/tty`.** When a script receives data over a pipe, it needs to ask the user without consuming input records. State the role of `/dev/tty`, conditions under which it may not exist, and the policy for non-interactive runs.

**Exercise 16 — Dedicated descriptor.** Write an example opening `3<>/dev/tty`, reading one key with `read -u 3`, and closing the descriptor. Why must open failures be checked and why must pipeline stdin not be used for confirmation?

**Exercise 17 — Arrow keys.** Explain why `read -n 1` may receive only ESC when pressing the Up arrow. Why is building a parser that assumes exactly three bytes `ESC [ A` not portable?

**Exercise 18 — Unicode.** Distinguish byte, Unicode code point, grapheme cluster, and key event. How many units might a single emoji occupy under each counting method?

**Exercise 19 — PowerShell line input.** Write a script using `Read-Host -Prompt` to read a path. Why is it unsuitable as the mechanism for supplying required data in CI?

**Exercise 20 — PowerShell key input.** Use `[Console]::ReadKey($true)` in an interactive host, checking `Key` for `Y`/`N`. Add error handling when input is redirected or the host has no console.

**Exercise 21 — PowerShell polling.** Why can a `while (-not [Console]::KeyAvailable) {}` loop consume CPU? Design a wait approach with a deadline and a non-interactive fallback.

**Exercise 22 — Host UI.** Compare `Read-Host`, `[Console]::ReadKey()`, and `$Host.UI.RawUI.ReadKey()` in terms of data source, return values, and behavior across hosts.

**Exercise 23 — Not leaking secrets.** State the difference between Bash `read -s` and PowerShell `Read-Host -AsSecureString`. List at least four places a secret can still leak if mishandled.

**Exercise 24 — CI scenario.** A script works on a laptop but hangs in CI at `Continue?`. Propose a `--non-interactive` or `--yes` interface, error conventions, and how to avoid consuming data stdin.

**Exercise 25 — Synthesis case study.** Build a demo CLI that reads a name by line, accepts `y/n` via single key when a TTY is present, accepts confirmation flags for CI, cancels safely by default on timeout, writes only results to stdout, and writes prompts to stderr. Write a test matrix covering terminal/pipe/EOF/timeout/unexpected keys/Unicode; perform no real deletions.

## 38. Takeaways

- **Canonical/line mode** allows entering and editing **a line** before the program receives data; **noncanonical mode** does not wait for Enter.
- **Noncanonical is not raw mode**. `ICANON`, `ECHO`, and `ISIG` are independent POSIX terminal flags.
- `VMIN`/`VTIME` govern certain noncanonical byte/time read behaviors, **not a key-event API or application-wide deadline**.
- **Bash `read` reads from stdin**, which may be a pipe or file; `IFS= read -r` is useful for preserving line contents.
- **Bash `read -n`, `read -N`, `read -s`, and `read -t` are Bash-specific features**; do not assume they exist in POSIX `/bin/sh`.
- **Do not confuse a key press with a byte or a grapheme**. Escape sequences, Unicode, and IMEs make input significantly more complex.
- If actively changing terminal settings with `stty`, **save state, register cleanup, and restore on the right TTY**. `SIGKILL` or power loss can still prevent cleanup.
- **Stdin and the controlling terminal are different**. `/dev/tty` can help prompt a user without consuming pipeline data, but may not exist in CI or PTY-less SSH.
- **PowerShell `Read-Host` uses the host UI**, while `[Console]::ReadKey()` and `KeyAvailable` depend on the console; do not assume they work in every host.
- **Hidden input is not absolute security**: avoid printing values to stdout, stderr, traces, argv, or logs; use a secret manager when appropriate.
- **Automated CLIs need a non-interactive path** via arguments/configuration. On timeout, EOF, missing TTY, or unexpected keys, the safe default is **not to execute actions with side effects**.

Understanding **line mode and character mode input** helps you choose the right way to communicate with users, keep pipeline data intact, and avoid bugs such as CI hangs or terminals left without echo. A well-built command-line tool must be convenient in direct use yet safe and predictable across Bash, PowerShell, IDEs, SSH, and automation systems.