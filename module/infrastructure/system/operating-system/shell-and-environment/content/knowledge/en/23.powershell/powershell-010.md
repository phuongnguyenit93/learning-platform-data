# `try`, `catch`, `finally`, and Terminating Error Conditions

> **Chapter:** PowerShell  
> **Scope:** Understand how PowerShell classifies errors, why some errors only write to the *error stream* while the script keeps running, when `try/catch` catches an error, how to promote critical errors into **terminating errors**, and how to use `finally` to close resources. This connects to shells, pipelines, I/O streams, exit codes, and automation scripts on both Windows and cross-platform PowerShell.

## 1. Objectives and Context

After this lesson, you will be able to:

1. Distinguish **non-terminating errors**, **statement-terminating errors**, and **script-terminating errors** in PowerShell.
2. State the exact conditions under which an error enters `catch`, and explain why `Write-Error` normally does not trigger `catch` on its own.
3. Use `-ErrorAction Stop` locally, or `$ErrorActionPreference = 'Stop'` inside a controlled scope.
4. Use `throw` to signal unrecoverable errors, versus `Write-Error` for recoverable/continuable errors.
5. Write typed `catch` blocks, inspect the `ErrorRecord` via `$_`, and decide whether to recover or rethrow.
6. Use `finally` to close streams, dispose objects, and remove temp files; understand its limits upon forced process termination.
7. Handle native command failures with `$LASTEXITCODE`; distinguish it from `$?` and modern PowerShell 7 native error preferences.
8. Separate PowerShell's error stream from external stdout/stderr, and preserve the final exit status.
9. Write a practical workflow: validate inputs, use `-LiteralPath`, handle file-read failures, emit output safely, and return exit codes.
10. Run three safe labs with predictable results, modifying no real user data or other people's processes.

**Prerequisites:** Familiarity with `$name` variables, `|` pipelines, cmdlets, script blocks, argument quoting, environment variables, and native commands. Examples are largely compatible with Windows PowerShell 5.1 and PowerShell 7 on supported platforms; version-specific behavior is noted explicitly.

## 2. Three-Layer Model: Errors, Error Stream, and Control Flow Termination

PowerShell does not follow a rule saying "any command error immediately halts the script." It separates **error classification** from **error handling**:

~~~text
             A command encounters a problem
                          |
                  Classify the error
                 /        |         \
     non-terminating  statement-   script-
           error      terminating  terminating
             |            |             |
       Can emit an     Stops the     Unwinds the
       error record    current       calling
       and continue    statement     context
             |            |             |
             |            +------+------+
             |                   |
       -ErrorAction Stop?     try/catch
           /        \             |
         Yes         No      Matching catch?
          |           |         /        \
          v           v       Yes        No
      Promoted     Script      |          |
      to catch    continues  Handle   Propagate
          |                      |
          +---------> finally <--+
                         |
                      Cleanup
~~~

**Two separate axes:** *An `ErrorRecord` exists* does not mean *control flow transferred to `catch`*. `catch` handles only **terminating errors** raised inside the `try` block or propagated from commands/functions invoked within it.

### 2.1. Non-Terminating Errors: Reported Without Halting the Command/Script

Many cmdlets encounter a failing item, write an `ErrorRecord` to the **error stream**, and continue processing remaining items. For example, reading a nonexistent path:

~~~powershell
& {
    Get-Item -LiteralPath './not-a-real-item-for-lesson-xyz' -ErrorAction Continue
    Write-Output 'script continues'
}
~~~

Typically an error message prints from `Get-Item`, followed by:

~~~text
script continues
~~~

This illustrates a cmdlet **non-terminating error**. It does not jump into `catch` unless promoted.

### 2.2. Statement-Terminating Errors

This kind halts the currently executing statement; PowerShell can still execute the following statement in the same script if no outer handler catches it. It **can be caught by `try/catch`** when thrown inside `try`.

Example using an exception-throwing expression:

~~~powershell
& {
    try {
        [int]::Parse('not-an-integer')
        Write-Output 'not reached in this try'
    }
    catch {
        Write-Output 'caught parse failure'
    }
    Write-Output 'execution continues after catch'
}
~~~

Output:

~~~text
caught parse failure
execution continues after catch
~~~

### 2.3. Script-Terminating Errors

`throw` explicitly requests halting normal control flow and transferring to an appropriate handler:

~~~powershell
& {
    try {
        throw 'required configuration is missing'
        Write-Output 'unreachable'
    }
    catch {
        Write-Output 'error handled'
    }
}
~~~

Output:

~~~text
error handled
~~~

Without a matching handler, a terminating error propagates to the calling scope; in scripts or automation, this can fail the task and affect the exit status. Exact host exit-code reporting depends on how the script was invoked.

### 2.4. Why Do These Three Error Kinds Matter?

| Situation | `ErrorRecord` Emitted? | Command/Script Auto-Halts? | `catch` Runs Automatically? |
|---|---|---|---|
| Cmdlet emits non-terminating error | Usually yes | Not necessarily | No, unless promoted. |
| Cmdlet with `-ErrorAction Stop` hits non-terminating error | Yes | Current execution stops to handle | Yes, if inside `try`. |
| `throw` inside `try` | Yes | Normal flow halts | Yes, if a matching `catch` exists. |
| .NET method throws exception inside `try` | Yes | Current statement/path stops | Yes, if a matching `catch` exists. |
| Native executable returns nonzero exit code | May have no `ErrorRecord`, depending on version/mode | Command already exited and shell continues | Not by default across all versions. |

**Design rule:** Define clearly which errors may be ignored, which must halt, and place the *error contract* directly at each call boundary.

## 3. Syntax and Execution Order of `try`, `catch`, `finally`

General template:

~~~powershell
try {
    # Steps that may raise a terminating error.
}
catch [System.IO.IOException] {
    # Handles IOException (or derived types).
}
catch {
    # Fallback for remaining errors.
}
finally {
    # Cleanup on normal exit from try/catch.
}
~~~

- A `try` block must have **at least one** `catch` or `finally`.
- Multiple typed `catch` blocks are allowed; place **specific** handlers before **general** handlers.
- `finally` is optional; if present, it follows **all `catch` blocks**.
- `catch` handles only errors originating inside its `try` block or propagating from calls within it.
- Once an error is handled and `catch` finishes, normal execution continues **after** the block.

### 3.1. No Error: `finally` Still Runs

~~~powershell
& {
    try {
        Write-Output 'step 1'
    }
    catch {
        Write-Output 'not executed'
    }
    finally {
        Write-Output 'cleanup'
    }
    Write-Output 'after block'
}
~~~

Output:

~~~text
step 1
cleanup
after block
~~~

### 3.2. Error Caught: `finally` Runs After `catch`

~~~powershell
& {
    try {
        Write-Output 'start'
        throw 'demo'
    }
    catch {
        Write-Output 'recover'
    }
    finally {
        Write-Output 'cleanup'
    }
    Write-Output 'done'
}
~~~

Output:

~~~text
start
recover
cleanup
done
~~~

### 3.3. Uncaught Error: `finally` Still Runs Before Propagating

~~~powershell
& {
    try {
        try {
            throw 'inner failure'
        }
        finally {
            Write-Output 'inner cleanup'
        }
    }
    catch {
        Write-Output 'outer handler received the failure'
    }
}
~~~

Output:

~~~text
inner cleanup
outer handler received the failure
~~~

Here the inner `try/finally` has **no `catch`**, so the error propagates to the outer `catch` after inner cleanup. This pattern is ideal when low-level helpers own cleanup while higher layers decide retry, rollback, or exit policy.

## 4. `-ErrorAction Stop`: The Key to Catching Cmdlet Errors

### 4.1. Proper Pattern for a Mandatory Operation

~~~powershell
& {
    try {
        Get-Item -LiteralPath './definitely-missing-demo-2026' -ErrorAction Stop |
            Out-Null
        Write-Output 'item found'
    }
    catch {
        Write-Output 'caught missing item'
    }
}
~~~

Typical output:

~~~text
caught missing item
~~~

`-ErrorAction Stop` tells PowerShell to promote **non-terminating errors from this cmdlet** into terminating errors so `catch` runs.

### 4.2. Comparing With and Without `-ErrorAction Stop`

~~~powershell
& {
    Write-Output '--- without Stop ---'
    try {
        Get-Item -LiteralPath './definitely-missing-demo-2026' -ErrorAction SilentlyContinue |
            Out-Null
        Write-Output 'after Get-Item'
    }
    catch {
        Write-Output 'catch was entered'
    }

    Write-Output '--- with Stop ---'
    try {
        Get-Item -LiteralPath './definitely-missing-demo-2026' -ErrorAction Stop |
            Out-Null
        Write-Output 'unreachable'
    }
    catch {
        Write-Output 'catch was entered'
    }
}
~~~

Output:

~~~text
--- without Stop ---
after Get-Item
--- with Stop ---
catch was entered
~~~

In the first half, `SilentlyContinue` **hides the message** from the non-terminating error without turning failure into success. If the script actually needed that item, suppressing the error feeds bad state downstream.

### 4.3. Why Is `Stop` Called Error Promotion?

PowerShell can wrap a promoted non-terminating error in `System.Management.Automation.ActionPreferenceStopException` when applying `Stop`. Inside `catch`, the `ErrorRecord` may hold that wrapper or expose the original failure via properties like `Exception` and `InnerException`.

Therefore, to inspect the **root cause** of a cmdlet error, do not print only the outer exception type name. Inspect the `ErrorRecord` and exception chain without assuming one rigid wrapper class across all PowerShell versions and providers.

### 4.4. `-ErrorAction` Is a Common Parameter, Not Universal Across Every Error Kind

`-ErrorAction` works on cmdlets and supporting advanced functions. It **does not** automatically:

- Turn nonzero exit codes from all native executables into exceptions in Windows PowerShell 5.1.
- Catch script syntax errors **before the script parses successfully**.
- Replace application transactions, file rollback, or cleanup logic.
- Turn every .NET call into a non-terminating error.

In particular, a statement-terminating error still terminates the statement; `-ErrorAction SilentlyContinue` is never a promise to "ignore all exceptions."

## 5. `$ErrorActionPreference` and Its Scope

### 5.1. Preference Variable Controlling Error Handling

`$ErrorActionPreference` controls **non-terminating errors** when a command does not specify `-ErrorAction` directly. It normally defaults to `Continue`.

| Value | Core Meaning | Risk |
|---|---|---|
| `Continue` | Display error; script can continue. | Downstream steps may assume success. |
| `Stop` | Promote non-terminating errors to terminating errors. | Tolerable errors may abort the whole task. |
| `SilentlyContinue` | Hide display; errors still typically record in `$Error`. | Masks critical failures. |
| `Ignore` | Suppress non-terminating error and omit from `$Error`. | Hard to investigate incidents. |
| `Inquire` | Prompt user before continuing. | Hangs unattended CI waiting for input. |
| `Break` | Enter debugger on error. | Unsuitable for normal automation scripts. |

`Suspend` applies to legacy PowerShell Workflows and is not a portable policy for modern PowerShell.

### 5.2. Limiting a Preference Change to a Child Scope

~~~powershell
& {
    $ErrorActionPreference = 'Stop'

    try {
        Write-Error 'simulated operation failure'
        Write-Output 'not reached'
    }
    catch {
        Write-Output 'caught under local Stop preference'
    }
}
~~~

Output:

~~~text
caught under local Stop preference
~~~

`& { ... }` creates its own scope, so assigning the preference there does not alter the parent terminal's preference. Modules, runspaces, and hosts follow separate scoping rules; never assume a variable in your session governs the whole system.

### 5.3. Prefer `-ErrorAction Stop` on Mandatory Steps

~~~powershell
try {
    $item = Get-Item -LiteralPath $path -ErrorAction Stop
}
catch {
    # Recover or report error specifically for reading the item.
}
~~~

This explicitly marks **reading the item as mandatory**. Never put `$ErrorActionPreference = 'Stop'` into a shared profile just to patch one script.

### 5.4. Passing `-ErrorAction` to a Function Differs from Setting the Variable Everywhere

`-ErrorAction` is a common parameter on cmdlets/advanced functions, not a simple replacement for `$ErrorActionPreference` across every inner command in every module. In multi-step functions, guard **critical steps individually** or set policy explicitly within the function's scope.

### 5.5. Never Use `SilentlyContinue` as a Global Error Policy

~~~powershell
# Wrong pattern when errors invalidate the result:
# $ErrorActionPreference = 'SilentlyContinue'
# Invoke-ImportantTask
# Write-Output 'SUCCESS'
~~~

If an important step emits a non-terminating error, `SUCCESS` can still print despite failure. Classify error conditions, verify results, and report meaningful status.

### 5.6. Caution: Preferences Can Even Affect `throw`

Microsoft error-handling docs note that `$ErrorActionPreference` set to `SilentlyContinue` or `Ignore` can **suppress** certain script-terminating errors raised by `throw`. This differs from `-ErrorAction` on a single cmdlet. When a script relies on `throw` to halt execution, never let global suppression preferences mask it untested.

## 6. `Write-Error`, `throw`, and `Write-Warning`

### 6.1. `Write-Error` Is Normally Non-Terminating

~~~powershell
& {
    Write-Error 'cannot parse item 2' -ErrorAction SilentlyContinue
    Write-Output 'item 3 can still be processed'
}
~~~

Output:

~~~text
item 3 can still be processed
~~~

When processing independent items, this may be intentional: one bad item fails while others proceed. The controller should collect errors to report an accurate aggregate status.

### 6.2. `Write-Error` with `Stop` Becomes Catchable

~~~powershell
& {
    try {
        Write-Error 'validation failed' -ErrorAction Stop
        Write-Output 'unreachable'
    }
    catch {
        Write-Output 'caught validation failure'
    }
}
~~~

Output:

~~~text
caught validation failure
~~~

### 6.3. `throw` for Unrecoverable Conditions

~~~powershell
& {
    function Assert-PositiveCount {
        param([int]$Count)

        if ($Count -le 0) {
            throw [System.ArgumentOutOfRangeException]::new(
                'Count', $Count, 'Count must be greater than zero'
            )
        }
        return $Count
    }

    try {
        Assert-PositiveCount -Count 0
    }
    catch [System.ArgumentOutOfRangeException] {
        Write-Output 'invalid count was rejected'
    }
}
~~~

Output:

~~~text
invalid count was rejected
~~~

When invalid input makes a **correct outcome impossible**, `throw` expresses intent far more cleanly than logging an error and continuing.

### 6.4. `Write-Warning` Is Not an `ErrorRecord`

~~~powershell
Write-Warning 'optional metadata is missing'
Write-Output 'continuing with documented default'
~~~

`Write-Warning` writes to the warning stream governed by `$WarningPreference` and does not raise a terminating error for `catch`.

### 6.5. Choosing the Mechanism by Function Contract

| Scenario | Appropriate Mechanism |
|---|---|
| One item failed; remaining items can proceed | `Write-Error` or `$PSCmdlet.WriteError()`. |
| Cannot produce a valid outcome for the task | `throw` or appropriate terminating error. |
| Safe documented fallback exists | `Write-Warning` then apply explicit default. |
| Diagnostic details only | `Write-Verbose`, `Write-Information`. |
| Low-level layer owns cleanup only | `finally` and let the error propagate upward. |

**Avoid:** `catch { Write-Host 'failed' }` and moving on as if complete when callers must know about failures. Swallowed errors make CI report false greens.

## 7. `$_` Inside `catch` and `ErrorRecord` Structure

### 7.1. `ErrorRecord` Is Not Just a Message String

~~~powershell
& {
    try {
        throw [System.InvalidOperationException]::new('demo failure')
    }
    catch {
        $record = $_
        Write-Output ('type={0}' -f $record.Exception.GetType().Name)
        Write-Output ('message={0}' -f $record.Exception.Message)
    }
}
~~~

Typical output:

~~~text
type=InvalidOperationException
message=demo failure
~~~

Inside `catch`, `$_` (or `$PSItem`) refers to the `ErrorRecord` being handled. Read `$_.Exception.Message` rather than converting the whole `ErrorRecord` to a string.

### 7.2. Commonly Used Properties

| Property | Meaning | Notes |
|---|---|---|
| `$_.Exception` | Underlying exception. | May be a wrapper rather than root cause. |
| `$_.Exception.Message` | Exception message. | May contain sensitive paths/inputs. |
| `$_.Exception.InnerException` | Wrapped inner exception if any. | Can be null. |
| `$_.FullyQualifiedErrorId` | Command/provider-supplied ID. | Not always stable across versions. |
| `$_.CategoryInfo` | Error category, e.g., `ObjectNotFound`. | Useful for grouping logs. |
| `$_.InvocationInfo` | Command/location metadata when available. | May reveal paths/arguments. |
| `$_.ScriptStackTrace` | Script call stack when available. | Primarily for debugging. |
| `$_.TargetObject` | Affected item if provided. | May be null. |

### 7.3. Checking Inner Causes When Wrapped

~~~powershell
try {
    [int]::Parse('not-an-integer') | Out-Null
}
catch {
    $outer = $_.Exception
    Write-Output ('outer type={0}' -f $outer.GetType().Name)

    if ($null -ne $outer.InnerException) {
        Write-Output ('inner type={0}' -f $outer.InnerException.GetType().Name)
    }
}
~~~

Exact exception types depend on PowerShell/.NET. Never assume every parse error exposes `FormatException` at the **outer** layer; PowerShell may wrap .NET method exceptions inside another class.

### 7.4. `$Error` Is History, Not the Current Command's Status

`$Error` holds recent error records in the session. `$Error[0]` is usually the newest error, which might belong to an earlier command if the latest command emitted none.

~~~powershell
# Never evaluate a command solely by historical error count:
# Invoke-Operation
# if ($Error.Count -gt 0) { throw 'operation failed' }
~~~

To check whether a specific command failed, use `-ErrorAction Stop` with `try/catch`, or a scoped `-ErrorVariable`.

### 7.5. `-ErrorVariable` Collects a Command's Non-Terminating Errors

~~~powershell
& {
    $operationErrors = @()

    Get-Item -LiteralPath './missing-lesson-demo-xyzz' -ErrorAction SilentlyContinue -ErrorVariable operationErrors | Out-Null

    Write-Output ('captured={0}' -f $operationErrors.Count)
}
~~~

Typical output:

~~~text
captured=1
~~~

This cleanly records tolerable errors during batch work. When an item is mandatory, use `-ErrorAction Stop` so missing data never silently flows downstream.

### 7.6. Never Dump Full `ErrorRecord`s into Shared Logs

`InvocationInfo`, exception messages, and stack traces can expose private paths or sensitive values. In production logs, write **error ID, category, exception type, operation, and sanitized message** rather than dumping `$_ | Format-List * -Force`.

## 8. Typed `catch` Blocks and Intentional Error Classification

### 8.1. Example Raising Distinct Exception Types

~~~powershell
& {
    function Invoke-DemoFailure {
        param([ValidateSet('io', 'argument', 'other')][string]$Kind)

        switch ($Kind) {
            'io'       { throw [System.IO.IOException]::new('read failed') }
            'argument' { throw [System.ArgumentException]::new('bad input') }
            'other'    { throw [System.InvalidOperationException]::new('other') }
        }
    }

    foreach ($kind in @('io', 'argument', 'other')) {
        try {
            Invoke-DemoFailure -Kind $kind
        }
        catch [System.IO.IOException] {
            Write-Output 'handled: io'
        }
        catch [System.ArgumentException] {
            Write-Output 'handled: argument'
        }
        catch {
            Write-Output 'handled: fallback'
        }
    }
}
~~~

Output:

~~~text
handled: io
handled: argument
handled: fallback
~~~

`catch [Type]` matches that exception type or its subclasses; untyped `catch {}` acts as fallback. Place **more specific** handlers before broader ones.

### 8.2. Grouping Multiple Exception Types in One `catch`

~~~powershell
try {
    # Actual operation goes here.
}
catch [System.IO.IOException], [System.UnauthorizedAccessException] {
    Write-Warning 'resource cannot be accessed'
}
catch {
    throw
}
~~~

This is a structural pattern. When a cmdlet emits non-terminating errors, promote them at the call site before expecting typed `catch` blocks to match.

### 8.3. Watch for PowerShell Wrapper Exceptions

PowerShell can wrap .NET or cmdlet exceptions inside `MethodInvocationException` or `ActionPreferenceStopException`. An outer typed `catch` may not match the underlying cause directly.

Best practices:

1. Log `$_.Exception.GetType().FullName` when debugging.
2. Check `InnerException` when present.
3. Classify based on stable API contracts and error IDs.
4. Keep a fallback `catch {}` to log concisely and rethrow when unrecoverable.

Never catch everything assuming every error is bad input. Permissions, corrupt files, timeouts, and code bugs require distinct strategies.

### 8.4. Which Exceptions Can Be Recovered From?

| Scenario | Appropriate Response |
|---|---|
| Optional file missing | Use **documented** default, log warning if needed. |
| Mandatory file missing | Report error and halt dependent steps. |
| Permission denied | Halt or request valid privileges; never silently ignore. |
| Mandatory JSON fails schema | Halt and report invalid field. |
| Network timeout on idempotent op | Bounded retry with backoff per contract. |
| External API received request, outcome unknown | Never retry blindly; use idempotency or status query. |

## 9. Rethrowing and Preserving Error Context

### 9.1. Rethrowing the Current Error

~~~powershell
& {
    function Invoke-LowerLayer {
        try {
            throw [System.IO.IOException]::new('simulated read failure')
        }
        catch {
            Write-Verbose 'lower layer cannot recover' -Verbose
            throw
        }
    }

    try {
        Invoke-LowerLayer
    }
    catch {
        Write-Output 'upper layer received the failure'
    }
}
~~~

Output includes the verbose line and:

~~~text
upper layer received the failure
~~~

Bare `throw` **with no argument inside `catch`** rethrows the current error, preserving original context better than throwing a new string unnecessarily.

### 9.2. Swallowing Errors Is a Business Decision, Not a Default

~~~powershell
# Risky pattern; do not use for mandatory steps:
# try {
#     Invoke-RequiredOperation
# }
# catch {
#     Write-Output 'operation failed'
# }
# Write-Output 'all done'
~~~

If callers must know a mandatory step failed, printing `'operation failed'` and continuing tricks CI into reporting success. Unless you genuinely recover, `throw` or propagate failure explicitly.

### 9.3. Wrapping Errors with Business Context

An orchestrator may want to report "cannot load configuration for task X" while preserving the original exception as `InnerException`:

~~~powershell
& {
    try {
        try {
            throw [System.IO.IOException]::new('low-level demo')
        }
        catch {
            $cause = $_.Exception
            throw [System.InvalidOperationException]::new(
                'Cannot load required demo configuration',
                $cause
            )
        }
    }
    catch {
        Write-Output ('wrapped={0}' -f $_.Exception.GetType().Name)
        Write-Output ('cause-present={0}' -f
            ($null -ne $_.Exception.InnerException))
    }
}
~~~

In real applications, exception messages may contain tokens, URLs with credentials, or private paths. Put only safe context into logs and never expose raw internal exceptions to end users.

## 10. `finally` for Deterministic Resource Lifecycle Management

### 10.1. `finally` Runs on Both Success and Failure Paths

~~~powershell
& {
    foreach ($scenario in @('success', 'failure')) {
        $resourceOpen = $false

        try {
            $resourceOpen = $true
            Write-Output ("start: {0}" -f $scenario)
            if ($scenario -eq 'failure') {
                throw 'simulated failure'
            }
            Write-Output 'work completed'
        }
        catch {
            Write-Output 'error handled'
        }
        finally {
            if ($resourceOpen) {
                Write-Output 'resource closed'
            }
        }
    }
}
~~~

Output:

~~~text
start: success
work completed
resource closed
start: failure
error handled
resource closed
~~~

Tracking `$resourceOpen` prevents trying to close a resource that **never opened successfully**.

### 10.2. Calling `Dispose()` on `IDisposable` Objects

~~~powershell
& {
    $stream = $null
    try {
        $stream = [System.IO.MemoryStream]::new()
        $stream.WriteByte(65)
        Write-Output ('stream length={0}' -f $stream.Length)
    }
    finally {
        if ($null -ne $stream) {
            $stream.Dispose()
        }
    }
}
~~~

Output:

~~~text
stream length=1
~~~

`MemoryStream` lives in memory, so this lab writes no files. For `FileStream` or real database connections, `Dispose()` belongs in cleanup even when mid-operation code throws.

### 10.3. `return` Inside `try` Still Executes `finally`

~~~powershell
& {
    $trace = [System.Collections.Generic.List[string]]::new()

    function Get-DemoResult {
        try {
            $trace.Add('try')
            return 'result'
        }
        finally {
            $trace.Add('finally')
        }
    }

    $value = Get-DemoResult
    $trace
    Write-Output ('value={0}' -f $value)
}
~~~

Typical display order:

~~~text
try
finally
value=result
~~~

Recording into a list proves `finally` executed before the function finished, without relying on pipeline display ordering when `return` emits output. Key point: **`finally` executes when leaving `try` along normal control flow exits**.

### 10.4. `finally` Can Fail Too

If `Dispose()` or file cleanup throws, the cleanup exception can mask or displace the original business error. To preserve both:

- Capture the original `ErrorRecord` if available.
- Wrap cleanup inside `finally` with its own `try/catch`.
- Report cleanup errors to an appropriate channel.
- Never silently treat a transaction as safe simply because cleanup ran.

**Avoid:** unnecessary `return` or `throw` statements inside `finally` that discard original error context.

## 11. Limits of `finally` When Scripts Are Interrupted

### 11.1. What Is Guaranteed in PowerShell's Lifecycle?

Per PowerShell documentation, `finally` runs upon exiting `try`, including when:

- No error occurred.
- An error was handled by `catch`.
- An unhandled error propagates to the caller.
- Control exits via `return` or `exit` per PowerShell unwind rules.
- The user presses Ctrl+C to **stop a pipeline**; in many cases the engine still runs `finally` before completing termination.

**Important caveat:** On Ctrl+C, PowerShell may halt **pipeline output rendering**. Thus `Write-Output 'cleanup done'` inside `finally` might **not appear** even though the cleanup code actually executed. Never rely on missing console output to prove `finally` was skipped.

### 11.2. When Can `finally` Not Save You?

You cannot count on `finally` running if:

1. The process is forcibly killed via `TerminateProcess` / `Stop-Process` on Windows or `SIGKILL` on Unix.
2. Power loss, kernel panic, disk failure, or abrupt runtime destruction occurs.
3. The script **failed to parse** before `try/finally` ever began executing.
4. The host or process is terminated without allowing the engine to unwind.

Therefore, design **crash recovery**: mark temp files as incomplete, use commit/rollback transactions, keep operations idempotent, and supervise workers.

### 11.3. Never Press Ctrl+C in a Lab to "Prove" `finally`

Labs in this lesson use simulated `throw`s and in-memory resources for deterministic repeatability. Ctrl+C behavior varies across hosts, terminals, SSH, and CI; in real projects, test cleanup via timeout harnesses and independent resource state checks rather than console messages.

### 11.4. `finally` Is Not a Distributed Transaction

~~~text
try -> send request to external service
    -> connection drops, exception raised
finally -> close local connection

The external service may already have accepted the request!
~~~

`finally` cleans up **resources you own locally**; it cannot roll back state already committed on a remote system. When retries risk duplicates, use idempotency keys or status queries.

## 12. Error Stream, Output Stream, and Pipelines

### 12.1. PowerShell Passes Objects, Not Just Text Lines

PowerShell defines logical streams: Success (1), Error (2), Warning (3), Verbose (4), Debug (5), and Information (6) in modern versions. `Write-Error` emits an `ErrorRecord` to the error stream; `Write-Output` sends objects into the success pipeline.

| Stream | Example | Purpose |
|---|---|---|
| 1 — Success | `Write-Output` | Results for downstream commands. |
| 2 — Error | `Write-Error` | `ErrorRecord` items and error handling. |
| 3 — Warning | `Write-Warning` | Non-terminating warnings. |
| 4 — Verbose | `Write-Verbose` | Optional diagnostic details. |
| 5 — Debug | `Write-Debug` | Debug traces when enabled. |
| 6 — Information | `Write-Information` | Non-result operational updates. |

`Write-Host` routes through host/information display mechanisms in modern PowerShell; never use it to return objects to a data pipeline.

### 12.2. Do Not Mix the Error Stream into Data Pipelines When Schemas Matter

~~~powershell
# Sample showing stream redirection syntax only:
# Get-Item './missing-path' 2>&1
~~~

`2>&1` routes `ErrorRecord` items into the success stream. While handy for combined logs, downstream stages expecting only strings or file objects will break if `ErrorRecord` items enter the data stream.

### 12.3. Hiding Errors Does Not Mean Success

~~~powershell
& {
    $items = Get-Item -LiteralPath './missing-demo-path-xyz' -ErrorAction SilentlyContinue
    Write-Output ('item count={0}' -f @($items).Count)
}
~~~

Output:

~~~text
item count=0
~~~

This only reports "zero items returned," not that the file was optional. For mandatory configs, use `-ErrorAction Stop`, catch, and report failure properly.

### 12.4. `ErrorRecord` Is Not Always Equivalent to Native Stderr

A native executable can:

- Write text to **stderr** while exiting `0` (many tools write progress to stderr).
- Return a nonzero exit code while printing only to stdout.
- Format warnings and errors under its own conventions.

Therefore, never treat "stderr had text" as sufficient grounds to catch a PowerShell terminating error. Check **exit codes and the tool's contract**.

## 13. Native Executables: `$LASTEXITCODE`, `$?`, and Return Codes

### 13.1. Native Commands Do Not Always Raise Terminating Errors

Example running a child PowerShell as a **native program** returning exit code 7:

~~~powershell
& {
    $executable = (Get-Process -Id $PID).Path
    if ([string]::IsNullOrEmpty($executable)) {
        throw 'Cannot determine executable path for demo'
    }

    & $executable -NoProfile -NonInteractive -Command 'exit 7'
    $code = $LASTEXITCODE
    Write-Output ('native exit code={0}' -f $code)
}
~~~

Typical output in supporting environments:

~~~text
native exit code=7
~~~

**Note:** Some hosts or OSes restrict reading `(Get-Process -Id $PID).Path`; in such environments, use an explicitly verified path to `pwsh.exe` or `powershell.exe`. Never guess system executable paths.

### 13.2. `$LASTEXITCODE` Tracks Native Processes

After a native program completes, `$LASTEXITCODE` holds its exit code per PowerShell rules. Capture it **immediately after the native call** before another native command overwrites it.

~~~powershell
# Real-script pattern:
# & $program @arguments
# $code = $LASTEXITCODE
# if ($code -ne 0) { throw "Native command failed: $code" }
~~~

Each executable's contract matters: some tools return `1` or other codes for **non-fatal outcomes** (e.g., search found no matches, or warnings). Never throw unconditionally on every nonzero code if the tool defines informational codes.

### 13.3. `$?` Is a Boolean Status of the Most Recent Command

`$?` indicates Boolean success/failure under PowerShell rules, **not a numeric exit code** like `$?` in Bash.

~~~powershell
Write-Output 'ok' | Out-Null
Write-Output ('last command success={0}' -f $?)
~~~

Output:

~~~text
last command success=True
~~~

Remember subsequent commands overwrite `$?`, so read it right after the target command. Subexpression and grouping preservation of `$?` also evolved between Windows PowerShell 5.1 and PowerShell 7.

### 13.4. The `$PSNativeCommandUseErrorActionPreference` Option

In PowerShell 7 versions supporting `$PSNativeCommandUseErrorActionPreference`, setting it to `$true` causes nonzero native exits to emit errors governed by `$ErrorActionPreference`.

~~~powershell
& {
    if (Test-Path Variable:PSNativeCommandUseErrorActionPreference) {
        $PSNativeCommandUseErrorActionPreference = $true
        $ErrorActionPreference = 'Stop'

        try {
            # Intentional example: when the native app exits nonzero,
            # this mode can promote it to a terminating error.
            # & $program @arguments
        }
        catch {
            Write-Warning 'Native command failed'
        }
    }
}
~~~

If the variable does not exist or the feature is unsupported in your runtime, never assume it works in Windows PowerShell 5.1. Checking `$LASTEXITCODE` per tool contract remains the most portable approach.

### 13.5. Why Not Enable Native Error Preference Globally Everywhere?

Some executables assign special meaning to nonzero codes—for example, a copy or diff utility reporting "differences detected" rather than "failure." Narrow or disable native error promotion **in a tight scope** for tools with custom exit-code tables and inspect `$LASTEXITCODE` directly.

### 13.6. Never Mix Tool Exit Codes with Cmdlet Errors

| Task | Check Mechanism |
|---|---|
| `Get-Item` emits non-terminating error | `-ErrorAction Stop` and `catch`. |
| `throw` from a function | `catch` or propagate to caller. |
| Native executable exits `7` | `$LASTEXITCODE`. |
| Last PowerShell command succeeded | `$?`, read immediately and know version caveats. |
| Script run in CI via `pwsh -File` | PowerShell process exit status and script/host contract. |

In CI, a script can call `Write-Error` yet exit normally with code 0 unless promoted to a terminating error or exiting nonzero explicitly. That is why **error handling** and **exit status contracts** belong together.

## 14. Advanced Functions: `WriteError` and `ThrowTerminatingError`

### 14.1. Why Do Advanced Functions Have Dedicated APIs?

Inside functions with `[CmdletBinding()]`, `$PSCmdlet` provides cmdlet-model error APIs:

- `$PSCmdlet.WriteError($errorRecord)`: emits a non-terminating error; callers choose `-ErrorAction`.
- `$PSCmdlet.ThrowTerminatingError($errorRecord)`: raises a **statement-terminating error** when the function cannot proceed. Its scope/engine behavior differs from `throw`.
- `throw`: typically used for script-terminating errors unwinding the call stack unless caught.

This distinction matters in reusable tools: let callers decide whether a single-item error should halt the entire workflow.

### 14.2. Creating an `ErrorRecord` with `ErrorCategory` and Error ID

~~~powershell
function Test-LessonInput {
    [CmdletBinding()]
    param([string]$Name)

    if ([string]::IsNullOrWhiteSpace($Name)) {
        $exception = [System.ArgumentException]::new('Name cannot be empty')
        $record = [System.Management.Automation.ErrorRecord]::new(
            $exception,
            'NameMissing',
            [System.Management.Automation.ErrorCategory]::InvalidArgument,
            $Name
        )
        $PSCmdlet.WriteError($record)
        return
    }

    Write-Output ('accepted: {0}' -f $Name)
}

& {
    Test-LessonInput -Name '' -ErrorAction SilentlyContinue
    Test-LessonInput -Name 'demo'
}
~~~

Output displayed:

~~~text
accepted: demo
~~~

The first call raised a non-terminating error hidden by `SilentlyContinue`; the second succeeded. **Never** repeat this suppression in production if missing items are mandatory.

### 14.3. `ThrowTerminatingError` with a Custom `ErrorRecord`

~~~powershell
function Assert-LessonArgument {
    [CmdletBinding()]
    param([string]$Name)

    if ([string]::IsNullOrWhiteSpace($Name)) {
        $record = [System.Management.Automation.ErrorRecord]::new(
            [System.ArgumentException]::new('Name must not be blank'),
            'MissingRequiredName',
            [System.Management.Automation.ErrorCategory]::InvalidArgument,
            $Name
        )
        $PSCmdlet.ThrowTerminatingError($record)
    }

    Write-Output ('valid: {0}' -f $Name)
}

& {
    try {
        Assert-LessonArgument -Name '' -ErrorAction Stop
    }
    catch {
        Write-Output ('handled category={0}' -f $_.CategoryInfo.Category)
    }
}
~~~

Output:

~~~text
handled category=InvalidArgument
~~~

`ThrowTerminatingError` differs from a plain `Write-Error`. Microsoft docs describe differences between `-ErrorAction` and `$ErrorActionPreference` for statement-terminating errors; never rely on unverified suppression behavior.

### 14.4. When to Use `throw` vs. `ThrowTerminatingError`?

| Code Kind | Recommendation |
|---|---|
| Orchestrator script where every step must succeed | `throw` when critical preconditions fail. |
| Advanced function processing pipeline items | `$PSCmdlet.WriteError()` for skippable item errors. |
| Advanced function unable to continue current invocation | `$PSCmdlet.ThrowTerminatingError()` to supply structured ID/category. |
| Caller-driven policy | Emit proper error types so callers apply `-ErrorAction Stop` and catch at boundaries. |

Do not turn **every** error into a terminating error in functions processing hundreds of independent items; conversely, never return fake results when mandatory data failed.

## 15. Practical Workflow: Reading a Mandatory Config File

### 15.1. Goal and Flow

Suppose a script must read a JSON configuration file, parse it, and return it. Reasonable flow:

~~~text
Path passed by caller
        |
        v
Verify path is non-empty
        |
        v
Get-Content -LiteralPath -Raw -ErrorAction Stop
        |
        v
ConvertFrom-Json -ErrorAction Stop
        |
        v
Validate schema / required fields
        |
    Succeeded? ---- No --> terminating error
        |
       Yes
        |
        v
Return config object
        |
        v
Caller continues task
~~~

### 15.2. Sample JSON Reader Function

~~~powershell
function Read-RequiredJsonConfig {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$Path
    )

    if ([string]::IsNullOrWhiteSpace($Path)) {
        throw [System.ArgumentException]::new('Config path is empty')
    }

    try {
        $json = Get-Content -LiteralPath $Path -Raw -ErrorAction Stop
        $config = ConvertFrom-Json -InputObject $json -ErrorAction Stop

        if ($null -eq $config) {
            throw [System.InvalidDataException]::new('Config parsed as null')
        }

        return $config
    }
    catch {
        # Do not alter data or swallow error; caller keeps original context.
        throw
    }
}
~~~

**Note:** Also validate required fields per application schema. Valid JSON syntax alone does not prove valid config; `{}` is valid JSON yet may lack every required key.

### 15.3. Calling the Function Inside `try`

~~~powershell
& {
    $path = './lesson-config-not-present-demo-2026.json'

    try {
        $config = Read-RequiredJsonConfig -Path $path
        Write-Output 'config loaded'
    }
    catch {
        Write-Warning ('config could not be loaded: {0}' -f
            $_.Exception.GetType().Name)
    }
}
~~~

This tests a **nonexistent file** to observe `catch` without creating, deleting, or editing real files. If such a file happened to exist, behavior would change—so dedicated labs below avoid touching files altogether.

### 15.4. Why `-LiteralPath`?

`-LiteralPath` instructs the cmdlet to treat the path literally **without wildcard expansion**, preventing `[`, `]`, or `*` in filenames from acting as patterns. Still validate permissions, allowed directories, and path traversal if input comes from untrusted sources.

### 15.5. When Is `finally` Needed in File Reading?

`Get-Content` closes its file handle automatically when finished, so the snippet above needs no manual `FileStream` cleanup. When you open a `FileStream`, network connection, or temp file directly, use `finally`:

~~~powershell
& {
    $stream = $null
    try {
        $stream = [System.IO.MemoryStream]::new()
        $stream.WriteByte(42)
        Write-Output 'processing completed'
    }
    finally {
        if ($null -ne $stream) {
            $stream.Dispose()
        }
    }
}
~~~

This uses **in-memory** resources safely for labs. For real files, write only inside authorized workspaces with overwrite protection.

## 16. Testing Error Contracts: Look Beyond Red Console Text

### 16.1. Three Things to Measure

For any function or cmdlet that can fail, verify:

1. **Flow:** Did execution enter `catch`? Was code after the failure skipped?
2. **Data:** Was a valid object returned, or `$null` / empty collection?
3. **Status:** Did the caller/CI receive the expected exception or exit code without a handler swallowing it?

~~~powershell
& {
    $caught = $false
    $continuedInsideTry = $false

    try {
        Write-Error 'demo' -ErrorAction Stop
        $continuedInsideTry = $true
    }
    catch {
        $caught = $true
    }

    Write-Output ('caught={0}' -f $caught)
    Write-Output ('continued-inside-try={0}' -f $continuedInsideTry)
}
~~~

Output:

~~~text
caught=True
continued-inside-try=False
~~~

This test asserts **control-flow behavior**, independent of host text colors or localized wording.

### 16.2. Never Trust Exit 0 If `catch` Swallows Errors

~~~powershell
# Risky pattern; do not use in real jobs:
# try {
#     Invoke-MandatoryDeployment -ErrorAction Stop
# }
# catch {
#     Write-Warning 'deployment failed'
# }
# # Script reaches the end and the host treats it as success.
~~~

If deployment fails, the handler must report failure or rethrow unless genuine recovery occurred.

### 16.3. `-File`, `-Command`, and Hosts Have Distinct Exit-Status Rules

`pwsh -File`, `powershell.exe -File`, and `pwsh -Command` follow different exit-status rules depending on invocation mode and version. `exit N`, unhandled terminating errors, and normal completion report different statuses to callers.

For reliable CI, promote mandatory failures to terminating errors, catch only when recovering, check native exit codes, and test invoking the script from a **fresh PowerShell process** matching your CI runner.

### 16.4. Never Write Tests Coupled to English Error Messages

Exception messages can be localized or change across PowerShell/.NET updates. Assert on exception type, error ID, category, and postconditions when contracted rather than matching full English prose strings.

## 17. Lab 1: Non-Terminating vs. Terminating Errors

**Goal:** Verify when `catch` executes. This lab uses only simulated `Write-Error` calls in PowerShell without reading or deleting system files.

### 17.1. Run the Block

~~~powershell
& {
    function Invoke-DemoCommand {
        param([ValidateSet('continue', 'stop', 'throw')][string]$Mode)

        Write-Output ('begin={0}' -f $Mode)

        try {
            switch ($Mode) {
                'continue' {
                    Write-Error 'demo non-terminating' -ErrorAction SilentlyContinue
                }
                'stop' {
                    Write-Error 'demo escalated' -ErrorAction Stop
                }
                'throw' {
                    throw 'demo script-terminating'
                }
            }
            Write-Output 'inside-try: after error'
        }
        catch {
            Write-Output 'catch: entered'
        }
        finally {
            Write-Output 'finally: entered'
        }

        Write-Output ('after-block={0}' -f $Mode)
    }

    # Keep preference normal inside lab, independent of any
    # SilentlyContinue/Ignore left in the parent terminal.
    $ErrorActionPreference = 'Continue'

    Invoke-DemoCommand -Mode continue
    Invoke-DemoCommand -Mode stop
    Invoke-DemoCommand -Mode throw
}
~~~

### 17.2. Expected Output

~~~text
begin=continue
inside-try: after error
finally: entered
after-block=continue
begin=stop
catch: entered
finally: entered
after-block=stop
begin=throw
catch: entered
finally: entered
after-block=throw
~~~

### 17.3. Explanation

- Under `continue`, `Write-Error -ErrorAction SilentlyContinue` is **non-terminating**, so `catch` does not run.
- Under `stop`, `-ErrorAction Stop` promotes it to a terminating error; remaining lines in `try` are skipped.
- Under `throw`, the error transfers directly to the matching handler.
- `finally` runs in all three cases; statements after the block run because the error was handled or intentionally ignored.

### 17.4. Exercises

1. Remove `-ErrorAction SilentlyContinue` from the first branch. Does `catch` run under default `Continue`? **No**, though the error displays.
2. Replace the `stop` branch with `Write-Warning`. Does `catch` run? **No**.
3. Remove `catch` and keep only `finally`. With `throw`, where does the error go? **Propagates to caller after cleanup**.
4. Inside a child scope, set `$ErrorActionPreference='Stop'` before `Write-Error` without `-ErrorAction`. Does `catch` run? **Yes**.
5. Add a flag assignment right after `Write-Error -ErrorAction Stop`. Does it get assigned? **No**, `try` execution was halted.

**Passing criterion:** Correctly predict when `catch` runs without relying on error message colors.

## 18. Lab 2: In-Memory Resource Cleanup

**Goal:** Demonstrate `Dispose` running inside `finally` on both success and failure without writing files or opening real connections.

### 18.1. Run the Code

~~~powershell
& {
    function Invoke-MemoryOperation {
        param([bool]$ShouldFail)

        $stream = $null
        $disposed = $false

        try {
            $stream = [System.IO.MemoryStream]::new()
            $stream.WriteByte(65)

            if ($ShouldFail) {
                throw [System.InvalidOperationException]::new('demo failure')
            }
            Write-Output 'operation=success'
        }
        catch {
            Write-Output 'operation=failed-handled'
        }
        finally {
            if ($null -ne $stream) {
                $stream.Dispose()
                $disposed = $true
            }
            Write-Output ('disposed={0}' -f $disposed)
        }
    }

    Invoke-MemoryOperation -ShouldFail:$false
    Invoke-MemoryOperation -ShouldFail:$true
}
~~~

### 18.2. Expected Output

~~~text
operation=success
disposed=True
operation=failed-handled
disposed=True
~~~

### 18.3. Analysis

`MemoryStream` creates no disk files. `finally` verifies the resource was constructed before calling `Dispose`. For real connections or files, this pattern prevents resource leaks on error paths **where the engine gets to unwind**, though it cannot protect against forced kills or crashes.

### 18.4. Try Modifying It

1. Raise an error **before** creating `MemoryStream`. Why does `$null -ne $stream` matter?
2. Remove the inner `catch` while adding an outer `try/catch`. Does cleanup still happen? **Yes**, before the error propagates to the outer handler.
3. What happens if `Dispose` itself throws? **The cleanup error can mask the original failure**; design to preserve both.
4. If swapping in real files or sockets, can you use arbitrary paths or endpoints? **No**, only authorized lab environments.

## 19. Lab 3: Native Command Exit Codes and `catch`

**Goal:** Observe a native executable **intentionally exiting with code 7**, distinguishing `$LASTEXITCODE` from `try/catch`. The lab touches no files, system variables, or unrelated processes.

### 19.1. Run on Windows PowerShell or PowerShell 7

~~~powershell
& {
    # On PS versions supporting this variable, disable it in lab scope
    # to illustrate traditional native exit-code handling.
    if (Test-Path Variable:PSNativeCommandUseErrorActionPreference) {
        $PSNativeCommandUseErrorActionPreference = $false
    }

    $isWindowsPlatform =
        ([Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT)

    if ($isWindowsPlatform) {
        & cmd.exe /D /C 'exit /B 7'
    }
    else {
        & sh -c 'exit 7'
    }

    $code = $LASTEXITCODE
    Write-Output ('native-exit={0}' -f $code)

    try {
        if ($code -ne 0) {
            throw ('native command failed: {0}' -f $code)
        }
        Write-Output 'native command succeeded'
    }
    catch {
        Write-Output 'caught because the script explicitly threw'
    }
}
~~~

### 19.2. Expected Output

~~~text
native-exit=7
caught because the script explicitly threw
~~~

### 19.3. Why Must `$LASTEXITCODE` Be Checked?

The native `cmd.exe` or `sh` process exits with `7`. Under traditional error handling, PowerShell does not turn that exit code into an exception for `catch`. Checking `if ($code -ne 0) { throw ... }` establishes an explicit error contract.

**Caution:** On PowerShell releases supporting `$PSNativeCommandUseErrorActionPreference`, if enabled alongside `Stop`, a nonzero native exit can turn into a terminating error **before** reaching the `$LASTEXITCODE` read. This lab disables it inside the child scope to observe traditional behavior.

### 19.4. Practice Questions

1. Change `7` to `0`. Does `throw` execute? **No**.
2. Remove `if ($code -ne 0)`. Under traditional handling, does `catch` run automatically on exit `7`? **No**.
3. Why must `$code = $LASTEXITCODE` be saved immediately after the native command? **Another native command can overwrite it**.
4. If a tool defines code `1` as "no matches found" rather than a fatal error, should you throw unconditionally on every nonzero code? **No**; follow the tool's exit-code contract.

### 19.5. Environment Limits

This example assumes `cmd.exe` on Windows or `sh` on Unix-like systems. In restricted containers lacking those shells, skip this lab rather than substituting arbitrary executables. It spawns only a **short-lived child process that exits immediately**, touching no other processes.

## 20. Error Policies to Decide Before Writing a Script

### 20.1. One Item Failing in a Pipeline

When processing hundreds of items, decide whether to **halt everything** or continue with valid items. Never infer from 99 processed items that the entire job succeeded.

~~~powershell
& {
    $failures = [System.Collections.Generic.List[string]]::new()

    foreach ($item in @('valid', 'invalid', 'valid-again')) {
        try {
            if ($item -eq 'invalid') {
                throw 'invalid demo item'
            }
            Write-Output ('processed={0}' -f $item)
        }
        catch {
            $failures.Add($item)
        }
    }

    Write-Output ('failed-count={0}' -f $failures.Count)
}
~~~

Output:

~~~text
processed=valid
processed=valid-again
failed-count=1
~~~

Callers must know this represents **partial success**. If completeness is required, any failed item must cause the overall job to fail nonzero.

### 20.2. Retries Must Be Bounded and Idempotent

Retry only failures known to be transient. Never retry uploads, payments, or writes blindly without knowing whether the server accepted the previous attempt. Enforce timeouts, max attempts, backoff, and idempotency keys where applicable.

### 20.3. Background Jobs and Remoting Are Separate Boundaries

`Start-Job`, `Start-ThreadJob`, and `Invoke-Command` execute in separate processes, runspaces, or remote sessions. `try/catch` around **job creation** does not catch errors **occurring later inside the job**. Check job state, `Receive-Job`, error records, and actual results.

### 20.4. `WhatIf` and `StrictMode` Do Not Replace Error Handling

`-WhatIf` previews actions on cmdlets supporting `ShouldProcess`; it does not guarantee real execution will succeed. `Set-StrictMode` catches certain coding bugs, yet does not manage timeouts, I/O, or cleanup.

### 20.5. Never Expect `catch` to Run If a Command Hangs Forever

If an operation blocks indefinitely without throwing, `catch` never triggers. Implement timeouts and cancellation at the API or supervisor layer and verify state upon expiration.

## 21. Common Errors and How to Diagnose Them

### 21.1. "Red Error Printed Yet `catch` Never Ran"

**Cause:** Cmdlet emitted a non-terminating error under `Continue`. **Fix:** Add `-ErrorAction Stop` on mandatory operations or inspect `ErrorRecord`/results explicitly.

### 21.2. "I Have `try`, So Why Did the Line After the Error Run?"

**Cause:** `try` does not automatically promote non-terminating errors. **Fix:** Classify errors and apply `Stop` where execution must transfer to `catch`.

### 21.3. "`Write-Error` and `throw` Behaved Differently"

**Cause:** `Write-Error` defaults to non-terminating; `throw` defaults to script-terminating. **Fix:** Pick the mechanism matching your error contract.

### 21.4. "Native Command Returned 7 Yet `catch` Didn't Trigger"

**Cause:** Native exit codes differ from cmdlet `ErrorRecord` exceptions in many versions. **Fix:** Read `$LASTEXITCODE` and throw when violating the tool's contract; check native error preference on supporting versions.

### 21.5. "Setting `$ErrorActionPreference` Broke the Whole Session"

**Cause:** Assigned at too broad a scope. **Fix:** Use `-ErrorAction Stop` per command or isolate inside `& { ... }`.

### 21.6. "`SilentlyContinue` Made CI Report False Success"

**Cause:** Hid the error without verifying output. **Fix:** Never suppress mandatory errors; record failure and set exit status properly.

### 21.7. "Typed `catch` Missed `FormatException`"

**Cause:** PowerShell wrapped the exception in `MethodInvocationException`. **Fix:** Inspect both outer type and `InnerException`, then match accordingly.

### 21.8. "Caught All Errors and Returned Empty Output"

**Cause:** Catch-all swallowed a critical error. **Fix:** Recover only with valid fallbacks; otherwise `throw` again.

### 21.9. "`finally` Didn't Run When Process Hit `Stop-Process`"

**Cause:** Forced termination prevents runtime unwinding. **Fix:** Use graceful shutdown and crash-recovery design.

### 21.10. "Pressed Ctrl+C and Didn't See `Write-Output` from `finally`"

**Cause:** Pipeline output stopped even though `finally` may have run. **Fix:** Verify resource state directly instead of relying solely on console text.

### 21.11. "Cleanup Failed and Obscured the Original Error"

**Cause:** `finally` threw a new exception. **Fix:** Capture both business and cleanup errors; avoid unnecessary `return`/`throw` in `finally`.

### 21.12. "Used `$?` to Get Exit Code 7"

**Cause:** `$?` is a PowerShell Boolean. **Fix:** Read `$LASTEXITCODE` right after the native command.

### 21.13. "Checked `$Error[0]` and Saw an Old Error"

**Cause:** `$Error` is session error history. **Fix:** Check status from the current command or use scoped `-ErrorVariable`.

### 21.14. "Used `-ErrorAction Ignore` and Lost Error Logs"

**Cause:** `Ignore` omits non-terminating errors from `$Error`. **Fix:** Use only for truly ignorable errors; collect `ErrorRecord`s when auditing is needed.

### 21.15. "`Write-Warning` Did Not Trigger `catch`"

**Cause:** The Warning stream is not a terminating error. **Fix:** Use `throw` or a terminating error if execution must halt.

### 21.16. "`ErrorAction Stop` Broke a Step with Expected Tolerable Errors"

**Cause:** Promoted acceptable errors to fatal. **Fix:** Apply error policies per command, not unconditionally globally.

### 21.17. "Hit a Parse Error Despite `try/catch`"

**Cause:** Syntax errors happen **before** `try` ever executes. **Fix:** Lint/parse in CI or test in an outer process/harness; a syntax-broken file cannot catch its own parse error.

### 21.18. "Function Has `-ErrorAction Stop` Yet Internal Steps Continued"

**Cause:** An advanced function's common parameter does not simply override preferences across all inner scopes/modules. **Fix:** Pass `-ErrorAction Stop` explicitly on critical inner commands.

### 21.19. "`ErrorRecord` Logs Leaked Sensitive Information"

**Cause:** `InvocationInfo` or exception messages held paths, inputs, or tokens. **Fix:** Redact before logging and separate public notices from internal debug info.

### 21.20. "Added `catch` and Now Failed Jobs Exit 0"

**Cause:** Handled the control flow without **reporting failure** upward. **Fix:** Rethrow when unable to recover, or set failure exit codes at the script entry point.

### 21.21. "Retried Network Errors and Created Duplicate Data"

**Cause:** Unknown whether the server already processed the earlier request. **Fix:** Use idempotency keys, checkpoints, and bounded retries.

### 21.22. "Errors from `Start-Job` Arrived After `catch` Finished"

**Cause:** Jobs run asynchronously after job creation returns. **Fix:** Monitor job state, call `Receive-Job`, and check completion status.

### 21.23. "Remote Host Errors Don't Match Local Exception Types"

**Cause:** Remoting serializes/wraps exceptions. **Fix:** Classify via error records, returned remote payloads, and API contracts.

### 21.24. "Tried to Roll Back Everything Inside `finally`"

**Cause:** Local cleanup cannot automatically roll back remote transactions. **Fix:** Design idempotency, transactions, checkpoints, or compensating workflows per target system.

## 22. Self-Check Questions

1. How does PowerShell differ from Bash regarding `ErrorRecord` models and exit status?
2. Does a non-terminating error trigger `catch` automatically?
3. Distinguish statement-terminating and script-terminating errors.
4. When should you specify `-ErrorAction Stop`?
5. Does `-ErrorAction Stop` apply automatically to native executables in Windows PowerShell 5.1?
6. What is the common default value of `$ErrorActionPreference`?
7. How does `SilentlyContinue` differ from `Ignore` for non-terminating errors?
8. Is `Inquire` suitable for CI?
9. Why avoid setting suppression preferences globally?
10. How do `Write-Error` and `throw` differ?
11. When should you use `Write-Warning` instead of an error?
12. What minimum clause must accompany a `try` block?
13. Can one `try` have multiple typed `catch` blocks?
14. Why must an untyped `catch {}` follow typed `catch` blocks?
15. Inside `catch`, what kind of object is `$_`?
16. What is `$_.Exception.InnerException` used for?
17. Why should you not use `$Error.Count` to check whether the last command succeeded?
18. When is `-ErrorVariable` useful?
19. When should you use bare `throw` inside `catch`?
20. Does `finally` run when `try` succeeds?
21. Does `finally` run when an unhandled error propagates to an outer `catch`?
22. Why shouldn't missing output after Ctrl+C be treated as proof `finally` didn't run?
23. Why does forced termination differ from normal cleanup paths?
24. When must `Dispose()` be called?
25. If cleanup throws an exception, can it affect the original error?
26. How does `$LASTEXITCODE` differ from `$?` in PowerShell?
27. Why read `$LASTEXITCODE` immediately after a native command?
28. What does `$PSNativeCommandUseErrorActionPreference` do in supporting PowerShell 7 versions?
29. Why avoid throwing unconditionally on every nonzero native code before reading the tool's contract?
30. What is the difference between `$PSCmdlet.WriteError` and `$PSCmdlet.ThrowTerminatingError`?
31. Why does `Get-Content -LiteralPath -ErrorAction Stop` fit mandatory config files?
32. Why does successful JSON parsing not guarantee valid configuration?
33. Why does `try/catch` around `Start-Job` miss errors occurring inside the job?
34. Does `catch` automatically impose a timeout on commands?
35. If `catch` prints a warning and lets execution continue, is CI guaranteed to see a failure?

## 23. Suggested Answers

1. PowerShell uses an error stream carrying `ErrorRecord` objects, whereas Bash relies primarily on command exit statuses and stderr; there is no one-to-one mapping.
2. No; only terminating errors enter `catch`.
3. Statement-terminating halts the current statement; script-terminating unwinds the whole script/call stack unless caught.
4. When a cmdlet's non-terminating error represents a mandatory failure that must not continue with missing results.
5. No; Windows PowerShell 5.1 requires checking native codes such as `$LASTEXITCODE`.
6. Typically `Continue`.
7. `SilentlyContinue` still records the `ErrorRecord` in `$Error`; `Ignore` omits the non-terminating error from `$Error`.
8. Usually no; CI has no human operator to answer interactive prompts.
9. It can mask mandatory failures, causing false green CI builds; preference variables also affect broader scopes than a single call.
10. `Write-Error` defaults to non-terminating; `throw` defaults to script-terminating.
11. When a noteworthy condition has a valid fallback or execution still completes correctly.
12. At least one `catch` or `finally`.
13. Yes; PowerShell selects the matching handler by type order and inheritance.
14. Untyped `catch` acts as a catch-all fallback for remaining errors.
15. The `ErrorRecord` currently being handled.
16. Inspecting underlying causes when the engine or method wrapped the original exception.
17. `$Error` is historical and may hold errors unrelated to the current command.
18. When collecting non-terminating errors from a specific command while allowing processing to continue.
19. When the current layer cannot recover and must propagate the original failure to the caller.
20. Yes.
21. Yes; `finally` runs during unwinding before the outer handler catches the error.
22. Ctrl+C can cancel pipeline output display even though `finally` still executes.
23. Forced kills bypass runtime unwinding, giving `finally` no chance to run.
24. Whenever a resource was opened/created successfully and is no longer needed, even if intermediate steps failed.
25. Yes; a new exception in `finally` can obscure or alter the original failure report.
26. `$LASTEXITCODE` is the numeric exit code of a native process; `$?` is PowerShell's Boolean status of the most recent operation.
27. Because a subsequent native command can overwrite it.
28. It allows nonzero native exits to emit errors governed by `$ErrorActionPreference` in supporting versions.
29. Because tools may assign nonzero codes to valid states like "no results found."
30. `WriteError` emits a non-terminating `ErrorRecord`; `ThrowTerminatingError` halts the statement in the cmdlet model.
31. It turns file-read failures into terminating errors for `catch`, while `-LiteralPath` disables wildcard expansion.
32. Syntactically valid JSON may still omit required fields or contain invalid business values.
33. Jobs run asynchronously in another process/runspace; errors occur after job creation finishes.
34. No; timeouts and cancellation must come from APIs or supervisors.
35. No; the handler swallowed the terminating error and the script exits normally. Rethrow or emit failure status per contract.

## 24. Checklist Before Using `try/catch/finally` in Automation

| Question | Verification Action |
|---|---|
| **Must this error halt the task?** | Define error contract; never use blanket `catch` to hide errors. |
| **Does the cmdlet emit non-terminating errors?** | Add `-ErrorAction Stop` on mandatory steps. |
| **Running Windows PowerShell 5.1 or PS7?** | Check `$PSVersionTable.PSVersion` and native error behavior. |
| **Invoking native executables?** | Capture `$LASTEXITCODE` immediately and check tool exit-code table. |
| **Assigning preferences globally?** | Avoid; use tight scopes or per-command common parameters. |
| **Using `SilentlyContinue`/`Ignore`?** | Only for explicitly tolerable errors; keep audit traces if needed. |
| **Does typed `catch` match exact exception types?** | Check wrappers and `InnerException`. |
| **Does fallback `catch` rethrow when unrecovered?** | Never swallow mandatory failures and yield false CI passes. |
| **Are resources needing cleanup?** | Put `Dispose`/`Close` in `finally`; check creation succeeded before cleaning. |
| **Can `finally` itself fail?** | Handle cleanup errors without losing original failure details. |
| **Risk of forced kill or crash?** | Never treat `finally` as absolute; design crash recovery. |
| **Risk of duplicate data on retry?** | Retry only idempotent operations with bounded attempts and timeouts. |
| **Untrusted paths or wildcard characters?** | Use `-LiteralPath` and validate permissions/paths. |
| **Multi-item pipeline processing?** | Define partial success, failed-items list, and aggregate exit status. |
| **Using background jobs or remoting?** | Inspect job states, error records, and receive output properly. |
| **Could error logs leak sensitive data?** | Never dump raw stacks, command lines, or URIs holding secrets. |
| **Must report failures to CI?** | Raise terminating errors or explicit exit codes and test from a child process. |
| **Testing labs on real data?** | Use simulated errors, `MemoryStream`, and lab-owned processes only. |

### 24.1. Quick Decision Table

| Scenario | Primary Choice |
|---|---|
| Cmdlet must return complete results | `try { Cmdlet -ErrorAction Stop } catch { ... }` |
| Single item fails while batch continues | `Write-Error` / `$PSCmdlet.WriteError()` and record partial failure. |
| Unrecoverable logic condition | `throw`. |
| Advanced function returning categorized/ID'd `ErrorRecord` | `$PSCmdlet.ThrowTerminatingError()`. |
| Releasing streams/connections | `finally` and `Dispose()`. |
| Native tool exits nonzero | `$LASTEXITCODE` and the tool's exit-code contract. |
| Unrecoverable error inside `catch` | `catch { throw }` or let it propagate. |
| Retryable transient error | Bounded retry, timeout, backoff, and idempotency. |
| Multiple asynchronous jobs | Wait, receive errors/output, and inspect job states. |

### 24.2. Short Controller Pattern

~~~powershell
& {
    $failed = $false

    try {
        # Safe simulated step; touches no system resources.
        $result = [int]::Parse('42')
        Write-Output ('result={0}' -f $result)
    }
    catch {
        $failed = $true
        Write-Warning 'required step failed'
    }
    finally {
        Write-Verbose 'cleanup point reached' -Verbose
    }

    if ($failed) {
        throw 'controller must report failure to caller'
    }
}
~~~

Normal output:

~~~text
result=42
VERBOSE: cleanup point reached
~~~

If `'42'` is changed to `'not-a-number'`, the controller throws after cleanup because the mandatory step failed. This separates **executing the handler** from **completing the business operation**.

## 25. Official References

Consult documentation **for the exact version deployed**, as behavior varies between Windows PowerShell 5.1 and PowerShell 7:

- [Microsoft Learn — about_Try_Catch_Finally](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_try_catch_finally): syntax, typed catch, `ErrorRecord`, and `finally` execution on pipeline stop and errors.
- [Microsoft Learn — about_Error_Handling](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_error_handling): distinguishing non-terminating, statement-terminating, and script-terminating errors; `WriteError` and `ThrowTerminatingError` APIs.
- [Microsoft Learn — about_CommonParameters](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_commonparameters): `-ErrorAction`, `-ErrorVariable`, `-WhatIf`, and common parameters.
- [Microsoft Learn — about_Preference_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_preference_variables): `$ErrorActionPreference`, `$WarningPreference`, and `$PSNativeCommandUseErrorActionPreference`.
- [Microsoft Learn — about_Throw](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_throw): raising script-terminating errors and `throw` interaction with preferences.
- [Microsoft Learn — about_Automatic_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_automatic_variables): `$?`, `$LASTEXITCODE`, `$Error`, and `$_`.
- [Microsoft Learn — about_Redirection](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_redirection): streams and redirection operators.

These references document PowerShell semantics, yet **do not replace** exit-code, idempotency, retry, or shutdown guidance for specific native programs and APIs. When two docs describe errors at different layers, identify the exact **error kind**, **scope**, **version**, and **caller** before acting.

## 26. Summary

To write reliable PowerShell automation, you cannot simply wrap code in `try/catch` assuming every error will be handled. Many cmdlets emit **non-terminating errors** and keep executing. When a step **must succeed**, add `-ErrorAction Stop` to that cmdlet or enforce the matching error contract. Use `throw` when execution cannot continue, and use `catch` to recover only from failures you genuinely understand; when unrecoverable, **rethrow**.

`finally` releases resources along exit paths where the engine can unwind cleanup, yet offers no shield against forced termination or crashes. Logging an error or running `finally` **does not guarantee** data consistency or ensure CI receives a failure status.

For **native commands**, capture `$LASTEXITCODE` immediately after invocation, honor the tool's exit-code contract, and evaluate PowerShell 7 native error-handling modes carefully. Across scripts, CI, and remote jobs, verify **ErrorRecords, business results, and exit status**—not merely red text on screen.

**Final takeaway:** Separate three questions—*was an error reported?*, *did it redirect control flow?*, and *did the business task actually succeed?*—before choosing `Write-Error`, `-ErrorAction Stop`, `throw`, `catch`, and `finally`. That is the foundation for safe, verifiable, and maintainable PowerShell scripts.
