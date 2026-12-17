# Bounding Queue Capacity and Task Admission Wait Time

An executor decouples task submission from execution threads. When all workers are busy, new tasks are typically placed in a queue to wait. If the queue is unbounded, producers can submit work faster than consumers can process it; the queue grows steadily, retaining more objects and payloads on the heap, stretching wait times, and eventually causing timeouts or memory exhaustion.

Therefore, queues need **bounded capacity and an explicit policy when full**. Capacity must align with the heap budget, processing rate, and latency goals. Admission and queue wait times must also be bounded: work that sits in a queue for too long may no longer be valuable when it finally starts running. Good design combines bounded queues, admission control, deadlines, rejection/backpressure, and metrics so load beyond capacity is handled cleanly.

## 1. Where Does the Queue Sit in the Task Lifecycle?

A task typically moves through these states:

```mermaid
flowchart TD
    A[Producer creates task] --> B{Free worker available?}
    B -->|Yes| C[Worker executes]
    B -->|No| D{Queue has space?}
    D -->|Yes| E[Task waits in queue]
    E --> C
    D -->|No| F[Rejection / backpressure]
    C --> G[Complete or fail]
```

A queue absorbs short-term mismatches between submission rate and processing rate. It does not increase the sustainable processing capacity of the system. If the average arrival rate exceeds the completion rate over a sustained period, the backlog will keep growing until the queue fills.

An unbounded queue only delays the point at which the system exhibits overload. While waiting, each task still retains its `Runnable`/`Callable` object, closures, contexts, request data, and referenced objects. A queue is therefore part of your heap and concurrency budget.

## 2. Distinguishing Queue Capacity, Worker Count, and Concurrency

These three limits control different aspects:

| Parameter | Controls | When Set Too High |
|---|---|---|
| `corePoolSize` | Baseline worker count maintained by config | More threads and stacks; can increase CPU contention |
| `maximumPoolSize` | Maximum workers the executor can create | Can overload CPU, connections, or dependencies |
| Queue capacity | Number of tasks allowed to wait | Retains more objects and lengthens queue wait |

With `ThreadPoolExecutor`, the `execute()` order matters:

1. If current workers are fewer than `corePoolSize`, the executor generally creates a new worker to run the task.
2. Once core size is reached, the executor tries to enqueue the task.
3. If the queue cannot accept the task, the executor can create additional workers up to `maximumPoolSize`.
4. If no worker can be created or the queue still refuses, the task is rejected via `RejectedExecutionHandler`.

Consequently, with an unbounded queue like `new LinkedBlockingQueue<>()`, enqueuing almost always succeeds. The executor rarely needs to grow workers beyond `corePoolSize`, rendering `maximumPoolSize` largely ineffective. A bounded queue makes both maximum worker limits and rejection operationally meaningful.

## 3. Common Queue Types

| Queue | Capacity | Characteristics | When to Consider |
|---|---|---|---|
| `ArrayBlockingQueue` | Fixed at creation | Ring array, explicit capacity, optional fairness | When you want predictable memory and waiting task limits |
| `LinkedBlockingQueue(capacity)` | Bounded when capacity is passed | Linked nodes, can grow up to capacity | When bounded capacity and flexible enqueue/dequeue are needed |
| `LinkedBlockingQueue()` | Effectively unbounded (`Integer.MAX_VALUE`) | Easily accumulates huge backlogs | Avoid as a default for workloads with uncontrolled load |
| `SynchronousQueue` | Does not store tasks | Direct handoff between producer and worker | When immediate handoff or bounded worker scaling is desired |
| `PriorityBlockingQueue` | Unbounded by default | Dequeues by priority order, no FIFO guarantee | Only when priority policy and separate bounding exist |
| `DelayQueue` | Unbounded by default | Tasks become ready only after delay expires | Delayed task scheduling; must manage element count |

### 3.1. ArrayBlockingQueue

`ArrayBlockingQueue` has fixed capacity. When full, `offer()` returns false while `put()` blocks until space becomes available or the thread is interrupted. `ThreadPoolExecutor` uses a non-blocking enqueue operation inside `execute()`, so a full queue leads to adding workers (if below maximum) or rejection.

```java
BlockingQueue<Runnable> queue = new ArrayBlockingQueue<>(200);
```

Its advantage is explicit capacity without allocating a node per element like linked queues. Its downside is fixed sizing and potential lock contention on queue structure under heavy traffic. Fairness can change producer/consumer wake-up order and throughput; enable it only when fairness is specifically required.

### 3.2. Bounded LinkedBlockingQueue

```java
BlockingQueue<Runnable> queue = new LinkedBlockingQueue<>(200);
```

Pass an explicit capacity to prevent uncontrolled queue growth. Using the default constructor gives a huge capacity that should not be treated as a useful operational bound. Linked queues incur node and reference overhead per task; heap capacity calculations must include this overhead.

### 3.3. SynchronousQueue

`SynchronousQueue` holds no waiting tasks in conventional storage. A producer must hand off the task directly to a consumer; if no worker is ready to receive it, enqueuing fails and the executor may create additional workers up to `maximumPoolSize`.

```java
BlockingQueue<Runnable> queue = new SynchronousQueue<>();
```

This queue fits when you want to avoid backlog and prefer immediate handoff. It can cause the executor to spawn more workers during bursts; hence `maximumPoolSize` and the rejection policy must be configured carefully. `SynchronousQueue` does not itself bound total running tasks if producers are allowed to trigger unlimited worker creation.

## 4. Sizing Capacity by Latency and Memory

Do not choose queue capacity from a round number or default setting. Compute at least two limits: acceptable wait time and memory affordable for waiting tasks.

### 4.1. Wait-Time Bound

Suppose there are `c` workers, average processing time per task is `S` seconds, and workers operate fairly evenly. Approximate total throughput:

\[
\mu \approx \frac{c}{S}
\]

Where \(\mu\) is in tasks/second. If the target maximum queue wait is \(W_q\), a simple estimate for how many tasks can sit ahead of a new task is:

\[
Q_{latency} \approx \mu \times W_q
\]

This is only an initial estimate. Processing times can be skewed, tasks may run unevenly, queues are typically FIFO, and slow tasks ahead can delay short tasks behind them (head-of-line blocking). Validate with actual latency and service-time distributions.

**Example:** 4 workers, average processing time 40 ms/task:

\[
\mu \approx \frac{4}{0.04} = 100\ \text{tasks/s}
\]

If the queue wait budget is 0.5 seconds:

\[
Q_{latency} \approx 100 \times 0.5 = 50\ \text{tasks}
\]

A capacity around 50 tasks is a starting point for testing, not a guarantee that every task waits under 500 ms. Under bursts, variable service times, or head-of-line blocking, queue wait can be higher.

### 4.2. Memory Bound

Each queued task can retain significant data: task object, closures, request context, payload, query results, and other references. Measure the actual retained heap of a representative task to estimate:

\[
Q_{memory} \leq \frac{M_{queue\ budget}}{M_{task}}
\]

Where \(M_{queue\ budget}\) is the maximum heap dedicated to waiting tasks and \(M_{task}\) is the average or conservative retained memory per task.

For example, if the queue budget is 64 MiB and each task retains an average of 256 KiB:

\[
Q_{memory} \leq \frac{64\ \text{MiB}}{0.25\ \text{MiB}} = 256
\]

If task sizes vary widely, do not rely solely on the mean. Measure p95/p99 or cap maximum payload sizes; if needed, admit tasks by total bytes/weight instead of task count alone.

### 4.3. Pick the Tighter Bound

Effective capacity should satisfy the tighter constraint:

\[
Q_{max} \leq \min(Q_{latency}, Q_{memory}, Q_{operational})
\]

`Q_operational` is any additional limit imposed by business rules, dependencies, or operational policy—for example, a database that can tolerate only a small backlog or tasks that are only valid for a few seconds.

Larger queue capacity does not increase sustainable throughput. It only lets the system hold more work before rejecting; in exchange, wait time and retained heap grow.

## 5. Queues Absorb Short Bursts, Not Sustained Overload

Let \(\lambda\) be the task arrival rate and \(\mu\) be the task completion rate. Over a sustained window:

- \(\lambda < \mu\): the system can drain backlogs and the queue can return to low levels.
- \(\lambda \approx \mu\): the queue becomes sensitive to variance and wait times can grow quickly.
- \(\lambda > \mu\): backlog grows until load drops, capacity increases, or the queue fills.

For a burst with arrival rate \(\lambda_{peak}\) exceeding \(\mu\) over duration `T`, the backlog increases approximately by:

\[
\Delta Q \approx (\lambda_{peak} - \mu) \times T
\]

For example, producers send 180 tasks/s for 10 seconds while the executor completes 120 tasks/s:

\[
\Delta Q \approx (180 - 120) \times 10 = 600\ \text{tasks}
\]

If queue capacity is only 200, excess backlog must be blocked, rejected, or handled by another policy. In real systems, arrival and service rates fluctuate, so burst load testing is essential.

If the arrival rate consistently exceeds the completion rate, raising the queue from 200 to 2,000 only postpones the moment it fills. You must shed load, safely scale processing capacity, throttle producers, or apply backpressure.

## 6. Configuring ThreadPoolExecutor with a Bounded Queue

Example configuration for a bounded I/O task pool:

```java
int coreThreads = 8;
int maxThreads = 16;
int queueCapacity = 200;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        coreThreads,
        maxThreads,
        30L,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(queueCapacity),
        Executors.defaultThreadFactory(),
        new ThreadPoolExecutor.AbortPolicy()
);
```

Meaning:

- Maintains core baseline according to `coreThreads` under pool policy.
- Can expand workers up to `maxThreads` when the queue cannot accept tasks.
- Queues at most 200 waiting tasks.
- When both queue slots and worker capacity are exhausted, `AbortPolicy` throws `RejectedExecutionException`.

The numbers are illustrative. Sizing must reflect CPU, I/O wait time, dependency limits, native stack memory, and latency targets.

### 6.1. Why Do We Need a Rejection Policy?

When the queue is full and no more workers can be created, the executor must behave deterministically. Rejection is an admission control signal: the system has reached its intake limit.

| Policy | Behavior | Risks / Usage |
|---|---|---|
| `AbortPolicy` | Throws `RejectedExecutionException` | Explicit; caller must translate into an appropriate response/error |
| `CallerRunsPolicy` | Calling thread runs the task | Creates natural backpressure but can slow request threads or event loops |
| `DiscardPolicy` | Silently drops the new task | Easy to lose work unnoticed; use only when drops are acceptable and metered |
| `DiscardOldestPolicy` | Drops head of queue and retries submitting the new task | Can drop important older work; requires understanding order and semantics |

No single policy fits all workloads. For business tasks that must not be lost, explicit rejection, bounded retries, or durable persistence are usually required. Never retry indefinitely immediately upon a full queue, as retries amplify load.

### 6.2. CallerRunsPolicy and Caller Context Limits

`CallerRunsPolicy` can slow down producers because callers execute tasks themselves. However, if the caller is a servlet request thread, event loop, scheduler, or a thread holding critical locks, synchronous task execution can trigger cascading stalls or deadlock. Only use it when the caller thread is allowed to execute that work and task duration is bounded.

## 7. Bounding Task Admission Wait Time

"Wait time" has multiple meanings; give them distinct names and metrics to avoid confusion:

| Interval | Start / End | Why Bound It |
|---|---|---|
| Admission wait | Caller requests a slot until accepted or rejected | Prevent producers from blocking forever when saturated |
| Queue wait | Task is enqueued until a worker starts running it | Old tasks should not consume slots after deadlines expire |
| Execution time | Worker starts until task completes | Bound tasks running too long or hanging |
| End-to-end deadline | Request/task admitted until result is needed | Ensure work stays within business targets |

`ThreadPoolExecutor.execute()` offers no timeout parameter to wait for queue space. The executor's enqueue algorithm is non-blocking; if the queue refuses and no worker capacity remains, the task is rejected. If callers should wait briefly for admission, build a separate admission control layer—such as a semaphore or timed submission wrapper—while still bounding total in-flight work.

### 7.1. Attaching a Deadline at Task Creation

A task should carry an absolute deadline or expiration timestamp computed from a monotonic clock (`System.nanoTime()`), rather than storing relative timeouts and summing them across stages.

```java
record Deadline(long expiresAtNanos) {
    static Deadline after(Duration duration) {
        return new Deadline(System.nanoTime() + duration.toNanos());
    }

    long remainingNanos() {
        return expiresAtNanos - System.nanoTime();
    }

    boolean expired() {
        return remainingNanos() <= 0;
    }
}
```

Workers check the deadline before starting work:

```java
void runTask(Deadline deadline, Job job) {
    if (deadline.expired()) {
        recordExpiredBeforeStart();
        return;
    }
    job.execute(deadline);
}
```

If a task expires while queued, skipping execution saves CPU and downstream capacity. Only skip when business semantics permit; for guaranteed-execution tasks, move them to durable storage or another recovery path.

### 7.2. Queue Wait Timeout and Admission Timeout Are Different

Admission timeout bounds how long a caller waits for a task to be accepted. Queue wait timeout bounds how long an already-accepted task sits waiting before a worker runs it. A task can be enqueued immediately and still wait too long; successful admission does not guarantee the deadline remains valid.

When queue wait exceeds a threshold, the system can:

- Reject upfront if the projected wait leaves insufficient deadline budget.
- Cancel expired tasks if they can be safely removed from the queue.
- Have workers check deadlines and skip tasks before running.
- Record expired tasks to investigate backlogs and service quality.

### 7.3. Caller Timeouts Do Not Stop Running Tasks

`Future.get(timeout, unit)` only bounds how long the caller waits for the result. On timeout, the task does not stop automatically. `Future.cancel(true)` sends an interrupt request; the task must respond to interruption and I/O operations must have their own timeouts. Never assume an interrupt can stop a native call or uncooperative library.

For running tasks, check deadlines between steps and propagate remaining budgets downstream. For queued tasks, cancellation should remove tasks from the queue when possible to free capacity and object graphs.

## 8. Admission Control with Semaphore

One way to bound the sum of running plus waiting tasks is a `Semaphore`. A permit is acquired before submission and released when the task completes or is rejected. Simple example:

```java
final class BoundedSubmitter {
    private final ThreadPoolExecutor executor;
    private final Semaphore permits;

    BoundedSubmitter(ThreadPoolExecutor executor, int maxInFlight) {
        this.executor = executor;
        this.permits = new Semaphore(maxInFlight);
    }

    boolean submit(Runnable work, Duration admissionTimeout)
            throws InterruptedException {
        if (!permits.tryAcquire(
                admissionTimeout.toNanos(), TimeUnit.NANOSECONDS)) {
            return false;
        }

        try {
            executor.execute(() -> {
                try {
                    work.run();
                } finally {
                    permits.release();
                }
            });
            return true;
        } catch (RejectedExecutionException rejected) {
            permits.release();
            return false;
        }
    }
}
```

In this example, a permit represents one in-flight slot covering both running and queued tasks. If the executor rejects, the permit is released; if the task runs, `finally` releases the permit upon completion. `maxInFlight` should be coordinated with worker count and queue capacity so the two limits do not conflict.

This illustrative pattern assumes the executor uses `AbortPolicy` or a rejection handler that always signals rejection with `RejectedExecutionException`. Do not pair it verbatim with `DiscardPolicy` or `DiscardOldestPolicy`: those handlers can drop tasks without throwing, making the submitter believe the task was accepted and preventing timely permit release. `CallerRunsPolicy` also needs special handling when the executor is shut down, because it may silently skip running the task in that state.

This example is for a `Runnable` returning no result. With `submit()` returning a `Future`, cancellation before the task starts must ensure the permit is released exactly once. Tasks drained from the queue by `shutdownNow()` also never reach the wrapper's `finally`; shutdown lifecycle handling must inspect unstarted tasks and release their permits accordingly. In production, use a wrapper with an atomically guarded idempotent release or an admission abstraction tracking accepted, started, completed, cancelled, and rejected states. Never release a permit twice, and never let cancelled queued tasks hold slots forever.

### 8.1. Bounded Permit Waiting

`tryAcquire(timeout, unit)` lets callers wait briefly for a slot. If time expires, the caller receives a rejection instead of blocking forever. Still, never block event loops or latency-sensitive coordination threads waiting on permits; use non-blocking feedback or an admission mechanism aligned with the architecture.

## 9. Backpressure and Behavior When the Queue Is Full

Backpressure slows producers down when consumers cannot keep up. It can be implemented at multiple layers:

- Callers wait a bounded duration for a slot.
- Producers reduce message emission rate or pause polling.
- APIs return 429, 503, or an appropriate domain error so clients retry with jitter/backoff.
- Consumers adjust how many messages they fetch concurrently.
- Systems persist deferred work durably instead of holding everything on the heap.
- Batches are split smaller or task creation per cycle is capped.

Backpressure must propagate intentionally. If a service rejects but upstream immediately retries in a tight loop, the system creates an overload feedback loop. Retries require deadlines, retry caps, exponential backoff, and jitter; never retry non-recoverable errors.

### 9.1. Do Not Use Queues to Hide Slow Dependencies

If a database processes 100 queries/s while the application sends 300 queries/s, enlarging the queue only makes more queries wait longer. Limit concurrency toward the database, throttle producers, optimize queries, or scale the dependency. A queue cannot speed up a database.

### 9.2. Separate Queues by Work Type

Do not let long or low-priority tasks fill up queues needed by latency-sensitive interactive requests. Separate executors/queues by workload:

- Interactive requests needing fast responses.
- Background batch or report jobs.
- Retry or maintenance tasks.
- Tasks calling dependencies with dedicated connection limits.

Each pool needs its own thread, queue, and dependency budgets; the sum of all pools must still stay within the process/container CPU, memory, and PID budgets.

## 10. Canceling Tasks and Freeing the Queue

A task cancelled while still queued can continue holding its object graph until removed. With `ThreadPoolExecutor`, call `remove(Runnable)` if you hold the exact enqueued object reference, or call `purge()` to clear cancelled `Future` instances from the queue.

Design points:

- Keep task/`Future` handles so specific work can be cancelled.
- When canceling an unstarted task, remove it from the queue if semantics and APIs allow.
- When a task is running, request an interrupt and let the task clean up in `finally`.
- Track cancelled and expired task counts and their queue residency times.
- Do not remove running or critical tasks without updating business state.

`ScheduledThreadPoolExecutor` offers dedicated policies such as `setRemoveOnCancelPolicy(true)` to remove cancelled periodic/delayed tasks from its queue. Do not confuse this option with `ThreadPoolExecutor`, which requires explicit `remove`/`purge` mechanisms.

## 11. Shutdown and Draining the Queue

Graceful shutdown must stop admitting new tasks, let admitted tasks finish within a deadline, and only then close dependencies used by tasks:

1. Stop admission or mark the service as no longer accepting work.
2. Call `executor.shutdown()` to reject new tasks while letting admitted tasks continue.
3. Wait with `awaitTermination()` for a bounded duration.
4. On timeout, call `shutdownNow()` to request cancellation of running tasks and retrieve unstarted tasks.
5. Handle unstarted tasks per business policy: persist, requeue, or mark failed.
6. Close database clients, sockets, buffers, or shared resources only after workers are no longer using them.

`shutdownNow()` does not guarantee running tasks stop immediately. Workers must respond to interruption and enforce I/O timeouts. For unstarted tasks returned from `shutdownNow()`, the application must explicitly decide whether to persist or drop them; do not let business state silently vanish.

## 12. Metrics to Monitor

Monitor queues and executors alongside service latency to catch saturation before memory runs out:

| Metric | Meaning | Signs to Investigate |
|---|---|---|
| Queue size / depth | Number of waiting tasks | Steadily rising or frequently near capacity |
| Remaining capacity | Remaining free slots | Frequently 0 |
| Active worker count | Workers currently executing | Continuously at maximum for long periods |
| Pool size / largest pool size | Current / peak thread count | Unusual growth or hitting limit |
| Completed task count | Tasks completed | Not rising proportionally to submit rate |
| Rejected task count | Tasks refused | Spikes or sustained rejections |
| Queue wait p50/p95/p99 | Time from enqueue to start | Exceeding deadline / SLO |
| Task execution duration | Worker execution time | Rising due to slow code or dependency |
| Expired / cancelled count | Expired or cancelled tasks | Many tasks expiring before starting |
| Heap / RSS | Process memory | Rising alongside queue depth |
| CPU / throttling | Effective execution capacity | CPU saturated or quota throttled |

Low queue size does not always mean a healthy system: the queue might stay short because many tasks are being rejected. Read queue depth alongside rejection rate and throughput. Similarly, a low active worker count can mean tasks are waiting on I/O or the executor lacks enough workers; check task duration and dependency latency.

## 13. Example: Calculating and Choosing Queue Capacity

Suppose a service has 6 workers processing I/O tasks, average task duration is 50 ms/task, queue wait budget is 400 ms, each task retains around 128 KiB of heap, and maximum heap allocated for the queue is 32 MiB.

Estimated average processing capacity:

\[
\mu \approx \frac{6}{0.05} = 120\ \text{tasks/s}
\]

Latency-based bound:

\[
Q_{latency} \approx 120 \times 0.4 = 48\ \text{tasks}
\]

Memory-based bound:

\[
Q_{memory} \leq \frac{32\ \text{MiB}}{0.125\ \text{MiB}} = 256\ \text{tasks}
\]

In this example, latency is the tighter constraint. You can start benchmarking with a capacity around 48 tasks, then tune according to p95/p99 queue wait, service-time distribution, bursts, and actual task sizes. Do not raise capacity to 256 just because the heap budget allows it; that queue could cause tasks to wait longer than the target.

If task sizes vary widely, use a lower capacity based on p95/p99 retained size or byte-based admission. If workers depend on a connection-limited database, max workers must also fit the connection budget and database capacity.

## 14. Common Design Mistakes

- **Using an unbounded queue.** Backlogs keep growing retained heap and lengthen latency.
- **Enlarging the queue to handle sustained high load.** Only delays saturation; does not increase sustainable throughput.
- **Raising `maximumPoolSize` while using an unbounded queue.** The executor usually succeeds in enqueuing and never scales workers above core.
- **Sizing capacity solely by task count.** Tasks have varying retained sizes; task count does not accurately reflect memory.
- **Ignoring queue wait.** Tasks can miss their deadlines before even starting.
- **Confusing admission timeout with execution timeout.** Being accepted into the pool does not mean a task will start or finish on time.
- **Using `CallerRunsPolicy` in an event loop.** Latency-sensitive producer threads can be blocked by heavy work.
- **Using `DiscardPolicy` for mandatory tasks.** Work is lost without notifying the caller.
- **Retrying immediately on rejection.** Retries add load while the system is already saturated.
- **Canceling a `Future` without removing the task from the queue.** Cancelled tasks can retain payloads until the queue drains them.
- **Closing dependencies before draining workers.** Running tasks may access closed clients or buffers.
- **Tracking only queue size.** You also need rejections, queue wait, completed count, active workers, CPU, and memory.

## 15. Operational Checklist

- [ ] Queue has bounded capacity aligned with the heap budget.
- [ ] Capacity is checked against queue wait budgets and actual service times.
- [ ] Worker count fits CPU, I/O, and dependency limits.
- [ ] `maximumPoolSize` is meaningful with the chosen queue strategy.
- [ ] Rejection policy matches business semantics.
- [ ] Admission wait and queue wait have separate limits.
- [ ] Tasks carry deadlines and check them before starting.
- [ ] Execution timeouts and cancellation are handled inside tasks.
- [ ] Expired/cancelled tasks are removed from the queue when possible.
- [ ] Backpressure propagates to producers/clients with bounded retries.
- [ ] Queue depth, remaining capacity, rejections, and queue wait are monitored.
- [ ] Heap/RSS, CPU/throttling, and dependency latency are correlated with the queue.
- [ ] Shutdown stops admitting tasks, drains workers, and then closes dependencies.
- [ ] Load tests cover steady state, bursts, slow dependencies, and queue saturation.

A queue is a bounded buffer to absorb short-term fluctuations between producers and workers. Capacity must satisfy both latency limits and memory budgets; when the queue fills, the system must reject or exert clear backpressure. Separate admission wait, queue wait, execution time, and end-to-end deadlines; remove expired tasks from the queue where possible and drain workers before closing dependencies. Monitor queue depth alongside rejections, throughput, CPU, heap, and latency to detect saturation early and tune to real workloads.
