# Semaphores and Admission Control in Front of Scarce Resources

## 1. Why Do Virtual Threads Still Need Resource Limits?

Virtual threads enable Java applications to handle many concurrent tasks with lower thread overhead than creating one platform thread per task. When a virtual thread waits on I/O or a parkable operation, the JVM can temporarily unmount it from its carrier thread so the carrier can serve another task.

This improves scalability at the waiting layer, yet it does not increase the capacity of underlying resources. Databases still have a finite number of connections; HTTP services still have concurrent request limits; CPUs still have fixed core counts and quotas; file descriptors, sockets, buffers, and native contexts still have concrete budgets.

If an application creates tens of thousands of virtual threads and all query the database simultaneously, the system can generate massive connection-wait queues or overload the database. Low thread creation cost does not mean the cost of the work and its waiting state is zero.

Semaphores and admission control regulate how many tasks are permitted to enter sections that use scarce resources. Instead of letting every task compete for connections simultaneously, the application issues a finite number of permits; a task proceeds only once it holds a permit.

In the RUNTIME_RESOURCE_MANAGEMENT module, these limits must be budgeted alongside CPU, heap, off-heap memory, threads, sockets, connection pools, and buffers. This lesson explains how to use `Semaphore` as an admission gate, how to size permit counts, how to handle waiting and rejection, and how to combine them with virtual threads.

## 2. What Is Admission Control?

Admission control is a mechanism that decides whether an incoming request is allowed to begin using a resource at the current moment. The decision may depend on available slots, current load, quotas, deadlines, or priority policies.

A typical processing flow:

    Request arrives
        |
        v
    Check deadline and load policy
        |
        v
    Request admission permit
        |
        +---- No permit within timeout
        |          |
        |          v
        |       Reject / return busy error / retry later
        |
        v
    Acquire scarce resource
        |
        v
    Perform work
        |
        v
    Release resource
        |
        v
    Release permit

Admission control should happen before acquiring the scarce resource. If an application acquires a connection first and only then waits on a semaphore, the connection is held idle while doing no work, defeating the purpose of protecting the pool.

### 2.1. Types of Limits to Distinguish

| Mechanism | What Does It Limit? | Example |
|---|---|---|
| Admission control | Number of tasks permitted to start or enter processing | Only 24 concurrent queries |
| Concurrency limit | Number of operations occurring simultaneously | Maximum 12 concurrent calls to a partner API |
| Rate limit | Number of requests per unit of time | 100 requests per second |
| Bounded queue | Number of tasks allowed to wait | Maximum 200 queued tasks |
| Backpressure | Adjusting upstream speed to match downstream capacity | Producer slows down when consumer lags |
| Circuit breaker | Pausing dependency calls during sustained errors | Open circuit when error rate crosses threshold |

A semaphore primarily limits the number of permits currently held—that is, concurrent operations inside the protected region. It does not by itself limit requests per second. A very short operation can acquire and release permits thousands of times per second even with only 10 permits.

If both concurrency limits and rate limits are needed, combine a semaphore with a rate limiter or token bucket.

## 3. How Does a Semaphore Work?

A semaphore manages a set of permits. Calling `acquire()` takes a permit if available; otherwise, the caller waits until another task calls `release()`. Once work finishes, the owner returns the permit via `release()`.

Example:

    Semaphore slots = new Semaphore(10);

    slots.acquire();
    try {
        callRemoteService();
    } finally {
        slots.release();
    }

With 10 permits, at most 10 operations are allowed inside the protected region simultaneously. The 11th task must wait or be rejected depending on which API call is used.

### 3.1. Commonly Used APIs

- `acquire()`: waits until a permit is obtained or the thread is interrupted.
- `acquire(n)`: acquires multiple permits at once.
- `tryAcquire()`: attempts to acquire immediately without waiting.
- `tryAcquire(timeout, unit)`: waits up to a bounded timeout.
- `release()`: returns one permit.
- `release(n)`: returns multiple permits.
- `availablePermits()`: reads the number of currently available permits at call time.

`availablePermits()` is a point-in-time snapshot; the value can change immediately after reading. Never use it as a pre-check before deciding whether to call a resource, because another thread may grab the permit between the two steps. Use `acquire` or `tryAcquire` to take permits atomically.

### 3.2. Permits Are Not Owned by a Thread

A semaphore does not track which thread acquired a permit. Any thread can call `release()`. This is useful when a task acquires on one thread and completes on another, yet it also makes accidental over-releasing harder to catch.

If `release` is called more times than `acquire`, the permit count can grow beyond the initial limit and admission control breaks down. If `release` is forgotten, permits leak and the system gradually rejects all requests even though underlying resources were returned.

Therefore, code must track explicitly whether a permit was successfully acquired and release exactly once per acquired permit.

## 4. Choosing acquire, tryAcquire, or Timed tryAcquire

Not every request should wait indefinitely.

### 4.1. acquire(): Wait Until a Permit Is Available

`acquire()` is suitable when waiting is a valid part of the flow and the caller can wait long enough. With virtual threads, parking on a semaphore generally does not occupy a carrier thread for the entire wait duration.

However, unbounded waiting still retains request contexts, stacks/continuations, objects, and business state. If waiting requests grow continuously, heap and latency still climb. Waiter counts or request-level deadlines must still be bounded.

### 4.2. tryAcquire(): Reject Immediately When Full

`tryAcquire()` fits loads where the caller can retry later or when queueing is undesirable:

    if (!slots.tryAcquire()) {
        throw new ServiceBusyException();
    }

    try {
        performWork();
    } finally {
        slots.release();
    }

Early rejection protects dependencies and keeps latency bounded. The API can return HTTP 429 when enforcing caller quotas or 503 when the service temporarily lacks capacity; the exact status code should follow the API contract.

### 4.3. tryAcquire(timeout): Bounded Waiting

A database example:

    private final Semaphore querySlots = new Semaphore(24, true);

    Result query(Query request) throws InterruptedException {
        if (!querySlots.tryAcquire(150, TimeUnit.MILLISECONDS)) {
            throw new ServiceBusyException();
        }

        try {
            try (Connection connection = dataSource.getConnection()) {
                return executeQuery(connection, request);
            }
        } finally {
            querySlots.release();
        }
    }

In this example, the task waits at most 150 ms for a permit. If none becomes available, it is rejected before acquiring a connection. The connection is closed before the permit is released because the try-with-resources block sits inside the protected `try` block.

The permit count should match the number of connection pool slots actually allocatable to this workload. If the pool only gives 20 connections to queries while the semaphore grants 50 permits, 30 tasks can obtain permits and then queue inside the pool anyway. In that situation, the semaphore no longer controls the true bottleneck.

### 4.4. Tying Wait Timeouts to the Overall Deadline

The permit wait timeout must fit within the request's overall deadline. If the request has 100 ms left but the semaphore waits 150 ms, by the time a permit is obtained there may be no time left to call the dependency.

Before waiting, calculate remaining time from the deadline. Use the smaller of the admission wait budget and the request's remaining time. After acquiring the permit, pass the remaining deadline down to the pool, database, or HTTP client.

Do not set independent timeouts whose sum can exceed the request SLA.

## 5. Placing Semaphores Correctly: Before Scarce Resources

A semaphore protects a code region. Where `acquire` and `release` sit determines which resource is actually bounded.

### 5.1. Database Connections

If the goal is to limit concurrent queries, acquire the permit before calling `dataSource.getConnection()`. Hold the permit for the entire time the connection is borrowed, and return the connection before releasing the permit.

Do not hold the permit longer than necessary—for example, after the connection has closed while serializing a response or calling an HTTP service. That reduces capacity without providing extra database protection.

### 5.2. HTTP Dependencies

Use separate semaphores per dependency when each service has different capacities and SLAs:

    private final Semaphore paymentSlots = new Semaphore(20);
    private final Semaphore catalogSlots = new Semaphore(60);

    PaymentResult charge(PaymentRequest request) throws InterruptedException {
        if (!paymentSlots.tryAcquire(100, TimeUnit.MILLISECONDS)) {
            throw new DependencyBusyException();
        }
        try {
            return paymentClient.charge(request);
        } finally {
            paymentSlots.release();
        }
    }

If the payment service only handles 20 concurrent requests, catalog limits should not shrink payment capacity and vice versa. This acts as a bulkhead: failure or overload in one dependency is less likely to spill over into other paths.

### 5.3. CPU-Intensive or Native Operations

CPUs have finite cores and quotas. A semaphore can limit concurrent tasks entering heavy computation or calling a native library with bounded contexts.

However, for CPU-bound work, a bounded executor is often better suited when you need to control both worker count and queues. A semaphore only bounds a critical section; it does not create a worker pool or manage a queue.

For native libraries, permits can represent native contexts, GPU sessions, encoder instances, or concurrent operations. Hold the permit until the native operation truly completes and all buffers/handles are returned.

### 5.4. Buffer Pools and Fixed-Count Resources

Semaphores can model borrowable buffers or handles. Yet if a pool already provides bounded `acquire/release` APIs, avoid layering an external semaphore on top without understanding pool semantics. Two stacked queues can increase latency and obscure where tasks are waiting.

Prefer the pool's built-in bounding mechanism; add a semaphore when you need an upstream admission budget or want to separate business quotas from technical pool capacity.

## 6. Virtual Threads and Semaphores

Virtual threads make the thread-per-task model practical for many I/O-bound workloads. Instead of reusing a small platform thread pool for every request, the application can create one virtual thread per task:

    try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {
        executor.submit(() -> handleRequest(request));
    }

This executor creates a virtual thread per submitted task; it is not a bounded thread pool. Therefore, using virtual-thread-per-task does not automatically limit admitted tasks.

### 6.1. Using Semaphores to Limit Dependencies

A common pattern is letting each virtual thread handle a request while permitting only a bounded number to enter the database or API:

    private final Semaphore databaseSlots = new Semaphore(30, true);

    Result loadData(Request request) throws InterruptedException {
        if (!databaseSlots.tryAcquire(200, TimeUnit.MILLISECONDS)) {
            throw new ServiceBusyException();
        }

        try {
            return repository.load(request.id());
        } finally {
            databaseSlots.release();
        }
    }

Virtual threads that fail to obtain a permit can park while waiting. Still, waiter counts must be controlled. If 100,000 requests simultaneously wait on a semaphore, the application must still retain request state, deadlines, contexts, and associated data for a massive number of tasks.

Accordingly, place an admission gate early at ingress, cap wait durations, and reject or apply backpressure when backlogs exceed budget.

### 6.2. Do Not Use a Platform Thread Pool Merely to Limit Virtual Threads

A common anti-pattern is creating a small fixed thread pool and submitting virtual-thread tasks into it. That can inadvertently turn the pool into a platform-thread wait queue and forfeit thread-per-task benefits.

Separate the two decisions:

- Use virtual threads to represent tasks that may wait.
- Use semaphores, bounded queues, rate limiters, or admission controllers to bound resources.

If work is CPU-bound, you still need to bound parallelism to CPU capacity. Virtual threads do not make a CPU calculation run faster.

### 6.3. Waiting on a Semaphore Is Not Always Free

Virtual threads cost less than platform threads, yet still carry stacks/continuations, object contexts, deadlines, and request data. Many waiters can create heap pressure and GC work.

Furthermore, native calls or code blocks can pin virtual threads depending on the API/JDK; when pinned, the carrier thread can be held for the duration of the wait. Use JFR and runtime tooling for your target JDK to check pinning rather than assuming all blocking calls unmount.

## 7. Sizing Permit Counts from Actual Capacity

Do not pick permit counts by guesswork or based solely on virtual thread counts.

### 7.1. Start from Dependency Capacity

Suppose a database has a total limit of 120 connections across all applications. Reserve 30 connections for other services, migrations, admin tasks, and headroom. The current service runs 3 replicas. An initial budget might be:

    Available for this service = 120 - 30 = 90
    Per-replica budget = 90 / 3 = 30 permits

This number is only valid if load is fairly balanced and other clients do not share the budget differently. If autoscaling scales up to 6 replicas and each replica keeps 30 permits, total concurrency can reach 180 and exceed capacity. Calculate against maximum replica count or use a global quota mechanism.

### 7.2. Cross-Check with Latency and Throughput

An estimate via Little's Law:

    Concurrent operations ≈ arrival rate × average service time

If a dependency handles 200 requests/second with an average service time of 100 ms, average in-flight requests are roughly 20. Permits can exceed the average to absorb variance, but verify p95/p99, dependency capacity, and headroom.

Do not treat this formula as an absolute safety cap. As a dependency nears saturation, service time increases; additional concurrency can cause latency and queueing to spike rapidly.

### 7.3. Reserve Headroom

Do not allocate 100% of capacity to a single business path. Slots may need to be reserved for:

- Health checks and readiness probes.
- High-priority transactions.
- Cleanup or operational tasks.
- Incident recovery requests.
- Administrative or migration work.

Use separate semaphores per workload class or a priority-aware admission controller. Avoid letting background jobs consume all permits and starve interactive requests of capacity.

### 7.4. Adjusting for Autoscaling

When replica count changes, system-wide total permits change if each process uses a fixed local cap.

Options:

- Set per-replica permits based on maximum replica count.
- Update configuration dynamically based on replica count and allocated quota.
- Use a distributed semaphore or shared-tier lease when strict system-wide bounds are required.
- Partition capacity by shard/partition so each replica has a clear quota.
- Enforce limits on the dependency side as a final safeguard.

Distributed semaphores must handle lease expiration, process crashes, network partitions, and permits held too long. Do not build a custom distributed mechanism if the database, proxy, or gateway already provides suitable quotas.

## 8. Fairness and Wait Ordering

Semaphores can be created in fair or non-fair mode:

    Semaphore fairSlots = new Semaphore(20, true);
    Semaphore throughputSlots = new Semaphore(20, false);

A fair semaphore prioritizes threads waiting longer in FIFO queue order at the synchronization point. It can reduce starvation, though with overhead and lower throughput under some workloads.

A non-fair semaphore typically achieves higher throughput because a newly arriving thread can grab a permit right as it is released, though some waiters may wait longer under contention.

An important API detail: zero-argument `tryAcquire()` does not honor the fairness policy and can barge ahead of queued waiters. If fairness behavior must be respected, use `tryAcquire(timeout, unit)` or `acquire()`.

Semaphore fairness does not equate to user or tenant fairness. If per-tenant quotas are required, design explicit per-tenant admission policies rather than expecting thread queue ordering to solve business fairness.

## 9. Admission by Tenant, Endpoint, and Priority

In multi-tenant systems, a single high-load tenant can consume all permits. A global semaphore protects the dependency but does not guarantee fair capacity distribution.

You can combine:

- Global semaphore: bounds total concurrency.
- Per-tenant semaphore: bounds a single tenant.
- Per-endpoint semaphore: isolates APIs with different costs.
- Priority admission: reserves capacity for critical requests.
- Rate limits: bounds each tenant's request submission rate.

If acquiring multiple semaphores for one task, enforce a consistent acquisition order and timeouts to avoid holding an outer-layer permit while waiting indefinitely on an inner-layer permit. A centralized admission controller may fit better when multi-dimensional policies grow complex.

Do not create unbounded per-user semaphores if user count can grow huge; the semaphore registry itself consumes heap. Use structures with eviction or tenant/shard-level quotas.

## 10. Permit Lifecycle: Accurate Acquire and Release

Permits must be released along every execution path after successful acquisition, including exceptions, timeouts, and cancellation.

Safe pattern:

    boolean acquired = false;
    try {
        acquired = slots.tryAcquire(100, TimeUnit.MILLISECONDS);
        if (!acquired) {
            throw new ServiceBusyException();
        }

        performOperation();
    } finally {
        if (acquired) {
            slots.release();
        }
    }

Never place `release` solely in the success path. If the operation throws an exception, the permit must still be returned.

### 10.1. Avoid Releasing When Not Acquired

If `tryAcquire` returns false and code still releases in `finally`, the permit count climbs past its initial limit. Track the `acquired` state or use a lease abstraction so release runs only when acquisition succeeded.

### 10.2. Close Resources Before Releasing Permits

If a permit guards a connection, buffer, or native handle, return the resource to the pool or close it before calling `release` on the permit. Releasing early allows a new task to enter while the old resource has not actually been returned.

Correct connection example:

    if (!slots.tryAcquire(100, TimeUnit.MILLISECONDS)) {
        throw new ServiceBusyException();
    }

    try {
        try (Connection connection = dataSource.getConnection()) {
            execute(connection);
        }
    } finally {
        slots.release();
    }

### 10.3. Passing Permits Across Threads

`Semaphore` allows one thread to acquire and another thread to release. This is useful for callbacks or async operations, provided ownership transfer is explicit.

If a callback might never fire, the permit can leak. If both a timeout handler and a callback call `release`, the permit can be released twice. Use atomic state or an idempotent lease object to guarantee release happens exactly once.

### 10.4. Multi-Unit Permits

`Semaphore` supports `acquire(n)` and `release(n)`. This helps when an operation consumes multiple resource units, such as a large batch needing multiple buffer slots.

Validate that `n` is positive, stays within budget, and returns the exact number of permits acquired. Never release an estimated count after the operation completes if the acquired count differed.

## 11. Timeouts, Cancellation, and Permit Leaks

Admission wait and operation timeout are two distinct stages:

1. Admission timeout: maximum wait for a permit.
2. Resource acquisition timeout: maximum time to obtain a connection/buffer/handle.
3. Operation timeout: maximum time to execute the work.
4. Cleanup timeout: maximum time to close or return the resource.

Allocate these intervals within a single overall deadline. If every stage is allowed its full individual timeout, total latency can breach the SLA.

When a caller times out after acquiring a permit, do not release the permit immediately if the operation is still actively using the resource. Only release once the operation has stopped and the resource is returned. If a native operation cannot be cancelled, continue holding the permit until it finishes or isolate the operation differently.

If a task is cancelled before the operation begins, release the permit as soon as you confirm the operation has not started. In async workflows, designate a single owner responsible for closing the lease.

## 12. Backpressure, Queues, and Load Shedding

Admission control is only effective when paired with a clear policy for rejected requests.

### 12.1. Bounded Waiting

You can allow a finite number of waiters or a maximum wait duration. A semaphore by itself does not cap threads waiting in `acquire`; with virtual threads, waiters can grow huge.

Combine with in-flight request limits, bounded ingress queues, or timeouts. When the backlog is full, reject early so unbounded request contexts and payloads are not retained.

### 12.2. Load Shedding

Load shedding rejects work that cannot finish within the current time or resource budget. Responses should carry clear semantics for clients to handle, such as 429, 503, or domain-specific retryable errors.

If clients retry immediately in unison, the system can trigger a retry storm. Return `Retry-After` or guidance for jittered backoff where appropriate.

### 12.3. Producer Backpressure

If an internal producer can throttle its rate, slow down or pause task emission when downstreams run out of permits. With message brokers, reduce consumer concurrency, pause partitions, or acknowledge only after processing per system semantics.

Do not pull all messages into heap only to have each message wait on a semaphore. That simply shifts the queue from the broker into application memory.

### 12.4. Retries Do Not Replace Admission Control

Retries only re-attempt failed or rejected work. If all clients retry unboundedly, load rises precisely when the dependency is weakest. Retries require max attempts, backoff, jitter, deadlines, and retry budgets.

Admission control decides whether to accept additional work; retry policy decides when to re-attempt failed work. Both mechanisms must coordinate.

## 13. Bulkheads and Dependency Isolation

Bulkheads divide the system into independent capacity zones so failure in one zone cannot consume all resources.

Example:

| Zone | Permits | Purpose |
|---|---:|---|
| Database read | 30 | Limit read queries |
| Database write | 12 | Reserve capacity for updates |
| Payment API | 10 | Isolate payment dependency |
| Catalog API | 40 | Allow higher read load |
| Native image processing | 4 | Bound memory-heavy native contexts |

These numbers are illustrative only. Total permits and replica counts must be reconciled against real capacity.

Do not use one global semaphore for all dependencies if one slow service could hold all permits and block unrelated work. Conversely, too many semaphores obscure policies and create multi-stage waits. Choose boundaries by resource and failure domain.

## 14. Observing Admission Control

To verify whether limits work properly, monitor:

- Initial configured permits.
- Currently available permits.
- Operations currently holding permits.
- Admission wait duration p50/p95/p99.
- Acquire timeouts or rejections count.
- Permit hold duration.
- Utilization ratio over time.
- Waiter count and waiter age if measurable.
- Dependency latency, error rate, and saturation.
- Tasks cancelled while waiting or running.

`availablePermits()` is an instantaneous value and insufficient to accurately infer waiter count. Instrument acquire wait, hold duration, successes, rejections, and timeouts in a semaphore wrapper.

### 14.1. Signs Permits Are Too Low

- High rejection rate even while the dependency has spare capacity.
- Admission wait rises while dependency latency remains low.
- Permits are nearly always exhausted, yet throughput fails to improve when nudging the limit up slightly.

Check whether the limit is set well below actual pool capacity or quota. Raise permits gradually while monitoring the dependency.

### 14.2. Signs Permits Are Too High

- Dependency latency and error rate rise when all permits are in use.
- Connection pool pending counts or database active sessions hug their limits.
- HTTP 429/503 responses from downstreams rise.
- CPU, memory, or native contexts climb sharply with concurrency.
- Throughput plateaus while p95/p99 latency climbs.

Lower permits or increase dependency capacity after verifying real limits. Do not raise concurrency simply because more virtual threads can still be created.

### 14.3. Distinguishing Admission Wait from Pool Wait

Measure semaphore wait time separately from connection pool wait time. If admission wait is high while pool wait is near zero, the semaphore is acting as the gate. If the semaphore grants permits yet pool wait remains high, the permit budget may exceed pool capacity or other clients share the pool.

Measuring each layer separately pinpoints where tuning is needed.

## 15. Combined Example: Virtual Threads Calling a Bounded Database

The following example uses virtual-thread-per-task with a semaphore bounding concurrent queries:

    public final class QueryService {
        private final Semaphore querySlots = new Semaphore(24, true);
        private final DataSource dataSource;

        public QueryService(DataSource dataSource) {
            this.dataSource = dataSource;
        }

        public Result query(QueryRequest request, long remainingMillis)
                throws InterruptedException {
            long waitMillis = Math.min(100, remainingMillis);

            if (waitMillis <= 0 ||
                    !querySlots.tryAcquire(waitMillis, TimeUnit.MILLISECONDS)) {
                throw new ServiceBusyException();
            }

            try {
                try (Connection connection = dataSource.getConnection()) {
                    return executeQuery(connection, request);
                }
            } finally {
                querySlots.release();
            }
        }
    }

    try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {
        for (QueryRequest request : requests) {
            executor.submit(() -> queryService.query(request, 500));
        }
    }

This example illustrates bounding actively running queries. In production, requests must arrive from a bounded ingress or queue; do not build an unbounded list and submit everything. Deadlines should be propagated per request rather than using an illustrative constant.

If the connection pool allocates fewer than 24 connections to this workload, shrink the semaphore accordingly or tune the pool after evaluating the database. When multiple replicas hit one database, sum permits across all replicas.

## 16. Common Errors

1. Assuming virtual threads give databases or HTTP services infinite capacity.
2. Acquiring a semaphore after already obtaining a connection or buffer, holding the resource idle while waiting.
3. Checking `availablePermits()` before calling `acquire`, introducing a race condition.
4. Forgetting `release` when an operation throws an exception.
5. Calling `release` when not acquired or releasing twice, inflating permit counts past the cap.
6. Releasing a permit before the connection/buffer/native handle is returned.
7. Waiting indefinitely in `acquire` without a deadline or waiter cap.
8. Treating a semaphore as a rate limiter when it only limits concurrency.
9. Setting permits higher than pool or dependency capacity.
10. Setting per-replica permits without summing across autoscaling replicas.
11. Holding one permit while waiting on an unrelated resource, reducing capacity or causing deadlocks.
12. Using one global semaphore across multiple distinct dependencies so one bottleneck impacts the whole system.
13. Creating unbounded per-user semaphores, growing the registry uncontrollably.
14. Assuming request cancellation automatically stops a native operation and allows immediate release.
15. Admitting too many virtual-thread tasks and letting all park waiting on permits, building heap backlogs.
16. Failing to measure admission wait separately from pool wait and dependency latency.

## 17. Design and Review Workflow

When adding admission control in front of a resource, follow these steps:

1. Identify the scarce resource and its owner.
2. Measure the actual capacity of the dependency or pool.
3. Subtract headroom for other workloads and operational tasks.
4. Calculate permits against maximum replica count or global quota.
5. Place `acquire` before obtaining the resource.
6. Choose `acquire`, `tryAcquire`, or timeout based on the SLA.
7. Propagate remaining deadline to downstream layers.
8. Hold the permit for the entire duration the resource is in use.
9. Close/return the resource before releasing the permit.
10. Guarantee single release on every execution path.
11. Define fairness, tenant quotas, and priorities if needed.
12. Define rejection, bounded queues, backpressure, or load shedding when permits are exhausted.
13. Separate semaphores by dependency/failure domain.
14. With virtual threads, bound both waiters and admitted requests.
15. Measure wait time, hold time, saturation, timeouts, and rejections.
16. Test overload, cancellation, timeouts, exceptions, autoscaling, and dependency degradation.

Semaphores provide a simple mechanism for bounding concurrent work using a scarce resource. Admission control decides which requests proceed, how long they wait, and when to reject. When properly paired with virtual threads, bounded waiting, deadlines, and system-wide budgets, applications can serve high concurrency without pushing databases, HTTP dependencies, CPUs, or native resources past capacity.
