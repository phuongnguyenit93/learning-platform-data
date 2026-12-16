# Handling Worker Failures, Disconnections, or Incomplete Termination

In a test session distributed across multiple workers, each worker receives a unit of work such as a test class, shard, API group, or dataset. This distribution shortens runtime, but introduces an operational problem: a worker can crash, disconnect, be reclaimed by the runner, time out, be cancelled, or finish processing without being able to report results back to the coordinator.

The coordinator cannot conclude a worker is dead merely because heartbeats pause briefly. The worker may be experiencing a garbage collection pause, CPU saturation, a transient network drop, or continue executing while the control channel is broken. If the coordinator spins up a replacement worker too early, two workers may process the same shard simultaneously, overwrite artifacts, or mutate the same test data. If the coordinator waits indefinitely, the entire test run can hang.

A reliable recovery mechanism must persist work state durably, detect workers that are no longer making progress, grant time-bounded ownership, save checkpoints and evidence, and decide whether to retry or terminate per policy. Because a worker may have already executed side effects before disconnecting, reassigning work must be safe for repeated execution or include a reconciliation step before retrying.

## Learning Outcomes

After this lesson, learners can:

- Distinguish between failed, disconnected, stalled, cancelled, and completed workers.
- Design state lifecycles for tasks, workers, and individual attempts.
- Use heartbeats, timeouts, and leases to detect workers unable to make progress.
- Prevent stale workers from continuing to write results after ownership has been reassigned.
- Design checkpoints and artifacts so work can be resumed or reconciled.
- Choose retries by failure type, cap attempt counts, and use backoff with jitter.
- Ensure reassigned work does not produce duplicate side effects.
- Handle indeterminate outcomes when a worker dies between writing data and reporting completion.
- Collect logs, reports, exit codes, and metadata for traceability.
- Test crash, network loss, timeout, retry, and cancellation scenarios.

## 1. Types of Abnormal Worker Termination

A worker can fail to complete in many ways. Each type requires a different response; collapsing everything into a `FAILED` state easily leads to wrong retries or lost evidence.

| Scenario | Symptom | Interpretation and Response |
|---|---|---|
| Failed | Process exits with a failure exit code or worker reports an explicit error | Classify the error, then decide whether to retry or terminate |
| Disconnected | Control channel drops, heartbeats stop | Insufficient proof that the worker stopped; transition to a suspect state and inspect lease |
| Stalled | Process is alive but making no progress | Inspect logs, progress, thread dumps, and deadlines |
| Timed out | Exceeds task or attempt deadline | Send cancellation request, wait grace period, then revoke ownership |
| Cancelled | Operator or coordinator requests stop | Cancel cleanly, collect state, and do not auto-retry unless permitted by policy |
| Interrupted | Runner or process killed mid-execution | Determine last checkpoint and side-effect state |
| Completed without report | Tests ran, but worker died before sending results | Reconcile durable reports/artifacts before re-running |
| Duplicate worker | More than one worker claims the same task | Use leases, fencing tokens, and write constraints to block stale workers |

### 1.1. Failed Is Not the Same as Disconnected

If a worker sends a structured failure notification and the coordinator receives it, the failed state has evidence. If connectivity merely drops, the coordinator does not yet know whether the worker stopped. The worker may still be running and writing to the database or filesystem.

Therefore, when heartbeats drop, move the task into a suspect state such as `SUSPECT` or `RECOVERING` instead of immediately marking `FAILED` and restarting. Inspect the lease, process/runner status, and whether results can be collected from another channel.

### 1.2. Stalled Is Not Necessarily a Crash

A worker may emit no progress updates while running a long test, waiting on an external service, or pausing for GC. Heartbeats prove only that the worker is reachable, not necessarily that tests are advancing. Conversely, a worker may continue making progress while its heartbeat thread is blocked by thread starvation.

Monitor separately:

- **Liveness:** whether the worker still responds to coordination.
- **Progress:** whether completed tests, steps, or checkpoints are advancing.
- **Deadline:** whether the task remains within its time budget.
- **Resource health:** whether CPU, memory, disk, network, and dependencies are healthy.

## 2. State Model for Tasks and Attempts

A task is a logical unit of work to complete. An attempt is one execution of a task by a worker. A task can have multiple attempts if an earlier one fails and policy permits retries.

Separate task state from worker state. A worker may become idle after a previous task failed; a task may succeed even if the worker process disconnects immediately afterward.

### 2.1. Reference Task States

| State | Meaning |
|---|---|
| QUEUED | Waiting to be assigned to a worker |
| CLAIMED | A worker has acquired processing ownership |
| RUNNING | Attempt has started and is executing |
| RECOVERING | Worker lost signal or attempt requires reconciliation |
| RETRY_WAIT | Eligible for retry, waiting through backoff |
| SUCCEEDED | Results verified and durably recorded |
| FAILED | Retry budget exhausted or non-retryable failure |
| CANCEL_REQUESTED | Stop requested |
| CANCELLED | Stopped and terminal state recorded |
| TIMED_OUT | Deadline expired and reclamation finished |
| UNKNOWN | Outcome could not be safely determined after reconciliation |

Not every system needs all states. What matters is having state transitions governed by explicit rules, preconditions, and evidence.

### 2.2. Attempt State

Each attempt should track:

- Stable Task ID.
- Distinct Attempt ID.
- Worker ID and process/runner ID.
- Claim, start, last heartbeat, and end timestamps.
- Lease expiry or fencing token.
- Last checkpoint.
- Exit code and failure category.
- Artifact/log/report paths.
- Cleanup status.

Task ID identifies the logical work; Attempt ID identifies one execution. Never share one ID across retries, or separating logs, artifacts, and results per run becomes difficult.

### 2.3. Conditional State Transitions

The coordinator should use atomic updates or compare-and-set to prevent two controllers from mutating the same task simultaneously. For example, only the worker holding the current lease may transition a task from `RUNNING` to `SUCCEEDED`.

Never update state with unconditional overwrites. An old worker may send a late result after the task has already been assigned to a new attempt. Without checking ownership/version, old results can overwrite newer ones.

Reference lifecycle diagram:

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> CLAIMED
    CLAIMED --> RUNNING
    RUNNING --> SUCCEEDED
    RUNNING --> RECOVERING: heartbeat timeout
    RUNNING --> CANCEL_REQUESTED: cancel
    RECOVERING --> SUCCEEDED: report reconciled
    RECOVERING --> RETRY_WAIT: safe to retry
    RECOVERING --> UNKNOWN: unclear side effects
    RETRY_WAIT --> CLAIMED: assign new attempt
    RUNNING --> FAILED: non-retryable error
    RUNNING --> TIMED_OUT: deadline and reclamation complete
    CANCEL_REQUESTED --> CANCELLED: worker stopped
    CANCEL_REQUESTED --> RECOVERING: lost contact
    FAILED --> [*]
    SUCCEEDED --> [*]
    CANCELLED --> [*]
    TIMED_OUT --> [*]
    UNKNOWN --> [*]
~~~

## 3. Heartbeats, Timeouts, and Leases

A heartbeat is a periodic signal a worker sends to the coordinator to indicate it is still active. Heartbeats often carry attempt status, checkpoints, or progress counts.

Conceptual payload example:

~~~json
{
  "taskId": "suite-api-03",
  "attemptId": "attempt-2",
  "workerId": "runner-7",
  "sequence": 18,
  "completedTests": 42,
  "totalTests": 80,
  "checkpoint": "test-class-AccountApiTest",
  "sentAt": "2026-12-11T04:30:00Z"
}
~~~

Monotonically increasing sequence numbers help the coordinator ignore late-arriving old heartbeats. Timestamps aid investigation, but should not be the sole source of truth if machine clocks skew.

### 3.1. Choosing a Heartbeat Interval

Heartbeat frequency must balance fast detection against coordination load. Sending too frequently floods the coordinator and network with unnecessary messages. Sending too infrequently delays detecting disconnected workers.

A policy can start with:

- Heartbeats every 10 to 30 seconds for workers with long tasks.
- Marking a worker `SUSPECT` after several missed heartbeat intervals.
- Waiting an additional grace period before revoking the lease.
- Setting separate deadlines for individual tasks and the overall run.

These are only starting points. Adjust for latency, JVM pause times, runner load, and test SLAs. Never apply one fixed number across all worker types.

### 3.2. Leases as Time-Bounded Ownership

A lease grants a worker ownership of a task for a bounded period. The worker must renew its lease while still active. If the lease expires and the coordinator verifies the old attempt no longer holds write permission, the task can be reassigned.

Leases prevent tasks from being held forever when workers crash. However, an expired lease does not prove the old process stopped. A worker may experience a network partition, reconnect later, and keep executing.

### 3.3. Fencing Tokens Prevent Late Writes from Stale Workers

Each time ownership is granted, the coordinator issues a monotonically increasing fencing token or generation. A worker may write checkpoints or results only while its token remains current.

Example:

| Attempt | Worker | Fencing Token | Write Permission |
|---|---|---:|---|
| 1 | runner-A | 41 | Valid before lease revocation |
| 2 | runner-B | 42 | Valid after new ownership granted |
| 1 sends late result | runner-A | 41 | Rejected because token is stale |

Fencing tokens work only if the storage layer enforces the token on writes. Saving a token in the coordinator without checking it at the database or artifact store does not stop a stale worker from mutating external resources.

If the underlying system lacks native fencing, use a generation/version column on the task record with conditional atomic updates. For external side effects, use idempotency keys or dedicated reconciliation checks.

## 4. Claiming Tasks and Preventing Duplicate Assignment

Coordinators usually maintain a queue or task table. Task claiming must be atomic so two workers cannot claim the same pending task.

### 4.1. Atomic Claiming

One implementation is updating a task from `QUEUED` to `CLAIMED` only if its current status is still `QUEUED`:

~~~sql
UPDATE test_tasks
SET status = 'CLAIMED',
    worker_id = :workerId,
    attempt_id = :attemptId,
    lease_until = :leaseUntil,
    fencing_token = fencing_token + 1
WHERE task_id = :taskId
  AND status IN ('QUEUED', 'RETRY_WAIT');
~~~

The coordinator checks the updated row count. If 1, the worker owns the claim; if 0, another worker already took it or its status is no longer eligible. Incrementing the token and recording ownership must happen in a single transaction or equivalent atomic operation.

### 4.2. Do Not Rely on Single-Delivery Queues

Queues can deliver messages twice, consumers can crash before acking, or visibility timeouts can expire. Design with the assumption that task dispatch has at-least-once semantics. Workers must verify the current task/attempt before executing.

A message queue is only a wake-up mechanism; durable task state in storage is the source of truth. When a worker receives a message, it must claim the task atomically rather than assuming message receipt equals ownership.

### 4.3. Task ID and Attempt ID

Task IDs should stay constant across retries to identify the same logical work. A new Attempt ID is generated on each re-execution. Artifact paths should include both, for example:

~~~text
artifacts/<run-id>/<task-id>/<attempt-id>/
~~~

That way, artifacts from an earlier attempt are never overwritten by a later attempt, allowing runs to be compared.

## 5. Checkpoints and Progress Recovery

A checkpoint is a durable marker indicating which part of a task has completed. It tells the coordinator where execution can resume or whether the entire task must re-run.

Checkpoints should include:

- Task ID and Attempt ID.
- Current fencing token or generation.
- Identifier of the completed step, test class, or test case.
- Timestamp and status.
- Associated artifacts or outputs.
- Verification metadata such as checksums if integrity checks are needed.

### 5.1. Choosing Checkpoint Granularity

Checkpoints that are too coarse increase wasted work when a worker dies. Checkpoints that are too fine add I/O overhead and complexity.

Examples:

- A worker running a short test class: checkpoint after the class finishes.
- A worker running a shard of hundreds of tests: checkpoint after each class or test batch.
- A task processing large files: checkpoint per file or batch.
- An end-to-end test with hard-to-reverse side effects: use explicit business state checkpoints, not just step counters.

Mark a checkpoint complete only after its corresponding outputs are durably persisted and verified. Updating the checkpoint before writing the report can cause the coordinator to skip unsaved work.

### 5.2. Checkpoints Are Not Final Results

Checkpoints measure progress; they do not prove the overall task succeeded. The coordinator transitions a task to `SUCCEEDED` only when a valid final result, complete report, and all checks pass.

A worker might checkpoint every test class yet fail before uploading the aggregated report or running cleanup. Define explicit final completion criteria.

### 5.3. Recovering from a Checkpoint

When a worker disconnects:

1. Read the latest committed checkpoint.
2. Verify that corresponding artifacts exist and are intact.
3. Identify steps that produced side effects.
4. Determine whether the task can resume from the checkpoint or must re-run.
5. Issue a new attempt and a new fencing token.
6. Keep the same run/task identity with the new attempt identity.
7. Record clearly which parts were resumed and which were re-executed.

Never resume from a checkpoint based solely on file existence. A file may be partially written or belong to a stale attempt. Require completion markers, checksums, or commit states.

## 6. Classified Retries

Retries fit transient, recoverable errors. They are not a solution for every test failure.

| Error Type | Example | Action |
|---|---|---|
| Transient infrastructure error | Runner disconnected, registry timeout, service restart | May retry after verifying state |
| Worker crash | Process killed or abnormal JVM exit | Reconcile artifacts/side effects, then retry if safe |
| Test assertion failure | Actual output differs from expected | Record failure; do not auto-retry to turn it into a pass |
| Test timeout | Test exceeded deadline | Reclaim worker, investigate; retry only if policy allows infrastructure-induced timeouts |
| Missing configuration | Missing JDK, secret, or endpoint | Fail fast and fix config; retrying will not help |
| Dependency unavailable | Repository/service unreachable | Bounded retries with backoff if transient |
| Data conflict | Namespace or account already in use | Provision isolated data or reconcile before retrying |
| Indeterminate outcome | Worker died after side effects but before reporting | Move to `UNKNOWN` and reconcile before re-running |

### 6.1. Capping Retry Attempts

Set maximum retries per task type. A normal test task may permit one or two infrastructure retries to gather additional evidence, whereas assertion failures should not be automatically retried as transient errors.

Store attempt counts and retry reasons. Once the limit is exceeded, transition to `FAILED` or `UNKNOWN` depending on result certainty. Never place tasks into unbounded retry loops.

### 6.2. Exponential Backoff and Jitter

When multiple workers fail against a shared service, simultaneous retries can create traffic spikes. Exponential backoff increases wait intervals gradually; jitter spreads retry timings:

~~~text
delay = random(0, min(maxDelay, baseDelay * 2^attempt))
~~~

Respect `Retry-After` headers when provided by services. Maintain an overall task/run deadline so retries do not extend execution indefinitely.

### 6.3. Do Not Retry Deterministic Test Failures

If a test assertion fails because the product returned wrong results, re-running usually adds log noise and can hide flaky behavior. Preserve the first failure as primary evidence. If policy permits retries to diagnose flakiness, the final outcome must state that the first attempt failed and a later attempt passed; never erase attempt history.

### 6.4. Retry with Same Intent, New Attempt

When retrying the same task, keep the same Task ID and run identity for traceability. Generate a new Attempt ID. Repeatable side effects must use a stable idempotency key tied to the task/business operation, not a fresh key per attempt.

## 7. Idempotency and Side Effects When Workers Re-Run

A worker can die after creating data, publishing messages, or calling APIs, yet before recording its result. The coordinator cannot tell from missing reports alone whether side effects occurred.

### 7.1. Separating Safe vs. Unsafe Operations on Repeat

Examples:

| Operation | Safe to Re-Run? | Conditions |
|---|---|---|
| Compiling source | Usually yes | Build outputs are isolated and overwritable |
| Running pure tests without side effects | Usually yes | Fixtures and environment are reset |
| Creating test records | Conditionally | Use dedicated business keys/namespaces or idempotent upserts |
| Sending messages | Not by default | Requires stable message IDs and consumer deduplication |
| Calling payment creation APIs | Not by default | Target API supports idempotency keys and status lookup |
| Deleting test data | Conditionally | Deletes only namespaces owned by the current attempt |
| Uploading artifacts | Conditionally | Attempt-scoped paths or version-conditional uploads |

### 7.2. Using Stable Idempotency Keys

A side effect belonging to the same logical task should carry a key tied to the task/business operation. If a worker retries the same intent, the key stays constant so downstream systems recognize duplicate requests.

Do not use Attempt ID as the idempotency key if retries must be treated as the same business action. Attempt ID changes across retries; business keys must stay stable across attempts of the same intent.

### 7.3. Namespacing Data by Run and Attempt

Test data can be partitioned by run ID, task ID, and attempt ID. If retries need to resume or reconcile prior data, task/run-scoped namespaces can keep logical data stable while technical artifacts stay separated by attempt.

Example:

~~~text
test-data/<run-id>/<task-id>/
artifacts/<run-id>/<task-id>/<attempt-id>/
~~~

Cleanup rules must know which run and attempt own the data. Stale workers must never delete data owned by a newer attempt.

## 8. Worker Dying Between Writing Reports and Reporting Completion

This is one of the trickiest scenarios. A worker may finish running tests and write its report, then get killed before sending the `COMPLETED` message. The coordinator observes only that heartbeats disappeared.

Do not immediately re-run by default. First inspect artifacts and durable state.

### 8.1. Commit-Style Artifact Writing

A safer workflow:

1. Worker writes the report to a temporary file in the attempt's directory.
2. Flush and close the file.
3. Compute a checksum or validate report structure.
4. Rename the temporary file to the final name using an atomic rename if supported by the filesystem.
5. Write a completion marker containing task, attempt, fencing token, and checksum.
6. Send the completion notification to the coordinator.

Illustrative layout:

~~~text
attempt-2/
  junit.xml.tmp
  junit.xml
  completion.json
  worker.log
~~~

The coordinator treats the report as complete only when the marker is valid, checksums match, and the attempt still holds valid ownership. Atomic renames have filesystem-dependent limits; renames across two filesystems or on network filesystems may not be atomic.

### 8.2. Reconciling When No Completion Message Arrives

The coordinator can:

- Check worker/process status if supported by the runner API.
- Look for the completion marker and verify its checksum.
- Parse the report to inspect test counts, statuses, and completeness.
- Check the attempt's fencing token/generation.
- Check logs for an end line or a durably stored exit code.
- Verify whether business side effects or test data were committed.

If all evidence is valid and the attempt remains the valid owner, the coordinator can recover a `SUCCEEDED` outcome despite the lost final message. If evidence is insufficient, keep the state `UNKNOWN` and reconcile or retry per policy.

### 8.3. Do Not Treat File Existence as Success

A report file may have been created yet only partially written. Validate XML/JSON structure, markers, checksums, or upload completion state. Never check only file existence or non-zero size.

## 9. Worker Cancellation and Graceful Shutdown

When the coordinator decides to stop a worker, it should ask the worker to terminate cleanly before killing the process.

A usable sequence:

1. Record `CANCEL_REQUESTED`.
2. Send a cancellation signal to the worker.
3. Worker stops accepting new tasks.
4. Worker finishes or safely aborts the current step if possible.
5. Worker saves checkpoints, logs, and temporary artifacts.
6. Worker cleans up resources it owns.
7. Worker sends `CANCELLED` status and confirms termination.
8. If the grace period expires, the coordinator reclaims the process/runner and transitions to `RECOVERING`.

Not all tests can be safely cancelled mid-flight. A test running a migration, sandbox payment, or irreversible operation may need post-stop reconciliation.

### 9.1. Grace Period

A grace period gives the worker time to respond to a stop request and persist evidence. Size it based on normal cleanup time—not so short that it always kills before writing reports, and not infinite.

If a worker fails to clean up, the coordinator needs an orphan resource reaper keyed by owner tags or TTL. External cleanup must never delete resources belonging to a newer attempt.

### 9.2. Cancellation Does Not Imply Retry

Tasks cancelled by an operator generally should not auto-retry. Distinguish user-initiated cancellation, infrastructure timeout, and unexpected crashes. Record the actor, reason, and timestamp of cancellation to guide next actions.

## 10. Coordinator Task Recovery

The coordinator is responsible for tracking states, reclaiming leases, inspecting artifacts, and deciding on retries. Recovery logic should be idempotent; if the coordinator crashes mid-recovery, the restarted coordinator must resume from durable state.

### 10.1. Reconciliation Loop

A reconciliation loop can:

1. Find `RUNNING` tasks with overdue heartbeats or expiring leases.
2. Mark them `SUSPECT`/`RECOVERING` using conditional updates.
3. Inspect the current worker and attempt.
4. Reconcile reports, checkpoints, and side effects.
5. If results are complete and valid, record `SUCCEEDED`.
6. If the worker is still running, renew or request stop per policy.
7. If the worker is lost and retrying is safe, move to `RETRY_WAIT`.
8. If side effects are unclear, move to `UNKNOWN` and raise an investigation request.
9. If retries are exhausted or the error is permanent, move to `FAILED`.

### 10.2. Pseudocode

~~~text
for each task with expired lease:
    acquire coordinator ownership for reconciliation
    inspect current attempt and fencing token

    if valid completion artifact exists:
        verify report and side effects
        mark task SUCCEEDED with compare-and-set
    else if worker is still alive and lease can be renewed:
        keep task RECOVERING and monitor
    else if task is safe to retry and attempts remain:
        create new attempt id
        increment fencing token
        schedule task with backoff
    else if outcome cannot be determined:
        mark task UNKNOWN
        preserve artifacts for investigation
    else:
        mark task FAILED
~~~

This is a conceptual flow. Claiming, updating tokens, and transitioning states must be persisted atomically or remain crash-recoverable. Never hold an open database transaction for the entire duration of worker execution.

### 10.3. The Coordinator Can Also Fail

If the coordinator keeps state only in RAM, a restart can lose active tasks and cause duplicate assignments. Task states, attempts, leases, retry counts, and artifact pointers should be persisted durably.

When a new coordinator starts, it reads prior state, verifies leases, checks live workers, and resumes reconciliation. Do not blindly reset all `RUNNING` tasks to `QUEUED`, because old workers may still be executing side effects.

## 11. Observability and Evidence

Every worker needs structured logging linking task, attempt, run, and worker. Free-form logs are hard to aggregate when many workers run concurrently.

Recommended fields:

- Run ID and Task ID.
- Attempt ID and Worker ID.
- Fencing token/generation.
- Test shard, class, or batch.
- Claim, start, heartbeat, and finish timestamps.
- Checkpoints and number of tests executed.
- Exit code, exception type, and failure category.
- Retry count and retry reason.
- Artifact paths, checksums, and completion markers.
- Runner/host/process ID.

### 11.1. Metrics

Track:

- Active, idle, suspect, and lost workers.
- Queued, running, recovering, retry-wait, unknown, and failed tasks.
- Heartbeat latency and missed heartbeat counts.
- Lease expirations and fencing write rejections.
- Retries by root cause and attempt.
- Per-shard runtimes and fast/slow worker skew.
- Missing artifacts or invalid reports.
- Orphan resources left after cancellation/crashes.
- Reconciliation duration and task wait times.

### 11.2. Preserving Evidence per Attempt

Do not overwrite logs/reports from an earlier attempt with a new attempt. Retain artifacts by run/task/attempt and define retention policies. Evidence from the first failure is invaluable for separating product bugs from infrastructure glitches or flaky tests.

If reports contain sensitive data, redact them before upload and restrict access. Never log tokens, passwords, or personal payloads solely for debugging convenience.

## 12. Testing Recovery Mechanisms

Do not test only the happy path. Worker recovery mechanisms need deliberate testing across failure windows.

| Test Scenario | Expected Outcome |
|---|---|
| Worker crashes before starting task | Task is reassigned after lease/claim is revoked |
| Worker crashes mid-task | Last checkpoint is preserved; retried per policy |
| Worker loses network while process keeps running | No duplicate write permission granted; stale attempt fenced once ownership transfers |
| Delayed heartbeat | Not declared dead from a single missed heartbeat |
| Worker dies after writing report | Coordinator reconciles marker/checksum before retrying |
| Worker dies after side effects but before reporting | Task moves to `UNKNOWN` or is reconciled via idempotency key |
| Worker sends late result | Result rejected if fencing token is stale |
| Coordinator crashes during reconciliation | Reconciliation resumes after restart |
| Queue delivers task twice | Only one worker succeeds in claiming |
| Worker is cancelled | Accepts no new tasks, saves evidence, and cleans up within grace period |
| Retries exceed limit | Task terminates as `FAILED`/`UNKNOWN` per policy |
| Partially written artifact | Not accepted as valid completion |

### 12.1. Fault Injection

Failures can be simulated by:

- Killing a worker process at a checkpoint.
- Partitioning the network between worker and coordinator for a bounded duration.
- Stopping a dependent service while tests are running.
- Delaying or duplicating heartbeats.
- Killing the coordinator after issuing a lease but before persisting dispatch acknowledgement.
- Killing a worker after uploading a report but before sending `COMPLETED`.
- Filling the filesystem in an isolated test environment.

Fault injection must run in isolated test environments, never against shared production runners or services without proper safeguards.

### 12.2. Tests Must Not Assert Only That the Final Task Is `SUCCEEDED`

A task might eventually pass after executing duplicate side effects multiple times. Recovery tests must also verify:

- Number of business side effects executed.
- Which attempt held permission to write the final result.
- Whether artifacts from earlier attempts were overwritten.
- Whether the task retried indefinitely.
- Whether data and resources were cleaned up by the proper owner.
- Whether first-failure evidence remains intact.

## 13. Real-World Incident Handling Workflow

When a worker disappears or terminates abnormally:

1. Record Run ID, Task ID, Attempt ID, and Worker ID.
2. Check last heartbeat, lease expiry, and deadline.
3. Inspect process/runner status and network health.
4. Collect logs, exit codes, thread dumps, or container status if available.
5. Locate checkpoints, reports, completion markers, and checksums.
6. Inspect committed side effects or test data.
7. Determine whether the task is idempotent and safe to re-run.
8. Revoke ownership with a new fencing token/generation if needed.
9. Retry with cap/backoff or transition to `UNKNOWN` for reconciliation.
10. Confirm the new attempt completes and its artifacts are stored separately.
11. Clean up orphan resources by namespace/owner.
12. Record root cause and preventive actions in the defect or test session report.

Never delete logs or workspaces of a disconnected worker before reconciling. That evidence may be the only way to determine whether tests completed or side effects ran.

## 14. Common Mistakes

- **Equating missed heartbeats with a dead worker:** the worker may still be running with a lost control channel.
- **Retrying immediately on timeout:** can create two workers mutating resources simultaneously.
- **Sharing one ID for the task and all attempts:** hard to trace and easily overwrites artifacts.
- **Non-atomic task claiming:** two workers can claim the same task.
- **Not using leases:** tasks stay stuck forever when workers crash.
- **Not using fencing or generations:** stale workers can write results after ownership transfers.
- **Treating checkpoints as success:** checkpoints only prove partial progress.
- **Marking checkpoints before artifacts are durable:** the coordinator may skip unsaved work.
- **Retrying assertion failures as infrastructure errors:** masks product bugs and distorts quality signals.
- **Retrying non-idempotent operations:** can create duplicate data, messages, or transactions.
- **Generating a new idempotency key per attempt:** downstream cannot recognize the same intent.
- **Overwriting old attempt reports:** loses evidence of the failure.
- **Treating report file existence as completion:** the file may be partially written.
- **Not handling coordinator crashes:** tasks can be lost or double-assigned after restarts.
- **Killing processes immediately:** loses reports, checkpoints, and cleanup.
- **Cleanup without ownership checks:** can delete data owned by a new attempt.
- **Unbounded retries or missing backoff:** overloads queues and services.
- **Checking only final status:** misses duplicate side effects and invalid write permissions.

## Checklist for Handling Worker Failures

- [ ] Task ID and Attempt ID are separated.
- [ ] Task and attempt states are persisted durably.
- [ ] Task claiming is performed atomically.
- [ ] Workers send heartbeats and progress at appropriate intervals.
- [ ] Timeouts, lease expiries, and grace periods are defined.
- [ ] Missed heartbeats transition to suspect before revocation.
- [ ] Lease renewals and fencing tokens prevent stale workers from writing late.
- [ ] Checkpoints are committed only after corresponding outputs are durable.
- [ ] Artifacts are stored separately by run/task/attempt.
- [ ] Completion markers and checksums are verified during reconciliation.
- [ ] Retries classify errors, enforce limits, and apply backoff with jitter.
- [ ] Assertion failures are not retried as transient errors.
- [ ] Repeatable side effects use stable idempotency keys or reconciliation steps.
- [ ] `UNKNOWN` status is used when evidence is insufficient to conclude.
- [ ] Cancellations use graceful shutdown and a grace period.
- [ ] Cleanup affects only resources owned by the attempt.
- [ ] The coordinator can recover after restarts.
- [ ] Logs/metrics include run, task, attempt, worker, and fencing token.
- [ ] Fault injection covers crashes, disconnections, late results, and partial artifacts.
- [ ] Tests verify side-effect counts and write permissions, not just final status.

## Conclusion

Worker failures, disconnections, and incomplete terminations are normal scenarios that must be handled in test distribution design. The coordinator must distinguish explicit failures from temporary signal drops, use heartbeats and leases for detection, and inspect checkpoints, artifacts, and side effects before retrying. Stable Task IDs, distinct Attempt IDs, atomic claims, fencing tokens, and idempotency prevent stale workers or repeated runs from corrupting results. When status cannot be determined with certainty, keep the task in `UNKNOWN` for reconciliation rather than assuming success or blindly re-running. Per-attempt evidence together with fault-injection testing keeps recovery verifiable and traceable.
