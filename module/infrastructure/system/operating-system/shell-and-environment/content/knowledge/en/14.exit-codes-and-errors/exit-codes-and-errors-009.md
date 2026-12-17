# Distinguishing PowerShell Status from Native Program Exit Codes

## 1. Same "Failure" Concept, Three Different Ways to Observe It

Suppose a PowerShell task checks a path, runs an external application, and decides whether to publish a report. The following events **do not carry the same meaning**:

- `Test-Path` returns the Boolean data `$false`: the path does not exist, yet the check operation itself may have executed successfully.
- A cmdlet emits an `ErrorRecord`: PowerShell may report a **non-terminating** error and keep executing subsequent commands.
- A native executable terminates with code `7`: the process reports a **numeric exit code**, not Boolean data.

PowerShell has two key automatic variables: `$?` is the **success/failure status of the most recent command or pipeline**, usually a Boolean; `$LASTEXITCODE` is the **numeric exit code of the native program** (or script in certain situations). Never treat these two variables as synonymous.

This lesson belongs to the **Exit Codes and Errors** chapter of module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. The module's goal is mastering the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes; writing scripts, managing processes, configuring PATH, and distinguishing Bash from PowerShell for safe, testable automation.

After this lesson, you will know how to read all three outcome types properly, handle terminating and non-terminating PowerShell errors, check native executables, propagate error codes to CI, and avoid losing status across consecutive commands.

## 2. Model of Data, Errors, and Status

| What to Observe | Example | What Question Does It Answer? |
|---|---|---|
| **Success output** | `Write-Output $false`, `Get-Process` | What data did the command output? |
| **Error stream** | `Write-Error`, `Get-Item` error | Did PowerShell emit any error records? |
| **Native stdout/stderr** | Text or bytes from an executable | What did the process write to its streams? |
| **`$?`** | `$true` / `$false` | Was the most recent PowerShell command/pipeline considered successful? |
| **`$LASTEXITCODE`** | `0`, `2`, `7` | Which specific exit code did the native process return? |
| **Business Boolean** | `Test-Path` result | Is the condition checked by the cmdlet true or false? |

```mermaid
flowchart TD
    A["PowerShell invokes a command"] --> B{"Command type"}
    B -->|"Cmdlet / script block"| C["Object output and PowerShell errors"]
    B -->|"Native executable"| D["stdout, stderr, and process exit code"]
    C --> E["$? gives last command status"]
    D --> F["$LASTEXITCODE stores native code"]
    F --> E
    C --> G["Boolean False output can still be valid"]
    D --> H["Non-empty stderr is not necessarily an error"]
```

Most CLIs follow the convention **`0` means success, non-zero means an unsuccessful outcome**. However, the meaning of each code depends on the application's contract: a search tool can use `1` to say "not found" instead of "system broken."

PowerShell also has Warning, Verbose, Debug, and Information streams. Do not infer exit codes by counting log lines or spotting the word "ERROR."

## 3. `$?`: Boolean of the Most Recent Command and Risk of Reading Too Late

Example running in both Windows PowerShell 5.1 and PowerShell 7+:

```powershell
Write-Output 'Hello'
$commandSucceeded = $?
Write-Output "Success: $commandSucceeded"
```

`$commandSucceeded` is usually `True`. However, if you insert another command before capturing:

```powershell
Write-Error 'Sample error' -ErrorAction Continue
Write-Output 'Message printed'
$wrongStatus = $?
```

`$wrongStatus` usually reflects `Write-Output` **that just ran**, no longer the status of `Write-Error`.

Correct approach:

```powershell
Write-Error 'Sample error' -ErrorAction Continue
$immediateStatus = $?
Write-Output "Status right after error: $immediateStatus"
```

**Rule:** capture `$?` right after the exact command to check; only afterward may you log, assign other variables, or continue the pipeline. `$?` is not a status history of the whole script and does not provide detailed numeric error codes.

## 4. `$false` in Output Does Not Prove a Cmdlet Failed

```powershell
Write-Output $false
$status = $?

Write-Output "Result is False, status is $status"
```

Even though the cmdlet outputs Boolean `False`, `Write-Output` itself succeeded, so `$status` is `True`.

Real-world example:

```powershell
$exists = Test-Path -LiteralPath './khong-duoc-bai-hoc-tao-009.txt'
$testCommandSucceeded = $?

Write-Output "File exists: $exists"
Write-Output "Test-Path succeeded: $testCommandSucceeded"
```

When the file does not exist, `$exists` is usually `False`, yet `$testCommandSucceeded` remains `True`: the cmdlet ran the check and answered the question properly.

If the goal is to **act only when the file exists**:

```powershell
if (Test-Path -LiteralPath './input.csv') {
    Write-Output 'Input exists.'
}
else {
    Write-Output 'Input does not exist.'
}
```

Do not replace that with `if ($?)` after `Test-Path`: that checks **whether the command executed successfully**, not the Boolean value returned.

## 5. `$LASTEXITCODE`: The Specific Native Code

When PowerShell invokes a native executable directly, the process exit code is typically recorded in `$LASTEXITCODE`. On a machine with PowerShell 7 and `pwsh`:

```powershell
& pwsh -NoProfile -NonInteractive -Command 'exit 7'
$nativeSucceeded = $?
$nativeCode = $LASTEXITCODE

Write-Output "PowerShell success: $nativeSucceeded"
Write-Output "Native exit code: $nativeCode"
```

Under normal native configuration, the expected results are `False` and `7`. `&` is the call operator, and `pwsh` is **a child executable**. `-NoProfile` prevents profiles from affecting the example.

On Windows PowerShell 5.1, test with the `powershell.exe` executable:

```powershell
& powershell.exe -NoProfile -NonInteractive -Command 'exit 7'
$nativeSucceeded = $?
$nativeCode = $LASTEXITCODE

Write-Output "PowerShell success: $nativeSucceeded"
Write-Output "Native exit code: $nativeCode"
```

**Scope distinction:** `exit 7` runs inside a **child process** in this example. Never type `exit 7` directly in your active PowerShell session unless you want to terminate the session.

When you need to know whether the exit code is `2` or `7`, only `$LASTEXITCODE` gives the numeric answer; `$?` only indicates success/failure under PowerShell's state rules.

## 6. `$LASTEXITCODE` Can Retain Values from a Previous Native Command

`$LASTEXITCODE` does not automatically reset to `0` every time a cmdlet succeeds:

```powershell
& pwsh -NoProfile -NonInteractive -Command 'exit 7'
$firstCode = $LASTEXITCODE

Write-Output 'A cmdlet ran successfully.'
$cmdletStatus = $?
$storedCode = $LASTEXITCODE

Write-Output "Previous native: $firstCode"
Write-Output "Cmdlet succeeded: $cmdletStatus"
Write-Output "Stored native code: $storedCode"
```

Normally, `$storedCode` remains `7` after `Write-Output`. This variable is not a source of truth about the **most recent cmdlet**. In a session that has never run a native command or `exit` script, `$LASTEXITCODE` may not yet hold a meaningful value for your workflow.

**Standard pattern:** immediately after an executable, save `$code = $LASTEXITCODE`. If you also need to observe `$?`, capture that Boolean **before the first other assignment**:

```powershell
# Place immediately after the native call:
$nativeSuccess = $?
$nativeCode = $LASTEXITCODE
```

Another native call can overwrite `$LASTEXITCODE`; any subsequent PowerShell statement can update `$?`.

## 7. Common Scenarios Matrix

| Scenario | Output | `$?` Right After | `$LASTEXITCODE` |
|---|---|---|---|
| `Write-Output 'OK'` | String `OK` | Usually `True` | Does not necessarily change |
| `Write-Output $false` | Boolean `False` | `True` | Does not necessarily change |
| `Test-Path` on nonexistent path | Boolean `False` | Usually `True` | Does not necessarily change |
| Cmdlet emits non-terminating error | ErrorRecord, maybe partial output | Usually `False` for that command | Does not necessarily change |
| Cmdlet throws terminating error | Control flow may halt | Not always readable on the next line | Not the cmdlet's code |
| Native executable returns `0` | Program-dependent | Usually `True` | `0` |
| Native executable returns `7` | Program-dependent | Usually `False` | `7` |
| Succeeding cmdlet after native returning `7` | New output | `True` after cmdlet | Can still be `7` |

This table reflects **standard default** scenarios. Native error-action preference variables in newer PowerShell can alter whether non-zero exits escalate into PowerShell errors. Later sections cover those limits.

## 8. Non-Terminating Errors: Reporting Errors While Continuing

A PowerShell cmdlet can emit a **non-terminating error**, putting an `ErrorRecord` on the Error stream while subsequent commands still run:

```powershell
Write-Error -Message 'Sample non-terminating error' -ErrorAction Continue
$afterWriteError = $?

Write-Output "Status: $afterWriteError"
Write-Output 'Script still continues.'
```

`$?` for `Write-Error` is usually `False`, yet **that does not automatically terminate the script**. Path example:

```powershell
Get-Item -LiteralPath './khong-ton-tai-trong-bai-009' -ErrorAction Continue
Write-Output 'This command can still run after the error.'
```

Do not assume CI will receive a non-zero code merely because the Error stream saw a message. You must know whether the entrypoint terminates via `exit`, whether an unhandled exception exists, and how it was invoked via `-File` or `-Command`.

## 9. Terminating Errors: `throw` Changes Control Flow

```powershell
try {
    Write-Output 'Before error'
    throw 'Mandatory error stopping try block'
    Write-Output 'This line does not run'
}
catch {
    Write-Output "Caught: $($_.Exception.Message)"
}
Write-Output 'Can continue after catch.'
```

`throw` creates a **terminating error**, so lines after `throw` inside `try` are skipped. The `catch` block handles the error and has the automatic variable `$_` referencing the caught error record.

Three mechanisms are not identical:

- `Write-Error ... -ErrorAction Continue`: reports an error yet normally continues.
- `throw`: raises a terminating error for `try/catch` handling or propagation to caller.
- `exit 7`: requests exiting the script/process per context with a numeric code; not an error caught by `catch` the way `throw` is.

## 10. `try/catch` Needs Terminating Errors, `-ErrorAction Stop`

A `catch` block does not automatically catch all non-terminating errors:

```powershell
try {
    Write-Error 'Sample error warning' -ErrorAction Continue
    Write-Output 'After non-terminating error'
}
catch {
    Write-Output 'Normally never enters this branch.'
}
```

If a cmdlet supports the common parameter `-ErrorAction`, you can specify `Stop` to promote non-terminating errors into terminating errors:

```powershell
try {
    Write-Error 'Error to catch' -ErrorAction Stop
    Write-Output 'Not executed if Stop is active'
}
catch {
    Write-Output "Caught: $($_.Exception.Message)"
}
```

File check example:

```powershell
try {
    Get-Item -LiteralPath './khong-ton-tai-trong-bai-009' -ErrorAction Stop |
        Out-Null
    Write-Output 'File checked.'
}
catch {
    Write-Output "Cannot access: $($_.Exception.Message)"
}
```

**Do not add `-ErrorAction Stop` as an option to arbitrary native programs.** External executables parse argv using their own syntax; they are not PowerShell cmdlets. For native tools, use dedicated exit-code rules.

## 11. `$ErrorActionPreference` Is PowerShell's Error Policy, Not a Native Code

PowerShell has the preference variable `$ErrorActionPreference` controlling how many **non-terminating errors** from cmdlets are handled.

| Value | Typical Behavior |
|---|---|
| `Continue` | Displays ErrorRecord and continues; usually the default |
| `SilentlyContinue` | Suppresses error display on host yet still requires execution checks |
| `Stop` | Promotes many non-terminating errors into terminating errors |
| `Inquire` | Can prompt the user; unsuitable for non-interactive runs |
| `Ignore` | Ignores per preference rules; not a general error-control strategy |

In real scripts, prefer `-ErrorAction Stop` on **commands required to succeed** rather than changing the preference session-wide:

```powershell
try {
    Get-Item -LiteralPath './input.csv' -ErrorAction Stop |
        Out-Null
}
catch {
    Write-Output "Cannot open input: $($_.Exception.Message)"
}
```

If you must change `$ErrorActionPreference` within a workflow, scope it tightly or restore it with `try/finally`. Never turn on `Stop` globally just to "make everything auto-fail" because each cmdlet and native program has a different contract.

**Note:** `SilentlyContinue` mainly controls error display; it does not ensure the command's status becomes success. Output data and status still require verification.

## 12. `$Error` Is ErrorRecord History, Not Last Command Status

`$Error` stores recorded PowerShell error records, which can include **earlier** errors.

```powershell
Write-Output "Stored ErrorRecords: $($Error.Count)"

if ($Error.Count -gt 0) {
    Write-Output "Newest record type: $($Error[0].GetType().Name)"
}
```

Do not infer:

- `$Error.Count -gt 0` means the most recent command failed.
- `$Error[0]` is always the error currently needing handling, regardless of interleaved tasks.
- Every ErrorRecord corresponds to a non-zero executable exit code.

Inside `catch`, use `$_` to inspect the caught error; properties like `Exception.Message`, `FullyQualifiedErrorId`, or `CategoryInfo` can help. When logging, avoid printing sensitive data or unnecessary full stack traces.

## 13. Native stderr May Have Text While Exit Code Is 0

A native program can print warnings to stderr and still finish successfully.

Example from PowerShell 7 when `pwsh` is available:

```powershell
& pwsh -NoProfile -NonInteractive -Command '
    [Console]::Error.WriteLine("WARN: demo only")
    exit 0
'
$nativeSuccess = $?
$nativeCode = $LASTEXITCODE

Write-Output "Success=$nativeSuccess; Exit=$nativeCode"
```

Per the process contract, the executable exits with code `0` despite non-empty stderr. An opposite case:

```powershell
& pwsh -NoProfile -NonInteractive -Command 'exit 7'
$nativeSuccess = $?
$nativeCode = $LASTEXITCODE

Write-Output "Success=$nativeSuccess; Exit=$nativeCode"
```

A process can exit `7` **without** printing any error on screen. On Windows PowerShell 5.1, replace `pwsh` with `powershell.exe` to test the same idea.

Never write logic saying "if stderr has text then fail, if empty then succeed" unless the **application's explicit protocol** truly defines it that way.

## 14. Native Non-Zero Exit Is Not Caught by `try/catch` by Default

In typical configurations, a native program returning non-zero updates `$LASTEXITCODE` and `$?`, yet **does not automatically throw a terminating exception** for `catch` to intercept.

```powershell
try {
    & pwsh -NoProfile -NonInteractive -Command 'exit 7'
    $code = $LASTEXITCODE
    Write-Output "Native returned code $code"
}
catch {
    Write-Output "Catch: $($_.Exception.Message)"
}
```

Under typical default native error config, the `catch` branch **does not run just because of code 7**. To turn a native code into a business exception, **explicitly check and throw**:

```powershell
try {
    & pwsh -NoProfile -NonInteractive -Command 'exit 7'
    $code = $LASTEXITCODE

    if ($code -ne 0) {
        throw "Native command returned code $code"
    }

    Write-Output 'Native command succeeded.'
}
catch {
    Write-Output "Handled: $($_.Exception.Message)"
}
```

In CI scripts, preserve `$code` if you want to return **that exact code 7** to the runner; simply calling `throw` without an explicit exit policy may cause the runner to receive a different code.

## 15. Newer PowerShell: `$PSNativeCommandUseErrorActionPreference`

Recent PowerShell 7 versions have the `$PSNativeCommandUseErrorActionPreference` variable, which can change how **non-zero native exit codes** are represented as PowerShell errors. When supported and enabled, non-zero codes can emit non-terminating errors, and `$ErrorActionPreference='Stop'` can turn them into terminating errors.

Check support **on your actual runtime**:

```powershell
$PSVersionTable.PSVersion.ToString()
Get-Variable PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue
```

Windows PowerShell 5.1 does not have this newer mechanism like PowerShell 7.4+. Support, defaults, and native error behavior also evolve across PowerShell releases, so do not depend solely on that variable if the workflow must run across multiple versions.

Annotated descriptive example—**do not enable the preference globally in your working session**:

```powershell
# Only in runtimes supporting this variable and inside a controlled scope:
# $PSNativeCommandUseErrorActionPreference = $true
# $ErrorActionPreference = 'Stop'
# try {
#     & pwsh -NoProfile -NonInteractive -Command 'exit 7'
# }
# catch {
#     $code = $LASTEXITCODE
#     Write-Output "Native code=$code"
# }
```

**Broadly compatible design:** do not depend on implicit preference settings; after a native call, capture the numeric code and handle it explicitly per the executable's docs.

## 16. `$PSNativeCommandArgumentPassing` Is a Separate Concern

PowerShell 7.3+ also has `$PSNativeCommandArgumentPassing` (such as `Standard`, `Windows`, `Legacy`), governing **how argv is passed to executables**: quotes, empty strings, and platform-specific edge cases.

```powershell
Get-Variable PSNativeCommandArgumentPassing -ErrorAction SilentlyContinue
Get-Variable PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue
```

Do not confuse them:

- `$PSNativeCommandArgumentPassing`: how **arguments are sent**.
- `$PSNativeCommandUseErrorActionPreference`: how **non-zero exits map to PowerShell errors** when supported.
- `$LASTEXITCODE`: **native exit code**.
- `$?`: **Boolean status** of the most recent command/pipeline.

Changing quoting modes is not a fix for a non-zero exit code; changing error actions does not fix an empty argument being dropped on invocation.

## 17. PowerShell Object Pipelines and Mid-Stream Errors

PowerShell pipelines can pass .NET objects instead of raw bytes:

```powershell
1, 2, 3 |
    Where-Object { $_ -gt 1 } |
    ForEach-Object { $_ * 10 }

$pipelineSucceeded = $?
Write-Output "Pipeline status: $pipelineSucceeded"
```

Outputs `20` and `30` are data, while `$pipelineSucceeded` is the status of the pipeline that just ran.

If a cmdlet in the pipeline emits a non-terminating error, other objects can keep flowing. Therefore, seeing an output file or watching a consumer print data **does not prove** every step succeeded. For steps not permitted to fail, use `-ErrorAction Stop` in an appropriate scope and `try/catch`.

PowerShell **has no Bash `PIPESTATUS` array** for automatically reading exit codes of each native stage via the same mechanism. When you need detailed codes from multiple executables, invoke each step explicitly and capture the code after each call, or build a workflow with a dedicated status protocol.

## 18. PowerShell 7+ Has `&&`/`||`, Yet They Do Not Inspect Boolean Output

In PowerShell 7 and later:

```powershell
Write-Output 'A' && Write-Output 'B'
```

`&&` is a pipeline chain operator running the right side if the left side succeeded; `||` runs the right side if the left side failed.

Important example:

```powershell
# PowerShell 7+ only:
Write-Output $false && Write-Output 'Right side can still run'
```

`Write-Output` **succeeded** even though the printed value was `False`. To run the next step **only if a file exists**, use:

```powershell
if (Test-Path -LiteralPath './input.csv') {
    Write-Output 'File exists.'
}
```

This tests `Test-Path`'s Boolean output data, not the command's execution status.

**Windows PowerShell 5.1 does not support `&&`/`||` like PowerShell 7+.** For compatibility, use `if` and capture `$?` or `$LASTEXITCODE` appropriately; do not put PowerShell 7+ syntax into a PowerShell 5.1 file expecting an untaken branch won't be parsed.

## 19. `$?` in Bash vs. PowerShell: Same Symbol, Different Data Types

| Property | Bash | PowerShell |
|---|---|---|
| `$?` | **Integer** exit code of last command/pipeline | **Boolean** status of last command/pipeline |
| Success | `0` | `$true` |
| Native program returns `7` | `$?` is `7` if captured immediately | `$LASTEXITCODE` is `7`, `$?` usually `$false` |
| Per-stage pipeline codes | Bash has `PIPESTATUS` | No direct equivalent across arbitrary pipelines |
| Pipeline error policy | Bash supports `pipefail` | Requires appropriate native/cmdlet error handling |

Bash example:

```bash
false
code=$?
printf 'Bash exit status: %s\n' "$code"
```

PowerShell example:

```powershell
Write-Output 'PowerShell cmdlet'
$status = $?
Write-Output "Success Boolean: $status"
```

Do not translate Bash's `[ "$?" -ne 0 ]` into an analogous comparison on `$?` in PowerShell; when you need to compare a **numeric** native code, use `$LASTEXITCODE`.

## 20. Windows PowerShell 5.1: Writing Compatible Code with `if`

PowerShell 5.1 lacks pipeline chain operators `&&`/`||`. For cmdlets:

```powershell
Write-Output 'Running'
$ok = $?

if ($ok) {
    Write-Output 'Cmdlet succeeded.'
}
else {
    Write-Output 'Cmdlet reported failure.'
}
```

For native calls on Windows PowerShell 5.1:

```powershell
& powershell.exe -NoProfile -NonInteractive -Command 'exit 7'
$code = $LASTEXITCODE

if ($code -eq 0) {
    Write-Output 'Native succeeded.'
}
else {
    Write-Output "Native failed: $code"
}
```

This logic still works in newer PowerShell if you swap `powershell.exe` for the desired executable. `if ($ok)` checks execution status, not necessarily the **returned Boolean data** of a cmdlet like `Test-Path`.

## 21. Parentheses and Subexpressions: `$?` Differences Between PowerShell 5.1 and 7+

A subtle difference is that Windows PowerShell 5.1 has cases where `$?` is **reset to True** when using `(...)`, `$(...)`, or `@(...)`. PowerShell 7 fixed many of these cases to preserve failure status more faithfully.

If code reads `$?` **after wrapping a failing command in an expression** and continues transforming data, behavior can diverge across versions. To support both, place the critical command on its own and capture status immediately afterward:

```powershell
Write-Output 'Sample command'
$commandSucceeded = $?

if (-not $commandSucceeded) {
    Write-Output 'Operation failed.'
}
```

For native executables, use the captured `$LASTEXITCODE` to classify specific codes; do not infer from a Boolean passed through multiple expressions.

## 22. `return`, `Write-Error`, `throw`, and `exit` Differ

| Mechanism | Meaning in PowerShell | Directly Becomes Process Exit Code? |
|---|---|---|
| `return value` | Exits function/scriptblock and optionally returns data | No |
| `Write-Output value` | Sends data to Success stream | No |
| `Write-Error` | Sends ErrorRecord, may continue | Not automatically a numeric code |
| `throw` | Raises terminating error | Can cause process non-zero if unhandled |
| `exit n` | Requests exiting script/process per context with code `n` | Used at entrypoints needing explicit exit codes |

Example **contents of a script**, not commands to paste into an active terminal:

```powershell
# check-input.ps1
param([string]$InputPath)

if ([string]::IsNullOrWhiteSpace($InputPath)) {
    [Console]::Error.WriteLine('Missing InputPath.')
    exit 2
}

Write-Output "Received InputPath: $InputPath"
exit 0
```

When CI invokes `pwsh -NoProfile -NonInteractive -File ./check-input.ps1`, the entrypoint explicitly returns the code to the **parent process**. Never put `exit` casually inside library functions or dot-sourced code where it could terminate the caller's session; libraries should return data/`throw`, while entrypoints decide exit codes.

## 23. `pwsh -File` and `pwsh -Command` Are Process Boundaries

A runner might invoke:

```text
pwsh -NoProfile -NonInteractive -File ./job.ps1
```

The runner observes the **exit code of the `pwsh` process**, not the script's internal `$?` variable directly.

When running:

```text
pwsh -NoProfile -NonInteractive -Command "exit 7"
```

the child process is asked to return code `7`. Without an explicit `exit`, the returned code depends on how the script finished, unhandled errors, and `-File`/`-Command` semantics by version. Hence, strict CI workflows should **define exit codes explicitly at the entrypoint**.

On Unix systems, process codes observed by shells are normally mapped to 0–255; on Windows, process exit codes have a wider range. Choose simple, documented codes tested on the target platform.

## 24. Bash Calling PowerShell, PowerShell Calling Bash

From Bash, `$?` is the numeric code of the process that just ran:

```bash
pwsh -NoProfile -NonInteractive -Command 'exit 7'
code=$?
printf 'Bash received exit=%s\n' "$code"
```

Calling the `bash` executable from PowerShell:

```powershell
& bash -c 'exit 7'
$code = $LASTEXITCODE

Write-Output "PowerShell received Bash exit=$code"
```

The corresponding executable must exist on the machine. Do not compare PowerShell's `$?` with `-eq 7` because it is a Boolean; and do not use `$LASTEXITCODE` as a standard Bash variable.

## 25. `Start-Process`: Reading Exit Code from a Process Object

`Start-Process` is a PowerShell mechanism distinct from invoking an executable directly with `&`. Using `-Wait -PassThru` returns a `Process` object with `ExitCode`:

```powershell
# Illustration with a trusted executable:
# $process = Start-Process -FilePath $trustedExe -ArgumentList $arguments -Wait -PassThru
# $code = $process.ExitCode
```

Do not assume `$LASTEXITCODE` is updated the same way as a direct native call. Furthermore, `-ArgumentList` has its own joining and quoting rules, so **an array passed to `Start-Process` does not preserve argv boundaries** in every case; when data has spaces, quotes, or empty strings, verify argv on the receiving side.

If your goal is reading a process code after a simple synchronous call, `& $trustedExe @arguments` followed by `$LASTEXITCODE` is usually more straightforward.

## 26. stderr Redirection and the PowerShell Error Stream Are Two Different Layers

PowerShell has Success, Error, Warning, Verbose, Debug, and Information streams. In a pipeline between cmdlets, `2>&1` **merges the Error stream into the Success stream**; downstream can receive `ErrorRecord` objects mixed with data strings:

```powershell
& {
    Write-Output 'DATA'
    Write-Error 'ERROR' -ErrorAction Continue
} 2>&1 |
    ForEach-Object { $_.GetType().FullName }
```

In Bash, `2>&1` **duplicates a file descriptor target**; stdout/stderr are process byte streams. The two mechanisms are not completely equivalent just because the syntax looks identical.

When stdout must carry JSON/CSV for downstream parsing, never merge diagnostics into success data unconditionally. And never treat "stderr has/lacks text" as a substitute for process exit codes.

## 27. Non-Zero Exit Codes Must Be Read per Each CLI's Contract

| Example Code | Possible Meaning | Correct Conclusion |
|---|---|---|
| `0` | Success | Safe to proceed if output is valid |
| `1` | No matching lines in some search commands | Not necessarily a system failure |
| `2` | Argument/I/O error in some CLIs | Read specific documentation |
| `7` | Application-defined code | Do not generalize universally from 7 |
| `127` | Used by some POSIX shells for command not found | Do not assume identical behavior on every OS/tool |

Bash example classifying `grep`:

```bash
printf 'alpha\nbeta\n' | grep -F gamma
code=$?

if [[ $code -eq 0 ]]; then
  printf 'Found\n'
elif [[ $code -eq 1 ]]; then
  printf 'No matching results\n'
else
  printf 'Grep encountered an error, code=%s\n' "$code" >&2
fi
```

If PowerShell calls `grep` as a **native program**, use `$LASTEXITCODE` to distinguish 1 from 2. Never treat every non-zero code as the same kind of error when the tool defines distinct meanings.

## 28. Practice A: Boolean Output, Non-Terminating, and Terminating Errors

The following snippet works on Windows PowerShell 5.1 and PowerShell 7+ without modifying files:

```powershell
Write-Output '--- Data Boolean ---'
Write-Output $false
$afterFalse = $?
Write-Output "Status after False output: $afterFalse"

Write-Output '--- Non-terminating error ---'
Write-Error 'Demo non-terminating' -ErrorAction Continue
$afterWriteError = $?
Write-Output "Status after Write-Error: $afterWriteError"

Write-Output '--- Terminating error ---'
try {
    Write-Error 'Demo terminating' -ErrorAction Stop
    Write-Output 'Not printed'
}
catch {
    Write-Output "Caught: $($_.Exception.Message)"
}
```

Key outcomes:

- `Write-Output $false` outputs False data yet status afterward is True.
- `Write-Error ... Continue` emits an `ErrorRecord`; command status is usually False yet PowerShell continues.
- `Write-Error ... Stop` causes `catch` to run; the line after the error in `try` does not run.

Do not use `exit` in this exercise because we are observing **state inside the PowerShell session**, not creating a failing process for CI.

## 29. Practice B: Native Codes 0 and 7, Capturing in the Right Order

On a machine with `pwsh` (PowerShell 7+):

```powershell
& pwsh -NoProfile -NonInteractive -Command 'exit 0'
$successZero = $?
$codeZero = $LASTEXITCODE

& pwsh -NoProfile -NonInteractive -Command 'exit 7'
$successSeven = $?
$codeSeven = $LASTEXITCODE

Write-Output "Code 0: success=$successZero exit=$codeZero"
Write-Output "Code 7: success=$successSeven exit=$codeSeven"
```

Under normal native config, code 0 corresponds to True status, code 7 to False. **Capture `$?` before other assignments** because assignments can also affect the last command's status; then read `$LASTEXITCODE`.

In Windows PowerShell 5.1, replace `pwsh` with `powershell.exe`; the example executes `exit` only inside a **child process**, not terminating the parent session.

## 30. Practice C: stderr Has Warnings While Exit Code Is 0

```powershell
& pwsh -NoProfile -NonInteractive -Command '
    [Console]::Error.WriteLine("WARN: demo")
    exit 0
'
$success = $?
$code = $LASTEXITCODE

Write-Output "Native success=$success; exit=$code"
```

The process is designed to return code `0` despite the `WARN` line on stderr. Explain why CI should not automatically mark a job as failed just because WARN/ERROR appears in output, unless the **tool contract** explicitly requires it.

For clean diagnostics, keep stderr logs separate from stdout data and always record the exit status. If stdout carries JSON, a warning mixed into stdout can break downstream parsers.

## 31. Practice D: Entrypoint Returning Clear Codes to CI

This is a **sample script file**, not a snippet to paste directly into an active terminal, since `exit` can close the session:

```powershell
# check-input.ps1
param([string]$InputPath)

try {
    if ([string]::IsNullOrWhiteSpace($InputPath)) {
        throw 'Missing InputPath.'
    }

    Get-Item -LiteralPath $InputPath -ErrorAction Stop |
        Out-Null

    Write-Output 'Valid input.'
    exit 0
}
catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 2
}
```

When a runner invokes `pwsh -NoProfile -NonInteractive -File ./check-input.ps1`, the script explicitly reports:

- `0` when input is provided and accessing the item succeeds;
- `2` when input is missing or a required error occurs.

Real applications can define multiple error codes. If a wrapper invokes a native executable, it must also capture the native code separately and decide whether to **pass it through verbatim or map it to an application code**.

## 32. Pitfalls of Checking Status Too Late

### Pitfall 1: A Logging Command Overwrites `$?`

```powershell
Write-Error 'Demo' -ErrorAction Continue
Write-Output 'Error acknowledged.'
$wrong = $?  # reflects Write-Output, not Write-Error
```

Fix by capturing immediately:

```powershell
Write-Error 'Demo' -ErrorAction Continue
$right = $?
Write-Output "Error command status: $right"
```

### Pitfall 2: Subsequent Native Call Overwrites `$LASTEXITCODE`

```powershell
& pwsh -NoProfile -NonInteractive -Command 'exit 7'
$first = $LASTEXITCODE

& pwsh -NoProfile -NonInteractive -Command 'exit 0'
$second = $LASTEXITCODE

Write-Output "First=$first; Second=$second"
```

If you read `$LASTEXITCODE` only after the second native command, you get `0`, **not** `7` from the first command.

### Pitfall 3: Business Boolean Mistaken for Execution Status

```powershell
# Wrong if the intent is "file exists":
Test-Path -LiteralPath './missing-item-for-lesson-009'
if ($?) {
    Write-Output 'Only proves the check itself succeeded.'
}
```

Better:

```powershell
$exists = Test-Path -LiteralPath './missing-item-for-lesson-009'
if ($exists) {
    Write-Output 'File exists.'
}
else {
    Write-Output 'File does not exist.'
}
```

## 33. Common Diagnostic Table

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `Test-Path` prints False yet `$?` is True | False is valid return data | Inspect the Boolean result |
| `$LASTEXITCODE` is still 7 after a succeeding cmdlet | Stale native code preserved | Capture immediately after native call |
| `$?` is True despite a recent ErrorRecord | Another command updated status | Capture before logging |
| `try/catch` does not run on `Write-Error` | Non-terminating error | Use `-ErrorAction Stop` |
| Native returns 7 yet catch does not run | Native non-zero does not auto-throw in many configs | Check code and handle explicitly |
| stderr has warning yet exit is 0 | Diagnostics do not dictate process status | Trust exit-code contract |
| CI green despite script printing error messages | Entrypoint did not return an appropriate exit status | Use `exit n` at entrypoint |
| PowerShell 5.1 parse error on `&&` | Available only in PowerShell 7+ | Use `if` |
| Subexpression alters `$?` across versions | PS 5.1 vs. 7+ difference | Capture early; test runtime |
| Native code mismatch across multiple executables | `$LASTEXITCODE` got overwritten | Save each code separately |
| JSON breaks after `2>&1` | ErrorRecord got mixed into data | Keep output and errors separate |
| `Start-Process` behaves differently from `&` | Different process-launch mechanism | Read process `ExitCode` |
| Code 1 treated as system error | CLI uses 1 for "no match" | Read tool documentation |
| Job fails only in CI | Different runner, shell version, policy, and environment | Record runtime and exit contract |

**Diagnostic order:** identify **cmdlet vs. native → output data vs. status → non-terminating vs. terminating → when native code was captured → preferences/version → what entrypoint reports to caller**.

## 34. Safety and Operational Principles

1. **Never read native codes via `$?`.** PowerShell's `$?` is Boolean; the numeric code is in `$LASTEXITCODE`.
2. **Never use `$LASTEXITCODE` to gauge cmdlet status.** It can hold a code from an earlier native call.
3. **Capture `$?` right after the command to track.** Another command can overwrite the status.
4. **Capture `$LASTEXITCODE` after each native call** before another native call runs.
5. **Use `-ErrorAction Stop` on mandatory cmdlets** with `try/catch` for explicit error control.
6. **Separate business Booleans from success status**, as with `Test-Path`.
7. **Separate stderr diagnostics from exit codes.** A warning line does not necessarily mean failure.
8. **Classify codes per CLI contract**, never treating all non-zero codes as identical.
9. **CI entrypoints need explicit exit contracts** even when errors were caught by `catch`.
10. **Never put `exit` casually in libraries or interactive sessions.** Use return/throw appropriately.
11. **Do not change global preferences carelessly**; if changing native error policies, check versions and scope tightly.
12. **Do not leak secrets into argv, ErrorRecord, or CI logs**; avoid `Invoke-Expression` with command strings built from untrusted input.
13. **Test on the exact target shell and version**, including Windows PowerShell 5.1 vs. PowerShell 7+.
14. **Publish artifacts only when both status and contents are valid**, because a partially written file does not prove workflow completion.

## 35. Self-Check Questions and Answers

1. What data type does `$?` have in PowerShell, and which command does it reflect?
2. Which commands update `$LASTEXITCODE`?
3. Why can `Write-Output $false` accompany `$?` being True?
4. Does `Test-Path` returning False mean the cmdlet failed?
5. Why can `$LASTEXITCODE` still be 7 after a succeeding `Write-Output`?
6. To observe both `$?` and `$LASTEXITCODE` after a native call, in what order must you capture them?
7. How do non-terminating errors differ from terminating errors?
8. Why doesn't `try/catch` automatically catch all `Write-Error` calls?
9. How does `-ErrorAction Stop` help?
10. Does `$ErrorActionPreference` replace checking native exit codes?
11. How does `$PSNativeCommandUseErrorActionPreference` differ in purpose from `$PSNativeCommandArgumentPassing`?
12. Why is non-empty stderr insufficient to conclude a native command failed?
13. Why might a native command returning code 7 not trigger `catch`?
14. To distinguish exit 2 from exit 7, which variable do you use?
15. How does Bash's `$?` differ from PowerShell's `$?`?
16. Does PowerShell 5.1 have chain operators `&&`/`||`?
17. Why can `Write-Output $false && ...` in PowerShell 7+ still execute the right side?
18. How do `return` and `exit n` differ in role?
19. What does a CI runner observe when invoking `pwsh -File job.ps1`?
20. Why doesn't `$Error.Count -gt 0` prove the most recent command erred?
21. When using `Start-Process -Wait -PassThru`, where is the code?
22. Why can't you assign the same meaning to code 1 across all tools?
23. If a native call exits 0 yet its JSON output violates schema, should you publish it?
24. To reproduce a CI failure, which environment factors should you record?

**Hints:** (1) Boolean, most recent command/pipeline; (2) native executables or `exit` scripts in applicable contexts; (3) False is output data; (4) no; (5) cmdlets do not reset native code; (6) capture `$?` first, native code second; (7) continuing vs. altering control flow; (8) catch is for terminating errors; (9) promotes non-terminating errors to be caught; (10) no; (11) native non-zero error handling vs. argv passing; (12) stderr may be warnings; (13) non-zero is not always an exception; (14) `$LASTEXITCODE`; (15) Bash is numeric, PowerShell is Boolean; (16) no; (17) cmdlet succeeded despite emitting False; (18) returning values/exiting functions vs. entrypoint exit code; (19) process exit code; (20) older error history; (21) `Process.ExitCode`; (22) depends on tool contract; (23) no; (24) shell, version, native tool, working directory, PATH, error preferences, and captured status.

**Remember:** in PowerShell, **`$?` answers whether the last command succeeded, `$LASTEXITCODE` tells which code a native executable returned, and a cmdlet's Boolean output is business data**. PowerShell errors can be non-terminating or terminating, and `try/catch` does not automatically turn every non-zero native code into an exception. For reliable scripts, capture status at the right moment, classify codes by tool contract, and return explicit outcomes to CI.
