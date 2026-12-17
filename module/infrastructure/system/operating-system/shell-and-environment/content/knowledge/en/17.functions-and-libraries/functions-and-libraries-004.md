# Keeping Stdout Clean When Functions Are Used in Pipelines

## 1. The Problem: One Log Line Can Break an Entire Pipeline

Suppose a function's job is to emit a list of user IDs, one ID per line. You want to pipe it to `sort`, `grep`, or another data-processing tool:

```sh
list_user_ids() {
    printf 'Fetching user list...\n'
    printf '%s\n' 'user-003' 'user-001' 'user-002'
}

list_user_ids | sort
```

Mixed output:

```text
Fetching user list...
user-001
user-002
user-003
```

The status message is not a user ID, yet it still enters `sort` because **both data and log messages were written to stdout**. If the downstream tool expects numbers, CSV, JSON Lines, or filenames, a single log line can break the parser or—worse—silently produce corrupted data without an obvious failure.

This lesson belongs to the **Functions and Libraries** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. It ties into mastering the shell, quoting, environment variables, I/O streams, pipelines, exit codes, and script structure, while distinguishing data handling in Bash/POSIX `sh` from PowerShell and CMD for safe, testable automation.

**Learning objectives:**

1. Define the contract **stdout is data**, **stderr is diagnostics** for functions invoked in pipelines.
2. Write shell functions and libraries that never accidentally print logs, banners, or intermediate noise to stdout.
3. Understand interactions among stdout, stderr, `printf`, `return`, `$?`, command substitution, and pipelines.
4. Distinguish redirections `2>`, `2>&1`, `1>&2`, and intentional stream-merging cases.
5. Independently test stdout data, stderr diagnostics, and exit status.
6. Apply the equivalent principle to the **PowerShell Success stream** and avoid confusion with `Write-Host`, `Write-Verbose`, or CMD pipelines.

## 2. The Data and Diagnostics Model

On POSIX `sh`/Bash, every ordinary process has **file descriptors**:

| Descriptor | Name | Typical Role |
|---|---|---|
| 0 | stdin | Receives input data |
| 1 | stdout | Emits results for other programs to consume |
| 2 | stderr | Error messages, warnings, and diagnostics |

A shell function is not necessarily a standalone process, yet commands inside the function still write to the executing environment's descriptors. When calling:

```sh
produce_data | consume_data
```

the shell connects **stdout of the left-hand side to the pipe's input**, which `consume_data` reads via stdin. Stderr of the left-hand side normally continues pointing to the original diagnostic destination unless you redirect it.

```mermaid
flowchart LR
    F["Function produce_data"] -->|"fd 1: stdout / DATA"| P["pipe"]
    P -->|"fd 0: stdin"| C["Function/utility consume_data"]
    F -->|"fd 2: stderr / LOG"| E["Terminal or log file"]
    C -->|"stdout: next result"| O["File or next pipeline stage"]
```

**Recommended contract for a data-producing function:**

- **stdout:** contains only records conforming to the published format; no `INFO` lines, banners, timings, prompts, or decorative characters.
- **stderr:** diagnostics, warnings, and error reports (optionally silenced or tuned via `quiet` or `verbose` modes).
- **exit status:** `0` when completed per contract; nonzero when incomplete; any special business status codes used by a utility must be documented.
- **inputs:** clearly delimited parameters, plus stdin if designed for pipeline consumption; properly quoted paths.

Key point: **writing logs to stderr does not automatically make a function succeed or fail**. Stream contents and exit codes are two independent mechanisms.

## 3. Fixing the Bug by Separating Stdout and Stderr

Rewriting the opening example:

```sh
list_user_ids() {
    printf '%s\n' 'Fetching user list...' >&2
    printf '%s\n' 'user-003' 'user-001' 'user-002'
}

list_user_ids | sort
```

What `sort` receives:

```text
user-001
user-002
user-003
```

The message `Fetching user list...` goes to stderr, so it can still appear in the terminal **outside the data stream** without becoming a record to be sorted.

### Syntax to Remember

```sh
# Default: printf writes to stdout
printf '%s\n' 'DATA'

# Message to stderr only
printf '%s\n' 'INFO: starting' >&2

# Write stdout to a file, leave stderr at its current destination
list_user_ids > './ids.txt'

# Write stderr to a file, leave stdout at its current destination
list_user_ids 2> './diagnostics.log'

# Split both streams into two separate files
list_user_ids > './ids.txt' 2> './diagnostics.log'
```

The `>&2` notation in `printf ... >&2` redirects stdout **only for that specific `printf` command** to descriptor 2. It **does not** switch the entire function's stdout to stderr and does not misdirect subsequent data commands.

**You do not need to create a log file if the goal is only to print diagnostics to the terminal.** Using `printf ... >&2` introduces zero external dependencies in a POSIX `sh` function.

## 4. Creating Logging Helpers to Standardize Conventions

In a library with many functions, centralize diagnostic logging:

```sh
log_info() {
    printf 'INFO: %s\n' "$*" >&2
}

log_error() {
    printf 'ERROR: %s\n' "$*" >&2
}

emit_names() {
    if [ "$#" -eq 0 ]; then
        log_error 'At least one name is required'
        return 2
    fi

    log_info 'Emitting name list'
    printf '%s\n' "$@"
}

emit_names 'Lan Anh' 'Minh' 'Hoa' | sort
```

Here:

- `log_info` and `log_error` write only to stderr; calling them **does not pollute the data** emitted by `emit_names`.
- `"$*"` inside the helpers is used intentionally **to format a single message string**, not to forward a program's argument list; for data, use `"$@"`.
- `printf '%s\n' "$@"` emits each argument on its own line without interpreting data as a format string.
- `return 2` is the function's error status, **distinct from** printing the text `ERROR`.

This exemplifies a **one-record-per-line protocol**. If values can contain newlines, a line-based protocol no longer preserves record boundaries. In that case, choose a format with escaping, JSON Lines, or a byte protocol like NUL delimiters with supporting tools.

### 4.1. Never Let a Log Call Determine Function Status

Another design bug:

```sh
check_input_bad() {
    test -r "$1"
    printf 'Checked input\n' >&2
}
```

This function usually returns **0** because the last command is `printf`, which succeeds even when `test -r` returned nonzero. Stdout data is clean, yet **the exit code is masked**.

Fix with an explicit check:

```sh
check_input() {
    if [ "$#" -ne 1 ] || [ ! -r "$1" ]; then
        log_error 'Expected exactly one readable file'
        return 2
    fi

    log_info 'Input is readable at check time'
    return 0
}
```

If actual reading happens afterward, the script must still handle real open/read errors: `test -r` is only a point-in-time check and does not guarantee the file will not change.

## 5. Why Is `printf` Better Suited Than `echo` for Libraries?

`echo` is convenient for fixed text, but its handling of `-n`, backslash escapes, and other options varies across shells:

```sh
value='-n'

# May not print the string as expected depending on the shell's echo
echo "$value"

# Pass the value through a fixed format, much more consistent
printf '%s\n' "$value"
```

Rules:

1. Use a **fixed format string** `printf '%s\n' "$value"`; never write `printf "$value"` when the value comes from users or another program, because `%` characters carry format meaning.
2. When emitting multiple records, `printf '%s\n' "$@"` works per argument; note that **with zero arguments**, many shells still execute the format once with an empty string, so explicitly decide whether to emit a blank line (e.g., check `$#` first).
3. For **binary** data, do not treat a text function's stdout or command substitution as a safe byte buffer; pass bytes directly via pipes/files and verify compatible tools.
4. If data must preserve trailing newlines, do not wrap it in command substitution without accounting for the shell's trailing-newline stripping.

**Never use `echo` or `printf` to log secret variables.** Logs may be collected elsewhere even when written to stderr.

## 6. Command Substitution Exposes the Stdout Contract

A function can be called directly in a pipeline or inside **command substitution**:

```sh
value=$(get_value)
```

The shell replaces `$(get_value)` with the **stdout** emitted by the function, not its stderr content. Consequently, a stray log line on stdout becomes **part of the variable's value**.

```sh
get_config_bad() {
    printf 'Loading configuration\n'
    printf '%s\n' 'production'
}

mode=$(get_config_bad)
printf 'mode=<%s>\n' "$mode"
```

The `mode` variable normally captures **two lines**: the status message and `production`. A subsequent `case "$mode" in production) ...` will fail to match as intended.

Fix:

```sh
get_config() {
    printf 'INFO: Loading configuration\n' >&2
    printf '%s\n' 'production'
}

mode=$(get_config)
rc=$?
if [ "$rc" -ne 0 ]; then
    printf 'Failed to read config, code %s\n' "$rc" >&2
    exit "$rc"
fi
printf 'mode=<%s>\n' "$mode"
```

The notice can still appear in the terminal via stderr, while `mode` holds only the value. **Save `$?` immediately after the assignment** if you need the function's status from command substitution.

### 6.1. Command Substitution Does Not Preserve Every Byte

In POSIX `sh`/Bash, command substitution **strips trailing newline characters** from output. If a function emits:

```sh
get_line() {
    printf 'value\n\n'
}

x=$(get_line)
printf 'Captured: <%s>\n' "$x"
```

then `x` normally holds only `value`. Trailing newlines are stripped by shell rules; this is **not** a bug caused by log injection.

Command substitution is also unsuitable for preserving byte strings containing NULs; Bash cannot store NUL bytes inside shell variables. For large or binary payloads, **stream directly via pipes/files** instead of stuffing everything into a variable.

### 6.2. Trap When Using `local` or Wrapper Helpers

In Bash, these two functions do not necessarily yield the same exit code:

```bash
demo_bad() {
    local result=$(false)
    printf 'Status may be masked: %s\n' "$?" >&2
}

demo_good() {
    local result
    result=$(false)
    local rc=$?
    printf 'Assignment status: %s\n' "$rc" >&2
    return "$rc"
}
```

`local` is a Bash builtin with its own status; the `local result=$(...)` declaration can mask the command substitution's error code. In `demo_good`, separating declaration and assignment captures the code from `false`. For even tighter clarity, declare `local result rc` first, then run `result=$(...)` and `rc=$?`.

## 7. Clean-Data Pipelines Must Still Propagate Error Statuses

Suppose a filtering function is supposed to output only lines containing `ERROR`:

```sh
filter_errors() {
    if [ "$#" -ne 1 ]; then
        printf 'ERROR: a file path is required\n' >&2
        return 2
    fi

    if [ ! -r "$1" ]; then
        printf 'ERROR: cannot read %s\n' "$1" >&2
        return 3
    fi

    grep 'ERROR' "$1"
}

filter_errors './app.log' | sort
```

The function sends only **grep data** to stdout and error messages to stderr. Yet that alone does not ensure the caller sees every status:

- `grep` normally returns `0` when lines match, **1 when no lines match**, and greater than `1` on errors. Zero matches can be either a valid empty result or a failure condition, depending on the function's contract.
- In POSIX `sh` and default Bash, a pipeline's exit code is the code of the **last command** (`sort` here). `filter_errors` can return nonzero while `sort` still returns `0`.
- A function that logs to stderr and ends with a succeeding `printf` log can accidentally turn a failure into status `0` if it omits `return` or status forwarding.

### 7.1. Two Valid Strategies with Different Semantics

If "no `ERROR` found" is a **valid empty result**, convert only `grep`'s exit code `1` into success:

```sh
filter_errors_allow_empty() {
    if [ "$#" -ne 1 ]; then
        printf 'ERROR: expected exactly one file\n' >&2
        return 2
    fi

    grep 'ERROR' "$1"
    rc=$?
    case "$rc" in
        0|1) return 0 ;;
        *) printf 'ERROR: grep could not process file\n' >&2; return "$rc" ;;
    esac
}
```

If "at least one `ERROR` line must exist" is required, leave `grep` returning `1` when unmatched and call the function in a status-checking context that classifies each code. **Never blindly append `|| true`**, as it swallows file-read errors too.

### 7.2. Bash `pipefail` and `PIPESTATUS`

Bash offers the `pipefail` option:

```bash
(
    set -o pipefail
    false | true
    printf 'Pipeline code with pipefail: %s\n' "$?" >&2
)
```

The status is normally `1`, rather than `0` by default. With `pipefail` enabled, the overall code is the status of the **rightmost failing command**, or `0` if all succeed.

To capture each stage's code individually:

```bash
false | true
codes=( "${PIPESTATUS[@]}" )
printf 'Source code: %s; target code: %s\n' "${codes[0]}" "${codes[1]}" >&2
```

The `PIPESTATUS` array exists only in Bash; copy it **immediately after the pipeline** because even a subsequent log statement will overwrite its contents.

**Watch out for `SIGPIPE`:** when a reader such as `head -n 1` or `grep -q` stops reading early, the producer can receive `SIGPIPE`. With `pipefail` enabled, the pipeline may report nonzero even though the consumer already got all the data required by its contract. Define success criteria explicitly rather than treating `pipefail` as an automatic cure-all.

### 7.3. Never Turn Errors into Data Just to "See Everything"

```sh
# Unsuitable when the next command expects only DATA records:
filter_errors './app.log' 2>&1 | sort
```

`2>&1` merges stderr into **stdout's current destination** (the pipe), sending error messages into `sort` as well. That technique is useful when **intentionally** analyzing combined log lines from both streams, but it violates the clean-stdout contract whenever the consumer expects only data.

In Bash, `|&` also sends both stdout and stderr of the left-hand command into the pipe (equivalent in common usage to `2>&1 |`). **Do not use `|&` in pure POSIX `sh`**.

## 8. Preventing "Stdout Leaks" from Internal Commands Inside Functions

Not only `printf` can pollute stdout. Many programs print output of their own:

```sh
emit_packages_bad() {
    cd './package-data' || return 1
    pwd
    printf '%s\n' 'pkg-a' 'pkg-b'
}
```

If the contract specifies **only package names**, the `pwd` line becomes an unwanted record. Likewise, `git status`, `curl`, `mkdir -v`, `tar -v`, `set -x`, and progress-reporting tools may write output to stdout or stderr depending on flags and versions.

Intentional fix:

```sh
emit_packages() (
    if ! cd './package-data'; then
        printf 'ERROR: cannot enter package-data\n' >&2
        exit 3
    fi

    printf 'INFO: working in %s\n' "$PWD" >&2
    printf '%s\n' 'pkg-a' 'pkg-b'
)
```

This is a function whose body is a **subshell** in POSIX `sh`/Bash: `cd` inside does not change the calling shell's working directory. Path info goes to stderr, package names go to stdout. When the subshell exits with `exit 3`, the function invocation reports failure normally.

Do not indiscriminately wrap every function in a subshell if it needs to update variables in the current shell; design by contract: **data-producing functions** return data via stdout, while **state-mutating functions** clearly declare their side effects.

### 8.1. Controlling Child Program Output

When an internal tool performs an auxiliary check and its stdout **is not part of the API result**:

```sh
setup_environment() {
    if ! some_setup_tool --check > /dev/null; then
        printf 'ERROR: environment check failed\n' >&2
        return 1
    fi
    return 0
}
```

`/dev/null` discards auxiliary stdout without **discarding stderr**. This is valid when you are certain the child tool's stdout is non-essential noise. If the child program emits data you must inspect, **do not discard it blindly**.

If an upstream tool writes progress and data both to stdout **with no distinguishing protocol**, no general shell trick can reliably separate lines afterward. Safer options are enabling documented `--quiet`/`--no-progress` flags, using a dedicated data-output option, or fixing the tool/adapter to separate the two channels.

## 9. Sourced Libraries Must Also Keep Stdout Clean

In POSIX `sh`, use the dot command `.` to load a file into the **current shell**; Bash also supports the `source` builtin:

```sh
. './lib/functions.sh'
# In Bash you can write: source './lib/functions.sh'
```

Because top-level code in a library is **executed immediately on load**, a stray `printf` or utility producing stdout will emit output **before anyone calls a single function**. This easily contaminates stdout when the library is loaded inside a data-producing script.

**Problematic library design:**

```sh
# lib.sh
printf 'Loaded name processing library\n'

emit_names() {
    printf '%s\n' "$@"
}
```

If a script runs `. ./lib.sh` and then emits JSON or data records to stdout, the library banner appears ahead of the data.

**Redesigned version:**

```sh
# lib.sh: only declare functions; do not print to stdout when sourced.
log_info() {
    printf 'INFO: %s\n' "$*" >&2
}

emit_names() {
    if [ "$#" -eq 0 ]; then
        printf 'ERROR: missing names\n' >&2
        return 2
    fi
    printf '%s\n' "$@"
}
```

```sh
# main.sh: illustrative caller
. './lib.sh'
log_info 'Starting name export'
emit_names 'Lan Anh' 'Minh' | sort
```

**Good library rules:**

1. **Emit no stdout on load**, unless the library's API explicitly defines loading as a data-producing step.
2. At top level, do only necessary declarations such as functions or controlled constants; avoid `cd`, modifying `PATH`, `set -e`, or altering caller descriptors without an explicit contract.
3. For necessary initialization logs, write to stderr or let the caller **explicitly invoke** an `initialize` function with its own stream rules.
4. Do not overuse common global function/variable names that collide with callers; in Bash use `local` inside functions, noting POSIX `sh` does not guarantee `local`.
5. Report load failures with explicit codes/conditions; never print `ERROR` and accidentally let a trailing command succeed.

### 9.1. Resolving Library Paths Accurately Without Loading the Wrong File

In simple scripts, `. './lib.sh'` resolves relative to the **current working directory**, which may differ from the directory holding the script. Therefore, real deployments must resolve library paths per the supported environment rather than assuming `pwd` is always the code directory.

In Bash, `BASH_SOURCE` is often used to locate the running/sourced file, though it is not POSIX `sh` and has edge cases with sourcing, symlinks, and special invocation contexts. **Never `eval` path strings or pull libraries from a `PATH` controlled by untrusted parties.**

A library should have clear functional boundaries:

| Function Kind | Recommended Interface | Example |
|---|---|---|
| Producer | stdout holds formatted data; stderr holds logs | `emit_names` |
| Filter | stdin is data; stdout is transformed data | `normalize_lines` |
| Validator | No stdout needed; status `0`/nonzero, errors on stderr | `validate_config` |
| Side-effect command | Status and stderr primary; stdout only if API requires | `write_report` |
| Logger | Stderr only, or a separately configured log target | `log_info` |

Not every function needs stdout. **"Clean" can mean emitting nothing** when the function's contract is purely validation or a side effect.

## 10. Advanced Redirection and the Risk of Merging Streams Wrongly

| POSIX `sh`/Bash Syntax | Result |
|---|---|
| `function_name > data.txt` | Redirects only stdout to `data.txt` |
| `function_name 2> errors.txt` | Redirects only stderr to `errors.txt` |
| `function_name >> data.txt` | Appends stdout to end of file without truncating |
| `function_name > data.txt 2>&1` | Both stdout and stderr go to **one file** |
| `function_name 2>&1 > data.txt` | stderr keeps **original** stdout target; new stdout goes to file |
| `function_name > /dev/null` | Discards stdout, preserves stderr |
| `function_name 2> /dev/null` | Discards stderr, preserves stdout |

Remember that shell redirections apply **from left to right**; `2>&1` copies the **current destination** of fd 1 to fd 2, rather than creating a live link that follows later changes to fd 1.

### 10.1. Redirect Log Statements, Not the Whole Function

```sh
producer() {
    printf 'INFO: processing data\n' >&2
    printf '%s\n' 'item-a' 'item-b'
}

producer | grep '^item-'
```

Using `printf 'INFO...' >&2` inside the function is better than attaching `1>&2` to **the entire `producer` call**, since the latter redirects data to stderr as well.

If you want to capture logs in a separate file:

```sh
producer 2> './producer.log' | grep '^item-'
```

The `2>` redirection affects only `producer`'s stderr while data continues through the pipe. Note that the log file is created/truncated as soon as redirection is set up; pick a safe log path that never overlaps critical data inputs.

### 10.2. Extra Descriptors Are Advanced Techniques, Not the Default

Some libraries want a **separate channel** beyond fd 1/2, such as emitting machine-readable status on fd 3. POSIX `sh`/Bash can duplicate descriptors:

```sh
# Write a message to the original stdout target via fd 3.
# Effective only inside this subshell.
(
    exec 3>&1
    producer | sort
    printf 'Message after pipeline\n' >&3
    exec 3>&-
)
```

Yet fd 3 is not automatically an independent channel: `exec 3>&1` above **copies the current stdout target**; if parent stdout is already being captured into a file or pipe, messages written to fd 3 enter that captured stream too. Do not use this technique to claim logs are guaranteed separate from data. For ordinary diagnostics, **stderr is simpler and easier to control**.

If you truly design a multi-descriptor API, caller and library must agree on who opens/closes each descriptor, where it points, and what happens if it is closed. Never blindly write `>&3` without a contract, as the write can fail.

## 11. Exit Codes, Logging, and Caller Control

A library function is a small API: not just data, but **failures** too must be communicated to the caller.

```sh
read_header() {
    if [ "$#" -ne 1 ]; then
        printf 'ERROR: expected exactly one path\n' >&2
        return 2
    fi

    if [ ! -r "$1" ]; then
        printf 'ERROR: cannot read file: %s\n' "$1" >&2
        return 3
    fi

    head -n 1 "$1"
    return $?
}
```

This function aims to honor all three channels:

- **stdout:** the first line of the file, with no logs.
- **stderr:** parameter or file-open errors; `head`'s stderr is preserved if the utility fails.
- **return status:** `2` on wrong parameter count, `3` when readability fails, or `head`'s exit code if invoked.

Limitation: `head` can return `0` on an empty file, producing empty stdout; if the contract mandates a first line, add a post-check. Likewise, printing a message after `head` must never accidentally mask its exit status.

### 11.1. Avoid Calling `exit` from a Sourced Library

```sh
# Proper role of a library function:
check_dependency() {
    if ! command -v "$1" >/dev/null 2>&1; then
        printf 'ERROR: missing tool: %s\n' "$1" >&2
        return 4
    fi
    return 0
}
```

Here `return 4` lets **the caller decide** whether to abort the script or fall back. Using `exit 4` inside a sourced function can unexpectedly terminate the **entire calling shell/script**. By contrast, a top-level script may `exit 4` once it decides to terminate.

### 11.2. `set -e` Does Not Guarantee Automatic Error Propagation Everywhere

```sh
get_value_bad() {
    false
    printf 'VALUE\n'
}
```

In a normal shell without `errexit`, this function returns `0` because the trailing `printf` succeeds. Even with `set -e`, positions inside `if`, `&&`/`||`, and certain function invocations exempt `false` from aborting immediately.

Replace with explicit checking:

```sh
get_value() {
    if ! some_external_command --check >/dev/null; then
        printf 'ERROR: input check failed\n' >&2
        return 1
    fi
    printf '%s\n' 'VALUE'
}
```

`some_external_command` is a placeholder. The function emits `VALUE` only if verification passes, leaving the caller free to decide whether failure halts the workflow.

## 12. PowerShell: "Clean Stdout" Corresponds to a Clean Success Stream

PowerShell has an object pipeline and multiple output streams, unlike the three traditional descriptors of a Unix process. For **cmdlets and PowerShell functions**, data passed to the next command resides on the **Success stream (stream 1)**. Other streams have specific roles:

| Stream | Number | Common Cmdlets | Purpose |
|---|---:|---|---|
| Success | 1 | `Write-Output`, standalone expressions | Data for the PowerShell pipeline |
| Error | 2 | `Write-Error` | Errors and error diagnostics |
| Warning | 3 | `Write-Warning` | Non-fatal warnings |
| Verbose | 4 | `Write-Verbose` | Detailed info, normally shown only with `-Verbose` |
| Debug | 5 | `Write-Debug` | Debugging details, normally shown only with `-Debug` |
| Information | 6 | `Write-Information`, `Write-Host` in PowerShell 5+ | Operational info, user display |
| Progress | Not numbered for redirection | `Write-Progress` | Host-specific progress display |

The Success stream corresponds closely to a native program's stdout, but **PowerShell objects are not mere text lines**: passing through `|` between cmdlets/functions preserves types and properties. When crossing to files or native processes, serialization, formatting, and encoding rules apply.

### 12.1. Common Mistake: Bare Expressions Also Emit Data

In PowerShell, `Write-Output` is not the only thing that produces output; any **expression neither assigned to a variable nor discarded** emits objects onto the Success stream.

```powershell
function Get-UserIdsBad {
    'Loading users...'  # This line accidentally becomes data.
    'user-002'
    return 'user-001'
}

Get-UserIdsBad | Sort-Object
```

The result includes the progress string. **PowerShell `return` does not erase objects emitted earlier**; `return` terminates the function at that point and optionally emits an additional object.

The right way:

```powershell
function Get-UserIds {
    [CmdletBinding()]
    param()

    Write-Verbose 'Loading users...'
    'user-002'
    'user-001'
}

# Only the user IDs enter Sort-Object.
Get-UserIds -Verbose | Sort-Object
```

When the caller passes `-Verbose`, diagnostics display on the host via the **Verbose stream (4)** without **entering the Success stream (1) as data objects**. Without `-Verbose`, verbose messages remain hidden under default preferences.

### 12.2. Commands with Unintended Return Values

Many cmdlets or .NET methods return objects even when you only want their side effect. For example:

```powershell
function Get-CodesBad {
    New-Item -ItemType Directory -Path '.\temp-demo' -Force
    'code-001'
    'code-002'
}
```

`New-Item` emits a directory object onto the Success stream; `Get-CodesBad` ends up returning **an extra non-code object**. If you genuinely do not want `New-Item`'s output, discard only that call's Success stream:

```powershell
function Get-Codes {
    New-Item -ItemType Directory -Path '.\temp-demo' -Force -ErrorAction Stop |
        Out-Null

    'code-001'
    'code-002'
}
```

`Out-Null` discards **Success output** piped into it; it does not discard errors and does not by itself guarantee `New-Item` succeeded. Use `-ErrorAction Stop` and `try/catch` when the step is mandatory. If the directory is unnecessary for a real API, do not create filesystem resources just to demonstrate clean output in production scripts.

Another way to discard an expression's return value is assigning to `$null`:

```powershell
$null = Some-Command
```

Use this only when you **truly do not need the result**; never apply it to commands supplying data to later steps.

### 12.3. Choosing the Right Stream for Logs

```powershell
function Get-ReportItems {
    [CmdletBinding()]
    param([string]$Prefix = 'item')

    Write-Verbose 'Starting item retrieval'
    Write-Information 'Building report' -InformationAction Continue
    Write-Warning 'Sample data, not production data'

    [pscustomobject]@{ Id = "$Prefix-002"; Value = 2 }
    [pscustomobject]@{ Id = "$Prefix-001"; Value = 1 }
}

Get-ReportItems -Verbose |
    Sort-Object -Property Value |
    Select-Object -ExpandProperty Id
```

Two objects go onto the Success stream. `Write-Verbose`, `Write-Information`, and `Write-Warning` serve diagnostics, so they are not among the objects `Sort-Object` sorts. Whether diagnostics appear depends on host and preferences, without altering the data contract.

**Note on `Write-Host`:** starting in Windows PowerShell 5.0, it uses the Information stream while also displaying on the host. `Write-Host` is not the best default for library loggers because it causes unwanted UI side effects; prefer `Write-Verbose` or `Write-Information` so callers control verbosity.

### 12.4. PowerShell Can Intentionally Merge Streams

```powershell
# Success data enters pipeline; Verbose goes separately to file.
Get-UserIds -Verbose 4> '.\verbose.log' | Sort-Object

# Intentionally merge Error into Success: useful when collecting logs,
# but the pipeline no longer holds purely application data.
Get-UserIds 2>&1 | ForEach-Object { $_ }

# Merge all redirectable streams: NOT for consumers expecting only data.
Get-UserIds -Verbose *> '.\all-streams.log'
```

PowerShell provides `*>` to redirect **all redirectable output streams**; the Progress stream is not among them. `2>&1` sends errors into the Success stream as error/info objects depending on version and source; consumers must know which types they will receive. **Never use `2>&1` merely to make "errors more visible" inside a typed data pipeline.**

### 12.5. PowerShell Functions Use `throw` When Unable to Return Valid Results

```powershell
function Convert-Id {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string]$Id
    )

    if ([string]::IsNullOrWhiteSpace($Id)) {
        throw 'Id must not be empty'
    }

    Write-Verbose "Normalizing Id"
    $Id.Trim().ToLowerInvariant()
}
```

`throw` raises a terminating error when a condition is not met, instead of emitting an `ERROR: ...` line onto the Success stream and continuing. For cmdlets, some errors are **non-terminating**; use `-ErrorAction Stop` where appropriate and `try/catch` to handle failures explicitly. For native programs, check `$LASTEXITCODE` per the tool's contract rather than assuming nonzero codes automatically throw exceptions across all PowerShell versions.

## 13. Windows CMD and Batch: Stdout Is Still the Data Path

In CMD, ordinary `echo` writes to stdout. A `.cmd` batch file that prints a greeting can equally pollute data when used as a pipeline source.

**Batch example polluting output:**

```bat
@echo off
rem emit-ids-bad.cmd
echo Loading user list...
echo user-002
echo user-001
exit /b 0
```

When run from **Command Prompt**:

```bat
emit-ids-bad.cmd | sort
```

Windows `sort` receives the non-ID status message too. Fixing it in batch:

```bat
@echo off
rem emit-ids.cmd
echo INFO: loading user list... 1>&2
echo user-002
echo user-001
exit /b 0
```

Running `emit-ids.cmd | sort` sends only the user-ID lines through stdout; logs go to stderr. `1>&2` in CMD redirects stdout of that specific `echo` command to stderr, matching the Unix shell intent, though **CMD command parsing and escaping rules differ from Bash**.

### 13.1. Notes on Writing Batch Files as Libraries

A `.cmd` file can contain subroutines called with `call :label`, and a script calling another batch needs `call other.cmd` to resume afterward. Example:

```bat
@echo off
call :emit_data
exit /b %errorlevel%

:emit_data
echo INFO: generating data 1>&2
echo code-a
echo code-b
exit /b 0
```

The subroutine emits data only in the two `echo code-...` commands; the log line goes to stderr. `exit /b` propagates an error or success code per routine design. In complex batch files, `%ERRORLEVEL%` can be expanded early inside parenthesized blocks, so understand CMD rules before designing error handling.

**Never use `2>&1` to "improve debugging" on a data path:** it folds stderr into stdout and causes consumers to receive unwanted logs. To keep both streams, redirect them to two clearly named files.

### 13.2. Unicode Data and Encoding on Windows

CMD and native programs can be affected by code pages and encoding. Non-ASCII logs or Unicode data may be decoded incorrectly across the console, redirections, or downstream tools. Ensure the encoding emitted by the producer **matches the consumer**, especially for CSV/JSON. Never assume "stdout only contains data" is enough: **data format and encoding are also part of the pipeline contract**.

## 14. Testing Stdout, Stderr, and Exit Status Independently

When testing a function acting as a data source, perform at least three checks:

1. **stdout** must match the expected format/records exactly, with zero logs.
2. **stderr** contains only expected diagnostics (or is empty in silent mode).
3. **exit status** reflects success/failure and is never masked by a trailing log command.

### 14.1. Functional Test with a Sourced Library

Suppose you saved the `lib.sh` version from Section 9 in a test directory. This Bash script verifies that sourcing the library **prints no stdout**, and calling the logger does not pollute data:

```bash
#!/usr/bin/env bash
set -u

scratch=$(mktemp -d) || exit 1
trap 'rm -rf -- "$scratch"' EXIT

# Test 1: sourcing the library must leave stdout empty.
if ! ( . './lib.sh' ) > "$scratch/source.out" 2> "$scratch/source.err"; then
    printf 'FAIL: failed to load lib.sh\n' >&2
    exit 1
fi

if [ -s "$scratch/source.out" ]; then
    printf 'FAIL: lib.sh printed data when sourced\n' >&2
    exit 1
fi

# Source into current shell to use functions.
. './lib.sh' || exit 1

{
    log_info 'Starting tests'
    emit_names 'user-002' 'user-001'
} > "$scratch/data.out" 2> "$scratch/log.err"
rc=$?

printf '%s\n' 'user-002' 'user-001' > "$scratch/expected.out"

if [ "$rc" -ne 0 ]; then
    printf 'FAIL: producer code was not 0: %s\n' "$rc" >&2
    exit 1
fi
if ! cmp -s "$scratch/expected.out" "$scratch/data.out"; then
    printf 'FAIL: stdout mismatch; may contain banner/log\n' >&2
    exit 1
fi
if ! grep -q '^INFO: ' "$scratch/log.err"; then
    printf 'FAIL: missing INFO log on stderr\n' >&2
    exit 1
fi

printf 'PASS: clean stdout, separate stderr, right exit code\n'
```

This example targets **Bash on Unix with `mktemp`, `cmp`, `grep`, and `rm`**, run only in a test directory. `rm -rf` in the trap deletes only the **quoted temporary directory just created by `mktemp -d`**; never replace `scratch` with an unverified path.

In real test suites, also verify exact **line count** on stdout, ensure no ANSI control sequences or stray carriage returns appear, and confirm downstream parsers accept the full output.

### 14.2. Testing the Error Path

With `emit_names` from Section 9's library, calling with zero arguments must fail and **emit no data**:

```bash
if emit_names > "$scratch/error.out" 2> "$scratch/error.err"; then
    printf 'FAIL: succeeded with no names passed\n' >&2
    exit 1
else
    rc=$?
    printf 'Received expected error code: %s\n' "$rc" >&2
fi

if [ -s "$scratch/error.out" ]; then
    printf 'FAIL: function printed data despite reporting error\n' >&2
    exit 1
fi
```

This assumes execution continues **inside Section 14.1's script**, where `scratch` was already created and `lib.sh` sourced. If run standalone, create a proper temp workspace, source the functions, and clean up afterward.

In larger problems, decide whether a function may **emit partial data before failing**. If partial output is unacceptable, the caller must **write to a temporary file** and check status and postconditions before using or replacing the final output. Clean stdout alone does not prove complete data generation.

### 14.3. Testing PowerShell Without Mixing Streams

Assuming `Get-UserIds` is defined as in Section 12.1:

```powershell
$items = @(Get-UserIds -Verbose 4> '.\verbose-demo.log')

if ($items.Count -ne 2) {
    throw "Incorrect Success object count: $($items.Count)"
}

$expected = @('user-002', 'user-001')
for ($i = 0; $i -lt $expected.Count; $i++) {
    if ($items[$i] -ne $expected[$i]) {
        throw "Wrong data at element $i"
    }
}

'PASS: Success stream contains only the two user IDs'
```

`-Verbose` enables verbose output; `4>` routes that stream to a separate file. `@(...)` collects objects from the Success stream. Using `*>&1` or `2>&1` before collecting output would pull other streams into the result and break the test—which is why verifying the **actual data path** matters.

## 15. Advanced Cases: Progress Bars, Structured Data, and Log Levels

### 15.1. Progress Bars and Color Codes Can Also Pollute Data

Interactive tools often emit `\r` (carriage return), ANSI colors, or cursor-movement sequences to update terminal progress. If those bytes go to **stdout**, downstream programs reading the pipe or file cannot tell they were UI effects:

```sh
emit_json_bad() {
    printf 'Progress: 50%%\r'
    printf '%s\n' '{"id":"user-001"}'
}

emit_json_bad > './records.jsonl'
```

`records.jsonl` ends up starting with a non-JSON-Lines fragment that breaks downstream parsers. Inside `printf`, `%%` represents a literal percent sign.

The right approach is **never emitting progress to stdout**:

```sh
emit_json() {
    if [ -t 2 ]; then
        printf 'INFO: generating records...\n' >&2
    fi
    printf '%s\n' '{"id":"user-001"}'
}
```

Checking `[ -t 2 ]` displays progress only when stderr is attached to a terminal; if stderr is redirected to a log file, interactive progress can be skipped. Still, many CI systems want logs even when stderr is **not** a terminal: distinguish **regular diagnostics** from **interactive UI effects**, and expose configuration flags.

### 15.2. Multi-Line Data, JSON Lines, CSV, and NUL

There is no single definition of "clean stdout" for every function: clean means **conforming to the output contract**. For example:

| Data Contract | Valid Stdout Content | Risk If Logs Mix In |
|---|---|---|
| One value per line | `user-001` | Log is parsed as a value |
| CSV | Rows with exact column count and escaping | Log breaks CSV structure |
| JSON Lines | Each line is valid JSON | `INFO...` line breaks parser |
| Single JSON | One complete JSON document | Leading/trailing message causes syntax error |
| Byte stream | Exact bytes, no transcoding | Log prefix corrupts checksum or size |
| NUL-delimited records | Record bytes separated by `\0` | Text log breaks protocol framing |

POSIX `sh`/Bash can emit NUL directly with `printf '%s\0' "$value"` in supporting tools, yet you must **not** use command substitution or Bash variables to hold NUL bytes. For binary payloads, have producer and consumer exchange bytes **directly via pipes or file descriptors**.

### 15.3. Reducing Noise with `quiet` and `verbose` Without Altering Stdout

A data function can let callers control log verbosity:

```sh
QUIET=0

log_info() {
    [ "$QUIET" -eq 1 ] && return 0
    printf 'INFO: %s\n' "$*" >&2
}

emit_records() {
    log_info 'Generating data'
    printf '%s\n' 'rec-001' 'rec-002'
}
```

When `QUIET=1`, only log messages are suppressed; **stdout still emits both records**. Do not interpret quiet mode as "emit no data," as that breaks the producer contract.

**Note on global variables:** this simple example uses `QUIET` for clarity; real libraries should avoid mutating caller globals unintentionally. Pass flags via function parameters or document a designated configuration variable.

### 15.4. When Users Explicitly Request Merging Stdout and Stderr

A CLI may offer `--log-to-stdout` when a monitoring environment collects only stdout. That is a **different contract** from machine-readable output mode. Never allow `--json` and `--log-to-stdout` simultaneously if consumers require stdout to be pure JSON.

Example mode boundaries:

```text
tool --format jsonl       # stdout = JSONL only; stderr = diagnostics
tool --format text        # stdout = business text
tool --verbose            # stdout data unchanged; more stderr logs
tool --quiet              # stdout data unchanged; fewer stderr logs
tool --help               # stdout may hold usage because this is not data mode
```

`--help` is an example of an **intentional exception**: when the user asks for usage instructions, stdout carries help text per CLI convention. Do not generalize that every function or command must emit only one format in every mode.

## 16. Quick Troubleshooting Table

| Symptom | Common Cause | Fix |
|---|---|---|
| `INFO: ...` line sorted/filtered as a record | Logger uses `echo`/`printf` defaulting to stdout | Redirect **only log messages** to stderr |
| `value=$(func)` contains a banner | Function or sourced library emits stdout | Print nothing on load; move logs to stderr |
| Function reports success though middle step failed | Last command was a succeeding `printf` log | Save `$?` immediately; `return` error |
| Stdout clean yet pipeline returns `0` on producer error | Pipeline defaults to last consumer's code | Set policy; in Bash consider `pipefail`/`PIPESTATUS` |
| JSON output has syntax errors | Logs, ANSI colors, or progress sent to stdout | Separate streams, test with a parser |
| `2>&1` feeds logs into parser | Merged stderr into stdout before pipe | Do not merge in machine-readable mode |
| Captured via `local x=$(func)` yet misses failure | Declaration builtin masks substitution status | Separate declaration and assignment |
| PowerShell `return value` still includes earlier objects | PowerShell emits output from all uncaptured expressions | Suppress side-effect output; use Verbose/Information |
| `New-Item` adds extra object to output | Resource-creating cmdlet returns object on Success stream | Pipe to `Out-Null` or assign `$null = ...` if unneeded |
| `Write-Host` appears on screen though pipeline has data | `Write-Host` targets host/Information stream | Use `Write-Verbose`/`Write-Information` per caller needs |
| CMD batch prints progress into data file | `echo` defaults to stdout | Use `echo INFO... 1>&2` |
| Log file empty though producer wrote to stdout | Redirected `2>` only, while producer didn't use stderr | Fix producer; don't merge streams blindly |
| Script prints right data yet caller loses bytes/records | Command substitution strips trailing LF or pipeline cut early | Use streaming/appropriate protocol; check status |
| Logs from multiple jobs interleave | Multiple producers share stderr/log file | Add IDs/timestamps, serialize logging, or use structured logger |

### Pre-Publish Checklist for a Function or Library

1. Is the stdout format **accurately documented**?
2. On success, does stdout contain **any message** that is not data?
3. On error, does stderr give a clear diagnostic and does the function return a **nonzero code**?
4. Could a logger call **after a failing command** erase the original error code?
5. When sourcing the library, does it emit banners, run `cd`, or alter global descriptors?
6. Do child tools emit progress to stdout; are `--quiet` or `--no-progress` flags available?
7. With multi-stage pipelines, does the caller know **which command determines the exit status**?
8. In PowerShell, have side-effect objects been excluded from the Success stream?
9. If output is JSON/CSV/binary, do tests validate the **parser/bytes** rather than just line counts?

## 17. Practice Exercises with Answers

### Exercise A — Identifying Mixed Data

In POSIX `sh`:

```sh
get_numbers() {
    printf 'INFO: fetching numbers\n'
    printf '%s\n' 10 20 30
}

get_numbers | awk '{ sum += $1 } END { print sum }'
```

**Question:** why can a downstream tool compute the wrong result or treat the log as data?

**Answer:** `INFO: fetching numbers` is written to stdout, so `awk` receives it too. In the sample `awk` script, a non-numeric first field coerces to `0` under type conversion rules, causing the log to be **silently absorbed** instead of raising a clear error. Fix with `printf 'INFO: fetching numbers\n' >&2` and always validate stdout format rather than checking only the sum.

### Exercise B — Fixing a Function So Data and Logs Travel Separately

Original function:

```sh
get_codes() {
    echo 'Starting'
    echo 'code-002'
    echo 'code-001'
}
```

**Requirement:** use `printf` and prevent logs from entering `sort`.

**Answer:**

```sh
get_codes() {
    printf 'INFO: Starting\n' >&2
    printf '%s\n' 'code-002' 'code-001'
}

get_codes | sort
```

`sort` receives only the two records. The log still appears on the terminal without entering the function's stdout.

### Exercise C — Logger Masking an Error Status

```sh
read_data_bad() {
    false
    printf 'ERROR: cannot read data\n' >&2
}

read_data_bad
printf 'Received code: %s\n' "$?"
```

**Answer:** the code is normally **0** because the trailing `printf` succeeds. One fix:

```sh
read_data() {
    if ! false; then
        printf 'ERROR: cannot read data\n' >&2
        return 1
    fi
}
```

In real code, replace `false` with the actual read operation, check status immediately, and preserve needed error codes. Moving logs to stderr **is not enough** if the return logic remains wrong.

### Exercise D — What Does Command Substitution Capture?

```sh
get_mode() {
    printf 'INFO: selecting environment\n' >&2
    printf 'production\n'
}

mode=$(get_mode)
printf 'mode=<%s>\n' "$mode"
```

**Answer:** `mode` normally equals `production` with no `INFO` notice. The `INFO` message goes to stderr. The trailing newline of `printf 'production\n'` is stripped by command substitution per shell rules.

### Exercise E — Why Does `2>&1` Break a Pipeline?

```sh
emit_jsonl() {
    printf 'INFO: creating records\n' >&2
    printf '%s\n' '{"id":1}' '{"id":2}'
}

emit_jsonl 2>&1 | grep 'id'
```

**Question:** if `grep` happens to print only lines containing `id`, is merging the streams safe?

**Answer:** no. `grep`'s input still contains both logs and data; the current filter merely **accidentally dropped** the log line. If the log message later changes to include `id`, it will leak through. Better is `emit_jsonl | grep 'id'` when only data is wanted, or routing stderr to a separate diagnostic target.

### Exercise F — When Sourcing a Library Prints a Banner

Suppose the library file contains:

```sh
printf 'Library loaded\n'
normalize() { tr '[:upper:]' '[:lower:]'; }
```

Calling script:

```sh
. './lib.sh'
printf 'ABC\n' | normalize
```

**Answer:** the script's overall stdout can contain `Library loaded` **before** `abc`, because top-level library code executes immediately on load. Remove the banner, move it to stderr, or let callers explicitly call a logging function. Libraries should define functions without emitting data on load.

### Exercise G — Pipeline Status After Producer Failure

```sh
false | sort
printf 'Default pipeline code: %s\n' "$?"
```

**Answer:** in default POSIX `sh`/Bash, the code is usually **0** because `sort` receives no data yet exits successfully. In Bash, enabling `set -o pipefail` before the pipeline normally yields **1**. However, `pipefail` is not a universal POSIX `sh` feature and does not replace defining valid business status codes.

### Exercise H — Does PowerShell Need `Write-Output` to Emit Data?

```powershell
function Get-IdsBad {
    'INFO: starting'
    'id-001'
    return 'id-002'
}
```

**Answer:** `Write-Output` is not required to emit data. PowerShell automatically sends bare expressions to the Success stream, and `return` does not retract previously emitted output. This function returns all **three strings**. Route progress through `Write-Verbose` or `Write-Information` and keep only the two IDs on the Success stream.

### Exercise I — Output of `New-Item` in PowerShell

```powershell
function Get-ValuesBad {
    New-Item -ItemType Directory -Path '.\demo-dir' -Force
    10
    20
}
```

**Answer:** `New-Item` emits **a directory object** in addition to the two numbers, breaking `Get-ValuesBad`'s "numbers only" contract. If only the side effect is desired, use `New-Item ... -ErrorAction Stop | Out-Null` or `$null = New-Item ...`. Doing so does not remove the requirement to handle directory-creation errors.

### Exercise J — Writing Diagnostics in CMD

```bat
@echo off
echo INFO: fetching data
echo 100
echo 200
```

**Requirement:** fix so `program.cmd | sort` receives only numbers.

**Answer:** change the log line to `echo INFO: fetching data 1>&2`, keeping both numeric lines on stdout. Do not add `2>&1` before the pipe, as that merges logs back into data.

### Exercise K — Self-Testing a Stdout Policy

Write a test for a producer returning lines `alpha` and `beta` while sending an `INFO` message on stderr.

**Reference answer** in POSIX `sh` using dedicated test files:

```sh
producer() {
    printf 'INFO: generating\n' >&2
    printf '%s\n' 'alpha' 'beta'
}

producer > './actual.out' 2> './actual.err'
rc=$?
printf '%s\n' 'alpha' 'beta' > './expected.out'

if [ "$rc" -eq 0 ] &&
   cmp -s './expected.out' './actual.out' &&
   grep -q '^INFO: ' './actual.err'; then
    printf 'PASS\n'
else
    printf 'FAIL: data/log/status violated contract\n' >&2
    exit 1
fi
```

Run only inside a **new demo directory**; `actual.out`, `actual.err`, and `expected.out` are created/overwritten. For real test suites, use `mktemp` and a cleanup trap as in Section 14 to avoid collisions.

## 18. Conclusion and References

The golden rule: **data-producing functions must keep stdout as a stable API**, not a convenience dump for everything you want to see on screen. Once a function or library joins a pipeline, downstream commands consume every byte or object from the data channel and cannot distinguish records from log notices.

Remember these design decisions:

- **POSIX `sh`/Bash:** `printf '%s\n' data` for stdout; `printf 'INFO: ...\n' >&2` for diagnostics. Preserve argument boundaries with `"$@"`.
- **Shell libraries:** emit no banners during `.`/`source`, avoid silently altering the parent shell, and document function stdout and exit statuses.
- **Command substitution:** captures stdout only and strips trailing newlines; never use it to hold binary data.
- **Pipelines:** clean stdout does not ensure producer errors reached the caller; define an exit-status policy and consider `pipefail` and `PIPESTATUS` in Bash.
- **PowerShell:** the Success stream holds data/objects; `Write-Verbose`, `Write-Information`, and `Write-Warning` handle diagnostics. `return` does not retract prior output.
- **CMD:** redirect `echo` log statements individually to stderr with `1>&2`.
- **Testing:** compare **exact stdout**, verify stderr and **exit code**, and cover error paths, empty data, and structured output.

Applied consistently, the same function works both interactively in a terminal and as a clean source for `sort`, `grep`, JSON parsers, or complex pipelines without **corrupting data semantics**.

### Official Sources for Further Reading

- [GNU Bash Manual — Pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html).
- [GNU Bash Manual — Command Substitution](https://www.gnu.org/software/bash/manual/html_node/Command-Substitution.html).
- [GNU Bash Manual — Shell Functions](https://www.gnu.org/software/bash/manual/html_node/Shell-Functions.html).
- [GNU Bash Manual — Redirections](https://www.gnu.org/software/bash/manual/html_node/Redirections.html).
- [POSIX Shell Command Language — Redirection, Pipelines, Functions](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html).
- [Microsoft Learn — about_Output_Streams](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_output_streams).
- [Microsoft Learn — about_Redirection](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_redirection).
- [Microsoft Learn — about_Functions](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_functions).
- [Microsoft Learn — Write-Information](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/write-information).
- [Microsoft Learn — Windows Command Prompt / CMD reference](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd).
