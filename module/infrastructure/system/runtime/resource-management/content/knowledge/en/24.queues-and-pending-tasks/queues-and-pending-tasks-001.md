# Bounded Queues and Backlog Memory Budgets

In the **RUNTIME_RESOURCE_MANAGEMENT – Runtime Resource Management** module, learners manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control allocation, reclamation, timeouts, and load limits; and monitor JVM/container metrics to resolve bottlenecks or leaks. A queue is where requests, tasks, or messages wait for a worker to process them. When the intake rate exceeds the processing rate, the backlog grows and retains payloads, object graphs, contexts, futures, buffers, and references to other resources.

An unbounded queue can turn a slow downstream incident into heap exhaustion. Limiting only the task count is not enough either if payload sizes vary widely. The design needs to bound **item count**, **total retained bytes**, **wait time**, **number of active workers**, and **intake rate**. When capacity is exhausted, the system must have a clear policy: backpressure, reject, drop, coalesce, or route to a durable queue with quotas.

## 1. What are a queue and a backlog?

A queue is a structure that holds work waiting to be processed according to an ordering policy, usually FIFO. Backlog is the amount of work that has been accepted but not yet completed; it can include tasks sitting in the queue and tasks currently running.

A common pipeline:

```text
Producer / request ingress
          |
          v
  Admission control
          |
          v
  Bounded queue  -----> reject / defer / shed load
          |
          v
  Worker threads / consumers
          |
          v
  Downstream resource
          |
          v
  Completion / cleanup
```

For example, a producer receives an HTTP request and submits work to an executor. If workers call a slow database or API, tasks waiting in the queue still retain objects, payloads, tracing contexts, callbacks, and possibly buffers. When the queue is full, new requests must wait or be rejected according to policy.

### Queues do not create additional processing capacity

A queue absorbs bursts for a period of time; it does not make workers process faster and does not increase sustainable throughput. If the long-term input rate exceeds the output rate, the backlog still grows until the queue fills up. A large queue only delays the point of overload and makes wait times longer.

## 2. Why does a backlog consume memory?

Each task can retain much more than the visible payload:

- Payload byte arrays, decoded bodies, DTOs, or object graphs.
- Lambda closures and captured local variables.
- Request metadata, authentication contexts, and tracing/span state.
- Futures, callbacks, promises, timers, and cancellation tokens.
- Heap/direct buffers, Netty `ByteBuf`, or reference-counted objects.
- Queue nodes, wrapper objects, and executor bookkeeping.
- References to connections, files, streams, or resource owners.

A small task in code may hold a large request body or an object graph of thousands of entities. Therefore, you should not estimate backlog with `queue.size() × task class size` if tasks hold variable payloads.

### Backlogs can also hold off-heap resources

Waiting tasks might retain file handles, sockets, direct buffers, or pool leases. This is a sign of flawed ownership design: usually you should store small data/checkpoints in the queue and only borrow expensive resources when a worker starts running. Do not hold JDBC connections, HTTP response streams, or locks while a task is merely waiting.

## 3. Count-bounded queues

A bounded queue sets a limit `Q` on the number of held items:

\[
0 \leq queueDepth \leq Q
\]

For example, Java's `ArrayBlockingQueue` has a fixed capacity:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

BlockingQueue<Runnable> queue = new ArrayBlockingQueue<>(500);
```

The queue accepts at most 500 tasks. When full, `offer()` returns `false`; `put()` waits until space becomes available or the thread is interrupted; `add()` throws `IllegalStateException` if it cannot insert.

### A count limit is not a memory limit

If each task retains only 1 KiB, 500 tasks are relatively small. If each task retains 8 MiB, 500 tasks can retain around 4 GiB of payload, before counting overhead. With variable-size payloads, an additional byte budget is required.

## 4. Common Java queues

| Queue | Characteristics | Resource notes |
|---|---|---|
| `ArrayBlockingQueue(capacity)` | Fixed array, bounded | Explicit capacity, predictable queue structure memory |
| `LinkedBlockingQueue(capacity)` | Linked nodes, optionally bounded | Zero-arg constructor uses near `Integer.MAX_VALUE`, effectively unbounded |
| `SynchronousQueue` | Holds no elements; direct handoff | Producer must meet a consumer or be rejected/blocked per policy |
| `PriorityBlockingQueue` | Polled by priority | Unbounded by default; risk of starvation |
| `DelayQueue` | Polls elements only after delay expires | Unbounded by default |
| `LinkedTransferQueue` | Flexible queue/transfer | Not a bounded queue |

The name `BlockingQueue` does not mean the queue is inherently bounded. Always check the constructor and contract of each implementation.

## 5. ThreadPoolExecutor and unbounded queues

`ThreadPoolExecutor` processes tasks in a standard order:

1. Create workers up to `corePoolSize` if not yet reached.
2. Once core size is reached, try enqueuing the task.
3. If the queue does not accept the task, create additional workers up to `maximumPoolSize`.
4. If it cannot enqueue and cannot create more workers, invoke the rejection handler.

With an unbounded queue, step 2 almost always succeeds, so the pool typically never grows beyond `corePoolSize`; `maximumPoolSize` has little effect. The backlog can grow until the heap is exhausted.

Bounded configuration example:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
    8,
    16,
    30,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(400),
    new ThreadPoolExecutor.AbortPolicy()
);
```

The pool has at most 16 workers and a waiting queue of at most 400 tasks. When both workers and queue are full, `execute()` throws `RejectedExecutionException`. The caller must handle the rejection outcome, such as returning HTTP 429/503, deferring, or routing to a durable queue with quotas.

### Do not confuse worker count with queue capacity

Worker count limits how many tasks run concurrently; queue capacity limits how many tasks wait. Both limits must be sized separately based on CPU, downstream concurrency, processing time, and memory per task.

## 6. Sizing queues using Little's Law

In a stable system, Little's Law relates the average number of items in the system `L`, the average arrival rate `λ`, and the average residence time `W`:

\[
L = \lambda \times W
\]

If the system receives 200 tasks/second and each task stays in the system for 0.5 seconds on average, the average number of in-flight tasks is approximately 100. `L` includes both waiting tasks and running tasks within the measurement boundary.

Little's Law does not directly tell you the maximum capacity. It helps show that if queue depth increases while throughput stays constant, wait time also increases. If queue depth is 2,000 and throughput is 200 tasks/second, the ideal time to drain the backlog is around 10 seconds, excluding currently running tasks, variable service times, and newly arriving requests.

### When arrival rate exceeds service rate

Let `λ` be the arrival rate and `μ` be the processing throughput. If:

\[
\lambda > \mu
\]

the backlog grows at roughly `λ - μ` tasks/second during that period. For example, receiving 300 tasks/second while processing only 220 tasks/second increases the backlog by about 80 tasks/second. A queue capacity of 4,000 tasks will run out of space in about 50 seconds if this rate persists and there was no initial backlog.

A bounded queue makes overload visible as rejection/backpressure before the backlog grows without bound.

## 7. Sizing queues by memory budget

For tasks of relatively uniform size, a rough model is:

\[
M_{backlog} \approx Q \times (B_{payload} + B_{task} + B_{queueNode})
\]

With variable payloads, use actual retained bytes or a conservative percentile:

\[
Q_{memory} \leq \frac{B_{backlog}}{B_{task,p95} + B_{overhead}}
\]

This is a sizing estimate, not an exact heap guarantee. Object headers, alignment, reference graphs, allocators, compressed oops, duplicate buffers, and GC timing make actual numbers differ.

### Example

Suppose 256 MiB is allocated for the backlog, the p95 retained size of a task is 256 KiB, and estimated overhead is 16 KiB:

\[
Q_{memory} \approx \frac{256\ MiB}{272\ KiB} \approx 963
\]

If the queue count limit is 2,000, the memory budget will cap the actual number of tasks before the count limit is reached. If a task can hold 10 MiB, a per-task maximum and byte admission check are needed so a single large task cannot consume most of the budget.

## 8. Count budgets and byte budgets must work together

A safe queue typically enforces at least:

- `maxItems`: maximum number of tasks.
- `maxBytes`: maximum total retained bytes.
- `maxItemBytes`: maximum estimated size for a single task.
- `maxWait`: maximum duration a task is allowed to wait.
- `maxConcurrent`: number of tasks workers process concurrently.

The count cap prevents millions of small tasks from creating excessive node/future overhead. The byte cap prevents a few large tasks from exhausting the heap. The per-item cap prevents a single payload from blowing past the budget. The wait cap removes tasks that have lost value before processing.

### Estimating retained bytes

Do not use `payload.length` alone if the task also retains metadata, parsed objects, or duplicate buffers. The estimate should reflect the memory the task retains while waiting. If exact measurement is not possible, use a conservative estimate, maximum payload caps, and telemetry to calibrate.

## 9. Reserve memory before accepting large payloads

If the application reads the entire request body before trying to enqueue, the memory has already been consumed prior to admission control. For large uploads/streams, reserve byte budget before materializing or read in chunks:

1. Check the declared size if present, but do not trust it unconditionally.
2. Reserve a maximum budget or initial quota.
3. Read the stream in chunks, increasing the reservation by actual bytes read.
4. Stop reading/reject when more budget cannot be reserved.
5. Transfer the reservation along with ownership to the queued task.
6. Release when the task completes, is rejected, cancelled, or evicted from the queue.

With streaming, backpressure can pause upstream reads when no byte budget remains. Do not buffer unboundedly while waiting for a reservation.

## 10. Byte budgets with explicit ownership

A reservation must have an owner responsible for releasing it exactly once. This can be modeled with an `AutoCloseable` token:

```java
import java.util.concurrent.atomic.AtomicBoolean;

final class ByteBudget {
    private final long limit;
    private long used;

    ByteBudget(long limit) {
        if (limit <= 0) throw new IllegalArgumentException("limit must be positive");
        this.limit = limit;
    }

    synchronized Reservation tryReserve(long bytes) {
        if (bytes <= 0) throw new IllegalArgumentException("bytes must be positive");
        if (bytes > limit - used) return null;
        used += bytes;
        return new Reservation(this, bytes);
    }

    private synchronized void release(long bytes) {
        if (bytes > used) throw new IllegalStateException("Budget underflow");
        used -= bytes;
    }

    static final class Reservation implements AutoCloseable {
        private final ByteBudget owner;
        private final long bytes;
        private final AtomicBoolean closed = new AtomicBoolean();

        private Reservation(ByteBudget owner, long bytes) {
            this.owner = owner;
            this.bytes = bytes;
        }

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) owner.release(bytes);
        }
    }
}
```

`tryReserve()` returns `null` when the budget is exhausted. `Reservation` is a token representing the byte quota; the owner closes the token when it no longer retains the payload. `AtomicBoolean` prevents double release across competing cleanup paths. This example assumes each task reserves once and does not resize its reservation; if payloads grow during streaming, a controlled API to reserve more or release excess is required.

## 11. Combining a byte budget with a bounded executor

The following example reserves before submitting, uses a count-bounded queue, and uses `AbortPolicy` so rejections are always reported back to the caller:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

final class BoundedTaskSubmitter {
    private final ByteBudget budget;
    private final ThreadPoolExecutor executor;

    BoundedTaskSubmitter(ByteBudget budget) {
        this.budget = budget;
        this.executor = new ThreadPoolExecutor(
            8, 8, 0, TimeUnit.SECONDS,
            new ArrayBlockingQueue<>(300),
            new ThreadPoolExecutor.AbortPolicy());
    }

    void submit(Runnable task, long retainedBytes) {
        ByteBudget.Reservation reservation = budget.tryReserve(retainedBytes);
        if (reservation == null) {
            throw new RejectedExecutionException("Backlog byte budget exhausted");
        }

        ReservedTask queued = new ReservedTask(task, reservation);
        try {
            executor.execute(queued);
        } catch (RejectedExecutionException rejected) {
            queued.discard();
            throw rejected;
        }
    }
}
```

The reservation is held from the time the task is accepted until the task finishes, so the budget covers both waiting and running tasks. If you only want to budget queue backlog, you can transfer/release the reservation when a worker dequeues, but you must then have a separate budget for active workers. Do not use `DiscardPolicy` or a rejection handler that silently drops tasks with this pattern because the reservation will not be released if the handler does not signal rejection.

In production, tasks need a maximum retained bytes cap, and payloads should be reserved before building large object graphs. The executor also needs a shutdown/drain lifecycle and a cleanup policy for tasks still sitting in the queue at shutdown.

### Cleaning up unstarted tasks on executor shutdown

`shutdownNow()` returns the list of tasks remaining in the queue, but it does not automatically run their `finally` blocks. If reservations are only released inside `Runnable.run()`, byte budget will stay pinned forever for tasks that never started. Use a wrapper with a `discard()` method to release reservations when tasks are removed from the queue:

```java
import java.util.concurrent.atomic.AtomicBoolean;

interface DiscardableTask extends Runnable {
    void discard();
}

final class ReservedTask implements DiscardableTask {
    private final Runnable delegate;
    private final ByteBudget.Reservation reservation;
    private final AtomicBoolean finished = new AtomicBoolean();

    ReservedTask(Runnable delegate, ByteBudget.Reservation reservation) {
        this.delegate = delegate;
        this.reservation = reservation;
    }

    @Override
    public void run() {
        try {
            delegate.run();
        } finally {
            discard();
        }
    }

    @Override
    public void discard() {
        if (finished.compareAndSet(false, true)) reservation.close();
    }
}
```

When submitting, pass `ReservedTask` to the executor; if `execute()` throws `RejectedExecutionException`, call `discard()` before rethrowing. During forced shutdown, iterate over the tasks returned by `shutdownNow()` and call `discard()` for those implementing `DiscardableTask`. `AtomicBoolean` guarantees the task will not double-release if cleanup and completion paths race. Once a task has been taken from the queue by a worker, the worker is responsible for finishing and releasing in `finally`. Rejection handlers that silently drop tasks—such as `DiscardPolicy` or `DiscardOldestPolicy`—must be wrapped to invoke `discard()` on the dropped task; otherwise byte reservations will leak. `CallerRunsPolicy` also requires special handling when the executor is already shut down because the handler does not run the task in that state.

## 12. Do not limit only the queue: active work also holds memory

When a worker pulls a task from the queue, queue depth drops, but the payload may still be retained by the running task. If you release the byte reservation immediately upon dequeue, backlog metrics drop even though total memory has not decreased.

Distinguish between:

- **Queued bytes:** memory of waiting tasks.
- **Active bytes:** memory of running tasks.
- **In-flight bytes:** total of queued + active + intermediate buffers.
- **Completed-but-retained bytes:** completed results still sitting in caches, responses, or downstream queues.

If the goal is to bound pipeline memory, the reservation should live until payload ownership is transferred or genuinely freed, not just until the task starts executing.

## 13. Backpressure: slowing down the producer

Backpressure signals that the consumer cannot accept more work at the current rate. Depending on the architecture:

- Blocking producers wait for queue space.
- Non-blocking producers use `offer()` and handle `false`.
- Reactive Streams reduce demand/requested elements.
- Network ingress pauses reading or returns 429/503.
- Broker consumers reduce fetched messages or pause partitions.
- Schedulers throttle task emission rate.

Backpressure should be propagated upstream as early as possible. If the queue is already full yet ingress still reads the entire body into the heap before rejecting, most of the memory cost has already been incurred.

### Avoid blocking the wrong thread

Never call `BlockingQueue.put()` on an event loop or a latency-sensitive callback thread. Blocking can stall processing of other connections and cause thread starvation. Use `offer()`/admission results or appropriate async APIs; only block on worker threads dedicated to blocking work.

## 14. Rejection and overload policies

When the queue is full, the system must choose an explicit behavior:

| Policy | Behavior | Suitable when |
|---|---|---|
| Reject | Fail immediately, e.g., 429/503 | Callers can retry with backoff or report busy |
| Block producer | Wait for capacity | Producers are workers that can safely block with a timeout |
| Caller-runs | Submitting thread executes the task itself | Controlled backpressure is acceptable and the caller thread is safe |
| Drop newest | Discard the incoming task | Newer data is less critical or can be re-fetched |
| Drop oldest | Discard the oldest waiting task | Only latest state matters; older tasks are stale |
| Coalesce | Merge multiple tasks with the same key into one | Refreshes, cache updates, or state syncs can be consolidated |
| Shed by priority | Reject low-priority workloads first | Clear service tiers or classes exist |
| Durable defer | Write to a broker/disk-backed queue with quotas | Longer waits are needed and higher latency is acceptable |

No single policy is safe for every task type. Do not drop payments, audit events, or critical commands without a durability/idempotency contract. Executor `DiscardOldestPolicy` and `DiscardPolicy` can lose work; use them only when semantics allow and with metrics/logging.

## 15. CallerRunsPolicy: conditional backpressure

`CallerRunsPolicy` executes the task on the thread that called `execute()` when the executor is full. It slows the producer down because the submitting thread must perform the work.

Risks:

- If the caller is an HTTP request thread, request latency spikes and the thread is occupied.
- If the caller is an event loop, running a blocking task can stall the entire event loop.
- If the task submits more tasks to the same executor, it can cause recursion or deadlock depending on design.
- If the executor is already shut down, `CallerRunsPolicy` does not run the task; for tasks holding byte reservations, you need a custom handler that calls `discard()` cleanup or choose `AbortPolicy` so the caller handles rejection.

Use it only when the submitting thread is allowed to execute the task and the task has bounded time/cost. For HTTP ingress, explicit rejection is usually easier to control.

## 16. Queue capacity and latency budgets

An overly large queue can make tasks wait longer than their deadline. With `Q` waiting tasks and average throughput `μ` tasks/second, the ideal drain time is approximately:

\[
W_{queue} \approx \frac{Q}{\mu}
\]

If 1,000 tasks are waiting and workers process 100 tasks/second, a new task at the back of the backlog may wait about 10 seconds under steady throughput. If the remaining deadline is 2 seconds, admitting that task only creates stale work.

Size capacity against both memory budgets and latency SLOs. A queue should not hold more work than can be processed within its useful lifetime.

### Deadlines and enqueue timestamps

Attach a deadline or enqueue timestamp to each task. Before starting, the worker checks whether the task is still valid; expired tasks can be discarded and their payloads cleaned up. Do not use `System.currentTimeMillis()` to measure elapsed time if the system clock can be adjusted; use monotonic time such as `System.nanoTime()` for in-process timeouts.

## 17. Dropping stale tasks and cancellation

Tasks can lose value while waiting, such as a cache refresh for a key that already has a newer version or a request whose client disconnected. Mitigations:

- Attach deadlines/TTLs.
- Check cancellation before starting and between long steps.
- Coalesce tasks sharing a key to keep only the latest version.
- Cancel unstarted tasks and remove them from the queue when possible.
- Release byte reservations and resource ownership when a task is evicted.
- For running tasks, request cooperative cancellation; only release buffers when the consumer has actually stopped.

`Future.cancel(true)` requests an interrupt, but does not guarantee every piece of code or native call stops immediately. Cleanup must be tied to the point where the task actually terminates.

## 18. Retries must not create unbounded backlogs

When a dependency fails, each task may spawn a retry task. If retries are immediately re-enqueued into the same queue, backlog increases right when worker throughput is dropping.

Controls:

- Retry budgets per logical operation and per destination.
- Exponential backoff with jitter.
- Bounded separate delayed-retry queue.
- Do not hold large payloads or connection leases while waiting to retry.
- Stop retrying once the deadline expires.
- Circuit breakers to fail fast when a dependency is unavailable.
- Do not retry operations with side effects without idempotency/deduplication.

Delayed retries should be scheduled using bounded timers/priority structures or a broker with delay/retention quotas. A `ScheduledThreadPoolExecutor` has a delayed queue that does not self-bound pending tasks; separate admission control is required.

## 19. Fairness and per-class queues

A heavy workload can fill the entire queue and starve critical tasks. Mitigations include:

- Separate queues per service/destination or workload class.
- Per-tenant count/byte quotas.
- Weighted fair scheduling or priority with aging.
- Reserved capacity for critical work.
- Maximum concurrent tasks per dependency.

A naive priority queue can starve low-priority tasks indefinitely if high-priority tasks arrive continuously. Aging gradually boosts priority with wait time, though you must ensure a stable comparator and never mutate priority while an element sits inside a heap.

Do not create unbounded per-tenant queues; queues and schedulers themselves consume resources. You can use a shared queue with per-tenant quotas/accounting.

## 20. Durable queues do not eliminate memory and disk budgets

If work must survive restarts, use a message broker or persistent queue rather than holding it only in heap. However, durable queues need their own limits:

- Maximum message size and total retained bytes.
- Retention/TTL and pending message limits.
- Disk quotas, replication factor, and storage headroom.
- Consumer prefetch/in-flight limits.
- Dead-letter queues and retry retention.
- Maximum redelivery count and poison-message policies.
- Backpressure when broker disk or consumer lag grows.

A broker may store messages on disk, but consumer prefetch still pulls many payloads into heap. Acking too early risks losing messages on consumer crash; acking too late risks redelivery. Choose ack semantics per the durability contract and keep consumer in-flight work bounded.

## 21. Multi-stage queues and total budgets

A request may traverse several queues: ingress, executor, per-destination, retry, broker consumer, and downstream batching. If each queue has its own capacity without an aggregate budget, the same payload can be copied and retained across multiple stages.

Map ownership and compute:

\[
M_{pipeline} \approx \sum_i Q_i \times B_i + M_{active} + M_{buffers}
\]

Where `Q_i` is the number of items at queue stage `i` and `B_i` is the retained bytes/item at that stage. If stages share a single object reference, do not sum the payload bytes multiple times as if copied, though you still count queue node/wrapper overhead. If each stage serializes/copies, count each representation.

Prefer transferring references/ownership when safe, releasing buffers after the final consumer finishes, and avoiding duplicating payloads across queues.

## 22. Queues and virtual threads

Virtual threads make thread creation cheaper than platform threads for many blocking workloads, but they do not eliminate limits on database connections, sockets, heap, or downstream concurrency. A million waiting virtual threads can still retain substantial request contexts, payloads, stack state, and object references.

`Executors.newVirtualThreadPerTaskExecutor()` is not a bounded admission queue for workloads. If producers submit tasks without limits, waiting tasks and memory can still grow unboundedly. Place a semaphore/admission gate aligned with downstream capacity, byte budgets, and deadlines before spawning/submitting tasks at scale.

Do not use thread count as the sole proxy for backlog. Track queued, active, and in-flight tasks and bytes.

## 23. Admission control in front of the queue

Admission control decides whether to accept additional work before it consumes significant resources. Decisions can be based on:

- Queue depth and queued bytes.
- Active workers and downstream concurrency.
- Estimated task bytes.
- Tenant/service priority quotas.
- Remaining deadline.
- Dependency health/circuit breaker state.
- CPU, heap, GC pauses, direct memory, and FD headroom.

Example logic:

```java
AdmissionResult admit(TaskMetadata task) {
    if (task.deadlineExpired()) return AdmissionResult.EXPIRED;
    if (task.estimatedBytes() > MAX_TASK_BYTES) return AdmissionResult.TOO_LARGE;
    if (!tenantQuota.tryAcquire(task.tenantId(), task.estimatedBytes())) {
        return AdmissionResult.TENANT_LIMIT;
    }
    if (!globalByteBudget.tryReserve(task.estimatedBytes())) {
        tenantQuota.release(task.tenantId(), task.estimatedBytes());
        return AdmissionResult.BACKLOG_FULL;
    }
    return AdmissionResult.ACCEPTED;
}
```

This is illustrative pseudocode; an `ACCEPTED` result must carry a reservation token transferred to the task and released exactly once upon completion/rejection/cancellation. Never return accepted if quota was reserved without an owner responsible for cleanup.

## 24. Observability for queues and backlogs

Track by queue, workload class, and destination:

| Metric | Meaning |
|---|---|
| Queue depth | Number of waiting tasks |
| Queue capacity/utilization | Fraction of capacity used |
| Queued bytes | Total estimated retained bytes of waiting tasks |
| Active/in-flight tasks | Running tasks and total unfinished tasks |
| Active bytes | Memory budget of tasks currently executing |
| Oldest task age | Age of the longest-waiting task |
| Enqueue/dequeue rate | Arrival and processing rates |
| Queue wait p50/p95/p99 | Wait time before worker pickup |
| Task service time | Worker processing duration |
| Rejected/dropped/coalesced count | Overload policies triggered |
| Expired/cancelled count | Stale work discarded |
| Worker utilization | Busy vs. waiting workers |
| Downstream latency/error | Cause of slow consumers |
| Heap/GC/RSS/direct memory | Runtime impact |
| Retry queue depth/age | Backlog caused by retries |

Queue depth alone is insufficient: low depth with a single 500 MiB task is still dangerous; high depth with tiny tasks and strong service rate may be acceptable. Monitor bytes, oldest age, wait time, and rejection rate together.

### Useful alerts

- Sustained high queue utilization, not just brief spikes.
- Oldest task age approaching deadline/SLO.
- Arrival rate persistently exceeding dequeue rate.
- Queued bytes or in-flight bytes exceeding budget.
- Rising rejections/drops alongside downstream latency/errors.
- Heap/GC climbing alongside queue bytes.
- High worker utilization while throughput drops.
- Rapidly growing retry backlog during an outage.

## 25. Runbook for investigating continuous backlog growth

1. Measure enqueue rate and dequeue/completion rate.
2. Identify which queue is growing: ingress, executor, retry, broker, or downstream.
3. Measure queue depth, bytes, oldest age, and wait-time percentiles.
4. Analyze task retained size: payloads, closures, buffers, contexts, and object graphs.
5. Check worker count, service time, CPU throttling, and GC pauses.
6. Check downstream latency, rate limits, connection pools, and errors.
7. Check for retry amplification or stale tasks.
8. Check whether producers are blocking on event loops or request threads.
9. Apply rejection/backpressure, reduce concurrency, or shed low-priority workloads.
10. Drain the backlog at a safe rate and monitor dependency recovery.
11. Post-incident, tune queue count/byte caps, deadlines, task payloads, and admission policies.

Do not immediately increase queue capacity when a backlog fills up without first determining service rate and memory per task. A larger queue may simply increase heap usage and prolong latency.

## 26. Testing overload and cleanup

Tests should cover:

1. Producer rates lower than, equal to, and higher than consumer throughput.
2. Short bursts followed by a return to normal rates.
3. Small payloads, p95 payloads, and payloads near max task bytes.
4. Queue count filling before byte budget, and vice versa.
5. Byte budget exhausting before queue capacity.
6. Slow workers and downstream timeouts or unavailability.
7. Every rejection handler type, verifying callers receive the expected result.
8. Tasks expiring past deadline while still queued.
9. Cancellation before execution and during execution.
10. Executor shutdown with remaining queued tasks and reservation cleanup.
11. Retry storms and full delayed queues.
12. Large tenants unable to starve other tenants' capacity.
13. Virtual-thread task submission with an admission cap.
14. Broker consumer prefetch/ack/retry and dead-letter quotas.

Measure peak heap, retained bytes, GC, queue age, rejections, active workers, downstream throughput, and post-burst drain time. Verify that reservations, buffers, files/sockets, and tracing contexts are released across all success/error/cancel/reject paths.

## 27. End-to-end example: API accepting report generation jobs

An API receives 1,000 report generation requests per minute. Each task retains filters, tenant context, and parsed data totaling about 300 KiB; workers process only 20 reports/second. At the average rate of 16.7 tasks/second, steady load is manageable. However, during a burst to 100 tasks/second for 30 seconds, the backlog grows by roughly 80 tasks/second, or 2,400 waiting tasks. Just the 300 KiB payloads alone total around 703 MiB, before object overhead and active tasks.

Controlled design:

1. Cap request bodies and parse before admission.
2. Reserve byte budget by estimated retained size before holding the task.
3. Use a count-bounded queue and global/tenant byte caps.
4. Bound workers based on CPU and downstream/report engine capacity.
5. Attach deadlines; expired reports waiting too long are evicted and cleaned up.
6. When the queue is full, return 429/503 with retry guidance or write a durable job if the contract allows.
7. Do not retry immediately; use delayed retries with jitter and a separate budget.
8. Monitor queue depth, bytes, oldest age, enqueue/dequeue rates, and report duration.
9. Once the burst passes, drain the backlog at a rate that does not overwhelm downstream.
10. If work must survive restarts, move to a persistent broker with explicit message size, retention, prefetch, and disk quotas.

Queue capacity is derived from the memory budget and maximum wait time. If only 256 MiB is allocated for backlog and each task retains 300 KiB, effective byte capacity is roughly 873 tasks before overhead; the count cap should be lower after accounting for headroom and active work. The system must reject or defer the rest instead of keeping them in heap.

## 28. Review checklist

When reviewing queues/backlogs, check:

1. Is the queue implementation truly count-bounded?
2. Is capacity sized using retained bytes/task and memory headroom?
3. Are `maxItemBytes`, an aggregate byte budget, and per-tenant quotas enforced?
4. Is the byte reservation acquired before materialization and released exactly once?
5. Does the budget cover queued, active, or both; where is ownership transferred?
6. Is a `ThreadPoolExecutor` queue unbounded, rendering `maximumPoolSize` ineffective?
7. Does the rejection policy match semantics; are tasks silently dropped?
8. Do producers block on event loops or request threads?
9. Are deadlines/TTLs and stale-task eviction implemented?
10. Are retry/delayed queues bounded with backoff, jitter, and retry budgets?
11. Are queue fairness and tenant isolation enforced?
12. Are expensive resources held while tasks are merely waiting?
13. Do durable brokers have message/disk/retention/prefetch quotas?
14. Does virtual-thread/task submission have an admission cap?
15. Are metrics emitted for queue depth/bytes/age/wait, arrival/dequeue, rejections, and downstream latency?
16. Do shutdown/cancel/reject paths clean up payloads, reservations, and buffers?

## 29. Key takeaways

- Backlogs retain payloads, task contexts, futures, buffers, and resource references; unbounded queues can exhaust the heap.
- Count-bounded queues need companion byte budgets when task sizes vary.
- Zero-arg `LinkedBlockingQueue` defaults to near `Integer.MAX_VALUE`; `PriorityBlockingQueue` and `DelayQueue` are also unbounded.
- Large queues only absorb short bursts; if arrival rate exceeds service rate, the backlog still grows.
- Little's Law `L = λ × W` relates in-flight task count, arrival rate, and residence time.
- A `ThreadPoolExecutor` with an unbounded queue usually does not scale workers past core size; `maximumPoolSize` cannot rescue an unbounded backlog.
- Sizing requires queue count, retained bytes, active work, latency budgets, and downstream capacity.
- Reserve byte budgets before materialization; transfer reservations with ownership and release across all success/error/reject/cancel paths.
- Early backpressure/rejection beats reading and retaining a payload only to discover the queue is full.
- Never block event loops; pick overload policies per semantics and never silently drop critical tasks.
- Deadlines/TTLs eliminate stale work; retries need bounded delayed queues, backoff, jitter, and retry budgets.
- Durable queues offload part of the backlog to disk/brokers but still require message, retention, disk, and prefetch limits.
- Virtual threads do not replace admission control or downstream resource limits.
- Monitor queue depth, queued bytes, oldest age, wait time, arrival/dequeue rates, active work, rejections, heap/GC, and downstream health.

Bounded queues and memory budgets must be designed together. By bounding both count and bytes, admitting work by policy, propagating backpressure, evicting stale tasks, and releasing ownership promptly, a backlog can absorb bursts without turning a slow dependency into a system-wide heap, thread, or connection-pool outage.
