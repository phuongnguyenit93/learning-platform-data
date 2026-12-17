# Distinguishing the SHELL Variable from the Executing Program

> **Chapter:** Shell Sessions
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Master the command-line environment through the shell, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practice writing scripts, controlling processes, configuring PATH, and distinguishing Bash from PowerShell to automate work safely and verifiably.

On Linux or macOS, you might run `echo "$SHELL"` and see `/bin/zsh` while typing commands in **Bash**. These two facts do not necessarily contradict each other: `SHELL` is a **value in the process environment**, whereas the running shell is **a specific program/process**. They are determined by different mechanisms and can change independently.

Distinguishing these two concepts helps diagnose syntax errors accurately, select the right script interpreter, configure terminals/IDEs, and avoid wrong assumptions when automating across Bash, Zsh, or PowerShell.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what `SHELL` typically represents in Unix-like environments and why it may not match the currently running shell.
2. Distinguish **the account's registered shell**, **the currently executing shell**, **the command-running process**, and **a script's interpreter**.
3. Use appropriate inspection tools to identify the shell and PID in Bash/Zsh or PowerShell, while understanding each tool's limits.
4. Recognize scenarios involving nested shells, invoking shells from scripts, SSH, containers, IDEs, or Windows Terminal.
5. Choose an explicit interpreter for scripts and handle differences among Bash, Zsh, `sh`, and PowerShell.

## 2. Two Different Questions

When asking "which shell am I using?", clarify whether you mean **login configuration** or **the program actually processing commands**.

| Aspect | `SHELL` in the environment | Running shell program |
| --- | --- | --- |
| Nature | String value of an environment variable, typically a path. | A process with an executable, PID, arguments, state, and permissions. |
| What it usually indicates | Default/login shell configured for the account in some Unix-like environments. | The specific shell parsing and running commands at the moment inspected. |
| How to observe | `printf '%s\n' "$SHELL"` or `printenv SHELL` on Unix-like systems. | Shell name via `$0` (with caveats), PID and process info via `ps`, or PowerShell host/process info. |
| When can it change? | When a process creates/modifies the environment; child processes may inherit the old value. | When launching another shell, replacing the program via `exec`, or exiting/switching sessions. |
| Reliability for choosing syntax | **Insufficient:** does not guarantee describing the current shell. | More reliable when inspecting the exact process; you still need to know which interpreter runs a script. |

Example: an account is configured to log in with Zsh. A terminal window opens Zsh, and then the user runs `bash`. Inside the new Bash session, `$SHELL` may still be `/bin/zsh` because that value was inherited. Commands typed now are parsed by **Bash**.

> **Rule of thumb:** Do not use the value of `SHELL` as the sole evidence to conclude script syntax or which shell program is currently running.

## 3. What Is the `SHELL` Environment Variable Actually?

In many Unix-like environments, `SHELL` typically holds the path to the **login shell** (the shell configured as default for the account), such as `/bin/bash`, `/bin/zsh`, or `/usr/bin/fish`. Login services, session managers, or environment initialization tools may set this value.

However, `SHELL`:

- Is a **regular environment variable**, not a mandatory API reporting the current process.
- **May be absent**, empty, assigned another value, or point to a path that no longer exists.
- Is normally **copied to child processes** when one program launches another with an inherited environment.
- Does not update automatically just because you type `bash`, `zsh`, or run a non-shell program.
- Is not an authentication mechanism, permission check, or proof that the executable at that path is running.

In Bash, inspect its value with:

```bash
# Read the value only, without changing configuration
printf 'SHELL = %s\n' "${SHELL-<unset>}"
printenv SHELL
```

The `printenv SHELL` command may print nothing (and return a non-zero status) if the variable is not in the environment. The `${SHELL-<unset>}` pattern displays a placeholder when the variable is unset; a variable that is set to an empty string will still print as empty.

### How Are Environment Variables Inherited?

Suppose a terminal is running Bash with `SHELL=/bin/zsh`. When Bash creates a child process, the `SHELL` environment variable may be passed down as the same string `/bin/zsh`. Spawning a new Bash process does not automatically change that string to `/bin/bash`.

```mermaid
flowchart TD
    L["Account or login mechanism: e.g. SHELL=/bin/zsh"] --> T["Terminal / SSH session / IDE"]
    T --> Z["Zsh process (PID A)"]
    Z -->|User runs bash| B["Bash process (PID B)"]
    B -->|Runs program| G["git process (PID C)"]
    E["Inherited environment: e.g. SHELL=/bin/zsh"] -.-> Z
    E -.-> B
    E -.-> G
```

This diagram illustrates **one possible scenario**, not a mandatory structure on every system. The `SHELL` value in each process can be modified or omitted from propagation. Terminals, SSH, program launchers, and scripts can all affect the actual process tree.

### The Account's Registered Shell Is Not the Current Shell

On **some Linux systems with the `getent` tool**, you can view the shell registered for the current user in the account database:

```bash
getent passwd "$(id -un)" | cut -d: -f7
```

The output is usually the account's default shell path; this is not a direct measurement of the currently running shell process. Tools and account information sources may differ on macOS, other Unix systems, containers, or integrated environments.

Changing an account's default shell (for example via `chsh` when supported by the system) normally applies only to **subsequent appropriate login sessions**, and does not automatically turn a currently running shell process into a different program.

## 4. What Identifies the Executing Program?

A **process** is a running instance of a program, managed by the operating system using a process identifier (**PID**). A process has attributes such as its executable file, launch arguments, parent process, and environment. Bash, Zsh, PowerShell, and CLI applications such as Git can all be processes.

In an interactive session, the "current shell" is usually the shell process receiving and parsing commands. However, when the shell runs `git status`, the OS also has a Git process; when running a script via `python`, there is a Python process. Therefore, you must clarify **which process** you want to inspect.

### Identifying the Shell When Inside Bash

```bash
# These commands run in Bash on a system with ps
printf 'SHELL var  : %s\n' "${SHELL-<unset>}"
printf 'Value of $0: %s\n' "$0"
printf 'Bash       : %s\n' "$BASH_VERSION"
printf 'BASHPID    : %s\n' "$BASHPID"
printf 'PID $$     : %s\n' "$$"
ps -p "$BASHPID" -o pid=,ppid=,comm=,args=
```

The pieces of output mean different things:

| Check | What Does It Tell You? | Limitations to Keep in Mind |
| --- | --- | --- |
| `$SHELL` | Value of the environment variable. | May hold the old login shell name. |
| `$0` | Name the shell/script received as argument 0 when invoked. | Inside a script it may be the script filename; with `bash -c`, `$0` can be set arbitrarily. |
| `$BASH_VERSION` | Bash version parsing the expression, inside Bash. | Only useful when actually running Bash; not a general environment variable. |
| `$BASHPID` | PID of the Bash process executing the command block. | Bash-specific variable; cannot be used to inspect Zsh or PowerShell. |
| `$$` | PID associated with the shell session per Bash semantics. | In some Bash subshells created with `(...)`, `$$` remains the original shell's PID; `BASHPID` reflects the child Bash process. |
| `ps -p ...` | Process information at the moment of inspection. | Depends on the OS `ps` implementation; you may lack permissions to view some fields. |

`ps` inspects the requested PID, making it more useful than inferring from an environment string. Even so, process information is a snapshot **at a point in time**, and commands printed from inside a script do not always describe the interactive shell that launched the script.

### Identifying Running PowerShell

In PowerShell 5.1 or PowerShell 7+, you can inspect:

```powershell
# Version and PID of the PowerShell session itself
$PSVersionTable.PSVersion
$PID

# Information about the current PowerShell process
Get-Process -Id $PID | Select-Object Id, ProcessName, Path

# Environment variable, if set
Write-Output "SHELL environment: $env:SHELL"
```

`$PID` is PowerShell's automatic variable reporting the PID of the process running PowerShell. `$PSVersionTable` describes the PowerShell version; `Get-Process` can confirm the process name such as `powershell` or `pwsh` and the path if the system permits reading it.

**Important on Windows:** `$env:SHELL` may not exist. PowerShell treats `$SHELL` as a **regular PowerShell variable** if a user assigns it, not as a standard automatic variable to identify the current shell. Do not replace `$PSVersionTable` or `$PID` with `$SHELL` to guess the shell.

On Windows there is also the `ComSpec` environment variable, which typically points to `cmd.exe`:

```powershell
Write-Output "ComSpec: $env:ComSpec"
Get-Process -Id $PID | Select-Object Id, ProcessName
```

If `ComSpec` points to `cmd.exe` while the process output is `pwsh`, both results can be completely accurate. `ComSpec` **does not identify the current interactive shell**.

## 5. Experiment: `SHELL` Does Not Necessarily Reflect the Executing Program

The experiment below uses **Bash** and temporarily sets an environment variable for a single child process only. It does not change the account's default shell, modify configuration files, or require administrative privileges.

```bash
printf 'Before invoking child Bash: SHELL=%s\n' "$SHELL"

SHELL=/nonexistent/path bash --noprofile --norc -c '
  printf "In child process: SHELL=%s\n" "$SHELL"
  printf "In child process: BASH_VERSION=%s\n" "$BASH_VERSION"
  printf "In child process: BASHPID=%s\n" "$BASHPID"
'

printf 'After child Bash exits: SHELL=%s\n' "$SHELL"
```

In the child process, `SHELL` prints `/nonexistent/path`, yet `BASH_VERSION` still shows that Bash is executing. The fake path intentionally **does not need to exist**: the command executed is `bash`, resolved by the current environment's command lookup mechanism. The `SHELL=...` value is merely data passed to that process.

Points to observe:

1. **Temporary per-command environment syntax:** In Bash, `NAME=value command` applies the value of `NAME` to the invoked command. This is a command-scoped assignment and does not change the parent shell's `SHELL` variable.
2. **The executed program:** `bash` is the command in the executable position, while `SHELL` is just a variable name passed in.
3. **Inheritance does not mean validation:** An environment value can be wrong, stale, or set by an application.

You can test another case when the machine **has Zsh installed**:

```bash
if command -v zsh >/dev/null 2>&1; then
  zsh -f -c 'print -r -- "ZSH_VERSION=$ZSH_VERSION; SHELL=$SHELL"'
else
  printf 'zsh not found in PATH; skipping experiment.\n'
fi
```

Running Zsh changes the interpreter for the child command block, yet `SHELL` may still keep the value received from the environment. System startup configuration on each platform can alter the environment, so there is no guarantee `SHELL` always stays unchanged across all ways of running Zsh.

## 6. Why Is `echo "$0"` Alone Still Not Enough?

In an interactive shell, `$0` can often suggest the shell name, such as `bash`, `-bash`, or `zsh`. However, it is not an "infallible standard command to find the running shell's path".

**Case 1 — Running a script:** For a Bash script `report.sh`, `$0` is usually how the script was invoked (for example `./report.sh`), rather than the string `bash`.

**Case 2 — Using `-c`:** The caller can supply a custom name for `$0`:

```bash
bash -c 'printf "BASH_VERSION=%s; argv0=%s\n" "$BASH_VERSION" "$0"' custom-name
```

This example runs Bash while `$0` is set to `custom-name`.

**Case 3 — Login shell:** Some shells prepend `-` to `argv[0]` to indicate login-shell invocation. This is a convention-based signal and cannot be used alone to prove how the account authenticated.

**Case 4 — Child processes:** If you read this information inside a script or command substitution, what you get may belong to **the script or subshell**, not the interactive terminal process you thought you were inspecting.

When troubleshooting requires certainty, **combine** multiple sources: shell built-in variables/versions, PID, process info, invocation command, and terminal/IDE context.

## 7. Which Shell Actually Runs a Script?

When a script is executed, **the interpreter invoked to run the script** largely determines how syntax is parsed; `SHELL` does not automatically choose the interpreter.

| Invocation | What Determines the Interpreter |
| --- | --- |
| `bash check.sh` | The `bash` program is invoked directly, regardless of the value of `SHELL`. |
| `sh check.sh` | The program named `sh` is invoked directly; it may be Dash, Bash in compatibility mode, or another shell depending on the system. |
| `zsh check.zsh` | The `zsh` program, if installed and found. |
| `./check.sh` on Unix-like | When the file has execute permission and an appropriate shebang, the system uses the interpreter specified by the shebang; handling of files without a shebang depends on the caller. |
| `pwsh -File check.ps1` | PowerShell 7+ when `pwsh` is installed and invoked successfully. |
| `powershell.exe -File check.ps1` | Windows PowerShell (typically 5.1, built into Windows). |

Example script intended for Bash:

```bash
#!/usr/bin/env bash

printf 'Interpreter Bash version: %s\n' "$BASH_VERSION"
printf 'SHELL from environment: %s\n' "$SHELL"
```

The line `#!/usr/bin/env bash` is a **shebang**. On systems supporting this mechanism, when the file is executed directly, `env` searches for `bash` via `PATH`. This choice **depends on PATH**, so in environments requiring strict control over which binary is invoked, a verified absolute path may be needed. If you run `sh check.sh`, `sh` itself is the invoked interpreter; the shebang does not turn that command into `bash`.

For PowerShell, the `.ps1` extension is the convention for PowerShell scripts, but whether the file executes depends on how it is invoked, execution policies, and platform configuration. `SHELL` plays no role in that decision.

### Do Not Choose Syntax by Looking at `SHELL`

This is an error-prone assumption:

```text
If SHELL contains "/bin/bash", assume every current command line is Bash.
```

This assumption breaks immediately when a user starts Zsh inside Bash, an IDE launches a different shell, or a script is explicitly invoked with `sh` or `pwsh`. Instead, identify the **target interpreter** and write syntax matching it; for scripts, declare and invoke the interpreter consistently.

## 8. Common Sources of Confusion

| Situation | What You Might See | Correct Interpretation |
| --- | --- | --- |
| Account uses Zsh as login shell; user runs `bash` | `SHELL=/bin/zsh` while `BASH_VERSION` is set. | Environment variable reflects config/inheritance; the new process is Bash. |
| Running `bash -c '...'` inside a Zsh session | Interactive shell is Zsh; the `-c` snippet runs in Bash. | Distinguish the parent shell from the shell executing the child snippet. |
| Running `sh script.sh` even though `SHELL=/bin/bash` | Script may reject Bash-only features. | `sh` is invoked directly and defines the script language. |
| Opening Windows Terminal with a PowerShell profile | `ComSpec` may still point to `cmd.exe`. | `ComSpec` does not mean PowerShell turned into CMD. |
| Opening a shell via VS Code, SSH, container, or WSL | `SHELL` value and actual shell can differ. | The launcher, remote session, and internal environment configuration all have an effect. |
| Changing the account's default shell without logging back in | `SHELL` or the running shell still reflects the old session. | The current session does not automatically switch programs after changing account config. |
| Running `exec bash` from a Unix-like shell | Process may keep the same PID while changing executable. | The same PID does not guarantee the original program is still running. |

With `exec`, a shell can **replace its own process** with another program. This demonstrates that a PID is the process's identity, yet the executable attached to that PID can still change during the process's lifetime.

## 9. Quick Diagnostic Workflow for Mismatched Information

Suppose you type Bash syntax and get an error, while `echo "$SHELL"` prints `/bin/bash`. Check layer by layer:

1. **Context:** Are you typing in an interactive terminal, running a script, an IDE task, a container, or an SSH session? Are the directory and target machine what you expect?
2. **Environment:** In Bash/Zsh, check `SHELL`, but treat it solely as a configuration value.
3. **Process/interpreter:** In Bash use `$BASH_VERSION`, `$BASHPID`, and `ps`; in PowerShell use `$PSVersionTable`, `$PID`, and `Get-Process`. For other shells, use the tools appropriate to that shell.
4. **How the command was invoked:** Check whether you ran `bash script.sh`, `sh script.sh`, `pwsh -File script.ps1`, or executed the file directly. That determines which program interprets the script.
5. **Syntax and tools:** Verify whether variables, quoting, pipelines, expansion, and built-ins belong to the current shell. When calling programs by name, check `PATH` or command-lookup tools like `command -v` / `Get-Command`.
6. **Results:** Read stderr, exit codes, and logs from the right program. A failed command can be caused by files, permissions, paths, or environment, not necessarily the shell.

In Bash, a minimal observation-only check set:

```bash
printf 'SHELL=%s\n' "${SHELL-<unset>}"
printf 'argv0=%s\n' "$0"
printf 'Bash=%s; BASHPID=%s\n' "$BASH_VERSION" "$BASHPID"
ps -p "$BASHPID" -o pid=,ppid=,comm=,args=
```

In PowerShell:

```powershell
Write-Output "Environment SHELL = $env:SHELL"
Write-Output "PowerShell version = $($PSVersionTable.PSVersion)"
Get-Process -Id $PID | Select-Object Id, ProcessName, Path
```

These commands are for **observation**. You do not need to alter `PATH`, edit startup configs, or switch your login shell just to diagnose the issue.

## 10. Automation and Security Considerations

In scripts, CI/CD, and multi-user environments, guessing the interpreter from `SHELL` introduces avoidable risks:

- **Specify the shell explicitly:** Choose `bash`, `sh`, `pwsh`, or an appropriate interpreter path; document the target environment in project docs and CI configuration.
- **Do not treat environment variables as trusted sources about programs:** `SHELL` and `PATH` can be modified by other processes. For sensitive tasks, verify which program is actually invoked and use trusted paths/deployment sources.
- **Distinguish shell variables from environment variables:** In Bash, not every shell variable is automatically passed to child processes; `export` (or inline per-command assignment) controls what enters the environment. In PowerShell, access environment variables via `$env:NAME`.
- **Set proper expectations for interactive sessions:** Non-interactive script shells may read different startup files or skip those read by interactive shells; aliases, functions, and variables can differ.
- **Separate data from command syntax:** User-supplied paths, filenames, and variable values should be passed using proper quoting and argument handling; never concatenate untrusted input into `eval` or `Invoke-Expression`.

For file-processing pipelines or application deployments, identifying the right shell up front helps control quoting, environment variables, stdout/stderr streams, and exit codes, preventing bugs that appear only when moving from a developer machine to CI.

## 11. Practice Exercises

### Exercise 1 — Interpret the Output

A session on a Unix-like machine returns:

```text
SHELL=/bin/zsh
argv0=bash
Bash=5.x
```

**Question:** Which shell is the user working in? Why is the `SHELL` variable different?

**Suggested answer:** The commands are being executed by Bash, as shown by `BASH_VERSION` and `argv0` in an interactive context. `SHELL=/bin/zsh` may reflect the account's login shell or inherited environment; it is insufficient to conclude the current process is Zsh.

### Exercise 2 — Analyze a Script Invocation

A file uses Bash-specific syntax but is invoked with `sh script.sh`. The machine has `SHELL=/bin/bash`.

**Question:** Why can the script still fail? How should the invocation be changed?

**Suggested answer:** `sh` is the actual interpreter invoked; it may not support Bash-specific syntax. If the script requires Bash, run `bash script.sh` or, when executing directly on a compatible system, declare a Bash shebang and set the required execute permissions.

### Exercise 3 — Inspect PowerShell

In PowerShell, `$env:ComSpec` is `C:\Windows\System32\cmd.exe`, while `(Get-Process -Id $PID).ProcessName` is `pwsh`.

**Question:** What conclusion is reasonable?

**Suggested answer:** The running PowerShell process is `pwsh`. `ComSpec` describes a path related to CMD in the Windows environment, and does not assert that CMD is the current shell.

### Exercise 4 — Test an Untrusted Value

Perform the experiment setting `SHELL=/nonexistent/path` for a child Bash process from Section 5.

**Question:** Why does Bash still run even though the path in `SHELL` does not exist? Does that value change the account's shell?

**Suggested answer:** The invoked program is `bash`, independent of the assigned `SHELL` value. Setting an environment variable temporarily for a child command does not alter the account's login shell or the parent shell's variable.

### Exercise 5 — Choose Inspection Tools

You encounter a syntax error in a CI step. The script author insists "it is definitely Bash, because `echo "$SHELL"` prints `/bin/bash`".

**Question:** What additional information should you inspect?

**Suggested answer:** Check the shell configuration of the CI step, the command used to launch the script, the shebang if executed directly, the actually running shell, tool versions, and the specific error message. `SHELL` is only an environment variable and is not sufficient to prove the script was interpreted by Bash.

## 12. Key Takeaways

`SHELL` is typically **environment metadata about the login or preferred shell**, whereas the running shell is the **actual process** handling commands. Environment variables can be inherited or reassigned without changing the executing program. To determine the interpreter, rely on **how the command was invoked**, shell-internal variables, and corresponding process information. This habit is foundational for picking the right syntax and handling paths, quoting, `PATH`, pipelines, and exit codes in automation scripts.
