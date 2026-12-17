# Recording the Shutdown Sequence, Exit Codes, and Cleanup of a Sample Program

## 1. Lab Objectives

In this lab, you will observe a sample program whose worker processes tasks using temporary resources. You will request the program to stop, record the sequence of lifecycle events, capture the exit code from the parent process, and verify which resources were cleaned up.

The objective is not merely seeing the process disappear. You need to determine:

- At what exact moment was shutdown requested?
- Did the program stop admitting new work before or after starting cleanup?
- Was in-flight work drained, cancelled, or interrupted?
- In what order were workers and dependencies stopped?
- Which cleanup handlers actually executed?
- Which exit code did the parent process observe?
- Which resources were deleted by the application versus reclaimed by the OS?
- Does the outcome change if the process is forcibly terminated?

This lesson belongs to the **Foundational Exercises** chapter of the **RUNTIME_FUNDAMENTALS** module, described as **Understanding Runtime Independent of Programming Language**. Here, "runtime" refers to the runtime of programs and software in general, not specific to one programming language. Accordingly, the exercises focus on process behavior, workers, operating systems, filesystems, and lifecycle contracts; pseudocode illustrates logic implementable in many languages.

Upon completion, you need verifiable evidence: an event log, exit status, before/after resource inventory, and notes on run limitations.

## 2. Deliverables

Create a separate directory for each test run, e.g., `run-01`, and save:

1. **Event log:** lifecycle events in order with timestamps.
2. **Process result:** exit code or termination status observed by the parent process.
3. **Resource inventory:** temporary files/directories before and after shutdown.
4. **Observation notes:** what happened, what did not happen, and what remains inconclusive.
5. **Comparison:** differences between graceful shutdown and forced termination.

Never use production data or processes outside this exercise. Run the sample program inside a temporary directory you created and send stop/kill signals strictly to that sample process.

## 3. Sample Program Model

The sample program consists of:

- **Main process:** initializes resources, receives stop requests, and orchestrates shutdown.
- **Worker:** processes a sequence of jobs with defined durations.
- **Admission gate:** decides whether to accept new jobs.
- **Temporary workspace:** stores job marker files and scratch data.
- **Event logger:** writes lifecycle events to a log.
- **Exit policy:** selects an exit code based on processing and cleanup results.

Normal flow:

~~~mermaid
flowchart TD
    A["Start process"] --> B["Initialize logger and temp workspace"]
    B --> C["Start worker"]
    C --> D["Accept and process work"]
    D --> E{"Stop requested?"}
    E -->|No| D
    E -->|Yes| F["Close admission gate"]
    F --> G["Drain in-flight work"]
    G --> H["Stop worker"]
    H --> I["Close resources"]
    I --> J["Remove temporary artifacts"]
    J --> K["Write cleanup result"]
    K --> L["Exit with status"]
~~~

The program should emit events granular enough to separate requests, starts, completions, and failures. For instance, `worker_stop_requested` differs from `worker_stopped`; `cleanup_started` differs from `cleanup_completed`.

## 4. Defining Lifecycle Events to Record

Use a consistent event set. You may add implementation-specific events, but never change event meanings between runs.

| Event | Meaning |
|---|---|
| `process_started` | Main process started |
| `workspace_created` | Temporary workspace created |
| `worker_started` | Worker is ready |
| `work_admitted` | A work unit was accepted |
| `work_started` | Worker began processing |
| `work_completed` | Work unit completed |
| `shutdown_requested` | Program received stop request |
| `admission_closed` | No longer accepting new independent work |
| `worker_stop_requested` | Worker was asked to stop |
| `in_flight_drained` | Accepted work completed or handled per policy |
| `worker_stopped` | Worker terminated |
| `resource_closed` | Application closed resource/handle |
| `temporary_artifact_removed` | Temporary file or directory deleted |
| `cleanup_completed` | Cleanup steps finished |
| `cleanup_failed` | At least one cleanup step failed |
| `process_exit_decided` | Application selected exit status |
| `child_exit_observed` | Parent process observed child termination |

`child_exit_observed` is logged by the parent process after waiting for the sample process to exit; the sample process cannot reliably log an event after exiting. This separates internal application logs from external evidence.

## 5. Event Log Format

Each event should include:

- Timestamp or elapsed time.
- Sequence number if multiple threads can log concurrently.
- Process ID and thread/worker ID if applicable.
- Event name.
- Operation/job ID if tied to a job.
- Result or error category.

Example:

~~~text
elapsed_ms=0      seq=1  pid=4200 event=process_started
elapsed_ms=4      seq=2  pid=4200 event=workspace_created path=run-01/work
elapsed_ms=12     seq=3  pid=4200 event=worker_started worker=worker-1
elapsed_ms=20     seq=4  pid=4200 event=work_admitted job=job-001
elapsed_ms=21     seq=5  pid=4200 event=work_started job=job-001
elapsed_ms=800    seq=6  pid=4200 event=shutdown_requested source=operator
elapsed_ms=801    seq=7  pid=4200 event=admission_closed
elapsed_ms=802    seq=8  pid=4200 event=worker_stop_requested
elapsed_ms=1050   seq=9  pid=4200 event=work_completed job=job-001
elapsed_ms=1051   seq=10 pid=4200 event=in_flight_drained
elapsed_ms=1053   seq=11 pid=4200 event=worker_stopped worker=worker-1
elapsed_ms=1055   seq=12 pid=4200 event=resource_closed resource=work-file
elapsed_ms=1060   seq=13 pid=4200 event=temporary_artifact_removed
elapsed_ms=1062   seq=14 pid=4200 event=cleanup_completed
elapsed_ms=1063   seq=15 pid=4200 event=process_exit_decided exit_code=0
~~~

Numbers are illustrative. The program is not required to complete in these exact millisecond counts.

### 5.1. Use a Monotonic Clock for Elapsed Time

Wall-clock timestamps help correlate logs with external events, yet can jump if adjusted. To measure durations within one process, use a monotonic clock or appropriate timer API. When logging across processes or machines, include synchronized timestamps and correlation IDs; never assume clocks across hosts match perfectly.

### 5.2. Buffering Can Scramble Observed Log Order

Logs can be buffered in the application, runtime, OS, or log collector. An earlier event may flush after a later one. To keep this exercise simple, flush on every event or use a synchronous logger; document that choice since it affects overhead.

### 5.3. Sequence Numbers and Multiple Workers

Low-resolution timestamps or concurrent threads writing simultaneously can produce identical timestamps. A sequence number issued at a synchronization point establishes recording order. Even then, log order does not automatically prove causal order across different boundaries.

## 6. Describing Program Logic in Pseudocode

The pseudocode below specifies only the exercise contract, independent of any language's APIs:

~~~text
main():
    logger.open()
    log(process_started)

    workspace = create_unique_temp_workspace()
    log(workspace_created)

    admission_gate.open()
    worker.start()
    log(worker_started)

    wait_until(stop_requested OR normal_work_finished)

    begin_shutdown()

    worker.join_until(grace_deadline)

    if worker_is_still_active:
        request_cooperative_cancel()
        wait_until(cancellation_deadline)

    cleanup_result = cleanup_resources()
    exit_code = choose_exit_code(work_result, cleanup_result)

    log(process_exit_decided, exit_code)
    logger.flush_with_timeout()
    process.exit(exit_code)
~~~

`begin_shutdown()` must close the admission gate before waiting on the worker. If gating and in-flight registration can occur concurrently, the implementation must enforce an atomic state transition so work cannot slip in after draining starts.

## 7. Which Resources Should the Sample Program Manage?

Select simple, safe resources:

| Resource | When created | Expected cleanup |
|---|---|---|
| Temporary workspace | At startup | Removed after worker stops |
| Work file | Upon receiving a job | Handle closed, then deleted or marked complete |
| Worker thread/task | At startup | Stop requested and joined/awaited |
| Timer | When scheduling jobs | Unfired timers cancelled |
| Log file | At startup | Flushed and handle closed |
| Local socket if any | When opening listener | Stop accepting and close socket |

No database or network dependencies are needed on the first pass. Expand the exercise after mastering the local lifecycle.

### 7.1. Creating a Separate Workspace

Give each run a unique folder, e.g.:

~~~text
exercise-output/
  run-01/
    app.log
    work/
      job-001.tmp
~~~

Place the log outside the directory the program will delete so you can read logs after cleanup. Record workspace contents before running, and check remaining files afterward.

### 7.2. Never Share Filenames Across Runs

If multiple runs share `work.tmp`, an old process could delete a new process's file or mix outputs. Use unique run IDs or separate folders per run.

## 8. Defining Sample Program Exit Codes

An exit code is the value a process returns to its parent/supervisor upon exit. The common convention uses `0` for success and non-zero for failure, though exact meanings are defined by the program and environment.

For this exercise, define an explicit mapping table:

| Sample exit code | Meaning |
|---:|---|
| `0` | Work and cleanup completed per policy |
| `2` | Invalid input or configuration |
| `3` | Main work failed |
| `4` | Cleanup failed |
| `5` | Failed to drain within exercise deadline |

This is a convention specific to the sample program, not a universal error code set across all OSes or runtimes. If both main work and cleanup fail, define precedence—for example, preserving the primary work error code while logging cleanup failure separately, or returning a documented composite code.

### 8.1. Exit Codes Do Not Replace Event Logs

Exit code `4` tells you only that the program exited along the defined cleanup-failure branch. It does not reveal which file was left behind or which step failed. You still need detailed logs and resource state inspection.

### 8.2. Processes Terminated by Signals

Some Unix-like shells represent signal-terminated processes via conventions such as `128 + signal number`; other shells and platforms represent them differently. Windows also has its own termination statuses. Never apply a single formula blindly across every environment.

### 8.3. Separating Child Exit Status from Control Command Exit Status

A command sending a signal might succeed while the child has not yet exited, or fail because the child already exited. You must `wait`/join the process before recording the child's exit status. The exit status of the `kill` command is not the sample program's exit code.

## 9. Exercise 1: Normal Run and Baseline Capture

The goal is knowing what the program does without abnormal shutdown requests.

1. Create folder `run-01`.
2. Launch the program with a finite number of jobs.
3. Wait for natural completion.
4. Capture exit code from the parent process.
5. Read the event log.
6. Inspect the temporary workspace and files.

Expected results:

- `process_started` and `worker_started` appear.
- Every admitted job has a corresponding outcome.
- Cleanup is logged.
- Exit code is `0` if work and cleanup succeeded per sample contract.
- Temporary artifacts are deleted or moved to completed status per policy.

Save this baseline to compare against subsequent shutdown runs.

## 10. Exercise 2: Requesting Graceful Shutdown While Worker Is Busy

The goal is observing the ordering of admission close, draining, and cleanup.

1. Launch the program with a job long enough to catch mid-flight.
2. Confirm `work_started` has appeared.
3. Send the stop request supported by the program.
4. Wait for the process to exit.
5. Capture exit status from the parent.
6. Read the event log and inspect the workspace.

Expected logical sequence:

~~~text
shutdown_requested
admission_closed
worker_stop_requested
work_completed OR work_cancelled
in_flight_drained
worker_stopped
resource_closed
temporary_artifact_removed
cleanup_completed
process_exit_decided
child_exit_observed
~~~

Certain events may be omitted if the program lacks that resource type. What matters is that no new independent work is admitted after `admission_closed`, and resources are never closed while workers still use them.

### 10.1. If In-Flight Requests Still Finish

That is graceful draining when the program lets in-flight work complete within a grace period. Record elapsed time from `shutdown_requested` to `work_completed` and total shutdown duration.

### 10.2. If Requests Are Cancelled

Verify cancellation was logged, active resources were released, and job state was saved/requeued per policy. Never treat `worker_stop_requested` as proof the worker has stopped.

## 11. Exercise 3: Capturing Exit Codes from the Parent Process

A sample process cannot always write its final status to logs. The parent process/supervisor is where child exit is observed and exit codes are captured.

### 11.1. POSIX Shell Example

Suppose the sample program executable is `./sample-program`:

~~~sh
./sample-program --work-ms 3000 --temp-dir "./run-02/work" \
  > "./run-02/app.log" 2>&1
child_status=$?
printf 'child_exit_status=%s\n' "$child_status" \
  >> "./run-02/parent.log"
~~~

Capture `$?` immediately after the measured command because the next shell command overwrites it.

### 11.2. PowerShell Example

~~~powershell
& .\sample-program.exe --work-ms 3000 --temp-dir .\run-02\work `
  *> .\run-02\app.log
$childStatus = $LASTEXITCODE
"child_exit_status=$childStatus" |
  Add-Content .\run-02\parent.log
~~~

`$LASTEXITCODE` holds the exit code of the last native executable run. If the program runs via a wrapper script, verify whether the wrapper forwards the child's exit code.

### 11.3. Recording Both Sides

Compare:

- `process_exit_decided` in the application log.
- `child_exit_observed` in the parent log.

If the application logged choosing exit code `0` yet the parent observed another termination status, check for crashes/force-kills after logging, wrapper scripts, shell semantics, or finalization errors.

## 12. Exercise 4: Verifying Successful Cleanup

Before running, build a resource inventory:

~~~text
run-03/work/
    job-001.tmp
    job-002.tmp
~~~

After graceful shutdown, verify:

- Have file handles been closed?
- Have workers terminated?
- Which temporary files were deleted?
- Does the workspace folder remain?
- Were logs flushed and readable?
- Are any child processes still alive?

If the program deletes the whole workspace, keep logs outside that workspace. If policy preserves completed artifacts for auditing, distinguish intentionally kept files from leftover temporary files.

### 12.1. Partial Cleanup Failure

You can add a test flag such as `--simulate-cleanup-error` so one cleanup step returns a controlled error. No need to alter system directory permissions or delete real data.

Observe:

- Does `cleanup_failed` log the failing resource/step name?
- Do remaining independent cleanup steps still run?
- Does the exit code follow the defined mapping?
- Are leftover resources reported for recovery?

A cleanup failure must not be masked with exit code `0` when the program's contract requires successful cleanup.

## 13. Exercise 5: Forced Termination in a Test Environment

The goal is comparing against graceful shutdown. Run this only on the sample process you just launched in the exercise directory. Never send force-kill to system processes or other applications.

### 13.1. POSIX Shell: Stopping Only the Sample Process PID

Example running in background and sending `SIGKILL` strictly to the saved PID:

~~~sh
./sample-program --work-ms 30000 --temp-dir "./run-04/work" \
  > "./run-04/app.log" 2>&1 &
sample_pid=$!

# Confirm this is the PID of the sample process from this run.
kill -KILL "$sample_pid"
wait "$sample_pid"
child_status=$?

printf 'child_termination_status=%s\n' "$child_status" \
  >> "./run-04/parent.log"
~~~

`SIGKILL` prevents the process from running signal handlers or graceful cleanup. If the process had already exited before the kill command, sending the signal may error; record that fact instead of treating it as a successful forced termination.

### 13.2. Windows PowerShell

With the sample executable launched and its process object retained:

~~~powershell
$p = Start-Process -FilePath ".\sample-program.exe" `
  -ArgumentList @("--work-ms", "30000", "--temp-dir", ".\run-04\work") `
  -PassThru

# Verify $p is the newly spawned sample process before force stopping.
Stop-Process -Id $p.Id -Force
$p.WaitForExit()
"child_termination_status=$($p.ExitCode)" |
  Add-Content .\run-04\parent.log
~~~

Exit status details and process object properties may vary by PowerShell/Windows version. If `ExitCode` is unavailable after waiting, use the process wait/exit-code mechanism appropriate to your version and note the status source.

### 13.3. Expected Outcome

- The application log may cut off abruptly and lack `cleanup_completed`.
- The parent can still observe child exit and save termination status.
- The OS reclaims process-owned memory, threads, and handles upon actual process exit.
- Temporary files on disk may remain because the application never ran deletion.
- Child processes or remote operations have separate lifecycles and may continue.

Do not conclude from a log file alone. Cross-check parent status, filesystem, and process tree.

## 14. Comparing Graceful Shutdown and Forced Termination

Fill this table with actual run results:

| Evidence | Graceful shutdown | Forced termination |
|---|---|---|
| `shutdown_requested` | Recorded if stop requested | May be absent |
| `admission_closed` | Expected present | May be absent |
| In-flight work | Drained/cancelled per policy | May be interrupted mid-flight |
| `worker_stopped` | Expected if join completes | May not be logged |
| `cleanup_completed` | Expected if cleanup succeeds | Usually absent |
| Parent exit status | Per application exit policy | Per OS/shell termination semantics |
| Temp files | Per cleanup policy | May remain |
| Process-owned handles | Application closes, OS reclaims remainder | OS reclaims on process exit |
| Remote operations | Per shutdown/cancel protocol | May continue or have unknown outcome |

### 14.1. Never Assume Forced Termination Leaves Everything Behind

The OS typically reclaims resources bound strictly to the process. This exercise focuses on artifacts that can outlive the process such as files, child processes, remote operations, or durable state.

### 14.2. Never Assume Graceful Shutdown Always Completes

Grace periods can expire, dependencies can hang, or cleanup can fail. One successful graceful run does not prove every shutdown will succeed.

## 15. Reading Exit Codes Alongside Event Logs

The exit code is a summary result; the event log explains the steps leading to it.

| Observation | Interpretation to verify |
|---|---|
| Exit `0`, cleanup completed | Work and cleanup met sample policy |
| Exit `3`, work failed | Primary work failed; inspect job/error events |
| Exit `4`, cleanup failed | One or more resources remain; inspect inventory |
| Exit `5`, drain timeout | In-flight work or worker failed to stop within deadline |
| Parent sees signal/termination status | Process may have exited outside normal exit path |
| No exit event in app log | Possibly force-killed, crashed before flush, or log lost |

An exit code does not describe full resource state. Conversely, a cleanup log might say succeeded while the process still fails afterward before exiting. Always inspect both sides.

## 16. Determining Event Order and Causal Relationships

Ask specific questions:

1. Did `admission_closed` occur before workers stopped?
2. Did any `work_admitted` occur after `admission_closed`?
3. Does every admitted job have a final outcome?
4. Did workers stop before resources they used were closed?
5. Did `temporary_artifact_removed` happen after file handles closed?
6. Did `cleanup_completed` precede `process_exit_decided`?
7. Did the parent observe exit status after the child terminated?

When multiple workers log concurrently, timestamps may collide. Use sequence numbers or trace/span relationships to establish ordering. Never infer causality solely from two log lines having close timestamps.

## 17. Separating Application Cleanup from OS Reclamation

| Resource | Application cleanup | OS/platform behavior after process exit |
|---|---|---|
| Process-private memory | May free early | Reclaims address space on process exit |
| Process threads | Requests stop/join | Stops executing once process terminates |
| File descriptors/handles | Explicitly closed and logged | Closes process-held references on exit |
| Temporary files | Deleted or published | Usually not auto-deleted from disk |
| App-created PID/lock markers | Deleted or updated | Usually unaware of app marker semantics |
| Child processes | Stopped/joined per tree policy | May continue depending on OS and supervisor |
| Remote transactions | Committed/rolled back/queried | Remote service manages transaction independently |
| Distributed leases | Explicitly released | Leases may expire per protocol |
| Received messages | Acked/released/checkpointed | Broker applies delivery/visibility semantics |

This is a general classification; exact semantics depend on OS, resource APIs, and external services.

## 18. Parent Process Recording and Verification

The parent process or supervisor should record:

- Child PID or process identity.
- Start time and observed exit time.
- Exit code/termination status.
- Stop command or trigger reason sent.
- Wait timeout and result.
- Remaining child processes if any.

### 18.1. Parent Is an Independent Observation Source

If a child crashes before flushing logs, the parent can still confirm the child terminated and capture the OS-returned exit status. This provides evidence independent of application logs.

### 18.2. Wrappers Can Alter Exit Status

If a process launches via a script, service manager, or container entrypoint, the wrapper may catch errors, rewrite codes, or fail to propagate child status. Record child status and wrapper status separately.

### 18.3. Exit Codes Lack One Universal Error Space

Meanings of `2`, `3`, and `4` in this lesson are defined by the sample program. Signal termination, NTSTATUS, and application exit codes should not be merged into one convention unless the platform itself does so.

## 19. Lab Result Recording Table

Copy and fill out this table for each run:

| Field | Value |
|---|---|
| Run ID | `run-01` |
| Build/version |  |
| OS/runtime/platform |  |
| Stop method | Normal / graceful / forced |
| Shutdown requested at |  |
| Admission closed at |  |
| Last work completed at |  |
| Cleanup completed at |  |
| Child exit status |  |
| Parent wait result |  |
| Temp files remaining |  |
| Child processes remaining |  |
| Cleanup errors |  |
| Conclusion |  |

### 19.1. Recording Run Conditions

Record worker count, job duration, grace period, resource limits, and stop trigger. Without these, two runs using the same binary may run under different conditions.

### 19.2. Recording Unobserved Events

If an event does not appear, record `not observed` rather than assuming the event definitely did not occur. Logs might have been buffered, truncated, or uninstrumented.

## 20. Extension Exercise: Cleanup Failure with Controlled Exit

Enable simulation of a failed cleanup step:

1. Let the worker finish its work.
2. Close the admission gate.
3. Stop the worker.
4. Make deleting one temporary file return a simulated error.
5. Continue cleaning up remaining independent resources.
6. Log `cleanup_failed` with the resource and error category.
7. Choose exit code per the defined policy.
8. Parent records child exit status.

Questions:

- Which file remained?
- Were other resources cleaned up?
- Does the exit code reflect work failure or cleanup failure?
- Can a subsequent run identify and clean up leftover files?
- Can cleanup be retried without corrupting valid results?

## 21. Extension Exercise: Crash During a Remote Operation

If adding a dependency, create a mock service accepting an `operation_id` and persisting operation state in a separate store. Have the client process send a request and terminate before receiving the response.

After restart:

- Look up the operation by ID.
- Check whether the remote side effect committed.
- Retry with the same idempotency key if the contract supports it.
- Verify no duplicate side effects were created.

The goal is demonstrating that client process death does not automatically roll back server-side operations.

## 22. Common Lab Pitfalls

| Mistake | Why it misleads | Fix |
|---|---|---|
| Sending kill to the wrong PID | Can stop an unrelated process | Save and verify the sample's PID/Process object |
| Reading `$?` after other commands | Overwrites the measured exit status | Capture right after child command or `wait` |
| Reading `kill`'s exit status as the child's | That is the signal-sending command's result | Wait on child and read child status |
| Putting logs inside the cleaned-up directory | Logs disappear with the workspace | Store logs in the outer run folder |
| Reading only logs without checking the filesystem | May miss leftover files | Take before/after inventories |
| Treating `worker_stop_requested` as stopped | Stop request does not prove completion | Wait for join/await and `worker_stopped` event |
| Using `sleep` to force ordering | Timing gives no synchronization guarantee | Use events/conditions and sequences |
| Treating exit code `0` as all external work committed/rolled back | Exit status does not describe all dependencies | Query external operation/resource states |
| Omitting platform/version | Exit semantics and process handling differ | Record environment for every run |
| Force-killing before verifying sample PID | Risks affecting unrelated processes | Terminate only lab-spawned processes |

## 23. Self-Assessment Questions

1. Why must `shutdown_requested` be distinct from `worker_stopped`?
2. Why must the admission gate close before draining?
3. Why must the parent collect exit status after waiting for the child?
4. Is the exit status of the signal-sending command the same as the child's exit status?
5. Why can forced termination lose the `cleanup_completed` event?
6. Which resource types does the OS typically reclaim on process exit?
7. Why can temporary files remain even after file handles are closed?
8. Does parent death guarantee child processes die too?
9. Does a client timeout prove a remote operation did not commit?
10. Why run multiple trials and record the environment for comparison?

## 24. Completion Criteria

You have completed this lab when you can:

- Diagram or explain the sample process lifecycle.
- Record events in verifiable order.
- Distinguish stop request, worker stopped, and process exited.
- Properly capture child exit status from the parent.
- Identify which resources are cleaned up by the application versus reclaimed by the OS.
- Compare resource inventories after graceful versus forced termination.
- Explain single-run limitations and platform differences.
- Propose recovery steps for leftover files, child processes, or remote operations.

Runs need not have identical timestamps or exit statuses. What must stay consistent are the contracts and invariants: no new work admitted after admission close; resources never closed while still used by workers; exit status collected from the right process; and forced termination never confused with graceful cleanup.

## 25. Mental Model for Shutdown Sequence, Exit Codes, and Cleanup

~~~text
             START SAMPLE PROCESS
                     |
             RECORD BASELINE STATE
                     |
             RUN WORKER / CREATE TEMP
                     |
              REQUEST SHUTDOWN
                     |
             CLOSE ADMISSION GATE
                     |
              DRAIN / STOP WORKER
                     |
             CLEANUP APPLICATION RESOURCES
                     |
              SELECT APPLICATION EXIT CODE
                     |
                 PROCESS EXIT
                     |
             PARENT WAITS / RECORDS STATUS
                     |
              INSPECT REMAINING RESOURCES
                     |
             COMPARE WITH FORCED STOP RUN
~~~

This lab distinguishes three forms of evidence: the **event log** showing the sequence recorded by the application, the **exit status** showing how the parent observed termination, and the **resource inventory** showing which resources persisted afterward. No single source describes the entire shutdown.

When inspecting any program runtime, identify **who requested shutdown, when admission closed, which work was in-flight, how workers terminated, which cleanup steps succeeded or failed, which status the parent received, and which resources remained**. Comparing graceful shutdown against forced termination in an isolated environment builds understanding of lifecycles, OS resource reclamation, and recovery for programs and software in general, independent of any specific programming language.
