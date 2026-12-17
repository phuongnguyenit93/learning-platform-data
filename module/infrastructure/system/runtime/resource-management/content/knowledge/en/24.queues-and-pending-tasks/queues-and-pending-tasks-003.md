# Block, Reject, Drop, and Timeout Policies When a Queue Is Full

Queues absorb temporary mismatches between work intake speed and processing speed. When a queue becomes full, the system must decide whether to wait longer, reject new work, drop waiting work, or time out and return an error. Each choice impacts latency, throughput, threads, heap, business correctness, and resilience when dependencies slow down.

A bounded queue protects the runtime only when its full-queue policy is explicitly designed. If producers block indefinitely, threads and request contexts remain pinned. If tasks are dropped arbitrarily, business data can be lost. If rejections cause callers to retry immediately, load can escalate into a retry storm. In **RUNTIME_RESOURCE_MANAGEMENT**, select policies based on workload type, deadlines, data-loss tolerance, and resource budgets.

## 1. What does "queue full" mean?

A bounded queue has a finite capacity. Once waiting items reach capacity, adding another item cannot succeed immediately.

Distinguish:

- **Queue capacity:** maximum number of items allowed to wait.
- **Active workers:** number of tasks currently being processed.
- **Pending tasks:** number of accepted tasks that have not yet started.
- **In-flight work:** running tasks plus waiting tasks.
- **Admission:** the decision of whether to accept new work into the system.

For example, an executor has 8 workers and a queue capacity of 100. When all 8 workers are busy and the queue holds 100 tasks, 108 tasks in total have been accepted. The 109th task must go through a rejection policy or admission gate.

Queue capacity does not include running tasks. Therefore, budgets must account for both active workers and waiting elements.

## 2. Bounded vs. unbounded queues

A bounded queue limits the number of waiting elements. When full, producers must wait, be rejected, or drop work per policy.

An unbounded queue has no finite application-configured capacity. In practice, it is still bounded by heap, data structures, and process limits. When producers stay faster than consumers, the queue can grow until latency becomes unacceptable or the JVM runs out of memory.

| Queue type | Benefits | Risks |
|---|---|---|
| Bounded | Bounds pending memory and creates an explicit overload signal | Requires a full-queue policy |
| Unbounded | Producers rarely see rejections under normal load | Backlog grows, latency and heap climb, risk of OOM |
| Synchronous handoff | Holds no waiting elements; producer must meet a ready consumer/worker | Easily rejects or blocks when no worker is free |

Do not treat an unbounded queue as a way to avoid queue-full errors. It typically converts a controlled rejection into an unobservable backlog and memory exhaustion.

## 3. Four main policies when a queue is full

| Policy | Behavior when full | Primary impact |
|---|---|---|
| Block | Producer waits until space opens or timeout expires | Backpressure, but pins threads/callers |
| Reject | Immediately refuse new tasks | Fail-fast; caller must handle overload |
| Drop | Discard the new task or a waiting task | Preserves resource bounds; accepts losing work |
| Timed wait | Wait for a bounded duration then reject/timeout | Balances brief waits with deadline protection |

A timeout is a time limit on a wait operation or task. It is not strictly a standalone policy: you can use a timed block followed by rejection, or use a deadline to drop expired tasks before execution.

## 4. Block: producer waits until queue space opens

Blocking means the producer cannot enqueue immediately and waits until a consumer frees space. Once the consumer creates capacity, the producer proceeds.

A `BlockingQueue` supports different operations:

~~~java
BlockingQueue<Task> queue = new ArrayBlockingQueue<>(100);

queue.put(task); // Waits indefinitely until space is available.
~~~

`put()` can hold a producer thread for a long time. If the producer is a request thread, its request context and stack remain alive while waiting. If the producer is an event-loop thread, blocking can stall processing for many other connections.

Blocking is suitable only when the producer can safely wait and has an overall time limit. Avoid blocking on threads shared by I/O event loops, schedulers, or callbacks that must keep making progress to drain the queue.

## 5. Blocking creates backpressure but can propagate backward

Backpressure is the mechanism that slows down upstream emitters when downstream lacks capacity. Blocking producers can create natural backpressure: when the queue fills, upstream stops sending more.

However, if blocking propagates across multiple layers, one bottleneck can exhaust threads across the entire system:

1. Workers slow down calling the database.
2. The database task queue fills up.
3. Request threads block while enqueueing.
4. The request thread pool is exhausted.
5. Health checks and unrelated endpoints also have no threads left to run.

This is thread starvation caused by unbounded backpressure. Backpressure must propagate through mechanisms tailored to each layer, such as Reactive Streams demand, bounded semaphores, or timed admission.

## 6. Reject: refusing new work

Rejection returns a failure when the queue has no space left or the system has reached its concurrency limit. Callers receive an exception, status, or failed admission result to decide whether to retry, fail, or degrade.

With Java's `ThreadPoolExecutor`, `AbortPolicy` throws `RejectedExecutionException` when the executor cannot accept a task:

~~~java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        8,
        8,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.AbortPolicy()
);

executor.execute(task);
~~~

Rejection makes overload observable and avoids holding callers indefinitely. At the HTTP layer, a service may translate this into 429 for client-scoped limits or 503 when the service temporarily lacks capacity, depending on the API contract.

Never catch `RejectedExecutionException` and ignore it. Every rejection must have a clear business policy and dedicated metrics.

## 7. Drop newest: discarding incoming work

Drop-newest keeps tasks already in the queue and discards the newly arriving task when the queue is full.

This fits best-effort data where older tasks retain more value than newer ones, or where preserving intake order matters. For instance, some telemetry events may be dropped under overload if dashboards remain useful with partial data.

The risk is that the newest task might hold more important current state. If the queue carries state snapshots, drop-newest can leave consumers processing stale data.

When dropping, increment a counter, record the reason, and consider whether to sample/log metadata. Do not log full sensitive payloads just to record a drop.

## 8. Drop oldest: discarding the oldest waiting task

Drop-oldest evicts the element at the head of the queue to make room for the new task. This can fit workloads favoring the freshest state, such as dashboard updates or cache refreshes where older data loses value once a newer snapshot arrives.

Do not use drop-oldest for commands that must execute once, financial transactions, audit events, or work with strict business ordering.

In Java, `ThreadPoolExecutor.DiscardOldestPolicy` drops the task at the head of the queue and retries submitting the new task. This is a lossy policy: the old task is dropped without necessarily notifying the original caller directly. If the executor is shut down, the handler does not guarantee the new task will run.

Do not confuse `DiscardOldestPolicy` with durable storage or a dead-letter queue.

## 9. Standard ThreadPoolExecutor rejection handlers

`ThreadPoolExecutor` provides four built-in handlers:

| Handler | Behavior |
|---|---|
| `AbortPolicy` | Throws `RejectedExecutionException` |
| `CallerRunsPolicy` | Runs the task on the thread calling `execute()`, if the executor is not shut down |
| `DiscardPolicy` | Silently drops the new task |
| `DiscardOldestPolicy` | Drops the head task from the queue and retries submitting the new task, if the executor is not shut down |

These handlers have distinct semantics. `CallerRunsPolicy` creates backpressure by forcing the caller to run the task. `DiscardPolicy` easily hides data loss without separate metrics. `DiscardOldestPolicy` discards older queued work. `AbortPolicy` makes rejection most explicit.

When the executor is shut down, `CallerRunsPolicy` and the standard discard policies may not execute the task; callers must not assume that `execute()` returning without an exception guarantees the task will run. If guaranteed handling is required, use an appropriate handler and manage shutdown state explicitly.

## 10. CallerRunsPolicy is not always safe

`CallerRunsPolicy` executes the task on the thread that invoked `execute()`. This slows down the producer and can relieve queue pressure.

However, the task might end up running on:

- An HTTP request thread.
- An event-loop thread.
- A scheduler thread.
- A thread holding locks or transactions.
- A thread with a tight deadline.

If the task blocks on a database or slow dependency, the caller thread is pinned too. If the task submits further tasks into the same executor or needs a lock already held by the caller, it can cause deadlocks or unpredictable reentrancy.

Use `CallerRunsPolicy` only when the calling thread can safely execute the task. On event loops, it is usually better to reject fast and signal overload upstream.

## 11. Timed block: waiting within a time bound

If you want to give the queue a chance to free capacity without waiting forever, use a timed `offer`:

~~~java
boolean accepted = queue.offer(
        task,
        200,
        TimeUnit.MILLISECONDS
);

if (!accepted) {
    throw new RejectedExecutionException(
            "Queue remained full after admission timeout");
}
~~~

`offer()` with a timeout waits at most the specified duration and returns `false` if the queue remains full. If the thread is interrupted, it throws `InterruptedException`; callers should preserve interrupt status when propagating errors upward.

This snippet applies to a `BlockingQueue` managed directly by the application. `ThreadPoolExecutor.execute()` does not accept an enqueue timeout parameter. Do not call `queue.put()` from inside a rejection handler without handling shutdown, cancellation, and deadlocks.

## 12. Timed wait vs. task execution timeout

Several distinct time limits exist:

| Limit | Starts when | Ends when |
|---|---|---|
| Admission/enqueue timeout | Caller requests to insert task into queue | Task is accepted or rejected |
| Queue wait timeout | Task is enqueued | Task starts or expires |
| Execution timeout | Task starts running | Task completes or cancellation is requested |
| Request deadline | Request begins | Entire request finishes |
| Shutdown grace period | Service begins draining | Shutdown wait expires |

A task can be enqueued successfully yet sit in the queue for too long. An admission timeout does not bound waiting time after enqueue. Check deadlines when a worker picks up the task so expired tasks are discarded before consuming downstream resources.

Execution timeouts also do not automatically stop running code. Cancellation or interruption is only a request; tasks must cooperate and resources must be cleaned up by proper ownership.

## 13. Queue wait timeouts and deadline propagation

If a request has an overall deadline, queue wait time must consume part of that budget. When the task starts, less time remains for execution.

Use `System.nanoTime()` to compute remaining duration:

~~~java
long deadlineNanos = System.nanoTime()
        + requestBudget.toNanos();

long remainingNanos =
        deadlineNanos - System.nanoTime();

if (remainingNanos <= 0) {
    throw new TimeoutException("Request deadline exceeded");
}
~~~

`System.nanoTime()` is suited for measuring durations because it is independent of wall-clock adjustments. Do not reset a fresh deadline at every layer if you want to protect an end-to-end request budget.

Propagate the deadline or remaining budget across the queue, worker, database, and HTTP client. If a task starts past its deadline, skip or cancel it per policy instead of performing work that has lost value.

## 14. In what order does ThreadPoolExecutor decide to enqueue or reject?

When `execute()` is called, `ThreadPoolExecutor` typically follows this order:

1. If current worker count is below `corePoolSize`, try creating a new worker to run the task.
2. Once `corePoolSize` is reached, try adding the task to the queue.
3. If the queue rejects the task, try creating a new worker up to `maximumPoolSize`.
4. If no more workers can be created or the executor is shut down, invoke the rejection handler.

Thus, queue capacity and `maximumPoolSize` jointly govern concurrency. A large queue keeps the executor enqueueing long before scaling workers beyond `corePoolSize`.

With an unspecified-capacity `LinkedBlockingQueue`, the queue is effectively unbounded up to integer/memory limits; the executor rarely scales workers past `corePoolSize`. Use `ArrayBlockingQueue` or another bounded queue when explicit pending limits are needed.

## 15. Do not use queue capacity as a substitute for an in-flight limit

Queue capacity bounds only waiting tasks. While workers are running, each task may also retain:

- Request contexts and trace spans.
- Buffers, payloads, or object graphs.
- Sockets or connection leases.
- Futures/callbacks and caller references.
- Transactions or locks.
- Thread stacks while executing.

An in-flight budget must include both active and pending tasks. If you want to cap total admitted tasks, place an admission semaphore or equivalent gate in front of the executor.

Never inspect queue size alone to conclude the system has capacity. The queue can be empty while all workers are blocked indefinitely.

## 16. Bounded admission with a Semaphore

An admission gate can bound total running plus waiting tasks. The example below assumes all submissions pass through the same gate and the executor uses `AbortPolicy`:

~~~java
final class PermitTask implements Runnable {
    private final Runnable delegate;
    private final Semaphore permits;
    private final AtomicBoolean claimed = new AtomicBoolean();

    PermitTask(Runnable delegate, Semaphore permits) {
        this.delegate = delegate;
        this.permits = permits;
    }

    @Override
    public void run() {
        if (!claimed.compareAndSet(false, true)) {
            return;
        }

        try {
            delegate.run();
        } finally {
            permits.release();
        }
    }

    void discardBeforeRun() {
        if (claimed.compareAndSet(false, true)) {
            permits.release();
        }
    }
}
~~~

The submit function waits for a permit for a bounded duration:

~~~java
void submitBounded(
        ThreadPoolExecutor executor,
        Semaphore permits,
        Runnable task,
        long timeout,
        TimeUnit unit) throws InterruptedException {

    if (!permits.tryAcquire(timeout, unit)) {
        throw new RejectedExecutionException(
                "Admission capacity unavailable");
    }

    PermitTask wrapped = new PermitTask(task, permits);
    try {
        executor.execute(wrapped);
    } catch (RejectedExecutionException rejected) {
        wrapped.discardBeforeRun();
        throw rejected;
    }
}
~~~

If the task is accepted, `PermitTask` releases the permit in `finally` after actual execution finishes. If the executor rejects, `discardBeforeRun()` releases the permit since the task will not run. The semaphore permit count should match the desired total in-flight budget, usually no greater than maximum workers plus queue capacity.

This example assumes the executor uses `AbortPolicy`; do not replace it with `DiscardPolicy` or `DiscardOldestPolicy` because those handlers can drop tasks without notifying the wrapper. If a task was enqueued and later removed before running, the coordinator must call `discardBeforeRun()` on the removed wrapper. When `shutdownNow()` returns pending tasks, clean up permits for unstarted `PermitTask` instances. Never release permits for tasks that already started; workers release them in `finally`.

## 17. Blocking rejection handlers can deadlock

Some custom rejection handlers call `queue.put(task)` to wait for capacity. This looks simple but introduces serious risks:

- The executor may shut down after the handler checks state.
- A task may be enqueued after workers have stopped, leaving no one to process it.
- Workers from the same executor submit child tasks and block waiting on the queue while all workers are already waiting.
- Event-loop or request threads get blocked.
- Caller cancellation and deadlines are not propagated into `put()`.

If timed blocking is needed, place an admission gate outside the executor or use a queue/dispatcher with explicit lifecycle management. Never turn a rejection handler into a hidden second unbounded wait queue.

## 18. Dropping is valid only when losing work is acceptable

Dropping is a business policy, not merely a performance optimization. Before dropping, establish:

- Can the task be reconstructed from newer state?
- Can events be lost without breaking correctness?
- Are audit or delivery guarantees required?
- Does the caller know the task was dropped?
- Can it be written to a durable queue or dead-letter queue instead?
- Are metrics and alerts needed when the drop rate climbs?

Best-effort telemetry, progress updates, or cache refreshes may tolerate drops. Money transfers, order writes, audit trails, command messages, and events requiring exact processing should not be dropped silently.

## 19. Rejection in message brokers vs. executors

In a message broker, rejection can mean refusing a message, negative acknowledging, requeuing, or routing to a dead-letter queue. Each choice affects delivery semantics:

- Immediate requeue can cause a hot loop when consumers stay busy.
- Delayed/backoff requeue helps curb retry storms.
- Dead-lettering isolates messages for investigation or separate handling.
- Reject without requeue can remove messages from the main flow.
- Acking only after successful processing avoids losing messages but can lead to redelivery.

Consumers can receive the same message again if the process crashes after executing a side effect but before acking. Handlers therefore require idempotency or deduplication when the broker provides at-least-once delivery.

Do not use executor drop policies to mimic broker semantics; message delivery must follow the messaging system's contract.

## 20. Prefetch and consumer concurrency are distinct limits

In message brokers, prefetch typically limits how many messages the broker delivers to a consumer before acknowledgement. Consumer concurrency limits how many handlers execute simultaneously. An application-side queue may add another layer.

If prefetch is too large, the consumer can hold many message payloads in memory and message age rises. If prefetch is too small, workers may starve when network latency is high.

Sum unacked messages, messages pending in application queues, and messages actively processing. Do not look only at broker queue depth, because messages already delivered to consumers are gone from the broker ready queue yet still consume heap and processing time.

## 21. Timeout on a full queue must have clear business semantics

When timed admission expires, the application must pick a clear outcome:

- Return an overload error so callers can retry later.
- Reject retryable requests per deadline.
- Drop best-effort tasks and record metrics.
- Persist work to a durable queue for deferred processing.
- Fall back to a degraded path or cached data.
- Cancel the request if the overall deadline expired.

Never return success just because a request entered a queue if the system does not guarantee later execution. If an API provides asynchronous acceptance, supply an acknowledgement/ID so callers can query status and understand acceptance semantics.

## 22. Queue age matters more than queue depth in many workloads

Queue depth tells you how many items are waiting, not how long the oldest task has been waiting.

For example, a queue depth of 20 can be normal when workers process fast. Yet 20 tasks waiting 30 seconds may already be past deadline and worthless.

Monitor:

- Average and p95/p99 wait times.
- Oldest task age.
- Time from enqueue to start.
- Rate of tasks expiring before execution.
- Tasks dropped/rejected due to expiry.
- Execution time after start.

Attach an enqueue timestamp or deadline to task metadata. Avoid wall-clock timestamps for measuring durations if system clocks can adjust; use monotonic time in-process.

## 23. Sizing queues by latency budgets

A queue should not be large simply because heap has room. One initial estimate uses Little's Law:

~~~text
average queue length = arrival rate x average queue wait
~~~

If a system receives an average of 200 tasks/second and targets around 100 ms average queue wait:

~~~text
200 x 0.1 = 20 pending tasks
~~~

This is a steady-state estimate, not an exact burst capacity. Queue size must be verified via load testing with realistic service-time distributions and bursts.

If arrival rate exceeds service rate over a long period, the backlog grows until the queue fills. Raising capacity only delays overload; it does not fix insufficient throughput.

## 24. Estimating time to fill a queue

If arrival rate is λ tasks/second and service rate is μ tasks/second, when λ exceeds μ, backlog grows at roughly λ - μ tasks/second under simplified conditions.

~~~text
time to fill queue
    ~= remaining queue slots / (arrival rate - service rate)
~~~

For example, a queue has 300 slots left, producers send 500 tasks/second, and consumers process 400 tasks/second:

~~~text
300 / (500 - 400) = 3 seconds
~~~

This is an approximation assuming steady rates. It illustrates that queues absorb only short bursts; during sustained overload, you must reduce admission, scale downstream capacity, or drop/spill work to durable storage per business rules.

## 25. Fairness and starvation

FIFO queues preserve enqueue order, but do not guarantee fair service across tenants or priorities if one source submits continuously.

Risks:

- High-volume tenants filling the entire queue.
- Long tasks blocking short tasks.
- Low-priority tasks never running.
- Retries crowding out fresh tasks.
- One slow dependency holding workers and starving unrelated groups.

Use per-tenant quotas, separate queues, weighted fair scheduling, or per-dependency concurrency bulkheads. However, multiple separate queues must share an aggregate capacity budget and clear priority rules; do not proliferate unbounded queues.

## 26. Priority queues can cause starvation

Priority queues let important tasks run ahead of normal ones. Still, if high-priority tasks arrive nonstop, low-priority tasks can wait forever.

Consider aging (boosting priority with wait time), per-priority quotas, or reserved worker capacity. Do not trust caller-supplied priority alone if callers can abuse it to monopolize resources.

If tasks have business ordering constraints, a priority queue can reorder them. Ensure ordering requirements are explicitly enforced at the domain layer.

## 27. Cancellation and tasks already in the queue

When a caller cancels a request, its task may still sit in the queue. Unless removed or marked expired, a worker may execute work whose recipient is gone.

Two common approaches:

- **Remove pending task:** if the executor/queue supports removal and a worker has not claimed it, remove it and clean up metadata/permits/resources.
- **Mark cancelled/expired:** leave the task in the queue, but have the worker check state before running and skip if expired.

Removing from the queue can incur scan overhead; marking cancelled is simpler, though the task still occupies a slot until dequeued. For tasks retaining buffers or leases, cancellation paths must release resources according to ownership.

Never release a task's resources solely because its `Future` was cancelled if the task is actually still running and accessing those resources.

## 28. Shutdown: draining, rejecting, or discarding pending tasks

Graceful shutdown typically follows these steps:

1. Stop admitting new tasks.
2. Wait for the queue to drain within a grace period.
3. Allow running tasks to complete within their permitted deadline.
4. Once the grace period expires, cancel or discard remaining pending tasks per policy.
5. Clean up resources and permits of unstarted tasks.
6. Record counts of completed, discarded pending, and interrupted tasks.

`ThreadPoolExecutor.shutdown()` stops accepting new tasks while allowing already-submitted tasks a chance to complete. `shutdownNow()` attempts to interrupt workers and returns unstarted tasks from the queue; it does not guarantee running tasks stop immediately.

Tasks returned by `shutdownNow()` must be processed under the ownership contract. If a task holds permits, buffers, or leases prior to starting, the coordinator must clean up those resources.

## 29. Retrying after rejection can cause a retry storm

If every caller that gets rejected retries immediately, total load can exceed the original load. Retries need:

- Exponential backoff and jitter.
- Maximum attempt limits.
- Overall deadlines.
- Distinction between overload errors and retryable transient errors.
- Caps on concurrent retries.
- Idempotency for operations with side effects.
- Circuit breakers or load shedding while dependencies recover.

Never retry immediately in a tight loop on the same thread. Retries represent new work and must go through the same admission policy as initial requests.

## 30. Policies by workload type

| Workload | Typical suitable policy | Rationale |
|---|---|---|
| Interactive HTTP requests | Short timed wait then reject | Keep latency within SLA |
| Best-effort telemetry events | Drop or sample with metrics | Partial data loss is tolerable |
| Cache refresh snapshots | Drop oldest/coalesce by key | Newer state supersedes older state |
| Critical business commands | Reject with error or durable queue | Commands must not be silently lost |
| Background batch jobs | Bounded wait or durable queue | Can wait longer given a deadline |
| Message consumers | Broker backpressure, bounded prefetch, retry/dead-letter | Preserve delivery semantics |
| Event-loop tasks | Fast reject or async backpressure | Never block the event loop |
| CPU-bound tasks | Small queue, bounded concurrency | Avoid heap-retaining backlogs and added latency |

These are guiding options, not default configurations. Verify data-loss tolerance, ordering, and deadline requirements for each business workflow.

## 31. Metrics for queues and overload policies

A dashboard should include:

| Metric | Meaning |
|---|---|
| `queue_depth` | Number of waiting tasks |
| `queue_capacity` | Maximum capacity |
| `queue_remaining_capacity` | Remaining slots |
| `queue_oldest_age_seconds` | Age of the longest-waiting task |
| `queue_wait_seconds` | Time from enqueue to start |
| `queue_enqueue_total` | Total accepted tasks |
| `queue_block_seconds` | Time producers spent blocked |
| `queue_rejected_total` | Number of rejected tasks |
| `queue_dropped_total` | Number of dropped tasks |
| `queue_expired_total` | Tasks expired before execution |
| `queue_cancelled_total` | Tasks cancelled while pending |
| `task_active` | Number of running tasks |
| `task_execution_seconds` | Execution duration |
| `task_completed_total` | Completed tasks |
| `executor_active_threads` | Busy workers |
| `executor_pool_size` | Current total workers |

Distinguish reject, drop, expire, and cancel. They mean different things and require low-cardinality reason labels. Never put task IDs, user IDs, or payloads into metric labels.

Alert when the queue stays nearly full, oldest age exceeds deadlines, rejections/drops rise, active workers saturate, or execution latency climbs. Queue depth alone cannot assess health.

## 32. Runbook when a queue starts filling up

1. **Identify the bottleneck:** too few workers, slow tasks, slow dependencies, or producer burst?
2. **Check queue age:** determine whether tasks will still be valuable when started.
3. **Inspect workers:** active count, execution time, blocked threads, and exceptions.
4. **Inspect downstream:** database pool, HTTP pool, CPU, files/sockets, and rate limits.
5. **Enforce admission:** timed wait or rejection per deadline.
6. **Shed load:** load shedding, coalescing, sampling, or pausing producers.
7. **Handle pending work:** cancel/expire valueless tasks; retain durable tasks per contract.
8. **Recover:** increase capacity only when downstream has headroom.
9. **Verify retries:** confirm backoff/jitter does not amplify load.
10. **Monitor recovery:** queue depth, oldest age, rejections, drops, and latency returning to normal.

Do not blindly increase queue size or thread count when a queue fills. If the database or target service is already saturated, adding workers can worsen downstream degradation.

## 33. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using unbounded queues to avoid rejections | Uncontrolled heap and latency growth | Bounded queues and admission |
| Blocking indefinitely on request/event-loop threads | Thread starvation and deadlock | Timed wait or rejection |
| Using CallerRuns on an event loop | Blocks the entire event loop | Fast reject or async backpressure |
| Silently dropping business tasks | Unnoticed data loss | Reject or durable queue |
| Drop-oldest on ordered commands | Loses older commands | Preserve order or durable storage |
| Retrying immediately after rejection | Retry storm | Backoff, jitter, and retry budget |
| Setting only an enqueue timeout | Tasks still wait too long after admission | Deadline/queue-age checks |
| Cancelling Future and releasing resources immediately | Worker may still be accessing them | Clean up via actual owner |
| Clearing the queue on shutdown | Pending task resources leak | Drain and clean up each task |
| Monitoring only queue depth | Misses stale tasks or blocked workers | Track oldest age, wait, and execution time |
| Growing the queue to hide slow downstream | Prolongs overload | Fix bottleneck or shed load |

## 34. Review checklist

- [ ] Queue has a finite capacity matching heap and latency budgets.
- [ ] Both active tasks and pending tasks are counted in the in-flight budget.
- [ ] Full-queue policy is explicit: block, reject, drop, or timed wait.
- [ ] Blocking never occurs on event loops or threads needed to drain the queue.
- [ ] Rejections are propagated to callers and metered.
- [ ] Drops apply only to loss-tolerant workloads and have counters.
- [ ] Timed admission is not confused with queue wait or execution timeouts.
- [ ] Deadlines propagate from requests to workers and downstream calls.
- [ ] Expired tasks are discarded before execution if business rules permit.
- [ ] `ThreadPoolExecutor` rejection handler aligns with lifecycle and shutdown.
- [ ] Permits/resources are released when submission rejects or tasks are removed before starting.
- [ ] Cancellation does not release resources while a task is still accessing them.
- [ ] Shutdown drains/discards pending tasks and cleans up resources.
- [ ] Retries have backoff, jitter, deadlines, and concurrency limits.
- [ ] Metrics cover queue depth, oldest age, wait, reject, drop, expire, and execution time.
- [ ] Load tests include bursts, slow consumers, dependency outages, cancellation, and shutdown.

A full queue signals that work intake has hit a temporary or sustained consumer limit. Blocking can provide backpressure but pins threads; rejecting protects the system via fail-fast; dropping fits only when losing work is acceptable; timed waiting bounds wait duration but must tie to an overall deadline. Use bounded queues, cap both active and pending work, clean up tasks cancelled before starting, and track queue age alongside reject/drop rates to keep the runtime within its resource budget.
