# Borrow-Return Ownership and the Do-Not-Use-After-Return Rule

## 1. Why does a pool need explicit ownership rules?

A pool reuses expensive or scarce resources rather than creating a new one for each operation. Resources may include direct buffers, large byte arrays, compressors/decompressors, TLS engines, files/channels, native handles, HTTP connections, or objects holding complex state. A caller borrows a resource from the pool, uses it for a period, and returns it so another caller can use it.

Once the resource is returned, the current caller's right to use it ends. The pool may reset the resource, validate it, and immediately hand that exact same instance to another caller. If the previous caller continues using a retained reference, two callers can mutate the same resource concurrently. Data can be overwritten, buffers can be misread, protocol state can be corrupted, or native resources can be freed while still in use.

In the `RUNTIME_RESOURCE_MANAGEMENT` module, non-JDBC pools help govern buffers, sockets, threads, files, native memory, and other runtime resources. This lesson focuses on borrow-return ownership and the do-not-use-after-return rule: distinguishing physical resources, references, and leases; defining the owner throughout the borrow lifecycle; preventing use-after-return and double-return; resetting, validating, or invalidating resources; transferring ownership across threads/asynchronous callbacks; handling cancellation, executor rejection, and shutdown; designing lease APIs with deterministic cleanup; and testing for races, stale references, leaks, and broken resources.

Core rule: every borrow creates a time-bounded right of use; the caller may only use the resource within that bound and must finish all operations before returning it.

## 2. Resource, reference, and lease are three distinct concepts

- Resource: the actual object or underlying resource being reused, such as a `ByteBuffer`, socket, channel, or native context.
- Reference: the variable or object reference held in code pointing to the resource.
- Lease: the right to use the resource for a period, starting when borrow succeeds and ending when return/invalidation completes per contract.

A Java reference can still exist after the lease ends. The garbage collector does not invalidate that reference simply because the pool has taken the resource back. This is the root of use-after-return: the variable remains valid in Java terms, even though the right of use it represents has expired.

Example:

    ByteBuffer buffer = pool.borrow();
    fill(buffer);
    pool.release(buffer);

    // Wrong: the buffer variable still exists, but the lease has ended.
    buffer.put((byte) 1);

The `put()` call might still run without immediate error if the pool has not yet reused the buffer. That does not make the behavior valid. The bug may surface only when another caller receives the same buffer and has its data corrupted.

### 2.1. The pool owns idle resources; the borrower owns the lease

While a resource sits in the pool, the pool is responsible for storing, resetting, inspecting, and closing/destroying it when needed. After a successful borrow, the borrower holds exclusive usage rights per contract. Upon return, lease ownership ends and the resource goes back to the pool.

The borrower never becomes the permanent owner of the resource. The borrower must not retain references for post-return use, re-insert the resource into the pool a second time, or close the physical resource if the API defines `close` as returning only the lease.

### 2.2. Close may mean return

Some pools wrap resources in a proxy/lease whose `close()` returns the resource to the pool instead of closing the underlying socket or buffer. In other APIs, `close()` permanently closes the resource. Always read the specific contract.

Do not infer the meaning of `close()` from the method name alone. Document whether the API in use returns, invalidates, or destroys the resource.

## 3. State model of a lease

A simple model:

    AVAILABLE
        |
        | borrow succeeds
        v
    BORROWED
        |
        | caller finishes using
        v
    RETURNING
        |
        +---- reset + validation succeed -----> AVAILABLE
        |
        +---- reset/validation fail ----------> DESTROYED

A resource may be removed from the pool rather than returning to `AVAILABLE` if the socket is closed or protocol state is out of sync; buffer/native memory is corrupted; cleanup/reset fails; validation detects the resource is no longer usable; or the resource exceeds max lifetime or eviction policy.

`RETURNING` is a critical phase. During this phase the old caller may no longer use the resource; the pool is resetting or checking it before handing it to the next borrower.

### 3.1. A failed borrow creates no lease

If the pool is exhausted and a borrow times out or is interrupted, the caller has not acquired ownership. Never return a resource that was not successfully borrowed.

If the API creates a separate reservation/permit before the resource is ready, that reservation also needs an independent lifecycle for cleanup when the borrow fails.

### 3.2. Return must end usage rights before the resource is re-issued

Before a resource returns to `AVAILABLE`:
- No operations are still reading/writing the resource.
- Callbacks or tasks have finished.
- Buffer views/slices are no longer used by consumers.
- State has been reset per contract.
- The resource has been validated or evicted if unsafe.

If the pool re-issues the resource before the old operation stops, the bug is no longer just a stale reference—two borrowers concurrently own the same resource.

## 4. Borrow-return ownership rules

A borrow-return contract should clearly answer:

1. Who is allowed to call borrow?
2. Does the borrower get exclusive or shared usage rights?
3. Is the resource thread-safe?
4. Who is responsible for returning it?
5. Does returning reset state?
6. When must it be invalidated/destroyed instead of returned?
7. Can ownership be transferred to another callback or task?
8. What happens on timeout, cancellation, or executor rejection?
9. Is return idempotent?
10. May references be used after return? The standard answer must be no.

If multiple components hold references, only one component should own the lease. Other components should receive copied data or a secondary borrow right managed by dedicated reference counting/sub-leases.

### 4.1. Do not return from one layer while another layer still uses it

For example, a service borrows a `ByteBuffer`, passes it to an asynchronous parser, and returns it immediately when the callback submission method returns. The parser is still reading the buffer after the pool has issued it to another request.

Only return after the parser signals completion or cancellation has actually finished. When a submission method returns is not necessarily when the operation using the resource finishes.

### 4.2. Do not retain resources beyond the lease scope

Never store pooled resources in static fields or singleton caches, `ThreadLocal` without task-bound cleanup, shared collections after return, callbacks outliving the lease, or objects returned to callers without explicit ownership transfer.

If data is needed after the lease ends, copy the required data into an object owned by the caller.

## 5. How dangerous is use-after-return?

The pool can hand the same instance to another borrower immediately after return. Because old references are not automatically invalidated by the JVM, old code can keep reading/writing without throwing an exception.

Common consequences:
- Data corruption: the old caller overwrites data the new caller just wrote.
- Information disclosure: an old buffer still holds sensitive data from the previous borrower and was not wiped before reuse.
- Protocol corruption: a TLS engine, compressor, or parser continues with state from the previous session.
- Use-after-free: native memory or a reference-counted buffer has already been freed.
- Intermittent failures: bugs only appear under rapid pool reuse, making them hard to reproduce in single-threaded tests.
- Cross-request contamination: data from one request appears in another request's response.

### 5.1. Why might the bug not appear immediately?

After return, a resource may sit idle in the pool. The old reference continues working by coincidence until a new borrower claims it. Consequently, sequential tests may pass; bugs only surface under concurrency or with a small pool where reuse happens frequently.

Test with small-capacity pools, multiple concurrent borrowers, and intentional resource identity reuse.

## 6. Double-return and wrong-owner release

Double-return happens when the same lease is returned twice or two components both believe they are the owner.

Example:

    Buffer buffer = pool.borrow();
    try {
        process(buffer);
    } finally {
        pool.release(buffer);
    }

    // Another callback also calls release(buffer).
    pool.release(buffer);

Depending on the implementation, double-return can insert the same instance into the idle queue twice, hand the same object to two subsequent borrowers, corrupt active/idle counters, over-release reference counts, throw exceptions, or desynchronize pool state.

Not every pool detects double-return. Do not rely on the pool to repair ownership bugs on its own.

### 6.1. One lease, one completion

Tie the return action to a lease object rather than passing the raw resource to multiple components. The lease can use an `AtomicBoolean` or state machine to ensure close/return happens only once.

Idempotent close is a defense-in-depth layer, not a substitute for clear ownership. If two independent leases are created for the same borrow, each has its own flag and double-return can still happen. Create exactly one lease per borrow.

## 7. Using leases and `try-with-resources`

For resources that can be returned to a pool, an `AutoCloseable` wrapper makes the usage scope explicit:

    try (BufferLease lease = bufferPool.borrow()) {
        ByteBuffer buffer = lease.buffer();
        fillAndWrite(buffer);
    }

When the block exits, `close()` returns the resource to the pool. If `fillAndWrite()` throws an exception, `try-with-resources` still invokes `close()`.

A simple lease may look like:

    final class BufferLease implements AutoCloseable {
        private final BufferPool pool;
        private final ByteBuffer buffer;
        private final AtomicBoolean closed = new AtomicBoolean();

        BufferLease(BufferPool pool, ByteBuffer buffer) {
            this.pool = pool;
            this.buffer = buffer;
        }

        ByteBuffer buffer() {
            if (closed.get()) {
                throw new IllegalStateException("Lease already closed");
            }
            return buffer;
        }

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) {
                pool.release(buffer);
            }
        }
    }

This is an illustrative pattern. `BufferPool` and the return error-handling policy must be defined according to the actual implementation.

### 7.1. Limitations of wrappers that expose raw references

Once `lease.buffer()` is called, the caller holds a raw `ByteBuffer`. If the caller saves that variable and uses it after `lease.close()`, the wrapper cannot block direct `put()`/`get()` calls on the `ByteBuffer`.

Thus, checking `closed` in the getter only prevents obtaining a new reference; it does not revoke references already handed out.

To reduce risk:
- Keep raw references in the smallest possible scope.
- Never return the `ByteBuffer` outside the callback owning the lease.
- Use a `withBuffer(consumer)` style API if scope can be controlled.
- Use generation tokens or debug wrappers to detect stale access in tests.
- Copy data if crossing ownership boundaries.
- Do not let callbacks retain references after the callback completes.

### 7.2. Return failures must have a policy

If reset or release throws an error, do not silently return a resource in an unknown state back to the pool. The pool should invalidate/destroy that resource or flag the error per contract.

If the lease's `close()` can throw an exception, preserve cleanup errors without masking exceptions from the body. `try-with-resources` keeps the body exception as primary and attaches the close failure as a suppressed exception.

## 8. Resetting and validating before reuse

Resources returned to a pool often retain state from the previous borrower. The pool must reset enough state so the next borrower sees a clean state per contract.

Examples:
- `ByteBuffer`: position, limit, mark, and byte contents if sensitive data must be wiped.
- Compressor/decompressor: reset dictionary, checksum, and stream state.
- TLS engine: reuse only when the protocol/API supports safe reset; do not assume session engines can be arbitrarily reused.
- Socket: close or reset protocol state via the proper API; never put a faulty socket back into the pool.
- File/channel: ensure offset, mode, and state are appropriate or create a new resource.
- Object pool: clear request context, listeners, callbacks, and prior tenant data.

### 8.1. Reset is not the same as validation

Reset restores a resource to its initial state. Validation verifies the resource is still fit for use. A socket may be reset at the wrapper layer while the peer has already closed it; a native handle may exist yet fail on the next operation.

Depending on cost, a pool may validate on borrow, on return, or periodically. Overly heavy validation adds latency; overly weak validation can hand broken resources to callers.

### 8.2. Do not return broken resources to the idle pool

If I/O fails mid-flight, protocol state becomes desynchronized, or a native operation returns an unrecoverable error, invalidate/destroy the resource instead of performing a normal return.

Examples with sockets:
- EOF or peer reset does not mean the socket is reusable.
- A timeout mid-frame can leave the protocol stream in an indeterminate state.
- TLS alerts or handshake failures may require closing the connection.
- A connection closed by server idle-timeout can be stale even if the pool thinks it is open.

The pool needs an API or policy distinguishing a healthy return from invalidation.

## 9. Buffer pools: position, limit, and data contents

A `ByteBuffer` has position, limit, capacity, and mark state. When a borrower receives a buffer, it must know what state the pool contract guarantees.

A common cycle:

    buffer.clear();
    readInto(buffer);
    buffer.flip();
    consume(buffer);

`clear()` sets position to 0 and limit to capacity; it does not erase old bytes. `flip()` switches from write mode to read mode by setting limit to the current position and resetting position to 0.

If the pool fails to reset state, the next borrower can read incomplete data or write at an unexpected offset. If the pool only calls `clear()` without wiping contents, old data can still be read if code misuses limits or passes too wide a memory region.

### 9.1. Sensitive data must be wiped

If a buffer has held tokens, credentials, personal data, or sensitive payloads, resetting position/limit is insufficient. Zero out the memory region before returning to the pool according to your threat model and security requirements.

For direct buffers, wiping must occur through a valid view before return. Never use the buffer after the pool has reclaimed it.

### 9.2. Slice and duplicate still share memory

`ByteBuffer.slice()` and `duplicate()` create views with separate position/limit state that share backing memory with the original buffer. Returning the original buffer does not invalidate created views.

Never let a slice/duplicate escape the lease. If a consumer must retain data longer, copy it into a separate buffer owned by the consumer.

## 10. Reference-counted buffers and Netty

Some libraries use reference counting to manage buffers/native memory. With Netty `ByteBuf`, `release()` decrements the reference count; when the count hits 0, the buffer is freed or returned to the allocator/pool depending on the implementation. `retain()` increments the reference count when transferring retention rights to another consumer.

Rules:
- Every extra `retain` must have a matching `release`.
- Never `release` while another callback is still reading.
- Never access a `ByteBuf` after its reference count reaches 0.
- Never `release` the same ownership reference twice.
- When passing a buffer through an async pipeline, define which component is responsible for `release`.

General example:

    ByteBuf message = acquireMessage();
    try {
        downstream.write(message);
    } catch (RuntimeException | Error failure) {
        ReferenceCountUtil.release(message);
        throw failure;
    }

This example only applies when the downstream contract has not assumed ownership if `write` fails. Many APIs have their own transfer/release rules; read the exact contract to avoid releasing when downstream has already taken ownership.

Reference counting is not identical to a pool lease, yet follows the same principle: usage rights must terminate explicitly and must not be accessed after the final release.

## 11. Transferring ownership across threads and async callbacks

When passing a resource to another thread, ownership must be transferred explicitly. The thread creating the lease must not return it immediately after submission if the task still uses the resource.

Example with an executor using `AbortPolicy`:

    BufferLease lease = bufferPool.borrow();

    try {
        executor.execute(() -> {
            try (lease) {
                processAsync(lease.buffer());
            }
        });
    } catch (RejectedExecutionException rejected) {
        lease.close();
        throw rejected;
    }

Once `execute` accepts the task, the task owns the lease and closes it on completion. If the executor rejects synchronously, the caller still owns the lease and must close it.

The example assumes a rejection handler that throws `RejectedExecutionException` and does not run the task. If `CallerRunsPolicy` or a custom handler is used, submission semantics differ; ownership must be designed to match that handler.

### 11.1. Do not use a simple `transferred` flag if the task can run immediately

A subtle bug occurs when the caller sets `transferred = true` after `submit`. The executor may run the task immediately before `submit` returns; the task closes the lease, and then the caller enters `finally` and closes it again because the flag was not yet set.

An idempotent lease helps prevent double-return here, but ownership should be transferred before the task can execute or managed via an explicit task wrapper/state machine.

### 11.2. Cancellation before task start

If a lease is acquired before submission, the task can be cancelled from the queue and never enter the `try/finally` inside `run()`. In that case the lease is not automatically closed.

A task wrapper should distinguish:
- `NEW`: not started yet; wrapper/caller can still clean up.
- `RUNNING`: task has assumed ownership and cleans up in `finally`.
- `FINISHED`: task finished and lease is closed.
- `CANCELLED_BEFORE_START`: task removed from queue before running; clean up lease immediately.

Cancellation while `RUNNING` only sends a stop signal. Never close the lease from a cancel handler while the task is still using the resource.

### 11.3. Caller timeout is not operation completion

A caller may time out while a callback or native I/O is still running. Do not return a buffer/socket just because the caller's `Future` was cancelled or its deadline expired.

Wait for the actual operation's completion/cancellation acknowledgement, then close the lease once. If the API lacks acknowledgement, design an adapter that owns the resource with safe timeout/reaper handling.

## 12. Thread safety and sharing resources

Many pools issue a resource to only one borrower at a time. A resource may not be thread-safe even if the pool itself is thread-safe.

Do not deduce that a thread-safe pool means borrowed resources are thread-safe. The pool only protects the data structures managing idle/active objects; callers must still obey the resource's contract.

If multiple consumers must use one resource:
- Use a single coordinating owner and serialize access.
- Or use reference counting/sub-leases with clear semantics.
- Or copy data into separate resources.
- Only share directly if the resource type and API explicitly guarantee thread safety.

### 12.1. Do not return a resource while another thread is still running

One thread may enqueue a buffer for another worker. If the first thread returns the buffer before the worker finishes reading, the pool may hand the buffer to another request.

Return only after all consumers have finished. Use `Future` completion, latches, structured concurrency, or reference counts to determine the completion point.

### 12.2. `ThreadLocal` caches also have ownership

Some allocators maintain per-thread caches to reduce contention. Per-thread caching does not mean a resource can live forever or be accessed from another thread. When a worker pool reuses threads, old task data/context must be reset; when a thread terminates, the cache must have a proper cleanup mechanism.

Never store a pooled resource in a `ThreadLocal` across multiple tasks if the lease is only valid for a single task.

## 13. Pool exhaustion, waiting, and backpressure

A pool has finite capacity. When all resources are borrowed, callers can wait up to a timeout, try a non-blocking borrow and fail, be rejected early, or use a fallback resource if policy permits.

Unbounded waiting can cause threads or virtual threads to retain request contexts, queues, and memory indefinitely. Pool timeouts should align with request deadlines and dependency budgets.

### 13.1. Do not increase pool size before checking for leaks

If resources are not being returned, increasing max pool size only delays exhaustion and increases total memory/FD/socket consumption. Measure active, idle, pending, borrow duration, and overdue leases before changing capacity.

### 13.2. Cap waiters and producers

A pool of 100 resources with 100,000 callers waiting to borrow can still hold massive amounts of threads/tasks and heap. Put a bounded request queue or admission control in front of the pool.

When the pool is saturated:
- Reject early or apply backpressure to producers.
- Set a borrow wait timeout.
- Reduce concurrency of operations using the resource.
- Do not immediately retry borrow in a tight loop.
- Record metrics and return an observable error.

## 14. Deadlocks when borrowing multiple resources

An operation may need two resources from the same pool or different pools. If operation A holds resource 1 and waits for resource 2 while operation B holds resource 2 and waits for resource 1, both can deadlock.

Principles:
1. Define a consistent borrow ordering across flows.
2. If multiple resources from the same pool are needed, use an atomic multi-borrow API if available.
3. Set borrow timeouts/deadlines.
4. If a later borrow fails, return previously acquired resources.
5. Avoid calling dependencies or waiting on callbacks while unnecessarily holding resources.

Example rollback when the second borrow fails:

    Resource first = poolA.borrow();
    try {
        Resource second = poolB.borrow();
        try {
            useBoth(first, second);
        } finally {
            poolB.release(second);
        }
    } finally {
        poolA.release(first);
    }

`try/finally` ensures the first resource is returned if borrowing from `poolB` throws an exception. In production code, use `AutoCloseable` leases to reduce ordering bugs and double-return risks.

## 15. Invalidate instead of returning when a resource is no longer safe

Not every exit path returns a resource normally. Cases requiring eviction include:
- Socket reset, timeout, or mid-frame read interruption.
- Corrupted buffer/native memory or inconsistent metadata.
- Compressor/decompressor reporting corruption.
- File/channel closed externally.
- TLS engine in an unresettable error state.
- Reset/validation failure.
- Resource exceeded max lifetime or revoked by the OS.

Separate two operations:
- Return: ends the lease and puts a healthy resource back in the pool after reset/validation.
- Invalidate/destroy: ends the lease and closes/destroys the resource without re-issuing it.

If invalidation fails, log the error and ensure the resource is never re-inserted into the idle queue. Quarantine may be needed to avoid reusing an object in an indeterminate state.

## 16. Metrics and diagnosing ownership bugs

Useful metrics:
- Borrow successes, borrow timeouts, and borrow rejections.
- Active, idle, pending, and max pool size.
- Borrow wait time p50/p95/p99.
- Lease hold duration p50/p95/p99.
- Return, invalidate, and destroy counts.
- Return/reset/validation failures.
- Overdue or unclosed leases.
- Double-close/double-return attempts.
- Active resource identities in debug mode.
- Number of resources re-issued after reset.
- Pool exhaustion and longest wait time.

If active count does not drop after workload ends, suspect a lease leak. If idle count exceeds max or the same resource identity appears in multiple active leases, suspect double-return or pool corruption.

### 16.1. Debug leases with identifiers

In test/staging environments, each lease can record:
- Lease ID.
- Resource ID.
- Borrow timestamp.
- Borrowing thread/trace.
- Return timestamp.
- Borrow stack trace when debug sampling is enabled.

Do not place user data, payloads, or secrets into metric labels. Detailed stack traces and resource IDs should be sampled to avoid overhead and high cardinality.

### 16.2. Distinguish leaks from valid long holds

A lease may be held for a long time yet still eventually return. That is a long hold, not necessarily a leak. Measure duration and identify what the owner/operation is waiting on.

If a resource is held while a task waits on HTTP or user input, check whether that step can be moved outside the lease scope.

## 17. Testing borrow-return and use-after-return

Unit tests should verify the contract on every path:

| Scenario | Expected outcome |
|---|---|
| Normal borrow and return | Active drops, resource returns to idle |
| Exception during use | `finally`/close still returns exactly once |
| Borrow timeout | Never returns a resource that was not acquired |
| Double close same lease | Only one return if lease supports idempotent close |
| Double return raw resource | Detected or test verifies pool rejects it |
| Use-after-return | Debug wrapper/test lease catches stale access |
| Reset failure | Resource is invalidated/destroyed |
| Validation failure | Resource is not re-issued |
| Executor rejection | Caller cleans up lease and resource |
| Cancel before task runs | Task wrapper returns lease |
| Cancel while task runs | Task cleans up itself after stopping |
| Callback completion | Lease closes only after completion |
| Two concurrent borrowers | Never receive the same resource identity |
| Pool exhaustion | Times out/rejects per policy, never waits indefinitely |

### 17.1. Identity test to catch double-return

Use a tiny pool, perhaps with just one resource. Two concurrent borrowers record the resource's identity. Two active leases must never point to the same identity if the pool contract is exclusive borrow.

After returning the resource, the old borrower tries to access it through the lease wrapper and verifies it receives `IllegalStateException`. If the test only holds a raw `ByteBuffer`, the wrapper cannot block old references; use a debug proxy or instrumentation at the point of use.

### 17.2. Testing stale references with generation tokens

In a debug pool, each borrow increments the resource's generation. The lease captures the generation at borrow time. Every operation through the wrapper verifies that the current generation still matches and the lease is not closed.

Once returned and re-borrowed, the generation changes. The old lease is detected as stale. This is a testing/diagnostic technique; generations cannot be attached to arbitrary raw Java objects without a wrapper or API control.

### 17.3. Race stress tests

Run many threads/virtual threads concurrently borrowing, using, returning, cancelling, and invalidating. After all tasks finish:
- Active leases must be 0.
- Idle count must not exceed max.
- No duplicate resource identity across active leases.
- Borrow count must balance return + invalidate per contract.
- No buffer written by two borrowers simultaneously.
- No open leases remaining after shutdown.

Use latches/barriers to create reproducible races; avoid relying on random sleeps to guess thread ordering.

## 18. Common mistakes

1. Retaining a raw reference and continuing to use it after return.
2. Assuming a Java variable becomes invalid when the pool takes the resource back.
3. Returning a buffer while a callback or worker is still using it.
4. Two components both believing they own a lease.
5. Double-returning a raw resource directly.
6. Resetting only position/limit while forgetting old data in the buffer.
7. Returning a faulty socket or channel to the pool.
8. Assuming a thread-safe pool means borrowed resources are thread-safe.
9. Using a lease wrapper yet letting the raw reference escape the scope.
10. Handing a lease to an executor without cleanup on rejection.
11. Cancelling a task before execution and expecting `finally` inside `run()` to execute.
12. Returning from a cancel handler while the task is still running.
13. Calling `close()` multiple times from timeout and completion callbacks.
14. Keeping a pooled resource in `ThreadLocal` across multiple tasks.
15. Increasing pool size to mask borrow leaks.
16. Waiting indefinitely on borrow or holding multiple resources while waiting on another pool.
17. Failing to invalidate a resource after reset/validation failure.
18. Measuring only active count without measuring hold duration and borrow wait.

## 19. Design and review checklist

Before taking a non-JDBC pool into production, confirm:
- Every borrow has exactly one lease and one owner.
- The contract clearly states exclusive/shared access and thread safety.
- Callers do not use resources after return/invalidation.
- Raw references do not escape the lease scope whenever avoidable.
- Return happens after all operations/callbacks have finished.
- Double-return is prevented by ownership and lease state.
- Reset and validation are performed according to resource type.
- Broken resources are invalidated/destroyed, never returned to the idle pool.
- Buffer state and sensitive bytes are handled properly.
- Reference-counted resources have balanced retain/release calls.
- Async handoffs have a clear owner and handle rejection/cancel-before-start.
- Cancellation while running cleans up only after the operation stops.
- Borrow timeouts and waiter/concurrency limits are bounded.
- Multi-pool borrows follow consistent ordering and roll back on failure.
- Metrics track borrow wait, hold time, active/idle, return/invalidate, and cleanup errors.
- Tests cover success, exceptions, double-return, use-after-return, reset failures, and races.
- Shutdown closes active resources within a deadline and leaves no orphan leases.

Borrow-return ownership is a contract about usage duration, not just calling `release()`. Upon a successful borrow, one caller receives the right to use the resource; upon return, that right ends and the pool may re-issue the exact same instance immediately. Bind resources to leases with a single owner, close leases on every exit path, reset/validate before reuse, and invalidate when state is no longer safe. The do-not-use-after-return rule protects data, memory, sockets, and every caller sharing the pool.
