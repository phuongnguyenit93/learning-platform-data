# Task Accumulation Risks in Executors with Unbounded Queues

In the **RUNTIME_RESOURCE_MANAGEMENT – Runtime Resource Management** module, learners manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control allocation, reclamation, timeouts, and load limits; and monitor JVM/container metrics to resolve bottlenecks or leaks. An executor bounds worker threads and decouples task intake from execution. However, if an executor uses an unbounded queue, tasks can accumulate faster than they are processed, retaining payloads and object graphs, growing the heap, extending wait times, and eventually causing the application to run out of memory or become unresponsive.

This risk often stays hidden under low load. Once task submission exceeds worker completion rate, the backlog grows steadily. If each task holds a request, byte array, entity, or large context, the queue becomes an in-heap storage area. Increasing worker counts does not always fix the issue: CPU, database, connection pools, or downstream services may already be saturated. You must understand queue mechanics, cap waiting tasks, apply backpressure, and reject excess work in a controlled way.

## 1. Executor, Workers, and Task Queue

An executor accepts a task, stores or forwards it to execution, and lets a worker run it. With `ThreadPoolExecutor`, key components include:

- **Core pool size:** target number of workers maintained under normal conditions.
- **Maximum pool size:** maximum number of workers the executor can create.
- **Work queue:** where tasks wait for a worker.
- **`RejectedExecutionHandler`:** policy for handling tasks when the executor cannot accept more.
- **Worker threads:** threads that take tasks from the queue and execute `Runnable`/`Callable`.

A task sitting unstarted in a queue is still a live object. It can retain closures, lambda captures, request bodies, contexts, buffers, entities, or referenced objects. Therefore, a queue incurs memory cost proportional to task count and retained object graph size.

### ThreadPoolExecutor Processing Flow

With `ThreadPoolExecutor`, the order when receiving a new task is essentially:

1. If current workers are fewer than `corePoolSize`, try creating a new worker to run the task.
2. Once core size is reached, try inserting the task into the queue.
3. If the queue cannot accept the task (e.g., queue is full), try creating a new worker up to `maximumPoolSize`.
4. If no worker can be added or the executor is shut down, invoke `RejectedExecutionHandler`.

This matters when the queue is unbounded: the queue almost always accepts the task, so the executor rarely needs to scale workers past `corePoolSize`. `maximumPoolSize` thus provides virtually no scaling effect in this setup. This behavior is easily misunderstood when configuring a small core and a large max paired with an unbounded queue.

## 2. Unbounded Queues in Java

Several convenience factories in `Executors` create executors with unbounded queues:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService fixed = Executors.newFixedThreadPool(8);
ExecutorService single = Executors.newSingleThreadExecutor();
```

`newFixedThreadPool(8)` uses a fixed worker count and an unbounded `LinkedBlockingQueue` by factory default. `newSingleThreadExecutor()` uses one worker and an unbounded queue. If producers submit tasks faster than workers finish them, pending tasks can grow without bound.

`LinkedBlockingQueue` provides a constructor accepting capacity. When the no-arg constructor is used, the effective limit is `Integer.MAX_VALUE`—effectively infinite for ordinary applications. That does not mean physical memory is infinite; heap remains finite.

### An Unbounded Queue Does Not Mean Unlimited Workers

With `newFixedThreadPool`, the worker count is fixed. When all workers are busy, new tasks are placed in the queue. The queue continues accepting tasks until heap or another practical limit is hit. The executor never spawns extra workers to drain the backlog because the queue still accepts tasks.

This creates two simultaneous symptoms:

- Thread counts appear steady, so thread-count dashboards raise no early warning.
- Waiting tasks and retained objects grow steadily over time.

### Cached Thread Pools Carry a Different Risk

`Executors.newCachedThreadPool()` uses `SynchronousQueue`, a direct handoff mechanism that does not buffer task backlogs like a standard queue. When no worker is available, the executor can create more threads, with a very high maximum. The primary risk under heavy load is thread count and stack/native memory explosion rather than a backlog accumulating in an unbounded queue. Therefore, do not treat every executor factory as having the same overload failure mode.

## 3. Why Does Backlog Growth Not Stop on Its Own?

Let:

- \(\lambda\): task submission rate, in tasks/second.
- \(\mu\): task completion rate across all workers, in tasks/second.
- \(Q(t)\): number of tasks waiting in the queue at time \(t\).

When producers submit faster than processing completes, the queue grows approximately at:

\[
\frac{dQ}{dt} \approx \lambda - \mu \quad (\lambda > \mu)
\]

If the submission rate stays above the completion rate, the queue has no finite steady state. A short burst can be caught up later if the system has headroom. But if the imbalance persists, the backlog continues growing.

### Backlog Calculation Example

A service receives 800 tasks/second, while 8 workers complete a total of 500 tasks/second under the current workload. The backlog growth per second is:

\[
800 - 500 = 300\ \text{tasks/second}
\]

After 10 minutes if the gap persists:

\[
300 \times 600 = 180{,}000\ \text{tasks}
\]

If each task retains an average 16 KiB object graph (request metadata, payload references, context, and wrappers), the data retained by the backlog is roughly:

\[
180{,}000 \times 16\ \text{KiB} \approx 2.75\ \text{GiB}
\]

This figure excludes queue nodes, object headers, references, alignment, task wrappers, allocator overhead, and indirectly retained objects. A task capturing a large request can retain several MiB even though the `Runnable` itself is only tens of bytes.

## 4. A Queue Is Memory Retention, Not Just a Job Counter

A queued task typically holds references to data needed when the task begins. Example:

```java
Request request = readRequest();
executor.execute(() -> process(request));
```

The lambda holds a reference to `request`. If `request` holds a 2 MiB byte array, one queued task keeps those 2 MiB reachable. 1,000 such tasks retain roughly 2 GiB of payload, excluding overhead.

Data commonly retained in tasks:

- Request/response bodies or deserialized DTOs.
- Byte arrays, `ByteBuffer`s, images, or file chunks.
- ORM entities and persistence contexts.
- User/session/security contexts or tenant metadata.
- Captured callbacks, closures, and service objects.
- Futures, tracing spans, logging contexts, and retry state.
- Pooled buffers or native resources leased by the task.

A queue does not retain only the direct task object. A small closure can anchor an entire graph through a single field. While the queue holds the task, GC cannot collect objects reachable from it.

### Distinguishing Queue Backlog from a Memory Leak

A backlog is not strictly a leak in the sense of objects wrongly retained after no longer being needed; queued tasks still represent valid pending work. However, an unbounded queue can push the live set into operationally unsafe territory. If cancelled tasks remain in the queue or the executor can never drain them, the backlog also causes prolonged retention akin to a leak.

## 5. Consequences of Unbounded Queues

### Heap Growth and OutOfMemoryError

The queue retains tasks along with their object graphs. As the backlog grows, the live set expands and GC cannot reclaim those objects. GC may run frequently yet free very little because tasks remain reachable. Eventually the JVM can throw `OutOfMemoryError: Java heap space`.

### Rising Latency While Requests Are Still Accepted

Tasks wait long periods before a worker starts them. Requests may time out on the caller while their tasks remain queued. Work may execute after its outcome has lost value—for example, sending a confirmation email after the user already retried or running a job against stale data.

### Retry Amplification

Callers that time out and retry can submit new tasks while old ones are still queued or executing. One logical request thus spawns multiple work copies. Without idempotency keys or deduplication, downstreams receive duplicate operations and queues grow even faster.

### Downstream Overload

As a backlog drains, many workers may simultaneously hit a database, HTTP service, or connection pool. An already slow downstream receives heavier concentrated load, driving latency higher and creating an overload feedback loop.

### Prolonged Resource Holding

If a task acquires a connection, file handle, buffer, transaction, or permit right at submission time, queue wait extends resource hold time. Good design typically acquires expensive resources only when the worker actually starts processing, then releases them immediately on completion.

### Prolonged or Incomplete Shutdown

`shutdown()` allows already-submitted tasks to keep running. If a queue holds millions of tasks, graceful shutdown can take a very long time. `shutdownNow()` attempts to interrupt workers and returns unstarted tasks, yet does not guarantee running tasks stop immediately.

## 6. Little's Law: Relating Queue Size and Wait Time

Little's Law describes a stable system:

\[
L = \lambda W
\]

Where:

- \(L\) is the average number of items in the system (either the queue or the entire system depending on measurement scope).
- \(\lambda\) is the average steady-state throughput.
- \(W\) is the average time an item spends within that boundary.

If a system completes 400 tasks/second and the queue averages 4,000 tasks, the average wait time is roughly 10 seconds when `L` covers only the queue and `W` covers only queue wait:

\[
W_q = \frac{Q}{\lambda} = \frac{4{,}000}{400} = 10\ \text{seconds}
\]

This is a steady-state average relationship, not a predictor of p99 or a growing backlog. When \(\lambda\) exceeds service capacity and the queue grows continuously, no steady state exists in which Little's Law acts as a wait-time guarantee.

Long queues inflate latency even while workers remain busy at high CPU. Bounding the queue puts a ceiling on waiting work, partially bounding wait time and retained memory.

## 7. Why Increasing Workers Alone Is Rarely Enough

Adding workers can raise throughput if CPU headroom exists and tasks can truly run in parallel. It does not create extra capacity in downstream resources.

For example, increasing an executor from 8 to 64 workers while the database pool has only 20 connections leaves many workers waiting on connections while holding request objects and increasing active tasks. If the database is already saturated, throughput may remain flat while context switching, connection-wait queues, and heap footprint all grow.

Limits to evaluate together:

- CPU quota and effective CPU count.
- Platform thread count and stack memory.
- Database connection pool, HTTP connection pool, and downstream limits.
- Memory budget for active and queued tasks.
- Lock contention, rate limits, and sink throughput.
- Average processing time and tail latency distribution.

Worker count, queue capacity, and downstream concurrency must be sized together. Never pick a large queue to mask a slow downstream.

## 8. Bounded Queues: Putting a Cap on Backlog

A common approach is configuring `ThreadPoolExecutor` with a bounded-capacity queue:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

int coreWorkers = 8;
int maxWorkers = 16;
int queueCapacity = 2_000;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
    coreWorkers,
    maxWorkers,
    30L,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(queueCapacity),
    new ThreadPoolExecutor.AbortPolicy()
);
```

With this configuration, the executor creates workers up to core size first, then prefers queuing. Once the queue is full, it tries expanding workers up to max size. Once both queue and worker capacity are exhausted, tasks are rejected with `RejectedExecutionException` via `AbortPolicy`.

`ArrayBlockingQueue` has fixed capacity and uses a backing array. `LinkedBlockingQueue` can also be bounded by passing capacity to its constructor. Choose the queue implementation based on throughput, fairness, memory layout, and required semantics; what matters is that capacity is finite and derived from budgets.

### Sizing Queue Capacity by Memory

A simple estimate:

\[
Q_{max} \leq \frac{M_{queue\ budget}}{S_{task\ retained}}
\]

Where `S_task retained` is the average or conservative percentile retained object graph size of a task, not just the `Runnable` wrapper size.

For instance, if the budget for waiting tasks is 128 MiB and each task retains about 32 KiB:

\[
Q_{max} \leq \frac{128\ \text{MiB}}{32\ \text{KiB}} = 4{,}096\ \text{tasks}
\]

Leave headroom because task sizes vary and queue node/object overhead also consumes heap. If some tasks hold large payloads, consider bounding by bytes or splitting queues by task class instead of counting tasks alone.

## 9. Rejection Policy: What to Do When the Executor Is Full?

A bounded queue only delivers value when the application handles full-queue conditions intentionally. Java provides several `RejectedExecutionHandler` implementations:

| Policy | Behavior | Appropriate When | Risks |
|---|---|---|---|
| `AbortPolicy` | Throws `RejectedExecutionException` | Explicit rejection is needed so callers return 429/503 or perform controlled retries | Callers must catch and handle the exception |
| `CallerRunsPolicy` | Thread calling `execute()` runs the task itself if executor is not shut down | Slowing producers applies backpressure | Can block event loops, request threads, or critical threads |
| `DiscardPolicy` | Drops the newly rejected task | Only when task loss is allowed and explicitly metered | Silent loss of work |
| `DiscardOldestPolicy` | Drops the head of the queue and retries submitting the new task | Workloads where only the newest state matters and semantics are clear | Can drop old work; retries can loop if mishandled |

No single policy fits all workloads. For business tasks requiring guaranteed execution, `AbortPolicy` is usually more observable and controllable; callers can fail fast or write to a durable queue. For batch pipelines, `CallerRunsPolicy` can throttle producers if submitting threads are allowed to perform that work.

### Caution with CallerRunsPolicy

If tasks are submitted from a Netty event loop, servlet request thread, or heartbeat thread, running heavy tasks inline on the caller can stall the entire thread group. This can trigger cascading timeouts. Only use `CallerRunsPolicy` when caller threads can safely execute the task and execution time is bounded.

### Do Not Drop Tasks Silently

`DiscardPolicy` and `DiscardOldestPolicy` can drop work. If used, include rejection/discard metrics, dead-letter tracking, or caller notification. Never use them for payments, data mutations, control commands, or guaranteed work without explicit compensating semantics.

## 10. Backpressure at the Calling Layer

Backpressure slows producers when the executor runs out of capacity. Several strategies exist:

- Reject new requests with HTTP 429 or 503 when the queue exceeds a threshold.
- Bound concurrent requests with a semaphore or bulkhead.
- Use a bounded queue and wait for a finite period before rejecting.
- Throttle consumers/producers based on downstream signals.
- Enqueue work needing durability into a broker with bounded quotas/disk capacity and controlled consumer rates.
- Use a rate limiter to cap submission rates to service capacity.

Backpressure should appear near producers to avoid reading, deserializing, and allocating payloads only to reject them afterward. For large payloads, check capacity before reading bodies or cap request body sizes at ingress.

### Bounded Waiting

Sometimes producers can wait briefly for queue capacity. Never block indefinitely. Enforce timeouts, interrupt handling, and request deadlines. On expiration, reject or route to a durable queue according to business semantics.

Note: `ThreadPoolExecutor` does not provide a `submit` API with a timeout for queue capacity. If you write a custom `RejectedExecutionHandler` that calls `queue.put`, you must address shutdown races, deadlocks, and blocked threads; usually it is better to put admission control/semaphores at the submission layer or use a pipeline with explicit backpressure APIs.

## 11. Controlled Task Submission

Example of failing fast when the executor is full:

```java
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;

public boolean trySubmit(ThreadPoolExecutor executor, Runnable task) {
    try {
        executor.execute(task);
        return true;
    } catch (RejectedExecutionException rejected) {
        // Record rejection metric and return overload result to caller.
        recordRejectedTask();
        return false;
    }
}
```

Do not just log and ignore if callers need to know the task was not accepted. An API can return HTTP 429/503, an `OVERLOADED` result, or persist the task in a durable queue. When retrying, include backoff, jitter, deadlines, and idempotency keys to avoid retry storms.

### Bounding In-Flight Tasks

A semaphore can bound total running plus waiting tasks across a submission layer:

```java
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.ThreadPoolExecutor;

public final class BoundedSubmitter {
    private final Semaphore permits;
    private final ThreadPoolExecutor executor;

    public BoundedSubmitter(ThreadPoolExecutor executor, int maxInFlight) {
        if (maxInFlight <= 0) {
            throw new IllegalArgumentException("maxInFlight must be positive");
        }
        this.executor = executor;
        this.permits = new Semaphore(maxInFlight);
    }

    public boolean trySubmit(Runnable task) {
        if (!permits.tryAcquire()) {
            return false;
        }

        try {
            executor.execute(() -> {
                try {
                    task.run();
                } finally {
                    permits.release();
                }
            });
            return true;
        } catch (RejectedExecutionException rejected) {
            permits.release();
            throw rejected;
        }
    }
}
```

This example bounds tasks that have been accepted but not yet completed. If a task can be cancelled before starting, the wrapper must still provide a path to release its permit; otherwise permits can leak. Production code must clearly define cancellation, shutdown, rejection, and exception semantics. You can use a `FutureTask` or stateful wrapper so permits are released exactly once when tasks complete or are removed from the queue.

This `BoundedSubmitter` assumes the executor uses `AbortPolicy` so tasks are rejected before running. It does not yet return a handle to cancel queued tasks; if cancellation or draining via `shutdownNow()` is added, use a stateful wrapper to release the permit once even if `run()` never starts. Do not use this pattern unchanged with rejection handlers that run tasks on the caller without accounting for task exceptions and permit-release semantics.

A semaphore does not replace a bounded queue. It is supplementary admission control, useful for bounding total in-flight work across multiple executors or layers.

## 12. Deadlines and Tasks Expiring in the Queue

A task can lose its value before a worker starts running it—for example, sending a stale status notification or processing a stock quote after its deadline. Caller-side timeouts alone do not remove tasks from the queue.

Tasks with deadlines should check expiration before starting resource-heavy work:

```java
import java.time.Duration;

public final class DeadlineTask implements Runnable {
    private final long deadlineNanos;
    private final Runnable action;

    public DeadlineTask(Duration budget, Runnable action) {
        this.deadlineNanos = System.nanoTime() + budget.toNanos();
        this.action = action;
    }

    @Override
    public void run() {
        if (System.nanoTime() >= deadlineNanos) {
            recordExpiredTask();
            return;
        }
        action.run();
    }
}
```

This is an illustrative example; the constructor needs `Duration` imported and metric helpers supplied by the application. Checking the deadline at start skips expired tasks, though it does not replace timeouts during execution. Running tasks need cooperative timeouts/cancellation at controllable I/O or computation steps.

With `Future.get(timeout)`, the timeout only limits how long the caller waits for the result. It does not stop the task itself. You can call `future.cancel(true)` to request an interrupt, but the task must check interrupts and invoked APIs must support cancellation. Prevent expired tasks from holding connections or buffers for long durations.

## 13. Cancellation and Removing Cancelled Tasks

Cancelling a `Future` does not necessarily remove the task from the queue immediately. With `ThreadPoolExecutor`, a queued task can sit in the queue until a worker pulls it or the queue is purged. If the task wrapper holds a large payload, memory remains retained.

Mitigations:

- Use `ThreadPoolExecutor.remove(task)` if you hold the exact reference to the queued task.
- Call `purge()` periodically or on events to strip cancelled `Future` instances from the queue; consider queue-scanning cost.
- Use queues/pipelines supporting cancellation by key or coalescing duplicate tasks.
- Avoid submitting tasks far earlier than they can be processed.
- Set deadlines to drop stale tasks when workers pull them.

`ScheduledThreadPoolExecutor` offers `setRemoveOnCancelPolicy(true)` to remove cancelled scheduled tasks from its queue per policy. That API is specific to scheduled executors; do not assume it applies to every `ThreadPoolExecutor`.

## 14. Shutdown When Queues Are Backed Up

Two critical methods:

- `shutdown()`: stops admitting new tasks; already-submitted tasks continue according to executor policy.
- `shutdownNow()`: attempts to interrupt running workers and returns the list of unstarted tasks; does not guarantee running tasks stop immediately.

A controlled shutdown sequence:

1. Stop accepting requests or stop producers from submitting new tasks.
2. Put the system into a draining state so callers receive appropriate overload/maintenance responses.
3. Call `shutdown()` and wait within the graceful shutdown timeout.
4. On timeout, call `shutdownNow()` and handle unstarted tasks according to business semantics.
5. Cancel or record unexecuted tasks; release payloads/references in the queue.
6. Wait for running tasks to finish/cancel per policy.
7. Close connection pools, clients, and resources used by workers after workers have stopped.

Example:

```java
executor.shutdown();
try {
    if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
        List<Runnable> neverStarted = executor.shutdownNow();
        recordTasksNotStarted(neverStarted.size());

        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            recordExecutorDidNotTerminate();
        }
    }
} catch (InterruptedException e) {
    List<Runnable> neverStarted = executor.shutdownNow();
    recordTasksNotStarted(neverStarted.size());
    Thread.currentThread().interrupt();
}
```

This snippet requires imports for `List`, `Runnable`, and `TimeUnit` along with the corresponding metric helpers. If unstarted tasks represent guaranteed business work, persist or requeue them safely before process exit. Never assume `shutdownNow()` completes unstarted work by itself.

## 15. Durable Queues vs. In-Memory Queues

Not all backlogs belong in heap memory. For work that must survive restarts or can wait longer, a durable broker/queue may be more suitable. However, moving to a message broker does not eliminate capacity concerns: brokers also need quotas, retention limits, disk budgets, consumer rate controls, retry policies, and dead-letter handling.

| In-Process Queue | Durable Queue / Broker |
|---|---|
| Fast, simple, low latency | Survives restarts and decouples producers/consumers |
| Backlog data held on the heap | Backlog usually stored on disk or broker memory |
| Process restart can lose unpersisted tasks | Provides durability semantics depending on config/ack |
| Bounded by queue capacity and heap budget | Bounded by disk/memory quotas, retention, and broker capacity |
| Suits short, internal, rejectable tasks | Suits jobs requiring retries, auditing, or durable async processing |

Durable queues can still accumulate unbounded business backlogs if producers continually outpace consumers. Alert on backlog age/depth, bound retention, scale consumers within downstream limits, and halt producers when the system is overloaded.

## 16. Monitoring Executors and Queues

Do not monitor worker counts alone. Collect:

| Metric | Meaning |
|---|---|
| Pool size / active count | Current workers and workers actively executing tasks |
| Queue size | Number of waiting tasks |
| Remaining capacity | Remaining capacity in bounded queue |
| Tasks submitted / completed / rejected | Intake, completion, and rejection rates |
| Queue wait time | Time from submission until task starts |
| Execution time | Time worker spends executing task |
| Oldest task age | Age of the longest-waiting task |
| In-flight count / bytes | Total running/waiting tasks and estimated retained data |
| Timeout / cancel count | Tasks expired or cancelled |
| Downstream latency / errors | Database, HTTP, storage, or dependency that may be throttling throughput |

`ThreadPoolExecutor` provides `getPoolSize()`, `getActiveCount()`, `getQueue().size()`, `getQueue().remainingCapacity()`, `getTaskCount()`, and `getCompletedTaskCount()`. These values are snapshots/estimates that can change immediately after reading; use them to observe trends, not as primary synchronization conditions.

### Essential Metrics: Queue Wait and Task Age

Queue size can be small while a single slow task is stuck. Queue size can also spike during a short burst and drain rapidly. Monitoring p50/p95/p99 queue wait, oldest task age, and execution time distinguishes absorbable bursts from sustained backlogs.

### Trend-Based Alerting

- Queue size increases continuously across multiple measurement windows.
- Remaining capacity drops to 0 frequently.
- Rejection rate climbs.
- Queue wait p95/p99 breaches business deadlines.
- Oldest task age exceeds the period during which a task remains useful.
- Completed task rate stays below submission rate for prolonged periods.
- Heap live set, allocation pressure, or container memory climbs alongside the queue.
- Downstream latency/errors rise alongside active workers.

Base thresholds on SLOs, task sizes, and capacity tests. Never set alerts solely on a fixed queue-size number while ignoring processing rate and backlog age.

## 17. Investigation Procedure for Queue Accumulation

When an executor queue grows, proceed in order:

1. **Confirm executor setup:** executor type, core/max pool size, queue implementation/capacity, and rejection policy.
2. **Measure rates:** submission rate, completion rate, rejection rate, and queue growth over time.
3. **Measure latency:** queue wait, execution time, oldest task age, and expired-task ratio.
4. **Inspect workers:** active count, thread dumps, CPU usage, and `BLOCKED`/`WAITING`/`RUNNABLE` states.
5. **Check dependencies:** database pool, HTTP clients, rate limits, downstream latency, and errors.
6. **Estimate memory:** task count × retained bytes/task; use heap histograms/dumps or allocation profiling to identify retained object graphs.
7. **Inspect retries/cancellations:** duplicate tasks, expired tasks, cancelled `Future`s still queued, and retry storms.
8. **Enforce bounds:** bounded queue, admission control, request limits, task deadlines, and concurrency caps.
9. **Choose overload policy:** reject, caller-runs, timed wait, durable queue, or coalescing per semantics.
10. **Re-run load tests:** ramp load in steps, confirm the queue returns to baseline after bursts, and verify SLOs hold.

Do not simply increase queue capacity to "clear the red alert." A larger queue only postpones rejection while increasing memory budgets and queue wait. Find why completion rate is low: CPU, locks, connection pools, downstreams, or slow task execution.

## 18. End-to-End Example: Report Generation Submission API

An API accepts report generation requests. Each task retains request filters, an ID list, and user metadata; workers query the database and export files. Initially the API used `Executors.newFixedThreadPool(8)`. When the database slowed down, workers completed 40 tasks/second while the API submitted 120 tasks/second. The queue grew by 80 tasks/second.

After 5 minutes:

\[
80 \times 300 = 24{,}000\ \text{tasks}
\]

If each task retains an average 24 KiB object graph, the queue retains roughly 562.5 MiB of task data, excluding overhead. Wait times also climb, causing client timeouts and retries that accelerate queue growth.

Redesign:

1. Use `ThreadPoolExecutor` with worker count aligned to the database pool and CPU budget.
2. Use a bounded queue sized from the heap budget and retained size per task.
3. Reject new requests when the executor is full with a clear overload response, or persist jobs to a durable queue.
4. Return a job ID for client status polling rather than holding HTTP requests open for the entire processing time.
5. Use idempotency keys so retries do not create duplicate reports.
6. Attach deadlines to jobs; tasks already expired before starting are skipped per business rules.
7. Fetch data in pages/batches only when the worker starts, avoiding capturing large lists at submission time.
8. Monitor queue depth/age, completion rate, rejections, heap retained size, and database latency.

After load testing, verify that the queue remains stable under target load, bursts drain within acceptable time, memory does not grow unbounded, and the database is not overloaded by worker concurrency.

## 19. Key Takeaways

- Unbounded queues retain tasks and their entire referenced object graphs; backlogs can drive heap growth and OOM.
- With `ThreadPoolExecutor`, an unbounded queue usually keeps the executor from scaling workers above core size because the queue always accepts tasks.
- When submission rate stays above completion rate, backlogs grow; Little's Law relates queue length, throughput, and wait time in steady-state systems.
- Long queues inflate latency, task expirations, retry storms, and hold times for connections/buffers/contexts.
- Adding workers does not help when CPU or downstream dependencies are saturated; it can worsen contention and downstream load.
- Use bounded queues, in-flight caps, and admission control to cap memory and backlog.
- Rejection policies must match business semantics; `CallerRuns` can stall event loops, while discarding can lose work.
- Caller timeouts do not automatically cancel tasks; use cooperative cancellation, deadlines, and remove cancelled tasks from queues where appropriate.
- Shutdown must stop producers, drain/cancel tasks, handle unstarted tasks, and close dependencies only after workers terminate.
- Monitor queue depth, remaining capacity, submit/completion/rejection rates, queue wait, oldest task age, heap, and downstream latency.

Executors with unbounded queues let applications keep accepting work after processing capacity is exhausted. Bounding backlogs, propagating backpressure to producers, and measuring both memory and wait times enable the system to reject or defer excess work safely, keep the heap stable, and protect downstream dependencies.
