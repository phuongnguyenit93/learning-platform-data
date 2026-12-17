# Relationship Between Shell, Process, and Execution Environment

## 1. Why Understand This Relationship?

When you type `python app.py`, `git status`, or run a script in a terminal, we often say simply that “the shell runs the command.” In reality, several components collaborate: the terminal receives and displays interaction; the shell parses the command; the operating system manages processes, memory, and permissions; and the invoked program runs inside a specific **execution environment**. Understanding the boundaries between these components explains very common situations:

- A variable is set in one terminal window, yet a program run in another window cannot see it.
- A script runs `cd` into a new directory, yet after it finishes, the original shell is still in the old directory.
- A child program can read the parent's environment variables, yet changes in the child do not “flow back” to the parent.
- A command inside a pipeline fails, yet the final status can still appear as success.
- The same command works in Bash yet behaves differently in PowerShell.

This is the foundation for mastering the shell, paths, quoting, environment variables, I/O streams, pipelines, exit codes, process management, and verifiable automation.

## 2. Distinguishing Terminal, Shell, Program, and Process

A **terminal** is the interface for entering commands and viewing output (for example, Windows Terminal or a terminal window on Linux/macOS). A **shell** is the program that reads and interprets commands, such as Bash or PowerShell. A **program** is executable code; a **process** is a running instance of a program, with an identifier and resources managed by the operating system.

A process typically has:

| Component | Practical meaning |
| --- | --- |
| PID, PPID | Process ID and parent process ID; useful when tracing who launched whom. |
| Environment | Set of `NAME=value` variables a program can read, such as `PATH`, `HOME`, `TEMP`. |
| Current working directory | Anchor for resolving many relative paths such as `./logs/app.log`. |
| I/O streams | Standard input (stdin), standard output (stdout), standard error (stderr). |
| Identity and permissions | User, group, file/resource access rights; child processes do not automatically gain extra privileges. |
| Exit status | Exit code and process termination information. |

The diagram below depicts an interactive command entry conceptually:

```mermaid
flowchart TD
    A["User"] --> B["Terminal"]
    B --> C["Shell: Bash or PowerShell"]
    C --> D{"Command type?"}
    D -->|Builtin, function, cmdlet| E["Executed within shell context"]
    D -->|External program| F["Launch another process"]
    E --> G["Shell result / status"]
    F --> H["Program uses inherited environment"]
    H --> G
    G --> B
```

The operating system provides mechanisms to create, schedule, allocate resources for, and terminate processes. The shell itself is also a process run by the OS; the terminal is simply one way of interacting with it. When a shell runs in CI, cron, or an automated task, there may be **no interactive terminal** at all.

> Important distinction: **a command does not necessarily create a new process**. For example, `cd` and `export` in Bash are builtins that modify the state of the current shell. In PowerShell, many cmdlets run within the PowerShell process itself. Conversely, external programs like `git` are usually launched as separate processes.

## 3. How Does the Shell Launch a Program?

Consider the Bash command:

```bash
git status
```

Conceptual processing flow:

1. The shell reads the command, parses syntax, performs appropriate expansions, and determines what kind of command `git` is.
2. If it is an external program, the shell asks the operating system to execute the program. On Unix, this typically involves `fork`/`exec` mechanisms; on Windows, process creation mechanisms such as `CreateProcess` are used. Optimization details may vary by shell.
3. The new process receives its initial context: command arguments, environment, working directory, I/O streams, and appropriate permissions.
4. The program executes and exits or continues running; the shell may wait or let the job run in the background depending on how it was invoked.
5. The shell receives completion info, updates command status, and waits for the next command.

Do not equate **command**, **script**, **shell**, and **process**. A Bash script run via `bash script.sh` is typically executed by a separate Bash process. By contrast, lines run via `source script.sh` execute inside the calling shell's context. Therefore, the effects on variables and working directory can differ greatly.

### Parent and Child Processes

When one process creates another, we usually call them **parent** and **child**. That relationship is useful for tracing the process tree, but it does not imply that the two processes share a bidirectionally mutable variable space.

Example in Bash (Linux/macOS):

```bash
printf 'PID shell = %s, PPID = %s\n' "$$" "$PPID"
ps -o pid,ppid,comm -p "$$"

sleep 2 &
child_pid=$!
printf 'PID lệnh chạy nền = %s\n' "$child_pid"
wait "$child_pid"
```

- `$$` typically denotes the PID of the current shell; `$PPID` is that shell's parent PID.
- `&` puts a job in the background in Bash; `$!` gets the PID of the most recent background job in the shell context.
- `wait` waits for the job to complete. This is a shell orchestration mechanism, not a property of the `&` character in every shell language.

In PowerShell running on Windows:

```powershell
$PID
Get-Process -Id $PID
Get-CimInstance Win32_Process -Filter "ProcessId = $PID" |
    Select-Object ProcessId, ParentProcessId, Name
```

`$PID` is the PID of the PowerShell process; the CIM query above also retrieves the parent PID. In PowerShell, the `&` character is the **call operator**, not equivalent to Bash's `&` background syntax. You can use `Start-Process` to launch a process or `Start-Job` to create a background job depending on the goal.

## 4. Execution Environment: What a Process “Carries Along”

The execution environment is more than just the shell name. For the same program, results can vary due to **environment variables**, **current directory**, **arguments**, **access permissions**, **I/O streams**, or **tool versions**. Running `python app.py` in two different places can pick two different interpreters or read two different configuration files.

### 4.1. Shell Variables vs. Environment Variables

In Bash, an unexported shell variable belongs only to the shell context; subsequently launched programs do not automatically receive it through their environment. `export` marks a variable to be included in the environment of child programs.

```bash
unset LESSON_STAGE
LESSON_STAGE=demo

bash -c 'printf "Truoc export: %s\n" "${LESSON_STAGE:-khong_co}"'
# Trước export: khong_co

export LESSON_STAGE
bash -c 'printf "Sau export: %s\n" "$LESSON_STAGE"'
# Sau export: demo

unset LESSON_STAGE
```

`bash -c` runs another Bash instance with the supplied command. You can set a variable for **a single** invocation without altering the parent shell's variables:

```bash
APP_MODE=staging bash -c 'printf "APP_MODE=%s\n" "$APP_MODE"'
printf 'APP_MODE o shell cha: %s\n' "${APP_MODE:-chua_dat}"
```

In PowerShell, ordinary variables like `$stage` and environment variables like `$env:LESSON_STAGE` are two distinct types:

```powershell
$stage = 'demo'                 # Ordinary PowerShell variable
$env:LESSON_STAGE = 'demo'      # Environment variable of the PowerShell process
cmd.exe /c 'echo %LESSON_STAGE%'  # Child program on Windows sees "demo"
Remove-Item Env:LESSON_STAGE
```

Note: environment variable access on Windows is typically case-insensitive, whereas on Unix it is case-sensitive. Persisting a variable in user or system settings is a different operation from setting a variable for the **current shell session**.

### 4.2. Inheritance Flows Downward, Not Automatically Back Upward

At launch time, a child process typically receives a **copy of the parent process's environment** (possibly with per-launch modifications). Afterward, the two processes manage their environments independently. Changing a variable in the child does not automatically change the parent's environment.

```bash
export APP_MODE=staging
bash -c 'export APP_MODE=production; printf "Con: %s\n" "$APP_MODE"'
printf 'Cha: %s\n' "$APP_MODE"
# Con: production
# Cha: staging
unset APP_MODE
```

Likewise, if you set an environment variable in terminal window A, terminal window B—**which was already running**—will not automatically receive the update. Whether a newly opened window receives a value depends on which process launches it and how the environment is configured.

Environment variables are commonly used for process configuration such as `PATH`, `LANG`, `HTTP_PROXY`, `CI`, or `APP_MODE`. They are **not a secure secret vault**: diagnostic tools, logs, or child processes may observe passed values. Avoid printing tokens/passwords to the terminal and avoid accidentally passing them to programs that do not need them.

### 4.3. Current Working Directory Also Belongs to Process Context

A path like `./config.yml` is typically resolved relative to the process's current working directory, not necessarily relative to the script file's location.

Bash example on Unix:

```bash
pwd
( cd /tmp && pwd )      # Change directory inside a subshell
pwd                    # Outer shell remains at the original location
```

Parentheses `( ... )` create a subshell context in Bash. The `cd` inside does not change the working directory of the outer shell. Conversely, typing `cd /tmp` directly in the shell changes the location of that shell itself.

In PowerShell:

```powershell
Get-Location
Push-Location $env:TEMP  # Example on Windows
Get-Location
Pop-Location            # Return to previous location
```

PowerShell also has *providers* (such as `Env:`), so `Get-Location` may show a location inside a provider rather than a filesystem directory. When calling external programs, pay attention to the actual file paths those processes receive.

### 4.4. `PATH` Determines Where Programs Are Found

When calling `git` without an absolute path, the shell resolves the command using its own precedence order (alias/function/builtin/program...) and searches for an executable in appropriate directories, typically based on `PATH`.

```bash
command -v git
type cd
printf '%s\n' "$PATH"
```

```powershell
Get-Command git
Get-Command Set-Location
$env:PATH -split [System.IO.Path]::PathSeparator
```

On Unix, `PATH` entries are typically separated by `:`; on Windows, by `;`. Changing `PATH` in one shell generally affects command lookup in that shell and subsequently launched processes, without altering already-running processes. Placing an untrusted directory at the front of `PATH` can cause the wrong program to be invoked.

## 5. Three Standard Streams Connect Shell and Process

Most command-line programs use three standard streams:

| Stream | Descriptor number in Bash/Unix | Purpose |
| --- | --- | --- |
| stdin | `0` | Read input data. |
| stdout | `1` | Print normal output. |
| stderr | `2` | Print errors, warnings, or diagnostic messages. |

The shell can connect these streams to the terminal, files, or other programs. Bash example:

```bash
grep 'ERROR' app.log > errors.txt 2> grep-diagnostics.txt
cat errors.txt | sort | uniq
```

The first command reads `app.log`, writes matches to `errors.txt`, and redirects stderr to `grep-diagnostics.txt`. The second creates a pipeline: stdout of each command becomes stdin of the next. Data flows through the pipe; variables and directories of the processes do not merge together.

In Bash, pipeline stages usually run in separate processes/contexts; certain Bash modes and optimizations have exceptions. Therefore, do not rely on an assignment inside a pipeline stage updating a variable in the calling shell. If you need to update a variable, use an explicit construct in the current shell.

PowerShell also has the `|` operator, but **PowerShell cmdlets** pass objects through the pipeline rather than only lines of text like many Unix tools. For example:

```powershell
Get-Process | Where-Object { $_.CPU -gt 10 } |
    Select-Object ProcessName, CPU
```

When PowerShell calls an external program, that program's stdin/stdout still follow its native command-line interface. Hence, distinguish PowerShell object pipelines from text pipelines of native utilities.

## 6. Exit Codes: How Does the Shell Know Work Succeeded?

A command-line process can return an **exit code** upon termination. By common Unix convention, `0` means success and a non-zero value represents a failure or special result defined by the program. Do not guess the meaning of individual codes without checking the program's documentation (for instance, `grep` can return `1` when no matching lines are found).

```bash
bash -c 'exit 7'
printf 'Ma thoat = %s\n' "$?"
# Ma thoat = 7
```

In Bash, `$?` holds the status of the most recently executed command/pipeline: capture it immediately before another command overwrites it. By default, a pipeline's status is the status of the **last command**; to make the pipeline report failure when any stage returns non-zero, Bash supports:

```bash
set -o pipefail
false | cat
printf 'Trang thai pipeline = %s\n' "$?"
# Trang thai pipeline = 1
```

`pipefail` returns the non-zero status of the rightmost failing command (if any). It is useful when running automated scripts, though you still need to understand special exit codes of individual commands.

In PowerShell on Windows, you can read the most recent **native program** exit code using `$LASTEXITCODE`:

```powershell
cmd.exe /c 'exit /b 7'
$LASTEXITCODE  # 7
```

PowerShell's `$?` expresses the success/failure status of the last executed operation as a Boolean; it is not synonymous with the numeric code in `$LASTEXITCODE`. Cmdlets have their own error mechanisms and can emit non-terminating or terminating errors; when automating, decide explicitly which errors should stop the script.

## 7. Parent Shell, Child Shell, and Script Execution Scope

The key question when a script changes variables, aliases, or directories is: **does it run in the current shell, in script scope, or in a new process?**

| Scenario | Bash | PowerShell |
| --- | --- | --- |
| Change directory of the active shell | `cd /duong-dan` | `Set-Location C:\\thu-muc` |
| Run script in a new shell process | `bash script.sh` | Launch `pwsh -File .\\script.ps1` (PowerShell 7) or `powershell.exe -File ...` (Windows PowerShell) |
| Load script in the calling context | `source script.sh` or `. script.sh` | `. .\\script.ps1` (dot-sourcing) |
| Call an external program | `git status` | `git status` or `& git status` |

In Bash, `bash script.sh` creates a separate shell process, so `cd`, unexported/exported variables, and shell state of that process do not flow back to the parent shell. Conversely, `source` executes the script contents **directly in the current shell**, so it can intentionally update the active shell's working environment.

In PowerShell, distinguish **scope** from **process**:

- `& .\\script.ps1` runs the script in script scope within the same PowerShell process, so ordinary PowerShell variables inside the script generally do not appear in the calling scope.
- `. .\\script.ps1` (dot, space, then path) loads into the calling scope, commonly used to declare functions/variables for the session.
- `$env:NAME` variables belong to the **process** environment. Therefore, a script invoked via `& .\\script.ps1` can still modify `$env:NAME` of the current PowerShell session; only launching PowerShell as a **new process** creates an environment inheritance boundary similar to a child Bash process.

This difference explains why assuming “the script has its own scope so all environment changes are discarded” is incorrect in PowerShell.

## 8. Process Lifecycle and Orchestration

A shell normally handles one foreground command at a time: waiting for it to finish before returning the prompt. Some shells support job control to move commands to the background and wait on or send signals to processes. On Unix, `Ctrl+C` at the terminal usually causes the system to send `SIGINT` to the foreground process group; programs can handle this signal. Behavior when closing a terminal and handling background processes depends on the shell, OS, and session detachment method.

Bash example:

```bash
sleep 3 &
job_pid=$!
jobs -l
wait "$job_pid"
```

PowerShell on Windows example:

```powershell
$p = Start-Process -FilePath 'cmd.exe' -ArgumentList '/c', 'exit /b 0' -PassThru -Wait
$p.ExitCode
```

Do not confuse “a command running in the background” with “a command independent of the shell session.” A background process may still be tied to the terminal, I/O streams, or parent process lifecycle; for long-running services, use the deployment environment's service manager or job facility.

## 9. Common Diagnostic Scenarios

| Symptom | Causes to check | Approach |
| --- | --- | --- |
| `command not found` / `not recognized` | Program not installed, `PATH` missing required directory, wrong name/path. | Check `command -v` or `Get-Command`; verify executable path. |
| Script works manually, fails in CI | Different shell, `PATH`, environment variables, working directory, permissions, or tool versions. | Print necessary **non-sensitive** values and record exact shell/version. |
| Exported a variable, but an older terminal doesn't see it | Processes have separate environments; existing terminals do not sync. | Configure where the process initializes and open a new session if needed. |
| `cd` inside a script does not affect the calling terminal | Script ran in a child shell process. | Use `source` in Bash if the intent is to change the current shell. |
| Pipeline produces output but misses an intermediate failure | Exit code reflects only the last command by default in Bash. | Use `pipefail` when appropriate; check individual step exit codes. |
| PowerShell does not treat `&` like Bash backgrounding | PowerShell's `&` is the call operator. | Identify the shell explicitly; use `Start-Process`/`Start-Job` when needed. |

When investigating, record the **actual command**, shell and version, working directory, program path, exit status, and relevant environment variables (masking sensitive values). These facts make reproducing issues far more systematic than merely reading terminal messages.

## 10. Short Exercises: Predict Before Running

### Exercise A — Environment Does Not Propagate Upward

Run in Bash:

```bash
export LAB_COLOR=blue
bash -c 'export LAB_COLOR=red; printf "child=%s\n" "$LAB_COLOR"'
printf 'parent=%s\n' "$LAB_COLOR"
unset LAB_COLOR
```

**Prediction:** the child program prints `child=red`, and the parent shell prints `parent=blue`. Reason: the child receives the initial value and then modifies its own copy of the environment.

### Exercise B — Which Process Owns the Current Location?

In Bash on Unix:

```bash
start_dir=$PWD
( cd /tmp && printf 'subshell=%s\n' "$PWD" )
printf 'parent=%s\n' "$PWD"
```

**Prediction:** the `subshell` line is `/tmp`; the `parent` line remains the directory saved in `start_dir`. If a script needs to change the directory of the open Bash session, its contents must run in that session's context.

### Exercise C — Checking Pipeline Exit Codes

In Bash:

```bash
set +o pipefail
false | cat
printf 'mac dinh=%s\n' "$?"

set -o pipefail
false | cat
printf 'co pipefail=%s\n' "$?"
```

**Prediction:** the default case usually prints `0` because `cat` succeeds; with `pipefail` it prints `1` because `false` returns `1`. This changes an option on the **current shell**; when practicing in a dedicated session, you can use `set +o pipefail` to restore the default behavior.

## 11. Remembering the Model When Automating

A quick check before writing a script is to identify **who parses the command**, **who actually runs the command**, **where the environment comes from**, **where relative paths start**, **where stdout/stderr go**, and **how failures are reported**. Clarifying just these six points prevents most bugs caused by confusing the boundary between shell and process.

The shell is an orchestration tool: it parses syntax, manages session state, launches programs, and wires streams together. A process is an execution unit managed by the operating system; each process has its own environment and working directory. The environment is typically passed from parent to child at startup, while changes in the child do not automatically update the parent. Bash and PowerShell follow these principles but differ in scope, builtins/cmdlets, pipelines, and syntax; therefore, a safe script must state its target shell clearly and check execution status properly.
