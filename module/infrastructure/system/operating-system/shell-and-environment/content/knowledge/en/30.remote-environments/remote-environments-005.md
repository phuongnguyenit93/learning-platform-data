# Virtual terminals and their impact on input or signals

You log into a Linux machine over SSH and run an interactive program. When you press **Ctrl+C**, the program stops. Yet when you invoke the same program via SSH from a CI script that allocates no terminal, Ctrl+C on the script-running machine sometimes stops only the SSH client; the remote process does not necessarily receive the same signal. Some tools prompt for a password in a normal terminal, yet report `stdin is not a tty` when run over a pipe. Another tool that writes errors to stderr ends up mixing them into stdout when run through a pseudo-terminal.

These behaviors are usually not program bugs. They stem from how **terminals, pseudo-terminals (PTYs), byte streams, and signals** connect to a process.

The lesson **"Virtual terminals and their impact on input or signals"** belongs to the **Remote Environments** chapter of module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. The module focuses on mastering shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, scripts, `PATH`, processes, and differences between Bash and PowerShell. Here, those concepts are placed in the context of SSH, containers, remote terminal sessions, CI, and interactive programs.

> **Principle:** Having a PTY or not changes **the path of input/output and how the terminal driver handles control characters**. Never treat enabling `-t`, pressing `Ctrl+C`, or setting `TERM=xterm` as three interchangeable ways to "fix the terminal". You must determine whether a program needs **bytes over stdin**, **a real terminal to prompt a human**, or **process-management signals**.

## 1. Learning objectives

After studying this lesson, you will be able to:

- Distinguish terminal emulator, terminal device, TTY, PTY, shell, and process.
- Explain the PTY master/slave pair and the role of the terminal driver on Unix-like systems.
- Distinguish stdin/stdout/stderr backed by pipes, files, sockets, and PTYs.
- Understand `isatty`, `test -t`, `tty`, and their results when no terminal is present.
- Explain the difference between **byte `0x03`** and **signal SIGINT**.
- Describe how Ctrl+C, Ctrl+Z, Ctrl+\, and Ctrl+D behave depending on terminal mode.
- Understand canonical/cooked mode, raw mode, echo, line editing, and terminal size.
- Understand process groups, foreground jobs, controlling terminals, and job control.
- Distinguish SIGINT, SIGTSTP, SIGTERM, SIGHUP, and SIGWINCH.
- Know when SSH allocates a PTY automatically and how to use `-t`, `-tt`, and `-T`.
- Analyze why having a PTY often merges output and error streams for display.
- Understand PTY effects on input, buffering, prompts, text encoding, and newlines.
- Avoid confusing "missing PTY" with "closed stdin" or "terminal does not support color".
- Explain process lifecycles when an SSH/PTY connection closes, and the limits of SIGHUP.
- Understand how `tmux`/`screen` preserve terminal sessions, and how they differ from `nohup`.
- Distinguish `docker exec -i`, `docker exec -t`, `kubectl exec -i -t`, and TTY-less CI environments.
- Recognize differences between POSIX PTYs and Windows Console/ConPTY/PowerShell.
- Choose appropriate execution modes for automation, password prompts, and interactive tools.
- Diagnose errors such as "not a tty", "input device is not a TTY", "inappropriate ioctl for device", missing colors, lost signals, and hanging commands.
- Design scripts that handle exit codes, signals, and cleanup without requiring a terminal.
- Recognize risks of terminal escape sequences, output injection, and secret logging.
- Practice scenarios with solutions without requiring administrative privileges.

## 2. A terminal is not a shell

A typical session involves multiple layers:

~~~mermaid
flowchart LR
    A["Keyboard / terminal window"] --> B["Terminal emulator"]
    B <-->|"Byte stream / terminal protocol"| C["Terminal device / PTY"]
    C <-->|"stdin, stdout, stderr"| D["Shell"]
    D --> E["Foreground application"]
    D --> F["Background jobs"]
~~~

A **terminal emulator** is the interface that renders display and captures input (such as a desktop terminal window). A **shell** is the command-parsing program such as Bash, zsh, or PowerShell. A **terminal device** is an I/O interface processes interact with; on Unix-like systems, a PTY typically provides a terminal-like endpoint for processes.

Terms frequently conflated:

| Term | Meaning |
| --- | --- |
| Terminal emulator | Application displaying characters, colors, cursor position, and sending keystrokes |
| TTY | OS terminal interface, with line discipline/termios on Unix-like systems |
| PTY | Pseudo-terminal: a pair of endpoints emulating a terminal |
| Shell | Interpreter running commands/scripts, not a terminal |
| Controlling terminal | Terminal associated with a session/process for job control |
| Foreground process group | Process group receiving certain terminal-generated signals |
| stdin/stdout/stderr | File descriptors/streams 0, 1, 2; they can point to many object types |
| SSH connection | Data transport channel; may or may not request a PTY from the remote host |

### The name "virtual terminal" can be ambiguous

In Linux, a **virtual console** like `/dev/tty1` is not synonymous with a **pseudo-terminal** like `/dev/pts/3`, nor with a graphical terminal emulator. In this lesson, **PTY** is central, especially for remote access.

## 3. How does a PTY master/slave pair work?

On Unix-like systems, a PTY has two ends:

~~~mermaid
flowchart LR
    A["SSH client / terminal emulator"] <-->|"network / terminal bytes"| B["SSH server / PTY master"]
    B <-->|"PTY driver"| C["PTY slave /dev/pts/N"]
    C <-->|"terminal I/O"| D["Remote shell and foreground job"]
~~~

- **Master**: the end controlled by the terminal emulator, SSH server, or PTY manager.
- **Slave**: the end attached to processes as a terminal device for stdin/stdout/stderr.
- **Kernel terminal driver/line discipline**: can handle echo, canonical input, special characters, and terminal-generated signals.
- **Process/session**: the shell and programs it launches interact through the slave side.

A process sees `/dev/pts/N` as a terminal; it does not need to know whether the master side is driven by a local terminal emulator, an SSH server, or a multiplexer.

### Two statements to keep distinct

1. There is a **byte channel** between the terminal and the process.
2. There are **terminal semantics**: control-key handling, modes, window size, foreground process groups, interactive prompts, and certain signals.

Pipes transmit bytes well, yet **do not inherently carry terminal semantics**.

## 4. Pipes, files, and PTYs can all attach to file descriptor 0

A Unix-like program typically receives:

~~~text
fd 0 = stdin
fd 1 = stdout
fd 2 = stderr
~~~

However, they do not have to be terminals.

~~~text
interactive command:
  stdin  -> PTY
  stdout -> PTY
  stderr -> PTY

non-interactive pipeline:
  stdin  -> pipe/file
  stdout -> pipe/file
  stderr -> another pipe/file or caller's stderr
~~~

### Pipeline example

~~~bash
printf 'one\ntwo\n' | cat
~~~

`cat`'s stdin is a **pipe**, not a terminal, even though the command was typed inside a terminal window. `cat` still receives all input.

### Redirection example

~~~bash
cat < input.txt > output.txt 2> error.txt
~~~

The descriptors are redirected to files. The program remains a normal process; whether a terminal is present depends on the fds and any controlling terminal.

### Do not infer "has terminal" merely by seeing stdout

A program can print text to a CI log while `stdin` has no TTY. A log viewer window does not turn the program's stdin into a terminal.

## 5. Checking for a TTY in the shell

Bash can inspect each file descriptor:

~~~bash
if [[ -t 0 ]]; then
    printf 'stdin is a TTY\n'
else
    printf 'stdin is not a TTY\n'
fi

if [[ -t 1 ]]; then
    printf 'stdout is a TTY\n'
else
    printf 'stdout is not a TTY\n'
fi

if [[ -t 2 ]]; then
    printf 'stderr is a TTY\n' >&2
else
    printf 'stderr is not a TTY\n' >&2
fi
~~~

`[[ -t N ]]` is Bash syntax. With POSIX-compatible `test`, many shells support:

~~~bash
test -t 0
printf 'status=%s\n' "$?"
~~~

Never use `test -t 0` alone to conclude stdout/stderr are also TTYs: descriptors can be redirected independently.

### The `tty` command

~~~bash
tty
~~~

When stdin is a terminal, `tty` usually prints the terminal device name, such as `/dev/pts/2`. If stdin is not a terminal, it usually prints `not a tty` and exits nonzero.

**Note:** `tty` checks the connection on its own stdin. When stdin is redirected, the result can differ even if the process still has a **controlling terminal** accessible via `/dev/tty`.

## 6. Three different tests within the same session

In an interactive terminal, try:

~~~bash
tty
tty < /dev/null
printf 'hello\n' | tty
~~~

- The first `tty` may print `/dev/pts/N` if its stdin is a PTY.
- `tty < /dev/null` has null device as stdin, so it may print `not a tty`.
- `printf ... | tty` has a pipe as stdin, so it may also print `not a tty`.

The terminal window itself still exists. The difference is **fd 0 of the `tty` process**.

### Using `/dev/tty`

On many Unix-like systems, `/dev/tty` represents the process's controlling terminal if one exists. Example:

~~~bash
if [[ -r /dev/tty ]]; then
    printf 'This process may have a controlling TTY\n'
fi
~~~

This is only a rough check. Permissions, controlling-terminal state, and open timing all matter; `[[ -r ]]` does not guarantee a subsequent open will succeed. A CI process may have no controlling TTY, making `/dev/tty` unusable.

## 7. `isatty` in Python and Node.js

In Python:

~~~python
import sys

print("stdin:", sys.stdin.isatty())
print("stdout:", sys.stdout.isatty())
print("stderr:", sys.stderr.isatty())
~~~

In Node.js:

~~~javascript
console.log("stdin:", Boolean(process.stdin.isTTY));
console.log("stdout:", Boolean(process.stdout.isTTY));
console.log("stderr:", Boolean(process.stderr.isTTY));
~~~

Values can differ per stream and how the runner/launcher attached the process.

### Why does this matter?

Many libraries use TTY detection to decide whether to:

- Print a progress bar or line-by-line logs.
- Enable ANSI colors.
- Display interactive menus.
- Prompt for a password.
- Enter "watch mode" or emit cursor controls.
- Enable line editing/history.
- Query terminal dimensions.

**TTY detection is an observation**, not a mandate that every tool requires a TTY. Many tools provide CLI flags such as `--no-color`, `--no-progress`, `--yes`, or `--non-interactive` depending on the tool, which are more appropriate for automation.

## 8. Input and output without a PTY

Example SSH command run from a script:

~~~bash
ssh -T remote.example.invalid 'printf "hello from remote\n"'
~~~

`-T` requests **no pseudo-terminal allocation**. If SSH allows the command and login, the remote program can receive stdin/stdout/stderr over SSH channels **without a controlling PTY** from this connection.

### No PTY does not mean stdin is necessarily closed

If the local SSH client receives stdin from a pipe:

~~~bash
printf 'first\nsecond\n' |
    ssh -T remote.example.invalid 'cat'
~~~

Data can be forwarded to remote `cat` over the SSH channel and printed back. No PTY exists, yet **stdin bytes** still flow.

### And having a PTY does not mean stdin gets infinite data

If local stdin is EOF or closed, a remote program can still receive EOF, report input unavailable, or wait per its design. "Having a PTY" does not conjure a human typing.

## 9. With a PTY, data passes through the terminal driver

With a remote PTY, input bytes can be processed before the application sees them:

- Echo input back to output.
- Buffer input into lines (canonical mode).
- Process erase/kill characters.
- Turn Ctrl+C into SIGINT when `ISIG` is enabled.
- Turn Ctrl+Z into SIGTSTP when job control/terminal semantics allow.
- Turn Ctrl+D into an EOF indication in canonical mode under specific conditions.
- Apply newline/output translations per termios flags.

Therefore, sending the exact same bytes into a **pipe** vs. a **PTY** can behave differently.

### Do not confuse raw input bytes with rendered Unicode characters

A terminal emulator may send UTF-8 bytes for Vietnamese text; the terminal driver and application may apply their own locale/encoding rules. TTY/PTY governs how data reaches the process, **not automatically fixing UTF-8 or font mismatches**.

## 10. Canonical (cooked) mode and line editing

In canonical mode, the terminal driver normally provides line-oriented input. Users type, edit with Backspace, and press Enter; a program blocked on `read` may only receive data after a line completes.

Example:

~~~bash
IFS= read -r answer
printf 'received %s characters\n' "${#answer}"
~~~

When stdin is a PTY in canonical mode, the user normally presses Enter. When stdin is a pipe, the program reads bytes from the pipe according to sender writes, with no terminal-driver line editing on the pipe.

### Echo is not application output

If you type text and immediately see it on the terminal, those characters may come from **terminal echo**, not the application printing them back. Consequently, a PTY transcript log can include echoed input even if the program never logged it.

### Be careful with password input

Programs reading passwords usually try to **disable echo** while reading. If no terminal exists or changing mode is disallowed, the program may refuse, use an alternative API, or fail. Never move secrets onto command-line arguments just to avoid a TTY requirement.

## 11. Raw/noncanonical mode changes Ctrl+C semantics

In raw or noncanonical mode, input can be delivered to the application almost byte-by-byte instead of line-by-line. When `ISIG` is disabled, control characters such as Ctrl+C **can be delivered as bytes** rather than causing the terminal driver to raise SIGINT.

That is why full-screen editors, terminal UIs, or terminal multiplexers can intercept Ctrl+C/Ctrl+Z on their own terms instead of always letting the shell handle them.

### Do not treat "raw mode" as a single fixed configuration

Terminal settings comprise many independent flags:

- `ICANON`: canonical vs. noncanonical input.
- `ECHO`: whether the terminal echoes input.
- `ISIG`: whether special characters trigger terminal-generated signals.
- `IXON`: software flow control for Ctrl+S/Ctrl+Q in some setups.
- `VMIN`/`VTIME`: read thresholds in noncanonical mode.

`stty raw` is an implementation-defined preset; do not assume every program using "raw mode" sets identical flags and behavior.

## 12. `stty` inspects terminal mode and its limits

On Unix-like systems, when a process has a controlling terminal and permission to open it:

~~~bash
stty -a < /dev/tty
~~~

This queries terminal settings via the terminal device. You may see flags such as `icanon`, `echo`, `isig`, `ixon`, `intr`, `susp`, `eof`. Exact values vary by OS and setup.

### Distinguish three ways of invoking it

~~~bash
stty -a
stty -a < /dev/tty
stty -a < /dev/null
~~~

- The first uses `stty`'s own stdin: succeeds if it is a TTY.
- The second explicitly opens the controlling terminal; fails if the process lacks one or lacks permission.
- The third normally fails with something like `Inappropriate ioctl for device` because `/dev/null` is not a TTY.

An `stty` command may **intentionally fail in TTY-less CI**; do not assume it is a user permission bug.

### Do not casually run `stty raw`/`stty -echo` in CI

Those commands alter terminal state and can stop keystrokes from appearing, break newlines, or disable Ctrl+C. While studying, use only `stty -a` to observe. If a program modifies terminal mode, it must **restore state during cleanup**, even on errors/signals.

## 13. What signal does Ctrl+C generate, and who generates it?

In a standard Unix-like terminal:

1. The user presses **Ctrl+C**.
2. The terminal emulator/SSH client sends the corresponding control character toward the PTY.
3. If the terminal driver has `ISIG` enabled and the matching interrupt character (typically `^C`), the driver delivers **SIGINT** to the controlling terminal's **foreground process group**.
4. Receiving processes take their default action, ignore, block, or run a signal handler depending on the program.

~~~mermaid
flowchart LR
    A["Ctrl+C from keyboard"] --> B["PTY input stream"]
    B --> C{"ISIG and VINTR enabled?"}
    C -->|Yes| D["SIGINT to foreground process group"]
    C -->|No| E["Input bytes delivered to app per mode"]
    D --> F["Application handler/default action"]
~~~

### The shell is not always the interrupted process

When a shell runs a foreground job, the shell normally transfers foreground terminal control to **that job's process group**. Thus Ctrl+C normally interrupts the running job rather than killing the interactive shell.

### `Ctrl+C` is not synonymous with `kill -TERM`

- Ctrl+C normally triggers **SIGINT** per terminal semantics.
- `kill -TERM PID` sends **SIGTERM** to a specific process.
- `kill -INT PID` sends SIGINT explicitly to the named PID.
- `kill -INT -PGID` (with proper syntax and permission) targets a process group; you must verify the exact PGID and group members beforehand.

Never kill by process group on real systems without verifying exact targets, to avoid interrupting unrelated processes.

## 14. Process groups and foreground jobs

A pipeline:

~~~bash
producer | consumer
~~~

typically contains two processes sharing the **same foreground process group** when Bash performs job control. Thus Ctrl+C can affect the **entire pipeline**, not just the last process.

### Identifiers that are not interchangeable

| Identifier | Meaning |
| --- | --- |
| PID | Process ID |
| PPID | Parent process ID |
| PGID | Process group ID |
| SID | Session ID |
| TTY | Terminal device attached to the process as reported by the tool |
| Foreground PGID | Group considered foreground by the controlling terminal |

On Linux, a common observation command:

~~~bash
ps -o pid,ppid,pgid,sid,tty,stat,command -p "$$"
~~~

`ps` flags/formats differ across Linux/BSD/macOS; this example is not a strictly portable POSIX API. `$$` is the shell's PID per Bash semantics, yet inside a subshell `$$` can still reflect the original shell's PID; `BASHPID` is more accurate when needing the actual Bash process PID in those cases.

### Do not infer who receives Ctrl+C from the parent–child tree

Terminal-generated signals are sent to the **foreground process group**, not simply "all children of the shell" or "every process owned by the same user". Background process groups follow different terminal-access rules.

## 15. Ctrl+Z and SIGTSTP: suspending a foreground job

In an interactive shell with job control, **Ctrl+Z** typically sends **SIGTSTP** to the foreground process group; the program may suspend under default action.

An interactive shell may display:

~~~text
[1]+  Stopped  some-command
~~~

Bash then provides:

~~~bash
jobs
fg
bg
~~~

- `jobs`: lists jobs tracked by the **current shell**.
- `fg`: brings a job to the foreground.
- `bg`: resumes a job in the background if eligible.

### Does not apply directly to non-interactive CI shells

CI shells typically **do not enable job control** like interactive shells and lack a controlling TTY. `fg`/`bg` can report `no job control` or no jobs. A process started in the background with `&` in a script does not share the same control interface as pressing Ctrl+Z in a PTY.

### Do not confuse SIGSTOP and SIGTSTP

SIGTSTP can be caught or ignored by an application; **SIGSTOP** is a stop signal that cannot be caught or ignored under POSIX semantics. The two signals are not interchangeable in cleanup designs.

## 16. Ctrl+\ and SIGQUIT

In default terminal settings on many Unix-like systems, **Ctrl+\\** maps to `VQUIT` and generates **SIGQUIT** when `ISIG` is enabled.

SIGQUIT's default action usually terminates the process and may produce a core dump depending on OS/core policy. That differs from Ctrl+C/SIGINT.

### Practical caution

Do not casually press Ctrl+\ to "exit a hung program" on systems holding sensitive data: core dumps can contain in-memory data, including credentials. Use the application's clean quit interface or managed termination procedures.

### Mappings can change

In `stty -a`, the `quit` character can be rebound or disabled. Never assume Ctrl+\ always generates SIGQUIT on every terminal, OS, or in raw mode.

## 17. Ctrl+D is usually an EOF indication, not a signal

In canonical mode, Ctrl+D is typically the `VEOF` character:

- If the line buffer has no characters yet, a `read` call can return **0 bytes** (EOF condition for that read).
- If characters are already waiting, the terminal can flush them to the application **without needing a newline**.
- Ctrl+D is not a POSIX signal like SIGINT or SIGTERM.
- When stdin is a pipe or file, EOF comes from **reaching the end of data / all writers closing**, not from "pressing Ctrl+D sending a signal".

Example:

~~~bash
IFS= read -r line
status=$?
printf 'read status=%s\n' "$status"
~~~

In an interactive Bash terminal with stdin in canonical mode, Ctrl+D at the start of a line makes `read` report EOF/nonzero. When stdin is a pipe, behavior depends on bytes and pipe closure.

### Diagnosing a tool that "waits forever"

If a process awaits stdin while CI keeps the pipe open without sending data, it can **hang** instead of receiving EOF. To supply no input:

~~~bash
mytool < /dev/null
~~~

Use `mytool`'s non-interactive flag when available; `/dev/null` only provides EOF and does not answer prompts.

## 18. Ctrl+S and Ctrl+Q: software flow control

In some terminal modes with `IXON`, Ctrl+S/Ctrl+Q can control flow: pausing/resuming terminal output instead of arriving as regular text input. The screen appears "frozen" even though the process is still running.

### Symptoms

- Input or processing continues, yet the screen stops updating.
- Ctrl+Q may restore display if software flow control was the cause.
- If `IXON` is off or the terminal emulator/app handles keys separately, behavior differs.

### Do not guess when SSH stops responding

A connection might genuinely have dropped, the process might be blocked, a pager might be waiting for input, or flow control might be pausing output. Identify the cause instead of hammering random control keys that complicate state.

## 19. Terminal size, `SIGWINCH`, and full-screen interfaces

A PTY can track row/column dimensions. When the user resizes the window, the terminal client/SSH can update the remote PTY's window size and the system can send **SIGWINCH** to the foreground process group per OS rules.

Tools like `vim`, `less`, `top`, `htop`, or terminal UIs rely on this information to render properly.

### Inspecting dimensions

In a supporting terminal:

~~~bash
stty size < /dev/tty
~~~

Output typically shows `rows columns`, such as `24 80`. Without a controlling TTY, the command may fail.

### `COLUMNS` does not replace a PTY

Setting:

~~~bash
COLUMNS=120
~~~

only sets a shell variable (unless exported); even `export COLUMNS=120` **does not create a PTY** or change the kernel winsize for all programs. Some tools read `COLUMNS`, while others call ioctl or terminal APIs.

### SSH can forward resize events

In an interactive PTY connection, SSH client/server typically relay terminal size changes. When running SSH without a PTY, there is no equivalent PTY resize path for the remote process.

## 20. Buffering changes when stdout is a PTY

Many applications and runtimes pick buffering based on stream type:

- stdout attached to a TTY may be **line-buffered** in some C libraries.
- stdout attached to a pipe/file may be **block-buffered**.
- stderr usually has its own buffering rules.
- Python, Node, and apps managing their own I/O have different behaviors, not strictly bound to C stdio rules.

### Practical symptom

A program prints progress lines, yet over `ssh -T` and a pipe the viewer sees nothing immediately; in a PTY session, output arrives line by line.

### How to fix for automation

- If the program offers a flush/line-buffering flag, use the official flag.
- For Python, `python -u` or `PYTHONUNBUFFERED=1` can help where appropriate.
- For tools with `--no-progress`/`--plain`, pick line-oriented output.
- Avoid forcing a PTY just to "make output appear sooner" when a pipeline needs clean, byte-exact stdout/stderr.

### Do not jump to "lost output"

Data may be sitting in an application buffer, SSH/channel buffer, or pipeline processor. Check process state, flush policy, and stream closure before assuming data vanished.

## 21. Newlines and echo over a PTY are not byte-for-byte identical to a pipe

On a Unix-like PTY, termios output flags (such as `ONLCR` in common configs) can translate `\n` to `\r\n` on output. Input can translate `\r`/`\n` per other flags.

### Consequences

- Logs captured from a PTY session can contain carriage returns and ANSI escape sequences.
- Progress-bar output may use `\r` to overwrite a line.
- Programs with echo can cause input to appear in transcripts even if the app never printed it.
- Binary data or line-delimited protocols can easily be corrupted by terminal processing.

### Rule

**When exact bytes are required**, prefer streams/pipes/files or proper transfer tools like SCP/SFTP/rsync. Never stream binary transfers through a PTY just because it resembles a terminal.
## 22. When does SSH allocate a PTY by default?

In standard OpenSSH usage:

~~~bash
ssh user@remote.example.invalid
~~~

if you open an **interactive login session** from a local terminal and server/config conditions permit, SSH normally requests a remote PTY so you can use the shell on screen.

However:

~~~bash
ssh user@remote.example.invalid 'uname -a'
~~~

when specifying a **remote command**, SSH normally **does not allocate a PTY** unless configuration requests it. The command runs in the remote execution context; stdin/out/err travel over SSH channels.

### Do not assume "SSH session" guarantees a PTY exists

Behavior depends on:

- Whether a remote command was specified.
- Whether local stdin is a TTY.
- `-t`, `-tt`, `-T`, and `RequestTTY` in SSH config.
- Server policies such as `PermitTTY` or account restrictions.
- Remote launcher/shell/forced commands.
- Whether the runner/CI/container provides a local terminal.

To inspect **on the remote host**, use a read-only command:

~~~bash
ssh user@remote.example.invalid 'tty; test -t 0 && echo stdin-tty || echo stdin-not-tty'
~~~

`tty` may exit nonzero; this snippet is illustrative and alters no remote resources.

## 23. `ssh -t`, `ssh -tt`, and `ssh -T`

| OpenSSH option | Core meaning | When to consider |
| --- | --- | --- |
| `-t` | Request remote pseudo-terminal allocation | Interactive programs needing a TTY |
| `-tt` | Force TTY request even in some cases where local input is not a TTY | Special cases, after understanding limitations |
| `-T` | Disable pseudo-terminal request | Commands/batch processing/streams |
| `-n` | Redirect local SSH stdin to `/dev/null` per client semantics | Preventing SSH from reading script stdin |
| `-o BatchMode=yes` | Prevent interactive password/passphrase prompts in SSH client | Fail-fast automation without human input |

### Comparing invocations

~~~bash
# Do not request a PTY.
ssh -T user@remote.example.invalid 'printf "hello\n"'

# Request a PTY if conditions permit.
ssh -t user@remote.example.invalid 'tty'

# Force PTY request even when local input is not a terminal in some cases.
ssh -tt user@remote.example.invalid 'tty'
~~~

Nothing guarantees `-tt` overrides server-side policy: if the server forbids PTY allocation, the request can still be denied.

### Using `-tt` can introduce side effects

- Unwanted input echo.
- CRLF/line-discipline transformations.
- Program stdout/stderr merged together.
- Interactive programs waiting for input and hanging CI.
- Control characters interpreted by the terminal driver.
- Output difficult to parse programmatically.

**Do not force `-tt` by default on every remote command.** Ask whether the program genuinely needs a TTY or simply stdin data.

## 24. SSH without a PTY keeps stdout and stderr separate

In non-PTY execution, SSH can forward the remote process's **stdout** and **stderr** over appropriate streams/channels so the local shell can redirect them separately:

~~~bash
ssh -T user@remote.example.invalid \
    'printf "result\n"; printf "diagnostic\n" >&2' \
    >stdout.txt 2>stderr.txt
~~~

If remote execution succeeds, `result` goes into `stdout.txt`, and `diagnostic` goes into `stderr.txt`. The stderr file may also hold **SSH client diagnostics**; therefore it does not exclusively contain remote application stderr.

### Why is this useful for automation?

- Machine-readable data needs clean stdout.
- Error messages need separate stderr.
- JSON/CSV output stays free of terminal echo, ANSI progress, or prompts.
- Exit status and retries can follow the application contract.

### `ssh -T` does not "turn off" stderr or stdin

It disables PTY allocation; it **does not close file descriptors**. If you want zero input, add `-n` or `< /dev/null`; if you want to feed input bytes, redirect a file or pipe like any normal program.

## 25. SSH with a PTY often merges output and error into the terminal stream

When a remote process has stdin/stdout/stderr attached to the **same PTY slave**, bytes written to fd 1 and fd 2 can flow into the **same PTY master stream** displayed over SSH.

~~~bash
ssh -tt user@remote.example.invalid \
    'printf "result\n"; printf "warning\n" >&2' \
    >combined.txt 2>ssh-client-errors.txt
~~~

When a PTY is successfully allocated:

- `combined.txt` can contain **both** `result` and `warning` from the remote command.
- `ssh-client-errors.txt` captures stderr of the **local SSH client** and may not contain `warning` from the remote process.
- PTY output may contain CRLF, ANSI escapes, and echo.

### Why does this matter?

A script piping stdout into `jq` can break if warnings or prompts mix in. If you need byte-exact output, **choose non-PTY mode** or have the remote application write to separate files/channels; do not redirect fd 2 on the SSH client thinking remote stderr is isolated.

### Can the remote process redirect stderr separately before the PTY?

Yes, the remote shell can redirect a program's output into a **remote file** or separate pipeline before reaching the PTY, depending on invocation. Yet once stdout/stderr enter the same PTY stream, the local SSH client cannot reconstruct each byte's original fd.

## 26. SSH stdin can be consumed unintentionally

A case when reading a file in a loop:

~~~bash
while IFS= read -r host; do
    ssh "$host" 'printf "checked\n"'
done < hosts.txt
~~~

If `ssh` **reads from the loop's stdin**, it can consume subsequent lines from `hosts.txt`, causing the loop to end prematurely. This happens **even without a PTY**.

### When the remote command needs no stdin

~~~bash
while IFS= read -r host; do
    ssh -n -T "$host" 'printf "checked\n"'
done < hosts.txt
~~~

`-n` stops SSH from reading the loop's stdin; `-T` avoids unnecessary PTY allocation. In practice, validate `host` against allowed targets/config, manage SSH trust/credentials, and check exit statuses; never read arbitrary untrusted hostnames from a file to open privileged connections.

### When the remote command genuinely needs stdin

Do not use `-n` if you intend to send data. Example:

~~~bash
printf 'one\ntwo\n' | ssh -T user@remote.example.invalid 'cat'
~~~

This is a **simple stream protocol** over stdin/stdout, needing no PTY. Tools reading structured/binary stdin generally fit non-PTY mode better.

## 27. SSH and programs prompting for passwords or passphrases

Tools such as `sudo`, `su`, `passwd`, or interactive SSH authentication may require a **terminal** per security design/policy. In TTY-less CI, you may see:

~~~text
a terminal is required to read the password
stdin is not a tty
the input device is not a TTY
~~~

### Three distinct questions

1. Does the **SSH client** need a password/passphrase to authenticate to the server?
2. Does the **remote shell/program** need a TTY to read a password or control a job?
3. Does **automation** have an authorized non-interactive credential mechanism?

Never jump to `ssh -tt` to fix all three. `ssh -tt` requests a PTY **remotely**; it does not supply an interactive keyboard/human for the local SSH client running in CI.

### How to design for automation

- For the SSH client: configure organization-managed credentials and host-key verification; use `BatchMode=yes` to fail fast instead of hanging for human input.
- For remote `sudo`: grant exact permissions via administrative policy; `sudo -n` can enforce noninteractive mode so it fails cleanly if a password is needed, where policy allows.
- For genuinely interactive tasks: have an operator open an authorized SSH session with a TTY.
- Never pass passwords as command-line arguments or hardcode secrets into `printf | sudo -S` to bypass a TTY requirement without security review.

**Missing TTY** and **missing privilege** are independent failures. Having a PTY still grants no privileges.

## 28. Ctrl+C over SSH with vs. without a PTY

With a remote PTY:

~~~text
local terminal -> SSH client -> network -> remote PTY master
    -> remote PTY line discipline -> SIGINT to foreground group
~~~

In standard setups, pressing Ctrl+C in an interactive SSH session can send SIGINT to the remote foreground job via the remote terminal driver. Yet this still depends on terminal modes, foreground group, the app, and how the SSH client handles input.

### Over SSH without a PTY

Remote stdin may be a stream. Sending byte `0x03` over a stream **does not automatically become SIGINT** via a remote PTY driver, because no PTY exists. If Ctrl+C in the local terminal interrupts the local SSH client, the remote process may be affected **indirectly** via channel closure, EOF/SIGPIPE, or remote session cleanup—there is no guarantee "remote receives SIGINT".

### Accurate conclusion

- **Ctrl+C** is an action at the terminal/client.
- **Remote SIGINT** is a conditional outcome of the terminal/job-control path.
- **SSH channel close** is a distinct event.
- **Remote process termination** depends on the process, shell, handlers, and session cleanup.

If automation needs deterministic cancellation of a remote job, design **remote PID/process-group/service management** safely with confirmation rather than simulating Ctrl+C keystrokes.

## 29. Closing the SSH window and SIGHUP: does not always kill every process

On Unix-like systems, when a controlling terminal hangs up, system rules can deliver **SIGHUP** (hangup signal) to the session leader/foreground process groups or shell-managed jobs depending on configuration.

Some programs exit on SIGHUP; some install handlers; some have detached and keep running. Shells may also forward SIGHUP to jobs they manage. Behavior depends on OS, shell, and job-control settings.

### Overly strong claims to avoid

- "Closing SSH always kills the remote process." — Not true in every case.
- "Running with `&` guarantees the process survives disconnect." — Not guaranteed.
- "`nohup` guarantees the job survives reboot." — False.
- "Without a PTY there are no signals at all." — False; processes still receive signals via OS APIs or other processes.

### Difference between session termination and signals

SSH TCP connection loss, PTY master closure, shell exit, and parent process exit are related events, yet **not synonymous**. Observe the actual process and design lifecycle explicitly instead of predicting from window state.

## 30. `nohup`, `disown`, `setsid`, service managers, and `tmux`

These tools solve different problems:

| Mechanism | Common goal | Does not guarantee |
| --- | --- | --- |
| `nohup` | Run command ignoring SIGHUP, with default output redirection | Does not survive reboots, does not manage restarts |
| Bash `disown` | Remove/adjust shell job tracking, optionally avoiding shell SIGHUP | Does not block all signal sources/EOF/SIGPIPE |
| `setsid` | Start a new session per supporting tool/API | Does not automatically complete full daemonization |
| `tmux`/`screen` | Persist terminal sessions via a server/multiplexer | Does not survive reboots/server crashes |
| `systemd`/service manager | Manage service lifecycle, restarts, logs, dependencies | Requires proper configuration/permissions and policy |

### Why can `nohup command &` still fail?

If a program still requires stdin, network session resources, or closed file descriptors, it can still fail. `nohup` primarily alters **SIGHUP** disposition; it does not rewrite application logic.

### When to choose a service manager?

If a job must run long-term, auto-restart, have health checks, logs, and lifecycle management, do not keep it inside an ad-hoc SSH terminal. Use an authorized service/job scheduler.

## 31. `tmux`/`screen` persist terminals across client connections

A terminal multiplexer such as `tmux` typically runs a server process managing pseudo-terminals and sessions. Clients attach to view/send input; when a client detaches, the server can keep the session and running programs alive.

~~~text
SSH client A
    |
    v
tmux client  ---> tmux server ---> PTY ---> shell/program
                                      ^
SSH client B ---> tmux client --------|
~~~

### What still changes?

- Terminal dimensions can resize when a client attaches.
- `TERM`/terminfo and application rendering must be compatible.
- A session can exist with zero attached clients.
- If the server process/host stops, terminal state is not guaranteed preserved.
- Multiple clients attached to the same session can affect input/size.

### Illustrative commands

~~~bash
tmux list-sessions
tmux attach-session -t mysession
~~~

These commands apply only when `tmux` is installed and a real session exists. Do not create sessions or attach to someone else's session on a remote host without permission. For automation requiring clean output, do not use tmux as a substitute for official job output/logging.

## 32. `ssh -n` and `ssh -T` solve two different problems

This is an especially important distinction:

~~~bash
ssh -n -T user@remote.example.invalid 'some-command'
~~~

- `-n`: SSH client does not read data from **local stdin** (in OpenSSH, redirects stdin from `/dev/null`).
- `-T`: requests **no remote PTY allocation**.

You can use `-T` **while still sending stdin**; and you can use `-n` to protect a loop's stdin even when PTY rules are a separate question.

### Do not treat `-n` as "no interactive output"

`-n` does not turn off remote stdout/stderr and does not automatically make a remote program noninteractive. If the remote program explicitly opens `/dev/tty` or waits on another resource, it may still fail or hang per its own logic.

### When automation needs true non-interaction

You can use:

~~~bash
ssh -n -T -o BatchMode=yes user@remote.example.invalid 'some-command'
~~~

Only choose this after valid SSH authentication and trust policies are in place. It does not replace remote program flags/timeouts/exit status handling; the inner tool must still be designed for batch mode.
## 33. Docker `run/exec -i` and `-t` are not synonymous

Docker has two independent options when running or entering a container process:

| Flag | Primary meaning |
| --- | --- |
| `-i` / `--interactive` | Keep stdin open/attached per Docker mechanics |
| `-t` / `--tty` | Allocate a pseudo-terminal for the container process |
| `-it` | Combine interactive stdin and PTY |
| Without `-i` | Stdin stream may not be open/attached |
| Without `-t` | No PTY allocated; stdout/stderr remain clean for log separation |

### When opening an interactive shell

~~~bash
docker exec -it demo-container sh
~~~

This example is valid only when `demo-container` is running, the image contains `sh`, and the user has permission. The container gets a PTY so the shell renders a prompt and accepts control keys.

### When running automated commands

~~~bash
docker exec demo-container sh -c 'printf "ready\n"'
~~~

No PTY is needed for a command printing output. In CI, using `-t` when **local stdin has no TTY** can fail with an error like:

~~~text
the input device is not a TTY
~~~

### When piping data into stdin

~~~bash
printf 'one\ntwo\n' | docker exec -i demo-container cat
~~~

Using `-i` **without forcing `-t`** avoids PTY byte transformations. The container must have `cat` and permission to run; example is illustrative.

## 34. Why can `docker exec -it` fail in CI?

A developer runs:

~~~bash
docker exec -it demo-container sh
~~~

in an interactive terminal and sees a prompt. The same command in CI can fail because job stdout/stderr go to a log collector, stdin is not a TTY, or no interactive user exists.

### Fix according to goal

- **Running a check command**: omit `-it` if the command needs no input.
- **Sending stdin data**: keep `-i`, omit `-t` unless terminal semantics are genuinely required.
- **Manually operating a shell**: use an authorized interactive console/exec session with a PTY.
- **Tools prompting for passwords**: choose a secure noninteractive auth mechanism instead of blindly forcing a PTY.

### `docker attach` is a different operation

`docker attach` connects to the streams of an already-running container process, whereas `docker exec` spawns a new process in the container. They differ in lifecycle and signal handling; do not treat attach and exec as the same "terminal".

### A PTY inside a container grants no host privileges

Enabling `-t` does not make the container user root or add Linux capabilities. Real privileges depend on user, image, container security config, and host/orchestration policy.

## 35. Kubernetes `kubectl exec -i -t` and CI

Kubernetes CLI commonly uses syntax:

~~~bash
kubectl exec -it demo-pod -- sh
~~~

If the pod/container is running, contains `sh`, and the user has RBAC `exec` permission, this can open an interactive shell with a PTY.

### When CI lacks a terminal

~~~bash
kubectl exec demo-pod -- sh -c 'printf "ready\n"'
~~~

needs no `-it` for a one-off command. If the command needs stdin:

~~~bash
printf 'hello\n' | kubectl exec -i demo-pod -- cat
~~~

does not require `-t` when only streaming bytes.

### Non-TTY errors

- `Forbidden`: Kubernetes RBAC denies exec.
- `NotFound`: pod/container/path does not exist.
- `container not found`: wrong container name.
- `command not found`: image lacks `sh`/`bash`/tool.
- `input is not a terminal`: missing local TTY or unsuitable attach mode.
- `deadline exceeded`/connection errors: control-plane/network/lifecycle issues.

Never use `-it` to "fix" RBAC, and never add a shell to a production image just to work around a stdin bug. Use appropriate observability and operational policies.

## 36. A PTY in CI environments is not the default

CI runners are typically designed for **batch execution**:

- Stdin may be EOF, a pipe, or closed.
- Stdout/stderr are captured into a log collector.
- There is no foreground terminal process group like a user's terminal.
- There is no terminal window for progress bars, pagers, or TUIs.
- The shell may be noninteractive without job control enabled.
- Timeouts/cancellations are coordinated by the runner rather than sending Ctrl+C.

### Explicit check

~~~bash
if [[ -t 0 && -t 1 ]]; then
    printf 'interactive TTY-like input/output\n'
else
    printf 'no interactive TTY on stdin/stdout\n'
fi
~~~

If a program supports `--non-interactive`, `--no-progress`, or `--no-color`, choose those options per its documentation. **Do not create a PTY just to make CI "look like a laptop"** when output must be parsed accurately and runs unattended.

## 37. `TERM`, terminfo, and ANSI colors do not create a PTY

The `TERM` variable normally describes a terminal type/capability profile, e.g.:

~~~bash
printf 'TERM=%s\n' "${TERM-<unset>}"
~~~

However:

~~~bash
TERM=xterm-256color mytool
~~~

**does not allocate a PTY**. It only sets an environment variable for `mytool` (in shells supporting assignment before a command). The tool may inspect `TERM` and emit escape sequences; if stdout is actually a pipe/log, the log ends up full of ANSI control codes.

### Signs to distinguish

- `TERM` has a value yet `test -t 1` is false: the stream is still not a TTY.
- `TERM=dumb` yet stdout is a PTY: the terminal device still exists; the app just gets minimal capability hints.
- Colors forced via `--color=always` even when stdout has no TTY.
- `NO_COLOR` is a convention honored by many tools, though not all.
- SSH may forward `TERM` remotely when allocating a PTY per protocol/config; do not assume identical behavior across all tools.

### `tput` and terminal capabilities

`tput` consults terminfo/terminal descriptions when installed. It does not allocate a PTY and can fail in environments lacking `TERM` or the database. Do not treat `tput` succeeding as proof that job control works.

## 38. Pagers like `less` and full-screen programs

Some CLIs automatically launch a pager or TUI when stdout is a TTY:

~~~bash
git log
less some-file.txt
top
~~~

In SSH with a PTY, the program may wait for the user to press `q` or other keys. In TTY-less CI, tools may auto-disable the pager, print plain output, or report unsupported terminal.

### Automation design

- For Git, use `git --no-pager log ...` as needed.
- For tools with batch mode, enable batch mode.
- For `top` on Linux, implementation batch flags like `-b` may fit (verify OS/version).
- For tools opening editors/interactive menus, use explicit flags/APIs or move the task to an interactive session.

### Never send keystrokes to "quit a pager" in CI

A script sending `q\n` or `Ctrl+C` to stdin can corrupt another tool's protocol and does not guarantee the program was actually waiting in a pager. Configure the tool in an explicit **noninteractive mode** instead.

## 39. `read -p`/terminal prompts when stdin is redirected

In Bash:

~~~bash
read -r -p 'Continue? ' answer
~~~

When reading from a terminal, the shell can display the prompt and wait for a user. Yet if stdin is redirected from a pipe/file, `read` reads data from stdin; prompt display and data source behave differently. If stdin is at EOF, `read` can return nonzero with no one answering.

### Never default dangerous operations to "yes"

When writing scripts that ask confirmation before deleting data or deploying, **TTY-less CI** does not imply automatic approval. Design explicit flags, approvals, and permission gates.

### Example requiring an interactive terminal

~~~bash
if [[ ! -t 0 ]]; then
    printf 'This operation requires interactive stdin\n' >&2
    exit 2
fi
~~~

This pattern suits commands that **genuinely require** a terminal. If a command can run safely noninteractively, accepting explicit arguments/configuration is better than forcing every job to have a TTY.

## 40. Remote shell startup and login/non-login differ from PTY

An interactive SSH login typically starts a shell in a different context than:

~~~bash
ssh -T user@remote.example.invalid 'mytool --version'
~~~

Results can differ because:

- Interactive/login shell startup files differ from noninteractive command shells.
- `PATH` may be configured in `.bashrc`/`.profile` under conditional rules.
- Virtual environments, language toolchains, or aliases exist only in interactive sessions.
- Working directory, environment variables, locale, or shell implementation differ.
- Remote commands lack a PTY, so some startup scripts deliberately skip interactive sections.

### When it "only works when I SSH in and type it manually"

Do not assume a missing PTY is the cause. `mytool` may simply not be in the **remote noninteractive shell's PATH**. Check exact command resolution and shell context with non-sensitive data.

### How to fix

- Use an absolute executable path or set `PATH` inside the remote command/session itself.
- Use the documented shell/interpreter and options.
- If an env file is needed, load it through an automation-designed mechanism rather than relying on interactive profiles.
- Allocate a PTY only when the program needs terminal semantics, not when the failure is simply tool lookup.

## 41. `/dev/tty` and input distinct from stdin

A program can read from **stdin** or explicitly open the **controlling terminal** via `/dev/tty`. Those are two distinct sources.

### Scenario

~~~bash
printf 'auto-answer\n' | some-interactive-tool
~~~

If the tool reads stdin, it can receive `auto-answer`. If the tool opens `/dev/tty` to ask a human directly, piped data is ignored, and without a controlling TTY it may fail.

### Why do some tools insist on reading /dev/tty?

- Preventing passwords from entering ordinary data streams.
- Allowing interactive prompts even when stdin is reading a file.
- Dedicated terminal UI/input designs.
- Tool-specific security requirements.

### Never rely on `/dev/tty` without a controlling terminal

~~~bash
cat </dev/tty
~~~

can fail in CI/detached containers because the process has no controlling TTY; this snippet is solely for understanding the concept and will hang waiting for input in an interactive terminal. Never use it as a default pipeline "health check".

## 42. SIGPIPE and closed streams

When a process writes to a pipe with no remaining reader, a Unix-like kernel can send **SIGPIPE** or return `EPIPE` from write depending on signal handling/OS. For instance, a pipeline whose consumer exits early:

~~~bash
producer | head -n 1
~~~

The producer may receive SIGPIPE if it keeps writing after `head` reads its line and exits.

### How does this relate to terminals/SSH?

- Closing an SSH client/capture tool channel can cause writers to hit a closed pipe/socket.
- Output sent through a PTY can hit hangup/`EIO` or similar errors when the master closes.
- SIGPIPE is not Ctrl+C/SIGINT.
- A process may continue with a write error or terminate under default action.

### Exit codes

In many shells, a process killed by signal `N` produces an exit status like `128+N`; for example, SIGPIPE is commonly 13 on Linux. **This is not a portable rule for inferring signal death from a single exit number**: programs can explicitly exit with the same number, and signal numbers vary by OS.

## 43. Signal handlers and `trap` without a terminal

A Bash script can still handle signals **without a PTY**, when signals come from the OS or runner:

~~~bash
#!/usr/bin/env bash

on_term() {
    printf 'received termination request\n' >&2
    exit 143
}

trap on_term TERM

printf 'running process PID=%s\n' "$$"
# Main work would run here.
~~~

This illustrates semantics, not a recommendation to hardcode exit code 143 for all platforms or signals. Real programs need to clean up specific resources and preserve accurate exit reasons.

### Where can signals come from?

- `kill`/process APIs invoked by authorized users/processes.
- CI runner cancellation/timeouts.
- Service managers.
- Parent supervisors or container runtimes.
- Terminal drivers when an appropriate controlling PTY exists.

### No guarantee every signal can be handled

`SIGKILL`/`SIGSTOP` cannot be caught or ignored. Processes can also suffer power loss, kernel panics, network partitions, container kills, or forced runner cancellations. Cleanup hooks/traps are best-effort; critical resources need idempotency, timeouts, and external recovery.

## 44. Cleanup when terminals close and processes terminate

A script may receive `HUP`, `INT`, or `TERM` depending on circumstances, yet signals do not always take the same path:

| Scenario | What may happen | What must not be assumed |
| --- | --- | --- |
| Ctrl+C in a remote PTY | SIGINT to foreground process group | Every remote child receives the same SIGINT |
| SSH PTY disconnect | Hangup, SIGHUP, EOF, channel closure | All processes always die |
| CI cancel | Runner sends signal/kill per policy | Always equivalent to user pressing Ctrl+C |
| `docker stop` | Runtime applies stop signal/timeout policy | Always exact SIGINT |
| `kill -TERM PID` | SIGTERM sent to process if authorized | Will clean up if process ignores/blocks it |
| Broken stdout pipe | SIGPIPE/EPIPE on write | Means stdin error or missing TTY |

### Cleanup design

- Use runtime-appropriate signal handlers.
- Set bounded timeouts and managed recovery actions.
- Do not tie database connections/file locks to arbitrary foreground terminal sessions.
- For long-running jobs, use a supervisor/service manager or scheduler.
- Never rely solely on `trap EXIT` to guarantee cleanup when killed forcibly.
## 45. How does Windows ConPTY differ from POSIX PTYs?

Windows provides Windows Console APIs and **ConPTY (Windows Pseudo Console)**, enabling terminal emulators to exchange input/output with console applications. ConPTY supports modern terminal experiences yet **is not identical** to POSIX PTY devices and line disciplines.

| Aspect | Unix/Linux PTY | Windows Console/ConPTY |
| --- | --- | --- |
| Process attachment | PTY slave, terminal driver/termios | Console/ConPTY and Windows handles |
| Ctrl+C | Can raise SIGINT to foreground process group via `ISIG` | Can generate console control events like `CTRL_C_EVENT` depending on host/mode |
| Ctrl+Z | Usually SIGTSTP with job control | No exact POSIX SIGTSTP/job-control equivalent |
| Input mode | Canonical/raw, echo, termios flags | Console input modes and application behavior |
| Process control | POSIX signals/process groups | Console control events, Win32 process APIs |
| stdout/stderr | Unix file descriptors/PTY | Windows console handles/redirected streams |

### Implications

Do not treat `stty` and Unix `kill -INT` as universal tools for Windows processes. Conversely, a Linux process inside WSL still receives POSIX signals/TTY semantics even though the display window is Windows Terminal.

## 46. Ctrl+C in PowerShell and Windows

Ctrl+C inside a PowerShell host normally asks to stop the current pipeline/command. Native Windows console programs can receive **console control events**, not simply POSIX SIGINT.

Determining factors:

- PowerShell host/version.
- Native program vs. cmdlet.
- Whether the process is attached to a console/ConPTY or redirected pipes.
- Console mode and how the terminal client sends input.
- Whether the process detached its session/console or installed its own handler.

**There is no guarantee** Ctrl+C terminates an entire child process tree. For automation, use process supervision, cancellation APIs, timeouts, and real state checks.

### PowerShell remoting is a different model

`Enter-PSSession` and `Invoke-Command` use PowerShell remoting semantics/serialized streams over configured transports (such as PSRP/WSMan), not Unix SSH PTYs. Bash `stty`/controlling-TTY concepts do not fully describe PowerShell remote sessions.

## 47. Checking redirected streams in PowerShell

In a compatible .NET console host:

~~~powershell
[Console]::IsInputRedirected
[Console]::IsOutputRedirected
[Console]::IsErrorRedirected
~~~

These properties help diagnose **console stream redirection** in that host/runtime, without fully replacing POSIX `isatty` across every ConPTY/IDE/remoting context.

### Do not confuse host UI with an interactive terminal

`$Host.UI.RawUI` may exist in a host while certain methods are restricted or no human is present. Never use the existence of `$Host.UI` as proof that a remote command can safely prompt for passwords.

### Windows SSH server

An OpenSSH server on Windows can invoke PowerShell, CMD, or Windows executables. The command:

~~~bash
ssh user@windows-host.example.invalid 'echo hello'
~~~

does not guarantee the remote shell is Bash; identify OS, shell, quoting, and process hosting before diagnosing. On Windows, `PATH` separators and command lookup also differ from Linux.

## 48. `TERM` is not proof of a PTY

Some shells/terminal clients set:

~~~bash
printf 'TERM=%s\n' "${TERM-<unset>}"
~~~

A value like `TERM=xterm-256color` describes a terminal capability convention; it **does not allocate a terminal device**. If stdout is a file/pipe, an app enabling colors from `TERM` may write ANSI escapes into CI logs.

Ask **two separate questions**: is the stream a TTY (`test -t 1`), and does the app receive appropriate terminal capability/`TERM` settings? When needing machine-readable output, prefer `--no-color`/`--no-progress` on the tool rather than forcing `-tt`.

## 49. Terminal escape sequences pose security risks

Remote processes can emit ANSI/VT escape sequences controlling cursor position, colors, screen clearing, titles, hyperlinks, and other OSC features. Untrusted output from a host/container or log file can make a terminal **display something different from the raw bytes**.

- Control sequences can overwrite/hide displayed text.
- Hyperlinks can point to a different destination URL than the visible label.
- Some terminals support sequences affecting the clipboard depending on policy.
- PTY logs can contain ANSI escapes, carriage returns, and echoed input.
- Terminal transcripts can expose prompt contents, hostnames, and sensitive info.

**Safe practice:** For untrusted data, use plain-output/sanitizing viewers and restrict escape rendering; never assume running `cat` on an arbitrary blob in a privileged terminal is harmless. Protect terminal session recordings and never upload transcripts containing credentials to public logs/support tickets.

### Do not rely on password echo-off to defeat recorders

`stty -echo` only affects terminal echo in applicable modes; input/client-layer recorders can still capture keystrokes. Do not treat it as a universal redaction mechanism.

## 50. Decision tree: missing TTY, missing stdin, or missing signal?

~~~mermaid
flowchart TD
    A["Remote command behaves differently"] --> B{"Needs interactive terminal?"}
    B -->|No, needs data| C["No PTY; use pipe/file stdin"]
    B -->|Yes| D{"Remote PTY allocated?"}
    D -->|No| E["SSH -t/-tt, server policy, local tty, CI"]
    D -->|Yes| F["Terminal mode / size / prompt / foreground group"]
    C --> G{"Output parses correctly?"}
    G -->|No| H["Buffering, stderr, CRLF, ANSI/echo"]
    G -->|Yes| I["Exit status and data contract"]
    F --> J{"Ctrl+C or disconnect issue?"}
    J -->|Yes| K["SIGINT/HUP/TERM vs channel closure"]
    J -->|No| I
~~~

Ask five questions: **who spawns the process; what are fd 0/1/2; is there a controlling terminal; are raw bytes or signals expected; is output a terminal UI or machine-readable data?**

## 51. Read-only Bash diagnostic script

This script observes the current process without changing terminal settings, killing processes, or printing secrets:

~~~bash
#!/usr/bin/env bash
set -u

printf 'Bash PID=%s\n' "$BASHPID"

for fd in 0 1 2; do
    if [[ -t $fd ]]; then
        printf 'fd %s: TTY\n' "$fd"
    else
        printf 'fd %s: non-TTY\n' "$fd"
    fi
done

if [[ -t 0 ]]; then
    printf 'stdin tty: '
    tty
fi

if [[ -v TERM ]]; then
    printf 'TERM is set\n'
else
    printf 'TERM is not set\n'
fi

if [[ -r /dev/tty ]]; then
    printf '/dev/tty appears readable\n'
else
    printf '/dev/tty not readable by this check\n'
fi
~~~

### Limitations

`BASHPID`/`[[ -v TERM ]]` are Bash-specific. `-r /dev/tty` is only a pre-check and does not guarantee a later open succeeds. `TERM` being set does not prove a PTY exists. Never use this script to claim permissions or controlling terminals of **another process**.

### Running in different contexts

You can compare output when run from an interactive Bash terminal, with stdin `/dev/null`, in TTY-less CI, or inside an SSH remote session with a PTY. No root/sudo is needed to observe.

## 52. Remote SSH TTY check with a dummy host

If authorized to access a test host:

~~~bash
ssh -T user@remote.example.invalid '
  for fd in 0 1 2; do
    if test -t "$fd"; then
      printf "fd %s: TTY\n" "$fd"
    else
      printf "fd %s: non-TTY\n" "$fd"
    fi
  done
'
~~~

Compare against requesting a PTY (when local TTY/server permits):

~~~bash
ssh -t user@remote.example.invalid '
  tty
  for fd in 0 1 2; do
    if test -t "$fd"; then
      printf "fd %s: TTY\n" "$fd"
    else
      printf "fd %s: non-TTY\n" "$fd"
    fi
  done
'
~~~

### Test limits

- The remote shell must support `test`, `printf`, and `tty` as shown.
- `-t` does not guarantee the server grants a PTY.
- Transport/authentication can fail before the remote shell starts.
- PTY status does not prove how an app will handle Ctrl+C.
- Never disable SSH host-key verification just to run an exercise.

## 53. Scenario A: Works when SSH'd in manually, fails in CI with command not found

A developer opens interactive SSH and runs `mytool` successfully, yet:

~~~bash
ssh -T user@remote.example.invalid 'mytool'
~~~

reports not found.

**Hypothesis:** Interactive/login shells have a different PATH/profile/virtual environment than noninteractive remote commands; cwd may also differ. It is not necessarily a missing PTY.

**Diagnosis:** Check executable path, remote shell, startup files, cwd, and `PATH` in the **exact execution context**. Use absolute paths/explicit environment setup in automation. Allocate a PTY only when the tool genuinely needs an interactive terminal.

## 54. Scenario B: Remote app asks for password, CI has no TTY

A CI step calls:

~~~bash
ssh -t user@remote.example.invalid 'some-interactive-tool'
~~~

and gets "not a tty" or cannot enter input.

**Possibilities:** Local stdin has no TTY; `-t` could not allocate a PTY; server forbids PTYs; remote tool opens `/dev/tty`; CI has no human to answer prompts.

**Fix:** Prefer noninteractive flags/APIs and managed credentials; use `BatchMode=yes` for SSH automation; if human interaction is truly required, open an authorized terminal session. `-tt` does not replace users/passwords, grants no privileges, and can alter data streams.

## 55. Scenario C: JSON output breaks after adding `ssh -tt`

A CI script expects:

~~~bash
ssh -T user@remote.example.invalid 'app --json' | jq .
~~~

Yet when changed to `ssh -tt`, `jq` fails to parse.

**Possible causes:** Remote stderr/prompts mixed into PTY stdout, echoed input, ANSI progress bars, CRLF conversions, or the app switching to interactive display mode.

**Proper fix:** For JSON data use **non-PTY**, disable progress/color, and separate errors. If an app needs a TTY to start yet must emit machine-readable output, write output to a separate dedicated file/channel rather than fragiley "filtering out a few lines".

## 56. Scenario D: `docker exec -it` fails in CI

In a developer terminal, `docker exec -it demo-container sh` works. CI has no local TTY, so `-t` fails.

**Fix by goal:** For non-interactive commands, use `docker exec demo-container command`; to pipe stdin bytes, use `docker exec -i ...`; use `-it` only when an interactive terminal is genuinely available and required. Allocating a PTY grants no container permissions and does not fix missing binaries.

## 57. Scenario E: Closing SSH leaves the process running (or kills it)

A job launched over SSH may survive or terminate after disconnect. It depends on session leader/shell/job control/SIGHUP, stdin/out, `nohup`, tmux, service managers, app design, and disconnect behavior.

**Do not treat closing a window as a confirmed stop command.** For long-running jobs, use authorized service managers/schedulers, logs, health checks, and lifecycle controls. To cancel jobs, use verified APIs/remote process supervision rather than blindly sending Ctrl+C and assuming it stopped.

## 58. Scenario F: Ctrl+C has no effect on a remote command

In SSH without a PTY, local Ctrl+C does not make a remote terminal driver send SIGINT. The local SSH client may be interrupted while the remote process sees EOF/channel closure or keeps running depending on design.

**Keep distinct:** Ctrl+C (key), byte `0x03` (data), SIGINT (OS signal), channel closure (transport), and process shutdown (outcome). When automation needs cancellation, use supported remote job/process APIs with timeouts and cleanup policies instead of simulating keystrokes.

## 59. Worked practice exercises

The exercises below use simulated hosts, dummy inputs, and observational commands. Do not run remote commands on unauthorized hosts, send signals to other people's processes, change terminal settings without a recovery plan, or use real credentials to test TTY failures. Some commands require Bash/Unix-like utilities; Windows has its own semantics.
### Exercise 1 — TTY, PTY, and shell

**Question:** Are terminal emulator, PTY, and Bash the same process/concept?

**Answer:** No. A terminal emulator is the UI displaying text and capturing keys; a PTY is an emulated terminal interface with master/slave and terminal driver; Bash is a command interpreter that can run with or without a TTY.

### Exercise 2 — PTY master/slave

**Question:** In interactive SSH to Linux, which end of a PTY pair does the remote process usually read?

**Answer:** The **slave** side is attached to the process, while the SSH server manages the master side. The terminal driver processes terminal modes/signals per config.

### Exercise 3 — Checking stdin

**Task:** In Bash, check whether the current shell's stdin is a TTY.

**Answer:**

~~~bash
if [[ -t 0 ]]; then
    echo "stdin is TTY"
else
    echo "stdin is not TTY"
fi
~~~

`[[ -t ]]` is Bash-specific; do not assume stdout/stderr are also TTYs.

### Exercise 4 — `tty` reading a pipe

**Scenario:** In an interactive terminal, run `printf 'x\n' | tty`. Why does it print `not a tty`?

**Answer:** The **`tty` process's** stdin is a pipe; typing inside a terminal shell does not make every child's fd 0 a terminal.

### Exercise 5 — Redirected stdin yet controlling TTY exists

**Question:** If `tty < /dev/null` reports `not a tty`, can the process still have a controlling terminal?

**Answer:** Yes. `tty` checks its own stdin; `/dev/tty` can still represent the controlling terminal if one exists and is openable. The two checks are not identical.

### Exercise 6 — Python `isatty`

**Task:** Check whether Python's stdin and stdout are TTYs.

**Answer:**

~~~python
import sys
print(sys.stdin.isatty(), sys.stdout.isatty())
~~~

Results depend on each stream of that Python process.

### Exercise 7 — Node.js TTY detection

**Task:** In Node.js, check whether stdout is a TTY.

**Answer:**

~~~javascript
console.log(Boolean(process.stdout.isTTY));
~~~

`process.stdout.isTTY` is not guaranteed to be a strict Boolean `true`/`false` on all streams; coercing to Boolean here serves as a test indicator.

### Exercise 8 — What does Ctrl+C send?

**Question:** In a Linux remote PTY with `ISIG` enabled and a foreground job, what signal does Ctrl+C usually generate?

**Answer:** **SIGINT** to the foreground process group. It is not SIGTERM and does not always target a single PID.

### Exercise 9 — Is byte 0x03 SIGINT?

**Question:** Does sending byte `0x03` over an SSH `-T` stdin pipe turn into SIGINT for the remote program?

**Answer:** No. Without passing through a suitable terminal line discipline, it is input data; the app might interpret it itself, yet no default terminal-generated SIGINT occurs.

### Exercise 10 — Ctrl+Z

**Question:** What does Ctrl+Z normally do in an interactive Bash terminal?

**Answer:** Sends SIGTSTP to the foreground process group per terminal configuration; the shell can manage the job via `jobs`/`fg`/`bg`. In CI without PTY/job control, this no longer applies.

### Exercise 11 — Ctrl+D

**Question:** Is Ctrl+D a process termination signal like SIGTERM?

**Answer:** No. In canonical mode, it usually acts as an EOF indication depending on line-buffer state; on pipes/files, EOF happens when data ends or all writers close.

### Exercise 12 — Ctrl+\\

**Question:** When `ISIG` is enabled with common default mappings, what does Ctrl+\\ send?

**Answer:** SIGQUIT, whose default action differs from SIGINT and may produce a core dump depending on policy. Never use it casually to stop sensitive programs.

### Exercise 13 — Terminal mode

**Task:** Inspect terminal settings via the controlling TTY if present, without changing modes.

**Answer:**

~~~bash
stty -a < /dev/tty
~~~

Without a controlling terminal, the command may fail. Never run `stty raw`/`stty -echo` without a restore plan.

### Exercise 14 — Raw mode

**Question:** Why doesn't Ctrl+C always generate SIGINT when an editor controls the terminal?

**Answer:** The application may alter `ISIG`/terminal mode; Ctrl+C can then be delivered to the application as bytes for it to handle directly.
### Exercise 15 — Foreground process group

**Question:** In interactive Bash, does Ctrl+C target every child process of the shell or a specific group?

**Answer:** The terminal driver usually sends SIGINT to the controlling terminal's **foreground process group**, not automatically the shell's entire child tree.

### Exercise 16 — `SIGWINCH`

**Question:** When resizing an SSH terminal that has a PTY, which signal can a full-screen app receive?

**Answer:** SIGWINCH per terminal/window-size rules. Without a PTY, there is no default equivalent resize-event path.

### Exercise 17 — Buffering

**Scenario:** A program logs immediately in a terminal, yet output is delayed over SSH `-T` and a pipe.

**Answer:** Likely caused by buffering differences between TTY and pipe. Use the app's flush/line-buffering options rather than forcing a PTY when machine-readable output is needed.

### Exercise 18 — Newline conversion

**Question:** Why can a PTY transcript show CRLF/`\r` even when the app only prints `\n`?

**Answer:** Terminal output processing such as `ONLCR`, progress rendering, and echo can transform bytes. A PTY is unsuitable for byte-exact binary/data transfers.

### Exercise 19 — Default SSH remote command

**Question:** When running `ssh host 'uname -a'`, does OpenSSH always allocate a remote PTY?

**Answer:** No. For remote commands, no PTY is allocated by default unless flags/config request it and the server allows it.

### Exercise 20 — `ssh -t` vs. `ssh -T`

**Task:** Pick the OpenSSH option when the remote tool needs an interactive terminal; and when only retrieving machine-readable JSON.

**Answer:** Consider `-t` for interactive programs needing a TTY; use `-T` for data output/automation needing no terminal. Still check stdin, auth, and server policy.

### Exercise 21 — `ssh -tt`

**Question:** Does `-tt` guarantee the server grants a PTY or invent an interactive keyboard in CI?

**Answer:** No. It forces the client to request a PTY per client policy; it neither overrides server policy nor provides a human user in CI.

### Exercise 22 — PTY and stderr

**Scenario:** `ssh -tt host 'cmd' >out 2>err`, yet remote stderr output ends up inside `out`.

**Answer:** When remote stdout/stderr both attach to the PTY slave, bytes merge into the same PTY master stream. Local `2>err` mainly captures local SSH client stderr. Use non-PTY when data and errors must stay separate.

### Exercise 23 — SSH stdin pipe

**Task:** Send two lines to remote `cat` without allocating a PTY.

**Answer:**

~~~bash
printf 'a\nb\n' | ssh -T user@remote.example.invalid 'cat'
~~~

Only valid with an authorized host. No `-t` is needed to pass stdin data.

### Exercise 24 — `ssh -n`

**Question:** Why can SSH inside a loop reading `hosts.txt` drop remaining lines?

**Answer:** The SSH client can read the loop's stdin. When the remote command needs no input, use `ssh -n -T ...` or `/dev/null` stdin as appropriate.

### Exercise 25 — BatchMode

**Task:** In SSH automation, prevent the client from interactively prompting for a password if credentials are missing.

**Answer:**

~~~bash
ssh -n -T -o BatchMode=yes user@remote.example.invalid 'true'
~~~

Use only when authorized with valid auth/trust config. It does not make the remote program itself noninteractive.

### Exercise 26 — App reading `/dev/tty`

**Question:** Why does `printf 'answer\n' | program` fail to answer a prompt if the program opens `/dev/tty`?

**Answer:** The program does not read the stdin pipe for that prompt; it opens the controlling TTY. Without a TTY, it can fail. Use the tool's noninteractive flag/API rather than guessing key protocols.

### Exercise 27 — SIGHUP

**Scenario:** Closing SSH sometimes stops the remote process and sometimes leaves it running. Is this a contradiction?

**Answer:** No. PTY hangup/SIGHUP, shell job handling, child process session/IO, and handlers all differ. There is no guarantee all jobs die or survive after disconnect.

### Exercise 28 — tmux vs. nohup

**Question:** Do `tmux` and `nohup` serve the exact same function?

**Answer:** No. `tmux` manages terminal sessions/PTYs via a server; `nohup` changes SIGHUP disposition for a command. Neither replaces a service manager for production lifecycles.
### Exercise 29 — Docker exec

**Task:** Pick the proper Docker exec flags to (a) open an interactive shell; (b) run a command only; (c) pipe text via stdin.

**Answer:** (a) `docker exec -it container sh`; (b) `docker exec container command`; (c) `producer | docker exec -i container consumer`. Commands require an actual container/tool and proper permissions.

### Exercise 30 — Docker exec -it in CI

**Scenario:** A job has no local TTY, and `docker exec -it` reports `the input device is not a TTY`.

**Answer:** Do not force a PTY without an interactive UI. Drop `-t`; keep `-i` if sending stdin data. Use a TTY only when the environment supports it and the tool genuinely requires it.

### Exercise 31 — Kubernetes exec

**Task:** Run a non-interactive command inside an authorized pod without requesting a PTY.

**Answer:**

~~~bash
kubectl exec demo-pod -- sh -c 'printf "ready\n"'
~~~

Depends on RBAC, pod state, and image having `sh`. When piping input, use `kubectl exec -i ...`.

### Exercise 32 — `TERM` and PTY

**Question:** Does `TERM=xterm-256color mytool` allocate a PTY?

**Answer:** No. It sets an environment variable describing terminal capabilities; `isatty` still reflects the actual stream.

### Exercise 33 — Windows ConPTY

**Question:** Are ConPTY on Windows and Unix termios/PTY/job-control signals the same?

**Answer:** No. ConPTY/Windows Console have separate interfaces and control events despite supporting terminal emulation. Never equate Windows Ctrl+C with terminal-generated POSIX SIGINT to a foreground process group.

### Exercise 34 — PowerShell remoting

**Question:** Does `Invoke-Command` over PS remoting always provide a Linux-style PTY?

**Answer:** No. PS remoting uses its own serialization/stream/RPC semantics depending on transport/host. `stty` is not a default tool in Windows PowerShell remoting.

### Exercise 35 — Terminal escape injection

**Scenario:** An untrusted remote log causes the terminal to clear displayed text when `cat` runs.

**Answer:** The file may contain ANSI/OSC control sequences. Use safe viewers/plain output/sanitizers and protect logs; do not treat terminal rendering as raw bytes.

### Exercise 36 — SIGPIPE

**Question:** Which signal can a producer receive when its output reader closes?

**Answer:** SIGPIPE or `EPIPE` error depending on signal disposition/OS. This is not Ctrl+C, nor does it prove the producer lacked a TTY.

### Exercise 37 — Signals from a CI runner

**Question:** When a CI job is canceled, is it guaranteed identical to a user pressing Ctrl+C in a PTY?

**Answer:** No. The runner may send TERM/KILL or use its own supervisor/container policy. Apps must support runtime cancellation/cleanup and have recovery for forced termination.

### Exercise 38 — Merged PTY stderr breaks JSON

**Scenario:** `ssh -tt host 'tool --json' | jq .` fails to parse, while `ssh -T` succeeds.

**Answer:** PTY output can contain stderr, prompts, ANSI escapes, or CRLF. For machine-readable data, use non-PTY and plain-output flags on the tool.

### Exercise 39 — Buffered stdout

**Scenario:** Remote logs only appear when the app exits in non-PTY mode.

**Answer:** Likely runtime/application buffering when stdout is a pipe. Use the program's flush/line-buffering options; PTY is not the default fix.

### Exercise 40 — Distinguishing four events

**Task:** Distinguish the Ctrl+C keystroke, byte 0x03, SIGINT, and SSH disconnect.

**Answer:** Ctrl+C is an input action; byte 0x03 is data that a terminal driver may interpret; SIGINT is an OS signal; disconnect is a transport/session event that can lead to other signals/EOF depending on environment. They are related yet distinct.

## 60. Safe terminal and remote-command design checklist

- [ ] I distinguish terminal emulator, TTY, PTY, shell, and process.
- [ ] I know virtual consoles differ from pseudo-terminals.
- [ ] I understand PTY master/slave and terminal drivers.
- [ ] I know stdin/stdout/stderr can point to different kinds of objects.
- [ ] I do not assume stdin is a TTY just because output appears on screen.
- [ ] I know `test -t 0`, `test -t 1`, and `test -t 2` test each descriptor independently.
- [ ] I understand `/dev/tty` refers to the controlling terminal, not necessarily stdin.
- [ ] I know `isatty`/`isTTY` is a runtime fact for mode selection, not a privilege.
- [ ] I distinguish canonical/cooked mode from raw/noncanonical mode.
- [ ] I understand `ECHO`, `ICANON`, `ISIG`, and their effect on input.
- [ ] I do not treat byte 0x03 in a pipe as a SIGINT signal.
- [ ] I know Ctrl+C usually generates SIGINT for the foreground process group under matching terminal modes.
- [ ] I distinguish foreground process groups from parent/child process trees.
- [ ] I know Ctrl+Z usually relates to SIGTSTP, and Ctrl+\ to SIGQUIT.
- [ ] I know Ctrl+D is an EOF indication, not SIGTERM.
- [ ] I do not assume `fg`/`bg` job control exists in noninteractive CI shells.
- [ ] I understand `SIGWINCH` and terminal/window resizing.
- [ ] I do not run `stty raw`/`stty -echo` without a way to restore state.
- [ ] I know `TERM` and `COLUMNS` neither allocate a PTY nor resize the kernel terminal.
- [ ] I understand buffering can differ between TTYs, pipes, and files.
- [ ] I avoid PTYs for byte-exact data/binary transfers.
- [ ] I recognize CRLF, carriage returns, echo, and ANSI escapes in PTY transcripts.
- [ ] I know SSH remote commands usually do not allocate a PTY by default.
- [ ] I distinguish `ssh -t`, `ssh -tt`, `ssh -T`, and `ssh -n`.
- [ ] I understand `-tt` neither bypasses server policy nor creates an interactive user in CI.
- [ ] I do not force a PTY for JSON/CSV or logs needing separate stdout and stderr.
- [ ] I know remote stderr can merge into PTY stdout.
- [ ] I use `ssh -n` to stop loops from losing stdin when remote commands need no input.
- [ ] I choose `BatchMode=yes` when SSH automation must fail rather than prompt for credentials.
- [ ] I distinguish SSH client prompts from remote program prompts.
- [ ] I never pass passwords on command-line arguments to bypass TTY requirements.
- [ ] I understand remote `sudo` may need a TTY yet still grants no new permissions.
- [ ] I do not assume local Ctrl+C without a PTY creates remote SIGINT.
- [ ] I distinguish SIGHUP, SIGINT, SIGTERM, and SIGPIPE/EPIPE.
- [ ] I do not use SSH disconnect as a confirmed stop command.
- [ ] I distinguish `nohup`, `tmux`/`screen`, and service managers.
- [ ] I use lifecycle controls and timeouts for long-running jobs.
- [ ] I understand `docker exec -i` keeps stdin, `-t` allocates a PTY; `-it` is unneeded for batch jobs.
- [ ] I do not use `kubectl exec -it` when CI only needs a command/stream.
- [ ] I do not use TTYs to fix RBAC, missing binaries, or wrong PATH.
- [ ] I distinguish Windows ConPTY/console events from POSIX termios/signals.
- [ ] I do not treat PowerShell remoting as a Unix-style PTY.
- [ ] I verify remote OS, shell, and launcher before picking quoting/commands.
- [ ] I do not treat terminal rendering as a trustworthy raw byte log.
- [ ] I sanitize escape sequences from untrusted remote output.
- [ ] I protect terminal/session recordings and keep secrets out of transcripts.
- [ ] I use plain/no-progress output for automation when supported.
- [ ] I inspect actual exit statuses and distinguish signals from stream closures.
- [ ] I implement cleanup, timeouts, and recovery for forced termination.
- [ ] I only invoke remote commands/container exec within authorized scope.

## 61. Takeaways

**A TTY/PTY is a stateful I/O layer, not merely a terminal window.** On Unix-like systems, PTY master/slave and the terminal driver handle canonical input, echo, window resize, and special characters into signals for the foreground process group. Ctrl+C in an SSH session with a PTY normally maps to remote SIGINT; the exact same `0x03` byte sent through a non-PTY stdin pipe remains plain data unless the application interprets it. Ctrl+D is an EOF indication, Ctrl+Z usually relates to SIGTSTP, and SIGWINCH arrives on resize. Behavior depends on terminal mode and runtime.

**Choose a PTY based on the remote command's genuine need.** SSH `-t` requests a PTY, `-tt` forces the request without overriding server policy, `-T` disables PTY, and `-n` skips reading local stdin. TUIs, pagers, and password prompts may need a terminal; JSON, CSV, binary, and batch output usually fit non-PTY better. A PTY can echo input, convert newlines, inject ANSI escapes into logs, and merge remote stderr with stdout. `TERM` only describes capabilities and does not allocate a terminal device.

**Signals and process lifecycles are not identical.** Ctrl+C, SIGINT, SIGHUP, SIGTERM, SIGPIPE, SSH channel closure, and actual remote process termination all have distinct conditions. `nohup`, `tmux`, and service managers solve different layers of the problem and do not completely substitute for one another. In TTY-less CI/containers, use explicit inputs, noninteractive flags, and cancellation/timeout/cleanup APIs instead of sending control keys into a stream that may not be a terminal.

**Windows has a different terminal model from POSIX.** ConPTY/Windows Console provide terminal emulation, yet console control events and PowerShell remoting are not POSIX job control/termios. When moving across Bash, PowerShell, WSL, Docker, Kubernetes, and SSH, identify the OS, shell, launcher, and stream attachments before drawing conclusions from a `not a tty` message.

**A sound diagnostic process** starts by determining: where the program reads stdin from; whether a controlling TTY exists; which process group is foreground; whether stdout/stderr travel over pipes or a PTY; and what should happen when the connection closes. Gather read-only evidence, choose the right output mode, keep secrets out of terminal transcripts, and manage remote jobs through verified mechanisms. Answering those questions makes remote terminals predictable, automatable, and safer.
