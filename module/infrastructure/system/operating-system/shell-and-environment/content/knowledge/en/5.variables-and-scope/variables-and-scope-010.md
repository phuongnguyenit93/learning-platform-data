# Preventing Collisions with System-Reserved Variable Names

## 1. Why is naming a variable an engineering decision?

Shells use variables to hold paths, configuration, temporary data, and execution results. At the same time, **the shell itself, the operating system, and external programs** also read many variable names with special meanings. If a script creates its own variable using a name already reserved for another purpose, the consequences can be subtle and hard to trace:

- Assigning `PATH` causes `git`, `python`, or system utilities to no longer be found.
- Using `IFS` to hold a data delimiter changes how Bash splits words in other commands.
- Accidentally assigning `$ErrorActionPreference` in PowerShell changes how errors are handled.
- Naming a variable `$pid` in PowerShell to store a record ID throws an error because it collides with `$PID`, an automatic shell variable.
- Setting a generic environment variable name such as `DEBUG` or `HOME` can unexpectedly alter external tools or child processes.

This topic sits in the **Variables and Scope** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The goal is consistent naming and scope control so you can practice shells, paths, quoting, environment variables, pipelines, exit codes, process management, and safe, testable Bash/PowerShell scripting.

> **Core principle:** Not every uppercase name is "system-protected." Some names **cannot be assigned**, some **can be assigned yet alter behavior**, and some **are used by external tools by convention**. You must therefore understand which category a name belongs to, rather than relying solely on uppercase lettering or error messages.

## 2. Three categories of names to distinguish

| Category | Examples | Risk of overwriting |
| --- | --- | --- |
| Special parameters or shell automatic variables | Bash: `$?`, `$@`, `$$`, `BASH_SOURCE`; PowerShell: `$PID`, `$PSVersionTable`, `$_` | Some are read-only, lack regular assignment syntax, or are continuously updated by the shell. |
| Configuration variables significant to the execution environment | `PATH`, `HOME`, `IFS`, `LANG`, `TMPDIR`, `$ErrorActionPreference` | Can alter command lookup, text formatting, word splitting, error handling, or directory resolution. |
| Variables recognized by external applications or tools | `CI`, `GIT_...`, `PYTHONPATH`, `NODE_OPTIONS`; project-defined variables | Can trigger alternate modes or change how applications launched from the shell behave. |

The phrase "system-reserved names" in this lesson is used in a **practical sense**: names that already carry special meaning in the shell, OS, or tools. It is **not** a universal list of forbidden keywords across every shell. For example, `PATH` can usually be assigned, which is precisely why its value must be protected.

### 2.1. Checking syntactic validity is not enough to know a name is safe

In Bash, regular shell variable names start with a letter or underscore, followed by letters, digits, or underscores:

```bash
lpd_report_dir='./reports'
LPD_BUILD_MODE='test'
```

Do not use `report-dir=...` to assign a Bash variable: `-` is invalid in standard variable names. Conversely, `PATH` is **syntactically valid** yet carries special meaning.

In PowerShell, variable naming rules are more flexible and include scope/namespace qualifiers like `$script:Name` or `$env:NAME`. Even so, simple, descriptive alphanumeric names keep scripts readable and easier to port across environments.

## 3. Names requiring special attention in Bash

### 3.1. Special parameters: read for their intended purpose, never use as data names

The following parameters belong to Bash's special syntax:

| Syntax | Meaning |
| --- | --- |
| `$?` | Exit status of the most recent foreground pipeline/command. |
| `$$` | Shell PID per Bash rules; in some subshells still represents the root shell's PID. |
| `$!` | PID of the most recently backgrounded asynchronous job in the shell context. |
| `$#` | Current count of positional parameters. |
| `$@` | List of positional parameters; `"$@"` preserves each argument boundary. |
| `$*` | Positional parameters; when quoted, joins into a single string differently from `"$@"`. |
| `$0` | Name used to invoke the shell/script depending on context. |
| `$1`, `$2`, ... | Positional parameters; managed via `set --`, `shift`, or function calls. |

Do not try to create variables with these names via standard assignment; instead, **declare an application variable** and store the value you need:

```bash
run_status=$?
printf 'Saved status: %s\n' "$run_status"
```

Remember to capture `$?` immediately after the operation being checked. Each subsequent command can update the status, so using a name like `status` or `lpd_last_command_status` to hold **a copy** is much clearer.

### 3.2. Bash variables maintained or read with special semantics

Several key names:

| Name | Role | Usage in ordinary scripts |
| --- | --- | --- |
| `BASH_SOURCE`, `FUNCNAME`, `BASH_LINENO` | Provide script/function source context and call-site line info. | Read when locating origin or diagnosing; do not store application data in them. |
| `BASHPID`, `UID`, `EUID`, `PPID` | Process or identity information. | Read to observe; many are set by Bash and cannot be assigned arbitrarily. |
| `PIPESTATUS` | Array of exit statuses for the most recent pipeline stages. | Copy immediately when needed; avoid using this name for application arrays. |
| `RANDOM`, `SECONDS`, `LINENO` | Exhibit special behavior when read or assigned in Bash. | Manipulate only per documentation when genuinely needed; do not use as arbitrary data names. |
| `SHELLOPTS`, `BASHOPTS` | Relate to shell options. | Do not use as custom project configuration names. |

Example snapshotting pipeline status before another command runs:

```bash
false | true
lpd_pipeline_status=( "${PIPESTATUS[@]}" )
printf 'Each command status: %s\n' "${lpd_pipeline_status[*]}"
```

In Bash, `PIPESTATUS` updates with recent commands; copying immediately into `lpd_pipeline_status` preserves the data for later handling. This illustrates **reading a system value and moving it to an application-owned name**.

A variable can have special behavior even when Bash permits assignment. For instance, assigning `RANDOM` affects subsequent pseudorandom numbers; assigning `SECONDS` resets the seconds counter. Choosing not to overwrite them avoids **side effects**, not because every one of these names is immutable.

### 3.3. Variables controlling command execution and data parsing

| Name | Who uses it | What can happen if overwritten |
| --- | --- | --- |
| `PATH` | Shell and many program launchers | Commands cannot be found or the wrong executable is selected. |
| `IFS` | Bash during word splitting and certain read operations | Strings split on unexpected boundaries. |
| `HOME` | Shell and tools needing the home directory | `~`, config paths, or default file locations can change. |
| `PWD`, `OLDPWD` | Shell tracking current/previous directories | Logical paths or session directory state may no longer match expectations. |
| `CDPATH` | Bash when resolving directory targets for `cd` | `cd` jumps to unexpected locations. |
| `BASH_ENV`, `ENV` | Certain shell startup modes | Shell may read unintended startup files. |
| `PROMPT_COMMAND`, `PS1` | Prompt configuration in Bash | Prompt rendering or pre-prompt hooks change. |
| `HISTFILE` | Bash command history | History reads from or writes to a different file. |

You do not need to memorize every single name to avoid mistakes. What matters is **preferring a dedicated namespace** for your scripts and modifying system-significant variables only when you have identified the reason, scope, and restoration plan.

### 3.4. Environment variables read by external programs

Beyond Bash's own names, many programs inspect environment variables by convention:

- `LANG`, `LC_ALL`, `LC_CTYPE`, `TZ`: can affect locale, encoding, text collation rules, or time zone.
- `TMPDIR`, `TEMP`, `TMP`: commonly determine temporary file directories, depending on OS and program.
- `PYTHONPATH`, `NODE_OPTIONS`, `JAVA_TOOL_OPTIONS`: alter runtime behavior of the corresponding tools.
- `GIT_CONFIG_...`, `GIT_SSH_COMMAND`: can change how Git loads configuration or invokes SSH.
- `LD_LIBRARY_PATH` and dynamic-linker variables on supported platforms: can affect runtime library resolution.
- `CI`, `DEBUG`: used by various tools to detect automation environments or enable debug logging.

The exact set of names depends on the OS, shell, and application; for instance, `TMPDIR` is not the only variable governing temporary directories across all platforms. Do not treat these names as arbitrary data storage just because assignment syntax permits it.

**Security note:** variables affecting executable lookup, startup file loading, or library loading can alter **which code gets executed**. Never prepend untrusted directories to `PATH`, and never accept execution-control variables from untrusted input.

## 4. Naming rules to avoid colliding with system variables in Bash

### 4.1. Add a prefix tied to the application or task

Suppose a script in an internal learning platform needs an output directory and run mode. These names are easy to trace:

```bash
lpd_output_dir='./out'
lpd_build_mode='development'
LPD_BUILD_MODE='development'
```

Reference convention:

- **Internal** variable names: `lpd_output_dir`, `lpd_input_file`, `lpd_exit_status`.
- **Project-owned environment** variable names: `LPD_OUTPUT_DIR`, `LPD_BUILD_MODE`.
- **Function** names: `lpd_resolve_input`, `lpd_validate_config`.

The prefix should be distinctive enough to avoid colliding with other projects. `APP_` is usually better than a single-word name, yet still fairly generic when multiple apps share an environment. Conventions should be documented in configuration docs and applied consistently across scripts.

This is a **collision-avoidance convention**, not an OS-enforced safeguard. Any external tool could still choose a name starting with `LPD_`; always check integration tool documentation before finalizing exported names.

### 4.2. Use local variables inside Bash functions

In Bash, `local` is used **inside functions** to confine a variable name to function scope. Example:

```bash
lpd_result='global'

lpd_prepare_result() {
    local lpd_result='local'
    printf 'Inside function: %s\n' "$lpd_result"
}

lpd_prepare_result
printf 'Outside function: %s\n' "$lpd_result"
# Inside function: local
# Outside function: global
```

Do not place `local` outside functions. Bash also uses **dynamic scoping**: a function invoked inside another function can see the caller's `local` variable if unshadowed. Thus `local` prevents directly mutating globals by name, though it does not create a strict lexical enclosure like in some programming languages.

Rather than letting a function arbitrarily mutate `PATH`, `IFS`, or user variables, pass inputs as arguments and return results through a clear interface:

```bash
lpd_print_target() {
    local lpd_target_dir=$1
    printf 'Target: %s\n' "$lpd_target_dir"
}

lpd_print_target './build output'
```

Quotes `"$lpd_target_dir"` preserve directory names containing spaces as a single argument.

### 4.3. When should you export?

Bash variables needed only inside the shell/script do not need to enter child program environments:

```bash
lpd_internal_note='only this shell'
LPD_RUN_MODE='preview'
export LPD_RUN_MODE

bash -c 'printf "Child received LPD_RUN_MODE=%s\n" "$LPD_RUN_MODE"'
```

In this example, `LPD_RUN_MODE` is exported so the child Bash sees its value; `lpd_internal_note` does not appear in the child process environment. Only export variables that the child application **explicitly contracts to read**. Exporting everything increases the chance of name collisions and unintended data exposure.

If a variable is needed only for **a single external command invocation**:

```bash
LPD_RUN_MODE='preview' bash -c 'printf "%s\n" "$LPD_RUN_MODE"'
```

This sets the environment variable for that child Bash call in the example without persisting the value across the entire interactive session.

### 4.4. Internal constants do not need system names

Bash lets you mark variables read-only:

```bash
# Example placed in a script or separate subshell
readonly LPD_MAX_ATTEMPTS=3
printf 'Retry limit: %s\n' "$LPD_MAX_ATTEMPTS"
```

This prevents accidental reassignment of `LPD_MAX_ATTEMPTS` within the same Bash environment. However, `readonly` is no substitute for **choosing collision-free names**; if executed in an interactive terminal, it stays read-only until the shell session ends. Keep it inside scripts or isolated test scopes.

## 5. PowerShell: automatic variables, preference variables, and namespaces

PowerShell provides **automatic variables** supplying data about the session, process, command, or pipeline, alongside **preference variables** adjusting cmdlet behavior. They are distinct from OS environment variables.

### 5.1. Automatic variable names to avoid overwriting

| PowerShell variable | Meaning |
| --- | --- |
| `$PID` | Current PowerShell process ID. |
| `$PSVersionTable` | PowerShell version and platform metadata. |
| `$Host` | Host object for the PowerShell session. |
| `$HOME`, `$PWD` | Home directory and working location per PowerShell context. |
| `$PSCommandPath`, `$PSScriptRoot` | Executing script's path and parent directory, when in script context. |
| `$?`, `$LASTEXITCODE` | Last operation status and last native program exit code, respectively. |
| `$_` / `$PSItem`, `$Matches` | Pipeline object, error record, or regex match captures in relevant contexts. |
| `$Args`, `$Input`, `$PSBoundParameters` | Argument or input data per function/script/pipeline rules. |
| `$Error` | Error collection maintained by PowerShell in the session. |

Some variables in the table are read-only/constant in PowerShell; others can be assigned or are updated by the shell. Even when assignable, **never use them as project data variables**.

Unintended example:

```powershell
# Do not run in a real script:
# $pid = 1001
```

PowerShell **is case-insensitive when resolving regular PowerShell variable names**. Consequently `$pid` and `$PID` refer to the exact same variable, and assignment can fail because `$PID` is a read-only automatic variable.

Rename clearly:

```powershell
$LpdRecordId = 1001
Write-Output "Record ID: $LpdRecordId"
Write-Output "PowerShell process ID: $PID"
```

This keeps the application's record ID separate from PowerShell's real PID.

### 5.2. Preference variables: assignable, yet broad in impact

Names such as `$ErrorActionPreference`, `$WarningPreference`, `$ProgressPreference`, and `$PSDefaultParameterValues` serve to **control how PowerShell handles or displays operations**.

For instance, assigning an error message string to `$ErrorActionPreference` to store status text is semantically wrong: PowerShell uses that variable to choose behavior for non-terminating errors. To store application configuration, use `$LpdErrorMode` or `$LpdLastErrorMessage`.

When handling a specific error in code, it is usually clearer to specify the policy at the **cmdlet invocation**:

```powershell
try {
    $LpdConfig = Get-Content -LiteralPath './config.json' -ErrorAction Stop
    Write-Output "Successfully read $($LpdConfig.Count) lines"
} catch {
    Write-Error "Failed to read config: $($_.Exception.Message)"
}
```

The example assumes `config.json` exists. `-ErrorAction Stop` turns supported errors into catchable terminating errors rather than altering the policy for every command in the session.

### 5.3. PowerShell variables and environment variables are separate namespaces

```powershell
$LpdMode = 'local-only'
$env:LPD_MODE = 'visible-to-child-process'

Write-Output $LpdMode
Write-Output $env:LPD_MODE
```

- `$LpdMode` is a PowerShell variable; native programs **do not automatically read** it via the environment.
- `$env:LPD_MODE` resides in the **process** environment and is normally inherited by child processes launched afterward.

PowerShell offers scopes such as `local:`, `script:`, and `global:` for **PowerShell variables**:

```powershell
$script:LpdTaskCount = 0

function Invoke-LpdTask {
    $local:LpdTaskName = 'compile'
    $script:LpdTaskCount += 1
    Write-Output $LpdTaskName
}

Invoke-LpdTask
Write-Output $script:LpdTaskCount
```

Place this example inside a test `.ps1` script file. Using an `Lpd` prefix and explicit scopes avoids colliding with automatic variables; `$script:` handles shared state needed within the script, while `$local:` keeps temporary function data local.

**Note:** environment variables like `$env:LPD_MODE` belong to the PowerShell process; calling a script block via `& { ... }` creates a new PowerShell variable scope, **not process environment isolation**. If the script block modifies `$env:LPD_MODE`, that change can remain after the script block completes. When full isolation is needed, use a separate process or save/restore explicitly.

### 5.4. Are environment variable names case-sensitive?

On **Windows**, environment variable names are generally treated as **case-insensitive**. Therefore `$env:Path` and `$env:PATH` usually refer to the same variable.

On **Linux/macOS**, environment variable names are case-sensitive; PowerShell running there respects that behavior. `LPD_MODE` and `lpd_mode` can be two separate environment variables. This is why projects should standardize casing for project-defined environment variables—typically uppercase.

Do not confuse this rule with **regular PowerShell variable names**, which are case-insensitive during lookup across all platforms.

## 6. Checking names before use and when suspecting collisions

### 6.1. In Bash

Useful diagnostic commands in Bash:

```bash
declare -p PATH           # Current Bash variable attributes and value
declare -p IFS            # Inspect word-splitting separator variable
type -a cd                # See whether cd is a builtin, function, alias, or external command
command -v git            # Determine where the git command resolves
```

To check whether **an application variable name already exists** without creating it, you can use:

```bash
if [[ -v LPD_BUILD_MODE ]]; then
    printf 'LPD_BUILD_MODE is set\n'
else
    printf 'LPD_BUILD_MODE is unset\n'
fi
```

`[[ -v NAME ]]` is supported in Bash 4.2 and newer; if older Bash versions or POSIX shells must be supported, choose a compatible check. `declare -p NAME` also inspects a name and its attributes, though it exits non-zero if the variable does not exist.

You do not need to dump the entire environment to check one variable; unfiltered `env` or `set` can print tokens and passwords. Inspect only the **non-sensitive names** you actually need.

### 6.2. In PowerShell

```powershell
Get-Variable -Name PID
Get-Variable -Name ErrorActionPreference
Get-Variable -Name LpdRecordId -ErrorAction SilentlyContinue

Test-Path Variable:LpdRecordId
Test-Path Env:LPD_MODE
```

These commands check whether a PowerShell variable or an environment variable exists. Seeing a name in a listing does not prove it is safe to reassign or free of system impact; evaluate the variable's **purpose**.

Check version before choosing syntax:

```powershell
$PSVersionTable.PSVersion
```

Between Windows PowerShell 5.1 and PowerShell 7+, automatic variables and features can differ. For scripts shared across environments, test against the lowest supported version.

## 7. Distinguishing name collisions from scope shadowing

Shadowing can happen even when no environment variables are exported:

```bash
lpd_mode='global'
lpd_print() {
    local lpd_mode='function'
    printf '%s\n' "$lpd_mode"
}

lpd_print
printf '%s\n' "$lpd_mode"
```

The printed values are `function` and `global`, respectively. The function creates a local variable **shadowing** the same-named variable in the outer scope. This is valid when intentional, yet reusing the same name can cause confusion if a helper function reads `lpd_mode` along the call chain under Bash's scoping rules.

In PowerShell, `$script:LpdMode` and `$local:LpdMode` can coexist in different scopes; accessing an unqualified `$LpdMode` searches according to PowerShell's scope resolution rules. Clarify where data lives when designing functions instead of overusing `global:`.

**Do not confuse with command name collisions:** a function or alias named `git` can shadow the external `git` binary. Diagnose this with `type -a git` in Bash or `Get-Command git -All` in PowerShell; prevent it by prefixing project function names and invoking the intended binary explicitly when required.

## 8. Real-world scenarios: storing data in system names causes subtle bugs

### 8.1. Mistaking `PATH` for an input file path

**Avoid writing:**

```bash
# WRONG - illustrative only, do not run:
# PATH='./input/report.csv'
# git status
```

Here the author assumed `PATH` was an arbitrary variable for holding a file path. Because the shell uses `PATH` to locate executables, subsequent commands may fail to be found.

**Write instead:**

```bash
lpd_report_file='./input/report.csv'
printf 'Report file: %s\n' "$lpd_report_file"
```

In PowerShell, never use `$env:PATH` for data paths either; use `$LpdReportFile`. If you need to invoke a utility at a specific location, pass an **explicit executable path**:

```powershell
# In a real script, $LpdToolExe must be a valid path
$LpdToolExe = 'C:\Tools\lpd-tool.exe'
# & $LpdToolExe --version
```

Calling configured and validated paths directly reduces the need to alter `PATH`. The call is commented out so the snippet does not assume the tool exists on every machine.

### 8.2. Using `IFS` as a CSV delimiter variable

In Bash, `IFS` governs word splitting. Setting `IFS=','` for the entire script merely to store a separator is an unclear way to organize data.

```bash
lpd_csv_separator=','
printf 'Separator: %s\n' "$lpd_csv_separator"
```

If a read command genuinely needs colon-separated splitting, apply it **only to that read operation** instead of mutating the global variable long-term:

```bash
line='alpha:beta'
IFS=':' read -r lpd_left lpd_right <<< "$line"
printf 'Left=%s; Right=%s\n' "$lpd_left" "$lpd_right"
```

This example uses Bash's `read` builtin and a here-string; it is not a general CSV parser. Real CSV data involves quoting, escaping, and embedded newlines, requiring a proper parser.

### 8.3. Naming a variable `$pid` in PowerShell

```powershell
# WRONG - do not execute:
# $pid = 'customer-42'

$LpdCustomerId = 'customer-42'
Write-Output "Customer: $LpdCustomerId"
Write-Output "Shell process: $PID"
```

Because regular PowerShell variable names are case-insensitive, `$pid` collides with `$PID`. Renaming to match the data's meaning prevents the collision and keeps the customer ID separate from the process ID.

### 8.4. Confusing application variables with CI environment modes

Some tools inspect `CI` to alter display output or automation behavior. If you merely want to store a "test case identifier," do not use `CI` as a project environment variable:

```bash
LPD_CASE_ID='case-17'
export LPD_CASE_ID
```

Child commands receive `LPD_CASE_ID` per your private configuration contract; `CI` keeps its meaning for tools and the CI system. If an application **intentionally** requires adjusting `CI`, configure it explicitly in the launch environment rather than borrowing the name for unrelated data.

## 9. When modifying a system variable is unavoidable: limit scope and verify

You do not always have to avoid touching `PATH`, `LANG`, or `TMPDIR`. Sometimes a task legitimately requires changing them; the key is doing so **intentionally**.

Guidelines:

1. Verify in shell/program documentation what that variable controls.
2. Change it only in the process or invocation that actually needs it; prefer narrow scope.
3. Preserve the original value when making temporary changes in an active session.
4. Verify the outcome with the intended executable, path, and exit code.
5. Never dump all environment variables into logs, especially in CI.

Bash example isolating a change in a subshell:

```bash
(
    lpd_old_lang="${LANG-}"
    LANG='C'
    export LANG
    printf 'Temporary lang in subshell: %s\n' "$LANG"
    # Run work requiring C locale here
)

printf 'Lang in parent shell: %s\n' "${LANG-}"
```

Setting `LANG` inside `( ... )` affects only the subshell environment; the outer shell needs no restore command. `lpd_old_lang` merely demonstrates capturing a prior value if needed inside the block; with a subshell, the parent shell is already isolated. Depending on the program, `LC_ALL` or specific `LC_*` variables can override `LANG`, so changing `LANG` alone does not guarantee every formatting rule switches to `C`.

In PowerShell, you can snapshot a process environment variable, modify it, and restore it with `try/finally`:

```powershell
$LpdVarName = 'LPD_DEMO_MODE'
$LpdHadValue = Test-Path "Env:$LpdVarName"
$LpdOldValue = if ($LpdHadValue) {
    (Get-Item "Env:$LpdVarName").Value
} else {
    $null
}

try {
    $env:LPD_DEMO_MODE = 'preview'
    Write-Output "Temporary mode: $env:LPD_DEMO_MODE"
} finally {
    if ($LpdHadValue) {
        $env:LPD_DEMO_MODE = $LpdOldValue
    } else {
        Remove-Item "Env:$LpdVarName" -ErrorAction SilentlyContinue
    }
}
```

This example uses an **application-owned variable** to illustrate the restoration strategy without altering real system configuration while learning. The `Env:` drive syntax manages PowerShell process environment variables; modifying a process environment variable does not change persistent OS configuration.

## 10. Checklist for reviewing variable names in scripts

| Review question | Action to take |
| --- | --- |
| Is this name a shell special parameter or automatic variable? | Check Bash special parameters or PowerShell automatic variables; pick a project-specific name. |
| Does this name change shell/OS behavior? | Check if it is `PATH`, `IFS`, `HOME`, `LANG`, a preference variable, or special configuration. |
| Does a child program read this name? | Check docs for Git, Python, Node, CI, services, or target programs. |
| Could the name be overwritten from another scope? | Use `local`/functions in Bash, `local:`/`script:` in PowerShell, and minimize globals. |
| Does it need to be exported to the environment? | Export only if a child process explicitly contracts to read it; use a dedicated prefix. |
| Does the name already exist in another environment? | Check intentionally without printing sensitive values. |
| Which platforms will run the script? | Check case sensitivity and target Bash/PowerShell versions. |

A low-impact practice is to **read** system variables and save needed values under project-owned names:

```bash
lpd_original_path=$PATH
printf 'Current PATH character length: %s\n' "${#lpd_original_path}"
```

This snippet leaves `PATH` untouched and prints only its length; even directory lists can reveal machine layout, so think before writing them to shared logs.

In PowerShell:

```powershell
$LpdPsVersion = $PSVersionTable.PSVersion.ToString()
Write-Output "PowerShell version: $LpdPsVersion"
```

This uses an automatic variable in its **intended role**: reading context metadata, then storing application data in a dedicated variable.

## 11. Self-check exercises

### Exercise A — Choosing the right names

You need to store a result file path, a record ID, and a dry-run mode. Match the appropriate column:

| Avoid | Suggested name |
| --- | --- |
| `PATH` for a file path | `lpd_result_file` or `LPD_RESULT_FILE` |
| `PID` / `$pid` for a record ID in PowerShell | `$LpdRecordId` |
| `IFS` for your own data's field separator | `lpd_field_separator` |
| `CI` for a test case name | `LPD_CASE_ID` |

**Explanation:** suggested names reflect the data they hold and carry an application prefix, avoiding collisions with names that trigger other behavior.

### Exercise B — Does an exported variable modify the parent shell?

Run in Bash:

```bash
(
    LPD_SESSION_ID='demo-17'
    export LPD_SESSION_ID
    bash -c 'printf "Child: %s\n" "$LPD_SESSION_ID"'
)
printf 'Parent shell: <%s>\n' "${LPD_SESSION_ID-}"
```

**Prediction:** the child shell prints `demo-17`; changes inside `( ... )` do not assign that value to the parent shell's variable. If the parent shell **already had** `LPD_SESSION_ID` before the exercise, it keeps its old value, so the last line might not be empty. That is why you should not assert a parent variable is always empty without checking initial conditions.

### Exercise C — Why does different casing still collide in PowerShell?

Consider:

```powershell
# Do not run the assignment on the first line:
# $pid = 7
$LpdProcessLabel = 'runner'
Write-Output "$LpdProcessLabel, shell PID = $PID"
```

**Answer:** `$pid` and `$PID` refer to the exact same PowerShell variable; `$PID` already has system semantics. A custom variable `$LpdProcessLabel` expresses the data without colliding with the automatic variable.

### Exercise D — Distinguishing Bash variables from environment variables

```bash
(
    unset lpd_internal
    lpd_internal='not-exported'
    LPD_EXTERNAL='exported'
    export LPD_EXTERNAL
    bash -c 'printf "Child received: %s\n" "$LPD_EXTERNAL"'
)
```

**Prediction:** the child Bash receives `LPD_EXTERNAL=exported`. `lpd_internal` is not placed into the child process's environment because it was not exported, even though it exists in the calling shell.

### Exercise E — Reading a special name and saving a copy

In PowerShell:

```powershell
$LpdCurrentProcessId = $PID
Write-Output "Process ID when recorded: $LpdCurrentProcessId"
```

In Bash:

```bash
lpd_shell_pid=$$
printf 'Recorded PID: %s\n' "$lpd_shell_pid"
```

**Explanation:** reading PID and storing it in a custom variable is valid; attempting to use `PID`/`PPID` as arbitrary data names easily causes confusion or errors. Capturing a PID like this is for observation only; never use a PID alone as a long-term identifier for business data.

## 12. Recommended project naming conventions

A project maintaining Bash and PowerShell scripts can document its conventions as follows:

1. Use `lpd_*` for Bash local variables and `$Lpd*` for PowerShell variables; never use automatic variables or system config names to store business data.
2. Use `LPD_*` for **project-owned** environment variables, with a clearly documented list of names, meanings, and default values.
3. Modify `PATH`, locale, runtime environment, or preference variables only when a task genuinely requires it, while bounding scope and restoring prior state.
4. Prefer function parameters and explicit executable paths whenever possible; minimize shared global state.
5. Test scripts in both interactive and automated environments on every shell and OS version the project commits to supporting.

For scripts managing processes, configuring `PATH`, handling pipelines, and checking exit codes, namespaced variable naming separates **application data** from **shell control state**. When names clearly communicate intent, readers immediately know which variables are safe to modify, which should only be read, and which changes can affect child processes. This is the foundation for predictable, testable automation.
