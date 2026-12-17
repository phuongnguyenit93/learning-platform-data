# Preventing Leftover Work After a Script Exits

A Bash script can print `Done` and exit, yet the `sleep`, compiler, test server, or data-transfer command it launched keeps running. In PowerShell, the same issue arises when spawning background jobs, thread jobs, or external processes without waiting and cleaning up. The consequences include network ports staying bound, files still being written, CPU/RAM continuing to burn, CI reporting success before work finishes, or the next run colliding with the previous one.

Within the **Processes and Jobs** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson teaches lifecycle management under one core principle: **a script takes explicit responsibility for every task it proactively launches**. Focus covers Bash `&`, `$!`, `wait`, `trap`, signals, and process groups; PowerShell `Start-Job`, `Wait-Job`, `Stop-Job`, and `Start-Process`. Examples integrate quoting, paths, environment variables, pipelines, I/O streams, and exit codes for safe, testable automation.

After this lesson, you can:

- Distinguish script exit, job completion, surviving children/grandchildren, orphans, and zombies.
- Track PIDs or job handles **immediately upon creation**, then explicitly wait or stop them.
- Use `wait` to reap direct background processes in Bash, while understanding limits with pipelines and grandchildren.
- Use `trap` to clean up on normal exit or `SIGINT`/`SIGTERM` while preserving the exit code.
- Understand `SIGTERM`, `SIGKILL`, process groups/sessions, and the risks of killing by PID.
- Manage PowerShell jobs and native processes with timeouts.
- Distinguish tasks that must end with the script from services **intentionally handed off** to a supervisor.
- Test completion, error, cancellation, timeout, and re-run scenarios across terminals, IDEs, CI/CD, and containers.

## 1. What Does "Leftover Work" Mean?

**Leftover work** is any process, job, or asynchronous activity a script spawned yet **neither waited for, controlled, nor explicitly handed off lifecycle ownership for** before exiting.

Bash example:

```bash
#!/usr/bin/env bash

sleep 30 &
printf 'Script finished\n'
```

`sleep 30` runs in the background due to `&`. The shell can print the message and exit long before `sleep` stops. The printed line **does not prove the background work completed**.

| Symptom | Likely Cause | Impact |
| --- | --- | --- |
| CI reports green prematurely | Workers were not `wait`ed on | Incomplete build/test results |
| Local port remains occupied | Test server was never stopped | Next run fails to bind port |
| Files keep mutating | Background worker still writing | Non-reproducible data |
| CPU/RAM stay elevated | Children/grandchildren never canceled | Wasted resources |
| Script canceled yet job keeps running | Signal did not reach target processes | Unintended ongoing work |
| Stale PID/lock files left behind | Missing cleanup or flawed locking | Subsequent run misbehaves |

Not every task outliving a script is a bug: a service **intentionally handed off** to `systemd`, Windows Services, or a scheduler belongs to a different management model. What matters is **who is responsible for stopping and monitoring it**.

## 2. Scripts, Processes, Jobs, and Grandchildren Differ

- **Script:** code executed by an interpreter; when the interpreter exits, there is no universal guarantee every process it launched also exits.
- **Process:** an OS entity with its own PID and resources.
- **Child process:** a process created by another process.
- **Grandchild/descendant:** a process created in turn by a child.
- **Shell job:** a shell-tracked unit, potentially a **multi-process pipeline**; job IDs differ from PIDs.
- **PowerShell job:** an object managing asynchronous tasks in the PowerShell ecosystem; not equivalent to Bash job control.

```text
script/runner
  |-- worker-A (child)
  |     '-- helper (grandchild)
  '-- worker-B (child)

Script exit does not automatically prove the remaining three processes have exited.
```

A runner can store direct child PIDs, yet does not automatically hold reliable handles to **every descendant**. Thus `kill "$pid"` may suffice for a simple `sleep` while **failing as a general solution to stop an entire process tree**.

## 3. Orphans Are Not Zombies

On Unix-like systems:

- **Orphan process:** still alive after its original parent exited; may be adopted by another process per OS rules. It continues running, holding ports, writing files, or consuming CPU.
- **Zombie process:** has finished executing, yet its exit status awaits parent collection (*reap*). It no longer runs worker code.

| State | Still Executing Code? | Primary Action |
| --- | --- | --- |
| Running child | Yes | Track, `wait`, or request stop |
| Living orphan | Yes | Manage via supervisor or proper process collection |
| Zombie | No | Parent must `wait`/reap; fix status-collection logic |

**Never run `kill -9` to "stop a zombie"**: a zombie has already stopped, leaving only an unreaped exit record. Windows has a different process-object model; do not map every similar symptom verbatim to the POSIX zombie term.

## 4. Lifecycle Principle: Create, Hold Handle, Wait, Clean Up

For tasks not intentionally detached from the script:

1. **Create** the process/job via a supported mechanism.
2. **Save the PID/job handle immediately** and establish ownership.
3. **Wait** for completion to collect status, or apply an explicit time limit.
4. If cancellation is needed, **send a controlled stop request**, then wait for termination.
5. **Collect output, close streams, clean up resources**, and only then report success.
6. If it must run independently, **hand off explicitly** to a service manager/scheduler.

Either policy can be valid: **wait for all workers** or **stop all remaining workers when one fails**. What matters is having a clear, testable contract.

## 5. Bash: `&` Launches Background Work and `$!` Returns the Associated ID

Short example:

```bash
sleep 3 &
worker_pid=$!

printf 'Launched PID=%s\n' "$worker_pid"
wait "$worker_pid"
status=$?
printf 'Worker exited with code %s\n' "$status"
```

For a direct `sleep` command, `$!` is typically the PID of the newly started asynchronous process. `wait "$worker_pid"` waits and reaps that child/job's status.

Points to remember:

- Save `$!` **immediately after the background command**; launching another job updates it.
- `$!` differs from `$$` (calling shell's PID) and `$?` (most recent command's status).
- With `producer | consumer &`, the job can hold **multiple processes**; `$!` is not a general handle for every descendant.
- `wait` waits only on children/jobs the shell can track; `wait 12345` cannot arbitrarily wait on any system PID.

This snippet omits `set -e` so it can read the code after `wait`. With `errexit`, wrap `wait` inside `if ...; then ... else ... fi`.

## 6. `wait` Each Worker Individually to Know Who Failed

Suppose two tasks run concurrently:

```bash
#!/usr/bin/env bash

sleep 1 &
first_pid=$!

false &
second_pid=$!

if wait "$first_pid"; then
    printf 'Worker 1 succeeded\n'
else
    status=$?
    printf 'Worker 1 failed: %s\n' "$status" >&2
fi

if wait "$second_pid"; then
    printf 'Worker 2 succeeded\n'
else
    status=$?
    printf 'Worker 2 failed: %s\n' "$status" >&2
fi
```

`false` returns a failure status; that background child **does not automatically make the parent script fail** just because it ran asynchronously. You must collect exit codes and determine the script's final exit code.

Never call `wait` **without arguments** expecting its return code to reliably summarize every child. In Bash, it waits for tracked asynchronous jobs and normally returns `0` afterward even if a child failed. To know **which worker failed**, store each PID and check individually.

## 7. Bash: PID Arrays Help Collect Statuses From Multiple Workers

```bash
#!/usr/bin/env bash

pids=()

sleep 1 &
pids+=("$!")

sleep 2 &
pids+=("$!")

failures=0
for pid in "${pids[@]}"; do
    if wait "$pid"; then
        printf 'PID %s completed\n' "$pid"
    else
        status=$?
        printf 'PID %s failed (%s)\n' "$pid" "$status" >&2
        ((failures += 1))
    fi
done

if (( failures > 0 )); then
    exit 1
fi
```

This pattern ensures **success is never reported before every directly tracked worker finishes**. Each worker has its own status for logging and error detection.

`pids` is a Bash array, not part of POSIX `sh`. For simple POSIX scripts, store PIDs in individual variables or positional parameters and `wait` appropriately; for complex worker pools, use a runtime process API or supervisor.

## 8. `wait -n` to React to Whichever Worker Finishes First

Waiting sequentially via `wait "$pid1"` then `wait "$pid2"` can delay noticing an early failure in worker 2. Bash provides `wait -n` in supporting versions (Bash 4.3+):

```bash
# Illustration: background workers managed by the current shell exist.
if wait -n; then
    printf 'A worker completed successfully\n'
else
    printf 'A worker exited with an error\n' >&2
fi
```

One `wait -n` call collects **one** eligible job/child. Collecting every result, identifying which worker finished, and handling very fast workers require careful state tracking. `wait -p` records the completed identifier in supporting Bash versions (5.1+), unsuitable for scripts targeting older Bash.

For complex worker pools needing fail-fast cancellation across all workers, use an explicit supervisor or concurrency library rather than ad-hoc `wait -n` loops.

## 9. `jobs`, `ps`, and `pstree` Are Only Observation Tools

In Bash:

```bash
sleep 3 &
worker_pid=$!

jobs -l
ps -p "$worker_pid" -o pid,ppid,stat,command
wait "$worker_pid"
```

`jobs -l` shows jobs tracked by the **current shell**. `ps` queries the OS at an instant; `PPID` describes parent/child at that instant without guaranteeing descendants die if the parent exits. `pstree` (where available) displays the process tree, though it is not installed on every minimal Unix host.

Never use a `kill -0` loop as a replacement for `wait`:

```bash
# Insufficient for lifecycle supervision or collecting exit status:
# while kill -0 "$worker_pid"; do sleep 1; done
```

`kill -0` checks only PID existence/signalability at that moment. It gives no exit code, does not rule out zombies, and cannot prevent **PID reuse**. To wait for direct shell children, prefer `wait`.

## 10. Signals `SIGINT`, `SIGTERM`, and `SIGKILL`

On Unix, a script can stop due to normal completion, receiving a signal, or a fatal error.

| Mechanism | Typical Origin | Operational Meaning |
| --- | --- | --- |
| `SIGINT` | Ctrl+C in terminal | User interrupt request |
| `SIGTERM` | `kill -TERM PID` or supervisor | Controlled shutdown request |
| `SIGKILL` | `kill -KILL PID` or OS/system | Forced termination; **cannot be trapped or ignored** |
| `SIGHUP` | Terminal session closes or system request | Handling varies by app and context |

A process can **catch or ignore** `SIGTERM`; it is no guarantee of instant termination. `SIGKILL` removes any chance for in-app cleanup, so use it only as a last resort under process-management policy.

Signals can target **a PID**, **a process group**, or other OS entities. Signaling the shell's PID **does not automatically deliver the same signal to all children/grandchildren**.

Terminal-generated Ctrl+C normally targets the **foreground process group**, which may contain multiple processes. That differs from a supervisor sending `SIGTERM` to **one specific PID**. Cancellation outcomes depend on job control, process groups, and applications.

## 11. Bash `trap`: Cleaning Up on Exit or Stop Requests

`trap` binds handlers to events such as `EXIT`, `INT`, and `TERM`. This small pattern manages **one direct child**:

```bash
#!/usr/bin/env bash
set -u

worker_pid=''

cleanup() {
    local original_status=$?
    trap - EXIT

    if [[ -n $worker_pid ]]; then
        kill -TERM "$worker_pid" 2>/dev/null || :
        wait "$worker_pid" 2>/dev/null || :
        worker_pid=''
    fi

    return "$original_status"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

sleep 15 &
worker_pid=$!

if wait "$worker_pid"; then
    worker_pid=''
    printf 'Worker completed\n'
else
    status=$?
    worker_pid=''
    printf 'Worker failed: %s\n' "$status" >&2
    exit "$status"
fi
```

In this script:

- Once `wait` collects status, `worker_pid` is cleared so cleanup does not try to stop an already-reaped worker.
- If the script exits **before the worker completes**, the `EXIT` trap attempts to send `SIGTERM` and `wait` to reap the child.
- `SIGINT`/`SIGTERM` are illustratively mapped to `130`/`143` before triggering `EXIT` cleanup.
- `$?` is saved at the **top of cleanup**, preventing `kill`/`wait` results from overwriting the original error code.

**Limitations:** `trap EXIT` does not run on `SIGKILL` or host power loss. Moreover, it **does not guarantee stopping grandchildren** spawned by another worker. If a child ignores `SIGTERM`, an unbounded `wait` can hang forever. This template suits simple children like `sleep`, not a full-featured supervisor.

If writing a Bash library meant to be `source`d elsewhere, never clobber the caller's `EXIT` trap. Provide a cleanup-callback registration pattern or clearly specified cleanup ownership.

## 12. Why Does `trap EXIT` Not Stop Children Automatically?

The snippet:

```bash
trap 'printf "Exiting\n"' EXIT
```

registers a **shell action** on exit. It **does not search for and cancel background work**. If cleanup only logs a line, workers can keep running.

Calling `trap 'cleanup_one' EXIT` followed by `trap 'cleanup_two' EXIT` makes the second handler **overwrite** the first. Bash does not automatically chain independent cleanup actions safely.

A multi-part script needs a **single shared cleanup owner** or explicit callback list. Also register cleanup early enough: if a worker spawns **before** the trap is registered and the script errors immediately, a leftover window opens.

## 13. `set -e` Does Not Wait for Children and Can Mask Error Handling

`set -e` (*errexit*) has syntactic exceptions and **does not make background children waited on automatically**.

```bash
#!/usr/bin/env bash
set -e

false &
printf 'Background command launched\n'
```

This script can exit successfully even though `false` failed, because no `wait` collected its status.

To collect status safely with `set -e` active:

```bash
false &
pid=$!

if wait "$pid"; then
    printf 'Child succeeded\n'
else
    status=$?
    printf 'Child failed: %s\n' "$status" >&2
    exit "$status"
fi
```

Likewise, `set -o pipefail` alters **pipeline** exit aggregation, without tracking all descendants of `producer | consumer &` or guaranteeing cleanup.

With `wait -n` and `set -e`, also use an `if` construct to inspect status explicitly rather than letting the shell abort before you decide how to stop remaining workers.

## 14. Background Pipelines and Process Substitution Complicate Ownership

Example:

```bash
producer | consumer &
pipeline_id=$!
```

A pipeline can hold **two or more processes**, while the shell displays one job. `pipeline_id` is no guarantee that `kill -TERM "$pipeline_id"` will reach every element or every child they spawn.

With process substitution:

```bash
while IFS= read -r line; do
    printf 'Read: %s\n' "$line"
done < <(producer)
```

`producer` runs in its own context. Even though the `while` loop in the parent shell retains variable updates, **a failure status from `producer` does not automatically become the loop's status**. An independently spawned producer also needs an explicit tracking policy if the script must verify completion.

Command substitution `$(command)`, subshells `( ... )`, and external programs that fork/daemonize all create distinct execution contexts. Never treat a single PID as proof "the whole tree is covered."

When multiple processes must be canceled as a single unit, consider an **isolated process group/session or supervisor API** rather than stitching shell operators together.

## 15. Process Groups and Sessions: Stop Scope Must Be Constructed Explicitly

Unix defines **process group IDs (PGID)** and **session IDs (SID)**. A process group can contain multiple processes, such as pipeline stages in a job-control shell. However, **parent/child relationships do not mean every descendant stays in the same process group**.

One way to signal a process group on supporting shells/OSes uses a **negative PGID**:

```bash
# SYNTAX ILLUSTRATION ONLY — DO NOT RUN WITH AN UNVERIFIED PGID:
# kill -TERM -- "-$pgid"
```

This operation has a **broad blast radius**, not a casual cleanup trick for every script. If `pgid` belongs to the terminal, current shell, or unrelated applications you do not own, it can stop **unrelated processes**. Never assume `$$` always equals PGID or `$!` is always a group leader.

For safer group cancellation:

1. **Create an isolated group/session** strictly for owned work using appropriate tools/APIs.
2. **Store a verified handle/PGID**, never guessing or reading stale PID files.
3. **Signal only within the isolated scope**, never mixing groups with terminals or other users.
4. **Wait/reap** direct children owned by the script; manage deeper descendants through a proper supervisor.

Utilities like `setsid` on some Unix systems create a new session, yet are not universal across all systems and still depend on how programs fork. If a process group must span the application's lifecycle, use a service manager or process-management API instead of ad-hoc group juggling.

## 16. Graceful Stop, Grace Period, and Forced Termination

A shutdown policy typically has three phases:

1. **Request stop:** send `SIGTERM` or an app-supported stop command; stop admitting new work.
2. **Bounded wait:** allow workers time to finish in-flight requests and release resources.
3. **Intentional escalation:** if the grace period expires, apply forced termination within the isolated scope, then reap status.

Never write just:

```bash
kill -TERM "$pid"
printf 'Stopped\n'
```

Sending a signal **does not confirm the process exited**. It may be running a signal handler, still flushing files, or ignoring the signal. When the script owns the child, use `wait` or an equivalent API to confirm termination.

GNU coreutils provides `timeout`:

```bash
timeout --signal=TERM --kill-after=2s 10s sleep 30
status=$?
printf 'Timeout/worker status: %s\n' "$status"
```

This requests stopping after 10 seconds with a 2-second grace period before forced termination per GNU `timeout` behavior. It is **not POSIX**, may be absent by default on macOS/BSD, and does not guarantee catching descendants that detached sessions. Special exit codes like `124`, `125`, `126`, and `127` for errors/timeouts must be interpreted per the tool's documentation.

When deadlines are strict, prefer a supervisor/runtime with native deadlines and process-group isolation instead of pairing `sleep` with `kill -0`.

## 17. `nohup`, `disown`, and `setsid`: Outliving the Shell Is a Different Choice

Certain tools **intentionally detach work from the calling session**:

| Approach | Typical Effect | Does Not Guarantee |
| --- | --- | --- |
| `nohup command &` | Reduces `SIGHUP` impact on terminal close | Not a service supervisor; no auto-restart/monitoring |
| Bash `disown` | Drops job from shell table; variant suppresses shell HUP | Does not turn it into a health-checked service |
| `setsid command` on supporting systems | Creates a new session under eligible conditions | Does not manage lifecycle like systemd |
| `systemd` / service manager | Manages units, restarts, signals, logs per config | Requires proper declaration and deployment privileges |

**Never use `nohup ... &` or `disown` to "fix" a leftover-process bug.** They make tracking and cancellation **harder**, because you are explicitly choosing to let the work outlive the session.

If the goal is starting a **long-lived service**, hand off to the operations platform and document how to inspect status and stop it. If the goal is a finished build/test/backup step, normally **wait** or **stop** everything before the script exits.

## 18. `exec` Replaces the Shell With Another Program

In Bash, `exec command` **replaces the current shell process** with the target program when successful:

```bash
#!/usr/bin/env bash

exec sleep 2
```

For a single foreground task, this removes the extra wrapper shell layer; exit codes and signal delivery can be handled directly by the target process.

**Do not blindly use `exec` after spawning background workers**:

```bash
sleep 30 &
worker_pid=$!

# Never replace the shell while unmanaged children remain:
# exec some_other_program
```

Once `exec` succeeds, the shell is gone and **cannot execute trailing `wait`/cleanup logic**. Bash `EXIT` traps also cannot be relied upon to clean up children once the shell itself has been replaced by a successful `exec`.

In containers, `exec` is commonly placed at the end of an entrypoint so the main process receives runtime signals directly. Yet if the entrypoint spawned multiple supervised workers, you need an init/supervisor or explicit signal forwarding and reaping—not `exec` placed arbitrarily.

## 19. PowerShell: `Start-Job` Differs From `Start-Process`

PowerShell has distinct asynchronous mechanisms:

- `Start-Job` creates a PowerShell-managed **background job**, normally running in a separate PowerShell process.
- `Start-ThreadJob` (when module/feature is available) creates a job in **in-process runspaces**, a different isolation model.
- `Start-Process` launches a **native process**, without creating a `Start-Job`-style PowerShell background job.
- `Get-Job`, `Wait-Job`, `Receive-Job`, `Stop-Job`, `Remove-Job` operate on **PowerShell jobs**, not arbitrary Windows/Linux PIDs.

Example:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 2
    'Result from job'
}

Write-Output "Initial state: $($job.State)"
$completedJob = Wait-Job -Job $job
$result = Receive-Job -Job $job
Write-Output $result
Remove-Job -Job $job
```

`Wait-Job` waits for the job to reach an eligible terminal state; it **does not itself prove success**. Inspect `State`, the error stream, and results rather than checking only that `Wait-Job` returned.

Whether a job can survive after **its creating PowerShell session exits** does not make it an independently managed service. Never treat `Start-Job` as a default daemon/service mechanism.

## 20. PowerShell: `Wait-Job`, `Stop-Job`, and `Remove-Job`

Job pattern with timeout and cleanup:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 2
    [pscustomobject]@{ Success = $true; Count = 3 }
}

try {
    $finished = Wait-Job -Job $job -Timeout 5

    if ($null -eq $finished) {
        Stop-Job -Job $job -ErrorAction SilentlyContinue
        throw 'Job did not complete within 5 seconds'
    }

    if ($job.State -ne 'Completed') {
        throw "Job ended abnormally: $($job.State)"
    }

    $result = Receive-Job -Job $job -ErrorAction Stop
    $result
}
finally {
    if ($job.State -in @('Running', 'NotStarted')) {
        Stop-Job -Job $job -ErrorAction SilentlyContinue
    }
    Remove-Job -Job $job -Force -ErrorAction SilentlyContinue
}
```

Responsibility chain: **Start → Wait → Check state → Receive → Stop (if needed) → Remove**. `Remove-Job` deletes the job record, not replacing `Stop-Job`/`Wait-Job`. `Stop-Job` also does not guarantee all native descendants spawned by the scriptblock stopped; verify separately for real applications.

With multiple jobs, keep a list of **job objects**, not just names. Job names used for logging can collide across runs and should not serve as unique handles.

## 21. `Start-ThreadJob` and `ForEach-Object -Parallel` Require Resource Care

PowerShell 7+ provides parallel pipelines via `ForEach-Object -Parallel`:

```powershell
$results = 1..3 | ForEach-Object -Parallel {
    Start-Sleep -Milliseconds 200
    $_ * 2
}

$results
```

Parallel tasks run in separate runspaces from sequential pipelines and generally have isolated variable scopes. **Never assume ordinary parent-script variables are safely updated across runspaces.** Emit results and aggregate afterward instead of mutating shared variables.

With `Start-ThreadJob`, ensure the cmdlet/module is available in the target runtime. Thread jobs can share object references or process resources, so avoid race conditions, broken locks, and uncontrolled concurrent access.

In both cases, check: have all workers been waited on, are any errors uncollected, were running jobs stopped on cancellation, and were open handles inside jobs closed? Getting a few items from a pipeline does not prove every child process it spawned has stopped.

## 22. PowerShell `Start-Process`: Keep the Process Handle and Wait

When launching external programs, `Start-Process -PassThru` returns a `System.Diagnostics.Process` object:

```powershell
$process = Start-Process -FilePath 'pwsh' -ArgumentList @(
    '-NoProfile', '-Command', 'Start-Sleep -Seconds 2'
) -PassThru

try {
    $process.WaitForExit()
    Write-Output "ExitCode: $($process.ExitCode)"
}
finally {
    $process.Dispose()
}
```

This example requires `pwsh` on `PATH`; on machines with only Windows PowerShell 5.1, select the appropriate executable. `Start-Sleep -Seconds 2` is fixed author-controlled code. **Never concatenate user data** into a `-Command` string assuming quoting is safe.

`-PassThru` retains the handle; without it, the script may not know which process to wait on or stop. `Start-Process -Wait` also makes PowerShell wait during the call, though behavior for **process trees** has version/platform nuances.

`Start-Process` differs from `Start-Job`: `Wait-Job` does not wait on `Process` objects, and `Process.WaitForExit()` does not replace `Receive-Job` for collecting PowerShell job outputs.

## 23. PowerShell: Timeouts for Native Processes

`Process.WaitForExit(milliseconds)` sets a wait limit for the **direct process**:

```powershell
$process = Start-Process -FilePath 'pwsh' -ArgumentList @(
    '-NoProfile', '-Command', 'Start-Sleep -Seconds 30'
) -PassThru

try {
    $completed = $process.WaitForExit(3000)

    if (-not $completed) {
        if (-not $process.HasExited) {
            $process.Kill()
        }
        $process.WaitForExit()
        throw 'Process exceeded 3 seconds'
    }

    if ($process.ExitCode -ne 0) {
        throw "Process error: $($process.ExitCode)"
    }
}
finally {
    try {
        if (-not $process.HasExited) {
            $process.Kill()
            $process.WaitForExit()
        }
    }
    finally {
        $process.Dispose()
    }
}
```

This example forcefully terminates the **process held by the handle**, including when another step inside `try` throws an exception; it is not a full graceful-shutdown template. Real applications should attempt a soft shutdown if the program supports one before escalating on timeout, while also handling exceptions/races if the process exits right before `Kill()`.

`Kill()` as written does not guarantee stopping descendants. Modern .NET versions offer process-tree kill APIs in certain scenarios/platforms, which must be verified against your target runtime and scope. Windows also has **Job Objects** for OS/supervisor management of process groups; they are **not synonymous** with PowerShell `Start-Job`.

## 24. Windows: Parent Process Exit Does Not Always Stop Child Processes

On Windows, a native process can spawn other processes via OS APIs. When the parent exits, **there is no universal rule that all child processes automatically terminate**.

Suppose a script calls:

```powershell
Start-Process -FilePath 'some-worker.exe'
Write-Output 'Script finished'
```

This is an illustrative example: `some-worker.exe` is a fictional name, not a preinstalled program. If the worker runs independently with no supervisor, it can remain running after the message prints.

For proper lifecycle control:

- Use `-PassThru` and `Wait-Process`/`WaitForExit()` when you must wait for the launched process.
- Use `Stop-Process` or `Process.Kill()` only on the exact owned process, never on all PIDs sharing an executable name.
- When applications spawn descendants, prefer **Windows Job Objects**, a service manager, or verified process-tree termination APIs.
- For Windows Services, use **Service Control Manager** and service cmdlets rather than killing processes arbitrarily.

Never run `Get-Process | Where-Object ProcessName -eq ... | Stop-Process` to "clean up all workers" when unrelated user or app processes could share the name.

## 25. Define "Done" by the Entire Workflow, Not One PID

Suppose a script does:

1. Start a test database.
2. Wait for database readiness.
3. Run unit/integration tests.
4. Collect logs.
5. Stop the database.

When step 3 finishes, **the workflow is not done** until steps 4 and 5 complete per policy. An exit code `0` from the test runner does not prove the database stopped.

A proper lifecycle design:

```text
START test service
  -> WAIT readiness
  -> RUN tests (with timeout)
  -> COLLECT results/logs
  -> STOP test service (grace period)
  -> WAIT for confirmed shutdown
  -> RETURN overall status
```

When tests fail, cleanup still runs; however, **cleanup failures** must also be recorded—never silently dropping them if resources remain leaked, while also never letting them completely erase the original failure code.

If the service fails mid-startup, clean up whatever resources **were already created**. That requires registering cleanup **right after creation**, not only at the end of the success path.

## 26. CI/CD: Shell Exited Yet the Runner Still Holds Resources

CI systems often run multiple steps on a single host/VM/container. Starting a test server with `&` and exiting immediately can cause:

- The test server holding ports and breaking subsequent steps.
- Workers writing logs after CI has already archived artifacts.
- Background work getting abruptly killed by the runner at step end without reporting results.
- A grandchild holding stdout/stderr open so the log collector never sees EOF even after the parent exited.
- Jobs turning green while background builds/tests actually failed.

A suspicious pattern:

```bash
#!/usr/bin/env bash

run-integration-tests &
printf 'CI step completed\n'
```

If `run-integration-tests` is a real backgrounded function/program, keep its identifier and `wait`; to cancel on timeout, use runner-supported timeouts/supervisors.

In CI, **never rely on the runner cleaning up every leftover process** identically across all providers. Cancellation, timeouts, sandboxing, process groups, and cleanup vary across runners, OSes, and containers.

Before declaring a pipeline green, verify **the main step's exit code**, **each worker's status**, and **cleanup of temporary services**, not merely a "done" line on screen.

## 27. Containers, PID 1, and Reaping

In Linux containers, PID 1 inside the PID namespace carries special responsibility for process reaping and signal handling. If a shell entrypoint spawns multiple children without waiting/reaping or properly forwarding signals, the container can hang on shutdown or accumulate zombies.

A container running **a single main application** can end with:

```bash
#!/usr/bin/env bash
set -e

# Prepare configuration here...
exec /app/server
```

`exec` replaces the shell with the server once setup finishes; no intermediate shell remains needing to forward signals for a single child. `/app/server` is an illustrative path, not an installed binary.

However, when a container runs **multiple processes** or an app that spawns children, use a **minimal init or process supervisor** with tested reaping, signal forwarding, and shutdown behavior.

When the runtime stops a container, there is normally a **grace period** before forced termination per deployment policy. Never assume `trap EXIT` runs after a forced kill or node power failure.

## 28. Inherited stdout/stderr and Pipes Can Keep a Job "Hanging"

A background process can inherit **file descriptors 0, 1, 2** (stdin/stdout/stderr) from the shell:

```bash
sleep 30 &
```

`sleep` itself writes nothing, yet another process could hold a pipe to a log collector. When the parent exits, a **descendant holding the write end of the pipe** keeps the reader waiting for EOF even though the parent is gone.

When work is **intentionally detached from the terminal**, specify I/O streams explicitly:

```bash
# Syntax illustration only for intentionally detached tasks:
# long_running_command </dev/null >>./worker.log 2>&1 &
```

Here:

- `</dev/null` prevents waiting for terminal input.
- `>>./worker.log` appends stdout to a file.
- `2>&1` merges worker stderr into stdout's destination.

**Redirection is not lifecycle management.** The command can still become leftover work; log files can expose sensitive info; uncontrolled log paths can write to the wrong place. For tasks that must finish with the script, **wait for or stop the worker** rather than just redirecting output.

For CLIs emitting machine-readable data, keep **stdout for data**, stderr for diagnostics, and exit codes for status. Never mix logs into a JSON/CSV pipeline when consumers do not expect interleaved text.

## 29. PID Files and Lock Files Do Not Replace a Supervisor

Some scripts write PIDs to a file:

```bash
# Illustrative example, not a safe locking solution:
# printf '%s\n' "$worker_pid" > ./worker.pid
```

Risks:

- **PID reuse:** after the old process exits, the OS may reassign that PID to another process.
- **Stale files:** a script killed by `SIGKILL` or power loss skips cleanup, leaving the PID file behind.
- **Race conditions:** two runs check "file does not exist" simultaneously and both create it.
- **Permissions and symlinks:** a file planted by another party can steer the script to an unintended target.
- **CWD:** `./worker.pid` resolves differently between terminals and CI.

Never read an untrusted PID file and immediately call `kill` without verifying ownership and context. To prevent duplicate runs, prefer **OS- or library-managed atomic locks**, or a scheduler/service manager with concurrency controls.

On Linux, `flock` (when available) is commonly used for locking, though it is not POSIX shell and depends on how **file descriptors are inherited** by children. A lock can outlive the script if a descendant keeps the fd open; design and test real scope.

PID or lock files are only **one piece of coordination**, never proof that work has stopped.

## 30. Bash Case Study: Starting a Test Service and Always Cleaning Up

Suppose a test run needs a temporary service active during tests, without outliving the script. To avoid relying on a real server, use `sleep 30` as a **mock service**.

Create `test-with-service.bash`:

```bash
#!/usr/bin/env bash
set -u

service_pid=''

cleanup() {
    local original_status=$?
    trap - EXIT

    if [[ -n $service_pid ]]; then
        printf 'Stopping mock service PID=%s\n' "$service_pid" >&2
        kill -TERM "$service_pid" 2>/dev/null || :
        wait "$service_pid" 2>/dev/null || :
        service_pid=''
    fi
    return "$original_status"
}

# Register cleanup before starting the service.
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

sleep 30 &
service_pid=$!
printf 'Started mock service PID=%s\n' "$service_pid" >&2

# Simulated 1-second test workload.
if sleep 1; then
    printf 'TEST_OK\n'
else
    status=$?
    printf 'TEST_ERROR=%s\n' "$status" >&2
    exit "$status"
fi
```

When the test succeeds, execution hits `EXIT` and cleanup signals the mock `sleep` to stop and `wait`s on it. If the user requests cancellation via the trapped signals, cleanup runs as well.

**Four limitations of this pattern:**

1. It manages **one direct child** spawned by Bash, without controlling the full process tree of a complex application.
2. It relies on the child stopping on `SIGTERM`; a server with a hung handler requires a timeout and escalation policy.
3. It cannot survive `SIGKILL`, power loss, or a runner forcing immediate termination without a grace period.
4. When processes run in different environments (job control, terminal, container), verify signal forwarding, PIDs, and cleanup responsibilities.

When replacing `sleep 30` with a real server, **never assume "spawned" = "ready."** Use a readiness probe/health check or startup handshake, and ensure test workers do not run before the service is ready.

## 31. PowerShell Case Study: Collecting Results and Cleaning Up a Test Job

PowerShell can scope a test job inside a script:

```powershell
$job = $null

try {
    $job = Start-Job -ScriptBlock {
        Start-Sleep -Seconds 2
        [pscustomobject]@{
            TestSuite = 'smoke'
            Success = $true
        }
    }

    $finished = Wait-Job -Job $job -Timeout 10
    if ($null -eq $finished) {
        throw 'Smoke test timed out'
    }

    if ($job.State -ne 'Completed') {
        throw "Smoke test did not complete successfully: $($job.State)"
    }

    $result = Receive-Job -Job $job -ErrorAction Stop
    if (-not $result.Success) {
        throw 'Smoke test returned failure status'
    }

    Write-Output $result
}
finally {
    if ($null -ne $job) {
        if ($job.State -in @('Running', 'NotStarted')) {
            Stop-Job -Job $job -ErrorAction SilentlyContinue
        }
        Remove-Job -Job $job -Force -ErrorAction SilentlyContinue
    }
}
```

How this differs from `Start-Job` and exiting:

- The script **saves the job object** and scopes it in `try/finally`.
- It enforces a **timeout**, checks `State`, and **collects output**.
- On error, `finally` stops any still-running job and removes its record.

If a real job spawns **native child processes**, manage those children explicitly or place the whole workload under an appropriate supervisor. `Stop-Job` cannot be assumed to cancel all grandchild processes.

## 32. Task Lifecycle Test Matrix

Before shipping scripts to CI/production, test at least:

| Scenario | Expected Outcome |
| --- | --- |
| No workers created | Script exits without cleanup signaling an empty PID |
| One worker succeeds | `wait` returns 0; script reports success after worker finishes |
| One worker fails | Script collects non-zero code and reports error accurately |
| Two workers, one fails | Wait/cancel policy for remaining worker executes properly |
| Ctrl+C while waiting | Handler triggers when shell receives signal; cleanup runs |
| Supervisor sends `SIGTERM` to script PID | Does not depend on children automatically receiving the same signal |
| Child ignores `SIGTERM` | Bounded wait and controlled forced escalation apply |
| Worker spawns grandchild | Grandchildren are not leaked, or are owned by supervisor |
| Script receives `SIGKILL` | External system handles cleanup; do not expect `trap` to run |
| PowerShell job times out | `Stop-Job` executes and state is handled |
| PowerShell native process times out | Exact process stopped/killed; descendants and output checked |
| Run in IDE vs. terminal | Interpreter, `PATH`, CWD, permissions, and signals verified |
| CI runner cancels job | Inspect lingering processes, logs, ports, and files post-cancel |
| Immediate re-run after failure | No duplicate jobs, no lingering ports/locks |
| Filenames/logs with spaces | Proper quoting; no split-argument errors |

**Never test by signaling arbitrary system PIDs.** Use only test workers created by the exercise and verify process scope, ideally inside a test sandbox/container.

A good test can check process counts **before, during, and after** execution, yet conclusions must rely on **verified handles/PIDs or isolated scopes**. Never rely solely on `ps | grep name`: colliding names and PID reuse can mislead.

## 33. Diagnostic Procedure When a Script Exits Yet Work Keeps Running

When encountering leftover workers, inspect in order:

1. **Identify environment:** Bash, POSIX `sh`, PowerShell, WSL, container, or which CI runner? Are job control, init/supervisors, or signal limits present?
2. **Identify spawn site:** `&`, `Start-Job`, `Start-Process`, background pipeline, process substitution, or native binary forking itself?
3. **Identify lifecycle owner:** should the script wait for the task, or was it intentionally handed off to a service manager?
4. **Check handles:** immediately upon spawn, were `$!`, job objects, or Process handles saved? Were they overwritten or out of scope?
5. **Check waiting:** are `wait`/`Wait-Job`/`WaitForExit()` actually called? Are exit codes and errors collected per worker?
6. **Check cancellation:** did `SIGINT`/`SIGTERM` reach the **right processes**? Was a cleanup handler unregistered or overwritten?
7. **Check descendants:** did the parent spawn helpers/daemons? Do process groups or Job Objects isolate the full workload?
8. **Check timing:** could a worker ignore `SIGTERM` or hang inside cleanup? Are timeouts and escalation defined?
9. **Check resources:** which processes still hold ports, file handles, stdout/stderr pipes, temp files, locks, or logs open?
10. **Check statuses:** were worker errors hidden by background shells or pipelines? Did `wait` fail while the script still ran `exit 0`?
11. **Check runner policy:** on CI/container cancellation, who sends signals, what is the grace period, and what gets forcefully killed?
12. **Check safety:** were every PID/PGID signaled created and verified within owned scope?

In Bash, you can observe non-sensitive identifiers:

```bash
printf 'shell PID=%s, current Bash PID=%s\n' "$$" "$BASHPID"
printf 'worker PID=%s\n' "$worker_pid"
```

`BASHPID` is a Bash variable, not portable to POSIX `sh`; `$$` and `BASHPID` behave differently inside subshells. These values assist diagnostics, **without proving the entire process tree is managed**.

Avoid enabling `set -x` in environments handling secrets without safeguards: execution traces can expose arguments, environment variables, URLs, and tokens in logs.

## 34. Hands-On Exercises

**Exercise 1 — Background work.** Create a Bash script launching `sleep 5 &` and printing `done`. Explain why `done` does not prove the child finished. Practice only with `sleep` you created.

**Exercise 2 — `$!`.** Launch two background `sleep` commands, saving `$!` immediately after each. Why cannot the final `$!` value represent both?

**Exercise 3 — Collecting exit codes.** Run `false &`, then `wait "$pid"`. Write an `if/else` branch so the script returns an error when the child fails.

**Exercise 4 — Multiple workers.** Use a Bash PID array to launch three test workers, wait on each, and count how many failed. Why is `wait` without arguments an incomplete error-aggregation mechanism?

**Exercise 5 — Orphans and zombies.** Explain the difference between a process still running after its parent exits and a terminated process not yet reaped. Why should you never `kill -9` a zombie?

**Exercise 6 — Signals.** Distinguish `SIGINT`, `SIGTERM`, `SIGKILL`, and situations where `trap` cannot run. When should soft shutdown be attempted first?

**Exercise 7 — Cleanup.** Use the `trap EXIT` pattern in Section 11 with a `sleep` worker you created. Verify behavior both when the worker completes normally and when the script is asked to stop.

**Exercise 8 — Trap registration order.** Why must cleanup be registered right as you prepare to spawn workers? What happens if the script fails after launching a child but before installing the handler?

**Exercise 9 — `set -e`.** Run a script with `false &` and `set -e`. Explain why the parent shell might not detect the error without `wait`.

**Exercise 10 — `wait -n`.** In a supporting Bash version, compare waiting sequentially on each PID vs. `wait -n`. Explain why a single `wait -n` does not collect all workers' outcomes.

**Exercise 11 — Process tree.** Draw a process tree containing script, worker, and grandchild. Why does `kill -TERM "$worker_pid"` not guarantee the grandchild stops?

**Exercise 12 — Process groups.** Explain why signaling a negative PGID has a broad scope and should not be used without creating/verifying an isolated group.

**Exercise 13 — Timeouts.** Compare graceful stop with a grace period against immediate forced kill. On systems with GNU `timeout`, explain `--signal` and `--kill-after` without assuming the utility exists on all Unixes.

**Exercise 14 — `nohup`/`disown`.** A team uses `nohup server &` to stop a test server from dying when the script exits. For a test-only server, why is that usually the wrong choice?

**Exercise 15 — `exec`.** With a single foreground server, how does `exec server` help? Why can calling `exec` after spawning multiple workers needing cleanup break the design?

**Exercise 16 — PowerShell jobs.** Create a `Start-Job` returning an object. Use `Wait-Job`, inspect `State`, `Receive-Job`, and `Remove-Job`. State the difference between "job finished" and "job succeeded."

**Exercise 17 — PowerShell timeouts.** Use `Wait-Job -Timeout` with a `Start-Sleep` job, then `Stop-Job` if needed. Why does `Remove-Job` not replace stopping?

**Exercise 18 — PowerShell native processes.** Launch a test process with `Start-Process -PassThru` and wait with `WaitForExit()`. Compare with `Wait-Job`, noting unmanaged descendants.

**Exercise 19 — Containers.** An entrypoint launches two workers and runs as PID 1. Propose mechanisms for `SIGTERM` handling, reaping, and shutdown timeouts. When is an init/supervisor needed?

**Exercise 20 — CI/CD.** A pipeline starts a test server in the background, runs tests, and exits. Design the steps for readiness, testing, log collection, stopping the server, and verifying the port is released.

**Exercise 21 — Pipes held open.** A child/grandchild inherits stdout attached to a log collector. Why can the script exit while the output collector still waits for EOF?

**Exercise 22 — Lock/PID files.** `worker.pid` still exists even though the old process exited. Why can't you trust the PID in the file to kill a new process? Propose a better locking/supervisor mechanism.

**Exercise 23 — Test matrix.** Build a table covering success, child failure, Ctrl+C, SIGTERM, timeout, grandchild, and re-run. For each case, record expected state and how to verify without affecting unrelated processes.

**Exercise 24 — Synthesis design.** Draft an interface design `start → wait → stop → collect` for a tool running two workers, with timeouts, separated stdout/stderr logs, and consistent exit codes. Pick Bash or PowerShell and explain its limitations.

## 35. Key Takeaways

- **A script exiting does not mean all work it spawned has finished.** Every worker must be **waited on, canceled, or explicitly handed off** under a clear ownership policy.
- In Bash, **`&` launches background work; `$!` captures the associated ID; `wait` collects status**. With multiple children, maintain a PID/job list and inspect every result.
- **`wait` without arguments and `set -e` do not replace per-worker error checks.** `pipefail` governs only pipeline status, not the entire process tree.
- **`trap EXIT` assists cleanup without finding/stopping children automatically**, never runs after `SIGKILL`, and does not guarantee all descendants stop.
- **`SIGTERM` is a stop request, not confirmation of stopping**. Reliable shutdown requires waiting, timeouts, and scoped escalation.
- **Process groups/sessions differ from parent–child trees**. Never signal PGIDs or PIDs from untrusted sources.
- **`nohup`, `disown`, and `setsid` detach work**, rather than fixing leftover-process bugs in builds/tests.
- In PowerShell, **`Start-Job` differs from `Start-Process`**. Use `Wait-Job`/`Receive-Job`/`Stop-Job`/`Remove-Job` for jobs, and `Process` handles/`WaitForExit()` for native processes.
- **Windows Job Objects, Unix service managers, container init, and CI supervisors** manage multi-process trees far better than scripts running name-based `kill`.
- **Logs, pipes, ports, locks, and temp files are part of the lifecycle**; unclosed resources often signal an uncleaned worker.
- **Test success, failure, cancellation, timeout, and re-runs** on the exact target interpreter/OS/runner before deployment.

Preventing **leftover work after a script exits** is a problem of **ownership and lifecycle control**, not just appending `&` or calling `kill`. A dependable Bash–PowerShell workflow always knows what work is running, who collects the outcome, when to stop it, and how to verify every resource was handed off or cleaned up.
