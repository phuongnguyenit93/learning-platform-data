# Limiting Concurrent Tasks Despite Lower Thread Overhead

Virtual threads reduce the cost of maintaining threads for many blocking tasks, yet they do not make downstream resources infinite. Each task can still retain request contexts, payloads, buffers, sockets, connections, and object graphs on the heap. Therefore, applications must bound in-flight tasks, tasks using each resource, and pending work volume.

## 1. Distinguishing Threads from Tasks

Virtual threads are scheduled by the JVM onto carrier platform threads. When a virtual thread waits at a supported blocking operation, it can yield its carrier so another task can run. This reduces the number of native threads to maintain, yet each live virtual thread still holds state and can retain objects on the heap.

Virtual threads were standardized in Java 21. The common pattern is creating one virtual thread per task rather than pooling virtual threads for reuse. Pools may still be necessary for platform threads or CPU-bound work; DB, HTTP, and memory limits should be enforced using admission control or per-resource bulkheads.

Not every blocking call can yield the carrier across all JDK versions. Some synchronized sections or native/foreign calls can pin a virtual thread to its carrier depending on the version and execution path. When pinning persists, carriers are held and capacity to run other virtual threads drops. Check JFR and the documentation for your exact deployed JDK; do not treat virtual thread count as proof that carriers or downstream services still have capacity.

Distinguish between virtual thread count, in-flight task count, and tasks actively using a resource. A request may already be admitted while waiting for a DB permit; it still holds context and payload even before touching a connection.

## 2. Admission Control Before Creating Tasks

The JDK provides an executor that creates one virtual thread per task. This executor is not a fixed-size pool and does not automatically cap concurrent tasks. If every request is submitted unboundedly, the application can spawn too many virtual threads and retain excessive payloads.

~~~java
final class RequestDispatcher implements AutoCloseable {
    private final ExecutorService executor =
            Executors.newVirtualThreadPerTaskExecutor();
    private final Semaphore inFlight = new Semaphore(200);

    void submit(Request request) {
        if (!inFlight.tryAcquire()) {
            throw new ServiceOverloadedException();
        }

        try {
            executor.execute(() -> {
                try {
                    handle(request);
                } finally {
                    inFlight.release();
                }
            });
        } catch (RuntimeException failure) {
            inFlight.release();
            throw failure;
        }
    }

    @Override
    public void close() throws InterruptedException {
        executor.close();
    }
}
~~~

The permit is acquired before creating the task, thereby limiting both running work and admitted work. If permits are exhausted, the calling layer can return an early overload response. The example does not illustrate cancellation-before-start; if the system permits cancelling tasks before the body runs, ensure the reservation is released exactly once across both the cancel path and the completion path.

## 3. Limiting Per Resource

Admission control protects total existing requests. Dedicated semaphores protect specific resources, such as a DB or an HTTP downstream.

~~~java
final Semaphore dbSlots = new Semaphore(30);

Result queryDatabase(Query query)
        throws InterruptedException, SQLException {
    if (!dbSlots.tryAcquire(100, TimeUnit.MILLISECONDS)) {
        throw new ServiceOverloadedException();
    }

    try (Connection connection = dataSource.getConnection()) {
        return executeQuery(connection, query);
    } finally {
        dbSlots.release();
    }
}
~~~

Acquiring the permit before obtaining a connection avoids holding a connection while waiting on a semaphore. The connection pool still needs its own bounds, acquisition timeouts, and cleanup. With multiple downstreams, use separate bulkheads so one slow dependency does not consume permits meant for other dependencies.

Semaphores are non-fair by default. A fair semaphore can be used when waiting order matters, though fairness can impact throughput. Either way, do not wait indefinitely for a permit.

## 4. CPU-Bound vs. I/O-Bound

Virtual threads do not make CPU-bound tasks run beyond available core count. Compression, encryption, or heavy calculations still require concurrency aligned with allocated CPU capacity. Offload computation sections to a finite platform-thread executor with a bounded queue.

I/O-bound tasks can have concurrency higher than core count because many threads are waiting. Even so, counts remain limited by memory/task, connection pools, sockets, downstream quotas, and deadlines. Do not increase concurrency merely because threads are lighter.

## 5. Limiting Backlogs and Wait Times

If virtual threads are created and all left waiting on a semaphore, waiters can still grow without bound. Therefore, apply admission control before creating tasks, use bounded queues if queueing is required, and limit total retained bytes.

~~~text
Queue memory ≈ queued task count × retained bytes per task
~~~

Set deadlines for admission wait, permit wait, connection wait, and I/O. When a request expires, stop waiting or retrying work that has lost value. Cancellation is a signal requesting a stop; only release permits when the operation has genuinely stopped using the resource.

## 6. Concurrency Limit vs. Rate Limit

A semaphore limits concurrent tasks. A rate limiter limits starts per unit of time. A bounded queue limits waiting tasks; a deadline limits how long a task remains valuable. A service often needs to combine all four.

## 7. Fleet-Wide Budgets

A semaphore inside one JVM only bounds one replica. Total concurrency reaching a dependency can be approximated as:

~~~text
total concurrency = replica count × per-instance permits
~~~

Account for autoscaling and rolling deployments. If a DB grants only a finite number of slots, per-instance permits must be calculated from maximum replica count minus budget reserved for other services; when strict global quotas are required, use a coordinator or distributed limiter with a local safety cap.

## 8. Observability

Monitor in-flight tasks, active/available permits, rejections, wait times, task age, queue depth, active/pending DB connections, HTTP latency, CPU throttling, heap live set, and RSS. Separate wait times for admission, DB permits, connection acquisition, queries, HTTP, and CPU processing to locate the true bottleneck.

## 9. Designing Per-Dependency Bulkheads

Each dependency has different capacity and latency characteristics. A single global semaphore can let a slow service consume all permits even while other dependencies still have capacity. Bulkheads partition budgets by resource group so a failure in one place does not drag down the entire service.

For instance, a service can allocate separate quotas for the primary DB, payment API, search API, and CPU executor. Numbers must be derived from quotas, connection pools, latency, and SLOs. Do not create one semaphore per URL or high-cardinality key; the quota tracking structure itself also needs bounds and cleanup.

### 9.1. Acquire in a Consistent Order

When a request requires multiple resources, acquisition/release order affects deadlocks and utilization. Avoid holding an expensive resource while waiting on another.

If a task needs a DB permit and a DB connection, usually acquire the permit first and then obtain the connection. Once the query finishes, return the connection and permit immediately before making an HTTP call if DB access is no longer needed. Holding the connection throughout an HTTP call ties up the connection pool while doing no DB work.

If different code paths acquire multiple semaphores in different orders, wait cycles can form. Standardize acquisition order or avoid holding multiple permits simultaneously unless necessary.

### 9.2. Count-Based Permits or Weighted Permits?

Standard semaphores issue one permit per task. This works when tasks have similar costs. If payloads or queries vary widely in size, a tiny task and a huge task should not always consume identical memory budgets.

You can use a weighted admission controller: tasks declare estimated bytes or resource units to hold; the controller admits only while total weight remains within budget. Weights must be estimated conservatively and returned when tasks finish. For untrusted payloads, bound input sizes before allocation.

## 10. Bounded Backlogs and Little's Law

Admission control must govern waiting as well. If permits run out and callers keep creating virtual threads to wait, waiters still grow. Parked virtual threads do not hold carrier platform threads in the usual sense, yet they still retain stack state, contexts, payloads, and other references.

| Behavior When Out of Capacity | Advantage | Cost / Risk |
| --- | --- | --- |
| Reject immediately | Creates no new backlog; predictable latency | Callers receive overload errors and may retry |
| Wait with timeout | Absorbs brief bursts | Waiters still retain memory and deadlines |
| Enqueue in bounded queue | Explicit control of waiting task count | Queue retains payloads; requires policies for full queue and expired tasks |

There is no benefit in letting numerous virtual threads wait indefinitely merely to avoid returning overload errors. Cap waiters and task age.

### 10.1. Using Little's Law to Understand Concurrency

Little's Law describes the relationship between average work in the system, arrival rate, and time spent in the system:

~~~text
L = arrival rate × time in system
~~~

If a service receives an average of 100 requests/second and each request stays in the system for 0.2 seconds, average concurrency is roughly 20. If processing time increases to 2 seconds while arrival rate holds steady, average concurrency can climb to around 200.

The formula describes a stable system under appropriate assumptions. If arrival rate persistently exceeds completion rate, the backlog has no steady state and grows continuously. Increasing queue capacity only delays when overload surfaces.

### 10.2. Calculating Waiter Memory

An initial estimate:

~~~text
memory held by waiters
    ≈ waiting task count × retained bytes per task
~~~

Include payloads, contexts, collections, and object graphs held by each task. If multiple tasks reference a shared object, do not double-count that shared object. Measure retained heap using heap dumps and profilers rather than taking only the shallow size of a `Runnable`.

For large payloads, read/stream data in small batches, store temporarily off-heap under a quota, or keep only identifiers rather than the whole payload. Off-heap storage must also have TTLs, size caps, and cleanup.

## 11. Combining Concurrency Limits, Rate Limits, and Deadlines

These three mechanisms address three different aspects:

- Concurrency limits cap how many pieces of work are active simultaneously.
- Rate limits cap how many pieces of work start within a time window.
- Deadlines cap how long a piece of work is still permitted to consume resources.

An API may tolerate 50 concurrent requests while allowing only 200 requests per second. If requests are very fast, the rate limit dominates. If requests are slow, the concurrency limit protects active task counts. Deadlines prevent requests from waiting too long and retaining contexts after callers have given up.

### 11.1. Setting Timeouts Based on Total Budget

Suppose a request has an overall deadline of 500 ms. Each step should not be allowed to wait 500 ms independently, because 500 ms admission wait plus 500 ms DB wait and 500 ms HTTP timeout would push the request far past its deadline.

Instead, compute remaining time with a monotonic clock and propagate that remainder to each operation:

~~~java
long deadline = System.nanoTime()
        + TimeUnit.MILLISECONDS.toNanos(500);

long remainingNanos() {
    return deadline - System.nanoTime();
}
~~~

This example simply shows storing a deadline in a synchronous scope. In real applications, the deadline should live in the request context and flow into DB, HTTP clients, semaphores, and child tasks. When remaining time is insufficient, stop before starting a new operation.

### 11.2. Retries Can Break Limits

When a downstream is slow, immediate retries can spawn new requests while older requests have not yet been confirmed stopped. This pushes actual concurrency above the planned budget.

Retries require max attempts, backoff, jitter, and deadlines. If the old request is still running or not confirmed stopped, do not release its permit and start another operation that could duplicate side effects. For non-idempotent operations, use idempotency keys or appropriate confirmation protocols.

## 12. Limiting CPU-Bound Work Separately

Virtual threads make modeling blocking tasks easy, but they do not increase core counts. If tasks spend most of their time computing, adding virtual threads only increases runnable tasks competing for CPU.

CPU-bound tasks should generally be routed to an executor with a finite worker count close to the CPU capacity allocated to that workload. Queues must be bounded and rejections handled. Do not let I/O requests submit unbounded CPU tasks into a secondary executor.

~~~java
int processors = Runtime.getRuntime().availableProcessors();
int cpuWorkers = Math.max(1, processors - 1);

ExecutorService cpuExecutor =
        Executors.newFixedThreadPool(cpuWorkers);
~~~

This example is a starting point, not an optimal formula. Factor in CPU quotas/cpuset, GC, JIT, web server, and other pools. Inside containers, reconcile the processor count the JVM sees against the actual CPU quota.

A semaphore can guard a CPU-critical section, yet if many virtual threads are created first and then wait on that semaphore, waiters still occupy heap. For predictable CPU-bound flows, a bounded CPU executor usually expresses queue and worker budgets more clearly.

## 13. Fleet-Wide Budgets and Shared Quotas

A semaphore in one JVM does not protect system-wide quotas. If each replica has 30 permits and the service runs 10 replicas, total concurrency can reach around 300.

When setting per-instance limits, account for:
- Maximum replica count during autoscaling.
- Old and new replicas running concurrently during rolling deployments.
- Background tasks, schedulers, and retries.
- Other services sharing the same DB or API.
- Reserves for admin, health checks, and incident recovery.

If a dependency has a strict global quota, allocate per-replica quotas based on maximum replica count or use a distributed limiter. Distributed limiters must handle coordinator failures, network partitions, and expired leases; maintain a local safety cap so one instance cannot generate unbounded load when the coordinator fails.

If quotas are dynamically divided by replica count, handle asynchronous replica changes safely. A newly started instance should not claim quota until global quotas adjust safely.

## 14. Cancellation and Permit Lifecycle

A permit represents authorization to use a resource. Releasing a permit too early can cause the system to grant new access while the old operation is still running; holding a permit too long reduces capacity and can cause starvation.

### 14.1. Started Tasks

If the task is already running, place `release` in a `finally` wrapping strictly the resource-usage region. If a task queries the DB and then calls HTTP, release the DB permit right after the query rather than holding it until the entire request ends.

### 14.2. Tasks Cancelled Before Starting

If permits are acquired prior to submission to cap in-flight tasks, cancellation can occur before the task body executes. In that case, the `finally` inside the body never runs. Manage reservations with idempotent state so the cancel-before-start path and the task completion path cannot double-release or skip releasing.

### 14.3. Tasks Interrupted While Still Using Resources

Interruption does not guarantee every native library or I/O call stops immediately. Do not release a permit simply because `Future.cancel` was called. Confirm the operation has completed or the client API has closed/cancelled the request per contract. Otherwise, actual live operations can exceed granted permits.

### 14.4. Shutdown

When a service shuts down:
1. Stop admitting new requests/tasks.
2. Issue no further admission permits.
3. Wait for running tasks within a bounded grace period.
4. Cancel remaining tasks according to policy and deadline.
5. Wait for operations to actually stop before returning permits/resources.
6. Close executors, connection pools, and resource owners in proper order.

Executor shutdown does not replace closing application-owned connections or native buffers. Each resource still requires an owner and dedicated lifecycle.

## 15. Metrics and Overload Diagnostics

Monitor not just virtual thread counts, but also resource states and wait durations. Useful metrics:

| Group | Metric | Question to Answer |
| --- | --- | --- |
| Admission | Accepted, rejected, active permits, wait duration | Is the service admitting too many requests? |
| Task | In-flight count, task age, completion rate | Is work getting stuck or failing to complete? |
| Semaphore | Acquire latency, timeouts, active permits | Which resource is the bottleneck? |
| DB pool | Active, idle, pending, acquisition timeouts | Are tasks waiting on connections or slow queries? |
| HTTP | In-flight, request rate, latency, 429/5xx | Is the downstream throttling or failing? |
| Queue | Depth, oldest age, enqueue/dequeue rate | Is the backlog growing continuously? |
| CPU | Usage, throttling, run queue, CPU task duration | Is there oversubscription or quota pressure? |
| Memory | Heap live set, allocation rate, RSS, direct/native usage | Are tasks holding too many objects or native buffers? |
| Deadlines | Deadline exceeded, per-step timeouts | Where are requests losing time? |

`availablePermits()` is a snapshot at call time. Waiter counts exposed by synchronizers are typically estimates; do not use them for correctness conditions. Record metrics at acquire/release boundaries and measure actual wait times.

### 15.1. Separating Latency by Stage

A request might take 800 ms while spending only 20 ms on CPU. The remainder could be waiting for admission, DB permits, connections, queries, or HTTP. Looking solely at total latency easily leads to the wrong conclusion that more virtual threads are needed.

Record separately:
- Admission wait.
- DB permit wait.
- Connection acquisition.
- Query execution.
- HTTP permit wait and HTTP duration.
- CPU processing.
- Serialization and response writing.

When one step accounts for most of the latency, tune that specific resource or dependency. Do not raise global concurrency when the bottleneck lies inside a specific pool.

## 16. Testing Limits Under Load

Concurrency limits must be validated under representative and overload conditions. Scenarios to test:

- Short bursts exceeding admission capacity.
- Sustained arrival rates exceeding completion rates.
- DB connection pool exhaustion or slow queries.
- HTTP downstream returning 429, 503, or timing out.
- Large payloads and skewed size distributions.
- Tasks interrupted or cancelled before starting.
- Tasks failing after acquiring multiple permits.
- Autoscaling replica scale-out and rolling deployments.
- Shutdown with waiting tasks or active native resources.

During benchmarks, record throughput, p95/p99, rejections, permit waits, queue age, heap live set, RSS, and downstream utilization. Run long enough to observe steady state rather than measuring only a short burst. A good limit meets SLOs with headroom, rather than maximizing peak throughput in a single run.

## 17. Practical Principles

- Bound total in-flight tasks before creating virtual threads.
- Use dedicated semaphores/bulkheads for DB, HTTP, and finite resources.
- Limit both waiters and backlogs; parked virtual threads can still retain heap.
- Set timeouts and deadlines for all resource waits.
- Use bounded queues or reject early when capacity is exhausted.
- Bound CPU-bound work to available CPU.
- Calculate fleet-wide concurrency, including autoscaling and rollout surges.
- Release permits when tasks truly complete; handle cancellation-before-start.
- Measure memory, queue age, wait times, and downstream utilization under representative load.

Virtual threads make concurrency easier to scale, yet they do not make DB, CPU, memory, or downstreams infinite. Admission control protects total work; semaphores protect individual resources; bounded backlogs and deadlines prevent waiting tasks from piling up. Coordinating these limits lets you leverage virtual threads while keeping the system within its resource budget.
