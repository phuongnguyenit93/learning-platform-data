# Multiplexers and Session Persistence

You SSH into a Linux machine, run a long log-inspection command, open an editor in the terminal, and switch across a few shells to monitor resources. If your network flickers, your laptop switches Wi-Fi, or the terminal window closes, what happens? **Keeping an interactive session alive** is not the same as **keeping a background process running**, and certainly not the same as a **managed service configured to restart after a reboot**.

A **terminal multiplexer** like `tmux` or GNU `screen` lets you create multiple windows and terminal panes inside **a session managed on the host**. Users can *detach* from the current UI and later *attach* again from a different SSH connection without rebuilding their entire terminal layout from scratch.

This lesson, **"Multiplexers and Session Persistence"**, belongs to the **Terminal Interaction** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. The goal is to master the shell, paths, quoting, environment variables, I/O streams, pipelines, exit codes, and processes during remote or long-running work—while distinguishing the Unix-like Bash model from PowerShell and Windows Terminal for **safe, testable** automation.

> **Scope:** Primary examples use Bash and `tmux` on Linux, macOS, or compatible Unix-like environments; GNU Screen, WSL, and PowerShell alternatives are explained separately. Session names, paths, and hosts in examples are illustrative. A multiplexer does not guarantee survival across **reboots, killed processes, resource exhaustion, or host logout policies**, and does not automatically verify exit statuses of programs run inside it.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish **terminal emulator**, **shell**, **pseudo-terminal (PTY)**, **terminal multiplexer**, SSH client, and SSH server.
- Explain why `tmux` can keep panes alive when an SSH client disconnects, along with the limits of that mechanism.
- Create, name, list, switch, detach, and reattach sessions using safe commands.
- Use **windows** and **panes** to organize editors, logs, commands, and resource monitoring.
- Understand prefix keys, copy mode, scrollback, resizing, and mouse behavior.
- Use a minimal `~/.tmux.conf` and diagnose mismatches in `TERM` or terminal capabilities.
- Understand the relationship among sessions, windows, panes, and shell processes, and verify whether a command is actually still running.
- Distinguish **detach** from **exit**, **kill-session**, closing a pane, and closing an SSH terminal.
- Follow a clean reconnect workflow after network drops without confusing "session exists" with "job succeeded".
- Protect tmux sockets/sessions and avoid inadvertently leaking sensitive data in scrollback or logs.
- Compare `tmux` with GNU Screen, `nohup`, `disown`, `systemd`, `mosh`, and SSH keepalive.
- Distinguish PowerShell jobs/runspaces, Windows Terminal tabs/panes, and `tmux` inside WSL/SSH.
- Practice working across multiple sessions, troubleshooting errors, and choosing the right persistence mechanism.

## 2. Four layers often lumped together as "the terminal"

A command-line window on your personal machine can span several layers:

| Layer | Role | Examples |
| --- | --- | --- |
| **Terminal emulator** | Draws characters, captures keyboard/mouse, renders terminal cells | GNOME Terminal, iTerm2, Windows Terminal |
| **Shell** | Parses commands, expands variables, locates executables, spawns processes | Bash, Zsh, PowerShell |
| **PTY (pseudo-terminal)** | Emulated terminal device/stream pair for interactive processes | PTY allocated by SSH or tmux |
| **Multiplexer** | Manages multiple PTYs and long-lived sessions; supports client attach/detach | tmux, GNU Screen |

Additionally, **SSH** connects client and remote host, optionally allocating a PTY for server-side programs. The terminal window on your laptop is not necessarily the process running on the remote host.

~~~mermaid
flowchart TD
    L["Terminal emulator on laptop"] --> S["SSH client"]
    S --> N["SSH server on host"]
    N --> T["tmux client connecting to tmux server"]
    T --> V["tmux server managing sessions"]
    V --> P1["Pane A: PTY + shell/editor"]
    V --> P2["Pane B: PTY + log viewer"]
    V --> P3["Pane C: PTY + another shell"]
~~~

When SSH drops, the laptop → SSH link breaks, while the **tmux server** and its pane PTYs remain on the host unless the host or processes are terminated.

**Core point:** tmux **does not move running processes onto your personal computer**. It keeps them on the host and lets a new client reattach to the interface.

## 3. Why can an ordinary shell session be lost when SSH disconnects?

An interactive shell running directly over SSH usually depends on the PTY allocated by that SSH session. When the connection drops, the OS and programs may react to **hangup/SIGHUP**, closed stdin/stdout, or I/O errors in different ways.

Possible outcomes:

- The login shell exits; related child processes may also be affected.
- A program receives `SIGHUP` and terminates.
- A process keeps running yet loses any terminal for input or viewing output.
- A process managed separately stays alive, yet you cannot reattach to its old interactive screen.

Thus, never claim **"every SSH process dies on disconnect"** or **"every process survives"**. Outcomes depend on process groups, sessions, signals, how programs open I/O, and system session-management policies.

A multiplexer solves one specific problem: **decoupling the display client's lifetime from the host terminal session's lifetime**.

## 4. Server, session, window, and pane in tmux

A typical organizational hierarchy:

~~~text
tmux server
│
├── session: dev
│   ├── window 0: editor
│   │   ├── pane 0: shell + vim
│   │   └── pane 1: shell + git status
│   └── window 1: logs
│       └── pane 0: tail -f
│
└── session: ops
    ├── window 0: monitor
    │   ├── pane 0: shell
    │   └── pane 1: shell
    └── window 1: notes
        └── pane 0: shell
~~~

| Concept | Explanation |
| --- | --- |
| **tmux server** | Host-side process managing sessions and PTYs |
| **Session** | Named group of windows belonging to a work context |
| **Window** | Screen containing one or more panes; usually listed in the status line |
| **Pane** | A terminal region with its own PTY and shell/program |
| **Client** | A terminal connected to the tmux server to view/control a session |

A session can have multiple attached clients; tmux adjusts display dimensions and attaches/detaches per client. **A client disappearing does not mean the server disappears.**

Note: each pane can run a **different foreground shell or process**; a session is not "one single Bash command".

## 5. Checking whether tmux is available

In a Unix-like shell:

~~~bash
command -v tmux
tmux -V
printf 'TERM=%s\n' "$TERM"
~~~

- `command -v tmux` checks whether the command resolves in the shell.
- `tmux -V` usually prints the tmux version.
- `TERM` indicates the terminal capability profile programs inspect; it is **not the shell name**.

If tmux is missing, installation depends on distro and permissions: package manager, container image, or admin policy. Never install packages onto shared machines without authorization.

### Checking whether you have an interactive terminal

~~~bash
if [[ -t 0 && -t 1 ]]; then
  printf 'stdin/stdout attached to terminal\n'
else
  printf 'No full interactive terminal available\n' >&2
fi
~~~

`-t FD` checks whether a file descriptor is attached to a terminal. In PTY-less CI runs, starting an interactive tmux UI can fail; scripts should distinguish **background commands** from **interactive UI sessions**.

### When your shell is not Bash

`tmux` itself is an external executable, yet examples here using `[[ ... ]]`, `$!`, or Bash features are Bash-specific. On POSIX `sh`, use compatible syntax.

## 6. Creating a named session and attaching for the first time

Run in a Unix-like terminal:

~~~bash
tmux new-session -s study
~~~

This creates a session named `study` and attaches the current terminal to it. Inside the pane, you get a regular shell:

~~~bash
pwd
printf 'Hello from tmux\n'
~~~

Naming sessions after **work goals** helps prevent mistakes across multiple sessions: `study`, `ops-readonly`, `feature-auth`.

### When the name already exists

Two sessions in the same tmux server cannot share the same name. Check first:

~~~bash
tmux list-sessions
~~~

If `study` already exists, attach to it rather than creating duplicates or renaming arbitrarily.

On tmux versions supporting `-A`:

~~~bash
tmux new-session -A -s study
~~~

if the named session exists, `-A` attaches to it; otherwise, it creates it. This is handy for intentional reconnect workflows.

## 7. Prefix key: separating tmux commands from shell keys

Under tmux's default config, **Ctrl+b** is the *prefix*.

How to read **Ctrl+b then d**:

1. Hold Ctrl and press b.
2. Release both keys.
3. Press d.

This is **not** pressing Ctrl, b, and d all at the same time.

| Key after prefix | Default action |
| --- | --- |
| `d` | Detach client from session |
| `c` | Create a new window |
| `n` / `p` | Switch to next / previous window |
| `w` | Interactive window chooser list |
| `,` | Rename current window |
| `$` | Rename current session |
| `%` | Split pane left/right |
| `"` | Split pane top/bottom |
| `o` | Cycle to next pane |
| `x` | Prompt to close current pane |
| `&` | Prompt to close current window |
| `[` | Enter copy mode |
| `?` | List active key bindings |

Key bindings **can be customized**. When "Ctrl+b d" does nothing, check configuration files and `tmux list-keys` instead of assuming all tmux setups share identical defaults.

## 8. Detach vs. exit: the safest distinction to remember

Inside the `study` session, press:

~~~text
Ctrl+b d
~~~

You return to the outer terminal outside tmux. The session and its panes **stay alive** as long as the tmux server keeps running.

Verify:

~~~bash
tmux list-sessions
~~~

Reattach:

~~~bash
tmux attach-session -t study
~~~

### Comparing three actions

| Action | What happens? |
| --- | --- |
| **Detach** `Ctrl+b d` | Disconnects one client from tmux; session remains |
| **Exit** inside a pane shell | Exits that pane's shell/process; pane may close |
| **Kill session** | Destroys the session and disrupts all associated panes/processes |

**Do not type `exit` in every pane when your goal is keeping the session alive.** `exit` closes windows/panes; once the last window closes, the session ends. To step away temporarily, **detach** instead.

## 9. Creating a session without attaching right away

To create a session while staying in your current shell:

~~~bash
tmux new-session -d -s work
~~~

`-d` creates the session detached. Afterward:

~~~bash
tmux list-sessions
tmux attach-session -t work
~~~

This pattern helps prepare sessions from scripts before attaching interactively. However, creating a session **does not mean business work is running**; the new session may simply hold an idle shell waiting at a prompt.

### Adding a window from outside tmux

~~~bash
tmux new-window -t work -n logs
~~~

This creates a window named `logs` inside session `work`. If the session does not exist, the command fails; check status in scripts:

~~~bash
if tmux new-window -t work -n logs; then
  printf 'Created window logs\n'
else
  rc=$?
  printf 'Failed to create window: %s\n' "$rc" >&2
fi
~~~

## 10. Listing and identifying the right session

~~~bash
tmux list-sessions
tmux ls
~~~

Both commands list sessions in the **selected tmux server**.

Select a session:

~~~bash
tmux attach -t work
~~~

When multiple sessions exist, never guess names or rely on list order. Use consistent names and check user/host before acting.

### Listing windows and panes

~~~bash
tmux list-windows -t work
tmux list-panes -t work -F '#{pane_id} #{pane_current_command}'
~~~

`-F` formats output using tmux format variables; `pane_current_command` shows the pane's active command name, **not proof of business outcomes** from an earlier finished command.

Display the current session name from inside tmux:

~~~bash
tmux display-message -p '#{session_name}'
~~~

### Name clearly to avoid mistakes

Instead of generic `test` or `1`, pick descriptive names like `deploy-review` or `log-investigation`; never put passwords or tokens into session names because names appear in commands, listings, and logs.

## 11. Attaching from another client and detaching older clients

If a tmux session is already attached in an old terminal, another client can connect to **the same session** per tmux policy. By default, multiple clients can view and control it together.

To **hand control** from the old terminal to the new terminal:

~~~bash
tmux attach-session -d -t work
~~~

`-d` detaches all other clients from the target session and attaches the current one. It **does not kill the session** or stop processes inside panes.

### Why avoid overusing `-d`?

If two people are pairing on a session or you intentionally use two terminals side by side, `-d` kicks the other client off. On shared hosts, confirm it is your own session and you have authority before detaching other clients.

### What does a multi-client session mean?

Multiple clients share visibility and input into the pane's shell; **commands typed from one client affect everyone attached**. Never use a shared session where an untrusted observer can also type into a privileged shell.

## 12. Windows: separating contexts without extra SSH connections

Inside a session, press:

~~~text
Ctrl+b c
~~~

to create a new window. Each window can hold its own shells and tasks:

~~~text
window 0: editor
window 1: logs
window 2: git
window 3: monitor
~~~

Switch windows:

~~~text
Ctrl+b n       next window
Ctrl+b p       previous window
Ctrl+b w       pick from list
Ctrl+b ,       rename window
~~~

From a shell outside tmux you can also run:

~~~bash
tmux new-window -t work -n review
tmux list-windows -t work
~~~

### Windows vs. terminal emulator tabs

Tabs in Windows Terminal or iTerm2 are managed on the **client machine**. tmux windows belong to the **server-side session**, so attaching from another client restores your entire tmux window layout.

## 13. Panes: splitting one window into multiple terminal regions

In default tmux:

~~~text
Ctrl+b %       Split left/right
Ctrl+b "       Split top/bottom
Ctrl+b o       Cycle pane
Ctrl+b x       Close pane (prompts for confirmation)
~~~

A practical layout:

~~~text
┌─────────────────────┬─────────────────────┐
│ editor / config     │ tail -f app.log     │
│                     │                     │
├─────────────────────┴─────────────────────┤
│ shell: grep, git, build log               │
└───────────────────────────────────────────┘
~~~

Splitting via commands:

~~~bash
tmux split-window -h -t work
tmux split-window -v -t work
~~~

`-h` and `-v` control split orientation per tmux syntax. When scripts create multiple panes, specify the **target window/pane** explicitly; otherwise you may split whichever pane happens to be active.

### Panes are not sandboxes

Each pane has its own PTY and shell/process, yet typically runs under the **same host user account**. Never treat separate panes as a security boundary: commands in pane A and pane B can read/modify the same files and share the same privileges.

## 14. Closing panes, windows, and sessions intentionally

Different scopes of cleanup:

| Goal | Action |
| --- | --- |
| Leave UI while keeping all panes alive | `Ctrl+b d` |
| End a shell inside one pane | `exit` inside that pane |
| Close a pane after confirmation | `Ctrl+b x` |
| Close a window after confirmation | `Ctrl+b &` |
| Stop one named session | `tmux kill-session -t study` |
| Stop the entire selected tmux server | `tmux kill-server` — **high risk** |

**`tmux kill-server` terminates every session on that server.** Never use it just to "exit tmux" when you only want to detach. In admin scripts, never run `kill-session` without verifying which session/panes hold work you need to preserve.

### Inspect before deleting a session

~~~bash
tmux list-sessions
tmux list-windows -t study
~~~

If a session belongs to important work, check each pane and its results before closing. Killing a session severs PTYs and impacts running processes in different ways.

## 15. A practical pane workflow for long investigations

Organizing an `investigate` session:

~~~text
session: investigate
├── window 0 "triage"
│   ├── pane 0: inspection shell
│   └── pane 1: live log tail
├── window 1 "code"
│   └── pane 0: editor
└── window 2 "tests"
    └── pane 0: test runner
~~~

Pre-create the session and windows:

~~~bash
tmux new-session -d -s investigate -n triage
tmux new-window -t investigate -n code
tmux new-window -t investigate -n tests
tmux attach-session -t investigate
~~~

Then use key bindings to split panes as needed. This avoids opening a new SSH connection per terminal, though **all shells in the session still share the same host/user** and filesystem.

### Naming conventions

- Session by **work objective**: `investigate`, `training`.
- Window by **activity type**: `logs`, `editor`, `tests`.
- Pane by **active work stream**.
- Create separate sessions to separate workflows visually; remember new names **do not grant security isolation**.

Avoid spawning dozens of forgotten panes: idle shells and processes still consume resources and may hold file handles or network connections.

## 16. Reconnecting after an SSH drop: step-by-step workflow

Suppose a tmux server runs on `server.example` under user `alice`.

First connection:

~~~bash
ssh alice@server.example
tmux new-session -s work
~~~

Work inside tmux; later the network drops or you close your laptop. When returning:

~~~bash
ssh alice@server.example
tmux list-sessions
tmux attach-session -t work
~~~

If unsure whether the session exists and your tmux supports `-A`:

~~~bash
tmux new-session -A -s work
~~~

### What is preserved?

As long as **the host and tmux server remain alive**:

- Created windows and panes.
- Shells and active processes inside each pane.
- Terminal/scrollback buffer within the configured history limit.
- Layout and session name.

What is **not automatically guaranteed**:

- Any command surviving a host reboot.
- Unflushed disk writes being recovered.
- Network connections held by programs inside panes remaining valid.
- Exited programs automatically exposing their exit codes afterward.
- Your account retaining SSH or tmux access after a policy change.

### Unable to attach?

Check **exact host, user, socket/server, and session** before assuming work was lost. A session created on machine A or under root will not appear when running `tmux ls` on machine B or under another account.

## 17. Attaching directly in a single SSH command

You can ask SSH to allocate a terminal and run tmux right upon connecting:

~~~bash
ssh -t alice@server.example 'tmux new-session -A -s work'
~~~

`-t` requests a pseudo-terminal for the remote command. Without a PTY, interactive tmux attach fails because **there is no terminal** to draw on.

This uses an illustrative host/user; SSH keys, host fingerprints, and network policies still must be configured securely.

### Watch out for quoting

**Two shells** can parse this command:

1. The local shell parsing `ssh ...`.
2. The remote shell receiving the command string and launching `tmux`.

Single quotes here stop the local shell from expanding variables inside the remote string. For complex commands, never concatenate untrusted strings into a remote command string; prefer scripts on the host, explicit parameter contracts, and safe data transfer.

### Reconnect does not bypass authentication

A tmux session can remain alive even after your SSH key/certificate expires or account permissions are revoked. **Session persistence and access authorization are separate concerns.**

## 18. SSH keepalive, reconnect, and multiplexers

An SSH client configuration can pass:

~~~bash
ssh -o ServerAliveInterval=30 -o ServerAliveCountMax=3 alice@server.example
~~~

Idea:

- The client sends periodic keepalive checks over the SSH protocol.
- After repeated missed replies from the server, the client **detects dead connections** faster.
- This does not turn a broken SSH connection into an unbreakable one.

| Mechanism | What it solves | What it does not solve |
| --- | --- | --- |
| SSH keepalive | Keeps NAT/firewalls warm and detects dead links | Does not restore a lost PTY automatically |
| tmux | Keeps remote terminal sessions across disconnects; reattachable | Does not survive host reboots |
| mosh | Improves interactive roaming across network changes where supported | Does not replace schedulers or tmux session management |
| Scheduler/service | Manages long-running tasks, restarts, and logs | Does not provide interactive editor/pane UIs like tmux |

**Common pairing:** SSH into host → attach tmux. SSH/mosh handles transport; tmux handles **the terminal session**.

## 19. Scrollback and copy mode

Your laptop's terminal emulator has its own scrollback, whereas tmux maintains **pane history** on the server up to its configured limit.

In tmux:

~~~text
Ctrl+b [
~~~

enters **copy mode**. You can use navigation keys or PageUp per your key mode, select, and copy text in tmux's buffer if bound. Normally press `q` to exit copy mode.

### Configuring bounded history

In `~/.tmux.conf`:

~~~tmux
set -g history-limit 10000
~~~

This requests a per-pane line history cap per tmux's mechanism, yet **does not guarantee capturing every byte ever printed**. Full-screen programs, the alternate screen, escape/control sequences, and memory limits all affect what remains scrollable.

### What happens with massive output?

- Buffers are finite; oldest lines drop off.
- Some TUIs redraw in place rather than printing linear logs.
- Raising `history-limit` consumes more server RAM.
- Never treat scrollback as long-term audit storage.

When durable evidence is required, **write controlled logs directly from the application or command** instead of relying on copy mode.

## 20. Capturing part of a pane for diagnostics

From a shell with access to the tmux client/server, you can capture lines:

~~~bash
tmux capture-pane -p -S -100 -t work > './work-pane-capture.txt'
~~~

Meaning:

- `capture-pane` reads current visible contents and/or history of the targeted pane.
- `-S -100` sets a relative starting line in history per tmux syntax.
- `-p` prints captured output to stdout.
- Redirection `>` writes to a file in the current shell's working directory.

This command can **overwrite an existing file**. Use safe test/chosen paths; captured content can include commands, tokens, internal paths, private info, and escape sequences.

### Limitations of capture

- Does not guarantee capturing every line printed since the session began.
- Does not retain exit statuses of prior commands automatically.
- May reflect TUI screen state rather than raw structured log lines.
- For machine-readable records, redirect output of the **actual application** to structured log files instead.

### Never capture into public directories

Set strict file permissions; never upload pane captures to public pastes, chat, or CI artifacts without scrubbing sensitive data.

## 21. Scrollback vs. stdout data and application logs

Consider:

~~~bash
my-command > './out.log' 2> './err.log'
rc=$?
printf 'command rc=%s\n' "$rc"
~~~

Even when executed inside a tmux pane, standard shell rules still hold:

- `stdout` and `stderr` are the **command's** streams.
- Redirection decides where they are written.
- `$?` afterward captures the command/pipeline status per Bash semantics.
- tmux merely provides the PTY/UI; it **does not turn output into structured log files**.
- The session staying alive never proves `my-command` succeeded.

### Never turn tmux into a "logging solution"

When you need auditing, timestamps, retention, rotation, or JSON parsing, use proper logging/job systems. Pane history is strictly an **interactive viewport**.

### PTY output can differ from piped output

Programs detecting a TTY on stdout often change behavior:

- Enable colors and escape codes.
- Render progress bars or cursor movements.
- Buffer output differently.
- Launch full-screen interfaces.
- Prompt for human input.

Therefore, a command run inside a tmux pane can emit different output than in CI with stdout redirected to a file. Never use terminal snapshots as an automation source of truth.

## 22. Minimal `~/.tmux.conf` configuration

The per-user config file typically lives at:

~~~tmux
# ~/.tmux.conf — minimal example
set -g mouse on
set -g history-limit 10000
setw -g mode-keys vi
~~~

Meaning:

- `mouse on` enables tmux-handled mouse interactions when the client terminal supports them.
- `history-limit` sets scrollback line capacity.
- `mode-keys vi` enables Vi-style keys in copy and choice modes.

You do not need dozens of options to use tmux effectively. Minimal configs reduce key conflicts, especially across SSH and varied terminal emulators.

### Reloading configuration

From a shell with access to the tmux server:

~~~bash
tmux source-file "$HOME/.tmux.conf"
~~~

Keep in mind:

- Some options apply immediately, while others affect only newly created panes/windows.
- `source-file` **executes tmux configuration commands**, so load only trusted files.
- Unsupported options in your tmux version produce errors.
- Keep changes reversible; never modify another user's configuration.

## 23. `TERM`, terminal capabilities, and Unicode

Inside a tmux pane:

~~~bash
printf 'TERM=%s\n' "$TERM"
printf 'LANG=%s\n' "${LANG-}"
~~~

`TERM` tells applications which terminal capabilities to look up. Inside tmux, it commonly becomes `screen`, `screen-256color`, or `tmux-256color` depending on config and version.

### Common issues

- Editors lose colors or display wrong colors.
- Home/End/arrow keys fail to register properly.
- Unicode characters render as mojibake or boxes.
- Full-screen TUIs misalign layouts.
- `'unknown terminal type'` when terminfo entries are missing.

### The right approach

1. Identify your actual terminal emulator and tmux version.
2. Check `TERM` **outside** and **inside** tmux.
3. Inspect terminfo entries (via `infocmp` or `tput` if installed).
4. Choose a `TERM` value that **programs on the host actually recognize**.
5. Never blindly force `TERM=xterm-256color` inside tmux to "fix colors".
6. Check UTF-8 locales, fonts, and emoji/cell-width support on both client and applications.

`tmux-256color` works great when its terminfo entry is installed. On older remote hosts lacking that entry, programs error out; pick a compatible configuration instead of faking `TERM`.

## 24. Resizing terminals and splitting screens

Dragging the terminal emulator window sends updated dimensions from the client; tmux adjusts pane layouts accordingly. Applications running inside pane PTYs receive size updates, typically via `SIGWINCH` on Unix.

Inside a pane:

~~~bash
stty size
~~~

usually prints rows and columns when stdin is a TTY, or fails if no suitable terminal exists.

### Multiple clients with different window sizes

When multiple clients attach to the same session, visible dimensions depend on tmux's `window-size`/`aggressive-resize` settings and version behavior.

Never assume a session opened on an 80-column laptop screen renders identically on an ultrawide monitor. Full-screen TUIs should react to resize events or be tested across supported dimensions.

## 25. Mouse, copy/paste, and OS clipboard

When enabled:

~~~tmux
set -g mouse on
~~~

tmux handles pane selection clicks, border dragging, and wheel scrolling when supported by the client terminal. However:

- The terminal emulator, tmux, Vim, and other apps can **compete for mouse events**.
- Terminal-emulator mouse selection differs from tmux's copy mode and paste buffers.
- The remote host's clipboard differs from your laptop's OS clipboard.
- OSC 52 and clipboard sync mechanisms carry **support limits and security implications**.

If text selection misbehaves, check **mouse mode** across layers instead of randomly toggling settings.

### Sensitive data in clipboards

Never auto-sync passwords, private keys, or tokens from remote sessions into your client clipboard without checking security policies. Scrollback and tmux paste buffers can linger long after you leave the screen.

## 26. Key conflicts and nested tmux

A user might SSH from machine A into machine B and attach tmux on B, or accidentally launch tmux inside a pane already running tmux.

### Signs you are inside tmux

~~~bash
printf 'TMUX=%s\n' "${TMUX-}"
~~~

`TMUX` is normally exported in each pane's environment. Yet it is **not authoritative authentication**: environment variables can be inherited or manually altered.

### Nested tmux

When two multiplexers share the same prefix key, key presses go to the outer multiplexer first. In default tmux, passing the prefix down one level uses **Ctrl+b then Ctrl+b**, allowing the inner tmux to receive the prefix and the next command key.

Exact behavior depends on custom bindings. The simplest rule is **avoid nesting tmux unless clearly needed**: attach existing sessions, switch windows/panes, or assign a distinct prefix when nesting is truly required.

### Conflicts with applications

Many terminal apps bind Ctrl+b themselves. Because tmux intercepts it as the prefix, the inner app does not receive Ctrl+b directly. Choose key bindings deliberately and document them for your team instead of changing prefixes haphazardly and breaking workflows.

## 27. Environment and `PATH` of the tmux server

An easy trap: **the tmux server outlives newly attached SSH shells**. It can retain environment variables from when the server/session started, even after a fresh SSH login updates `PATH`, `LANG`, or other variables.

Consequently, after reconnecting you may see:

~~~bash
printf 'PATH=%s\n' "$PATH"
printf 'LANG=%s\n' "${LANG-}"
~~~

differ between an old pane and a fresh shell outside tmux.

### Inspecting tmux's environment

~~~bash
tmux show-environment -g
~~~

This lists the **global environment of the tmux server** per tmux rules; it does not necessarily match the live environment of a long-running process inside an old pane.

Distinguish three layers:

1. Environment of the current SSH/login shell.
2. Environment used by the tmux server/session when creating new windows/panes.
3. Live environment of **already-running processes inside older panes**.

### Never modify PATH recklessly to "fix" everything

If a newly installed binary isn't found, inspect `command -v`, `type -a`, startup files, interpreters, and where the process was spawned. Never silently prepend untrusted directories to `PATH` or open sessions with elevated privileges.

## 28. Being inside tmux does not mean work is still running

A tmux session can remain intact hours after a test script inside it finished.

For example, inside a pane:

~~~bash
./run-checks.sh
rc=$?
printf 'checks exit=%s\n' "$rc"
~~~

Once the command completes, the pane returns to a shell prompt. The session stays alive, yet tmux **does not store "job succeeded"** for external scripts to query.

### Why `tmux list-sessions` is insufficient for CI

It reports only session metadata. It does not prove:

- `run-checks.sh` ever ran.
- Tests finished.
- Exit status was 0.
- Outputs were flushed/committed properly.
- Durable result records exist.

When monitoring long tasks in tmux, still write **logs, status files, and error checks** from the task itself. For automated CI workloads, prefer runners or service managers over tmux.

## 29. Surviving SSH drops is not surviving reboots

If the host restarts:

- The host's tmux server process terminates.
- Pane PTYs and shells/processes inside do not survive reboot automatically.
- All client connections drop.
- Old session names will not automatically exist on a fresh server.

Some plugins/tools can **recreate layouts or command history** from saved files after reboot, yet that is **session restoration**, not keeping live processes, memory, and TTYs running across a reboot.

### When work must run durably

Use systems built for persistent lifecycles:

- Windows Task Scheduler for Windows tasks.
- `systemd` services/user services, cron, or managed schedulers on Unix-like systems.
- CI runners / job orchestrators for build/test pipelines.
- Queue workers / services for workloads needing retries, idempotency, logging, and restarts.
- Databases/checkpoints for recoverable state.

Multiplexers are built primarily for **interactive terminal session workflows**.

## 30. GNU Screen: a long-standing multiplexer alternative

**GNU Screen** also manages host-side terminal sessions with detach/reattach. It is handy when preinstalled or mandated by an environment instead of tmux.

Check availability:

~~~bash
command -v screen
screen --version
~~~

Create a session named `work`:

~~~bash
screen -S work
~~~

Basic operations:

| Goal | GNU Screen default |
| --- | --- |
| Prefix | **Ctrl+a** |
| Detach | **Ctrl+a then d** |
| Create window | **Ctrl+a then c** |
| Switch window | **Ctrl+a then n** or **Ctrl+a then p** |
| List sessions | `screen -ls` |
| Reattach | `screen -r work` |
| Detach remote client and reattach | `screen -D -r work` |

### Read the keys accurately

**Ctrl+a then d**: press Ctrl+a, release, then press d. It is not `Ctrl+d`; `Ctrl+d` sends EOF to a shell reading stdin and may exit your shell at an empty prompt.

### How Screen differs from tmux

Both maintain server-side interactive sessions, yet:

- Default key bindings differ.
- Config syntax, window/pane management, and scripting APIs differ.
- Layout controls, status bars, clipboard, and terminal integration differ by version.
- Instructions saying `Ctrl+b d` for tmux **do not work the same** in GNU Screen.

If a host already runs Screen reliably, there is no need to force a switch to tmux; use whichever tool your team supports and can test.

## 31. Byobu: a convenience frontend atop multiplexers

**Byobu** serves as a **user-friendly frontend and configuration wrapper** over tmux or GNU Screen, adding status bars, key bindings, and session helpers.

Distinctions to keep clear:

- Byobu **is not an OS process supervisor guaranteeing reboot survival**.
- It depends on its underlying tmux/Screen backend and system config.
- Key bindings may differ from plain tmux defaults because Byobu remaps them.
- Switching from tmux to Byobu does not fix exit codes, permissions, or cleanup bugs inside your programs.

If using Byobu, confirm its active backend and key bindings before following plain tmux key tables.

## 32. Mosh: roaming connectivity differs from a multiplexer

**Mosh (Mobile Shell)** targets interactive terminal connections over flaky networks, supporting IP roaming via its own transport protocol. It improves responsiveness across Wi-Fi/cellular switches, yet requires compatible server/client installs and **network firewall policies permitting Mosh traffic**, beyond plain SSH.

### Pairing Mosh and tmux

A combined stack can look like:

~~~text
Laptop terminal emulator
      │
      ▼
Mosh transport session
      │
      ▼
Remote shell → tmux client → tmux server → panes
~~~

Mosh and tmux solve **two separate layers**:

- Mosh: keeps the transport link resilient across network transitions per its design.
- tmux: keeps **sessions, windows, and panes** alive on the remote host for reattachment.

**Never assume Mosh is installed or its UDP ports are open**, and never mistake it for job scheduling or persistence. On host reboot, mosh and tmux processes still terminate normally.

## 33. `nohup`, `disown`, and background jobs are not multiplexers

In Bash:

~~~bash
./long-task.sh &
pid=$!
~~~

`&` launches the command in the background via shell job control. It **does not** create a reattachable terminal UI like tmux.

### `nohup`

~~~bash
nohup ./long-task.sh > './long-task.log' 2>&1 < /dev/null &
pid=$!
printf 'Started PID=%s\n' "$pid"
~~~

Meaning:

- `nohup` runs the command with `SIGHUP` ignored per the utility's contract.
- Stdout/stderr are redirected to the chosen log file.
- Stdin is detached from the terminal so it never blocks waiting on a closed terminal.
- `$!` saves the background command's PID per shell rules in simple cases.

**Limits:** `nohup` provides no reattachable terminal UI, does not defeat user-session cleanup policies in all systems, does not restart after reboot, and does not manage retries or child process trees.

### `disown` in Bash

~~~bash
sleep 30 &
pid=$!

disown "$pid"
~~~

In Bash, `disown` alters how the shell tracks a job in its job table. Options like `-h` affect SIGHUP delivery from Bash; check exact behavior per shell version.

**Never treat `disown` as a service manager**: it provides no health checks, automatic restarts, output capture, or persistent scheduling.

### `setsid`

Many Linux systems provide `setsid` to launch a command in a new OS session. It is neither an attach/detach UI nor a solution for logging, reboot persistence, or supervision. Never assume `setsid` exists on every Unix/macOS system.

## 34. Decision table: tmux, nohup, service, or scheduler?

| Practical need | Candidate choice | Reason |
| --- | --- | --- |
| SSH to a host and resume an editor after a network drop | `tmux` / GNU Screen | Provides a reattachable terminal UI |
| Watch multiple shells/logs in one session | `tmux` panes/windows | Layouts and copy mode |
| Simple non-interactive background command | `nohup` + redirects, when policy permits | Needs no PTY |
| Running script waiting on/collecting child status | Bash `&` + `wait` | Manages child lifecycle |
| Work that must restart after reboot | Service / scheduler | Provides restarts and lifecycle |
| Nightly recurring task | Cron / systemd timer / Task Scheduler | Scheduling and monitoring |
| Many tasks with retries/queues | Worker service / job orchestrator | Persistent state and coordination |
| Constantly changing client networks | Mosh (if infra allows) | Resilient interactive transport |
| Background PowerShell returning typed objects | PowerShell Job | PowerShell job/output management |
| Multiple tabs locally on Windows | Windows Terminal | Local terminal UI |

Ask yourself: **Do I need to keep an interactive screen alive, or preserve reliable job outcomes?** If you only need dependable scheduled results, a multiplexer is not the primary tool.

## 35. PowerShell Jobs and runspaces differ from tmux

PowerShell offers commands such as:

~~~powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 1
    [pscustomobject]@{ Ok = $true; Value = 42 }
}

Wait-Job -Job $job | Out-Null
$result = Receive-Job -Job $job
Remove-Job -Job $job
~~~

A **PowerShell Job** is an abstraction managing asynchronous execution and output/error streams, not a multiplexer for interactive terminal panes.

| Mechanism | Benefit | What it lacks by default |
| --- | --- | --- |
| tmux | Preserves Unix-like terminal sessions/panes | Typed PowerShell job/object outputs |
| `Start-Job` | Background PowerShell returning objects via `Receive-Job` | Reattachable TUI/PTY panes |
| `Start-ThreadJob` | Concurrent tasks in threads/runspaces within one process | Multiplexer UI and full process isolation |
| `ForEach-Object -Parallel` | Parallel execution over items in PowerShell 7+ | Persistent interactive sessions |
| `Start-Process` | Spawns OS process with handle | Reattachable job buffers or terminal panes |

**Neither PowerShell Jobs nor tmux survive reboots automatically.** If a PowerShell task must outlive a login session, use a proper host scheduler or service instead of leaving a terminal window open.

### Exit codes and status

Inside tmux, Bash commands in panes still rely on `$?` and `wait`. In PowerShell jobs, callers use `Receive-Job` and must inspect returned objects/statuses—especially native `$LASTEXITCODE` **captured inside the job's scope**. Never treat an existing session or job as proof of business success.

## 36. Windows Terminal has tabs and panes, not a tmux server

**Windows Terminal** is a **terminal emulator** offering tabs, split panes, and profiles for PowerShell, Command Prompt, and WSL. It organizes local UI, yet **it is not a remote Linux tmux session daemon**.

Example:

~~~text
Windows Terminal on laptop
├── PowerShell 7 tab
├── WSL Bash tab
└── Remote SSH tab
    └── tmux client connected to tmux server on remote host
~~~

If you close Windows Terminal:

- Local UI tabs and panes disappear per app/OS rules.
- Local terminal-attached processes can be terminated or affected.
- A tmux server **on a remote host** can remain alive for reconnection.
- Windows Terminal cannot recreate remote interactive PTY sessions by itself without a server-side multiplexer/service.

Other terminal emulators like iTerm2, GNOME Terminal, or the VS Code integrated terminal likewise do not replace a server-side tmux daemon.

## 37. WSL, PowerShell, and SSH: choosing where tmux runs

In Windows Subsystem for Linux (WSL), you have a Linux userland where tmux can be installed and run per distro/WSL capabilities.

Conceptual layout:

~~~text
Windows Terminal
    │
    └── WSL Bash
         └── tmux server inside WSL
              ├── pane: Bash
              └── pane: editor
~~~

**tmux inside WSL lives inside the WSL environment**, not as a persistent Windows service. If the WSL instance shuts down, restarts, or Windows reboots, WSL tmux processes terminate.

### When SSHing to another Linux server

If your goal is preserving sessions **on the remote server**, run tmux **on that remote server itself**:

~~~text
Windows Terminal → WSL/PowerShell SSH client → remote Linux tmux
~~~

If you only run tmux locally inside WSL and SSH out from a pane, keeping local WSL tmux alive **does not preserve the remote SSH PTY** after a network drop. When remote persistence is needed, run the multiplexer/supervisor on the remote side.

### PowerShell does not run `tmux` like a native module

On native Windows, `tmux` is not a standard PowerShell cmdlet. When accessing tmux via WSL, SSH, or a port, clarify **which host actually runs the tmux server** and which terminal is attaching. Never mix Bash and PowerShell syntax in one script without knowing the active interpreter.

## 38. Securing tmux sockets and session control permissions

The tmux client talks to the tmux server over a **socket** (typically a Unix-domain socket on Unix-like systems). Default socket paths live under a user-scoped temporary directory (often incorporating UID), though you should never hardcode fixed paths across OSes or versions.

### Why are sockets sensitive?

Anyone permitted by tmux to connect to a session's socket can:

- Read terminal contents and scrollback.
- Inject keystrokes and commands into open shells.
- Manipulate running processes and jobs.
- Create windows/panes or alter sessions.
- Harvest sensitive data printed earlier on screen.

**A multiplexer socket is not just "display state"**; it is a control channel carrying full shell privileges of that user.

### Using dedicated socket/server labels when needed

tmux lets you specify a socket name label with `-L`:

~~~bash
tmux -L training new-session -d -s demo
tmux -L training list-sessions
~~~

This uses the `training` **server/socket label** per tmux semantics. It separates session groups by socket label, yet **is not a security boundary between workflows under the same user**.

With `-S` you can specify an explicit socket pathname; do so only when you understand directory permissions, ownership, and access risks. Never place control sockets inside world-writable directories without strict protections.

### Never start a root tmux server unnecessarily

~~~bash
# Not recommended merely for convenience:
# sudo tmux
~~~

A root tmux server hosts shells with root privileges. Anyone able to access that socket/session gains equivalent privileged execution.

Prefer **least privilege**: run tmux as a normal user and invoke `sudo` only for specific authorized operations per organizational policy.

## 39. Risks of sharing a session

When multiple clients attach to the same session:

- Everyone sees the same terminal contents.
- Switching windows/panes or typing commands affects other participants.
- Scrollback, output, and buffers can expose command history or secrets.
- One participant running kill-pane/kill-session disrupts everyone else's work.

### "Same Unix user" vs. "multi-user sharing"

Two SSH connections logged in as the **same Unix account** share that account's filesystem and process permissions; tmux adds no per-human identity isolation between them.

tmux supports socket/client permissions depending on version and config, yet **never open sockets broadly to share privileged shells**. For collaboration, use admin-approved workflows with least privilege and clear audit trails of who can type commands.

### Sharing read-only observation vs. interactive input

When others only need to **watch logs**, provide a dedicated read-only log viewer instead of letting them attach directly to an interactive shell holding credentials.

## 40. Data that must never remain in scrollback

A multiplexer retains screen history even after terminal clients detach. Avoid:

- Printing access tokens, private keys, passwords, or cookies to stdout.
- Enabling `set -x` or PowerShell tracing when commands include secrets.
- Pasting credentials into panes accessible to multiple clients.
- Capturing panes to files and uploading them without redaction.
- Embedding secrets inside session or window names.
- Leaving privileged admin terminals attached and unattended.

**Closing the client terminal window does not wipe scrollback on the tmux server.** Clean up sessions deliberately once work completes, while avoiding killing sessions that still hold unfinished jobs.

## 41. Practice workflow: long check session with explicit status tracking

Suppose you want a terminal to monitor a **test script** on a remote host. Create a session:

~~~bash
tmux new-session -d -s qa-review -n checks
tmux attach-session -t qa-review
~~~

Inside the tmux pane, run from a **writable lab directory**:

~~~bash
mkdir -p -- './qa-run'
cd -- './qa-run' || exit 1

# Capture task exit status explicitly rather than inferring from tmux session existence.
bash -c 'printf "Start tests\n"; sleep 2; printf "Checks done\n"' \
  > './run.log' 2>&1
rc=$?

printf '%s\n' "$rc" > './run.status'
printf 'Task ended, rc=%s\n' "$rc"
~~~

Note: this is a harmless placeholder **that does not test a real project**; replace the body with approved commands in your real environment.

### Why keep `run.status`?

When a command finishes while the pane stays open, tmux only indicates the session/terminal still exists. A status file lets you:

- Inspect the exact exit code after reattaching.
- Separate task completion from pane survival.
- Correlate results with logs.
- Avoid relying on memory or limited scrollback.

### Production limitations to address

- A `run.status` file from a prior run can be **stale**. Use unique run IDs/filenames or clear state before starting.
- If a process is killed before writing status, the file may be missing; a missing status file **is never success**.
- Outputs can overwrite one another if concurrent runs share paths; isolate per-run directories or IDs.
- Logs and status files are not atomic transactions; add commit/atomicity guarantees when required.
- Scripts may need timeouts and cleanup so they never hang indefinitely.
- For CI, proper job runners and schedulers are far more reliable than interactive panes.

### Detach and reconnect

Press `Ctrl+b d` or disconnect SSH; afterward reconnect and run:

~~~bash
tmux attach-session -t qa-review
~~~

Inside the pane:

~~~bash
cat './run.status'
tail -n 20 './run.log'
~~~

Relative paths assume you are in the same working directory; check `pwd` or use absolute paths in complex setups.

## 42. Troubleshooting when tmux or sessions misbehave

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `tmux: command not found` | tmux not installed or not in PATH | Check `command -v tmux` and installation policy |
| `no server running` | No tmux server exists on the selected socket | Verify user, host, and `-L/-S` flags |
| `can't find session` | Wrong name or session already exited | Run `tmux list-sessions`; verify account/host |
| `open terminal failed: not a terminal` | No TTY/PTY available | Use interactive terminal or `ssh -t` when needed |
| Reconnected over SSH but session missing | Wrong host, user, or socket | Verify all three before assuming data loss |
| A client got detached unexpectedly | Another client ran `attach -d` | Check who else is controlling the session |
| `Ctrl+b d` does nothing | Prefix changed or inside Screen/Byobu | Check `tmux list-keys` and identify active multiplexer |
| Mouse scroll fails to view history | Mouse mode, copy mode, or terminal handling differs | Check tmux mouse mode and `history-limit` |
| Colors broken or TUI garbled | `TERM`/terminfo or UTF-8 mismatch | Check TERM inside/outside tmux and terminfo |
| Newly opened pane closes immediately | Shell/command inside pane exited | Check logs and exit code; don't guess from layout |
| Session exists yet work vanished | Command finished or errored out | Read the task's own logs and status files |
| New shell has different PATH than old pane | tmux server/session env vs. fresh login startup | Inspect `PATH`, shell startup files, server env |
| `tmux-256color` unrecognized | Host lacks matching terminfo entry | Select a TERM supported by actual host capabilities |
| Session gone after reboot | tmux is not a reboot-persistent scheduler | Recreate layout or use services/job runners |
| `tmux kill-server` wiped many panes | Command stopped the entire server | Use detach or targeted `kill-session`; confirm first |
| Pane capture exposed secrets | Scrollback held credentials/commands | Enforce permissions, retention, and redaction on logs |
| Task died on logout despite tmux | logind/host policy kills user processes or server | Check host policy with admins; use service manager |
| Mosh fails to connect | Missing server/client or blocked UDP ports | Verify network/infra; Mosh is not pure SSH |
| WSL session lost after shutdown | tmux server ran inside WSL instance | Use host services/schedulers to survive WSL shutdown |

## 43. Guided practice exercises with answers

### Exercise 1 — Identifying terminal layers

**Question:** When opening WSL Bash in Windows Terminal and running tmux, which component is the terminal emulator, which is the shell, and which is the multiplexer?

**Answer:** Windows Terminal is the terminal emulator; Bash is the shell inside WSL; tmux is the multiplexer managing sessions, windows, panes, and PTYs inside WSL. When WSL shuts down, tmux processes inside WSL normally stop.

### Exercise 2 — Creating a session and leaving safely

**Task:** Create a session named `study` and leave the UI without closing its pane.

**Answer:**

~~~bash
tmux new-session -s study
~~~

Inside tmux press **Ctrl+b then d** to detach. Outside, run `tmux ls` to verify the session remains.

### Exercise 3 — Reconnecting after an SSH drop

**Task:** Once logged back into the exact host and user, how do you resume `study`?

**Answer:**

~~~bash
tmux list-sessions
tmux attach-session -t study
~~~

If missing, verify host, user, socket, and server policies before assuming it was lost.

### Exercise 4 — Creating a detached session

**Task:** Create `work` without attaching the UI right away.

**Answer:**

~~~bash
tmux new-session -d -s work
~~~

`-d` stands for detached; a brand-new session does not automatically run any business task.

### Exercise 5 — Attach or create by name

**Task:** Use tmux syntax to attach to `work` if it exists or create it otherwise.

**Answer:**

~~~bash
tmux new-session -A -s work
~~~

Requires a tmux version supporting `-A`; do not assume every error merely means "session doesn't exist".

### Exercise 6 — Detach vs. exit

**Answer:** `exit` inside a shell pane can close that pane/window. `Ctrl+b d` detaches the client, preserving the session and panes for reconnection while the server runs.

### Exercise 7 — Creating windows, splitting panes, and switching panes

**Answer:** With default bindings, press **Ctrl+b then c** to create a window, **Ctrl+b then %** to split left/right, and **Ctrl+b then o** to switch panes. Key bindings may be customized.

### Exercise 8 — Renaming a session

**Task:** Rename `old` to `new`.

**Answer:**

~~~bash
tmux rename-session -t old new
~~~

Verify session ownership first. Inside tmux by default, **Ctrl+b then $** prompts to rename the current session.

### Exercise 9 — Two clients on one session

**Question:** How does `tmux attach -d -t work` affect an already-attached client?

**Answer:** It detaches other attached clients from `work` and attaches the current client. It does not kill the session, though it can interrupt another user.

### Exercise 10 — Is copy mode a durable log?

**Answer:** No. **Ctrl+b then [** opens tmux copy mode, which only scrolls bounded screen/buffer history; it does not reliably preserve full stdout/stderr or task exit codes.

### Exercise 11 — Capturing a pane

**Task:** Save recent pane history for diagnostics.

**Answer:**

~~~bash
tmux capture-pane -p -S -100 -t work > './capture.txt'
~~~

Redirection can overwrite files. Captured text may contain tokens, internal details, and escape sequences; control file permissions, storage location, and retention.

### Exercise 12 — PATH inside an old pane

**Scenario:** A fresh SSH login finds `mytool`, whereas an older tmux pane cannot find it.

**Answer:** The older pane's environment/PATH may differ from a fresh login shell because the tmux server outlives individual SSH logins. Inspect `PATH`, `command -v mytool`, shell startup files, and server environment rather than modifying global PATH carelessly.

### Exercise 13 — Does local tmux keep a remote shell alive?

**Scenario:** You run tmux inside WSL and SSH to server A from one pane. If the SSH connection to A drops, does the remote shell on A stay alive?

**Answer:** No. tmux inside WSL only keeps the WSL-side pane alive; to preserve an interactive remote terminal on A, run the multiplexer/supervisor **on server A**.

### Exercise 14 — SSH allocating a PTY for tmux

**Task:** Attach or create session `work` in one SSH command.

**Answer:**

~~~bash
ssh -t alice@server.example 'tmux new-session -A -s work'
~~~

User/host are placeholders; SSH keys, host fingerprints, and tmux version requirements still apply.

### Exercise 15 — What about reboots?

**Answer:** Reboots terminate the tmux server and processes inside it. Layout-restoration plugins cannot revive live processes or memory. Tasks needing reboot persistence require a service manager, scheduler, or orchestrator.

### Exercise 16 — `nohup` vs. tmux

~~~bash
nohup ./job.sh > './job.log' 2>&1 < /dev/null &
tmux new-session -s work
~~~

**Answer:** `nohup` launches a non-interactive command ignoring SIGHUP with redirected output; it provides no reattachable UI. tmux maintains interactive sessions, yet does not automatically retry, restart, or verify job success.

### Exercise 17 — GNU Screen

**Task:** Create a Screen session, detach, and reattach.

**Answer:**

~~~bash
screen -S work
~~~

Inside Screen press **Ctrl+a then d**, then:

~~~bash
screen -ls
screen -r work
~~~

Screen's default prefix differs from tmux's.

### Exercise 18 — Are PowerShell Jobs multiplexers?

**Answer:** No. `Start-Job` creates a PowerShell background job returning output via `Receive-Job`; it provides no reattachable PTY pane layout. `Start-Process` manages OS processes, not tmux sessions.

### Exercise 19 — Does an active session mean tests passed?

**Answer:** No. You must capture explicit **exit statuses and logs/checkpoints** from the test command itself. A session can stay alive even when a command failed or never ran.

### Exercise 20 — Socket security

**Question:** Why shouldn't untrusted users have access to a tmux socket attached to privileged shells?

**Answer:** They can read the screen, inject keystrokes, and run commands inside panes with that account's privileges. Apply least privilege, restrict socket access, and separate read-only viewing from command entry.

### Exercise 21 — `TERM` error

**Scenario:** An editor reports `unknown terminal type: tmux-256color`. Should you blindly put `TERM=xterm-256color` in every pane?

**Answer:** Do not patch blindly. Inspect terminfo, tmux configuration, and real terminal capabilities; pick a `TERM` supported cleanly by the host. Wrong `TERM` settings break keys, TUI layouts, and colors.

### Exercise 22 — Nightly scheduled task

**Scenario:** A task needs a nightly schedule, retries, logging, and restarts after reboot.

**Answer:** Use a scheduler, service manager, or orchestrator. tmux is for interactive monitoring/control, not satisfying those persistence guarantees.

### Exercise 23 — Stopping the server vs. detaching

**Answer:** `tmux kill-server` affects **every session** on that tmux server, whereas `Ctrl+b d` only detaches the client. Never use `kill-server` just to leave the screen.

## 44. Checklist for safe multiplexer operations

- [ ] I distinguish terminal emulator, SSH, PTY, shell, and multiplexer.
- [ ] I know **which host and account** run the tmux server.
- [ ] I understand the **server → session → window → pane** hierarchy.
- [ ] I name sessions clearly without including secrets.
- [ ] I know how to detach without stopping processes inside panes.
- [ ] I inspect sessions before attaching, creating, renaming, or killing.
- [ ] I know `new-session -A` depends on tmux version support.
- [ ] I never use `kill-server` when I only mean to detach.
- [ ] I never run kill-pane/kill-session without verifying what is running inside.
- [ ] I understand `Ctrl+b` is a default prefix that may be customized.
- [ ] I can create/switch windows and split/switch panes.
- [ ] I use copy mode without treating scrollback as a durable log.
- [ ] I protect permissions on captured pane files and clipboards.
- [ ] I distinguish SSH keepalive, tmux, and Mosh by layer.
- [ ] When reconnecting, I verify host, user, socket, and session.
- [ ] I never treat an open tmux session as proof that a job succeeded.
- [ ] I record explicit logs, status files, or checkpoints for important tasks.
- [ ] I do not use tmux instead of a service/scheduler for reboot survival.
- [ ] I distinguish `nohup`/`disown` from interactive reattachable terminals.
- [ ] I check `TERM`, terminfo, UTF-8, and fonts when TUIs misrender.
- [ ] I remember older pane shells can have a different `PATH` than fresh SSH logins.
- [ ] I understand mouse mode and clipboards cross multiple app layers.
- [ ] I keep tokens, passwords, and private keys out of scrollback, session names, and logs.
- [ ] I never expose tmux sockets to users lacking authority to run commands as that shell.
- [ ] I avoid running tmux as root unnecessarily.
- [ ] I distinguish Screen's `Ctrl+a` prefix from tmux's `Ctrl+b`.
- [ ] I know Byobu is a frontend and Mosh is a transport layer.
- [ ] I understand Windows Terminal is a local UI client, not a remote tmux server.
- [ ] Under WSL, I remember tmux stops if the WSL instance shuts down.
- [ ] In PowerShell, I distinguish Jobs, runspaces, OS processes, and multiplexers.
- [ ] I only stop or delete sessions belonging to my own workflow.
- [ ] I verify host policies regarding processes surviving user logout.
- [ ] I use services or schedulers whenever retries, restarts, and health checks are needed.

## 45. Takeaways

**A terminal multiplexer preserves interactive terminal sessions on the host**, rather than keeping an SSH network link open forever. `tmux` organizes **server → session → window → pane**; clients can **detach** and **reattach** to continue running shells and TUIs. By default, **Ctrl+b then d** detaches without closing the session, and `tmux attach -t work` reconnects. GNU Screen provides similar functionality with a default **Ctrl+a** prefix.

**Preserving the UI is not preserving business results.** A live tmux session does not prove tests, backups, or deployments succeeded: workflows still require explicit **exit statuses, logs, and commit checkpoints**. tmux does not survive reboots, SIGKILL, WSL shutdowns, or host process-cleanup policies. For scheduled work, retries, or self-healing, use a **scheduler, service manager, or job orchestrator**; `nohup`/background jobs serve narrower needs without an attachable UI.

**Security is part of session persistence.** tmux sockets provide full shell control, scrollback/captures can retain sensitive output, and panes typically run under the same account privileges. Restrict socket permissions, never run `kill-server` just to disconnect, and keep secrets out of session names and logs. After SSH reconnects, verify **host, user, socket, session, PATH, and terminal capabilities** before diagnosing issues.

A dependable terminal workflow answers three questions clearly: **Which session am I connected to? What is the real state of the work inside? If the terminal or host disappears, what recovers and verifies the outcome?** When those answers are clear, multiplexers are an effective tool for learning shells, working remotely, monitoring logs, and running observable workflows.