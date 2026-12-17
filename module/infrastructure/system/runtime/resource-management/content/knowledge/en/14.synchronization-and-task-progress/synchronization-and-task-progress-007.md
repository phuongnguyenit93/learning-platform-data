# Resource-Based Concurrency Limiting with Permits

A service can receive a large volume of concurrent requests, yet downstream resources have finite capacity: a database allows only a certain number of connections, a remote API has load limits, a native library has a safe concurrency limit, CPU has a fixed number of cores, and a buffer pool holds a fixed amount of memory. If every request proceeds without admission control, the system can build backlogs, hold resources too long, increase latency, and eventually exhaust connections, threads, or memory.

A semaphore provides a way to limit concurrent operations using **permits**. Each permit represents a unit of usable capacity. An operation must acquire a permit before using the resource and release it once usage finishes. When permits run out, operations can wait, retry later, or be rejected according to service policy.

Limiting concurrency with permits is more than instantiating a semaphore with an arbitrary number. You must identify which resource is protected, how long permits are held, actual capacity, queueing and timeouts, cancellation handling, and limit scope across replicas. This lesson explains how to design permits to protect runtime resources and maintain task progress.

Within **RUNTIME_RESOURCE_MANAGEMENT**, the goal is controlling concurrent load in front of finite resources such as CPU, heap/off-heap buffers, database connections, HTTP connections, sockets, and native operations, while avoiding permit leaks, unbounded queues, and starvation.

## Learning Objectives

After this lesson, learners can:

- Explain permits and how `Semaphore` limits concurrent operations.
- Distinguish concurrency limits, rate limits, and queue capacity.
- Choose acquire/release placement matching resource usage lifecycles.
- Use `acquire()`, `tryAcquire()`, and `tryAcquire(timeout)` with proper semantics.
- Guarantee permits are released exactly once on success, failure, timeout, or cancellation.
- Choose fairness suited to throughput and progress requirements.
- Design separate limits for database, HTTP, native, CPU, and buffer resources.
- Size capacity based on workload, replica count, and resource hold duration.
- Coordinate permits with connection pools, bounded queues, backpressure, and virtual threads.
- Observe permit wait times, utilization, rejections, and resource saturation.

## 1. What Is Concurrency and Why Limit It?

Concurrency is the number of operations actively executing or holding resources at the same moment. It differs from request arrival rate per second.

For example, a service receives 1,000 requests/second. If each request holds a database connection for an average of 50 ms, the average number of concurrently running queries can be around:

1,000 queries/second × 0.05 seconds = **50 concurrent queries**.

If the database only has safe capacity for 30 concurrent queries from this service, letting 50 queries run concurrently can overload the database. Excess requests should wait within bounds or be rejected early.

### 1.1. Finite-capacity resources

| Resource | Limitable capacity unit | Risk when capacity is exceeded |
|---|---|---|
| Database | Concurrent connections or queries | Connection pool exhaustion, lock contention, DB overload |
| Remote HTTP API | In-flight requests | Rate/connection limits, cascading timeouts |
| Native library | Concurrent native operations | Threads/carriers pinned, unsafe native state |
| CPU | Running CPU-bound tasks | Context switching, CPU saturation, latency spikes |
| Buffer/off-heap | Borrowed or in-use buffers | Native memory growth, OOM, or buffer pool exhaustion |
| File/socket | Open operations or handles | File descriptor exhaustion, socket backlog |
| Batch worker | Processing jobs | Heap retention, queue growth, long resource retention |

Do not use a single semaphore for all resources. Databases, remote APIs, and CPUs have different capacities; each requires separate limits and metrics.

### 1.2. Concurrency limit is not rate limit

- **Concurrency limit** bounds the number of simultaneously active operations.
- **Rate limit** bounds the number of operations started per unit of time.
- **Queue capacity** bounds the number of operations allowed to wait.

A semaphore with 20 permits allows at most 20 operations to hold permits concurrently. If each operation completes very quickly, the number of requests started per second can still be very high. To cap requests at 100/second, a rate limiter or token bucket is needed alongside the concurrency limit.

Queue capacity is also a separate limit. `Semaphore` does not limit how many threads wait on `acquire`; if millions of requests wait concurrently, they still retain request contexts and memory. Admission control or bounded queues are needed upstream.

## 2. Permits and Semaphore

Java provides `java.util.concurrent.Semaphore` to manage a count of permits. When an operation calls `acquire()`, the semaphore decrements available permits. If none remain, the thread waits. When the operation calls `release()`, a permit is returned so another operation can proceed.

### 2.1. Semaphore limiting N operations

Example semaphore with 12 permits:

~~~java
Semaphore dbPermits = new Semaphore(12);
~~~

At most 12 operations can hold permits simultaneously. The 13th operation must wait or be rejected depending on how the API is called.

`Semaphore` does not create database connections, verify whether queries finished, or bind permits to specific threads. The application is responsible for acquiring a permit only before using the resource and releasing it after finishing.

### 2.2. How Semaphore differs from Lock

Locks typically guard a critical section and have thread ownership: the locking thread must unlock properly. A semaphore represents capacity slots and does not restrict `release` to the acquiring thread.

This helps when an operation starts on one thread and completes or cleans up on another. However, because `Semaphore` does not enforce ownership, code can accidentally release past the initial permit count. Permit ownership must be managed at the operation level.

### 2.3. Binary semaphore

A one-permit semaphore can act as a signaling mechanism or basic mutual exclusion, though it lacks `Lock` ownership semantics. If mutual exclusion with ownership, reentrancy, or condition variables is needed, consider `ReentrantLock` or monitors.

For bounding concurrent operations, using a semaphore with more than one permit is usually clearer.

## 3. Acquiring and Releasing with Proper Lifecycle

The most important rule: **release only if the operation acquired successfully, and release exactly once when the resource is no longer in use**.

### 3.1. `acquire()` with `try/finally`

~~~java
private final Semaphore dbPermits = new Semaphore(20);

public Result query(Request request) throws SQLException, InterruptedException {
    dbPermits.acquire();
    try {
        return database.query(request);
    } finally {
        dbPermits.release();
    }
}
~~~

Whether the database query returns normally or throws an exception, `finally` releases the permit. If `acquire()` is interrupted before obtaining a permit, control never enters the `try` block, avoiding erroneous releases.

### 3.2. Why releasing too early is wrong

~~~java
dbPermits.acquire();
boolean permitHeld = true;
try (Connection connection = dataSource.getConnection()) {
    dbPermits.release(); // Wrong: connection is still in use
    permitHeld = false;
    return executeQuery(connection);
} finally {
    if (permitHeld) {
        dbPermits.release();
    }
}
~~~

A permit must represent the duration the resource is actually occupied. Releasing right after obtaining a connection lets another operation enter while the prior connection/query is still running. Concurrency limits then no longer reflect real capacity.

If the semaphore protects connection usage, release after the connection is returned to the pool. If it protects only the connection acquisition phase, name and scope the semaphore explicitly so it is not confused with an in-flight query limit.

### 3.3. Never release if not acquired

Buggy pattern:

~~~java
try {
    semaphore.acquire();
    doWork();
} finally {
    semaphore.release();
}
~~~

If `acquire()` throws `InterruptedException`, `finally` still runs and releases an unacquired permit. Available permits can exceed initial capacity.

The right pattern puts `acquire` before `try/finally` or tracks a flag indicating successful acquisition:

~~~java
boolean acquired = false;
try {
    semaphore.acquire();
    acquired = true;
    doWork();
} finally {
    if (acquired) {
        semaphore.release();
    }
}
~~~

The first pattern is cleaner and easier to audit when `acquire` is a single step. The `acquired` flag helps when acquisition logic is complex or happens across multiple branches.

### 3.4. Permit handles to reduce release bugs

Permits can be wrapped in an `AutoCloseable` handle:

~~~java
final class Permit implements AutoCloseable {
    private final Semaphore semaphore;
    private boolean closed;

    private Permit(Semaphore semaphore) {
        this.semaphore = semaphore;
    }

    static Permit acquire(Semaphore semaphore) throws InterruptedException {
        semaphore.acquire();
        return new Permit(semaphore);
    }

    @Override
    public void close() {
        if (!closed) {
            closed = true;
            semaphore.release();
        }
    }
}
~~~

Usage:

~~~java
try (Permit ignored = Permit.acquire(dbPermits)) {
    return database.query(request);
}
~~~

This illustrative example must be extended if handles can be closed from multiple threads; close state should then be synchronized or backed by `AtomicBoolean`. Do not share a single `Permit` handle across multiple owners without clear semantics.

## 4. Choosing `acquire()` vs. `tryAcquire()`

`Semaphore` offers several ways to acquire permits. Choose an API based on wait policy and request deadlines.

| API | Behavior | When appropriate |
|---|---|---|
| `acquire()` | Waits indefinitely until permit available or interrupted | Background tasks that can wait with clear lifecycles |
| `acquireUninterruptibly()` | Waits ignoring interrupts during wait | Only when these exact semantics are truly required |
| `tryAcquire()` | Returns `true`/`false` immediately | Fail-fast admission |
| `tryAcquire(timeout, unit)` | Waits up to specified duration | Requests with deadlines or timeouts |
| `release()` | Returns one permit | After finishing resource usage |

### 4.1. Fail-fast with `tryAcquire()`

~~~java
if (!dbPermits.tryAcquire()) {
    throw new ServiceOverloadedException("Database concurrency limit reached");
}
try {
    return database.query(request);
} finally {
    dbPermits.release();
}
~~~

Fail-fast fits when requests cannot wait and still meet SLOs, or when dependencies must be protected from backlog. The API layer can return an overload status such as HTTP 429 or 503 depending on service semantics.

### 4.2. Bounded waiting

~~~java
boolean acquired = dbPermits.tryAcquire(150, TimeUnit.MILLISECONDS);
if (!acquired) {
    throw new ServiceOverloadedException("Timed out waiting for database permit");
}

try {
    return database.query(request);
} finally {
    dbPermits.release();
}
~~~

The 150 ms timeout is illustrative. Pick wait durations based on remaining request deadline, latency SLO, and expected resource usage duration. Never set queue waits longer than remaining time to process the request.

### 4.3. Fairness

~~~java
Semaphore fairDbPermits = new Semaphore(20, true);
Semaphore throughputDbPermits = new Semaphore(20, false);
~~~

A fair semaphore attempts to grant permits in FIFO order to waiting threads at its internal contention point. Fairness can reduce starvation, though it may lower throughput due to coordination overhead and restricted barging.

Non-fair semaphores usually achieve higher throughput, though long-waiting threads may repeatedly be bypassed by newly arriving threads.

Note: zero-argument `tryAcquire()` ignores the fairness policy and can acquire a permit even when other threads are waiting. If waiting must obey fairness, use `tryAcquire(timeout, unit)` with an appropriate timeout or `acquire()`.

### 4.4. Interruption while waiting for a permit

`acquire()` and `tryAcquire(timeout, unit)` can throw `InterruptedException`. When a request is cancelled or the service shuts down, propagate interruption properly:

~~~java
try {
    dbPermits.acquire();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new RequestCancelledException(e);
}
~~~

If the method can declare `throws InterruptedException`, prefer propagating it to the lifecycle-managing layer. If wrapping into a business exception, preserve interrupt status when needed so upper layers detect cancellation.

Do not use `acquireUninterruptibly()` as a shortcut to avoid handling interruption. It can leave cancelled tasks waiting for resources.

## 5. Permits Must Protect the Right Resource

Each semaphore should have a name, capacity, and lifecycle matching its protected resource. Do not put one shared semaphore in front of all requests if only one dependency is overloaded; that blocks unrelated work.

### 5.1. Database query concurrency

A semaphore can limit executing queries or concurrent operations accessing a database. When a connection pool already caps connections, an extra semaphore is only needed if you want a lower limit than pool capacity or want to isolate a specific query group.

Avoid configuring a semaphore larger than the connection pool and letting extra workers hold permits while waiting for connections. At that point, the semaphore stops protecting database query capacity and merely creates another wait queue.

### 5.2. Remote HTTP APIs

Permits can bound in-flight HTTP calls to a dependency:

~~~java
private final Semaphore partnerPermits = new Semaphore(40);

Response callPartner(Request request) throws IOException, InterruptedException {
    if (!partnerPermits.tryAcquire(100, TimeUnit.MILLISECONDS)) {
        throw new PartnerOverloadedException();
    }
    try {
        return httpClient.send(request);
    } finally {
        partnerPermits.release();
    }
}
~~~

An HTTP client connection pool and semaphore can coexist, provided capacities are compatible. The semaphore bounds in-flight calls; the connection pool bounds allocated connections. If HTTP/2 multiplexing is used, connection counts need not equal concurrent request counts.

### 5.3. Native operations

Native calls can pin carrier or native threads while executing. A semaphore placed in front of native calls caps concurrent operations and protects the library:

~~~java
private final Semaphore nativePermits = new Semaphore(8);

int readDevice(byte[] target) throws InterruptedException {
    nativePermits.acquire();
    try {
        return nativeDevice.read(target);
    } finally {
        nativePermits.release();
    }
}
~~~

Release permits only after the native call actually finishes or the library confirms the operation no longer uses the resource. A caller timeout does not prove a native call has stopped.

### 5.4. CPU-bound work

CPU-bound tasks must be bounded according to core counts and actual CPU quotas. A semaphore can bound concurrent CPU-bound tasks, though a fixed-worker executor often already provides a natural concurrency limit.

Do not use a large semaphore to let thousands of platform threads run CPU-bound tasks concurrently. That increases context switching and contention without adding CPU cycles.

In containers, available CPU may be capped by cgroup quota/cpuset; do not rely solely on host physical core counts.

### 5.5. Buffers and off-heap memory

If a buffer pool manages N fixed-size buffers, a permit can represent a borrowed buffer:

~~~java
Semaphore bufferPermits = new Semaphore(64);

BufferLease borrowBuffer() throws InterruptedException {
    bufferPermits.acquire();
    try {
        ByteBuffer buffer = bufferPool.borrow();
        return new BufferLease(buffer, bufferPermits, bufferPool);
    } catch (RuntimeException | Error e) {
        bufferPermits.release();
        throw e;
    }
}
~~~

`BufferLease.close()` must return the buffer to the pool and release the permit exactly once, even if returning the buffer throws an exception. In real systems, encapsulate this in a safe ownership handle so callers cannot release permits while forgetting to return buffers or vice versa.

For variable-sized buffers, one permit per buffer does not bound byte count accurately. Weighted permits or byte budgets can cap total borrowed bytes. Standard `Semaphore` takes integer permit counts; `acquire(n)` requests n permits atomically, whereas calling `acquire()` individually in a loop can hold partial permits while waiting for the rest. When multiple permits are needed, determine the count up front, use `acquire(n)` when appropriate, and return the full acquired count within the same lifecycle.

## 6. Placing Permits at the Right Resource Boundary

Where `acquire` is placed determines what is bounded. Acquiring too early keeps permits held during unrelated work; acquiring too late allows dependencies to be invoked before capacity is protected.

Example request steps:

1. Parse and validate request.
2. Acquire database permit.
3. Borrow connection.
4. Run query.
5. Return connection.
6. Release database permit.
7. Serialize response.

If the semaphore limits query concurrency, acquire right before borrowing the connection/running the query and release after returning the connection. Do not hold the permit while serializing the response if that step does not use the database.

### 6.1. Permits tied to resource leases

A permit should generally wrap a resource lease:

- Acquire permit.
- Borrow resource from pool.
- Use resource.
- Return resource to pool.
- Release permit.

If the pool itself manages capacity and wait queues, an extra semaphore may be redundant. Avoid two admission layers with separate timeouts without clear justification, as they create queueing delays that are hard to analyze.

### 6.2. Nested permits and acquisition order

A request may need both a database permit and a remote API permit. If tasks hold permit A while waiting for permit B, concurrent tasks can deadlock or reduce effective capacity.

Example:

- Task 1 holds a DB permit and waits for an HTTP permit.
- Task 2 holds an HTTP permit and waits for a DB permit.
- Neither permit pool has free slots left.

Ways to reduce risk:

- Avoid holding resource A's permit while waiting on resource B if steps can be separated.
- Define a uniform acquisition order across all code paths.
- Use timeouts and cancellation to escape indefinite waits.
- Avoid partially acquiring multiple permits and waiting for the rest.
- Track permit hold duration and waiting operations per resource.

### 6.3. Do not hold permits across retry/backoff

If a remote call fails and needs a retry after 500 ms, release the permit before sleeping/backing off. Holding permits during retry waits reduces dependency capacity even though no request is actively executing.

Each retry attempt should acquire a fresh permit, respecting rate limits and the overall request deadline.

## 7. Concurrency Budgets and Little's Law

Little's Law relates the average work in a system to arrival rate and residence time:

**L = λ × W**

Where:

- L: average concurrent operations in the system.
- λ: average throughput (operations/second).
- W: average time in the system (seconds).

For example, if a database processes 400 queries/second on average and average query duration is 50 ms:

400 × 0.05 = **20 concurrently running queries on average**.

Setting exactly 20 permits leaves no headroom for bursts or query-time variance. Capacity must be validated with load tests and database metrics; Little's Law provides a starting estimate, not a formula for the final limit.

### 7.1. Per-replica capacity

An in-JVM semaphore normally bounds only that single process. With 4 replicas each allowing 20 concurrent queries, theoretical service concurrency can reach:

4 × 20 = **80 concurrent queries**.

If the database only allocates 60 slots to this service, each replica needs a lower limit or a cluster-wide distributed quota. When autoscaling adds replicas, total permits scale up unless budgets are recalculated.

### 7.2. Reserve capacity for system overhead

Databases also handle other workloads, migrations, monitoring, and admin traffic. Never allocate the entire connection budget to one service.

For instance, if a database handles 100 active connections and 20 slots must be reserved for other workloads, the service budget is at most 80. With 4 replicas, each can start at 20 permits and then be tuned based on traffic skew and connection pools.

Account for:

- Maximum replicas during autoscaling.
- Connection pool size per replica.
- Background jobs and scheduled tasks.
- Retry traffic.
- Rolling deployments when old and new replicas run together.
- Traffic skew across replicas.

### 7.3. Per-tenant limits and bulkheads

A service-wide semaphore protects total capacity, yet one heavy tenant can still consume all permits. Combine:

- A global semaphore for total capacity.
- Per-tenant semaphores or quotas for tenant fairness.
- Per-tenant rate limits to cap arrival rates.
- Separate bulkheads per dependency or workload class.

When combining global and tenant permits, define acquisition order and release the first permit if acquiring the second fails. Do not let a tenant permit stay held while waiting long for a global permit if doing so harms fairness.

## 8. Queues, Timeouts, and Backpressure

A semaphore limits operations holding permits, not the number of waiting threads. The system must decide which tasks may wait and for how long.

### 8.1. Admission before building backlog

If a service receives requests faster than dependency capacity, parking all requests on virtual threads still retains:

- Request objects and payloads.
- Contexts, traces, and authentication state.
- Deadlines and callbacks.
- Previously allocated buffers or resources.

Check admission early before building large object graphs or claiming other resources. When unable to wait, return a controlled overload error.

### 8.2. Timeouts bound by total deadline

A request may have an 800 ms overall deadline. If 300 ms were already spent parsing/authenticating, only 500 ms remain for permit wait, database query, and response.

Do not assign a separate 500 ms permit timeout followed by an 800 ms query timeout. Propagate the deadline and compute remaining time with a monotonic clock:

~~~java
long deadline = System.nanoTime() + TimeUnit.MILLISECONDS.toNanos(800);

long remaining = deadline - System.nanoTime();
if (remaining <= 0 ||
        !dbPermits.tryAcquire(remaining, TimeUnit.NANOSECONDS)) {
    throw new ServiceOverloadedException();
}

try {
    long queryBudget = deadline - System.nanoTime();
    if (queryBudget <= 0) {
        throw new TimeoutException("Request deadline exceeded");
    }
    return database.query(request, queryBudget);
} finally {
    dbPermits.release();
}
~~~

This example assumes the database API accepts a remaining-time timeout. In real systems, convert remaining time into the unit and timeout supported by the driver, and verify queries actually cancel on timeout.

### 8.3. Backpressure and rejection

When a permit cannot be acquired within the allowed time, options include:

- Returning an overload error so callers retry with backoff.
- Enqueueing tasks into a bounded queue if work can wait.
- Throttling producers via backpressure.
- Load shedding low-priority workloads.
- Serving a degraded response if business logic permits.

Never retry immediately in a tight loop when permits are unavailable. Retry storms overload dependencies further.

### 8.4. Virtual threads do not eliminate waiting memory cost

Virtual threads can park on semaphore waits without pinning carrier threads on unmount-friendly paths. Still, each virtual thread retains stack chunks, request contexts, and object graphs. Hundreds of thousands of virtual threads waiting on permits can inflate heap usage and hurt latency.

Pair virtual threads with admission limits, bounded queues, or caps on in-flight requests. Cheap virtual thread creation does not mean accepting unbounded requests.

## 9. Handling Cancellation and Timeouts Properly

If a task is cancelled while waiting for a permit:

- `acquire()` or `tryAcquire(timeout)` can throw `InterruptedException`.
- If acquisition did not succeed, the task must not release a permit.
- If acquisition succeeded, it must release once the resource is no longer in use.

If a task is cancelled while using a resource, interruption does not necessarily halt native calls or JDBC operations. Confirm the operation has terminated before releasing the permit and resource.

### 9.1. Cancellation before acquire

~~~java
boolean acquired = false;
try {
    dbPermits.acquire();
    acquired = true;
    return database.query(request);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new RequestCancelledException(e);
} finally {
    if (acquired) {
        dbPermits.release();
    }
}
~~~

If interrupted during `acquire`, `acquired` remains `false` and no release occurs. If the task obtained the permit, `finally` returns it after the query completes or throws.

### 9.2. Caller timeout does not mean operation stopped

If a caller times out waiting on a `Future` for a database/native operation, that operation may still be running on another worker. Do not release the permit on the caller solely because the caller timed out; the permit belongs to the actual operation and must be released by resource-owning code when the operation completes.

Design handles/leases so completion callbacks, worker `finally` blocks, or completion stages release permits at the right moment. Prevent both caller and worker from releasing the same permit.

## 10. Fairness, Starvation, and Throughput

Fair semaphores try to grant permits in arrival order, reducing the chance of newly arriving threads continually bypassing older waiters. However, fairness can lower throughput due to stricter coordination.

### 10.1. When is fairness needed?

Fairness can fit when:

- Tenants or request classes require fair service opportunity.
- Long-waiting tasks must not be starved.
- Workloads experience bursts from multiple producers requiring near-FIFO wait ordering.

Non-fair can fit when:

- Throughput is prioritized and wait times are bounded by timeouts.
- Separate admission control or per-group quotas already exist.
- Workloads are short and starvation is not an observed issue.

### 10.2. Fair semaphores do not guarantee end-to-end fairness

`Semaphore` arbitrates only at the `acquire` point. Once acquired, operations can hold resources for widely varying durations. Semaphore fairness does not guarantee:

- Equal throughput per tenant.
- Equal latency per request.
- Downstream schedulers or databases are also FIFO.
- Long operations do not hold permits longer than short ones.

If per-tenant or priority fairness is needed, implement quotas and scheduling policies at the admission/queue layer.

## 11. Multiple Permit Types and Deadlock Avoidance

When operations require multiple resources simultaneously, acquisition ordering and ownership must be clear.

For example, image processing requires a CPU permit, a buffer permit, and a native codec permit. Holding a CPU permit while waiting on a buffer can waste CPU slots.

Principles:

1. Acquire permits close to when the resource is actually needed.
2. Release permits immediately after finishing with the corresponding resource.
3. Avoid holding permit A while waiting for permit B if the pipeline can be split.
4. If multiple permits must be held, enforce a consistent global order.
5. Set timeouts or cancellation on every wait step.
6. If a later acquisition fails, immediately release all previously acquired permits.

### 11.1. Rollback pattern when acquiring multiple permits

~~~java
boolean cpuAcquired = false;
boolean bufferAcquired = false;
try {
    cpuPermits.acquire();
    cpuAcquired = true;

    bufferPermits.acquire();
    bufferAcquired = true;

    processImage();
} finally {
    if (bufferAcquired) {
        bufferPermits.release();
    }
    if (cpuAcquired) {
        cpuPermits.release();
    }
}
~~~

This example releases permits in reverse acquisition order. However, if `processImage()` only needs CPU in one stage and buffers in another, split the pipeline rather than holding both permits longer than necessary.

## 12. Adjusting Capacity and Handling Load Changes

A standard `Semaphore` takes an initial permit count and has no atomic resize-capacity API. You can release extra permits, but shrinking capacity is harder because permits currently held by active operations cannot be revoked.

### 12.1. Do not use `drainPermits` for arbitrary resizing

`drainPermits()` claims all currently available permits. It does not reclaim permits held by running operations. Using it as a simple resize mechanism can create confusing state and violate capacity invariants.

When dynamic limits are needed:

- Use a controller managing admission and capacity in a dedicated abstraction.
- Reduce new permit grants while active operations finish naturally.
- Recalculate per-replica/per-tenant capacity on autoscaling events.
- Record current capacity, in-flight counts, and state transition timestamps.

### 12.2. Do not raise permits to fix long queues if dependencies are saturated

If database CPU or lock waits are already high, adding permits sends even more work to the database and worsens latency. Before raising concurrency, identify the bottleneck:

- DB CPU, connection waits, lock contention, or I/O.
- Remote API rate limits or latency.
- CPU quotas and runnable queues.
- Native call duration.
- Buffer pool waits and memory pressure.

Tune permits based on measured capacity and SLOs, not queue depth alone.

## 13. Observability and Alerting

Semaphores need metrics at both waiting points and resource usage points.

### 13.1. Recommended metrics

| Metric | Meaning |
|---|---|
| Configured permits | Configured capacity |
| Available permits | Permits available at measurement time |
| In-flight operations | Operations currently holding permits |
| Acquire wait duration | Time spent waiting for permits |
| Acquire timeout count | Failed acquisitions due to deadline |
| Rejection count | Operations rejected due to overload |
| Resource utilization | Actual dependency utilization |
| Hold duration | Time operations hold permits |
| Queue depth | Tasks waiting in dedicated queues |
| Cancellation/interruption | Operations cancelled while waiting or running |

For fixed-permit semaphores, in-flight count can be derived from configured minus available permits unless erroneous releases or unexpected drain/resize calls occurred. Still measure actual active operations to detect permit leaks and double releases.

`availablePermits()` is a point-in-time snapshot that can change immediately afterward as other threads acquire/release. Use it for metrics/diagnostics, never as a pre-check to decide an operation can definitely enter; call `tryAcquire()` or `acquire()` for synchronized admission.

### 13.2. Signals of a permit leak

- Available permits steadily decrease and do not recover after workload ends.
- Active in-flight count is lower than inferred held permits.
- Acquire wait rises even when the dependency is idle.
- Task errors or cancellations occur on paths lacking `finally` releases.
- Resource leases remain unclosed.

### 13.3. Signals of under- or over-provisioned capacity

Capacity set too low increases acquire waits and rejections while dependencies still have spare capacity. Capacity set too high causes dependency saturation, connection waits, lock contention, and rising p99 latency.

Correlate semaphore metrics with downstream metrics. High semaphore wait alongside low DB utilization can indicate an overly tight limit or permits held too long in non-DB code.

### 13.4. Controlled logging

Do not log every acquire/release at INFO level under high load. Use metric histograms, sampling, and log on:

- Acquire timeouts or rejections.
- Permit hold times exceeding thresholds.
- Available permits near zero for prolonged periods.
- Shutdown with operations still holding permits.

Include resource name, operation type, tenant, or request correlation ID as appropriate; avoid logging payloads or sensitive data.

## 14. Integration Example: Bounding Database Queries

The example below bounds concurrent queries, waits up to 100 ms for a permit, and releases the permit after the connection returns to the pool:

~~~java
public final class BoundedRepository {
    private final Semaphore queryPermits = new Semaphore(24, true);
    private final DataSource dataSource;

    public BoundedRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<Row> findRows(String key)
            throws SQLException, InterruptedException {
        if (!queryPermits.tryAcquire(100, TimeUnit.MILLISECONDS)) {
            throw new SQLTransientException("Database admission limit reached");
        }

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(
                             "select id, value from records where key = ?")) {
            statement.setString(1, key);
            try (ResultSet resultSet = statement.executeQuery()) {
                return mapRows(resultSet);
            }
        } finally {
            queryPermits.release();
        }
    }
}
~~~

In this example:

- 24 is an illustrative concurrency budget that must be measured and sized for the database.
- 100 ms is an illustrative admission wait that must fit within the request deadline.
- Connections and statements are closed via `try-with-resources`.
- The permit is released after the connection closes/returns to the pool.
- Fairness is enabled to reduce barging among waiting threads.

If `getConnection()` itself can wait long, the connection pool may already have its own queue. Set connection acquisition timeouts and consider dropping the semaphore if the pool already serves as the right admission boundary. If both semaphore and pool waits remain, their combined wait must fit within the shared deadline.

## 15. Common Mistakes

- **Using one semaphore for every dependency:** capacities differ and one slow dependency can stall the entire service.
- **Confusing concurrency limit with rate limit:** semaphores do not cap requests started per second.
- **Leaving waiters unbounded:** large numbers of threads/virtual threads still retain memory while waiting on permits.
- **Releasing before the resource is returned:** new operations enter early while old resources are still busy.
- **Releasing when `acquire` is interrupted:** permit count grows beyond capacity.
- **Double release:** `Semaphore` does not track ownership like `Lock`.
- **Missing release on exception paths:** permit leaks gradually shrink capacity.
- **Holding permits during backoff/retry:** shrinks capacity while the operation is idle.
- **Holding a permit while waiting for another resource:** risks deadlock or lowers utilization.
- **Configuring permits larger than downstream pools:** adds a second queue and obscures wait behavior.
- **Raising permits when dependencies are saturated:** extra concurrency degrades latency further.
- **Assuming virtual threads need no admission control:** they still hold heap state and can flood dependencies.
- **Enabling fairness without understanding `tryAcquire()`:** untimed `tryAcquire` can barge past fair queues.
- **Using `drainPermits` for arbitrary resizing:** can break capacity invariants.
- **Treating caller timeout as operation completion:** resources may still be in use by worker/native calls.

## 16. Concurrency Budget Design Process

**1. Identify the resource.** Specify the database, remote API, CPU, native operation, buffer, socket, or file requiring protection.

**2. Define the permit unit.** Clarify whether one permit represents one connection, query, buffer, native operation, or byte unit.

**3. Measure capacity.** Use downstream metrics, pool sizes, CPU quotas, memory budgets, and SLOs to choose an initial limit.

**4. Calculate workload.** Estimate average concurrency as throughput × resource hold duration; validate against bursts and tail latency.

**5. Account for replicas.** Multiply per-instance limits by maximum replicas, including rollouts and background workers.

**6. Choose an admission policy.** Decide between unbounded wait, timed wait, fail-fast, or bounded queue; prioritize request deadlines.

**7. Place acquire/release accurately.** Acquire right before using the resource, and release after the resource returns or the operation truly ends.

**8. Design cancellation.** Handle interrupts, timeouts, and native cancellation; never release permits while operations still use resources.

**9. Coordinate multiple permits.** Enforce consistent acquisition orders, avoid unnecessary permit holds, and avoid nested multi-resource waits.

**10. Measure and tune.** Monitor permit wait, hold duration, downstream utilization, queues, rejections, and p95/p99; adjust incrementally.

## 17. Operational Checklist

- [ ] Each semaphore has an explicit resource name, capacity, and owner.
- [ ] Permits represent an explainable unit of capacity.
- [ ] Acquire happens immediately before resource usage begins.
- [ ] Release happens only after the resource is actually returned.
- [ ] Every error/cancellation path releases permits exactly once.
- [ ] `InterruptedException` is handled and interrupt status preserved when needed.
- [ ] Acquire timeouts fit within the overall request deadline.
- [ ] Queue/waiter counts are bounded or have clear admission policies.
- [ ] Concurrency limits are distinguished from rate limits.
- [ ] Permit capacity aligns with connection pools and downstream capacity.
- [ ] Total permits are accounted for across maximum replicas and during rollouts.
- [ ] Fairness and starvation have been evaluated.
- [ ] Nested permits, acquisition ordering, and rollback have been checked.
- [ ] Available permits, in-flight counts, wait/hold durations, and rejections are measured.
- [ ] Load, bursts, timeouts, cancellation, and shutdown have been tested.

A permit is the capacity unit of a specific resource. Semaphores help bound concurrent operations using a resource, while the application must properly manage acquire/release lifecycles, deadlines, cancellation, and queueing. Sizing capacity to workload, accounting for total limits across replicas, and monitoring both semaphores and dependencies keeps concurrency controlled while preserving task progress.
