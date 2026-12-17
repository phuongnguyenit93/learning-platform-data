# Managing Concurrent Task Scopes According to the JDK API in Use

An asynchronous task requires a clear owner, lifetime scope, and termination rules. When a request spawns multiple child tasks, that request must know which tasks are running, which have completed, which failures require cancelling remaining tasks, and which resources may be closed only after all consumers have stopped.

Java provides several concurrency APIs across JDK releases: `ExecutorService` and `Future`, `CompletableFuture`, virtual-thread-creating executors, and `StructuredTaskScope`. They have different ownership and cancellation models. Calling cancel or timing out on one API does not mean all background work has stopped; a native call or a library ignoring interruption may keep running and holding sockets, connections, buffers, or native handles.

This lesson guides choosing APIs by JDK version, managing task group scopes, distinguishing result cancellation from stopping execution, propagating deadlines, coordinating cleanup, and verifying resources are released only after tasks actually terminate.

## Learning Objectives

After this lesson, learners will be able to:

- Identify the owner of executors, tasks, futures, cancellation signals, and resources used by tasks.
- Distinguish cancel requests, cancelled `Future` states, and code actually stopping.
- Manage `ExecutorService`/`Future` with `shutdown`, `shutdownNow`, and `awaitTermination`.
- Understand differences between cancellation in `Future` and `CompletableFuture`.
- Use `CompletableFuture` timeouts without mistaking them for stopping computations.
- Choose virtual-thread-per-task executors when supported by the JDK while still bounding downstream resources.
- Understand `StructuredTaskScope` per exact JDK version and API preview status.
- Design parent-child relationships, fail-fast, joins, and scope-based cleanup.
- Propagate deadlines, interruption, and cancellation across processing layers.
- Avoid closing resources prematurely while other tasks are still using them.
- Build a bounded and measurable shutdown procedure.

## 1. What Are Task Scope and Ownership?

A **task scope** is the boundary within which a group of tasks is created, tracked, and terminated as a single unit of work. For example, a request might call two services in parallel to fetch a profile and transaction history. Those two child tasks belong to that request's scope: the request is responsible for awaiting results, handling errors, and requesting remaining tasks to stop when results are no longer needed.

**Ownership** defines which component is responsible for a resource's lifecycle. With concurrent tasks, distinguish:

- **Task owner:** the component creating or orchestrating the task and responsible for terminating it.
- **Executor owner:** the component creating and shutting down the executor.
- **Task borrower:** code granted permission to use an executor or resource owned by another component.
- **Resource owner:** the component allocating and releasing sockets, connections, buffers, files, or native handles.
- **Cancellation requester:** the component asking the task to stop; not necessarily the component able to force the task to stop immediately.

A request may own a task's `Future` without owning the executor injected from the application container. When the request finishes, it can cancel its own tasks, but must not shut down the application-wide shared executor.

### Basic Ownership Rules

1. The component that creates an executor is normally responsible for shutting it down.
2. The component submitting a task is responsible for tracking the task and requesting cancellation when results are no longer needed.
3. The task is responsible for cleaning up resources it opens itself or explicitly receives ownership of.
4. Borrowers only return resources to the owner/pool per contract; they do not free shared resources themselves.
5. Owners only close shared dependencies after tasks using them have finished or been stopped per contract.
6. Cancellation does not transfer resource ownership to the caller and does not prove resources are safe to close.

## 2. Choosing APIs by JDK Version

Java APIs differ in lifecycles and cancellation capabilities. Before choosing an implementation approach, identify the JDK runtime and actual APIs in use.

| JDK Version | Relevant APIs | Lifecycle Model |
|---|---|---|
| JDK 8–18 | `ExecutorService`, `Future`, `CompletableFuture` | Manual executor management via `shutdown`/`awaitTermination`; `Future` and cancellation tokens |
| JDK 9+ | `orTimeout`, `completeOnTimeout` on `CompletableFuture` | Timeout completes the `CompletableFuture`; does not automatically stop background computation |
| JDK 19+ | `ExecutorService` implements `AutoCloseable` | Can use `try-with-resources`; `close` performs orderly shutdown and awaits executor completion |
| JDK 21+ | Virtual threads and `newVirtualThreadPerTaskExecutor` | One virtual thread per task; executor still has an owner and requires `close`/`shutdown` |
| JDK 21–26 | `StructuredTaskScope` across preview rounds | Preview API and signatures change across releases; must match exact JDK docs/flags |

Do not copy `StructuredTaskScope` examples verbatim across different JDK previews. The API has been revised across multiple previews; verify the exact JDK documentation, compiler flags, and runtime flags before using.

### Selection Guidelines

- Use `ExecutorService` when you need a pool with bounded workers/queues and component-managed executor lifecycle.
- Use `Future` when you need a concrete handle to wait, retrieve results, or request task cancellation.
- Use `CompletableFuture` when composing asynchronous steps and representing results via completion stages.
- Use a virtual-thread-per-task executor for many blocking tasks suitable for a one-task-per-virtual-thread model; still bound connections, sockets, and native operations.
- Use `StructuredTaskScope` when the target JDK provides a suitable API and work has clear parent-child relationships requiring scoped join/cancel.

No API automatically makes databases, native calls, sockets, or downstreams unbounded. Concurrency must be bounded at the truly finite resource layer.

## 3. ExecutorService and Future: Explicit Task Management

`ExecutorService` accepts `Runnable`/`Callable` and executes them on workers. Using `submit()`, the application receives a `Future` representing the task's result and state.

~~~java
ExecutorService executor = Executors.newFixedThreadPool(4);

Future<Result> future = executor.submit(() -> performWork());

try {
    Result result = future.get(2, TimeUnit.SECONDS);
    consume(result);
} catch (TimeoutException timeout) {
    future.cancel(true);
} catch (InterruptedException interrupted) {
    future.cancel(true);
    Thread.currentThread().interrupt();
} catch (ExecutionException failure) {
    handleFailure(failure.getCause());
}
~~~

This example shows the caller holding a `Future` to control the task. Points to remember:

- `get(timeout)` only limits how long the caller waits for the result.
- `TimeoutException` does not automatically cancel the computation.
- `cancel(true)` requests interrupting a running task if the implementation can do so.
- `InterruptedException` at the caller must be handled and usually restores interrupt status after cleanup.
- `ExecutionException` wraps the error thrown by the task.
- The caller still must know the task has actually stopped before closing resources the task is using.

### Future.cancel

`Future.cancel(mayInterruptIfRunning)` requests cancelling the task:

- If the task has not started, the executor may skip running it.
- If the task is running and `mayInterruptIfRunning` is `true`, the executing thread is requested to be interrupted.
- If the task does not check interruption or is in a native call that does not support cancellation, the task may continue.
- The `Future` may transition to the cancelled state before code inside the task finishes cleanup.

Therefore, `Future.isCancelled()` does not prove native resources have been released. If confirming the task exited is required, await completion/termination via an appropriate mechanism and observe cleanup.

### Tasks Must Cooperate with Interruption

~~~java
Callable<Result> task = () -> {
    try {
        while (hasMoreWork()) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Task cancelled");
            }
            processNextChunk();
        }
        return buildResult();
    } finally {
        releaseTaskResources();
    }
};
~~~

This example illustrates checking interrupts between units of work. In practice, if `processNextChunk()` can block, that API must also support timeouts/interruption or have a dedicated cancel mechanism. `finally` is where task-owned resources are cleaned up.

If catching `InterruptedException` without propagating it, the task should restore the interrupt status or exit per contract. Never swallow interruption and continue an infinite loop.

## 4. Executor Shutdown Is the Owner's Responsibility

`ExecutorService` has its own lifecycle, separate from individual `Future` lifecycles.

- `shutdown()`: stops accepting new tasks while letting submitted tasks continue to completion.
- `shutdownNow()`: requests interrupting running tasks and returns the list of unstarted waiting tasks; does not guarantee running tasks stop immediately.
- `awaitTermination(timeout, unit)`: waits for the executor to terminate within a bounded duration.
- `isShutdown()`: indicates the executor has received a shutdown request.
- `isTerminated()`: indicates all tasks have finished after shutdown.

Bounded shutdown pattern:

~~~java
void stopExecutor(ExecutorService executor) {
    executor.shutdown();

    try {
        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            List<Runnable> neverStarted = executor.shutdownNow();

            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                logWarning("Executor did not terminate");
            }
            handleNeverStarted(neverStarted);
        }
    } catch (InterruptedException interrupted) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

This pattern is for executors owned by the current component. Never call `stopExecutor` on an executor injected from an application-wide owner if the contract only permits submitting tasks.

`shutdownNow()` is not a kill command. Running tasks must react to interrupts or cancellation signals. If stuck in an un-cancellable native call, the executor may fail to terminate.

### ExecutorService.close() Since JDK 19

Since JDK 19, `ExecutorService` extends `AutoCloseable` and can be used with `try-with-resources`:

~~~java
try (ExecutorService executor =
         Executors.newFixedThreadPool(4)) {
    Future<Result> first = executor.submit(this::loadFirst);
    Future<Result> second = executor.submit(this::loadSecond);

    Result a = first.get();
    Result b = second.get();
    return combine(a, b);
}
~~~

When the `try-with-resources` scope exits, `close()` performs an orderly shutdown and waits for tasks to finish. This is convenient for executors whose lifetime is tied to a block. However, if a task does not terminate, `close()` can make the closing flow wait a long time. When a shutdown deadline is required, use an explicit `shutdown`/`awaitTermination` sequence.

Never use `try-with-resources` on a shared executor if the block does not own it; closing the executor can break other components.

In the example above, if `first.get()` throws an exception while `second` is still running, `close()` still performs an orderly shutdown and waits for submitted tasks. If business logic requires one task's failure to stop its sibling, retain the `Future`s and cancel siblings in `catch`/`finally` per policy before leaving the scope.

## 5. invokeAll and invokeAny for Callable Groups

`ExecutorService` provides APIs to coordinate task groups:

- `invokeAll(tasks)`: submits all tasks and waits for all to finish.
- `invokeAll(tasks, timeout, unit)`: waits up to the specified time; unfinished tasks are cancelled when the method returns.
- `invokeAny(tasks)`: returns the result of one task that completed successfully; remaining tasks are cancelled per API contract.
- `invokeAny(tasks, timeout, unit)`: bounds how long to wait for a successful result.

Example:

~~~java
List<Callable<Quote>> tasks = List.of(
    () -> providerA.fetchQuote(),
    () -> providerB.fetchQuote(),
    () -> providerC.fetchQuote()
);

List<Future<Quote>> futures =
    executor.invokeAll(tasks, 800, TimeUnit.MILLISECONDS);

for (Future<Quote> future : futures) {
    if (!future.isCancelled()) {
        try {
            consume(future.get());
        } catch (ExecutionException failure) {
            recordProviderFailure(failure.getCause());
        }
    }
}
~~~

`List.of` exists since JDK 9. On JDK 8, use `Arrays.asList` or an equivalent collection.

`invokeAll` with a timeout manages the group's `Future`s, yet stopping actual code still depends on tasks responding to interruption. If a provider is executing an un-cancellable native call, it can keep holding a worker/resource after the `Future` is cancelled.

`invokeAny` fits when only one successful result from multiple providers is needed. Do not use it if all results must be aggregated.

## 6. CompletableFuture: Completion Is Not Task Cancellation

`CompletableFuture` represents a result that will complete in the future. It is useful for composing steps with `thenApply`, `thenCompose`, `allOf`, `anyOf`, `exceptionally`, and `handle`.

~~~java
CompletableFuture<User> user =
    CompletableFuture.supplyAsync(() -> loadUser(userId), executor);

CompletableFuture<List<Order>> orders =
    CompletableFuture.supplyAsync(() -> loadOrders(userId), executor);

CompletableFuture<Response> response =
    user.thenCombine(orders, Response::new);
~~~

Stages describe data dependencies between results. They do not automatically create a full-ownership task scope like a parent-child lifecycle. Identify who holds references to background tasks, who cancels on request timeout, and who awaits cleanup.

When calling `supplyAsync`/`runAsync` without passing an `Executor`, `CompletableFuture` typically uses `ForkJoinPool.commonPool()`. This is a JVM-wide shared pool, not private to the request; do not shut it down. For blocking tasks or workloads requiring separate bounds, pass an executor with an appropriate owner and capacity.

### CompletableFuture's cancel(true) Does Not Interrupt Computation

For `CompletableFuture`, the `mayInterruptIfRunning` parameter of `cancel(boolean)` is not used to control interrupting the running thread. Cancellation completes the `CompletableFuture` exceptionally with `CancellationException`; it does not guarantee that a computation launched by `supplyAsync` or an external source has stopped.

This is a major difference compared to a `Future` bound to a task managed by `ExecutorService`.

Example:

~~~java
CompletableFuture<Result> stage =
    CompletableFuture.supplyAsync(
        () -> blockingOperation(),
        executor
    );

stage.cancel(true);
~~~

After cancel, `stage` is marked cancelled, yet `blockingOperation` may still be running. If it holds a connection or buffer, the caller must not close that resource solely based on `stage.isCancelled()`.

If actual computation cancellation is required, also retain the executor `Future` handle, a cancellation token, or the dependency's dedicated cancel API.

### orTimeout and completeOnTimeout

Since JDK 9, `CompletableFuture` provides:

- `orTimeout(timeout, unit)`: completes the future with `TimeoutException` if not yet completed before the deadline.
- `completeOnTimeout(value, timeout, unit)`: completes the future with a default value on timeout.

Both APIs mutate the completion state of the `CompletableFuture`. They do not automatically stop the source computation or release resources held by that computation.

~~~java
CompletableFuture<Result> stage =
    CompletableFuture.supplyAsync(this::blockingOperation, executor)
        .orTimeout(2, TimeUnit.SECONDS);
~~~

If a timeout occurs, `stage` may complete exceptionally while `blockingOperation` keeps running. A dedicated cancellation path is needed, and you must still wait for/observe the task actually terminating before cleaning up shared resources.

### allOf Does Not Automatically Provide Fail-Fast Cancellation for Siblings

`CompletableFuture.allOf` combines the completion of multiple futures. When one stage fails, `allOf` will complete exceptionally once the stages complete, but does not automatically cancel all running sibling computations.

`allOf` completes when all input stages have completed; if one stage fails early, the remaining stages may continue running while `allOf` waits for them to finish. If business logic requires the first failure to stop remaining tasks, retain handles for each task and implement a cancellation policy. Also handle cases where one task already completed, one is running, and one is still queued.

## 7. Combining CompletableFuture with Future to Cancel Real Computation

One approach is keeping the `Future` returned by the executor and using `CompletableFuture` as the completion interface for the caller. The example below illustrates a minimal wrapper:

~~~java
final class CancellableOperation<T> {
    private final Future<T> task;
    private final CompletableFuture<T> result;

    CancellableOperation(Future<T> task, CompletableFuture<T> result) {
        this.task = task;
        this.result = result;
    }

    CompletableFuture<T> result() {
        return result;
    }

    void cancel() {
        task.cancel(true);
        result.cancel(false);
    }
}
~~~

The wrapper creation logic must ensure a worker transfers the task's result or exception to `result`. Production wrappers must also handle races between task completion and cancel, task rejection, executor shutdown, and cleanup.

Do not assume cancelling the `result` stage automatically calls `task.cancel`. Cancellation must be wired explicitly according to ownership.

A solid design specifies:

- The caller owns the operation handle.
- The operation handle knows the real `Future` or cancellation source.
- The task owns resources it opens.
- Completion is reported as success only after results are ready.
- Cancellation completion is not used as proof cleanup finished if the worker is still running.

## 8. Virtual-Thread-Per-Task Executor Since JDK 21

JDK 21 provides `Executors.newVirtualThreadPerTaskExecutor()`. The executor creates one virtual thread per submitted task:

~~~java
try (ExecutorService executor =
         Executors.newVirtualThreadPerTaskExecutor()) {
    Future<User> user = executor.submit(() -> loadUser(userId));
    Future<List<Order>> orders =
        executor.submit(() -> loadOrders(userId));

    return new Response(user.get(), orders.get());
}
~~~

Virtual threads make blocking code easier to read and reduce the need to hold a platform thread for every task waiting on runtime-supported I/O. The executor remains a resource with a lifecycle; `try-with-resources` closes the executor and waits for tasks to finish.

Key points to remember:

- Virtual threads do not make database connections, sockets, file descriptors, or native calls infinite.
- Never create an unbounded semaphore or connection pool simply because many virtual threads can be created.
- Interrupted tasks must still cooperate.
- Native calls may pin carriers; see the lesson on native calls and drivers.
- If tasks hold resources while waiting, large virtual thread counts can still drive up heap/native memory.
- `newVirtualThreadPerTaskExecutor` is not a bounded worker pool; bound downstream load at a separate layer.

### Cancelling Tasks on a Virtual-Thread Executor

The `Future` returned by `ExecutorService.submit` can use `cancel(true)` to request interrupting the virtual thread executing the task. However, task code must still react to interrupts and close resources within the right scope.

~~~java
Future<Result> future = executor.submit(() -> {
    try (Socket socket = openSocket()) {
        return exchange(socket);
    }
});

try {
    return future.get(1, TimeUnit.SECONDS);
} catch (TimeoutException timeout) {
    future.cancel(true);
    throw new ServiceTimeoutException(timeout);
}
~~~

In a real method, add handling for `InterruptedException` and `ExecutionException`. A caller timeout does not automatically prove the socket closed; the task must exit and `finally`/`try-with-resources` must finish.

## 9. StructuredTaskScope: Parent-Child Scopes

Structured concurrency models child tasks as part of a parent work scope. Instead of submitting detached tasks and letting them outlive the request lifetime, the parent creates a scope, forks subtasks, joins, processes results, and closes the scope.

The goal is preserving lifecycle relationships:

- The parent does not complete normally while children keep running outside the scope.
- Child failure can trigger a policy stopping remaining children.
- Parent interruption is coordinated with the scope.
- The scope closes and awaits children per the API contract.
- Shared resources stay alive until children finish using them.

`StructuredTaskScope` has gone through multiple preview iterations and API changes. Examples from the JDK 21 preview are not portable code for JDK 25/26 or later releases. Always pin examples to the exact JDK version, enable preview properly, and read the API documentation for the deployed release.

### Illustrative Example Using Early JDK 21 Preview API

~~~java
// Illustrative example for JDK 21 preview API.
// Requires compiling and running with --enable-preview --release 21.
try (var scope =
         new StructuredTaskScope.ShutdownOnFailure()) {

    var user = scope.fork(() -> loadUser(userId));
    var orders = scope.fork(() -> loadOrders(userId));

    scope.join();
    scope.throwIfFailed();

    return new Response(user.get(), orders.get());
}
~~~

This reflects the early preview API shape, not a portable example across all JDK previews. Later releases changed scope creation, joiners, subtask states, and how results are retrieved. Never mix classes/constructors/methods from different versions in the same source file.

### Scope Policies

Common policies in structured concurrency:

- **All-success:** wait for all children to succeed; failures may cause the scope to shut down remaining children.
- **First-success:** return the first successful result and request other children to stop.
- **Custom join policy:** define completion criteria per business needs, if supported by the release API.

Not every policy has the same name or constructor across every preview. What matters is defining when the scope considers the work sufficiently complete and how remaining children are handled.

### Structured Scopes Cannot Force Native Code to Stop

Shutting down a scope typically requests cancellation/interruption of children. If a child is inside an un-cancellable native call, the scope may have to wait for the child to finish before `close` completes. Therefore, timeouts on native APIs, bounded isolation, and clear resource ownership remain necessary.

## 10. Parent-Child Task Scopes and Resource Lifetimes

Suppose a request needs two children to read the same file or use the same client. The parent can open the resource and grant usage rights to children, but must close the resource only after all children have finished.

~~~mermaid
flowchart TD
    A[Parent request] --> B[Create task scope]
    B --> C[Child A]
    B --> D[Child B]
    C --> E[Use shared resource]
    D --> E
    C --> F[Child A complete]
    D --> G[Child B complete]
    F --> H[Join all children]
    G --> H
    H --> I[Close shared resource]
    I --> J[Parent returns]
~~~

If the parent closes the shared resource as soon as one child times out while the other child is still using it, the remaining child may encounter `IOException`, invalid handles, or use-after-close.

Define clearly:

- Is the resource opened and shared by the parent, or does each child open its own?
- Does the API allow concurrent use?
- Is a child permitted to close a shared resource?
- When one child fails, is the remaining child allowed to continue?
- Until what deadline does the parent wait for child cleanup?
- If a child cannot stop, can the resource be closed safely or must the instance be isolated?

### Shared Resources and Borrowed Handles

A child borrowing a `Connection`/`Socket`/`Buffer` does not automatically become its owner. Never let a child close a shared resource if the parent still needs it or a sibling is still using it.

If an API is unsafe for multiple children sharing one handle, provide a separate handle per child or serialize access with locks/semaphores per the driver's contract.

## 11. Cancellation Is a Cooperative Request, Not a Kill Command

Java provides no safe way to arbitrarily force-stop a running thread. Cancellation is typically conveyed via:

- Thread interruption.
- `Future.cancel(true)`.
- Cancellation tokens or atomic flags.
- Closing sockets/channels to wake up I/O if the API supports it.
- Driver-specific cancel.
- Deadlines checked at work boundaries.
- Scope/executor shutdown.

Do not use `Thread.stop()`. This API can stop a thread while shared state is inconsistent and has long been deprecated.

### Tasks Need Cancellation Checkpoints

~~~java
Result process(Input input, CancellationToken token)
        throws InterruptedException {
    List<Chunk> chunks = split(input);
    List<Output> output = new ArrayList<>();

    for (Chunk chunk : chunks) {
        if (token.isCancellationRequested()
                || Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Operation cancelled");
        }
        output.add(processChunk(chunk));
    }

    return combine(output);
}
~~~

`CancellationToken` here is an application-defined abstraction. It can be implemented with `AtomicBoolean`, a deadline, or a combination of sources. Check the token at safe work boundaries so you do not stop mid-way through an update that must be atomic.

If `processChunk()` blocks for a long time, the token is only checked after it returns. A timeout/cancel API is required for that blocking operation.

### Thread.interrupted and isInterrupted

- `Thread.currentThread().isInterrupted()` reads the interrupt status without clearing it.
- `Thread.interrupted()` reads and clears the interrupt status of the current thread.
- Some blocking methods throw `InterruptedException` and clear the interrupt status when throwing.

Do not call `Thread.interrupted()` merely to check unless the code intentionally handles the cleared status. When catching `InterruptedException` without propagating it, normally call `Thread.currentThread().interrupt()` before exiting or forwarding.

## 12. Timeouts: Separating Request Deadlines from Per-Layer Timeouts

An asynchronous request may wait in multiple places:

1. Admission control or queue.
2. Waiting for an executor worker.
3. Waiting for a semaphore permit.
4. Waiting for a connection pool.
5. Waiting on socket read/write.
6. Waiting on a native driver.
7. Waiting for child tasks and cleanup.

If each layer sets an independent timeout larger than the total deadline, the task may keep running after the caller gave up.

Use an absolute deadline or remaining time:

~~~java
long deadline = System.nanoTime()
    + TimeUnit.SECONDS.toNanos(3);

long remainingNanos() {
    return deadline - System.nanoTime();
}
~~~

The snippet above is an outline inside an operation object; never use wall-clock time to compute elapsed time because the system clock can jump. Each layer computes remaining time and rejects work if the deadline has expired.

Example:

~~~java
long remaining = deadline - System.nanoTime();

if (remaining <= 0) {
    throw new TimeoutException("Request deadline expired");
}

if (!permit.tryAcquire(remaining, TimeUnit.NANOSECONDS)) {
    throw new TimeoutException("Permit wait expired");
}
~~~

The overall deadline should reserve a portion of time for cleanup and returning responses. Do not grant the full deadline independently to each child; otherwise total latency can exceed the parent's deadline.

## 13. Cancellation and Cleanup in Proper Order

When a parent request times out or a child fails, reference sequence:

1. Mark the operation as transitioning to `CANCELLING`.
2. Stop admitting additional child tasks or sub-requests.
3. Send cancellation signals to unfinished children.
4. Call `Future.cancel(true)` or shut down the scope/executor per owner API.
5. Let tasks exit via interruption, tokens, or dedicated cancel APIs.
6. Wait for children to finish cleanup within a deadline.
7. Close shared resources only after no children are still using them.
8. Record tasks that failed to stop on time and resources still held.
9. Return an appropriate timeout/cancel outcome to the caller.

~~~mermaid
flowchart TD
    A[Parent timeout or child failure] --> B[Stop admitting new work]
    B --> C[Request cancellation for children]
    C --> D[Wait for child completion]
    D --> E{Children stopped?}
    E -- Yes --> F[Close shared resources]
    F --> G[Return timeout/failure]
    E -- No --> H[Escalate per API/dependency contract]
    H --> I[Keep in-use resources or isolate worker]
    I --> J[Record incomplete cancellation]
~~~

Do not close shared buffers/connections merely because the caller timed out. If the task keeps running, it could access the resource after it was returned to the pool or freed.

## 14. Pitfalls When Using CompletableFuture and Cancellation

| Call | What happens | What must not be assumed |
|---|---|---|
| `Future.cancel(true)` | Requests cancel and may interrupt running task | Task definitely stopped |
| `CompletableFuture.cancel(true)` | Stage completes with `CancellationException` | Executing thread definitely interrupted |
| `Future.get(timeout)` | Caller stops waiting on timeout | Background task automatically cancelled |
| `CompletableFuture.orTimeout` | Stage completes exceptionally on expiration | Underlying computation stopped automatically |
| `CompletableFuture.completeOnTimeout` | Stage completes with default value | Underlying computation no longer running |
| `CompletableFuture.allOf` | Combines completion of stages | One stage failing automatically cancels siblings |
| `ExecutorService.shutdownNow` | Requests interrupting workers and returns unstarted tasks | All native calls terminate immediately |
| Structured scope shutdown | Requests children to stop per policy | Uncooperative children are killed |

The most common pitfall is treating `Future` state as execution state. A `Future` is a result handle; cancelling the handle does not always mean the code has stopped.

## 15. Cancellation in Tasks Using Runtime Resources

A task may own or borrow many kinds of resources:

| Resource | Typical Ownership | Rule on Cancel |
|---|---|---|
| Socket opened by task | Task | Close in `finally`/`try-with-resources` when operation finishes; use close to wake I/O if API supports |
| Pooled connection | Task borrows | Return to pool after query/driver stops using it |
| Shared HTTP client | Application owner | Request cancel must not close shared client |
| Direct buffer lease | Task borrows from pool | Return lease only when all consumers/views stop accessing it |
| `MemorySegment` in `Arena` | Owner of `Arena` | Do not close `Arena` while native call still holds pointers |
| `FileChannel` opened by parent | Parent | Close only after sharing children have finished |
| Semaphore permit | Operation | Release once in `finally` after operation actually finishes |
| Native handle | Per vendor API | Use cancel/close per contract and verify no native access remains |

If the caller times out while a native call is still running, permits and buffers must continue being held by the worker until the native operation finishes or cancellation completes per contract.

## 16. Example: Managing a Task Group with ExecutorService

Suppose a request needs to call two dependencies in parallel. The parent owns two `Future`s while borrowing the executor from the application:

~~~java
Response loadResponse(ExecutorService executor, String id)
        throws InterruptedException, ExecutionException, TimeoutException {
    Future<User> user = executor.submit(() -> loadUser(id));
    Future<List<Order>> orders =
        executor.submit(() -> loadOrders(id));

    try {
        User userValue = user.get(800, TimeUnit.MILLISECONDS);
        List<Order> orderValues =
            orders.get(800, TimeUnit.MILLISECONDS);

        return new Response(userValue, orderValues);
    } catch (TimeoutException | ExecutionException failure) {
        user.cancel(true);
        orders.cancel(true);
        throw failure;
    } catch (InterruptedException interrupted) {
        user.cancel(true);
        orders.cancel(true);
        Thread.currentThread().interrupt();
        throw interrupted;
    }
}
~~~

This is a simple example; using a separate 800 ms timeout for each `get()` can allow total wait time to approach 1.6 seconds. Production code should use a shared deadline and compute remaining time before each `get`.

The passed-in executor is a borrowed resource; the method does not shut it down. The request owner cancels only the two tasks it created.

If `loadUser` or `loadOrders` does not respond to interrupts, the `Future`s may become cancelled while workers keep running. Dependencies need dedicated timeouts/cancellations and resources must be held until workers actually finish.

## 17. Example: Shared Deadline Across Multiple Futures

~~~java
long deadline = System.nanoTime()
    + TimeUnit.MILLISECONDS.toNanos(900);

Future<User> user = executor.submit(() -> loadUser(id));
Future<List<Order>> orders =
    executor.submit(() -> loadOrders(id));

try {
    long remaining = deadline - System.nanoTime();
    if (remaining <= 0) {
        throw new TimeoutException();
    }
    User userValue = user.get(remaining, TimeUnit.NANOSECONDS);

    remaining = deadline - System.nanoTime();
    if (remaining <= 0) {
        throw new TimeoutException();
    }
    List<Order> orderValues =
        orders.get(remaining, TimeUnit.NANOSECONDS);

    return new Response(userValue, orderValues);
} catch (TimeoutException | ExecutionException failure) {
    user.cancel(true);
    orders.cancel(true);
    throw failure;
} catch (InterruptedException interrupted) {
    user.cancel(true);
    orders.cancel(true);
    Thread.currentThread().interrupt();
    throw interrupted;
}
~~~

Both `Future`s share one deadline, avoiding summing two independent timeouts. This example still requires a cleanup policy for children unresponsive to interruption and may need to await termination at an appropriate scope/operation owner.

## 18. Shutdown and Cancellation When the Application Stops

When the application shuts down:

- Stop accepting new requests.
- Mark the service `CLOSING`.
- Do not submit new tasks to closed executors.
- Cancel tasks bound to already cancelled requests.
- Shut down service-owned executors.
- Wait for running tasks within a deadline.
- Close shared clients/pools after workers are no longer using them.
- Record non-stopping tasks and resources that could not yet be safely released.

If the executor is managed by a framework/container, use the framework's lifecycle callbacks or bean destruction contract. Never shut down shared pools from individual requests or borrowing components.

### Distinguishing Application Shutdown from Request Cancellation

Cancelling a single request should not shut down the application executor. Conversely, application shutdown must stop all tasks belonging to the executor owner, including tasks without a remaining request caller.

Maintain an operation registry or task handles per owner so shutdown can identify running work.

## 19. Common Ownership and Cancellation Errors

| Error | Consequence | Fix |
|---|---|---|
| Caller times out without cancelling `Future` | Background task keeps running and holding resources | Request cancellation and track completion |
| Treating `CompletableFuture.cancel` as interrupt | Native/worker task keeps running | Retain actual `Future`/cancel handle |
| Treating `allOf` as fail-fast | Siblings keep running after one failure | Create an explicit cancellation policy |
| Request shutting down shared executor | Other requests fail or get rejected | Only the executor owner shuts down |
| Parent closing connection while child runs | Child hits errors or accesses closed resource | Join/wait for children before cleaning up shared resources |
| Cancelling task and releasing permit immediately | Operation keeps running beyond concurrency cap | Release permit in worker's `finally` |
| Task ignoring interrupts | Shutdown fails to terminate | Deadlines, dedicated cancel APIs, isolate bounded workers |
| Independent timeout per stage | Total duration exceeds request deadline | Propagate shared deadline |
| Scope not properly joined/closed | Children outlive expected scope | Follow API version and scope lifecycle |
| Preview API used on wrong JDK | Compile/runtime error or different semantics | Pin JDK release, flags, and corresponding docs |

## 20. Testing Cancellation and Ownership

Do not test only the success path. Verify tasks and resources along timeout/failure/cancel paths.

Scenarios to include:

1. Task finishes before deadline.
2. Task times out while waiting on queue or semaphore.
3. Task times out while reading socket or waiting for connection.
4. One child fails, causing other children to be requested to stop.
5. Parent is interrupted while joining/getting.
6. Executor shuts down while tasks are running.
7. Task ignores interruption or gets stuck in a native call.
8. Resource is not closed while another child is still using it.
9. Permits and leases are released exactly once.
10. `CompletableFuture` times out while underlying computation keeps running.
11. Virtual thread is interrupted in a blocking API.
12. `StructuredTaskScope` runs on the exact deployed JDK preview/stable API.

Additional metrics/observations:

- Count of in-flight tasks after cancellation.
- Time from cancel request to task exit.
- Executor active count and queue depth.
- Count of connection/buffer leases still held.
- Open socket/file descriptors.
- Native call duration and pinned carriers if using virtual threads.
- Tasks rejected or unable to stop before application shutdown.

A test that only asserts `Future.isCancelled()` is insufficient. Verify the worker exited and resources were cleaned up according to ownership.

## 21. API Selection and Task Scope Management Checklist

- [ ] Identified JDK version and concurrency APIs in use.
- [ ] Executors have owners; borrowers do not shut down shared executors.
- [ ] Every task has a trackable handle or cancellation signal.
- [ ] `Future.get(timeout)` is understood as limiting caller wait time.
- [ ] `Future.cancel(true)` is understood as an interruption request, not a kill.
- [ ] `CompletableFuture.cancel` is not treated as stopping background computation.
- [ ] `orTimeout`/`completeOnTimeout` are not treated as execution cancellation.
- [ ] `allOf` is not assumed to auto-cancel siblings on error.
- [ ] Virtual-thread executors are closed by their owner and downstream concurrency is bounded.
- [ ] `StructuredTaskScope` uses the exact API and preview flags of the target JDK.
- [ ] Parent-child scopes do not let children keep holding resources past expected lifetimes.
- [ ] Overall deadlines are propagated to queues, pools, drivers, and native calls.
- [ ] Tasks check interruption/tokens at safe points.
- [ ] Native/driver APIs have dedicated timeouts/cancellations if needed.
- [ ] Shared resources are closed only after all borrowers have stopped.
- [ ] Permits, buffer leases, and connections are released exactly once.
- [ ] Shutdown has a deadline and records non-terminating tasks.
- [ ] Tests cover timeouts, exceptions, cancellation, interruption, and shutdown.

## Conclusion

Proper concurrent task management starts with ownership and scope. `ExecutorService`/`Future` suits explicit worker and handle management; `CompletableFuture` suits composing completions, yet stage cancellation does not automatically stop computations; virtual-thread-per-task executors lower blocking task costs while still requiring downstream resource limits; `StructuredTaskScope` models parent-child lifecycles but must use the exact API of the corresponding JDK release.

Cancellation in Java is a cooperative mechanism. A cancelled `Future` or timed-out `CompletableFuture` does not prove a worker stopped. Tasks must react to interruption, cancellation tokens, or dependency cancel APIs. Resources must be closed or returned to pools only after all consumers have stopped using them.

Propagate shared deadlines, stop admitting new work when scopes close, request cancellation, wait for child cleanup, and only then release shared resources. Measure tasks still running after cancellation, shutdown duration, and live resource leases to detect ownership bugs. When every task has a clear owner, deadline, and exit path, applications control concurrency without letting background tasks retain CPU, threads, sockets, connections, or native memory unexpectedly.
