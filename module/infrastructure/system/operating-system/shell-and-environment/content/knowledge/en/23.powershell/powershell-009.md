# Output, Error, Warning, Verbose, and Information Streams

## 1. Why Does PowerShell Have Multiple Streams Instead of One Output?

In a shell command, everything appearing on screen does not carry the same meaning. A program may return **data for downstream steps**, while also reporting **errors**, **warnings**, **operational updates**, and **diagnostic details**. If all of that mixes into one text stream, calling scripts struggle to distinguish result records from auxiliary messages.

PowerShell solves this with **purpose-built output streams**. Normal success data flows through **Success stream 1**, while errors, warnings, verbose details, debug output, and operational information travel on separate channels. This is central to the **PowerShell** chapter of **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**: mastering shells, paths, quoting, environment variables, stdin/stdout/stderr, pipelines, and exit codes for **safe, testable** automation while distinguishing PowerShell from Bash.

### 1.1. Learning Objectives

Learners will be able to:

- Name PowerShell's six streams, identify their stream numbers, and explain each role.
- Write commands that emit **result objects** without polluting the pipeline with log text.
- Distinguish `Write-Output`, `Write-Error`, `Write-Warning`, `Write-Verbose`, `Write-Debug`, `Write-Information`, and `Write-Host`.
- Use **preference variables** and **CommonParameters** to control what is shown or acted upon.
- Redirect `1>`, `2>`, `3>`, `4>`, `5>`, `6>`, `*>`, and `2>&1` intentionally.
- Explain why `Write-Error` is not synonymous with `throw` and why `try/catch` does not automatically catch non-terminating errors.
- Understand differences when invoking native programs on Windows PowerShell 5.1 vs. PowerShell 7+, particularly stdout/stderr and encoding.
- Design logging, status checks, and tests so diagnostic messages never corrupt JSON/CSV data or hide errors.

### 1.2. Conceptual Stream Diagram

```mermaid
flowchart LR
    C["Cmdlet / function / script"] --> S1["1 Success: object data"]
    C --> S2["2 Error: ErrorRecord"]
    C --> S3["3 Warning"]
    C --> S4["4 Verbose"]
    C --> S5["5 Debug"]
    C --> S6["6 Information"]
    S1 --> P["PowerShell pipeline"]
    S2 --> H["Display / redirect / error handling"]
    S3 --> H
    S4 --> H
    S5 --> H
    S6 --> H
    P --> R["Filtering, formatting, export"]
```

The diagram highlights one core fact: **the Success stream is the normal pipeline data path**. The remaining streams emit separate messages/records that do not become input objects for the next command unless you **explicitly merge or redirect them**.

## 2. Reference Table of PowerShell's Six Streams

| Number | Stream Name | Typical Producers | Purpose |
| --- | --- | --- | --- |
| **1** | **Success / Output** | `Write-Output`, expressions, `return` | Result objects for the pipeline |
| **2** | **Error** | `Write-Error`, cmdlet errors | `ErrorRecord` items for diagnostics and error handling |
| **3** | **Warning** | `Write-Warning` | Notable conditions that do not necessarily fail the task |
| **4** | **Verbose** | `Write-Verbose` | Detailed execution steps when requested by the user |
| **5** | **Debug** | `Write-Debug` | Deep troubleshooting info, optionally prompting depending on config |
| **6** | **Information** | `Write-Information`, modern `Write-Host` usages | Operational updates, taggable messages |

**Version note:** the **Information stream (6)** was introduced in **PowerShell 5.0**. PowerShell 7 keeps all six streams, though **native program** redirection and encoding behavior changed across versions. When supporting both Windows PowerShell 5.1 and PowerShell 7, test on both.

### 2.1. These Six Streams Are Not Six Unix File Descriptors

In Bash or native Unix programs, you encounter **stdin fd 0**, **stdout fd 1**, and **stderr fd 2**. In PowerShell, streams 1–6 represent **logical channels inside the PowerShell engine**. They do not correspond to a Unix process owning file descriptors 3, 4, 5, and 6 for warning/verbose/debug/information.

That explains why:

- A **cmdlet** can emit a dedicated `WarningRecord` that native programs lack directly.
- PowerShell pipelines **transfer .NET objects** on the success stream, not necessarily raw stdout byte streams.
- Redirection operators look similar to Unix shells, yet object conversion, record handling, and encoding follow PowerShell rules.

### 2.2. Do Not Assume Stream `0` Means Unix-Style Stdin

PowerShell receives input through **pipelines**, parameters, paths, `Get-Content`, and native program stdin. The table 1–6 covers **PowerShell output streams**. Do not assume every PowerShell command supports `0<` like POSIX sh or that PowerShell has an output/redirection stream named `Input 0` with identical syntax.

### 2.3. "Displayed on Screen" Does Not Mean "Flows Through the Pipeline"

`Write-Warning '...'` prints text on screen, yet a command after `|` does not receive that warning string as success input. Always separate **host message display** from **Success stream data passed downstream**.

## 3. Success Stream (1): Data for the Pipeline

PowerShell is an **object-oriented** shell. A cmdlet like `Get-Process` sends **process objects** onto the Success stream; downstream commands filter by `ProcessName` or `Id` without parsing text tables.

```powershell
Get-Process |
    Select-Object -First 3 ProcessName, Id
```

This list depends on the host and permissions, so output varies. Objects selected mid-pipeline stay structured; only at the end of the pipeline does the display formatter render a visible table.

### 3.1. `Write-Output` Emits Objects, Not Just "Prints Text"

```powershell
$record = [pscustomobject]@{
    Task = 'import'
    Processed = 12
    Succeeded = $true
}

Write-Output $record |
    Select-Object Task, Processed
```

The command after `|` receives a **PowerShell object** with properties, not a string mimicking the terminal table layout.

### 3.2. Bare Expressions Inside Functions Also Emit Output

```powershell
function Get-Answer {
    42
}

$answer = Get-Answer
$answer
```

`42` goes onto the Success stream even without `Write-Output`. In PowerShell, any **uncaptured or unsuppressed expression/statement result** inside a function or script becomes output.

This surprises developers accustomed to languages where `return` is the sole way to return values.

### 3.3. `return` Does Not Mean "Print and Exit the Entire Script"

In PowerShell, `return $value` emits the value to output and exits **the current execution scope** (such as the function or script block), not necessarily the entire PowerShell process. `Write-Output` emits data and lets remaining statements continue.

```powershell
function Get-Mode {
    return 'Safe'
}

Get-Mode
```

When CI needs an explicit **process exit code**, use `exit <code>` at the entry point or proper termination logic; **objects on the Success stream never become exit codes automatically**.

### 3.4. An Unintended Emitted Value Can Break the Pipeline

```powershell
function Get-Result {
    'Starting work...'
    [pscustomobject]@{ Result = 'OK' }
}

$result = Get-Result
$result.Count
```

Here the function emits **two objects**: a log string and a result object. If the caller expects a single object, downstream logic breaks.

**Better:**

```powershell
function Get-Result {
    [CmdletBinding()]
    param()
    Write-Verbose 'Starting work...'
    [pscustomobject]@{ Result = 'OK' }
}

$result = Get-Result -Verbose
$result.Result
```

`Write-Verbose` handles diagnostics while business results stay on **Success**. Declaring **`[CmdletBinding()]`** enables `-Verbose` via CommonParameters without contaminating pipeline data.

### 3.5. Seemingly "Side-Effect-Only" Calls Can Emit Output

A .NET method returning a value can accidentally insert extra items into a function's output:

```powershell
function Get-Items {
    $list = [System.Collections.ArrayList]::new()
    $list.Add('alpha')       # Add() returns index 0
    $list.Add('beta')        # Add() returns index 1
    $list.ToArray()
}

Get-Items
```

This function emits **0, 1, alpha, beta** instead of only the two strings, because `ArrayList.Add()` returns the insertion index and PowerShell writes uncaptured expression values to the Success stream.

Fix by discarding **only the unwanted return values**:

```powershell
function Get-Items {
    $list = [System.Collections.ArrayList]::new()
    [void]$list.Add('alpha')
    [void]$list.Add('beta')
    $list.ToArray()
}
```

You can use `$null = ...` or `... | Out-Null` for values you want discarded, though never suppress real errors merely to keep the screen "clean."

## 4. Error Stream (2): Errors Are Typically `ErrorRecord` Objects

PowerShell reserves **stream 2** for errors. For standard cmdlets and functions, errors are represented as **`ErrorRecord`** objects holding exception details, error category, invocation location, and target object.

```powershell
Write-Error 'Khong doc duoc tep dau vao'
```

By default, `Write-Error` creates a **non-terminating error**: it reports the error without forcibly halting the entire script. This is a key distinction from `throw`.

### 4.1. Non-Terminating Does Not Mean Terminating

```powershell
Write-Error 'Buoc 1 gap loi'
Write-Output 'Buoc 2 van co the chay'
```

Under common `$ErrorActionPreference = 'Continue'`, you see both the error and the subsequent output. Conversely:

```powershell
try {
    throw 'Thao tac bat buoc that bai'
    'This will not be produced'
}
catch {
    Write-Warning "Caught: $($_.Exception.Message)"
}
```

`throw` raises a **terminating error**, transferring control out of the current path to an enclosing `catch` handler.

### 4.2. `try/catch` Does Not Automatically Catch Non-Terminating Errors

```powershell
try {
    Get-Content -LiteralPath './missing-input-file-xyz.txt'
    'After Get-Content'
}
catch {
    'Catch ran'
}
```

If `Get-Content` emits only a non-terminating error under `Continue`, `catch` **does not run** and the next statement executes. When reading the file is mandatory:

```powershell
try {
    $lines = Get-Content -LiteralPath './missing-input-file-xyz.txt' -ErrorAction Stop
    Write-Output $lines
}
catch {
    Write-Error "Khong doc duoc input: $($_.Exception.Message)"
    throw
}
```

- `-ErrorAction Stop` promotes the cmdlet's non-terminating error into a terminating error so `catch` handles it.

- `throw` after logging propagates the failure upward instead of swallowing a mandatory failure and reporting success.

- Avoid logging the exact same error repeatedly if higher layers already log unhandled exceptions.

### 4.3. `$Error` Is an Error History, Not an Exit Code

The automatic variable `$Error` stores recent error records per PowerShell session rules. It can contain **errors from earlier commands**, not just the current step. `$Error.Count > 0` is not a success/failure contract, and error records can hold sensitive details.

### 4.4. `$?` and `$LASTEXITCODE` Differ from the Error Stream

`$?` tracks the status of the most recent PowerShell operation. `$LASTEXITCODE` tracks the **exit code of the most recent native program** or script run accordingly.

```powershell
Get-Item -LiteralPath './missing-input-file-xyz.txt' -ErrorAction SilentlyContinue
$lastCmdSucceeded = $?
"Last cmdlet succeeded: $lastCmdSucceeded"
```

Hiding an error with `SilentlyContinue` does not turn a failed operation into a successful one. Conversely, `$LASTEXITCODE` can retain a stale value from an **earlier** native command; never use it as the status code of `Write-Warning` or cmdlets.

## 5. Warning Stream (3): A Warning Is Not Necessarily a Failure

The **Warning** stream notifies users about noteworthy conditions where execution can still proceed **per contract**.

```powershell
Write-Warning 'Hai dong trong se duoc bo qua'

[pscustomobject]@{
    ValidRows   = 8
    IgnoredRows = 2
}
```

The result object flows through Success, while the warning travels on **stream 3**. If skipping two blank rows is permitted, this channel fits well. If full data is mandatory, **raise an error** rather than issuing a warning and returning `Success=$true`.

### 5.1. CommonParameter `-WarningAction`

```powershell
function Invoke-WarningDemo {
    [CmdletBinding()]
    param()

    Write-Warning 'Sample warning'
    Write-Output 'OK'
}

Invoke-WarningDemo -WarningAction SilentlyContinue
Invoke-WarningDemo -WarningAction Continue
```

In an advanced function with `[CmdletBinding()]`, `-WarningAction` overrides warning handling for that call. `SilentlyContinue` hides normal warning display **without** converting warnings into Success data.

Other actions such as `Stop` or `Inquire` can be used if the script contract requires them. However, interactive prompts hang unattended CI, and `Stop` requires matching exception handling.

### 5.2. Saving Warnings Separately

```powershell
Invoke-WarningDemo 3> './warnings.log'
```

Warnings redirect to the file, while `OK` continues on Success. `>` **overwrites** the target file: use only test paths or authorized destinations.

## 6. Verbose Stream (4): Operational Details on Demand

Verbose output explains what a command is doing: how many rows arrived, which directory is next, or which phase finished. It must never carry mandatory pipeline data or be the sole channel for critical errors.

```powershell
function Get-ReportSummary {
    [CmdletBinding()]
    param([Parameter(Mandatory)][int]$InputRows)

    Write-Verbose "Received $InputRows rows"
    $accepted = [math]::Max(0, $InputRows - 2)
    Write-Verbose "Accepted $accepted rows"

    [pscustomobject]@{
        Total    = $InputRows
        Accepted = $accepted
    }
}

Get-ReportSummary -InputRows 10
Get-ReportSummary -InputRows 10 -Verbose
```

The first call returns only **the result object**. The second adds verbose diagnostics while keeping the Success stream object cleanly structured.

### 6.1. Verbose Benefits Machine-Readable Formats

```powershell
Get-ReportSummary -InputRows 10 |
    ConvertTo-Json -Compress
```

Because logs use `Write-Verbose` instead of `Write-Output 'Processing...'`, JSON on the Success stream stays uncontaminated. Enabling `-Verbose` for diagnostics leaves the output object structure intact.

### 6.2. Verbose Is Not Displayed by Default

Under normal settings, `Write-Verbose` is hidden because the default preference is **SilentlyContinue**. For functions/cmdlets supporting CommonParameters, pass `-Verbose` or adjust the preference within an **isolated test scope**.

Never put information that **must be processed** into verbose output assuming every caller sees it; defaults suppress it.

## 7. Debug Stream (5): Deep Investigation, Not Routine Logging

The Debug stream supports deep investigation, such as non-sensitive intermediate values or branch decisions.

```powershell
function Invoke-Calculation {
    [CmdletBinding()]
    param([int]$Count)

    Write-Debug "Input count: $Count"
    $result = $Count * 2
    Write-Output $result
}

Invoke-Calculation -Count 4
```

In normal sessions, Debug output is **hidden**. Contrary to "adding `-Debug` just prints extra logs," certain Debug configurations **pause and prompt for confirmation** on every debug message. Therefore:

- Never pass `-Debug` carelessly in non-interactive CI jobs that cannot answer prompts.
- To see detailed diagnostics non-interactively, prefer **Verbose** or temporarily set `$DebugPreference` inside a tight scope and restore it.
- Never write passwords, tokens, access keys, or sensitive data into Debug/Verbose even though they are hidden by default; callers can enable them.

### 7.1. Observing Debug Without Mutating Session-Wide Config

```powershell
& {
    $DebugPreference = 'Continue'
    Write-Debug 'Diagnostic checkpoint'
    Write-Output 'DONE'
}
```

The `& { ... }` script block isolates the preference override from the **parent session**. Setting `Continue` prints debug messages without triggering `Inquire` prompts.

### 7.2. Debug Is Not an Error Signal

`Write-Debug 'Something unexpected'` does not replace `Write-Error` or `throw`. Callers should never have to parse debug sentences to tell whether an operation succeeded or failed. Report status via error streams and explicit contracts.

## 8. Information Stream (6): Taggable Operational Updates

Information is stream **6**, added in PowerShell 5.0 for operational messages that are neither primary data, errors, nor warnings. `Write-Information` accepts a message or object as `MessageData` and supports **Tags** for categorization.

```powershell
Write-Information -MessageData 'Started data import' -Tags 'Job','Import'
Write-Output ([pscustomobject]@{ Imported = 5 })
```

Under standard defaults, `Write-Information` is **hidden** (`SilentlyContinue`), while the `Imported` object still flows along Success.

### 8.1. Displaying Information Intentionally

```powershell
Write-Information -MessageData 'Import checkpoint' -InformationAction Continue
```

`-InformationAction Continue` displays information for that specific call per PowerShell rules. Prefer per-call flags over changing `$InformationPreference` globally when observing one step.

### 8.2. `-InformationVariable` Captures Information Records

On commands supporting CommonParameters:

```powershell
$records = $null
Write-Information -MessageData 'Phase 1' -Tags 'Phase' -InformationVariable records

$records | ForEach-Object {
    $_.MessageData
}
```

`-InformationVariable` collects **`InformationRecord`** objects for caller inspection. Even when host display is suppressed by preference, capturing into a variable lets callers process records by contract.

### 8.3. Tags Categorize; They Do Not Ship Logs

```powershell
Write-Information -MessageData 'Imported 15 rows' -Tags 'Import','Metrics'
```

Tags are simply metadata for downstream collectors or filters; they **do not push logs to a server**, write files, or guarantee retention. You must still design storage destinations, formats, and retention policies.

## 9. `Write-Host` and Why Never to Use It for Data Output

`Write-Host` is designed to **display messages directly to the user/host**, such as visual prompts or status indicators. Since Windows PowerShell 5.0, it routes through the **Information stream** in key respects, making it subject to stream 6 redirection.

```powershell
Write-Host 'Ready for interactive user'
Write-Output ([pscustomobject]@{ Ready = $true })
```

**Important differences:**

- `Write-Host` is not the API for returning data objects to a pipeline.
- `Write-Output`/expressions emit objects onto Success for `Where-Object`, `Export-Csv`, and `ConvertTo-Json`.
- `Write-Host` messages still display on the host even when `$InformationPreference` defaults to `SilentlyContinue`; do not rely on that preference to silence `Write-Host`.
- Suppressing `Write-Host` in modern versions uses mechanisms like `6> $null` or appropriate actions where supported; verify on the target host and version.

### 9.1. Anti-Pattern: User Logs Mixed into Data

```powershell
function Get-DataBad {
    Write-Output 'Loading...'
    [pscustomobject]@{ Name = 'A'; Count = 3 }
}

Get-DataBad | ConvertTo-Json
```

The JSON output includes **both `'Loading...'` and the object**, breaking the expected schema.

### 9.2. Good Pattern: Separate Data Stream from Messages

```powershell
function Get-Data {
    [CmdletBinding()]
    param()

    Write-Verbose 'Loading data'
    Write-Information 'Data source: local demo' -Tags 'Source'
    [pscustomobject]@{ Name = 'A'; Count = 3 }
}

Get-Data -Verbose | ConvertTo-Json
```

JSON comes strictly from the **Success stream**, while Verbose/Information stay on their own channels (unless merged intentionally). This is vital whenever another program parses stdout as a data protocol.

## 10. Preference Variables and CommonParameters: Who Controls Visibility?

PowerShell uses **preference variables** to set default behavior for each stream. Cmdlets and advanced functions also support **CommonParameters** to override behavior per invocation.

| Stream | Related Preference | Common Parameters |
| --- | --- | --- |
| Error (2) | `$ErrorActionPreference` | `-ErrorAction`, `-ErrorVariable` |
| Warning (3) | `$WarningPreference` | `-WarningAction`, `-WarningVariable` |
| Verbose (4) | `$VerbosePreference` | `-Verbose` |
| Debug (5) | `$DebugPreference` | `-Debug` |
| Information (6) | `$InformationPreference` | `-InformationAction`, `-InformationVariable` |
| Success (1) | No direct "hide success data" preference | Filter pipeline, capture to variable, or redirect `1>` |

Preferences support values like `Continue`, `SilentlyContinue`, `Stop`, `Inquire`, `Ignore`, and others **depending on preference type, version, and context**. Not every value is valid or identical across all streams.

### 10.1. Inspect Current Preferences Without Modifying the Session

```powershell
[pscustomobject]@{
    Error       = $ErrorActionPreference
    Warning     = $WarningPreference
    Verbose     = $VerbosePreference
    Debug       = $DebugPreference
    Information = $InformationPreference
}
```

This is strictly **read-only**. Normally Error and Warning default to `Continue` (visible), while Verbose/Debug/Information default to `SilentlyContinue` (hidden). However, profiles, modules, or hosts can alter them; always inspect the **running** configuration.

### 10.2. Prefer CommonParameters at the Call Site

```powershell
function Invoke-Check {
    [CmdletBinding()]
    param()

    Write-Verbose 'Checking prerequisites'
    Write-Warning 'Optional cache is missing'
    Write-Output 'CHECK_OK'
}

Invoke-Check -Verbose -WarningAction SilentlyContinue
```

This enables verbose and suppresses warnings **for that single invocation** per advanced function semantics—much cleaner than altering session-wide preferences and forgetting to revert them.

Never assume external tools like `git.exe` or `python.exe` understand `-WarningAction` or `-Verbose` in PowerShell's sense. CommonParameters belong to PowerShell cmdlets/advanced functions; native options follow each tool's CLI contract.

### 10.3. Scoping Preference Variables Inside a Script Block

```powershell
$outside = $VerbosePreference
& {
    $VerbosePreference = 'Continue'
    Write-Verbose 'Visible in this example scope'
}

"Outer preference unchanged: $($VerbosePreference -eq $outside)"
```

`&` runs the script block in a child scope, isolating the verbose preference change from the outer session. Remember that `. { ... }` (*dot-sourcing*) or modifying parent scopes behaves differently. In libraries, keep changes **local and explicitly restored**.

### 10.4. `SilentlyContinue`, `Ignore`, and `Stop` Are Not Synonymous

- **`SilentlyContinue`** suppresses message display while still performing side effects such as recording a non-terminating error in `$Error` depending on stream semantics.
- **`Ignore`** drops the message entirely in supporting contexts and must not be treated like `SilentlyContinue` when collecting error variables.
- **`Stop`** escalates a non-terminating message/error into a **terminating** condition to handle.
- **`Inquire`** prompts the user; avoid in CI jobs or headless scripts.

Once code calls `throw` to raise a terminating error, setting `$ErrorActionPreference = 'SilentlyContinue'` cannot "rescue" execution in a normal flow; use `try/catch` or proper error control.

### 10.5. `$PSDefaultParameterValues` Can Also Alter Behavior

PowerShell supports parameter defaults via `$PSDefaultParameterValues`. In sessions with complex profiles or plugins, a function might implicitly receive `-ErrorAction` or `-Verbose` defaults unexpected by the author.

When output visibility differs on another machine, inspect **preferences**, passed CommonParameters, profiles, and environment defaults.

## 11. Redirecting PowerShell Streams Purposefully

PowerShell supports redirection by **stream number**. Common operators:

| Operator | Purpose |
| --- | --- |
| `1> file` or `> file` | Redirect Success stream to file |
| `1>> file` or `>> file` | Append Success stream to file |
| `2> file` | Redirect Error stream to file |
| `3> file` | Redirect Warning stream to file |
| `4> file` | Redirect Verbose stream to file |
| `5> file` | Redirect Debug stream to file |
| `6> file` | Redirect Information stream to file |
| `*> file` | Redirect all supported PowerShell output streams to file |
| `*>> file` | Append all supported streams to file |
| `2>&1` | Merge Error stream into Success stream |
| `3>&1`, `4>&1`, `5>&1`, `6>&1` | Route corresponding stream into Success stream |
| `2> $null` | Discard Error stream output for that command |

**Rule to remember:** `>` overwrites the target file; `>>` appends. Test only with **dedicated exercise log files**, never paths to real documents you do not intend to replace.

### 11.1. Emitting Multiple Streams Together

```powershell
function Invoke-StreamSample {
    [CmdletBinding()]
    param()

    Write-Output ([pscustomobject]@{
        Stage  = 'demo'
        Result = 1
    })
    Write-Error 'Sample recoverable error'
    Write-Warning 'Sample warning'
    Write-Verbose 'Sample verbose detail'
    Write-Debug 'Sample debug detail'
    Write-Information 'Sample information message' -Tags 'Demo'
}

Invoke-StreamSample -Verbose
```

Under standard configuration, you see the **Success object**, Error, Warning, and Verbose (because `-Verbose` was passed). Debug and Information remain hidden if their preferences stay silent. Yet **hidden does not mean absent as records or unredirectable**.

### 11.2. Capturing Success and Error Separately

```powershell
Invoke-StreamSample -Verbose 1> './success.log' 2> './errors.log'
```

This sends Success and Error to **two separate files**. Warning, Verbose, and other streams still follow current preferences/redirection.

Notably, Success stream objects written to a file become **text representations** rendered by PowerShell's formatting/redirection system—not a binary file preserving live .NET objects. When structure must survive, use `Export-Clixml`, JSON, or CSV with an explicit schema.

### 11.3. Redirecting Verbose and Information Separately

```powershell
Invoke-StreamSample -Verbose -InformationAction Continue 4> './verbose.log' 6> './information.log'
```

Verbose output goes to `verbose.log`; Information goes to `information.log` when emitted. Remaining streams still render to the host.

Not every redirected stream preserves its **original record shape** in files; `>` involves stringification/formatting.

### 11.4. `*>` Helps Troubleshooting, Yet Is Not Structured Logging

```powershell
Invoke-StreamSample -Verbose -InformationAction Continue *> './all-streams.log'
```

This gathers messages from all streams into one file for ad-hoc investigation. However, a mixed text file **loses structured type classification**, type metadata, and potentially exact real-time ordering under concurrency.

For production workflows, keep **primary data separate** from diagnostic logs, recording explicit event types when logs must be queried.

### 11.5. Discarding a Stream with `$null` Must Be Deliberate

```powershell
# Redirection syntax example only, no dangerous file operation:
Write-Warning 'Noncritical note' 3> $null
```

The warning message is suppressed. Yet **hiding a warning does not change business semantics**. Never wrap critical scripts in `*> $null` merely for "clean" output, or you risk losing errors needed for diagnosis.

## 12. Merging Streams: `2>&1` Is Not Just "Print Together on Screen"

`2>&1` routes the **Error stream into the Success stream**. Downstream pipeline stages then receive **both success data and error records**. This is powerful when intentional, yet causes subtle bugs if callers assume uniform schemas.

### 12.1. Inspecting Element Types After Merging

```powershell
$items = & {
    Write-Output ([pscustomobject]@{ Name = 'alpha' })
    Write-Error 'Sample failure'
} 2>&1

$items | ForEach-Object {
    $_.GetType().FullName
}
```

For PowerShell cmdlets/functions, errors arrive as **`ErrorRecord`** objects (or related wrappers by context/version), while `Name='alpha'` is a regular result object. After merging, `$items` holds **mixed element types**.

Never pipe `2>&1` straight into `Export-Csv` or `ConvertTo-Json` assuming your primary data schema stays intact.

### 12.2. Redirecting Errors While Keeping Success Clean

```powershell
$results = & {
    Write-Output ([pscustomobject]@{ Name = 'alpha' })
    Write-Error 'Sample failure'
} 2> './errors-only.log'

$results | Select-Object Name
```

Routing errors to a file keeps `ErrorRecord` out of `$results` on Success. Still, capturing `$results` does not prove the workflow succeeded: handle **operation errors** explicitly, such as `-ErrorAction Stop` on mandatory steps.

### 12.3. Merging Warning/Verbose/Information into Success

PowerShell supports syntax such as:

```powershell
& {
    Write-Output 'DATA'
    Write-Warning 'WARN'
    Write-Information 'INFO' -InformationAction Continue
} 3>&1 6>&1 |
    ForEach-Object { $_.GetType().Name }
```

Once merged, the pipeline carries records from multiple streams with **different record types**. Classify items by type and metadata rather than parsing display text colors.

To produce unified structured logs, **explicitly map records** to an event schema like `Level`, `Timestamp`, `Message`, and `Tags` instead of merging streams and guessing types from formatted strings.

### 12.4. Redirection Order and Overwriting

PowerShell evaluates redirections under its own rules; when combining multiple operators, never blindly copy Bash's `2>&1 >file` ordering trick expecting identical behavior across PowerShell versions.

Clearer form for two separate files:

```powershell
Invoke-StreamSample 1> './data.log' 2> './error.log'
```

And when intentionally merging:

```powershell
Invoke-StreamSample 2>&1 > './merged-output.log'
```

Before relying on complex combined redirections in compatibility-critical scripts, **test with a command emitting both Success and Error** on the target PowerShell version instead of extrapolating from Bash FD semantics. When you want all streams in one file, `*> file` states the intent directly.

## 13. `Write-Progress` and Host UI Differ from the Six Streams

PowerShell also displays **progress** via `Write-Progress`:

```powershell
Write-Progress -Activity 'Demo import' -Status 'Working' -PercentComplete 50
Write-Progress -Activity 'Demo import' -Completed
```

This drives host/engine progress UI rather than emitting a **Success object** or acting as a "stream 7" alongside the six streams. A file written via `*> file` does not necessarily record progress bars the way users see them interactively.

### 13.1. Progress vs. Verbose

**Progress** suits continuously updating completion indicators; **Verbose** suits durable log entries like "started step 2/5" or "processed 120 records." Progress UI often updates a single overlay rather than appending permanent log lines.

For non-interactive jobs, check `$ProgressPreference` and dedicated logging. Never rely on a progress bar to explain why a batch job failed hours earlier.

### 13.2. `Clear-Host`, Prompts, and Host UI Calls

Commands like `Clear-Host` or interactive UI prompts are not Success-stream object data. Not everything **visible in a terminal** shares the same source or can be captured identically with `>`.

Data-returning functions should avoid UI control calls because they may run in APIs, CI, or hosts lacking interactive UI support.

## 14. Calling Native Programs: Stdout/Stderr Are OS Byte Streams

When invoking `git.exe`, `python.exe`, `cmd.exe`, or other native binaries from PowerShell, they write to **OS stdout and stderr**. PowerShell reads and adapts that output for its pipeline and redirections; behavior does not match cmdlets emitting `ErrorRecord` or `WarningRecord`.

### 14.1. Native Programs Have No PowerShell Warning Stream

A native executable printing:

```text
warning: configuration is missing
```

to **stderr** did not invoke `Write-Warning` on PowerShell's **stream 3**. It simply wrote text to stderr under its own contract. PowerShell displays or redirects it through native stderr handling.

Likewise, a native app printing `"ERROR"` on stdout **does not turn that text** into an `ErrorRecord` on stream 2.

### 14.2. Native Calls and Exit Codes

```powershell
# Replace with an actual verified executable:
# & 'C:\Tools\MyTool\mytool.exe' --version
# $exitCode = $LASTEXITCODE
# "Exit code: $exitCode"
```

`$LASTEXITCODE` holds the exit code returned when the native process terminates. By convention, many tools use **0** for success and **nonzero** for errors, yet some define codes for "no match found" or "changes needed." Always read **that tool's** contract.

Never use `$Error.Count` as a native exit code, and never assume "non-empty stderr" always means failure: several tools print progress or diagnostics to stderr while exiting `0`.

### 14.3. Redirecting Native Stdout/Stderr to Files

```powershell
# Illustration only; run only with an actual executable path:
# & 'C:\Tools\MyTool\mytool.exe' 1> './native-out.log' 2> './native-err.log'
# $nativeExitCode = $LASTEXITCODE
```

PowerShell supports these operators, yet **byte-to-text decoding and encoding rules vary by version**. When handling JSON, archives, images, or binary protocols, verify whether raw bytes are preserved or converted through string pipelines.

### 14.4. Important PowerShell 7.4 Change for Redirecting Native Stdout

Starting in **PowerShell 7.4**, redirecting **native command stdout** directly to a file supports **preserving the byte stream** instead of decoding to text and re-encoding as in earlier versions.

This matters greatly for binary payloads or custom encodings. Still:

- Do not assume piping native output through cmdlets preserves bytes: passing stdout into `ForEach-Object`/`Out-String` still converts via PowerShell representations.
- Do not assume stderr, stream merging, or `*>` behave identically to direct native stdout redirection.
- Windows PowerShell 5.1 and PowerShell 7 releases before 7.4 behave significantly differently.
- When byte integrity is mandatory, test on the **exact target version** or use explicit byte-safe I/O APIs.

### 14.5. Native Stderr and `2>&1` Vary Across Versions

Across PowerShell versions, how native stderr becomes text vs. `ErrorRecord` and how it interacts with `$ErrorActionPreference` has evolved. Specifically, PowerShell 7.2 introduced changes to avoid treating redirected native stderr as cmdlet `ErrorRecord` errors in certain contexts.

Therefore, never write logic like "just run `2>&1` and check `-is [ErrorRecord]` to detect native stderr across every PowerShell version." For native programs, **exit codes** and tool-specific logging contracts are far more reliable indicators of success.

## 15. Encoding When Writing Logs: Windows PowerShell 5.1 Differs from PowerShell 7

For PowerShell cmdlet/object output, `> file` follows formatting and encoding behavior similar to `Out-File` for that PowerShell version. Notable defaults:

| Case | What to Know |
| --- | --- |
| Windows PowerShell 5.1 with `>`/`Out-File` | Defaults to **UTF-16LE** text |
| PowerShell 7+ with `>`/`Out-File` for PowerShell objects | Defaults to **UTF-8 without BOM** |
| PowerShell 7.4+ direct native stdout redirection | Preserves native bytes under modern semantics |
| `>>` appending to a file with a different encoding | Can produce unreadable files or mixed encodings without a uniform policy |

If an external consumer expects UTF-8, confirm the PowerShell version and write using **explicit encoding** rather than relying on `>` defaults. Example for text output:

```powershell
Get-Date -Format o |
    Out-File -LiteralPath './time.log' -Encoding utf8
```

**Warning:** `-Encoding utf8` in Windows PowerShell 5.1 usually writes a **BOM**, whereas PowerShell 7 defaults to **UTF-8 without BOM**. Thus the exact same command writes different bytes; if the target protocol forbids a BOM, choose a write method meeting that requirement on your runtime.

For JSON/CSV, using dedicated export cmdlets with `-Encoding` gives better format control than formatting objects to text with `>`.

## 16. Capturing Messages in Variables While Keeping Main Output Clean

Callers often need to **know whether warnings or errors occurred** while still processing Success objects cleanly. CommonParameters support capturing streams into variables.

### 16.1. `-WarningVariable` and `-ErrorVariable`

```powershell
function Invoke-DataCheck {
    [CmdletBinding()]
    param([int]$Rows)

    if ($Rows -lt 0) {
        Write-Error 'Row count cannot be negative'
        return
    }
    if ($Rows -eq 0) {
        Write-Warning 'No rows were found'
    }
    [pscustomobject]@{ Rows = $Rows }
}

$warnings = $null
$errors = $null
$data = Invoke-DataCheck -Rows 0 -WarningVariable warnings -ErrorVariable errors

"Result count: $(@($data).Count)"
"Warnings: $(@($warnings).Count)"
"Errors: $(@($errors).Count)"
```

With `-WarningVariable` and `-ErrorVariable`, callers inspect captured records without embedding diagnostic messages inside data objects. Captured variables can hold collections of records per PowerShell rules; **never assume they are always a single string**.

With real data, never write error records containing secrets or private paths into shared logs without sanitization.

### 16.2. `-OutVariable` Differs from Success Redirection

- `-OutVariable` is a CommonParameter capturing Success output into a variable per cmdlet/function rules **without suppressing downstream pipeline flow**.
- `$result = Command` captures Success output directly; note PowerShell unwraps a single item to a scalar or returns an array for multiple items.
- `1> file` routes Success output to a file, so outer callers generally no longer receive those objects.

When you need both in-memory objects and persisted files, store the result variable first and export JSON/CSV in a separate step rather than using redirection for structured persistence.

### 16.3. One Call Can Write Multiple Streams, Yet the Caller Owns the Policy

If a function returns a report object alongside a Warning, the caller decides:

1. Should warnings merely be logged, or should they fail the task?
2. Are all warnings equivalent, or do they need codes/tags?
3. Should the report still be exported despite warnings?
4. Should output be suppressed if any Error occurred?
5. Are error records archived separately while preserving the CI exit code?

These are **application contracts**, not automatic PowerShell decisions inferred from text colors.

## 17. Structured Logging: Never Force Readers to Parse Colors

Streams classify messages at runtime, yet multi-day operational logging typically requires explicit **timestamps, severity levels, actions, and event codes**. When a stable schema is needed, build **event objects** and serialize them cleanly.

### 17.1. Building Log Records in a Dedicated Success Stream for Export

```powershell
function New-LogRecord {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [ValidateSet('Info', 'Warning', 'Error')]
        [string]$Level,

        [Parameter(Mandatory)]
        [string]$Message
    )

    [pscustomobject]@{
        TimestampUtc = [DateTime]::UtcNow.ToString('o')
        Level        = $Level
        Message      = $Message
    }
}

$events = @(
    New-LogRecord -Level Info -Message 'Job started'
    New-LogRecord -Level Warning -Message 'Optional cache missing'
    New-LogRecord -Level Info -Message 'Job completed'
)

$events | ConvertTo-Json -Depth 3 | Set-Content -LiteralPath './events.json' -Encoding utf8
```

**Note:** here log records are **data objects in a dedicated logging pipeline**. Business functions should not mix log objects into their own result objects. When both channels are needed, **separate collectors and output paths** cleanly.

`events.json` is written to your current directory and `Set-Content` overwrites existing files. Run only in an exercise directory or authorized path.

### 17.2. Logging to Information Stream vs. a Collector Are Two Steps

```powershell
Write-Information -MessageData 'Checkpoint reached' -Tags 'Audit','Step2'
```

Attaching tags **does not automatically write a JSON file or ship events to a SIEM**. To persist metadata, define how `InformationRecord` objects are collected, transformed, written, error-checked, and secured.

Every log record should carry enough context to be readable **without relying on host-rendered colors**. Warning and Error colors vary across hosts, versions, and redirected outputs.

### 17.3. When to Use `Start-Transcript`

PowerShell provides `Start-Transcript`/`Stop-Transcript` on supporting hosts to record session activity and displayed output. It helps audit interactive sessions, yet:

- It is not a **structured archive** of all objects across all streams.
- It does not replace exit codes, JSON/CSV exports, or application logging.
- It is not guaranteed to capture binary native executables, GUIs, or non-host actions.
- It can inadvertently record sensitive values displayed during the session, requiring strict file permissions and retention.

Structural example (**practice only where write access is permitted**):

```powershell
# Start-Transcript -Path './demo-transcript.txt'
# try {
#     Write-Output 'A visible result'
#     Write-Warning 'A visible warning'
# }
# finally {
#     Stop-Transcript
# }
```

Never auto-start transcripts in shared profiles without clear security and retention policies.

### 17.4. `Tee-Object` Does Not Replace Multi-Stream Capture

```powershell
1..3 | Tee-Object -FilePath './numbers.txt' | Measure-Object
```

`Tee-Object` inspects/writes **Success pipeline** output passing through it, rather than capturing Error, Warning, Verbose, Information, and progress automatically. To archive all streams, use stream redirection or a dedicated collector.

Never merge all streams just so `Tee-Object` can "see everything," forgetting that downstream then receives **mixed record types**.

## 18. Designing Scripts to Return Data and Exit Codes for CI

An automation task often needs:

1. Success objects for downstream stages or machine-readable export.
2. Warnings for non-ideal yet permitted conditions.
3. Verbose output for on-demand diagnostics.
4. Errors/terminating errors when mandatory steps fail.
5. Clear exit codes when invoked externally by CI.

### 18.1. Advanced Function with a Clear Result Contract

```powershell
function Test-InputRecord {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string]$InputText
    )

    Write-Verbose 'Validating input record'

    if ([string]::IsNullOrWhiteSpace($InputText)) {
        throw 'InputText must not be empty'
    }

    if ($InputText.Length -lt 3) {
        Write-Warning 'Input is shorter than recommended'
    }

    [pscustomobject]@{
        Normalized = $InputText.Trim().ToUpperInvariant()
        Length     = $InputText.Length
    }
}

Test-InputRecord -InputText 'demo' -Verbose
```

The function emits **one valid object on Success** when checks pass. On invalid input, `throw` raises a terminating error. Warnings cover only contract-permitted cases.

### 18.2. The Script Entry Point Bears Final Responsibility

Suppose the function sits inside a script with an entry point:

```powershell
try {
    $result = Test-InputRecord -InputText 'demo' -Verbose
    $result | ConvertTo-Json -Compress
    exit 0
}
catch {
    [Console]::Error.WriteLine("Fatal: $($_.Exception.Message)")
    exit 2
}
```

**Only execute `exit` inside an entry-point script/child process** intentionally: pasting `exit` into an active interactive shell can close your session. In real tooling, keep stdout strictly JSON and stderr for errors per caller protocol; `[Console]::Error` uses native/host stderr I/O rather than emitting a PowerShell pipeline `ErrorRecord`.

When another PowerShell session invokes the script, `ErrorRecord` preservation varies across `& ./script.ps1`, `pwsh -File ...`, and API calls. Always **test using the exact invocation style** CI uses.

### 18.3. Mind `Write-Error` vs. `throw` When a Job Must Fail

```powershell
# DO NOT DO THIS if the step is mandatory:
# Write-Error 'Cannot load source data'
# Write-Output '{ "ok": true }'
```

When required data is missing, emitting success JSON anyway is a design bug even if an error message was written to the Error stream. Use a terminating error or check status explicitly and exit with a failure code per contract.

### 18.4. Native Commands Use Their Own Exit Codes

```powershell
# Structural example for an installed native tool:
# & 'C:\Tools\MyTool\mytool.exe' --check
# $nativeCode = $LASTEXITCODE
# if ($nativeCode -ne 0) {
#     throw "Native check failed with code $nativeCode"
# }
```

Never check merely for red text on screen. Text color and stderr output are not reliable exit-status contracts for native executables.

## 19. Diagnostic Table When PowerShell "Prints in the Wrong Place"

| Symptom | Possible Cause | Safe Diagnostic Check |
| --- | --- | --- |
| JSON contains `"Starting..."` alongside results | Function logged via `Write-Output` or stray expression | Move logs to Verbose/Information; keep result objects clean |
| `Where-Object` receives `ErrorRecord` items | Merged Error into Success with `2>&1` | Drop merge for pure data; filter/classify records first |
| `catch` never runs despite red error text | Cmdlet emitted **non-terminating error** | Add `-ErrorAction Stop` on mandatory steps |
| `Write-Error` prints yet script keeps running | `$ErrorActionPreference`/`-ErrorAction` set to `Continue` | Define stop/continue policy; use `throw` when halting |
| `-Verbose` produces no log lines | Function lacks `[CmdletBinding()]` or doesn't call `Write-Verbose` | Check `[CmdletBinding()]`, scope/preference, `Write-Verbose` |
| `Write-Information` prints nothing | `InformationPreference` defaults to `SilentlyContinue` | Test with `-InformationAction Continue` at call site |
| `Write-Host` still appears when Info hidden | `Write-Host` has special host-display semantics | Clarify UI vs. info record; test `6> $null` |
| `-Debug` hangs CI | Debug action prompts interactively | Avoid `Inquire` in CI; use Verbose or scoped `Continue` |
| `*> file` omits progress bars | `Write-Progress` uses host progress UI | Emit structured progress checkpoints to logs |
| `Tee-Object` misses warnings/errors in file | Operates on Success pipeline by default | Capture streams separately or use dedicated collector |
| Redirected `>` file has incompatible encoding | Default encoding differs between PS 5.1 and PS 7 | Check version and pass explicit encoding |
| Redirected native binary file has altered bytes | Output passed through text decode/encode | Check PS 7.4 direct native redirection or byte-safe APIs |
| Native tool writes stderr yet exits `0` | Tool uses stderr for diagnostics/progress | Check `$LASTEXITCODE` and tool contract |
| `$LASTEXITCODE` holds stale error code | Most recent command was a cmdlet, not native | Never use stale native code to judge cmdlets |
| New error missing from `$Error` | `Ignore` preference, scope, or version handling | Catch/collect at call site instead of global `$Error` |
| `$?` changed after printing logs | Another command ran before checking status | Save `$?` or `$LASTEXITCODE` immediately after target |
| Log file lost previous contents | Used `>` instead of `>>` | Choose explicit append and log rotation policy |
| Output differs between PS 5.1 and PS 7 | Native stderr, encoding, or host differences | Check `$PSVersionTable` and test target version |
| Profile alters preferences silencing output | Profile/module modified preferences or defaults | Inspect preferences and `$PSDefaultParameterValues` in live session |
| Job exits `0` despite printing warnings | Warnings do not fail tasks automatically | Define explicit failure conditions and exit codes |

### 19.1. Small Read-Only Investigation Sequence

```powershell
$PSVersionTable.PSVersion

[pscustomobject]@{
    Error       = $ErrorActionPreference
    Warning     = $WarningPreference
    Verbose     = $VerbosePreference
    Debug       = $DebugPreference
    Information = $InformationPreference
}

Get-Command Write-Output, Write-Error, Write-Warning,
    Write-Verbose, Write-Debug, Write-Information, Write-Host
```

This only **observes** session state. If any `Write-*` command has been shadowed by an untrusted module, inspect its source and command type per system policy. Never source unfamiliar profiles or modify the environment without understanding the impact.

### 19.2. Three Questions Before Adding Redirection

1. **What needs to go where?** Business objects, `ErrorRecord`s, warnings, operational updates, or raw native stdout bytes?
2. **Do you need structured data or readable text?** `> file` drops rich types; use proper serializers when schemas matter.
3. **Who decides success?** PowerShell terminating errors/exceptions, native `$LASTEXITCODE`, or another business rule?

Without answering these, adding `*> file` or `2>&1` merely hides symptoms inside a hard-to-parse text file.

## 20. Self-Check Exercises with Answers

### Exercise A — What Are the Six Streams Used For?

**Question:** Match stream numbers 1–6 to Success, Error, Warning, Verbose, Debug, and Information.

**Answer:** **1 Success**, **2 Error**, **3 Warning**, **4 Verbose**, **5 Debug**, **6 Information**. These are **PowerShell logical streams**, not six Unix native file descriptors.

### Exercise B — Why Does Logging with `Write-Output` Break Pipelines?

```powershell
function Get-CountBad {
    Write-Output 'Loading'
    [pscustomobject]@{ Count = 3 }
}

Get-CountBad | ConvertTo-Json
```

**Answer:** `'Loading'` is a string emitted onto the Success stream alongside the result object. `ConvertTo-Json` receives **two mismatched items** instead of a single `Count` object. Use `Write-Verbose` or `Write-Information` for logs so Success carries only schema-compliant data.

### Exercise C — Distinguishing `Write-Error` from `throw`

```powershell
Write-Error 'Something failed'
'Next step'
```

**Question:** Why can `'Next step'` still appear?

**Answer:** `Write-Error` normally creates a **non-terminating error** when preferences allow `Continue`. `throw` raises a terminating error. When failure must block subsequent steps, use `throw` or a cmdlet with `-ErrorAction Stop` and proper handlers.

### Exercise D — What Errors Does `try/catch` Not Catch?

A cmdlet raises a non-terminating error inside `try`, yet `catch` does not run. Is PowerShell broken?

**Answer:** No. `catch` reacts to **terminating errors**. On supporting cmdlets, `-ErrorAction Stop` promotes non-terminating errors into terminating errors for `catch`. Never apply `-ErrorAction Stop` blindly without considering whether partial failures should continue.

### Exercise E — Do Warnings Automatically Set Exit Code 1?

```powershell
Write-Warning 'No optional cache'
Write-Output 'OK'
```

**Answer:** No universal rule makes every Warning force process exit code 1. Warnings are a separate message stream; callers must define **failure conditions** per business contract and script termination logic.

### Exercise F — Why Is `Write-Verbose` Not Visible?

```powershell
function Invoke-Demo {
    [CmdletBinding()]
    param()
    Write-Verbose 'Detail'
    'DATA'
}

Invoke-Demo
```

**Answer:** Default preferences hide Verbose. Run `Invoke-Demo -Verbose` to request details for that call. `'DATA'` still flows on Success.

### Exercise G — Can Debug Wait on User Input?

**Question:** Should you add `-Debug` to every CI command to get full logs?

**Answer:** No. Certain Debug actions **prompt for confirmation** and hang unattended CI. Use `-Verbose` or deliberate non-interactive logging, and never log secrets to Debug.

### Exercise H — Does Information Display by Default?

```powershell
Write-Information 'Checkpoint'
```

**Answer:** No. Under common defaults, the message is hidden. To show it, use `Write-Information 'Checkpoint' -InformationAction Continue`. It remains on the Information stream, not Success data.

### Exercise I — Is `Write-Host` Good for Returning Objects?

A function calls `Write-Host $result` and the caller wants `| ConvertTo-Json` to serialize the object.

**Answer:** No. `Write-Host` targets host UI; use `Write-Output` or an expression `$result` to emit objects on the Success stream. Never use host formatting as a data protocol.

### Exercise J — How Does `2>&1` Affect Pipelines?

**Question:** After merging Error into Success, is the caller guaranteed to receive only business objects?

**Answer:** No. It can receive both `ErrorRecord`/error items and data objects. When uniform schemas are required, keep errors separate or classify records before processing. Native stderr also has version-specific nuances.

### Exercise K — Redirecting Only Warnings

You want to save warnings to `warning.txt` while keeping success output flowing through the pipeline. Which syntax do you use?

**Sample answer:**

```powershell
Invoke-WarningDemo 3> './warning.txt'
```

`3>` targets the Warning stream without writing the Success stream to that file. Ensure the target path is safe to overwrite and belongs to your exercise.

### Exercise L — Does `*> file` Capture Everything Seen on Screen?

**Answer:** You cannot assume every host UI element, progress bar, or native behavior saves identically to screen display. `*>` redirects supported **PowerShell output streams** to a file; `Write-Progress` and certain host/native interactions behave separately.

### Exercise M — Why Is `$Error.Count` Not the Last Command's Status?

You run a cmdlet that succeeds, yet `$Error.Count` is greater than 0. Did the last command definitely fail?

**Answer:** No. `$Error` retains prior session error history; it is not a single-command exit code. Check exceptions or status **at the call site** per the cmdlet's contract.

### Exercise N — `$LASTEXITCODE` After a Cmdlet

A script ran a native tool exiting `7`, then ran `Get-Date` successfully and inspected `$LASTEXITCODE`. Does `7` prove `Get-Date` failed?

**Answer:** No. `$LASTEXITCODE` primarily tracks **native/script** exit codes and retains the prior native call's code. Use PowerShell error handling for cmdlets rather than blaming stale native codes on `Get-Date`.

### Exercise O — Is Native Stderr Equal to Warning Stream 3?

An external program prints `warning: slow query` to stderr. In PowerShell, is that definitely a `WarningRecord` on stream 3?

**Answer:** No. External executable stderr is an **OS I/O channel** handled by PowerShell's native stream bridging. Starting a stderr line with `warning:` does not turn it into `Write-Warning` or stream 3.

### Exercise P — Encoding on Text Output

A file is written with `> log.txt` in Windows PowerShell 5.1, then read by an application requiring UTF-8 without BOM. What goes wrong?

**Answer:** Windows PowerShell 5.1 typically writes **UTF-16LE** for PowerShell output via `>`/`Out-File`, not UTF-8 without BOM. Specify encoding explicitly and verify **actual bytes** per receiver requirements. PowerShell 7 has different defaults, so never use PS7 results as proof for PS 5.1.

### Exercise Q — Binary Stdout from a Native Tool

A native program writes binary data to stdout. Should you run `& tool | ForEach-Object { $_ } | Out-File data.bin` assuming byte-identical output?

**Answer:** No. Routing through cmdlets and stringification alters bytes and encoding. PowerShell 7.4 supports **direct native stdout redirection** preserving bytes, though you must still test on the target runtime and use byte-safe I/O APIs when exact bytes matter.

### Exercise R — Why Keep Secrets Out of Verbose?

```powershell
# PATTERN TO AVOID:
# Write-Verbose "Token: $token"
```

**Answer:** Verbose being hidden by default does not make it safe. Users can pass `-Verbose`, redirect stream 4, or enable host logging. Tokens, passwords, and secrets must never enter any diagnostic stream without proper protection.

### Exercise S — Where Should Success Objects and Operational Updates Go?

You design a function returning valid process records that also needs to note skipping 3 optional config lines. Which streams do you use?

**Answer:** Valid records on **Success (1)**; "skipped 3 lines" notice on **Warning (3)** if users need alerting; per-line details on **Verbose (4)**; and critical summary statistics for callers inside the structured result object/schema rather than solely inside warning prose.

### Exercise T — Synthesis: Classify Five Calls

Consider:

```powershell
& {
    Write-Output 'DATA'
    Write-Warning 'WARN'
    Write-Verbose 'VERBOSE'
    Write-Information 'INFO'
    Write-Error 'ERROR'
}
```

**Question:** Which stream numbers do these emit to, and what appears by default?

**Answer:** **1, 3, 4, 6, 2**, respectively. Under common defaults, Success, Warning, and Error display; Verbose and Information stay hidden by preference. Always check the **actual session's** preferences and remember `Write-Error` does not automatically stop the script.

## 21. Checklist for Designing Output and Error Handling in PowerShell

- **Data kind:** is the function's output a schema-typed object for callers or a user-facing message?
- **Success (1):** could log strings, `.Add()` indices, or stray expressions accidentally leak into the pipeline?
- **Error (2):** do mandatory failures emit `ErrorRecord`/terminating errors and valid exit codes?
- **Warning (3):** do warnings describe permitted edge conditions rather than masking real failures?
- **Verbose (4):** are optional diagnostics guarded with `[CmdletBinding()]` and `-Verbose`?
- **Debug (5):** have interactive prompts in CI and secret logging been avoided?
- **Information (6):** do you distinguish emitting records, display preferences, and actual log persistence?
- **`Write-Host`:** is it kept strictly for host UI rather than returning business objects?
- **Preferences:** do you know the live session's `$ErrorActionPreference`, `$WarningPreference`, `$VerbosePreference`, `$DebugPreference`, and `$InformationPreference`?
- **CommonParameters:** do you prefer per-call `-Verbose`, `-ErrorAction`, `-InformationAction` over session-wide preference edits?
- **`try/catch`:** do you remember non-terminating errors do not enter `catch` unless `-ErrorAction Stop` is used where failures must halt?
- **Redirection:** did you pick `1>`, `2>`, `3>`, `4>`, `5>`, `6>`, or `*>` for the exact intended stream?
- **Merging:** if using `2>&1` or `6>&1`, are downstream consumers ready to handle **mixed record types** on the Success stream?
- **File writes:** do you avoid overwriting important files with `>` and enforce append/rotation policies?
- **Structured data:** do you use JSON/CSV/CLIXML serializers instead of console tables when schemas are needed?
- **Native commands:** do you check `$LASTEXITCODE` right after the call and avoid confusing native stderr with Warning stream 3?
- **Versions:** have you checked `$PSVersionTable`, native redirection, and encoding across Windows PowerShell 5.1 and PowerShell 7?
- **Byte preservation:** do you distinguish direct native stdout redirection from cmdlet pipelines for binary payloads?
- **Logging:** are data, operational messages, timestamps, and sensitive details separated, with log files secured?
- **CI:** are stdout/stderr, exit codes, data schemas, and failure behavior explicitly contracted?
- **Testing:** have you tested success, warning, non-terminating error, terminating error, nonzero native exit codes, and per-stream redirection?

### 21.1. Flowchart for Choosing a Message's Stream

```mermaid
flowchart TD
    A["Have a value or message"] --> B{"Must caller process it as data?"}
    B -->|"Yes"| C["Success stream 1: schema-clear object"]
    B -->|"No"| D{"Is this a mandatory operation failure?"}
    D -->|"Yes"| E["Error stream 2 / terminating error"]
    D -->|"No"| F{"Does user need attention?"}
    F -->|"Yes"| G["Warning stream 3"]
    F -->|"No"| H{"Is this investigation detail?"}
    H -->|"Yes"| I["Verbose 4 / Debug 5"]
    H -->|"No"| J["Information 6 or host UI"]
    E --> K["Check stop policy / exit code"]
    C --> L["Pipeline / serializer"]
```

This flowchart is a guide for **intent**, not a rigid automated classifier. A single command can emit a Success object, raise a Warning, and log Information simultaneously; what matters is **keeping each stream's contract intact**.

**Conclusion:** PowerShell defines six output streams: **Success (1), Error (2), Warning (3), Verbose (4), Debug (5), and Information (6)**. Success is special because it carries **objects for the pipeline**, not merely terminal text. Auxiliary streams separate diagnostics from data; preferences and CommonParameters control visibility; redirection selects destinations; and `try/catch` alongside exit codes enforce error contracts. When calling native tools, account for stderr/stdout, encoding, and PowerShell version differences. Writing functions that return only data on Success, handle errors at the source, and log cleanly ensures PowerShell scripts work **safely, reliably, and verifiably** alongside Bash, CI, and external tooling.
