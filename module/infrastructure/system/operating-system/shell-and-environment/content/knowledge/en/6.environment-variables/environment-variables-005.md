# Setting a Dedicated Environment for a Single Command Run

In the terminal, we may need to run an application with `APP_MODE=test`, a different set of connection settings, or a temporary `PATH` without **changing the environment for subsequent commands**. This is the problem of setting a **per-command environment**: the program receives the specified values, while the parent shell retains its original configuration.

This lesson belongs to the **Environment Variables** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The sections below connect knowledge of the shell, paths, quoting, environment variables, pipelines, exit codes, process control, and script writing; the focus is on Bash/POSIX `sh`, PowerShell, and Windows `cmd.exe` syntax for safe, testable automation.

## 1. What Exactly Does "One Run" Mean?

A **process's environment** is typically a set of string name–value pairs that the process receives when created. A shell can supply additional variables or override certain variables when launching an external program. That program and its child processes can read the supplied values, but their changes do not automatically propagate back into the parent shell.

For example, suppose the shell currently has `APP_MODE=development`. When only one invocation of `tool` needs `testing` mode, we want the following outcome:

```mermaid
flowchart TD
    A["Parent shell<br/>APP_MODE=development"] -->|"Launch process with APP_MODE=testing"| B["Command 1: tool<br/>APP_MODE=testing"]
    B --> C["Exit, return exit code"]
    C --> A
    A -->|"Normal process launch"| D["Command 2: tool<br/>APP_MODE=development"]
```

*The diagram illustrates invoking an external program. For builtins, functions, and special builtins, variable assignment rules in the shell may differ.*

| Operation | Meaning | Duration of effect |
| --- | --- | --- |
| `APP_MODE=test` in Bash | Assigns a variable in the current shell. | Persists until changed, unset, or the shell exits. |
| `export APP_MODE=test` | Assigns and marks the variable to be passed to child processes. | Affects subsequent child launches from that shell. |
| `APP_MODE=test tool` | Supplies value `test` for that invocation of `tool`. | Only that invocation and processes it launches that inherit its environment. |
| `env APP_MODE=test tool` | Uses the `env` program to build the environment for `tool`. | Only that invocation of `tool`. |

The last two examples are Unix-like/Bash/POSIX syntax; **PowerShell and `cmd.exe` have their own approaches**.

## 2. Bash/POSIX `sh`: `NAME=value command`

In Bash and many POSIX-compliant shells, write one or more assignments **directly before the command name**:

```bash
LESSON_MODE=testing sh -c 'printf "Child program received: %s\n" "$LESSON_MODE"'
```

The calling shell recognizes `LESSON_MODE=testing` as an environment assignment for the `sh -c` invocation. The child `sh` reads the variable and prints `testing`. This syntax does not require `export` in the parent shell.

Setting multiple variables at once:

```bash
LESSON_MODE=testing LESSON_REGION=local sh -c \
  'printf "Mode=%s; Region=%s\n" "$LESSON_MODE" "$LESSON_REGION"'
```

**Do not insert spaces around `=`.** `LESSON_MODE = testing sh ...` splits into separate words, so it is not a valid assignment. If a value contains spaces, quote it:

```bash
LESSON_NOTE='hello world' sh -c \
  'printf "NOTE=[%s]\n" "$LESSON_NOTE"'
```

These examples use `sh -c` to prove that the environment is received by the **child program**. With other executables such as `git`, `python`, or build tools, the environment-passing mechanism follows the same principle.

### Does the Parent Shell Keep Its Original Variable?

The snippet below is wrapped in a subshell `( ... )` so it does not alter your current session:

```bash
(
  export LESSON_MODE=normal

  LESSON_MODE=temporary sh -c \
    'printf "Inside child: %s\n" "$LESSON_MODE"'

  printf 'After command, parent is still: %s\n' "$LESSON_MODE"
)
```

Expected output:

```text
Inside child: temporary
After command, parent is still: normal
```

Because `LESSON_MODE=temporary` belongs only to the environment of that `sh` invocation, the next command still sees `normal` unless a new assignment is given.

You can also test with a variable that did not previously exist:

```bash
(
  unset LESSON_ONCE

  LESSON_ONCE=enabled sh -c \
    'printf "Child: [%s]\n" "$LESSON_ONCE"'

  printf 'Parent: [%s]\n' "$LESSON_ONCE"
)
```

The child prints `enabled`, while the parent prints empty brackets. `unset` inside the subshell simply ensures the test name starts in an unassigned state.

### When to Use `export` vs. Temporary Assignment?

- `export NAME=value` is suitable when **multiple subsequent commands** in the same session need the same configuration.
- `NAME=value command` is suitable when **one program** needs a specific value.
- `( export NAME=value; command1; command2 )` is suitable when **a group of commands** needs a separate environment while the parent shell keeps its state.
- `env NAME=value command` explicitly expresses constructing the environment for an external program using a dedicated tool.

Example of a command group:

```bash
(
  export LESSON_MODE=temporary
  sh -c 'printf "Child A: %s\n" "$LESSON_MODE"'
  sh -c 'printf "Child B: %s\n" "$LESSON_MODE"'
)
```

Both children receive `temporary`. When the subshell ends, the variable exported inside it does not automatically alter the parent shell.

> **Semantic exception:** for shell functions, builtins, and POSIX *special builtins*, a prefix assignment before a command can obey different scoping rules than for external programs. In POSIX `sh`, a variable assigned before a special builtin may persist after the call. When demonstrating that "a child program receives a separate environment," test with an external program such as `sh -c` or `env`.

## 3. `env`: Specifying, Removing, or Clearing a Command's Environment

On Unix-like systems, `env` is a dedicated utility for running a program with a specified set of environment variables:

```bash
env LESSON_MODE=demo LESSON_REGION=test sh -c \
  'printf "Mode=%s, Region=%s\n" "$LESSON_MODE" "$LESSON_REGION"'
```

You do not need `export LESSON_MODE` in the parent shell. Here, the `NAME=value` pairs are **arguments to `env`**; `env` constructs the environment for the subsequent program.

| Invocation | Meaning |
| --- | --- |
| `env NAME=value tool` | Adds/overrides `NAME` in `tool`'s environment. |
| `env -i NAME=value tool` | Starts from an empty environment and adds the specified variables. |
| `env -u NAME tool` | Removes `NAME` from the environment if the `env` implementation supports `-u`. |
| `env tool` | Runs `tool` with the environment `env` received (if unmodified). |

Note that `-u` is not present in every `env` implementation; it is common on GNU/BSD, but verify on your target system, especially inside minimal container images.

### Removing a Variable for One Command

The following example applies only if `env -u` is supported:

```bash
(
  export LESSON_FLAG=enabled

  env -u LESSON_FLAG sh -c \
    'printf "Child received: [%s]\n" "$LESSON_FLAG"'

  printf 'Parent still keeps: %s\n' "$LESSON_FLAG"
)
```

The child shell does not receive `LESSON_FLAG`; the parent shell keeps `enabled`. We do not have to run `unset` directly and then restore the old value.

### Minimal Environment with `env -i`

```bash
env -i PATH="$PATH" HOME="$HOME" LESSON_MODE=isolated \
  sh -c 'printf "MODE=%s HOME=%s\n" "$LESSON_MODE" "$HOME"'
```

The `-i` flag starts from an empty environment. `PATH`, `HOME`, and `LESSON_MODE` are explicitly supplied. `"$PATH"` and `"$HOME"` are **expanded by the parent shell before `env` runs**, so the child program receives the parent's concrete values at call time.

An application may also need `LANG`, `TMPDIR`, proxy variables, or other configuration. `env -i` **is not a security sandbox**: it does not restrict the process's file read permissions, network connections, or program execution. Use it only after understanding which variables the application requires.

## 4. Pitfall: Variable Expansion in the Parent Shell

Variables in arguments are expanded by the calling shell before the program starts. Thus, these two expressions can yield different results:

```bash
(
  export LESSON_MODE=old

  LESSON_MODE=new sh -c \
    'printf "Child reads itself: %s\n" "$LESSON_MODE"'

  LESSON_MODE=new printf 'Parent expands argument: %s\n' "$LESSON_MODE"
)
```

Typical output:

```text
Child reads itself: new
Parent expands argument: old
```

On the first line, single quotes protect `$LESSON_MODE` from early expansion; the child `sh` expands it after receiving the `new` environment. On the second line, `"$LESSON_MODE"` is part of the `printf` builtin's argument and is expanded by the **parent shell** to `old` before the builtin executes.

This rule is critical when using `sh -c`, task runners, SSH, or nested scripts: you must know **which shell** performs the expansion. Replacing single quotes with double quotes around the entire `sh -c` command string causes the parent shell to substitute the value too early.

### Quoting Paths and Values Containing Spaces

```bash
config_dir="$HOME/My Projects"
LESSON_CONFIG="$config_dir/settings.json" sh -c \
  'printf "Path=[%s]\n" "$LESSON_CONFIG"'
```

`"$config_dir/settings.json"` is **a single value** despite containing a space. Use double quotes when expanding variables in arguments to prevent unintended *word splitting* and globbing. For values received from users, do not use `eval` to turn strings into shell commands.

## 5. Pipelines and Exit Codes with Temporary Environments

In Bash, a prefix assignment attaches only to the command immediately following it:

```bash
LESSON_SIDE=left sh -c 'printf "alpha\nbeta\n"' | grep beta
```

`LESSON_SIDE` is supplied to the `sh` process on the left; that does not mean `grep` on the right also receives the new variable. If you want the **entire pipeline** to run inside a custom environment, wrap the pipeline inside a child shell:

```bash
LESSON_MODE=shared sh -c \
  'printf "MODE=%s\n" "$LESSON_MODE" | grep MODE'
```

The child `sh` receives `LESSON_MODE=shared`, and commands launched by it inherit the corresponding environment.

When running an external command with a temporary variable, the exit code still reflects the program's outcome:

```bash
LESSON_MODE=trial sh -c 'exit 7'
result=$?
printf 'Exit code: %s\n' "$result"
```

The value `7` is saved **immediately after** the command being checked. The next command overwrites `$?`; in a pipeline, Bash's default exit code is that of the last command, which can be altered via `set -o pipefail`. Do not assume that adding `env` or a prefix assignment makes a program's error disappear.

## 6. PowerShell: Dedicated Environment for a Single Process

PowerShell has two kinds of variable names to distinguish:

- `$name`: a PowerShell variable, which can hold .NET objects and does not automatically become an environment variable.
- `$env:NAME`: an environment variable of the **current PowerShell process**.

Bash's `NAME=value command` syntax **is not valid as a one-off environment assignment in PowerShell**. If you type `$env:LESSON_MODE = 'temporary'`, PowerShell's own process environment is altered; external programs invoked afterward can also see this value.

There are two implementation approaches: launch a process with a dedicated environment, or temporarily modify PowerShell's environment and restore it. Prefer the first approach when you need a clean boundary.

### PowerShell 7.4+: `Start-Process -Environment`

In **PowerShell 7.4 and later on Windows**, you can use the `-Environment` parameter of `Start-Process`:

```powershell
Start-Process -FilePath 'cmd.exe' -ArgumentList '/d /c set LESSON_MODE' -Environment @{ LESSON_MODE = 'child-only' } -NoNewWindow -Wait
```

The child `cmd.exe` prints `LESSON_MODE=child-only`. The parent PowerShell's environment is not modified by the value passed via `-Environment`.

Verify the value in the parent:

```powershell
[Environment]::GetEnvironmentVariable('LESSON_MODE', 'Process')
```

If the variable was never set in the parent, the result remains `null`; if the parent had another value, that value is unchanged. `-Wait` waits for the process to exit, and `-NoNewWindow` uses the current console window when supported by the platform.

**Version limitation:** `-Environment` is absent in Windows PowerShell 5.1 and versions older than when the parameter was introduced. On Windows, when passing `PATH` via `-Environment`, PowerShell also handles system/user `PATH` specially; inspect the child process's actual `PATH` when you need strict control over executable resolution.

### Windows PowerShell 5.1 Compatibility: Save, Temporarily Set, Restore

Example **on Windows** using `try/finally`:

```powershell
$previous = [Environment]::GetEnvironmentVariable('LESSON_MODE', 'Process')

try {
    $env:LESSON_MODE = 'temporary'
    & cmd.exe /d /c 'set LESSON_MODE'
}
finally {
    [Environment]::SetEnvironmentVariable('LESSON_MODE', $previous, 'Process')
}
```

`GetEnvironmentVariable(..., 'Process')` fetches the previous value or `null` if the name does not exist. In `finally`, `SetEnvironmentVariable` restores the old value (or deletes the name if it previously did not exist). This works in Windows PowerShell 5.1 and newer PowerShell versions.

**Important limitation:** while the child command is running, **the parent PowerShell itself** temporarily holds the new value. If other runspaces or code paths in the same process launch programs concurrently, they can also see the temporary value. `try/finally` ensures restoration when the block exits, but does not make the environment thread-local.

On PowerShell for Linux/macOS you can apply a similar idea, replacing `cmd.exe` with an appropriate native program such as `printenv LESSON_MODE` if installed.

### Creating a Process with a Dedicated Environment Using .NET

If `Start-Process -Environment` is unavailable yet you want to avoid temporarily mutating PowerShell's environment, use `System.Diagnostics.ProcessStartInfo`. Example for **Windows PowerShell 5.1 on Windows**:

```powershell
$start = New-Object System.Diagnostics.ProcessStartInfo
$start.FileName = 'cmd.exe'
$start.Arguments = '/d /c set LESSON_MODE'
$start.UseShellExecute = $false
$start.RedirectStandardOutput = $true
$start.EnvironmentVariables['LESSON_MODE'] = 'isolated-child'

$process = [System.Diagnostics.Process]::Start($start)
try {
    $output = $process.StandardOutput.ReadToEnd()
    $process.WaitForExit()
    Write-Output $output.TrimEnd()
    "Exit code: $($process.ExitCode)"
}
finally {
    $process.Dispose()
}
```

`ProcessStartInfo` spawns a separate process with the specified `LESSON_MODE` environment variable without modifying the parent PowerShell's environment. Reading a single line of stdout is simple in this example; for applications printing large amounts to both stdout and stderr, read the streams appropriately to avoid pipe deadlocks. `UseShellExecute=$false` is required for this way of configuring the environment.

### PowerShell Scripts and Process Boundaries

Running `./script.ps1` normally stays inside the **current PowerShell process**, even though the script has its own variable *scope*. Assigning `$env:NAME` inside the script can modify the process environment for commands run after the script finishes.

To get a new PowerShell process, you must explicitly invoke `pwsh -File script.ps1` or `powershell.exe -File script.ps1` where available. **Script scope is not synonymous with an independent process environment.**

## 7. Windows `cmd.exe`: Using a Child Process or Batch File

In `cmd.exe`, `set "NAME=value"` sets a variable in the environment of the **current cmd session**. If you type:

```bat
set "LESSON_MODE=testing"
mytool.exe
```

then `LESSON_MODE` remains active in the session after `mytool.exe` returns. To make only a single execution see the new variable, run the command inside a **child cmd**.

Example run in Windows Command Prompt:

```bat
cmd /d /c "set LESSON_MODE=once&set LESSON_MODE"
```

`cmd /c` spawns a new cmd process, runs the two commands, and exits. The first `set` assigns `LESSON_MODE`, and the second `set` prints its value inside the **child cmd**. The parent shell is unchanged. `/d` disables execution of cmd AutoRun commands, making the lab environment more predictable.

Note: if you write `echo %LESSON_MODE%` directly inside the `cmd /c` string, `%LESSON_MODE%` can be **expanded early by the parent cmd** when entered at Command Prompt. Using `set LESSON_MODE` in the example avoids that confusion.

### When Multiple Steps Are Needed: `setlocal` and `endlocal` in Batch Files

Save the following into `lesson-run.cmd`:

```bat
@echo off
setlocal
set "LESSON_MODE=temporary"

rem Run an external program in a temporary environment
cmd /d /c set LESSON_MODE
set "lesson_rc=%ERRORLEVEL%"

endlocal & exit /b %lesson_rc%
```

In a batch file, `setlocal` creates a reversible environment scope. `endlocal` restores the environment prior to that scope; `exit /b` returns the external command's exit code saved in `lesson_rc`. The syntax `endlocal & exit /b %lesson_rc%` takes advantage of line-level variable expansion occurring before `endlocal` restores the environment.

**`setlocal` and `endlocal` are for batch files**, not for simulating scope directly at an interactive cmd prompt. When applying this to a real program, replace `cmd /d /c set LESSON_MODE` with your target command.

Do not use `setx` for this task. `setx` writes user/system-level environment configuration for future processes, not temporary per-command variables; careless use with `PATH` can cause unintended changes.

## 8. Cross-Shell Comparison Table

| Requirement | Bash / POSIX sh | PowerShell | cmd.exe |
| --- | --- | --- | --- |
| Set environment for one external command | `MODE=trial tool` or `env MODE=trial tool` | PowerShell 7.4+: `Start-Process -Environment @{MODE='trial'}` | Spawn child cmd, `set` value inside child before running command |
| Multiple variables for one command | `A=1 B=2 tool` | Hashtable `-Environment @{A='1'; B='2'}` on supported versions | Batch `setlocal`, multiple `set` commands |
| Group of commands in a dedicated environment | `( export MODE=trial; cmd1; cmd2 )` | New PowerShell process, or temporarily set and restore cleanly | `setlocal`/`endlocal` in batch |
| Remove a variable from child | `env -u NAME tool` when supported | Build child environment without that name, or temporarily delete and restore | Clear name in child cmd via `set "NAME="` |
| Start from an empty environment | `env -i ... tool` | Use process-creation API and manage the variable map | Requires tools/API to build environment; `setlocal` does not strip inherited variables |
| Read exit code | Save `$?` immediately after command | `$LASTEXITCODE` for direct native calls, or `.ExitCode` on process | `%ERRORLEVEL%` |
| Modifies parent's environment? | No for external programs invoked via temporary assignment/`env` | No if creating child environment; temporarily modified when mutating `$env:` and restoring | No if all assignments are inside a child cmd or isolated in batch |

Examples involving PowerShell and `cmd.exe` explicitly note versions and platforms to prevent misapplication. Do not copy PowerShell's `$env:NAME` syntax into Bash or `NAME=value command` into Windows `cmd.exe`.

## 9. Changing `PATH` for One Command and Its Effect on Program Resolution

`PATH` is a special environment variable because the shell uses it to locate executables when a user enters only a command name. When changing `PATH` for a command, we not only pass configuration to the application, we can also change **which program gets selected** in the child environment.

Bash example (does not run `git`, only checks which path would be found):

```bash
tool_dir="$HOME/tools/bin"
PATH="$tool_dir:$PATH" sh -c 'command -v git'
```

The child `sh` receives `PATH` with `tools/bin` prepended. `command -v git` checks how `git` resolves in the child shell. If the directory does not exist or `git` is not found, the check output may be empty with a non-zero exit code.

Equivalent syntax using `env`:

```bash
env PATH="$HOME/tools/bin:$PATH" sh -c 'command -v git'
```

Neither method updates the parent Bash's `PATH` persistently. Never put world-writable directories or an untrusted working directory at the front of `PATH`: an executable with the same name could be substituted unexpectedly.

On Unix-like systems, `PATH` entries are typically separated by `:`; on Windows by `;`. In PowerShell, you can retrieve the list separator via `[IO.Path]::PathSeparator`. When using `Start-Process -Environment` to set `PATH` on Windows, verify the child's actual `PATH` because that parameter handles `PATH` specially; when exact control is needed, use a process-creation API and verify on the target OS.

## 10. Commands in Docker, SSH, and CI May Receive Variables at Different Layers

### Docker: Docker CLI Environment Differs from Container Application Environment

These two expressions differ in where the variable is supplied:

```bash
APP_MODE=staging docker run --rm example-image:tag

docker run --rm --env APP_MODE=staging example-image:tag
```

The first line supplies `APP_MODE` only to the **Docker CLI process** on the calling machine. The second line instructs Docker to supply the variable to the **process inside the container**. `example-image:tag` is just an illustrative image name and does not need to exist on your machine to understand the syntax.

Whether Docker forwards certain settings or variables from the CLI to the container differently depends on flags, image, and runtime. Do not assume the client's environment automatically equals the container's environment.

### SSH: Client Environment Is Not Automatically Sent to the Server

```bash
LESSON_MODE=trial ssh server.example 'printf "%s\n" "$LESSON_MODE"'
```

The assignment at the start of the line supplies `LESSON_MODE` to the **local SSH client**. The SSH server **does not necessarily receive that variable**: variable-forwarding policy depends on client and server configuration. Furthermore, quoting determines whether `$LESSON_MODE` is evaluated in the local shell or the remote shell.

When specifying configuration for a remote command, use an environment mechanism permitted by the SSH/runner setup or construct a properly quoted remote command. Avoid interpolating untrusted data into shell command strings to prevent quoting bugs and command injection.

### CI: Each Step Can Be a New Process or Container

A CI runner may spawn a fresh shell for each step. Running `export` in one step does not necessarily make the variable visible in subsequent steps, because they do not share the same process or environment. To make a variable persist across a job, use the CI platform's official environment-configuration mechanism. When only one command needs a variable:

```bash
APP_MODE=test sh -c 'printf "MODE=%s\n" "$APP_MODE"'
```

The effect of `APP_MODE=test` is confined to that `sh` invocation and child processes launched by `sh` that inherit variables. This avoids depending on personal terminal settings.

## 11. Security Limits and Reliable Verification

Environment variables are a convenient configuration mechanism, **not an absolute secret vault**. Child programs can read supplied values; some diagnostic tools or process viewers, depending on OS and privileges, can expose that data.

- Do not write real secrets as `TOKEN=secret tool` or `env TOKEN=secret tool` in shared terminals: values can appear in command history, `env` arguments, or execution logs.
- Avoid printing all of `env` or `Get-ChildItem Env:` into CI logs because they may contain tokens, passwords, or sensitive data. Print only harmless test names/values.
- `env -i` only replaces the environment variable set; **it does not restrict filesystem, network, or execution privileges**. Isolating untrusted programs requires appropriate security mechanisms.
- Variables such as `PATH`, `HOME`, `LD_PRELOAD`, proxy settings, or runtime options can significantly alter process behavior. Pass only values from trusted sources.
- Commands wrapped with `sh -c`, `env`, `cmd /c`, or `Start-Process` must check the **exit code of the appropriate execution layer**; do not conclude success merely because stdout was produced.
- When a dedicated per-program environment is needed in PowerShell, prefer supplying it at process creation so there is no window where the parent PowerShell's environment is altered.

## 12. Diagnostic Workflow: "I Set the Variable, Yet the Program Doesn't See It"

1. **Identify the right shell:** Bash/POSIX `sh` uses `NAME=value command`, PowerShell uses `$env:NAME` and separate process-creation mechanisms, `cmd.exe` uses `set`.
2. **Identify the process receiving the variable:** which command is being launched—is there an intermediate child shell, Docker client, SSH client, or task runner?
3. **Check expansion timing:** which shell expands variables inside arguments? Is `sh -c` quoted so the child reads the variable itself?
4. **Check variable name and formatting:** wrong casing on Unix-like systems creates a different variable; spaces and quoting can pass the wrong value.
5. **Check dedicated environment mechanisms:** did `env -i` strip essential system variables? Does your PowerShell version support `Start-Process -Environment`?
6. **Check which program `PATH` resolves:** in Bash use `type -a name`, in PowerShell use `Get-Command name -All`. One name might resolve to a different program.
7. **Read stderr and the exit code:** successfully passing a variable does not mean the application understands or uses that exact variable name.
8. **Do not print secrets to test:** substitute non-sensitive dummy values or check only whether the variable exists.

## 13. Self-Verifying Practice

### Exercise A — Setting One Variable for Only One Command in Bash

```bash
(
  export LESSON_RUN_MODE=base
  LESSON_RUN_MODE=once sh -c 'printf "Child A: %s\n" "$LESSON_RUN_MODE"'
  sh -c 'printf "Child B: %s\n" "$LESSON_RUN_MODE"'
)
```

Explain why Child A prints `once` and Child B prints `base`. If you omit `export` on the first line, will Child B still receive `base`?

### Exercise B — Using `env -i` and Comparing Inherited Variables

```bash
env LESSON_COLOR=blue sh -c 'printf "Color=%s\n" "$LESSON_COLOR"'

env -i PATH="$PATH" HOME="$HOME" LESSON_COLOR=green \
  sh -c 'printf "Color=%s\n" "$LESSON_COLOR"'
```

Does either example modify `LESSON_COLOR` in the parent shell? Can `env -i` strip other variables that a real application might need? Why is `PATH` supplied again?

### Exercise C — Observing Early Expansion in Bash

```bash
(
  export LESSON_FLAG=old
  LESSON_FLAG=new sh -c 'printf "Child=%s\n" "$LESSON_FLAG"'
  LESSON_FLAG=new printf 'Parent passed argument=%s\n' "$LESSON_FLAG"
)
```

Why do both lines assign `LESSON_FLAG=new`, yet the first prints `new` and the second prints `old`? Identify which step expands the command's parameter.

### Exercise D — PowerShell 7.4+ on Windows

```powershell
Start-Process -FilePath 'cmd.exe' -ArgumentList '/d /c set LESSON_RUN_MODE' -Environment @{ LESSON_RUN_MODE = 'trial' } -NoNewWindow -Wait
[Environment]::GetEnvironmentVariable('LESSON_RUN_MODE', 'Process')
```

Why does `cmd.exe` receive `trial` while the variable in the parent PowerShell's environment does not change? On Windows PowerShell 5.1, describe how to use `try/finally` or `ProcessStartInfo`.

### Exercise E — Batch Files and Exit Codes

Save as `lesson-run.cmd` and run on Windows:

```bat
@echo off
setlocal
set "LESSON_FLAG=trial"
cmd /d /c "set LESSON_FLAG&exit /b 7"
set "child_rc=%ERRORLEVEL%"
endlocal & exit /b %child_rc%
```

Explain whether `LESSON_FLAG` is saved into the parent cmd and which exit code the batch script returns. Why must `%ERRORLEVEL%` be captured before `endlocal`?

**Target outcome:** learners know how to supply an environment for only **a single external program**, distinguish parent and child shell scopes, control quoting, `PATH`, and exit codes, and apply the right Bash, PowerShell, or `cmd.exe` syntax in automation scripts.
