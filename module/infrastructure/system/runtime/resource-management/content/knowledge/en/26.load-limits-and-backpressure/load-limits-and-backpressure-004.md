# Semaphore and bounded permit waiting queues

A semaphore limits the number of operations allowed to enter a processing region simultaneously. Each operation must acquire one or more permits before using a resource; upon completion, it returns the permit so another caller can proceed. This mechanism is commonly used to protect databases, HTTP downstreams, file I/O, CPU-heavy work, buffer pools, or any service with finite capacity.

However, a Semaphore only bounds the number of permits currently held. It does not automatically bound the number of threads/callers waiting for a permit. If thousands of requests call `acquire()` on a small Semaphore simultaneously, running operations remain capped, but thousands of waiters can retain threads, request contexts, futures, and heap objects.

Therefore, two budgets must be separated: **concurrency permits** limit work currently allowed to use resources; **waiter capacity** limits the number of callers allowed to wait. In the **RUNTIME_RESOURCE_MANAGEMENT** module, these two limits control both active load and backlogs holding runtime resources.

## 1. What is a Semaphore?

A Semaphore is a synchronization mechanism based on a count of permits. When creating a Semaphore with 10 permits, at most 10 callers can hold permits simultaneously if every caller obeys the acquire/release contract.

- `acquire()` takes a permit and waits if none are available.
- `tryAcquire()` tries immediately without waiting.
- `tryAcquire(timeout, unit)` waits for a bounded duration.
- `release()` returns a permit to the Semaphore.
- `availablePermits()` reports how many permits are currently available.

Example:

~~~java
Semaphore permits = new Semaphore(10);

if (!permits.tryAcquire()) {
    throw new RejectedExecutionException("Capacity is full");
}

try {
    callDependency();
} finally {
    permits.release();
}
~~~

This snippet limits at most 10 operations holding permits. `tryAcquire()` returns `false` immediately when no permits remain; `finally` guarantees returning the permit if the operation throws an exception.

A Semaphore does not check whether the caller actually owns a permit. An extra `release()` call can push permit counts past the intended limit and break concurrency bounds.

## 2. Permits limit concurrency, they do not create resources

A Semaphore is solely an admission/concurrency gate. It does not create connections, sockets, threads, or buffers, nor does it reset or clean up resources.

For example, 20 permits can limit 20 concurrent requests calling an HTTP client. The client still manages its own connection pool and streams. If the pool has only 8 connections, the 20 admitted operations may still queue at the pool layer.

Consequently, permit counts must be chosen based on the actual resource being protected. When limiting an HTTP downstream, account for client stream/concurrency limits and server capacity; when limiting a database, align with the connection share allocated to the service within the total database budget.

## 3. Distinguishing concurrency permits and waiter slots

The two permit types serve different purposes:

| Limit | Measures | Protects |
|---|---|---|
| Active permits | Operations allowed to run in the resource region | Dependencies, connections, CPU, or resource pools |
| Waiter slots | Callers allowed to wait for an active permit | Threads, request contexts, heap, and latency backlog |
| Queue capacity | Tasks accepted but not yet started | Pending task memory and wait duration |
| Request deadline | Total request lifetime | Prevents requests from living too long |

An active Semaphore with 20 permits and no waiter limit can still accumulate 10,000 waiting callers. Adding `waiterSlots = 30` ensures the system accepts at most 20 operations holding permits and roughly 30 callers waiting for permits; callers beyond the limit are rejected early.

A waiter slot is not a permit to use the dependency. It only permits a caller to remain in the waiting queue for a finite period.

## 4. Why a standalone Semaphore does not bound the waiting queue

A Semaphore manages permit counts and parks threads that fail to acquire one. Its internal waiter queue has no application-configurable capacity cap.

Example:

~~~java
Semaphore permits = new Semaphore(8);

for (int i = 0; i < 10_000; i++) {
    executor.submit(() -> {
        permits.acquire();
        try {
            callDependency();
        } finally {
            permits.release();
        }
    });
}
~~~

This code allows at most 8 operations to hold permits. However, if the executor has enough workers or spawns a virtual thread per task, thousands of tasks can still exist and block. If the executor uses an unbounded queue, backlog can also accumulate before tasks even begin.

A Semaphore protects concurrency, not waiter count. A separate admission gate is needed before allowing callers to wait.

## 5. The two-Semaphore model

A common pattern uses:

- `activePermits`: maximum operations allowed inside the processing region.
- `waiterSlots`: maximum callers allowed to wait for an active permit.

Basic flow:

1. Try acquiring an active permit immediately.
2. If acquired, start the operation.
3. If not acquired, try acquiring a waiter slot without waiting.
4. If no waiter slot remains, retry acquiring an active permit once to handle a permit released in the meantime; if still unavailable, reject.
5. If a waiter slot is acquired, wait for an active permit for a finite duration.
6. Release the waiter slot immediately after acquiring the active permit or upon timeout/interruption.
7. Release the active permit when the operation truly finishes.

Releasing the waiter slot immediately after acquiring the active permit is critical. The waiter slot represents waiting time only; the active permit represents resource usage time.

## 6. Example Semaphore with waiter limit and timeout

~~~java
final class DatabaseGate {
    private final Semaphore activePermits = new Semaphore(20, true);
    private final Semaphore waiterSlots = new Semaphore(30, true);

    <T> T execute(
            Duration configuredWait,
            Deadline deadline,
            Callable<T> operation) throws Exception {

        if (deadline.remainingNanos() <= 0) {
            throw new TimeoutException("Request deadline exceeded");
        }

        boolean acquired = activePermits.tryAcquire();

        if (!acquired) {
            if (!waiterSlots.tryAcquire()) {
                // A permit may have been released between the first try and running out of slots.
                acquired = activePermits.tryAcquire();

                if (!acquired) {
                    throw new RejectedExecutionException(
                            "Database waiter capacity is full");
                }
            } else {
                try {
                    long remaining = deadline.remainingNanos();
                    long configured = configuredWait.toNanos();
                    long waitNanos = Math.min(configured, remaining);

                    if (waitNanos <= 0) {
                        throw new TimeoutException(
                                "No time remains to wait for a permit");
                    }

                    try {
                        acquired = activePermits.tryAcquire(
                                waitNanos,
                                TimeUnit.NANOSECONDS
                        );
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        throw interrupted;
                    }
                } finally {
                    waiterSlots.release();
                }
            }
        }

        if (!acquired) {
            throw new TimeoutException(
                    "Timed out waiting for database permit");
        }

        try (PermitLease ignored = new PermitLease(activePermits)) {
            if (deadline.remainingNanos() <= 0) {
                throw new TimeoutException("Request deadline exceeded");
            }
            return operation.call();
        }
    }
}
~~~

This example uses `Deadline`, an abstraction storing an in-process monotonic deadline. `remainingNanos()` returns remaining time based on `System.nanoTime()`. Imports and `Duration` overflow checks are omitted.

If no waiter slot remains, the code retries the active permit because one may have just been released. If still unavailable, the caller is rejected immediately. Once a waiter slot is acquired, all success, timeout, or interruption paths release it in `finally`.

Non-timed `activePermits.tryAcquire()` and `waiterSlots.tryAcquire()` calls can barge past a fair Semaphore's queue. If strict fairness is required, use the timed `tryAcquire` API with a timeout of 0 and handle `InterruptedException` appropriately on both gates. The pattern above prioritizes fast admission without guaranteeing strict FIFO.

## 7. PermitLease binds acquire and release into one lifecycle

Java's `Semaphore` allows any thread to call `release()`; it does not bind a permit to the acquiring thread. This is useful when ownership crosses callbacks, but also makes accidental or duplicate releases easy.

You can wrap permits in an `AutoCloseable` lease:

~~~java
final class PermitLease implements AutoCloseable {
    private final Semaphore semaphore;
    private final AtomicBoolean closed = new AtomicBoolean();

    PermitLease(Semaphore semaphore) {
        this.semaphore = semaphore;
    }

    @Override
    public void close() {
        if (closed.compareAndSet(false, true)) {
            semaphore.release();
        }
    }
}
~~~

Create `PermitLease` only after acquisition succeeds. `try-with-resources` closes the lease when the operation finishes, even on exceptions. `AtomicBoolean` guards against duplicate closes on the same lease.

A lease does not make the running operation thread-safe. If an async callback continues using resources, the lease must live until the callback truly finishes.

## 8. Never release if acquire did not succeed

A common bug is placing `release()` in `finally` even when `acquire` failed:

~~~java
try {
    if (!permits.tryAcquire()) {
        throw new RejectedExecutionException();
    }
    operation.run();
} finally {
    permits.release(); // Wrong: releases even when not acquired.
}
~~~

If `tryAcquire()` returns `false`, calling `release()` increases the permit count and allows concurrency to exceed the original bound.

Use an `acquired` flag or create the lease only after acquisition succeeds. With weighted permits, release the exact number acquired.

## 9. acquire(), tryAcquire(), and timed tryAcquire()

| API | Behavior | When to use |
|---|---|---|
| `acquire()` | Waits indefinitely, interruptible | Only when callers may wait indefinitely per contract |
| `tryAcquire()` | Checks immediately, returns boolean | Fail-fast admission |
| `tryAcquire(timeout, unit)` | Waits up to a duration | Bounded wait tied to deadline |
| `release()` | Returns permit | End of ownership |

Never use unbounded `acquire()` on a request thread or an event-loop thread. A hung dependency can keep waiters alive for a long time, holding stacks and request contexts.

Timed `tryAcquire()` should receive the remaining deadline, not a fresh full timeout at every layer.

## 10. Waiter slots must be released on timeout or interrupt

When a caller acquires a waiter slot but fails to obtain an active permit, the waiter slot must be returned immediately.

Termination paths to handle:

- Active permit acquired.
- Wait timeout expired.
- Thread interrupted.
- Request cancelled and interrupt propagated to waiter.
- Exception thrown while waiting.
- Service shutdown or admission gate closed.

Wrap timed `tryAcquire()` in `finally` so waiter slots are never retained. If waiter slots leak, the system will reject new callers even when active permits are free and few callers are actually waiting.

## 11. Interruption and cancellation

`Semaphore.acquire()` and timed `tryAcquire()` can throw `InterruptedException`. When catching and translating it for higher layers, restore the interrupt status if not rethrowing directly:

~~~java
try {
    permits.acquire();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    throw new CancellationException(
            "Interrupted while waiting for capacity");
}
~~~

An interrupt can signal cancellation or shutdown. Do not swallow the interrupt and keep waiting for a permit.

If a caller has a cancellation token without thread interruption, integrate the token with the wait mechanism. Use async admission APIs or bounded short wait intervals to check cancellation; avoid tight polling that burns CPU.

## 12. Overall deadlines must cap permit wait times

A request with a 500 ms deadline but a fixed 2-second semaphore timeout can still hold callers too long. Before waiting, take the minimum of `configuredWait` and remaining deadline:

~~~java
long remaining = deadline.remainingNanos();
long waitNanos = Math.min(
        configuredWait.toNanos(),
        remaining
);

if (waitNanos <= 0) {
    throw new TimeoutException("Request deadline exceeded");
}

boolean acquired = permits.tryAcquire(
        waitNanos,
        TimeUnit.NANOSECONDS
);
~~~

Deadlines should be created once using a monotonic clock like `System.nanoTime()` and passed across phases within the same process. Do not reset full timeouts at each layer or send raw `nanoTime` values to other processes.

## 13. Waiter limit is an admission policy

When `waiterSlots` is exhausted, new callers are rejected immediately. This is a fail-fast overload policy.

The API layer can map the outcome per contract:

- HTTP 429 when caller/tenant exceeds quota.
- HTTP 503 when the service is temporarily out of capacity.
- A domain error code when internal tasks cannot be accepted.
- Deferred/durable acceptance if work can be processed later.

Do not return success just because a request entered an internal queue if processing is not guaranteed. When rejecting, callers need to know whether they can retry and must apply backoff/jitter.

## 14. Sizing active capacity to the dependency

Permit counts should reflect the downstream capacity allocated to the service.

For example, a database may support at most 300 connections for this service across the entire deployment. With 10 replicas, each replica cannot arbitrarily configure 300 permits. Local budgets must account for maximum replica count, other pools, and reserves for jobs/monitoring/admin.

Initial estimate:

~~~text
local permit budget
    <= service-wide concurrency budget / maximum replica count
~~~

This is a simple upper bound that does not account for dynamic allocation or uneven replica workloads. If autoscaling adds instances, total permits scale up accordingly. Enforcing an exact global cap requires distributed quota/coordination or dependency-side limits; an in-JVM Semaphore applies only within a single process.

## 15. Sizing waiter capacity by latency and memory budgets

Waiter limits should not be picked purely from maximum thread count. Each waiter may retain a request context, payload, tracing span, security context, and other objects.

Consider:

- Maximum waiting callers.
- Target wait duration.
- Payload/request context size.
- Platform threads vs. virtual threads.
- Deadlines and SLAs.
- Burst arrival rate.
- Likelihood of callers retrying after rejection.

A large waiting queue can retain many expired requests. If remaining deadlines are typically 100 ms, do not let callers wait 5 seconds just because heap space remains.

## 16. Estimating waiter count with Little's Law

In steady state, Little's Law states:

~~~text
average waiters = arrival rate x average wait time
~~~

For example, if 200 callers/second need permits and average wait time is 100 ms:

~~~text
200 x 0.1 = 20 average waiters
~~~

This is the steady-state average, not safe burst capacity. Measure p95/p99 wait times, arrival distributions, and permit hold durations. The waiter cap should absorb short bursts while still rejecting before backlogs exhaust threads/heap or breach deadlines.

## 17. Fair Semaphores and starvation

`Semaphore` has a constructor accepting a `fair` flag:

~~~java
Semaphore fairPermits = new Semaphore(20, true);
Semaphore nonFairPermits = new Semaphore(20, false);
~~~

A fair Semaphore prioritizes longer-waiting callers in its internal queue when acquire operations contend. This reduces starvation but typically adds overhead and reduces throughput compared to non-fair mode in some workloads.

Fairness does not mean all APIs are strictly FIFO. Untimed `tryAcquire()` calls can acquire permits ahead of the fairness queue. If strict ordering is required, select APIs and queue structures with matching semantics.

## 18. Avoiding deadlocks from nested acquires

Semaphores are not reentrant. If an operation holding a permit calls a helper that acquires the same Semaphore, it may block waiting for the permit it already holds.

For instance, consider a Semaphore with 10 permits; 10 operations each hold one permit and each performs a nested acquire for one more. Zero permits remain, so all 10 operations wait forever and cannot finish to release their first permit.

Avoid nested acquisitions on the same gate. If multiple resources are needed, determine total required permits upfront or enforce a consistent acquisition order. When acquiring multiple permit types, always follow a single global ordering across the system to prevent resource-ordering deadlocks.

## 19. Weighted permits for varying work costs

A Semaphore can acquire/release multiple permits at once. This helps when one operation consumes more capacity units than another.

~~~java
int weight = estimateCost(request);

if (weight <= 0 || weight > totalCapacity) {
    throw new IllegalArgumentException("Invalid request weight");
}

permits.acquire(weight);
try {
    processLargeRequest(request);
} finally {
    permits.release(weight);
}
~~~

Permits can represent memory budget units or downstream slots. However, weight estimates must be consistent and the exact number of acquired permits must be released. Heavy-weight requests can suffer starvation if small requests continually grab permits first; consider fairness and scheduling.

## 20. A Semaphore is not a business-ordered queue

A Semaphore only controls how many callers enter a processing region. It does not store task payloads, guarantee business processing order, or provide durability.

If FIFO, priority, retry, or persistent queuing is required, use an appropriate queue/broker. You can combine a bounded queue with a Semaphore:

- The queue manages pending tasks and ordering.
- Workers take tasks from the queue.
- The Semaphore limits how many workers/tasks enter the dependency.
- When permits are unavailable, workers perform bounded waits or tasks stay in the queue per design.

Avoid having both a queue and a Semaphore form two unobservable waiting lines. Pick one layer to own the backlog and set explicit capacities at each layer.

## 21. Integration with ThreadPoolExecutor

Two distinct placement strategies exist:

**Acquire before submit:** permits bound total admitted tasks, including tasks waiting in the executor queue and running tasks. This bounds total in-flight work, though callers may wait or get rejected before submission.

**Acquire inside worker:** permits limit only tasks actively using the dependency. However, the executor queue can still accumulate pending tasks, requiring a separate bounded queue.

When acquiring before submit, tasks rejected by the executor must return their permits immediately. Tasks removed before running or returned by `shutdownNow()` also require permit cleanup; tasks that have started must release in `finally`. Never use `DiscardPolicy`/`DiscardOldestPolicy` without notification and cleanup for dropped tasks.

## 22. Example: acquire before submit and cleanup on rejection

~~~java
void submit(
        ThreadPoolExecutor executor,
        Semaphore inFlight,
        Runnable operation) {

    if (!inFlight.tryAcquire()) {
        throw new RejectedExecutionException(
                "In-flight capacity is full");
    }

    AtomicBoolean started = new AtomicBoolean();

    Runnable wrapped = () -> {
        started.set(true);
        try {
            operation.run();
        } finally {
            inFlight.release();
        }
    };

    try {
        executor.execute(wrapped);
    } catch (RejectedExecutionException rejected) {
        if (started.compareAndSet(false, true)) {
            inFlight.release();
        }
        throw rejected;
    }
}
~~~

This example simplifies the race between submission and executor shutdown; `started` merely illustrates distinguishing unstarted tasks from running tasks. In production, use an atomic `TaskLease`/`TaskState` with `QUEUED`, `RUNNING`, `CANCELLED`, and `RELEASED` states to guarantee exactly one side returns the permit.

When `shutdownNow()` returns pending tasks, the coordinator must run cleanup for each unstarted task. Never release permits for running tasks; workers remain responsible for releasing in `finally`.

## 23. Asynchronous tasks must transfer permit ownership

With `CompletableFuture` or callbacks, the submit method may return before the operation completes. Releasing the permit immediately when the method returns leaves the real operation uncovered by the concurrency gate.

Hold the lease until the future completes:

~~~java
if (!permits.tryAcquire()) {
    throw new RejectedExecutionException("Capacity is full");
}

PermitLease lease = new PermitLease(permits);

CompletableFuture<Response> source;
try {
    source = client.callAsync(request);
} catch (RuntimeException failure) {
    lease.close();
    throw failure;
}

source.whenComplete((result, error) -> lease.close());
return source;
~~~

This example assumes `callAsync()` returns a future representing the entire resource usage duration. If the future completes before the response body is consumed/closed, the permit must be held longer until the body lifecycle finishes. If the future a caller can cancel is merely an early-completing wrapper, attach the lease to the actual completion signal of the operation/transport rather than that wrapper.

If a caller cancels the future, verify whether cancellation stops the underlying operation or merely stops waiting. Only release the permit when the operation no longer occupies the capacity represented by the permit.

## 24. Do not block event loops waiting for permits

An event loop typically handles many connections or channels on a single thread. Calling `acquire()` or timed `tryAcquire()` and blocking the event loop stalls other connections on the same loop.

For event-loop/reactive code:

- Prefer asynchronous admission.
- Use non-blocking `tryAcquire()` and reject/defer per contract.
- Use reactive backpressure or bounded async queues.
- Never call blocking semaphore waits on event-loop threads.
- Set timeouts and cancellation for asynchronous waiters.
- Clean up waiter state when subscriptions are cancelled.

If an API must block, offload to a bounded worker thread pool while still enforcing a waiter cap. Never use an event loop as a permit waiting line.

## 25. Virtual threads do not make unbounded waiters free

Virtual threads lower the cost of blocking waits compared to platform threads in many cases; when parking on compatible synchronizers, virtual threads unmount from carrier threads.

However, each waiter still retains objects, stack state, request contexts, payloads, deadlines, and associated references. Millions of waiting virtual threads can still cause severe heap pressure, GC overhead, and high latency.

Waiter limits remain necessary even with virtual threads. Virtual threads improve thread utilization; they do not replace admission control or bounded queues.

## 26. Cancellation and shutdown while callers wait for permits

When a request is cancelled or the service begins shutting down, waiters should not wait until timeout if they can stop early.

Ensure:

- Waiters are interrupted or receive cancellation signals.
- Waiter slots are returned in `finally`.
- Callers do not execute the operation after cancellation wins.
- If a permit is granted concurrently with cancellation, the permit is returned exactly once.
- Waiter slots are not held while operations execute.
- Shutdown rejects new waiters and wakes/terminates existing waiters per policy.

Races between successful acquisition and cancellation require an atomic state transition or lease wrapper so only one branch owns the final permit.

## 27. Multiple semaphores for multiple dependencies

A service may need separate limits for databases, HTTP downstreams, and CPU-heavy tasks:

~~~java
Semaphore databasePermits = new Semaphore(20);
Semaphore paymentPermits = new Semaphore(12);
Semaphore imageWorkPermits = new Semaphore(4);
~~~

Separating gates prevents a slow dependency from exhausting concurrency for other dependencies. Each gate has its own waiter budget, timeouts, and metrics.

If an operation must hold multiple permits at once, establish a uniform acquisition order and bound hold times. Never hold a database permit while waiting for a payment permit if they can be acquired in separate phases; avoid occupying one dependency's resources before you are ready to use them.

## 28. Permit counts must tie to concrete resource budgets

Do not choose permit counts purely from CPU or thread counts. Tie each gate to real limits:

- Database: connection budget allocated to the service.
- HTTP downstream: concurrent requests/streams the dependency can sustain.
- File I/O: file descriptors and IOPS capacity.
- CPU work: concurrent operations matching CPU quota.
- Buffer processing: total in-flight bytes, not just buffer count.
- Native operations: process/container handle or memory limits.

If operations vary widely in cost, use weighted permits or separate classes. Define clearly what capacity unit a single permit represents.

## 29. Permit leaks and permit inflation

Two opposite bugs:

- **Permit leak:** acquire succeeds, but release never runs due to exceptions, timeouts, cancellation, or dropped tasks. Capacity shrinks over time and the system rejects despite free resources.
- **Permit inflation:** releasing multiple times or releasing without acquiring. Available permits exceed the initial cap and concurrency breaches its limit.

Common causes:

- Release not inside `finally`.
- Releasing in both a timeout callback and a worker's `finally`.
- Executor rejects, but wrapper fails to return the permit.
- Tasks removed/`shutdownNow` without cleaning up pending permits.
- Retries create new leases while forgetting to close old leases.
- Callers directly release permits instead of closing the owning lease.

Pair acquire/release using leases and state machines. Never rely on `availablePermits()` to self-correct permit counts in production; it cannot reveal which owner holds which permit.

## 30. Fairness, throughput, and tail latency

Fair Semaphores can reduce starvation but may lower throughput due to stricter ordering coordination. Non-fair mode allows arriving callers to acquire permits ahead of older waiters, improving throughput while lengthening waits for some waiters.

Choose according to goals:

- Interactive workloads needing bounded p99 wait may favor fairness.
- High-throughput workloads can accept non-fair mode if deadlines and waiter caps exist.
- Multi-tenant systems need separate quotas so one tenant cannot occupy all waiter slots.
- Priority work needs queues/schedulers with explicit semantics, not Semaphore fairness.

Measure actual p50/p95/p99 wait times and starvation before deciding.

## 31. Metrics to monitor

A gate should expose metrics for both permits and waiters:

| Metric | Meaning |
|---|---|
| `gate_permits_total` | Total configured permits |
| `gate_permits_available` | Available permits |
| `gate_active_operations` | Operations holding permits |
| `gate_waiters` | Callers waiting for permits |
| `gate_waiter_capacity` | Maximum waiter slots |
| `gate_waiter_rejected_total` | Callers rejected because waiter slots are full |
| `gate_acquire_timeout_total` | Timed out waiting for permit |
| `gate_acquire_wait_seconds` | Time from request to acquire |
| `gate_permit_hold_seconds` | Time permit is held |
| `gate_interrupted_total` | Interrupted waiters |
| `gate_cancelled_total` | Cancelled waiters/operations |
| `gate_permit_release_errors_total` | Release errors or state imbalances |
| `gate_active_after_shutdown` | Permits/operations still held at shutdown |

Metric names are suggestions. `Semaphore.getQueueLength()` is only an estimate of waiting threads and should not be used for admission control. Use `waiterSlots` for actual bounding; instrument acquire/release to track active counts.

Use low-cardinality labels such as dependency, gate name, and outcome. Do not attach request IDs or user IDs to metric labels.

## 32. Diagnosing gate saturation

| Observation | Investigation direction |
|---|---|
| Available permits = 0, waiters rising | Concurrency hitting limit |
| Waiter slots full, rejections rising | Slow downstream or admission budget too small |
| Permit hold time rising | Operations holding resources long or blocked |
| High acquire wait, low hold time | Bursts or fairness/arrival patterns |
| Active count fails to drop after errors | Permit leak or unfinished tasks |
| Available permits exceed initial total | Extra releases / permit inflation |
| High waiters, low CPU | Likely waiting on I/O or dependencies |
| Gate saturated alongside pool saturation | Permit cap may exceed pool capacity |
| Low gate active, high executor queue | Tasks queuing at executor before acquiring permits |

Do not raise permit counts simply because waiter rejections increase. First check dependency latency, connection pools, task hold times, and total resource budgets.

## 33. Testing semaphores and waiter bounds

A lifecycle test suite should cover:

1. When permits are free, callers acquire immediately.
2. When permits are exhausted, callers wait within `waiterSlots`.
3. When `waiterSlots` is full, new callers are rejected.
4. When a permit is released, a waiting caller resumes.
5. When timed wait expires, the waiter slot is released.
6. On interrupt/cancellation while waiting, the waiter slot is released.
7. When an operation throws an exception, the active permit is released.
8. On executor rejection, permits acquired pre-submit are released.
9. When pending tasks are removed or `shutdownNow` runs, permits are cleaned up once.
10. When a running task is cancelled, permits are released only after the operation stops using resources.
11. Concurrent acquire/release never pushes available permits past capacity.
12. Shutdown rejects new waiters and terminates existing waiters per policy.

Use `CountDownLatch`, `CyclicBarrier`, or test schedulers to control ordering. Avoid using `Thread.sleep()` as proof that a queue is full or a task has stopped.

## 34. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using only one Semaphore | Waiters can grow unbounded | Add `waiterSlots` |
| Using unbounded `acquire()` | Threads and request contexts held indefinitely | Timed `tryAcquire` bounded by deadline |
| Using `getQueueLength()` for admission | Races and approximate counts | Use dedicated waiter permits |
| Releasing on all branches without state | Double release / permit inflation | `PermitLease` or state machine |
| Not releasing on executor rejection | Permit leak | Clean up on submit failure |
| Releasing immediately on future timeout | Operation may still be running | Wait until owner truly ends |
| Blocking event loop | Multiple connections on loop stall | Async admission or reject |
| Removing waiter limits for virtual threads | Heap and contexts still grow | Bounded waiter capacity |
| Using local semaphore as global quota | Total concurrency scales with replicas | Partition replica budgets or distributed quota |
| Nested acquire on the same gate | Deadlock holding permit while waiting | Avoid reentrant acquisition |
| Caching permit counts from `availablePermits` | Decisions based on stale snapshots | Use atomic acquire APIs |
| Not tracking hold time | Hard to spot operations holding capacity | Histogram of permit hold duration |

## 35. Semaphore gate design workflow

1. **Choose the resource to protect:** database, downstream, CPU, file, buffer, or native operation.
2. **Define one permit:** one operation, one connection, or a weighted capacity unit.
3. **Calculate active capacity:** from dependency budgets, replica counts, and reserves.
4. **Set waiter capacity:** from latency, heap/thread budgets, and bursts.
5. **Choose admission policy:** immediate reject or timed wait.
6. **Attach deadlines:** waiters must not wait longer than remaining request budget.
7. **Define leases:** successful acquire creates ownership; close returns permit once.
8. **Handle async:** permits live until operations truly complete.
9. **Handle cancellation/shutdown:** waiter slots, pending tasks, and active operations have separate cleanup.
10. **Instrument and load test:** active counts, waiters, acquire wait, hold time, rejections, and permit balance.

## 36. Review checklist

- [ ] Semaphore bounds the right resource and concurrency needing protection.
- [ ] Active permits and waiter slots are clearly separated.
- [ ] Waiter count has a finite limit.
- [ ] Callers exceeding waiter capacity are rejected per contract.
- [ ] Timed waits do not exceed request deadlines.
- [ ] Event loops or threads needed to release permits are never blocked.
- [ ] Waiter slots are released on successful acquire, timeout, interrupt, or cancel.
- [ ] Active permits create leases only after successful acquisition.
- [ ] Permits are released once on success, exception, and cancellation.
- [ ] Async permits live until operations truly finish.
- [ ] Executor reject/remove/`shutdownNow` paths clean up permits for unstarted tasks.
- [ ] Queue capacity and in-flight budgets are calculated separately.
- [ ] Fairness matches latency/starvation requirements.
- [ ] No nested acquires cause deadlocks.
- [ ] Local permit counts account for replicas and total resource budgets.
- [ ] Metrics track active, available, waiters, timeouts, rejections, and hold times.
- [ ] Tested for saturation, bursts, interruption, cancellation, and shutdown.

A Semaphore caps the number of operations permitted to use a resource; `waiterSlots` caps the number of callers allowed to wait for a permit. Both limits must pair with timeouts/deadlines and ownership cleanup: release the waiter slot right after acquiring or when waiting fails, keep the active permit until the operation truly finishes, and release exactly once across all error/cancel/reject paths. When active concurrency, pending waiters, and permit hold times are all observable, the system can reject excess load early without letting waiting lines consume unbounded threads and heap.
