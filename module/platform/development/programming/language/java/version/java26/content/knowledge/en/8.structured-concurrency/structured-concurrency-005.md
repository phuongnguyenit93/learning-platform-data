# Forking Tasks, Joining, and Reading Results by Policy

> **Updated as of: 27-11-2026.** Structured Concurrency in JDK 27 is in its **Seventh Preview**, under JEP 533. The current API is `java.util.concurrent.StructuredTaskScope` together with `Joiner`. This is not yet a stable Java SE API. This hands-on lesson follows the exact JDK 27 contract, especially how `join()` returns results or throws exceptions according to the chosen policy.

## 1. Practice Objectives

An application request may need to fetch a user profile, an order list, and a payment limit from three independent services. If called sequentially, the wait time is close to the sum of the three calls. If you manually create disconnected threads or Futures, the application must manage errors, task cancellation, and ensure child tasks do not outlive the parent request.

Structured Concurrency groups related subtasks into a **scope**. The thread owning the scope opens the scope, forks child tasks, joins to obtain an outcome under a policy, reads results, and closes the scope. The scope controls the lifetime of child threads and links task cancellation to errors or completion conditions.

After this lesson, you will be able to:

- Fork multiple tasks using `StructuredTaskScope.fork(...)`.
- Join tasks as a single unit of work.
- Choose policies to require all tasks to succeed, take the first successful result, or collect the state of every subtask.
- Read results via `Subtask.get()` and errors via `Subtask.exception()` at the right time.
- Map errors to custom exceptions and configure timeouts.
- Handle cancellation, interruption, and scope lifetime constraints.
- Compile and run the JDK 27 Preview API properly.

## 2. API Status and JDK 27 Contract

JDK 27 continues Structured Concurrency as a preview feature under **JEP 533 — Structured Concurrency (Seventh Preview)**. The API resides in module `java.base`, package `java.util.concurrent`; no incubator module is needed. However, preview must be enabled at both compile time and runtime.

Virtual threads have been a stable feature since Java 21. `StructuredTaskScope` remains in preview. Do not assume the scope management API is also stable merely because the threads created by default are virtual threads.

Core contract:

```java
StructuredTaskScope<T, R, R_X extends Throwable>
StructuredTaskScope.Joiner<T, R, R_X extends Throwable>
```

The three type parameters of the scope:

| Parameter | Meaning |
|---|---|
| `T` | The result type of each forked subtask. |
| `R` | The result type returned by `join()`. |
| `R_X` | The exception type that `join()` may throw according to the policy. |

A key point of JDK 27 is that the exception type from `join()` becomes part of the type contract. With built-in policies, `join()` throws checked `ExecutionException` when a subtask fails; with a custom Joiner, `R_X` can be an exception type chosen by the application.

Main methods:

| API | Role |
|---|---|
| `StructuredTaskScope.open()` | Opens a scope with the default policy: wait for all to succeed, cancel when a subtask fails. |
| `StructuredTaskScope.open(Joiner)` | Opens a scope with a specific policy. |
| `StructuredTaskScope.open(UnaryOperator<Configuration>)` | Opens a scope with the default policy and configuration such as timeout, name, or ThreadFactory. |
| `scope.fork(Callable)` | Starts a subtask returning a result and returns a `Subtask` handle. |
| `scope.fork(Runnable)` | Starts a subtask with no return value. |
| `scope.join()` | Waits and returns the outcome according to the policy. |
| `scope.isCancelled()` | Checks whether the scope has been or is being cancelled. |
| `scope.close()` | Cancels still-running subtasks, interrupts threads, and waits for them to terminate. |

If no custom ThreadFactory is configured, each fork creates a virtual thread for the subtask.

## 3. Scope Lifecycle

A scope has one owner thread — the thread that called `open()`. Only the owner may call `fork()`, `join()`, and `close()`. Subtasks execute concurrently on their own threads, usually virtual threads.

```mermaid
flowchart TD
    A["Owner opens scope"] --> B["fork subtask A"]
    B --> C["fork subtask B"]
    C --> D["fork more subtasks if needed"]
    D --> E["Owner calls join"]
    E --> F{"Policy receives outcome"}
    F -->|All succeed| G["Read results"]
    F -->|Failure / cancellation condition| H["Cancel scope, interrupt running tasks"]
    H --> I["Handle exception or result per policy"]
    G --> J["Close scope"]
    I --> J
    J --> K["Wait for all child threads to terminate"]
```

Use `try-with-resources` so the scope is always closed:

```java
try (var scope = StructuredTaskScope.open()) {
    // fork tasks
    scope.join();
    // read results
}
```

Lifecycle rules to remember:

- Must fork before calling `join()`; no additional forks are allowed after joining.
- `join()` is called only once to receive the outcome, unless the previous call threw `InterruptedException`.
- After forking, the owner must call `join()` to obtain the outcome before normal scope closure.
- If the `try` block exits after forking without calling `join()`, `close()` cancels the scope, waits for child threads to finish, and then throws `IllegalStateException`.
- Nested scopes must be closed in structural order; a parent scope should not exit before its child scope.
- `ScopedValue` bindings at the time the scope is opened are captured and inherited by child threads. The current bindings at fork time must match those present when the scope was opened.

## 4. Exercise 1 — Forking Tasks of Different Types and Reading Results After Join

This is the common case: a request needs two independent services, each returning a different data type. Use the default `open()` to fork the tasks, join, and then read results from each handle.

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

record User(String id, String name) {}
record OrderSummary(int orderCount, long totalCents) {}
record Dashboard(User user, OrderSummary orders) {}

class DashboardException extends RuntimeException {
    DashboardException(Throwable cause) {
        super("Cannot load dashboard", cause);
    }
}

public class DashboardService {
    static User fetchUser(String id) throws InterruptedException {
        // Represents a profile service call.
        Thread.sleep(150);
        return new User(id, "An");
    }

    static OrderSummary fetchOrders(String id)
            throws InterruptedException {
        // Represents an order service call.
        Thread.sleep(220);
        return new OrderSummary(4, 125_000);
    }

    static Dashboard loadDashboard(String userId)
            throws InterruptedException {
        try (var scope = StructuredTaskScope.open()) {
            var userTask = scope.fork(() -> fetchUser(userId));
            var ordersTask = scope.fork(() -> fetchOrders(userId));

            // Default: wait for both to succeed; first failure cancels sibling.
            scope.join();

            // Read Subtask only after join and when subtask succeeded.
            return new Dashboard(userTask.get(), ordersTask.get());
        } catch (ExecutionException e) {
            throw new DashboardException(e.getCause());
        }
    }
}
```

In this example:

1. `fork()` starts two subtasks concurrently.
2. The owner calls `join()`; the owner does not retrieve results by waiting on individual Futures manually.
3. If both succeed, the default `join()` returns `null`; specific results are retrieved via each `Subtask.get()`.
4. If one subtask fails, the scope is cancelled, the unfinished subtask is interrupted, and `join()` throws `ExecutionException`.
5. `ExecutionException.getCause()` holds the original error from the failed subtask.

Do not call `get()` before `join()`. `Subtask.get()` throws `IllegalStateException` if the subtask is not finished, failed, or is called at the wrong time. For a failed subtask, use `exception()` after join and only when the state is `FAILED`.

## 5. Choosing a Policy for `join()`

`Joiner` defines when the scope should stop waiting, whether to cancel other subtasks, and what outcome type `join()` returns. Choose the policy according to business requirements, since the same group of subtasks may need different ways of reading results.

| Policy | When `join()` Completes | Result | On Failure |
|---|---|---|---|
| Default `open()` | All succeed or one subtask fails. | `null` when all succeed. | Cancels scope, throws `ExecutionException`. |
| `allSuccessfulOrThrow()` | All succeed or one subtask fails. | List of results in fork order. | Cancels scope, throws `ExecutionException`. |
| `awaitAllSuccessfulOrThrow()` | All succeed or one subtask fails. | `null` when all succeed. | Cancels scope, throws `ExecutionException`. |
| `anySuccessfulOrThrow()` | First subtask succeeds or all fail. | Result of one successful subtask. | If all fail, throws `ExecutionException`. |
| `allUntil(predicate)` | All complete or predicate requests scope cancellation. | List of `Subtask` handles. | Does not automatically throw subtask errors; owner reads state and exception of each handle. |

### 5.1. All Subtasks of the Same Type — `allSuccessfulOrThrow`

When every subtask returns the same type, you can let the Joiner collect results into a List. The List is returned in **fork order**, not completion order.

```java
import java.util.List;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

static List<String> loadDocuments() throws InterruptedException,
        java.util.concurrent.ExecutionException {

    try (var scope = StructuredTaskScope.open(
            Joiner.<String>allSuccessfulOrThrow())) {

        scope.fork(() -> "document-A");
        scope.fork(() -> "document-B");
        scope.fork(() -> "document-C");

        List<String> documents = scope.join();
        return documents;
    }
}
```

The resulting List has the order `document-A`, `document-B`, `document-C`, provided all three subtasks succeed. If one subtask fails, the scope cancels still-running subtasks and `join()` throws `ExecutionException`.

With this policy, you do not need to keep individual `Subtask` handles if you only need the list of results.

### 5.2. Getting the First Successful Result — `anySuccessfulOrThrow`

When multiple sources provide the same kind of data and only one successful response is needed, use `anySuccessfulOrThrow()`.

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

static String findFromAnyReplica(String key)
        throws InterruptedException, ExecutionException {

    try (var scope = StructuredTaskScope.open(
            Joiner.<String>anySuccessfulOrThrow())) {

        scope.fork(() -> readReplica("replica-A", key));
        scope.fork(() -> readReplica("replica-B", key));
        scope.fork(() -> readReplica("replica-C", key));

        // Result of the first successful subtask.
        return scope.join();
    }
}
```

As soon as one subtask succeeds, the Joiner cancels the scope and interrupts the remaining subtasks. If all subtasks fail, `join()` throws `ExecutionException` with an error from one of the subtasks as its cause.

Do not use this policy if business logic requires all results or requires a specific quorum confirmation. "First successful result" is different from "majority consensus."

### 5.3. Different Result Types — `awaitAllSuccessfulOrThrow`

`awaitAllSuccessfulOrThrow()` fits when subtasks have different return types and the owner needs to hold handles to read each result after join. It returns `null` when all succeed; on error, it cancels the scope and throws `ExecutionException`.

```java
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

try (var scope = StructuredTaskScope.open(
        Joiner.<Object>awaitAllSuccessfulOrThrow())) {

    var user = scope.fork(() -> fetchUser("u-42"));
    var permissions = scope.fork(() -> fetchPermissions("u-42"));
    var preferences = scope.fork(() -> fetchPreferences("u-42"));

    scope.join();

    return new UserContext(
            user.get(),
            permissions.get(),
            preferences.get()
    );
}
```

Parameterless `open()` is the default policy equivalent to `awaitAllSuccessfulOrThrow()`, except it can fork different result types and returns `null` when all succeed. Thus, the example in Section 4 can use `open()` directly without explicitly creating a Joiner.

### 5.4. Collecting Both Results and Errors — `allUntil`

Sometimes you want to wait for every subtask to complete, even when some fail, in order to report each outcome. Use `allUntil(subtask -> false)`: the predicate is always false, so the scope is not short-circuited by the Joiner and `join()` returns the list of handles after all finish.

```java
import java.util.List;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

static void inspectAllSources() throws InterruptedException {
    try (var scope = StructuredTaskScope.open(
            Joiner.<String>allUntil(subtask -> false))) {

        scope.fork(() -> readSource("source-A"));
        scope.fork(() -> readSource("source-B"));
        scope.fork(() -> readSource("source-C"));

        List<StructuredTaskScope.Subtask<String>> subtasks =
                scope.join();

        for (var subtask : subtasks) {
            switch (subtask.state()) {
                case SUCCESS ->
                        System.out.println("Value: " + subtask.get());
                case FAILED ->
                        System.out.println("Failure: " + subtask.exception());
                case UNAVAILABLE ->
                        System.out.println("No outcome available");
            }
        }
    }
}
```

The three states of `Subtask`:

| State | Meaning | Reader API |
|---|---|---|
| `SUCCESS` | Subtask completed successfully. | `get()` |
| `FAILED` | Subtask terminated with an exception or error. | `exception()` |
| `UNAVAILABLE` | No outcome available, forked after the scope was cancelled, or finished after scope cancellation. | Do not call `get()` or `exception()`. |

`allUntil` can also use a predicate to cancel the scope when a specific completion condition occurs. In that case, the returned list may contain `UNAVAILABLE` for subtasks that do not yet have an outcome. Check the state before reading data.

## 6. Mapping Errors to Application Exceptions

In JDK 27, `StructuredTaskScope` and `Joiner` have a third type parameter `R_X`, representing the exception that `join()` may throw. Built-in Joiners provide overloads accepting `Function<Throwable, R_X>` to translate subtask failures into custom exceptions.

```java
import java.util.List;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

final class CatalogUnavailableException extends Exception {
    CatalogUnavailableException(Throwable cause) {
        super("One or more catalog tasks failed", cause);
    }
}

static List<String> loadCatalog()
        throws InterruptedException, CatalogUnavailableException {

    try (var scope = StructuredTaskScope.open(
            Joiner.<String, CatalogUnavailableException>
                    allSuccessfulOrThrow(CatalogUnavailableException::new))) {

        scope.fork(() -> loadCategory("books"));
        scope.fork(() -> loadCategory("music"));

        return scope.join();
    }
}
```

In this example, `join()` declares exception type `CatalogUnavailableException` instead of `ExecutionException`. The original subtask exception is preserved as the cause. This is the benefit of the `R_X` type parameter: the compiler can verify the exception the policy will throw.

You can use similar overloads with `anySuccessfulOrThrow(Function)` or `awaitAllSuccessfulOrThrow(Function)`. Do not construct a new exception that discards the cause, because the cause helps trace the actual subtask failure.

## 7. Setting Timeouts and Reading Timeout Errors

You can configure a timeout when opening the scope:

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

static void loadWithinDeadline()
        throws InterruptedException {

    try (var scope = StructuredTaskScope.open(
            config -> config
                    .withName("load-dashboard")
                    .withTimeout(Duration.ofSeconds(2)))) {

        scope.fork(() -> fetchUser("u-42"));
        scope.fork(() -> fetchOrders("u-42"));

        scope.join();

    } catch (ExecutionException e) {
        Throwable cause = e.getCause();

        if (cause instanceof StructuredTaskScope.CancelledByTimeoutException) {
            System.err.println("Scope deadline expired");
        } else {
            System.err.println("Subtask failed: " + cause);
        }
    }
}
```

Key points:

- The timeout starts from when `open(...)` creates the scope, not when the owner calls `join()`.
- If it expires before or while join is waiting, the scope is cancelled and running threads are interrupted.
- With the default policy of `open(UnaryOperator)`, `join()` throws `ExecutionException` whose cause is `CancelledByTimeoutException`.
- With a custom Joiner, how an outcome is produced on timeout depends on the Joiner's `timeout()` method.
- A timeout does not forcibly kill threads. `close()` still waits for all child threads to terminate.

If you need to bound the total duration of a group of operations, set a timeout on the scope. If individual I/O calls have their own timeouts, still configure timeouts on the respective clients so subtasks respond to interruption and deadlines faster.

## 8. Cancellation and Interruption

`StructuredTaskScope` cancellation is a cooperative mechanism. When a scope is cancelled, the JDK prevents forking additional threads and sends an interrupt to threads executing unfinished subtasks. Tasks must respond to interruption to terminate promptly.

Example of a subtask using an interruptible operation:

```java
static String fetchRemoteValue(String key)
        throws InterruptedException {
    // Represents an interruptible waiting operation.
    Thread.sleep(500);
    return "value-" + key;
}
```

If a task catches `InterruptedException` to clean up and then keeps running as if nothing happened, the scope may not finish on time. When you cannot propagate the exception, restore the interrupt status:

```java
try {
    performInterruptibleWork();
} catch (InterruptedException e) {
    cleanup();
    Thread.currentThread().interrupt();
    return;
}
```

`close()` performs three things:

1. Cancels the scope if not already cancelled.
2. Interrupts unfinished subtasks.
3. Waits for all child threads to terminate.

If a task blocks on a non-interruptible API or ignores interrupts, `close()` can wait a very long time, even indefinitely. Therefore, child tasks need I/O timeouts, loops that check interruption, and safe cleanup.

If the owner is interrupted during `join()`, the method throws `InterruptedException` and clears the owner's interrupt status. When the enclosing method wants to propagate interruption to the caller, it can declare `throws InterruptedException` and rethrow. If it catches without propagating, it must explicitly decide how to restore the interrupt status.

## 9. Rules for Reading Results and Ownership

`Subtask` is a handle to a forked task. There are three commonly used methods:

| Method | When to Use |
|---|---|
| `state()` | Check whether `SUCCESS`, `FAILED`, or `UNAVAILABLE`. |
| `get()` | Retrieve the result after join when state is `SUCCESS`. |
| `exception()` | Retrieve the exception/error after join when state is `FAILED`. |

Do not call `get()` to wait for a task to complete; that is the role of `join()`. Do not call `exception()` when the task has not failed. If the task is in state `UNAVAILABLE`, there is no result or exception to read.

The methods `fork()`, `join()`, and `close()` belong to the owner thread. Passing the scope to another thread to fork or join violates ownership and can throw `WrongThreadException`. Processing results after join must follow the `Subtask` API rules, and ordinarily the owner should read results and assemble the outcome directly within the lexical scope.

## 10. JDK 26 vs JDK 27 Preview Differences to Fix When Upgrading

Structured Concurrency has changed its API across preview rounds. Code that compiles on JDK 26 does not necessarily compile on JDK 27.

| Aspect | JDK 26 — JEP 525, 6th Preview | JDK 27 — JEP 533, 7th Preview |
|---|---|---|
| `StructuredTaskScope` type | Two type parameters `T, R`. | Three parameters `T, R, R_X`; `join()` exception is represented in the type. |
| `Joiner` type | Two type parameters `T, R`. | Three type parameters `T, R, R_X`. |
| Error from built-in policies | `StructuredTaskScope.FailedException`. | Checked `ExecutionException`. |
| Timeout exception | Has `StructuredTaskScope.TimeoutException`. | Uses `CancelledByTimeoutException` as the cause of the outcome exception. |
| Joiner timeout callback | `onTimeout()`. | `timeout()`. |
| Opening scope with default policy and config | Uses overload combining Joiner with config operator. | Adds `open(UnaryOperator<Configuration>)`. |

When upgrading from JDK 26 preview to JDK 27 preview:

- Change catching `StructuredTaskScope.FailedException` to `ExecutionException` for standard Joiners.
- Update custom `StructuredTaskScope` and `Joiner` declarations to three type parameters.
- If implementing a custom Joiner, update `onTimeout()` to `timeout()` and add the `R_X` exception type.
- Review timeout handling: JDK 27 uses `CancelledByTimeoutException` as the cause under the new contract.
- Recompile and run tests with JDK 27; do not reuse JDK 26 preview class files.

Do not copy examples using `FailedException` or `TimeoutException` from JDK 26 preview documentation into a JDK 27 project.

## 11. How Does Structured Concurrency Differ from Virtual Threads and ExecutorService?

| Tool | Problem Solved | Status |
|---|---|---|
| Virtual Threads | Creates many lightweight threads for I/O-bound tasks; programming model remains thread-per-task. | Stable since Java 21. |
| ExecutorService | Manages and executes tasks via an executor; suitable for independent, long-lived work whose lifetime is not tied to a single request. | Stable API. |
| StructuredTaskScope | Groups related subtasks into a single unit; binds lifetime, failures, and cancellation to the parent scope. | Preview in JDK 27. |

Use Structured Concurrency when subtasks serve a single parent operation and must finish before the parent operation completes. Example: loading profile, permissions, and order data to build one response.

Use an executor or a dedicated job mechanism when work must outlive the request or parent scope, such as sending background emails, processing queues, or running scheduled tasks. Do not keep a scope open to turn it into a background job system.

## 12. Comprehensive Exercises

Run on JDK 27:

1. Fork two subtasks with different return types using `open()`; join and read each result with `Subtask.get()`.
2. Have one subtask throw an exception; verify `join()` throws `ExecutionException`, its cause is the original error, and the sibling is interrupted.
3. Use `allSuccessfulOrThrow()` with three subtasks of the same type; confirm the result List is in fork order.
4. Use `anySuccessfulOrThrow()`; make one subtask finish quickly and succeed, and observe the remaining subtasks being cancelled.
5. Use `allUntil(subtask -> false)`; make one subtask succeed and one fail, and read both states.
6. Use `allSuccessfulOrThrow(MyException::new)`; verify the exception type of `join()` is the application exception.
7. Set a 100 ms timeout on the scope while a subtask runs for 500 ms; verify the cause of `ExecutionException` is `CancelledByTimeoutException`.
8. Create a subtask that ignores interruption in a test environment; observe how long `close()` waits for the task to finish. Then fix the task to respond to interruption.
9. Try calling `fork()` after `join()` and try closing the scope after forking without joining; record the lifecycle violation errors.
10. Compare JDK 26 and JDK 27 source code: update generic parameters, exception types, and the timeout callback.

Observation table:

| Experiment | What to Observe | Expected Outcome |
|---|---|---|
| Fork + join different types | Task count, join timing, how results are read | Both complete successfully and then the owner reads handles. |
| One subtask fails | Cause of ExecutionException, sibling cancellation | Error propagates to owner; remaining task receives interrupt. |
| allSuccessfulOrThrow | Order of List | Matches fork order. |
| anySuccessfulOrThrow | When join returns | As soon as one subtask succeeds. |
| allUntil(false) | SUCCESS/FAILED/UNAVAILABLE | Can read each subtask's outcome after join. |
| Timeout | Time scope opened and cause | Timeout starts at open; cause is CancelledByTimeoutException. |
| Task ignoring interrupt | Duration of close | close must wait for the task to finish. |
| Owner/lifecycle violation | Exception thrown | Appropriate WrongThreadException or IllegalStateException. |

## 13. Preview API Configuration

Structured Concurrency is a preview feature in JDK 27. Use the exact JDK 27 for both compile time and runtime:

```text
javac --release 27 --enable-preview -Xlint:preview StructuredConcurrencyDemo.java
java --enable-preview StructuredConcurrencyDemo
```

If using a build tool, enable preview for both the compile task and test/runtime tasks. `--release 27` ensures the compiler uses only release 27 APIs. When switching JDKs, recompile and check the corresponding Preview API List.

`--add-modules` is not needed because `StructuredTaskScope` resides in module `java.base`. Do not confuse the preview flag with the incubator module flag.

## 14. Pre-Adoption Checklist

- [ ] Verified that tasks genuinely belong to the same request or unit of work.
- [ ] Selected the right policy: all succeed, first success, or collecting individual outcomes.
- [ ] Only the owner thread calls `fork()`, `join()`, and `close()`.
- [ ] `Subtask.get()` or `exception()` is read only after join and in the proper state.
- [ ] Subtasks respond to interruption and have timeouts for blockable I/O.
- [ ] Scope is used with try-with-resources and every path after forking calls join.
- [ ] Timeout is measured from the moment the scope opens.
- [ ] Exception causes are preserved for diagnostics.
- [ ] No JDK 26 preview APIs are used in JDK 27 code.
- [ ] Compiler and runtime use the same JDK 27 with preview enabled consistently.
- [ ] Task lifetimes evaluated; long-lived background jobs do not reside inside a request scope.

## Official References

- [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533)
- [StructuredTaskScope API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [StructuredTaskScope.Joiner API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html)
- [StructuredTaskScope.Subtask API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html)
- [StructuredTaskScope.Subtask.State — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.State.html)
- [Structured Concurrency — Java Platform Documentation 27](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html)
- [Preview Features — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html)
- [StructuredTaskScope API — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [StructuredTaskScope.Joiner API — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html)
