# Pool Limits, Waiter Counts, and Resource Acquisition Timeouts

## 1. Why does a pool need limits on both resources and waiters?

Applications frequently reuse expensive or finite resources: sockets, HTTP connections, channels, direct buffers, worker threads, file handles, or sessions to external services. A pool retains created resources to re-allocate them when needed, avoiding continuous initialization costs.

A pool does not manufacture infinite capacity. When every resource is borrowed, new requests must wait, be rejected, or use a fallback. If you limit only the resource count without limiting the waiter count, thousands of threads/requests can still queue up, holding stacks, contexts, payloads, and deadlines on the heap. Without an acquisition timeout, waiters can block indefinitely when resources leak or a dependency stops responding.

A safely operated pool requires three independent bounds:

1. **Pool capacity:** the maximum number of resources created or permitted in concurrent use.
2. **Waiter capacity:** the maximum number of requests allowed to wait for a resource.
3. **Acquisition timeout:** the maximum duration a request is allowed to wait to acquire a resource.

When both capacity and waiter slots are exhausted, the application must reject or apply its defined overload policy. Failing fast generally keeps the system more stable than letting requests keep waiting while resources are already depleted.

## 2. What is a non-JDBC resource pool?

A non-JDBC pool manages the lifecycle of resources that are not database connections. Examples:

| Pool type | Managed resource | Limits to watch |
|---|---|---|
| HTTP connection pool | TCP/TLS connections to downstream | Total connections, per-route connections, idle lifetime, pending acquires |
| Socket/channel pool | Protocol-reusable sockets or channels | Socket count, health state, timeouts, and ownership |
| Buffer pool | `ByteBuffer`, direct buffers, or reusable memory regions | Total bytes, buffer size, lease count, hold duration |
| Worker/thread pool | Worker threads executing tasks | Thread count, queue capacity, queued tasks, rejection policy |
| File/resource handle pool | Reusable handles or I/O objects | Handle count, open files, borrow duration |
| Client/SDK pool | Clients or sessions managing transport | Client count, internal connections, executors, and lifecycle |
| Native resource pool | Native contexts, codecs, GPU/sessions, or library handles | Instance count, native memory, cleanup, and driver limits |

Not every resource should be pooled. Pooling only makes sense when reuse is beneficial and the resource has a clear borrow/return contract. Some resources should be created per request and closed immediately—such as ordinary file streams. Pooling them can complicate ownership far more than the benefit gained.

## 3. Distinguishing capacity, active, idle, and waiters

For a pool with `maxTotal` resources:

- `created`: total physical resources currently managed by the pool, including both active and idle.
- `active`: resources currently held by borrowers.
- `idle`: resources ready to be borrowed.
- `waiters`: borrowers waiting for an available resource.
- `maxTotal`: maximum physical resource limit.
- `maxIdle`: maximum resources kept idle after return.
- `maxWaiters`: maximum borrowers allowed to wait.

Fundamental invariants:

\[
0 \le active \le created \le maxTotal
\]

\[
0 \le idle \le created, \quad active + idle \approx created
\]

\[
0 \le waiters \le maxWaiters
\]

The relation `active + idle = created` holds in a simple pool without resources currently being created or destroyed. Real-world pools may also have `creating`, `validating`, `returning`, and `destroying` states; when measuring metrics, define these states explicitly.

A waiter is not a pool resource. A waiter is a request or thread waiting for permission to borrow a resource. Thus, raising `maxTotal` and raising `maxWaiters` solve two different problems: downstream dependency capacity vs. how many requests are permitted to wait.

## 4. Pool capacity must be based on resource budgets

Do not choose `maxTotal` solely to reduce wait times. Every resource has its own cost and limit:

- Sockets/connections consume FDs, kernel memory, ephemeral ports, and server-side capacity.
- Direct buffers consume off-heap native memory.
- Worker threads consume stack memory, scheduler time, and context-switch overhead.
- File handles consume FDs/handles and can retain disk space while files remain open.
- Clients/SDKs may own their own connection pools, selectors, executors, and caches.

For example, if a process has a budget of 600 FDs dedicated to HTTP transport and each connection uses one socket FD, the theoretical FD limit cannot exceed 600. Still, you must reserve headroom for logs, files, DNS, metrics, databases, and other sockets. The practical limit must be lower than the theoretical maximum.

For direct buffers, budget by bytes rather than only buffer count. Ten 1 MB buffers and ten 32 MB buffers have the same object count yet vastly different memory budgets.

For thread pools, `maxThreads` must be based on CPU, I/O wait time, stack memory, and downstream capacity. Adding threads will not make a dependency faster if the bottleneck is at the server or disk.

## 5. Waiters also consume resources

A waiter can hold onto:

- Thread stack and scheduler state.
- Request context, tracing/spans, and security context.
- Payloads, buffers, or object graphs built before acquiring the resource.
- Deadlines, callbacks, futures, and references to services.
- A slot in an executor queue or semaphore wait queue.

If 5,000 requests wait concurrently on a pool of 20 resources, the pool still holds only 20 resources, yet the application may retain thousands of waiters. Heap and thread counts climb, latency stretches, cascading timeouts occur, and retries can amplify load further.

Therefore, `maxWaiters` must be designed as a load cap. When waiter count hits the ceiling, new requests fail fast, return an overload error, or go into another bounded queue with clear ownership and deadlines.

Do not spawn a new thread per waiter without bounds. In async systems, waiters may be held as futures/callbacks rather than blocking threads, but waiters still consume memory and still require a capacity limit.

## 6. Acquisition timeout and overall deadline

Acquisition timeout is the maximum time a caller may wait to borrow a resource. Timing out does not mean the resource is broken; it simply indicates the pool could not grant a resource within that budget.

For example, a request has a 500 ms deadline. If it has already spent 180 ms on authentication and routing, it only has 320 ms left to acquire the resource and complete the work. You should not grant another 500 ms for pool waiting, because total time would exceed the request deadline.

Propagate the overall deadline using a monotonic clock:

```java
final class Deadline {
    private final long endNanos;

    private Deadline(long endNanos) {
        this.endNanos = endNanos;
    }

    static Deadline after(Duration budget) {
        if (budget.isNegative()) {
            throw new IllegalArgumentException("budget must not be negative");
        }
        return new Deadline(System.nanoTime() + budget.toNanos());
    }

    long remainingNanos() {
        return Math.max(0L, endNanos - System.nanoTime());
    }
}
```

This is an illustrative helper for realistic budget sizes that do not overflow addition. Shared libraries must handle overflow and huge durations explicitly. Use `System.nanoTime()` for elapsed intervals, never `currentTimeMillis()`, because wall-clock time can jump.

When acquiring the resource, use the remaining time:

```java
long remaining = deadline.remainingNanos();
if (remaining == 0L) {
    throw new TimeoutException("Request deadline expired");
}

Resource resource = pool.borrow(remaining, TimeUnit.NANOSECONDS);
```

If the pool has its own timeout, the effective timeout should be the smaller of the configured acquisition budget and the remaining request deadline.

## 7. Distinguishing three outcomes when acquiring a resource

A borrow API should distinguish at least three outcomes:

| Outcome | Meaning | Caller action |
|---|---|---|
| Acquired | Received a valid resource | Use within scope and return exactly once |
| Timed out | Allowed to wait, but budget expired | Return timeout error or appropriate fallback |
| Rejected | Not admitted to wait queue because `maxWaiters` was reached, pool is closed, or overloaded | Return overload error fast; do not retry immediately |

Do not merge timeouts and rejections into a single metric. Timeouts typically point to long resource hold times or insufficient capacity; rejections show that the admission limit protected the system from accumulating more waiters.

Some pools also report invalid resources, creation failures, or validation failures. Classify these separately so configuration errors or dependency outages do not turn into an opaque series of timeouts.

## 8. Designing the waiter limit

A pool can maintain a waiter counter independent of the resource queue. General flow:

1. Try to acquire an immediately available resource.
2. If none is available, atomically register a waiter.
3. If the waiter count exceeds `maxWaiters`, deregister and reject.
4. If admitted, wait for at most the remaining deadline.
5. Upon receiving a resource, timing out, interruption, or error, decrement the waiter count exactly once.
6. On timeout/cancel, ensure the waiter neither holds a slot nor receives a resource late that the caller will no longer use.

Incrementing/decrementing the waiter count must be protected by atomic operations or locks so concurrent threads cannot slip past the cap. When a borrower is interrupted, it must exit the wait queue and propagate `InterruptedException` or restore the interrupt flag per the calling layer's contract.

With a `BlockingQueue`, queue capacity bounds queued waiters/tasks, though it does not necessarily equal the number of threads blocked on another pool. Measure the exact queue being bounded.

## 9. Example: Semaphore limiting concurrent operations

A semaphore fits when the goal is capping the number of operations allowed to use a resource type concurrently. It is not an object-reusing pool; it only issues permits. The example below limits concurrent tasks calling a native SDK or using a group of buffers managed by another component.

```java
final class ResourceGate {
    private final Semaphore permits;
    private final AtomicInteger waiters = new AtomicInteger();
    private final int maxWaiters;

    ResourceGate(int maxActive, int maxWaiters) {
        if (maxActive <= 0 || maxWaiters < 0) {
            throw new IllegalArgumentException("Invalid limits");
        }
        this.permits = new Semaphore(maxActive, true);
        this.maxWaiters = maxWaiters;
    }

    Lease acquire(Duration timeout)
            throws InterruptedException, TimeoutException {
        long started = System.nanoTime();
        long budget = timeout.toNanos();
        if (budget < 0) {
            throw new IllegalArgumentException("timeout must not be negative");
        }

        boolean acquired = permits.tryAcquire(0, TimeUnit.NANOSECONDS);
        if (!acquired) {
            int current = waiters.incrementAndGet();
            if (current > maxWaiters) {
                waiters.decrementAndGet();
                throw new RejectedExecutionException("Too many resource waiters");
            }

            try {
                long elapsed = System.nanoTime() - started;
                long remaining = Math.max(0L, budget - elapsed);
                acquired = permits.tryAcquire(remaining, TimeUnit.NANOSECONDS);
            } finally {
                waiters.decrementAndGet();
            }
        }

        if (!acquired) {
            throw new TimeoutException("Timed out acquiring resource permit");
        }
        return new Lease(permits);
    }

    static final class Lease implements AutoCloseable {
        private final Semaphore permits;
        private final AtomicBoolean closed = new AtomicBoolean();

        private Lease(Semaphore permits) {
            this.permits = permits;
        }

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) {
                permits.release();
            }
        }
    }
}
```

Usage:

```java
try (ResourceGate.Lease ignored = gate.acquire(Duration.ofMillis(200))) {
    nativeClient.performOperation();
}
```

This example demonstrates three mechanisms: active permit cap, waiter cap, and acquisition timeout. `Lease` guarantees the permit is released only once when `close()` is called. `tryAcquire(0, unit)` is used to respect semaphore fairness; zero-arg `tryAcquire()` can barge past the wait queue even in a fair semaphore.

This is a concurrency-limiting gate; it neither creates nor reuses physical resources. For an actual object pool, add an idle queue, creation reservations so `maxTotal` is never exceeded, validation on borrow/return, and destruction of faulty resources. `Duration.toNanos()` can overflow for huge durations; production code should validate/catch `ArithmeticException` and use a shared deadline helper.

### 9.1. `ThreadPoolExecutor`: queue capacity is also a waiter limit

`ThreadPoolExecutor` manages worker threads and a task queue, rather than a borrow/return object pool. Nonetheless, the same capacity, waiter, and overload principles apply to executors:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        8,
        16,
        30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(64),
        threadFactory,
        new ThreadPoolExecutor.AbortPolicy());
```

With this configuration, the executor creates workers up to `corePoolSize=8` first. Once core workers are busy, new tasks enter the 64-slot queue. Only when the queue is full does the executor spawn workers beyond core up to `maximumPoolSize=16`; if it still cannot accept the task, `AbortPolicy` throws `RejectedExecutionException`.

With an unbounded queue, tasks keep being enqueued once core threads are busy, so `maximumPoolSize` effectively never scales workers past core. An unbounded queue also lets waiting tasks and their retained payloads/contexts grow with load. A bounded queue caps queued work; the rejection policy determines how the system reacts when capacity runs out.

`CallerRunsPolicy` can create backpressure by running the task directly on the submitting thread, but a request thread may get blocked by long work. Use it only when the caller is allowed to execute the task and caller deadlines/latencies have been accounted for. Never use a discard policy for mandatory work without recording dropped tasks.

An executor's queue capacity bounds tasks waiting for a worker, whereas a resource pool's `maxWaiters` bounds borrowers waiting for a resource. One request can sit in an executor queue and then become a pool waiter; if both layers have large queues, total backlog can still blow past your budget. Bound and measure each queue independently.

## 10. Borrow/return lifecycle of a reusable pool

An actual object pool typically follows this lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Creating
    Creating --> Idle: creation succeeds
    Creating --> Destroyed: creation fails
    Idle --> Validating: borrower requests
    Validating --> Active: resource valid
    Validating --> Destroyed: resource faulty
    Active --> Returning: borrower returns
    Returning --> Idle: reset/validation succeed
    Returning --> Destroyed: error or pool closing
    Idle --> Destroyed: eviction/shutdown
    Active --> Destroyed: invalidation on return
```

The pool must ensure:

- No more than `maxTotal` resources are created even under concurrent borrows.
- The same resource is never granted to two borrowers simultaneously.
- Resources are reset before returning to idle if they hold mutable state.
- Faulty resources are evicted, never returned to idle.
- Every lease is returned exactly once.
- A closing pool rejects new borrows and handles idle/active resources per policy.

A common algorithm reserves a creation slot with an atomic counter before instantiating the resource outside locks; if creation fails, the reservation is released. Without pre-reservation, multiple threads can simultaneously observe `created < maxTotal` and create resources beyond the limit.

## 11. `maxTotal`, `maxIdle`, and `minIdle`

Three parameters are frequently confused:

- `maxTotal`: total physical resources the pool is allowed to manage.
- `maxIdle`: maximum idle resources retained after borrowers return them.
- `minIdle`: idle resource level the pool tries to maintain if warm-up/evictor is configured.

For example, `maxTotal=40`, `maxIdle=10`, `minIdle=3`: the pool manages at most 40 resources; as load drops, it keeps at most 10 idle resources; if maintenance is enabled, it strives to keep at least 3 idle resources ready.

A low `maxIdle` reduces long-held idle resources, though it can increase churn under frequent traffic bursts. A high `minIdle` cuts burst latency, yet consumes resources even during low traffic. Choose based on creation cost and system budget.

## 12. Sizing the pool from workload

One initial estimate uses Little's Law:

\[
L = \lambda \times W
\]

Where:

- `L`: average number of operations using a resource.
- `λ`: throughput (operations/second).
- `W`: average resource hold duration (seconds).

For example, if downstream serves 120 operations/second and each operation holds a resource for an average of 0.15 seconds:

\[
L = 120 \times 0.15 = 18
\]

A pool size of 18 only covers the average under these assumptions. In reality you must account for bursts, tail latency, hold-time distribution, and downstream limits. Do not multiply p99 duration straight by average throughput and treat it as exact sizing; load test and observe active/pending metrics.

Pool size is also bounded by resource budgets:

\[
maxTotal \le \min(C_{FD}, C_{memory}, C_{CPU}, C_{downstream})
\]

Each `C` is the capacity under its respective constraint after subtracting baselines and reserves. With multiple resource types, each pool has its own budget and the sum across pools must fit within the process/container budget.

## 13. Calculating `maxWaiters` and acquisition timeout

`maxWaiters` should not be picked arbitrarily from thread counts. Determine how many requests can wait while still meeting deadlines and without holding excessive memory.

For instance, if a service can allocate at most 80 request contexts to waiting on a pool, set `maxWaiters=80` for that queue. The 81st request is rejected early. This is merely an illustrative limit; if each waiter holds a 2 MB payload, the memory budget must be much lower than if a waiter holds only a small ID.

Acquisition timeout should be the remaining budget after earlier stages. If the pool frequently runs out of resources longer than the timeout, increasing the timeout merely stretches latency and retains waiters longer. Investigate resource hold times, leaks, pool size, and downstream latency instead.

Do not set timeout to 0 or too small without considering bursts: the pool may have capacity about to be returned while callers keep timing out. Conversely, overly long timeouts can cause client retries to stack onto old requests.

Pool libraries may interpret timeouts in milliseconds, `Duration`, negative values, or sentinel values differently; for example, some APIs treat negative values as wait forever. Never infer semantics purely from parameter names. Verify the exact library version's documentation and avoid "infinite" settings in request paths.

## 14. Overload policy when the pool is exhausted

When both resources and waiter slots are gone, the system needs an explicit policy:

| Policy | Behavior | Suitable when |
|---|---|---|
| Fail fast | Return error immediately if resource is unavailable right away | Strict latency requirements; operations should not wait |
| Bounded wait | Wait within waiter and timeout limits | Short bursts; resources are normally returned quickly |
| Bounded queue | Put work into a finite queue with dedicated consumers | Batch workloads that can run asynchronously |
| Shed load | Reject part of traffic by priority | System must protect critical requests |
| Fallback | Serve cached, stale, or degraded results | Business logic permits substitute data |

Do not retry immediately on rejection. Synchronous retries create a fresh wave of waiters and worsen overload. When retries are permitted, use backoff, jitter, attempt caps, and an overall deadline.

For interactive requests, returning an explicit overload error is usually better than holding requests in a queue only to time out later. For batch work, pending state can be persisted to a durable queue if the system has drain capacity and quotas.

## 15. Fairness and starvation risk

A fair pool attempts to grant resources in arrival order; a non-fair pool may let a newly arrived borrower take a resource ahead of an older waiter to boost throughput. Fairness lowers starvation risk, though it can reduce throughput in some workloads due to head-of-line waiting.

Do not enable fairness on intuition alone. Measure wait duration percentiles, longest-waiting callers, and throughput. If a critical request group is blocked behind long tasks, consider splitting pools by workload class or setting separate limits rather than toggling fairness alone.

Never allow a borrower to hold a resource longer than needed. Queue fairness cannot fix long hold times, deadlocks, or hung borrowers.

## 16. Timeouts, interruption, and cancellation while waiting

Acquisition waits must respond to interruption. If a thread is interrupted while waiting on a semaphore/queue, it should leave the wait queue, decrement the waiter count, and propagate `InterruptedException` or restore the interrupt flag per the abstraction layer's contract.

Never swallow `InterruptedException` and keep waiting. Doing so prevents shutdown/cancellation from freeing waiters and keeps threads holding request contexts.

With async APIs, cancellation must deregister the waiter or callback so it does not receive a resource after the caller's deadline has expired. A race to handle is a resource being returned at the exact moment a waiter cancels: the pool must decide who receives the resource and ensure no lease is leaked. A cancelled `Future` alone does not prove the waiter was removed from the pool queue; verify explicit API contracts.

## 17. Resource hold time and leak detection

A pool can run out of capacity without any spike in request rate if borrowers hold resources too long or forget to return them.

Countermeasures:

- Return resources in `finally` or `try-with-resources` leases.
- Avoid network calls, sleeps, or long CPU work while holding a resource unless necessary.
- Set operation timeouts to bound usage duration.
- Record borrow timestamps and hold durations; alert on leases exceeding thresholds.
- Log owner/operation IDs in logs/traces to identify long-holding borrowers.
- Provide an invalidation path when a resource breaks instead of returning it normally.

A leak detector should only warn or capture stack traces. Never forcibly reclaim an in-use resource without a safe protocol; forced closure can corrupt active operations and data.

## 18. Validation, reset, and eviction

Resources that have been idle too long can become stale. For example, a socket was closed by the peer, a channel became invalid, a native handle was disposed, or a buffer pool retains dirty mutable state.

A pool can validate on borrow or return:

- Verify the resource is still open/usable per API.
- Reset state before handing to a new borrower.
- Evict resources exceeding max lifetime or idle timeout.
- Destroy resources after fatal errors or validation failures.
- Bound concurrency of background evictors.

Validation takes time and may introduce extra I/O. Avoid pinging the network on every borrow if the pool has a more efficient way to track health. Watch for races where the peer closes the connection right after validation; borrowers must still handle I/O errors.

## 19. Safe pool shutdown

On application shutdown:

1. Stop accepting new borrowers.
2. Wake up waiters so they observe the closed pool state and exit.
3. Give active leases a grace period to return resources.
4. Close idle resources.
5. For overdue active leases, apply the forced-close policy defined by the resource's contract.
6. Shut down pool-owned evictor/maintenance threads and executors.
7. Report any remaining active resources or unexited waiters.

Do not close resources actively in use if operations still need to complete, unless shutdown policy requires forced closure and borrowers handle errors cleanly. A pool should distinguish graceful close from immediate shutdown.

If a resource pool is a dependency of another worker pool, shut down in dependency order: stop producers, stop accepting new tasks, drain/cancel tasks, wait for borrowers to return resources, and then close the pool. Closing the pool before workers stop can cause in-flight tasks to fail mid-run.

## 20. Local pools vs. system-wide capacity

A pool's limit usually applies only within one process. With 8 replicas, each configured with `maxTotal=50`, total resources can reach 400.

For connections to a downstream dependency, calculate:

\[
capacity_{fleet} = replicas \times maxTotal_{per\ process}
\]

This figure excludes rollout overlap, autoscaling bursts, sidecar/background workers, or other services calling the same downstream. If the downstream handles only 200 connections, 8 replicas × 50 can exceed capacity even though no single process breaks its own limit.

Mitigations include sizing per-replica pools to the fleet budget, enforcing quotas at gateways/services, distributed admission control, or capping autoscaling. Never assume an in-JVM semaphore protects a cluster-wide quota.

## 21. Metrics and alerting

A pool should expose metrics sufficient to distinguish capacity shortages, waiter overload, timeouts, and leaks:

| Metric | Meaning |
|---|---|
| `pool_created` | Total physical resources managed by the pool |
| `pool_active` | Resources currently borrowed |
| `pool_idle` | Ready resources |
| `pool_waiters` | Waiting borrowers |
| `pool_max_total` | Total resource limit |
| `pool_max_waiters` | Waiter limit |
| `pool_acquire_total` | Total acquire attempts |
| `pool_acquire_timeout_total` | Count of acquisition timeouts |
| `pool_acquire_rejected_total` | Count rejected due to waiter/pool limits |
| `pool_acquire_duration` | Time spent waiting to acquire a resource |
| `pool_hold_duration` | Time borrowers hold resources |
| `pool_create_failure_total` | Count of failed resource creations |
| `pool_validation_failure_total` | Count of resources failing validation |
| `pool_return_failure_total` | Count of errors during resource return/reset |
| `pool_destroy_total` | Count of evicted/destroyed resources |
| `pool_leak_suspected_total` | Count of leases exceeding hold-time threshold |

Track both absolute numbers and utilization ratios. Short periods of `pool_active == maxTotal` may be normal bursts; sustained saturation with rising waiters/timeouts signals a bottleneck. Low waiter counts combined with high acquisition timeouts may indicate overly tight timeouts or slow resource creation/validation.

Alert on sustained active saturation, waiters nearing max, rising acquisition timeouts, rising p99 hold duration, and pool creation/validation failures. Avoid high-cardinality metric labels such as borrower IDs or resource IDs.

## 22. Testing limits and timeouts

A test suite should verify bounds using controlled concurrency:

1. **Pool capacity:** hold all resources and confirm creation cannot exceed `maxTotal`.
2. **Waiter limit:** keep pool exhausted, queue exactly `maxWaiters` borrowers, and verify the next borrower is rejected.
3. **Acquisition timeout:** withhold returns and verify waiters exit near the configured deadline.
4. **Interruption:** interrupt a waiter and verify waiter count drops and the thread exits per contract.
5. **Return:** return a resource and verify exactly one waiter receives the lease.
6. **Double close:** closing a lease twice does not inflate permits or double-issue a resource.
7. **Creation race:** multiple threads acquire concurrently on an empty pool without `created` exceeding max.
8. **Creation failure:** when the resource factory throws, reservations/counters are refunded.
9. **Invalid resource:** faulty resources are destroyed, never returned to idle.
10. **Cancellation race:** a waiter cancels at the exact moment a resource is returned; no resource is lost and no lease goes to a cancelled caller.
11. **Shutdown:** waiters wake up and active leases drain or force-close per policy.
12. **Fleet budget:** aggregate capacity across replicas does not exceed downstream quota.

Use `CountDownLatch`, `CyclicBarrier`, or test hooks to control ordering; avoid relying on arbitrary `Thread.sleep()` calls. Every test should have an overall timeout so CI cannot hang if a waiter fails to wake.

## 23. Common mistakes

- **Bounding only pool size:** thousands of requests can still wait. Bound waiters separately.
- **Using unbounded queues:** waiters/tasks retain memory and latency climbs forever. Use bounded queues or reject.
- **Omitting acquisition timeouts:** waiters hold threads/contexts indefinitely. Use overall deadlines.
- **Raising `maxTotal` to eliminate timeouts:** can overload downstream. Check fleet budget and hold times.
- **Raising `maxWaiters` to stop rejections:** only delays overload and spikes heap/thread pressure. Pick bounds from memory/deadlines.
- **Treating a semaphore as an object pool:** semaphores only cap permits; they do not create, reuse, or validate resources. Use a real pool abstraction when reuse is needed.
- **Releasing permits before closing/resetting the resource:** the old resource still exists while its slot is re-issued. Clean up before releasing.
- **Not decrementing waiter count on timeout/interruption:** metrics and admission get stuck. Use `finally` for deregistration.
- **Swallowing `InterruptedException`:** waiters cannot be cancelled or shut down. Propagate or restore interrupts.
- **Not handling double returns:** one resource can be handed to two borrowers. Leases require exactly-once closing.
- **Not validating stale resources:** borrowers receive broken sockets/channels. Add appropriate validation/invalidation.
- **Closing the pool before workers:** active tasks lose resources. Shut down in dependency order.
- **Calculating capacity only per JVM:** multiple replicas together exceed downstream quotas. Calculate fleet-wide budgets.

## 24. Pool configuration checklist

- Does the resource truly need reuse, or should it simply be opened, used, and closed per request?
- Is `maxTotal` derived from FDs, memory, CPU, and downstream capacity?
- Do `maxIdle` and `minIdle` match creation cost and traffic bursts?
- Is maximum waiter count bounded independently?
- Do waiters hold large payloads or thread stacks?
- Does acquisition timeout use the remaining request deadline?
- When waiter slots run out, how does the system reject or fall back?
- Do cancellation and interruption remove waiters from the queue?
- Is each lease returned exactly once after cleanup/reset?
- Are stale resources validated and destroyed?
- Does the pool support graceful shutdown and active lease handling?
- Does fleet-wide capacity fit within downstream quotas?
- Do metrics distinguish active, idle, waiters, timeouts, rejections, and hold duration?
- Have saturation, races, interruption, creation failures, and shutdown been tested?

## 25. Conclusion

Non-JDBC resource pools must bound created resources, allowed waiting borrowers, and acquisition wait time. `maxTotal` protects physical resources; `maxWaiters` protects threads, heap, and request contexts; acquisition timeout stops waiters from holding the system indefinitely. All three bounds must tie into deadlines, overload policies, and lease ownership.

Size pools from measured resource budgets and workloads, keep queues bounded, fail fast when waiter capacity is full, handle interruption/cancellation, return resources once, and shut down pools in lifecycle order. Across multiple replicas, calculate fleet-wide capacity so downstream quotas are never breached. Monitor active/idle/waiters, acquire/hold durations, timeouts, and rejections to separate true capacity shortages from leaks or borrowers holding resources too long.
