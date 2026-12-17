# Transferring and Reclaiming Resources Across Callbacks

In asynchronous processing, a method may return before the work is truly complete. Files, sockets, database connections, or buffers used by the work must remain valid until the final callback finishes. If the caller closes a resource as soon as the method returns, a callback may read from a closed stream or write to an invalid channel. If nobody accepts ownership and takes responsibility for reclamation, the resource can leak.

Therefore, every asynchronous boundary requires a clear contract: who owns the resource, whether the callback borrows it or receives ownership, when that right ends, and who closes the resource on success, failure, timeout, or cancellation. In the **RUNTIME_RESOURCE_MANAGEMENT** module, this is part of managing the lifecycle of files, sockets, connection pools, buffers, heap, and task progress.

## 1. What Is Ownership?

Ownership is the responsibility for managing a resource's lifecycle. The owner decides when the resource is created, who may use it, when it is no longer needed, and who must reclaim it.

Holding a reference to a resource does not automatically mean the holder owns it. Multiple components may see the same object, yet only one component has the authority to close it.

Distinguish three roles:

- **Owner:** bears final responsibility for release/close.
- **Borrower:** permitted to use the resource for an agreed duration, but must not arbitrarily close a resource owned by another party.
- **Recipient after transfer:** receives ownership and assumes responsibility for cleanup under the new contract.

For example, a service opens a file and passes an `InputStream` to a callback. If the callback only borrows the stream during execution, the service remains the owner and must wait until the callback completes before closing. If the API transfers ownership of the stream to the callback, the callback must close the stream and the service must not close it again.

Ownership contracts should be stated clearly in API names, documentation, and types where possible. Names like `borrow`, `withResource`, `transferTo`, or `takeOwnership` help callers recognize their responsibilities.

## 2. Why Do Callbacks Make Resource Lifecycles Harder?

In synchronous code, a `try-with-resources` scope typically spans the entire operation:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    return parse(input);
}
~~~

When `parse` returns, the stream is closed. The usage lifetime resides on the same call stack.

In asynchronous code, a callback may be invoked after the initiating method has already returned:

~~~java
InputStream input = Files.newInputStream(path);

startAsyncRead(input, result -> {
    parse(result);
});

input.close(); // May close prematurely.
~~~

The `close()` call can execute before the callback. Returning from `startAsyncRead` only indicates that the work was initiated or registered; it does not prove the resource is no longer in use.

Key principle: **the caller's lexical scope no longer represents resource usage duration once ownership or borrowing spans a callback**. Cleanup must be tied to the true completion signal of the asynchronous operation.

## 3. Choose One Explicit Ownership Contract

Several common models exist:

| Model | Who owns the resource? | Who cleans up? | What may the callback do? |
|---|---|---|---|
| Borrow during callback | Component calling the API | Component calling the API after callback completes | Use temporarily, do not close |
| Transfer ownership | Callback/recipient after transfer | Recipient | Use and close when done |
| Reference-counted shared ownership | Group of owners per contract | Component releasing the final reference | Retain/release references per API |
| Framework-managed resource | Framework | Framework | Follow framework lifetime and rules |

Do not leave the contract ambiguous, such as "the callback receives a stream and handles it if needed." Both sides might close it, or both might assume the other will.

If the API cannot express ownership through the type system, document it explicitly in Javadoc or documentation: whether the resource is borrowed or transferred, whether the callback may retain references after returning, and at which terminal event cleanup happens.

## 4. Borrowing Resources in Synchronous Callbacks

When a callback is invoked synchronously and the API guarantees the callback completes before returning, the owner can close the resource after the callback:

~~~java
static <T> T withInput(
        Path path,
        Function<InputStream, T> action) throws IOException {

    try (InputStream input = Files.newInputStream(path)) {
        return action.apply(input);
    }
}
~~~

`withInput`'s contract must stipulate that `action` may only use the stream during the invocation. The callback must not store the stream for later use after returning or spawn an asynchronous task that continues using that stream.

If the callback creates an asynchronous task and returns immediately, `try-with-resources` still closes the stream as soon as the callback returns. In that case, the API must return a completion stage representing the entire resource usage period or transfer ownership explicitly.

## 5. Transferring Ownership to a Callback

When a callback receives ownership, the transferring party must no longer use or close the resource. The recipient is responsible for cleanup on every exit path.

Example API accepting a stream and transferring ownership to a consumer:

~~~java
void processOwnedStream(InputStream input) {
    executor.execute(() -> {
        try (input) {
            parseAndStore(input);
        } catch (IOException failure) {
            reportFailure(failure);
        }
    });
}
~~~

The contract in this example is that ownership transfers only when `execute` returns normally. The caller must not close the stream after the call succeeds. If `execute` throws `RejectedExecutionException`, the caller remains the owner and must close the stream. The executor should use `AbortPolicy` or a policy whose rejection behavior is explicitly handled. Do not use a silent `DiscardPolicy` for ownership-transfer APIs without a cleanup hook for discarded tasks; `execute` could return normally even though the task will never run.

A safer variant is accepting a factory so the task creates the resource within its own scope:

~~~java
void processFile(Path path) {
    executor.execute(() -> {
        try (InputStream input = Files.newInputStream(path)) {
            parseAndStore(input);
        } catch (IOException failure) {
            reportFailure(failure);
        }
    });
}
~~~

Here the task creates and owns the stream. If the executor rejects the task before running, no stream is opened. If opening the stream fails, the exception is handled inside the task. This is usually the simplest approach when resources can be opened in the worker.

## 6. Transfers Must Have a Deterministic Effective Point

An ownership-transferring API should define when the transfer takes effect. Examples:

- When the method is called.
- When the task is successfully enqueued.
- When the callback starts.
- When the recipient calls `take()` or `claim()`.
- When a specific stage completes.

If the transfer point is unclear, both sides might believe they are the owner for an interval, or neither might clean up when an error occurs.

With task queues, also account for tasks that never run: cancelled queues, executor shutdown, rejection, or discarded tasks. If the resource was already acquired before enqueuing, the component owning the pending task must still close the resource if the task is dropped.

One way to reduce risk is to acquire resources only after the task starts. If acquiring before enqueuing is unavoidable, the task needs a discard/cancel path to return the resource.

## 7. Using CompletionStage to Represent Resource Usage Duration

An asynchronous callback should return a `CompletionStage` representing the entire work using the resource. The owner can attach cleanup to the completion of that stage.

For example, a resource is borrowed for an asynchronous operation and the owner closes it when the operation completes:

~~~java
static <R extends AutoCloseable, T> CompletionStage<T> useAsync(
        R resource,
        Function<R, ? extends CompletionStage<T>> operation) {

    final CompletionStage<T> work;
    try {
        work = Objects.requireNonNull(operation.apply(resource));
    } catch (RuntimeException | Error failure) {
        closePreservingFailure(resource, failure);
        throw failure;
    }

    return work.whenComplete(
            (value, failure) -> closePreservingFailure(resource, failure)
    );
}

static void closePreservingFailure(
        AutoCloseable resource,
        Throwable originalFailure) {

    try {
        resource.close();
    } catch (Exception closeFailure) {
        if (originalFailure != null) {
            originalFailure.addSuppressed(closeFailure);
        } else {
            throw new CompletionException(closeFailure);
        }
    }
}
~~~

The example omits imports and resource creation. `useAsync` retains ownership throughout the stage returned by `operation`. When the stage completes normally or exceptionally, `whenComplete` executes cleanup. If calling `operation.apply` throws synchronously, the resource is also closed before the error is rethrown.

`closePreservingFailure` preserves the operation's exception as the primary failure and attaches close errors via `addSuppressed`. If the operation succeeds but close fails, the resulting stage completes exceptionally with the close failure.

Crucial contract: the stage returned from `operation` must complete only after all callbacks still using the resource have stopped. If `operation` returns a stage that completes prematurely while continuing to use the resource in a detached task, cleanup can still happen too early.

## 8. thenApply, thenCompose, and whenComplete Have Different Roles

Callbacks in `CompletionStage` serve distinct purposes:

- `thenApply`: transforms the result value synchronously in the next stage.
- `thenCompose`: chains a new stage created from the previous result, representing asynchronous composition.
- `whenComplete`: observes the result or failure and is typically used for cleanup/metrics without altering the result value when the action succeeds.
- `handle`: processes both result and failure and produces a new result value.

Example chaining operations sharing a resource:

~~~java
CompletionStage<Parsed> result =
        readHeaderAsync(channel)
                .thenCompose(header -> readBodyAsync(channel, header))
                .thenApply(this::parse);
~~~

If `channel` is used across all three stages, the owner must only close it after the final stage. Closing `channel` after `readHeaderAsync` will fail the body-reading stage. `whenComplete` can be attached to the final stage to release the channel.

Do not attach cleanup to an intermediate stage if subsequent stages still need the resource. Identify which stage represents the full lifetime.

## 9. Which Thread Can a Callback Run On?

Do not assume callbacks always run on the thread that called the API or on a specific executor. Depending on stage state and registration method, a callback may run immediately on the thread completing the stage or the registering thread if the stage is already complete.

Methods with the `Async` suffix usually allow specifying an executor:

~~~java
stage.thenApplyAsync(this::transform, cpuExecutor);
~~~

Cleanup callbacks should be designed appropriately for the executing thread:

- Do not assume thread-local context is always present.
- Do not hold caller locks when registering callbacks if callbacks might run inline.
- Do not perform heavy blocking work on latency-sensitive completion threads.
- Do not offload cleanup to an executor that may already be shut down without a fallback, if doing so prevents the resource from being released.

Closing a file descriptor or releasing a lease is usually fast, but closing network/native resources may have blocking behavior depending on the API. Read the specific resource contract and select a cleanup executor if needed.

## 10. Successful, Failing, and Exception-Throwing Callbacks

Every callback using a resource must have a cleanup path for both success and failure. If a callback throws an exception before registering the next stage, the resource must still be closed or transferred to another owner.

With `CompletionStage`, exceptional completion propagates down the stage chain until handled by an error-handling stage. `whenComplete` is suited for cleanup regardless of success or error; `handle` is suited when turning an error into a replacement result per business policy.

Do not swallow exceptions just to clean up:

~~~java
stage.whenComplete((value, failure) -> {
    try {
        resource.close();
    } catch (Exception closeFailure) {
        if (failure != null) {
            failure.addSuppressed(closeFailure);
        } else {
            throw new CompletionException(closeFailure);
        }
    }
});
~~~

If the cleanup callback itself throws, the returned stage can complete exceptionally. Preserve the original exception and do not let cleanup failures mask the primary error. Even if resource close cannot fail per contract, unexpected runtime errors should still be recorded.

## 11. Cancellation Does Not Mean the Resource Stopped Being Used

Cancellation is usually a stop request, not proof that the task has finished. With `Future.cancel(true)`, the running thread is requested to be interrupted; the task must cooperate by checking interrupts or calling interrupt-responsive blocking APIs.

Example:

~~~java
void copy(InputStream input, OutputStream output) throws IOException {
    byte[] buffer = new byte[8192];

    while (!Thread.currentThread().isInterrupted()) {
        int count = input.read(buffer);
        if (count < 0) {
            return;
        }
        output.write(buffer, 0, count);
    }

    throw new CancellationException("Copy interrupted");
}
~~~

This example only illustrates checking interrupts between reads. If `read()` blocks and does not respond to interrupts, the task may not stop immediately. Use timeouts or dedicated close/cancel mechanisms per the stream/channel contract.

Do not close a resource immediately upon receiving a cancellation request if the task might still be using it and closing would cause an unsafe race. The owner must know the operation actually finished or the resource API must specify that close is a safe cancellation mechanism. Cleanup must then synchronize with the terminal state.

## 12. Timeouts Do Not Automatically Stop Background Operations

Caller timeout and operation stop time are two separate events. For instance, `orTimeout` can complete a `CompletableFuture` exceptionally after a deadline, but does not automatically ensure underlying I/O or background tasks have stopped using resources.

Similarly, `CompletionStage` does not define a universal cancellation protocol. Cancelling a derived stage does not automatically cancel source stages or interrupt running threads. For a `CompletableFuture` created from an executor task, cancel is also not proof that background code has stopped. Retain the completion signal of the actual operation using the resource and tie cleanup to that signal; timeout-facing stages should only report the timeout result to the caller.

If a caller times out and closes a resource while the operation is still running, it can create a race: the operation reads/writes right as the resource closes. If the resource is not closed, the task may continue running and hold files/sockets/connections after the caller gave up.

A complete timeout policy must define:

1. How the deadline is passed to the operation.
2. How cancellation is sent to the underlying task or I/O.
3. How a waiting operation is unblocked.
4. Which signal confirms the operation has stopped.
5. When the resource is released.
6. How to handle an operation that does not stop within the allowed time.

Prefer timeouts on real I/O APIs (connect/read/write/statement timeouts) and propagate cancellation to the task. Do not treat completing a timeout future as confirmation that a resource is safe to close.

## 13. Ensuring Exactly-Once Release Under Multiple Terminal Signals

An operation may receive multiple signals close together: callback completion, cancellation, timeout, or shutdown. If each path calls close independently, the resource could be closed multiple times or a lease returned twice.

A simple guard can protect non-idempotent cleanup operations:

~~~java
final class OnceClose implements AutoCloseable {
    private final AutoCloseable resource;
    private final AtomicBoolean closed = new AtomicBoolean();

    OnceClose(AutoCloseable resource) {
        this.resource = resource;
    }

    @Override
    public void close() throws Exception {
        if (closed.compareAndSet(false, true)) {
            resource.close();
        }
    }
}
~~~

`OnceClose` ensures only one caller attempts to perform the close operation. The flag is set before calling `close`, so if `close` throws an exception, the guard does not automatically retry on subsequent calls. Define a separate policy for close failures. The guard also does not make closing a resource safe while another thread is still using it. Lifetime synchronization must still ensure release happens only after all borrowers finish or when the resource API supports concurrent close.

With resource pools, releasing a lease twice can hand the same connection to two borrowers. A one-shot guard or stateful lease object helps catch errors, though it does not replace the ownership contract.

## 14. Using Leases for Pooled Resources

When a resource comes from a pool, the caller typically does not own the underlying connection/socket; the caller owns a lease representing usage rights for a period of time. Closing the lease usually means returning the resource to the pool.

A good API makes this clear:

~~~java
try (ConnectionLease lease = pool.acquire(timeout)) {
    Connection connection = lease.connection();
    return executeQuery(connection);
}
~~~

In synchronous code, the lease is returned when the scope ends. With asynchronous callbacks, the lease must live until the entire operation completes:

~~~java
ConnectionLease lease = pool.acquire(timeout);

CompletionStage<Result> query;
try {
    query = executeAsync(lease.connection());
} catch (RuntimeException | Error failure) {
    closePreservingFailure(lease, failure);
    throw failure;
}

return query.whenComplete(
        (value, failure) -> closePreservingFailure(lease, failure)
);
~~~

This example assumes `executeAsync` completes after the driver no longer uses the connection and `ConnectionLease.close()` returns the connection to the pool. The example uses the `closePreservingFailure` helper from the earlier `CompletionStage` section; the helper preserves the original exception and attaches close errors as suppressed exceptions. Check the driver/pool contract: some APIs require the connection to stay open until the callback completes; some have separate terminal callbacks. Do not return the lease while the driver is still reading/writing.

If `executeAsync` can return null or has callback registration that fails, handle it like a synchronous error and return the lease. If closing the lease can throw an exception, apply the rule of preserving the primary error and recording cleanup errors.

## 15. Reference-Counted Resources and Shared Buffers

Some libraries use reference counting for buffers or messages. A component acquiring an additional retention right must call retain per the API; every owner must release exactly once.

A common example in the Netty ecosystem is `ByteBuf`: the reference count determines when backing memory can be freed. When a callback retains a buffer after returning from the current callback, it must follow the library's retain/release contract. Merely keeping a Java reference does not necessarily increment the native resource's reference count.

Rules to remember:

- Do not release a buffer still used by another callback.
- Do not retain without a corresponding release path.
- Every retain must have a clear owner responsible for release.
- Do not use a buffer after its reference count reaches 0.
- If the API only permits using the buffer inside the callback, copy the data you need to keep rather than retaining the reference.

With heap `ByteBuffer`s, lifetime usually follows GC of the object and backing array. With direct buffers, native memory has its own lifecycle and reclamation mechanism; keeping references long-term can increase direct memory. Do not assume all buffers share the same contract.

## 16. Ownership in Stream Callbacks

With streams processing multiple items, callbacks may be invoked repeatedly (`onNext`) and then finish with `onComplete`, `onError`, or cancellation. Ownership must be defined at two levels:

- **Stream/subscription:** who closes the channel or subscription when the entire stream finishes?
- **Each item:** is the item borrowed inside the callback or can it be retained after the callback returns?

If an item is a reference-counted buffer, a callback wanting to store the item for later processing must retain or copy per contract. If the item is only valid during the callback, do not put that reference into a queue for another worker to use after the callback finishes.

Terminal callbacks must clean up exactly once. If the subscription is cancelled, cleanup must release stream resources and any held items. With backpressure, do not request more items when the consumer lacks processing capacity; otherwise internal queues can hold many items and extend buffer lifetimes.

## 17. Do Not Retain Resources in Detached Callbacks

A common mistake is a callback receiving a resource and spawning a new task without tying the new task's lifetime to the original stage:

~~~java
stage.thenAccept(value -> {
    executor.execute(() -> use(resource, value));
});
~~~

The `thenAccept` callback ends immediately after enqueuing the task. The root stage may complete and the owner may close the resource while the new task is still using it.

If you need to chain tasks, return that task's stage using `thenCompose`:

~~~java
CompletionStage<Void> result =
        stage.thenCompose(value ->
                CompletableFuture.runAsync(
                        () -> use(resource, value),
                        executor
                )
        );
~~~

Now the resulting stage represents the enqueued task. The owner can attach cleanup to `result.whenComplete(...)`, provided the task actually finishes before the stage completes and cancellation semantics are defined.

If the executor rejects the task, the stage created by `runAsync` completes exceptionally; cleanup attached to the final stage still gets to run. If an API enqueues via callback without returning a stage or terminal signal, the owner cannot accurately tell when the resource is done being used.

## 18. Do Not Perform Heavy Cleanup in Completion Callbacks

Completion callbacks may execute on an I/O completion thread or a worker processing stage chains. If cleanup performs network calls, waits on long locks, or flushes large data, the callback can block progress of other work.

Recommendations:

- Close/release quickly if the contract allows.
- Offload heavy cleanup to a separate bounded executor.
- Keep a fallback if the cleanup executor has shut down or rejects tasks.
- Do not let cleanup tasks be dropped without an eventual mechanism to reclaim resources.
- Count pending cleanups, cleanup failures, and close duration.

If cleanup must run regardless of executor shutdown, a shutdown strategy is needed: stop admitting new work, wait for pending cleanups, and then close higher-level resources. An unmanaged cleanup executor can become a new source of leaks.

## 19. Observing Ownership and Cleanup at Runtime

To detect resources held too long, record:

- Resource type and pool/owner name.
- Time of acquisition or opening.
- Task ID/correlation ID in logs or traces.
- Time transfer/borrow started.
- Time callback or operation completed.
- Time of close/release.
- Lease duration and active lease count.
- Cancellations/timeouts/rejections before the resource was used.
- Cleanup failures and abnormal release counts.

Do not use resource IDs, request IDs, or user IDs as metric labels if cardinality can grow unboundedly. Per-operation details belong in sampled logs/traces; aggregate metrics by resource type, pool, and outcome.

For connection pools, track active/idle/pending, acquire wait, and connection hold time. For files/sockets, track open handle counts and lifetimes. For direct buffers, track direct memory and retained buffer counts. Correlate these metrics with task age, queue depth, cancellations, and heap live set to find resources held by slow callbacks.

## 20. Testing Transfer, Cancellation, and Cleanup

Test all exit paths, not just the happy path:

1. Callback completes normally and resource is closed/released once.
2. Callback throws synchronously before returning a stage.
3. Stage completes exceptionally after the callback has returned.
4. Callback is invoked but the next task is rejected by the executor.
5. Caller requests cancellation while the operation is running.
6. Timeout occurs while underlying I/O has not stopped.
7. Shutdown happens while a task is running and while a task is queued.
8. Callback is invoked concurrently with cancellation or timeout.
9. Cleanup itself throws an exception and the original exception is preserved.
10. Resource lease is never returned twice or used after release.

Use `CountDownLatch`, barriers, or controllable futures to govern event ordering in tests. Avoid using `Thread.sleep()` to assume a race occurred. Use fake resources counting close calls to verify exactly-once behavior, and fake operations that delay completion to verify the resource stays open while callbacks are still using it.

Also test tasks rejected before running. If ownership transferred before enqueuing, tests must verify the resource is closed when rejection happens. If ownership only transfers after successful enqueuing, tests must verify the caller remains responsible when submission fails.

## 21. Process for Designing Ownership Across Callbacks

1. **Identify the resource:** file, socket, connection lease, buffer, or native handle.
2. **Choose the owner:** designate a single component with ultimate responsibility.
3. **Define callback rights:** borrow, transfer, or retain under a reference-counting contract.
4. **Define lifetime:** which callback marks the true end of the operation?
5. **Chain all async work:** use terminal stages/callbacks to cover every task still using the resource.
6. **Handle failure paths:** synchronous errors, exceptional completion, rejections, and cleanup failures.
7. **Handle cancellation/timeout:** distinguish a stop request from confirmation of stopping.
8. **Guard release:** ensure cleanup runs once and never while a borrower is still using it.
9. **Observe:** measure resource hold time, active leases, and cleanup failures.
10. **Test races:** verify completion, cancellation, shutdown, and rejection do not cause leaks or double releases.

## 22. Review Checklist

- [ ] Does the API state clearly whether the callback borrows or receives ownership?
- [ ] Is there one owner responsible for final cleanup?
- [ ] Are resources prevented from closing while async operations are still using them?
- [ ] Does `try-with-resources` cover only truly synchronous work?
- [ ] Does `CompletionStage` represent the entire resource lifetime?
- [ ] Is `thenCompose` used when chaining async tasks; are tasks never detached from the stage?
- [ ] Is there cleanup for callback throws, exceptional completion, and rejections?
- [ ] Is a cancellation request not confused with a stopped operation?
- [ ] Is a timeout not treated as proof underlying I/O has finished?
- [ ] Are resource leases returned exactly once?
- [ ] Do reference-counted buffers obey retain/release contracts?
- [ ] Do cleanup failures avoid masking the original exception?
- [ ] Do cleanup callbacks avoid blocking completion threads for too long?
- [ ] Are there metrics/logs for acquire, transfer, lifetime, release, and failures?
- [ ] Are completion, cancellation, timeout, shutdown, and races tested?

Transferring resources across callbacks is only safe when usage rights and cleanup responsibility move under one clear contract. Let the completion signal represent when the resource truly stops being used, handle cancellation and timeouts separately, and ensure exactly-once release. This keeps files, sockets, connections, and buffers alive for their proper lifetimes while preventing both premature closing and leaks from unclaimed ownership.
