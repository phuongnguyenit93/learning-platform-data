# Avoiding Double Return, Lost Returns, and Retaining Resources in Callbacks

Non-JDBC resource pools typically allow multiple tasks to borrow and return an expensive or scarce object: a buffer, client, channel, session, native handle, worker, or resource wrapper. Pools enable reuse and limit physical resources, yet work properly only when every borrow has one owner and exactly one termination of ownership.

Three lifecycle bugs easily break pool correctness: **double return**, **lost returns**, and **retaining resources too long in callbacks**. Double return can place the same resource into the idle queue twice and hand it to two borrowers concurrently. Lost returns prevent resources from returning to the pool, steadily draining capacity until exhaustion. Callbacks holding resources or retaining leases across asynchronous work can occupy slots after the actual work finished, or race between callback execution and cleanup.

This lesson builds an ownership model for pooled resources, explains the lease state machine, safe borrow/return API design, synchronous and asynchronous callback handling, cancellation, timeouts, reset/validation failures, and shutdown. The core goal is guaranteeing resources are returned or discarded exactly once, by the right owner, at the right time.

## Learning Objectives

After this lesson, learners can:

- Distinguish physical resources, pool entries, borrowers, and leases.
- Explain the consequences of double returns, lost returns, and callback resource retention.
- Design a state machine for a single borrow turn.
- Use `try-with-resources` to guarantee lease return across all exit paths.
- Protect release operations with identity/tokens and atomic state transitions.
- Distinguish return, reset, validate, and discard.
- Handle exceptions inside callbacks without losing returns.
- Manage asynchronous callbacks, cancellation, and timeouts.
- Prevent callbacks from holding resources after ownership ends.
- Handle races between return, invalidation, and pool shutdown.
- Monitor borrowed, idle, pending, discarded, and lease age metrics.
- Write tests detecting double returns, lost returns, and long-held resources.

## 1. Pools manage resources and borrow turns

A pool typically maintains a set of physical resources created ahead of time or on demand. When a borrower needs one, the pool hands out an idle resource or creates a new one if capacity allows. When the borrower finishes, the resource is returned for the pool to inspect and reuse.

Components:

| Component | Role |
|---|---|
| Physical resource | The actual object/resource, e.g., buffer, channel, client, or native handle |
| Pool entry | Internal pool record tracking the resource and its state |
| Borrower | Task or component using the resource |
| Lease/borrow handle | Right to use the resource for a bounded period |
| Idle queue | Entries returned and ready to be re-issued |
| Borrowed set | Entries currently owned by borrowers |
| Factory | Creates new resources |
| Validator | Checks whether a resource is still usable |
| Reset/Passivator | Restores a resource to clean state before reuse |
| Destroyer | Closes or frees resources that cannot be reused |

A resource can outlive a single borrower. A lease is a temporary usage right; it does not mean the borrower permanently owns the physical resource.

### Resources and leases are not the same

A pool API may return the resource directly:

~~~java
Resource resource = pool.borrow();
try {
    use(resource);
} finally {
    pool.release(resource);
}
~~~

This style is simple but carries risks:

- Callers forget to release.
- Two branches both call release.
- Callers release a resource that does not belong to the pool.
- A resource is released while a callback still holds a reference.
- A resource is re-borrowed while the prior borrower still uses it.
- Two borrows return the same reference if the pool suffered a double return.

A lease wrapper clarifies ownership:

~~~java
try (Lease<Resource> lease = pool.acquire()) {
    use(lease.value());
}
~~~

When the lease closes, usage rights end and the pool performs return or discard. A lease should not let callers directly close the physical resource while the pool remains responsible for lifecycle management.

## 2. Three common lifecycle bugs

### Double return

A borrower calls `release` twice for one borrow turn, or two callbacks both believe they are the owner and both return.

Consequences may include:

- The same resource inserted twice into the idle queue.
- Two distinct borrowers receiving the exact same resource concurrently.
- Pool counts exceeding physical resources actually present.
- A resource getting reset while another borrower is using it.
- A resource getting closed after already being issued to a new borrower.
- Corrupted borrowed/idle statistics and breached pool capacity.

Example:

~~~java
Resource resource = pool.borrow();

try {
    use(resource);
} finally {
    pool.release(resource);
}

pool.release(resource); // Second return
~~~

The second `release` does not represent a new borrow turn. The pool must detect and reject or record this error per policy.

### Lost return

A borrower acquires a resource, but one code path fails to return it:

~~~java
Resource resource = pool.borrow();

if (invalidInput()) {
    return; // Missing release
}

use(resource);
pool.release(resource);
~~~

Consequences:

- Borrowed count climbs while idle never recovers.
- Available pool capacity shrinks over time.
- Subsequent requests wait even though physical resources still exist.
- The pool creates resources up to max and then rejects or times out.
- Threads/tasks waiting on acquire grow, inflating queues and memory.

Exceptions, early returns, timeouts, cancellations, and throwing callbacks can all cause lost returns unless cleanup sits in `finally` or an automatic scope.

### Retaining resources in callbacks (retained lease)

A callback receives a resource and retains the reference or spawns async work using the resource after the callback exits:

~~~java
pool.withResource(resource -> {
    executor.submit(() -> use(resource));
    return null;
});
~~~

If `withResource` automatically returns the resource as soon as the callback returns, the worker may keep using a resource already handed to another borrower. If the callback blocks waiting for the worker to finish, the resource stays held for the entire wait and occupies a pool slot longer than expected.

The root issue is that the resource's lifetime no longer matches the lifetime of the work using it.

## 3. State machine of a lease

A lease needs deterministic states. Minimal model:

~~~mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Borrowed: acquire
    Borrowed --> Returning: close / release
    Returning --> Idle: reset and validate pass
    Returning --> Destroyed: reset or validation fails
    Borrowed --> Invalid: invalidate
    Invalid --> Destroyed: lease ends, then destroy
    Idle --> Destroyed: pool shutdown
    Borrowed --> Returning: shutdown after borrower finishes
    Destroyed --> [*]
~~~

Meanings:

- **Idle:** resource is in the pool with no borrower.
- **Borrowed:** one lease holds usage rights.
- **Returning:** pool is resetting/validating prior to reuse.
- **Invalid:** resource has been marked ineligible for re-issuance.
- **Destroyed:** resource has been closed or freed.

An entry must never be simultaneously `Idle` and `Borrowed`. Every `Idle -> Borrowed` transition must create a new lease turn. When the lease ends, only that exact turn may transition to `Returning`.

`Invalid` is a marker forbidding new borrowers from receiving the resource; it does not permit the pool to physically destroy it while the current borrower is still using it. Normally, the owner ends the lease first, and then the pool destroys the resource.

### Why checking only the resource reference is insufficient

A pool can reuse the same object reference across multiple turns:

1. Borrower A receives resource `R` in lease 1.
2. A returns `R`.
3. Borrower B receives `R` in lease 2.
4. A calls `release(R)` late a second time.

If the pool only checks whether `R` is in the borrowed set, A's late release can accidentally return the resource owned by B. Therefore, pools must distinguish **borrow turns** using lease/token/generation, not just resource identity.

### Lease tokens and generations

Each acquire can issue a unique token or increment a generation counter:

~~~text
resource identity = R
lease generation  = 41
next lease        = 42
~~~

Release must match both the resource entry and the lease generation. A release for generation 41 after generation 42 has begun must be rejected.

Tokens can be dedicated lease objects, UUIDs, counters, or internal records. Never use `equals()` of the resource as proof of ownership, since two distinct resources might be equal by domain logic.

## 4. Guaranteeing release exactly once

A common pattern wraps the lease in an `AutoCloseable` object. `close()` uses an atomic state transition so only one caller wins the right to end the lease.

~~~java
final class Lease<T> implements AutoCloseable {
    private final T value;
    private final AtomicBoolean closed = new AtomicBoolean();
    private final Consumer<T> releaser;

    Lease(T value, Consumer<T> releaser) {
        this.value = value;
        this.releaser = releaser;
    }

    T value() {
        if (closed.get()) {
            throw new IllegalStateException("Lease is closed");
        }
        return value;
    }

    @Override
    public void close() {
        if (closed.compareAndSet(false, true)) {
            releaser.accept(value);
        }
    }
}
~~~

This is an illustrative skeleton. A production pool must also bind tokens/generations to pool entries, handle exceptions from reset/destroy, prevent `value()` from racing with `close()`, and specify lease thread-safety.

`AtomicBoolean` only protects the one-time closed state transition; it does not make the underlying resource thread-safe. This pattern fits best when a lease has one owner and is thread-confined. If multiple threads read the resource or one thread can close while another uses it, separate lifetime synchronization is required. Checking `closed` in `value()` also cannot stop races occurring immediately after the method returns the reference; never share raw resources across threads unless the contract allows it.

### Idempotent close does not replace detecting double returns

Two valid policies exist depending on API design:

- **Strict:** a second `close` throws an exception or records an error to expose bugs.
- **Idempotent:** repeated `close` makes no state change and does not invoke `releaser` again.

Idempotent close shields the pool from physical double returns, but if every double close stays silent, ownership bugs remain hidden. You can keep public API behavior idempotent while incrementing a rate-limited counter/log on duplicate closes.

Never let `releaser.accept()` run multiple times simply because multiple threads called `close`. CAS ensures only one thread transitions from open to closed.

If `releaser` throws an exception, the lease has already transitioned to closed, so the caller must not call `close` again to retry releasing. The pool itself must maintain accounting and move the entry to a safe state—typically discarding or completing error cleanup. Record release errors separately so a reset failure does not silently turn into a lost return.

### Release must verify the token at the pool

The lease wrapper only guarantees one call to `releaser` from that wrapper. The pool must still verify the token matches the borrower owning the entry:

~~~text
release(entry, leaseToken):
    lock pool state
    if entry.state != BORROWED:
        reject duplicate/invalid release
    if entry.currentToken != leaseToken:
        reject stale lease
    entry.state = RETURNING
    unlock pool state
    reset and validate resource
    lock pool state
    if pool closed or resource invalid:
        entry.state = DESTROYED
    else:
        entry.state = IDLE
        add entry once to idle queue
    unlock pool state
~~~

This is pseudocode. Never hold the pool lock while invoking reset, validator, or destroyer if those operations can block; yet keep the `Returning` state so the entry is not re-issued during cleanup.

## 5. Use `try-with-resources` for every borrow

When the lease implements `AutoCloseable`, `try-with-resources` is the default:

~~~java
try (Lease<Buffer> lease = bufferPool.acquire()) {
    Buffer buffer = lease.value();
    encodeMessage(buffer, message);
    send(buffer);
}
~~~

When the block finishes normally or throws an exception, `lease.close()` runs automatically.

Protected exit paths:

- Returning from a method.
- Breaking out of a loop.
- Checked exceptions.
- `RuntimeException`.
- `Error`.
- Timeouts converted to exceptions.
- Throwing callbacks.

### Do not close only at the end of the happy path

Code prone to lost returns:

~~~java
Buffer buffer = pool.acquire();
encode(buffer);
send(buffer);
pool.release(buffer);
~~~

If `encode` or `send` throws an exception, `release` never runs.

Minimum fix:

~~~java
Buffer buffer = pool.acquire();
try {
    encode(buffer);
    send(buffer);
} finally {
    pool.release(buffer);
}
~~~

An `AutoCloseable` lease expresses ownership better and avoids repeating `finally` at every caller.

### Do not return a lease before the work using it finishes

Incorrect code:

~~~java
try (Lease<Buffer> lease = pool.acquire()) {
    executor.submit(() -> encode(lease.value()));
}
~~~

The block closes the lease right after submission. The worker may execute later and read a resource already returned to the pool.

Either let the scope cover the entire usage duration, or explicitly transfer lease ownership to the worker.

## 6. Synchronous callbacks: callbacks must not retain resources

A callback API can borrow a resource, invoke the callback, and return the resource immediately when the callback finishes:

~~~java
<T, R> R withResource(
        ResourcePool<T> pool,
        Function<T, R> callback) throws Exception {

    try (Lease<T> lease = pool.acquire()) {
        return callback.apply(lease.value());
    }
}
~~~

The contract for this API must state clearly:

- The callback borrows the resource only for the call duration.
- The resource is valid only inside the callback.
- The callback must not save references for use after returning.
- The callback must not close physical resources managed by the pool.
- If the callback needs async execution, it must use a separate lease-transfer API.

### Do not capture resources in long-lived objects

Example:

~~~java
AtomicReference<Buffer> saved = new AtomicReference<>();

withResource(bufferPool, buffer -> {
    saved.set(buffer);
    return null;
});

// saved still holds the reference, but the lease has ended.
useLater(saved.get());
~~~

Holding a Java reference does not mean usage rights remain valid. The pool may already have reset and issued that buffer to another borrower.

You may return independent data from the callback, such as a new byte array, an immutable DTO, or parsed results. Never return the borrowed resource unless the API explicitly transfers ownership.

### Callbacks should not block indefinitely

If a callback makes HTTP calls, waits on queues, sleeps, or waits for user input, the resource stays held the entire time. The pool can exhaust even while CPU is low.

Keep callbacks short and set deadlines on work requiring the resource. If long processing is unavoidable, consider copying data into an independent representation and returning the lease before the slow step.

## 7. Asynchronous callbacks: who owns the lease?

Asynchronous callbacks typically launch work and return immediately. There are two designs:

1. The callback uses the resource only during the callback; needed data is copied before returning.
2. Lease ownership transfers to the async task and closes only when the task finishes.

Never mix these two contracts.

### Design A: callback borrows synchronously only

~~~java
Result result = withResource(pool, resource -> {
    byte[] snapshot = resource.copyToByteArray();
    return executor.submit(() -> process(snapshot));
});
~~~

The resource is copied into an independent byte array before the callback exits. The worker no longer depends on the pooled resource.

This increases copying/allocation and may not suit large payloads. Bound snapshot size.

### Design B: transfer the lease to the task

~~~java
Lease<Buffer> lease = pool.acquire();

try {
    Future<?> task = executor.submit(() -> {
        try (lease) {
            process(lease.value());
        }
    });
    return task;
} catch (RuntimeException | Error submissionFailure) {
    try {
        lease.close();
    } catch (RuntimeException | Error cleanupFailure) {
        submissionFailure.addSuppressed(cleanupFailure);
    }
    throw submissionFailure;
}
~~~

This example shows ownership transfer: once `submit` succeeds, the worker owns the lease and closes it on completion. If submission fails, the caller still owns the lease and must close it.

In Java, lambdas only capture final/effectively final local variables. The snippet assumes `lease` is not reassigned. Production code must also handle executor shutdown, tasks cancelled before starting, and tasks removed from the queue; if a task never runs, `finally` inside the worker never runs.

Using an externally declared resource variable in `try-with-resources` requires Java 9 or newer. On older JDKs, use `try/finally` inside the `Runnable`. This snippet only illustrates transferring ownership on successful submission; a task wrapper must still handle cancellation before start as shown next.

### Tasks cancelled before starting

This is an easily overlooked lost-return path:

1. Caller acquires lease.
2. Caller submits task and transfers lease to task.
3. Executor places task in queue.
4. `Future` is cancelled before a worker runs it.
5. `Runnable` never executes.
6. `try-with-resources` inside `Runnable` never runs.
7. Lease is retained forever.

You need an ownership mechanism capable of releasing even when the task never starts—for instance, a task wrapper with `QUEUED`/`RUNNING`/`FINISHED`/`CANCELLED` states and atomic one-time cleanup. When the executor removes the task from the queue, the cancellation handler must end the lease if the task has not transitioned to `RUNNING`.

Never invoke `close` from both caller and worker without shared state/tokens; otherwise double returns can still occur.

## 8. Task ownership model with atomic states

A wrapper task can guarantee only one side performs cleanup:

~~~java
enum TaskState {
    QUEUED, RUNNING, FINISHED, CANCELLED
}
~~~

Valid state transitions:

| Current state | Event | Next state | Who cleans up lease? |
|---|---|---|---|
| `QUEUED` | Worker starts | `RUNNING` | Worker |
| `QUEUED` | Cancelled/removed before running | `CANCELLED` | Canceller |
| `RUNNING` | Cancellation requested | `RUNNING` | Worker after stopping |
| `RUNNING` | Task finishes | `FINISHED` | Worker |
| `FINISHED` | Late cancellation | `FINISHED` | Do not clean up again |
| `CANCELLED` | `Runnable` runs late due to race | `CANCELLED` | Do not use lease |

Transitions must use CAS or locks so two owners cannot both win. If cancellation arrives after the worker moved to `RUNNING`, the canceller only requests a stop; the worker must close the resource in `finally` after stopping usage.

Pseudocode:

~~~text
run():
    if CAS(QUEUED, RUNNING) fails:
        return
    try:
        use lease.resource
    finally:
        lease.close()
        state = FINISHED

cancelBeforeStart():
    if CAS(QUEUED, CANCELLED) succeeds:
        remove task from queue if possible
        lease.close()
    else if state == RUNNING:
        request interruption/cancellation
~~~

If the executor might still run the `Runnable` after queue removal fails, the `Runnable` must check state before touching the resource. `Lease.close()` must be idempotent or token-guarded so cleanup never happens twice.

## 9. Do not hold resources in completion callbacks too long

Some async APIs complete a stage when response headers arrive while the body or resource remains open. Distinguish stage completion from resource completion.

Example:

~~~java
future.thenApply(result -> {
    return process(result);
});
~~~

If `result` contains a pool-managed stream/channel/buffer, stage completion does not automatically close the resource. The callback is responsible for consuming/closing or explicitly transferring ownership.

### Completion stages can run inline

Some `CompletionStage` callbacks run on whichever thread completed the previous stage if non-async methods are used. Blocking callbacks can stall I/O or completion threads.

Use `thenApplyAsync`/`whenCompleteAsync` with an appropriate executor when work is blocking or CPU-heavy. However, an async executor does not solve resource ownership by itself; the lease must still be held until the callback truly finishes.

### Holding the lease until the stage completes

An abstraction can bind cleanup to completion:

~~~java
Lease<Resource> lease = pool.acquire();

CompletableFuture<Result> work;
try {
    work = startAsync(lease.value());
} catch (RuntimeException failure) {
    lease.close();
    throw failure;
}

return work.whenComplete((result, failure) -> lease.close());
~~~

This keeps the lease open until the stage finishes. Verify that `startAsync` does not retain the resource after the future completes. If completion only signals headers or enqueues further work, the lease must follow the resource's actual lifetime.

If the caller cancels the future, `whenComplete` usually runs when the future completes in cancelled state; however, cancellation might not stop background operations. Never close the lease while operations still use the resource. The cancellation contract must guarantee the worker stops before cleanup, or transfer the resource to an owner still tracking the operation.

This snippet requires importing `java.util.Objects`. It assumes the operation returns a non-null stage and the stage completes only after all resource-using operations end. Unless both hold, use a task wrapper with explicit ownership/cancellation state rather than tying cleanup directly to the stage.

## 10. Return, reset, validate, and discard are four distinct operations

Returning a resource does not mean simply dropping the reference into the idle queue. The pool usually has to prepare it before re-issuance.

| Operation | Purpose | Example |
|---|---|---|
| Return | End lease and hand back to pool | `lease.close()` |
| Reset/passivate | Wipe prior borrower state | Clear buffer, reset protocol state, remove callbacks |
| Validate | Verify resource remains usable | Check channel/client/session |
| Discard/destroy | Remove from pool and physically free | Close socket, free native memory |

Typical order:

1. Lease transitions to `Returning`.
2. Pool stops issuing this entry.
3. Reset resource.
4. Validate resource.
5. If checks pass and pool is open, move to `Idle`.
6. If checks fail or pool is closed, destroy resource.
7. Update metrics and notify waiters as appropriate.

### Reset failure

If reset throws an exception or fails to restore clean state, never place the resource in the idle queue. Mark invalid and destroy. Record the cause to catch recurring failures.

### Validation does not replace reset

A resource may still work technically while holding the old borrower's state. For instance, a buffer retaining old data, a client keeping an authentication context, or a protocol channel with half-finished messages. Validation only verifies usability; reset guarantees state does not leak across borrowers.

### Discard is not a normal return

If a borrower breaks a resource or finds unsafe protocol state, call `invalidate`/`discard`. The pool must decrement total resource count and may create a replacement per policy. Never put a broken resource in the idle queue hoping the next borrower will notice.

## 11. Distinguishing release from physical close

With pooled resources, calling `lease.close()` typically ends the borrow turn and returns the entry to the pool. It does not necessarily call physical `resource.close()`.

Examples:

- Pooled byte buffer: reset position/limit and reuse.
- Pooled HTTP client: return wrapper/permit to pool; physical client stays alive.
- Pooled channel: return only if protocol/session is clean and the pool owns the channel.
- Native memory block: return to allocator/cache; physically free only when pool discards or shuts down.
- Worker/thread: return worker to executor if executor manages the pool; never terminate threads after every task.

Prevent callers from confusing `lease.close()` with `resource.close()`. APIs should use clear names and types: `Lease`, `BorrowedResource`, `invalidate()`, or `discard()`.

## 12. Races between return and pool shutdown

A pool may close while borrowers still hold resources. Shutdown must define:

- Reject new acquires.
- Mark pool closing/closed.
- Handle waiting borrowers.
- Destroy idle resources.
- Destroy borrowed resources when borrowers return them, or wait a grace period and request cancellation.
- Returns arriving after pool closure must never re-enter idle.
- Each physical resource is destroyed at most once.

### Shutdown flow

~~~mermaid
flowchart TD
    A[Pool OPEN] --> B[Mark CLOSING]
    B --> C[Reject new acquire]
    C --> D[Destroy idle resources]
    D --> E[Wait for borrowed leases]
    E --> F{Grace deadline reached?}
    F -- No --> G[Lease returned]
    G --> H[Destroy returned resource]
    H --> I{Borrowed count is zero?}
    I -- No --> E
    I -- Yes --> J[Pool CLOSED]
    F -- Yes --> K[Request cancellation / report outstanding leases]
    K --> L[Destroy when safe or escalate by contract]
    L --> J
~~~

Never immediately destroy a physical resource while a borrower still uses it if doing so causes use-after-close or native memory corruption. The pool must wait for the owner to finish or use a cancellation protocol supported by the resource.

### Returns arriving after shutdown

A lease acquired before shutdown that closes after the pool moves to `CLOSING` must be accepted as ending ownership; the resource is destroyed rather than re-queued in idle.

This is not a double return. It is a valid release of an outstanding lease.

## 13. Timeouts and cancellation on acquire

Acquire may typically wait if no idle resources exist and the pool is at max capacity.

The API should support timeouts or deadlines:

~~~java
try (Lease<Resource> lease =
         pool.acquire(Duration.ofMillis(200))) {
    use(lease.value());
}
~~~

On timeout:

- Do not create a phantom lease.
- Do not increment borrowed count.
- Remove waiter from the queue.
- Never let callbacks or waiters retain references to resources granted to other requests.
- Record acquisition timeout.

### Fairness and queues

A pool may use FIFO or another policy for waiters. Unbounded queues inflate heap and cause requests to blow past deadlines before receiving resources.

Configure:

- Max pending borrowers.
- Acquire timeout.
- Request deadline.
- Cancellation when callers stop waiting.
- Fairness policy if needed.
- Queue depth and wait duration metrics.

If a caller cancels while acquire is waiting, the waiter must be removed or marked cancelled so the resource goes to the next waiter. Races between resource grant and cancel require atomic state transitions; if the resource was already granted, the winning side must close the lease immediately if the caller will no longer accept it.

## 14. Throwing callbacks and cleanup failures

A callback may throw an exception after mutating resource state:

~~~java
withResource(pool, resource -> {
    resource.beginOperation();
    throw new IllegalStateException("processing failed");
});
~~~

The pool must reset or discard the resource based on current state. Never assume every resource is resettable after every exception.

One policy:

- Business exception with clean resource state: reset and return.
- Timeout/cancel mid-protocol exchange: likely discard.
- `IOException`/network reset: validate or discard.
- Native resource corruption: destroy.
- Reset failure: destroy and report error.

### Exceptions inside releasers

If `close()` invokes reset and reset throws, never leave the entry stuck in `Returning`. The pool must transition the entry to `Destroyed` or an error state, update counters, and free capacity per policy.

Never swallow reset/destroy errors completely. Preserve the callback's primary exception and attach cleanup failures as suppressed exceptions, just like `try-with-resources`.

### Avoid cleanup callbacks calling release again

If the pool invokes an `onReturn(resource)` callback to reset a resource, that callback must not call `pool.release(resource)` again. Only the pool lifecycle owner drives the `Returning -> Idle/Destroyed` transition.

## 15. Resources retained by callbacks and closures

A callback can accidentally retain a resource through:

- Fields of long-lived objects.
- Static caches.
- Lambdas stored in event listeners.
- Unfinished `CompletionStage` instances.
- Scheduled tasks.
- Queues or retry buffers.
- Reactive subscriptions.
- `ThreadLocal`.
- Logging contexts or tracing baggage.
- Callbacks registered on the resource and never deregistered.

Example listener retaining a resource:

~~~java
resource.onComplete(() -> process(resource));
~~~

If the resource is returned before the callback runs, the callback holds a reference to a resource already issued to another borrower.

Fixes:

- Callbacks must finish before release.
- Or callbacks get their own lease that closes only after the callback runs.
- Unregister/deregister listeners on completion.
- Never capture borrowed resources in closures outliving the lease.
- Capture required immutable data instead of the resource.
- Use bounded queues and timeouts for tasks holding resources.

### `ThreadLocal`

Putting a resource in `ThreadLocal` for convenience causes retention if `remove()` is not called at scope end. Thread pools reuse threads, so `ThreadLocal` values survive across requests.

If `ThreadLocal` is needed, clear it in `finally` and never let pooled resources be reused by subsequent requests.

## 16. Never return a resource while callbacks still run

A callback may be invoked across threads or reentrantly depending on the framework. If two callbacks share a resource, the pool must ensure they hold separate leases or the API must explicitly serialize access.

Never share a single lease among multiple consumers unless the lease supports concurrency. Atomic close only guards single-time release; it does not make the resource thread-safe.

### Reentrant callbacks

If a callback borrows from the same pool again while holding a previous lease, deadlocks can occur when pool max size is small:

1. Pool has max size 1.
2. Callback A holds the sole resource.
3. A invokes callback B, and B acquires from the same pool.
4. B waits for a resource.
5. A cannot finish to return the resource because it waits on B.

This is pool starvation via nested borrow. Avoid nested acquires on the same pool, pass the existing resource/lease if the contract allows, or design capacity and APIs to prevent reentrancy. Do not arbitrarily increase max size if nested calls can recurse deeply.

## 17. Example: synchronous callback with timeout and safe return

Illustrative abstraction:

~~~java
<T, R> R withResource(
        ResourcePool<T> pool,
        Duration acquireTimeout,
        Function<T, R> callback) throws Exception {

    try (Lease<T> lease = pool.acquire(acquireTimeout)) {
        return callback.apply(lease.value());
    }
}
~~~

The contract must clearly state for synchronous callbacks:

- The callback uses the resource only during `apply`.
- The callback does not retain the resource or pass it to another task.
- The lease closes after the callback returns or throws.
- The resource is reset/validated before reuse.
- If the callback renders the resource unsafe, it calls `lease.invalidate()` or signals the pool to discard per API.
- Acquire timeout is not a callback timeout; the callback needs its own deadline.

If a callback can block, callers should pass a deadline/cancellation token or use an async API with explicit ownership.

## 18. Example: async lease with completion and cancellation

General pattern when the stage genuinely covers the full resource usage duration:

~~~java
<T, R> CompletableFuture<R> withResourceAsync(
        ResourcePool<T> pool,
        Function<T, CompletableFuture<R>> operation) {

    Lease<T> lease = pool.acquire();

    CompletableFuture<R> stage;
    try {
        stage = Objects.requireNonNull(
            operation.apply(lease.value()),
            "operation returned null"
        );
    } catch (RuntimeException | Error failure) {
        try {
            lease.close();
        } catch (RuntimeException | Error cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }

    return stage.whenComplete((value, failure) -> lease.close());
}
~~~

This example needs imports for `java.util.Objects`, `java.util.concurrent.CompletableFuture`, and `java.util.function.Function`.

This is an illustrative abstraction and must be adapted to real contracts:

- If `operation.apply()` throws before returning a stage, the lease closes.
- If the stage completes, the lease closes.
- If the stage is cancelled and the operation genuinely stops using the resource, the lease closes.
- If cancellation only changes `Future` state while background I/O/workers keep running, do not close the lease immediately; wait until the operation actually stops or transfer cleanup to the worker's owner.
- If the stage completes before background operations end, the stage does not represent true lifetime and this API is unsafe.

Never treat `whenComplete` as proof that all native I/O has stopped. Inspect the resource library's cancellation contract.

## 19. Metrics for double returns, lost returns, and retained leases

A pool dashboard should track:

| Metric | Meaning | Signal to watch |
|---|---|---|
| total resources | Total physical resources | Exceeds max or drops unexpectedly |
| idle resources | Ready resources | Pinned at 0 persistently |
| borrowed resources | Currently leased resources | Rises without dropping |
| pending acquire | Waiting borrowers | Continuously increasing |
| acquire wait duration | Resource wait time | Rising p95/p99 |
| lease age | Age of open leases | Certain leases exceeding thresholds |
| return count | Valid returns | Imbalanced against acquires |
| duplicate return count | Duplicate/stale-token releases | Greater than 0 |
| invalidation/discard count | Evicted resources | Sudden spikes |
| reset/validation failure | Unreusable resources | Continuously rising |
| pool exhaustion/timeout | Failed acquires | Request errors or growing queues |
| shutdown outstanding leases | Unclosed leases at shutdown | Prolonged cleanup |

### Balancing acquire and release

Over a window, check:

~~~text
borrowed_end
  = borrowed_start
  + successful_acquire
  - completed_release
  - completed_discard
~~~

This formula is an accounting model; metric definitions must agree on whether discard terminates a lease. Double returns must never decrement borrowed count a second time.

If `acquired` rises steadily while `release` lags behind and the `borrowed` gauge climbs, suspect lost returns or long-running leases. If counts balance yet pending grows, the bottleneck may be slow resets, slow resource creation, or insufficient capacity.

### Lease age histogram

Tracking lease age helps spot callbacks holding resources too long. Attach stable operation names or pool names. Never attach high-cardinality labels like resource IDs, user IDs, or request IDs.

## 20. Lease logging and tracing

On acquire, record:

- Pool name.
- Lease token/generation.
- Operation name.
- Acquire timestamp.
- Owning thread/task.
- Deadline if present.

On release/discard, record:

- Lease token.
- Duration.
- Return vs. discard.
- Reset/validation outcome.
- Invalidation reason.
- Caller/task completion state.

Never log payloads, credentials, secret tokens, or sensitive buffer contents.

To avoid log floods, log only leases exceeding thresholds, duplicate returns, reset failures, and acquire timeouts; sample or rate-limit frequent events.

## 21. Testing ownership bugs

### Testing double return

1. Acquire a lease.
2. Call `close` twice or call `release` with an old token.
3. Verify the physical resource enters the idle queue only once.
4. Verify duplicate metrics/logs are emitted.
5. Acquire two distinct leases and prove they never receive the same entry concurrently.

### Testing lost returns

Exercise these paths:

- Callback early return.
- Callback throwing exceptions.
- Mapping throwing `RuntimeException`.
- Successful acquire followed by failed task submission.
- Task cancelled before start.
- Executor shutdown while task sits in queue.
- Timeout while resource is in use.
- Reset throwing exceptions.

After each test, confirm borrowed count returns to baseline or resources are discarded with accurate capacity accounting.

### Testing callback retention

1. Callback captures resource in a closure.
2. Callback finishes and lease closes.
3. Another borrower acquires the resource.
4. Attempt to invoke the old closure.
5. Verify the API blocks using a closed lease or tests detect misuse.

Java code cannot always be prevented from holding raw object references. Lease API design should force callers to access resources via state-checked `lease.value()` and forbid saving references in documentation. For re-issuable resources, consider generation wrappers or facades invalidated on close.

### Testing shutdown races

- Acquire several leases.
- Start pool shutdown.
- Return leases while pool is `CLOSING`.
- Verify returned resources are destroyed, never entering the idle queue.
- Verify destroy does not run twice.
- Verify new acquires are rejected.
- Verify shutdown reports unfinished leases after the grace deadline.

## 22. Common mistakes

| Mistake | Consequence | Right approach |
|---|---|---|
| Releasing at the end of the happy path | Exceptions cause lost returns | `try-with-resources`/`finally` |
| Calling release from multiple callbacks | Double return | Single owner and token/generation |
| Checking only resource identity | Old borrower's late release returns new lease by mistake | Verify lease token |
| Silently ignoring all double closes | Hides ownership bugs | Counter/log or strict mode |
| Callback retains raw resource after return | Use-after-return and races | Never capture; copy data or transfer lease |
| Submitting task then closing lease immediately | Worker uses re-issued resource | Hold lease until task completion |
| Cancelling task before it starts | Cleanup inside `Runnable` never runs | Canceller cleans up while task is `QUEUED` |
| Treating cancelled `Future` as stopped worker | Closes resource while I/O still runs | Wait for operation to actually stop |
| Enqueueing after reset fails | Next borrower gets dirty resource | Discard |
| Validating without resetting | Prior borrower state leaks to next borrower | Reset and validate per contract |
| Destroying while borrower still uses it | Use-after-close/native corruption | Wait for ownership to end |
| Returning after shutdown into idle | Resources survive outside pool | Destroy when pool `CLOSING`/`CLOSED` |
| Long-blocking callbacks | Pool starvation | Deadlines, paging/copying, bounded work |
| Nested acquires on the same pool | Deadlock when capacity is small | Avoid reentrancy or design explicitly |
| Unbounded acquire queue | Heap and latency growth | Bounded waiters and timeouts |
| Treating pooled resources as thread-safe objects | Multiple borrowers mutate one resource concurrently | Exclusive leases or resource concurrency contracts |

## 23. Code review checklist

- [ ] Every acquire creates a distinct lease/token.
- [ ] A single owner is responsible for ending each lease.
- [ ] Leases close exactly once.
- [ ] The pool checks token/generation, not just resource identity.
- [ ] `try-with-resources` spans the entire usage lifetime.
- [ ] Resources are never returned only at the end of the happy path.
- [ ] Synchronous callbacks do not retain resources after returning.
- [ ] Asynchronous callbacks transfer ownership explicitly.
- [ ] Tasks cancelled before running still clean up leases.
- [ ] Cancellation while `RUNNING` waits for the worker to stop before cleanup.
- [ ] `CompletionStage` genuinely spans the entire usage lifetime.
- [ ] Reset/validation failures result in discard.
- [ ] Resources are never enqueued twice.
- [ ] Pool shutdown rejects new acquires and handles outstanding leases.
- [ ] Returns arriving after shutdown destroy the resource.
- [ ] Acquire queues have size bounds and timeouts.
- [ ] Metrics track lease age, duplicate returns, pending, and discards.
- [ ] Tests cover exceptions, early returns, cancellation, executor shutdown, and races.
- [ ] Sensitive data is never logged in lease diagnostics.

## Conclusion

A pool can only reuse resources safely when every borrow has an individual lease, a clear owner, and a single termination point. Double returns can insert the same resource into the pool multiple times; lost returns shrink capacity; callbacks retaining resources past lease end cause use-after-return or pool starvation.

Use `AutoCloseable` leases and `try-with-resources` for synchronous callbacks. For asynchronous work, transfer ownership to the task and close the lease once the operation actually stops; handle tasks cancelled before start separately. Pools must verify tokens/generations, reset and validate before enqueueing, discard broken resources, and handle returns during shutdown.

Monitor borrowed count, pending acquires, lease age, duplicate returns, reset failures, and outstanding shutdown leases. Test exception paths, early returns, cancellations, and races to prove every resource is issued to at most one borrower at a time and returns to the pool only after the prior owner stops using it.
