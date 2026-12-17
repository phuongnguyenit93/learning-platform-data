# Shell Variables and Environment Variables

When working on the command line, we often write `PROJECT=demo`, `export PATH=...`, `$HOME`, `$env:PATH`, or `set NAME=value`. These syntaxes share the common purpose of **assigning a name to a value**, yet they do not operate within the same scope. A value that exists only in the current shell is not necessarily visible to a child program; conversely, a child program that receives an environment variable cannot automatically modify a variable of the parent shell.

This lesson belongs to the **Variables and Scope** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The focus is on distinguishing **shell variables** from **environment variables**, understanding how data is passed between processes, and applying the corresponding rules in Bash, PowerShell, and Windows Command Prompt. This knowledge connects directly to configuring `PATH`, file paths, quoting, scripts, pipelines, exit codes, and automation in terminals, IDEs, and CI.

## 1. Where do the two types of variables differ?

A **shell variable** is a name and value that the shell itself uses to store state or perform computations. **Environment variables** are name–value pairs belonging to a **process** environment, typically supplied to a new process when it is launched. A shell is both a program with internal variables and a process with an environment.

| Criterion | Shell variable | Environment variable |
| --- | --- | --- |
| Purpose | Stores data for the shell, functions, scripts, and control logic. | Configures a process and the programs launched by it. |
| Who can access it? | The shell that owns the variable and its scopes/contexts according to its own rules. | The process that owns the environment; a child process usually receives an initial environment provided by the parent. |
| Format | Depends on the shell: Bash has strings, arrays, and variable attributes; PowerShell has .NET objects. | Usually name–value strings per the OS interface; does not automatically carry PowerShell object structures. |
| Automatically passed to new programs? | **Not necessarily**; requires an export mechanism or injecting the variable into the child's environment. | **Usually yes**, unless the launcher filters or replaces the environment. |
| Does a child modifying it change the parent? | Not automatically. | Not automatically. |
| Persisted permanently after closing the terminal? | Not by default. | Not by default; depends on user/system configuration or where the process is initialized. |

You should not think of "environment variables" as a single system-wide shared store that updates instantaneously. **Every process has its own environment**. When creating a child process, the operating system and launching program usually provide the child with an initial set of values. Thereafter, the two processes can modify their respective values independently.

### Visualizing the parent–child relationship

```mermaid
flowchart TD
    A["Parent shell<br/>internal variable: COUNT=3<br/>environment: MODE=dev"] -->|"Launches, passes environment"| B["Child program<br/>MODE=dev"]
    A -->|"Launches, passes environment"| C["Child shell<br/>MODE=dev"]
    B -->|"Changes MODE=prod in child process"| D["MODE=prod in child"]
    D -.->|"Does not propagate back automatically"| A
```

In the diagram, `COUNT` is a private, unexported variable; `MODE` is placed into the environment. A child shell running as **a new program** does not automatically know all internal variables of the parent shell. However, in Bash, a *subshell* created by duplicating the shell context can see copies of unexported variables; distinguish this case from launching a new Bash instance with `bash -c`.

## 2. Bash: declaring shell variables and exporting environment variables

In Bash, basic assignment takes the form `NAME=value`, **with no spaces around `=`**:

```bash
project_name=demo
retry_count=3
printf 'Project: %s, retry count: %s\n' "$project_name" "$retry_count"
```

The two variables above are stored in the current Bash instance. If they are not marked for export, child programs launched through the standard environment mechanism **will not receive** them.

To export a variable into the environment of child programs, use `export`:

```bash
APP_MODE=development
export APP_MODE
printf 'Value in Bash: %s\n' "$APP_MODE"
printenv APP_MODE
```

You can write this concisely as `export APP_MODE=development`. In Bash, `export` marks a variable to be included in the environment of subsequently launched programs. It **does not create a new process** and does not make the variable shared across all terminals.

### Experiment demonstrating the difference

The entire example is wrapped in `( ... )` to avoid leaving test variables behind in the active shell:

```bash
(
  unset LESSON_SHELL_ONLY LESSON_ENV_SHARED

  LESSON_SHELL_ONLY='parent-bash-only'
  LESSON_ENV_SHARED='child-can-read'
  export LESSON_ENV_SHARED

  printf 'In parent Bash: %s\n' "$LESSON_SHELL_ONLY"
  bash -c 'printf "Child Bash: shell-only=[%s], exported=[%s]\n" "$LESSON_SHELL_ONLY" "$LESSON_ENV_SHARED"'
)
```

The value of `LESSON_SHELL_ONLY` in the child Bash is typically empty because it was not exported; `LESSON_ENV_SHARED` retains its value because the child Bash receives the environment when launched. This example proactively runs `unset` on both names inside the subshell before testing to avoid interference from any existing values.

**Do not confuse this with the following subshell:**

```bash
(
  lesson_local='copied-over'
  ( printf 'Nested subshell sees: %s\n' "$lesson_local" )
  bash -c 'printf "New Bash receives: [%s]\n" "$lesson_local"'
)
```

An unexported variable can appear inside a nested subshell because Bash creates the child context from the shell state. By contrast, a newly launched `bash -c` process receives the **exported environment**, not the entire internal variable table of the calling Bash instance.

### Inspecting variables and the export attribute

| Bash command | Effect |
| --- | --- |
| `printf '%s\n' "$NAME"` | Prints the variable's value in the current shell. |
| `declare -p NAME` | Displays the declaration and attributes of a Bash variable, if it exists. |
| `export -p` | Lists the names of variables currently marked for export and their values. |
| `printenv NAME` | Reads the value of the specified environment variable, if present. |
| `env` | Lists the environment that `env` received from the shell. |
| `unset NAME` | Removes the variable/name in the current shell and stops passing it to future child environments. |
| `export -n NAME` | In Bash, removes the export attribute while keeping the shell variable's value. |

Example of the export attribute:

```bash
(
  LESSON_FLAG='internal'
  declare -p LESSON_FLAG
  export LESSON_FLAG
  declare -p LESSON_FLAG
  export -n LESSON_FLAG
  declare -p LESSON_FLAG
)
```

`declare -p` shows the change in the variable's export attribute. `export -n` is Bash syntax; when writing POSIX `sh` scripts, you should not assume every shell supports the same set of options.

**Safety note:** `env`, `export -p`, and commands that list all variables can accidentally print tokens, passwords, or access keys. In CI logs and during remote troubleshooting, print only **the specific variable name you need to check** or verify its presence rather than printing secret values.

## 3. Process-level scope: children inherit, parents are not modified

Consider these operations in Bash:

| Operation | Current shell | Child program created afterward |
| --- | --- | --- |
| `NAME=value` | Has variable `NAME` in the shell. | Does not automatically receive `NAME` if unexported. |
| `export NAME=value` | Has the variable and the export attribute. | Usually receives `NAME=value`. |
| `NAME=value command` | Temporary assignment placed into the command's environment at that call site (for external commands). | `command` receives the new value; this change does not persist in the parent in the external-command case. |
| `env NAME=value command` | Does not modify variables in the parent shell. | `env` runs `command` with the specified name/value in its environment. |
| `unset NAME` | Removes the variable in the shell. | Children created **afterward** are not passed that name from the shell via the environment. |

Example of setting an environment **for a single external command only**:

```bash
(
  unset LESSON_TEMP_MODE
  LESSON_TEMP_MODE=once bash -c 'printf "Child: %s\n" "$LESSON_TEMP_MODE"'
  printf 'Parent after command: [%s]\n' "$LESSON_TEMP_MODE"
)
```

In this example, the name `LESSON_TEMP_MODE` does not persist in the calling shell. With POSIX *special builtins*, persistence rules for assignments may differ; here we use the external program `bash` to illustrate the consistent case.

Another way:

```bash
(
  unset LESSON_TEMP_MODE
  env LESSON_TEMP_MODE=once bash -c 'printf "Child: %s\n" "$LESSON_TEMP_MODE"'
  printf 'Parent after command: [%s]\n' "$LESSON_TEMP_MODE"
)
```

`env` is a program/utility used to adjust the environment when invoking a command. On many Unix-like systems, you can use `env -u NAME command` to remove a name from the child command's environment, though support depends on the `env` implementation.

### Why can't a child command modify the parent's variables?

A program can read the environment it receives and modify its own environment—for example, an application reads `APP_MODE` and resets `APP_MODE` internally. However, that change **does not propagate back** to the parent Bash shell.

```bash
(
  export LESSON_LEVEL=parent
  bash -c 'LESSON_LEVEL=child; export LESSON_LEVEL; printf "In child: %s\n" "$LESSON_LEVEL"'
  printf 'Back in parent: %s\n' "$LESSON_LEVEL"
)
```

Expected output: the child program prints `child`; the parent Bash still prints `parent`. To have an external program supply a value to the parent shell, you need an **explicit communication mechanism**: print to stdout for the shell to assign, write to a file and read it back, or use an IPC protocol. It cannot "export back" into the parent's environment simply by running `export` in the child.

Example of receiving a result via stdout:

```bash
result=$(bash -c 'printf "%s" computed-value')
printf 'Value received by parent shell: %s\n' "$result"
```

The parent Bash explicitly captures the string output by the child program and assigns it to its own variable. This is **command substitution**, not automatic environment synchronization; remember to quote `"$result"` when using values containing spaces or special characters.

## 4. Variable scope in Bash functions and when running scripts

Beyond process boundaries, a shell also has **variable scope** rules defined by the language. In Bash, assigning a variable inside a function **can modify the calling shell's variable by default**; use `local` to create a variable scoped locally to the function.

```bash
(
  lesson_count=1

  change_global() {
    lesson_count=2
  }

  change_local() {
    local lesson_count=99
    printf 'Inside local function: %s\n' "$lesson_count"
  }

  change_global
  printf 'After change_global: %s\n' "$lesson_count"

  change_local
  printf 'After change_local: %s\n' "$lesson_count"
)
```

The value after `change_global` is `2`; `change_local` prints `99`, yet after the function finishes, the outer `lesson_count` remains `2`. Bash uses *dynamic scoping* for `local` variables; if nested functions access the same variable name, you must carefully consider where the variable is defined.

### Running a script vs. loading a script into the current shell

| How it is run in Bash | Process/context | Do variable changes return to the calling shell? |
| --- | --- | --- |
| `bash script.sh` | A new Bash process is launched. | No, even if the script runs `export`; that affects the child process's environment. |
| `./script.sh` with an appropriate shebang | Usually runs an external program/script. | Not automatically. |
| `source ./script.sh` or `. ./script.sh` | Runs the script's commands in the current shell context. | Can modify variables, functions, and directories, depending on the script's contents. |
| `( NAME=value; ... )` | A subshell isolated from the calling Bash state. | Changes do not propagate back to the parent. |
| `{ NAME=value; ...; }` | Command grouping in the current shell under normal conditions. | Can modify shell state. |

`source` is useful when you need to load a set of variables/functions into the current session. However, `source` **executes shell code**, rather than merely reading key–value pairs; never source an untrusted file.

Commands in a pipeline can also run in child processes/subshells. Bash example:

```bash
(
  count=0
  printf 'one\n' | while IFS= read -r line; do
    count=1
  done
  printf 'Count outside pipeline: %s\n' "$count"
)
```

Under Bash's default configuration, the `while` loop in a pipeline typically runs in a subshell, so `count` outside remains `0`. Exceptions depend on *job control* and the `lastpipe` option. This is a common pitfall where a variable appears to be "assigned inside a loop" yet does not retain its value after the pipeline.

## 5. PowerShell: language variables and environment variables are two namespaces

PowerShell has a different syntax and scoping model from Bash. In PowerShell:

- `$mode` is a **PowerShell variable**. Its value can be a string, number, array, or .NET object; this variable **does not automatically become an environment variable** for native programs.
- `$env:MODE` accesses an **environment variable** of the PowerShell process via the `Env:` provider.
- `$HOME`, `$PWD`, and `$PID` are **PowerShell automatic variables**; they are not synonymous with `$env:HOME`, `$env:PWD`, or `$env:PID`.
- `$global:name`, `$script:name`, and `$local:name` specify PowerShell variable scopes. They do not imply automatic export to child processes.

Example:

```powershell
$project = 'demo'                 # PowerShell variable
$env:LESSON_PROJECT = 'demo'      # Process environment variable
Write-Output $project
Write-Output $env:LESSON_PROJECT
Get-Variable project
Get-Item Env:LESSON_PROJECT
Remove-Item Env:LESSON_PROJECT
```

`Remove-Item Env:LESSON_PROJECT` deletes the environment entry from the current process; it **does not delete** the PowerShell variable `$project`. For practice examples, choose custom names not used by other applications.

### Inspecting namespaces in PowerShell

| Syntax/command | Meaning |
| --- | --- |
| `$name` | Reads a PowerShell variable in the applicable scope. |
| `Get-Variable name` | Inspects a PowerShell variable and its metadata. |
| `Remove-Variable name` | Deletes a PowerShell variable in the applicable scope. |
| `$env:NAME` | Reads/writes a process environment variable. |
| `Get-Item Env:NAME` | Inspects a specific environment variable. |
| `Get-ChildItem Env:` | Lists environment variables; be careful with sensitive information. |
| `Remove-Item Env:NAME` | Deletes an environment variable in the PowerShell process. |
| `[Environment]::GetEnvironmentVariable('NAME', 'Process')` | Reads a process-scoped environment variable using .NET. |

On **Windows**, environment variable names are generally treated as case-insensitive; on **Linux/macOS**, they are typically case-sensitive. Therefore, `$env:Path` and `$env:PATH` may be equivalent on Windows, but you should not assume equivalence on Unix-like systems.

### Does a child program receive `$project`?

In PowerShell on Windows, you can use an example that restores the original environment value to observe this behavior:

```powershell
$project = 'only-powershell-variable'
$prior = [Environment]::GetEnvironmentVariable('LESSON_SHARED_MODE', 'Process')

try {
    $env:LESSON_SHARED_MODE = 'visible-to-child'
    cmd.exe /c 'set LESSON_SHARED_MODE'
    Write-Output "PowerShell variable: $project"
}
finally {
    [Environment]::SetEnvironmentVariable('LESSON_SHARED_MODE', $prior, 'Process')
}
```

`cmd.exe` is an external program and can read `LESSON_SHARED_MODE` set by PowerShell in the environment. The variable `$project` remains a PowerShell variable; it is not sent to `cmd.exe` that way. The `finally` block restores the previous environment value even if an error occurs. The `cmd.exe` example should be run on Windows; on Linux/macOS, you can use an external program such as `printenv LESSON_SHARED_MODE` if installed.

### PowerShell variable scope and functions

PowerShell creates a new scope for many function and script invocations. We can illustrate this:

```powershell
$lessonValue = 'outside-function'

function Invoke-LessonScope {
    $lessonValue = 'inside-function'
    "Inside function: $lessonValue"
}

Invoke-LessonScope
"Outside function: $lessonValue"
Remove-Item Function:Invoke-LessonScope
```

In a normal function call, assigning `$lessonValue` creates/updates the variable in the function scope; after the function finishes, the value in the calling scope remains `outside-function`. If you intentionally want to modify a variable in a higher scope, PowerShell provides syntax such as `$script:lessonValue` or `$global:lessonValue`, though using global variables should be controlled because it affects other commands in the session.

**Special note:** running a file `.\demo.ps1` in PowerShell typically executes in the **same PowerShell process** but in its own *script scope*. Use **dot-sourcing** `. .\demo.ps1` (dot, space, path) to run in the calling scope if you intentionally want the script's definitions/variables to affect the caller. Do not confuse *script scope* with a child process.

### PowerShell and Process/User/Machine environment scopes

On Windows, .NET can read or write environment variables at the `Process`, `User`, or `Machine` scope. For example:

```powershell
[Environment]::GetEnvironmentVariable('PATH', 'Process')
[Environment]::GetEnvironmentVariable('PATH', 'User')
[Environment]::GetEnvironmentVariable('PATH', 'Machine')
```

These values are not necessarily identical: the process environment was formed when the process started and may have been modified further. The `User` and `Machine` scopes use Windows environment configuration storage; on Linux/macOS, environment management and persistence work differently, and these three tiers do not apply identically.

You should not call methods that write to the `User` or `Machine` scope merely to test lesson examples, because doing so can affect future sessions or other applications.

## 6. Windows Command Prompt: `set` and `setx`

In **`cmd.exe`**, most variables are accessed with `%NAME%` syntax; the `set` command sets an environment variable for the **current cmd process** and any child programs created afterward:

```bat
set "LESSON_MODE=development"
echo %LESSON_MODE%
cmd /c set LESSON_MODE
set "LESSON_MODE="
```

`set "NAME=value"` is a style that helps avoid trailing spaces outside the value. The command `cmd /c set LESSON_MODE` spawns a child `cmd.exe` to print the inherited environment variable. The final command removes `LESSON_MODE` from the current cmd environment. If that name already held an important value beforehand, save and restore it following proper batch rules instead of deleting it.

In batch files, `setlocal` and `endlocal` let you isolate environment changes within the batch file scope:

```bat
@echo off
setlocal
set "LESSON_BUILD_MODE=temporary"
echo In batch: %LESSON_BUILD_MODE%
endlocal
```

After `endlocal`, environment changes made within the `setlocal` scope are reverted. Even without an explicit `endlocal`, batch files still restore automatically upon exit under normal circumstances. This rule differs from Bash's `local` and PowerShell's scopes.

The **`setx`** command on Windows stores environment variables in the user or system configuration so **future processes** can receive the new value. It **does not automatically update the environment of the current cmd/PowerShell window**. Do not use `setx` casually on `PATH`: writing the expanded value can destroy dynamic variable references or cause unintended changes in subsequent sessions.

### Common syntax comparison table

| Need | Bash | PowerShell | `cmd.exe` |
| --- | --- | --- | --- |
| Create a shell-only variable | `name=value` | `$name = 'value'` | `set` variables are cmd environment variables. |
| Set an environment variable | `export NAME=value` | `$env:NAME = 'value'` | `set "NAME=value"` |
| Read a shell variable | `printf '%s\n' "$name"` | `$name` | No separate shell variable namespace equivalent to Bash. |
| Read an environment variable | `printf '%s\n' "$NAME"` / `printenv NAME` | `$env:NAME` | `echo %NAME%` |
| Delete a variable | `unset NAME` | `Remove-Item Env:NAME` or `Remove-Variable name` depending on kind | `set "NAME="` |
| Pass to a single command only | `NAME=value command` or `env NAME=value command` | Set environment via `Start-Process`/API or set temporarily and restore | `setlocal` and `endlocal` in batch |
| How to isolate changes | Subshell `( ... )` or separate process. | Variable scopes in functions/scripts; environment must be saved and restored or run in a new process. | `setlocal`/`endlocal`. |

Every command in the table must be executed in the **right shell**; PowerShell's `$env:NAME` notation does not read an environment variable in Bash.

## 7. Environment variables and `PATH`

`PATH` is a classic example of an environment variable: shells and programs use it when searching for executables. Changing `PATH` in a session can affect **which command is selected when typing a bare name**, and child processes created afterward usually inherit the new `PATH`.

On Unix-like systems, directories in `PATH` are separated by **`:`**. On Windows, the separator is usually **`;`**. An incorrect modification can cause existing commands not to be found, or inadvertently prioritize another executable with the same name.

Bash example that **only prints the intended value** without modifying the variable:

```bash
tool_dir="$HOME/bin"
printf 'PATH if directory is prepended: %s:%s\n' "$tool_dir" "$PATH"
```

If you actually need to apply it to the Bash session:

```bash
export PATH="$HOME/bin:$PATH"
```

This command prepends `$HOME/bin` to the executable search list for the current session and its child processes. Do this only when the directory is trusted and the path has a clear reason; placing a directory writable by untrusted sources at the front of `PATH` can cause the wrong executable to run.

PowerShell example to **display** an intended `PATH` value in a platform-aware manner:

```powershell
$toolDir = Join-Path $HOME 'bin'
$separator = [IO.Path]::PathSeparator
"Intended PATH: $toolDir$separator$env:PATH"
```

`[IO.Path]::PathSeparator` retrieves the path list separator appropriate for the platform running PowerShell. To update `PATH` for the current process, assign `$env:PATH = ...` after verifying carefully; other open sessions will not automatically pick up the change.

## 8. Variable lifetime and persistent configuration

A variable assigned in a terminal usually remains active only within **that shell process** and the child processes it launches. Closing the terminal, logging in again, or running another CI job can create a shell with a fresh environment.

Distinguish three layers:

1. **Current-process values:** e.g., `export API_BASE_URL=...` in Bash, `$env:API_BASE_URL=...` in PowerShell, `set ...` in cmd.
2. **Process initialization source:** the terminal, IDE, service manager, parent shell, SSH server, container runtime, or CI runner determines most of the initial environment.
3. **Configuration loaded when creating a new session:** shell startup files such as `~/.bashrc` and applicable profiles, user/system config files, container/job environment settings, or Windows configuration.

In Bash, which configuration file is read depends on the shell type: *interactive/login/non-login*. `~/.bashrc` is typically for interactive non-login Bash shells, though actual environments and startup scripts can vary. A change in `~/.bashrc` does not automatically appear in a CI process that does not load that file.

For PowerShell, a profile such as `$PROFILE` can run commands to set variables when a new session starts, unless the launch mode skips profiles (such as `-NoProfile`). The environment variables of that process still remain independent of windows launched earlier.

### `.env` files are not magic

Many applications use `.env` files for configuration. **Bash, PowerShell, and the operating system do not automatically read every file named `.env`**. The application or tool must actively load the file according to its syntax.

Do not assume you can run `source .env` in Bash to read any `.env` file: `source` executes **shell code**, whereas `.env` formats in frameworks may differ from Bash and may contain untrusted data. Use the configuration loader appropriate for the application.

## 9. Quoting, data types, and common mistakes

### Variables in Bash are generally used as strings

Bash has arrays and integer attributes, but most regular environment variables are **strings**. Do not assume a child program receives an array or object as it exists in the parent process.

```bash
message='hello world'
printf 'Single argument: [%s]\n' "$message"
printf 'Literal symbol: %s\n' '$message'
```

In Bash, `"$message"` expands the variable inside double quotes and keeps the value as a single argument. Single quotes `'$message'` preserve the literal dollar sign. If you use an unquoted `$message` in an argument position, Bash can perform unexpected **word splitting** and pathname expansion.

Bash assignment syntax also differs from PowerShell:

```bash
TEAM_NAME='platform'
export TEAM_NAME
printf '%s\n' "$TEAM_NAME"
```

`TEAM_NAME = platform` with spaces around `=` is interpreted by Bash as a request to run a command named `TEAM_NAME` with arguments, not as a valid variable assignment.

### PowerShell stores objects and interpolates strings

```powershell
$count = 3
$items = @('alpha', 'beta')
$mode = 'dev'
Write-Output "Mode: $mode"
Write-Output 'Mode: $mode'
```

`$count` is a number, `$items` is an array, and `$mode` is a string. Double quotes allow variable interpolation, whereas single quotes preserve literal text. When passing data to an **external program**, understand how PowerShell converts values into string arguments; .NET objects are not automatically passed intact through the environment.

For objects or complex expressions inside PowerShell strings, use `$($expression)`, such as `"Process: $($PID)"`. This rule is completely different from Bash's command substitution syntax `$(...)`.

### When a program does not see a variable

A common mistake:

```bash
API_MODE=dev
bash -c 'printf "API_MODE=[%s]\n" "$API_MODE"'
```

The child Bash usually prints empty because `API_MODE` was not exported. Fix according to your intent:

```bash
export API_MODE=dev
bash -c 'printf "API_MODE=[%s]\n" "$API_MODE"'
```

Another case: setting `$mode = 'dev'` in PowerShell and then running a native program that expects `MODE` from the environment. You must explicitly set `$env:MODE` or pass the official configuration argument to that program.

## 10. Safety and determinism in automation

Environment variables are convenient for configuration, but they have important limitations:

- **Do not treat environment variables as an absolute secret vault.** Child applications, diagnostic tools, and certain process inspection mechanisms can access them; commands that print the environment or verbose logs easily leak data. For secrets, prefer your platform's secret manager and grant least privilege.
- **Distinguish between a variable with an empty value and an unset variable.** A variable set to an empty string can behave differently from one that does not exist at all. APIs and shells may return different results on lookup.
- **Do not trust that every variable is valid.** `HOME`, `PATH`, `TMPDIR`, `TEMP`, `LANG`, or custom configuration variables can be modified, missing, or point to non-existent paths. Validate before using them to write or delete files.
- **Avoid overwriting variables used by others.** During experiments, use dedicated names and restore prior values or work inside a child process/subshell.
- **Be careful with `PATH` and identically named programs.** Putting an untrusted directory at the front of `PATH` creates the risk of running the wrong executable.
- **Do not rely on an interactive environment in CI.** CI often has its own user, home directory, working directory, and variable set; configuration must be declared explicitly in the job and its propagation scope verified.
- **Be careful with command lines containing secrets.** Source code, shell history, print commands, or CI logs can record sensitive values; never use real passwords in examples.

Example of safely checking a configuration variable in Bash **without printing its value**:

```bash
if [ -n "$SERVICE_ENDPOINT" ]; then
  printf 'SERVICE_ENDPOINT is configured and non-empty\n'
else
  printf 'SERVICE_ENDPOINT is unset or empty\n' >&2
fi
```

The check above does not distinguish "unset" from "set but empty". If you need to distinguish those two states in Bash, use the existence test `[[ -v SERVICE_ENDPOINT ]]` (supported by Bash) instead of checking only for a non-empty string.

## 11. Workflow for troubleshooting variable configuration issues

Suppose a script works in your local terminal, yet an application in CI reports that `APP_MODE` is missing. You can diagnose in order:

1. **Confirm the shell and process:** Is the script run by Bash, PowerShell, cmd, or another executor? Are the terminal where you type commands and the CI job in the same process/environment?
2. **Distinguish shell variables from environment variables:** In Bash use `declare -p APP_MODE` and `printenv APP_MODE`; in PowerShell use `Get-Variable` and `Get-Item Env:APP_MODE`, depending on the variable type.
3. **Identify where the variable is assigned:** Within the same process, in a sourced/dot-sourced script, or in a script run as a separate process? Was `export` used in Bash or `$env:` in PowerShell?
4. **Check launch ordering:** Was the variable assigned **before** or **after** spawning the child process? An already-running process does not receive subsequent changes from its parent via normal inheritance.
5. **Check quoting, case sensitivity, and value:** Does the variable name match, was it misquoted, or did it evaluate to an empty string? Note that Unix-like systems are case-sensitive.
6. **Check where configuration is loaded:** Does an interactive shell read a profile that CI skips? Does the tool actually read a `.env` file, or does it only accept variables from the environment?
7. **Verify without leaking secrets:** Check presence or test with dummy values; use output and exit codes to prove the program receives the configuration properly.

When the issue involves `PATH`, also verify which program actually resolves via `type -a name` in Bash or `Get-Command name -All` in PowerShell.

## 12. Hands-on exercises

### Exercise A — Shell variables and export in Bash

Run in Bash:

```bash
(
  unset LESSON_A LESSON_B
  LESSON_A='not-exported'
  export LESSON_B='exported'

  printf 'Parent A=%s; B=%s\n' "$LESSON_A" "$LESSON_B"
  bash -c 'printf "Child A=[%s], B=[%s]\n" "$LESSON_A" "$LESSON_B"'
)
```

Predict the two values the child Bash prints, then explain what changes if you add `export LESSON_A` before the `bash -c` call.

### Exercise B — Function scope and subshells in Bash

```bash
(
  counter=1
  increase() { counter=2; }
  increase
  printf 'After function: %s\n' "$counter"

  ( counter=3; printf 'In subshell: %s\n' "$counter" )
  printf 'After subshell: %s\n' "$counter"
)
```

Question: why can an assignment inside a function change `counter` in the current shell, whereas an assignment inside a subshell does not propagate back? Try adding `local counter=10` in a new function to observe the scope boundary.

### Exercise C — PowerShell: two different kinds of variables

```powershell
$lessonMode = 'internal'
$prior = [Environment]::GetEnvironmentVariable('LESSON_MODE', 'Process')

try {
    $env:LESSON_MODE = 'visible-child'
    Get-Variable lessonMode
    Get-Item Env:LESSON_MODE
    cmd.exe /c 'set LESSON_MODE'
}
finally {
    [Environment]::SetEnvironmentVariable('LESSON_MODE', $prior, 'Process')
}
```

This example is for PowerShell on Windows. Identify which variable is a PowerShell variable and which is passed to `cmd.exe`; explain why `$lessonMode` does not automatically become an environment variable.

### Exercise D — CMD and variable lifetime

Save the following snippet as batch file `lesson-env.cmd`, then run it from Command Prompt. `setlocal` and `endlocal` apply within batch files:

```bat
@echo off
setlocal
set "LESSON_FLAG=inside"
echo %LESSON_FLAG%
cmd /c set LESSON_FLAG
endlocal
```

Explain the role of `setlocal`/`endlocal` and spawning the child `cmd.exe`. If you need to verify after `endlocal`, run `set LESSON_FLAG`; if the variable existed beforehand, the original value may be restored.

### Exercise E — CI scenario

A CI runner executes:

```bash
API_ENDPOINT=https://example.invalid
bash -c 'printf "Endpoint=[%s]\n" "$API_ENDPOINT"'
```

The output is `Endpoint=[]`. Answer:

1. Why does the variable appear in the calling shell but not in the child Bash?
2. How should you fix it if only `bash -c` should receive the value, and how if all subsequent child processes should receive it?
3. If you replace the child Bash command with a Java/Python application, does the variable-passing mechanism differ in principle?
4. Should you print all environment variables to the CI log to find the root cause? Why or why not?

After this lesson, you should be able to state accurately **whether a variable belongs to shell scope or process environment**, **when a variable enters a child environment**, and **which processes are affected by an assignment or deletion**. That is the foundation for writing testable Bash/PowerShell scripts, configuring `PATH` properly, and troubleshooting configuration errors during automation.
