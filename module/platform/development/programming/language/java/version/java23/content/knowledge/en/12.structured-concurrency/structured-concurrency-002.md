# Structured Concurrency

## Practicing with the Java 27 Preview API

**Structured Concurrency is still a preview API in Java 27**, its seventh preview under [JEP 533](https://openjdk.org/jeps/533). This API is not yet a finalized feature of Java SE. The practice below uses the exact API signatures in Java SE 27: `StructuredTaskScope<T, R, R_X extends Throwable>`, the `open(...)` factories, `Joiner`, `Subtask`, and `Configuration`. It does not use the old signatures from the Java 23 preview.

**Roadmap update as of 29-11-2026:** JDK 27 is the latest GA release and still requires enabling preview for Structured Concurrency. [JEP 543](https://openjdk.org/jeps/543) makes this feature a stable API in JDK 28. However, JDK 28 is currently only in Early Access; the GA release is scheduled for March 2027. Therefore, the practice section below is locked to the Java 27 preview as requested; once JDK 28 reaches GA, switch to the finalized API and drop the preview flags according to that release's documentation.

Structured concurrency groups related subtasks into a single scope. The parent task opens the scope, forks the subtasks, joins to receive the result, and closes the scope. The lifetime of the subtasks is bounded within the scope's `try` block; when the scope closes, still-running tasks are cancelled and the parent thread waits for them to finish. This organization is especially useful when a request needs to call multiple independent services and then aggregate the results, or when you want to stop remaining tasks as soon as a suitable result is available.

### APIs Used in Java 27

In Java SE 27, `StructuredTaskScope` is a sealed interface with three type parameters:

```java
public sealed interface StructuredTaskScope<T, R, R_X extends Throwable>
        extends AutoCloseable
```

- `T`: the result type of each subtask.
- `R`: the result type returned by `join()`, depending on the chosen `Joiner`.
- `R_X`: the exception type that `join()` may throw.

Main operations:

| API | Role |
|---|---|
| `StructuredTaskScope.open(...)` | Creates and opens a scope with the desired policy and configuration. |
| `scope.fork(Callable)` | Runs a subtask that returns a result; returns `Subtask<U>`. |
| `scope.fork(Runnable)` | Runs a subtask that does not need a result. |
| `scope.join()` | Waits for subtasks according to the `Joiner` policy, then returns a result or throws an exception. |
| `subtask.get()` | Retrieves the result of a succeeded subtask, only after the scope owner has joined. |
| `subtask.exception()` | Retrieves the exception of a failed subtask, after joining. |
| `scope.close()` | Cancels still-running subtasks and waits for them to finish. Usually called automatically by try-with-resources. |

`fork`, `join`, and `close` may only be called from the thread that opened the scope (the scope owner). You must not fork additional tasks after joining. If tasks were forked and execution leaves the `try` block before `join` is called, `close()` still closes the scope but then throws `IllegalStateException` to report improper scope usage.

When calling the default `open()`, each subtask runs in an unnamed virtual thread. `join()` waits for all subtasks to succeed; if one subtask fails, the scope is cancelled and `join()` throws `ExecutionException`. With the default `open()`, the corresponding scope type is `StructuredTaskScope<T, Void, ExecutionException>`.

### Choosing a Policy with `Joiner`

`Joiner` determines when the scope completes, when remaining subtasks should be cancelled, and what value `join()` returns. Java 27 provides commonly used policies:

| Joiner | Result of `join()` | Behavior on error or completion |
|---|---|---|
| `awaitAllSuccessfulOrThrow()` | `null` | Waits for all to succeed; cancels the scope and throws an exception if any subtask fails. Suitable when subtasks return different types and you need to keep the `Subtask` handles to retrieve results. |
| `allSuccessfulOrThrow()` | `List<T>` | Returns a list of results in fork order when all succeed; cancels the scope if one subtask fails. Use when subtasks have the same result type. |
| `anySuccessfulOrThrow()` | `T` | Returns the result of the first succeeding subtask; cancels the remaining subtasks. Throws an exception if all fail. |
| `allUntil(predicate)` | `List<Subtask<T>>` | Returns subtask handles when all complete or the predicate requests cancelling the scope. Subtasks without a result yet may be in the `UNAVAILABLE` state. |

Example of opening a scope to get the first result from multiple service replicas:

```java
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

static String queryFirstAvailable(List<Callable<String>> replicas)
        throws InterruptedException, ExecutionException {
    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<String>anySuccessfulOrThrow())) {
        replicas.forEach(scope::fork);
        return scope.join();
    }
}
```

When one replica returns a successful result, `join()` returns that result and the policy cancels the remaining subtasks. The result comes from the subtask that completes successfully first, not necessarily the replica at the head of the list. If every replica fails, `join()` throws `ExecutionException` with one subtask's error as the cause.

### Practice: Aggregating a Dashboard from Two Services

A dashboard page needs a user profile and the number of open orders. The two queries are independent, so they can run concurrently. They return two different data types; use the default `awaitAllSuccessfulOrThrow()` of `open(configOperator)` to keep both `Subtask` handles and read their results after `join()`.

The complete example below also names the scope for observability and bounds processing time with a two-second timeout:

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Subtask;

record UserProfile(String id, String displayName) { }
record OrderSummary(int openOrders) { }
record Dashboard(UserProfile profile, OrderSummary orders) { }

public class DashboardPractice {

    static UserProfile fetchProfile(String userId) throws InterruptedException {
        // Replace with a call to the profile service in a real application.
        Thread.sleep(300);
        return new UserProfile(userId, "Linh");
    }

    static OrderSummary fetchOrderSummary(String userId) throws InterruptedException {
        // Replace with a call to the order service in a real application.
        Thread.sleep(500);
        return new OrderSummary(3);
    }

    static Dashboard loadDashboard(String userId)
            throws InterruptedException, ExecutionException {

        try (var scope = StructuredTaskScope.<Object>open(
                config -> config
                    .withName("dashboard-" + userId)
                    .withTimeout(Duration.ofSeconds(2)))) {

            Subtask<UserProfile> profileTask =
                scope.fork(() -> fetchProfile(userId));

            Subtask<OrderSummary> ordersTask =
                scope.fork(() -> fetchOrderSummary(userId));

            // Wait for both subtasks to succeed; a failure in one cancels the other.
            scope.join();

            // Only read results after join and when both subtasks have succeeded.
            return new Dashboard(profileTask.get(), ordersTask.get());
        }
    }

    public static void main(String[] args) {
        try {
            System.out.println(loadDashboard("user-42"));
        } catch (InterruptedException e) {
            // Preserve the interrupt status for upper call layers to handle.
            Thread.currentThread().interrupt();
            System.err.println("Dashboard request was interrupted");
        } catch (ExecutionException e) {
            if (e.getCause() instanceof StructuredTaskScope.CancelledByTimeoutException) {
                System.err.println("Timed out loading dashboard");
            } else {
                System.err.println("A subtask failed: " + e.getCause());
            }
        }
    }
}
```

Output when both calls complete within the timeout:

```text
Dashboard[profile=UserProfile[id=user-42, displayName=Linh], orders=OrderSummary[openOrders=3]]
```

In this example, `StructuredTaskScope.<Object>open(...)` allows the scope to fork subtasks with different result types. The type `Object` is only a common bound for subtask results; the individual variables `profileTask` and `ordersTask` still retain their specific types `UserProfile` and `OrderSummary`. The default `join()` returns `null` if both succeed, so the program retrieves data via `Subtask.get()` after joining.

`open(UnaryOperator<Configuration>)` is an overload introduced in Java 27. `withName(...)` names the scope for monitoring; `withTimeout(...)` sets a deadline starting from when the scope is opened. If the timeout expires before or while `join()` is waiting, the scope is cancelled and `join()` throws `ExecutionException` with `StructuredTaskScope.CancelledByTimeoutException` as its cause.

### Practicing the `allSuccessfulOrThrow()` Policy

If multiple tasks return the same type, you can let `Joiner` collect the results instead of keeping each `Subtask` handle:

```java
import java.util.Collection;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

static <T> List<T> invokeAll(Collection<Callable<T>> tasks)
        throws InterruptedException, ExecutionException {
    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<T>allSuccessfulOrThrow())) {
        tasks.forEach(scope::fork);
        return scope.join();
    }
}
```

The result list preserves the order of `fork` calls, not the order in which subtasks complete. If any subtask fails, the scope cancels the remaining subtasks and `join()` throws `ExecutionException`.

### Scope Configuration and Observability

Java 27 provides `StructuredTaskScope.Configuration` with three options:

- `withName(String)`: names the scope to aid monitoring and thread dump analysis.
- `withTimeout(Duration)`: sets a deadline for the scope; expiring triggers cancellation.
- `withThreadFactory(ThreadFactory)`: chooses how threads are created for subtasks. The default is unnamed virtual threads; you can provide a factory that creates named virtual threads.

Example of naming virtual threads:

```java
var factory = Thread.ofVirtual().name("dashboard-task-", 0).factory();

try (var scope = StructuredTaskScope.<Object>open(
        config -> config
            .withName("dashboard")
            .withThreadFactory(factory))) {
    // fork, join, and process results as in the previous example
}
```

The scope name and thread names help identify work groups when inspecting thread dumps with `jcmd`. A subtask can also open its own scope, forming a nested scope tree; when the parent scope closes, all child scopes must complete in structured order.

### Error Handling, Cancellation, and Interruption

Structured concurrency makes errors and cancellation across tasks in the same unit of work easier to manage:

1. With the `awaitAllSuccessfulOrThrow()` or `allSuccessfulOrThrow()` policy, the first failure cancels the scope; incomplete subtasks receive an interrupt.
2. When the owner thread is interrupted while in `join()`, `join()` throws `InterruptedException`. The try-with-resources block then closes the scope, cancelling the remaining subtasks and waiting for them to finish.
3. `close()` always waits for subtask threads to finish, even when `join()` throws an exception. If a subtask ignores interrupts or blocks in an API that does not support interruption, closing the scope may wait for a very long time.
4. Therefore, subtasks must respond to interruption: do not swallow `InterruptedException`; if catching the exception to clean up, restore the interrupt flag with `Thread.currentThread().interrupt()` or propagate the exception upward. For network or I/O calls, configure client timeouts alongside the scope timeout.
5. Do not call `Subtask.get()` before `join()`. Only call `get()` when the subtask state is `SUCCESS`; only call `exception()` when the state is `FAILED`. `UNAVAILABLE` means the subtask does not yet have a result or was cancelled before completing.

If you implement `Joiner` yourself, remember that `onComplete(Subtask)` may be called concurrently from multiple threads. Custom Joiners must be thread-safe and should be instantiated fresh per scope; do not share a mutable Joiner across multiple scopes. The Joiner's `timeout()` method is invoked when the scope has a timeout configured and the timeout occurs during join.

### API Differences to Remember When Migrating from Java 23 Documentation

Structured Concurrency went through multiple preview rounds and the API changed significantly. Java 23 used JEP 480 (third preview); starting in Java 25, JEP 505 introduced the design based on `Joiner` and `open(...)` factories. Java 27 continued updating the API, so do not take old examples and only swap the compiler flags.

| Aspect | Old preview API in Java 23 documentation | Java 27 preview API |
|---|---|---|
| Creating a scope | Subclasses such as `ShutdownOnFailure` or `ShutdownOnSuccess` | Call `StructuredTaskScope.open(...)` and choose a `Joiner` |
| Failure policy | Methods such as `throwIfFailed(...)` | Policy defined by `Joiner`; read outcomes via `join()` |
| Scope type | Old class/API signature | `StructuredTaskScope<T, R, R_X extends Throwable>` |
| Configuration | Old preview configuration style | `Configuration` with `withName`, `withTimeout`, `withThreadFactory` |
| Timeout | Do not use old timeout signatures | `open(configOperator)` and `CancelledByTimeoutException` in Java 27 |

In code targeting JDK 27, do not use `new StructuredTaskScope.ShutdownOnFailure()`, `ShutdownOnSuccess`, or `throwIfFailed(...)`. Check the Javadoc for your exact target JDK because preview releases can change signatures, policies, and exceptions between versions.

### Preview History

| JDK | JEP | Status |
|---|---|---|
| Java 21 | [JEP 453](https://openjdk.org/jeps/453) | First preview. |
| Java 22 | [JEP 462](https://openjdk.org/jeps/462) | Second preview. |
| Java 23 | [JEP 480](https://openjdk.org/jeps/480) | Third preview. |
| Java 24 | [JEP 499](https://openjdk.org/jeps/499) | Fourth preview. |
| Java 25 | [JEP 505](https://openjdk.org/jeps/505) | Fifth preview; API redesigned around the `Joiner` model. |
| Java 26 | [JEP 525](https://openjdk.org/jeps/525) | Sixth preview. |
| Java 27 | [JEP 533](https://openjdk.org/jeps/533) | Seventh preview; current API is still not finalized. |
| Java 28 (Early Access) | [JEP 543](https://openjdk.org/jeps/543) | Finalizes Structured Concurrency as a stable API. As of 29-11-2026, JDK 28 has not yet reached GA. |

### Compiling and Running on JDK 27

Structured Concurrency in Java 27 is a preview API, so preview must be enabled at both compile time and runtime. Use `javac` and `java` from the same JDK 27 installation:

```bash
javac --enable-preview --release 27 -d out DashboardPractice.java
java --enable-preview -cp out DashboardPractice
```

Do not enable preview for a different JDK and expect to run Java 27 preview code. Preview features are only guaranteed within the exact JDK version that defines them; code may need modifications when upgrading the JDK or when the API becomes a finalized feature.

### Self-Practice Exercises

1. Replace the two mock methods `fetchProfile` and `fetchOrderSummary` with two independent service calls; keep different result types.
2. Lower the timeout to 100 milliseconds to observe `CancelledByTimeoutException` in the cause of `ExecutionException`.
3. Make one subtask throw `IOException`; observe the scope cancelling the remaining subtask and handle the cause via `ExecutionException.getCause()`.
4. Create three search tasks that all return `String`, and use `Joiner.anySuccessfulOrThrow()` to obtain the first successful result.
5. Test a subtask being interrupted during `Thread.sleep`; confirm that the scope closes after all child threads have finished.

### When Should You Apply It?

- Use Structured Concurrency when a business operation splits into multiple subtasks with coupled lifetimes, such as calling multiple services to build a single response.
- Use `Joiner` to clearly express the policy: need all results, need only the first successful result, or stop when a condition is met.
- Use the default virtual threads for I/O-blocking subtasks; there is no need to manually create a thread pool just to run small concurrent calls.
- Maintain timeouts on both the scope and network clients; a scope timeout requires subtasks to respond to interrupts so the scope can close promptly.
- With JDK 27, the API is still in its seventh preview; use it only when the project accepts locking the JDK version and updating code for preview changes. JEP 543 has finalized the feature for JDK 28, but as of 29-11-2026 JDK 28 is still Early Access. For libraries or applications requiring long-term compatibility, prefer stable concurrency APIs on the GA JDK supported by the project; migrate to Structured Concurrency after JDK 28 GA and re-verify the final API.

### Official References

- [Structured Concurrency — Java SE 27 Core Libraries Guide](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html)
- [StructuredTaskScope — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [StructuredTaskScope.Joiner — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html)
- [StructuredTaskScope.Subtask — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html)
- [StructuredTaskScope.Configuration — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Configuration.html)
- [Preview Features — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html)
- [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533)
- [JEP 543: Structured Concurrency](https://openjdk.org/jeps/543)
- [JEP 525: Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525)
- [JEP 505: Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505)
- [JEP 480: Structured Concurrency (Third Preview)](https://openjdk.org/jeps/480)
