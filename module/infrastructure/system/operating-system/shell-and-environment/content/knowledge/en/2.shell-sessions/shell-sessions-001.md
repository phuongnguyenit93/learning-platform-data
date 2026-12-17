# The Shell Process and the Process That Launched It

When you open a terminal and see a command prompt, you are interacting with a **shell**. The shell receives commands, parses syntax, and orchestrates execution; the shell itself is usually a **process** launched by another process. Understanding this relationship helps explain why one command modifies the current shell session, another affects only a child process, and what happens when a terminal or script exits.

In the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this forms the foundation for mastering the shell, paths, quoting, environment variables, I/O streams, pipelines, exit codes, and process control. This lesson focuses on **the shell process and the parent process that launched it**, while highlighting key differences between Bash and PowerShell.

## 1. Distinguishing Terminal, Shell, and Process

| Concept | Role | Examples |
| --- | --- | --- |
| **Terminal/console** | Interface for entering commands, displaying output, and connecting I/O streams. | Windows Terminal, VS Code integrated terminal, GNOME Terminal, SSH session. |
| **Shell** | Reads/interprets commands, expands variables, handles quoting, redirection, and launches programs. | `bash`, `zsh`, `pwsh`, `powershell.exe`. |
| **Process** | A running instance managed by the operating system; has a PID, state, memory, and resources. | A Bash, PowerShell, `git`, or `python` process. |

In the common case, the terminal creates or requests the creation of a shell process; the shell in turn launches processes for external programs. However, **the terminal is not necessarily the direct parent process of the shell**: an SSH daemon, session manager, IDE, container runtime, or CI runner can also spawn a shell.

An *interactive shell* waits for user input; a non-interactive shell typically reads commands from a script or the `-c` argument. Bash also distinguishes between a *login shell* and a *non-login shell*. The *interactive* and *login* properties are independent and affect how configuration files are loaded; they do not change the fundamental nature of a process.

> **Terminology note:** A "shell session" commonly refers to the interactive context and state. A "session" in POSIX process management refers to a collection of processes sharing an **SID**. Do not equate the two concepts just because both use the word "session".

## 2. Parent–Child Relationships in the Process Tree

Every process typically has a **PID** (*process identifier*) to identify it at a given time and a **PPID** (*parent process identifier*) indicating its parent process. When a shell requests to run an external program, the operating system usually creates a separate process, with the shell as the parent process.

```mermaid
flowchart TD
    A["Terminal / SSH / IDE / CI<br/>(launcher)"] --> B["Shell: bash or pwsh<br/>PID 2400"]
    B --> C["External program: git<br/>PID 2410"]
    B --> D["Child shell: bash -c ...<br/>PID 2411"]
    D --> E["External program: python<br/>PID 2412"]
    B --> F["Built-in command: cd / Set-Location<br/>(runs in current shell)"]
```

*Diagram is illustrative; PID numbers and tree structure may differ on a real machine.*

On POSIX/Linux systems, a process can create a child via `fork()` and then use `exec()` to load a new program. Modern shells may also use `posix_spawn()` or other optimized mechanisms. On Windows, process creation is typically performed via `CreateProcess`, rather than Unix's `fork()` model. What to remember in both cases is that **running an external program usually creates a new process**, whereas commands executed internally by the shell may not create a process.

| Attribute | Meaning |
| --- | --- |
| **PID** | Identifier of the process in question; the operating system may reuse a PID after the old process terminates. |
| **PPID** | Identifier of the current parent or the parent recorded when the process was created, depending on the operating system. |
| **PGID** (POSIX) | Process group identifier, used in job control and signal delivery for pipelines. |
| **SID** (POSIX) | Process session identifier, which may be attached to a controlling terminal. |
| **TTY** (Unix-like) | Controlling terminal of the process, if any. |

**The parent/child relationship does not mean the parent controls the child forever.** The parent can wait for, collect the exit status of, or send signals to the child. When the parent terminates, the child does not necessarily die with it: on Unix-like systems, an orphaned process is adopted by an appropriate system process (`init` or a *subreaper*); on Windows, the parent PID recorded at creation time does not imply the parent still exists.

## 3. Observing Parent and Child Shells in Bash

On Linux or macOS, open Bash and run:

```bash
printf 'Bash PID: %s\nParent PID: %s\n' "$$" "$PPID"
ps -o pid,ppid,pgid,sid,tty,comm -p "$$"
ps -o pid,ppid,comm -p "$PPID"
```

- `$$` is usually the PID of the current Bash shell; `$PPID` is the parent process PID recorded by Bash.
- `ps` reads process information from the operating system. The parent process name might be `sshd`, a terminal, another shell, or an IDE process.
- `PGID` and `SID` help distinguish process creation relationships from job groups and process sessions.

Try spawning a child Bash shell:

```bash
bash -c 'printf "Child Bash PID=%s; PPID=%s\n" "$BASHPID" "$PPID"'
printf 'Back in parent Bash, PID=%s\n' "$BASHPID"
```

The child Bash has its own PID and usually receives the calling Bash's PID as its PPID. After the child finishes, control returns to the parent Bash. The `BASHPID` variable indicates the PID of the currently executing Bash process, which is useful because in some *subshells*, `$$` still holds the value of the original shell:

```bash
echo "Main shell: $BASHPID"
( echo "In subshell: $BASHPID" )
echo "After subshell: $BASHPID"
```

The `( ... )` syntax runs commands in a subshell context. Variable or directory changes inside it do not update the parent shell's state. `$( ... )` is *command substitution* for capturing command output, which also uses a subshell context; execution optimizations do not remove this state boundary.

### Built-in Commands, External Programs, and `exec`

| Invocation in Bash | Typical Execution | Effect on Calling Shell |
| --- | --- | --- |
| `cd /tmp` | Builtin executed in the current shell. | Changes the shell's working directory. |
| `export MODE=dev` | Builtin updating environment variables for future child processes. | Modifies the current shell's state. |
| `python app.py` | Launches external program in another process. | Cannot directly modify the parent's variables or working directory. |
| `bash script.sh` or `./script.sh` with Bash shebang | Runs the script in a separate shell process. | Changes inside the script do not automatically propagate back to the parent. |
| `source ./script.sh` or `. ./script.sh` | Reads and executes the script in the current shell. | Can modify variables, functions, and working directory of the current shell. |
| `exec python app.py` | Replaces the program image **of the shell process itself** with `python`. | No shell remains to return to when the program finishes. |

When `exec` succeeds, **the PID stays the same** while the running program changes. This mechanism is useful at the end of a container entrypoint script so the application process receives signals directly at that PID.

To see the boundary between parent and child:

```bash
printf 'Parent is at: %s\n' "$PWD"
bash -c 'cd /tmp; printf "Child is at: %s\n" "$PWD"'
printf 'Parent is still at: %s\n' "$PWD"
```

The `cd` command in the child Bash only changes the child's directory. Conversely, `source` executes the file's contents in the current session and can therefore change the active working directory; only source scripts that you trust and whose effects you understand.

## 4. PowerShell: Do Cmdlets Create Child Processes?

On Windows, PowerShell usually runs in the `powershell.exe` (Windows PowerShell) or `pwsh.exe` (PowerShell 7+) process. **Cmdlets** such as `Get-Location`, `Set-Location`, and `Get-Process` normally run inside the current PowerShell process. Running native applications such as `git.exe`, `cmd.exe`, or `python.exe` usually creates a separate process. PowerShell can also be hosted as a *runspace* inside another application process; in that case, the process name is not necessarily `pwsh.exe`.

On **PowerShell on Windows**, inspect the PID and parent process:

```powershell
"PowerShell PID: $PID"
Get-Process -Id $PID | Select-Object Id, ProcessName, Path
Get-CimInstance Win32_Process -Filter "ProcessId = $PID" |
    Select-Object ProcessId, ParentProcessId, Name, CommandLine
```

`$PID` is an automatic variable containing the PID of the PowerShell host process. `Get-Process` inspects the process, while `Get-CimInstance Win32_Process` reads the `ParentProcessId` property from Windows. `Win32_Process` is a Windows-specific class; use `ps` when running PowerShell on Linux/macOS.

Run a child process on Windows and capture its exit code:

```powershell
$child = Start-Process -FilePath 'cmd.exe' -ArgumentList '/c exit /b 7' -Wait -PassThru -NoNewWindow
"Child process PID: $($child.Id)"
"Child process exit code: $($child.ExitCode)"
```

Here `cmd.exe` gets its own PID and returns exit code `7`. Depending on how a process is launched, intermediate mechanisms, or APIs used, the actual process tree may differ from the conceptual diagram.

### Important Differences When Running Scripts

| Operation | Bash | PowerShell |
| --- | --- | --- |
| Normal script execution | `bash script.sh`/`./script.sh` usually uses a child Bash process. | `./script.ps1` usually runs in **the same PowerShell process**, but in a separate *script scope*. |
| Loading into current scope | `source ./script.sh` or `. ./script.sh`. | `. ./script.ps1` (dot followed by space and path) is *dot-sourcing*. |
| Changing session directory | `cd` is a builtin. | `Set-Location`/`cd` is a cmdlet/alias. |
| Running an external program | Usually creates a child process. | Usually creates a child process. |
| Creating a new shell to run a file | `bash script.sh`. | `pwsh -File script.ps1` or `powershell.exe -File script.ps1`. |

In PowerShell, *script scope* is a variable scoping rule, **not synonymous with a child process**. A variable created inside `./script.ps1` may not exist in the caller's scope even though the PowerShell PID does not change. The `&` call operator executes a command/script, but by itself does not require creating a new PowerShell process.

## 5. What Does a Child Process Inherit?

When creating a child process, the operating system and shell prepare the execution context. Items to check include:

1. **Environment variables:** the child usually receives the initial environment from the parent. Changing its own environment does not automatically update the parent's environment.
2. **Working directory:** the child usually starts in the parent's working directory, unless the launcher specifies otherwise.
3. **Arguments:** the shell processes quoting and variable expansion according to its syntax before launching; incorrect quoting can cause the program to receive the wrong arguments.
4. **Standard streams:** stdin, stdout, and stderr may be attached to a terminal, file, or pipe prepared by the shell.
5. **Privileges and resource limits:** determined by the operating system's security and process creation mechanisms; you cannot assume every child inherits all privileges of the parent.

Bash example:

```bash
export APP_MODE=dev
bash -c 'printf "Child received APP_MODE=%s\n" "$APP_MODE"; APP_MODE=prod'
printf 'Parent still has APP_MODE=%s\n' "$APP_MODE"
```

The child Bash receives `APP_MODE=dev`, but changing it to `prod` only affects the child. Bash variables that are not `export`ed normally do not automatically become environment variables of external programs.

In PowerShell on Windows:

```powershell
$env:APP_MODE = 'dev'
cmd.exe /c "echo %APP_MODE%"
```

`cmd.exe` is spawned by PowerShell and receives the `APP_MODE` environment variable. Regular PowerShell variables such as `$appMode` do not automatically become child environment variables.

**Relation to `PATH`:** the shell and operating system use `PATH` along with command-lookup rules to locate programs. Changing `PATH` inside a child shell does not automatically update the `PATH` of the parent shell or an already-running CI process. This is a common reason why a tool works in one terminal but fails in another.

## 6. Pipelines, I/O Streams, and Exit Codes

Every CLI program typically uses **stdin** (standard input), **stdout** (standard output), and **stderr** (standard error). The shell can connect one process's stdout to another process's stdin, redirect output to a file, and wait for a process to finish to collect its exit code.

Bash example:

```bash
printf 'alpha\nbeta\n' | grep beta
printf 'Pipeline exit code: %s\n' "$?"
```

Pipeline stages in Bash typically run in separate processes or subshell environments; there are exceptions such as the `lastpipe` option. By default, `$?` after a pipeline is the status of the last command; enabling `set -o pipefail` changes how the status is determined when an earlier stage fails. **Save `$?` immediately after the command to inspect** because the next command will overwrite it.

Running asynchronously and waiting in Bash:

```bash
sleep 2 &
child_pid=$!
printf 'Started sleep with PID=%s\n' "$child_pid"
wait "$child_pid"
result=$?
printf 'Child process exited with code=%s\n' "$result"
```

`&` puts the command in the background, `$!` stores the PID of the most recent background job, and `wait` waits for it and retrieves the exit status. In a Bash session with job control, `jobs`, `fg`, and `bg` help manage jobs belonging to that shell.

In PowerShell:

```powershell
cmd.exe /c "exit /b 7"
$nativeExitCode = $LASTEXITCODE
"cmd.exe exit code: $nativeExitCode"
```

`$LASTEXITCODE` normally holds the exit code of the most recently run native program; `$?` indicates whether PowerShell evaluated the last command as successful. The two variables are not equivalent, and running subsequent commands can change status values. With `Start-Process -PassThru -Wait`, you can read `.ExitCode` on the process object.

In CI, a script step needs to pass the **final exit code** to the caller to evaluate the result. If a PowerShell script intentionally forwards the exit code of a native program it just ran, it can end with `exit $LASTEXITCODE` after storing the right value to propagate.

## 7. Closing the Terminal and Process Lifecycle

The parent/child relationship describes **who launched whom**; lifecycle also depends on the controlling terminal, process groups, and the operating system:

- In a Unix-like terminal with job control, **Ctrl+C** normally causes the terminal to send `SIGINT` to the **foreground process group**, not only to the shell itself.
- **Ctrl+Z** normally sends `SIGTSTP` to suspend the foreground group; `bg` can resume it in the background and `fg` brings the job back to the foreground.
- Closing a terminal or disconnecting SSH can trigger `SIGHUP` or close terminal streams, causing some processes to terminate. However, **there is no rule that every child process dies when the parent or terminal closes**. Signal handling, `nohup`, `disown`, `setsid`, and system services produce different outcomes.
- Windows uses console control events, *job objects*, and its own process management mechanisms; POSIX signal rules should not be applied verbatim.

Putting a program in the background with `&` only changes how the shell waits for the command. To have work continue reliably after closing a terminal, you should typically hand it off to a service, job scheduler, or supervised execution environment.

## 8. Diagnosing Failures from an IDE, SSH, or CI

Suppose a script works in a personal terminal but fails in an IDE or CI. Before editing code, inspect **the process context that launched the shell**:

1. **Identify the shell and parent:** check `$$`/`$PPID`/`ps` in Bash, or `$PID` and `ParentProcessId` in Windows PowerShell. Determine whether the command uses Bash, `sh`, Windows PowerShell, or PowerShell 7.
2. **Check the working directory:** use `pwd`/`Get-Location`. Relative paths depend on the process's current working directory, not necessarily the directory containing the script.
3. **Inspect the environment and `PATH`:** use `printf '%s\n' "$PATH"` or `$env:PATH`. Do not print the entire environment to logs because it may contain secrets.
4. **Verify which command is invoked:** `command -v git` in Bash or `Get-Command git` in PowerShell; aliases, functions, and executables can share the same name.
5. **Read stderr and exit codes:** having stdout does not mean the step succeeded. For pipelines, inspect component statuses and exit-code calculation rules.

Example: a user adds a tool's installation directory to `PATH` in their terminal, but CI reports "command not found". CI runs in a **different shell process**, with an environment provided by the CI service; changes in the user's terminal cannot automatically propagate to the CI process.

Another example: a Bash script calls `cd` and the user expects the open terminal to change directories. If the script runs via `bash script.sh`, `cd` only affects the child Bash. Before choosing `source` to change the calling shell, understand the effects of the entire script because its commands will run directly in the current session.

## 9. Hands-On Verification

In **Bash**, run:

```bash
printf 'Parent PID=%s, dir=%s\n' "$BASHPID" "$PWD"
bash -c 'printf "Child PID=%s; PPID=%s\n" "$BASHPID" "$PPID"; cd /tmp'
printf 'After child exits: PID=%s, dir=%s\n' "$BASHPID" "$PWD"
```

Compare the parent and child PIDs, and observe that the parent directory does not change. In **Windows PowerShell**, run:

```powershell
"Shell PID=$PID, dir=$(Get-Location)"
Get-CimInstance Win32_Process -Filter "ProcessId = $PID" |
    Select-Object ProcessId, ParentProcessId, Name
$env:APP_MODE = 'dev'
cmd.exe /c "echo APP_MODE=%APP_MODE%"
```

From the output, identify **which commands run inside the current shell, which create child processes, and what state can pass from parent to child but does not automatically flow back**. When troubleshooting real scripts, always identify the executing process, the launching process, the inherited environment, and where exit codes are captured: this is the basis for reliable shell sessions, `PATH` handling, quoting, pipelines, and automation.
