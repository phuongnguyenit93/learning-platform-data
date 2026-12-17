# Special Variables and Automatic Shell Variables

## 1. Why understand variables automatically provided by the shell?

Not every value in a session is assigned by the user via ordinary commands. The shell automatically provides **special parameters**, **internal variables**, and **automatic variables** to represent the result of the most recently executed command, script arguments, process identity, current directory, source file location, or the object flowing through a pipeline.

For example, the following two Bash statements look similar in purpose yet can print different results:

```bash
false
printf 'Exit code of false: %s\n' "$?"
printf 'Current exit code: %s\n' "$?"
```

The `false` command returns a non-zero status; the first `printf` line expands `$?` before executing and prints that status. However, after that `printf` succeeds, `$?` typically resets to `0`. If you read the variable too late, you are inspecting **a different command**, not the original failure.

This lesson sits in the **Variables and Scope** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Mastering automatic variables ties directly into mastering shells, paths, quoting, environment variables, pipelines, exit codes, scripts, and processes in Bash and PowerShell to build safe, testable automation.

After this lesson, you can:

- Distinguish user-created variables, environment variables, Bash **special parameters**, and PowerShell **automatic variables**.
- Correctly use variables for checking execution status, receiving parameters, and working with pipelines.
- Explain the differences between Bash's `$?`, `$PIPESTATUS`, `$!`, `$$` and PowerShell's `$?`, `$LASTEXITCODE`, `$PSItem`, `$PID`.
- Determine a script's path rather than relying on the caller's working directory.
- Recognize values valid only at a specific moment or scope, and avoid overwriting them or leaking sensitive information while debugging.

## 2. Categorize before memorizing variable names

| Group | Who provides it? | Bash example | PowerShell example |
|---|---|---|---|
| User variable | Created by script or user | `project='demo'` | `$project = 'demo'` |
| Environment variable | Process environment, inheritable by child processes | `export APP_MODE=dev`, `$PATH` | `$env:APP_MODE = 'dev'`, `$env:Path` |
| Special parameter | Maintained by shell; many cannot be assigned like normal variables | `$?`, `$#`, `$@`, `$$`, `$!` | No completely equivalent symbol set |
| Internal/dynamic variable | Maintained by Bash per execution context | `BASHPID`, `PIPESTATUS`, `LINENO`, `BASH_SOURCE` | No identical names/mechanisms |
| Automatic variable | Allocated and updated automatically by PowerShell per context | This official term is not applied to all Bash parameters | `$?`, `$LASTEXITCODE`, `$PSItem`, `$PID`, `$PSScriptRoot` |
| Preference/setting variable | Used by shell to control behavior | `SHELLOPTS`, `IFS`, or `set` options | `$ErrorActionPreference`, `$VerbosePreference` |

Do not think that an environment variable like `PATH` and a special variable like `$?` are the same kind of thing. Environment variables are **process** data that can be passed to child processes; status values like `$?` belong to the **shell's execution logic** and change as the shell runs commands.

```mermaid
flowchart TD
  A["Running shell"] --> B["Reads command / script / pipeline"]
  B --> C["Executes and receives result"]
  C --> D["Updates automatic state"]
  D --> E["Script reads special variable / parameter"]
  E --> F{"Read immediately, in right scope?"}
  F -->|"Yes"| G["Usable to decide next step"]
  F -->|"No"| H["Value may have changed or no longer be valid"]
```

Distinguish **which values are available**, **when they update**, and **which scope is allowed to read them**. Some variables persist for the whole session; others depend on a command, function, pipeline, or error-handling block.

## 3. Bash: important special parameters

Bash defines *special parameters* with shell-specified meanings. In Markdown examples, strings starting with `$` below are syntax expanded by Bash when the command runs.

| Symbol | Meaning | Use case |
|---|---|---|
| `$?` | Exit status of the most recently completed foreground pipeline | Checking command success/failure |
| `$#` | Count of positional parameters in the current script/function | Validating argument count |
| `$1`, `$2` … | 1st, 2nd, ... positional parameter | Reading CLI values |
| `$@` | All positional parameters; `"$@"` preserves each argument separately | Forwarding arguments accurately |
| `$*` | All positional parameters; `"$*"` joins them into a single string | Intentional joining cases |
| `$0` | Name used to invoke the shell or script, depending on how it is run | Invocation info |
| `$$` | PID of the initial Bash shell in the current context | Process diagnostics |
| `$!` | PID of the most recently started asynchronous job from the shell | `wait`ing on a background job |
| `$-` | Single-character option flags currently enabled in Bash | Checking shell mode |
| `$_` | Context-dependent value, often related to the last argument | Advanced diagnostics; do not rely on it in sensitive logic |

Names in other groups—such as `BASHPID`, `PIPESTATUS`, and `BASH_SOURCE`—are also maintained by Bash, yet **are not the same category as special symbols like `$?`/`$@`**. This distinction matters when discussing assignment, scope, and portability to other shells.

## 4. Bash: `$?` and when to capture the exit code

In Bash, `$?` stores the status of the **most recently finished foreground pipeline**. Convention: `0` indicates success, while non-zero values have program-specific meanings. Bash also uses codes like `127` for "command not found" and `126` for found-but-not-executable; do not apply those codes as rules for every program.

```bash
grep -q 'does-not-exist' /dev/null
grep_status=$?
printf 'grep status: %s\n' "$grep_status"
```

`grep -q` typically returns `1` when no pattern matches, and may return other error codes when a file cannot be read or executed. The snippet above **saves the status immediately after the command being checked**. If you insert a command such as `echo`, `printf`, or `test` before the assignment line, `$?` will reflect the new command.

A more maintainable pattern is checking immediately with a conditional statement:

```bash
if grep -q 'ERROR' ./application.log; then
  printf 'Found line(s) containing ERROR\n'
else
  result=$?
  if (( result == 1 )); then
    printf 'No matching lines\n'
  else
    printf 'grep failed with code %s\n' "$result" >&2
  fi
fi
```

The example assumes `application.log` exists in the working directory. In the `else` branch, `$?` reflects the `grep` condition just tested. This distinguishes "no match found" from an execution error.

**One pitfall:** in Bash, `set -e` has context-dependent exceptions (`if`, `while`, `&&`, `||`, and pipelines), so do not use it as a substitute for intentional result checking. In production scripts, define which cases are business errors requiring a halt versus valid outcomes such as `grep` finding no matches.

## 5. Bash: pipelines and the `PIPESTATUS` array

When running:

```bash
printf 'a\nb\n' | grep z | wc -l
```

`grep` finds no matching line and typically exits with `1`; `wc` can still succeed and print `0`. By default, Bash sets the pipeline's `$?` to **the status of the last command**. Consequently, checking only `$?` can miss failures in earlier stages.

Bash provides the `PIPESTATUS` array containing the exit statuses of each stage in the **most recently executed** foreground pipeline:

```bash
printf 'a\nb\n' | grep z | wc -l
statuses=("${PIPESTATUS[@]}")
printf 'printf=%s grep=%s wc=%s\n' "${statuses[0]}" "${statuses[1]}" "${statuses[2]}"
```

When saving the array via `statuses=(...)`, Bash expands `PIPESTATUS` **before the assignment completes**, capturing the prior pipeline's statuses. However, that assignment and any subsequent commands also update `PIPESTATUS`. Therefore, **snapshot the array immediately after the pipeline**, before performing any other shell operation.

If you only need an overall conclusion about whether any stage failed, Bash supports the `pipefail` option:

```bash
(
  set -o pipefail
  false | true
  pipeline_status=$?
  printf 'Pipeline status: %s\n' "$pipeline_status"
)
```

The snippet uses a **subshell** `(...)` so it does not change options in the parent shell. With `pipefail`, a pipeline's status is that of the **rightmost command with a non-zero exit status**, or `0` if all succeed. Do not assume `/bin/sh` on every platform supports `PIPESTATUS` or `pipefail`; they belong to Bash or shells with matching features.

## 6. Bash: positional parameters `$0`, `$#`, `$1`, `$@`, and `$*`

When executing a script, Bash supplies positional parameters:

```bash
# Example contents of a script file argument-demo.sh
printf 'Script invocation name: %s\n' "$0"
printf 'Argument count: %s\n' "$#"
printf 'First argument: <%s>\n' "${1-<none>}"

for arg in "$@"; do
  printf 'Argument: <%s>\n' "$arg"
done
```

If invoked as:

```bash
bash ./argument-demo.sh 'december report.txt' '-draft'
```

the script receives **two arguments**; the spaces inside the filename are preserved thanks to quoting at the call site and `"$@"` in the loop.

### Why does `"$@"` differ from `"$*"`?

This is one of the most important distinctions in scripting:

```bash
# Run inside a file/function that currently has positional parameters
printf '<%s>\n' "$@"    # each parameter becomes a separate argument
printf '<%s>\n' "$*"    # all parameters joined into a single argument
```

Inside double quotes, `"$@"` preserves the boundary of each parameter (producing zero arguments when none are present); `"$*"` joins them into a single string using the first character of `IFS` as the separator if set. Without quotes, parameter expansion is subject to word splitting and glob expansion in Bash.

When forwarding parameters from a wrapper script to another program, a common idiom is:

```bash
# The wrapper can receive filenames containing spaces and a leading -.
target_program -- "$@"
```

Use `--` only when **target_program supports the end-of-options convention**; it protects filenames starting with `-` from the target program's option parser. `"$@"` preserves each individual argument. These are two separate processing layers.

### Function parameters and `shift`

Bash also gives positional parameters to functions. While a function runs, `$1` and `$#` refer to **the function's arguments**; when the function returns, the caller's parameters remain intact in their scope.

```bash
show_args() {
  printf 'Argument count: %s\n' "$#"
  for item in "$@"; do
    printf ' - <%s>\n' "$item"
  done
}

show_args 'a b' '-c'
unset -f show_args
```

The `shift` command removes the first positional parameter and shifts the remaining ones left in the current scope. It is frequently used in CLI argument-parsing loops, though you must check `$#` before accessing or shifting; under `set -u`, accessing a non-existent parameter can raise an error.

## 7. Bash: shell PID, subshells, background jobs, and `wait`

Process-related values are easy to confuse:

| Symbol | Value | Notes |
|---|---|---|
| `$$` | PID of the initial Bash shell | Inside a `(...)` subshell, may still hold the parent Bash PID |
| `BASHPID` | PID of the executing Bash process | Can differ from `$$` inside a subshell |
| `PPID` | Parent PID stored/observed by Bash per its mechanism | Do not rely on it as an immutable check if the parent process changes |
| `$!` | PID of the most recent asynchronous job launched by the shell | Read immediately after `&`, then use `wait` |
| `$?` | Status of the most recently completed command/pipeline | After `wait`, reflects the status of the awaited operation |

Example observing the difference between shell and subshell:

```bash
printf 'Initial shell: $$=%s, BASHPID=%s\n' "$$" "$BASHPID"
(
  printf 'In subshell: $$=%s, BASHPID=%s\n' "$$" "$BASHPID"
)
```

In Bash, `$$` usually stays unchanged inside a `(...)` subshell, whereas `BASHPID` reflects the child Bash's PID. Actual PID numbers vary per run and are not fixed.

Example tracking a background job:

```bash
bash -c 'exit 7' &
job_pid=$!
wait "$job_pid"
job_status=$?
printf 'Job PID=%s, exit=%s\n' "$job_pid" "$job_status"
```

`$!` is saved immediately after background launch; `wait` waits for that job and returns its exit status if retrievable. Background pipelines have specific PID/job and wait-code rules; when managing multiple jobs, record each specific PID and check each `wait`'s exit status rather than relying on `$!` after starting other jobs.

## 8. Bash: other useful internal variables

| Variable | Meaning | How to use |
|---|---|---|
| `PWD` | Current logical working directory maintained by the shell | `printf '%s\n' "$PWD"` |
| `OLDPWD` | Directory prior to the most recent `cd` per shell tracking | `cd -` when returning |
| `IFS` | Field separator characters in expansions and read operations | Use carefully; changing it affects data parsing |
| `RANDOM` | Pseudorandom integer provided by Bash | Simple experiments; never for secrets or security tokens |
| `SECONDS` | Seconds elapsed since shell start or since last reassigned | Coarse timing |
| `LINENO` | Current line number in the Bash context | Helps in error reporting |
| `BASH_VERSION` | Bash version string | Checking Bash-specific features |
| `BASH_VERSINFO` | Bash version info array | Comparing feature support |
| `REPLY` | Default variable for operations like `read` without a variable name | Capturing user input |
| `BASH_SOURCE` | Array of source files across active Bash call frames | Locating file/function origin |
| `FUNCNAME` | Array of function names in the call stack | Call-stack debugging |
| `BASH_LINENO` | Array of corresponding line numbers in the call stack | Reporting call sites |
| `SHELLOPTS`, `BASHOPTS` | Shell option sets maintained by Bash | Inspecting configuration; do not overwrite arbitrarily |

`PWD` can represent a logical path with symlinks; if you need the physical path, use `pwd -P`. `IFS` affects both field splitting and how `"$*"` joins parameters; do not mutate `IFS` globally just to parse one line when a local solution exists.

Example reading input into `REPLY`:

```bash
printf 'Enter a line (spaces allowed): '
IFS= read -r
printf 'Entered: <%s>\n' "$REPLY"
```

`IFS= read -r` preserves leading/trailing whitespace instead of letting `read` trim via `IFS`; `-r` prevents backslash escape interpretation. This is an interactive operation waiting for user input; run it only when actively practicing in a terminal.

Example using `SECONDS`:

```bash
start=$SECONDS
# Run the operation you want to measure here.
elapsed=$(( SECONDS - start ))
printf 'Estimated time: %s seconds\n' "$elapsed"
```

`SECONDS` has one-second resolution and can be reassigned; when high-precision timing or benchmarking is needed, use a dedicated tool rather than inferring precision from this variable.

## 9. Bash: script location with `BASH_SOURCE` and `$0`

A script often needs to open a config file sitting **next to the script file**, not next to whatever directory the terminal is currently in. `$0` is the shell/script name according to how it was invoked; for sourced scripts or functions, its meaning may not point to the running file. In Bash, `BASH_SOURCE` helps identify the source file in the current context.

Example inside a Bash script:

```bash
script_source=${BASH_SOURCE[0]}
script_dir="$(cd -- "$(dirname -- "$script_source")" && pwd -P)"
printf 'Script directory: %s\n' "$script_dir"
```

This is a common pattern when a file is executed directly or sourced. It still has limitations: relative paths, symlinks, sourced files, and filenames containing newlines may require dedicated handling; `pwd -P` resolves the real directory location yet does not automatically resolve a symlink on the script file itself. In security-sensitive systems, do not automatically treat a derived path as a trusted source.

Inside nested functions, `BASH_SOURCE`, `FUNCNAME`, and `BASH_LINENO` describe call stack frames; they can aid advanced logging, provided you read the right array indices for your context. Do not rely on them as a portable API across Bash, POSIX `sh`, and PowerShell.

## 10. PowerShell: important automatic variables

PowerShell uses the term **automatic variables** for variables created and updated by the shell per execution context. PowerShell variable names usually begin with `$`, yet their syntax, values, and scopes differ from Bash.

| PowerShell automatic variable | Role | Important notes |
|---|---|---|
| `$?` | Success/failure status of the last PowerShell command | Can change on the next command; not a numeric exit code |
| `$LASTEXITCODE` | Exit code of the last native program or relevant script execution | May retain an old value after a cmdlet; read at the right time |
| `$_` / `$PSItem` | Current object in pipelines, filters, `catch`, and certain contexts | Meaningful only inside the context supplying it |
| `$args` | Unbound arguments not matched to declared parameters in applicable scopes | Does not replace `$PSBoundParameters` |
| `$input` | Enumerator representing pipeline input to a script/function in applicable scopes | Can be exhausted; not a self-cloning array |
| `$PSBoundParameters` | Dictionary of parameters **explicitly** passed to a function/script | Default values are absent from the map if the caller omitted them |
| `$PID` | PID of the running PowerShell process | Analogous in purpose to checking Bash PID |
| `$PWD` | Current PowerShell location (`PathInfo` object) | Can differ from the process working directory in some hosts' API layers |
| `$HOME` | User's home directory according to PowerShell | Do not confuse with `$env:HOME` on all OSes |
| `$PSScriptRoot` | Directory containing the running script | Usually lacks the same meaning when typing commands interactively |
| `$PSCommandPath` | Full path of the running script | Useful for files next to the script |
| `$MyInvocation` | Metadata about how the command/script was invoked | Contains caller and invocation details |
| `$PSVersionTable` | PowerShell version and platform information | Checks behavioral differences across versions |
| `$Error` | Collection of recent PowerShell errors | May contain sensitive data; do not dump entirely to logs |
| `$Matches` | Capture groups from `-match`/`-notmatch` in applicable contexts | Do not infer from stale values if a subsequent match fails |
| `$true`, `$false`, `$null` | Built-in Boolean/null literals | Do not use as custom data variable names |

Other variables such as `$ErrorActionPreference`, `$VerbosePreference`, `$WarningPreference`, and `$DebugPreference` are **preference variables** controlling PowerShell behavior. They should not be conflated with automatic variables holding command status, even though PowerShell pre-populates their values.

## 11. PowerShell: `$?` differs from `$LASTEXITCODE`

In PowerShell, `$?` is the logical **success/failure** status of the most recent operation; `$LASTEXITCODE` is the numeric exit code of a native program or certain script execution contexts.

If `git` is installed, you can verify as follows:

```powershell
$gitCommand = Get-Command git -CommandType Application -ErrorAction SilentlyContinue
if ($null -ne $gitCommand) {
    & $gitCommand.Source --version
    $nativeSucceeded = $?
    $nativeExitCode = $LASTEXITCODE

    Write-Output "PowerShell success: $nativeSucceeded"
    Write-Output "Native exit code: $nativeExitCode"
}
else {
    Write-Output 'git was not found on this machine.'
}
```

Save `$?` and `$LASTEXITCODE` **immediately after the native program**. If you run another cmdlet before saving `$?`, you alter the status you intended to inspect. `$LASTEXITCODE` can still hold the previous native run's code after a cmdlet runs, so never read it to infer a cmdlet's status.

With PowerShell cmdlets, *non-terminating errors* and *terminating errors* obey different rules. When explicit error control is needed, use `-ErrorAction Stop` on supporting cmdlets with `try/catch`:

```powershell
try {
    Get-Item -LiteralPath './non-existent-file-007.txt' -ErrorAction Stop | Out-Null
    Write-Output 'File read successfully.'
}
catch {
    Write-Output "Could not read file: $($_.Exception.Message)"
}
```

`$_` inside `catch` is an `ErrorRecord` containing details of the error being handled. A non-zero exit code from a native executable does not always automatically turn into a PowerShell exception the way cmdlets do; inspect `$LASTEXITCODE` according to the program's interface and your PowerShell version's behavior.

## 12. PowerShell: pipeline objects with `$_` and `$PSItem`

Standard Bash pipelines pass byte streams, whereas PowerShell pipelines between cmdlets pass **.NET objects**. `$_` and its explicit alias `$PSItem` refer to **the current object** inside a script block receiving pipeline input.

```powershell
1, 2, 3 |
    Where-Object { $_ -gt 1 } |
    ForEach-Object { "Value: $($_ * 10)" }
```

Expected output:

```text
Value: 20
Value: 30
```

You can use the longer name for readability:

```powershell
Get-Process |
    Where-Object { $PSItem.CPU -gt 1 } |
    Select-Object -First 3 Name, CPU
```

Process lists and CPU values depend on the running machine; the command may return no rows if no process matches the condition. Crucially, `$PSItem` represents **the object currently flowing through the pipeline**, not a global variable that always preserves "the last object" for later reuse.

Inside `catch`, `$_` is an error record rather than an object from `Where-Object`. Always interpret it in **the context supplying its value**.

### `$input` in functions and scripts

`$input` provides access to pipeline input through an enumerator in applicable scopes. Example of a simple function collecting pipeline items:

```powershell
function Show-PipelineInput {
    foreach ($item in $input) {
        Write-Output "Received: $item"
    }
}

'a', 'b' | Show-PipelineInput
Remove-Item Function:Show-PipelineInput
```

Using `$input` after exhausting it may yield different results. For functions needing to process each object—especially advanced functions—the `begin { }`, `process { }`, `end { }` model and pipeline-bound parameters are usually clearer. Do not treat `$input` as an infinitely re-iterable array.

## 13. PowerShell: `$args` and `$PSBoundParameters`

PowerShell supports functions with named parameters. `$PSBoundParameters` is a dictionary containing **parameters that the caller actually passed**; `$args` holds unbound arguments not matched to declared parameters in applicable contexts.

```powershell
function Show-Mode {
    param([string]$Mode = 'normal')

    "Mode value: $Mode"
    "Caller passed Mode: $($PSBoundParameters.ContainsKey('Mode'))"
}

Show-Mode
Show-Mode -Mode 'debug'
Remove-Item Function:Show-Mode
```

On the first call, `$Mode` gets `normal` from its default value, yet `$PSBoundParameters.ContainsKey('Mode')` is `False`. On the second call, the value is `debug` and the result is `True`. Checking **whether a value exists** and checking **whether the user explicitly supplied the parameter** are two different questions.

You can observe `$args` with a function that declares no parameters:

```powershell
function Show-ExtraArguments {
    foreach ($argument in $args) {
        "Unbound argument: <$argument>"
    }
}

Show-ExtraArguments 'a b' '-c'
Remove-Item Function:Show-ExtraArguments
```

Advanced functions with `[CmdletBinding()]` normally enforce stricter parameter binding and reject unrecognized arguments. Do not use `$args` to replace explicit parameter declarations in reusable tools.

## 14. PowerShell: script location, PID, and version

A script often needs to locate companion data files even when invoked from a different directory. Inside a `.ps1` file, use `$PSScriptRoot` to point to the script's directory; `$PSCommandPath` gives the full path of the script itself in the appropriate execution context.

```powershell
# Example inside scripts/run.ps1:
$configPath = Join-Path -Path $PSScriptRoot -ChildPath 'config.json'
Write-Output "Config path: $configPath"
Write-Output "Script path: $PSCommandPath"
```

If run directly at an interactive prompt, `$PSScriptRoot` and `$PSCommandPath` may be empty or lack the same meaning as when executing a script file. **Do not substitute `$PWD`** when you want files beside the script, because `$PWD` is the user's or host's current working location.

Checking PID and environment details:

```powershell
Write-Output "PowerShell PID: $PID"
Write-Output "Working location: $($PWD.Path)"
Write-Output "Home: $HOME"
$PSVersionTable.PSVersion.ToString()
```

`$PID` is the ID of the current PowerShell process; opening a child PowerShell gives it its own PID. `$PSVersionTable` helps verify the version, which is critical when native argument passing, error handling, or syntax differs between Windows PowerShell 5.1 and PowerShell 7+.

`$MyInvocation` contains metadata about how a command was called, invocation location, and related details; it is a useful debugging tool. However, properties such as the caller's script name versus the current script differ in meaning. When you only need the script file's path, `$PSCommandPath` and `$PSScriptRoot` express the intent more clearly.

## 15. PowerShell: `$Matches`, `$Error`, and preference variables

### `$Matches` is meaningful only when a match succeeds

```powershell
$text = 'report-42'
if ($text -match '^report-(\d+)$') {
    Write-Output "Number: $($Matches[1])"
}
```

When a `-match` expression on a scalar string succeeds, `$Matches` can contain capture groups. If a subsequent match **fails**, `$Matches` may retain data from the earlier match; never use it outside the branch confirming the current match succeeded. Against collection inputs, `-match` also behaves differently than against a scalar string.

### `$Error` is an error history, not a single message

`$Error` is a collection holding recent PowerShell error records, typically with the newest error at index 0. Its contents can depend on the host, version, and how scripts handle errors. You can inspect the type of the first record in a practice session:

```powershell
if ($Error.Count -gt 0) {
    $Error[0].GetType().FullName
}
```

Do not write the entire `$Error` collection to public logs: error records can contain paths, parameters, or sensitive data.

### Preference variables are not "exit codes"

`$ErrorActionPreference`, `$VerbosePreference`, and `$DebugPreference` affect how PowerShell handles and displays certain message streams. For example:

```powershell
Get-Variable -Name ErrorActionPreference, VerbosePreference
```

When you need to adjust behavior for a specific cmdlet, you can usually pass `-ErrorAction` or `-Verbose` directly on that call. Modifying preference variables has scope and side effects; avoid changing session-wide configuration just to test one command.

## 16. Scope, child processes, and differences from environment variables

Special variables and automatic variables belong to the **shell's execution environment**, not all of which are environment variables passed to child processes.

In Bash, test:

```bash
project='shell-only'
export APP_MODE='practice'

bash -c 'printf "APP_MODE=%s\n" "$APP_MODE"; printf "project=%s\n" "${project-<missing>}"'
```

The child Bash normally receives `APP_MODE` via the environment, whereas `project` was not exported and does not carry over automatically. At the same time, the child Bash has its **own `$?`, `$$`, `BASHPID`, and positional parameters for its own context**, rather than inheriting live "special variable objects" verbatim from the parent Bash.

In PowerShell:

```powershell
$project = 'shell-only'
$env:APP_MODE = 'practice'

# With PowerShell 7+ installed:
# pwsh -NoProfile -Command 'Write-Output $env:APP_MODE'
```

`$project` is a PowerShell variable in the current scope/session; `$env:APP_MODE` is a process environment variable, typically inherited by child processes. Changing `$env:...` inside the same PowerShell process can affect later commands even if executed inside a child scope; to preserve the original environment, restore the old value after testing.

Review the three concepts:

| Concept | Example | Automatically passed to child shell? |
|---|---|---|
| Regular shell variable | Bash `project`; PowerShell `$project` | Not automatically passed as an environment variable |
| Environment variable | Bash `export APP_MODE`; PowerShell `$env:APP_MODE` | Usually copied into the child process environment |
| Shell-maintained state | Bash `$?`, `PIPESTATUS`; PowerShell `$?`, `$PSItem` | Child shell creates/updates values per its own execution context |

Variables can share names yet differ in kind; for instance, `$HOME` in PowerShell is not always equivalent to `$env:HOME` on every platform. When writing cross-platform automation, identify which data belongs to **PowerShell** and which belongs to the **process environment**.

## 17. Practice patterns and troubleshooting

### Exercise A. Bash: checking multiple arguments and status

Paste the following into an interactive Bash shell; it creates a temporary function and removes it afterward:

```bash
inspect_args() {
  printf 'Argument count: %s\n' "$#"
  for value in "$@"; do
    printf 'Value: <%s>\n' "$value"
  done
}

inspect_args 'file with spaces.txt' '-report.txt'
unset -f inspect_args

false
last_status=$?
printf 'Saved exit code: %s\n' "$last_status"
```

**Expected:** the function prints 2 distinct arguments; `$last_status` captures `1` from `false`, even though the final `printf` succeeds.

### Exercise B. Bash: capturing pipeline status immediately

```bash
printf 'a\nb\n' | grep z | wc -l
snapshot=("${PIPESTATUS[@]}")
printf 'Codes: %s / %s / %s\n' "${snapshot[0]}" "${snapshot[1]}" "${snapshot[2]}"
```

**Common expected output:** the codes are `0 / 1 / 0`. If you insert `echo` before assigning `snapshot`, `PIPESTATUS` is overwritten and no longer reflects the three preceding stages.

### Exercise C. PowerShell: distinguishing the current object from final status

```powershell
10, 20, 30 | ForEach-Object {
    $doubled = $_ * 2
    "Value: $doubled"
}

$success = $?
Write-Output "Pipeline succeeded: $success"
```

**Expected:** prints `20`, `40`, `60`, then saves the pipeline's status. Do not use `$_` outside `ForEach-Object` assuming it still holds `30`.

### Exercise D. PowerShell: detecting whether a parameter was actually passed

```powershell
function Test-Provided {
    param([string]$Label = 'default')
    [pscustomobject]@{
        Value = $Label
        Explicit = $PSBoundParameters.ContainsKey('Label')
    }
}

Test-Provided
Test-Provided -Label 'manual'
Remove-Item Function:Test-Provided
```

**Expected:** first call has `Explicit = False`; second call has `Explicit = True`. This separates a **default value** from **caller intent**.

### Quick diagnostic table

| Symptom | Variable or concept to check | What to inspect |
|---|---|---|
| Bash script loses original exit code | `$?` | Save immediately after the command before running any other command |
| Pipeline fails mid-way yet reports success | `PIPESTATUS`, `pipefail` | Snapshot the array or enable the option intentionally |
| Spaces in filenames lost when forwarding | `"$@"` vs. `"$*"` | Use `"$@"` to preserve argument boundaries |
| Bash prints unexpected PID inside a subshell | `$$` and `BASHPID` | Distinguish the root Bash PID from the current subshell process |
| A background job is not awaited properly | `$!`, `wait` | Capture PID immediately and check `wait`'s return status |
| PowerShell checks wrong exit code for a cmdlet | `$?`, `$LASTEXITCODE` | Use exit codes for native tools; use PowerShell error handling for cmdlets |
| PowerShell cannot find a file next to the script | `$PWD`, `$PSScriptRoot` | Use the script's directory instead of the working directory |
| Function does not know which parameters caller passed | `$PSBoundParameters` | Check `ContainsKey` rather than inferring from default values |
| `$Matches` holds stale data vs. latest regex | `$Matches` | Read only after confirming the current match succeeded |
| Variable missing in child process | Shell vs. environment variable | Check `export` or `$env:...` |

## 18. Safe practices when using shell-provided variables

- **Read at the right moment.** Save `$?`, `PIPESTATUS`, and `$LASTEXITCODE` immediately after the relevant operation; any subsequent command can overwrite the data you wanted to inspect.
- **Preserve arguments.** In Bash, use `"$@"` to forward each parameter and quote filenames properly; in PowerShell, use named parameters and cmdlet parameter binding.
- **Do not carelessly overwrite system variables.** Some allow assignment yet alter shell behavior, while others are read-only or recomputed by the shell. Use dedicated names for application variables.
- **Do not log secrets.** Avoid dumping all environment variables, `$Error`, arguments, or enabling `set -x` when operations may involve passwords or tokens.
- **Understand scope.** Local function variables, process environment variables, and shell automatic state have different lifetimes. Never assume a child command modifies the parent shell's values backward.
- **Check shell and version.** Bash has `PIPESTATUS` and `BASH_SOURCE`; PowerShell has `$PSBoundParameters` and object pipelines. Do not copy syntax mechanically across shells.
- **Prefer explicit error handling.** If an exit code gates destructive operations or deployments, verify the exact status and proceed only when conditions genuinely hold.

## 19. Self-assessment questions

1. Why can `$?` in Bash change from 1 to 0 even though you did not re-run the failing command?
2. How do `$?` and `PIPESTATUS` in Bash differ when a pipeline involves multiple programs?
3. When a Bash script receives `'my file.txt'` and `'-x'`, why should you use `"$@"` to forward arguments?
4. Does `"$*"` preserve individual arguments like `"$@"`? When does `IFS` affect it?
5. Why can Bash's `$$` remain unchanged inside a subshell while `BASHPID` changes?
6. When launching a background job, why must you save `$!` immediately and pass that PID to `wait`?
7. In PowerShell, what is the difference between `$?` and `$LASTEXITCODE`?
8. What is `$PSItem` inside `Where-Object` versus inside `catch`? Can you assume it holds the final value after the pipeline ends?
9. What does `$PSBoundParameters.ContainsKey('Mode')` tell you that reading `$Mode` alone does not?
10. Inside a PowerShell `.ps1` file, should you use `$PSScriptRoot` or `$PWD` to locate a file alongside the script?
11. Why can an environment variable appear inside a child process whereas an ordinary user-created variable does not?
12. Why must you protect logs when using `$Error`, `$args`, or enabling xtrace in Bash?

**Suggested answers:** (1) the next command updates the status; (2) `$?` is the overall pipeline status per shell rules, whereas `PIPESTATUS` records each stage; (3) `"$@"` preserves argument count and boundaries; (4) no, `"$*"` joins into a single string using `IFS`; (5) `$$` is the root shell PID while `BASHPID` reflects the current Bash process; (6) `$!` gets overwritten by the most recent background job; (7) `$?` is Boolean status, `$LASTEXITCODE` is the numeric native exit code; (8) it is the current object/error record depending on context, unusable out of context; (9) distinguishes whether the caller supplied the parameter or it came from the default; (10) `$PSScriptRoot`; (11) process environments are copied to children, regular shell variables are not; (12) logs can leak user data, paths, secrets, or sensitive error details.

Special and automatic variables are the shell's **live context records**. They are invaluable for writing testable scripts, yet meaningful only when read in the **right shell, right scope, and right moment**. When you clearly distinguish command status, arguments, processes, and script paths, you gain reliable control over Bash and PowerShell even in complex automation environments.
