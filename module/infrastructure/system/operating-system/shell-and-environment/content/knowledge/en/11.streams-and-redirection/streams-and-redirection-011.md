# Additional Streams in PowerShell

In a terminal, data, errors, warnings, progress, and debugging information often appear together on the screen. Yet **appearing on the same screen does not mean they travel through the same stream**. PowerShell has a richer semantic output model than plain stdout/stderr: six redirectable streams consisting of **Success, Error, Warning, Verbose, Debug, and Information**. Understanding them helps scripts return clean data through pipelines, report errors properly, and write logs without breaking JSON or downstream results.

This lesson belongs to the **Streams and Redirection** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Building on shells, paths, quoting, environment variables, pipelines, and exit codes, we learn how to classify PowerShell output, redirect by stream, control messages via preferences, and distinguish cmdlets from native programs.

**After this lesson, you will be able to:**

- Identify the six numbered streams `1` through `6` and each stream's purpose.
- Redirect Warning, Verbose, Debug, and Information individually instead of relying only on `>` or `2>`.
- Use `*>`, `n>&1`, and append operators purposefully.
- Explain why `Write-Progress` and certain host displays are not redirected data like the six streams above.
- Distinguish error messages from terminating errors, native exit codes, and pipeline objects.
- Design PowerShell scripts that emit stable Success data, useful logs, and avoid exposing secrets.

## 1. How Does PowerShell Classify Output?

In Bash, beginners first learn three standard file descriptors: stdin (`0`), stdout (`1`), and stderr (`2`). PowerShell also connects to OS streams when running external programs, yet adds **dedicated logical streams** for PowerShell messages.

A PowerShell command can emit result data and diagnostic information at the same time:

~~~text
                       PowerShell command
                               |
                +--------------+-------------+
                |                            |
       Success stream (1)           Diagnostic streams
                |                            |
       Pipeline / data                     Error (2)
       for next command                   Warning (3)
                                           Verbose (4)
                                            Debug (5)
                                     Information (6)

Progress: rendered separately, not redirected via 1> ... 6>
~~~

Example:

~~~powershell
Get-Process |
    Select-Object -First 3 Name, Id
~~~

`Get-Process` emits **process objects** onto the Success stream, and `Select-Object` receives those objects for further processing. PowerShell pipelines between cmdlets are not merely line-delimited text strings.

An error, warning, or debug message is not by default a data object meant for `Select-Object`. This is why control/operational content should be separated from program results.

## 2. Six Redirectable Streams

| Number | Stream Name | Common Emitter | Purpose |
| ---: | --- | --- | --- |
| `1` | **Success** | `Write-Output`, `Get-Item` | Results for the caller and pipeline |
| `2` | **Error** | `Write-Error`, cmdlet errors | Errors to handle or investigate |
| `3` | **Warning** | `Write-Warning` | Warnings that may not require stopping |
| `4` | **Verbose** | `Write-Verbose` | Operational details when requested |
| `5` | **Debug** | `Write-Debug` | Deep diagnostics, possibly interactive |
| `6` | **Information** | `Write-Information`, modern `Write-Host` mechanism | General information, operational events |

The **Information (6)** stream was added in **PowerShell 5.0**, so it is present in Windows PowerShell 5.1 and PowerShell 7.x. Display behavior, encoding, and native stream handling can differ across versions and hosts.

Important notes:

- Having data on **Success (1)** does not prove the entire command succeeded. A command can emit data and then report a non-terminating error.
- Having a Warning does not automatically mean an error, nor does it set a native exit code.
- Streams other than Success generally serve users or logging systems; merge them into Success only when the receiving program genuinely expects them.
- Number `3` in PowerShell is **Warning**, not a Unix file descriptor to extrapolate from Bash's `3>&1`.

## 3. Success Stream (1): Returning Data Instead of Messages

`Write-Output` emits values onto the Success stream:

~~~powershell
Write-Output 'alpha'
Write-Output 'beta'
~~~

You can use a pipeline:

~~~powershell
'alpha', 'beta' |
    ForEach-Object { $_.ToUpperInvariant() }
~~~

Output:

~~~text
ALPHA
BETA
~~~

In PowerShell, an expression not assigned or discarded in an appropriate position can also emit results **implicitly**:

~~~powershell
function Get-Double {
    param([int] $Value)
    $Value * 2
}

Get-Double -Value 8
~~~

The result is the single number `16`. Yet if you add a message as data:

~~~powershell
function Get-DoubleBad {
    param([int] $Value)

    "Processing $Value"
    $Value * 2
}

Get-DoubleBad -Value 8
~~~

the function emits **two Success objects**: the diagnostic string and the number. Downstream commands like `Measure-Object` or `ConvertTo-Json` may count or serialize both.

Proper approach:

~~~powershell
function Get-DoubleSafe {
    [CmdletBinding()]
    param([int] $Value)

    Write-Verbose "Processing $Value"
    $Value * 2
}

Get-DoubleSafe -Value 8
Get-DoubleSafe -Value 8 -Verbose
~~~

In both calls, Success data remains solely the number `16`. The second call also emits the Verbose message on its dedicated stream.

## 4. Error Stream (2): PowerShell Errors

`Write-Error` creates an `ErrorRecord`, normally a **non-terminating** error by default: the command can continue running after emitting the error.

~~~powershell
Write-Error 'One item could not be processed'
Write-Output 'Continuing with next step'
~~~

Redirecting Error to a file:

~~~powershell
Get-Item -LiteralPath './not-found.txt' 2> errors.log
~~~

The example intentionally accesses a non-existent path for demonstration. `2>` sends the Error stream into `errors.log`; **it does not mean the error is resolved or the process automatically succeeded**.

### 4.1. Non-Terminating and Terminating Errors

When a script cannot continue if a step fails, use `-ErrorAction Stop` with an appropriate cmdlet and `try/catch`:

~~~powershell
try {
    Get-Item -LiteralPath './not-found.txt' -ErrorAction Stop
}
catch {
    Write-Warning "Cannot continue: $($_.Exception.Message)"
}
~~~

`-ErrorAction Stop` can promote a cmdlet's non-terminating error into a terminating condition for `catch` to handle. `throw` creates a terminating error:

~~~powershell
function Assert-InputFile {
    param([string] $Path)

    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw "Missing input file: $Path"
    }
}
~~~

`Write-Warning` inside `catch` only notifies the user: if the caller needs to know the job failed, use `throw` or a status/result with an explicit contract instead of merely printing a warning.

### 4.2. Redirection Differs from Error Handling

`2> file` changes **where error content is displayed or written**; it does not replace `try/catch`, validation, rollback, or execution-result checking. Never treat "no longer seeing errors on screen" as proof a task succeeded.

## 5. Warning Stream (3): Noteworthy Conditions

`Write-Warning` is typically used when a task can still proceed yet the user should be alerted:

~~~powershell
function Get-SampleReport {
    [CmdletBinding()]
    param()

    Write-Warning 'Using cached data'
    [pscustomobject]@{
        Source = 'cache'
        Count  = 12
    }
}
~~~

Calling it:

~~~powershell
Get-SampleReport |
    Select-Object Source, Count
~~~

The report object passes through the Success stream; the warning does not turn into a data row in the report. Redirecting the warning:

~~~powershell
Get-SampleReport 3> warnings.log
~~~

Only the warning is written to `warnings.log`, while the Success result can still appear on screen or continue down the pipeline.

Choose Error when the result is actually **invalid**, rather than using Warning to hide a failure. Conversely, stale cache or upcoming deprecation fits Warning better.

## 6. Verbose Stream (4): Detailed Info on Request

`Write-Verbose` describes processing steps, options, or data sources used:

~~~powershell
function Get-ConfigValue {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string] $Name)

    Write-Verbose "Reading configuration: $Name"

    [pscustomobject]@{
        Name  = $Name
        Value = 'sample'
    }
}
~~~

Normal call:

~~~powershell
Get-ConfigValue -Name 'APP_MODE'
~~~

Call with details enabled:

~~~powershell
Get-ConfigValue -Name 'APP_MODE' -Verbose
~~~

`[CmdletBinding()]` lets the function accept appropriate common parameters such as `-Verbose`, `-Debug`, and `-ErrorAction`. The returned data stays unchanged; only Verbose messages are enabled.

Redirecting Verbose separately:

~~~powershell
Get-ConfigValue -Name 'APP_MODE' -Verbose 4> verbose.log
~~~

Without enabling Verbose via `-Verbose` or an appropriate preference, this stream normally displays no messages. Thus adding `4>` alone does not guarantee Verbose messages will be emitted.

### 6.1. Verbose Is Not Success Output

~~~powershell
function Get-CountBad {
    'Counting...'  # Accidentally leaks into Success.
    5
}

Get-CountBad | Measure-Object
~~~

`Measure-Object` may count both the message and the number. Fix with `Write-Verbose`:

~~~powershell
function Get-CountGood {
    [CmdletBinding()]
    param()

    Write-Verbose 'Counting...'
    5
}

Get-CountGood -Verbose | Measure-Object
~~~

Now downstream receives exactly **one data object** on Success. This is a foundational principle for producing testable output, especially when exporting JSON/CSV.

## 7. Debug Stream (5): Deep Diagnostics

`Write-Debug` is used for troubleshooting details such as decision branches, temporary state, or internal computation steps:

~~~powershell
function Test-Decision {
    [CmdletBinding()]
    param([int] $Value)

    Write-Debug "Raw input value=$Value"
    $Value -ge 10
}
~~~

Debug does not normally display by default. `-Debug` and `$DebugPreference` control behavior, yet **some Debug configurations can prompt the user or enter interactive inquiry mode**. Avoid enabling `-Debug` carelessly in CI jobs.

To observe Debug without interactive prompts, the example below scopes `Continue` inside an isolated script block:

~~~powershell
& {
    $oldPreference = $DebugPreference
    try {
        $DebugPreference = 'Continue'
        Write-Debug 'Diagnostic detail'
    }
    finally {
        $DebugPreference = $oldPreference
    }
} 5> debug.log
~~~

`5>` redirects the Debug stream to a file. The example uses only a synthetic message; in real systems, never write secrets or sensitive data to Debug just because it is normally hidden.

**Verbose** serves operators needing a process narrative; **Debug** typically serves developers analyzing deeper internal state. Not every operator needs both enabled.

## 8. Information Stream (6): Operational Events

`Write-Information` fits when emitting an event that is neither pipeline data nor an error, warning, or debug trace:

~~~powershell
Write-Information 'Import started' -InformationAction Continue
~~~

Under common default preferences, Information messages may stay silent; `-InformationAction Continue` makes the intent to emit information explicit in the example.

PowerShell supports attaching tags to information records:

~~~powershell
Write-Information 'Import completed' -Tags 'Audit', 'Import' `
    -InformationAction Continue
~~~

The Information stream can carry an **InformationRecord** with message, tags, and metadata. If an application needs to preserve metadata for logging, prefer collecting structured records via suitable APIs/parameters; when redirected to text, records may be formatted.

Redirection:

~~~powershell
Write-Information 'Import completed' -InformationAction Continue 6> information.log
~~~

### 8.1. Information Keeps Data Uncorrupted

~~~powershell
function Get-Count {
    [CmdletBinding()]
    param()

    Write-Information 'Counting sample items' -InformationAction Continue
    3
}

Get-Count | Measure-Object
~~~

`Measure-Object` receives only **one number** on Success. If "Counting sample items" were emitted with `Write-Output`, it would also become pipeline data and skew the result.

## 9. Write-Host and the Information Stream

`Write-Host` is typically used for content presented directly on the terminal:

~~~powershell
Write-Host 'Job is starting'
Write-Output 3
~~~

In **PowerShell 5.0 and later**, `Write-Host` is implemented atop the Information stream mechanism and its messages can be redirected with `6>` in appropriate cases:

~~~powershell
Write-Host 'Host message' 6> host-information.log
~~~

However, this **does not mean every host-drawn UI element** (such as interactive prompts, progress bars, or colors) is captured verbatim in a redirection file.

Choose the right API for the goal:

- **`Write-Output`**: primary data for the caller to process.
- **`Write-Information`**: operational events and stream-controllable notices.
- **`Write-Host`**: display messages intended for a human watching the terminal.
- **`Write-Verbose`**: extra narrative requested by the user.
- **`Write-Debug`**: deep debugging details.

Never use `Write-Host` to return data to a machine-readable pipeline.

## 10. Progress: Distinct from the Six Redirectable Streams

`Write-Progress` updates execution progress:

~~~powershell
for ($i = 1; $i -le 5; $i++) {
    $percent = [int](100 * $i / 5)

    Write-Progress -Activity 'Sample task' `
        -Status "Item $i of 5" `
        -PercentComplete $percent
}

Write-Progress -Activity 'Sample task' -Completed
~~~

Progress is rendered through a host mechanism and **is not one of the six redirected streams `1>` through `6>`**. Do not expect `*> all.log` to record full progress-bar UI updates or screen redraws.

If a CI job needs auditable progress logs, emit meaningful milestones via `Write-Information` or a structured logger while keeping `Write-Progress` as optional UI display.

`$ProgressPreference` controls progress display in scope; do not alter preferences session-wide just to test one command without knowing its effect on other work.

## 11. Stream Redirection Operators

PowerShell supports redirecting individual streams, merging a stream into Success, or capturing all redirectable streams:

| Operator | Effect |
| --- | --- |
| `> file` or `1> file` | Writes Success stream to file |
| `2> file` | Writes Error stream |
| `3> file` | Writes Warning stream |
| `4> file` | Writes Verbose stream |
| `5> file` | Writes Debug stream |
| `6> file` | Writes Information stream |
| `*> file` | Writes all redirectable streams |
| `n>> file` | Appends stream `n` to file |
| `n>&1` | Merges stream `n` into Success stream |
| `*>&1` | Merges all redirectable streams into Success stream |

`>` does not mean "capture everything on the screen"; by default it redirects **Success (1)**. Warnings, errors, or progress can still display if not routed on their respective streams.

### 11.1. Overwriting and Appending

~~~powershell
Write-Warning 'First warning' 3> warnings.log
Write-Warning 'Second warning' 3>> warnings.log
~~~

`3>` normally creates/overwrites the file; `3>>` appends. Run this example only in a **practice directory** where `warnings.log` holds no data to keep. For real logs, account for permissions, size limits, and concurrent writers.

### 11.2. Separating Results from Warnings

~~~powershell
function Invoke-Sample {
    [CmdletBinding()]
    param()

    Write-Warning 'Partial results'
    [pscustomobject]@{
        Item  = 'A'
        Count = 2
    }
}

Invoke-Sample 1> results.txt 3> warnings.txt
~~~

`results.txt` receives Success output formatted as text; `warnings.txt` receives the warning. If machine-readable structured data is needed, pass **Success objects** to `ConvertTo-Json` or `Export-Csv` instead of relying on `1>`'s default text formatting.

### 11.3. Separating Verbose and Information

~~~powershell
Get-ConfigValue -Name 'APP_MODE' -Verbose 4> verbose.log

Write-Information 'Test event' -InformationAction Continue `
    6> information.log
~~~

The `4>` operator does not force Verbose messages to be emitted on its own: emission still depends on `-Verbose` and preferences. Information likewise requires explicit emission/display settings.

## 12. Merging Streams into Success with `n>&1`

Sometimes the caller wants a diagnostic stream to flow through the pipeline as data:

~~~powershell
function Invoke-Check {
    [CmdletBinding()]
    param()

    Write-Output 'DATA'
    Write-Warning 'Check one condition'
}

Invoke-Check 3>&1 |
    ForEach-Object { "Received: $_" }
~~~

`3>&1` routes Warning into the Success stream. Downstream commands may receive both data objects and warning records; never assume all items share the same business object type.

Merge all redirectable streams:

~~~powershell
Invoke-Check *>&1 |
    ForEach-Object { "Received: $_" }
~~~

Write all redirectable streams to one file:

~~~powershell
Invoke-Check *> combined.log
~~~

`*>` is convenient for quick manual investigation, yet loses object/stream distinctions once formatted as text. It **does not capture all UI**, such as progress bars.

### 12.1. Why Merging Can Break a Pipeline

~~~powershell
Invoke-Check | Measure-Object
Invoke-Check 3>&1 | Measure-Object
~~~

Object counts can differ: the second call includes the warning inside Success. If downstream runs `ConvertTo-Json` or `Export-Csv`, mixing diagnostic records can corrupt the schema.

With complex redirections, **operator order can affect outcomes**. Unless merging is genuinely needed, keep each stream separate.

## 13. Experimenting with All Six Streams

The following function intentionally emits each type of output, including a non-terminating error, to practice distinguishing streams:

~~~powershell
function Invoke-StreamLab {
    [CmdletBinding()]
    param()

    Write-Output 'SUCCESS: sample record'
    Write-Error 'ERROR: intentional sample' -ErrorAction Continue
    Write-Warning 'WARNING: fallback is active'
    Write-Verbose 'VERBOSE: reading settings' -Verbose

    # Avoid interactive -Debug prompts in the exercise.
    $previous = $DebugPreference
    try {
        $DebugPreference = 'Continue'
        Write-Debug 'DEBUG: internal state'
    }
    finally {
        $DebugPreference = $previous
    }

    Write-Information 'INFORMATION: sample event' `
        -InformationAction Continue
}
~~~

Run in a **test directory** verified not to hold log files you must keep:

~~~powershell
Invoke-StreamLab `
    1> success.log `
    2> error.log `
    3> warning.log `
    4> verbose.log `
    5> debug.log `
    6> information.log
~~~

Expected:

| File | Stream |
| --- | --- |
| `success.log` | Success with `SUCCESS: sample record` |
| `error.log` | Error with intentional error message |
| `warning.log` | Warning |
| `verbose.log` | Verbose |
| `debug.log` | Debug |
| `information.log` | Information |

Formatting, prefixes, encoding, and metadata may differ by PowerShell version/host; this experiment checks **correct stream routing**, not byte-for-byte identical text across all machines.

**Attention:** the function emits an ErrorRecord and Success data together. Seeing one record in `success.log` **does not mean** the whole job completed validly. Real scripts need explicit policies on errors and exit status.

## 14. Preference Variables Controlling Streams

PowerShell provides `*Preference` variables controlling how messages are handled and displayed.

| Variable | Related Stream | Common Values |
| --- | --- | --- |
| `$ErrorActionPreference` | Error | `Continue`, `Stop`, `SilentlyContinue` |
| `$WarningPreference` | Warning | `Continue`, `Stop`, `SilentlyContinue` |
| `$VerbosePreference` | Verbose | `SilentlyContinue`, `Continue` |
| `$DebugPreference` | Debug | `SilentlyContinue`, `Continue`, `Inquire` |
| `$InformationPreference` | Information | `SilentlyContinue`, `Continue` |
| `$ProgressPreference` | Progress | `Continue`, `SilentlyContinue` |

Other states exist depending on stream and version. Some `Stop` values trigger termination; `Inquire` can prompt interactively and is unsuitable for headless CI.

Check current preferences:

~~~powershell
$ErrorActionPreference
$WarningPreference
$VerbosePreference
$DebugPreference
$InformationPreference
$ProgressPreference
~~~

### 14.1. Prefer Per-Command Common Parameters

~~~powershell
Get-ConfigValue -Name 'APP_MODE' -Verbose

Get-Item -LiteralPath './input.txt' -ErrorAction Stop
~~~

`-Verbose` requests emitting Verbose details on supporting commands. `-ErrorAction Stop` converts certain non-terminating errors into conditions catchable with `try/catch`.

`-WarningAction` and `-InformationAction` control their respective messages when supported by the command. Avoid enabling `-Debug` uncontrolled in automated jobs since it can trigger interactive prompts.

### 14.2. `SilentlyContinue` Does Not Prove Success

`SilentlyContinue` usually suppresses display, **without fixing business errors**. For Error, hiding messages does not guarantee usable results. For Verbose/Information, emitting and capturing records depends on preferences, commands, and redirection; when logs matter, verify on the exact target runtime.

## 15. Capturing Info into Variables Instead of Files

Cmdlets and advanced functions support common parameters to store certain record types in variables.

~~~powershell
function Get-SampleItem {
    [CmdletBinding()]
    param()

    Write-Warning 'Using default item'
    Write-Information 'Fetching default' -InformationAction Continue

    [pscustomobject]@{
        Id     = 7
        Status = 'ready'
    }
}
~~~

Capture results, warnings, and information separately:

~~~powershell
$warnings = @()
$information = @()

$data = Get-SampleItem `
    -WarningVariable warnings `
    -InformationVariable information

$data
$warnings
$information
~~~

Useful common parameters:

- `-ErrorVariable`: captures ErrorRecords.
- `-WarningVariable`: captures Warning records.
- `-InformationVariable`: captures InformationRecords.
- `-OutVariable`: captures Success data.
- `-ErrorAction`, `-WarningAction`, `-InformationAction`: control message action behavior.
- `-Verbose` and `-Debug`: enable corresponding diagnostics.

Never assume native executables support PowerShell common parameters; options of `git.exe`, `python.exe`, or other apps belong to their own CLI contracts. Nor is there a single common parameter covering every stream with identical semantics.

## 16. Native Executables: stdout/stderr Differ from PowerShell Records

When invoking native programs such as `git`, `python`, or `node` from PowerShell, they normally write to the OS's **stdout** and **stderr**. PowerShell connects them to redirection/pipelines, yet native output is not identical to cmdlet Success objects or ErrorRecords.

Example if Python is in PATH:

~~~powershell
& python -c 'import sys; print("OUT"); print("ERR", file=sys.stderr)' `
    1> native-stdout.log `
    2> native-stderr.log
~~~

Normally `native-stdout.log` receives `OUT`, and `native-stderr.log` receives `ERR`.

### 16.1. stderr Does Not Mean the Process Failed

A CLI can print warnings or progress to stderr and still exit with **code 0**. Therefore:

- Data on stderr **does not prove** the job failed.
- Absence of stderr data **does not prove** the job succeeded.
- When checking native processes, rely on the **exit-code contract** and `$LASTEXITCODE`.
- PowerShell 7.2+ changed how redirected native stderr interacts with `$Error` and `$ErrorActionPreference`. Do not extrapolate Windows PowerShell 5.1 behavior across all PowerShell 7.x versions.

Example capturing the exit code immediately after a native command:

~~~powershell
& python -c 'import sys; sys.exit(7)'
$exitCode = $LASTEXITCODE

if ($exitCode -ne 0) {
    Write-Error "Native process failed: exit code $exitCode"
}
~~~

`$LASTEXITCODE` primarily tracks exit codes of native commands and specific contexts, **not the general outcome of every cmdlet**. `$?` indicates success/failure of the most recent command/pipeline under PowerShell rules and changes as the next command runs; do not rely on it for long-lived status storage.

### 16.2. Encoding and Binary Data

PowerShell redirection has version-dependent encoding behavior, especially when redirecting native stdout. **PowerShell 7.4** improved byte preservation from native stdout when redirecting to files, yet never assume all redirections across all versions preserve binary payloads unchanged.

For images, archives, NUL-containing data, or binary payloads, choose appropriate byte-stream/file APIs and verify integrity (e.g., checksums) on the target runtime.

## 17. Separating Data and Logs for Stable Pipelines

A function emitting PowerShell objects:

~~~powershell
function Get-SafeProcessSample {
    [CmdletBinding()]
    param()

    Write-Verbose 'Collecting sample process objects'

    Get-Process |
        Select-Object -First 3 Name, Id
}
~~~

Convert to JSON:

~~~powershell
Get-SafeProcessSample -Verbose | ConvertTo-Json
~~~

Verbose can be displayed separately, while `ConvertTo-Json` receives **only Success objects**. If the function misused `Write-Output` for `"Processing..."`, the JSON would gain invalid schema entries.

A clear output contract should separate:

1. **Success:** primary objects or data, stable schema.
2. **Error:** errors to handle or investigate.
3. **Warning:** notable conditions not necessarily halting execution.
4. **Verbose:** operational narrative when requested.
5. **Debug:** deep troubleshooting state.
6. **Information:** operational events that do not pollute the data pipeline.
7. **Progress:** optional UI updates.

## 18. Pattern for Separating Data and Logs in Automated Jobs

Demo function using synthetic data only:

~~~powershell
function Invoke-ReportPreview {
    [CmdletBinding()]
    param()

    Write-Information 'Preview started' -InformationAction Continue
    Write-Verbose 'Using synthetic data'
    Write-Warning 'Not production data'

    [pscustomobject]@{
        Name  = 'sample'
        Count = 3
    }
}
~~~

Redirect each stream in a test directory:

~~~powershell
Invoke-ReportPreview -Verbose `
    1> report-data.txt `
    3> report-warnings.txt `
    4> report-verbose.txt `
    6> report-events.txt
~~~

If JSON is needed instead of a text table, pipe Success objects through a serializer:

~~~powershell
Invoke-ReportPreview -Verbose 3> warnings.log 4> verbose.log 6> events.log |
    ConvertTo-Json |
    Set-Content -LiteralPath './report.json' -Encoding utf8
~~~

The last example **writes `report.json`** and can overwrite it if it already exists. Only execute with verified target paths, or use temporary files and safe replacement policies for real data.

### 18.1. When to Merge All Streams?

~~~powershell
Invoke-ReportPreview -Verbose *> all.log
~~~

Suitable for quick diagnostic captures, yet loses object and stream distinctions once formatted to text. If downstream needs machine-readable JSON/CSV, keep Success data separate from diagnostic info.

## 19. Safety and Security in Logging

Separating streams does not automatically protect secrets:

- Never log passwords, tokens, API keys, or connection strings to Verbose/Debug simply because they are usually hidden.
- Operators or CI may enable `-Verbose` or Debug and upload all output as artifacts.
- `error.log`, `verbose.log`, and `information.log` require appropriate access permissions and retention policies.
- `*>` can capture **more sensitive information than intended**.
- Never use redirection as a substitute for `try/catch`, exit-code checks, or validation.
- When handling pathnames with spaces, wildcards, and symlinks, verify targets and use `-LiteralPath` on supporting cmdlets.
- When invoking native executables, inspect stdout/stderr/exit codes per the application's contract; never equate stderr with ErrorRecord across all versions.

The goal of logging is **enough data to investigate without exposing anything beyond need-to-know**.

## 20. Common Mistakes

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| JSON contains `"Processing..."` string | Log written via `Write-Output` | Use Verbose/Information |
| `1>` does not stop warnings on screen | Warning is stream `3` | Use `3>` or WarningAction |
| Redirected error then thought job succeeded | Redirect only changes output target | Check exceptions/exit codes |
| `4>` is empty | Verbose was not enabled | Add `-Verbose` if appropriate |
| Debug stalls CI waiting for confirmation | Interactive `-Debug`/`Inquire` | Pick non-interactive mode |
| `*>` does not contain progress bar | Progress is not streams 1..6 | Log progress milestones separately |
| Information does not show | Preference is normally silent | Use `-InformationAction Continue` |
| Native writes stderr yet exits 0 | Stderr is also used for diagnostics | Check `$LASTEXITCODE` |
| `2>&1` pollutes pipeline | Error records merged into Success | Merge only when desired |
| Log file format differs across environments | Different versions/encodings | Check target runtime |

Quick check:

~~~powershell
$PSVersionTable.PSVersion
$ErrorActionPreference
$VerbosePreference
$DebugPreference
$InformationPreference

# Write only one test warning.
Write-Warning 'Test warning' 3> warnings-test.log
~~~

When debugging real issues, inspect **which process is running**, PowerShell version, host, working directory, permissions, and arguments. Avoid enabling full-session logs around sensitive data.

## 21. Practice Exercises

### Exercise A — Counting Success Data

~~~powershell
function Get-TwoNumbers {
    [CmdletBinding()]
    param()

    Write-Warning 'Sample only'
    10
    20
}

Get-TwoNumbers | Measure-Object
~~~

**Question:** How many Success objects does `Measure-Object` receive?

**Answer:** two numbers; Warning sits on stream `3` and does not automatically become a data item on the pipeline.

### Exercise B — Redirecting Warning Separately

Write a command keeping both numbers in Success while writing the warning to a file:

~~~powershell
Get-TwoNumbers 3> warnings.log
~~~

### Exercise C — When Verbose Does Not Appear

A function contains `Write-Verbose 'Working'`, yet normally shows no message. Enable Verbose for a single invocation and save it to a file.

~~~powershell
Get-ConfigValue -Name 'APP_MODE' -Verbose 4> verbose.log
~~~

**Explanation:** `Write-Verbose` is normally controlled by preferences; you must request emitting diagnostics before redirecting.

### Exercise D — Native stderr and Exit Code

An executable prints `Warning: using cache` to stderr and exits with code `0`. Should it be considered a failure merely because stderr was non-empty?

**Guidance:** No. Check the application contract, exit code, and business outcome. Do not treat every native stderr line as a PowerShell terminating error.

### Exercise E — Merging Streams and Result Counts

Compare:

~~~powershell
Get-TwoNumbers | Measure-Object
Get-TwoNumbers 3>&1 | Measure-Object
~~~

**Guidance:** in the second call, the warning merges into Success and can alter downstream record counts. When clean data is required, never merge diagnostic streams.

### Exercise F — Progress and Logs

You use `Write-Progress` to display percentages, yet `*> run.log` does not record every progress bar change. How should you design this?

**Guidance:** use Progress for UI; emit meaningful progress milestones via Information or a structured logger for persistence and auditing.

### Exercise G — Catching a Cmdlet Error

~~~powershell
try {
    Get-Item -LiteralPath './missing.txt' -ErrorAction Stop
}
catch {
    Write-Error "Cannot load input: $($_.Exception.Message)"
}
~~~

**Question:** Why is `-ErrorAction Stop` useful? If the script must stop after `catch`, is `Write-Error` alone enough?

**Guidance:** Stop converts matching non-terminating errors into catchable exceptions. `Write-Error` inside `catch` can still be non-terminating; use `throw` or explicit state logic when halting is mandatory.

### Exercise H — Choosing a Stream for Each Message Type

Choose the appropriate stream for each scenario:

1. Return a list of records to the next command.
2. Report that a required file cannot be read.
3. Warn that stale cache is in use.
4. Detailed info when running with `-Verbose`.
5. Internal state for debugging.
6. Job start/completion events.
7. Display percentage completion of a job.

**Suggested answers:** Success, Error, Warning, Verbose, Debug, Information, and Progress. A failure in step 2 may require `throw` if work cannot continue.

### Exercise I — Designing Logs Without Polluting JSON

A function returns a `[pscustomobject]` and also calls `Write-Output 'Loading...'`, then pipes the output to `ConvertTo-Json`. Explain the design flaw and rewrite following **Success contains only data**.

**Guidance:** move `"Loading..."` to Verbose or Information, and run `ConvertTo-Json` solely on business objects.

## 22. Pre-Build Checklist for PowerShell Pipelines

- [ ] Is primary data emitted on the **Success stream** with a stable schema?
- [ ] Are critical failures handled with Error/`throw` rather than merely printing warnings?
- [ ] Do Warnings match the right severity and stay out of data?
- [ ] Can Verbose/Debug be toggled safely without leaking secrets?
- [ ] Does Information serve operational events without corrupting JSON/CSV?
- [ ] Is Progress treated as **separate display**, without expecting `*>` to capture the full UI?
- [ ] Did I choose the right `1>`, `2>`, `3>`, `4>`, `5>`, `6>`, or `*>`?
- [ ] Are any `n>&1` statements accidentally mixing diagnostic records into data?
- [ ] Are native executables checked for **stdout, stderr, and `$LASTEXITCODE`**?
- [ ] Do log files have clear paths, permissions, encoding, and overwrite/append policies?
- [ ] Is redirection used for **recording** rather than masquerading as **error handling**?
- [ ] Have I tested on the exact target PowerShell version, OS, and host?

**Conclusion:** PowerShell distinguishes six redirectable output streams: **Success (1), Error (2), Warning (3), Verbose (4), Debug (5), and Information (6)**. This separation keeps **pipeline data clean** while routing diagnostics where they belong. `Write-Progress` and certain host visuals use separate mechanisms; `*>` does not capture every UI element. When automating, emit to the proper stream, check real exit codes and errors, and protect both log files and inter-process data.