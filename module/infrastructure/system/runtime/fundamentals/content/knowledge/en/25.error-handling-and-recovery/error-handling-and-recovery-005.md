# Task-Level Failures vs. Process-Terminating Failures

A piece of software can execute many units of work inside a single process: handling requests, running background workers, reading data, updating caches, or serving connections. When a piece of work fails, an important question is the failure's blast radius: does only that unit of work fail, does an entire group of tasks get canceled, or must the whole process terminate?

A **task-level failure** is a failure scoped to a specific unit of work. The runtime or application can record the error, stop that task, release its resources, and continue executing other tasks. A **process-level failure** occurs when the process cannot or is not allowed to continue executing; every task inside that process loses its execution environment.

These two scopes are related but not identical. A local error can be escalated by handling policy into a process-wide failure; conversely, a process can stay alive after a worker or request fails. Choosing the recovery scope must rely on state integrity, isolation boundaries, resource ownership, and the ability to continue safely.

This lesson belongs to the **Error Handling and Recovery** chapter of **RUNTIME_FUNDAMENTALS**: exploring the runtime of programs and software in general, independent of any specific programming language. The focus is on distinguishing task and process failure domains, understanding error propagation mechanisms, and choosing appropriate continue, cancel, restart, or halt policies.

## Learning Objectives

After this lesson, learners can:

1. Distinguish task-level failures from process-level failures.
2. Explain relationships among tasks, threads, workers, processes, and services.
3. Identify recoverable local errors vs. errors that compromise process integrity.
4. Describe how errors propagate across task groups, worker pools, and process boundaries.
5. Distinguish fail-fast, fault isolation, supervision, and restarts.
6. Design cleanup, cancellation, and side-effect handling when a task fails.
7. Evaluate retries, backoff, idempotency, and dead-letter handling.
8. Determine when to continue a process, restart a worker, or terminate a process.
9. Design monitoring to distinguish task failures, process crashes, and service degradation.
10. Test failures across multiple failure domains and verify recoverability.

## 1. Failure Domain: What Scope Does an Error Affect?

A **failure domain** is the scope that an error can impact. In software runtimes, units of work and units of isolation do not always coincide.

### 1.1. Task

A task is a unit of work scheduled and tracked by the runtime or application. A task may represent:
- A request.
- A background job.
- A pipeline stage.
- A coroutine or asynchronous task.
- Work submitted to a worker pool.
- A group of subtasks.

Tasks typically have their own states such as pending, running, completed, failed, or cancelled. When a task fails, the runtime can store the error result for a caller or supervisor to handle.

A task does not necessarily own a dedicated thread or stack. Multiple tasks may run sequentially on one worker thread; one task may also resume on a different worker depending on the runtime.

### 1.2. Threads and Workers

A thread is an execution unit managed by the OS or runtime. A worker is a component executing work, which could be a thread, a process, or an abstract worker unit.

A task's failure does not necessarily terminate its thread. A thread can pick up the next task after the current one fails, provided the runtime catches errors and restores worker state.

Conversely, a thread-level error can affect multiple tasks assigned to that thread. Behavior when a thread encounters an unhandled error depends on the runtime and OS; some platforms terminate only the thread, while some platforms or error types terminate the process.

### 1.3. Process

A process is an execution unit relatively isolated by the OS, possessing its own address space, handles, and managed resources. One process often contains multiple threads and can run many tasks.

When a process exits:
- Threads inside the process stop running.
- Tasks executing inside the process lose their execution environment.
- Kernel handles and resources owned by the process are reclaimed by the OS per system rules.
- Data residing solely in process memory can be lost.
- External side effects already performed are not automatically undone.

A process differs from a service. A service can consist of multiple processes, replicas, or worker processes; one process crash does not necessarily halt the entire service if other instances continue serving.

### 1.4. Comparing Scopes

| Unit | Direct Error Impact | Can the Rest Continue? |
| --- | --- | --- |
| A task/request/job | Outcomes and resources owned by the task. | Yes, if the error is isolated and shared state remains valid. |
| A thread | Work running on that thread and thread-owned data. | Possibly, depending on runtime and error type. |
| A worker | Tasks processed by that worker or worker-owned resources. | Replacement worker can be spawned if the process is healthy. |
| A process | All tasks/threads in the process and process memory. | Cannot continue inside the terminated process; a supervisor can start another process. |
| A service | Availability of the overall logical system. | Yes, if replicas or fallback components remain. |

### 1.5. Failure Domain Diagram

```mermaid
flowchart TB
    S["Service"] --> P1["Process A"]
    S --> P2["Process B"]
    P1 --> W1["Worker 1"]
    P1 --> W2["Worker 2"]
    P1 --> W3["Worker 3"]
    W1 --> T1["Task / Request A"]
    W1 --> T2["Task / Request B"]
    W2 --> T3["Task / Job C"]
    W3 --> T4["Task / Job D"]
    P2 --> W4["Worker 4"]
    W4 --> T5["Task / Request E"]
```

Task A failing may affect only Request A. An error forcing Process A to exit affects Workers 1, 2, and 3 and all tasks inside that process. Process B can keep serving if the service is designed to run across multiple processes.

## 2. What Is a Task-Level Failure?

A task-level failure occurs when a unit of work fails to complete per contract. Causes include:
- Invalid input data.
- Resource or record not found.
- Wait timeout exceeded.
- Dependent service temporarily unavailable.
- Access permission denied.
- A computation step encountering an unprocessable state.
- Task canceled upon request.
- Logic bug inside the task handler.

### 2.1. Task Failure Does Not Mean Process Corruption

Suppose a server has one process and multiple request workers. One request carries malformed data and is rejected. The runtime marks that task failed, sends an error response, cleans up context, and the worker moves to the next request.

In this scenario:
- The current task failed.
- The worker remains healthy.
- The process keeps running.
- Other requests are not necessarily impacted.

This is the benefit of clearly defined error boundaries.

### 2.2. Error Outcomes as Task States

A task typically ends in one of these states:
- **Success:** completed with a result.
- **Failure:** did not fulfill contract due to an error.
- **Cancelled:** requested to stop and observed cancellation per runtime semantics.
- **Timed out:** failed to finish within the deadline.
- **Skipped:** did not run due to conditions or policy.

Distinguish these states. Cancellation is not necessarily a system error; timeouts may indicate business delays or overload; skipped may be a valid policy outcome.

### 2.3. Task Failure vs. Task Cancellation

A canceled task might not stop instantaneously. The runtime may issue a cancellation request while the task stops only upon reaching a safe point or canceling I/O.

Therefore distinguish:
- Cancellation requested.
- Task observed cancellation.
- Cleanup completed.
- Task reached terminal state.

Do not free data the task is actively using just because the parent sent a cancel signal.

### 2.4. Task Groups Can Broaden Error Scope

A single task may fail, prompting its task group to cancel sibling tasks. For example, a request needs three parallel steps; if one mandatory step fails, the other two are canceled to avoid incomplete results.

This error starts at one task yet expands its handling scope to the group. The process can still accept new work once the task group finishes cleanup.

## 3. Process-Terminating Failures

A process-level failure occurs when a process cannot continue executing or is forced by policy to terminate. Common causes:

- Severe memory errors or illegal memory access.
- Runtime detecting unrecoverable internal state.
- Native or driver bugs crashing the process.
- Resource exhaustion that cannot be safely handled.
- Terminate/kill signal from a supervisor or OS.
- Global invariant failure risking data corruption if execution continues.
- Fundamental initialization failure preventing essential service functions.
- Watchdog or health policy concluding a restart is required.

Not every severe error mandates process termination. Some runtimes can catch or isolate certain faults; other errors cannot be handled safely at the task level.

### 3.1. Process Crash vs. Task Exception

An error represented as a task exception/result can be caught at a task boundary. A severe native fault, memory corruption, or runtime abort can halt the process before the task boundary can run.

Do not assume every exception affects only a task, or that every severe error crashes the process. Behavior depends on the runtime, error type, process state, and policy.

### 3.2. Signs of Process-Level Failure

- Process exits with an abnormal code or status.
- Loss of process heartbeat.
- Supervisor cannot dispatch work or receive replies.
- Many tasks in the process vanish or are marked aborted simultaneously.
- Handles/connections to the process close abruptly.
- OS records a crash, signal, or resource-limit termination.
- Core dump, crash report, or fatal runtime log is emitted.

A process can still be alive yet unhealthy. For example, a global deadlock, blocked event loop, or exhausted worker pool can halt service progress even before the process exits. This is process-wide degradation or a liveness failure, distinct from process termination.

### 3.3. Process Exit Does Not Undo Side Effects

When a process dies, the OS reclaims descriptors, memory mappings, and process-owned resources. However, it does not automatically:
- Roll back committed transactions.
- Delete sent messages.
- Recall outbound emails or external requests.
- Restore partially written data.
- Return remote system resources if the protocol lacks support.
- Determine precisely whether an in-flight operation succeeded.

Thus, recovery after a process crash relies on durable state, idempotency, transactions, and reconciliation.

## 4. Why Do Task Failures Sometimes Escalate Into Process Failures?

A local error can propagate across multiple layers.

### 4.1. Unhandled Errors at the Task Boundary

If a task fails and nothing consumes its error outcome, the runtime may enforce policies such as:
- Logging and marking the task failed.
- Propagating the error to the parent task.
- Canceling the task group.
- Notifying a worker supervisor.
- Terminating the worker or process.

No universal policy applies across all runtimes. Applications must understand where errors go if handlers do not catch or observe them.

### 4.2. Root or Main Task Failure

A process may tie its lifetime to a root task. If the root task ends abnormally, the runtime may consider execution uncontinuable and terminate the process. Background tasks may be canceled when the root scope exits.

In other architectures, the main task fails while the process keeps an event loop or supervisor alive to manage state. Know who owns process lifetime.

### 4.3. Worker Pool Exhaustion

If failing tasks stall or terminate worker threads without pool replacement, available workers dwindle. Once none remain, queues grow and the service stalls.

The process stays alive yet loses serving capacity. If a supervisor detects this liveness failure and restarts the process, the error indirectly becomes a process restart.

### 4.4. Errors Corrupting Shared State

A task may partially update a shared structure before failing. If invariants break, other tasks may read invalid state. Without rollback or recovery, continuing the process becomes dangerous.

This is why critical sections, transactions, immutable publication, and ownership-based cleanup are necessary.

### 4.5. Global Resource Exhaustion

A task can exhaust shared connection pools, descriptors, memory, or queues. Repeated local failures can deprive the entire process of capacity.

Resource limits, per-task quotas, and backpressure help prevent one workload from starving all others.

## 5. Error Propagation Across Tasks, Groups, Workers, and Processes

Errors can be handled at different scopes depending on orchestration structure.

### 5.1. Independent Tasks

If tasks do not depend on one another, one task failure can be recorded while others proceed. For instance, in a batch of independent records, an invalid record goes to an error report while remaining records continue processing.

### 5.2. Dependent Task Groups

If tasks jointly produce an atomic outcome requiring integrity, one task failure renders the group invalid. The parent can cancel siblings, await cleanup, and return an aggregate error.

### 5.3. Worker Failure

If a worker cannot continue, a supervisor can:
- Mark the worker unhealthy.
- Stop dispatching new tasks to it.
- Reclaim or recover in-progress tasks.
- Spawn a replacement worker.
- Mark tasks with uncertain outcomes for reconciliation.

Do not automatically retry every task from a dead worker if those tasks have non-idempotent side effects.

### 5.4. Process Failure

When a process terminates, an external supervisor can:
- Detect process exit.
- Collect exit codes or crash metadata.
- Mark in-flight tasks as interrupted/unknown.
- Launch a new process.
- Restore state from durable storage.
- Requeue tasks that are safe to retry.

### 5.5. Error Propagation Diagram

```mermaid
flowchart TD
    A["Task fails"] --> B{"Can task boundary handle it?"}
    B -->|Yes| C["Mark task failed"]
    C --> D["Clean up task"]
    D --> E["Other tasks continue"]
    B -->|No| F["Error propagates to parent/worker"]
    F --> G{"Is worker/process state still safe?"}
    G -->|Yes| H["Supervisor isolates or replaces worker"]
    G -->|No| I["Terminate process"]
    I --> J["Supervisor detects exit"]
    J --> K["Restart and recover"]
```

The diagram shows one possible path. A specific runtime may include additional layers such as task groups, actors, threads, or process supervisors.

## 6. Handling Policies: Continue, Isolate, or Stop

Upon detecting an error, the system must decide the scope of response. This decision rests not only on error message severity, but also on the trustworthiness of remaining state.

### 6.1. Continue: Keep Running the Rest

Appropriate when:
- The error affects only specific input or a single task.
- Shared state remains valid.
- Task resources have been cleaned up.
- Other tasks are independent or can continue safely.
- The error is recorded with a clear outcome.

Example: a schema-invalid request is rejected; the worker continues handling the next request.

### 6.2. Isolate: Contain Error Scope

Isolation prevents errors from spreading:
- Cancel a dependent task group.
- Stop an unhealthy worker.
- Close a broken connection.
- Quarantine bad messages into a dead-letter queue.
- Transition a tenant or partition to degraded mode.
- Block an event source causing repeated failures.

Isolation keeps the process or service running, yet is safe only if resource and state boundaries are well defined.

### 6.3. Restart: Reinitialize a Component

Restart suits components whose local state is corrupted or unrecoverable within the current lifetime. A restarted component needs:
- A supervisor outside its lifetime.
- A state recovery mechanism.
- Handling for in-flight tasks.
- Restart limits to prevent crash loops.
- Readiness checks before accepting traffic again.

Restarting a worker inside the same process differs from restarting a process. If corruption could affect the entire address space, replacing a worker thread in-process does not establish a strong enough isolation boundary.

### 6.4. Fail-Fast: Stop When State Cannot Be Trusted

Fail-fast stops early upon detecting broken critical invariants or unsafe process continuation. It avoids generating further corrupted data or hiding corruption.

Fail-fast should not apply to ordinary request errors. If invalid user input kills the process, the system becomes vulnerable to denial of service and loses availability.

### 6.5. Selection Table

| Scenario | Commonly Considered Response |
| --- | --- |
| Invalid input on one request | Reject task/request, continue process. |
| Independent task timeout | Mark timed out, clean up, follow retry policy. |
| Mandatory subtask failure | Cancel task group, await cleanup, return error to parent. |
| Stuck worker | Isolate worker, watchdog or restart worker if boundary is safe. |
| Worker corrupted shared state | Stop dispatch, reconcile state; may require process restart. |
| Runtime detects unrecoverable corruption | Fail-fast and let supervisor launch new process. |
| Process OOM-killed or crashed | Supervisor detects exit, recovers tasks/state, restarts per policy. |
| Multiple processes failing on external dependency | Circuit breaker, backoff, shed load; constant restarts may not help. |

## 7. Error Boundaries and Handling Locations

An **error boundary** is where errors are transformed into manageable outcomes, recorded, or used to determine recovery scope.

### 7.1. Task Boundary

Task boundaries should define:
- Error types the task can return.
- Whether the task can be retried.
- Which resources must be cleaned up.
- How far side effects progressed.
- Whether errors propagate to caller/parent.
- In which states the task can be canceled.

A well-defined task boundary prevents errors from leaking ambiguous state.

### 7.2. Worker Boundary

Worker boundaries monitor worker health and handle cross-task errors:
- Can the worker still accept new tasks?
- Does the running task have a definitive outcome?
- Can worker state be reset?
- Can a replacement worker be created?
- Should tasks be requeued or marked unknown?

### 7.3. Process Boundary

Process boundaries are where supervisors or the OS observe process exit. In-process errors might fail to emit exceptions or logs during sudden crashes. Thus you need:
- Exit codes or termination reasons.
- Crash dumps or runtime reports if available.
- External health checks.
- Durable job state.
- Heartbeats and leases.
- Supervisor restart policies.

### 7.4. Service Boundary

Service boundaries observe multiple processes/replicas and dependencies. Load balancers can route around a crashed process to other replicas. Yet if all replicas fail simultaneously on a shared dependency, restarting individual processes can trigger a restart storm without restoring service.

## 8. Task-Level Retries and Recovery

Retrying re-runs an operation after failure or timeout. Retries are safe only when prior execution effects are known or duplicates are prevented.

### 8.1. Classify Errors Before Retrying

- **Transient:** likely self-resolving, e.g., brief network glitch or short overload.
- **Permanent:** input or conditions cannot succeed unchanged, e.g., invalid schema.
- **Throttled:** rate-limited; wait per policy.
- **Timeout/unknown outcome:** uncertain whether the remote operation occurred.
- **Cancelled:** stopped by request; retry only if a new policy permits.
- **Fatal/invariant violation:** do not retry blindly.

### 8.2. Exponential Backoff and Jitter

If many tasks retry immediately, they pile extra load onto a struggling dependency. Backoff progressively extends wait intervals; jitter adds randomness so clients do not retry in lockstep.

```text
delay = initial_delay

for attempt in retry_limit:
    result = perform_operation()

    if result is success:
        return result

    if error_is_not_retryable(result):
        stop_with_error(result)

    wait(delay_with_jitter(delay))
    delay = min(delay * factor, maximum_delay)

return exhausted_retries
```

Backoff neither fixes permanent errors nor guarantees side effects did not happen. Enforce retry budgets, overall deadlines, and attempt tracking.

### 8.3. Idempotency

An idempotent operation can be repeated such that final state remains equivalent to one execution per contract. Setting a field to a concrete value is generally easier to make idempotent than incrementing by one.

For side effects like order creation or balance deduction, persist idempotency keys or request IDs durably to recognize retries of the same request.

### 8.4. Dead-Letter Queues

If a message/task fails repeatedly and cannot be processed, route it to a dead-letter queue for investigation or manual handling. Preserve:
- Payload or payload reference.
- Final error.
- Attempt count.
- Timestamp and origin.
- Correlation ID.
- Schema or handler version.

Dead-letter queues must not become data graveyards. Establish retention, alerts, and controlled replay procedures.

## 9. When Should a Process Terminate?

Deciding to terminate a process rests on one question: can the process still uphold invariants and fulfill its contract?

### 9.1. Reasons Requiring Fail-Fast

- Runtime or allocator detects severe corruption.
- Global invariant broken with no rollback path.
- Security state compromised.
- Native component corrupted the address space.
- Essential baseline configuration invalid and unsafe to patch in place.
- Process cannot guarantee consistency of subsequent data.

In these cases, running further worsens damage. Stop cleanly if possible, or fail-fast if cleanup itself is unreliable.

### 9.2. Errors That Usually Should Not Terminate the Process

- A request with invalid input.
- An independent task timing out.
- A client disconnecting.
- A schema-invalid message that can be quarantined.
- A temporarily failing dependency manageable via circuit breakers/backoff.
- A job exceeding business limits.

Letting these errors kill the process makes the system prone to cascading outages and hurts availability.

### 9.3. Process Alive Yet Not Making Progress

Liveness failures occur when:
- All workers are blocked.
- The event loop is monopolized by a long handler.
- Deadlocks hold global resources.
- Queues grow unboundedly.
- Thread pools have no available workers.
- The process stops heartbeating despite active CPU usage.

Watchdogs may trigger state dumps, mark the process unhealthy, or restart it. Before restarting, collect sufficient diagnostics when possible to identify causes.

## 10. Supervisors and Restart Policies

A supervisor is a component whose lifetime is independent of the workers/processes it monitors. It detects failures, decides restarts, and bounds attempts.

### 10.1. External Supervisors

If a supervisor resides inside the crashing process itself, it dies alongside it. To restart a process, supervisors must sit in a parent process, service manager, container orchestrator, or component outside that failure domain.

### 10.2. Restart Loops

If a process crashes immediately upon startup, the supervisor can restart it endlessly. This generates:
- CPU and I/O load.
- Rapid log/crash dump growth.
- Constant connection resets.
- Reconnect bursts against dependencies.
- Difficulty distinguishing new errors from old ones.

Enforce restart limits, exponential backoff, jitter, circuit breakers, or transitions to an intervention-needed state.

### 10.3. Readiness and Liveness

- **Liveness:** is the process making progress and capable of continuing?
- **Readiness:** is the process ready to accept traffic/work?

A newly started process may be alive yet unready while loading data or connecting to dependencies. Supervisors should withhold traffic until readiness passes.

A degraded process might remain live yet unready. These two signals drive different decisions.

### 10.4. Restarts Do Not Recover Data

Restarting creates a fresh execution environment. It does not automatically recover:
- In-flight jobs.
- Transactions with unknown outcomes.
- Received but unacknowledged messages.
- Unflushed buffers.
- RAM-only state.

Recovery requires durable state, checkpoints, leases, transaction logs, idempotency, or reconciliation depending on the system.

## 11. Cleanup and Resources When a Task Fails

Task failures require cleaning up owned or borrowed resources. Cleanup must run on success, error, timeout, and cancellation paths per contract.

### 11.1. Task-Owned Resources

Examples:
- Temporary buffers.
- File handles opened exclusively for the task.
- Temporary files.
- Uncommitted transactions.
- Subscriptions or timers.
- Connection leases.
- Locks or semaphore permits.
- Temporary queue records.

If a task exits abnormally without cleanup, resources can stay held until process exit or affect other tasks.

### 11.2. Borrowed Resources

A task may merely borrow resources owned by a pool or parent. On failure:
- Stop using the resource.
- Return the lease if state remains valid.
- Mark the resource unsafe if operations were left incomplete.
- Never close shared resources the task does not own.

### 11.3. Cleanup Failures

Cleanup can fail too. Decide how to:
- Log cleanup errors alongside the original error.
- Quarantine the resource.
- Retry cleanup if idempotent.
- Transition the resource to unhealthy.
- Escalate recovery scope if shared state is no longer trustworthy.

Do not let cleanup errors mask the original error or report task success while resources remain unhandled per contract.

### 11.4. Process Exit and OS Cleanup

When a process terminates, the OS typically reclaims process-bound kernel resources such as handles and address spaces. However, application-level cleanup—such as transaction rollbacks, notifications, flushing data, or releasing remote service leases—may still require dedicated protocols.

## 12. Side Effects and Uncertain State

One of the hardest post-failure problems is not knowing whether an operation affected external systems.

### 12.1. Failures Before and After Side Effects

Suppose a task:
1. Sends a payment request.
2. Receives confirmation.
3. Writes `completed` status to storage.

If the process crashes after step 1 or 2 but before step 3, upon restart the system may not know whether the payment occurred.

You cannot decide retries solely from RAM-based task state.

### 12.2. Durable State Machines

Persist task states across milestones:
- Pending.
- Claimed.
- Side effect requested.
- Confirmed.
- Completed.
- Failed/Needs reconciliation.

State transitions must be recorded via transactions or consistent protocols. Recording only after side effects creates an uncertainty window on crash; recording before requires handling cases where the side effect never fired.

### 12.3. Idempotency and Reconciliation

- Idempotency keys prevent one logical request from executing multiple times.
- Querying authoritative systems resolves whether side effects occurred.
- Reconciliation aligns internal state with external systems.
- Transactional outbox patterns synchronize data updates and message emission per contract.

No single technique solves all distributed failures. Define commit boundaries and authoritative sources of truth.

## 13. Observability: Distinguishing Task Failures from Process Failures

Systems need metrics at both levels.

### 13.1. Task-Level Metrics

- Success, failed, cancelled, and timed-out task counts.
- Failure rates by task type.
- Processing durations and retry counts.
- Pending/running task counts.
- Queue depth and oldest task age.
- Cleanup errors.
- Dead-lettered tasks.
- Unknown-outcome tasks following worker/process crashes.

### 13.2. Process-Level Metrics

- Process uptime and restart counts.
- Exit codes/termination reasons.
- CPU, memory, thread, and handle counts.
- Worker counts and worker health.
- Heartbeat age.
- Liveness/readiness statuses.
- Crash dumps or fatal runtime reports.
- Tasks interrupted by process exit.

### 13.3. Correlation and Error Context

Each error needs enough context to trace back to:
- Task ID or request ID.
- Process/worker identity.
- Parent/group ID.
- Dependency and operation.
- Retry attempt.
- Cancellation/deadline state.
- Whether side effects began.
- Cleanup outcome.
- Process termination reason if applicable.

Do not log sensitive payloads or secrets merely to enrich log context. Use IDs and appropriate metadata.

### 13.4. Distinguishing Errors from Symptoms

A process restart may be a symptom of:
- Repeated task bugs.
- Memory leaks.
- Load-induced OOMs.
- Prolonged dependency timeouts.
- Overly aggressive liveness checks.
- Misconfiguration.

Counting restarts alone cannot pinpoint root causes. Correlate task error rates, resource metrics, crash reasons, and deployment/configuration changes.

## 14. Testing Failure Domains and Recovery

Tests must verify errors stay contained within expected scopes while other components keep progressing.

### 14.1. Task-Level Failure Tests

- Request with invalid input.
- Task timeout.
- Task cancellation.
- Task throwing errors after acquiring resources.
- Task failing during transaction commit.
- Task cleanup failing.
- One task in a group failing while siblings run.
- Message failing repeatedly and moving to dead-letter.

Verify task states, resource counts, queue state, and that subsequent tasks process cleanly.

### 14.2. Worker-Level Failure Tests

- Terminated worker thread.
- Blocked or deadlocked worker.
- Worker losing its lease.
- Worker crashing mid-side-effect.
- Worker restarting while old tasks still finish late.
- Exhausted worker pool capacity.

Verify supervisors detect unhealthy workers, halt dispatch, and safely recover tasks.

### 14.3. Process-Level Failure Tests

- Killing a process mid-task.
- Crashing after message receipt but before ack.
- Crashing after side effects but before saving state.
- OOM or resource limit hits.
- Fatal runtime errors.
- Supervisor repeatedly restarting a process.
- Newly started process facing unavailable dependencies.

Verify in-flight tasks are cleanly classified, state reconciles, and duplicate processing is prevented.

### 14.4. Service-Level Tests

- One replica dying while others keep serving.
- Multiple replicas losing a dependency simultaneously.
- Restart storms.
- Readiness failing post-restart.
- Traffic draining to healthy replicas.
- Queue backlogs growing during process restarts.

### 14.5. Failure Injection

Fault injection deliberately triggers failures:
- Returning dependency errors.
- Delaying or dropping responses.
- Stopping processes at deterministic points.
- Disconnecting workers.
- Filling queues.
- Making cleanup return errors.
- Shifting timings around commit/ack boundaries.

Verify invariants and durable state—do not merely verify that processes restarted or tasks returned errors.

## 15. Comprehensive Example: Job Workers and Process Supervisors

A service uses an external process supervisor. Each process runs a worker pool. Workers pull jobs from a queue and update storage.

### 15.1. Task-Level Failure

A job carries an invalid payload:
1. Worker pulls the job.
2. Validation fails.
3. Job is marked failed or moved to dead-letter.
4. Job resources are cleaned up.
5. Worker pulls the next job.

The process need not terminate because the error belongs strictly to this job and worker state remains valid.

### 15.2. Worker Failure

A worker hangs due to a processing component bug:
1. Health monitor detects missed worker heartbeats.
2. New job dispatch to that worker stops.
3. Supervisor marks the running task unknown/interrupted.
4. Worker is stopped or replaced per policy.
5. Job is reconciled before retrying.

The process can continue if other workers and shared state remain safe.

### 15.3. Process Failure

A native bug crashes the process:
1. All workers inside the process halt.
2. External supervisor detects process exit.
3. In-flight jobs are reconciled against durable state.
4. Retryable jobs are requeued via idempotency/leases.
5. New process starts and receives traffic only after readiness passes.

### 15.4. Diagram

```mermaid
flowchart TD
    Q["Durable job queue"] --> P["Process supervisor"]
    P --> A["Worker process A"]
    P --> B["Worker process B"]
    A --> W1["Worker 1"]
    A --> W2["Worker 2"]
    W1 --> T["Job X"]
    T --> E{"Outcome"}
    E -->|Isolatable task error| F["Mark failed / dead-letter"]
    E -->|Unhealthy worker| G["Isolate worker"]
    E -->|Process fatal| H["Process exit"]
    H --> P
    P --> I["Restart and reconcile in-flight jobs"]
    B --> J["Continue serving if healthy"]
```

This example shows the same service applying distinct policies by scope: data errors stay scoped to jobs, faulty workers are isolated, and process crashes are recovered by supervisors.

## 16. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| "If one task fails, the process must die." | Task boundaries can record errors, clean up, and let other tasks continue if state stays valid. |
| "An alive process means a healthy service." | Processes can deadlock, exhaust workers, or fail readiness without exiting. |
| "Every exception affects only a task." | Runtime policy and error types decide; some errors terminate threads or processes. |
| "If a thread dies, the process always dies." | Behavior depends on runtime and error type; processes may survive minus a worker. |
| "Process restarts restore everything." | Restarts only create fresh execution environments; RAM state and side effects need durable recovery/reconciliation. |
| "A canceled task is already stopped." | Cancellation requests may take time for tasks to observe and clean up. |
| "Retrying a task is always safe." | Prior side effects may have occurred; idempotency or outcome resolution is needed. |
| "Resources automatically clean up when tasks fail." | Task-owned resources need scoped cleanup; borrowed/shared resources require owner handling. |
| "An in-process supervisor can restart that same process after a crash." | Supervisors must reside outside the monitored process's failure domain. |
| "Fail-fast should apply to all errors for simplicity." | Routine input or dependency errors should usually be isolated; fail-fast is for untrusted state. |
| "Process crashes roll back databases and messages." | External systems do not automatically undo committed or dispatched side effects. |
| "A single process restart proves recovery." | Check readiness, state recovery, in-flight tasks, and traffic handling. |
| "High task failure rates are merely local errors." | Repeated failures can exhaust pools, queues, and process-wide resources. |
| "Task groups always keep running when one child fails." | Structured task groups may propagate errors and cancel siblings per policy. |

## 17. Self-Check Exercises

### Exercise 1. Malformed Request Data

A server handles 1,000 requests. One request has an invalid payload and its handler raises an error.

- Which failure domain is this?
- Under what conditions can the worker continue handling the next request?
- Which resources need cleanup?

**Hint:** Task/request failure. The worker can continue if the error is handled at the boundary, shared state is uncorrupted, and request resources are properly released/closed.

### Exercise 2. Hung Worker

A worker misses heartbeats for 30 seconds while the process still passes health checks.

- Is this a process crash?
- What should the supervisor do before dispatching more work?
- Can the running task be retried immediately?

**Hint:** This is a worker liveness failure inside a live process. Isolate the worker and determine task state; retry only after resolving leases/side effects to avoid duplicate execution.

### Exercise 3. Main Task Failure

A runtime binds process lifetime to the root task. The root task fails while background tasks are still running.

- Which policies might the runtime enforce?
- How must background tasks be cleaned up?
- Why is knowing who owns process lifetime critical?

**Hint:** The runtime may propagate errors and cancel children or let the process continue depending on policy. Drain/cancel and await cleanup before reclaiming contexts.

### Exercise 4. Crash After Side Effect

A worker successfully sends a transaction creation request, then the process crashes before writing `completed` status.

- Upon restart, what is the job's state?
- Why is blind retrying dangerous?
- Name two recovery mechanisms.

**Hint:** Unknown outcome. Use idempotency keys and queries/reconciliation against authoritative systems; durable transactions/outbox patterns can help depending on architecture.

### Exercise 5. Cleanup Failure

A task fails while borrowing a pooled connection. Returning the connection to the pool also fails.

- Should the task be marked as cleanly cleaned up?
- How should the connection be handled?
- When does a cleanup failure warrant widening recovery scope?

**Hint:** No. Quarantine/mark the connection unhealthy and report the cleanup failure; if the pool/shared state becomes untrustworthy or depleted, broader recovery may be required.

### Exercise 6. Process Crash and Service Availability

A service runs three process replicas. One crashes while two remain healthy.

- Which failure domain is directly impacted?
- Under what conditions can the service keep serving?
- What must be verified before a new process accepts traffic?

**Hint:** A single process failure. The service continues if capacity and routing suffice; new processes need readiness, dependency checks, and state recovery.

### Exercise 7. Restart Storm

A process crashes immediately after every restart because a dependency is unready.

- Why do continuous restarts worsen the situation?
- Which policies curb the loop?
- How should liveness and readiness be used?

**Hint:** Backoff, jitter, restart limits, and circuit breakers; live yet unready processes must not take traffic. Distinguish process bugs from unready dependencies.

### Exercise 8. Choosing Recovery Scope

A task corrupts a shared cache invariant without crashing the process.

- Should you simply mark the task failed and continue?
- How can the cache be isolated or rebuilt?
- When must the process terminate?

**Hint:** If cache invariants are untrustworthy, task boundaries are insufficient. Stop reading the cache, rebuild from authoritative sources, or isolate the component; fail-fast if corruption can spread and cannot be safely recovered.

## Key Takeaways

- Task failures and process failures are distinct failure domains; tasks can fail while processes keep running.
- Tasks, threads, workers, processes, and services are not interchangeable units; isolation boundaries depend on runtime and architecture.
- A task failure may escalate to a task group, worker, or process depending on error propagation policies.
- Process crashes terminate all in-process tasks/threads yet do not automatically roll back external side effects.
- Continue, isolate, restart, and fail-fast are distinct policies chosen based on state integrity and recoverability.
- Retries require error classification, deadlines, backoff, retry budgets, and idempotency.
- Supervisors must live outside the failure domain when restarting crashed processes.
- Restarts do not replace durable state, reconciliation, and in-flight task handling.
- Cleanup must respect ownership; never close shared resources merely borrowed by a task.
- Metrics must separate task failures, worker health, process exits, and service readiness/liveness.
- Testing must cover mid-side-effect errors, cancellations, cleanup failures, worker crashes, and process restarts.
- These principles apply to **program and software runtimes in general**, independent of any specific programming language.
