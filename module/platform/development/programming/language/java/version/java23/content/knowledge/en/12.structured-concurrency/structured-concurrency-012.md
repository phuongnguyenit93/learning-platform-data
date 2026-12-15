# Testing Partial Failure, Cancellation, and Task Leaks

When a unit of work is split into multiple concurrently running tasks, a failure in one task can render the entire group's result invalid. If the remaining tasks keep running after the caller has returned an error or a result, they can hold onto resources, perform late writes, or continue using a context whose lifetime has already ended.

Structured Concurrency solves this class of problems by treating subtasks as a single unit of work with an explicit owner and lifecycle. However, it is important to distinguish API status by JDK version: **JDK 27 is the latest GA release and `StructuredTaskScope` is still in its seventh preview under JEP 533**. JEP 543 has been integrated into the JDK 28 branch to standardize the API, but JDK 28 is currently still Early Access, not yet a GA release. JDK 25 remains the latest LTS release.

This article uses the JDK 27 API to illustrate failure policies, partial results, cancellation, and timeouts; those examples require enabling preview on JDK 27. The final section provides a stable option for current GA JDKs using `ExecutorService` and virtual threads.

Code snippets are standalone examples meant to be placed in a Java class; types such as `User`, `Order`, `Permissions`, and `fetch...` methods are application-defined components. Shared imports for the examples below:

    import java.io.IOException;
    import java.time.Duration;
    import java.util.ArrayList;
    import java.util.Collections;
    import java.util.List;
    import java.util.concurrent.Callable;
    import java.util.concurrent.CompletionService;
    import java.util.concurrent.CountDownLatch;
    import java.util.concurrent.ExecutionException;
    import java.util.concurrent.ExecutorCompletionService;
    import java.util.concurrent.ExecutorService;
    import java.util.concurrent.Executors;
    import java.util.concurrent.Future;
    import java.util.concurrent.StructuredTaskScope;
    import java.util.concurrent.StructuredTaskScope.Subtask;
    import java.util.concurrent.atomic.AtomicBoolean;
    import static java.util.concurrent.StructuredTaskScope.Subtask.State;

The `StructuredTaskScope` and `Subtask` imports above are only for the preview examples on JDK 27. When compiling only the `ExecutorService` example in section 10 on a GA JDK, remove these preview imports; the rest of the import list consists of stable APIs.

## 1. Why Can One Task's Failure Leak the Remaining Tasks?

Suppose a request needs to call three independent services:

    Request
       |
       +---- Task A: fetch user information
       |
       +---- Task B: fetch order list
       |
       +---- Task C: fetch permissions
       |
       v
    Combine results into Profile

If Task A fails, the combined result may no longer be usable. Yet Task B and Task C may still be:

- Waiting on network responses or waiting on a connection pool.
- Holding sockets, file handles, buffers, or transactions.
- Computing over data the caller has already discarded.
- Writing logs, updating caches, or writing to a database after the request has ended.
- Retaining references to the request context, large data structures, or already-closed resources.

This is a form of **orphan task**: a task launched by an operation that continues existing after the parent operation has finished or decided to discard its result.

An implementation using threads or an executor without lifecycle management might look like this:

    void handleRequest() {
        executor.submit(this::fetchUser);
        executor.submit(this::fetchOrders);
        executor.submit(this::fetchPermissions);

        // The method may return while tasks are still running.
    }

The snippet above keeps no `Future` handles, has no shared wait point, and has no cancellation rule when a task fails. The caller also has no way to know when the subtasks actually stop.

## 2. Lifecycle of a StructuredTaskScope

`StructuredTaskScope` groups related tasks into a scope:

1. The owning thread opens the scope.
2. The owner calls `fork(...)` to start subtasks.
3. Subtasks run concurrently, by default on virtual threads.
4. The owner calls `join()` to receive results or errors according to the `Joiner` policy.
5. The scope is closed; still-running tasks are cancelled and the owning thread waits for them to finish.

    Owner thread
        |
        | open()
        v
    StructuredTaskScope
        |
        +---- fork(Task A)
        |
        +---- fork(Task B)
        |
        +---- fork(Task C)
        |
        v
       join()
        |
        +---- all succeed -> process results
        |
        +---- failure/cancel condition -> cancel running tasks
        |
        v
       close()
        |
        +---- wait for every child thread to actually terminate
        v
    Owner continues outside the scope

The crucial boundary is that **`close()` does not merely send a cancellation signal and return immediately**. It waits for threads created by the scope to terminate. Therefore, subtasks must respond to interruption; if a task is stuck in an uninterruptible call or ignores interruption, `close()` can wait indefinitely.

Scope management operations follow structural and ownership rules:

- Only the thread that opened the scope may call `fork()`, `join()`, and `close()`.
- Do not call `fork()` after calling `join()`.
- After forking at least one task, the owner must call `join()` to obtain the outcome. If `join()` is interrupted, it can be called again; if exiting the `try` block without ever calling `join()`, the scope will be cancelled and `close()` will wait for tasks to stop before reporting a structural misuse error.
- Nested scopes must be closed in the reverse order in which they were opened; a subtask must not retain a scope after the parent scope has ended.

Placing the scope inside `try-with-resources` ensures `close()` is always called on exceptions or early returns.

## 3. API Status: JDK 27 Preview and JDK 28 Finalization

| JDK | JEP | Status |
|---|---|---|
| Java 19 | JEP 428 | First Incubator |
| Java 20 | JEP 437 | Second Incubator |
| Java 21 | JEP 453 | First Preview |
| Java 22 | JEP 462 | Second Preview |
| Java 23 | JEP 480 | Third Preview |
| Java 24 | JEP 499 | Fourth Preview |
| Java 25 | JEP 505 | Fifth Preview |
| Java 26 | JEP 525 | Sixth Preview |
| Java 27 | JEP 533 | Seventh Preview, latest GA release |
| Java 28 | JEP 543 | API integrated for standardization; JDK 28 is still Early Access at the time of writing |

JEP 543 finalizes the API based on the seventh preview without changing the API contract. JDK 28 is scheduled for GA in March 2027; when the GA release ships, corresponding code will no longer need preview flags. Do not treat JDK 28 Early Access as a GA release or use it as a production deployment standard before your organization's release process approves it.

JDK 27 requires enabling preview when compiling and running:

    javac --enable-preview --release 27 -d out src/Main.java
    java --enable-preview -cp out Main

With JDK 28 Early Access integrating JEP 543, the API is standardized and does not need `--enable-preview`. For applications using only current GA JDKs, use stable concurrency APIs like `ExecutorService` until the target JDK version ships `StructuredTaskScope` officially.

## 4. Default Policy: When One Task Fails, Cancel the Remaining Tasks

In JDK 27, opening a scope with **`StructuredTaskScope.open()`** uses the default policy: wait for tasks to succeed or stop when a task fails. When one task errors, the scope is cancelled and `join()` throws **`ExecutionException`** with the failed task's error as its cause.

Example:

    record Profile(User user, List<Order> orders, Permissions permissions) {}

    static Profile loadProfile(String userId)
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open()) {
            var user = scope.fork(() -> fetchUser(userId));
            var orders = scope.fork(() -> fetchOrders(userId));
            var permissions = scope.fork(() -> fetchPermissions(userId));

            scope.join();

            return new Profile(
                    user.get(),
                    orders.get(),
                    permissions.get());
        }
    }

If one task fails:

- The scope transitions to the cancelled state.
- Incomplete tasks are interrupted.
- `join()` terminates with `ExecutionException`.
- `close()` waits for child threads to actually terminate before the caller leaves the `try` block.

Do not call `get()` to read results before `join()` completes. After `join()`, `get()` is only valid for subtasks in the `SUCCESS` state. For `FAILED` subtasks, read `exception()`; for `UNAVAILABLE`, do not read results or exceptions.

### Handling Exceptions at Request Boundaries

Errors from `join()` are wrapped in `ExecutionException`. Applications should usually classify the cause at business boundaries:

    try {
        return loadProfile(userId);
    } catch (ExecutionException e) {
        Throwable cause = e.getCause();
        throw new ProfileLoadException("Cannot load profile", cause);
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new RequestCancelledException(e);
    }

When the owning thread is interrupted during `join()`, preserve the cancellation intent by restoring the interrupt flag if the exception is not propagated. Do not catch `InterruptedException` and continue processing as if the request were still normal.

JDK 27 uses `ExecutionException` for built-in Joiners. Do not copy examples from older previews that catch `FailedException`; exception types and Joiner signatures changed in later preview rounds.

## 5. Retaining Partial Successful Results When One Task Fails

Not every operation requires all tasks to succeed. For example, a dashboard screen might display data from two services that responded while marking the third service as failed.

JDK 27 provides **`Joiner.allUntil(predicate)`**. This Joiner returns the list of `Subtask` handles when all tasks finish or when the predicate evaluates to true for a completed subtask. If the predicate detects an error, the scope is cancelled; tasks that did not finish in time may be in the `UNAVAILABLE` state.

    static List<Subtask<String>> fetchPartialResults()
            throws InterruptedException {
        var joiner = StructuredTaskScope.Joiner.<String>allUntil(
                subtask -> subtask.state() == State.FAILED);

        try (var scope = StructuredTaskScope.open(joiner)) {
            scope.fork(() -> fetchServiceA());
            scope.fork(() -> fetchServiceB());
            scope.fork(() -> fetchServiceC());

            return scope.join();
        }
    }

After `join()`, handle each state:

    for (var subtask : subtasks) {
        if (subtask.state() == State.SUCCESS) {
            displayResult(subtask.get());
        } else if (subtask.state() == State.FAILED) {
            recordFailure(subtask.exception());
        } else {
            markAsCancelledOrUnavailable();
        }
    }

| State | Meaning | Handling |
|---|---|---|
| SUCCESS | Task completed and has a result | Read via `get()` |
| FAILED | Task terminated with an exception or error | Read via `exception()` |
| UNAVAILABLE | Result not yet available, or task completed after scope was cancelled | Do not call `get()` or `exception()` |

`UNAVAILABLE` does not mean the task failed. It may not have finished when the Joiner decided to cancel the scope, or it may have finished after the cancellation point. The scope still waits for child threads to stop inside `close()`.

If you need to collect all successes and failures without cancelling on error, you can use:

    var joiner = StructuredTaskScope.Joiner.<String>allUntil(
            subtask -> false);

The predicate always returns `false`, so the Joiner waits for tasks to finish; if a timeout is configured, remaining tasks may end up in the `UNAVAILABLE` state. This is suitable when data sources are independent and one source's failure does not require cancelling the others.

### Choosing a Joiner by Business Requirement

| Requirement | Joiner |
|---|---|
| All tasks must succeed; one error cancels the rest and throws an exception | `allSuccessfulOrThrow()` |
| Only the first successful result is needed; cancel the remaining tasks | `anySuccessfulOrThrow()` |
| Wait for all tasks to succeed without needing a result list from `join()` | `awaitAllSuccessfulOrThrow()` |
| Define a custom cancellation condition and receive subtask states | `allUntil(predicate)` |

`Joiner` is a preview API on JDK 27. A custom `Joiner` can receive callbacks from multiple threads as subtasks complete, so callback methods must be thread-safe. Keep policies simple; put business handling and error presentation in the code calling `join()`.

The predicate passed to `allUntil` is also invoked from the thread completing a subtask and can be invoked concurrently. If the cancellation condition needs a counter or shared state, use `AtomicInteger`, concurrent structures, or proper synchronization; do not mutate plain mutable variables from the predicate.

## 6. Cancelling Remaining Tasks and Responding to Interruption

Cancelling a `StructuredTaskScope` interrupts threads executing incomplete subtasks. Interruption is a signal requesting that a task stop; the JVM does not forcibly terminate threads.

A task cooperating with cancellation should:

- Use interruptible blocking APIs when waiting.
- Include timeouts on I/O calls or network clients.
- Exit loops when interrupted.
- Close resources in `finally` or `try-with-resources`.
- Avoid continuing to write data once it knows the work has been cancelled.

Example with an interruptible waiting operation:

    static String waitForResult(CountDownLatch release)
            throws InterruptedException {
        try {
            release.await();
            return "completed";
        } catch (InterruptedException e) {
            releaseLocalResources();
            throw e;
        }
    }

To propagate interruption properly, the task rethrows `InterruptedException`. If an API forces catching this exception, restore the interrupt status with `Thread.currentThread().interrupt()` and then exit the work. Do not swallow interruption and continue looping.

### Testing That a Failure Cancels a Sibling Task

You can use `CountDownLatch` to guarantee that the waiting task has started before the failing task is forked:

    static void testFailureCancelsSibling()
            throws InterruptedException {
        var siblingStarted = new CountDownLatch(1);
        var siblingInterrupted = new AtomicBoolean();

        try (var scope = StructuredTaskScope.open()) {
            scope.fork(() -> {
                siblingStarted.countDown();
                try {
                    new CountDownLatch(1).await();
                    return "unexpected";
                } catch (InterruptedException e) {
                    siblingInterrupted.set(true);
                    throw e;
                }
            });

            siblingStarted.await();

            scope.fork(() -> {
                throw new IOException("simulated failure");
            });

            try {
                scope.join();
                throw new AssertionError("Expected task failure");
            } catch (ExecutionException e) {
                assert e.getCause() instanceof IOException;
            }
        }

        // close() has waited for the sibling to finish.
        assert siblingInterrupted.get();
    }

The test does not rely on fixed sleep durations. The latch coordinates ordering; the sibling task only terminates when it receives interruption from the scope. After the `try` block, `close()` has already waited for child threads to finish, so `siblingInterrupted` can be asserted safely.

## 7. Timeouts and Limits of Cancellation

JDK 27 preview allows configuring a timeout when opening the scope:

    Duration timeout = Duration.ofSeconds(2);

    try (var scope = StructuredTaskScope.open(
            config -> config
                    .withName("profile-lookup")
                    .withTimeout(timeout))) {
        var user = scope.fork(() -> fetchUser(userId));
        var orders = scope.fork(() -> fetchOrders(userId));

        scope.join();
        return new Profile(user.get(), orders.get());
    } catch (ExecutionException e) {
        if (e.getCause()
                instanceof StructuredTaskScope.CancelledByTimeoutException) {
            throw new ProfileTimeoutException(e);
        }
        throw new ProfileLoadException(e.getCause());
    }

The timeout starts when the scope opens, not just when `join()` starts. When the timeout expires, the scope is cancelled and `join()` under the default policy throws `ExecutionException` with `CancelledByTimeoutException` as its cause.

A timeout is not a thread-kill command. `close()` still waits for forked threads to terminate. If a task is calling a native library, uninterruptible I/O, or stuck in a loop that never checks cancellation status, closing the scope can take much longer than the timeout.

Therefore, combine:

- Scope-level timeout to bound overall wait time.
- Individual timeouts on the HTTP client, JDBC driver, socket, or external API.
- Cooperative interruption in internal processing code.
- Cleanup that is idempotent and does not spawn additional detached tasks.

## 8. Why Can Work Still Leak Even When Using StructuredTaskScope?

`StructuredTaskScope` only manages threads that the scope itself creates via `fork()`. It does not automatically manage every unit of work launched indirectly.

| Cause | Consequence | Fix |
|---|---|---|
| Subtask creates a raw `Thread` or virtual thread and returns immediately | That thread does not belong to the scope and can outlive the parent | Fork the work into the scope or open a nested scope |
| Subtask submits work to a shared executor and discards the `Future` | The task may continue after the scope closes | Manage `Future` and cancellation explicitly; avoid fire-and-forget |
| Catching `InterruptedException` and ignoring it | The task does not respond to cancellation | Rethrow the exception or restore interrupt and exit |
| Calling an I/O API with no timeout and no interruption support | `close()` may wait indefinitely | Set timeouts on client/driver and use cancellable APIs |
| Not calling `join()` after forking | Scope closes in an invalid protocol state | Always join after forking; handle `InterruptedException` intentionally |
| Using the scope from a thread other than the owning thread | Structural violation and may throw `StructureViolationException` | Only the owner thread calls `fork`, `join`, `close` |
| Task already wrote side effects before receiving cancellation | Cancellation cannot automatically roll back written data | Use transactions, idempotency keys, or compensating actions |

`StructuredTaskScope` only guarantees lifetimes for threads directly created by the scope. It does not automatically manage threads or executors created inside a subtask. If a subtask needs to spawn child work, use a nested scope so lifetimes nest properly; the child scope must close before the parent subtask finishes.

Do not interpret the scope's guarantee as meaning all side effects vanish when cancellation occurs. A task may finish writing to a database right before receiving an interrupt; its return value may go unused, but external data has already changed.

## 9. ScopedValue and Subtask Context

`StructuredTaskScope` can propagate `ScopedValue` bindings from the owner to subtasks forked inside the scope. The scope captures bindings when opened; forking checks that the current bindings still match the captured bindings. This mechanism prevents the parent from restoring context while a subtask is still using it.

This is useful for request IDs, tenants, or immutable principals:

    static Profile loadProfileWithContext(String requestId) throws Exception {
        return ScopedValue.where(REQUEST_ID, requestId).call(() -> {
            try (var scope = StructuredTaskScope.open()) {
                var a = scope.fork(() -> fetchAUsingRequestContext());
                var b = scope.fork(() -> fetchBUsingRequestContext());
                scope.join();
                return combine(a.get(), b.get());
            }
        });
    }

If a value is shared across threads, that object must be immutable or all mutable access must be synchronized. `ScopedValue` protects binding lifetimes; it does not make mutable objects inside them thread-safe.

## 10. Stable Alternative When StructuredTaskScope Cannot Be Used Yet

On current GA JDKs prior to JDK 28's release, you can use **`ExecutorService`** together with **`Future`**. Virtual threads have been stable since Java 21; `ExecutorService` has supported `try-with-resources` since Java 19.

The following example detects errors in completion order, cancels remaining `Future` instances, and then closes the executor:

    record IndexedResult<T>(int index, T value) {}

    static <T> List<T> invokeFailFast(List<? extends Callable<T>> tasks)
            throws InterruptedException, ExecutionException {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {
            CompletionService<IndexedResult<T>> completed =
                    new ExecutorCompletionService<>(executor);
            List<Future<IndexedResult<T>>> futures = new ArrayList<>();

            for (int i = 0; i < tasks.size(); i++) {
                int index = i;
                Callable<T> task = tasks.get(i);
                futures.add(completed.submit(
                        () -> new IndexedResult<>(index, task.call())));
            }

            List<T> results =
                    new ArrayList<>(Collections.nCopies(tasks.size(), null));

            try {
                for (int i = 0; i < tasks.size(); i++) {
                    IndexedResult<T> result = completed.take().get();
                    results.set(result.index(), result.value());
                }
                return Collections.unmodifiableList(new ArrayList<>(results));
            } catch (ExecutionException | InterruptedException failure) {
                futures.forEach(future -> future.cancel(true));
                throw failure;
            }
        }
    }

`CompletionService` lets you receive results in task completion order rather than waiting on the first `Future` in the list. When a `Future` fails or the caller is interrupted, the code calls `cancel(true)` on the remaining futures.

`ExecutorService.close()` waits for tasks to finish. `cancel(true)` sends interruption to running tasks but does not force them to stop. If a `Callable` ignores interrupts, `close()` can still wait for a long time. This is a responsibility that `StructuredTaskScope` also cannot eliminate: tasks must cooperate with cancellation.

This example uses the stable virtual-thread-per-task executor, but the caller still has to manage the `Future` list, cancellation policy, and partial results manually. `StructuredTaskScope` consolidates those responsibilities into a scope with an owner and a `Joiner`.

## 11. Testing to Detect Leaked Tasks

Do not verify only return values. Verify states and lifecycles as well:

| Scenario | What to Verify |
|---|---|
| All tasks succeed | Results are complete and ordered according to business logic |
| One task fails | `join()` or `Joiner` returns the proper outcome; siblings receive cancellation signal |
| Two tasks fail nearly simultaneously | Do not assume exception order; record failures according to policy |
| Partial failures tolerated | `SUCCESS` is used; `FAILED` is recorded; `UNAVAILABLE` is not read as a result |
| Timeout | Scope is cancelled, tasks respond to interruption, and no stray threads remain running |
| Owner is interrupted | Scope is closed, caller preserves proper interrupt semantics |
| Task spawns child work | Child work is inside a nested scope or managed separately |
| Task fails after producing side effects | Transactions or compensating mechanisms keep data consistent |

Prefer `CountDownLatch`, `Phaser`, or explicit synchronization points to control ordering in tests. Avoid using `Thread.sleep` to guess which task ran first. Put timeouts on tests to catch cases where `close()` waits too long, without using test timeouts to mask an uncooperative task.

When investigating in a runtime environment, you can name scopes using the JDK 27 preview configuration and inspect thread dumps. The scope hierarchy helps identify which task belongs to which request; if a thread keeps running after the owner has exited, inspect threads or executors created outside the scope.

## 12. Design Rules

- Open scopes with `try-with-resources` and let only the owner thread call `fork`, `join`, and `close`.
- Fork tasks sharing the same business lifecycle into one scope.
- Choose a `Joiner` matching the real policy: all succeed, one successful result, or keep partial results.
- After `join()`, only read `get()` for `SUCCESS` and `exception()` for `FAILED`.
- Treat `UNAVAILABLE` as an unavailable outcome, not an exception.
- Set an overall timeout and timeouts at each I/O boundary.
- Have tasks respond to interruption; clean up and exit quickly.
- Do not spawn detached threads or executors inside subtasks.
- Do not rely on cancellation to roll back side effects that have already occurred.
- Test both results and that tasks actually terminate.

## 13. References

1. [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533) — latest preview API in JDK 27.
2. [JEP 543: Structured Concurrency](https://openjdk.org/jeps/543) — standardizes Structured Concurrency in JDK 28.
3. [OpenJDK review: Implement JEP 543](https://www.mail-archive.com/core-libs-dev%40openjdk.org/msg75715.html) — removes preview annotations and updates `@since` for JDK 28.
4. [Oracle Java SE 27 — StructuredTaskScope API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — `open`, `fork`, `join`, `close`, `Joiner`, timeouts, and cancellation.
5. [Oracle Java SE 27 — StructuredTaskScope.Joiner](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html) — `allSuccessfulOrThrow`, `anySuccessfulOrThrow`, `allUntil`, and custom policies.
6. [Oracle Java SE 27 — StructuredTaskScope.Subtask](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html) — `SUCCESS`, `FAILED`, `UNAVAILABLE` states, `get`, and `exception`.
7. [Oracle JDK 27 — Structured Concurrency Guide](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html) — scope lifecycle, `Joiner`, and nested task structures.
8. [JEP 428](https://openjdk.org/jeps/428), [JEP 437](https://openjdk.org/jeps/437), [JEP 453](https://openjdk.org/jeps/453), [JEP 462](https://openjdk.org/jeps/462), [JEP 480](https://openjdk.org/jeps/480), [JEP 499](https://openjdk.org/jeps/499), [JEP 505](https://openjdk.org/jeps/505), [JEP 525](https://openjdk.org/jeps/525) — incubator and preview history.
9. [Oracle Java SE 27 — ExecutorService API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html) — lifecycle and `AutoCloseable` of executors.
10. [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — expected JDK 28 GA milestone and LTS status.
