# Bounding Wait Times for Queues, Locks, Permits, and Connections

## Why must every wait be bounded?

A request may have to wait for several kinds of capacity before doing actual work: waiting for a task queue slot, waiting for a lock, waiting for a semaphore permit, or waiting for a connection from a pool. Every wait holds a request context, thread, or partial resource. Without bounds, backlogs grow, threads stay pinned, and stale requests keep consuming capacity long after the caller gave up.

Setting separate timeouts for each step is necessary, yet insufficient. If a request waits 2 seconds in a queue, 2 seconds on a lock, 2 seconds for a permit, and 2 seconds for a connection, total waiting time can already reach 8 seconds. A request with a 3-second deadline cannot grant itself another 3 seconds at every step.

A sound design has two layers:

- **Per-phase timeout**: the maximum time allowed for a single acquisition or specific operation.
- **Overall deadline**: the remaining time allowed for the entire request; all phases draw from one shrinking budget.

Every wait must end with one clear outcome: acquired the resource, timed out, was interrupted/cancelled, or failed with an error. Slots, permits, or connections must never remain held after the request deadline has expired.

## 1. Timeouts, deadlines, and remaining budget

### 1.1. A timeout is the duration of a single operation

A timeout is typically passed to an API such as queue `poll`, lock `tryLock`, semaphore `tryAcquire`, or pool `acquire`. It answers the question: how long is this operation allowed to wait at most?

| Phase | Example timeout | What is bounded |
|---|---:|---|
| Queue admission | 100 ms | Time waiting for a queue slot |
| Lock acquisition | 50 ms | Time waiting to acquire a lock |
| Permit acquisition | 200 ms | Time waiting for semaphore capacity |
| Connection acquisition | 500 ms | Time waiting for a connection from the pool |
| Query execution | 1 s | Statement execution time per driver |

These values are examples only. They must be chosen from the service's latency budget and SLO.

### 1.2. A deadline is the point when the request must end

A deadline describes the overall limit. Suppose a request has a 2-second total budget. After 300 ms waiting in a queue, 100 ms waiting for a permit, and 400 ms acquiring a connection, only about 1.2 seconds remain for querying, processing, and responding.

Remaining budget equals the deadline minus the current time, clamped at zero. Each phase receives the current remaining budget, never the original full timeout.

### 1.3. Use a monotonic clock to measure time

Within a single process, measure elapsed time with `System.nanoTime()`, not `System.currentTimeMillis()`, to compute deadlines. Wall clocks can jump due to NTP synchronization, manual clock adjustments, or timezone changes; monotonic clocks are designed for measuring intervals.

Never store a `nanoTime` value as a timestamp to send to another process. A `nanoTime` value is only meaningful within the clock domain of the current process. When propagating deadlines over the network, transmit remaining duration or a wall-clock deadline with an explicit clock-skew policy; the receiving side must convert it into a local monotonic deadline.

### 1.4. Deadline object in Java

The following example tracks start time and timeout duration, then calculates remaining budget whenever queried:

    import java.time.Duration;

    final class Deadline {
        private final long startedAtNanos;
        private final long timeoutNanos;

        private Deadline(long startedAtNanos, long timeoutNanos) {
            this.startedAtNanos = startedAtNanos;
            this.timeoutNanos = timeoutNanos;
        }

        static Deadline after(Duration timeout) {
            if (timeout.isNegative()) {
                throw new IllegalArgumentException("timeout must be non-negative");
            }
            long nanos;
            try {
                nanos = timeout.toNanos();
            } catch (ArithmeticException overflow) {
                nanos = Long.MAX_VALUE;
            }
            return new Deadline(System.nanoTime(), nanos);
        }

        long remainingNanos() {
            long elapsed = System.nanoTime() - startedAtNanos;
            if (elapsed >= timeoutNanos) {
                return 0;
            }
            return timeoutNanos - elapsed;
        }

        boolean isExpired() {
            return remainingNanos() == 0;
        }
    }

This deadline is an example scoped to a single process and a single request. A zero timeout means no waiting is permitted; negative `Duration` values are rejected. For extremely large timeouts, conversion to nanoseconds saturates to avoid overflow.

### 1.5. Never reset deadlines at each layer

Do not construct a fresh deadline from the original timeout in each service or retry iteration. Doing so grants a new budget and degrades an overall deadline into isolated timeouts. Create the deadline at the ingress boundary and propagate the same deadline or remaining budget into inner layers.

## 2. Allocating budgets across phases

Suppose a request has a 2,000 ms deadline:

| Phase | Time spent | Remaining after phase |
|---|---:|---:|
| Receive and validate request | 100 ms | 1,900 ms |
| Queue wait | 150 ms | 1,750 ms |
| Lock wait | 50 ms | 1,700 ms |
| Permit wait | 200 ms | 1,500 ms |
| Connection wait | 300 ms | 1,200 ms |
| Query and processing | 900 ms | 300 ms |
| Serialize and return response | up to 300 ms | 0 ms |

This is an illustrative allocation, not fixed timeouts to configure in every service. When an earlier phase consumes more time, subsequent phases automatically receive less.

### 2.1. Phase timeouts and overall deadlines coexist

A phase may have its own cap smaller than the overall deadline. The effective phase budget is the smaller of the phase timeout and the remaining deadline.

For example, suppose lock wait has a 50 ms cap. If the request has 1 second remaining, the lock still waits at most 50 ms. If the request has only 10 ms remaining, the lock waits at most 10 ms.

### 2.2. Reserve time for cleanup and responses

Never spend the entire deadline on acquisition or retries. A request needs time to roll back, close streams, release permits, record status, and send an error response. You can reserve a small cleanup margin or stop starting new work once remaining budget falls below the required threshold.

Cleanup must have its own bound if it can block. Never hold connections or locks while attempting to send an error response to the client.

## 3. Bounding queue wait times

### 3.1. Queue admission and queue wait are distinct

Queue admission is waiting for a slot to submit work. Queue wait is the time a task has been accepted but has not yet started on a worker. Both can delay a request.

A bounded queue caps the number of queued tasks, but does not automatically impose a deadline on tasks. A task can sit in the queue until a worker is free even after the caller has timed out. Tasks should carry a deadline and inspect it before starting work.

### 3.2. Timed offer and poll

`BlockingQueue` supports `offer(item, timeout, unit)` to wait for a slot and `poll(timeout, unit)` to wait for an item:

    boolean accepted = queue.offer(task, waitNanos, TimeUnit.NANOSECONDS);
    if (!accepted) {
        throw new RejectedExecutionException("Queue admission timed out");
    }

    Task next = queue.poll(waitNanos, TimeUnit.NANOSECONDS);
    if (next == null) {
        // Timed out waiting or queue is still empty.
    }

On the request path, `waitNanos` must be the smaller of the queue phase cap and `deadline.remainingNanos()`. If waiting is disallowed, use non-blocking `offer`/`poll`.

Before enqueuing a new task, verify the overall deadline is still valid. If the request deadline has already expired, reject immediately even if the queue has space; never create work whose useful lifetime has already ended.

### 3.3. Never use unbounded queues to avoid timeouts

Unbounded queues merely convert overload into memory growth. When producers outpace consumers, pending tasks and payloads grow continuously. Use bounded queues, short admission timeouts, or early rejection. Rejected tasks should be reflected in metrics and clear overload responses.

### 3.4. Tasks expiring while waiting in the queue

When a worker picks up a task, check its deadline before acquiring more resources:

    void runTask(Task task) {
        if (task.deadline().isExpired()) {
            task.completeAsTimedOut();
            return;
        }
        execute(task);
    }

If the task has expired, skip it instead of performing useless work. If a task was cancelled while still in the queue, you can remove it by task identity or let the worker discard it upon dequeue; choose based on queue implementation and removal cost.

### 3.5. Executor queues do not offer timed submit by default

`Executor.execute()` normally does not let callers pass a timeout to wait for a queue slot. With `ThreadPoolExecutor`, use a bounded queue and a rejection policy; if timed admission is needed, build an admission gate/semaphore or a dedicated queue with timed `offer`. Never block event-loop threads waiting for a queue.

`CallerRunsPolicy` can provide backpressure in some synchronous applications, but can execute heavy work directly on request/event-loop threads and stall the entire calling layer. Choose a rejection policy suited to the thread type and latency budget.

## 4. Bounding lock wait times

### 4.1. lock() can wait indefinitely

`ReentrantLock.lock()` waits until the lock is acquired or interrupted depending on lock semantics; it takes no timeout. When a request has a deadline, use `tryLock(timeout, unit)` with the remaining budget.

    long remaining = deadline.remainingNanos();
    if (remaining <= 0) {
        throw new TimeoutException("Request deadline expired before lock acquisition");
    }
    boolean acquired = lock.tryLock(remaining, TimeUnit.NANOSECONDS);

    if (!acquired) {
        throw new TimeoutException("Timed out waiting for lock");
    }

    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }

A lock may only be unlocked by the thread that owns it. Never unlock if acquisition failed.

### 4.2. Handle interrupts properly

`tryLock(timeout, unit)` can throw `InterruptedException`. If the method can propagate the exception to the caller, preserve interrupt semantics. If translating to another exception, restore the interrupt flag before throwing:

    try {
        return lock.tryLock(timeoutNanos, TimeUnit.NANOSECONDS);
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw new CancellationException("Interrupted while waiting for lock");
    }

Never catch `InterruptedException` and ignore it. Doing so prevents shutdown/cancellation from stopping threads cleanly.

### 4.3. Lock timeouts do not solve deadlocks

Timeouts prevent threads from waiting forever, but do not eliminate deadlocks or lock-order inversions. Whenever multiple locks must be acquired, all code paths should follow a consistent acquisition order. Avoid holding locks while waiting on networks, queues, permits, or connection pools.

### 4.4. Never hold locks across I/O

A thread holding a lock while calling a database or HTTP endpoint forces unrelated threads to wait even if the database has nothing to do with the protected shared state. Hold locks only around brief state updates; copy out necessary data and perform I/O after unlocking.

## 5. Bounding semaphore permit wait times

Semaphores are commonly used to limit concurrency or units of a resource. `acquire()` can wait indefinitely; `tryAcquire(timeout, unit)` enforces a bounded wait.

    int permits = 3;
    long remaining = deadline.remainingNanos();
    if (remaining <= 0) {
        throw new TimeoutException("Request deadline expired before permit acquisition");
    }
    boolean acquired = semaphore.tryAcquire(permits, remaining, TimeUnit.NANOSECONDS);

    if (!acquired) {
        throw new TimeoutException("Permit budget exhausted");
    }

    try {
        callDownstream();
    } finally {
        semaphore.release(permits);
    }

### 5.1. Acquisition and release must balance

If `acquire` succeeds, release the exact same number of permits in `finally`. If `acquire` fails, never release. Over-releasing pushes semaphore capacity above its designed limit; forgetting to release gradually shrinks capacity to zero.

When permits represent real resources, a lease wrapper can guarantee release-once semantics. Never allow two callback branches to release the same reservation.

### 5.2. Weighted permits

If operations consume varying amounts of resources, you can request multiple permits by weight—for example, 4 permits for a large upload and 1 permit for a small upload. Cap permit requests below total capacity and avoid starving large requests while small requests continuously grab permits.

Fair semaphores can reduce starvation at the cost of throughput in some workloads. Fairness does not replace deadlines; requests still require timeouts.

### 5.3. Avoid holding permits while waiting for other resources

If you acquire a permit and then wait for a connection, the permit protects downstream concurrency while sitting idle waiting on a connection. Conversely, acquiring a connection and then waiting for a permit holds a connection pool slot idle. Choose an acquisition order aligned with the protected resource and avoid nested waits; when multiple resources must be coordinated, share a deadline and roll back any prior reservations if a subsequent step fails.

## 6. Bounding connection pool wait times

### 6.1. Connection acquisition is a separate phase

`DataSource.getConnection()` in pooled applications typically blocks until a logical connection lease is available. When the pool is exhausted, new requests queue up even if the database is still running. Pool wait time must be bounded separately and counted toward the overall deadline.

| Timeout | Applied layer |
|---|---|
| Pool acquire timeout | Waiting to borrow a connection from the pool |
| Login/connect timeout | Opening a new physical connection/session |
| Query timeout | Statement SQL execution |
| Network timeout | Waiting on network/database responses per JDBC driver |
| Transaction timeout | Transaction lifetime limit |

In JDBC, `Connection.setNetworkTimeout()` accepts milliseconds; the driver dictates level of support and timeout behavior. Network timeout does not replace pool acquire timeout or query timeout.

Pool acquire timeout does not stop an already-running query; query timeout does not bound time waiting for the pool.

### 6.2. Standard JDBC has no per-call timeout on getConnection()

`DataSource.getConnection()` takes no timeout parameter. JDBC provides `DataSource.setLoginTimeout()` for DataSource/driver-level login/connect timeouts, which is not a per-call pool acquire timeout.

`DataSource.setLoginTimeout()` takes seconds. In HikariCP, `connectionTimeout` is configured in milliseconds at the pool level; this is still a pool-level acquisition bound, not a login timeout.

Pools such as HikariCP expose a pool-wide `connectionTimeout`. It bounds how long borrowers wait for a connection, but standard `getConnection()` does not accept varying remaining deadlines per request.

Therefore:

- Configure pool acquire timeout to be less than or equal to the maximum wait the service tolerates.
- Before calling `getConnection()`, verify sufficient request deadline remains.
- If strict per-request deadlines are required, use a pool/framework offering a timed acquire API or an admission adapter specifically designed and tested for that purpose.
- Never submit `getConnection()` to an executor, time out the `Future`, and abandon the blocked worker; that task can still obtain a connection after the caller gave up.

### 6.3. Do not arbitrarily wrap pools with an external semaphore

A semaphore can bound borrowers ahead of a pool, but its capacity must stay synchronized with the pool's maximum size and every connection-borrowing path. If other code bypasses the semaphore, the limit breaks. If permits remain held after connection acquisition fails or are not released on close, semaphore and pool diverge.

If using an external gate, bind a lease wrapper to the logical connection so closing the connection releases the permit exactly once. Handle connection creation errors, cancellation, close exceptions, and shutdown.

### 6.4. Query timeout after acquiring a connection

After acquiring a connection, recompute the remaining deadline before creating a statement. `Statement.setQueryTimeout(seconds)` accepts integer seconds and has driver-dependent semantics. It is a statement timeout, not a precise request-wide deadline.

If remaining budget is less than one second, second-granularity JDBC query timeouts cannot express that interval accurately. You may need driver/network timeouts or supported cancellation APIs; still enforce the overall deadline and handle cases where the driver does not stop queries on time.

### 6.5. Close connections when deadlines expire

On query timeout or request cancellation, close `ResultSet`/`Statement` and roll back the transaction where appropriate before returning the connection lease. Never return a connection to the pool while the driver is still using it for an unfinished query, unless the driver/pool contract defines a safe cancel/abort path.

## 7. Propagating deadlines across multiple services

### 7.1. Propagate remaining duration

When a request traverses multiple services, each hop needs to know the remaining time. Propagate a timeout duration header or deadline protocol field. The receiver subtracts local processing and network budgets per policy.

Never send raw `System.nanoTime()` between processes because each process has its own monotonic clock epoch. If sending a wall-clock deadline, account for clock skew and never trust callers to arbitrarily extend budgets.

### 7.2. Prevent downstream services from resetting timeouts

If service A has 700 ms remaining, it calls service B with at most 700 ms minus any reserve needed for response processing. Service B must not grant itself a fresh 2 seconds just because its local default is 2 seconds.

If a downstream service lacks deadline propagation support, set a local client timeout not exceeding the remaining budget and bound how long the client waits. Document this as best-effort if the underlying API cannot genuinely cancel work.

### 7.3. Deadlines do not replace load limits

Short deadlines shed slow requests faster, but do not stop thousands of concurrent requests from flooding queues. You still need bounded queues, semaphores, connection pool caps, rate limits, and admission control.

## 8. Retries must stay within the deadline and retry budget

A retry is a fresh execution and consumes additional time, connections, CPU, and downstream capacity. Never start a retry when remaining budget cannot cover backoff plus a meaningful attempt.

### 8.1. Never reset the deadline on each retry

Suppose a request has 1 second. The first attempt takes 400 ms and backoff takes 100 ms; the next attempt has only 500 ms left. Never grant a fresh 1 second to the second attempt.

### 8.2. Backoff with jitter

Exponential backoff increases waiting intervals across attempts:

    Backoff(n) = min(BackoffMax, Base * 2^n)

Add jitter so clients do not retry simultaneously after an outage:

    Delay(n) = random(0, Backoff(n))

Before sleeping, compare the delay against the remaining deadline. If no time remains, stop retrying. Never hold connections, locks, or permits during backoff.

### 8.3. Service-level retry budgets

Beyond per-request max attempts, a service can enforce a time-windowed retry token bucket. Retry only when tokens remain; once exhausted, return the original error or an overload response. This prevents retry storms from amplifying downstream outages.

Retry budgets should be scoped per dependency/operation with dedicated metrics. Apply a global retry cap, per-tenant caps where fairness is needed, and limits on retry concurrency.

### 8.4. Retry only appropriate failures

Retry transient failures such as connection resets or throttling only when the operation is safe to re-execute. Never retry validation errors, authorization failures, or non-recoverable business errors.

For write requests, use idempotency keys or deduplication. If a response is lost after commit, the client cannot tell whether the operation succeeded; blind retries can duplicate side effects.

## 9. Cancellation, interruption, and releasing resources

Timeouts only work if work actually stops or ceases holding resources. Throwing `TimeoutException` in the caller does not automatically stop a thread blocked in a driver or native I/O.

### 9.1. Interruption

Blocking APIs such as queue `poll`, lock `tryLock`, and semaphore `tryAcquire` can throw `InterruptedException`. Propagate interrupts upward or restore the interrupt flag when translating exceptions. Never swallow interrupts.

### 9.2. Future timeouts do not necessarily stop underlying tasks

`CompletableFuture.orTimeout()` completes the future with `TimeoutException` on expiration; it does not guarantee underlying blocking I/O or JDBC queries stop. `Future.cancel(true)` likewise only requests cancellation/interruption per implementation; the underlying library may ignore it.

Async APIs require real cancellation hooks: cancel the request, close the channel/stream, invoke `Statement.cancel()` if supported by the driver, and wait for completion/cleanup before returning resources.

### 9.3. Clean up in reverse order

When an acquisition step fails, release all previously acquired resources in reverse order. For example, if you acquired a permit and then failed to acquire a connection, release the permit in `finally`. If you acquired a lock, do not wait on queues or networks while holding the lock.

Every lease should have an owner and release-once semantics. Timeout paths, success paths, and exception paths must never double-release or skip releasing.

## 10. Multi-resource acquisition ordering and avoiding deadlocks

A request may require locks, permits, and connections. If code paths acquire them in conflicting orders, deadlock or starvation can occur:

- Path A acquires a lock, then waits for a connection.
- Path B acquires a connection, then waits for a lock.
- Each path holds one resource while waiting on the resource held by the other.

Enforce a single acquisition order—for instance, admission/queue, then permit, then connection, and finally a brief lock during state updates if semantics allow. Release in reverse order. No single ordering fits every system; map the dependency graph and avoid holding resources while waiting on others.

If a later step fails to acquire a resource before the deadline, roll back all prior reservations. Never hold onto a permit while retrying connection acquisition repeatedly.

## 11. Virtual threads do not eliminate wait budgets

Virtual threads make blocking a thread cheap in many scenarios, but they do not create more database connections, file descriptors, sockets, lock capacity, or downstream throughput.

Hundreds of thousands of virtual threads waiting on a pool still build massive pending backlogs, pin request state, and drive up latency. You must still bound active operations, queue depth, connection pools, permits, and deadlines. Never use virtual thread count as a database capacity limit.

## 12. Phase-by-phase timeout configuration

A configuration table should specify name, layer, unit, default, owner, and relationship to the deadline:

| Setting | Example | Scope |
|---|---:|---|
| Request deadline | 2,000 ms | Entire request |
| Queue admission | 100 ms | Waiting for a queue slot |
| Lock wait | 50 ms | Waiting for a lock |
| Permit wait | 200 ms | Waiting for a semaphore |
| Pool connection wait | 500 ms | Waiting for a logical connection |
| Query timeout | 1 s | Statement execution per driver |
| Cleanup reserve | 100 ms | Resource cleanup and returning response |

The example above must be tuned so phases fit within the request deadline. Because the remaining budget shrinks over time, each wait uses the lesser of its phase cap and the remaining budget.

Never reuse the same timeout variable name for login, pool acquire, query, and network timeouts. Name them by phase so operators immediately see where failures happen.

## 13. Metrics and diagnosing wait saturation

Track each wait type separately:

| Metric | What to learn |
|---|---|
| Queue depth/capacity | Current backlog and utilization |
| Queue admission wait | How long producers wait to be admitted |
| Queue wait duration | How long tasks wait for a worker |
| Queue rejected/expired tasks | Tasks rejected or expired before running |
| Lock wait duration/timeout | Which locks cause contention |
| Permit wait duration/timeout | Which resource gates are saturated |
| Pool active/idle/pending | Whether the connection pool has capacity |
| Connection acquire latency/timeout | How long requests wait for connections |
| Deadline exhausted by phase | Which phase consumes the budget |
| Interrupt/cancel count | Work stopped due to shutdown/caller cancel |
| Retry attempts/tokens consumed | Whether retries are amplifying load |

Tag metrics with stable resource/dependency names. Avoid unbounded-cardinality labels like request ID, raw SQL, or tenant ID.

### 13.1. Interpreting symptoms

| Symptom | Possible cause | Where to investigate |
|---|---|---|
| Queue depth rises and tasks expire before running | Insufficient worker capacity or slow downstream | Service time, worker count, queue bound |
| High lock wait with low CPU | Long critical section or lock convoy | Thread dumps, lock owner, I/O inside lock |
| High permit wait | Downstream concurrency cap reached | Active calls, latency, and cap |
| High pool pending, active at max | Queries/transactions holding connections too long | Hold duration, DB locks, query latency |
| Timeouts across multiple phases | Deadline too short or global overload | Phase budgets and saturation |
| Retry tokens exhausted | Dependency failing or excessive retries | Error classes, retry policy, circuit breaker |

Never just raise timeouts when timeout counts rise. When resources are saturated, larger timeouts keep backlogs alive longer and increase concurrent requests holding resources.

## 14. Testing timeouts and deadlines

Scenarios to test:

1. Full queue where `offer` times out accurately at the remaining budget.
2. Tasks expiring in the queue are not executed.
3. Lock held longer than the lock wait cap.
4. Semaphore out of permits and `tryAcquire` timing out.
5. Connection pool exhausted and acquire timing out per configuration.
6. Deadline shorter than pool timeout; request does not keep waiting indefinitely.
7. Query timeout and request deadline occurring at different points.
8. Interruption while waiting on queues, locks, and permits.
9. Cancellation while a JDBC/network operation is in flight.
10. Permit acquisition succeeds but connection acquisition fails; permit is released.
11. Retry backoff consumes remaining budget without holding resources.
12. Wall-clock shifts while monotonic deadlines remain accurate.
13. Many concurrent requests hit deadlines; queues and pending counts drain cleanly.
14. Virtual threads waiting on a pool; connection caps remain respected.

Measure real durations with tolerances appropriate to OS/scheduler jitter; timeouts are not nanosecond-exact timers. What matters is that operations do not wait indefinitely and resources are returned properly.

## 15. Common design mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Each phase resets the original timeout | Total request exceeds deadline | Propagate remaining deadline |
| Using `currentTimeMillis` for elapsed time | Clock adjustments break timeouts | Use `nanoTime` within the process |
| Unbounded queues | Memory/backlog growth | Bounded queues and timed admission |
| Expired tasks still run after dequeue | Wasted CPU and downstream calls | Check deadline before executing |
| Calling `lock()` on requests with deadlines | Unbounded lock wait | `tryLock(timeout)` |
| Calling `acquire()` unconditionally on semaphores | Threads/requests held indefinitely | `tryAcquire(timeout)` |
| Confusing pool acquire with query timeout | Pool waiting left improperly bounded | Separate timeouts per phase |
| `Future` timeout while task keeps running | Resources remain pinned | Real cancellation hooks and cleanup |
| Releasing buffers/connections too early on timeout | Concurrent access / use-after-release | Wait for operation to stop per contract |
| Retrying after deadline expires | Prolonged load and growing backlog | Check remaining budget before backoff/attempt |
| Retrying non-idempotent writes | Duplicate side effects | Idempotency keys/deduplication |
| Holding locks/permits during backoff | Exhausts capacity | Release before retrying |
| Raising timeouts to fix saturation | Backlogs stay alive longer | Fix capacity, admission, and service time |

## 16. Review checklist

Before shipping resource-waiting code to production, confirm:

1. Does each request have a single overall deadline created once at the boundary?
2. Does the deadline use a monotonic clock in-process?
3. Does every phase have its own cap and use the lesser of phase cap and remaining budget?
4. Are queues bounded and expired tasks skipped before execution?
5. Do locks use timed `tryLock` and unlock only by the owner?
6. Do semaphore acquisitions use timeouts and release-once semantics?
7. Are pool acquire timeouts distinguished from login/query/network timeouts?
8. Does the JDBC pool support per-call deadlines; if not, are limitations documented?
9. Does cancellation stop the underlying operation, or is best-effort behavior documented?
10. Are interrupts propagated or restored properly?
11. Do retries and backoff fit inside the remaining deadline and retry budget?
12. Are already-acquired resources released when a later phase fails?
13. Are locks, permits, and connections avoided while waiting on network calls or backoff?
14. Do metrics track wait durations, timeouts, pending counts, rejections, and phase deadline exhaustion?
15. Have saturation, cancellation, timeout races, and shutdown been tested?

## Conclusion

Queues, locks, permits, and connections are all finite resources. Every wait requires its own timeout, yet every phase must share a single overall deadline and a shrinking remaining budget. Use a monotonic clock for in-process deadlines; use timed `offer`/`poll`, `tryLock`, and `tryAcquire`; configure pool acquire timeouts separately from login, query, and network timeouts.

Caller timeouts do not automatically stop underlying tasks. Cancellation must reach the executing API, interrupts must be handled properly, and resources must be returned only when operations are no longer using them. Retries and backoff also consume deadlines and retry budgets; never hold locks, permits, or connections while retrying. Combining bounded queues, admission control, deadline propagation, and phase-level metrics ensures requests terminate cleanly when the runtime saturates.
