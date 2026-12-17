# Terminating and Non-Terminating Errors in PowerShell

In PowerShell, **not every error message stops a command or script**. A cmdlet can report an error for one item and still continue processing other items; that kind is usually called a **non-terminating error**. Conversely, there are errors that halt the current execution flow, transferring control to `catch` or out of the calling scope; those are **terminating errors**.

This distinction determines whether a script stops when a configuration file is missing, skips a corrupt record while scanning data, or silently produces an incomplete report. In particular, seeing red text in the terminal or redirecting errors to a file is **not enough** to conclude the program stopped.

This lesson belongs to the **Exit Codes and Errors** chapter of module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Within the context of shells, paths, quoting, environment variables, I/O streams, pipelines, and Bash/PowerShell automation, we will build a testable error-handling contract rather than relying solely on displayed messages.

**Learning objectives:**

- Distinguish **non-terminating** and **terminating errors** in PowerShell, including their impact on loops, pipelines, and scripts.
- Know how to choose among `Write-Error`, `throw`, `-ErrorAction Stop`, and `$ErrorActionPreference` by intent.
- Understand why `try/catch` does not automatically catch every error message.
- Extract details from `ErrorRecord` without losing the original error or exposing sensitive data.
- Use `finally` to clean up resources and design strategies for continue, skip, stop, and retry.
- Distinguish PowerShell errors from **stderr, `$?`, and `$LASTEXITCODE`** of native programs.
- Write scripts that check exit codes, report errors clearly, and never output a success result when work is incomplete.

## 1. Why Does PowerShell Have Two Ways of Reporting Errors?

Suppose a tool needs to read info from 20 files. If one file is missing, the tool could:

1. **Report an error for that file and continue** reading the remaining 19 files. This fits listing or aggregation tasks that accept partial results.
2. **Stop processing immediately** because if one file is missing, the entire report is no longer trustworthy. This fits official reporting, required config checks, or CI.

PowerShell supports both approaches through its error mechanism:

~~~text
PowerShell command
       |
       +-- Non-terminating error
       |       |
       |       +-- Emits ErrorRecord to Error stream (2)
       |       +-- May continue processing other items/commands
       |       +-- try/catch does not auto-catch it as a halting exception
       |
       +-- Terminating error
               |
               +-- Halts the failing execution scope
               +-- Looks for matching catch on the call stack
               +-- If unhandled: propagates error outward
~~~

This is a learning model. The exact degree of halting also depends on how the cmdlet/function raises the error, preferences, pipelines, and calling scope. **"Non-terminating" does not mean "non-serious"**: a script can still produce wrong data even if the error was emitted only as non-terminating.

## 2. Error Stream Differs from Success Stream

PowerShell has multiple output streams, including:

| Stream | Number | Role |
| --- | ---: | --- |
| **Success** | `1` | Data and objects for the pipeline |
| **Error** | `2` | Error information, typically `ErrorRecord` |
| Warning | `3` | Warnings |
| Verbose | `4` | Detailed diagnostics |
| Debug | `5` | Deep diagnostics |
| Information | `6` | Operational info |

Example:

~~~powershell
Write-Output 'DATA'
Write-Error 'SAMPLE ERROR'
Write-Output 'MORE DATA'
~~~

Under typical configuration, `Write-Error` emits the message on the **Error stream**, while `'DATA'` and `'MORE DATA'` travel on the **Success stream**. Appearing together in the terminal does not mean those values belong to the same data pipeline.

Redirection:

~~~powershell
Get-Item -LiteralPath './missing-file.txt' 2> errors.log
~~~

`2>` only changes **where the Error stream is written**. It does not turn an error into success, does not change terminating/non-terminating semantics, and does not replace `try/catch`.

**Note:** Having data on the Success stream does not guarantee the whole job succeeded; a cmdlet can emit several valid objects and then report an error for another item. When generating machine-readable reports, maintain separate completion-status validation rules.

## 3. Non-Terminating Errors: `Write-Error` and Cmdlets That Keep Going

`Write-Error` usually emits a **non-terminating error** if no preference or action parameter forces it to stop.

~~~powershell
Write-Output 'Before error'
Write-Error 'Example: one item failed'
Write-Output 'After error'
~~~

Normally, you see the error message and still receive the `After error` line. If the script runs under `$ErrorActionPreference = 'Stop'`, the outcome differs—discussed in section 7.

Multi-item example:

~~~powershell
$paths = @(
    './input-a.txt'
    './missing.txt'
    './input-b.txt'
)

foreach ($path in $paths) {
    Get-Item -LiteralPath $path -ErrorAction Continue
    Write-Verbose "Checked: $path" -Verbose
}
~~~

If one pathname does not exist, `Get-Item` typically emits a non-terminating error and the `foreach` loop continues to the remaining elements. This helps when **intentionally accepting partial results**, yet poses a risk if the business rule says "all files must exist."

### 3.1. Do Not Equate "Continuing" with "Ignoring Errors"

A non-terminating error is still an error. It can:

- Leave the dataset partially missing.
- Skew aggregations or counts.
- Emit an `ErrorRecord` for users and logging systems to investigate.
- Affect the command's `$?` status per PowerShell rules.
- Be promoted to terminating when the caller uses `-ErrorAction Stop` or a corresponding preference.

Therefore, if choosing to continue, **report the failure count**, maintain a transparent skip policy, and signal clearly whether the result is complete.

## 4. Terminating Errors: `throw` and Exceptions

`throw` is used to generate a **terminating error**:

~~~powershell
Write-Output 'Before throw'
throw 'Required configuration is missing'
Write-Output 'Unreachable in this scope'
~~~

When `throw` runs, subsequent lines in the same execution scope **do not normally execute**. PowerShell searches the call stack for a matching `catch`; if none exists, the error propagates outward and can terminate the script/statement.

Inside a function:

~~~powershell
function Assert-RequiredFile {
    param([string] $Path)

    if ([string]::IsNullOrWhiteSpace($Path)) {
        throw 'Path must not be empty'
    }

    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw "Required file not found: $Path"
    }

    $true
}
~~~

This function **does not go on to return `$true`** if a required condition fails. `throw` fits when a task cannot produce valid results or is unsafe to continue.

### 4.1. `throw` Is Not a Native Process Exit Code

`throw` raises an error in the **PowerShell execution engine**. It is not the same as a native executable returning exit code `1` through the OS. In a script run from a terminal, an unhandled error can affect the host's exit status, yet you must design process boundaries explicitly (section 17) rather than assuming every `throw` and every failing native command act alike.

### 4.2. Errors That Are Already Terminating

Not every terminating error comes from `throw`: missing mandatory parameter binding, syntax/parse errors in certain contexts, severe runtime errors, or a cmdlet calling a terminating API can all halt execution.

`-ErrorAction` primarily governs **non-terminating** errors emitted by commands; do not assume it can turn every terminating error into an ignorable one. Parse errors that prevent a script from even starting cannot always be caught by a `try/catch` inside that same script.

## 5. `try/catch` Does Not Automatically Catch All Error Messages

A common mistake:

~~~powershell
try {
    Get-Item -LiteralPath './definitely-missing.txt'
    Write-Output 'Still inside try'
}
catch {
    Write-Output 'Caught'
}
~~~

For a file-not-found error emitted by `Get-Item` under typical behavior and `$ErrorActionPreference = 'Continue'`, the `catch` branch **does not run automatically**. The statement after `Get-Item` can still run. Thus the code above fails to enforce "missing file must stop."

Fix using `-ErrorAction Stop` on commands that support it:

~~~powershell
try {
    Get-Item -LiteralPath './definitely-missing.txt' -ErrorAction Stop
    Write-Output 'Only runs after successful Get-Item'
}
catch {
    Write-Warning "Caught error: $($_.Exception.Message)"
}
~~~

Now an applicable non-terminating error from `Get-Item` is promoted into a halting condition and `catch` handles it. In this example `catch` only logs a warning; if **the job must fail**, handle or rethrow the error instead of silently exiting normally.

**Principle:** `try/catch` handles **terminating errors**; to send a non-terminating error into `catch`, you typically need `-ErrorAction Stop` or an appropriate command mechanism.

## 6. `-ErrorAction Stop`: Forcing Non-Terminating Errors to Halt

Most PowerShell cmdlets and advanced functions support the **common parameter `-ErrorAction`**. The value `Stop` promotes non-terminating errors into terminating errors for the caller to handle:

~~~powershell
try {
    $item = Get-Item -LiteralPath './missing.txt' -ErrorAction Stop
    Write-Output $item
}
catch {
    Write-Error "Cannot read item: $($_.Exception.Message)"
}
~~~

Then:

1. The cmdlet attempts to process the pathname.
2. If it emits a non-terminating error, PowerShell applies `Stop`.
3. Control jumps to the matching `catch`.
4. Statements after `Get-Item` inside the same `try` block do not run.
5. After `catch`, the script can continue outside the block unless you explicitly `throw`, `return`, or terminate appropriately.

### 6.1. `Stop` Does Not Handle Every Kind of Command

~~~powershell
Get-Item -LiteralPath './missing.txt' -ErrorAction Stop
~~~

`-ErrorAction` is a common parameter supported by the PowerShell binder on cmdlets and applicable advanced functions. For a **native executable** (`git.exe`, `python.exe`, `curl.exe`), do not assume adding `-ErrorAction Stop` triggers the same mechanism; the executable may treat it as one of its own options or data arguments.

Additionally, `-ErrorAction Stop` **does not fix errors** or validate paths—it changes **how errors become control flow**. You still must validate data and decide error reporting at business boundaries.

### 6.2. Putting `Stop` Inside Functions You Define

~~~powershell
function Get-RequiredItem {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string] $Path
    )

    Get-Item -LiteralPath $Path -ErrorAction Stop
}

try {
    Get-RequiredItem -Path './missing.txt'
}
catch {
    throw
}
~~~

In the example, `Get-Item` inside is set to `Stop` so the caller can catch errors. If a function intends to **give the caller control** via `-ErrorAction`, design internal error emission consistently—do not randomly force `Stop` everywhere and defeat the function's contract.

## 7. `$ErrorActionPreference`: Configuring Behavior Within a Scope

The `$ErrorActionPreference` variable sets the **default behavior** when handling non-terminating errors in the affected scope. Important values:

| Value | Practical Meaning |
| --- | --- |
| `Continue` | Displays/reports error, usually allows execution to continue |
| `Stop` | Promotes applicable non-terminating errors to terminating errors |
| `SilentlyContinue` | Does not display errors normally yet continues; does not mean the command succeeded |
| `Ignore` | Discards the error per preference rules, including omitting it from `$Error` where applicable |
| `Inquire` | Prompts the user how to proceed; unsuitable for non-interactive CI |

Other values depend on version/execution mechanisms. Never use `Inquire` in background jobs where no human can answer.

Inspect:

~~~powershell
$ErrorActionPreference
~~~

Try setting `Stop` inside an **isolated scope**:

~~~powershell
& {
    $ErrorActionPreference = 'Stop'

    try {
        Get-Item -LiteralPath './missing.txt'
        'This is skipped on error'
    }
    catch {
        "Caught: $($_.Exception.Message)"
    }
}
~~~

`& { ... }` invokes the script block in a child scope, preventing the preference change from persisting in the caller's scope after the example. To avoid affecting other commands in the same block, using `-ErrorAction Stop` **on the specific command to check** is usually clearer.

### 7.1. Precedence of `-ErrorAction` and Preference

~~~powershell
& {
    $ErrorActionPreference = 'Stop'

    # Override for a specific command:
    Get-Item -LiteralPath './missing.txt' -ErrorAction Continue
}
~~~

On supporting cmdlets, `-ErrorAction` on the call can override the preference for that command. In production, forcing `Continue` or `SilentlyContinue` in the middle of a "fail fast" script needs a clear justification and an explicit partial-result contract.

### 7.2. Why Not Set `Stop` Session-Wide Out of Habit?

Changing preferences too broadly can turn cmdlets designed to report per-record errors and continue into all-or-nothing halting tasks. It also affects nested libraries and functions. When control is needed, apply `-ErrorAction Stop` per command or scope it to a function/job and restore/exit scope cleanly.

## 8. `Continue`, `SilentlyContinue`, and `Ignore`: None of Them "Fix Errors"

Some scripts handle errors by hiding all messages:

~~~powershell
Get-Item -LiteralPath './missing.txt' -ErrorAction SilentlyContinue
~~~

This can make sense for an optional probe, yet **you must not conclude the file exists, the command succeeded, or output is complete merely because no errors appeared on screen**.

Compare:

~~~powershell
& {
    # Reports error normally and can continue.
    Get-Item -LiteralPath './missing.txt' -ErrorAction Continue

    # Suppresses display, yet still failed to find the file.
    Get-Item -LiteralPath './missing.txt' -ErrorAction SilentlyContinue

    # Discards error record per Ignore policy when supported.
    Get-Item -LiteralPath './missing.txt' -ErrorAction Ignore
}
~~~

Use error-ignoring behavior only once you have confirmed a missing item **is an expected case**. For "complete report" or "required config" tasks, `Stop` and `try/catch` are usually more appropriate.

### 8.1. Test Non-Existence Conditions with the Right API

If your goal is checking whether an optional file exists, instead of calling `Get-Item` and hiding errors:

~~~powershell
$path = './optional-config.json'

if (Test-Path -LiteralPath $path -PathType Leaf) {
    Write-Verbose 'Optional config exists' -Verbose
}
else {
    Write-Information 'Optional config is absent' -InformationAction Continue
}
~~~

This is a point-in-time check; it does not guarantee the file still exists afterward or that the user has read permissions. If the file is mandatory, follow up with a read operation **using `-ErrorAction Stop`** so you do not confuse "existed at check time" with "read succeeded."

### 8.2. Do Not Use Redirection as a Way to Ignore Errors

~~~powershell
Get-Item -LiteralPath './missing.txt' 2> errors.log
Get-Item -LiteralPath './missing.txt' 2> $null
~~~

Both commands only change the **destination of the Error stream**; they are not equivalent to `-ErrorAction Ignore` or `-ErrorAction Stop`. When deciding whether to continue or fail, express that decision with control flow, not merely screen suppression.

## 9. Writing Functions: Emitting Continuable Errors with `Write-Error`

With advanced functions, `[CmdletBinding()]` and `Write-Error` let a function report an error for the current item without halting everything itself.

~~~powershell
function Convert-SampleNumber {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string[]] $Text
    )

    foreach ($value in $Text) {
        $number = 0

        if ([int]::TryParse($value, [ref] $number)) {
            $number
        }
        else {
            Write-Error -Message "Invalid integer: $value" `
                -Category InvalidData `
                -ErrorId 'InvalidSampleInteger' `
                -TargetObject $value
        }
    }
}

Convert-SampleNumber -Text @('12', 'oops', '30')
~~~

Normally, the Success stream receives `12` and `30`, while the Error stream receives a record reporting `oops` as invalid. This style fits when the function's contract is **convert each item, return valid items, and report errors for invalid items**.

### 9.1. When the Caller Demands an Immediate Stop

~~~powershell
try {
    Convert-SampleNumber -Text @('12', 'oops', '30') -ErrorAction Stop
    'All inputs were valid'
}
catch {
    Write-Warning "Conversion interrupted: $($_.Exception.Message)"
}
~~~

With `-ErrorAction Stop`, the `ErrorRecord` emitted by the function becomes a halting condition, so subsequent elements are not processed normally. The warning in `catch` does not automatically cause the process to return a failing exit code; the caller must decide whether to propagate the error further.

### 9.2. Do Not Write Error Text to the Success Stream

~~~powershell
function Convert-Bad {
    'ERROR: invalid data'
    42
}
~~~

This function emits **two Success values**, confusing downstream consumers expecting numbers. Errors must go through the Error stream via `Write-Error` or be thrown via `throw`, not merely prefixed with "ERROR" in a Success string.

### 9.3. `Write-Error` with a Structured `ErrorRecord`

Beyond text messages, `Write-Error` supports parameters such as `-Category`, `-ErrorId`, and `-TargetObject` in appropriate contexts. They help callers distinguish causes and affected objects without parsing English error text.

Do not place sensitive data in `-TargetObject` if records may be kept in `$Error` or log files. An `ErrorRecord` can contain internal paths, usernames, or error details from external libraries.

## 10. Use `throw` When Prerequisites Are Missing

An error should be **terminating** when continuing could produce wrong output or invalid data mutations. Example checking a required input:

~~~powershell
function Get-RequiredText {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [ValidateNotNullOrEmpty()]
        [string] $Path
    )

    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw "Required input file is absent: $Path"
    }

    Get-Content -LiteralPath $Path -Raw -ErrorAction Stop
}
~~~

If the file does not exist or cannot be read, the function must not "return an empty string as success." `-ErrorAction Stop` applies to `Get-Content` so the caller handles permission, I/O, or race-condition failures; `Test-Path` alone cannot guarantee reading succeeds.

**Attention:** this example returns text and uses `Get-Content -Raw`, suited for text data. For binary content or strict byte preservation, use byte/file-stream APIs instead of assuming text commands preserve every encoding.

### 10.1. `throw` a Specific Exception

~~~powershell
function Assert-NonEmptyName {
    param([string] $Name)

    if ([string]::IsNullOrWhiteSpace($Name)) {
        throw [System.ArgumentException]::new(
            'Name must not be empty or whitespace'
        )
    }
}
~~~

Using a meaningful exception type helps callers identify error cases by **exception type** when appropriate. However, many cmdlet errors are wrapped by PowerShell in another record/exception, especially when `-ErrorAction Stop` promotes a non-terminating error; do not write catch logic solely around an assumed exception class without testing it in practice.

### 10.2. `$PSCmdlet.ThrowTerminatingError` for Advanced Functions

In advanced functions, `$PSCmdlet.ThrowTerminatingError()` lets you generate a terminating error with a **structured `ErrorRecord`**:

~~~powershell
function Assert-RequiredCount {
    [CmdletBinding()]
    param([int] $Count)

    if ($Count -lt 0) {
        $exception = [System.ArgumentOutOfRangeException]::new(
            'Count', $Count, 'Count must not be negative'
        )
        $record = [System.Management.Automation.ErrorRecord]::new(
            $exception,
            'NegativeCount',
            [System.Management.Automation.ErrorCategory]::InvalidArgument,
            $Count
        )

        $PSCmdlet.ThrowTerminatingError($record)
    }

    $Count
}
~~~

This is helpful for modules/cmdlets needing clear `FullyQualifiedErrorId`, `ErrorCategory`, and `TargetObject`. For small scripts, `throw` is simpler and easier to maintain. Do not use `ThrowTerminatingError` merely to make "errors look redder": it alters the function's halting contract.

## 11. `try/catch/finally`: Structured Control Flow

Basic pattern:

~~~powershell
try {
    $content = Get-Content -LiteralPath './input.txt' -Raw -ErrorAction Stop
    Write-Output $content
}
catch {
    Write-Warning "Read failed: $($_.Exception.Message)"
}
finally {
    Write-Verbose 'Read attempt finished' -Verbose
}
~~~

Meaning:

- `try` executes the work that may fail.
- `catch` handles **terminating errors** from `try` or nested calls inside it.
- `finally` runs when leaving the `try/catch` construct per PowerShell rules, whether it succeeded or handled a terminating error; abrupt process/host termination cases do not guarantee `finally` runs.
- Finishing `catch` **does not mean** the whole script must halt: subsequent commands outside the construct can keep running.

### 11.1. `finally` Is for Releasing Resources

Example that creates or deletes no files:

~~~powershell
$stream = $null

try {
    $stream = [System.IO.File]::OpenRead('./input.bin')
    Write-Information 'Input stream opened' -InformationAction Continue
}
catch {
    Write-Error "Cannot open input: $($_.Exception.Message)"
    throw
}
finally {
    if ($null -ne $stream) {
        $stream.Dispose()
    }
}
~~~

`finally` releases handles when processing throws an error. In real applications, use proper resource-management APIs such as .NET `using` or `try/finally` to prevent file-handle leaks.

### 11.2. Do Not Let Errors in `finally` Mask the Original Error

A cleanup call can also fail. If cleanup throws a new error while another error is being handled, the original root-cause info becomes harder to observe. In complex workflows, record cleanup failures separately and decide explicitly which error governs the final status.

### 11.3. `finally` Does Not Replace Rollback

Releasing a handle does not restore partially written data. If a script performs transactions, updates multiple files, or changes configuration, you need a dedicated rollback/idempotency strategy. Never assume `finally` automatically returns the system to its prior state.

## 12. Inspecting `ErrorRecord` When Catching Errors

Inside `catch`, the automatic variable `$_` represents the current error, usually an **ErrorRecord**:

~~~powershell
try {
    Get-Item -LiteralPath './missing.txt' -ErrorAction Stop
}
catch {
    $record = $_

    Write-Output "Exception type: $($record.Exception.GetType().FullName)"
    Write-Output "Message: $($record.Exception.Message)"
    Write-Output "Category: $($record.CategoryInfo.Category)"
    Write-Output "Error id: $($record.FullyQualifiedErrorId)"
}
~~~

Commonly useful fields:

| Field / Property | Purpose |
| --- | --- |
| `$_.Exception` | Underlying exception, message, and type |
| `$_.Exception.Message` | Short error description |
| `$_.CategoryInfo` | Error category and context info |
| `$_.FullyQualifiedErrorId` | Error identifier assigned by command/framework |
| `$_.TargetObject` | Related target object, if any |
| `$_.InvocationInfo` | Location/command details that raised the error, if available |
| `$_.ScriptStackTrace` | Script call stack where supported |

Many error messages can be **localized** or change across versions. When classifying errors in code, prefer exception types/IDs/categories or explicit contract statuses instead of string-matching "not found" in messages.

**Security:** `ErrorRecord` can contain paths, parameters, application values, or sensitive data. Never dump all of `$_` or `$Error` into public logs without inspecting its contents.

## 13. Rethrow: Preserving the Original Error When Unable to Handle It

If `catch` is only responsible for adding context and wants a higher caller to decide:

~~~powershell
try {
    Get-Content -LiteralPath './required.txt' -ErrorAction Stop
}
catch {
    Write-Warning 'Reading required input failed; passing error to caller'
    throw
}
~~~

`throw` **with no arguments** inside `catch` rethrows the error currently being handled. This usually preserves original error context better than `throw $_.Exception.Message`, which creates a brand-new error from a string alone.

If you want to add context:

~~~powershell
try {
    Get-Content -LiteralPath './required.txt' -ErrorAction Stop
}
catch {
    $reason = $_.Exception.Message

    # This is a new error carrying specific business context.
    throw "Import cannot continue because required input failed: $reason"
}
~~~

Here you are **creating a new error**; type, stack, and ID may differ from the original error. Do this only when that matches your desired error contract, or wrap using an exception with an inner exception if the cause chain is needed.

### 13.1. Typed `catch`

PowerShell supports `catch` clauses filtered by exception type:

~~~powershell
try {
    throw [System.ArgumentException]::new('Bad argument')
}
catch [System.ArgumentException] {
    'Handled an argument exception'
}
catch {
    'Handled another terminating error'
}
~~~

Place specialized clauses before the generic catch. When using cmdlets with `-ErrorAction Stop`, the observed exception type may be a PowerShell wrapper rather than directly the underlying platform exception; inspect `$_.Exception` in practice before relying on typed `catch`.

## 14. Recording `ErrorRecord` Without Confusing `$Error` with Run Status

PowerShell stores error history in the automatic variable `$Error` in certain scopes/contexts; the newest item is usually at `$Error[0]`:

~~~powershell
$Error.Count

if ($Error.Count -gt 0) {
    $Error[0].Exception.Message
}
~~~

**Note:**

- `$Error` can contain errors from **earlier commands**, not just the command that just ran.
- A recent `$Error[0]` does not automatically prove the current command failed; the current command may have succeeded without adding a new error.
- Preferences such as `Ignore` affect whether records are added to history.
- Do not call `$Error.Clear()` in a shared module just to "start clean," because it erases diagnostic history for the user or other scripts.

Use `-ErrorVariable` to capture errors from **a single call** when the command supports it:

~~~powershell
$errorsForThisCall = @()

Get-Item -LiteralPath './missing.txt' `
    -ErrorAction SilentlyContinue `
    -ErrorVariable errorsForThisCall

"Errors recorded for call: $($errorsForThisCall.Count)"
~~~

If you need to append to an existing variable using applicable common-parameter syntax, PowerShell supports the `+` prefix:

~~~powershell
$errorsForThisCall = @()

Get-Item -LiteralPath './missing-a.txt' `
    -ErrorAction SilentlyContinue `
    -ErrorVariable +errorsForThisCall

Get-Item -LiteralPath './missing-b.txt' `
    -ErrorAction SilentlyContinue `
    -ErrorVariable +errorsForThisCall
~~~

`-ErrorVariable` lets you report errors per step without scanning the entire `$Error` history. Yet capturing errors and suppressing display **does not automatically decide** success/failure: business policy must still be enforced explicitly.

## 15. Errors in Pipelines: Partial Data Is Not Necessarily a Complete Result

PowerShell pipelines stream objects step by step. A cmdlet traversing directories can emit readable files and then hit an access-denied directory:

~~~powershell
Get-ChildItem -LiteralPath './data' -File -Recurse |
    Select-Object FullName, Length
~~~

If one branch hits a non-terminating error, downstream may have already received **some objects**. Seeing a list of results does not prove the scan completed fully.

### 15.1. Policy Requiring a Complete Scan

~~~powershell
try {
    $items = @(
        Get-ChildItem -LiteralPath './data' -File -Recurse `
            -ErrorAction Stop
    )

    Write-Output "Completed scan: $($items.Count) files"
}
catch {
    throw "Directory scan failed or is incomplete: $($_.Exception.Message)"
}
~~~

This snippet uses `@(...)` to collect objects into an array and reports the count only when the command finishes without a halting error. It fits moderate datasets; for directories with millions of files, design streaming processing and suitable commit/rollback policies rather than buffering everything in RAM.

### 15.2. Policy Accepting Partial Results

~~~powershell
$scanErrors = @()

$items = @(
    Get-ChildItem -LiteralPath './data' -File -Recurse `
        -ErrorAction Continue `
        -ErrorVariable scanErrors
)

[pscustomobject]@{
    ItemsFound     = $items.Count
    ErrorsReported = $scanErrors.Count
    Complete       = ($scanErrors.Count -eq 0)
}
~~~

A result with `Complete = $false` reflects that errors occurred during scanning. This report **does not assume unseen files truly do not exist**.

### 15.3. Streaming and Early Output

If a function emits results while iterating, the caller may already start consuming data **before** an error occurs later. A `throw` at the end **does not automatically recall** actions downstream already performed.

For workflows requiring "all or nothing," consider pre-validation, staging storage, appropriate transactions, or a "completed" marker protocol before committing. This is an important difference between **error reporting** and **business atomicity**.

## 16. `$?` and `$LASTEXITCODE`: Status Differs from `ErrorRecord`

PowerShell has two automatic variables that are easily confused:

| Variable | Primary Meaning | What to Avoid |
| --- | --- | --- |
| `$?` | Success/failure status of the most recent command or pipeline per PowerShell rules | Reading too late after another command; assuming it is a numeric exit code |
| `$LASTEXITCODE` | Exit code of the most recent applicable native program, or certain special script calls | Treating it as a universal status for all cmdlets; values can be stale if no new native command ran |

Example with a cmdlet:

~~~powershell
Get-Item -LiteralPath './not-found.txt' -ErrorAction SilentlyContinue
$cmdletSucceeded = $?

"Cmdlet succeeded? $cmdletSucceeded"
~~~

Save `$?` **immediately after the call to check**. The line `"Cmdlet succeeded?... "` is another statement/expression and can alter `$?`.

With a native executable:

~~~powershell
# Run only if python is in PATH.
& python -c 'import sys; sys.exit(7)'
$nativeExitCode = $LASTEXITCODE

"Native exit code: $nativeExitCode"
~~~

`$nativeExitCode` is a number, not an `ErrorRecord`. When building scripts invoking external commands, check exit codes per the CLI contract; some programs use multiple non-zero values for cases like "not found," "access error," or "bad config."

### 16.1. `$LASTEXITCODE` May Still Hold an Old Value

~~~powershell
& python -c 'import sys; sys.exit(7)'
$codeAfterPython = $LASTEXITCODE

# PowerShell cmdlets do not necessarily reset LASTEXITCODE.
Get-Date

$codeAfterPython
$LASTEXITCODE
~~~

Without a new native process updating the variable, `$LASTEXITCODE` can retain the old value. **Do not check a cmdlet by reading `$LASTEXITCODE`**. For cmdlets, use error stream / terminating error handling or appropriate status checks.

### 16.2. `return` and `exit` Differ

- `return` in a function/script normally controls leaving scope and can output a Success value.
- `throw` emits a PowerShell terminating error.
- `exit 1` sets the termination code in applicable script/host contexts; when typed directly in an interactive PowerShell session, `exit` can close the session.
- A native executable has its own exit-code contract and does not automatically convert every non-zero exit code into a PowerShell `catch` exception across all versions/configurations.

For scripts used in CI, explicitly decide **which business failures cause the job to exit non-zero**.

## 17. Running Native Programs: stderr Is Not a Terminating Error

A native command can:

1. Write diagnostic info to **stderr**.
2. Write data to **stdout**.
3. Exit with an **exit code**.

These three are related yet not synonymous. Example:

~~~powershell
# Program writes stderr yet still finishes successfully (code 0).
& python -c 'import sys; print("warning", file=sys.stderr); sys.exit(0)'
$code = $LASTEXITCODE
"Exit code: $code"
~~~

Across many toolchains, stderr is also used for progress/warnings. Never treat every stderr line as a terminating error, and never treat empty stderr as proof of success.

### 17.1. Checking That the Executable Exists

~~~powershell
$python = Get-Command python -CommandType Application `
    -ErrorAction SilentlyContinue

if ($null -eq $python) {
    throw 'Python executable is not available in PATH'
}

& $python.Source -c 'import sys; sys.exit(7)'
$exitCode = $LASTEXITCODE

if ($exitCode -ne 0) {
    throw "Python exited with code $exitCode"
}
~~~

This snippet demonstrates the sequence: verify the command is callable, execute, **save exit code immediately**, apply non-zero stop policy. In real applications, finding the executable alone does not guarantee execute permissions or the expected version/API.

### 17.2. `-ErrorAction Stop` Does Not Replace Exit Code Checks

Do not write:

~~~powershell
# DO NOT RELY ON THIS to catch every native exit code:
# & python -c 'import sys; sys.exit(7)' -ErrorAction Stop
~~~

A native program can receive `-ErrorAction` as **its own argument** rather than a PowerShell common parameter. When invoking native applications, prefer checking `$LASTEXITCODE` per contract.

Some newer PowerShell versions support configuration variables like `$PSNativeCommandUseErrorActionPreference` to integrate non-zero native exit behavior with error handling. Availability and defaults depend on version/mode; **do not assume all PowerShell versions auto-throw terminating errors when a native command returns non-zero**.

### 17.3. Redirecting stdout/stderr Is Not Exception Catching

~~~powershell
& python -c 'import sys; print("OUT"); print("ERR", file=sys.stderr)' `
    1> native-output.log `
    2> native-errors.log
~~~

These two files record stdout/stderr data at the redirection layer; they do not redefine the program's **exit code**. How PowerShell turns native stderr into stream records and handles encoding has changed across versions (notably 7.x releases). When binary bytes must be preserved, use appropriate APIs/files and test on the exact runtime instead of assuming `>` always preserves raw bytes.

## 18. Comparing Bash and PowerShell

Bash and PowerShell check errors differently. When writing cross-platform scripts, do not mechanically port one shell's idioms into the other.

| Topic | Bash/POSIX shell | PowerShell |
| --- | --- | --- |
| Normal command returning status | Numeric exit status, read via `$?` | Success/failure via `$?`; native executables use `$LASTEXITCODE` |
| Reporting error messages | Write to stderr with `>&2` or program APIs | Error stream (`2`), usually `ErrorRecord` |
| Structured error catching | Status/`if`/`case`/`trap` branches per shell rules | `try/catch/finally` for terminating errors |
| Effect of non-zero code | `if ! cmd`; `set -e` has many exemptions | Native non-zero is not uniformly a terminating error across all versions |
| Ignoring errors | Condition/status logic; hiding stderr does not fix exit status | `-ErrorAction`, `$ErrorActionPreference` for supporting commands |
| Multi-step pipelines | Status usually from last command; Bash has `pipefail` | Object pipelines and Error stream; check command errors and completion criteria |

Simple Bash example:

~~~bash
if cp -- "$source" "$destination"; then
    printf 'Copy succeeded\n'
else
    status=$?
    printf 'Copy failed, exit code=%s\n' "$status" >&2
    exit "$status"
fi
~~~

PowerShell example illustrating control-flow decisions when a read operation can fail:

~~~powershell
try {
    $item = Get-Item -LiteralPath './input.txt' -ErrorAction Stop
    "Input item: $($item.FullName)"
}
catch {
    throw "Cannot use input file: $($_.Exception.Message)"
}
~~~

Do not directly equate Bash's `set -e` with `$ErrorActionPreference = 'Stop'` as identical switches: they act on different mechanisms and have distinct contextual exceptions.

## 19. Error-Handling Strategy by Business Contract

Before choosing `Write-Error` or `throw`, decide whether that failure makes **the entire outcome unacceptable**.

| Scenario | Usually Appropriate Handling | Reason |
| --- | --- | --- |
| Corrupt optional record during import allowing partial results | `Write-Error`, collect error records, report skipped count | Deliberately continues while transparently signaling incomplete data |
| Required config file cannot be read | `throw` or `-ErrorAction Stop` + rethrow | No basis to proceed |
| Write operation cannot complete | Terminating error and suitable cleanup/rollback | Avoid claiming success with invalid state |
| Stale cache info that is still usable | `Write-Warning` | Notable condition, not necessarily an error |
| Optional filename does not exist | `Test-Path` conditional branch or intentionally handled error | Avoid unexpected errors on an expected branch |
| Native command reports exit code 7 | Handle code 7 specifically per tool contract | Do not assume all non-zero codes share equal severity |
| Retry hits transient failure | Catch applicable error, bound attempts and delay | Avoid infinite loops or repeating non-idempotent actions |

### 19.1. Do Not Retry Every Terminating Error

Syntax errors, permanent permission denials, or invalid arguments will not fix themselves on retry. Retry only when the error is known to be **transient**, the operation is **idempotent**, or re-execution is controlled; for data-writing tasks, consider whether the first attempt already caused partial side effects.

Principled example (no network or file writes):

~~~powershell
$maxAttempts = 3

for ($attempt = 1; $attempt -le $maxAttempts; $attempt++) {
    try {
        # Replace with an idempotent action having -ErrorAction Stop.
        $value = Get-Date -ErrorAction Stop
        Write-Output $value
        break
    }
    catch {
        if ($attempt -eq $maxAttempts) {
            throw
        }

        Write-Warning "Retrying after attempt $attempt"
    }
}
~~~

`Get-Date` is not meant to fail here; the loop structure illustrates policy, not a claim that all errors should be retried.

### 19.2. Skipping with Accounting vs. Swallowing Errors

~~~powershell
$skipped = 0
$processed = 0

foreach ($text in @('10', 'bad', '20')) {
    $number = 0

    if ([int]::TryParse($text, [ref] $number)) {
        $processed++
    }
    else {
        $skipped++
        Write-Warning "Skipping invalid integer: $text"
    }
}

[pscustomobject]@{
    Processed = $processed
    Skipped   = $skipped
    Complete  = ($skipped -eq 0)
}
~~~

This example **proactively classifies an invalid value** via a conditional branch without needing to raise an exception for expected malformed input. In real systems, if policy demands an error instead of a warning, use the right stream and status per contract.

## 20. Sample Script: Reading a Required File and Reporting Errors Clearly at the Script Boundary

The snippet below shows a complete PowerShell script that can be saved separately as `read-report.ps1` during practice. **You do not need to create the script file in this lesson**; the content is an example only. It only reads the input file, checks conditions, emits **JSON on Success** when succeeding, and returns a **non-zero exit code** on failure.

~~~powershell
# read-report.ps1
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [ValidateNotNullOrEmpty()]
    [string] $Path
)

try {
    # Do not ignore file/permission/IO errors.
    $item = Get-Item -LiteralPath $Path -ErrorAction Stop

    if ($item.PSIsContainer) {
        throw "Expected a file but got a directory: $Path"
    }

    $content = Get-Content -LiteralPath $Path -Raw -ErrorAction Stop

    # Emit only business data on the Success stream.
    [pscustomobject]@{
        InputPath  = $item.FullName
        Characters = $content.Length
        Status     = 'ok'
    } | ConvertTo-Json -Compress

    # Intended for scripts run in a separate PowerShell process.
    exit 0
}
catch {
    $message = $_.Exception.Message

    # Continue after writing error so the script sets the exit code.
    Write-Error -Message "Report failed: $message" -ErrorAction Continue

    exit 1
}
~~~

**Points to check:**

1. `-LiteralPath` preserves literal `[ ]`, `*`, or `?` characters in pathnames.
2. `-ErrorAction Stop` routes applicable non-terminating cmdlet errors into `catch`.
3. `throw` is used when the target is a directory while the program expects a file.
4. Success output contains only JSON data; arbitrary log lines are not mixed into Success.
5. `catch` reports on the Error stream and calls `exit 1` at the **process/script boundary**.
6. `Write-Error -ErrorAction Continue` prevents an unexpected `Stop` preference from blocking `exit 1`. Production scripts may use alternative logging/stderr mechanisms as needed.
7. `$content.Length` is the string length per .NET rules, **not the file size in bytes**.
8. The script does not modify the source file, yet can still expose full paths and error messages in logs; weigh security policies.

If the script is called in a separate process in PowerShell 7:

~~~powershell
# Run once read-report.ps1 has been created separately in a scratch folder.
& pwsh -NoProfile -File './read-report.ps1' -Path './input.txt'

$exitCode = $LASTEXITCODE

if ($exitCode -ne 0) {
    Write-Warning "Report process failed: $exitCode"
}
~~~

When using Windows PowerShell 5.1, the executable is usually `powershell.exe` instead of `pwsh`. Run only if the script and input file actually exist, and verify execution policy/environment permissions. In an **interactive session**, do not copy `exit` from a script to the top level because it can close your working session.

### 20.1. If You Need to Continue with Partial Data

Do not replace every `-ErrorAction Stop` with `SilentlyContinue`. Instead, define a clear contract: which files may be skipped, which errors cannot be ignored, error limits, `ErrorRecord` logging, and a `Complete` flag on the report. For all-or-nothing workflows, stage and commit so downstream never consumes an incomplete report.

## 21. Workflow for Diagnosing a PowerShell Error

When you see an error yet the script keeps running, or have `try/catch` yet `catch` does not run, check in order:

1. **What command emitted the error?** A PowerShell cmdlet, advanced function, or native executable?
2. **Is the error actually on the Error stream?** `Write-Warning`/`Write-Information` are not `Write-Error`. Native stderr also has separate semantics.
3. **Is the error non-terminating or terminating?** If the command keeps processing other items, it may be non-terminating; check the command's contract.
4. **What is the active preference?** Is `$ErrorActionPreference` or `-ErrorAction` overriding it?
5. **Is `Stop` needed to catch it?** Place `-ErrorAction Stop` on supporting commands, or use `throw` when required conditions are unmet.
6. **Does `catch` truly handle it or just print and continue?** If it must fail, use `throw`/exit code or return a clear status.
7. **Have you inspected `ErrorRecord`?** Check `Exception`, `CategoryInfo`, `FullyQualifiedErrorId`, and `InvocationInfo` when needed.
8. **Is there partial data on Success?** Do not treat existing output as a complete list if a traversal step failed.
9. **If native:** save `$LASTEXITCODE` right after the command, distinguishing exit code from stderr content.
10. **Is redirection hiding messages?** `2>` or `*>` can hide errors from the terminal while they still occur.
11. **Are secrets leaking during debugging?** Avoid printing full `$Error`, input data, and tokens to public logs.
12. **Verify behavior with read-only commands** before putting the same logic into delete, overwrite, or update operations.

### 21.1. Quick Troubleshooting Table

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| `try/catch` does not catch missing-file error | Cmdlet emits a non-terminating error | Use `-ErrorAction Stop` |
| Script prints error lines yet still produces an "ok" report | Caller ignores Error stream and partial output | Design a `Complete` contract; fail when mandatory sources err |
| Error "disappears" after `2> $null` | Only hid/redirected output, did not handle the error | Handle state/exceptions rather than relying on the screen |
| `$Error[0]` refers to an old error | Reading session-wide error history | Capture errors via `-ErrorVariable` or `catch` |
| Native command returns code 7 yet catch does not run | Native non-zero does not auto-throw in current config | Check `$LASTEXITCODE` |
| Cmdlet's `$LASTEXITCODE` looks like 7 | Stale code from a prior native command | Do not use `LASTEXITCODE` for cmdlets |
| `Write-Error` inside `catch` does not fail the script | Non-terminating error and `catch` finished | Rethrow or set exit code at the boundary |
| CI hangs indefinitely | Preference `Inquire` or interactive prompt | Use non-interactive policies |
| Setting preference `Stop` stops traversal early | Changed non-terminating behavior of commands | Scope per command/block and define partial policy |
| Parse error never enters `catch` in the same script | Script could not start executing | Fix syntax; use separate parser/tests |

## 22. Self-Practice Exercises

### Exercise A — Predicting `Write-Error`

~~~powershell
Write-Output 'A'
Write-Error 'Example failure'
Write-Output 'B'
~~~

**Question:** Under the typical `ErrorAction` setting `Continue`, does line `B` run?

**Guidance:** Yes, it can run; `Write-Error` is normally non-terminating by default. The two Success data values are `A` and `B`, while the error goes to the Error stream.

### Exercise B — Why Didn't `catch` Run?

~~~powershell
try {
    Get-Item -LiteralPath './missing.txt'
}
catch {
    'Caught!'
}
~~~

**Answer:** `Get-Item` usually emits a non-terminating error when the file is missing. Add `-ErrorAction Stop` so applicable errors enter `catch`.

### Exercise C — Catching Errors Without Swallowing Them

Write a `try/catch` block reading a required file with `Get-Content -LiteralPath -ErrorAction Stop`, add a diagnostic log line in `catch`, and still pass the error back to the caller.

**Reference Answer:**

~~~powershell
try {
    $text = Get-Content -LiteralPath './required.txt' -Raw -ErrorAction Stop
    $text
}
catch {
    Write-Warning 'Required input cannot be read'
    throw
}
~~~

### Exercise D — Warning or Error?

A program uses a stale cache yet can still return valid data; another case is a missing required config file. Choose `Write-Warning`, `Write-Error`, or `throw` for each scenario and explain its effect on control flow.

**Guidance:** Stale cache is typically a Warning; missing required input usually requires a terminating error.

### Exercise E — Preserving the Original Error

What is the difference between `throw` and `throw $_.Exception.Message` inside `catch`?

**Guidance:** Argumentless `throw` rethrows the current error; throwing the message creates a new error, potentially losing original type/stack/context.

### Exercise F — Native Exit Codes

One program prints `warning` to stderr and returns code `0`; another prints nothing and returns code `2`. What should you base success/failure on?

**Guidance:** The program's exit code contract, `$LASTEXITCODE`, and business outcomes; never rely solely on stderr.

### Exercise G — `$Error` History

Why isn't `$Error[0]` a reliable way to check whether the command that just ran failed?

**Guidance:** It is an error history that may hold older records; use `catch`, `-ErrorVariable`, or the call's contracted status.

### Exercise H — Partial Results

A script scans 100 directories, skips access errors on 3 directories, and still reports "scan succeeded." What is the problem?

**Guidance:** The data is incomplete. Report the exact count of failed directories and `Complete=$false`, or fail the entire run if business rules require a complete scan.

### Exercise I — Preference Scope

Why shouldn't you set `$ErrorActionPreference = 'Stop'` permanently in an interactive shell just to debug one command?

**Guidance:** It affects all subsequent commands/functions; use `-ErrorAction Stop` locally or inside a child scope.

### Exercise J — Designing a CI Job

A script generates a read-only report. A required input file is missing. Describe the behavioral contract covering Success output, Error message, and exit code when run in a separate PowerShell process.

**Guided Answer:** Do not emit a false success report; emit an appropriate `ErrorRecord`/stderr message, return a non-zero exit code, and log sufficient context without leaking secrets.

## 23. Retention Checklist

- [ ] Have I distinguished **non-terminating** and **terminating errors** for each command?
- [ ] Do continuable errors have a **partial-result contract** and explicit error collection?
- [ ] Are mandatory conditions enforced with `throw` or `-ErrorAction Stop`?
- [ ] Does `try/catch` receive terminating errors rather than assuming all messages are caught?
- [ ] Does `catch` decide whether an error is **handled** or **rethrown**, instead of printing and forgetting?
- [ ] Does `finally` clean up resources without being treated as rollback?
- [ ] Are preferences scoped narrowly or placed on individual commands?
- [ ] Have I inspected `ErrorRecord` type/structure instead of parsing message strings alone?
- [ ] Is `$Error` avoided as the sole status indicator for the current run?
- [ ] Is `$?` read right after a command when needed, before other commands change it?
- [ ] For native executables, is `$LASTEXITCODE` checked per CLI contract?
- [ ] Do I avoid equating stderr, redirection, `ErrorRecord`, and exit codes?
- [ ] Do pipelines avoid claiming completeness when only partial data was received?
- [ ] Could any warnings trigger interactive prompts and hang CI jobs?
- [ ] Do error logs protect paths, tokens, and sensitive data?
- [ ] Is status verified at the script/process boundary before side-effectful steps?

**Conclusion:** **Non-terminating errors** signal an issue while allowing PowerShell to continue; **terminating errors** redirect control flow to exception handling or propagate outward to the caller. `Write-Error` fits when intentionally accepting partial results; `throw` and `-ErrorAction Stop` halt execution when valid output cannot be guaranteed. `try/catch/finally` manages errors and resources, while `$LASTEXITCODE` serves native executables per their exit-code contracts. A reliable script must **clearly express when to continue, when to stop, and what defines success**, rather than merely trying to make error messages disappear from the terminal.
