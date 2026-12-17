# Jobs, Runspaces, and Processes in PowerShell

In PowerShell, work can execute **synchronously in the current session**, as a **background job**, on a **runspace/thread** within the same process, or as a separate **operating system (OS) process**. These are not merely different command names: they differ in execution environment, parameter passing, memory, error handling, output retrieval, and cleanup responsibility.

Example:

~~~powershell
# Synchronous command:
Get-Date

# Work managed as a PowerShell Job:
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 1
    [pscustomobject]@{ Task = 'demo'; Ok = $true }
}

Wait-Job -Job $job | Out-Null
$result = Receive-Job -Job $job
Remove-Job -Job $job
$result
~~~

`Start-Job` returns a **job management object**, not immediately the result produced by the script block. You must actively **wait**, **receive output/errors**, **verify business success**, and **remove the job**.

The lesson **"Jobs, Runspaces, and Processes in PowerShell"** belongs to the **Processes and Jobs** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. It connects process management, shells, environment variables, paths, I/O streams, pipelines, and exit codes with concurrent execution. The closing sections contrast Bash `&`/`wait` so shell mechanisms are cleanly distinguished in automation.

> **Scope:** Primary material targets PowerShell 7+ and explicitly notes features missing by default in Windows PowerShell 5.1. Job examples run learning data only—never use them to delete, stop, or alter unrelated processes on a host. **Local jobs are not durable schedulers**: never assume jobs or their output survive after the PowerShell session closes.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish **job object**, **runspace**, **thread**, and **OS process/PID**.
- Choose correctly among `Start-Job`, `Start-ThreadJob`, `ForEach-Object -Parallel`, or `Start-Process`.
- Use `Get-Job`, `Wait-Job`, `Receive-Job`, `Stop-Job`, and `Remove-Job` across the proper lifecycle.
- Distinguish `Job.State = Completed` from success of the inner operations.
- Pass data into jobs using `-ArgumentList` and `$using:`; never rely on caller variables being mutated directly.
- Understand serialization in out-of-process background jobs and how thread jobs share process memory.
- Bound concurrency, collect ID-tagged results, and never rely on completion order.
- Check native executable exit codes via `$LASTEXITCODE` in the exact executing environment.
- Diagnose module loading issues, working directory mismatches, consumed output, timeouts, and cleanup bugs.
- Design a safe file-inspection workflow with structured output and error handling.
- Understand differences between PowerShell 5.1 and 7+, and between PowerShell jobs and Bash background commands.

## 2. Four Concepts Never to Confuse

| Concept | Nature | Example |
| --- | --- | --- |
| **Process** | OS-managed unit with its own PID and memory space | `pwsh.exe`, `git.exe` |
| **Thread** | Execution stream inside a process | Worker thread executing a task |
| **Runspace** | PowerShell engine execution environment with its own state/pipeline | Worker runspace inside `-Parallel` |
| **Job** | PowerShell abstraction managing asynchronous work and streams | Object returned by `Start-Job` |

A job does **not necessarily** mean a process. Local `Start-Job` normally spawns a child PowerShell process. `Start-ThreadJob` normally uses a thread/runspace in the **same process**. `ForEach-Object -Parallel` uses runspace workers; adding `-AsJob` returns a job object for orchestration.

**A runspace is not a PID.** Multiple runspaces can live inside one process without automatically sharing PowerShell variables/scope. Conversely, workers in the same process can see shared .NET objects by reference, requiring thread safety.

~~~mermaid
flowchart TD
    A["Calling PowerShell session"] --> B["Synchronous execution"]
    A --> C["Start-Job"]
    A --> D["Start-ThreadJob"]
    A --> E["ForEach-Object -Parallel"]
    A --> F["Start-Process"]
    C --> G["Child PowerShell process"]
    D --> H["Thread / runspace in same process"]
    E --> H
    F --> I["Spawned OS process"]
    C --> J["Job object and stream output"]
    D --> J
    E --> K["Can create Job with -AsJob"]
    F --> L["Process object with -PassThru"]
~~~

## 3. Synchronous, Asynchronous, and Parallel Execution

A standard pipeline executes with synchronous command semantics:

~~~powershell
Write-Output 'Before'
Start-Sleep -Seconds 1
Write-Output 'After'
~~~

With background jobs, the calling session can continue:

~~~powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 1
    'Job finished'
}

Write-Output 'Caller can do other work'
~~~

- **Synchronous:** caller waits for the work at the call site.
- **Asynchronous:** caller continues and waits/retrieves results later.
- **Parallel:** multiple tasks execute simultaneously, subject to resources and scheduling.
- **Concurrency:** multiple tasks make progress over overlapping windows; does not automatically guarantee speedup.

Spawning too many jobs for tiny computations can be slower than running sequentially due to process/runspace startup and data-transfer overhead.

## 4. Mechanism Selection Table

| Goal | Typical Best Choice | What Must Be Controlled |
| --- | --- | --- |
| Run simple command and receive data immediately | Direct call in session | Quoting and error codes |
| Run PowerShell in background with process isolation | `Start-Job` | Startup cost, serialization, Receive-Job |
| Lightweight task where module is available | `Start-ThreadJob` | Runspaces, shared memory, thread safety |
| Batch-process independent items in PowerShell 7+ | `ForEach-Object -Parallel` | `ThrottleLimit`, output ordering |
| Manage parallel work as a Job | `ForEach-Object -Parallel -AsJob` | Wait/Receive/Remove |
| Launch another executable and track its PID | `Start-Process -PassThru` | ExitCode, output redirection |
| Run native CLI and need exit code immediately | `& executable args` | `$LASTEXITCODE` |
| Work that must outlive the session | Scheduler/service/orchestrator | Persistent state, retries, logs |

Never substitute `Start-Process` for `Start-Job` merely because both run "in the background": **a process object differs from a job object** and uses different APIs for output retrieval.

## 5. Checking PowerShell Version and Feature Availability

~~~powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$PID

Get-Command Start-Job -ErrorAction SilentlyContinue
Get-Command Start-ThreadJob -ErrorAction SilentlyContinue
(Get-Command ForEach-Object).Parameters.ContainsKey('Parallel')
~~~

- `$PID` identifies the running PowerShell OS process, **not** a runspace ID.
- `Start-Job` is standard across Windows PowerShell and modern PowerShell.
- `Start-ThreadJob` typically ships with PowerShell 7 via module `Microsoft.PowerShell.ThreadJob`; Windows PowerShell 5.1 does not always include it by default.
- `ForEach-Object -Parallel` is in PowerShell 7+, absent by default in 5.1.

For cross-version automation, **check features and interpreter upfront** rather than blindly trying `-Parallel` and catching "parameter not found."

## 6. Creating a Local Background Job With `Start-Job`

~~~powershell
$job = Start-Job -Name 'demo-check' -ScriptBlock {
    Start-Sleep -Milliseconds 300

    [pscustomobject]@{
        TaskId = 'demo-check'
        Ok = $true
        Value = 42
    }
}

$job | Select-Object Id, Name, State, HasMoreData
~~~

`Start-Job` returns a **job object**, not the `TaskId/Ok/Value` object from the script block body.

| Job Property | Meaning |
| --- | --- |
| `Id` | ID managed by the job subsystem; **not a process PID** |
| `Name` | Human-readable label for operators |
| `State` | Current lifecycle state |
| `HasMoreData` | Whether buffered data remains to be received via job mechanism |
| `ChildJobs` | Child jobs if applicable to that job type |
| `PSJobTypeName` | Job type such as background or thread job |

Never write critical scripts relying on a hardcoded `Id`; job IDs are not durable system-wide identifiers across sessions.

## 7. Common Job States

| State | Explanation |
| --- | --- |
| `NotStarted` | Not yet started per job engine |
| `Running` | Currently running |
| `Completed` | Finished per job lifecycle |
| `Failed` | Encountered an error per job implementation |
| `Stopped` | Stopped |
| `Blocked` | Waiting on a blocking condition/prompt |
| `Disconnected` | Lost connection, common in certain remote scenarios |

Not every job type supports every state identically.

**Important:** `Completed` does not prove all statements inside the job returned status 0, produced schema-valid output, or succeeded in writing files.

A native command can fail while the job continues to the end:

~~~powershell
$job = Start-Job -ScriptBlock {
    & cmd.exe /c exit 7
    'Next step still ran'
}
~~~

This `cmd.exe` example targets Windows. Never rely solely on `State` to detect exit code 7; capture and return an explicit result object.

## 8. Observing With `Get-Job`

~~~powershell
Get-Job | Select-Object Id, Name, State, HasMoreData
~~~

If you only need the job you just created:

~~~powershell
$job | Select-Object Id, Name, State, HasMoreData
~~~

Job names can be reused:

~~~powershell
Get-Job -Name 'demo-check' -ErrorAction SilentlyContinue
~~~

Therefore in code, **keep the `$job` object itself**. Never run `Get-Job | Stop-Job` to stop all jobs in a session when you own only one task.

Some jobs spawn parent/child jobs:

~~~powershell
$job.ChildJobs | Select-Object Id, State, HasMoreData
~~~

Inspecting child jobs may be needed for detailed error diagnostics.

## 9. `Wait-Job` Does Not Automatically Retrieve Output

~~~powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Milliseconds 100
    42
}

Wait-Job -Job $job | Out-Null
~~~

Waiting for the job does not deliver `42` to the caller. The retrieval step:

~~~powershell
$result = Receive-Job -Job $job
Write-Output "Result=$result"

Remove-Job -Job $job
~~~

Basic lifecycle:

1. **Start** — create the job and save the job object.
2. **Wait/observe** — wait or perform other work, then inspect state.
3. **Receive** — collect output/error streams.
4. **Validate** — check business result and error codes.
5. **Remove** — clean up jobs you created.

For simple cases:

~~~powershell
$job = Start-Job -ScriptBlock { 'ready' }
$result = Receive-Job -Job $job -Wait
Remove-Job -Job $job
~~~

`-Wait` is convenient, though for tasks that might hang, enforce a deadline instead of waiting forever.

## 10. `Receive-Job` and Data Buffering

~~~powershell
$first = Receive-Job -Job $job
$second = Receive-Job -Job $job
~~~

Normally, `Receive-Job` **consumes the received data**. If no new output arrived, `$second` will be empty even though `$first` returned data.

When you need to re-read data and the job type supports it:

~~~powershell
$copy = Receive-Job -Job $job -Keep
~~~

`-Keep` retains data in the job mechanism, which can keep many objects in memory. For large outputs, store into a caller variable/file or bounded storage rather than keeping everything inside the job indefinitely.

To process output multiple times:

~~~powershell
$job = Start-Job -ScriptBlock { 1, 2, 3 }
Wait-Job -Job $job | Out-Null

$values = @(Receive-Job -Job $job)
Remove-Job -Job $job

$values | Measure-Object
~~~

## 11. PowerShell Job Streams

PowerShell separates multiple streams:

| Stream | Purpose | Typical Source |
| --- | --- | --- |
| Success | Result data | `Write-Output` or emitted objects |
| Error | Error diagnostics | `Write-Error`, `throw` |
| Warning | Warnings | `Write-Warning` |
| Verbose | Detailed info | `Write-Verbose` |
| Debug | Debug diagnostics | `Write-Debug` |
| Information | Information messages | `Write-Information` |
| Progress | Progress updates | `Write-Progress` |

`Receive-Job` relays job streams into the caller's context per PowerShell mechanics; **not every stream becomes an object in `$result`**.

~~~powershell
$job = Start-Job -ScriptBlock {
    Write-Warning 'Test mode'
    [pscustomobject]@{ Ok = $true; Value = 42 }
}

Wait-Job -Job $job | Out-Null
$result = Receive-Job -Job $job
Remove-Job -Job $job
~~~

`$result` holds Success output; warnings go to the warning stream. Never treat a warning line as a business data value.

## 12. `Completed` Does Not Mean Every Command Succeeded

A non-terminating error does not halt the job body:

~~~powershell
$job = Start-Job -ScriptBlock {
    Write-Error 'Non-terminating error example'
    'Body continued'
}
~~~

The job can transition to `Completed` while holding error records.

A terminating error such as:

~~~powershell
$job = Start-Job -ScriptBlock {
    throw 'Cannot continue'
}
~~~

typically causes the job or child job to report failure. Yet business checks must never inspect `State` alone: distinguish **host/job errors**, **error stream**, and **processing outcome**.

Instead of making the caller guess, the job can emit:

~~~powershell
[pscustomobject]@{
    TaskId = 'check-001'
    Ok = $false
    ExitCode = 7
    ErrorMessage = 'Native command failed'
}
~~~

`ExitCode` is a workflow-defined field; for PowerShell cmdlets with no native exit code, use appropriate business codes and exceptions.

## 13. Process Jobs Do Not Directly Mutate Caller Variables

~~~powershell
$count = 0

$job = Start-Job -ScriptBlock {
    $count = 100
    $count
}

$result = Receive-Job -Job $job -Wait
Remove-Job -Job $job

Write-Output "Caller count=$count"
Write-Output "Job result=$result"
~~~

Normally:

~~~text
Caller count=0
Job result=100
~~~

Local `Start-Job` runs in a separate PowerShell environment. Assigning inside the job does not update the caller's identically named variable. There is no automatic shared scalar state across a process boundary.

To pass results back, use **job output**, files, IPC, or an explicit data contract—never rely on side effects on parent variables.

## 14. Passing Arguments With `-ArgumentList`

~~~powershell
$path = 'C:\Work\My Data\input.txt'

$job = Start-Job -ArgumentList $path -ScriptBlock {
    param([string]$InputPath)

    [pscustomobject]@{
        Path = $InputPath
        Exists = Test-Path -LiteralPath $InputPath
    }
}

$result = Receive-Job -Job $job -Wait
Remove-Job -Job $job
~~~

Advantages:

- `param(...)` makes the job's input contract explicit.
- Space-containing paths travel as **data**, never concatenated into PowerShell code.
- `-LiteralPath` prevents wildcard expansion in filenames.
- Object output is easy to validate and aggregate.

Never use `Invoke-Expression` or `[ScriptBlock]::Create` on untrusted input strings just to pass a path into a job.

## 15. `$using:`: Reading Data From the Outer Context

~~~powershell
$label = 'report-A'

$job = Start-Job -ScriptBlock {
    "Job label=$using:label"
}

Receive-Job -Job $job -Wait
Remove-Job -Job $job
~~~

`$using:label` lets a script block read a caller value when executing outside normal scope. It **does not create a two-way link to a scalar variable**.

~~~powershell
$count = 10

$job = Start-Job -ScriptBlock {
    $copy = $using:count
    $copy += 1
    $copy
}

$value = Receive-Job -Job $job -Wait
Remove-Job -Job $job
~~~

Caller still has `$count = 10`; `$value` will be 11.

| Mechanism | When to Use |
| --- | --- |
| `-ArgumentList` + `param` | Cleanly auditable parameter contract |
| `$using:variable` | Reading caller values inside supporting script blocks |
| Output objects | Returning schema-defined results from job to caller |
| File/IPC | Large payloads or multi-step/persistent exchange |

**Note:** In out-of-process jobs, data may be serialized. In thread/runspace workers, mutable objects can be passed by reference. Never assume both mechanisms behave identically on object mutations.

## 16. Serialization: Out-of-Process Job Output Is No Longer a Live Object

Local `Start-Job` normally runs in a **child PowerShell process**. Crossing the process boundary relies on **serialization/deserialization**.

Example:

~~~powershell
$job = Start-Job -ScriptBlock {
    Get-Process -Id $PID
}

$processInfo = @(Receive-Job -Job $job -Wait)
Remove-Job -Job $job

$processInfo | Select-Object ProcessName, Id
~~~

The caller receives property bags describing the process, rather than a **live `System.Diagnostics.Process` object** with all methods, handles, and live state from the child. Many complex objects get type names prefixed with `Deserialized.`, depending on type.

### What Travels Well Across Process Boundaries?

| Data Type | Recommendation |
| --- | --- |
| String/number/boolean | Well suited for transfer |
| Arrays/objects with simple data properties | Good when schema is small and clear |
| `[pscustomobject]` as a DTO | Ideal for returning results |
| File streams/sockets | Do not expect live handles to survive |
| DB/API connection objects | Open/close inside the job; return plain data |
| Custom objects with special methods | May lose behavior upon deserialization |
| Credentials/secrets | Pass minimally per security policy and safe mechanisms |

A clean job emits `[pscustomobject]@{ TaskId=...; Ok=...; Message=... }` rather than handing a provider session object back to the caller.

## 17. Functions, Modules, and Profiles Are Not Automatically Inherited in Full

Defining a function in the caller:

~~~powershell
function Get-AppStatus { 'OK' }
~~~

does not mean this process job can see it:

~~~powershell
$job = Start-Job -ScriptBlock {
    Get-AppStatus
}
~~~

The job runs in a **different PowerShell execution environment**. It does not automatically receive all functions/modules/session state from the calling session.

### Loading Dependencies Where Used

~~~powershell
$module = 'MyTools'

$job = Start-Job -ArgumentList $module -ScriptBlock {
    param([string]$ModuleName)

    Import-Module -Name $ModuleName -ErrorAction Stop
    Get-AppStatus
}
~~~

This works only when `MyTools` is trusted, installed, and exports `Get-AppStatus`. For `.ps1` helpers, the job can dot-source via a verified absolute path.

### Initializing Before the Job Body

`Start-Job` provides setup mechanisms such as `-InitializationScript` in supporting versions. Still, initialization code can fail; never assume an import in the caller proves the child job has the dependency.

**Rule:** Declare every job's inputs, runtime, modules, and tools explicitly; never rely on user profiles or prior terminal state.

## 18. Working Directory and Paths Inside a Job

Relative paths:

~~~powershell
Get-Content '.\config.json'
~~~

depend on the executing context's **working directory**. A script invoked from another folder, Task Scheduler, or a PowerShell job may not start in the location you expect.

### Passing Absolute Paths

~~~powershell
$configPath = (Resolve-Path -LiteralPath '.\config.json').ProviderPath

$job = Start-Job -ArgumentList $configPath -ScriptBlock {
    param([string]$Path)
    Get-Content -LiteralPath $Path -Raw -ErrorAction Stop
}
~~~

`Resolve-Path` fails if the file does not exist, so the caller should validate beforehand.

When referencing a file next to the script itself:

~~~powershell
$configPath = Join-Path -Path $PSScriptRoot -ChildPath 'config.json'
~~~

and then pass `$configPath` into the job. Inside a job script block, `$PSScriptRoot` does not always point to the folder of the script that created the job.

### `-WorkingDirectory`

Modern PowerShell versions support `Start-Job -WorkingDirectory`. If Windows PowerShell 5.1 compatibility is required, **check actual parameter support** via `Get-Command Start-Job`; do not assume uniform support across versions.

## 19. `Start-ThreadJob`: Running on a Thread in the Same Process

If the environment supports the command:

~~~powershell
Get-Command Start-ThreadJob -ErrorAction SilentlyContinue
~~~

you can create a thread job:

~~~powershell
$job = Start-ThreadJob -ScriptBlock {
    Start-Sleep -Milliseconds 100
    [pscustomobject]@{
        Value = 21 * 2
        WorkerPid = $PID
    }
}

$result = Receive-Job -Job $job -Wait
Remove-Job -Job $job
~~~

Thread jobs use threads/runspaces within the **same process**, usually avoiding part of the overhead of spawning a new `pwsh.exe`.

However, it is not simply "a backgrounded function":

- It has its own execution context/runspace; it does not automatically see caller local variables/functions.
- .NET objects passed by reference live in **shared memory**.
- Mutating shared objects from multiple threads must be **synchronized**.
- A fatal crash in the same process can bring down the entire host.
- Output and completion order are not guaranteed to match start order.

| Aspect | `Start-Job` | `Start-ThreadJob` |
| --- | --- | --- |
| Process boundary | Normally yes | No |
| Startup overhead | Typically higher | Typically lower |
| Object passing | Serialization can be costly | Can retain in-process .NET objects |
| PowerShell variable scope | Separate environment | Separate runspace/context |
| Race conditions on shared objects | Less direct memory sharing | Can occur |
| Process fault isolation | Better with child process | Less isolation |

Do not pick thread jobs solely because they are lighter; use them when you understand **thread safety** and control the workload.

## 20. A Runspace Is the PowerShell Engine's Execution Environment

A runspace manages a **PowerShell execution context**: session state, command resolution, variables, modules, and pipelines per host mechanics. It is not an OS process and not necessarily bound to one fixed OS thread in all usages.

~~~mermaid
flowchart TD
    P["One PowerShell host process"] --> R1["Runspace A"]
    P --> R2["Runspace B"]
    P --> R3["Runspace C"]
    R1 --> S1["Session state A"]
    R2 --> S2["Session state B"]
    R3 --> S3["Session state C"]
    P --> M["Shared process memory"]
~~~

Key points:

1. Multiple runspaces can share one PID.
2. PowerShell variables in runspace A **do not automatically become mutable variables in B**.
3. Shared .NET objects can hold the **same reference** within the process.
4. A host can manage a **runspace pool** to orchestrate many tasks.
5. Script authors must manage results, exceptions, resources, and worker counts.

Runspace pools are powerful in advanced PowerShell hosting, yet add responsibility for opening/closing pools, synchronization, error tracking, and resource disposal. For most automation scripts, `ForEach-Object -Parallel` or thread jobs are safer and easier to test than raw .NET runspace APIs.

## 21. `ForEach-Object -Parallel` in PowerShell 7+

~~~powershell
1..5 | ForEach-Object -Parallel {
    [pscustomobject]@{
        Number = $_
        Square = $_ * $_
        WorkerPid = $PID
    }
} -ThrottleLimit 2
~~~

- `$_` is the current input item.
- `-Parallel` executes script blocks in worker runspaces.
- `-ThrottleLimit 2` caps concurrent tasks per cmdlet mechanics.
- Results can arrive **out of input order**.
- Trivial arithmetic can run slower in parallel due to orchestration overhead.

Compare with sequential execution:

~~~powershell
1..5 | ForEach-Object {
    [pscustomobject]@{ Number = $_; Square = $_ * $_ }
}
~~~

For sizable independent I/O tasks, parallel execution can boost throughput. For heavy CPU-bound tasks, account for core count, memory cost, and resource contention.

## 22. `$using:` and Input Data for Parallel Script Blocks

~~~powershell
$prefix = 'record'

1..3 | ForEach-Object -Parallel {
    [pscustomobject]@{
        Id = $_
        Label = "$using:prefix-$($_)"
    }
} -ThrottleLimit 2
~~~

`$using:prefix` lets the script block use a value from the caller. It does not allow scalar mutations in workers to flow back to the caller.

With a configuration object:

~~~powershell
$config = [pscustomobject]@{ Prefix = 'entry' }
$prefix = $config.Prefix

1..3 | ForEach-Object -Parallel {
    "$using:prefix-$($_)"
}
~~~

Extracting `$prefix` outside keeps the contract clearer and avoids quirks in `$using:` property-access evaluation.

### Never Pass a Connection Object Assuming It Is Thread-Safe

If an API client, stream, or mutable object is shared, check that specific object's thread-safety documentation. Never assume "PowerShell manages runspaces so the object is automatically locked."

## 23. Completion Order Is Not Guaranteed

~~~powershell
1..4 | ForEach-Object -Parallel {
    Start-Sleep -Milliseconds ((5 - $_) * 100)
    $_
} -ThrottleLimit 4
~~~

Output may appear in completion order instead of `1, 2, 3, 4`.

If a workflow needs deterministic ordering:

~~~powershell
$results = @(
    1..4 | ForEach-Object -Parallel {
        [pscustomobject]@{
            Index = $_
            Value = $_ * 10
        }
    } -ThrottleLimit 2
)

$ordered = $results | Sort-Object Index
$ordered
~~~

**Principle:** Every task needs `TaskId`/`Index`/`Path` so the caller can correlate output back to input. Never use `Start-Sleep` in the caller guessing "all tasks finished"; use proper synchronization.

## 24. `ThrottleLimit` Is Not a Complete Rate Limit

~~~powershell
$items | ForEach-Object -Parallel {
    $_
} -ThrottleLimit 4
~~~

Limiting concurrency does not mean:

- Exactly four CPU cores are always utilized.
- Exactly four HTTP requests per second.
- Total processes opened by workers are capped at four.
- Memory/handles/file descriptors are automatically capped.
- Errors or race conditions cannot occur.

For API-calling jobs:

1. Cap workers according to target service capacity.
2. Enforce timeouts and retries with appropriate backoff.
3. Attach correlation IDs.
4. Bound output size.
5. Check 429/5xx or service-specific errors rather than retrying blindly.
6. Measure throughput, latency, and resource usage before raising throttle.

## 25. `ForEach-Object -Parallel -AsJob`

PowerShell 7+ supports:

~~~powershell
$job = 1..4 | ForEach-Object -Parallel {
    Start-Sleep -Milliseconds 100

    [pscustomobject]@{
        Id = $_
        Double = $_ * 2
    }
} -ThrottleLimit 2 -AsJob

$job | Select-Object Id, State, HasMoreData

Wait-Job -Job $job | Out-Null
$results = @(Receive-Job -Job $job)

Remove-Job -Job $job
$results
~~~

`-AsJob` returns a **job object** instead of blocking the caller on the parallel pipeline immediately. Depending on implementation, a parent job manages child jobs for the sub-tasks.

Use it when the caller has other work to do before retrieving results. If you simply need to process a batch and move on, plain `-Parallel` is simpler.

## 26. Shared Mutable State and Race Conditions

In thread/runspace workers, a reference-shared object can be modified by multiple workers at once. Reading `Count`, adding 1, and assigning back **is not an atomic operation** without synchronization.

Instead of multiple workers updating one counter, have each worker **emit its own result**:

~~~powershell
$results = @(
    1..100 | ForEach-Object -Parallel {
        [pscustomobject]@{
            Id = $_
            Ok = $true
        }
    } -ThrottleLimit 4
)

$successCount = @($results | Where-Object { $_.Ok }).Count
Write-Output "Succeeded=$successCount"
~~~

This reduces locking requirements and eases testing. When shared state is unavoidable, use .NET concurrent collections, explicit locks, or synchronized wrappers and verify against deadlocks/races.

## 27. `Start-Process` Returns a Process Object, Not a Job Object

~~~powershell
$process = Start-Process -FilePath 'notepad.exe' -PassThru
$process | Select-Object Id, ProcessName
~~~

This example is only for Windows when Notepad is present and GUI windows are allowed. **Never use it in CI/headless automation.**

`Start-Process` spawns an OS process; `-PassThru` returns `System.Diagnostics.Process` (not a `Job`). Therefore:

- You cannot run `Receive-Job -Job $process`.
- You can use `Wait-Process` or process object methods to wait.
- Once exited, you can read `ExitCode` per process contract.
- Capturing stdout/stderr requires explicit redirection or IPC; there is no automatic job buffer.

| Operation | PowerShell Job | OS Process |
| --- | --- | --- |
| Create | `Start-Job` | `Start-Process` |
| Object | Job object | Process object with `-PassThru` |
| Wait | `Wait-Job` | `Wait-Process` / `-Wait` |
| Receive output | `Receive-Job` | Redirection / pipes / files |
| Exit code outcome | Must be designed inside job if native | Process `ExitCode` |
| Clean up tracking object | `Remove-Job` | Dispose/close handle per API |

## 28. Waiting on Processes and Capturing Exit Codes

To capture a native command's exit code, **direct invocation** is usually easiest:

~~~powershell
& git --version | Out-Null
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    throw "Git failed with exit code $rc"
}
~~~

`$LASTEXITCODE` belongs to the **PowerShell context invoking the native executable**. Save it right after the native command before another native command overwrites it.

When a separate process and handle are needed:

~~~powershell
$exe = (Get-Command -Name 'pwsh' -CommandType Application -ErrorAction Stop).Source
$process = Start-Process -FilePath $exe -ArgumentList '-NoProfile', '-NonInteractive', '-Command', 'exit 7' -Wait -PassThru

Write-Output "ExitCode=$($process.ExitCode)"
~~~

This runs only when `pwsh` is available. `Start-Process -ArgumentList` has its own quoting and argument-passing quirks: **an array does not always preserve exact argv semantics in complex cases**. Test paths/arguments containing quotes, spaces, or untrusted data on the target PowerShell version and OS.

## 29. Capturing Native Exit Codes **Inside a Job**

A job can report `Completed` even when a native command returned non-zero:

~~~powershell
$job = Start-Job -ScriptBlock {
    & cmd.exe /c exit 7
    $rc = $LASTEXITCODE

    [pscustomobject]@{
        TaskId = 'native-check'
        Ok = ($rc -eq 0)
        ExitCode = $rc
    }
}

$result = Receive-Job -Job $job -Wait
Remove-Job -Job $job

if (-not $result.Ok) {
    Write-Error "Native exit code=$($result.ExitCode)"
}
~~~

This uses `cmd.exe` on Windows to demonstrate failure code 7. On Linux/macOS, substitute an appropriate native executable.

**Never read `$LASTEXITCODE` in the caller expecting the exit code from inside a process job.** The job has its own context. Have the job emit an explicit object with `Ok`, `ExitCode`, and `TaskId`, and let the caller decide.

## 30. Handling Cmdlet Errors Inside a Job

PowerShell distinguishes **non-terminating errors** from **terminating errors**. When a critical step must abort or enter a catch branch, use `-ErrorAction Stop`:

~~~powershell
$job = Start-Job -ArgumentList 'C:\Example\input.txt' -ScriptBlock {
    param([string]$Path)

    try {
        $item = Get-Item -LiteralPath $Path -ErrorAction Stop

        [pscustomobject]@{
            Path = $Path
            Ok = $true
            SizeBytes = $item.Length
            ErrorMessage = $null
        }
    }
    catch {
        [pscustomobject]@{
            Path = $Path
            Ok = $false
            SizeBytes = $null
            ErrorMessage = $_.Exception.Message
        }
    }
}
~~~

`Get-Item` emits an error record; `-ErrorAction Stop` promotes errors scoped to that call into `catch`. The job returns a **structured result** for both success and handled error paths.

**Never assume `$ErrorActionPreference = 'Stop'` turns every non-zero native exit code into an exception across all PowerShell versions.** Check `$LASTEXITCODE` for native executables separately from cmdlet errors.

## 31. Managing a Group of Jobs and Their Results

Suppose there are two independent tasks:

~~~powershell
$jobs = @(
    Start-Job -ScriptBlock {
        [pscustomobject]@{ TaskId = 'A'; Ok = $true; Value = 10 }
    }
    Start-Job -ScriptBlock {
        [pscustomobject]@{ TaskId = 'B'; Ok = $false; Value = 0 }
    }
)

Wait-Job -Job $jobs | Out-Null

$results = @(
    foreach ($job in $jobs) {
        Receive-Job -Job $job
    }
)

$jobs | Select-Object Id, Name, State
$jobs | Remove-Job

$results
~~~

Results capture each task's business status. To find failing tasks:

~~~powershell
$failed = @(
    $results | Where-Object { -not $_.Ok }
)

if ($failed.Count -gt 0) {
    Write-Warning "$($failed.Count) task(s) did not pass"
}
~~~

### Two Levels of Failure

A job can fail at:

1. **Job/runspace/process level:** failed to start, script block threw a terminating error, worker stopped, or remote session disconnected.
2. **Business level:** job completed, yet emitted `Ok = $false`, missing file, invalid HTTP response, or non-zero native exit code.

Applications must inspect **both levels**. Never count `State = Completed` jobs and assume the entire batch succeeded.

## 32. `Wait-Job -Timeout` Only Bounds Waiting

~~~powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 20
    'finished'
}

$done = Wait-Job -Job $job -Timeout 2

if ($null -eq $done) {
    Write-Warning 'Job did not finish within wait timeout'

    Stop-Job -Job $job
    Wait-Job -Job $job | Out-Null
}

Receive-Job -Job $job
Remove-Job -Job $job
~~~

In this example, the script stops only **the job it created**.

**Key point:** `Wait-Job -Timeout` expiring **does not automatically cancel the work**. When the job keeps running, the caller must decide:

- Wait longer.
- Request stop via `Stop-Job`.
- Report a timeout error and clean up.
- Persist status for a monitoring system to handle.
- Retry **only if the task is safe to repeat**.

### Stopping Is Not Rollback

A background job that sent HTTP requests, wrote files, or spawned child processes may have **irreversible side effects**. `Stop-Job` does not guarantee all child processes, network requests, or external resources stopped or reverted.

For critical state-mutating tasks, design **idempotency keys**, checkpoints, transactions, or application-level rollback rather than expecting job cancellation to undo everything.

## 33. `Stop-Job` and `Remove-Job` Are Different

~~~powershell
Stop-Job -Job $job
Remove-Job -Job $job
~~~

- `Stop-Job` requests stopping the job per job-type mechanics.
- `Remove-Job` removes the job object from tracking and cleans up associated state when allowed.
- For already-finished jobs, `Receive-Job` followed by `Remove-Job` is normally sufficient.
- For running jobs, stop and wait before removing.
- For jobs with child jobs or remote sessions, exact behavior depends on the provider.

### Never Stop All Session Jobs Just to Clean Up Yours

Avoid:

~~~powershell
# Do not run when unrelated jobs exist:
# Get-Job | Stop-Job
# Get-Job | Remove-Job
~~~

Instead keep job objects in `$job` or `$jobs` and act **only on jobs created by your workflow**.

### Using `try/finally`

~~~powershell
$job = Start-Job -ScriptBlock { 42 }

try {
    Wait-Job -Job $job | Out-Null
    $result = Receive-Job -Job $job
    Write-Output $result
}
finally {
    if ($job.State -eq 'Running') {
        Stop-Job -Job $job -ErrorAction SilentlyContinue
    }

    Remove-Job -Job $job -ErrorAction SilentlyContinue
}
~~~

This is illustrative; real applications also handle states other than `Running` and cleanup errors. `finally` is not guaranteed to run if the OS kills the process abruptly.

## 34. Do Not Use Local Jobs as Persistent Schedulers

Local jobs live inside the **PowerShell session/host**. After closing the session, never expect the job to remain, `Get-Job` in a new session to find it, or output buffers to stay available for `Receive-Job`.

When work must:

- Run on a daily schedule.
- Survive logout/reboot.
- Auto-retry after crashes.
- Keep durable logs and alerting.
- Run with managed privileges/secrets.

use **Task Scheduler**, a system service, a CI runner, or an orchestrator matching your platform and organizational policy.

### What Does a Durable Job Require?

| Question | Design Decision |
| --- | --- |
| Who owns the job? | Account/agent/service |
| Where is input stored? | File, queue, database, or job spec |
| Where is output stored? | Persistent storage with schema |
| Who retries and when? | Attempt limit, backoff, retry conditions |
| What if it runs twice? | Idempotency / locking |
| What if the process dies? | Checkpoint, resume, or explicit failure |
| Who observes it? | Logs, metrics, alerts, and dashboards |
| Who cleans temp data? | Ownership and retention policy |

`Start-Job` only supplies **in-session asynchronous execution**, not any of the durable capabilities above.

## 35. Structured Output for Reliable Jobs

A job should follow a consistent result contract:

~~~powershell
[pscustomobject]@{
    TaskId = 'file-001'
    Path = 'C:\Data\sample.txt'
    Ok = $true
    ExitCode = 0
    SizeBytes = 1234
    ErrorMessage = $null
}
~~~

On failure:

~~~powershell
[pscustomobject]@{
    TaskId = 'file-001'
    Path = 'C:\Data\missing.txt'
    Ok = $false
    ExitCode = 2
    SizeBytes = $null
    ErrorMessage = 'File not found'
}
~~~

`ExitCode` in the template is a **workflow-assigned code**. With native executables, populate `$LASTEXITCODE`; with PowerShell cmdlets, define business error codes or store exceptions.

Benefits:

- Easy filtering by `Ok`.
- `TaskId` correlates results back to inputs regardless of completion order.
- Exportable as JSON, CSV, or structured logs.
- No brittle parsing of warning/error console text.
- Easily testable against expected outputs.

**Avoid mixing data and logs on the same stream** when a downstream tool parses output. Route logs to error/warning/information streams by explicit policy.

## 36. Synthesis Example: Inspecting Multiple Files With Background Jobs

Goal: a script accepting a list of paths, launching jobs to inspect file metadata, and returning objects with `Path`, `Ok`, `SizeBytes`, and `ErrorMessage`. Does not modify or delete input files.

Save as `check-files.ps1`:

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string[]]$Paths
)

$jobs = @()

try {
    foreach ($path in $Paths) {
        $job = Start-Job -ArgumentList $path -ScriptBlock {
            param([string]$FilePath)

            try {
                $item = Get-Item -LiteralPath $FilePath -ErrorAction Stop

                if ($item -isnot [System.IO.FileInfo]) {
                    throw 'Path is not a regular file'
                }

                [pscustomobject]@{
                    Path = $FilePath
                    Ok = $true
                    SizeBytes = [long]$item.Length
                    ErrorMessage = $null
                }
            }
            catch {
                [pscustomobject]@{
                    Path = $FilePath
                    Ok = $false
                    SizeBytes = $null
                    ErrorMessage = $_.Exception.Message
                }
            }
        } -ErrorAction Stop

        $jobs += $job
    }

    Wait-Job -Job $jobs | Out-Null

    $results = @(
        foreach ($job in $jobs) {
            Receive-Job -Job $job -ErrorAction Stop
        }
    )

    $results | Sort-Object Path | Format-Table -AutoSize

    $failed = @($results | Where-Object { -not $_.Ok })

    if ($failed.Count -gt 0) {
        [Console]::Error.WriteLine(
            "$($failed.Count) file check(s) failed"
        )
        exit 2
    }
}
finally {
    foreach ($job in $jobs) {
        if ($job.State -eq 'Running') {
            Stop-Job -Job $job -ErrorAction SilentlyContinue
        }

        Remove-Job -Job $job -ErrorAction SilentlyContinue
    }
}
~~~

Invocation example after preparing sample files:

~~~powershell
.\check-files.ps1 -Paths @(
    'C:\Work\A.txt',
    'C:\Work\My Folder\B.txt'
)
~~~

### Why Is This Example Useful?

1. Uses `-LiteralPath` so `[`/`]` in filenames are not treated as wildcards.
2. Each job receives one path via `-ArgumentList`/`param(...)`.
3. `Get-Item` errors are promoted to terminating via `-ErrorAction Stop` for `catch`.
4. Tasks emit a uniform object schema for both successes and handled failures.
5. Caller waits, receives results, and inspects `Ok`.
6. `Sort-Object Path` removes dependence on job completion order.
7. `finally` cleans up only jobs created by this script.
8. Exit code 2 is the **script's contract** when any file check fails.

### Limitations to Recognize

- Spawns **one process job per path**. Fine for demonstrating a handful of files; never run as-is for thousands of files due to high startup cost.
- If `Start-Job` or `Receive-Job` fails catastrophically, `$results` may miss records; production code should verify **expected result counts, job `State`, and `ChildJobs`**.
- Checking metadata once does not guarantee the file isn't altered immediately afterward.
- `Format-Table` is for human display, **not structured output** if a downstream caller needs to parse results.
- Calling `exit` directly is not a substitute for structured error handling when invoked from another host/job.
- Separate job processes may run under a different working directory or credential context depending on environment.

## 37. Bounding Active Jobs With Batches

A straightforward technique to avoid spawning too many processes at once is **batching**:

~~~powershell
$items = @('A', 'B', 'C', 'D', 'E')
$batchSize = 2

for ($start = 0; $start -lt $items.Count; $start += $batchSize) {
    $batch = @(
        $items | Select-Object -Skip $start -First $batchSize
    )

    $jobs = @(
        foreach ($item in $batch) {
            Start-Job -ArgumentList $item -ScriptBlock {
                param([string]$Name)

                [pscustomobject]@{
                    Name = $Name
                    Ok = $true
                }
            }
        }
    )

    Wait-Job -Job $jobs | Out-Null

    $results = @(
        foreach ($job in $jobs) {
            Receive-Job -Job $job
        }
    )

    $jobs | Remove-Job
    $results
}
~~~

At most `$batchSize` jobs are created per wave. However, if job A finishes early, this scheduler still **waits for the slowest job in the batch** before launching the next wave; it is not a continuous slot-refilling worker pool.

In PowerShell 7+, `ForEach-Object -Parallel -ThrottleLimit` is usually cleaner for bounding concurrency. For complex long-running work, use a job queue or scheduler tracking individual tasks.

## 38. Resource Limits, Retries, and Data

Common symptoms:

- Spawning too many `Start-Job` instances exhausts RAM and CPU.
- Neglecting `Receive-Job` accumulates buffered output in job buffers.
- Using `-Keep` on large results inflates memory usage.
- Parallelizing tiny operations adds more overhead than benefit.
- Each worker opens multiple processes or HTTP requests, exceeding expected limits.
- Uncontrolled retries trigger service rate limits.
- Concurrent jobs writing one file corrupt data.

Establish limits **before running**:

| Resource | Mitigation |
| --- | --- |
| Worker count | Throttle/batch/pool |
| Time | Timeouts + cancellation/cleanup |
| Output | Cap size; stream to appropriate files/storage |
| APIs | Rate limit and backoff |
| Files | Per-task output files or lock/atomic replace |
| Results | Explicit TaskId and status |
| Retries | Retry conditions, max attempts, idempotency |
| Logs | Formatting, retention, secret redaction |
| Job lifetime | Wait/Receive/Remove by proper owner |

**Parallelism makes sense only when tasks are independent or explicitly synchronized.**

## 39. PowerShell Jobs vs. Bash Background Commands

In Bash:

~~~bash
(
  sleep 1
  printf 'done\n'
) &

pid=$!
wait "$pid"
rc=$?

printf 'rc=%s\n' "$rc"
~~~

- `&` puts a command/group in the background.
- `$!` yields the PID associated with the most recent background job per Bash rules.
- `wait` retrieves exit status upon completion.
- Data flows via stdout, files, or IPC; it does not automatically become PowerShell objects.

In PowerShell:

~~~powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 1
    'done'
}

Wait-Job -Job $job | Out-Null
$output = Receive-Job -Job $job
Remove-Job -Job $job
~~~

| Need | Bash | PowerShell |
| --- | --- | --- |
| Run in background | `command &` | `Start-Job`, `Start-ThreadJob`, `-AsJob` |
| Wait | `wait` | `Wait-Job` |
| Inspect tasks | `jobs`, `ps` | `Get-Job` / `Get-Process` |
| Retrieve result | Pipes/files/IPC/command substitution | `Receive-Job` for jobs |
| Native exit status | `$?`, `wait` | `$LASTEXITCODE` in the executing context |
| Pass data | Byte streams and process env vars | Job streams, objects, serialization |
| Parallelize many inputs | `xargs -P`, worker scripts | `ForEach-Object -Parallel` |

**Never assume "Bash `wait` updates parent variables"**: child processes/subshells still keep isolated state. Likewise, PowerShell jobs do not let children mutate caller variables directly.

## 40. Security Considerations: Code, Credentials, and Side Effects

A job runs with its account/host privileges and can read/write files, access the network, and spawn external processes. Backgrounding **does not restrict permissions**.

### Never Construct Script Blocks From Arbitrary Input

Avoid:

~~~powershell
# Risky if user data becomes executable code:
# $sb = [ScriptBlock]::Create($userInput)
# Start-Job -ScriptBlock $sb
~~~

Safer approach: use a **fixed** script block and pass data as arguments:

~~~powershell
$path = 'C:\Work\input.txt'

$job = Start-Job -ArgumentList $path -ScriptBlock {
    param([string]$InputPath)
    Test-Path -LiteralPath $InputPath
}
~~~

### Never Assume Credentials Transfer Automatically

A new process job or runspace does not automatically inherit all caller connection tokens, session auth, or module state. Understand the execution account, filesystem rights, network access, authentication, and secret policies where it runs. Never pass plaintext passwords on command lines where process inspection/logs can expose them.

### When Stopping a Job

- Never kill processes outside your workflow.
- Never delete temporary files owned by another workflow.
- Never treat cancellation as a transaction rollback.
- Never retry side-effecting tasks without idempotency.
- Never log secrets to `Write-Verbose` or error details in CI logs.

## 41. Diagnosing Misbehaving Jobs

When a job has "no output" or "command not found," check in order:

1. Which **PowerShell version** and edition (5.1 vs. 7+) is running?
2. Are `Start-ThreadJob` or `-Parallel` available?
3. Is `$job.State` Running, Completed, Failed, or Stopped?
4. Does `$job.HasMoreData` still indicate unread data?
5. Did an earlier `Receive-Job` already consume the data?
6. Do `ChildJobs` hold specific error details?
7. Did the job receive absolute paths and the expected working directory?
8. Were required modules/functions loaded inside the **job's context**?
9. Did `$using:` or `-ArgumentList` pass the intended values and types?
10. Was a returned object deserialized, losing methods/handles?
11. Did a native executable return a non-zero `$LASTEXITCODE`?
12. Are `$ErrorActionPreference` / `-ErrorAction Stop` set appropriately for cmdlet errors?
13. Is `-ThrottleLimit` too high or hitting API rate limits?
14. Does output lack a key for re-ordering?
15. Was `Stop-Job` called before output was received?
16. Did stopping leave behind partial side effects or child processes?
17. Are other users' jobs in the session being touched unintentionally?
18. Must the job outlive the session—meaning a different scheduler is needed?

A small observational snippet:

~~~powershell
$PSVersionTable.PSVersion
Get-Command Start-Job, Start-ThreadJob -ErrorAction SilentlyContinue
Get-Job | Select-Object Id, Name, State, HasMoreData
~~~

When you hold a specific `$job`, use that object directly to scope diagnostics.

## 42. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "`Start-Job` returns script results immediately." | It returns a **job object**; results come via `Receive-Job` |
| "`Wait-Job` retrieves output automatically." | It primarily **waits**, without returning business output |
| "`Completed` means every command succeeded." | Can still have non-terminating errors or non-zero native exit codes |
| "Parent variables get updated inside process jobs." | Separate process keeps separate state; return results explicitly |
| "`$using:` creates a two-way shared variable." | Supplies caller data to the worker, not a live linked scalar |
| "Objects returned from process jobs are always live .NET objects." | Serialization strips live methods/handles |
| "Thread jobs also isolate processes." | Normally run in the same process; shared memory requires thread safety |
| "A runspace is just a thread." | Runspace is a PowerShell engine execution context |
| "Parallel output always arrives in input order." | Workers finish at different times; attach TaskId/Index |
| "Raising ThrottleLimit always speeds things up." | Overhead, CPU, RAM, and rate limits can rise |
| "`Start-Process` returns a Job." | With `-PassThru` it returns a Process object |
| "`Wait-Job -Timeout` cancels the job automatically." | It only bounds **waiting** |
| "`Stop-Job` rolls back all side effects." | Files, network calls, and child processes may remain altered |
| "Local jobs survive all sessions." | No persistent scheduling contract like a service |
| "`Receive-Job -Keep` is free." | Retains buffered data in memory |
| "PowerShell 5.1 has `-Parallel` like PowerShell 7." | Not included by default |
| "Caller's `$LASTEXITCODE` reflects a native tool run inside a job." | Read `$LASTEXITCODE` inside the job and emit result |

## 43. Exercises With Answers

### Exercise 1 — What Does `Start-Job` Return?

~~~powershell
$job = Start-Job -ScriptBlock { 2 + 2 }
~~~

**Answer:** `$job` is a job object, not the number 4. Use `Receive-Job -Job $job -Wait` to retrieve 4, then `Remove-Job`.

### Exercise 2 — Wait, Receive, Clean Up

**Task:** Write the three steps to process an existing job.

**Answer:**

~~~powershell
Wait-Job -Job $job | Out-Null
$result = Receive-Job -Job $job
Remove-Job -Job $job
~~~

### Exercise 3 — Does `Completed` Mean Success?

**Answer:** Not always. Inspect errors/streams and business output; a native command can exit non-zero while the job body finishes normally.

### Exercise 4 — Caller Variables

~~~powershell
$n = 1
$job = Start-Job -ScriptBlock { $n = 9; $n }
$result = Receive-Job $job -Wait
~~~

**Answer:** `$result` will be 9, while the caller's `$n` remains 1. Process jobs do not mutate parent scalar variables.

### Exercise 5 — Path Parameter

**Task:** Pass a path containing spaces without building code strings.

**Answer:**

~~~powershell
$path = 'C:\Work\My File.txt'

$job = Start-Job -ArgumentList $path -ScriptBlock {
    param([string]$InputPath)
    Test-Path -LiteralPath $InputPath
}
~~~

### Exercise 6 — `$using:`

**Question:** Does `$using:x` cause `$x` in the caller to be reassigned from inside the job?

**Answer:** No. It feeds outer data into the script block per job/runspace rules; it does not propagate scalar assignments back.

### Exercise 7 — Deserialized Objects

**Question:** Why shouldn't you use a `Get-Process` object returned from `Start-Job` as a live process handle?

**Answer:** Data crossed a serialized process boundary, so live methods, handles, and runtime state may no longer work. Return the plain data properties needed.

### Exercise 8 — Process Jobs vs. Thread Jobs

**Answer:** `Start-Job` provides process isolation at the cost of startup/serialization overhead. `Start-ThreadJob` runs in the same process via threads/runspaces; typically lighter, though shared mutable objects require synchronization.

### Exercise 9 — PowerShell 5.1 vs. 7+

**Question:** Which command is missing by default in Windows PowerShell 5.1?

**Answer:** `ForEach-Object -Parallel`. `Start-ThreadJob` is also not always present by default; check module/feature availability in the environment.

### Exercise 10 — Result Ordering

**Task:** Parallel output arrives out of input order; how do you handle it?

**Answer:** Have each worker return `Index`/`TaskId`, then `Sort-Object` or correlate by key in the caller instead of relying on arrival order.

### Exercise 11 — Throttle

**Task:** Process items with a basic concurrency cap of 3 in PowerShell 7+.

**Answer:**

~~~powershell
1..10 | ForEach-Object -Parallel {
    [pscustomobject]@{ Id = $_; Double = $_ * 2 }
} -ThrottleLimit 3
~~~

### Exercise 12 — `-AsJob`

**Question:** What advantage does `-AsJob` provide with `ForEach-Object -Parallel`?

**Answer:** The caller receives a job object so it can do other work before using `Wait-Job`/`Receive-Job`/`Remove-Job`, instead of blocking immediately on the pipeline.

### Exercise 13 — Timeout

**Question:** When `Wait-Job -Timeout 5` expires, does it cancel the job?

**Answer:** No. It only stops waiting; you must explicitly decide whether to stop, keep waiting, or handle timeout per policy.

### Exercise 14 — Native Exit Codes

**Task:** A native tool inside a job returns 7, and the caller needs that number.

**Answer:** Inside the job, save `$rc = $LASTEXITCODE` immediately after the native command and emit `[pscustomobject]@{Ok=($rc -eq 0);ExitCode=$rc}`; the caller reads it via `Receive-Job`.

### Exercise 15 — `Start-Process` or `Start-Job`?

**Question:** What does `Start-Process -PassThru` return?

**Answer:** A `System.Diagnostics.Process` object. Do not pass it to `Receive-Job`; use process waiting/`ExitCode` and explicit output redirection if needed.

### Exercise 16 — Jobs Surviving Sessions

**Question:** Should you use a local `Start-Job` for a task that must run past logout/reboot?

**Answer:** No. Use a scheduler/service/orchestrator with persistent state, retries, logging, and managed privileges.

### Exercise 17 — Cleaning Up Only Owned Resources

**Task:** A workflow creates three jobs; how do you avoid stopping someone else's jobs?

**Answer:** Keep the three **job objects** in an array `$jobs`, calling `Stop-Job` and `Remove-Job` only on those objects—never `Get-Job | Stop-Job` across the whole session.

## 44. Reliable Job Implementation Checklist

- [ ] I clearly distinguish job, runspace, thread, and OS process.
- [ ] I know when sequential execution beats spawning jobs.
- [ ] I verify PowerShell version and `-Parallel`/`Start-ThreadJob` availability.
- [ ] I never confuse `Job.Id` with `Process.Id`.
- [ ] I consistently manage the **start → wait → receive → validate → remove** lifecycle.
- [ ] I know `Receive-Job` consumes data and `-Keep` carries memory cost.
- [ ] I never infer business success from `Completed` alone.
- [ ] I check both the error stream and structured result objects.
- [ ] I return `TaskId`, `Ok`, `ExitCode`/business code, and error details as needed.
- [ ] I never assume caller variables/functions/modules automatically carry into process jobs.
- [ ] I pass arguments explicitly via `-ArgumentList` or `$using:`.
- [ ] I never pass live resources/handles across process boundaries expecting them to stay live.
- [ ] I never mutate shared state from multiple threads without synchronization.
- [ ] I attach index/ID keys to handle out-of-order results.
- [ ] I enforce concurrency limits, timeouts, and retry rules.
- [ ] I never assume `Wait-Job -Timeout` cancels a job automatically.
- [ ] I define working directory, absolute paths, and job tools explicitly.
- [ ] I read `$LASTEXITCODE` inside the context where the native command ran.
- [ ] I distinguish `Start-Process` from `Start-Job`.
- [ ] I stop/remove only jobs owned by my workflow.
- [ ] I do not rely on cancellation to roll back side effects.
- [ ] I never use local jobs as persistent schedulers.
- [ ] I test empty output, failed jobs, non-zero native exits, and missing modules.
- [ ] I never build dynamic script blocks from untrusted input via code evaluation.
- [ ] I keep secrets out of job logs, command lines, and diagnostic streams.

## 45. Key Takeaways

A **Process** is an OS-managed entity with its own PID and memory space. A **Runspace** is a PowerShell engine execution environment; multiple runspaces can inhabit one process without automatically sharing PowerShell variable scope. A **Job** is an abstraction managing asynchronous work, states, and output streams. Thus `Start-Job` (typically a child process), `Start-ThreadJob` (thread/runspace in the same process), `ForEach-Object -Parallel` (runspace workers), and `Start-Process` (OS process) **are not four names for the same mechanism**.

For jobs, the reliable lifecycle is **create → wait/observe → receive data and errors → validate results → clean up resources**. `Job.State = Completed` is not enough to declare business success; a native executable can exit non-zero while the job finishes normally. Capture `$LASTEXITCODE` **inside the job**, return structured objects to the caller, and inspect the error stream separately.

PowerShell 7+ offers `ForEach-Object -Parallel` and `-AsJob`, yet **completion order is not guaranteed**, overhead can matter, and shared objects require thread safety. Process jobs pay serialization overhead for process isolation; thread jobs are lighter yet serious faults affect the shared host. Pick the mechanism based on actual requirements for isolation, resources, latency, and reliability.

Background automation is more than adding a command so the caller "doesn't have to wait." A sound system always knows **where work executes, how inputs enter, where results and error codes return, when timeouts fire, who stops it, and who cleans up**. Once those contracts are clear, PowerShell jobs, runspaces, and native processes can be used safely, observably, and testably.
