# Practical Guide Using the Java 27 `StructuredTaskScope` Preview Contract

Java 27 provides `StructuredTaskScope` in module `java.base`, package `java.util.concurrent`, as **Structured Concurrency (Seventh Preview)** under JEP 533. The API allows a parent task to spawn subtasks that run concurrently, wait for them as a single unit of work, apply a result-combining policy, and cancel still-running tasks when their results are no longer needed. By default, each subtask runs on a virtual thread.

In this hands-on exercise, we build a screen that aggregates customer profile and order information. Two independent calls execute concurrently; the screen returns a result only when both succeed. If either call fails or times out, the scope cancels the remaining task and waits for the threads to terminate before leaving the `try` block.

**Version status as of 27-11-2026:** Java 27 has been released and `StructuredTaskScope` remains a preview feature, so preview must be enabled when compiling and running on JDK 27. JEP 543 has been integrated into the JDK 28 development branch to make the API official without changing the API relative to the seventh preview; JDK 28 is still under development, with GA planned for March 2027. When implementing on released JDK 27, follow the Java 27 preview contract in this guide. [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) · [JDK Releases and Support Timeline](https://ops.java/releases/?lang=en) · [OpenJDK: JEP 543 integration into JDK 28](https://mail.openjdk.org/pipermail/core-libs-dev/2026-September/153000.html).

## 1. How the Model Works

Structured concurrency treats a group of related subtasks as a single unit of work. Instead of spawning threads in scattered places and managing `Future` instances manually, the parent task opens a scope, forks subtasks, joins to obtain results, and then closes the scope. The lifetime of child threads is bounded by the parent scope.

```text
Parent task
   |
   | StructuredTaskScope.open(...)
   v
  Scope
   |
   +---- fork(fetchProfile) ----> Subtask A / virtual thread
   |
   +---- fork(fetchOrders) -----> Subtask B / virtual thread
   |
   +---- join() ----------------> wait for completion policy
   |                                |
   |                         +------+------+
   |                         |             |
   |                      success     failure / timeout
   |                         |             |
   |                   read results   cancel running subtasks
   |                         |             |
   +-------------------------+-------------+
   |
   +---- close() ------------> wait for all child threads to terminate
   |
   v
Continue after scope
```

Standard steps:

1. Open a scope using one of the `StructuredTaskScope.open(...)` methods, typically inside `try-with-resources`.
2. The thread that opens the scope is the **scope owner**. Only the owner may call `fork`, `join`, and `close`.
3. Call `fork(Callable)` for tasks that return a value, or `fork(Runnable)` for tasks that only produce side effects.
4. After forking, the owner calls `join()` to wait for the scope's policy to produce a result or exception.
5. After joining succeeds, the owner reads results via `Subtask.get()` or uses the result returned directly by the `Joiner`.
6. Close the scope. `try-with-resources` calls `close()` automatically; the scope cancels unfinished tasks and waits for all child threads to terminate.

Do not call `fork()` after `join()`. If any subtask has been forked, `join()` must be called before the scope closes. `close()` still cleans up child threads if control exits the block early, but will throw `IllegalStateException` after closing if the owner never called `join()`.

## 2. Java 27 API Contract to Remember

In Java 27, `StructuredTaskScope` is a **sealed interface** with three type parameters:

```java
public sealed interface StructuredTaskScope<T, R, R_X extends Throwable>
        extends AutoCloseable
```

| Parameter | Meaning |
|---|---|
| `T` | The result type of the subtasks forked in the scope. |
| `R` | The result type returned by `join()`. |
| `R_X` | The exception type that `join()` may throw according to the `Joiner` policy. |

`StructuredTaskScope.Joiner<T, R, R_X>` also has three corresponding type parameters. This is a notable change from the Java 26 API, where `StructuredTaskScope<T, R>` and `Joiner<T, R>` had only two type parameters. Java 27 brings the exception type into the API signature so the compiler can check exceptions thrown by the joiner policy.

Key differences between Java 26 preview and Java 27 preview:

| Aspect | Java 26 — Sixth Preview | Java 27 — Seventh Preview |
|---|---|---|
| Type parameters | `StructuredTaskScope<T, R>` and `Joiner<T, R>`. | Adds `R_X extends Throwable`: `StructuredTaskScope<T, R, R_X>` and `Joiner<T, R, R_X>`. |
| Failure from join policy | `join()` wraps errors thrown by `Joiner.result()` in `StructuredTaskScope.FailedException`. | `join()` directly throws the `R_X` type declared by `Joiner`; built-in joiners typically use `ExecutionException`. |
| Default policy | `open()` returns `null` on success, throws `FailedException` when a subtask fails. | `open()` returns `null` on success, throws `ExecutionException` when a subtask fails. |
| Joiner timeout | `onTimeout()` callback; defaults to throwing `StructuredTaskScope.TimeoutException`. | `timeout()` callback returns a result or throws type `R_X`; timeout errors typically have `CancelledByTimeoutException` as cause. |
| Opening scope with configuration only | Requires an overload taking both a `Joiner` and a configuration operator. | Adds `open(UnaryOperator<Configuration>)`, using the default fail-fast policy. |
| `Joiner.awaitAll()` | Available. | Removed; use `allUntil(_ -> false)` if you need to wait for every subtask and receive the list of handles. |

Therefore, do not copy Java 26 examples using `FailedException`, `onTimeout()`, or `Joiner.awaitAll()` into a Java 27 project. Those names and contracts no longer match the Java 27 API. [Java 26 `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) · [Java 27 `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) · [Java 27 `Joiner`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html).

## 3. Hands-On: Loading Profile and Orders in Parallel

Suppose an overview page needs two independent data sources:

- `ProfileService` loads the customer profile.
- `OrderService` loads the list of recent orders.

If called sequentially, the wait time is close to the sum of the two calls. With structured concurrency, the two subtasks execute concurrently; completion time is typically close to the slower call plus coordination overhead.

### Source Code

The following example uses the Java 27 API: `open(UnaryOperator<Configuration>)`, `withName`, `withTimeout`, `fork`, `join`, and `Subtask.get()`.

```java
import java.time.Duration;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Subtask;

record UserProfile(String displayName) {}
record Order(String id, long total) {}
record Dashboard(UserProfile profile, List<Order> orders) {}

interface ProfileService {
    UserProfile fetch(String userId) throws Exception;
}

interface OrderService {
    List<Order> fetchRecent(String userId) throws Exception;
}

final class DashboardService {
    private final ProfileService profiles;
    private final OrderService orders;

    DashboardService(ProfileService profiles, OrderService orders) {
        this.profiles = profiles;
        this.orders = orders;
    }

    Dashboard load(String userId)
            throws InterruptedException, ExecutionException {

        try (var scope = StructuredTaskScope.open(config ->
                config.withName("dashboard-" + userId)
                      .withTimeout(Duration.ofSeconds(3)))) {

            Subtask<UserProfile> profileTask =
                    scope.fork(() -> profiles.fetch(userId));

            Subtask<List<Order>> orderTask =
                    scope.fork(() -> orders.fetchRecent(userId));

            // Default policy: wait for all to succeed or cancel on failure.
            scope.join();

            // Read results only after join has completed successfully.
            return new Dashboard(profileTask.get(), orderTask.get());
        }
    }
}
```

In this example, the scope uses the default policy `awaitAllSuccessfulOrThrow()`:

- If both subtasks succeed, `join()` returns `null`; the owner retrieves each result using `get()` and assembles `Dashboard`.
- If one subtask fails, the scope is cancelled and the remaining subtask is interrupted. `join()` throws `ExecutionException` with the failed subtask's exception as its cause.
- If the three-second timeout expires before or while `join()` is waiting, the scope is cancelled and `join()` throws `ExecutionException` with `StructuredTaskScope.CancelledByTimeoutException` as its cause.
- If the owner thread is interrupted while in `join()`, `join()` throws `InterruptedException`. `try-with-resources` still closes the scope and waits for the subtasks to finish.

### Error Handling at the Call Site

`ExecutionException` is a checked exception. Inspect `getCause()` to distinguish business errors, I/O errors, and timeouts:

```java
try {
    Dashboard dashboard = dashboardService.load(userId);
    render(dashboard);
} catch (ExecutionException failure) {
    Throwable cause = failure.getCause();

    if (cause instanceof StructuredTaskScope.CancelledByTimeoutException) {
        showTemporaryMessage("Loading data timed out");
    } else if (cause instanceof java.io.IOException ioFailure) {
        log.warn("Failed to load data from service", ioFailure);
        showTemporaryMessage("Data service is temporarily unavailable");
    } else {
        throw new IllegalStateException("Cannot build dashboard", cause);
    }
} catch (InterruptedException interrupted) {
    // Propagate interruption handling to the higher calling layer.
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Dashboard loading task interrupted", interrupted);
}
```

In a real application, you can let the service-layer method declare `InterruptedException` and let the caller decide how to terminate the request. If you catch it without rethrowing, restore the interrupt status via `Thread.currentThread().interrupt()` so upper layers can still observe the cancellation signal.

## 4. Choosing a `Joiner` Based on the Desired Outcome

`Joiner` decides when the scope completes, when to cancel still-running subtasks, and what result or exception `join()` returns or throws. Java 27 provides factory methods for common policies.

| Joiner | Return Value of `join()` | When to Use |
|---|---|---|
| `Joiner.allSuccessfulOrThrow()` | `List<T>` containing results of all subtasks in fork order; throws `ExecutionException` if any subtask fails. | Multiple subtasks of the same result type, all required to succeed. |
| `Joiner.anySuccessfulOrThrow()` | Result of one successful subtask; on first result, the scope cancels remaining running subtasks. If all fail, throws `ExecutionException`. | Querying multiple replicas or fallback endpoints when only one successful result is needed. |
| `Joiner.awaitAllSuccessfulOrThrow()` | Returns `null` if all succeed; throws `ExecutionException` on failure. | Subtasks have different result types and the owner needs to hold each `Subtask` to retrieve results. Also the default policy of `open()`. |
| `Joiner.allUntil(predicate)` | Returns `List<Subtask<T>>` in fork order when all subtasks complete or the predicate requests scope cancellation. | Observing partial results, error states, or subtasks that have not finished yet. |

### Example A: Retrieving All Results of the Same Type

When querying multiple search sources and all must succeed, `allSuccessfulOrThrow()` returns the list of results directly without keeping individual `Subtask` handles:

```java
import java.util.List;
import java.util.concurrent.StructuredTaskScope.Joiner;

static List<String> searchEveryIndex(String keyword)
        throws InterruptedException, ExecutionException {

    try (var scope = StructuredTaskScope.open(
            Joiner.<String>allSuccessfulOrThrow())) {

        scope.fork(() -> searchIndexA(keyword));
        scope.fork(() -> searchIndexB(keyword));
        scope.fork(() -> searchIndexC(keyword));

        return scope.join();
    }
}
```

The returned list preserves the order in which `fork` was called, not the order in which subtasks completed. If one subtask fails, the Joiner cancels the scope and does not return an incomplete result list.

### Example B: Getting the First Successful Result

When multiple replicas provide the same data, `anySuccessfulOrThrow()` can be used:

```java
import java.util.concurrent.StructuredTaskScope.Joiner;

static String readFromAnyReplica(String key)
        throws InterruptedException, ExecutionException {

    try (var scope = StructuredTaskScope.open(
            Joiner.<String>anySuccessfulOrThrow())) {

        scope.fork(() -> replicaA.read(key));
        scope.fork(() -> replicaB.read(key));
        scope.fork(() -> replicaC.read(key));

        return scope.join();
    }
}
```

Once one replica returns a successful result, the scope cancels the remaining running replicas. If all fail, `join()` throws `ExecutionException`; the cause is the error from one of the failed subtasks. This policy fits when the result from any replica is business-equivalent.

### Example C: Receiving Partial Results

Java 27 no longer has `Joiner.awaitAll()`. If you need to wait for all subtasks even on failure and then inspect each state, use `allUntil(_ -> false)`:

```java
import java.util.List;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;
import java.util.concurrent.StructuredTaskScope.Subtask;

static List<String> collectSuccessfulResults()
        throws InterruptedException {

    try (var scope = StructuredTaskScope.open(
            Joiner.<String>allUntil(subtask -> false))) {

        scope.fork(() -> fetchSourceA());
        scope.fork(() -> fetchSourceB());
        scope.fork(() -> fetchSourceC());

        List<Subtask<String>> subtasks = scope.join();

        return subtasks.stream()
                .filter(subtask -> subtask.state() == Subtask.State.SUCCESS)
                .map(Subtask::get)
                .toList();
    }
}
```

The predicate always returns `false`, so the Joiner never cancels the scope because of a subtask's outcome. The list contains the handles in fork order; after `join()` returns, the owner can check `state()` and call `get()` only on subtasks in state `SUCCESS`. If the scope is cancelled by a timeout or another policy, some handles may be in state `UNAVAILABLE`.

## 5. Timeout and the `Joiner.timeout()` Contract

Timeouts are set via `StructuredTaskScope.Configuration.withTimeout(Duration)`. The timer starts when the scope is opened, so time spent during the forking phase counts against the limit. When the timeout expires, the scope is cancelled and threads running unfinished subtasks are interrupted.

With built-in Joiners such as `allSuccessfulOrThrow()`, `anySuccessfulOrThrow()`, and `awaitAllSuccessfulOrThrow()`, a timeout causes `join()` to throw `ExecutionException` with `CancelledByTimeoutException` as its cause. Do not catch `TimeoutException` as under the Java 26 contract.

If you implement your own `Joiner`, Java 27 requires defining `timeout()` to produce a result or exception for the timeout case. This method replaces Java 26's `onTimeout()`. If `timeout()` throws an exception, it is thrown as type `R_X` and carries `CancelledByTimeoutException` as its cause. A specialized Joiner can return partial results instead of throwing a timeout error.

Example configuring a named scope with a deadline:

```java
try (var scope = StructuredTaskScope.open(config ->
        config.withName("catalog-search")
              .withTimeout(Duration.ofSeconds(2)))) {

    scope.fork(() -> searchCatalogA());
    scope.fork(() -> searchCatalogB());

    scope.join();
}
```

`open(UnaryOperator<Configuration>)` is an overload added in Java 27. It uses the default `awaitAllSuccessfulOrThrow()` policy, so when a subtask fails or times out, `join()` throws `ExecutionException`. With Java 26, configuring a timeout required passing both a Joiner and a configuration operator to the two-argument overload.

## 6. Exception Type of `join()` and Custom Joiners

Java 27 captures the exception type in the third generic parameter `R_X`. `join()` declares `throws R_X, InterruptedException`. Built-in Joiners typically choose `ExecutionException`; overloads taking `Function<Throwable, R_X>` let the application select a suitable exception type.

For example, translating a failure from one of the subtasks into `IOException`:

```java
import java.io.IOException;
import java.util.List;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

static List<String> loadAll()
        throws InterruptedException, IOException {

    try (var scope = StructuredTaskScope.open(
            Joiner.<String, IOException>allSuccessfulOrThrow(
                    cause -> new IOException("Failed to load complete data", cause)))) {

        scope.fork(() -> loadFromA());
        scope.fork(() -> loadFromB());

        // join() can throw IOException as declared by the Joiner.
        return scope.join();
    }
}
```

The `Function` receives the failure cause of the first failing subtask and must return a non-null exception. The exception produced by the function is thrown directly by `join()` as type `R_X`. On timeout, the function can also receive `CancelledByTimeoutException` if the scope is configured with a deadline. Preserve the original cause when creating the new exception so diagnostic information is not lost.

When implementing a custom `Joiner`, follow these rules:

- Create a new Joiner instance per scope; do not share a single instance across multiple scopes.
- Implement `onFork(Subtask)` and `onComplete(Subtask)` when you need to track subtasks or decide to cancel the scope.
- `onComplete` may be called concurrently by multiple threads; any shared state inside the Joiner must be thread-safe.
- `result()` produces the result for normal completion; `timeout()` produces the result for the timeout case.
- Keep the Joiner general-purpose, focused on completion policy and result aggregation; keep business logic in the code calling `join()`.

## 7. Task Cancellation and Proper Interrupt Handling

Structured concurrency preserves its lifetime guarantees only when subtasks respond to interrupts. When a scope is cancelled, unfinished threads are interrupted, not forcibly terminated immediately. `close()` waits for all child threads to terminate; if a subtask ignores interrupts or gets stuck in a non-interruptible API, `close()` can block indefinitely.

Example of a task that respects interrupts:

```java
static SearchResult searchWithPolling() throws InterruptedException {
    while (true) {
        SearchResult result = tryNextBatch();
        if (result.isComplete()) {
            return result;
        }

        // sleep is interruptible; on scope cancellation, InterruptedException exits.
        Thread.sleep(50);
    }
}
```

When using networking or I/O libraries, configure timeouts on the client itself and use APIs that can be closed or interrupted. Do not swallow `InterruptedException`:

```java
try {
    doBlockingWork();
} catch (InterruptedException interrupted) {
    // Preserve the thread's cancellation contract and terminate the subtask.
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Subtask cancelled", interrupted);
}
```

If a subtask catches `InterruptedException` and continues running, the scope may fail to close on time. Allow the exception to propagate when the signature permits, or restore the interrupt status and exit the work.

`close()` always waits for child threads to terminate, even when `join()` has thrown an exception. If the owner is interrupted while `close()` is waiting, close continues waiting until child threads finish and then restores the interrupt status. This preserves the lifetime boundary: code after the scope never executes while the scope's subtasks are still active.

## 8. Scope Ownership, Results, and Scoped Values

A scope belongs to the thread that called `open()`:

- Only the owner may call `fork`, `join`, and `close`.
- Do not pass the scope to another thread for that thread to fork or join.
- Only read `Subtask.get()` after the owner has joined and the subtask is in state `SUCCESS`.
- Only read `Subtask.exception()` after the owner has joined and the subtask is in state `FAILED`.
- If the scope was cancelled before a subtask ran or finished, the handle may be in state `UNAVAILABLE`; do not call `get()` or `exception()` on that handle.

The scope captures the owner's `ScopedValue` bindings when opened. Child threads created by `fork()` inherit those bindings. When using Scoped Values, open the scope within the proper binding scope and share only immutable objects or objects with appropriate synchronization.

Scopes can be nested: a subtask can create its own scope and fork lower-level subtasks. Nesting forms a tree of work; when the parent scope closes, child scopes must close in structural order. If an outer scope closes before a nested scope has closed, or bindings are altered out of scope, the API may throw `StructureViolationException` after cleanup.

## 9. Compiling and Running Preview on JDK 27

`StructuredTaskScope` and its nested APIs are preview APIs in Java 27. The API resides in module `java.base`, so `--add-modules` is not required. You must use JDK 27 and enable preview at both compile time and runtime:

```bash
# Using JDK 27 javac
javac --release 27 --enable-preview -d out src/DashboardExample.java

# Running with JDK 27 java
java --enable-preview -cp out DashboardExample
```

Class files using preview features are tied to the release they were compiled for. Do not take Java 27 preview class files and run them on JDK 28, even though JDK 28's final API is compatible; recompile using the target JDK. JDK 28 Early Access has integrated JEP 543 as an official API unchanged from Java 27, so when using a JDK 28 build that includes this change, omit `--enable-preview` and recompile. Wait for JDK 28 GA and verify your specific distribution before moving to production. [JEP 543 — OpenJDK integration](https://mail.openjdk.org/pipermail/core-libs-dev/2026-September/153000.html) · [JDK Release Schedule](https://ops.java/releases/?lang=en).

## 10. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Cannot find `StructuredTaskScope` or `Joiner` | Compiler or `--release` is lower than Java 27. | Use JDK 27 and `--release 27`. |
| Compiler reports preview disabled | Preview is not enabled. | Add `--enable-preview` when compiling and running on the same JDK 27. |
| Cannot compile `catch (StructuredTaskScope.FailedException e)` | Java 27 uses `ExecutionException` for built-in Joiners; a Joiner's exception type is represented by `R_X`. | Catch `ExecutionException` or the `R_X` type declared by your custom Joiner. |
| Cannot compile `onTimeout()` | Java 27 uses `Joiner.timeout()`. | Switch to the `timeout()` contract and handle `CancelledByTimeoutException` as the cause when timeout throws. |
| Cannot find `Joiner.awaitAll()` | This factory was removed from the Java 27 API. | Use `Joiner.allUntil(_ -> false)` to obtain the list of subtasks after all complete. |
| `Subtask.get()` throws `IllegalStateException` | Called before `join()`, called from a non-owner thread, or the subtask did not succeed. | Call `get()` after joining and check `state() == SUCCESS`. |
| `close()` waits for a very long time | Subtask does not respond to interrupts or is blocked on a non-interruptible operation. | Use interruptible APIs, I/O timeouts, and exit work upon receiving an interrupt. |
| Scope throws `IllegalStateException` on close | The owner forked subtasks but never called `join()`. | Always join before leaving the scope; keep using try-with-resources to guarantee closing. |
| `StructureViolationException` | Nested scope or `ScopedValue` binding closed out of order/scope. | Maintain scope and binding structure in matching open/close order. |
| Timeout does not return partial data | Built-in Joiners require all to succeed and throw on timeout. | Use `allUntil` or a custom Joiner whose `timeout()` returns partial results if business logic allows. |

## 11. Practice Exercises

1. Write `loadDashboard(userId)` with two subtasks returning different types; use `open(config -> config.withTimeout(...))`, `join()`, and `Subtask.get()`.
2. Replace the default Joiner with `allSuccessfulOrThrow()` for three search sources returning `String`; verify the returned list follows fork order.
3. Create two replicas and use `anySuccessfulOrThrow()`; make one replica succeed faster and verify the other replica is interrupted.
4. Use `allUntil(_ -> false)` to wait for all subtasks and return only results in state `SUCCESS`; handle `FAILED` without calling `get()`.
5. Configure a timeout shorter than the processing time; catch `ExecutionException` and distinguish `CancelledByTimeoutException` from I/O errors.
6. Have one subtask throw an exception; verify the scope cancels the remaining subtasks and `close()` finishes only after they have stopped.
7. Write a Joiner where `R_X` is a custom business exception; check that the `join()` signature forces callers to handle that exact exception.

## 12. Pre-Production Checklist

- [ ] Target JDK and preview status for that exact release confirmed.
- [ ] Using the Java 27 API with the three type parameters `T`, `R`, `R_X`.
- [ ] Appropriate Joiner selected for requirements: all succeed, first success, or partial results.
- [ ] `join()` called before reading `Subtask.get()` or `Subtask.exception()`.
- [ ] `ExecutionException`, timeout cause, and `InterruptedException` handled.
- [ ] Appropriate timeouts configured on both the scope and individual I/O clients inside subtasks.
- [ ] Subtasks confirmed to respond to interrupts and not block scope closing indefinitely.
- [ ] Verified that only the owner manipulates the scope and nested scopes close in proper order.
- [ ] If using `ScopedValue`, scope opened within the proper binding and data shared safely.
- [ ] Compiled and run with `--enable-preview` on JDK 27; recompiled when moving to JDK 28.

## Official References

- [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533)
- [Java SE 27 — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [Java SE 27 — `StructuredTaskScope.Joiner`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html)
- [Java SE 27 — `StructuredTaskScope.Subtask`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html)
- [Java SE 27 — Structured Concurrency, Core Libraries](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html)
- [Java SE 27 — Preview API List](https://docs.oracle.com/en/java/javase/27/docs/api/preview-list.html)
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [Java SE 26 — `StructuredTaskScope` (Sixth Preview)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [Java SE 26 — `StructuredTaskScope.Joiner`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html)
- [JEP 543: Structured Concurrency (JDK 28)](https://openjdk.org/jeps/543)
- [JDK Releases and Support Timeline](https://ops.java/releases/?lang=en)

*Content updated: 27-11-2026. On released JDK 27, Structured Concurrency remains the seventh preview. JDK 28 Early Access has integrated the official version compatible with the Java 27 API; drop the preview flag only when recompiling with a JDK 28 build containing JEP 543.*
