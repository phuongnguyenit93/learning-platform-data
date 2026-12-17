# Semaphore and the Rule of Releasing Permits on Every Execution Path

## 1. Permits Are Part of the Resource Lifecycle

Semaphores are commonly used to limit the number of tasks entering a processing region or using a bounded-capacity resource concurrently. Each permit represents one unit of capacity. A task must acquire a permit before starting the protected section and release the permit after that section ends.

The easiest place to make a mistake is not the `acquire()` call itself, but every exit path afterward. A task can complete normally, throw an exception, be interrupted, time out, be cancelled, be rejected before running, or complete via an asynchronous callback. Once a permit is acquired, every exit path must ensure the permit is released exactly once.

In the RUNTIME_RESOURCE_MANAGEMENT module, this rule relates to managing CPU, heap, off-heap memory, threads, files, sockets, connection pools, and buffers. A forgotten permit release gradually reduces capacity even after the underlying resource is freed. An over-released permit can allow more tasks to enter than the designed limit, overloading the resource.

This lesson focuses on Semaphore and the rule of releasing permits on every execution path, including:

- The invariant between configured, acquired, and released permits.
- Safe use of `acquire()`, `tryAcquire()`, and timeouts.
- The role of `finally` and `try-with-resources`.
- Handling multiple permits, exceptions, interruption, and cancellation.
- Handing off permits in asynchronous tasks.
- Releasing permits at the right moment relative to closing connections, buffers, or native handles.
- Testing and observing permit leaks, over-releases, and starvation.

## 2. How Does a Semaphore Differ from a Lock?

A lock usually guarantees that at any given moment only one thread owns the critical section. A semaphore manages a count of permits and can allow multiple tasks to enter the protected region concurrently.

Example:

    Semaphore databaseSlots = new Semaphore(20);

Up to 20 tasks can hold permits simultaneously. Subsequent tasks must wait or be rejected depending on which API is called.

Semaphores are suitable for bounding concurrency or the number of borrowable resources. They do not automatically protect shared data consistency. If multiple threads mutate a `HashMap`, a 20-permit semaphore does not prevent race conditions; a lock, concurrent data structure, or another synchronization protocol is required.

An important difference is that `Semaphore` does not bind a permit to the acquiring thread. Thread A can acquire and Thread B can release. This is useful for async completion, but it also means the JVM cannot automatically detect who is releasing a permit incorrectly.

## 3. Invariant: Every Acquired Permit Must Be Released Exactly Once

Suppose a semaphore is initialized with N permits. At any point in time, remaining available permits can be expressed as:

    Permits available
      = Initial permits
      + Successful releases
      - Successful acquires

Without `drainPermits` or special resizing calls, available permits should align with the number of operations currently holding permits.

Two opposite failure modes:

- **Permit leak / under-release:** a task acquires successfully but fails to release on an exit path. Available capacity steadily shrinks and the system can stop accepting work even when real resources are free.
- **Over-release:** a task releases without acquiring or releases multiple times. Permit count can exceed the initial capacity and admission control loses effect.

`Semaphore` does not validate acquire/release pairing by owner. Therefore, code must be designed so permit release is tied to explicit ownership state.

### 3.1. Rules to uphold

1. Release only after a successful acquire.
2. Every successful acquire has exactly one matching release.
3. If acquire fails due to timeout or interruption, do not release.
4. If work throws an exception after acquire, still release.
5. If the operation is asynchronous, release only when the operation actually finishes or has freed the protected resource.
6. Never let two completion branches both release the same permit.
7. Never release before the corresponding resource lifecycle completes.

Rules 5 and 7 are especially important: a caller timeout does not necessarily mean the background operation has stopped.

## 4. Basic Pattern: `acquire` and `finally`

The simplest, easiest-to-audit pattern places `acquire` before `try/finally` and `release` inside `finally`:

    slots.acquire();
    try {
        performWork();
    } finally {
        slots.release();
    }

If `acquire()` returns normally, the permit was obtained and `finally` will execute whether `performWork()` finishes normally or throws an exception.

If `acquire()` throws `InterruptedException` before obtaining a permit, execution never enters the `try` block so `release` is not called. This is why you should not place an unconditional `release` inside a `finally` block that also wraps `acquire`.

This pattern is the default choice for synchronous tasks with a single permit and a clear single owner.

### 4.1. Do not put `acquire` inside `try` with unconditional `release`

Pattern prone to over-release:

    try {
        slots.acquire();
        performWork();
    } finally {
        slots.release();
    }

If `acquire()` is interrupted before obtaining a permit, `finally` still runs and releases a permit that was never acquired. The semaphore capacity can grow beyond design limits.

If `acquire` must be inside `try` due to method structure, track acquisition state explicitly:

    boolean acquired = false;
    try {
        slots.acquire();
        acquired = true;
        performWork();
    } finally {
        if (acquired) {
            slots.release();
        }
    }

The `acquired` flag is unnecessary when the pre-`try/finally` acquire pattern can be used. The flag is useful when acquisition logic has multiple branches needing explicit state tracking.

## 5. `tryAcquire` and Timeout: Release Only on Success

`tryAcquire()` can return `false` when no permit is available. `tryAcquire(timeout, unit)` returns `false` if the wait time expires without acquiring a permit.

Example:

    if (!slots.tryAcquire(100, TimeUnit.MILLISECONDS)) {
        throw new ServiceBusyException();
    }

    try {
        performWork();
    } finally {
        slots.release();
    }

In this example, if `tryAcquire` returns `false`, execution exits before the `try/finally` block, so `release` is not called. If it returns `true`, the permit was acquired and `finally` guarantees release.

If a more general structure is needed:

    boolean acquired = false;
    try {
        acquired = slots.tryAcquire(100, TimeUnit.MILLISECONDS);
        if (!acquired) {
            return fallbackResult();
        }

        return performWork();
    } finally {
        if (acquired) {
            slots.release();
        }
    }

Do not check `availablePermits()` to decide whether work can proceed and then call `acquire`. That value is only a point-in-time snapshot; another thread may take the permit right after the read. `tryAcquire` is an atomic check-and-acquire operation.

## 6. Interruption Before and After Acquire

`Semaphore.acquire()` and `tryAcquire(timeout, unit)` can throw `InterruptedException`. If an exception occurs while waiting and the call does not return successfully, the task does not own a permit.

Example:

    try {
        slots.acquire();
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        return;
    }

    try {
        performWork();
    } finally {
        slots.release();
    }

After a successful acquire, work may proceed and later be interrupted. In that case `finally` must still release the permit.

If `performWork()` throws `InterruptedException`, `finally` executes before the exception propagates out:

    slots.acquire();
    try {
        performInterruptibleWork();
    } finally {
        slots.release();
    }

Do not catch `InterruptedException` and ignore it. If it cannot be rethrown, restore the interrupt flag via `Thread.currentThread().interrupt()` and exit or transition to an appropriate cancellation state.

With virtual threads, waiting on a semaphore can often park the virtual thread instead of pinning a carrier thread for the whole wait. Even so, waiters still retain contexts and heap data; bounding wait times and active request counts remains necessary.

## 7. `try-with-resources` and `PermitLease`

When there are multiple processing branches or when a permit must be passed across methods, you can wrap the permit in a lease implementing `AutoCloseable`. The lease is created only after a successful acquire, and `close()` releases the permit.

Illustrative example:

    final class PermitLease implements AutoCloseable {
        private final Semaphore semaphore;
        private final AtomicBoolean closed = new AtomicBoolean();

        private PermitLease(Semaphore semaphore) {
            this.semaphore = semaphore;
        }

        static PermitLease acquire(Semaphore semaphore)
                throws InterruptedException {
            semaphore.acquire();
            return new PermitLease(semaphore);
        }

        static PermitLease tryAcquire(
                Semaphore semaphore,
                long timeout,
                TimeUnit unit
        ) throws InterruptedException {
            if (!semaphore.tryAcquire(timeout, unit)) {
                return null;
            }
            return new PermitLease(semaphore);
        }

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) {
                semaphore.release();
            }
        }
    }

Callers can use:

    try (PermitLease ignored = PermitLease.acquire(slots)) {
        performWork();
    }

`try-with-resources` calls `close()` when the block exits, even if the body throws an exception. `AtomicBoolean` makes `close()` on the same lease idempotent, meaning calling it multiple times releases only once.

This is an application-defined abstraction, not a built-in JDK class. Review carefully if a lease represents multiple permits, can be handed off across threads, or needs additional resource cleanup. Idempotent `close` cannot fix bugs where code creates two leases for a single acquire or calls `semaphore.release()` directly outside the lease.

### 7.1. `PermitLease` for multiple permits

If an operation acquires k permits via `acquire(k)`, the lease must remember k precisely and call `release(k)` exactly once. Do not infer the count at close time from `availablePermits()`, because that is global semaphore state, not the number of permits owned by this lease.

## 8. Integrating Permits with Connections, Buffers, and Native Handles

Permits are often used to guard another resource. Release timing must match the permit's meaning.

### 8.1. Permit representing active operations

If a semaphore bounds executing queries, hold the permit for the entire duration the query uses the connection. Once the query finishes and the connection is returned to the pool, release the permit.

    querySlots.acquire();
    try {
        try (Connection connection = dataSource.getConnection()) {
            executeQuery(connection);
        }
    } finally {
        querySlots.release();
    }

This structure guarantees the connection is closed/returned before the permit is released.

### 8.2. Permit representing a resource slot in a pool

If a permit represents an active buffer or native context, release only once the resource has been returned to the pool or safely destroyed. If `close` fails and the resource remains held, mark/quarantine or destroy the resource per contract before returning the slot.

Distinguish two meanings:

- Concurrency permit: once the operation is no longer running, the permit can be returned.
- Resource-slot permit: the slot is returned only when the resource actually returns to the pool or is disposed of.

A semaphore does not automatically know whether the resource has been returned. The owner must define clear semantics.

### 8.3. Do not hold permits longer than the protected region

If a query has closed its connection but the code continues serializing the response or calling another dependency before releasing, the permit is held longer than necessary. This lowers throughput.

Scope `try/finally` tightly around the resource or operation the permit represents. Do not wrap unrelated steps.

## 9. Multiple Permits and Avoiding Partial Allocation

`Semaphore` supports `acquire(n)` to acquire multiple permits atomically:

    int units = estimateBufferSlots(payload);
    slots.acquire(units);
    try {
        processBatch(payload);
    } finally {
        slots.release(units);
    }

If `acquire(units)` succeeds, all permits are acquired. If interrupted before succeeding, the call does not leave partial permits acquired by the caller.

Do not manually write a loop acquiring one permit at a time while holding already-acquired permits while waiting for the rest:

    for (int i = 0; i < units; i++) {
        slots.acquire();
    }

Partial acquisition can leave a task holding part of capacity indefinitely while waiting for the remainder. Multiple tasks doing this can deadlock or severely degrade capacity.

If an operation needs multiple permit types, define a uniform acquisition order across all code paths and use timeouts/deadlines. Whenever possible, consolidate policy into a single admission controller to avoid multi-layer waits that are hard to analyze.

## 10. Async Operations: Transferring Permit Ownership to the Completion Owner

In asynchronous tasks, the calling thread may return before the operation actually completes. If a permit guards a background operation, do not release it merely because the `submit` method returned.

Unsafe example:

    slots.acquire();
    try {
        client.sendAsync(request);
    } finally {
        slots.release();
    }

The permit is returned immediately after sending the request, while the remote operation is still running. Many more requests can enter and exceed the concurrency budget.

Tie the lease to completion instead:

    PermitLease lease = PermitLease.acquire(slots);

    try {
        client.sendAsync(request)
            .whenComplete((result, error) -> {
                try {
                    recordCompletion(result, error);
                } finally {
                    lease.close();
                }
            });
    } catch (RuntimeException submitFailure) {
        lease.close();
        throw submitFailure;
    }

This example assumes `sendAsync` throws synchronously if it cannot register the operation, and when returning a `CompletionStage`, the completion callback is invoked exactly once by contract. If the API may fail to complete or skip callbacks on cancellation, add a dedicated timeout/reaper mechanism and terminal state tracking.

### 10.1. A lease needs a single owner

When handing off a lease to a callback, permit ownership moves from the submitting thread to the operation's lifecycle. The submitting thread must not close the lease immediately after successful registration.

Exit paths can include:

- Successful completion.
- Completion with error.
- Synchronous submit failure.
- Timeout.
- Confirmed cancellation.
- Application shutdown.

All these paths must coordinate so only one path closes the lease. `AtomicBoolean` or a state machine can guarantee exactly-once close.

### 10.2. Callbacks and timeouts can race

Suppose a timeout handler and a completion callback execute nearly simultaneously. If both call `semaphore.release()` directly, the permit can be returned twice.

A `PermitLease` with idempotent `close()` protects against double release. However, you must also determine whether the operation has genuinely stopped. A caller timeout may only stop waiting for the result; it does not necessarily stop an underlying HTTP request, native call, or database operation.

If the operation is still using the resource, hold the permit until confirmation that the operation has ended or the resource has been safely reclaimed. Do not treat a `Future` timeout as automatic proof that background work has stopped.

## 11. Cancellation Before Start and During Execution

There are two distinct situations:

- **Task not yet started:** if a permit was acquired before submission, the task may be cancelled from the queue and never reach `finally`. The permit must be released by the task's cancel/cleanup path.
- **Task running:** the task must respond to interrupt/cancellation. The permit is released only once the operation stops and the resource is freed per contract.

One way to reduce risk is acquiring the permit inside the task right before using the resource, rather than acquiring on the submitting thread before enqueuing. That way, a task cancelled before starting owns no permit.

If capacity must be reserved before submission, bind a lease to the task object. Executor rejection, pre-start task cancellation, and task completion must all reference that same lease, with idempotent `close`.

Do not assume `Future.cancel(true)` always stops native operations or I/O. Cancellation is a signal; code and dependencies must actively support stopping.

## 12. Cleanup Can Throw Exceptions

With `try-with-resources`, Java guarantees `close()` is invoked when exiting the block. If the body already threw an exception and `close()` also throws, the exception from `close` is normally recorded as a suppressed exception on the primary exception.

If permit release sits in an outer `finally` outside `try-with-resources`, `finally` still runs when `close` throws:

    slots.acquire();
    try {
        try (Connection connection = dataSource.getConnection()) {
            executeQuery(connection);
        }
    } finally {
        slots.release();
    }

This fits when the permit represents operation concurrency. If the permit represents a resource-pool slot, handle `close` failures so a broken resource does not return to the pool as healthy.

Do not silently swallow cleanup exceptions. Log/metric them, mark broken resources, and evict them from the pool via the proper API. Still ensure the concurrency-gate permit is released once the operation is no longer using that slot.

## 13. Multiple Semaphores and Acquire/Release Ordering

An operation may require permits from several limits: database, tenant, native worker, and outbound HTTP. If code paths acquire them in different orders, deadlocks or unnecessary permit retention can occur.

Example:

- Flow A acquires a database permit and waits for a native permit.
- Flow B acquires a native permit and waits for a database permit.

If only one permit of each type remains, A and B can deadlock waiting on each other.

Principles:

1. Define a global acquisition order and apply it consistently.
2. Use timeouts/deadlines when acquiring the second permit.
3. If a later acquisition fails, release previously acquired permits.
4. Hold each permit only across the scope of the resource it protects.
5. Avoid calling dependencies or waiting on callbacks while holding unnecessary permits.

Example acquiring multiple permit types with rollback:

    boolean tenantAcquired = false;
    boolean databaseAcquired = false;

    try {
        tenantSlots.acquire();
        tenantAcquired = true;

        databaseSlots.acquire();
        databaseAcquired = true;

        executeQuery();
    } finally {
        if (databaseAcquired) {
            databaseSlots.release();
        }
        if (tenantAcquired) {
            tenantSlots.release();
        }
    }

Releasing in reverse order of acquisition makes nesting explicit. If the second `acquire` is interrupted, `finally` still releases the previously acquired tenant permit.

## 14. Permit Leaks and Over-Release: Operational Signals

### 14.1. Permit leaks

Signals may include:

- `availablePermits` steadily drops and does not recover after load subsides.
- Active operations are low, yet new requests time out on `acquire`.
- Semaphore utilization stays at 100% after an error or deployment.
- Certain exception/cancel paths show higher acquire counts than release counts.
- Throughput drops even though downstream dependencies still have capacity.

Common causes are releases missing from `finally`, tasks cancelled before running, callbacks never completing, or code transferring permits to async owners while omitting cleanup.

### 14.2. Over-release

Signals:

- `availablePermits` exceeds the initial configured value on a semaphore whose capacity was not intentionally increased.
- Operations inside the protected region exceed the designed limit.
- Dependency overloads despite a semaphore supposedly guarding it.
- Two completion paths both release the same lease.
- `finally` releases even when `tryAcquire` returned `false` or `acquire` was interrupted.

`Semaphore` allows releasing past the acquired count; this is an application logic bug and does not necessarily throw an exception.

### 14.3. `availablePermits` is not enough for diagnosis

`availablePermits` is only a snapshot. It does not reveal who holds permits, how long they are held, or how many waiters exist. Instrument at a wrapper:

- Successful acquire count.
- Acquire timeout/rejection count.
- Release count.
- Permit wait duration.
- Permit hold duration.
- Active operation count.
- Unclosed lease count.
- Double-close or duplicate exit path count.

Do not expose usernames or sensitive data in high-cardinality metric labels.

## 15. Testing Every Execution Path

A test checking only the happy path is insufficient to prove permits are released properly. Test every exit path type.

| Scenario | Expected outcome |
|---|---|
| Operation succeeds | Permit released once |
| Operation throws RuntimeException | Permit released once |
| Operation throws checked exception | Permit released once |
| `acquire` interrupted while waiting | No permit released |
| `tryAcquire` times out returning `false` | No permit released |
| Operation interrupted after acquire | Permit released after operation exits |
| Resource `close` throws exception | Concurrency permit still released in `finally` |
| Async submit throws synchronously | Lease is closed |
| Async completion succeeds/fails | Lease closed exactly once |
| Timeout and completion race | Only one release; resource not closed while still in use |
| Task cancelled before starting | Reserved permit cleaned up |
| Task cancelled while running | Permit released only after operation stops |
| Multi-permit `acquire` interrupted | Leaves no partial permits acquired |
| Second semaphore `acquire` fails | First permit is released |

### 15.1. Conservation checks in tests

For a semaphore initialized with N permits once tests ensure all tasks have finished, verify the final permit count equals N. Also verify successful acquire and release counters:

    successfulAcquires == successfulReleases

Run this check when no operations are executing and no leases remain open. If tasks are still running, a permit count below N can be a valid transient state.

### 15.2. Stress testing and fault injection

Run many tasks concurrently while intentionally injecting exceptions, timeouts, interrupts, rejections, and cancellations. After workload stops and all operations complete, verify:

- Permit count returns to baseline.
- No leases remain open.
- No operation uses resources after its permit was released.
- No operations exceed the concurrency limit.
- No tasks hang holding permits indefinitely.

Do not rely solely on `availablePermits()` while load is running to conclude a leak; cross-check active operations and open leases.

## 16. Common Mistakes

1. Placing `acquire` inside `try` and calling `release` unconditionally in `finally`.
2. Releasing even when `tryAcquire` returned `false`.
3. Failing to release when the operation throws an exception.
4. Catching `InterruptedException` and continuing without restoring interrupt status or exiting.
5. Releasing the permit immediately on caller timeout while the background operation keeps running.
6. Acquiring before submitting a task without cleaning up if the executor rejects or the task is cancelled before starting.
7. Having both a callback and a timeout handler call `semaphore.release()` directly.
8. Releasing before connections, buffers, or native handles are returned.
9. Using `availablePermits()` to check capacity before calling `acquire`.
10. Acquiring multiple permits one by one and holding partial permits while waiting for the rest.
11. Acquiring multiple semaphores in inconsistent orders.
12. Using a multi-permit semaphore as a lock to protect shared data.
13. Assuming `Semaphore` automatically detects over-releases or permit leaks.
14. Testing only the success path while skipping exceptions, timeouts, and cancellation.
15. Reusing one lease for multiple acquires or creating multiple leases for the same permit.
16. Not measuring permit hold duration and missing operations that hold capacity too long.

## 17. Review Checklist

Before deploying semaphore code to production, confirm:

- Permits clearly represent a specific operation, connection slot, buffer slot, or resource.
- `acquire` sits right before the bounded region.
- Release occurs only after a successful acquire.
- Every exit path after acquire passes through `finally` or `lease.close()`.
- `tryAcquire` returning `false` and `InterruptedException` before acquire never trigger release.
- Each successful acquire matches exactly one release.
- Resources are closed/returned before release when permits protect resource slots.
- Async operations hold leases until actual completion.
- Timeouts/cancellations do not release while native/I/O operations are still running.
- Submit rejections and cancel-before-start perform cleanup.
- Idempotent leases are used when multiple completion paths can race.
- Multi-permit acquires use atomic APIs and release the exact acquired count.
- Multiple semaphores have a consistent acquisition order.
- Permits are not held while waiting on unrelated work.
- Metrics exist for acquires, releases, wait time, hold time, rejections, and open leases.
- Tests cover success, exceptions, interruption, timeouts, cancellation, rejection, and races.
- Stress tests verify capacity limits are never exceeded.

A semaphore can protect capacity only if permit lifecycles match the lifecycles of bounded operations or resources. Acquire once, assign ownership clearly, and release exactly once on every exit path. For synchronous code, `finally` is a simple and reliable guard; for asynchronous code, a lease with an explicit lifecycle and completion owner prevents both permit leaks and over-releases.
