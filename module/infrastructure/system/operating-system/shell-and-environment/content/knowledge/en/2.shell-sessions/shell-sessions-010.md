# Distinguishing a New Session from a New Tab in the Same Terminal App

A terminal application can open multiple tabs, multiple windows, or multiple split *panes*. When you click **New Tab**, you usually see a fresh command prompt and feel as though you started a "new session". However, a **tab** is a UI element, whereas a **session** is a context-dependent concept: it might be a shell instance, a login session, an SSH connection, or a session managed by `tmux`. The two terms cannot be used interchangeably in every situation.

In the **Shell Sessions** topic, understanding this boundary tells you which state persists and which state is isolated when working with **Bash, zsh, PowerShell, Windows Terminal, IDE terminals, SSH, and tmux**. It is also the foundation for using paths, quoting, environment variables, `PATH`, I/O streams, pipelines, exit codes, and process management accurately.

## 1. Layers Behind the Terminal UI

| Concept | Nature | Examples |
| --- | --- | --- |
| **Terminal application** (*terminal emulator*) | Program that renders output and forwards input/output for CLI programs | Windows Terminal, GNOME Terminal, Terminal.app, iTerm2, VS Code integrated terminal |
| **Window** | A UI window containing tabs or panes | A Windows Terminal window |
| **Tab** | UI unit for switching among open terminals | Bash tab, PowerShell tab, SSH tab |
| **Pane** | A terminal region in a split layout | Split Pane in a terminal |
| **Shell process** | Process interpreting command lines | A `bash`, `zsh`, or `pwsh` process |
| **Interactive shell** | Shell receiving commands from a user and usually displaying a prompt | Bash waiting for input |
| **Login shell** | Shell launched in login mode; affects startup files | Bash invoked with login options |
| **OS login session** | User authentication/login context managed by the operating system | Desktop login session |
| **SSH session** | Communication context over SSH, which can open a remote shell or run one command | `ssh user@server` |
| **tmux session** | Group of windows/panes managed by a terminal multiplexer | `tmux new-session -s work` |
| **POSIX process session** | Kernel-level concept managing process groups and controlling terminals | Session ID in the Unix process model |

Do not say "session" without specifying which kind of session you mean. **A GUI tab is usually attached to a shell process**, yet a tab can also be running a Python REPL, SSH, a text editor, or a client connected to a pre-existing `tmux` session.

A terminal application can host multiple windows and tabs within a single app process, while each tab by default runs its own shell process. Conversely, a single `tmux` session can be displayed across multiple GUI terminal tabs.

## 2. Does Opening a New Tab Create a New Session?

**Normally, New Tab creates a new shell process.** The terminal emulator creates a terminal endpoint and launches the program in the configured profile: Bash, zsh, PowerShell, WSL, or another command. However, the appearance of a new tab **does not let you conclude there is a new OS login session, SSH session, or tmux session**.

Example:

~~~text
Terminal application
└── Window 1
    ├── Tab A ── PTY A ── Bash process A
    ├── Tab B ── PTY B ── Bash process B
    └── Tab C ── terminal backend ── PowerShell process C

Three tabs in the same app.
Bash A and Bash B are usually two separate processes.
They do not automatically share variables, working directories, or job tables.
~~~

On Unix-like systems, terminals normally use a **PTY** (*pseudo-terminal*) for the connection between the terminal app and the shell. Device names often look like `/dev/pts/N`, depending on the OS. On Windows, modern terminals may use **ConPTY** or an equivalent mechanism; there is no reason to expect `/dev/pts/...` paths in Windows PowerShell.

UI actions should also be distinguished:

- **New Tab:** adds a tab; most configurations launch a new shell.
- **New Window:** adds a window; usually has a new terminal/shell, yet may still belong to the same terminal application process.
- **Split Pane:** adds a display region; usually starts a new shell when using a default profile.
- **Duplicate Tab:** may copy certain settings such as profile or starting directory; what gets copied depends on the terminal and does not guarantee sharing shell state.
- **Attach/Reconnect:** connects the UI to an existing session if supported by the tool; it may not restart the inner shell.

Thus, "new tab" is a **UI action**. "New session" must be qualified further by the session type and the lifecycle of the process or connection.

## 3. Bash Experiment: Are Tab A and Tab B Independent?

Run in Bash on Linux, macOS (if Bash is available), or WSL. Open a tab and call it **A**.

### 3.1. Inspecting the Process and Terminal in A

~~~bash
printf 'Bash PID: %s\n' "$BASHPID"
printf 'TTY: '; tty
printf 'Current directory: %s\n' "$PWD"
printf 'Shell flags: %s\n' "$-"
~~~

Illustrative output:

~~~text
Bash PID: 1842
TTY: /dev/pts/2
Current directory: /home/learner
Shell flags: himBHs
~~~

In Bash, `BASHPID` represents the PID of the currently executing Bash process. `$$` is usually the main shell's PID but can retain the original shell's value in some subshell contexts; `BASHPID` is more useful when inspecting Bash. `tty` prints the controlling terminal, or `not a tty` if no TTY exists. Actual PIDs, paths, and flags will differ from the example.

Create a marker and change directory in tab A:

~~~bash
session_mark='created-in-tab-A'
cd /tmp
printf 'A: pid=%s, cwd=%s, mark=%s\n' "$BASHPID" "$PWD" "$session_mark"
~~~

Here `session_mark` is **only a shell variable**, not exported.

### 3.2. Open New Tab and Inspect Tab B

In the new tab B:

~~~bash
printf 'B: pid=%s, cwd=%s\n' "$BASHPID" "$PWD"
if declare -p session_mark >/dev/null 2>&1; then
    printf 'B has mark: %s\n' "$session_mark"
else
    printf 'B has no session_mark\n'
fi
printf 'B TTY: '; tty
~~~

With two independent new Bash processes under typical settings:

- B's PID differs from A's PID.
- B does not see `session_mark` created by A, unless B's startup configuration creates a variable of the same name.
- B's `PWD` may differ from or **match** A's. Some terminals have an option to open new tabs at the active tab's current directory; a matching directory **is not proof of the same process**.
- TTY normally differs because each tab owns its own PTY.

Return to tab A:

~~~bash
printf 'A: pid=%s, cwd=%s, mark=%s\n' "$BASHPID" "$PWD" "$session_mark"
~~~

If A has not exited, A's values remain intact. Opening tab B does not clear variables in A.

**How to read the output:** different PIDs and unshared local variables prove two separate shell processes; those observations **do not prove** the OS created a new OS login session.

## 4. PowerShell Experiment: Same Windows Terminal, Different Process

In Windows Terminal, open two tabs using the PowerShell profile. Run in tab A:

~~~powershell
"PID: $PID"
"Location: $(Get-Location)"
Get-Process -Id $PID | Select-Object Id, ProcessName, StartTime

$sessionMark = 'created-in-tab-A'
Set-Location $HOME
~~~

In the new tab B:

~~~powershell
"PID: $PID"
"Location: $(Get-Location)"
"Session mark exists: $(Test-Path Variable:sessionMark)"
~~~

When each tab launches a new PowerShell process, PIDs differ. If B does not load a profile creating `sessionMark`, `Test-Path Variable:sessionMark` returns `False`. B's starting directory depends on the profile, `startingDirectory`, and how the tab was opened.

Notes:

- **Windows Terminal** is the terminal app; **PowerShell** is the shell running inside the tab.
- `$PID` is an automatic variable holding the PID of the PowerShell process.
- `Get-Location` reports PowerShell's current location; a PowerShell provider does not always have to be the filesystem.
- `$PROFILE` points to profile config; when launched with `-NoProfile`, ordinary profiles are skipped.
- PowerShell 7 (`pwsh`) and Windows PowerShell (`powershell.exe`) are not completely identical in version and profile locations.

Two PowerShell tabs showing identical prompts do not mean they share PowerShell variables or the same process.

## 5. What Is Shared and What Is Isolated?

The table below assumes **two GUI tabs spawned two independent shell processes** on the same machine and user:

| Data / State | Status Between A and B | Reason |
| --- | --- | --- |
| Current directory `pwd` / `Get-Location` | Independent | Each process manages its own working directory; initial values may match |
| Unexported shell variables | Not automatically shared | Exist only in the owning shell, per shell scope rules |
| Exported environment variables | Not live-synchronized | Environment is inherited when a child process is created |
| `PATH` changed in A | Does not automatically update B | Each process has its own environment copy |
| Aliases/functions typed at prompt | Not automatically shared | May appear identical if startup files define them identically |
| Bash `jobs` | Job table not shared | Job control is state owned by each shell |
| Last command exit code `$?` | Not shared | Each shell tracks its own results |
| PowerShell `$LASTEXITCODE` | Not shared | Variable belongs to each PowerShell context |
| Files and directories on disk | Usually shared | Same filesystem and access permissions |
| OS-level services/processes | Visible from both | Not restricted to the tab that started them, though lifecycle may depend on the terminal |
| In-memory command history | Usually independent | History may be loaded from a shared file |
| History file on disk | Can be shared | Depends on Bash, zsh, PSReadLine, and save/sync configuration |
| OS account and permissions | Usually the same | Opening two tabs under the same user does not automatically create a new security identity |

Two tabs can look identical because both load `~/.bashrc`, `~/.zshrc`, or a PowerShell profile; inherit variables from the same parent environment; or get started by the terminal in the same directory. **Identical values do not mean the same process.**

## 6. Exporting an Environment Variable Does Not Send It to New Tab

In Bash A:

~~~bash
export DEMO_ENV='from-tab-A'
printf 'A sees: %s\n' "$DEMO_ENV"
bash -c 'printf "Child Bash sees: %s\n" "$DEMO_ENV"'
~~~

`bash -c ...` creates a **direct child process of Bash A**, so it receives the exported `DEMO_ENV`. When you click **New Tab**, the shell in tab B is usually launched by the terminal emulator or profile manager, **not as a direct child process of Bash A**. Hence B does not automatically receive the new value from A.

In PowerShell:

~~~powershell
# Internal PowerShell variable.
$localValue = 'A only'

# Process environment variable, inherited by child processes.
$env:DEMO_ENV = 'from-tab-A'
pwsh -NoProfile -Command '$env:DEMO_ENV'
~~~

The last example requires PowerShell 7 in `PATH`. If using Windows PowerShell, substitute the appropriate executable. The output demonstrates that a **child of process A** inherits the environment; it does not mean tab B will get the same value.

If you want persistent default configuration, edit the proper startup/profile file or environment configuration mechanism:

- `~/.bashrc` is normally used for interactive non-login Bash; editing the file does not automatically update already-running shells.
- A Bash login shell follows different profile-reading rules than a non-login Bash shell.
- PowerShell has multiple profile scopes and the `-NoProfile` option.
- OS or terminal-app environment configuration may be read only when the process starts.

For `PATH`, **inspect the actual value in each tab**:

~~~bash
# Bash
printf '%s\n' "$PATH"
command -v python3
~~~

~~~powershell
# PowerShell
$env:PATH
Get-Command python -ErrorAction SilentlyContinue
~~~

When a command is found in A yet missing in B, the two processes most likely have different environments, profiles, or working directories.

## 7. You Can Start a New Shell Without Opening a New Tab

Inside Bash tab A:

~~~bash
printf 'Parent PID: %s\n' "$BASHPID"
bash
printf 'Nested Bash PID: %s\n' "$BASHPID"
exit
printf 'Back to parent PID: %s\n' "$BASHPID"
~~~

The `bash` command creates a **child shell**, usually with a different PID yet **still using the current controlling terminal**. `exit` returns you to the parent shell. No new GUI tab is created.

With `exec bash`, the current shell is **replaced** by the new Bash program instead of launching a child; on supporting systems, the PID can stay the same. Therefore, counting tabs or checking PID alone is insufficient to characterize every kind of "session".

You can also run an SSH connection inside **the current tab itself**:

~~~bash
# Illustrative syntax; requires a valid server and account.
ssh learner@server.example.com
~~~

The tab UI does not change, yet you switch to interacting with a shell **on the remote machine**. When exiting SSH, the local terminal can return to the previous shell.

## 8. Interactive Shell, Login Shell, and OS Login Session

An **interactive shell** is a shell accepting user commands; a **login shell** is a shell launch mode that affects which configuration files are read; an **OS login session** is the OS context that authenticated the user. They are related, not synonymous.

In Bash, check:

~~~bash
case $- in
  *i*) printf 'Interactive Bash\n' ;;
  *)   printf 'Non-interactive Bash\n' ;;
esac

if shopt -q login_shell; then
  printf 'Bash login shell\n'
else
  printf 'Bash non-login shell\n'
fi
~~~

This is Bash syntax; do not apply it verbatim to zsh, POSIX `sh`, or PowerShell.

| Bash Mode | Startup Files Typically Considered |
| --- | --- |
| Interactive **login** | `/etc/profile` and the first matching user profile among `~/.bash_profile`, `~/.bash_login`, `~/.profile` |
| Interactive **non-login** | `~/.bashrc`, plus system configurations depending on distribution |
| Non-interactive script | Does not automatically read `~/.bashrc` like an interactive shell; uses `BASH_ENV` when applicable |

How a distribution or user configures these files can alter results. For instance, `~/.bash_profile` is often configured to source `~/.bashrc`, though that is not mandatory. Consequently, **two Bash tabs can have different `PATH` values** if one runs a login shell and the other a non-login shell.

Inside a single desktop login session, you can launch dozens of shell processes. Each tab does not have to create a new OS login session.

## 9. SSH: Same Tab, Yet a New Remote Session

With SSH, distinguish the local terminal, the SSH transport connection, and the shell/command executed by the server.

~~~bash
# Open an interactive shell on the remote machine.
ssh learner@server.example.com

# Run a remote command and return to the local shell.
ssh learner@server.example.com 'pwd'
~~~

Two tabs both connected over SSH to the same host usually have separate remote shells, yet both see the same server filesystem and resources within the user's permissions. Some SSH setups support **connection multiplexing** (such as `ControlMaster`), allowing multiple channels to share a single transport connection; thus the number of TCP connections does not equal the number of remote shells.

`cd` in the server's shell does not change the local shell's working directory. Conversely, closing an SSH connection does not necessarily stop all work on the server if processes are managed independently (for example inside `tmux` or a service).

## 10. tmux: The Same Session Across Multiple GUI Tabs

`tmux` is a *terminal multiplexer* managing **session → window → pane** separately from the GUI terminal's tabs/windows.

~~~text
GUI tab A ── tmux client ─┐
                         ├── tmux server
GUI tab B ── tmux client ─┘   └── session "work"
                                   ├── window 1 ── pane ── shell X
                                   └── window 2 ── pane ── shell Y
~~~

If `tmux` is installed, try:

~~~bash
# In GUI tab A: create a tmux session named work.
tmux new-session -s work

# Inside tmux: press Ctrl+b then d to detach.
# In GUI tab B: reattach to the existing session.
tmux attach-session -t work
~~~

Tab B can display the **exact same shell process X** running inside the pane of session `work`. You opened a new GUI tab, yet **did not create a new tmux session**.

Inside `tmux`:

~~~bash
# Create an additional tmux window inside the current session.
tmux new-window
~~~

This normally creates a shell in a new pane, still belonging to **the current tmux session**. If multiple clients attach to the same pane, they view the same output and can type into the same shell; avoid concurrent conflicting input.

To keep work running when stepping away from the terminal, **detach** from `tmux` instead of killing the program inside the pane. The lifecycle of the `tmux` server and sessions depends on state and configuration; do not assume a session persists indefinitely.

## 11. Why Do History, Files, and Processes Look Like the Same Session?

### 11.1. History Can Be Shared via Files

Bash typically stores history in `~/.bash_history`; zsh has history writing/syncing mechanisms; PSReadLine in PowerShell can use a history file. When history is loaded, appended, or saved **depends on configuration**. Tab B may show commands typed in A even though the two tabs are separate shell processes.

Therefore, pressing the Up arrow and seeing the same command **does not prove a shared shell session**.

### 11.2. Files Are Shared Resources

In Bash A:

~~~bash
printf 'written by tab A\n' > /tmp/tabs-demo.txt
~~~

In Bash B on the same filesystem:

~~~bash
cat /tmp/tabs-demo.txt
~~~

B can read the file created by A because of the **shared filesystem**, not because the two tabs share shell variables. In Windows PowerShell, use an OS-appropriate path and commands like `Set-Content` / `Get-Content`.

If two tabs write to a file without synchronization, race conditions or overwrites can still occur. Whether locking is needed depends on file operations, not tab count.

### 11.3. Job Table Differs from OS Process List

In Bash, `jobs` lists only jobs managed by the **current shell**:

~~~bash
jobs
~~~

In another tab, `ps` or OS process tools can see processes belonging to the same user/system if permissions allow. Closing a tab can terminate the terminal and shell, send signals to related processes, or break I/O connections; **you cannot assume all background jobs automatically exit or automatically survive**. Tasks that must persist reliably should be managed with `tmux`, a system service, a scheduler, or an appropriate supervisor.

## 12. Distinction Table by Action

| Action | New GUI Tab? | New Shell Process? | Creates New SSH/tmux/Login Session? |
| --- | --- | --- | --- |
| New Tab with Bash/PowerShell profile | **Yes** | **Usually yes** | Not automatically |
| New Window with shell profile | New window | **Usually yes** | Not automatically |
| Split Pane with shell profile | New pane | **Usually yes** | Not automatically |
| Typing `bash` at Bash prompt | No | **Yes**, child shell | Not automatically |
| Typing `exec bash` in Bash | No | **Replaces** current shell | Not automatically |
| Typing `ssh user@host` | No | Usually remote shell/command | Has SSH context; connection reuse depends on config |
| `tmux new-session -s work` | Not required | Usually initial pane shell | **Creates new tmux session** |
| `tmux new-window` in current session | Not required | Usually new pane shell | **No new tmux session** |
| New Tab then `tmux attach -t work` | Yes | **Not necessarily** a new pane shell | **Attaches to existing tmux session** |

Cells saying "Usually yes" refer to common configurations. Terminal applications may offer session restore, reattach, or custom startup commands that alter this behavior.

## 13. Troubleshooting When Tab A Works but Tab B Fails

When a command works in tab A but fails in tab B, check systematically:

**Step 1 — Shell process and version:**

~~~bash
# Bash
printf 'PID=%s flags=%s\n' "$BASHPID" "$-"
~~~

~~~powershell
# PowerShell
$PID
$PSVersionTable.PSVersion
~~~

**Step 2 — Working directory:**

~~~bash
pwd
~~~

~~~powershell
Get-Location
~~~

Relative paths like `./build.sh` are resolved from **each shell's working directory**. Do not assume a new tab inherits `cd` from an old tab.

**Step 3 — Environment and command lookup:**

~~~bash
printf '%s\n' "$PATH"
command -v git
command -v python3
~~~

~~~powershell
$env:PATH
Get-Command git -ErrorAction SilentlyContinue
Get-Command python -ErrorAction SilentlyContinue
~~~

If they differ, review Bash login/non-login startup, zsh profiles, PowerShell profiles, terminal settings, and environment variables.

**Step 4 — Local vs. remote execution environment:** one tab may be local Bash while the other uses WSL, a container, or SSH. Check host, platform, and filesystem with appropriate tools. Matching usernames or display paths do not prove the same machine.

**Step 5 — Choose an appropriate state mechanism:** to preserve variables/CWD, keep working in the old shell or pass data explicitly; for defaults in new shells, update startup profiles; for long-running processes, use a proper supervisor; for data shared across tabs, use files, a database, or IPC.

## 14. Practice Exercises and Guided Solutions

**Exercise 1.** Open two Bash tabs; in A set `mark='A'` and run `cd /tmp`. In B check `pwd`, `BASHPID`, and `declare -p mark`. Why can B be in the same directory yet lack `mark`?

*Guidance:* a tab may be initialized in A's directory, yet each shell keeps its own variables.

**Exercise 2.** In A, run:

~~~bash
export COURSE_MARK='A'
bash -c 'printf "Child sees: %s\n" "$COURSE_MARK"'
~~~

Open B via New Tab and run `printenv COURSE_MARK`. If B does not see the variable, does that contradict the `export` rule?

*Guidance:* `export` applies to child processes spawned by A; shell B is normally launched by the terminal emulator rather than by Bash A.

**Exercise 3.** Inside one tab, run `bash` and inspect `BASHPID` and `tty`. Why can the PID change while the TTY device does not?

*Guidance:* the new child shell process can share the controlling terminal with its parent shell; no extra GUI tab is required.

**Exercise 4.** If `tmux` is available, create session `study`, detach, open a new GUI tab, and attach to that session. What did you create anew, and what are you reusing?

*Guidance:* you have a new GUI tab and a new `tmux` client, while attaching to an existing `tmux` session and the shell running inside its pane.

**Exercise 5.** Two PowerShell tabs print the same `Get-Location` output yet have different PIDs. Can you conclude they belong to the same shell session?

*Guidance:* no; matching working directories reflect only current values, not the same process.

## 15. Key Takeaways

A **new tab** is a UI organization mechanism. Under typical settings, a new tab launches a **new shell process** with independent state, yet **does not automatically mean a new OS login session, SSH session, or tmux session**. Conversely, you can launch a child shell or a new SSH session inside an existing tab, or open a new tab to attach to an existing `tmux` session.

When determining real boundaries, specify the exact type of session and inspect **PID, terminal/TTY, working directory, environment variables, startup profiles, and process relationships**. This prevents confusion when configuring `PATH`, invoking scripts, tracking exit codes, managing processes, and automating safely in Bash or PowerShell.
