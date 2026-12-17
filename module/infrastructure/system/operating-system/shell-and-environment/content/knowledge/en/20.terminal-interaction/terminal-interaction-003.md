# Ctrl-C, Ctrl-D, Ctrl-Z, and Environment-Specific Meanings

## 1. Three similar-looking key combinations with different underlying mechanics

When learning the command line, users often memorize a quick rule: **Ctrl+C to stop, Ctrl+D to exit, Ctrl+Z to pause**. This rule of thumb is helpful when starting out in an interactive Unix terminal, but it is not a universal contract across all environments. The three combinations rely on different underlying mechanisms:

- **Ctrl+C** is typically the *interrupt* character recognized by a Unix terminal, generating **SIGINT** for the foreground process group. It does not simply mean "close the window" or "always kill the process".
- **Ctrl+D** is typically the *end-of-file* character in line-oriented mode on a Unix terminal. It acts on **read operations**, not an OS signal called "SIGEOF".
- **Ctrl+Z** is typically the *suspend* character on a Unix terminal with signal mode enabled: the terminal sends **SIGTSTP** to the foreground process group. On Windows `cmd.exe`, however, Ctrl+Z is traditionally used as an **end-of-input marker** in some contexts, rather than a command to background a job.

This lesson belongs to the **Terminal Interaction** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module: mastering the shell, quoting, paths, environment variables, I/O streams, pipelines, exit codes, and processes; and distinguishing Bash from PowerShell for safe, testable automation. The goal here is not just memorizing keystrokes, but identifying **who receives the key, which terminal mode is active, and whether the effect hits data or processes**.

### 1.1. Initial comparison table

| Key combo | Unix terminal in common mode | Event type | Typical effect |
| --- | --- | --- | --- |
| **Ctrl+C** | `intr` character, usually `^C` | **SIGINT** signal when `ISIG` is on | Requests interrupting the foreground process group |
| **Ctrl+D** | `eof` character, usually `^D` | Controls **stdin read** when `ICANON` is on | Completes a read; may cause the app to observe EOF |
| **Ctrl+Z** | `susp` character, usually `^Z` | **SIGTSTP** signal when `ISIG` is on | Requests stopping the foreground process group |

This table describes **common Unix terminal configurations**, not an absolute law for all terminal emulators, full-screen apps, Windows shells, or programs that change their input modes. Users can also remap control characters.

### 1.2. Five layers to distinguish

```mermaid
flowchart TD
    K["Keyboard: Ctrl+C / Ctrl+D / Ctrl+Z"] --> E["Terminal emulator / terminal frontend"]
    E --> T{"Terminal device / pty and termios"}
    T -->|"ISIG, control characters"| S["Signal to foreground process group"]
    T -->|"ICANON, VEOF"| R["State of read(stdin)"]
    T -->|"Raw mode or other mode"| B["Bytes / key sequences handled by program"]
    S --> P["Shell and foreground process"]
    R --> P
    B --> P
    P --> O["Outcome: continue, stop, exit, or custom handling"]
```

The **application** layer still decides how to handle data or signals: a shell might print a new prompt, an editor might run a custom command, and an application with a SIGINT handler might clean up and keep running.

## 2. Distinguishing terminal, shell, application, and stdin

A **terminal emulator** (such as a graphical terminal window) provides the display and I/O interface. On Unix, an interactive session typically uses a **pseudo-terminal (pty)**, backed by the kernel terminal driver and its *line discipline* settings. The **shell** (Bash, zsh, dash...) is a command-reading program; it is only one of the programs that can occupy the foreground.

**stdin** (*standard input*, file descriptor 0 by Unix convention) can come from a terminal, a file, or a pipe. A key you press in the terminal window **does not automatically enter stdin** of a program reading a file:

```sh
# In this command, cat's stdin comes from a file, not the keyboard:
cat < 'notes.txt'
```

If the file does not exist, the command fails. Conversely:

```sh
# Without redirection, cat normally inherits the shell's stdin:
cat
```

In an interactive Unix terminal in line mode, you can type text followed by Enter, then press Ctrl+D on an empty line to end input to `cat`. If `cat` is fed by a pipe, EOF comes from **the write end of the pipe closing**, not from the user pressing a key combo.

### 2.1. Foreground process group: who receives Ctrl+C and Ctrl+Z?

In a shell with *job control*, each foreground pipeline normally belongs to its own **process group**. The terminal device tracks a **foreground process group ID (TPGID)**. When the terminal generates SIGINT or SIGTSTP, the target is normally the **foreground group**, not just the PID of the last command.

```mermaid
flowchart LR
    T["Controlling terminal"] -->|"SIGINT / SIGTSTP"| G["Foreground PGID"]
    G --> P1["Pipeline stage A"]
    G --> P2["Pipeline stage B"]
    G --> P3["Pipeline stage C"]
    H["Interactive shell"] -.->|"Assigns foreground / collects status"| G
```

If pipeline stages share the same group, one Ctrl+C can deliver SIGINT to multiple processes simultaneously. However, applications can install custom handlers, change process groups/sessions, or spawn additional processes, so **Ctrl+C is not guaranteed to stop every child/descendant** of a workflow.

### 2.2. Prompt waiting for a command vs. a running application

At the Bash prompt, the shell usually handles Ctrl+C directly by discarding the current command line or printing a fresh prompt. While a foreground job is running, the shell typically hands foreground control to the job's group, and SIGINT targets that group.

**Example:**

```text
$ sleep 30
^C
$
```

This illustrates a simulated Unix terminal session, not fixed output on every system. `^C` may or may not be echoed depending on echo settings; `sleep` may terminate via its default SIGINT behavior.

### 2.3. Applications can read keys directly

Full-screen editors, shell line editors, and terminal UIs can put the device into **noncanonical** or *raw mode*, or install their own key/signal handlers. In those contexts:

- Ctrl+D can mean **delete character**, **scroll screen**, **exit application**, or literal data depending on the app.
- Ctrl+Z can be handled by the app or still trigger a stop signal if `ISIG` remains enabled.
- Ctrl+C can be intercepted for cleanup, canceling an internal task, or interpreted differently.

Therefore, before pressing a key combo, verify whether you are at a **shell prompt, inside a foreground command, or inside a custom terminal UI**.

## 3. Ctrl+C in Unix: SIGINT is an interrupt request

When a Unix terminal device is configured with `^C` as the `intr` character and `ISIG` signal generation is enabled, the terminal driver normally sends **SIGINT** to the foreground process group.

**SIGINT** has the default action of terminating the process on standard Unix systems. However, an application can install a signal handler, block, or ignore SIGINT where permitted. Consequently:

- Ctrl+C **is not a "force kill" button** equivalent to SIGKILL.
- Ctrl+C **does not automatically erase or roll back** partial changes already made.
- A process may have written partial data before being interrupted.
- The exit code seen by the caller depends on the shell, process state, and how the application exits.

### 3.1. Safe testing with a lightweight command

In a test Unix/Bash terminal:

```bash
sleep 30
```

Press **Ctrl+C** while `sleep` is in the foreground. Normally, `sleep` terminates and the shell returns to the prompt. Immediately afterward, run:

```bash
status=$?
printf 'Status of the terminated command: %s\n' "$status"
```

in Bash, the result is typically **130** (following the common shell convention `128 + signal number SIGINT=2`). **Do not turn 130 into an absolute contract across all shells, Unix variants, or applications.** If an app catches SIGINT and calls `exit 7`, the caller may observe code 7.

**Important:** save `$?` immediately after the command you want to inspect; any intervening `printf` or other command will overwrite it.

### 3.2. Ctrl+C with pipelines

```bash
yes demo | head -n 5
```

This is just a short pipeline example that finishes automatically once `head` reads enough lines. When the consumer closes the pipe early, the producer can receive **SIGPIPE**, not necessarily SIGINT. Do not infer that every early-ending pipeline was interrupted by Ctrl+C.

For a long-running pipeline in a terminal with job control, Ctrl+C is normally sent to the **foreground group**, while the **overall pipeline status** in POSIX sh defaults to the last stage's status. Bash supports `PIPESTATUS` and `pipefail` for finer inspection, though they are not mandatory in every `/bin/sh`.

### 3.3. Ctrl+C may only cancel one operation inside a program

Some interactive programs or shells use SIGINT to **cancel the current operation**, keep the process alive, and return to their own prompt. For instance, an interpreter reading commands might report "Interrupted" and continue waiting for the next command. You cannot assume a PID vanished just because you saw `^C`.

If the task involves writing files or databases, verify task status and data completeness rather than assuming "interrupted means safe".

### 3.4. Ctrl+C is different from `kill` targeting a PID

A Unix command such as:

```sh
# Illustration only: never send to an unverified PID
# kill -s INT "$known_pid"
```

sends SIGINT to **one specific PID** (if it exists and permissions allow), unlike a keystroke at the controlling terminal. Ctrl+C from a terminal can target the **entire foreground process group**. To stop a job accurately, distinguish process IDs, group IDs, and the current shell's job-management tools.

## 4. Ctrl+D in Unix: EOF is not a signal

The fundamental difference: when a terminal is in **canonical input** mode (`ICANON` enabled) and `VEOF` is mapped to `^D`, Ctrl+D is handled by the terminal driver as an **end-of-input marker**. It **does not send SIGINT, SIGTERM, or a signal named EOF** to the process.

In programming, **EOF (*end-of-file*)** is the condition a read operation encounters when no more input data exists. A program calling `read()` can receive **0 bytes** to indicate EOF under the corresponding conditions. Higher-level programs like `cat`, `read`, or a shell decide whether to continue, close the file, or exit upon encountering that condition.

### 4.1. Ctrl+D on an empty input line

In a Unix terminal in normal line mode:

```bash
cat
```

Right at the start of an input line with **no characters yet**, press **Ctrl+D**. `cat` typically observes EOF on stdin and exits, returning you to the shell. This effect is completely different from Ctrl+C: the program exits via its **normal end-of-data path**, not due to SIGINT.

For example, `cat` normally exits with code **0** when it finishes reading stdin without errors. By contrast, if you interrupt it with Ctrl+C, the shell normally observes a SIGINT-related exit status. Both return the prompt, yet **success/failure semantics and mechanisms differ**.

### 4.2. Ctrl+D when characters have been typed without Enter

Suppose you run `cat` and type:

```text
hello
```

but **have not pressed Enter**. In canonical mode, if you press Ctrl+D after those typed characters, the terminal can **deliver the pending bytes to the reading program immediately**, without a newline; the program does not necessarily see EOF on that read. If you press Ctrl+D a second time on the now-empty line, the program can observe EOF.

That is why Ctrl+D is **not a "force quit" shortcut**. It is an input delimiter control, and the program may continue reading after receiving the buffered data.

### 4.3. Why isn't byte `0x04` delivered as data?

In canonical mode with `VEOF` active, the terminal driver **recognizes the control character** and uses it to decide when to complete the read. The application does not necessarily receive an EOT `0x04` byte in its returned buffer.

In *raw mode* or other configurations, Ctrl+D may be delivered to the application as a **control byte or key event**; its behavior then depends on the program. Saying "Ctrl+D always sends EOF to every application" is inaccurate.

### 4.4. EOF is not a physical "file deleted" event

All of these situations can produce an EOF condition, yet they stem from different causes:

| stdin source | When does a program typically observe EOF? |
| --- | --- |
| Canonical terminal | `VEOF` is triggered at an appropriate input boundary |
| Regular file | Reached the end of data at the current file offset |
| Pipe | No bytes remain to read and **all relevant write ends are closed** |
| FIFO | Depends on open/closed ends, especially writers |
| Socket/stream | Peer closes its write half or corresponding stream termination occurs |

EOF does not emit a signal to the program. **The reader decides** how to react when a read returns no more data.

## 5. Ctrl+D at the shell prompt and in scripts using `read`

In interactive Bash, when the prompt is waiting for a new command and **the command line is empty**, Ctrl+D is usually interpreted by the shell's line editor as **EOF**, which can cause the shell to exit the current session. However, behavior still depends on shell options and how the editor binds keys.

### 5.1. Bash's `ignoreeof` option

Bash has an `ignoreeof` option. In some configurations, pressing Ctrl+D at an empty prompt does not immediately exit Bash, instead displaying a reminder or requiring an explicit exit.

In **a test Bash session**, you can inspect it:

```bash
shopt -p ignoreeof
```

This command only **inspects** the setting. Not every shell supports `shopt`: it is a Bash builtin. To intentionally end an interactive shell, type `exit` or follow the active application's documented quit command rather than relying blindly on a single keystroke.

**Distinction:** Ctrl+D at a **shell prompt** can cause the shell to exit; Ctrl+D inside a program **reading stdin** normally affects only that program. There is no rule that one Ctrl+D always closes the entire terminal emulator.

### 5.2. The `read` command in POSIX sh

Place the following in `read-once.sh`:

```sh
#!/bin/sh

printf 'Enter a line (Ctrl+D on empty line for EOF): ' >&2
if IFS= read -r line; then
    printf 'DATA=<%s>\n' "$line"
    exit 0
else
    read_status=$?
    printf 'Could not read complete line; read status=%s\n' "$read_status" >&2
    exit "$read_status"
fi
```

In an interactive terminal:

```sh
sh ./read-once.sh
```

If you type `hello` and press Enter, `read` normally succeeds and prints `DATA=<hello>`. If you send EOF before typing anything, `read` returns nonzero and the script enters the EOF/error branch.

**Important note:** a failing `read` does not automatically prove "there was no data". For instance, the final line of a file may contain data **without a trailing newline**, causing `read` to assign partial or full content to the variable before returning EOF status. If the final line must be kept, use an explicit policy.

### 5.3. Iterating a final line without a newline

Common POSIX shell pattern:

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf 'LINE=<%s>\n' "$line"
done < 'input.txt'
```

Explanation:

- `IFS=` preserves leading/trailing whitespace while reading.
- `read -r` prevents backslashes from acting as `read` escape characters.
- `[ -n "$line" ]` handles a final line with content but no trailing newline.
- `< 'input.txt'` feeds stdin from a **file**, so keyboard Ctrl+D does not control the loop's EOF.

If the file is empty or contains no lines, the loop prints nothing. If the final line is an empty string with no newline, there are no bytes representing a separate data line; that is a format limitation, not a Ctrl+D bug.

### 5.4. `Ctrl+D` does not close the write end of an arbitrary pipe

```sh
printf 'one\ntwo\n' | cat
```

Here, `cat` reads stdin from a **pipe**; EOF arrives when producer `printf` finishes, the pipe write ends close, and all data has been read. Pressing Ctrl+D in the terminal window does not inject an "EOF message" through the pipe to `cat`.

If a foreground program **explicitly opens the controlling terminal** or has its own input interface, that is a separate relationship to analyze via actual file descriptors rather than inferring from pipeline stdin.

## 6. Ctrl+Z in Unix: SIGTSTP and a *stopped* process

When a terminal has `ISIG` enabled and `susp` is mapped to `^Z`, Ctrl+Z requests sending **SIGTSTP** to the foreground process group. Unlike SIGINT's default termination action, SIGTSTP normally **temporarily suspends** the process.

A *stopped* process ceases executing application code as if running, yet **it has not terminated**. It may still hold memory, file descriptors, locks, sockets, or other resources. Therefore:

- Ctrl+Z **does not delete the job**.
- Ctrl+Z **does not "background" the job in the sense of continuing to run**; it normally **suspends** the foreground job.
- `bg` or `fg` (or an appropriate SIGCONT) is required for the job to continue.
- A stopped job is not a job that has returned a **completion exit code**.

### 6.1. Controlled interactive example

In a **test Bash terminal** with job control:

```bash
sleep 60
```

While `sleep` is running in the foreground, press **Ctrl+Z**. Bash may print something like:

```text
[1]+  Stopped                 sleep 60
```

The shell has now reclaimed the foreground and can accept commands. Inspect:

```bash
jobs
jobs -l
```

If you want `sleep` to resume running in the background:

```bash
bg %1
```

If you want to bring the job back to the foreground:

```bash
fg %1
```

Once it is back in the foreground, you can press **Ctrl+C** to terminate the test process. Only use job number `%1` when `jobs` in **that exact shell** confirms it is the `sleep` you created; another job number might belong to an important task.

### 6.2. `bg` is not the same as `&`

- `sleep 60 &` **starts** a job in the background from the outset.

- `Ctrl+Z` on a foreground `sleep 60` normally **stops** the job.

- `bg %1` requests **resuming a stopped job in the background**; the job is now running again.

- `fg %1` brings the job to the foreground and normally resumes it if it was stopped.

These three actions differ in timing, running/stopped state, and access rights to the controlling terminal.

### 6.3. SIGTSTP vs. SIGSTOP

**SIGTSTP** is a job-control stop signal that a program may handle or ignore under permitted conditions. **SIGSTOP** is a forced stop signal that cannot be caught, ignored, or blocked under POSIX rules. Ctrl+Z normally involves **SIGTSTP**, not SIGSTOP.

When an interactive program needs to save UI state before suspending, it can handle the appropriate signal. Not every application does this; never treat Ctrl+Z as a data-saving mechanism.

### 6.4. Background jobs can stop when attempting to read the terminal

A job in a background process group trying to read from the controlling terminal can receive **SIGTTIN** and be stopped. Therefore:

```bash
# Illustration only; do not run without knowing what the command reads:
# interactive_program &
```

is rarely a safe way to run a program that expects passwords, confirmations, or interactive file editing. Supply structured input or use an appropriate foreground session.

**Mini-conclusion:** Ctrl+Z concerns **process/job state in a Unix terminal**, not a universal command for all asynchronous programs across every OS.

## 7. Terminal configuration with stty

On Unix, `stty` lets you view or modify terminal settings via the `termios` mechanism. To **inspect only** in a lab terminal:

```sh
stty -a
```

Example output typically includes `intr`, `eof`, `susp`, `isig`, `icanon`, and `echo`. Names, ordering, values, and supported features vary across Linux, BSD/macOS, and specific configurations.

| Attribute | Common meaning |
| --- | --- |
| `ISIG` | Enables control characters to generate signals such as SIGINT/SIGTSTP |
| `ICANON` | Enables line-oriented input processing |
| `ECHO` | Controls whether the terminal echoes typed characters |
| `VINTR` | Interrupt character, usually `^C` |
| `VEOF` | End-of-file character in canonical mode, usually `^D` |
| `VSUSP` | Suspend character on supported systems, usually `^Z` |

Because `ISIG` and `ICANON` are **separate** modes, a program can read input character-by-character while the terminal still generates signals, or conversely, receive control characters directly when signal generation is disabled. You cannot deduce a key's behavior simply from whether the UI draws text or reads single characters.

### 7.1. Do not experiment with changing the interrupt key on an active work session

An application may temporarily remap `intr` or turn off `echo`. The example below **illustrates syntax only and is discouraged from running**:

```sh
# DO NOT RUN in an active work terminal:
# stty intr ^X
```

Mistaken `stty` changes can leave a terminal unable to show typed text or recognize familiar keys. `stty sane` sometimes restores common settings, though it does not guarantee restoring **every original value**. An interactive program should save the old settings and restore them on exit or handled signals.

### 7.2. Check for a terminal before invoking `stty`

```sh
if [ -t 0 ]; then
    printf 'stdin is a terminal\n'
else
    printf 'stdin is not a terminal\n'
fi
```

`[ -t 0 ]` tests **fd 0**; it does not mean every file descriptor is attached to a terminal, or that the app necessarily has a suitable controlling terminal. *Full-screen* programs can switch to **noncanonical/raw mode**, keeping keys for themselves. If a program crashes before restoring the terminal mode, the user may face unusual input behavior.

## 8. SSH, integrated terminals, and terminal multiplexers

A single keystroke may travel through multiple layers: your keyboard, terminal emulator, IDE pane, SSH client, remote pseudo-terminal, and foreground program. Not every layer passes every key combination verbatim to the next.

### 8.1. SSH with pseudo-terminal allocation

When SSH opens an interactive session with a **pty**, Ctrl+C/D/Z normally behave similarly to a regular Unix terminal on the **remote host**, provided the client does not intercept the keys and terminal modes are configured properly.

```sh
# Illustration; no need to connect while reading:
# ssh user@example-host
```

If you run `sleep 30` in a remote shell and press Ctrl+C, the signal is normally generated by the **remote** terminal for the remote session's foreground process group. Remote PIDs/PGIDs are **not** the local SSH client's PID/PGID.

### 8.2. SSH without pseudo-terminal allocation

```sh
# Illustration of a remote command without a tty:
# ssh -T user@example-host 'some-command'
```

In this case, stdin/stdout typically travel over a data channel rather than a remote controlling terminal. Local Ctrl+D does not automatically become **VEOF on a nonexistent remote terminal**: the EOF seen by the remote program depends on how the SSH client closes or forwards stdin.

Similarly, Ctrl+C may be handled by the client using its own mechanism instead of guaranteeing SIGINT delivery to a remote foreground process group. Serious automation needs explicit cancellation protocols, timeouts, or supervisors.

### 8.3. Integrated terminals in IDEs/web interfaces

An integrated terminal can provide a real pty to the shell, yet the UI may **intercept shortcuts before the terminal receives them**. Ctrl+C is sometimes used to copy selected text; Ctrl+D or Ctrl+Z may also have software- or OS-specific meanings.

When a key combo "does nothing", check **keyboard focus**, text selection, copy mode, whether a pty exists or only a log pane, and which program is in the foreground. Do not judge solely by a window looking like a terminal.

### 8.4. tmux/screen are not synonymous with job control

A terminal multiplexer like `tmux` or `screen` creates and manages multiple pseudo-terminals. It may reserve certain key combinations for its own commands, forwarding remaining keys to the program inside the pane per its configuration.

**Detaching** from a multiplexer session differs from **Ctrl+Z**: detaching disconnects the user interface from a session that can keep running, whereas Ctrl+Z on a Unix terminal usually requests **stopping** the foreground process group.

Likewise, pressing Ctrl+D at a shell prompt inside one pane can send EOF to that shell and exit it; that does **not** mean every pane or the multiplexer server must terminate.

## 9. Files, pipes, and stdin: Ctrl+D does not mean "close every stream"

A program reading from file descriptor 0 (stdin) can receive data from a terminal, file, or pipe. **EOF is determined by the input source**, not by a human pressing Ctrl+D somewhere.

### 9.1. Redirecting stdin from a file

```sh
cat < 'input.txt'
```

- `cat` reads stdin from a **file**, not the keyboard. If the file does not exist, the shell may fail immediately when setting up redirection.

- Pressing Ctrl+D in the terminal does not make `cat` see EOF; EOF occurs when the end of the file is reached.

- If the foreground command still belongs to the controlling terminal's process group, Ctrl+C may **still send SIGINT to the group** even though the program's stdin comes from a file.

This separation between **data source** and **terminal signal mechanism** explains why Ctrl+C and Ctrl+D are not interchangeable.

### 9.2. When a producer finishes, the consumer sees EOF as appropriate

```sh
printf 'one\ntwo\n' | cat
```

The reader `cat` sees EOF once all data in the pipe has been read and **no open pipe write ends remain**. If another process still holds the write end open, the consumer can keep waiting even after the main producer exits.

Ctrl+D on the keyboard does not inject a VEOF character into arbitrary pipes. This is a matter of file descriptors and producer lifecycles, not keyboard shortcuts.

### 9.3. Long pipelines and readers closing early

```sh
yes demo | head -n 3
```

This command prints a few lines and normally terminates once `head` has enough data. `yes` may receive **SIGPIPE** when the read end closes; that is not proof that the user pressed Ctrl+C.

In a POSIX shell, pipeline status usually reflects the last stage. If you need to know whether the producer succeeded, use an appropriate per-stage checking strategy. Bash offers `pipefail` and `PIPESTATUS`, though they should not be assumed available in every `/bin/sh`.

### 9.4. Background jobs cannot freely read from the terminal

Under Unix job control, a background process group attempting to read the controlling terminal can receive SIGTTIN and **be stopped**. Pressing Ctrl+D at the shell prompt does not "deliver EOF" to a waiting background process.

If a program needs user input, bring it to the foreground when appropriate or design its input via **arguments, files, pipes, or a control protocol**.

## 10. Non-interactive scripts, CI, and services: shortcuts are not an API

In scripts run by cron, CI, service managers, or containers without a TTY, **no one is pressing Ctrl+C/D/Z into a controlling terminal** as in an interactive shell.

- A script with stdin from **/dev/null** can hit EOF on its very first read, without anyone pressing Ctrl+D.
- A script reading from a pipe only sees EOF when the write side closes appropriately.
- CI runners or service managers typically send **SIGTERM** to the PID or managed process group/set rather than "simulating Ctrl+C".
- Job control commands like `fg`/`bg` generally do not work in non-interactive shells the way they do with a terminal.
- A task may hit a timeout and be forcefully killed; cleanup traps are not guaranteed to run in every scenario.

### 10.1. Designing scripts independent of keyboard input

```sh
#!/bin/sh

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s INPUT_FILE\n' "$0" >&2
    exit 2
fi

if [ ! -r "$1" ]; then
    printf 'Cannot read input: %s\n' "$1" >&2
    exit 3
fi

if cat < "$1"; then
    exit 0
else
    status=$?
    printf 'Read failed: %s\n' "$status" >&2
    exit "$status"
fi
```

This sample script reads data from a file passed as an argument and does not require the user to press Ctrl+D. It checks the exit code on read, though the prior `-r` permission test does not guarantee the later read succeeds (the file could be changed or deleted).

### 10.2. Letting programs handle graceful shutdown themselves

For long-running jobs, define an explicit cancellation path: receive signals from the supervisor, stop accepting new work, wait for/reap child processes properly, clean up temporary files, and return an **exit code reflecting the outcome**. Never document "press Ctrl+C" as a required step in the runbook of a headless service.

## 11. On Windows `cmd.exe`: Ctrl+Z is not SIGTSTP

Windows has a **Console API**, console control events, and process management distinct from POSIX process groups and sessions. A Windows Terminal window can run `cmd.exe`, PowerShell, WSL, or SSH; **the host OS of the display window alone does not determine key behavior**. You must know the shell and runtime **inside the tab**.

### 11.1. Ctrl+C in the Windows console

In typical Windows console programs, Ctrl+C can generate a **console control event** such as `CTRL_C_EVENT` for the application or console handler to process. That is **not identical** to Unix SIGINT generated by termios on a controlling terminal.

Some Windows programs exit; others catch the event and prompt for confirmation or continue. In `cmd.exe`, you may sometimes see a prompt like "Terminate batch job (Y/N)?" when interrupting a batch file, depending on the environment and invocation.

The exit code received by the caller **should not be assumed from Bash's 130 convention**. Windows has NTSTATUS values and tool-specific exit codes; check the tool's contract and observe actual behavior.

### 11.2. Ctrl+Z's history as an end-of-input character

In the Windows console and traditionally compatible tools, Ctrl+Z can be treated as an **end-of-input** marker (`SUB` character, code `0x1A`) in certain text-reading contexts. For example, when using `copy con` to enter content:

```bat
rem Illustration only; DO NOT run unless you want to create a file:
rem copy con demo.txt
rem Type text...
rem Ctrl+Z, then Enter (per how the tool handles input).
```

This is **not** Unix SIGTSTP and does not create a stopped job for `fg`/`bg` in `cmd.exe`. Nor is it true that every Windows application receiving Ctrl+Z treats it as EOF; a program may bind it to Undo or handle it however it chooses.

### 11.3. Ctrl+D in `cmd.exe`

Ctrl+D has no universal POSIX `VEOF` contract in `cmd.exe`. In some programs it may have no effect, be read as a control character, or be mapped by a UI layer to another command. To exit a `cmd.exe` session explicitly, the standard command is:

```bat
rem Type only in a cmd session you intend to close:
rem exit
```

When reading from files or pipes in a Windows program, EOF typically arises from **stream-reading APIs, closed handles, and the application's text-handling mode**, with no single universal keyboard rule.

### 11.4. Windows Terminal is not the Windows shell

Windows Terminal is a **terminal application** capable of opening multiple profiles; a `pwsh` tab, a `cmd` tab, and a `wsl` tab can assign different meanings to the same key. WSL runs Linux processes with POSIX TTY/PTY mechanics inside the Linux environment; `cmd.exe` uses the Windows Console API; PowerShell depends on OS, version, and line-editing modules.

Do not conclude "Windows Terminal supports Unix-style Ctrl+Z" just because you are inside a Windows Terminal window: the **program and terminal interface inside the tab** usually decide.

## 12. PowerShell: key bindings also depend on PSReadLine and host

PowerShell supports both Windows and Unix. When interacting at the prompt, many sessions use **PSReadLine** for command-line editing. It supports *key bindings* across different *EditModes*, so the meanings of Ctrl+C/D/Z are **not fixed rules for all PowerShell installations**.

### 12.1. Ctrl+C typically cancels the current operation

In an interactive PowerShell session, Ctrl+C is usually used to cancel the line being typed or request stopping the foreground pipeline/command. On Windows, the underlying mechanism can involve console control events; on Unix, it can involve terminal signals and the PowerShell host.

A native command invoked from PowerShell does not become a cmdlet: it has a native exit code and may handle Ctrl+C per its own rules. Do not assume `$LASTEXITCODE` after Ctrl+C always equals a fixed Bash-like number.

### 12.2. Ctrl+D and Ctrl+Z at the prompt can be editor commands

Depending on OS, PSReadLine EditMode, and key binding configuration:

- Ctrl+D can perform **delete character under cursor** or **exit when the line is empty** in certain editing modes.
- Ctrl+Z can be bound to **Undo** in the editor instead of stopping a process with SIGTSTP.
- A terminal emulator or remote tool may intercept the key before PowerShell ever sees it.

These behaviors are not "PowerShell sending an EOF signal" or "PowerShell having Bash-style Ctrl+Z job control". They are **key-mapping choices in the input editor**.

### 12.3. Inspecting bindings instead of guessing

When the PSReadLine module is available in the current session:

```powershell
Get-PSReadLineOption |
    Select-Object EditMode

Get-PSReadLineKeyHandler
```

From the output, check which key combinations and functions are currently bound in the session. The commands may fail as unrecognized if PSReadLine is not installed, not loaded, or not used by the host; in that case, consult documentation for the **actual host** and line editor.

Bindings can be customized via `Set-PSReadLineKeyHandler` in supported versions, though you should not alter your main working session's keymap just for an experiment. For applications needing a consistent experience, provide guidance based on **PowerShell version, host, OS, and EditMode configuration**.

### 12.4. PowerShell jobs are not Unix process groups

PowerShell has `Start-Job`, `Get-Job`, `Stop-Job`, `Wait-Job`, and `Receive-Job` to manage **PowerShell jobs**. A PowerShell Job ID is not synonymous with a Unix PGID. For example:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 2
    'Job finished'
}

Wait-Job -Job $job | Out-Null
Receive-Job -Job $job
Remove-Job -Job $job
```

This manages jobs via the **PowerShell API**, without requiring the user to press Ctrl+Z. It does not guarantee stopping every native descendant process a job might spawn, nor does it guarantee all steps succeeded merely because `Wait-Job` returned.

When a long-running task must be cancellable, design explicit paths via cmdlets, job objects, process handles, and cleanup mechanisms instead of relying on editor shortcuts.

## 13. Quick decision table by environment

A question like "Why didn't Ctrl+Z stop it?" only has a valid answer when you know **which application receives the key** and **the stdin source**. The table below compares common environments:

| Environment | Ctrl+C | Ctrl+D | Ctrl+Z |
| --- | --- | --- | --- |
| Interactive Bash on Unix, canonical TTY | Usually generates SIGINT or cancels line at prompt | Usually VEOF/EOF; shell may exit on empty prompt | Usually generates SIGTSTP for foreground job |
| Program reading stdin from file/pipe | Can still act via controlling terminal if foreground | Does not control EOF of file/pipe | Can stop foreground group if terminal generates signal |
| Full-screen / raw-mode program | Decided by app and `ISIG` | Decided by input mode/application | Decided by app and `ISIG` |
| Non-interactive shell / headless CI | No interactive terminal key control; runner uses signals/API | EOF comes from closed stream or exhausted data | No keyboard job control like an interactive shell |
| Interactive SSH with pty | Usually affects foreground on the remote side | Usually controls input on the remote side | Usually stops remote job if job control is active |
| Non-pty SSH command | Depends on client and remote stop mechanism | Follows stdin channel / stream closure | No remote foreground TTY group by default |
| Windows `cmd.exe` | Console control event per environment | No universal POSIX VEOF rule | Can be end-of-text-input character in some tools |
| PowerShell with PSReadLine | Usually cancels line/pipeline per host | Key binding per EditMode; may delete/exit | Key binding per editor; may be Undo |
| App inside tmux/screen | Passed through multiplexer or intercepted | Depends on pane, shell, and multiplexer shortcuts | Depends on pane and inner terminal mechanics |

This table describes **typical** behavior, not an absolute guarantee. The decisive factors are where the program is reading from, whether the terminal has a pty/controlling terminal, and whether the app alters termios or keymaps.

### 13.1. Five diagnostic questions before pressing again

1. **Which program has focus?** A shell prompt, editor, menu, IDE, SSH client, or another app?
2. **Is there a real terminal?** A Unix/pty terminal, Windows Console API, log pane, or stdin from file/pipe?
3. **What do you want?** Interrupt work, signal end of data, pause temporarily, or quit completely?
4. **What is in the foreground?** A shell, a job, a pipeline, or a separate UI?
5. **Is there unsaved data or an active resource mutation?** If so, use the application's own exit/cleanup path before attempting an interrupt.

## 14. Distinguishing "stop", "exit", and "end of data" in scripts

A script must observe events through the interface it actually receives, not by guessing which keys a user might press.

```mermaid
flowchart TD
    A["Running program"] --> B{"Observed event"}
    B -->|"SIGINT/SIGTERM"| C["Handle cancellation, cleanup, exit code"]
    B -->|"read receives EOF"| D["End input stream / process final data"]
    B -->|"SIGTSTP"| E["Stopped state; waiting for SIGCONT"]
    B -->|"I/O error"| F["Check error code / logs"]
    C --> G["Caller evaluates status"]
    D --> G
    E --> H["Job not completed"]
    F --> G
```

A loop reading stdin can finish **successfully on EOF**, whereas a mandatory task can fail upon **losing input data prematurely**. Two applications can both see Ctrl+D in a terminal yet return different codes because their business contracts differ.

### 14.1. POSIX script pattern reading data until EOF

```sh
#!/bin/sh

printf 'Enter lines; EOF ends input\n' >&2

line_count=0
while IFS= read -r line || [ -n "$line" ]; do
    line_count=$((line_count + 1))
    printf 'LINE %s: <%s>\n' "$line_count" "$line"
done

printf 'Received %s lines\n' "$line_count" >&2
exit 0
```

If run with stdin from a **canonical terminal**, Ctrl+D on an empty line ends the loop. If run with stdin from a file, the loop ends when **the file runs out of data**. If run through a pipe, EOF follows closing the write side. The code does not need to know which keys the user pressed.

This pattern is a text-processing exercise. If you must distinguish **normal EOF** from **I/O read errors**, add appropriate error checking; a terminating `read` loop alone does not prove every byte of the stream was read successfully per a strict data contract.

### 14.2. Ctrl+C needs a dedicated cancellation handler

In a long-running script, you can register shell handlers to log, release resources, and return appropriate codes upon receiving certain signals:

```sh
#!/bin/sh

on_exit() {
    code=$1
    trap - 0
    printf 'Cleanup, status=%s\n' "$code" >&2
    exit "$code"
}

trap 'on_exit "$?"' 0
trap 'exit 130' INT
trap 'exit 143' TERM

printf 'Demo completed\n'
```

This snippet **illustrates the cleanup mechanism** and does not start a long-running workload on its own. Codes **130/143** are common Unix/Linux conventions for SIGINT/SIGTERM; not every system follows the same rule or interprets them as "the process was definitely killed by a signal".

Do not expect shell handlers to run on SIGKILL, power failure, or crashes that prevent further execution. For child processes, the script must also manage PIDs, child termination, and `wait` by design.

### 14.3. Ctrl+Z is not a cleanup trigger

When a job receives SIGTSTP and enters the *stopped* state, it may **not run cleanup handlers at that moment**; resources can remain held. In programs using locks, pressing Ctrl+Z can force other users to wait longer.

If the task should continue, use `fg`/`bg` in a supported interactive shell or managed SIGCONT; if it should end, use the application's shutdown path rather than leaving a job stopped indefinitely.

## 15. Safe lab: use only your own processes

The steps below are for an **interactive Bash terminal on Unix with a pty and job control**. No root required; do not send signals to other users' processes, do not alter terminal configuration, and do not modify important data.

### Step A — Distinguish Ctrl+C from Ctrl+D with `cat`

In a test terminal:

```bash
cat
```

Type a line `hello` and press Enter to see it echoed back. If you press Ctrl+D on an **empty line**, `cat` normally exits cleanly. Run `cat` again and press **Ctrl+C**: the program is normally interrupted by SIGINT.

To inspect the status right after the command:

```bash
status=$?
printf 'Last status=%s\n' "$status"
```

Typical results are **0 for normal EOF** and **130 after SIGINT** in Bash. The SIGINT number is only a common convention; what matters is that the **exit paths differ**, not that every program returns the exact same code.

### Step B — Testing Ctrl+D when the line still has data

Run `cat` again, type `abc` **without pressing Enter**, then press Ctrl+D. On a typical canonical terminal, `cat` may receive and print the typed content; it **does not necessarily exit immediately**. Press Ctrl+D once more on the empty line to finish.

This observation illustrates that `VEOF` **controls a single read**, rather than acting as a "kill app" command. If your result differs, inspect `stty -a` and the application's mode.

### Step C — Stopping, backgrounding, and bringing back to the foreground

In a test Bash terminal:

```bash
sleep 60
```

Press **Ctrl+Z**. Once the prompt returns, inspect:

```bash
jobs
jobs -l
```

If the shell confirms the `sleep` job is `%1`:

```bash
bg %1
jobs
fg %1
```

Once `sleep` is back in the foreground, press **Ctrl+C** to terminate **your lab job**. If `sleep` already timed out on its own, `fg`/`bg` may report that no such job exists.

Never copy `%1` blindly into a terminal running important work: **job numbers only have meaning in the current shell's job table**.

### Step D — Checking whether stdin is a terminal

```sh
if [ -t 0 ]; then
    printf 'TTY stdin\n'
else
    printf 'Non-TTY stdin\n'
fi
```

In an unredirected interactive shell, the result is normally `TTY stdin`. Next, try:

```sh
printf 'sample\n' |
if [ -t 0 ]; then
    printf 'TTY stdin\n'
else
    printf 'Non-TTY stdin\n'
fi
```

On the right-hand side of the pipeline, stdin is a pipe, so it usually prints `Non-TTY stdin`. This does not necessarily mean the process has lost all connection to its controlling terminal; it is purely a property of **file descriptor 0**.

### Step E — Observing the foreground group on Linux

If the Linux system has a procps-style `ps` supporting these column names:

```bash
ps -o pid,ppid,pgid,sid,tty,tpgid,stat,comm -p "$$"
```

**PGID** is the process's group; **TPGID** is the controlling terminal's foreground group if present. While the shell sits at its prompt, the two values may match. On macOS/BSD, `ps` options and column names can differ; check the `ps` manual on the target machine.

Do not use observed PIDs/PGIDs to send bulk signals. Just **reading the table** is enough to understand the relationship between shell, group, and terminal.

## 16. Diagnostic table when keys "don't work"

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Ctrl+C does not stop the app | App catches/ignores signal, key is intercepted, or not in foreground | Check focus, terminal mode, and app cancellation mechanism |
| Ctrl+C stops a task but leaves temp files | Program mutated resources before interrupt; cleanup missing | Inspect logs, exit code, temp files, and recovery contract |
| Ctrl+D does not exit `cat` right away | Current line has data; VEOF flushes pending data to the read | Retry on an empty line in a canonical terminal |
| Ctrl+D has no effect on a file-reading command | stdin is a file or pipe, not a terminal | Check redirection and `[ -t 0 ]` |
| Ctrl+D at the Bash prompt does not exit | `ignoreeof` option or different line-editor binding | Check configuration; use `exit` when needed |
| Ctrl+Z does not resume the job in the background | SIGTSTP normally **stops** the job rather than running it | Check `jobs`; use `bg` if resuming is desired |
| Ctrl+Z does not stop in Windows `cmd.exe` | No Bash-style Unix SIGTSTP/job control | Use appropriate Windows process management |
| Ctrl+Z performs Undo at the PowerShell prompt | PSReadLine/host key binding | Check `Get-PSReadLineKeyHandler` and EditMode |
| `jobs` does not list a process | Job belongs to another shell, finished, or isn't shell-managed | Check the right shell; distinguish shell jobs from PIDs |
| Background command shows `Stopped` | Job may have tried reading the controlling terminal, triggering SIGTTIN | Provide suitable stdin or bring to foreground |
| Remote SSH behaves differently than local | No pty allocated, client catches keys, or different foreground | Check SSH mode and receiving endpoint |
| CI does not handle Ctrl+C | No interactive keyboard or controlling terminal | Use runner cancel API, timeouts, and signal mechanisms |
| Terminal stops echoing after app crash | App failed to restore termios | Attempt safe recovery in that session; inspect `stty` |
| Ctrl+C yields an exit code other than 130 | App caught the signal or runtime uses a different contract | Check exit code from caller and app docs |

### 16.1. Concise investigation sequence

1. Confirm the **environment**: Unix TTY, SSH pty, Windows Console, PowerShell host, or CI.
2. Confirm the **key recipient** and **focus**.
3. Determine whether the key acts on **stdin**, **signals**, or an **application key binding**.
4. If on a Unix terminal, inspect `stty -a` and foreground/job state when appropriate.
5. If in PowerShell, inspect PSReadLine bindings in that exact session.
6. Check **exit status, stderr, and resource state** before concluding a task finished or was cancelled.

## 17. Self-check exercises with answers

### Exercise A — Signal or EOF?

**Question:** In a typical canonical Unix terminal, do Ctrl+C and Ctrl+D affect `cat` via the same mechanism?

**Answer:** No. Ctrl+C normally generates **SIGINT** for the foreground process group when `ISIG` is on; Ctrl+D normally triggers **VEOF** during canonical input processing. `cat` can terminate via a signal in the first case, and exit normally due to end-of-stdin in the second.

### Exercise B — Why didn't the first Ctrl+D exit?

In a canonical Unix terminal, a user runs `cat`, types `hello` without pressing Enter, and presses Ctrl+D once. `cat` does not exit yet.

**Answer:** VEOF can make the terminal deliver the pending `hello` data to the current read, **without returning EOF yet**. Pressing Ctrl+D on an empty line normally causes the read to return 0 bytes. This is why Ctrl+D is not "kill app".

### Exercise C — Ctrl+D in a pipeline

```sh
printf 'x\ny\n' | cat
```

**Question:** Did `cat` see EOF because the user pressed Ctrl+D?

**Answer:** No. `cat` reads stdin from a **pipe**, so EOF occurs after all data has been read and the pipe write ends close. Ctrl+D in the terminal does not insert EOF into that pipe.

### Exercise D — Ctrl+C when stdin is redirected

A command is reading a file via `< input.txt`, yet it still belongs to the Unix terminal's foreground process group. If the user presses Ctrl+C, what can happen?

**Answer:** The terminal can still send **SIGINT to the foreground process group** under `ISIG`. Ctrl+C does not require the command's stdin to be attached to the terminal, because signal generation and stdin source are two independent relationships.

### Exercise E — Does Ctrl+Z keep work running?

Someone runs `sleep 60` in the foreground, presses Ctrl+Z, sees `Stopped`, and assumes the job moved to the background and is continuing to count down normally.

**Answer:** Incorrect. The job was **stopped** by SIGTSTP; to continue it in the background, use `bg` in a supported shell. To bring it back to the foreground, use `fg`. While stopped, the process is unfinished and may still hold resources.

### Exercise F — Ctrl+Z and SIGSTOP

**Question:** Does a normal Unix terminal send SIGSTOP when the user presses Ctrl+Z?

**Answer:** Normally **no**. The `susp` character generates **SIGTSTP** when `ISIG` is enabled. SIGTSTP can be handled by an application under appropriate conditions; SIGSTOP cannot be caught, blocked, or ignored per POSIX.

### Exercise G — Ctrl+C with a multi-PID pipeline

A foreground pipeline has three separate PIDs sharing the same PGID. The terminal has TPGID set to that PGID. How many processes can Ctrl+C affect?

**Answer:** The terminal usually sends SIGINT to the **foreground process group**, so it can affect multiple members at once, not just the last stage's PID. Whether each program exits depends on its handlers and state.

### Exercise H — What does `stty -a` tell you?

You see `intr = ^C`, `eof = ^D`, `susp = ^Z` in `stty -a` output. Does that guarantee every application in the terminal will use those three keys the same way?

**Answer:** No. Those values describe **the current terminal settings**, whereas applications can alter `ISIG`/`ICANON`, read keys directly, or use custom keymaps. Terminal emulators can also intercept keys.

### Exercise I — SSH without a pty

A program runs via `ssh -T` without a remote pseudo-terminal. The user presses Ctrl+D in the local terminal expecting the remote kernel to trigger VEOF on a foreground group.

**Answer:** That expectation is wrong. There is no remote controlling terminal under the assumed model, so the remote program's EOF depends on **the stdin stream / channel closure**, not a VEOF signal traveling across Unix systems between two hosts.

### Exercise J — Ctrl+Z in Windows `cmd.exe`

Someone used to Bash presses Ctrl+Z in `cmd.exe` to pause a command, planning to run `fg %1` afterward.

**Answer:** That does not apply. `cmd.exe` does not have Bash/Unix job control. Ctrl+Z in some Windows console programs can relate to **end-of-text-input**, not SIGTSTP. Use appropriate Windows task management mechanisms.

### Exercise K — PowerShell and Undo

At a PowerShell prompt, Ctrl+Z undoes text on the command line instead of stopping a task. Is that necessarily a bug?

**Answer:** No. It can be a PSReadLine or host **key binding**. Inspect `Get-PSReadLineKeyHandler` and EditMode in that session instead of inferring behavior from Bash.

### Exercise L — Can Bash exit on Ctrl+D at the prompt?

**Question:** When the prompt line is empty, can Ctrl+D cause Bash to exit? Is it guaranteed to exit immediately every time?

**Answer:** It can cause Bash to observe EOF and exit; however, it is not guaranteed to exit immediately due to `ignoreeof`, key bindings, and differing environments. The `exit` command expresses intent more clearly when purposefully closing a shell.

### Exercise M — Final line without a newline

A file contains `last-record` with no trailing newline. Can `while IFS= read -r line; do ...; done` skip that line?

**Answer:** Yes. `read` can assign data to `line` while returning EOF status because the newline is missing. A suitable pattern for line-oriented text is:

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf '<%s>\n' "$line"
done < 'input.txt'
```

This relates to **data formatting**, not pressing Ctrl+D in a terminal.

### Exercise N — Why doesn't Ctrl+C guarantee cleanup?

A script wrote half a report and then received SIGINT. The user assumes the report file is definitely gone after Ctrl+C.

**Answer:** There is no such guarantee. SIGINT is normally an interrupt request; the program may or may not install a handler, and the process may terminate mid-write. Scripts need **staging, exit code checks, bounded cleanup, and recovery mechanisms** if data consistency is mandatory.

### Exercise O — Is detaching a terminal multiplexer the same as Ctrl+Z?

A user detaches from a `tmux` pane running a long program and thinks the program received SIGTSTP.

**Answer:** That cannot be inferred. Detaching from a multiplexer **disconnects the UI**, whereas Ctrl+Z in Unix job control usually sends SIGTSTP to the foreground group. The program in the pane may still be running; inspect its actual state.

## 18. Checklist before using Ctrl+C, Ctrl+D, Ctrl+Z

- **Intent:** do you want to interrupt work, end input data, pause a job, or exit a program?
- **System:** are you in a Unix TTY, Windows Console, WSL, SSH, or a PowerShell host?
- **Application:** shell prompt, `cat`/`read`, full-screen program, editor, or a separate foreground process?
- **Focus:** is the key being intercepted by an IDE, browser, multiplexer, or copy UI?
- **Ctrl+C:** is it a signal to a foreground group, a console control event, or an app's internal cancel action?
- **Ctrl+D:** does stdin actually come from a canonical terminal, file, pipe, or socket? Is the line empty?
- **Ctrl+Z:** on Unix this is usually SIGTSTP; is the job stopped or running? What bindings do Windows/PowerShell have?
- **`jobs/fg/bg`:** use only in shells with job control and for jobs managed by that specific shell.
- **`stty`:** inspect settings read-only first; do not arbitrarily modify termios on an important terminal.
- **Resources:** is data saved, and do child processes/locks/temp files still exist?
- **Status:** did you check exit codes, stdout/stderr, and job state afterward?
- **Automation:** do you have explicit signal/cancel/timeout mechanisms and EOF handling instead of relying on key presses?

**Conclusion:** on commonly configured Unix terminals, **Ctrl+C typically generates SIGINT**, **Ctrl+D controls EOF during canonical input reads**, and **Ctrl+Z typically generates SIGTSTP to stop a foreground job**. Those three effects are not equivalent in signals, data, exit codes, or process lifecycle. Across non-interactive Bash, pty-less SSH, PowerShell, `cmd.exe`, integrated terminals, and full-screen apps, **the environment and the receiving program determine the actual behavior**. Understanding these layers prevents stopping the wrong processes, misreading data, and helps you design safe, verifiable scripts and terminal workflows.