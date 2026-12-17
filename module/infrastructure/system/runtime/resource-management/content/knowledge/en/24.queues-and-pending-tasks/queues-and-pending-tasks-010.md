# Draining Queues on Shutdown and Rules for Remaining Work

## 1. Shutdown must manage both queues and running tasks

A service may accept work from HTTP requests, message brokers, schedulers, event loops, or internal producers. Once accepted, work may sit in a queue, be actively executing on a worker, wait for retry, or be scheduled for the future.

When a process stops, the system must explicitly decide:

- Which work is permitted to finish during shutdown?
- Which unstarted work must be persisted so another instance can continue it?
- Which work should be cancelled because it is no longer meaningful?
- Which work must return to the broker or route to a dead-letter queue?
- Which resources are held by tasks and who is responsible for cleanup?
- Once the grace period expires, what forced actions are permitted?

Draining is the process of stopping new intake, letting accepted work advance to a terminal state, and handling whatever remains per policy. A successful drain is not merely `queue.size() == 0`; it must also account for in-flight tasks, delayed tasks, callback cleanups, acknowledgements, and durable persistence.

In the RUNTIME_RESOURCE_MANAGEMENT module, queues themselves are resources. Every item can retain heap object graphs, payloads, buffers, request-context references, file handles, or downstream leases. Uncontrolled queue growth can exhaust heap long before workers overload.

## 2. Distinguishing work states

Never lump every task into a single "pending" number. A queue-based worker typically tracks these states:

~~~mermaid
flowchart LR
    A[Producer] --> B[Accepted]
    B --> C[Ready queue]
    B --> D[Delayed / retry]
    C --> E[In flight]
    D --> C
    E --> F{Outcome}
    F -->|Success| G[Completed]
    F -->|Retryable failure| D
    F -->|Permanent failure| H[Dead-letter]
    F -->|Cancelled| I[Cancelled]
    F -->|Shutdown handoff| J[Persisted / requeued]
~~~

| State | Meaning | Action on shutdown |
|---|---|---|
| Ready/queued | Accepted but not yet started by a worker | Drain, persist, requeue, or discard per policy |
| In-flight | Currently executing on a worker | Wait for completion or request cancellation |
| Delayed | Not yet due to run | Persist durably, reschedule, or discard if obsolete |
| Retry pending | Waiting for next attempt | Preserve attempt count/deadline and decide retry host |
| Completed | Processed successfully | Do not reprocess |
| Dead-letter | Unprocessable per policy | Keep payload and failure reason for investigation |
| Cancelled | Confirmed cancelled | Ensure resource cleanup and record final state |
| Persisted/requeued | Handed off elsewhere | Current instance no longer owns execution |

A task should be considered complete only after required side effects have committed and corresponding acknowledgements have succeeded. Simply removing a task from a queue does not mean it is complete.

## 3. Graceful drain vs. immediate shutdown

Graceful shutdown gives accepted work a window to finish. Immediate shutdown demands stopping quickly, potentially interrupting workers and discarding unstarted tasks from executor queues.

| Action | Graceful drain | Immediate/forced shutdown |
|---|---|---|
| Admission | Stop accepting new work | Stop accepting new work |
| Queued tasks | Let workers pull and process | May be evicted from executor queues |
| In-flight tasks | Let run up to deadline | Request cancellation/interrupt |
| Delayed tasks | Reschedule or persist per policy | Do not run future-scheduled tasks automatically |
| Side effects | Wait for commit/ack | May need reconciliation if outcome is ambiguous |
| Resource cleanup | Via `finally`/`close` lifecycle | Must still clean up; interrupts do not close all resources |
| Outcome | Finishes work within budget | Hands off or records unfinished work |

No single policy fits every task. Resending an email can duplicate deliveries; payments need idempotency and reconciliation; telemetry may be droppable; search index updates may be rebuildable from canonical sources.

Classify tasks before writing shutdown code. Whenever you cannot verify that work is safe to drop, default to preserving or handing off unstarted work rather than deleting it silently.

## 4. Shutdown order: quiesce first, drain second

A standard sequence:

~~~mermaid
flowchart TD
    A[Receive shutdown signal] --> B[Mark service closing]
    B --> C[Close admission and readiness]
    C --> D[Stop producers, schedulers, and consumer fetch]
    D --> E[Wait for in-flight tasks]
    E --> F{Drain finished before deadline?}
    F -->|Yes| G[Flush, commit, and ack]
    F -->|No| H[Cancel tasks past deadline]
    H --> I[Persist/requeue unstarted work]
    I --> J[Clean up held resources]
    G --> K[Close queues, clients, and executors]
    J --> K
    K --> L[Release runtime resources]
~~~

Steps must follow dependency order:

1. Mark the service as closing so endpoints and internal producers stop admitting new work.
2. Fail readiness probes so load balancers stop routing new traffic.
3. Stop schedulers, polling loops, and consumer fetches before draining queues.
4. Wait for in-progress producer/request submissions to finish so no late enqueues sneak in.
5. Drain accepted tasks.
6. Flush or commit outputs, acknowledgements, and offsets per contract.
7. Once the deadline expires, cancel or hand off remaining work.
8. Close resources used by tasks, then shut down executors/runtime owners.

Calling `executor.shutdown()` while schedulers keep submitting only causes rejections on new submissions. If broker consumers keep fetching, queues keep refilling during the drain. Admission and producer lifecycles must close first.

## 5. Rules for each class of remaining work

Before shutdown, every task class needs an explicit disposition.

Dropped tasks must carry reason codes, counts, and metrics. If business contracts guarantee delivery, tasks must be durably persisted before producers report them as accepted.

| Task class | Examples | When unable to finish in time |
|---|---|---|
| Must complete | Ledger writes, metadata commits | Persist state and hand off; reconcile if outcome ambiguous |
| Retryable | Transient dependency call failures | Preserve attempt/deadline and reschedule |
| Best effort | Metrics, auxiliary analytics | May drop with counters and logging |
| Rebuildable | Rebuilding search indexes from source of truth | Save checkpoint or leave for rebuild job |
| Expired | Notifications past their deadline | Cancel and record reason |
| Poison/permanent failure | Schema-invalid payloads | Dead-letter with root cause |
| In-flight non-interruptible | Native calls or non-cancellable transactions | Wait bounded deadline, then reconcile/terminate per owner |

Do not share one queue across tasks with differing priorities and dispositions if they can starve one another. Critical tasks should not sit behind long-running best-effort batches.

## 6. Shutdown deadlines and grace periods

Shutdowns usually face an overall deadline, such as the window an orchestrator grants before forcefully terminating the process. Never spend the entire budget draining and only then start flushing, closing connections, or cleaning up.

Partition the budget across phases:

- Stopping admission and producers.
- Draining in-flight and queued tasks.
- Handing off/persisting unstarted tasks.
- Flushing outputs and committing/acking.
- Closing resources and awaiting termination.
- Headroom for runtime hooks and process exit.

Use a monotonic deadline. Capture the start instant with `System.nanoTime()`, and at each phase compute remaining time as deadline minus current monotonic time. Never use wall clocks to measure duration since system clocks can jump.

Do not grant each phase its own independent full timeout. Assigning 20s to drain, 20s to flush, and 20s to close within a 30s total budget guarantees breaching the process deadline.

When a task has its own deadline, its effective deadline is the earlier of the task deadline and the service shutdown deadline. Never extend a task simply because the service is stopping.

## 7. Estimating drain time

A rough estimate for a uniform queue is waiting task count divided by measured completion rate. With identical workers, aggregate throughput approximates the sum of per-worker throughput if downstream is not bottlenecked.

This is only a rough approximation. It ignores running tasks, heterogeneous task costs, retries, rate limits, queue partitions, lock contention, and downstream slowdowns.

Little's Law relates average work in the system, throughput, and average residence time in steady state. Never treat it as a drain guarantee while arrival rate still exceeds completion rate.

To predict real shutdown behavior, monitor:

- Queue depth and oldest task age.
- In-flight task count.
- Recent completion rate.
- Processing duration p50/p95/p99.
- Retry/delayed counts.
- Dependency latency and rate limits.
- Flush/commit/ack duration.
- Active worker count.

If oldest task age rises while queue depth stays flat, tasks may be starving or workers blocked. Queue size alone never proves forward progress.

## 8. Java ExecutorService: shutdown and awaitTermination

With `ExecutorService`, `shutdown()` stops accepting new tasks while allowing already-submitted tasks to finish. `awaitTermination()` waits for termination. `shutdownNow()` best-effort requests stopping running tasks—usually via interrupts—and returns unstarted `Runnable`s.

Example graceful followed by forced shutdown:

~~~java
import java.util.List;
import java.util.concurrent.TimeUnit;

executor.shutdown();

boolean terminated =
    executor.awaitTermination(20, TimeUnit.SECONDS);

if (!terminated) {
    List<Runnable> neverStarted = executor.shutdownNow();
    handoffNeverStarted(neverStarted);

    terminated =
        executor.awaitTermination(5, TimeUnit.SECONDS);
}

if (!terminated) {
    reportExecutorDidNotTerminate();
}
~~~

Key behavior:

- `shutdown()` closes executor admission.
- Running tasks can finish and workers continue pulling queued tasks.
- After the grace period, `shutdownNow()` requests rapid stopping.
- Returned `Runnable`s never started; the application must persist, requeue, or discard them.
- `awaitTermination()` returning `false` means the executor did not terminate within the timeout.

Never assume `shutdownNow()` kills running threads. Java provides no safe mechanism to forcibly terminate arbitrary threads. Tasks must cooperate with interruption or deadlines.

### 8.1. Preserving interrupts

If the shutdown coordinator thread is interrupted, do not swallow the signal:

~~~java
try {
    executor.shutdown();
    if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
        List<Runnable> pending = executor.shutdownNow();
        handoffNeverStarted(pending);
        executor.awaitTermination(5, TimeUnit.SECONDS);
    }
} catch (InterruptedException interrupted) {
    List<Runnable> pending = executor.shutdownNow();
    handoffNeverStarted(pending);
    Thread.currentThread().interrupt();
}
~~~

In production, cleanup/handoff inside `catch` must also be bounded and never block indefinitely. After restoring the interrupt flag, higher-level callers decide how to finish exiting.

### 8.2. Unstarted Runnables are not automatically durable

The list returned by `shutdownNow()` contains only tasks that never started per executor contract. It does not persist payloads automatically or necessarily carry enough business metadata to requeue.

If handoff is needed, wrap each task in an envelope containing task ID, payload reference, attempt count, deadline, idempotency key, and disposition. Never rely on `Runnable.toString()` to reconstruct work.

With `submit()`, tasks are typically wrapped in `FutureTask`. When unstarted tasks are evicted from the queue, callers' `Future`s will not automatically complete as business logic might expect. Maintain a task registry/handle and explicitly complete or cancel `Future`s during handoff.

## 9. Bounded queues and admission control

An unbounded queue can hold millions of tasks, each retaining large payloads and object graphs. When producers outpace consumers, heap grows until GC thrashing or `OutOfMemoryError`.

Bound queues by both count and estimated bytes when payload sizes vary:

- Maximum queued tasks.
- Maximum retained payload bytes.
- Maximum waiting producers.
- Maximum task age or deadline.
- Maximum in-flight concurrency.
- Per-tenant or per-priority quotas.

When full, the choice must be explicit:

- Block producers up to a short timeout.
- Reject tasks so callers retry or receive overload errors.
- Persist tasks to a durable queue.
- Drop best-effort tasks per policy.
- Coalesce same-key tasks if only latest state matters.

Never block event-loop threads waiting on queue capacity. Never blindly use `CallerRunsPolicy` if blocking tasks could run on ingress threads and stall all traffic.

### 9.1. Admission must close atomically with shutdown

A race occurs when a producer sees the service is not closing, gets preempted, shutdown starts draining, and then the producer resumes and enqueues. New tasks appear after the queue looked empty.

Use an admission gate or producer registry to coordinate:

1. Transition state to `CLOSING`.
2. Reject new producers.
3. Wait for submissions currently inside the critical section to finish.
4. Only then inspect the queue snapshot and start draining.

During executor shutdown, still catch `RejectedExecutionException` because races or late components may still submit. Translate rejections into explicit business outcomes rather than ignoring them.

### 9.2. Bounded-queue executor example

A `ThreadPoolExecutor` can use `ArrayBlockingQueue` to cap waiting tasks:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
    8,
    8,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(500),
    new ThreadPoolExecutor.AbortPolicy());
~~~

When the queue is full and workers hit max, `AbortPolicy` throws `RejectedExecutionException`. Callers must convert rejection into an overload response, backoff retry, or durable handoff per task policy. Never swallow the exception and pretend the task was accepted.

`ThreadPoolExecutor.getQueue().size()` is helpful for metrics and diagnostics, yet it is only a point-in-time snapshot. Queue state can change right after reading; never use this snapshot to declare drain complete or arbitrarily remove tasks while the executor is still active.

## 10. Delayed queues and ScheduledExecutorService

Delayed tasks not yet due differ from ready tasks. Shutdown must decide whether to execute delayed tasks, reschedule them on another instance, or discard them.

With `ScheduledThreadPoolExecutor`, two settings matter:

- `setExecuteExistingDelayedTasksAfterShutdownPolicy(false)`: prevents remaining delayed tasks from running after shutdown per this policy.
- `setContinueExistingPeriodicTasksAfterShutdownPolicy(false)`: stops periodic tasks from continuing after shutdown.

Example:

~~~java
import java.util.concurrent.ScheduledThreadPoolExecutor;

ScheduledThreadPoolExecutor scheduler =
    new ScheduledThreadPoolExecutor(2);

scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);
~~~

If delayed tasks carry business work, persist schedules or next-run timestamps before closing the scheduler. If they are best-effort cache refreshes, discard them and let new instances warm up.

Never use an in-memory scheduler queue as a durable scheduler. In-memory scheduled tasks vanish when the process exits.

### 10.1. Retry queues

Retries must preserve:

- Task ID and idempotency key.
- Attempt count.
- Error class/reason.
- Next eligible timestamp.
- Absolute deadline.
- Retry budget and backoff policy.

During shutdown, never reset attempt counts or dump all retries into immediate execution. That triggers retry storms when new instances start.

## 11. Consumer loops and poison pills

With custom-managed `BlockingQueue` consumers, a sentinel/poison pill can tell workers to stop after draining all items ahead of it in a FIFO queue.

Requirements:

- Stop producers before sending sentinels.
- Send one sentinel per consumer that must stop.
- Keep sentinels strictly distinct from valid payloads.
- Bounded queues can block sending sentinels; enforce a deadline or use a separate control channel.
- On priority queues or multi-partition setups, sentinels may not land behind every task needing drain.
- Consumers must handle sentinels on every exit path.

Poison pills rarely suit executors. `ExecutorService` already provides shutdown semantics; do not inject sentinels into `ThreadPoolExecutor` `Runnable` queues.

If a consumer dies before reading a sentinel, the controller must detect worker termination and handle remaining tasks. Never assume all workers stopped merely because sentinels were enqueued.

## 12. Message brokers: acks, visibility timeouts, and draining

With brokers, queues live outside the process. Consumer shutdown must manage messages fetched but not yet acked.

A safe flow:

1. Stop fetching/polling new messages or pause the consumer.
2. Wait for running handlers within the grace period.
3. Ack/commit messages only after side effects succeed per contract.
4. On deadline expiry, cancel handlers if possible.
5. Leave unacked messages for broker redelivery or explicitly nack/requeue.
6. Ensure idempotency makes repeated processing safe.
7. Close consumers/channels after offset/ack states are settled.

For brokers using visibility timeouts or leases, messages can redeliver if consumers hold them too long without renewing leases. If shutdown begins mid-handler, ensure leases do not expire before commit, or abort cleanly and let the broker redeliver.

Never ack first and process side effects afterward without a transactional guarantee. Crashing after ack and before commit loses messages without completing business actions.

## 13. At-least-once, duplicate deliveries, and idempotency

Most production queues/brokers provide at-least-once delivery. After timeouts, reconnects, or shutdowns, messages can redeliver even when an earlier attempt already completed side effects.

Design handlers for duplicates:

- Use stable message IDs or idempotency keys.
- Write business results and processed state in the same transaction when possible.
- Use unique constraints/deduplication stores.
- Ensure retries do not repeat side effects.
- Ack only after state is committed.
- Provide reconciliation for ambiguous outcomes.

Never claim exactly-once merely because a broker supports transactions or consumers send acks. End-to-end exactly-once depends on downstream side effects and transaction boundaries.

## 14. Dead-letter queues and poison messages

A message that fails due to bad payloads, incompatible schemas, or invariant violations must not retry forever.

Rules:

- Separate retryable from permanent errors.
- Cap attempt counts.
- Apply backoff and jitter.
- Beyond thresholds, move to a DLQ with original payload/reference, message ID, attempt count, and failure reason.
- Preserve correlation IDs and timestamps for investigation.
- Keep secrets and sensitive data out of unguarded logs.
- Maintain DLQ replay procedures once fixes ship.

Shutdown should not turn every interrupted task into a DLQ record. Route to DLQ only when permanent/attempt policies trigger; tasks halted due to shutdown usually need requeuing without incrementing business failure counts.

## 15. Persist tasks before confirming acceptance

If tasks must survive restarts, in-memory queues are insufficient. Producers should consider a task accepted only once durable storage or the broker confirms persistence.

Common patterns:

- Durable broker queues.
- Database task tables with `READY`/`LEASED`/`COMPLETED` states.
- Transactional outboxes committing business updates and event intents together.
- Write-ahead logs or append-only task journals.

Task records should store ID, payload or reference, `createdAt`, deadline, attempt, priority, idempotency key, and state version.

During shutdown, durable queued tasks can safely remain for another instance. In-flight tasks need explicit commit, rollback, or requeue decisions. Whenever outcomes are ambiguous, reconciliation and idempotency are mandatory.

## 16. Running tasks: cooperative cancellation

In-flight tasks may hold sockets, files, direct buffers, locks, transactions, or permits. Interrupts are only signals; each task needs a cancellation path.

Long tasks should:

- Check interruption at sensible boundaries.
- Use blocking APIs with timeouts.
- Propagate deadlines into downstream calls.
- Close streams/sockets when cancellation is requested.
- Never swallow `InterruptedException`.
- Clean up resources in `finally` or `try-with-resources`.
- Never commit partial results as success unless invariants hold.

Example:

~~~java
import java.io.InputStream;

void process(Task task) throws InterruptedException {
    try (InputStream input = openInput(task)) {
        while (true) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Shutdown requested");
            }

            int count = input.read();
            if (count < 0) {
                break;
            }

            processChunk(count);
        }
        commitResult(task);
    }
}
~~~

This is a simplified example; if `read()` can block long, configure socket/read timeouts or close the input stream to wake the blocked call. Polling interrupts between reads does nothing if `read()` never returns.

Never use `Thread.stop()` or unsafe forced thread termination. If a native call cannot be cancelled, enforce process/orchestrator-level deadlines and reconcile ambiguous side effects.

## 17. Release local resources when handing off tasks

When persisting/requeuing a task, release all local resources held on the old instance:

- Return semaphores/permits.
- Close response bodies and streams.
- Release buffers back to owners.
- Close file handles.
- Roll back or commit transactions per policy.
- Cancel local timers/callbacks.
- Clear request contexts and tracing scopes.

Never persist arbitrary Java `Runnable`s or live object graphs as durable payloads. Serialize a versioned task envelope with an explicit schema; never serialize resource handles, threads, sockets, or objects holding live references.

## 18. Queue fairness, priority, and starvation during drain

In priority queues, low-priority tasks can starve if high-priority tasks arrive continuously. During shutdown, starvation prevents draining even while throughput stays healthy.

Mitigations:

- Stop admission before draining.
- Use aging or quotas across priority classes.
- Drain partitions within explicit budgets.
- Track oldest age per class/partition.
- Enforce deadlines or expirations on stale tasks.
- Prevent retry storms from consuming all workers.

In FIFO queues, a very slow head task blocks trailing tasks (head-of-line blocking). Separate workloads by cost or dependency so one heavy task does not stall everything else.

## 19. Observability for queue drains

Track metrics by state and over time:

| Metric | Meaning |
|---|---|
| `queue_ready_depth` | Ready tasks waiting |
| `queue_delayed_depth` | Tasks waiting until scheduled due time |
| `queue_oldest_age` | Age of the oldest task |
| `queue_wait_duration` | Time from accepted to start |
| `task_processing_duration` | Processing duration |
| `task_end_to_end_duration` | Total time from enqueue to terminal state |
| `task_in_flight` | Running tasks |
| `task_completed_total` | Completed tasks |
| `task_cancelled_total` | Cancelled tasks |
| `task_rejected_total` | Rejected tasks |
| `task_requeued_total` | Tasks handed off/requeued |
| `task_dead_letter_total` | Tasks moved to DLQ |
| `task_retry_total` | Retry executions |
| `queue_drain_remaining` | Tasks remaining in drain |
| `queue_drain_duration` | Drain duration |
| `shutdown_deadline_remaining` | Remaining shutdown budget |

Queue depth dropping while in-flight rises may simply mean workers picked up more work. Queue depth at 0 with 10 in-flight tasks means draining is not finished yet.

Oldest age climbing while depth holds steady indicates blocked workers or task starvation. Falling completion rate paired with rising dependency latency points to slow downstream dependencies delaying the drain.

Never put payloads, task IDs, or unbounded tenant IDs into metric labels. Use bounded task types, queue names, priority classes, and dependencies.

## 20. Runbook when a queue fails to drain

When shutdown nears its deadline with backlog remaining:

1. Verify admission is closed.
2. Confirm producers, schedulers, and broker fetches have stopped.
3. Compare ready, delayed, retry, and in-flight counts.
4. Check oldest task age and completion rate.
5. Find blocked workers via thread dumps or JFR.
6. Check dependency timeouts, connection pools, and rate limits.
7. Separate tasks safe to cancel from tasks requiring persistence/requeue.
8. Inspect acknowledgements, offsets, and visibility leases.
9. Hand off unstarted tasks before closing executors.
10. Close task-held resources and verify termination.
11. If side-effect outcomes are unclear, write reconciliation records rather than marking success.

Never extend grace periods indefinitely to hide backlogs. If drains routinely miss deadlines, fix capacity, task cost, dependency latency, or admission policies.

## 21. Testing shutdown and remaining work

Scenarios to verify:

- Shutdown with empty queue.
- Shutdown with full queue.
- Producers submitting concurrently with admission stop.
- Workers finishing just before and just after deadline.
- Tasks interrupted during blocking I/O.
- Tasks ignoring interrupts and failing to terminate.
- Delayed/periodic tasks still scheduled.
- Retry queues with tasks near expiry.
- Broker redelivery after consumer closes.
- Duplicate delivery after DB commit before ack completes.
- DLQ routing upon reaching attempt limits.
- Persisting/requeuing unstarted tasks.
- Cleaning up buffers/files/sockets when tasks are cancelled.
- Repeated shutdown calls or multiple shutdown signals.
- Executor failing to terminate, with process reporting clear status.

Use latches, fake clocks, and test brokers to control ordering and timing deterministically. Avoid long flaky sleeps. Verify queue states, terminal task states, side effects, and post-shutdown resource counts.

## 22. Common mistakes

- **Calling `shutdown()` and exiting immediately:** skips waiting for tasks or flushing outputs.
- **Letting producers keep enqueuing during drain:** queues never hit zero.
- **Treating an empty queue as drain complete:** in-flight tasks may still hold resources.
- **Treating `shutdownNow()` as a thread kill command:** interrupts do not forcibly halt tasks.
- **Discarding unstarted `Runnable`s:** loses queued tasks when the executor closes.
- **Requeuing without idempotency:** side effects can run twice.
- **Acking before commit:** process crashes can lose messages.
- **Retrying every error forever:** poison messages pin capacity and generate repeat load.
- **Dumping delayed tasks into ready queues on restart:** triggers unintended bursts.
- **Excluding flush/close duration from grace periods:** blows shutdown deadlines.
- **Using unbounded queues:** backlogs retain heap and risk OOM.
- **Blocking event loops waiting for queue capacity:** stalls ingress and callbacks.
- **Swallowing `InterruptedException`:** tasks fail to cooperate with shutdown.
- **Closing buffers/sockets while tasks still use them:** causes use-after-release or erratic I/O errors.
- **Marking handed-off tasks as completed:** blurs completed vs. persisted/requeued outcomes.

## 23. Queue-drain on shutdown checklist

- [ ] Task classes and shutdown dispositions are explicitly defined.
- [ ] `CLOSING` state and admission gate exist.
- [ ] Readiness, producers, schedulers, and broker fetches stop first.
- [ ] In-progress submissions finish before finalizing the drain.
- [ ] Ready, delayed, retry, and in-flight counts are tracked separately.
- [ ] One overall monotonic deadline governs all phases.
- [ ] Workers wait within a bounded grace period.
- [ ] In-flight tasks support cooperative cancellation and cleanup.
- [ ] Unstarted tasks are persisted/requeued before closing executors.
- [ ] Acks/commits occur only after side effects per contract.
- [ ] Idempotency protects duplicate deliveries/retries.
- [ ] Attempt limits, backoff, and DLQs handle permanent failures.
- [ ] Scheduled/delayed tasks have explicit restart policies.
- [ ] No unbounded queues or unbounded waiters exist.
- [ ] Event loops never block during drain.
- [ ] Metrics track queue age, completion rate, and remaining drain work.
- [ ] Executor/consumer termination and resource release are verified.
- [ ] Deadline, interrupt, duplicate, and handoff paths are tested.

## 24. Guiding principles

Queue draining is a lifecycle coordination workflow: close admission, halt producers, wait for accepted work, and decide explicitly what happens to unstarted or unfinished tasks. Executor shutdowns, broker acknowledgements, delayed tasks, and durable handoffs carry distinct contracts; handle each through its rightful queue owner.

Use a measurable total deadline, capacity-bounded queues, cancellable/timeout-aware tasks with idempotency, and separate `completed` from `persisted/requeued`. Complete shutdown only once tasks reach terminal states or durable handoffs, resources are cleaned up, and remaining state is recorded observably.
