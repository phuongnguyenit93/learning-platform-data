# TTY, PTY, and Controlling Terminal

## 1. Why does the same command behave differently in a terminal vs. in CI?

Open Bash in a terminal window and run:

~~~bash
tty
test -t 0 && printf 'stdin la terminal\n' || printf 'stdin khong la terminal\n'
~~~

You may see output like:

~~~text
/dev/pts/3
stdin la terminal
~~~

However, if you run a command through a pipeline or in CI without a terminal:

~~~bash
printf 'hello\n' | tty
~~~

<code>tty</code> may report:

~~~text
not a tty
~~~

Why? **A process is not required to have a terminal device attached to every data stream.** In an interactive terminal, the shell typically uses a **pseudo-terminal (PTY)**. In a pipeline, the stdin of a stage is a **pipe**, not a terminal. In CI, there may be no controlling terminal at all.

This difference affects:

- Line input and line editing, password prompts, <code>read</code>, and interactive input.
- Colors, progress bars, auto-width tables, and pagers like <code>less</code>.
- Behavior of Ctrl+C, Ctrl+Z, job control, and foreground process groups.
- Canonical/raw mode, echo, signals, and window size.
- <code>ssh -t</code>, <code>docker exec -it</code>, and certain remote interactive programs.
- Scripts hanging while waiting for nonexistent input, or mistakenly consuming stdin intended for pipeline data.

This lesson belongs to the **Terminal Interaction** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The module aims to master the shell, paths, quoting, environment variables, stdin/stdout/stderr, pipelines, exit codes, processes, and PATH; and to write Bash and PowerShell scripts that automate tasks safely and testably. This lesson explains the boundary between the **program**, **shell**, **terminal**, **PTY**, and **operating system**, so you can understand what actually happens when moving from a terminal to CI, SSH, or containers.

**Learning objectives:**

1. Distinguish between a physical terminal, terminal emulator, TTY, and PTY.
2. Describe the two ends of a **PTY master–slave** pair and the role of the kernel line discipline.
3. Explain the **controlling terminal**, session, process group, and foreground job.
4. Distinguish <code>stdin</code>, <code>stdout</code>, and <code>stderr</code> from a terminal device.
5. Use <code>tty</code>, <code>test -t</code>, <code>stty</code>, <code>ps</code>, and <code>/dev/tty</code> for diagnostics.
6. Understand canonical mode, noncanonical/raw mode, echo, Ctrl+C, Ctrl+Z, and Ctrl+D.
7. Choose the appropriate PTY configuration for SSH, containers, interactive tools, and automation.
8. Recognize the differences between Unix TTY/PTY and Windows Console/ConPTY/PowerShell.

## 2. From Teletype to modern terminal emulators

**TTY** originally stood for *teletypewriter*: a physical terminal device that sent and received characters to and from a computer. Later, Unix retained the terminal device abstraction even as hardware evolved. Today, when we say "TTY", we usually mean the **operating system's terminal interface**, not necessarily a physical typewriter.

Commonly confused terms:

| Component | Nature | Examples |
| --- | --- | --- |
| Historical physical terminal | Real hardware input/output device | Teletype machine, serial terminal |
| Terminal emulator | Program that renders a terminal screen and forwards keystrokes | GNOME Terminal, xterm, iTerm2, Windows Terminal |
| TTY | Terminal interface/device in Unix operating systems | <code>/dev/tty1</code>, <code>/dev/pts/3</code> |
| PTY | Emulated master–slave terminal device pair | Slave <code>/dev/pts/N</code> |
| Shell | Program that parses commands, manages jobs, and launches tools | Bash, zsh, fish, <code>pwsh</code> |
| Controlling terminal | Terminal associated with a **session** under job control rules | The PTY slave of a shell session |
| stdin/stdout/stderr | Standard file descriptors/streams of a process | FD 0, 1, 2 |
| Session/process group | Groups for managing processes, job control, and terminal signals | SID, PGID, foreground PGID |

**A terminal is not a shell.** A terminal emulator manages the display interface and passes input/output to the terminal endpoint; a shell parses commands, locates executables, and handles quoting, redirection, pipelines, and job control. You can run Bash without a terminal, and you can run a non-shell interactive application on a PTY.

### 2.1. Do not equate a terminal window with a single process

A terminal emulator application can open multiple tabs, each with its own shell/process and its own PTY. A terminal multiplexer such as <code>tmux</code> can introduce additional PTY layers between the outer terminal and inner applications. The process tree and the byte-transport topology do not necessarily match.

For example, when a user presses Ctrl+C in a tab, it does not mean the operating system sends SIGINT to **every process of the terminal application**; instead, it is typically sent to the **foreground process group of the active terminal**.

## 3. What is a PTY? The master and slave ends

A **Pseudo-terminal (PTY)** emulates terminal functionality through a pair of communicating endpoints:

- **Master:** the end used by a terminal emulator, SSH server, or interactive controller program to exchange bytes.
- **Slave:** the end that appears to interactive processes as a terminal. On Linux, it typically has a path like <code>/dev/pts/N</code> when <code>devpts</code> is mounted.

Conceptual diagram:

~~~mermaid
flowchart LR
    K["User / keyboard"] --> E["Terminal emulator"]
    E <-->|"Read / write bytes"| M["PTY master"]
    M <-->|"Kernel PTY + line discipline"| S["PTY slave"]
    S <-->|"stdin / stdout / stderr"| SH["Shell and foreground job"]
    E --> V["Display window"]
~~~

Explanation:

1. The emulator receives keyboard actions and may encode keys into bytes or control sequences.
2. The emulator writes bytes to the **master**.
3. The kernel transfers/interprets data through the terminal subsystem, including the line discipline and termios settings.
4. Processes read from the **slave** as a terminal device; output written to the slave by processes is read from the master by the emulator for display.
5. When an app outputs control sequences (such as changing colors or moving the cursor), the **emulator** can interpret them to render the UI.

**Do not confuse the direction:** master and slave are not two independent user-space programs, but two ends of a PTY device provided by the kernel. The shell is the process using the slave; the emulator is the process using the master.

### 3.1. Is a PTY just a regular pipe or socket?

No. A pipe also carries bytes, but **it lacks full terminal semantics** such as canonical input, echo, window size, foreground process group, and specialized <code>ioctl</code> operations.

| Property | Pipe | PTY slave |
| --- | --- | --- |
| Byte stream | Yes | Yes |
| <code>isatty</code> usually returns true | No | Yes |
| Canonical/echo mode via termios | No | Yes |
| Terminal window size | No | Yes |
| Ctrl+C signal generated by line discipline | No | Yes, under appropriate settings |
| Foreground process group | No | Can be associated via controlling terminal |
| Suitable for interactive tools | Limited, app-dependent | Typically better suited |

That is why programs can use <code>isatty</code> to choose their operating mode: drawing a progress bar when a PTY is present, but printing plain text when stdout is a pipe.

### 3.2. Linux PTY paths are illustrative only

On Linux:

- <code>/dev/ptmx</code> is typically the interface for allocating a PTY master.
- <code>/dev/pts/N</code> is typically the slave allocated via the <code>devpts</code> filesystem.
- <code>/dev/tty</code> is a reference to the **controlling terminal of the current process**, if one exists; it is not permanently identical to a fixed <code>/dev/pts/N</code> for all processes.
- <code>/dev/tty0</code> or <code>/dev/tty1</code> may refer to Linux virtual consoles, which are **not the same concept** as a terminal emulator's PTY.

Device node names and allocation mechanisms vary across Linux, macOS, BSD, containers, and security environments. Never hardcode <code>/dev/pts/3</code> to inject passwords or send signals: that number can be reused by another session.

## 4. How do the terminal emulator, kernel, and program split the work?

When a character appears on the screen, it can be the result of multiple layers:

- The emulator knows how to render fonts, colors, window dimensions, and decode escape sequences.
- The kernel TTY subsystem manages certain input modes and terminal signals on Unix.
- The shell handles command syntax, history, tab completion, and job control according to its features.
- Applications such as <code>vim</code>, <code>less</code>, or other TUIs may alter terminal modes to handle individual keystrokes.

**Not every displayed character was printed by the program itself.** In echo mode, the kernel terminal driver may echo input characters so the user sees them; in full-screen applications, the application may manage the screen directly and typically disables standard echo mode.

### 4.1. TERM describes terminal capabilities, not a PTY device

In Bash:

~~~bash
printf 'TERM=%s\n' "${TERM-}"
~~~

The <code>TERM</code> environment variable typically helps applications determine the terminal type/display capabilities via terminfo/termcap. It is **not proof** that a PTY or controlling terminal exists.

A process can have <code>TERM=xterm-256color</code> while its stdin/stdout are redirected to files or pipes. Conversely, a PTY can exist while <code>TERM</code> is misconfigured, causing the program to render colors or keys incorrectly.

### 4.2. Colors and automated processing

Do not assume that using a PTY guarantees all output is plain text. When stdout is a TTY, some programs enable colors, animations, or use carriage returns to redraw a line. If written directly to logs that a machine needs to parse, the data may contain **ANSI escape sequences** and become difficult to process.

CLI designs should provide stable machine-readable output, such as <code>--no-color</code>, <code>--json</code>, or equivalent options if supported by the application. There is no single universal flag across all applications.

## 5. Physical TTY, PTY, and controlling terminal: separating three questions

When investigating a process, ask separately:

1. **Where do FD 0/1/2 point?** A pipe, file, socket, or terminal device?
2. **Does the process have a controlling terminal?** Is its session associated with a controlling terminal?
3. **Is the process in the foreground process group of that terminal?** This determines many job-control behaviors and keyboard signals.

These three questions are not identical. A process can **still have a controlling terminal** while having stdin redirected to a file. A process can be given a file descriptor pointing to a PTY slave without having a controlling terminal in the way you might expect if it has not been attached to the corresponding session.

### 5.1. stdin is a file descriptor, not "the keyboard" by definition

By convention:

| FD | Name | Common purpose |
| ---: | --- | --- |
| 0 | stdin | Receive input data |
| 1 | stdout | Write output data |
| 2 | stderr | Write warnings/diagnostics |

An interactive terminal session typically connects all three FDs to the PTY slave. However, the shell can alter each FD independently:

~~~bash
my_command < './input.txt' > './output.txt' 2> './error.log'
~~~

This example only illustrates data routing; the paths must exist or be writable. After redirection, <code>my_command</code> **cannot assume it can read keystrokes from stdin**, even though it may still belong to a session with a controlling terminal.

### 5.2. The /dev/tty path is not stdin

On Unix, <code>/dev/tty</code> refers to the **controlling terminal of the current process**, if one exists. Thus, a script whose stdin is a pipe **can still** explicitly open <code>/dev/tty</code> to ask an interactive question.

However:

- If the process has no controlling terminal, opening <code>/dev/tty</code> can fail.
- You cannot treat <code>/dev/tty</code> as an always-openable file in cron/CI/containers without a PTY.
- If stdin carries a JSON stream or logs, trying to read a confirmation from stdin can **consume pipeline data bytes**.
- Reading/writing the controlling terminal is still subject to foreground/background job control rules and permissions.

In automation, support a **non-interactive mode** and accept explicit parameters or configuration rather than secretly demanding terminal input.

## 6. Safe testing: does a process have a terminal?

In Bash:

~~~bash
if [[ -t 0 ]]; then
    printf 'stdin la TTY\n'
else
    printf 'stdin khong la TTY\n'
fi

if [[ -t 1 ]]; then
    printf 'stdout la TTY\n'
else
    printf 'stdout khong la TTY\n'
fi

if [[ -t 2 ]]; then
    printf 'stderr la TTY\n'
else
    printf 'stderr khong la TTY\n'
fi
~~~

Bash's <code>[[ -t FD ]]</code> checks whether a file descriptor is open and refers to a terminal. In POSIX <code>sh</code>, you can use the builtin <code>test -t FD</code> or <code>[ -t FD ]</code> where supported.

### 6.1. Comparing cases with redirection

~~~bash
test -t 0 && printf 'stdin: TTY\n' || printf 'stdin: not TTY\n'
test -t 1 && printf 'stdout: TTY\n' || printf 'stdout: not TTY\n'
~~~

The following command turns stdin into a pipe:

~~~bash
printf 'hello\n' | bash -c '
    if test -t 0; then
        printf "stdin is TTY\n"
    else
        printf "stdin is pipe or another non-TTY\n"
    fi
'
~~~

In an interactive terminal window, the piped command may still **write stdout to the terminal**, while FD 0 is a pipe. This demonstrates that **there is no single "process has a terminal" flag describing every FD**.

### 6.2. tty reads the terminal status of stdin

~~~bash
tty
~~~

<code>tty</code> typically prints the terminal device name connected to **stdin**, or outputs <code>not a tty</code> when stdin is not a TTY. In some cases you still have a controlling terminal while stdin is piped, so <code>tty</code> does not prove the entire session lacks a terminal.

For example:

~~~bash
printf 'data\n' | tty
~~~

may print <code>not a tty</code>, even though the original interactive shell is still sitting inside a terminal window.

### 6.3. The same device can still be accessed in different ways

To illustrate that FDs and the controlling terminal are two separate layers:

~~~bash
bash -c '
    if test -t 0; then
        printf "stdin is TTY\n"
    else
        printf "stdin is not TTY\n"
    fi

    if test -r /dev/tty; then
        printf "Controlling terminal appears accessible\n"
    else
        printf "No readable /dev/tty (or permission denied)\n"
    fi
' < './input.txt'
~~~

Run this only when <code>input.txt</code> already exists. <code>test -r /dev/tty</code> is an indicator of permissions/file existence and **does not guarantee that opening and actually reading it will succeed**; to confirm reliably, you must open the device in a controlled test environment. In non-interactive scripts, failures to open <code>/dev/tty</code> must be handled rather than causing a hang or making the tool silently read input from the wrong place.

## 7. Session, controlling terminal, and process group

On Unix systems with job control, a **session** is a collection of related processes. A session may have a **controlling terminal**, and that terminal can designate one **foreground process group** at a time. Not every session has a terminal: daemons, cron jobs, and CI scripts typically run without a controlling terminal.

~~~mermaid
flowchart TD
    T["Controlling terminal: PTY slave"] --> S["Session SID=S"]
    S --> F["Foreground process group PGID=F"]
    S --> B["Background process group PGID=B"]
    F --> P1["Process A: foreground command"]
    F --> P2["Process B: pipeline stage"]
    B --> P3["Background process"]
    T -.->|"Keyboard signals"| F
~~~

The diagram shows **terminal management relationships**, not a parent–child tree. A process in a pipeline may be a child of the shell, but pipe data relationships differ from PID–PPID relationships and from PGIDs.

### 7.1. Session leader and conditions for establishing a controlling terminal

On compliant Unix systems, a process can create a new session via a mechanism like <code>setsid(2)</code>; a session leader can acquire a controlling terminal according to OS conditions and APIs. Terminal apps, SSH, and launchers typically set these up on behalf of the shell.

Key principles:

- **A new session does not automatically have a controlling terminal.**
- **Having an FD pointing to a PTY slave** does not automatically prove that terminal is the session's controlling terminal.
- Process groups are used to manage groups of processes; they are not the same as parent–child relationships.
- When a terminal disconnects, SIGHUP or other effects may occur according to OS/shell rules; there is no universal rule that every descendant must die immediately.

### 7.2. SID, PGID, PPID, and TPGID are distinct

| Name | Meaning | Used to understand |
| --- | --- | --- |
| PID | Process ID | A specific process |
| PPID | Current Parent PID | Process tree |
| SID | Session ID | Collection of process groups |
| PGID | Process group ID | Job control, group-targeted signals |
| TPGID | Foreground process group ID of the controlling TTY (when present) | Who currently holds the foreground |
| Job ID <code>%1</code> | Local ID of a shell | Managing jobs within that specific shell |

Two processes can share the same PGID without being parent and child. A parent can spawn a child and place it in a different process group. **Do not use PPID instead of PGID to determine signal scope.**

### 7.3. Detaching a session is not a complete operational solution

The <code>setsid</code> utility, on systems that support it, can launch a process in a new session. However, it does not by itself provide restarts, logging, health monitoring, timeouts, or shutdown management.

When you need a long-running service, use systemd, launchd, or a properly designed supervisor/scheduler instead of combining <code>setsid</code>, <code>nohup</code>, and <code>&amp;</code> and hoping the process stays alive.

## 8. Observing PID, PPID, SID, PGID, TPGID, and TTY

On Linux with procps-ng <code>ps</code>, using Bash:

~~~bash
printf 'Shell BASHPID=%s\n' "$BASHPID"
ps -o pid,ppid,sid,pgid,tpgid,tty,stat,comm -p "$BASHPID"
~~~

A **hypothetical** output line:

~~~text
  PID  PPID   SID  PGID TPGID TT       STAT COMMAND
 2310  2300  2310  2310  2310 pts/2    Ss+ bash
~~~

| Field | Example | How to read |
| --- | --- | --- |
| PID | 2310 | The process being observed |
| PPID | 2300 | Current parent |
| SID | 2310 | Session |
| PGID | 2310 | Process group |
| TPGID | 2310 | Foreground group of the terminal |
| TTY | pts/2 | Terminal device reported as attached to the process |
| STAT | Ss+ | Sleeping state, session leader, foreground per procps conventions |
| COMMAND | bash | Process name, not necessarily the full argv |

**This is not an immutable output template.** On macOS/BSD, <code>ps</code> has different options and column names. Inside a container with a PID namespace, TTY or SID values may differ when observed from the host.

### 8.1. BASHPID is not always the same as $$ in a subshell

~~~bash
printf 'Outside: $$=%s BASHPID=%s\n' "$$" "$BASHPID"
(
    printf 'Inside: $$=%s BASHPID=%s\n' "$$" "$BASHPID"
)
~~~

In Bash, <code>$$</code> continues to represent the PID of the original shell inside a subshell, whereas <code>BASHPID</code> reflects the PID of the Bash instance executing the current context. Do not use <code>$$</code> as the sole PID measurement across all pipeline/subshell contexts.

### 8.2. A child inherits the terminal, though its group may differ

~~~bash
sleep 4 &
child_pid=$!

ps -o pid,ppid,sid,pgid,tty,stat,comm -p "$child_pid"
wait "$child_pid"
~~~

Backgrounding does not automatically detach a process from its session or controlling terminal. Bash may assign a different PGID when job control is active. Taking a snapshot with <code>ps</code> is a point-in-time observation; if the child finishes first, you will not necessarily see its row.

## 9. Foreground group and job control

A terminal can be associated with a session containing multiple process groups, but one group is designated as **foreground** at any given moment. An interactive shell uses this to hand the terminal to the running job and reclaim it when the job finishes or stops.

~~~mermaid
flowchart TD
    A["Interactive Bash"] --> B["Create job / processes"]
    B --> C["Give foreground TTY to the job's process group"]
    C --> D["Job handles input; may receive Ctrl+C/Z"]
    D --> E{"Did job finish or stop?"}
    E -->|Finished| F["Shell waits, collects status"]
    E -->|Stopped| G["Shell records job state"]
    F --> H["Shell reclaims foreground TTY"]
    G --> H
~~~

In **non-interactive** shell scripts, job control is usually disabled by default. Therefore, do not rely on <code>fg</code>/<code>bg</code> and job IDs in CI behaving identically to an interactive terminal.

### 9.1. jobs, fg, bg, and job IDs

In interactive Bash:

~~~bash
sleep 20 &
jobs -l
~~~

The shell may display a job ID like <code>[1]</code> and a PID. Job ID <code>%1</code> only has meaning within the **shell that created that job**, not as a global OS PID. Running <code>fg %1</code> brings a job belonging to the current shell back to the foreground; <code>bg %1</code> resumes a stopped job in the background if it exists and is permitted.

Do not hardcode <code>%1</code> in automation. Another job in the same shell might occupy that ID.

### 9.2. Background processes reading from and writing to the controlling terminal

Under POSIX job control, when a background process group **reads from the controlling terminal**, the terminal driver may send <code>SIGTTIN</code> to that group, which by default **stops the job**.

When a background job **writes to the terminal**, many systems allow writing normally. If the terminal setting <code>TOSTOP</code> is enabled, writing from a background group can trigger <code>SIGTTOU</code>, causing it to stop.

Thus, the claim that "a background job has no terminal" is false. It may still be associated with the session/controlling terminal, but it has **different permissions and behavior than a foreground job**.

### 9.3. Do not kill process groups arbitrarily to test job control

Unix systems allow sending signals to a process group, but targeting the wrong PGID can affect multiple processes. The exercises here only observe and wait on child processes you created; **sending signals to groups is not required**.

When real process-group management is needed, design ownership and PGIDs at job creation time, and verify the scope and OS rules.

## 10. Ctrl+C, Ctrl+Z, Ctrl+\, and Ctrl+D are not the same

On Unix, control keys are typically interpreted by the terminal driver according to **termios**, rather than every application simply reading raw characters <code>C</code>, <code>Z</code>, or <code>D</code>.

| Common key | Control character in termios | Meaning in common configurations |
| --- | --- | --- |
| Ctrl+C | VINTR | Sends **SIGINT** to the foreground process group |
| Ctrl+Z | VSUSP | Sends **SIGTSTP** to the foreground process group |
| Ctrl+\ | VQUIT | Sends **SIGQUIT** to the foreground process group |
| Ctrl+D | VEOF | Affects reading data in canonical mode; **not a signal** |

These keys and behaviors can change depending on terminal configuration. In raw mode, or when <code>ISIG</code> is disabled, many control characters are passed through to the application to handle itself instead of generating signals.

### 10.1. Ctrl+C usually affects the entire foreground pipeline

~~~bash
grep -F 'ERROR' './app.log' | sort | less
~~~

When run in a terminal with job control, the stages may share the same foreground group. Pressing Ctrl+C usually sends SIGINT to the **entire group**. It does not mean the terminal always sends it only to <code>less</code>, or that a backgrounded shell must also terminate.

Each process may catch or ignore signals differently, so not all stages necessarily return the same status. If you need to understand the outcome, inspect job status or the exit codes of the relevant stages.

### 10.2. Ctrl+Z stops a job; it does not mean completion

When a foreground job receives SIGTSTP, it can become **stopped**. The process still exists and may continue holding files, locks, or connections. An interactive shell typically tracks that state so you can use <code>jobs</code> followed by <code>fg</code> or <code>bg</code> on the right job.

Do not treat a <code>Stopped</code> job as successful, and do not use Ctrl+Z as a clean shutdown mechanism for a program that needs to flush data.

### 10.3. Ctrl+D is EOF under line discipline semantics

In canonical mode, when Ctrl+D is entered at the start of an empty line, a read operation may receive **0 bytes** to indicate EOF. If characters are already buffered on the line, Ctrl+D usually causes that pending data to be returned **without adding a newline**, rather than immediately producing EOF.

An interactive shell receiving EOF at its prompt may exit. That is the **application handling EOF**, not the kernel sending SIGTERM/SIGKILL.

In a raw-mode program, Ctrl+D may simply be a byte whose meaning is decided by the application.

### 10.4. Ctrl+C is not byte 0x03 everywhere

If you write byte 0x03 into a **pipe** connected to the stdin of a program without a TTY, that byte may simply be **data**. It does not automatically trigger the terminal line discipline and SIGINT the way pressing Ctrl+C on a terminal with <code>ISIG</code> enabled does.

To cancel a process in automation, use the signal/process manager API with proper permissions and targets instead of expecting stdin data to turn into a signal.

## 11. termios: canonical, noncanonical, and echo

**termios** is the Unix interface for configuring terminal endpoint behavior. Core flags:

- **ICANON:** the terminal line discipline buffers and processes input line-by-line; supports line-editing characters or EOF according to configuration.
- **ECHO:** the terminal driver echoes input characters back to the display side when appropriate.
- **ISIG:** configured control characters such as VINTR/VQUIT/VSUSP can generate signals.
- **I/O transformations:** other flags adjust CR/LF translation, output flow, bytes, and non-line reads.
- **VMIN/VTIME:** help control data-return conditions in noncanonical mode.

| Mode | Typical behavior | Use case |
| --- | --- | --- |
| Canonical + ECHO | Reads lines and echoes characters per configuration | Normal terminal input |
| Canonical + noecho | Reads lines without echoing characters | Some password prompts |
| Noncanonical | Can return input before a newline is entered | TUIs, single-key readers |
| Raw mode | Suppresses special input/output processing and transformations | Editors / full-screen apps |
| ISIG enabled | VINTR/VSUSP characters can trigger signals | Normal interactive terminals |
| ISIG disabled | Characters can pass through to the application to handle | Certain raw applications |

Do not equate "raw" with **merely turning off echo**. A raw application may modify many termios flags, making proper configuration restoration critical.

### 11.1. Inspecting terminal state with stty

On Unix systems with <code>stty</code>:

~~~bash
stty -a
~~~

If stdin does not point to a terminal, <code>stty</code> may report an error like:

~~~text
stty: 'standard input': Inappropriate ioctl for device
~~~

This only states that **the FD stty is using does not support terminal ioctl operations**; it is not sufficient to conclude the entire session lacks a controlling terminal.

When a process has a controlling terminal and appropriate open permissions:

~~~bash
stty -a < /dev/tty
~~~

This provides <code>/dev/tty</code> as dedicated stdin for <code>stty</code>. If the session has no controlling terminal, opening that file still fails.

### 11.2. Do not experiment with disabling echo and leave the terminal broken

A command like <code>stty -echo</code> stops typed keys from being echoed by the driver. If a script dies before restoring settings, the user can be left with a terminal that is difficult to use.

For learning, **prefer the read-only command** <code>stty -a</code>. When a program leaves a terminal in an abnormal state, a user can try <code>stty sane</code> or <code>reset</code> on the affected terminal; they attempt to return settings to commonly usable defaults, **without guaranteeing restoration of every previous custom setting**.

Real applications must save the original termios state and restore it on exit paths they can handle; a SIGKILL or crash can still bypass cleanup.

### 11.3. Terminal window, stty size, and SIGWINCH

~~~bash
stty size
~~~

On supported systems, this may print the row and column counts, such as <code>24 80</code>. If the FD is not a terminal, the operation may fail.

When the terminal window size changes, the kernel/terminal subsystem can update the window size and emit **SIGWINCH** to the appropriate process group. Full-screen applications such as pagers or editors can use that event to redraw the UI.

The <code>COLUMNS</code>, <code>LINES</code>, and <code>TERM</code> variables are shell/app-level environment information, **not a replacement for querying TTY size directly**.

## 12. The terminal driver and shell both participate in command input

A <code>read</code> command in Bash involves two distinct layers:

1. **TTY driver:** delivers input according to canonical/noncanonical/echo modes and handles special terminal characters when enabled.
2. **Bash builtin <code>read</code>:** parses received bytes/strings into variables according to <code>IFS</code>, <code>-r</code>, timeout, and Bash options.

~~~bash
IFS= read -r line
printf 'Read: <%s>\n' "$line"
~~~

This snippet reads from **current stdin**. If stdin is a file or pipe, it reads data from there without needing a terminal; if stdin is a TTY in canonical mode, the user usually types a line and presses Enter.

### 12.1. Readline and TUI applications do not necessarily use canonical input

Interactive Bash can use Readline to handle line editing, history, and arrow keys; applications such as editors or pagers often switch the terminal into their own input mode.

Therefore, you cannot say that all line editing at a Bash prompt is done by kernel canonical mode, or that every Ctrl key always generates a signal. You must examine **the current termios state and the foreground application**.

### 12.2. Why do terminal apps sometimes "swallow" keys?

A foreground TUI can interpret control characters itself as application commands, or the kernel can turn them into signals if ISIG remains enabled. While a full-screen app is running, key combinations may behave differently than at the Bash prompt.

Automation should not drive arbitrary TUIs by pushing bytes into a pipe without knowing whether the app requires a PTY, raw mode, terminal dimensions, or specific screen responses.

## 13. Does stdin/stdout being a TTY affect output?

CLIs commonly check <code>isatty</code> or an equivalent API to decide how to display output.

| stdout is a terminal | stdout is a pipe/file |
| --- | --- |
| May enable colors, animations, progress bars | May disable colors/progress for easier parsing |
| May format tables fitted to terminal width | May emit plain or structured text |
| May open a pager interactively | May skip opening a pager |
| Writes results immediately with terminal-oriented buffering | May switch to block buffering |
| May use CR characters to update a single line | Should avoid control sequences that corrupt logs |

This is **common application behavior**, not a universal contract for all programs. Some applications provide <code>--color=always</code>, <code>--color=never</code>, or custom flags; many programs still emit escape codes even when stdout is not a TTY.

### 13.1. An example without external applications

~~~bash
if [[ -t 1 ]]; then
    printf 'Dang hien thi tren terminal\n'
else
    printf 'Output dang duoc redirect/piped\n'
fi
~~~

When run directly in a terminal, the condition can be true; when piped:

~~~bash
bash -c 'if test -t 1; then echo TTY; else echo NOT_TTY; fi' |
    cat
~~~

The stdout of <code>bash -c</code> is a pipe, so it typically prints <code>NOT_TTY</code> even though <code>cat</code> writes the final result to the terminal. Checking TTY **is a check on a specific process's FD**, not on the entire pipeline.

### 13.2. Machine-readable logs should not depend on terminal appearance

An application that outputs JSON for other tools to parse should provide a no-color, no-progress, no-prompt mode. Do not try running everything with <code>ssh -t</code> just to "look like a terminal", because a PTY can cause programs to change buffering, translate output characters, or inject escape sequences.

If output goes to an automated parser, prefer stable data formats and only allocate a PTY when true interaction is needed.

## 14. Pipelines, redirection, and controlling TTY

Consider three cases:

~~~bash
my_tool
my_tool > './output.txt'
printf 'input\n' | my_tool
~~~

- First line: if invoked from an interactive terminal, FD 0/1/2 of <code>my_tool</code> usually inherit the PTY slave.
- Second line: stdout is redirected to a file; stdin may still be a terminal.
- Third line: stdin of <code>my_tool</code> is a pipe; stdout may still be a terminal.

These are **conditional scenarios**. A launcher or parent script may already have redirected FDs earlier, causing them not to be terminals even inside a GUI window.

### 14.1. A pipe does not automatically get a line discipline

If an application only receives input from a pipe, the kernel does not automatically provide canonical line editing or Ctrl+C-to-SIGINT as a TTY does. The application can parse bytes itself, but that is a different protocol.

Similarly, the <code>TERM</code> variable does not turn a pipe into a PTY; changing <code>TERM</code> only changes environment information visible to the application, without providing a new terminal device.

### 14.2. Fully redirected yet still having a controlling terminal

A process belonging to a session with a controlling terminal can redirect all of stdin/stdout/stderr to files. The process may still have a controlling terminal at the session level if it did not detach, yet <code>test -t 0</code>, <code>test -t 1</code>, and <code>test -t 2</code> can all be false.

This is the core example for not confusing **"an FD is a terminal"** with **"the session has a controlling terminal"**.

## 15. SSH: when to allocate a PTY with -t and when not to?

An SSH session can be allocated a **remote PTY** or simply connect stdin/stdout/stderr over SSH transport. A PTY changes how the remote app receives input, controls the terminal, and renders output.

~~~bash
ssh user@example-host
~~~

When opening an interactive login shell and local stdin is a terminal, OpenSSH typically requests a remote PTY. With an explicit remote command:

~~~bash
ssh user@example-host 'uname -a'
~~~

it normally does not request a PTY, unless configuration or options force allocation.

### 15.1. -t requests PTY allocation

~~~bash
ssh -t user@example-host 'bash'
~~~

<code>-t</code> requests pseudo-terminal allocation, suitable for interactive shells, pagers, or TUIs. In CI where local stdin is not a terminal, OpenSSH has <code>-tt</code> to **force requesting** PTY allocation; success still depends on server/policy.

**Do not use <code>-tt</code> to fix every error:** a PTY can change buffering, line endings, echo, or cause applications to emit colors/escape sequences.

### 15.2. -T disables PTY allocation

~~~bash
ssh -T user@example-host 'printf "hello\n"'
~~~

<code>-T</code> disables PTY allocation. This is usually the right choice for batch remote commands and output intended for machine parsing.

| Goal | Recommended approach |
| --- | --- |
| Interactive login shell | With PTY |
| Running a batch command, capturing stdout | No PTY unless required |
| TUI requiring a terminal | <code>ssh -t</code> when policy permits |
| Streaming binary data over stdout | Avoid PTY |
| CI without prompts | <code>ssh -T</code> when appropriate |

### 15.3. Two machines do not share one session/PID

The local SSH client and the remote SSH server/shell are separate processes, potentially running on different OSes. The local terminal and remote PTY are bridged over SSH; **there is no shared PGID/PID** across the two machines. Reliably cancelling a remote job requires remote process management mechanisms, not merely signaling the local PID.

## 16. Docker and containers: -i vs. -t

The Docker CLI has two flags often used together that are not synonymous:

- <code>-i</code> keeps stdin attached/open per Docker's mechanism.
- <code>-t</code> allocates a pseudo-TTY for the program inside the container.

~~~bash
docker exec -it example-container /bin/sh
~~~

This is an interactive shell example; the container must exist and be running, have <code>/bin/sh</code>, and the caller must have Docker permissions. Do not run it against a real container without confirming the target.

For batch commands, a TTY is not necessarily required:

~~~bash
docker exec example-container sh -c 'printf "READY\n"'
~~~

If you run <code>docker exec -it</code> in CI where stdin has no terminal, you may encounter a message like:

~~~text
the input device is not a TTY
~~~

In that case, check the actual requirement: if the program only runs batch work, drop the PTY request; if it genuinely needs interactive input, provide an appropriate environment or design a non-interactive mode.

### 16.1. Kubernetes exec also has two modes

With appropriate Kubernetes/pod permissions:

~~~bash
kubectl exec -it example-pod -- /bin/sh
~~~

is typically for an interactive shell. A batch command:

~~~bash
kubectl exec example-pod -- /bin/sh -c 'printf "READY\n"'
~~~

may not need <code>-it</code>. A PTY does not grant root, change RBAC, or determine the PID namespace; it is simply a **terminal interface** for the command.
## 17. Terminal multiplexers: when multiple PTY layers exist

Tools such as <code>tmux</code> or <code>screen</code> can insert another terminal-control layer between the outer terminal window and the shell inside a pane:

~~~text
Terminal emulator
  └── Outer PTY
       └── tmux client/server
            └── Per-pane PTY
                 └── shell or foreground program
~~~

This is a **terminal flow diagram**, not guaranteed to represent the exact parent–child process tree. A multiplexer can manage multiple panes, allocate a separate PTY per pane, and keep sessions alive when the user detaches the client.

### 17.1. Detaching is not terminating work

When detaching from tmux, the client no longer displays that session, while the server, PTYs, and applications inside panes can keep running. This is a key difference from processes that depend solely on the outer terminal window.

Do not assume every job still running after closing a terminal tab has become a proper daemon. Identify **which process holds the PTY master**, which service/session manages it, and the signal policy when the connection closes.

### 17.2. TERM and terminal dimensions can differ across layers

The outer terminal emulator and the inner pane PTY may advertise different terminal capabilities. Multiplexers typically provide their own <code>TERM</code> value or terminfo entry.

If an app has broken function keys or colors, inspect the configuration at each layer. Arbitrarily changing <code>TERM</code> does not create real terminal capabilities; use a terminal type supported across all layers and applications.

## 18. CI, cron, schedulers, and non-interactive programs

A script containing:

~~~bash
read -r -p 'Continue? [y/N] ' answer
~~~

may make sense when a human is operating interactively, but in CI:

- stdin may be <code>/dev/null</code>, a pipe, or a file.
- Reading input may immediately return EOF, **misread pipeline data**, or wait on a producer that never sends anything.
- <code>/dev/tty</code> may fail to open because the session has no controlling terminal.
- Tools needing a password or TUI may refuse to run and report "not a tty".
- Printing prompts to stdout may corrupt output that another program intends to parse.

### 18.1. Designing a clear non-interactive mode

A CLI built for automation should:

1. Allow supplying all required arguments or configuration before running.
2. Not unexpectedly prompt if there is no interactive input.
3. If information is missing, return a **clear error code and message on stderr** instead of hanging indefinitely.
4. Provide a method for receiving credentials compatible with secrets systems without printing tokens/passwords to logs.
5. Support a stable output mode (e.g., JSON/no-color) when applicable.
6. Define timeouts and cancellation states appropriate to the domain.

Illustrative example **for a tool that genuinely requires TTY input**:

~~~bash
if [[ ! -t 0 ]]; then
    printf 'stdin is not a TTY: provide explicit options\n' >&2
    exit 2
fi

IFS= read -r -p 'Continue? [y/N] ' answer
if [[ $answer == y || $answer == Y ]]; then
    printf 'Confirmed\n'
else
    printf 'Cancelled\n'
fi
~~~

Do not use this pattern for a tool whose primary purpose is **reading from a stdin pipe**, or you will accidentally reject valid data sources. Requiring a TTY must follow the **operational contract**, not merely the script author's preference.

### 18.2. Check each FD individually; do not rely on TERM

~~~bash
printf 'TERM=<%s>\n' "${TERM-}"

for fd in 0 1 2; do
    if test -t "$fd"; then
        printf 'fd %s: TTY\n' "$fd"
    else
        printf 'fd %s: non-TTY\n' "$fd"
    fi
done
~~~

Even when <code>TERM=xterm</code>, stdin or stdout can still be a pipe or file. Conversely, a PTY may exist while TERM is set incorrectly. **Those are two separate issues.**

### 18.3. Do not allocate a PTY to mask data-formatting bugs

Allocating a pseudo-PTY can be a solution for interactive apps, but it is not a fix for batch APIs. A PTY can:

- Cause output to include escape codes and echo.
- Alter buffering and line endings.
- Trigger unintended prompts or pagers.
- In some transport tools, make it harder to separate stdout and stderr per the original protocol.

For tasks requiring log/JSON/CSV parsing or binary transfer, prefer **no PTY** unless the application strictly requires a terminal.

## 19. Windows Console, ConPTY, and PowerShell

Windows has the Console model and **ConPTY** (*Windows Pseudo Console*), providing an interface for terminal emulators and console applications. They serve interactive needs similar to a PTY, but **are not a clone of POSIX APIs** for controlling terminals, PGIDs, sessions, or termios.

| Concept | Typical Unix | Typical Windows |
| --- | --- | --- |
| Virtual terminal | PTY master/slave | ConPTY / Windows Console |
| Terminal emulator | xterm, GNOME Terminal, iTerm2... | Windows Terminal or other apps |
| Shell | Bash, zsh, <code>pwsh</code> | PowerShell, CMD, <code>pwsh</code> |
| Keyboard signals | SIGINT/SIGTSTP from terminal driver via termios | Console control events and host behavior |
| Size/mode | termios, ioctl, stty | Console APIs / VT mode / ConPTY |
| Process group management | POSIX PGID/SID, job control | Separate process groups / Job Objects / console semantics |

### 19.1. Checking redirection in PowerShell

In a host that provides the corresponding console API:

~~~powershell
[Console]::IsInputRedirected
[Console]::IsOutputRedirected
[Console]::IsErrorRedirected
~~~

These .NET properties help determine whether standard streams are redirected according to the current console API; **do not claim they are completely equivalent to <code>isatty</code> across every PowerShell host**, especially embedded or remote hosts.

Environment information:

~~~powershell
$PSVersionTable.PSVersion
$Host.Name
~~~

Those values alone do not prove stdin/stdout are terminals. Windows PowerShell 5.1 typically uses the executable <code>powershell.exe</code>, while PowerShell 7+ uses <code>pwsh</code>; input/output mechanisms and encodings also differ between versions.

### 19.2. Ctrl+C on Windows is not native POSIX SIGINT

The Windows console has **console control events** and its own process creation APIs. Therefore:

- Do not equate Ctrl+Z in Windows PowerShell with Unix SIGTSTP.
- Do not treat <code>Stop-Process</code> on Windows as sending POSIX SIGTERM for graceful shutdown.
- Do not assume <code>kill -TERM</code> works with exact Unix semantics on Windows.
- For long-running tasks, use a supervisor/process manager and shutdown mechanisms supported by the host/application.

### 19.3. PowerShell 7 on Unix still uses Unix PTYs at the OS layer

When <code>pwsh</code> runs on Linux or macOS, its process can use a Unix TTY/PTY if allocated. Still, PowerShell commands, the object pipeline, runspaces, and key handling are not Bash job control or Bash <code>trap</code>.

If a PowerShell script needs to run from CI, provide an explicit non-interactive interface instead of assuming a console or PTY is always present.

## 20. Security and reliability when using terminals

Terminals interpret control characters, so displayed data is **not always harmless text**.

### 20.1. Escape sequences from untrusted sources

Terminal applications typically understand ANSI/VT escape sequences, and some terminals also support advanced control sequences such as OSC. If you print raw logs or output from an untrusted source verbatim, control bytes can clear the screen, overwrite lines, change colors, or trigger terminal-specific behaviors.

When displaying untrusted data, consider **escaping/sanitizing control characters** and using appropriate viewers rather than writing raw bytes directly to the terminal.

### 20.2. A TTY does not automatically make a program secure

An application refusing to run without a TTY can be an operational or security constraint of that tool itself. Allocating a PTY does not replace authentication, access control, script signing, or intentional confirmation mechanisms.

Do not use a PTY to bypass a tool's or system's policy. For automation, use vendor-supported APIs and execution methods.

### 20.3. Password prompts and data on stdin

If stdin is dedicated to a data pipeline, a program invoking a prompt may mistakenly read data bytes as responses. If it tries to open <code>/dev/tty</code>, that may fail in CI or containers.

A proper secrets architecture separates **data streams**, **authentication inputs**, and **diagnostic logs**. Never print secrets to stdout/stderr, do not assume disabling echo is sufficient security, and do not pass tokens directly on the command line when safer interfaces/mechanisms exist.
## 21. Diagnostic table: which errors are actually TTY/PTY related?

| Symptom | Hypothesis to check | Verification step |
| --- | --- | --- |
| <code>not a tty</code> | The FD the app checks is a pipe/file | <code>test -t 0</code>, <code>test -t 1</code>, <code>tty</code> |
| <code>stty: Inappropriate ioctl for device</code> | The FD used by <code>stty</code> is not a TTY | <code>test -t 0</code>; if a controlling TTY exists, try read-only <code>stty -a < /dev/tty</code> |
| TTY exists but <code>TERM</code> is empty/wrong | Display capability configuration mismatch | Compare TERM value, actual terminal, and terminfo |
| Reading stdin hangs in CI | Script is waiting for a prompt/data | Check where stdin comes from and whether a timeout exists |
| Reading from pipe drops data | A prompt accidentally consumed input bytes | Separate data stream from prompt/TTY |
| Ctrl+C stops the entire pipeline | Terminal sends SIGINT to the foreground group | Inspect PGID/TPGID and job control |
| Ctrl+C behaves differently than interactively | Process lacks TTY/ISIG, or host handles keys differently | Inspect TTY, termios, and process stop API |
| Background job stops when reading keys | SIGTTIN sent to background group | <code>jobs</code>, <code>ps</code> state, PGID/TPGID |
| Background job cannot write to terminal | TOSTOP/SIGTTOU or permissions | <code>stty -a</code>, process group |
| Typed characters do not appear on screen | ECHO is off or app manages the screen | Observe <code>stty -a</code> and foreground app |
| Arrow keys/colors broken in tmux | TERM/terminfo mismatch across layers | Check TERM inside and outside tmux |
| SSH remote app says a terminal is required | Remote command was not allocated a PTY | Check <code>ssh -t</code>/<code>-T</code> and policy |
| <code>docker exec -it</code> fails in CI | Local stdin is not a TTY | Run batch command without allocating a PTY if appropriate |
| Logs contain escape codes when PTY is allocated | App enabled colors/progress/TUI | Disable color or use machine-readable output |
| Cannot open <code>/dev/tty</code> | Process has no controlling terminal or lacks permission | Check session/launcher; do not rely solely on basic file tests |
| Process keeps running after closing tab | Multiplexer/supervisor/daemonization or HUP policy | Inspect session, process tree, and process manager |

### 21.1. A layered investigation workflow

1. **Identify the program actually running:** Bash, PowerShell, a native CLI, or a terminal application?
2. **Identify the launch context:** GUI terminal, tmux, SSH, container, CI, or scheduler?
3. **Read the state of FD 0/1/2:** which ones are TTYs, and which are pipes/files?
4. **Check the controlling terminal:** does the session have a terminal, distinct from stdin?
5. **Observe PID, PPID, SID, PGID, TPGID, TTY:** treat this as a point-in-time snapshot.
6. **Read <code>TERM</code> and <code>stty -a</code> if a TTY is present:** canonical, echo, ISIG, dimensions.
7. **Determine the application's requirements:** does it need line editing/TUI, or just text/JSON from stdin?
8. **Check signals and foreground:** are Ctrl+C/Z handled by the terminal driver or the application?
9. **Test on small, non-sensitive data:** avoid running interactive commands that mutate production state.
10. **Fix at the right layer:** allocate a PTY when interaction is needed; omit PTY for machine-readable data; fix scripts so they do not prompt in CI.

Do not use a symptom like <code>not a tty</code> to conclude that the kernel, Bash, or filesystem is broken. It is usually an **I/O interface difference**.

## 22. Safe lab: observing TTY without breaking configuration

This lab only uses **status-reading** commands or short-lived <code>sleep</code> child processes. Do not run <code>stty -echo</code>, do not send signals to processes outside your session, and do not alter terminal policies.

### 22.1. Experiment 1: an interactive shell

~~~bash
printf 'Shell PID=%s\n' "$BASHPID"
tty

for fd in 0 1 2; do
    if test -t "$fd"; then
        printf 'FD %s: tty\n' "$fd"
    else
        printf 'FD %s: non-tty\n' "$fd"
    fi
done
~~~

Note the device name printed by <code>tty</code> (for example <code>/dev/pts/2</code>). Never hardcode that name for another session.

### 22.2. Experiment 2: replacing stdin with a pipe

~~~bash
printf 'hello\n' | bash -c '
    tty
    test -t 0 && printf "Input is TTY\n" || printf "Input is pipe\n"
    test -t 1 && printf "Output is TTY\n" || printf "Output is not TTY\n"
'
~~~

When invoked from a normal terminal window, the child Bash's stdin is a pipe while its stdout may still be a TTY. This helps separate **input source** from **output destination**.

### 22.3. Experiment 3: read-only termios inspection

~~~bash
if test -t 0; then
    stty -a
else
    printf 'stdin is not a terminal; skip stty -a\n'
fi
~~~

You can look for tokens such as <code>icanon</code>, <code>echo</code>, <code>isig</code>, row/column counts, or control characters. Values vary by terminal and OS.

**Do not change** these flags in this exercise; just observe them so you avoid leaving the terminal "without echo" afterward.

### 22.4. Experiment 4: observing a child's process group

~~~bash
sleep 3 &
child_pid=$!

ps -o pid,ppid,sid,pgid,tpgid,tty,stat,comm -p "$child_pid"
wait "$child_pid"
~~~

The <code>ps</code> command with these columns targets Linux procps-ng. If another OS does not support them, consult its <code>ps</code> manual. Compare PID, PPID, PGID, and TTY with the current shell; do not expect them all to be equal, because job control can change the group.

### 22.5. Experiment 5: creating a PTY with the script utility (when available)

On Linux with util-linux <code>script</code>, for example:

~~~bash
script -q -c 'tty; test -t 0 && echo INPUT_TTY; test -t 1 && echo OUTPUT_TTY' /dev/null
~~~

The <code>script</code> utility typically creates a pseudo-terminal to run a command and record the interaction; here <code>/dev/null</code> is used as the transcript target. **Only try this if a compatible <code>script</code> utility is available and you know which command it will run.**

On macOS/BSD, the <code>script</code> interface can **differ** (the <code>-c</code> option may not exist). Do not copy a Linux command and conclude PTYs are broken just because the tool rejects an option.

Compare this output with a command run without a PTY in CI. The main effect is **what the child command sees as its terminal**, not turning the outer caller's stdin/stdout into a PTY in every sense.

## 23. Self-check exercises and guided answers

### Exercise 1. Terminal emulator or shell?

**Question:** Is the application that renders colors and captures keystrokes in a terminal window Bash or the terminal emulator? Who parses the command <code>grep file</code>?

**Answer:** The emulator draws the UI and passes input/output over the PTY; Bash or the respective shell parses the command, resolves the executable, and sets up pipelines. Both may participate in input line editing depending on configuration.

### Exercise 2. PTY master and slave

**Question:** In a Unix terminal emulator, which end does the shell process normally open as its terminal: the PTY master or slave?

**Answer:** Typically the **slave**. The emulator holds the master and reads/writes bytes through it; the kernel handles terminal semantics in between.

### Exercise 3. Is TERM a TTY check?

~~~bash
TERM=xterm-256color
printf 'value\n' | bash -c 'test -t 0 && echo TTY || echo NO_TTY'
~~~

**Answer:** Typically prints <code>NO_TTY</code> because stdin is a pipe. The TERM variable does not create a new TTY device.

### Exercise 4. How does stdin's TTY status differ from the controlling terminal?

A process belongs to a session with a controlling PTY, but redirects stdin from a file.

**Question:** Can <code>tty</code> say "not a tty"? Does the process still have a controlling terminal?

**Answer:** Yes, it can. <code>tty</code> checks stdin; redirecting FD 0 does not necessarily remove the session's controlling terminal.

### Exercise 5. Foreground group and Ctrl+C

An interactive shell runs a three-process pipeline in the same foreground PGID.

**Question:** Which process(es) does Ctrl+C usually target?

**Answer:** The terminal driver typically sends SIGINT to the **foreground process group** (when ISIG/settings apply), not solely to the last stage.

### Exercise 6. Is Ctrl+D a signal?

**Answer:** No. In canonical mode, VEOF affects read operations. A shell may exit after reading EOF, but that is not the kernel sending SIGKILL.

### Exercise 7. Background job reading the terminal

A background process tries to read the controlling terminal, and the shell reports <code>Stopped (tty input)</code>.

**Answer:** The job may receive SIGTTIN from the terminal driver under job control rules. Design it not to prompt in the background or bring the job to the foreground properly, rather than assuming backgrounding removes the controlling terminal.

### Exercise 8. Why does stty fail in CI?

**Answer:** <code>stty</code> requires terminal ioctl operations on an appropriate FD; if stdin is a pipe/file or there is no controlling terminal, it cannot operate on it. That is not proof that all I/O is broken.

### Exercise 9. ssh -t or ssh -T for JSON reports?

**Answer:** If the remote command supports non-interactive output and clean JSON is needed, **no PTY** is usually preferred—for example, <code>ssh -T</code> when appropriate. Allocate a PTY only when the application strictly requires a terminal.

### Exercise 10. Docker exec -it in CI

**Question:** When Docker reports "the input device is not a TTY", do you necessarily have to modify the Docker image?

**Answer:** No. First determine whether CI stdin has a terminal and whether the task requires interaction. For batch commands, drop <code>-t</code> and pass inputs/arguments explicitly.

### Exercise 11. Does PowerShell 7 -Parallel mean a new PTY?

**Answer:** No. Parallel runspaces are a different execution concept and do not automatically allocate a PTY per item. A PTY is a system-level terminal mechanism.

### Exercise 12. Why keep escape codes out of machine-readable logs?

**Answer:** Escape codes are interpreted by terminal emulators and can break text/JSON stability or produce misleading displays. Use structured, colorless output modes, and escape untrusted input when needed.

## 24. Synthesis scenario: from development terminal to CI

A team is building a <code>generate-report</code> tool. When run in a terminal, it prompts for the report name, shows a progress bar, and finally prints JSON. In CI, it may hang on the prompt or emit output containing escape codes that break the JSON parser.

### 24.1. Path analysis

~~~mermaid
flowchart TD
    A["Report generation tool"] --> B{"Is stdin a TTY?"}
    B -->|Yes| C["May prompt user if interaction is allowed"]
    B -->|No| D["Require non-interactive arguments/config"]
    C --> E{"Is stdout a TTY?"}
    D --> E
    E -->|Yes| F["May render progress / colors"]
    E -->|No| G["Emit stable data without escape codes"]
    F --> H["Verify logic, stdout/stderr, and exit code"]
    G --> H
~~~

This is a suggested design diagram, not a rule that every tool must prompt whenever stdin is a TTY. Whether to prompt should be governed by the **CLI contract**, not solely the value of <code>isatty</code>.

### 24.2. A Bash skeleton illustrating the interface

~~~bash
#!/usr/bin/env bash

report_name=''

if [[ $# -ge 1 && -n $1 ]]; then
    report_name=$1
elif [[ -t 0 ]]; then
    IFS= read -r -p 'Report name: ' report_name
else
    printf 'Usage: %s REPORT_NAME\n' "$0" >&2
    exit 2
fi

if [[ -z $report_name ]]; then
    printf 'Report name must not be empty\n' >&2
    exit 2
fi

if [[ -t 2 ]]; then
    printf 'Generating report...\n' >&2
fi

# Protocol illustration only: does not call a real report generator.
printf 'Report name: %s\n' "$report_name"
exit 0
~~~

Characteristics:

- If an argument is given, stdin does not need to be read.
- If no argument is given and stdin is a terminal, it may prompt.
- In CI without a TTY stdin, a missing argument produces a **clear error** instead of waiting for keystrokes.
- Progress messages go to **stderr** when stderr is a TTY.
- Business output goes to stdout; in a real product, use a well-defined machine-readable structure if needed.
- Values are quoted when printed to avoid unwanted word splitting and globbing.

This skeleton does not guarantee the report name is safe if later used as a **file path** or sent to an API; in that case, input validation and path controls per business requirements are also necessary.

### 24.3. Why not add a PTY to every CI job?

Allocating a PTY can cause applications to switch into interactive mode rather than machine mode. CI will have no human to answer prompts; or stdout may contain colors/progress written into artifacts.

A more reliable approach is: **fully specified inputs, schema-defined outputs, explicit exit codes, and no prompts during automation**. A PTY is only an interactive transport when the work truly requires it.

## 25. Pre-release checklist for command-line tools

- **Separate shell and terminal emulator:** which program parses commands, and which renders the screen?
- **Determine whether a TTY or only stdin is needed:** do not call the terminal "the keyboard" in all contexts.
- **Understand PTY master–slave:** know which side is the emulator/launcher and which is the shell/app.
- **Check each FD by role:** stdin (0), stdout (1), and stderr (2) can differ.
- **Distinguish <code>tty</code> from controlling terminal:** <code>tty</code> typically checks stdin and does not tell the whole story about the session.
- **Distinguish PID, PPID, PGID, SID, TPGID:** do not substitute the process tree for the foreground group.
- **Understand job control:** <code>jobs</code>/<code>fg</code>/<code>bg</code> depend on the shell and session.
- **Know Ctrl+C/Ctrl+Z affect the foreground process group:** they do not always target a single PID.
- **Know Ctrl+D is EOF, not a signal:** behavior varies with canonical/raw mode.
- **Inspect termios before modifying:** ICANON, ECHO, ISIG, window size.
- **Do not leave a terminal without echo:** applications changing modes must restore them on exit paths whenever possible.
- **Do not assume <code>TERM</code> proves a PTY exists:** inspect FDs and session.
- **Choose the right SSH PTY mode:** <code>-t</code> for interactive, <code>-T</code> for batch when appropriate.
- **Do not use <code>-it</code> in containers out of habit:** separate stdin needs from pseudo-TTY needs.
- **Support non-interactive mode in CI:** never wait on unexpected prompts; use proper status codes and timeouts.
- **Keep machine output clean:** exclude escape codes, progress bars, and prompts from structured data.
- **Do not let untrusted input control the screen:** consider escaping/sanitizing control characters when displaying logs.
- **Know the platform:** Unix PTYs and ConPTY/Windows Console do not share identical job control APIs.
- **Test in real target environments:** GUI terminal, SSH, container, tmux, CI, and Windows/Unix if supported.
- **Diagnose at the right layer:** bytes/FD, controlling terminal, process group, termios, application, or transport.

---

**Takeaway:** A **TTY** is an OS-level terminal interface on Unix; a **PTY** is a master–slave device pair allowing terminal emulators, SSH, and containers to provide an emulated terminal to programs. A **controlling terminal** is the association between a terminal and a **session**; it is not synonymous with stdin, stdout, or a GUI window. A terminal has a **foreground process group**, so Ctrl+C/Ctrl+Z typically act on a process group per termios settings, whereas Ctrl+D is an input EOF mechanism and not a signal. When automating, check whether each FD is a TTY, whether a program truly needs a PTY, and whether it can run non-interactively. Allocate a PTY only when **terminal interaction** is required; for pipelines, CI, and machine-readable data, prefer explicit interfaces, stable output, and reliable exit codes.