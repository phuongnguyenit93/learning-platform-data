# Evolution Status of Structured Concurrency: Preview 3 in Java 23 and Preview 7 in Java 27

> Updated to platform status as of 29-11-2026.

Structured Concurrency is an API in `java.util.concurrent` that helps a task manage a group of subtasks as a single unit of work. Subtasks are created within a scope that has a clear owner and lifecycle; the owner waits for the result at a `join()` point, and closing the scope ensures that the child threads have terminated before the parent thread proceeds beyond that scope.

The "3rd preview in Java 23" milestone in the chapter title reflects the historical status of the feature in JDK 23. Afterward, the API continued to evolve through subsequent preview releases. By JDK 27, the feature is in its 7th preview under JEP 533. JEP 543 has been integrated into JDK 28 to finalize the API without changing the API relative to the 7th preview. However, as of the update date, JDK 28 is still an Early Access build and has not yet reached GA; the release schedule lists 09-03-2027 as the expected GA date. Therefore, it is necessary to distinguish the finalization status of the API from the release status of JDK 28.

## History and Current Status

| JDK | JEP | Status of Structured Concurrency |
| --- | --- | --- |
| 19 | [JEP 428](https://openjdk.org/jeps/428) | First Incubator |
| 20 | [JEP 437](https://openjdk.org/jeps/437) | Second Incubator |
| 21 | [JEP 453](https://openjdk.org/jeps/453) | 1st Preview |
| 22 | [JEP 462](https://openjdk.org/jeps/462) | 2nd Preview |
| 23 | [JEP 480](https://openjdk.org/jeps/480) | 3rd Preview |
| 24 | [JEP 499](https://openjdk.org/jeps/499) | 4th Preview |
| 25 | [JEP 505](https://openjdk.org/jeps/505) | 5th Preview; API reorganized around `Joiner` and `open(...)` factory methods |
| 26 | [JEP 525](https://openjdk.org/jeps/525) | 6th Preview |
| 27 | [JEP 533](https://openjdk.org/jeps/533) | 7th Preview |
| 28 | [JEP 543](https://openjdk.org/jeps/543) | Integrated to finalize the API, keeping the same API shape as the 7th preview in JDK 27; JDK 28 is still in Early Access |

As of 29-11-2026, JDK 27 is the latest GA release, and `StructuredTaskScope` in JDK 27 is still a preview API. JDK 28 is in Early Access; JEP 543 has finalized the API in the JDK 28 line, but JDK 28 is not yet a GA release. Therefore:

- When an application runs on released JDK 25, 26, or 27, `StructuredTaskScope` remains a preview feature of that specific JDK version. With JDK 27, preview must be enabled at both compile time and runtime.
- You can test the finalized API using JDK 28 Early Access without enabling preview flags for Structured Concurrency. An Early Access build is suitable for compatibility testing and experimentation, not yet a production deployment choice.
- When JDK 28 reaches GA, it will be the first GA release to carry the stable Structured Concurrency API. The release schedule currently lists 09-03-2027 as the expected GA date; check the latest schedule before planning an upgrade.

## Why Did the Feature Go Through Multiple Preview Rounds?

Structured concurrency changes how programs organize parallel tasks. With the `ExecutorService` and `Future` model, a method can submit multiple tasks and then return while some tasks are still running. If a task fails, calling code often has to track the `Future` instances manually, cancel the remaining tasks, and ensure they have finished. If the parent thread is interrupted, propagating cancellation down to subtasks also needs manual coordination.

Structured Concurrency expresses the parent-child relationship directly in code structure. A scope groups related subtasks, defines completion and cancellation policies, and bounds the lifetime of tasks within the scope. This organization helps with:

- **Lifecycle management:** the parent thread does not exit the scope while child threads created by the scope are still running.
- **Error handling and cancellation:** a `Joiner` policy can cancel remaining tasks when a completion condition is met, such as one task failing or one task succeeding first.
- **Observability:** the relationship between the scope and its child threads can be represented in thread diagnostic information, making it easier to trace running work groups.

The preview rounds allowed OpenJDK to refine the API model, completion policies, error representation, and configuration before locking down the public contract. In particular, starting from JDK 25, the API shifted to the `StructuredTaskScope` model combined with `Joiner` and `open(...)` factory methods. Therefore, Java 23 examples using `StructuredTaskScope.ShutdownOnFailure` or `ShutdownOnSuccess` describe an older preview version; those classes should not be used as models for the current API.

## Current API

The API finalized by JEP 543 for JDK 28 resides in the `java.util.concurrent` package, with the following main components:

| Component | Role |
| --- | --- |
| `StructuredTaskScope<T, R, R_X>` | Scope managing subtasks; `T` is the subtask result type, `R` is the return type of `join()`, `R_X` is the exception type that `join()` can throw |
| `open(...)` | Opens a scope with the chosen completion policy and configuration |
| `fork(Callable)` / `fork(Runnable)` | Creates a subtask; by default, each task runs on a virtual thread |
| `join()` | Waits for results according to the `Joiner` policy |
| `Joiner<T, R, R_X>` | Determines when the scope completes or is cancelled and the result returned by `join()` |
| `Configuration` | Configures `ThreadFactory`, scope name, and timeout |
| `close()` | Closes the scope and waits for the threads executing subtasks to finish |

The parameterless `open()` uses the default policy: wait for all subtasks to succeed; if one task fails, the scope cancels the remaining tasks and `join()` throws `ExecutionException`. After `join()` returns normally, the calling code can retrieve the result from each `Subtask`. `try-with-resources` closes the scope automatically upon leaving the block.

The following example uses the finalized API according to JEP 543, suitable for JDK 28:

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

record User(String id) {}
record Order(String id) {}
record Dashboard(User user, List<Order> orders) {}

class DashboardService {
    private User fetchUser(String id) {
        return new User(id);
    }

    private List<Order> fetchOrders(String id) {
        return List.of(new Order("order-1"));
    }

    Dashboard loadDashboard(String id)
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open()) {
            var user = scope.fork(() -> fetchUser(id));
            var orders = scope.fork(() -> fetchOrders(id));

            scope.join();

            return new Dashboard(user.get(), orders.get());
        }
    }
}
```

The two independent calls run concurrently. If both succeed, `join()` completes and the method combines the two results. If one task fails, the default policy cancels the remaining task; the original error is preserved as the `cause` of `ExecutionException`.

### Choosing a Completion Policy with Joiner

Built-in `Joiner` implementations serve common coordination patterns:

- `Joiner.awaitAllSuccessfulOrThrow()` waits for all tasks to succeed and does not return a list of results. This is useful when tasks have different result types and the program needs to keep each `Subtask` to read its result after `join()`.
- `Joiner.allSuccessfulOrThrow()` returns a list of results in `fork()` invocation order when all tasks of the same type succeed.
- `Joiner.anySuccessfulOrThrow()` returns the result of one succeeding task and cancels the remaining tasks. If all tasks fail, `join()` throws `ExecutionException`.
- `Joiner.allUntil(predicate)` allows defining a cancellation condition based on the state of a completed task.

Example of picking the first successful result, suitable when there are two redundant data sources:

```java
try (var scope = StructuredTaskScope.open(
        StructuredTaskScope.Joiner.anySuccessfulOrThrow())) {
    scope.fork(() -> fetchFromPrimary());
    scope.fork(() -> fetchFromReplica());

    String value = scope.join();
    return value;
}
```

`Joiner` can also be custom-implemented for specialized policies, such as waiting for a quorum of responses from multiple replicas. When implementing your own, you must create a separate `Joiner` instance per scope and ensure thread safety: `onComplete(...)` may be called concurrently from multiple threads. Business logic should reside in the caller; `Joiner` focuses on the policy for collecting results and cancelling tasks.

### Configuring Name and Timeout

You can pass a `UnaryOperator<Configuration>` to `open(...)` to configure the scope while keeping the default policy:

```java
import java.time.Duration;

try (var scope = StructuredTaskScope.open(
        config -> config.withName("dashboard")
                        .withTimeout(Duration.ofSeconds(2)))) {
    scope.fork(() -> fetchUser("u-42"));
    scope.fork(() -> fetchOrders("u-42"));
    scope.join();
}
```

The timeout starts counting from when the scope is opened. If the timeout expires before or while `join()` is waiting, the scope is cancelled. For built-in `Joiner` policies that throw on error, `join()` throws `ExecutionException` with `CancelledByTimeoutException` as its `cause`. A custom `Joiner` can define its own result for the timeout case via `timeout()`.

## Key Changes in the 7th Preview

JEP 533 keeps the design direction of JDK 25 and refines the type, error, and configuration contracts:

1. `StructuredTaskScope` and `Joiner` gain the `R_X` type parameter, accurately representing the exception type thrown by `join()`. This is especially useful when writing custom `Joiner` implementations because checked exceptions are expressed directly in the type.
2. Built-in `Joiner` implementations with throwing policies use `ExecutionException` when a subtask fails. The actual exception is found in `getCause()`.
3. `open(UnaryOperator<Configuration>)` is added, allowing configuration of name, timeout, or `ThreadFactory` with the default policy without explicitly passing a `Joiner`.
4. Timeout handling is represented through the `Joiner.timeout()` method; an exception caused by timeout has `CancelledByTimeoutException` as its cause. When migrating code from older previews, verify the `Joiner` signature and exception types instead of merely changing compiler flags.

JEP 543 has been integrated into JDK 28 to finalize the API without changing the API relative to JEP 533. As of the update date, this is the state of the API in the JDK 28 Early Access line; JDK 28 GA is still ahead. Code written properly against JDK 27's 7th preview can be recompiled on JDK 28 without the `--enable-preview` flag. Code from JDK 23 or previews prior to JDK 27 needs more careful review because the API underwent design and exception contract changes.

## Limitations and Adoption Notes

Structured Concurrency manages the relationship between a parent task and subtasks within a scope; it does not make all I/O operations automatically cancellable. When a scope is cancelled, child threads receive an interrupt signal. Tasks must respond to interruption and release resources properly. If a task is stuck in an API that does not support interruption or ignores the interrupt signal, `close()` must still wait for that thread to finish and may wait for a very long time.

Only the thread owning the scope may call `fork()`, `join()`, and `close()`. `fork()` must not be called after `join()`, and after creating subtasks, `join()` must be called to collect the outcome before closing the scope. These constraints help maintain a consistent lifecycle structure.

Structured Concurrency complements virtual threads. Virtual threads make creating a thread per I/O task lighter; Structured Concurrency manages the lifecycle, errors, and cancellation of a group of tasks. When a scope is opened within a `ScopedValue` binding, subtasks inherit that binding. Values shared across multiple threads should be immutable or all access must be appropriately synchronized.

This API fits the fan-out/fan-in pattern: a single request splits into multiple independent calls, waits for results, and aggregates them within the same method. `ExecutorService` and `Future` remain appropriate for independently scheduled tasks, background job queues, or work whose lifecycle is not tied to the calling method. Do not convert all processing flows to Structured Concurrency if they lack a parent-child relationship and a shared wait point.

## Enabling Preview on JDK 27

If you need to try the 7th preview API on JDK 27, you must use JDK 27 for both the compile and run steps:

```bash
javac --release 27 --enable-preview Main.java
java --enable-preview Main
```

Preview is explicitly enabled and tied to the corresponding JDK version. Do not treat JDK 27 preview bytecode as an artifact that can run arbitrarily on another JDK. On JDK 28 Early Access, the API under JEP 543 is finalized so no preview flag is needed for Structured Concurrency; however, JDK 28 is not yet GA and remains Early Access, so assess the risks of the entire JDK before using it in a real environment.

## References

- [JEP 480 — Structured Concurrency (Third Preview), JDK 23](https://openjdk.org/jeps/480)
- [JEP 505 — Structured Concurrency (Fifth Preview), JDK 25](https://openjdk.org/jeps/505)
- [JEP 533 — Structured Concurrency (Seventh Preview), JDK 27](https://openjdk.org/jeps/533)
- [JEP 543 — Structured Concurrency, JDK 28](https://openjdk.org/jeps/543)
- [StructuredTaskScope — Java SE 28 Early Access API](https://download.java.net/java/early_access/jdk28/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [JDK Releases — release schedule and expected GA date](https://ops.java/releases/?lang=en)
