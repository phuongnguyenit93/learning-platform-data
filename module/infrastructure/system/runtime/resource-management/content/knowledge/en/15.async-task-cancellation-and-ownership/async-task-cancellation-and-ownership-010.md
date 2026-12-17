# Preventing Late Callbacks from Using Closed Resources

In asynchronous applications, a request may end before all child tasks or callbacks finish. A user closes a screen, a client disconnects, a deadline expires, or a component starts shutting down; meanwhile, an already-scheduled callback can still execute later. If the callback holds a reference to a connection, file, socket, buffer, or client that has already been closed, it can cause errors such as `ClosedChannelException`, `IOException`, illegal state errors, or access to stale data.

The root cause typically lies in ownership and lifecycle. Who creates the resource? Who has authority to close it? How long does an asynchronous task borrow the resource? Does cancelling the task actually stop the background operation? Does the callback still belong to the current request/generation?

The solution requires coordinating three mechanisms:

- **Ownership:** one clear owner responsible for closing the resource; child tasks only borrow or receive explicitly transferred ownership.
- **Cancellation:** request the work to stop and propagate cancellation signals down to waiting operations.
- **Lifetime/lease:** the resource is physically closed only after all operations using it have finished or released their leases.

A late callback must also check whether it is still allowed to mutate application state. A callback may become invalid even while the resource it used is still alive.

This lesson belongs to the **RUNTIME_RESOURCE_MANAGEMENT** module: managing CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; controlling allocation/reclamation lifecycles, setting timeouts, bounding load, monitoring JVM/containers, and resolving bottlenecks or leaks. The focus is managing asynchronous task ownership so callbacks do not use resources after the owner has closed or replaced them.

## 1. The Late Callback Problem

Consider a screen loading data:

1. A request creates a file/channel or opens a resource scope.
2. A background task starts reading data asynchronously.
3. The user switches screens; the owner closes the resource.
4. The completion callback runs afterward and keeps reading from the channel or writing to old state.

The sequence can be illustrated as:

~~~text
Owner          Async task             Callback
  |                |                     |
  |-- start ------>|                     |
  |                |---- pending ------->|
  |-- close resource                     |
  |                |---- completion ---->|
  |                                      |-- use closed resource
~~~

A callback arriving after close time is not necessarily a scheduler bug. The scheduler merely runs work that was registered. The bug lies in callback lifecycles and resource lifecycles not being coordinated.

### 1.1. Three Questions to Separate

| Question | Meaning | Appropriate mechanism |
|---|---|---|
| Was the work requested to cancel? | Owner no longer needs the result | Cancellation token/handle |
| Has the work stopped using the resource? | No operations are still accessing the resource | Completion/termination signal and lease |
| Is the callback still valid? | Result still belongs to the current request or generation | Generation/version check |

These three questions are not equivalent. `cancel()` may only set a cancelled state or send an interrupt; it does not always prove the background operation has stopped. Conversely, a task may complete normally yet its callback is already stale because the owner moved on to a new request.

## 2. Identifying Owner and Borrower

Every resource needs an owner responsible for its lifecycle. Other tasks may only borrow the resource within an agreed scope.

Examples:

| Resource | Typical owner | Borrower |
|---|---|---|
| DataSource/connection pool | Application or service container | Repository/task borrowing a connection per operation |
| Shared HTTP client | Application/service | Request task borrowing client; response body has its own lifecycle |
| Socket/channel | Connection/session component | Active read/write operation |
| File stream | Reading/writing task or component owning the file | Callback processing data while stream is open |
| Direct buffer | Allocator/pool or allocating component | Pipeline processing buffer under a lease |
| Request context | Request scope | Child tasks permitted by the request to run |

A child task must not close a `DataSource`, shared HTTP client, or pool that it merely borrows. Conversely, an owner must not close a stream or buffer while a borrower is still using it without a coordination protocol.

### 2.1. Distinguishing close, release, and cancel

- **close:** the owner ends the lifecycle of a resource or handle.
- **release:** the borrower returns a borrowed resource, such as returning a connection to a pool or releasing a buffer lease.
- **cancel:** requests the task not to continue work.
- **complete:** the task reports completion per the API contract.
- **terminate:** execution has actually stopped and no longer accesses the resource.

With connection pools, closing a borrowed `Connection` typically returns the connection to the pool; it does not close the entire pool. With a shared HTTP client, cancelling one request does not mean closing the client. Use the right API and the right owner.

## 3. The OPEN, CLOSING, and CLOSED Lifecycle Model

A resource shared with asynchronous tasks should have explicit lifecycle states:

| State | Allow new acquires? | Tasks holding leases? | Meaning |
|---|---|---|---|
| OPEN | Yes | May exist | Resource accepts new borrowers |
| CLOSING | No | May still exist | Owner requested close; waiting for current borrowers to release |
| CLOSED | No | None | Resource has been physically closed |

State transitions:

~~~text
          beginClose()
    OPEN ----------------> CLOSING
                              |
                    last lease released
                              |
                              v
                           CLOSED
~~~

When the owner transitions to `CLOSING`, new tasks cannot borrow the resource. Borrowers already holding leases are allowed to finish within permitted bounds; the last borrower releasing its lease triggers physical close. Thus, the resource is not closed in the middle of an active operation.

If the system requires emergency close, a dedicated policy is needed: request cancellation, wait for termination within a deadline, then invoke an abort/close API with an explicit contract for running operations. Never assume every resource type can be force-closed without breaking borrowers.

## 4. Leases / Reference Counting to Protect Lifetime

A lease grants the right to use a resource for a period of time. The owner only closes the resource after stopping new leases and once all active leases are returned.

A lease should have these properties:

- Acquire succeeds only when the resource is `OPEN`.
- Each acquire increments the active borrower count.
- Releasing/closing a lease takes effect at most once.
- The owner transitions to `CLOSING` to reject new acquires.
- Releasing the final lease triggers physical close.
- Invoking `resource.close()` occurs outside the management lock to avoid holding the lock while potentially blocking cleanup executes.

Minimal implementation example:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.locks.ReentrantLock;

final class LeaseGate<T extends AutoCloseable> {
    private enum State { OPEN, CLOSING, CLOSED, CLOSE_FAILED }

    private final ReentrantLock lock = new ReentrantLock();
    private final T resource;
    private State state = State.OPEN;
    private int leases;
    private boolean closeStarted;

    LeaseGate(T resource) {
        this.resource = resource;
    }

    Lease<T> acquire() {
        lock.lock();
        try {
            if (state != State.OPEN) {
                return null;
            }
            leases++;
            return new Lease<>(this, resource);
        } finally {
            lock.unlock();
        }
    }

    void beginClose() throws Exception {
        T closeNow = null;
        lock.lock();
        try {
            if (state == State.OPEN) {
                state = State.CLOSING;
            }
            if (state == State.CLOSING && leases == 0 && !closeStarted) {
                closeStarted = true;
                closeNow = resource;
            }
        } finally {
            lock.unlock();
        }
        closeOutsideLock(closeNow);
    }

    private void release() throws Exception {
        T closeNow = null;
        lock.lock();
        try {
            if (leases <= 0) {
                throw new IllegalStateException("Invalid lease count");
            }
            leases--;
            if (state == State.CLOSING && leases == 0 && !closeStarted) {
                closeStarted = true;
                closeNow = resource;
            }
        } finally {
            lock.unlock();
        }
        closeOutsideLock(closeNow);
    }

    private void closeOutsideLock(T value) throws Exception {
        if (value == null) {
            return;
        }
        try {
            value.close();
            lock.lock();
            try {
                state = State.CLOSED;
            } finally {
                lock.unlock();
            }
        } catch (Exception | Error failure) {
            lock.lock();
            try {
                state = State.CLOSE_FAILED;
            } finally {
                lock.unlock();
            }
            throw failure;
        }
    }

    static final class Lease<T extends AutoCloseable>
            implements AutoCloseable {
        private final LeaseGate<T> owner;
        private final T value;
        private final AtomicBoolean released = new AtomicBoolean();

        private Lease(LeaseGate<T> owner, T value) {
            this.owner = owner;
            this.value = value;
        }

        T value() {
            if (released.get()) {
                throw new IllegalStateException("Lease has already been released");
            }
            return value;
        }

        @Override
        public void close() throws Exception {
            if (released.compareAndSet(false, true)) {
                owner.release();
            }
        }
    }
}
~~~

This pattern illustrates a resource with one owner and multiple borrowers. `beginClose()` rejects new borrowers; if leases remain, the resource is closed only after the last lease releases. `closeStarted` guarantees only one thread calls physical close. If closing fails, the `CLOSE_FAILED` state must be logged/alerted and handled according to application policy; do not assume the resource closed successfully.

Leases protect lifetime, not thread safety of the resource itself. Borrowers must still obey the resource's concurrency contract. Each lease should have one owner using and releasing it; do not share a lease and close it concurrently from multiple threads. `value()` returns the resource reference, so callers must not retain that reference for use after the lease closes.

In production systems, add a close-completion signal, metrics for open leases, lease age, shutdown wait timeouts, and handling for hung borrowers. If the final lease never releases, the resource will never close; that is a leak signal to observe.

## 5. Tying Leases to Asynchronous Tasks

A task must hold its lease for the entire duration it might access the resource. Release the lease in `finally` or `try-with-resources` so all success/failure paths return the lease.

Example with an executor-managed task:

~~~java
LeaseGate.Lease<ReadableChannel> lease = gate.acquire();
if (lease == null) {
    throw new IllegalStateException("Resource is closing");
}

try {
    executor.execute(() -> {
        try (LeaseGate.Lease<ReadableChannel> held = lease) {
            if (token.isCancelled()) {
                return;
            }

            Data data = held.value().readWithTimeout();
            if (!token.isCancelled()) {
                publishImmutableResult(data);
            }
        } catch (Exception failure) {
            reportFailure(failure);
        }
    });
} catch (RuntimeException rejected) {
    try {
        lease.close();
    } catch (Exception cleanupFailure) {
        rejected.addSuppressed(cleanupFailure);
    }
    throw rejected;
}
~~~

This example assumes `ReadableChannel.readWithTimeout()` has a timeout and the task is the sole borrower of the lease. If the executor rejects the task, the caller releases the lease immediately. If the task is accepted, the lease is held until the task finishes and the resource is not closed by the owner mid-read.

If `publishImmutableResult` only uses data detached from the resource, you can end the lease first and dispatch the callback afterward. If the callback still accesses the channel, buffer, or response body, the lease must cover the callback's entire usage window.

### 5.1. Callbacks That Need Only Detached Data

A good design converts data into an immutable result before dispatching the callback:

~~~java
Data immutableResult;
try (LeaseGate.Lease<ReadableChannel> held = lease) {
    immutableResult = held.value().readAndDecode();
}

callbackExecutor.execute(() -> {
    if (generationIsCurrent(expectedGeneration)) {
        applyResult(immutableResult);
    }
});
~~~

Here, the lease is released before the callback runs. The callback no longer holds a reference to the channel; it only uses detached data. If the callback arrives late, the generation check prevents it from updating stale state.

Do not call data immutable if it contains a mutable `ByteBuffer`, stream, lazy iterator, entity attached to a closed session, or a view referencing a pooled/reused buffer. The result must be independent of the source resource's lifetime.

## 6. Cancellation Does Not Mean Termination

This point requires special attention. Cancellation is usually a request, not proof that the operation has stopped.

| API / Mechanism | Behavior to understand |
|---|---|
| `Future.cancel(true)` | Requests cancellation; may interrupt running thread if supported, but task may ignore interrupts |
| `Future.cancel(false)` | Does not request interrupting a running task; prevents or cancels per API state |
| `CompletableFuture.cancel(true)` | `mayInterruptIfRunning` parameter does not control the executing thread; do not rely on it to stop background I/O |
| `CompletionStage` | Has no universal cancellation contract across upstream computations |
| `ScheduledFuture.cancel(true)` | Requests cancelling the run per API; running task must cooperate with interrupts |
| Custom cancellation token | Only sends a signal; workers must check the token and blocking operations need timeouts/abort mechanisms |

For example, a `CompletableFuture` may transition to the cancelled state and trigger cancellation-handling callbacks while underlying work keeps running or the I/O library has not stopped using the socket. If the cancellation callback releases the lease immediately, the owner may close the socket while I/O is still accessing it.

Rule:

**Release the lease only once a reliable signal confirms the borrower is no longer using the resource.**

That signal can be:

- The worker has exited its `try/finally`.
- An API provides a termination/completion signal guaranteeing no further resource access.
- An operation handle confirms stopping and cleanup.
- A dedicated close/abort protocol supported by the resource API has completed.

Do not treat the cancelled state of an outer wrapper future as a termination signal if the underlying API does not guarantee it.

## 7. Propagating Cancellation to Child Operations

Cancellation must propagate along the ownership tree:

~~~text
Request owner
   |
   +-- Task A
   |     +-- HTTP operation
   |     +-- response body
   |
   +-- Task B
         +-- DB operation
         +-- buffer lease
~~~

When the request is cancelled:

1. Mark the request's cancellation token.
2. Stop admitting new child tasks.
3. Send cancellation to active child tasks.
4. Each task checks the token at safe points.
5. I/O APIs receive timeout/cancel/abort per contract.
6. Tasks clean up and release leases after actually stopping resource usage.
7. The owner begins closing the resource when no borrowers remain.

Minimal token example:

~~~java
import java.util.concurrent.CancellationException;
import java.util.concurrent.atomic.AtomicBoolean;

final class CancellationToken {
    private final AtomicBoolean cancelled = new AtomicBoolean();

    boolean cancel() {
        return cancelled.compareAndSet(false, true);
    }

    boolean isCancelled() {
        return cancelled.get();
    }

    void throwIfCancelled() {
        if (isCancelled()) {
            throw new CancellationException("Task has been cancelled");
        }
    }
}
~~~

This token only provides state. It does not automatically interrupt threads, close sockets, or cancel futures. The owner needs to keep a list of handles to cancel or use a cancellation scope/structured concurrency mechanism appropriate for the JDK/framework in use.

Check the token before starting each resource-heavy step, before enqueuing child tasks, and before publishing results. For blocking operations, the token must be paired with timeouts or APIs that can wake up on cancel.

## 8. Preventing Stale Callbacks with Generation/Version Checks

A callback may run after the owner has already started a new request. Even if the new resource is still open, the old request's result must not overwrite the new state.

Example:

1. Generation 10 starts loading data.
2. The user changes a filter; generation 11 starts.
3. Generation 11 finishes first.
4. Generation 10's callback arrives later and overwrites generation 11's result.

Use a generation token:

~~~java
final class ViewState {
    private long generation;
    private boolean closed;
    private Result current;

    synchronized long beginLoad() {
        if (closed) {
            throw new IllegalStateException("View is closed");
        }
        return ++generation;
    }

    synchronized boolean applyIfCurrent(long expected, Result result) {
        if (closed || generation != expected) {
            return false;
        }
        current = result;
        return true;
    }

    synchronized void close() {
        closed = true;
        generation++;
    }
}
~~~

When the callback completes:

~~~java
long expectedGeneration = viewState.beginLoad();

loadAsync().whenComplete((result, failure) -> {
    if (failure != null) {
        return;
    }
    viewState.applyIfCurrent(expectedGeneration, result);
});
~~~

Checking the generation and updating state occur inside the same `synchronized` method, so a close or a new generation cannot interleave between the two steps. The critical section only updates in-memory state; do not perform I/O, wait on queues, or invoke external callbacks inside the lock.

Generation checks protect result validity, not resource liveness. If the callback needs to use a resource, a lease is still required. If the callback only uses an immutable result, a generation check can suffice to prevent stale side effects.

## 9. Do Not Let Callbacks Close the Owner's Resources

Callbacks are often registered in one component but execute on a different thread at a different time. If a callback calls `close()` on a shared resource, it may close a resource another request is still using.

Rules:

- The owner that created the resource decides when to close.
- Borrowers release leases; they do not close the underlying resource unless they own it.
- Ownership transfer must be explicit—for instance, an API returning a new stream whose caller assumes close responsibility.
- Callbacks receive only bounded handles/leases, not authority to close the entire pool/client.
- `close()` should be idempotent at the owner level if multiple shutdown paths might call it.
- Do not retain raw resource references after the lease expires.

For example, a repository receives a `DataSource` owned by the application container. The repository only opens and closes individual `Connection`s; it never calls `dataSource.close()` when a request finishes. Conversely, if a task creates its own private file stream for that task, the task may own and close the stream in `try-with-resources`.

## 10. Handling Already-Scheduled Callbacks When the Owner Closes

A callback may already be sitting in an executor's queue when the owner transitions to `CLOSING`. Three approaches:

1. **Cancel before running:** if the callback has not started and the `Future`/handle supports cancellation, cancel it; still verify cleanup of the root task.
2. **Run as a no-op:** the callback checks owner state/generation and exits immediately if closed or stale.
3. **Complete with independent data:** if the callback only needs an immutable result, let it run without allowing access to the closed resource.

Do not rely on shutting down an executor to automatically erase all callbacks or guarantee running callbacks have stopped. `shutdown()` generally lets submitted tasks continue; `shutdownNow()` only requests interrupts and returns unstarted tasks, unable to force tasks ignoring interrupts to stop.

If the callback executor is shut down and rejects the callback, handle `RejectedExecutionException`. If the callback was holding a lease, the rejection path must release the lease exactly once. If the callback held only immutable data, the dropped result can be recorded without affecting resources.

## 11. Callbacks and Response Bodies / Streams

A subtle scenario occurs when a future completes once response headers are ready, while the body stream still remains to be read. If the owner closes the response body or connection as soon as the future completes, the callback processing the body will fail.

With streams/bodies:

- Determine whether the API signals completion at headers, body start, or full body completion.
- If the response contains a stream, hold the lease until the stream is consumed/closed.
- Read the body with size limits or streaming; do not materialize unboundedly onto the heap.
- Close streams/bodies in `try-with-resources`.
- If the callback only needs decoded data, build an immutable result and release the stream lease before dispatching the callback.

Similarly, a `ByteBuffer` may be a view into pool-managed memory. Never return the buffer to the pool while a callback or I/O is still reading it. Use the allocator's reference count/lease and release exactly once.

## 12. Races Between Cancel, Callback, and Close

Events can happen concurrently:

- Owner calls cancel.
- Worker finishes I/O.
- Callback is submitted to an executor.
- Owner starts closing the resource.
- Callback checks generation.

A race cannot be solved solely with an unsynchronized boolean without a synchronization protocol. Define linearization points for state transitions:

- `OPEN -> CLOSING`: from this point, no new borrowers are accepted.
- `ACTIVE -> CANCEL_REQUESTED`: from this point, the worker must stop at a safe point.
- `LEASED -> RELEASED`: from this point, the borrower must not use the resource anymore.
- `CURRENT -> SUPERSEDED`: from this point, old callbacks must not publish state.

Atomic variables, locks, or state machines must enforce valid transitions and ensure cleanup runs only once. Never invoke `resource.close()` inside a state-management critical section if closing can block or call back re-entrantly.

### 12.1. Rules for Resolving Races

1. Acquire the lease and check owner state inside the same synchronization region.
2. When the owner closes, transition state first and only then cancel tasks.
3. Callbacks check cancellation/generation before side effects.
4. Leases release only after the last operation using the resource finishes.
5. Cleanup uses atomic flags or a state machine so it runs once.
6. Never hold locks while waiting for termination or calling I/O APIs.

Exact ordering can vary by API, but there must never be a window where the owner believes the resource has no borrowers left while a callback can still access it.

## 13. Bounded Timeouts and Shutdown

An owner should not wait indefinitely for callbacks during shutdown. Use a shared deadline:

1. Transition the owner to `CLOSING` to block new leases.
2. Send cancellation to child tasks.
3. Wait for task termination within the remaining time.
4. If tasks finish, leases are released and the resource closes.
5. If the deadline expires, record active borrowers and apply abort/force-close policies supported by the API.
6. Report an unclean shutdown state if resources remain in use or closing fails.

Never pretend shutdown succeeded while tasks still hold resources. Forced closing can be a valid policy for specific sockets/channels to wake up I/O, but verify what the API guarantees about in-flight operations and do not apply it blindly to every resource.

Useful metrics:

- Active lease count and maximum lease age.
- Active / cancel-requested / terminated task counts.
- Time from cancel request to termination.
- Count of callbacks dropped due to closed owner or stale generation.
- Close failure count and close duration.
- Count of resources still alive past the shutdown deadline.

## 14. Recommended Code Patterns

### 14.1. try-with-resources for Task-Owned Resources

~~~java
executor.submit(() -> {
    try (InputStream input = Files.newInputStream(path)) {
        return parse(input);
    }
});
~~~

The task creates the stream and owns it; the stream is closed when the task completes or throws an exception. If an external owner needs to cancel the task, verify whether the read API responds to interrupts/close.

### 14.2. Borrowing a Shared Resource via Lease

~~~java
Lease<SharedChannel> lease = channelGate.acquire();
if (lease == null) {
    throw new IllegalStateException("Channel is closing");
}

try (lease) {
    lease.value().write(message);
}
~~~

The owner can call `beginClose()` at any time. The channel only closes when the final borrower releases. Leases do not replace write synchronization if the channel does not support concurrent writes.

### 14.3. Callbacks Publishing Only on Current Generation

~~~java
long generation = state.beginLoad();

loadAsync().whenComplete((result, failure) -> {
    if (failure != null) {
        state.recordFailureIfCurrent(generation, failure);
        return;
    }
    state.applyIfCurrent(generation, result);
});
~~~

`recordFailureIfCurrent` and `applyIfCurrent` should check generation/closed state and update state atomically. Never call network or database APIs inside these synchronized methods.

### 14.4. Callback Cleanup Using finally

~~~java
CompletionStage<Result> stage = startOperation();

stage.whenComplete((result, failure) -> {
    try {
        if (failure == null && token.isActive()) {
            handleResult(result);
        }
    } finally {
        releaseOperationOwnership();
    }
});
~~~

This pattern is valid only if `stage` completion is a reliable termination signal for the operation and the callback is the sole owner of cleanup. If cancellation can complete the stage before the underlying operation stops using the resource, cleanup must move to the underlying operation's termination hook.

## 15. Common Mistakes

1. **Closing the resource immediately when calling cancel:** the task may still be running.
2. **Treating `CompletableFuture.cancel(true)` as an interrupt:** this parameter does not stop executing threads that way.
3. **Releasing a lease when a wrapper future is cancelled:** underlying I/O may still use the resource.
4. **Callbacks holding raw resource references:** the owner cannot tell borrowers are still active.
5. **Child tasks closing shared clients/pools:** breaks resources for other requests.
6. **Omitting generation checks:** stale results overwrite new state.
7. **Checking cancelled then performing non-atomic side effects:** cancellation can interleave between check and update.
8. **Holding connections/streams after task finishes:** resource leaks and pool exhaustion.
9. **Closing buffers before callbacks/I/O finish:** use-after-release or overwritten data.
10. **Using `ThreadLocal` to hold resources:** lifetime is hard to observe and cleanup is unclear.
11. **Believing `shutdownNow` stops every task:** tasks may ignore interrupts.
12. **Waiting indefinitely for cleanup:** shutdown hangs when a borrower does not terminate.
13. **Not handling executor rejection:** leases or permits leak when callbacks do not run.
14. **Calling close under management locks:** causes lock contention or callback re-entry.

## 16. Investigation Process for Callbacks Using Closed Resources

1. Identify the specific resource and the owner that creates/closes it.
2. Find all borrowers/callbacks holding references to the resource.
3. Record timestamps of acquire, cancel request, task termination, callback dispatch, and close.
4. Verify whether the cancellation API actually stops the operation or only changes future state.
5. Check whether callbacks can execute after the owner transitions to `CLOSING`.
6. Check whether streams/bodies/buffers were consumed/released before closing.
7. Build a timeline or wait-for/lifetime graph to see the race ordering.
8. Add leases or operation handles to extend lifetime across the proper scope.
9. Add generation checks to prevent stale callbacks from publishing state.
10. Ensure cleanup is idempotent and runs across all success/failure/rejection/cancel paths.
11. Add timeouts for operations and shutdown.
12. Reproduce with callback delays, concurrent cancellation, and executor shutdown.
13. Verify no callback uses resources after close, no leases leak, and the owner closes at most once.

## 17. Asynchronous Ownership Design Checklist

- Every resource has a clear owner and documented close/release authority.
- Borrowers receive only leases/handles within a granted lifetime scope.
- Owners transition `OPEN -> CLOSING` to reject new borrowers first.
- Leases release exactly once after the operation has truly stopped using the resource.
- Cancellation propagates to child tasks and I/O APIs have appropriate timeouts/aborts.
- Wrapper future cancelled states are not treated as proof of termination unless guaranteed by the API.
- Callbacks check generation/owner state before publishing side effects.
- Results passed to callbacks are immutable and independent of closed resources when possible.
- Response bodies, streams, connections, buffers, and file handles are closed/released by the proper owner.
- Executor rejections, callback exceptions, and shutdown all perform cleanup.
- Close does not execute inside lifecycle-management locks.
- Metrics exist for lease age, active tasks, cancel-to-termination, and close failures.
- Shutdown has deadlines and explicitly reports unfinished resources/tasks.
- Load/concurrency tests include cancel/close races and late callbacks.

Late callbacks are a lifetime coordination problem between owner, borrower, and scheduler. When ownership is clearly defined, tasks borrow resources via leases, cancellation is treated as a request until termination is confirmed, and callbacks check generations before side effects, applications can close resources at the right moment without causing use-after-close, leaks, or stale state updates.
