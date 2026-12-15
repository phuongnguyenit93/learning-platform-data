# Bounding Wait Time and Distinguishing Failure Causes

When a task is split into multiple concurrently running subtasks, an application often needs a time limit for the entire operation. If the deadline expires, still-running subtasks must be requested to stop; if a subtask fails, the application needs to know the root error to decide whether to retry, return a service error, or use a fallback result.

Structured Concurrency groups subtasks into a `StructuredTaskScope`. With the latest JDK 27 API, a scope timeout can be configured via `withTimeout(Duration)`. However, **Structured Concurrency is still a preview in JDK 27**. JEP 543 has been integrated into JDK 28 to finalize the API without changes relative to the seventh preview, but JDK 28 is not yet GA as of 2026-11-29. This article uses JDK 27 syntax for the Structured Concurrency portion and provides a stable alternative using `ExecutorService`/`Future` for projects that cannot yet adopt preview features.

## 1. Status by Java Version

| Version | JEP | Status |
| --- | --- | --- |
| Java 19 | JEP 428 | First Incubator. |
| Java 20 | JEP 437 | Second Incubator. |
| Java 21 | JEP 453 | First Preview. |
| Java 22 | JEP 462 | Second Preview. |
| Java 23 | JEP 480 | Third Preview. |
| Java 24 | JEP 499 | Fourth Preview. |
| Java 25 | JEP 505 | Fifth Preview; API reorganized around `open(...)` and `Joiner`. |
| Java 26 | JEP 525 | Sixth Preview. |
| Java 27 | JEP 533 | Seventh Preview; adds current timeout configuration and exception representation. |
| Java 28 | JEP 543 | Integrated to finalize Structured Concurrency, with no API changes from JDK 27; GA release is still pending. |

In JDK 27, `StructuredTaskScope`, `Subtask`, `Joiner`, `Configuration`, and `CancelledByTimeoutException` are all preview APIs. Preview must be enabled when compiling and running. When using JDK 28 with JEP 543 integrated, the API becomes standard and does not require `--enable-preview`.

Do not copy examples verbatim from older previews. Current code uses `StructuredTaskScope.open(...)`, `Joiner.timeout()`, and `ExecutionException`; some earlier preview versions had different class names, exception types, and callbacks.

## 2. What Does a Scope Timeout Limit?

A timeout configured on `StructuredTaskScope` is a **time budget for the entire group of subtasks**, not an individual timeout per subtask. When opening a scope with `withTimeout(duration)`, the clock starts immediately when the scope is opened. If the deadline expires before or during `join()`, the scope is cancelled and incomplete subtasks are interrupted.

```java
import java.time.Duration;
import java.util.concurrent.StructuredTaskScope;

Duration budget = Duration.ofMillis(800);

try (var scope = StructuredTaskScope.open(
        configuration -> configuration.withTimeout(budget))) {

    var profile = scope.fork(() -> fetchProfile());
    var orders = scope.fork(() -> fetchOrders());

    scope.join();

    // Only read results after join completes successfully.
    return new Dashboard(profile.get(), orders.get());
}
```

With `open(configuration -> configuration.withTimeout(budget))`, the default Joiner waits for all subtasks to succeed; if one subtask fails, the scope is cancelled. If the timeout expires before or during `join()`, `join()` throws `ExecutionException` with `StructuredTaskScope.CancelledByTimeoutException` as its cause.

Because the timer starts as soon as the scope opens, the `fork(...)` phase and any processing before `join()` also consume the budget. If you need a shared deadline across multiple consecutive steps, compute the remaining time before opening the next scope rather than granting the full initial timeout again.

## 3. Distinguishing Three Common Causes

With the default Joiner of `open(configuration -> ...)`, the first two cases both surface as `ExecutionException`. Inspect `getCause()` to distinguish them:

| Cause | Observed at `join()` | How to Identify |
| --- | --- | --- |
| Scope timeout expired | `ExecutionException` | `getCause()` is `StructuredTaskScope.CancelledByTimeoutException`. |
| A subtask failed | `ExecutionException` | `getCause()` is the subtask's original exception/error, e.g., `IOException`, `HttpTimeoutException`, or `IllegalArgumentException`. |
| Scope-owning thread interrupted | `InterruptedException` directly | The thread calling `join()` itself was interrupted; neither a subtask failure nor a scope timeout. |

An individual HTTP client or database timeout is typically an exception thrown by the subtask itself. For example, `HttpTimeoutException` is a failure of that specific request; it differs from `CancelledByTimeoutException` caused by the overall scope deadline expiring.

## 4. Complete Example: Calling Two Services with a Shared Deadline

Suppose a dashboard page requires a customer profile and order list from two independent services. Both requests run concurrently, but the entire operation may take at most 900 ms.

```java
import java.io.IOException;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.TimeoutException;

record Profile(String name) {}
record Order(String id) {}
record Dashboard(Profile profile, List<Order> orders) {}

static Dashboard loadDashboard()
        throws InterruptedException, ExecutionException, TimeoutException, IOException {

    Duration budget = Duration.ofMillis(900);

    try (var scope = StructuredTaskScope.<Object>open(
            configuration -> configuration.withTimeout(budget))) {

        var profile = scope.fork(() -> fetchProfile());
        var orders = scope.fork(() -> fetchOrders());

        scope.join();

        return new Dashboard(profile.get(), orders.get());

    } catch (ExecutionException exception) {
        Throwable cause = exception.getCause();

        if (cause instanceof StructuredTaskScope.CancelledByTimeoutException) {
            TimeoutException timeout = new TimeoutException(
                "Loading dashboard exceeded the 900 ms budget");
            timeout.initCause(cause);
            throw timeout;
        }

        if (cause instanceof IOException ioException) {
            throw ioException;
        }

        // Preserve ExecutionException for unclassified errors.
        throw exception;
    }
}

static Profile fetchProfile() throws IOException {
    // Call profile service; may throw IOException or HttpTimeoutException.
    return new Profile("Ada");
}

static List<Order> fetchOrders() throws IOException {
    // Call order service.
    return List.of(new Order("ORD-100"));
}
```

In this example:

- If the scope's 900 ms deadline expires before both requests finish, the cause is `CancelledByTimeoutException`; the method translates it into an application-layer `TimeoutException`.
- If the profile service throws `IOException`, `join()` throws `ExecutionException` with `IOException` as its cause; the method forwards the original error.
- If a request has its own timeout shorter than the shared deadline and throws `HttpTimeoutException`, that is still a subtask failure. It can be classified separately before the `IOException` branch if business logic needs to retry that request.
- If the thread calling `loadDashboard()` is interrupted during `join()`, `InterruptedException` propagates outward. The `try` block still closes the scope and waits for subtasks to finish.

In production code, set each HTTP/database request timeout shorter than or equal to the overall scope budget. A total deadline does not replace per-client timeouts, because a subtask might call multiple systems or use an API without interruption support.

## 5. Why Must You Inspect `ExecutionException.getCause()`?

`ExecutionException` is the failure wrapper for the default Joiner. It indicates that a subtask caused the task group to fail, while `getCause()` reveals the specific reason.

```java
try {
    scope.join();
} catch (ExecutionException exception) {
    Throwable cause = exception.getCause();

    if (cause instanceof StructuredTaskScope.CancelledByTimeoutException) {
        // The shared scope deadline expired.
    } else if (cause instanceof java.net.http.HttpTimeoutException) {
        // An individual HTTP request timed out.
    } else if (cause instanceof IOException) {
        // Another I/O error from a service or filesystem.
    } else {
        // An unexpected error.
    }
}
```

Do not simply log `ExecutionException` and return a generic error. Without inspecting the cause, the system can confuse an overall operation deadline with a network error, authentication error, or bug inside a subtask.

## 6. Reading Individual Subtask States After Join

`Subtask` has three states:

| State | Meaning | Callable Methods |
| --- | --- | --- |
| `SUCCESS` | The subtask completed successfully. | `get()` to obtain the result. |
| `FAILED` | The subtask terminated with an exception or error. | `exception()` to obtain the original error. |
| `UNAVAILABLE` | No result yet or no longer published. The subtask may not have finished, was forked after scope cancellation, or completed after the scope was cancelled. | Do not call `get()` or `exception()` to read a result. |

Example checking state after `join()` returns or throws an exception:

```java
import java.util.concurrent.StructuredTaskScope.Subtask;

static void report(String name, Subtask<?> subtask) {
    switch (subtask.state()) {
        case SUCCESS -> System.out.println(name + " succeeded: " + subtask.get());
        case FAILED -> System.err.println(name + " failed: " + subtask.exception());
        case UNAVAILABLE -> System.out.println(name + " has no available outcome");
    }
}
```

`UNAVAILABLE` does not itself imply the cause was a timeout. It only indicates there is no result to read. To know whether the scope timed out or failed due to a subtask error, check the outcome of `join()` and the exception's cause first.

With the default Joiner, one failed subtask causes the scope to cancel the remaining subtasks. Thus, after the first failure, there may be one subtask in `FAILED`, one in `SUCCESS` if it finished before cancellation, and others in `UNAVAILABLE`.

## 7. Scope Timeout vs. Individual Subtask Timeout

A large operation can have multiple layers of timeouts:

```text
Total request: 900 ms
├── Profile HTTP request: max 600 ms
└── Orders HTTP request: max 700 ms
```

- If the profile request exceeds 600 ms first, the profile subtask throws `HttpTimeoutException`. The default Joiner cancels the scope due to the subtask failure; the cause of `ExecutionException` is `HttpTimeoutException`.
- If neither request has completed when the scope's 900 ms budget expires, the scope is cancelled due to timeout; the cause is `CancelledByTimeoutException`.
- If the coordinating thread is interrupted, `join()` throws `InterruptedException` regardless of whether those two deadlines have expired.

Event ordering determines the first cause reported by the default Joiner. If a subtask failure occurs before the deadline and cancels the scope, the application receives the subtask failure; if the scope timeout occurs first, the application receives the scope timeout. Do not rely on closely spaced log timestamps to guess the cause.

## 8. A Timeout Is a Cancellation Request, Not Forced Thread Termination

When a timeout expires, the scope cancels incomplete subtasks by interrupting the threads running them. Java does not forcibly stop a thread at arbitrary instructions. Subtasks must cooperate with interrupts to terminate promptly.

Example of a subtask using an interruptible operation:

```java
static String fetchWithDelay(long delayMillis) throws InterruptedException {
    Thread.sleep(delayMillis);
    return "completed";
}
```

When the thread is interrupted during `Thread.sleep`, the method throws `InterruptedException` and the subtask can exit. For long computational loops, check `Thread.currentThread().isInterrupted()` periodically and exit early when needed.

Do not swallow interrupts:

```java
// Avoid: clears the cancellation signal and keeps running.
try {
    performInterruptibleWork();
} catch (InterruptedException ignored) {
    // continues processing as if nothing happened
}
```

If the method can declare `InterruptedException`, propagate that exception to the caller. If you must convert it into an unchecked exception, restore the interrupt status before throwing:

```java
try {
    performInterruptibleWork();
} catch (InterruptedException exception) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Task interrupted", exception);
}
```

## 9. `close()` Still Waits for Subtasks to Finish

`StructuredTaskScope` is designed to prevent subtasks from escaping their owning scope. When closing the scope, `close()` cancels the scope if needed, interrupts unfinished subtasks, and then waits for all threads in the scope to terminate.

This means a 900 ms timeout does not guarantee the enclosing method will always return right at 900 ms. If a subtask ignores interrupts or is stuck in an uninterruptible operation, `close()` may wait for a very long time, or even indefinitely.

Therefore:

- Choose I/O APIs that support interruption or have their own timeouts.
- Set timeouts at the client layer so network operations have explicit bounds.
- Do not hold locks for long periods while performing cancellable I/O.
- For CPU-bound loops, check interrupts periodically.
- Do not catch `InterruptedException` and continue work as normal.

Structured Concurrency ensures that a task group's lifetime is managed together; it cannot turn an uncooperative task into one that stops immediately.

## 10. Distinguishing Owner Interrupt from Subtask Interrupt

`InterruptedException` from `join()` means the scope-owning thread was interrupted while waiting. When this exception is thrown, the owner thread's interrupt status has been cleared.

If the current method declares `throws InterruptedException`, usually let the exception propagate to the caller so the caller can decide to stop the operation. If translating it to another exception, restore the interrupt status:

```java
try {
    scope.join();
} catch (InterruptedException exception) {
    Thread.currentThread().interrupt();
    throw new RequestCancelledException(exception);
}
```

Do not confuse an owner's `InterruptedException` with an exception thrown by a subtask. Exceptions from subtasks are wrapped by the default Joiner in `ExecutionException`; owner interruption is thrown directly by `join()`.

## 11. Timeout Behavior of Custom `Joiner`

`Joiner` decides the result `join()` returns or the exception it throws. With the default Joiner of `open(configuration -> ...)`, a timeout is represented by `ExecutionException` with `CancelledByTimeoutException` as its cause.

If implementing a custom `Joiner`, JDK 27 invokes the `timeout()` method when the deadline expires. This method can:

- Return a fallback result or an aggregated result from already-completed subtasks.
- Throw an application exception with `CancelledByTimeoutException` as its cause.

Consequently, when using a custom Joiner, do not assume every timeout turns into `ExecutionException`. The Joiner's contract must clearly document its timeout outcome and how the application distinguishes it from a normal result. `timeout()` is the JDK 27 API name; do not use the old preview callback `onTimeout()`.

## 12. Stable Alternative When Structured Concurrency Cannot Be Used Yet

If a project runs on JDK 21–27 and does not want to depend on preview APIs, you can use `ExecutorService` and `Future.get(timeout, unit)`. Virtual threads and `Executors.newVirtualThreadPerTaskExecutor()` have been stable APIs since Java 21.

```java
import java.time.Duration;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

static <T> T runWithTimeout(Callable<T> task, Duration timeout)
        throws InterruptedException, ExecutionException, TimeoutException {

    try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
        Future<T> future = executor.submit(task);

        try {
            return future.get(timeout.toNanos(), TimeUnit.NANOSECONDS);
        } catch (TimeoutException | InterruptedException exception) {
            future.cancel(true);
            throw exception;
        }
    }
}
```

Cases are distinguished directly:

- `Future.get(timeout, unit)` throws `TimeoutException` when waiting exceeds the deadline.
- If the task throws an exception, `get()` throws `ExecutionException`; read `getCause()` for the original error.
- If the waiting thread is interrupted, `get()` throws `InterruptedException`.
- On timeout or owner interruption, `future.cancel(true)` requests interrupting the thread running the task.

`ExecutorService.close()` also waits for tasks to finish. Tasks must respond to interrupts; otherwise, closing the executor can still wait for a long time. Unlike Structured Concurrency's default Joiner, the single-`Future` example above manages only one task; for multiple tasks, you must track and cancel all relevant futures.

### Using `invokeAll` for a Group of Tasks

`ExecutorService.invokeAll(tasks, timeout, unit)` is a stable option when you need to run a group of `Callable` tasks and wait for all to complete or time out. Futures not completed by the timeout are cancelled:

```java
List<Future<String>> futures = executor.invokeAll(
    tasks,
    900,
    TimeUnit.MILLISECONDS
);

for (Future<String> future : futures) {
    if (future.isCancelled()) {
        // Task did not finish before invokeAll timed out.
        continue;
    }

    try {
        String result = future.get();
        System.out.println(result);
    } catch (ExecutionException exception) {
        System.err.println("Task failed: " + exception.getCause());
    }
}
```

`invokeAll` waits for tasks to complete or hit the timeout; it does not have a fail-fast policy like the default Joiner when one subtask fails. If business logic requires stopping the remaining tasks on the first failure, the application must manage and cancel the remaining futures manually.

### Be Careful with `CompletableFuture.orTimeout(...)`

`orTimeout(...)` completes the `CompletableFuture` exceptionally when the deadline expires, but it does not automatically ensure that the thread executing the background work is interrupted or stopped. Use it to bound wait time at the `CompletableFuture` layer; if actual cancellation of the computation is required, retain a handle to the task and design an explicit cancellation mechanism.

## 13. Running Structured Concurrency Code on JDK 27

JDK 27 requires enabling preview at both compile and run steps:

```bash
javac --enable-preview --release 27 -d out src/com/example/DashboardService.java
java --enable-preview -cp out com.example.DashboardService
```

You cannot use JDK 25 to compile JDK 27 preview code. Preview APIs are not guaranteed compatible across versions; recompile with the exact target JDK.

JDK 28 has integrated JEP 543 to finalize Structured Concurrency with the API unchanged from JDK 27. When using a JDK 28 build containing this change, drop `--enable-preview` and compile with the corresponding release level. However, as of 2026-11-29, JDK 28 is not yet GA; on the latest official release, JDK 27, Structured Concurrency still requires preview flags.

## 14. Legacy APIs Not to Copy into New Code

- Preview examples prior to Java 25 using `ShutdownOnFailure` or `ShutdownOnSuccess` belong to the old API design; JDK 27 uses `Joiner` and the `Joiner.allSuccessfulOrThrow()`, `anySuccessfulOrThrow()`, or `awaitAllSuccessfulOrThrow()` factories.
- The JDK 27 API uses `timeout()` in custom Joiners; do not use the old `onTimeout()` callback.
- By default, JDK 27 uses `ExecutionException` and its cause to distinguish errors; do not assume preview exception types from JDK 25/26 remain unchanged.
- `UNAVAILABLE` is not another name for timeout. It simply indicates the subtask has no available outcome after the scope stopped.
- Do not use `Thread.stop()` or mechanisms for forcibly killing threads. Design tasks to respond to interrupts.

## 15. Checklist for Designing Timeouts and Error Handling

- [ ] Define the overall scope budget and individual timeouts for each HTTP/database request.
- [ ] Remember that the scope timeout starts as soon as the scope opens.
- [ ] Only read `Subtask.get()` after `join()` succeeds and state is `SUCCESS`.
- [ ] For `ExecutionException`, inspect `getCause()` to distinguish scope timeout from subtask failure.
- [ ] Distinguish `CancelledByTimeoutException`, client-level timeouts, and owner `InterruptedException`.
- [ ] Use `Subtask.State` to distinguish `SUCCESS`, `FAILED`, and `UNAVAILABLE`.
- [ ] Design subtasks to respond to interrupts; do not swallow `InterruptedException`.
- [ ] Remember `close()` waits for subtasks to actually finish, even after a timeout.
- [ ] If using a custom Joiner, clearly define the result of `timeout()`.
- [ ] Only use Structured Concurrency preview on JDK 27 when the project accepts preview; use `ExecutorService`/`Future` if a stable API on current JDKs is needed.

## References

- [JEP 533 – Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): preview status in Java 27.
- [JEP 543 – Structured Concurrency](https://openjdk.org/jeps/543): JEP finalizing the feature in JDK 28.
- [InfoQ – JEP 543 Finalizes Structured Concurrency in JDK 28](https://www.infoq.com/news/2026/10/jep-543-jdk-28/): confirms JEP 543 is integrated, API unchanged from JDK 27, and JDK 28 expected GA in March 2027.
- [Java SE 27 API – `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): `open`, `withTimeout`, `join`, `close`, `CancelledByTimeoutException`, and interruption rules.
- [Java SE 27 API – `StructuredTaskScope.Joiner`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html): Joiner factories, `result()`, and `timeout()`.
- [Java SE 27 API – `StructuredTaskScope.Subtask`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html): retrieving subtask results and exceptions.
- [Java SE 27 API – `StructuredTaskScope.Subtask.State`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.State.html): meaning of `SUCCESS`, `FAILED`, and `UNAVAILABLE`.
- [Oracle Java 27 – Structured Concurrency](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html): guide on scopes, timeouts, Joiner, cancellation, and examples.
- [Inside.java – JEP targeted to JDK 28: 543 Structured Concurrency](https://inside.java/u/RonPressler/): information from Project Loom team member about JEP 543.
