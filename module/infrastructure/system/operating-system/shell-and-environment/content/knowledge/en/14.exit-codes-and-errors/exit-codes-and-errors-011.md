# Propagating Exit Codes from a Script to the Calling Program

## 1. Script Output Includes Both Data **and** Status

In automation, a script rarely runs in isolation: it is invoked by a terminal, another script, a CI runner, a task scheduler, or a process manager. The caller needs to know **whether the script completed properly** to decide whether to run the next step, report an error, or stop the workflow.

A script can write info to **stdout**, write errors to **stderr**, and simultaneously terminate with an **exit code** (*exit status*). These three items serve distinct roles:

- **stdout** typically contains result data, potentially piped downstream.
- **stderr** typically contains error messages, warnings, or diagnostics.
- **Exit code** is the status signal received by the calling environment when the process exits; **it does not automatically appear as a line of text on stdout/stderr**.

By standard convention on Unix and Windows, code **0** represents successful completion; a **non-zero** code represents an error or a special status defined by the program. The meaning of any specific code must come from the **script's contract** rather than guessing from the number alone.

This lesson belongs to the **Exit Codes and Errors** chapter of module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. It connects shells, quoting, environment variables, paths, pipelines, I/O streams, and process management, while comparing Bash, PowerShell, and `cmd.exe` for writing testable, safely automatable scripts.

### 1.1. Flow of an Exit Code

```mermaid
flowchart LR
    A["Calling program"] -->|"argv, stdin, environment"| B["Script"]
    B --> C["Commands / child processes"]
    C -->|"status to check"| B
    B -->|"stdout and stderr"| D["Data, logs"]
    B -->|"exit code upon exit"| A
    A --> E{"Code matches contract?"}
    E -->|"Yes"| F["Continue"]
    E -->|"No"| G["Report error / stop / bounded retry"]
```

Note: a failure in a **child command** does not automatically guarantee the **parent script's** final exit code will also be a failure. The parent script must include status-propagation logic if the outside caller needs to see that failure.

## 2. Define the Exit Code Contract Before Writing Code

A script might publish a code table like this:

| Code | Example Script Meaning |
| --- | --- |
| `0` | Processing completed as requested. |
| `1` | General processing failure, not further classified. |
| `2` | Invalid count or type of input arguments. |
| `3` | Unable to read required input file. |
| `7` | Child task failed to complete a mandatory step. |

The table above is only an **illustrative convention** for one script. Never assume all programs use the same codes. For example, some search utilities return `1` when **no matching results exist**, which can be a normal business outcome rather than an infrastructure failure.

A good contract answers:

1. What conditions count as success?
2. Which codes signify argument errors, data errors, system errors, or non-matching results?
3. Should the script propagate the **exact child program code**, or map it into the script's own code set?
4. Which codes may the caller retry, which must stop execution, and what should be logged?
5. Must stdout contain only machine-readable data while stderr contains only diagnostics?

On Unix, process status values observed by shells usually lie in the **0–255** range. Many shells such as Bash wrap numbers outside that range into this window. Never design a contract relying on huge integers being preserved intact across all operating systems.

### 2.1. Distinguishing Shell-Reserved Convention Codes

In Bash, code **126** usually indicates a command was found but could not be executed, while **127** usually indicates command not found. Codes of the form **128 + signal number** are often used by shells when a process is terminated by a signal (such as SIGTERM), though it is not a universal protocol across all programs.

When choosing custom application codes, avoid creating ambiguity with launch errors or signal terminations that the caller needs to distinguish.

## 3. Bash: `exit N` Propagates Status to the Calling Shell

Example content of `job.sh`:

```bash
#!/usr/bin/env bash

if (( $# != 1 )); then
    printf 'Cach dung: %s ok|fail\n' "${0##*/}" >&2
    exit 2
fi

case $1 in
    ok)
        printf 'Ket qua: OK\n'
        exit 0
        ;;
    fail)
        printf 'ERROR: vi du that bai\n' >&2
        exit 7
        ;;
    *)
        printf 'ERROR: che do khong ho tro: %s\n' "$1" >&2
        exit 2
        ;;
esac
```

The script only prints a message and exits; it modifies no files or services. Run from a Bash terminal:

```bash
bash ./job.sh ok
status=$?
printf 'Caller nhan ma: %s\n' "$status"
```

The expected value of `status` is **0**. Calling `bash ./job.sh fail` yields **7**; passing no arguments yields **2**.

`exit N` terminates the **running shell/script context** with code `N`. When invoked via `bash ./job.sh ...`, a child Bash process executes the script while the parent Bash terminal keeps running and reads the child process's status.

**Never type `exit 7` directly into an interactive terminal unless you intend to close your current shell.** Commands in the examples belong inside script files, or test with `bash -c 'exit 7'` so only a child Bash exits.

### 3.1. `exit` Without Arguments

In Bash, `exit` without a numeric argument normally uses the status of the **last executed command**. This is a convenience that easily becomes a bug:

```bash
# Illustrating logic that can propagate the wrong code:
bash -c 'exit 7'
printf 'Da xong buoc con\n'
exit
```

If those lines are in a **separate script**, `printf` can succeed and set the most recent status to 0; the final `exit` then no longer returns `7` from the child Bash.

To ensure status is never lost, **save the code right after the critical command** and then explicitly run `exit "$status"`.

## 4. `$?` Changes Easily: Save Before Logging

In Bash, `$?` is the special parameter holding the status of the most recently completed foreground command/pipeline. Any `printf`, assignment, condition, or other call can alter the status seen by the next `$?` expansion.

**Wrong when trying to propagate the original error:**

```bash
bash -c 'exit 7'
printf 'Loi da duoc ghi vao log\n' >&2
printf 'Status luc nay: %s\n' "$?"
```

The printed status is usually **0**, from `printf` rather than the child Bash.

**Right: save once, reuse for both logging and exiting:**

```bash
bash -c 'exit 7'
child_status=$?

printf 'Child status: %s\n' "$child_status" >&2
# Inside a separate script:
# exit "$child_status"
```

In the latter example, `child_status` stays 7 even though subsequent `printf` commands succeed. When placed in a script, `exit "$child_status"` passes the original failure back to the calling program.

### 4.1. `if command` Handles Status Deliberately

You do not need to read `$?` in the success branch if you only distinguish success from failure:

```bash
if bash -c 'exit 7'; then
    printf 'Child thanh cong\n'
else
    child_status=$?
    printf 'Child that bai: %s\n' "$child_status" >&2
    # Inside a separate script: exit "$child_status"
fi
```

In the `else` branch, placing `child_status=$?` **at the very top** captures the status of the just-evaluated condition.

Never write `if ! command; then code=$?` if you want the **original error code**: `!` inverts the status before `$?` is read, so the value is no longer `command`'s code.

### 4.2. Why Not Just Use `set -e`?

`set -e` (*errexit*) can cause Bash to exit on certain command failures, yet its behavior depends on whether commands sit in `if`, `while`, `&&`/`||` lists, pipelines, subshells, or command substitutions. It does not replace an **error-code contract** and explicit error handling.

In scripts invoking multiple tools—especially when logging, retrying, or translating error codes—manage status with `if ...; then ... else ... fi` or capture the code immediately after each call before deciding on `exit`. If a project uses `set -e`/`set -u`, carefully verify how they interact with error-handling blocks.

## 5. Propagating Child Errors: Pass Through or Map the Code?

Suppose a script has a mandatory step. That step may be an external program, a child script, or a function in the same script. When the mandatory step fails, the parent script has two common choices:

1. **Pass the child code through verbatim:** `exit "$child_status"` so the caller knows the exact code returned by the child command.
2. **Map the code:** use a dedicated code, such as `exit 7` meaning "data processing step failed," while logging the original code to stderr for investigation.

Choose a consistent policy and document it clearly in the script's interface docs. Never claim "returns child exit code" while silently turning every error into code 1.

### 5.1. Bash Pattern Passing Through the Original Code Without Losing Logs

The following is the **content of a separate script**:

```bash
#!/usr/bin/env bash

run_step() {
    printf 'DATA: phan ket qua\n'
    printf 'ERROR: buoc xu ly chua hoan tat\n' >&2
    return 7
}

if run_step; then
    printf 'Buoc xu ly thanh cong\n' >&2
    exit 0
else
    child_status=$?
    printf 'Buoc xu ly loi, ma=%s\n' "$child_status" >&2
    exit "$child_status"
fi
```

`run_step` returns 7; the script captures it, logs a message, and exits with 7. **Having data on stdout does not prove the job finished:** a producer can emit partial output before failing. The caller must check the exit code before publishing output.

### 5.2. Bash Pattern Mapping Status While Keeping the Original Code in Logs

```bash
#!/usr/bin/env bash

if bash -c 'exit 42'; then
    exit 0
else
    child_status=$?
    printf 'Child exit=%s; script maps to 7\n' "$child_status" >&2
    exit 7
fi
```

Here, the child Bash exits 42, while the **parent script's** caller receives **7** because the script defines a dedicated code. This is valid when the contract documents code 7 as a mandatory step failure, while operators still need the log to see the actual child code.

### 5.3. Do Not Use `|| true` to Mask Errors Without a Policy

```bash
# Choice must be intentional:
bash -c 'exit 7' || true
printf 'Status duoc quan sat: %s\n' "$?"
```

The output is usually 0 because `true` replaced the failure status with success. This pattern is appropriate only when **failure of that step is explicitly accepted**; never use it to "fix" a failing pipeline or CI task without finding the root cause.

## 6. `return`, `exit`, Execution, and `source` Are Not the Same

| Bash Mechanism | Primary Effect | Who Receives the Status? |
| --- | --- | --- |
| `return N` inside a function | Exits the function, returns `N` to the function call | The script/shell running the function |
| `exit N` in a standalone script | Terminates the shell process running the script | The parent process or calling shell |
| Script ends without `exit` | Usually uses the status of the last command run | The script's caller |
| `source file.sh` or `. file.sh` | Runs content in the current shell context | `source` has a status; **no separate script process** |
| `bash file.sh` | Runs script in a newly spawned Bash process | Parent shell observes the child Bash's code |

### 6.1. Functions Use `return`, Scripts Decide `exit`

```bash
check_input() {
    if (( $# != 1 )); then
        printf 'Can dung mot tham so\n' >&2
        return 2
    fi
    return 0
}

if check_input; then
    printf 'OK\n'
else
    status=$?
    printf 'check_input failed: %s\n' "$status" >&2
    # If this is a mandatory step in the script: exit "$status"
fi
```

A function can report errors to the **enclosing script** via `return`. `return 2` itself does not terminate the parent script; if the script then logs success and exits 0, the function's failure is still masked. The script must actively decide the final status.

### 6.2. Be Careful When a Script Is `source`d

Unlike `bash ./library.sh`, `source ./library.sh` executes inside the **caller's own shell**. If a sourced file runs `exit 7`, it can terminate the caller's entire shell—usually not what a file declaring helper functions is meant to do.

Therefore:

- **Shell library** files should define functions and use `return` in valid contexts, never calling `exit` casually.
- **Standalone entrypoint** files are responsible for deciding `exit N`.
- To run arbitrary code in its own process, invoke `bash ./script.sh` instead of sourcing it, then inspect `$?`.

In Bash, top-level `return` is valid only when sourced or in permitted contexts; placing `return` carelessly in a script executed as its own program usually causes a usage error.

### 6.3. Command Groups and Subshells

Parentheses create a subshell context in Bash:

```bash
(
    printf 'Subshell bat dau\n'
    exit 7
)
status=$?
printf 'Shell cha van chay, status=%s\n' "$status"
```

- `exit 7` inside parentheses only exits the subshell, without closing the parent Bash terminal.

- Conversely, brace groups `{ ...; }` do not create a new shell process, so `exit` inside them affects the current script/shell context.

Identify **which context the code runs in** before concluding who will receive the exit code.

## 7. Pipeline Error Codes Are Not Always the Producer's Error Code

A Bash pipeline runs multiple stages concurrently. Under common default settings, the **entire pipeline's** status equals the final stage's status, even when the first stage failed.

```bash
false | true
pipeline_status=$?
printf 'Mac dinh Bash: %s\n' "$pipeline_status"
```

In Bash without `pipefail`, this usually prints **0**. If a script uses pipelines to transform or export data, that `0` can hide a producer failure.

### 7.1. Capture `PIPESTATUS` Immediately After the Pipeline

```bash
false | true
stages=( "${PIPESTATUS[@]}" )
printf 'Stage 1=%s; Stage 2=%s\n' "${stages[0]}" "${stages[1]}"
```

Bash's special array `PIPESTATUS` holds each stage's status. After the pipeline above, the expected values are **1** and **0**. Copy the array **before running `printf` or any other command**, because running a new command updates `PIPESTATUS`.

Example script rejecting output if any critical stage fails:

```bash
#!/usr/bin/env bash

bash -c 'printf "partial\n"; exit 7' | grep 'partial'
stages=( "${PIPESTATUS[@]}" )

if (( stages[0] != 0 )); then
    printf 'Producer failed: %s\n' "${stages[0]}" >&2
    exit "${stages[0]}"
fi
if (( stages[1] != 0 )); then
    printf 'Filter failed: %s\n' "${stages[1]}" >&2
    exit "${stages[1]}"
fi
exit 0
```

In the example, `grep` matches data and can return 0, yet the producer returned 7; the script's caller receives **7**.

### 7.2. `pipefail` Makes Aggregate Status Reflect Pipeline Failures

```bash
(
    set -o pipefail
    false | true
    pipeline_status=$?
    printf 'Co pipefail: %s\n' "$pipeline_status"
)
```

With `pipefail` enabled, Bash returns the status of the **rightmost stage with a non-zero code**, or 0 if every stage succeeds. This helps when you only need to know whether the pipeline had an error; when you need to know *which specific stages failed*, use `PIPESTATUS`.

**Do not assume `pipefail` exists in every `/bin/sh`**, or that a non-zero pipeline always means bad source data: for instance, a consumer closing a pipe early can trigger `SIGPIPE` in the producer. Understand each program's contract.

### 7.3. Logging and Redirection Do Not Fix Pipeline Codes

```bash
bash -c 'printf "partial\n"; printf "ERROR\n" >&2; exit 7' \
    2> 'producer-errors.log' | grep 'partial'
stages=( "${PIPESTATUS[@]}" )
```

Redirecting the producer's stderr to a file **keeps stdout clean**, yet does not automatically make the final pipeline status equal 7. The code still must be checked and propagated to the parent script when required.

This example creates or overwrites `producer-errors.log`; run only in a scratch directory and never overwrite important logs.

## 8. Final Cleanup and Logging Must Not Erase the Original Error Code

A script often needs to delete temp resources, close connections, or log summaries before exiting. If cleanup/logging runs **after a failing command**, the script's final status can accidentally become 0 or the cleanup command's code.

### 8.1. `trap EXIT` Pattern in Bash

Content of a standalone script:

```bash
#!/usr/bin/env bash

on_exit() {
    original_status=$?
    printf 'Ket thuc job, exit=%s\n' "$original_status" >&2
    # Appropriate cleanup operations can be added here.
    exit "$original_status"
}

trap on_exit EXIT

bash -c 'exit 7'
child_status=$?
exit "$child_status"
```

`trap on_exit EXIT` tells Bash to run the function as the shell prepares to exit. Inside the function, **save `$?` first thing** and then `exit "$original_status"` so diagnostic operations do not overwrite the code.

Notes:

- This is a **Bash pattern**; in other shells, check their trap syntax and semantics.
- Cleanup commands can also fail. Decide whether a cleanup failure should override the primary error code or merely be logged additionally.
- Avoid destructive cleanup until paths, ownership, and temporary resource scopes are verified.
- Under `set -e`, also design for cleanup failures rather than assuming traps always run smoothly.

### 8.2. Prefer Preserving the Original Code When That Is the Contract

Suppose a producer returns **7** and subsequent logging returns **0**. If the script contract requires "propagate producer error," the final result must be **7**. If the script returns 0 merely because logging succeeded, the caller falsely concludes the main task finished.

Conversely, if the main task succeeded yet a **mandatory** cleanup step failed, some applications must return the cleanup error. That is a design decision to publish explicitly, not something derived automatically from shell syntax.

## 9. Background Processes: Successful Launch Is Not Successful Completion

In Bash, `&` launches a command **asynchronously**. The status of **launching in the background** is not the background process's final exit code:

```bash
bash -c 'exit 7' &
child_pid=$!

if wait "$child_pid"; then
    printf 'Background child thanh cong\n'
else
    child_status=$?
    printf 'Background child loi: %s\n' "$child_status" >&2
    # Inside a separate script: exit "$child_status"
fi
```

In the example:

- `$!` holds the PID of the most recent background job/process in shell context.
- `wait "$child_pid"` waits for the specified process to exit and reports the status observed by Bash.
- Capture `wait`'s status **immediately when it completes**, before running any other call.

Never write `command &; exit 0` assuming background work is done: the parent script can exit before the child job finishes. When waiting for **multiple** jobs, store each job's PID, wait on all required jobs, and aggregate failures per policy.

### 9.1. A Single `wait` Does Not Prove Every Job Succeeded

```bash
#!/usr/bin/env bash

bash -c 'exit 0' &
pid_a=$!
bash -c 'exit 7' &
pid_b=$!

if wait "$pid_a"; then
    status_a=0
else
    status_a=$?
fi

if wait "$pid_b"; then
    status_b=0
else
    status_b=$?
fi

printf 'A=%s; B=%s\n' "$status_a" "$status_b" >&2
if (( status_a != 0 )); then exit "$status_a"; fi
if (( status_b != 0 )); then exit "$status_b"; fi
exit 0
```

The script propagates code **7** to the caller because job B failed, even though job A succeeded. When using argumentless `wait` or other waiting patterns, read the shell's exact contract; **never assume you automatically receive a per-job status list**.

### 9.2. `exec` Replaces the Current Process

In Bash, the `exec` builtin replaces the shell process with the target program; once replaced successfully, the exit code observed by the caller comes from the replacement process.

```bash
#!/usr/bin/env bash

# In a dedicated entrypoint, replace the shell with the child program:
exec bash -c 'exit 7'
```

When using `exec` to launch a daemon or main program, **no Bash commands normally execute after a successful `exec`**. Do not place status-capture or cleanup logic after `exec` expecting it to run. Design process, signal, and log management separately for the replacement program.

## 10. PowerShell: Use `exit N` to Return Codes to the Calling Process

PowerShell distinguishes the **PowerShell process exit code** from **operation status within a PowerShell session**, especially when invoked via `pwsh -File` versus executed inside an existing session.

Create `job.ps1`:

```powershell
param(
    [string]$Mode = 'ok'
)

switch ($Mode) {
    'ok' {
        Write-Output 'Ket qua: OK'
        exit 0
    }
    'fail' {
        [Console]::Error.WriteLine('ERROR: vi du that bai')
        exit 7
    }
    default {
        [Console]::Error.WriteLine("Che do khong ho tro: $Mode")
        exit 2
    }
}
```

When run as a new PowerShell process using **PowerShell 7+**:

```powershell
pwsh -NoProfile -File ./job.ps1 fail
$code = $LASTEXITCODE
Write-Output "Caller nhan ma: $code"
```

`$code` is expected to be **7**, because `job.ps1` called `exit 7`. On Windows with **Windows PowerShell 5.1**, the binary is usually `powershell.exe` instead of `pwsh`:

```powershell
# Run when Windows PowerShell is available:
# powershell.exe -NoProfile -File ./job.ps1 fail
# $code = $LASTEXITCODE
```

`./job.ps1` is valid only if the file exists and the session has access permissions. Windows script execution policies can affect launching `.ps1` files; never blindly weaken security policies to bypass unclear errors.

### 10.1. `-File` and `-Command` Do Not Share Identical Implicit Contracts

When a PowerShell process is invoked with `-File`:

- If the script runs a valid `exit N`, the process uses **N** as its exit code per version/host behavior.
- If the script finishes normally without `exit`, process status is usually **0**, even if **non-terminating errors** occurred without halting the script.
- If an unhandled terminating error stops script execution, the process usually returns **1**.

`-Command` mode has its own rules tied to the success of the last statement or `exit N`; never assume a command string passed to `-Command` and a script file run via `-File` always return the same code without an explicit `exit`.

**Rule for automation:** for programs with an explicit exit-code contract, put an intentional `exit <code>` in the entrypoint rather than relying on implicit host status.

### 10.2. Calling PowerShell from Bash

On a machine with PowerShell 7 and `pwsh` in PATH:

```bash
pwsh -NoProfile -File ./job.ps1 fail
status=$?
printf 'Bash nhan ma tu pwsh: %s\n' "$status"
```

Bash sees the **exit code of the `pwsh` process**, not the child PowerShell's internal `$?` or `$LASTEXITCODE` directly. If the PowerShell script exits with `exit 7`, `status` in Bash is usually 7.

## 11. PowerShell: `$?` Differs from `$LASTEXITCODE`

| PowerShell Variable | Meaning |
| --- | --- |
| `$?` | Boolean indicating whether the most recent PowerShell operation succeeded per PowerShell semantics. |
| `$LASTEXITCODE` | Exit code of the most recent **native** program invoked via supported mechanisms (and scripts using `exit`). |
| `$Error` | Collection of error records, **not** an integer process exit code. |

A succeeding cmdlet after a native call can set `$?` to `$true` while `$LASTEXITCODE` still retains the earlier native program's error code. Therefore, identify **which kind of command** ran before picking a status variable.

### 11.1. Propagating a Native Program's Exact Exit Code

In a PowerShell entrypoint file, once `$ToolPath` has been verified by your organization:

```powershell
# Structural pattern: run only when $ToolPath is assigned
# to a real, trusted executable.
#
# & $ToolPath --version
# $childStatus = $LASTEXITCODE
# if ($childStatus -ne 0) {
#     [Console]::Error.WriteLine("Native tool failed: $childStatus")
#     exit $childStatus
# }
# exit 0
```

The crucial line is `$childStatus = $LASTEXITCODE` **immediately after the native command**, before another native call runs. `Write-Output` or `Write-Error` afterward can change `$?`, while `$childStatus` keeps the captured code.

PowerShell 7 includes settings governing how native exit codes surface as PowerShell errors, such as `$PSNativeCommandUseErrorActionPreference` in supporting versions. Verify version and policy; **never assume a native program returning code 7 automatically throws an exception to `catch` in every PowerShell version**.

### 11.2. Cmdlet Errors: `-ErrorAction Stop`, `try/catch`, and `exit`

Example `read-input.ps1`:

```powershell
param(
    [string]$InputPath = './input.txt'
)

try {
    $content = Get-Content -LiteralPath $InputPath -ErrorAction Stop
    $content | Write-Output
    exit 0
}
catch {
    [Console]::Error.WriteLine(
        "Khong doc duoc input: $($_.Exception.Message)"
    )
    exit 3
}
```

For cmdlets supporting `-ErrorAction`, `Stop` forces applicable non-terminating errors to behave as terminating errors so `catch` intercepts them. Thus the script returns code 3 for file-read errors instead of printing an error record and continuing as if the task succeeded.

**Limitation:** if the source data has an unexpected format, reading the file successfully does not prove valid business processing. Returning 0 should happen only after **all mandatory steps** complete and pass validation.

### 11.3. In Error Handling, `throw` and `exit N` Serve Different Purposes

- `throw` signals a terminating error inside PowerShell, useful for function call flows and `try/catch`. When unhandled and terminating `pwsh -File`, the process code is usually 1.

- `exit N` in a script/entrypoint specifies the **exact exit code** for the caller; this is especially useful when workflows distinguish codes 2, 3, and 7.

- `Write-Error` by default emits a **non-terminating error**; merely emitting an error record does not guarantee `pwsh -File` returns a non-zero code as CI expects.

Decide whether a layer should **return/throw errors to a PowerShell caller** or whether an entrypoint is responsible for **converting errors into exit codes for external processes**. Never call `exit` inside library functions: `exit` can terminate a much wider scope than the caller intended.

## 12. Windows `cmd.exe` and Batch: Use `exit /b N`

Windows `.bat`/`.cmd` batch files have different syntax and control mechanisms from Bash/PowerShell. To return a code from a **batch file** to its calling environment, usually use:

```bat
@echo off
rem Noi dung tep job.cmd:
if "%~1"=="ok" (
    echo Ket qua: OK
    exit /b 0
)

echo ERROR: vi du that bai 1>&2
exit /b 7
```

- `exit /b 7` exits the batch context and returns code **7** to the caller (or returns per `CALL`).

- `exit 7` without `/b` can **terminate the entire `cmd.exe` process**, not just return from the batch file. This is a critical distinction when running inside an open CMD session.

- `%~1` is the batch's first positional argument with surrounding quotes stripped per batch syntax; it is neither Bash's `$1` nor PowerShell's `param(...)`.

### 12.1. Parent Batch Uses `CALL` and Captures `ERRORLEVEL`

Suppose `caller.cmd` contains:

```bat
@echo off
call job.cmd fail
set "JOB_STATUS=%ERRORLEVEL%"
echo Child returned %JOB_STATUS%
exit /b %JOB_STATUS%
```

In this example, `CALL` allows the parent batch to resume after `job.cmd` exits; `%ERRORLEVEL%` reads the previous command's status into `JOB_STATUS`. Then `exit /b %JOB_STATUS%` propagates that status to the parent batch's caller.

In batch files, **`%VARIABLE%` expansion inside parenthesized blocks can happen before each command executes**. Therefore, the snippet above intentionally keeps steps **outside a shared parenthesized block**. If processing inside blocks is needed, understand delayed expansion and `cmd.exe` variable rules to avoid reading stale values.

### 12.2. `if errorlevel N` Does Not Mean "Equal to N"

In standard batch scripts, `if errorlevel 1` checks **error code greater than or equal to 1**, not strictly equal to 1:

```bat
rem Sau khi da co JOB_STATUS:
if errorlevel 1 echo Da gap mot ma loi >= 1
```

To compare a specific code, use the captured data and appropriate comparison syntax. In particular, never port `if errorlevel` logic straight to Bash or PowerShell: both the variable names and comparison rules differ.

## 13. Callers and CI: Failures Must Propagate Through Every Layer

In an automation pipeline, a program may be wrapped across multiple layers:

```mermaid
flowchart TD
    CI["CI runner / task scheduler"] --> W["Wrapper script"]
    W --> C["Child program"]
    C -->|"error code 7"| W
    W -->|"must choose final code"| CI
    CI --> R{"Evaluate step status"}
    R -->|"Non-zero"| E["Mark failed / block next step"]
    R -->|"0"| S["Continue per configuration"]
```

If the child program returns 7 yet the wrapper logs a message and exits 0, the CI runner usually sees only the **wrapper's 0**, completely unaware of the original failure. Therefore, the exit-code contract must be preserved at **every layer**.

### 13.1. Bash Wrapper Pattern Returning the Original Error

Example `ci-wrapper.sh`, assuming `job.sh` from section 3 exists:

```bash
#!/usr/bin/env bash

if bash ./job.sh fail; then
    printf 'Job thanh cong\n' >&2
    exit 0
else
    job_status=$?
    printf 'Job that bai, ma=%s\n' "$job_status" >&2
    exit "$job_status"
fi
```

When running `bash ./ci-wrapper.sh`, the caller receives code **7**, because the wrapper **does not turn the logging command's status into the job's result**.

If a wrapper runs multiple mandatory steps, decide which code takes precedence: first failure, last failure, or a dedicated composite code. Whichever you choose, avoid exiting 0 when the actual workflow failed, unless policy explicitly permits ignoring that error.

### 13.2. `tee` and `|| true` Can Falsify Status Reported to CI

An error-prone pattern:

```bash
# Anti-pattern; do not use to conclude the job succeeded:
# bash ./job.sh fail 2>&1 | tee job.log
# printf 'Da luu log\n'
```

When `pipefail` is disabled in Bash, the pipeline usually returns `tee`'s code; if `tee` succeeds, the job's code 7 gets masked. The subsequent `printf` changes `$?` yet again.

Pattern checking each stage, placed **in a separate script**:

```bash
#!/usr/bin/env bash

bash ./job.sh fail 2>&1 | tee 'job.log'
stages=( "${PIPESTATUS[@]}" )

if (( stages[0] != 0 )); then
    printf 'Job failed: %s\n' "${stages[0]}" >&2
    exit "${stages[0]}"
fi

if (( stages[1] != 0 )); then
    printf 'Log writer failed: %s\n' "${stages[1]}" >&2
    exit "${stages[1]}"
fi

exit 0
```

This snippet checks **both the job and `tee`**; if the job fails, propagate the job's code; if the job succeeds yet log writing fails, propagate the log-writer's code. It illustrates a **prioritize job error** policy. Another workflow might choose a different priority, provided it states so clearly.

Using `2>&1` for combined logs can **mix result data with error messages**; if downstream expects clean JSON/CSV, keep data and log paths separate. `tee 'job.log'` also **creates or overwrites the file**: never test against critical unbacked logs.

### 13.3. Watch Out for Conditional Chains

```bash
# Example masking error because the print command succeeded:
bash -c 'exit 7' && printf 'OK\n' || printf 'FAILED\n'
printf 'Trang thai sau cung: %s\n' "$?"
```

`printf 'FAILED\n'` usually succeeds and returns 0. Thus `$?` at the end no longer reflects the child Bash's failure. This pattern does not guarantee CI receives code 7. When preserving failures, save the error in a variable and call `exit "$status"` in the entrypoint.

### 13.4. Beyond Exit Codes: Verify Output Completeness

A producer can write partial CSV/JSON into a file before failing. If the wrapper checks only that the file is **non-empty** and publishes it, data may be incomplete. When publishing artifacts:

1. Write to **staging** in a location with controlled permissions and naming.
2. Verify exit codes of all mandatory steps, including pipeline producers and filters.
3. Validate content, format, and integrity appropriate for the task.
4. Only then move the data to the published location via a safe mechanism.

Exit codes are a necessary condition of an automation contract, yet do not replace data and permission checks.

## 14. Testing the Caller: Observe the **Code**, Not Just Text

A solid test verifies both **output** and the **actual exit code received by the calling program**. For `job.sh` from section 3, you can test modes independently:

```bash
for mode in ok fail unknown; do
    if bash ./job.sh "$mode"; then
        status=0
    else
        status=$?
    fi
    printf 'Mode=%s; status=%s\n' "$mode" "$status"
done
```

Expected codes:

| Call | Code Received by Parent Bash |
| --- | --- |
| `bash ./job.sh ok` | `0` |
| `bash ./job.sh fail` | `7` |
| `bash ./job.sh unknown` | `2` |
| `bash ./job.sh` | `2` |

Note that the example loop does not invoke the missing-argument case; the last row of the table can be tested separately.

### 14.1. Testing Output and Errors Independently

In the exercise directory:

```bash
bash ./job.sh fail > 'job-stdout.log' 2> 'job-stderr.log'
status=$?
printf 'Ma sau chuyen huong: %s\n' "$status"
```

The code is still expected to be **7**: redirecting stdout/stderr to files does not alter the exit code. However, if **setting up redirection** fails due to permissions or invalid paths, the script may **never run**, and the observed code may come from the redirection error rather than `job.sh`'s business logic.

Because `>`/`2>` create or truncate files, use only exercise log files and never overwrite real data.

### 14.2. Testing PowerShell from a Parent Process

Once `pwsh` and `job.ps1` exist:

```powershell
pwsh -NoProfile -File ./job.ps1 ok
$okCode = $LASTEXITCODE

pwsh -NoProfile -File ./job.ps1 fail
$failCode = $LASTEXITCODE

Write-Output "OK=$okCode; FAIL=$failCode"
```

Expected output is **OK=0; FAIL=7**. Do not verify merely by looking for the word `ERROR`: a log line can print while the entrypoint still exits successfully if it fails to report the error explicitly.

## 15. Diagnostic Table for Exit Code Propagation Bugs

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Child job failed yet wrapper reported 0 | Wrapper logged or ran a succeeding command after the job | Save code right after the job; finish with `exit "$status"`. |
| Bash `$?` no longer holds the expected code | Another command ran after the step to check | Capture status immediately, or use `if command; then ... else ...`. |
| `if ! command` lost original code | `!` inverted the status | Use `if command; then ... else status=$?; ... fi`. |
| Function returned non-zero yet script reported 0 | `return` returns to caller inside script without ending script | Script must check function result and decide `exit`. |
| Entire terminal closed when using library script | Sourced file contained `exit` | Separate standalone scripts from sourced files; prefer `return` in functions. |
| Pipeline reported 0 despite producer failing | Bash defaulted to the final stage | Use `pipefail` or capture `PIPESTATUS`. |
| Adding `tee` made CI report success | `tee` returned 0 and masked job failure | Capture per-stage statuses and choose final code. |
| Script with `trap` turned exit code into 0 | Original error wasn't saved or cleanup changed status | Capture `$?` at start of trap; `exit "$original_status"` per contract. |
| Background command failed yet script reported 0 | Checked launch status only, didn't wait for process | Save PID and check `wait "$pid"`. |
| `Write-Error` appeared yet `pwsh -File` returned 0 | Non-terminating PowerShell error allowed entrypoint to finish | Use `-ErrorAction Stop`/`try-catch` or explicit `exit N`. |
| `$LASTEXITCODE` looks stale | Just ran a PowerShell cmdlet, not a new native command | Capture right after the target native command. |
| Parent batch did not propagate code properly | Missing `CALL`, read `ERRORLEVEL` late, or inside early-expanded block | Use `CALL`, save status immediately, and `exit /b N`. |
| Caller failed to run script at all | Bad path, shebang, execute permission, or redirection setup error | Distinguish **launch** failures from application codes after starting. |

### 15.1. Questions to Answer Before Fixing a Bug

1. **Who is the caller?** Bash, PowerShell, `cmd.exe`, service manager, or CI runner?
2. **Does the script run in its own process or shared scope?** Invoked via `bash script.sh`, `source`, `pwsh -File`, or another mechanism?
3. **Which child command actually failed?** What was its code, and does it have application-specific meaning?
4. **Did any other command execute between the failing command and the status check?**
5. **Are there pipelines, `tee` logging, background jobs, or cleanup traps?**
6. **Should the script preserve the child code verbatim or map it to a custom code?** Does the caller understand that convention?
7. **Is output complete?** Could partial data exist even though the script exited with an error?

Analyze **exit codes and stderr streams** together: stderr explains the cause, while the exit code is the control signal. Never rely solely on one of them to infer business state.

## 16. Self-Check Exercises and Answers

### Exercise A — Failure Turning into Success

Suppose a Bash script contains:

```bash
bash -c 'exit 7'
printf 'Da ghi log\n'
exit
```

**Question:** Is the caller guaranteed to receive 7?

**Answer:** No. `printf` usually returns 0, so argumentless `exit` can propagate 0. Fix by saving `status=$?` right after the child Bash, then calling `exit "$status"` after logging.

### Exercise B — `return` Differs from `exit`

```bash
check() {
    return 3
}

check
printf 'Van chay tiep\n'
```

**Answer:** `return 3` exits the function, not terminating the whole script with code 3. If the script ends right after `printf`, the final code can be 0. The script's caller sees the failure only if the script inspects `check`'s outcome and propagates it via `exit` or exits with an error status as designed.

### Exercise C — Condition with `!`

```bash
if ! bash -c 'exit 7'; then
    status=$?
    printf 'status=%s\n' "$status"
fi
```

**Answer:** In this branch, `status` is usually **0** because `!` inverted status 7 into success. To capture **7**, write `if bash -c 'exit 7'; then ... else status=$?; ... fi`.

### Exercise D — Pipeline Masking Producer Failure

```bash
false | true
status=$?
printf 'Pipeline=%s\n' "$status"
```

**Answer:** In default Bash without `pipefail`, usually **0** because `true` is the last stage. With `pipefail` enabled, the pipeline returns **1**. To observe both codes, capture `PIPESTATUS` right after the pipeline.

### Exercise E — `tee`'s Code or the Job's Code?

A script runs a job failing with code 7 and pipes stdout/stderr through a succeeding `tee`. If you only read `$?` of the pipeline in default Bash, what code might you get?

**Answer:** You can receive **0** from `tee`. You must capture `PIPESTATUS`; selecting the final code depends on policy, such as prioritizing the job's code if non-zero, then checking `tee`'s code.

### Exercise F — Background Job

```bash
bash -c 'exit 7' &
pid=$!
wait "$pid"
status=$?
printf 'Background status=%s\n' "$status"
```

**Answer:** Expected **7**. The key point is that `wait "$pid"` observes the background process's status; `&` alone does not automatically pass the job's completion code to the parent script.

### Exercise G — PowerShell Non-Terminating Error

A script `job.ps1` runs `Write-Error 'bad input'` and finishes without an explicit `exit`. Can you rely on red terminal text to guarantee `pwsh -File` returns a non-zero code?

**Answer:** No. Non-terminating PowerShell errors can let the script keep running and complete normally. For an explicit failure contract, use `-ErrorAction Stop`/`try-catch` or set `exit N` at the entrypoint.

### Exercise H — Native Command in PowerShell

A native program returns code 7, followed by a succeeding `Write-Output`. To propagate code 7 to PowerShell's caller, what should you do?

**Answer:** Capture `$childStatus = $LASTEXITCODE` **immediately after the native command**, then call `exit $childStatus` in the script entrypoint when preserving the code. Never use `$?` after `Write-Output` in place of the native code.

### Exercise I — Batch Returning to Caller

A `job.cmd` file is called by a parent batch via `CALL`. To exit the job with code 7 without closing the running `cmd.exe` session, what should you use?

**Answer:** Use `exit /b 7`. The parent batch saves `%ERRORLEVEL%` right after `CALL` and propagates it with `exit /b %JOB_STATUS%` when that is its contract.

### Exercise J — Right Code Yet Incomplete Data

An export step writes 30% of a report and returns code 7. A downstream filter processes that 30% and returns 0. Should you publish the output file because it is non-empty?

**Answer:** No. Verify the producer's status and every mandatory step before publishing. Use staging and completeness/format validation; never infer success solely from existing output data or the last filter's status.

## 17. Checklist for Designing Reliable Exit Code Propagation

- **Clear contract:** what does code 0 mean, how are non-zero codes classified, and is "no results" an error?
- **Process boundary:** is the script run standalone, sourced, in a subshell, via `exec`, or in the background? Who receives the final code?
- **Bash:** is `$?` saved right after required commands? Is `exit "$status"` used after logging/cleanup when needed?
- **Functions:** is `return N` checked by the parent script and converted into a final exit code if mandatory?
- **Pipelines:** are `PIPESTATUS` or `pipefail` handled, and is `tee` prevented from masking job codes?
- **Cleanup:** does `trap EXIT` preserve the primary code per contract while handling cleanup failures?
- **Background jobs:** are PIDs saved and awaited with `wait` before deciding the script's exit code?
- **PowerShell:** are `$?`, `$LASTEXITCODE`, non-terminating errors, and `exit N` properly distinguished?
- **Windows batch:** are `exit /b` and `ERRORLEVEL` capture used at the right timing and `CALL` context?
- **CI / callers:** do wrappers return the right code instead of turning failures into 0 after logging or succeeding helper commands?
- **Data and security:** does stdout respect the data contract, is stderr preserved without leaking secrets, and is output completeness verified before publishing?
- **Testing:** have success, missing arguments, failing child commands, failing pipelines, cleanup, and real callers on the target OS been tested?

**Conclusion:** a script only truly propagates failures outward when the **calling process or environment observes an exit code matching the processing outcome**. In Bash, distinguish `return` from `exit`, save `$?` promptly, and inspect pipelines/background jobs. In PowerShell, distinguish Boolean `$?` from native `$LASTEXITCODE` and explicitly call `exit N` at entrypoints; in batch, use `exit /b N`. By preserving accurate codes across every wrapper layer and never conflating stdout/stderr with status, automation workflows report errors accurately, stop bad follow-up steps, and remain straightforward to verify.
