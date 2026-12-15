# Opening `StructuredTaskScope` in try-with-resources

Structured Concurrency organizes concurrently running tasks into a group with an explicit lifecycle. When a parent task needs to divide work across multiple subtasks, it opens a scope, creates tasks using `fork()`, waits for results using `join()`, and then ends the scope. This structure prevents subtasks from continuing to run beyond the lifetime of the parent operation.

In modern Java, `StructuredTaskScope` is designed to be opened via the `StructuredTaskScope.open()` factory method directly inside a `try-with-resources` statement. When execution exits the `try` block, Java automatically calls `close()` to cancel still-running tasks and wait for child threads to finish. However, `close()` does not replace `join()`: if tasks have been forked, the program must still call `join()` to obtain results or handle completion status.

**Current status:** JDK 27 is the latest GA release; Structured Concurrency is still in its seventh preview under JEP 533. JEP 543 has been integrated into JDK 28 Early Access to standardize the API, keeping the signatures from JDK 27 unchanged. JDK 28 is not yet GA as of 29-11-2026; its release is currently scheduled for March 2027. Therefore, examples in this article use the JDK 27 API and require enabling preview. Once JDK 28 is officially released, the same API will no longer require preview flags.

The current API uses `StructuredTaskScope.open()`, `Joiner`, and `ExecutionException`. Do not use examples from older preview rounds that have constructors or classes such as `ShutdownOnFailure` and `ShutdownOnSuccess`; those API forms were changed during evolution.

## 1. Why Open the Scope in try-with-resources?

If threads are created or tasks are submitted without lifecycle management, tasks may keep running after the calling method has returned. This makes error handling, work cancellation, and thread tracking difficult.

`StructuredTaskScope` binds the lifetime of subtasks to a code block:

```text
Parent task
   |
   +-- open StructuredTaskScope
   |       |
   |       +-- fork task A
   |       +-- fork task B
   |       +-- fork task C
   |       |
   |       +-- join: wait for results or termination policy
   |       |
   +-- exit try: automatically close scope
           |
           +-- cancel still-running tasks
           +-- wait for child threads to finish
   |
   +-- continue after scope
```

`StructuredTaskScope` implements `AutoCloseable`, so it can be declared as a resource in `try-with-resources`. The thread that opens the scope is the *owner thread*. Only the owner thread may call `fork()`, `join()`, and `close()` on that scope.

Basic usage pattern:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

// The enclosing method must declare throws InterruptedException, ExecutionException.
try (var scope = StructuredTaskScope.open()) {
    var taskA = scope.fork(() -> loadProfile(userId));
    var taskB = scope.fork(() -> loadOrders(userId));

    scope.join();

    return new Dashboard(taskA.get(), taskB.get());
}
```

`open()` creates a scope with the default configuration. Threads created by `fork()` are virtual threads by default. After `join()` completes successfully, the program retrieves each task's result using `Subtask.get()`.

## 2. Proper Sequence: open, fork, join, read results, close

A scope is typically used in the following sequence:

1. **Open:** call `StructuredTaskScope.open()` in the resource declaration of `try`.
2. **Fork:** submit subtasks via `scope.fork(Callable)` or `scope.fork(Runnable)`.
3. **Join:** the owner calls `scope.join()` to wait for tasks to complete or the scope to be cancelled.
4. **Read results:** after joining successfully, read results from the `Subtask` handles using `get()`.
5. **Close:** when the `try` block ends, Java automatically calls `scope.close()`.

Combined example:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

record Profile(String displayName) { }
record OrderSummary(int openOrders) { }
record Dashboard(Profile profile, OrderSummary orders) { }

Dashboard loadDashboard(String userId) throws InterruptedException, ExecutionException {
    try (var scope = StructuredTaskScope.open()) {
        var profileTask = scope.fork(() -> loadProfile(userId));
        var ordersTask = scope.fork(() -> loadOrderSummary(userId));

        scope.join();

        return new Dashboard(profileTask.get(), ordersTask.get());
    }
}
```

Two independent queries run concurrently. The parent task only builds `Dashboard` after both complete successfully. The `return` expression is evaluated before resources are closed; then `close()` runs, and only after that does the method actually return the result to the caller.

### Why Must `join()` Be Called Before `get()`?

`fork()` returns a `StructuredTaskScope.Subtask`, representing the subtask. Right when `fork()` returns, the task may still be running so the result is not yet ready.

`join()` waits for the tasks according to the scope's policy. Only after joining succeeds is `Subtask.get()` allowed to retrieve the result of a succeeded task. Calling `get()` before joining is out of order, and the API throws `IllegalStateException`.

Do not call `fork()` after `join()`. `join()` may only be called once to obtain an outcome; the exception is when a previous call threw `InterruptedException`, in which case the API allows calling it again. If you need more tasks, fork all of them before joining or open a separate child scope with an appropriate lifetime.

## 3. What Happens Automatically When the try Block Ends?

When control leaves the `try` block, whether by reaching the end of statements, `return`, or an exception, the try-with-resources mechanism calls `close()`.

`close()` performs two important actions:

- If the scope has not already been cancelled, it cancels the scope. Cancellation prevents new tasks from starting and sends an interrupt to threads running incomplete tasks.
- It waits for all child threads in the scope to terminate before allowing the owner to proceed beyond the `try` block.

If the owner thread is interrupted while `close()` is waiting, `close()` continues waiting until all child threads finish and then completes with the interrupt status restored. Therefore, a subtask that does not respond to interrupts can still cause `close()` to wait indefinitely.

As a result, a method cannot normally return while the scope's subtasks continue running in the background. This is a key lifecycle guarantee of Structured Concurrency.

However, `close()` does not itself wait for results according to `join()`'s policy. If the program forked at least one task and left the `try` block before calling `join()`, `close()` still closes the scope and waits for the threads to finish, and then throws `IllegalStateException` to report that the owner skipped the mandatory join step.

Incorrect example:

```java
try (var scope = StructuredTaskScope.open()) {
    scope.fork(() -> loadProfile(userId));
    return cachedDashboard(); // join() was not called.
}
```

`try-with-resources` still calls `close()`, but closing the resource does not turn the snippet above into a valid join. If tasks have been forked, design the control flow so that `join()` is always called and results or errors are handled before exiting the scope.

## 4. Default Policy When Tasks Succeed or Fail

`StructuredTaskScope.open()` uses a default policy equivalent to `Joiner.awaitAllSuccessfulOrThrow()`:

- If all tasks complete successfully, `join()` finishes normally and returns `null`.
- If one task fails, the scope is cancelled, incomplete tasks are interrupted, and `join()` throws `ExecutionException` with the failed task's exception as its cause.

Error-handling example:

```java
import java.io.IOException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

Dashboard loadDashboard(String userId) throws InterruptedException, ExecutionException {
    try (var scope = StructuredTaskScope.open()) {
        var profileTask = scope.fork(() -> loadProfile(userId));
        var ordersTask = scope.fork(() -> loadOrderSummary(userId));

        scope.join();
        return new Dashboard(profileTask.get(), ordersTask.get());

    } catch (ExecutionException e) {
        Throwable cause = e.getCause();
        if (cause instanceof IOException ioe) {
            throw new DashboardLoadException("Unable to load data", ioe);
        }
        throw e;
    }
}
```

`ExecutionException` is the exception used by the JDK 27 API. You can inspect `getCause()` to classify business errors or let the exception propagate up to the caller. If a specific error can be substituted with a default value, handling it directly inside the subtask's callable is sometimes more appropriate.

`join()` can also throw `InterruptedException` if the owner is interrupted while waiting. The calling method can propagate `throws InterruptedException` as in the example, or catch the exception and restore the interrupt status if it cannot propagate it upward. Interrupt signals should not be silently ignored.

## 5. Task Cancellation and the Requirement to Cooperate with Interrupts

Cancelling a scope does not forcibly stop threads immediately. The scope sends an interrupt to threads running incomplete tasks. Tasks must cooperate by using interruptible APIs or explicitly checking the interrupt status.

Example of a task that can stop properly:

```java
String loadRemoteData() throws InterruptedException {
    while (hasMorePages()) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Task was cancelled");
        }

        loadNextPage();
    }
    return "completed";
}
```

If a task blocks in an API that does not respond to interrupts or catches `InterruptedException` and keeps running, `close()` may have to wait for a very long time, or even indefinitely. Because `close()` prevents the owner from leaving the scope before child threads terminate, an uncooperative subtask can stall the entire calling flow.

When catching `InterruptedException` inside a task, it is usually best to let the exception propagate so the task ends. If you must handle it locally and throw another exception instead, consider restoring the interrupt flag using `Thread.currentThread().interrupt()` before finishing.

## 6. Using Joiner When a Different Completion Policy Is Needed

The default `open()` requires all tasks to succeed. If business logic requires a different policy, you can open the scope with a `StructuredTaskScope.Joiner`.

Example needing only the first successful result:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

String loadFromFastestReplica() throws InterruptedException, ExecutionException {
    try (var scope = StructuredTaskScope.open(
            Joiner.<String>anySuccessfulOrThrow())) {

        scope.fork(() -> readReplica("replica-a"));
        scope.fork(() -> readReplica("replica-b"));

        return scope.join();
    }
}
```

When one task returns a successful result, the Joiner can cancel the remaining tasks and `join()` returns that result. If all tasks fail, `join()` throws `ExecutionException`. When `join()` returns early, `close()` still waits for the interrupted threads to finish before leaving the `try` block.

Other built-in policies in `Joiner`:

| Joiner | Result of `join()` |
| --- | --- |
| `awaitAllSuccessfulOrThrow()` | Returns `null` when all succeed; cancels the scope and throws `ExecutionException` if any task fails |
| `allSuccessfulOrThrow()` | Returns a list of same-typed results in fork order; cancels the scope and throws `ExecutionException` if any task fails |
| `anySuccessfulOrThrow()` | Returns the result of one succeeded task and cancels the remaining tasks; throws `ExecutionException` if all fail |
| `allUntil(predicate)` | Returns a list of `Subtask`; cancels the scope when the predicate returns `true` for a completed task |

In JDK 27, `Joiner<T, R, R_X extends Throwable>` has three type parameters: `T` is the result type of each subtask, `R` is the result type of `join()`, and `R_X` is the exception type that `join()` may throw. This design allows custom Joiners to declare a specifically typed exception. Factory methods that do not take an exception-mapping function use `ExecutionException` by default.

`allSuccessfulOrThrow()` fits when all tasks return the same type and you want to obtain a list of results. `awaitAllSuccessfulOrThrow()` fits when tasks return different types and the program needs to hold each `Subtask` to read results after joining. `allUntil()` is useful when you need to inspect the state of each subtask and stop according to a custom condition; the returned list may contain incomplete subtasks in the `UNAVAILABLE` state. JDK 27 no longer has Java 26 preview's `Joiner.awaitAll()`.

If implementing `Joiner` yourself, `onComplete()` callbacks can be invoked concurrently from multiple threads so they must be thread-safe. The JDK 27 API also requires implementing `timeout()` to produce an outcome when the scope times out.

## 7. Configuring Timeout and Thread Factory

By default, a scope creates unnamed virtual threads for each subtask and has no timeout. You can use `open(configOperator)` to keep the default Joiner, or `open(joiner, configOperator)` if a specific Joiner policy is needed. `configOperator` allows configuring the thread factory, scope name, or timeout.

Example of setting a timeout:

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

void loadWithTimeout() throws InterruptedException {
    try (var scope = StructuredTaskScope.open(
            config -> config.withTimeout(Duration.ofSeconds(5)))) {

        var primary = scope.fork(() -> queryPrimary());
        var replica = scope.fork(() -> queryReplica());

        scope.join();
        process(primary.get(), replica.get());

    } catch (ExecutionException e) {
        if (e.getCause() instanceof StructuredTaskScope.CancelledByTimeoutException) {
            handleTimeout();
        } else {
            throw e;
        }
    }
}
```

The timeout begins when the scope is opened. If it expires before or while `join()` is waiting, the scope is cancelled and running threads are interrupted. With the default Joiner, `join()` throws `ExecutionException` with `StructuredTaskScope.CancelledByTimeoutException` as its cause. If implementing a custom Joiner, the Joiner's `timeout()` method decides the outcome in this case; a thrown exception should carry `CancelledByTimeoutException` as its cause when representing timeout as an error.

A timeout does not replace writing tasks capable of responding to interrupts; `close()` must still wait for child threads to actually terminate.

## 8. Combining with Scoped Values

When a scope is opened, it captures the current `ScopedValue` bindings on the owner thread. Tasks forked in the scope inherit these bindings. That helps pass request context, tenant, or tracing information to subtasks without adding parameters to every callable.

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

String loadConcurrently(String requestId) throws Exception {
    return ScopedValue.where(REQUEST_ID, requestId).call(() -> {
        try (var scope = StructuredTaskScope.open()) {
            var first = scope.fork(() -> readFirstSource(REQUEST_ID.get()));
            var second = scope.fork(() -> readSecondSource(REQUEST_ID.get()));

            scope.join();
            return first.get() + second.get();
        }
    });
}
```

The key point is to open the scope inside the `ScopedValue.where(...).call(...)` extent. The scope captures bindings when created; at fork time, the current bindings must match the captured bindings. If the scope is opened first and a new binding is added before forking, the API may throw `StructureViolationException`.

Values shared across multiple threads should be immutable or every access to them must be synchronized. `ScopedValue` propagates bindings; it does not automatically make the bound object immutable.

## 9. Rules to Remember When Using try-with-resources

| Rule | Meaning |
| --- | --- |
| Open the scope in the resource declaration | Ensures `close()` is called automatically |
| Only the owner thread calls `fork`, `join`, `close` | Keeps scope coordination on a single thread |
| Fork first, join later | Cannot add tasks after joining |
| Call join after forking | `close()` does not replace obtaining the outcome |
| Only call `Subtask.get()` after a successful join | Guarantees the result is ready |
| Tasks must respond to interrupts | Helps the scope close promptly on error or cancellation |
| Let close finish before exiting the method | Prevents subtasks from outliving the parent task |
| Open the scope inside the Scoped Value binding to inherit | Ensures bindings are captured and propagated properly |

Structured Concurrency fits when a business operation splits into subtasks with clear lifecycle coupling, such as concurrently loading multiple parts of an aggregate page. For independent tasks that need to outlive the calling operation or be scheduled in the background, a different lifecycle management mechanism is needed; do not force them into a scope merely to create threads.

## 10. API Status and Enabling Preview

Structured Concurrency has gone through multiple development stages:

| Version | JEP | Status |
| --- | --- | --- |
| Java 19 | JEP 428 | First Incubator |
| Java 20 | JEP 437 | Second Incubator |
| Java 21 | JEP 453 | First Preview |
| Java 22 | JEP 462 | Second Preview |
| Java 23 | JEP 480 | Third Preview |
| Java 24 | JEP 499 | Fourth Preview |
| Java 25 | JEP 505 | Fifth Preview |
| Java 26 | JEP 525 | Sixth Preview |
| Java 27 | JEP 533 | Seventh Preview; added `R_X` exception type parameter and default `ExecutionException` |
| Java 28 | JEP 543 | Integrated to become an official API; JDK 28 is still Early Access as of 29-11-2026 |

On the latest GA release, JDK 27, the API is still Preview. Preview must be enabled at compile time and runtime:

```shell
javac --enable-preview --release 27 -d out Main.java
java --enable-preview -cp out Main
```

Preview is disabled by default. Class files depend on the preview of a specific release, so you cannot compile with JDK 27 preview and expect to run on another JDK without that same preview.

JDK 28 Early Access has integrated JEP 543 to standardize Structured Concurrency with the API unchanged from JDK 27. In JDK 28 EA, you can compile and run without enabling preview:

```shell
javac --release 28 -d out Main.java
java -cp out Main
```

However, JDK 28 is not yet GA; the release is currently scheduled for March 2027. For applications needing an official release, use a GA JDK matching the project's support requirements. When migrating from JDK 26 or earlier, note the changes introduced in JDK 27: `FailedException` was replaced by `ExecutionException`, `StructuredTaskScope` and `Joiner` gained the `R_X` type parameter, `StructuredTaskScope.TimeoutException` was replaced by `CancelledByTimeoutException` as the cause of an error outcome, `Joiner.awaitAll()` was removed, and the Joiner timeout callback is `timeout()` instead of `onTimeout()`.

If a project needs a stable API and cannot enable preview, use finalized concurrency APIs such as `ExecutorService`, `Future`, and virtual threads as needed. Do not put `StructuredTaskScope` into a public library or production platform without accounting for the change risks of a preview API.

## References

- [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533) — Preview status in Java 27 and exception type changes.
- [JEP 543: Structured Concurrency](https://openjdk.org/jeps/543) — API standardization in JDK 28, with signatures unchanged from the seventh preview.
- [StructuredTaskScope (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — current API, `open`, `fork`, `join`, `close`, `ExecutionException`, timeouts, and owner thread rules.
- [StructuredTaskScope.Joiner (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html) — Joiner policies, `R_X` type, `result()`, and `timeout()`.
- [Structured Concurrency — Java 27 Core Libraries Guide](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html) — workflow for using scopes in try-with-resources, Joiner policies, and practical examples.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — confirms JEP 533 as the seventh Preview.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — expected GA schedule for JDK 28.
- [The `javac` Command (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — how to enable preview during compilation.
- [The `java` Command (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — how to enable preview when running a program.
