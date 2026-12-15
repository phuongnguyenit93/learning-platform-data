# Joiner to Aggregate Results or Select a Successful Result

## 1. Objectives and Version Context

In Structured Concurrency, a parent task can fork multiple subtasks to run concurrently. After forking, the parent task needs a clear policy to decide when to stop waiting, how to handle errors, and which result to take. `StructuredTaskScope.Joiner` represents that policy.

This lesson focuses on the commonly used options in JDK 27:

- `Joiner.allSuccessfulOrThrow()`: aggregates the results of all subtasks if all succeed.
- `Joiner.anySuccessfulOrThrow()`: returns the result of the first subtask to complete successfully.
- `Joiner.awaitAllSuccessfulOrThrow()`: waits for all tasks to succeed, then retrieves results from the `Subtask` handles.
- `Joiner.allUntil(predicate)`: collects task states and cancels the scope when a completion condition is satisfied.

Structured Concurrency remains a preview API:

| JDK | JEP | Status |
|---|---|---|
| JDK 26 | JEP 525 | Sixth Preview |
| JDK 27 | JEP 533 | Seventh Preview |

As of 27/11/2026, JDK 27 is the newer feature release. According to the Oracle roadmap, JDK 26 reached end of support in 09/2026; actual support policies still depend on the JDK vendor. The examples in this article use the JDK 27 API and require enabling preview at both compile time and runtime. Do not use method names or error-handling styles from older preview rounds.

## 2. Joiner Determines the Outcome of `join()`

A `Joiner` is passed when opening a `StructuredTaskScope`. It observes forked subtasks and completed subtasks. When subtasks finish or the scope is cancelled, the Joiner produces the result or exception returned by `scope.join()`.

Basic flow:

1. The scope owner thread opens the scope with `StructuredTaskScope.open(joiner)`.
2. That thread calls `scope.fork(...)` to create subtasks.
3. The subtasks execute concurrently, by default on virtual threads.
4. The owner thread calls `scope.join()`.
5. The Joiner applies its policy: wait for all, pick one successful result, or cancel the scope when a condition is met.
6. The outcome of `join()` is processed on the owner thread.
7. `try-with-resources` closes the scope and waits for child threads to terminate.

A Joiner may return an aggregated value, a list of results, a list of `Subtask` handles, or no useful value. Thus, the return type of `join()` depends on the chosen Joiner.

### 2.1. Choosing a Joiner by Need

| Need | Joiner | Return Value of `join()` |
|---|---|---|
| Need all results of the same type and require all to succeed | `allSuccessfulOrThrow()` | `List<T>`, in fork order |
| Need only the first successful result | `anySuccessfulOrThrow()` | `T` |
| Tasks have different result types, need to retrieve each via handle | `awaitAllSuccessfulOrThrow()` | `null`; retrieve via `Subtask.get()` |
| Want to collect states and define custom cancellation condition | `allUntil(predicate)` | `List<Subtask<T>>` |

Not every Joiner suits every scenario. For instance, `allSuccessfulOrThrow()` is convenient for a homogeneous list of results; whereas when one task returns `User` and another returns `List<Order>`, keep the handles and use `awaitAllSuccessfulOrThrow()`.

## 3. Aggregating Results of All Tasks: `allSuccessfulOrThrow()`

### 3.1. Behavior

`Joiner.allSuccessfulOrThrow()` waits for all subtasks to complete successfully. If all succeed, `join()` returns a `List<T>` containing the results in the exact order `fork()` was called, not completion order.

If one task fails:

- The scope is cancelled.
- Unfinished tasks receive an interrupt signal.
- `join()` throws `ExecutionException`.
- The original exception from the first failing task is set as the cause.

If no task is forked, `join()` returns an empty list.

### 3.2. Example: Fetching Data from Three Services

~~~java
import java.util.List;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public class AllResultsExample {
    static String fetch(String service) throws InterruptedException {
        // Replace with real I/O call.
        Thread.sleep(100);
        return "result-from-" + service;
    }

    public static void main(String[] args) throws Exception {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>allSuccessfulOrThrow())) {

            scope.fork(() -> fetch("catalog"));
            scope.fork(() -> fetch("pricing"));
            scope.fork(() -> fetch("inventory"));

            // Returns only when all three tasks succeed.
            List<String> results = scope.join();

            // Order corresponds to: catalog, pricing, inventory.
            results.forEach(System.out::println);
        }
    }
}
~~~

The example above does not need to keep each `Subtask` object. The Joiner collects results and returns the list directly. This reduces handle-management boilerplate when tasks share the same result type.

### 3.3. Result Order

Suppose the fork order is:

~~~java
scope.fork(() -> fetch("A"));
scope.fork(() -> fetch("B"));
scope.fork(() -> fetch("C"));
~~~

Even if task C finishes first, then A, and finally B, the list returned by `allSuccessfulOrThrow()` still follows the order `A, B, C`.

This differs from `anySuccessfulOrThrow()`, which returns the result of the first task to succeed in completion-time order.

## 4. Picking the First Successful Result: `anySuccessfulOrThrow()`

### 4.1. Behavior

`Joiner.anySuccessfulOrThrow()` is suitable when there are multiple ways to obtain the same kind of data and only one successful result is needed. Examples:

- Querying multiple replicas and using the first replica to respond successfully.
- Trying multiple fallback service sources.
- Calling multiple equivalent endpoints and accepting the first valid result.

The Joiner does not stop as soon as any task completes. It stops only when a task completes successfully:

- If one task succeeds, the scope is cancelled and `join()` returns that result.
- Still-running tasks are interrupted.
- If all tasks fail, `join()` throws `ExecutionException` with a failed task's exception as its cause.
- If no tasks are forked, `join()` throws `ExecutionException` with `NoSuchElementException` as its cause.

### 4.2. Example: Querying Replicas

~~~java
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public class FirstSuccessfulExample {
    static String queryReplica(String replica)
            throws InterruptedException {
        // Replace with real network query.
        Thread.sleep(replica.equals("replica-b") ? 50 : 200);
        return "data-from-" + replica;
    }

    public static void main(String[] args) throws Exception {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>anySuccessfulOrThrow())) {

            scope.fork(() -> queryReplica("replica-a"));
            scope.fork(() -> queryReplica("replica-b"));
            scope.fork(() -> queryReplica("replica-c"));

            String result = scope.join();
            System.out.println(result);
        }
    }
}
~~~

In this example, replica B may respond first. Once the first successful result is recorded, the scope cancels the remaining tasks. The result is returned directly without keeping a list of `Subtask` handles.

### 4.3. "First Successful" Does Not Mean "First Completed"

Suppose:

- Replica A completes after 30 ms but throws `IOException`.
- Replica B completes after 80 ms and returns valid data.
- Replica C is still running.

`anySuccessfulOrThrow()` does not immediately return A's error. It keeps waiting. When B succeeds, the Joiner cancels C and returns B's result.

Only if A, B, and C all fail does the Joiner terminate with an exception.

Do not use this Joiner when you need to collect every error from every replica. If you need to analyze all failures, use a suitable state-collecting policy such as `allUntil`, or a custom Joiner.

## 5. Waiting for All to Succeed and Reading Results via `Subtask`

### 5.1. When Is `awaitAllSuccessfulOrThrow` Needed?

When tasks return different types, a single `List<T>` is inconvenient. You can use `awaitAllSuccessfulOrThrow()` to simply wait and confirm all succeeded, then read each result from its `Subtask` handle.

Suppose a dashboard screen needs:

- User profile of type `User`.
- Order list of type `List<Order>`.
- Access permissions of type `Permissions`.

~~~java
import java.util.List;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;
import java.util.concurrent.StructuredTaskScope.Subtask;

record User(String name) {}
record Order(String id) {}
record Permissions(boolean canEdit) {}
record Dashboard(
        User user,
        List<Order> orders,
        Permissions permissions
) {}

public class DashboardExample {
    static User loadUser() {
        return new User("Lan");
    }

    static List<Order> loadOrders() {
        return List.of(new Order("O-100"), new Order("O-101"));
    }

    static Permissions loadPermissions() {
        return new Permissions(true);
    }

    static Dashboard loadDashboard() throws Exception {
        try (var scope = StructuredTaskScope.open(
                Joiner.<Object>awaitAllSuccessfulOrThrow())) {

            Subtask<User> userTask = scope.fork(DashboardExample::loadUser);
            Subtask<List<Order>> ordersTask =
                    scope.fork(DashboardExample::loadOrders);
            Subtask<Permissions> permissionsTask =
                    scope.fork(DashboardExample::loadPermissions);

            // join returns null if all succeed.
            scope.join();

            return new Dashboard(
                    userTask.get(),
                    ordersTask.get(),
                    permissionsTask.get()
            );
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(loadDashboard());
    }
}
~~~

The scope's element type is set to `Object` to accept subtasks with different result types. Each handle still retains the specific type of its task, so `get()` returns the exact type without casting.

### 5.2. Do Not Call `Subtask.get()` Before `join`

`Subtask.get()` may only be called after the owner thread has joined and the subtask is in state `SUCCESS`. Calling it before join or when the task has not succeeded causes the API to throw `IllegalStateException`.

Correct sequence:

1. Fork the tasks.
2. Call `scope.join()`.
3. If join succeeds, call `get()` on the successfully completed handles.
4. Build the business result.

If a task fails, the Joiner cancels the scope and `join()` throws an exception. Do not continue to the result-reading code as if every task had succeeded.

## 6. Collecting States and Stopping on Condition: `allUntil()`

### 6.1. How `allUntil` Differs from the Two Common Joiners

`Joiner.allUntil(predicate)` offers a more flexible policy. The predicate is invoked when a subtask completes, in state `SUCCESS` or `FAILED`.

- If the predicate returns `true`, the scope is cancelled.
- If the predicate always returns `false`, the scope continues until all tasks complete.
- `join()` returns the list of `Subtask` handles in fork order.
- The list may contain states `SUCCESS`, `FAILED`, or `UNAVAILABLE`.

`UNAVAILABLE` means no result is obtainable—for example, the task was cancelled before completing or finished after the scope had already been cancelled.

### 6.2. Example: Stopping Once Two Successful Results Arrive

~~~java
import java.util.List;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;
import java.util.concurrent.StructuredTaskScope.Subtask;
import java.util.concurrent.atomic.AtomicInteger;

public class AllUntilExample {
    static String search(String engine, long delayMillis)
            throws InterruptedException {
        Thread.sleep(delayMillis);
        return "result-from-" + engine;
    }

    public static void main(String[] args) throws Exception {
        AtomicInteger successfulCount = new AtomicInteger();

        try (var scope = StructuredTaskScope.open(
                Joiner.<String>allUntil(subtask ->
                        subtask.state() == Subtask.State.SUCCESS
                                && successfulCount.incrementAndGet() >= 2))) {

            scope.fork(() -> search("engine-a", 300));
            scope.fork(() -> search("engine-b", 100));
            scope.fork(() -> search("engine-c", 200));
            scope.fork(() -> search("engine-d", 500));

            List<Subtask<String>> subtasks = scope.join();

            for (Subtask<String> subtask : subtasks) {
                System.out.print(subtask.state() + " -> ");

                if (subtask.state() == Subtask.State.SUCCESS) {
                    System.out.println(subtask.get());
                } else if (subtask.state() == Subtask.State.FAILED) {
                    System.out.println(subtask.exception());
                } else {
                    System.out.println("No result available");
                }
            }
        }
    }
}
~~~

Once two tasks succeed, the predicate returns `true` and the scope is cancelled. Remaining tasks may end up in state `UNAVAILABLE` if they did not complete before cancellation took effect.

The predicate may be called concurrently from multiple threads. The example uses `AtomicInteger` to count successes, avoiding an unsynchronized plain counter variable.

### 6.3. Collecting All Results Without Early Cancellation

In JDK 27, `Joiner.awaitAll()` is no longer part of the API. If you need to wait for every task to complete and inspect both successes and failures, you can use `allUntil` with a predicate that always returns `false`:

~~~java
try (var scope = StructuredTaskScope.open(
        Joiner.<String>allUntil(subtask -> false))) {

    scope.fork(() -> search("A", 100));
    scope.fork(() -> search("B", 200));
    scope.fork(() -> search("C", 300));

    List<Subtask<String>> subtasks = scope.join();

    for (Subtask<String> subtask : subtasks) {
        switch (subtask.state()) {
            case SUCCESS -> System.out.println(subtask.get());
            case FAILED -> System.out.println(subtask.exception());
            case UNAVAILABLE -> System.out.println("No result yet");
        }
    }
}
~~~

No condition cancels the scope early, so without a timeout the Joiner waits for all tasks to finish. With a timeout, unfinished tasks may be in state `UNAVAILABLE`; the Joiner returns the list rather than throwing solely because of the timeout.

## 7. Error Handling and Customizing Exceptions in JDK 27

### 7.1. `join()` Throws `ExecutionException`

With the standard Joiners in JDK 27:

- `allSuccessfulOrThrow()` throws `ExecutionException` if any task fails.
- `anySuccessfulOrThrow()` throws `ExecutionException` if all tasks fail.
- `awaitAllSuccessfulOrThrow()` throws `ExecutionException` if any task fails.

The original exception is placed in `getCause()`. You can classify the cause:

~~~java
try (var scope = StructuredTaskScope.open(
        Joiner.<String>allSuccessfulOrThrow())) {

    scope.fork(() -> loadCatalog());
    scope.fork(() -> loadPricing());

    List<String> results = scope.join();

} catch (java.util.concurrent.ExecutionException e) {
    Throwable cause = e.getCause();

    if (cause instanceof java.io.IOException ioException) {
        System.err.println("I/O error: " + ioException.getMessage());
    } else {
        throw e;
    }
}
~~~

`join()` can also throw `InterruptedException` if the owner thread is interrupted while waiting. This is a separate cancellation signal and should not be conflated with business errors from child tasks.

### 7.2. Using an Exception-Supplying Function

JDK 27 provides overloads taking `Function<Throwable, R_X>` to choose the exception type that `join()` will throw when the policy fails.

Example using `CompletionException` when no replica succeeds:

~~~java
import java.util.concurrent.CompletionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public class CustomFailureExample {
    static String query(String replica) {
        throw new IllegalStateException("Replica unavailable: " + replica);
    }

    public static void main(String[] args) throws InterruptedException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String, CompletionException>anySuccessfulOrThrow(
                        CompletionException::new))) {

            scope.fork(() -> query("A"));
            scope.fork(() -> query("B"));

            String result = scope.join();
            System.out.println(result);

        } catch (CompletionException e) {
            System.err.println("No replica succeeded: "
                    + e.getCause());
        }
    }
}
~~~

The function receives the original exception and must return a new exception with the original exception as its cause. If the function returns `null`, `join()` throws `NullPointerException`.

Similar overloads exist for:

- `allSuccessfulOrThrow(Function)`
- `anySuccessfulOrThrow(Function)`
- `awaitAllSuccessfulOrThrow(Function)`

Use these overloads to translate errors into an exception type suited to your application API. Do not put complex business logic inside the exception-mapping function.

## 8. Timeouts and Scope Configuration

JDK 27 lets you configure timeout, scope name, and ThreadFactory via `Configuration`.

Example limiting the wait time when fetching data from replicas:

~~~java
import java.time.Duration;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public class TimeoutExample {
    public static void main(String[] args) throws InterruptedException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>allSuccessfulOrThrow(),
                config -> config
                        .withName("replica-lookup")
                        .withTimeout(Duration.ofSeconds(2)))) {

            scope.fork(() -> fetch("A"));
            scope.fork(() -> fetch("B"));

            List<String> results = scope.join();
            System.out.println(results);

        } catch (ExecutionException e) {
            if (e.getCause()
                    instanceof StructuredTaskScope.CancelledByTimeoutException) {
                System.err.println("Timed out waiting for replicas");
            } else {
                throw e;
            }
        }
    }

    static String fetch(String replica) throws InterruptedException {
        Thread.sleep(5_000);
        return replica;
    }
}
~~~

The timeout starts when the scope is opened. When the timeout expires before or while `join()` is waiting, the scope is cancelled and unfinished tasks receive an interrupt. For standard Joiners that cannot produce a result on timeout, `join()` throws `ExecutionException` with `CancelledByTimeoutException` as its cause.

JDK 27 also provides the `StructuredTaskScope.open(configOperator)` overload to use the default policy (wait for all to succeed or fail immediately on an error) without passing a Joiner:

~~~java
try (var scope = StructuredTaskScope.open(
        config -> config.withTimeout(Duration.ofSeconds(2)))) {

    scope.fork(() -> fetch("A"));
    scope.fork(() -> fetch("B"));

    scope.join();
}
~~~

This overload was added in JDK 27. When you need a different policy, continue passing a Joiner explicitly.

## 9. Lifecycle, Task Cancellation, and Thread Safety

The Joiner decides when the scope is cancelled, yet cancellation does not mean threads stop instantaneously. The scope sends an interrupt to unfinished tasks. Task code needs to respond to interruption to exit early.

Example of proper interrupt handling:

~~~java
static String fetchRemote() throws InterruptedException {
    while (true) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Request cancelled");
        }

        // Perform one bounded step of work.
        return callRemoteService();
    }
}
~~~

A task blocking in an API that does not support interrupts or ignoring the interrupt signal can cause `close()` to wait a very long time. `try-with-resources` ensures the scope is closed, and `close()` waits for all child threads to terminate before control leaves the block.

Rules to remember:

- Only the thread that opened the scope may call `fork()`, `join()`, and `close()`.
- Do not call `fork()` after having called `join()`.
- Call `join()` to obtain the result or exception before closing the scope after forking.
- Each Joiner should be created and used for a single scope; do not share a mutable Joiner across multiple scopes.
- A Joiner's `onComplete()` may be called concurrently by multiple threads. Custom Joiner implementations must be thread-safe.
- Predicates passed to `allUntil` must also be thread-safe.
- Do not use results from `Subtask.get()` or `Subtask.exception()` before the scope owner has joined, unless inside an `onComplete` callback per the API contract.

## 10. Custom Joiners and Thread-Safety Requirements

Built-in Joiners cover most common cases. If you need a custom policy, you can implement `StructuredTaskScope.Joiner` with its extension points:

| Method | Role |
|---|---|
| `onFork(Subtask)` | Notified when a subtask is forked |
| `onComplete(Subtask)` | Notified when a task completes successfully or fails |
| `result()` | Produces the result or throws an exception for `join()` |
| `timeout()` | Produces the result or throws an exception when the scope times out |

`onComplete()` can be invoked concurrently from multiple threads and can run concurrently with other Joiner methods called from the owner thread. Therefore, shared state in a Joiner must use thread-safe structures such as `ConcurrentLinkedQueue`, `ConcurrentHashMap`, `AtomicInteger`, or proper synchronization.

A custom Joiner should handle only coordination policy, result collection, and cancellation conditions. Keep business logic that processes results in the code after `join()` for easier testing and readability.

Do not share the same Joiner instance across multiple scopes. Each scope needs a fresh instance with its own policy state.

## 11. Differences to Know When Moving from JDK 26 to JDK 27

JDK 27 (JEP 533, seventh preview) continues modifying the Structured Concurrency API after JDK 26 (JEP 525, sixth preview).

| Aspect | JDK 26 Preview 6 | JDK 27 Preview 7 |
|---|---|---|
| `StructuredTaskScope` type | `StructuredTaskScope<T, R>` | `StructuredTaskScope<T, R, R_X extends Throwable>` |
| `Joiner` type | `Joiner<T, R>` | `Joiner<T, R, R_X extends Throwable>` |
| Exception from standard failure policies | `StructuredTaskScope.FailedException` | `ExecutionException` |
| Exception type of `join()` | Not represented as a separate type parameter | Represented by `R_X` |
| Joiner picking successful result | `anySuccessfulOrThrow()` | `anySuccessfulOrThrow()` |
| Result of `allSuccessfulOrThrow()` | `List<T>` | `List<T>` |
| Wait for all without throwing task failure | Had `awaitAll()` | `awaitAll()` removed |
| Joiner timeout callback | `onTimeout()` | `timeout()` |
| Exception translation | No supplying-function overloads like JDK 27 | Has `Function<Throwable, R_X>` overloads |
| Opening scope with custom default config | Pass Joiner and config operator | Adds `open(configOperator)` |

Some older code may fail to compile when switching JDKs:

- Stop catching `StructuredTaskScope.FailedException` in JDK 27; use `ExecutionException` or the Joiner's custom exception type.
- Do not use the name `anySuccessfulResultOrThrow()` from early experimental builds; the current name is `anySuccessfulOrThrow()`.
- Do not use `awaitAll()` in JDK 27. If you need to collect the state of all tasks, see `allUntil(subtask -> false)`.
- If implementing a custom Joiner, add the third type parameter and rename the timeout callback from `onTimeout()` to `timeout()`.
- Check catch clauses because `ExecutionException` is a checked exception.

Do not copy code from an older preview round without checking the target JDK's documentation. Preview features can change signatures, exception types, and outcome policies between feature releases.

## 12. Compiling and Running

Structured Concurrency is a preview API in both JDK 26 and JDK 27. Preview must be enabled at compile time and runtime, using the same feature release.

JDK 27:

~~~bash
javac --release 27 --enable-preview -d out AllResultsExample.java
java --enable-preview -cp out AllResultsExample
~~~

JDK 26:

~~~bash
javac --release 26 --enable-preview -d out AllResultsExample.java
java --enable-preview -cp out AllResultsExample
~~~

No incubator module needs to be added. If your IDE or CI reports errors about `StructuredTaskScope`, `Joiner`, or `ExecutionException`, confirm that the compiler, runtime, `--release`, and preview flags match the same version.

## 13. Guide to Choosing a Policy in Applications

| Scenario | Choice |
|---|---|
| Need all results before building the response | `allSuccessfulOrThrow()` |
| Multiple equivalent sources, need only one to succeed | `anySuccessfulOrThrow()` |
| Subtasks have different result types | `awaitAllSuccessfulOrThrow()` and keep the `Subtask` handles |
| Want to stop on a condition based on completion states | `allUntil(predicate)` |
| Need to collect both successes and failures of all tasks | `allUntil(subtask -> false)` then classify states |
| Need to map task errors to an application business exception | Overload taking an exception-supplying function |
| Need a time limit for the entire task group | `open(joiner, config -> config.withTimeout(...))` |

Do not use `anySuccessfulOrThrow()` if business logic requires every result. Do not use `allSuccessfulOrThrow()` if a single successful source suffices and waiting on the remaining sources increases latency. The Joiner policy should accurately reflect the parent task's completion condition.

## 14. Conclusion

`Joiner` is where you define the aggregation and cancellation policy for subtasks in Structured Concurrency:

- `allSuccessfulOrThrow()` returns a list of results when every task succeeds.
- `anySuccessfulOrThrow()` returns the first successful result and cancels the remaining tasks.
- `awaitAllSuccessfulOrThrow()` waits for all to succeed, fitting when you need to read results across handles of different types.
- `allUntil(predicate)` lets you stop based on a custom condition and returns the task states.

In JDK 27, Joiner remains a preview API. Preview must be enabled, and pay attention to changes from JDK 26: `ExecutionException`, the third type parameter for exception type, the `timeout()` callback, exception-mapping overloads, and the removal of `awaitAll()`. When designing, choose the policy that matches your result requirements, ensure tasks respond to interrupts, and keep custom Joiners thread-safe.

## Official References

- [JEP 525 — Structured Concurrency (Sixth Preview, JDK 26)](https://openjdk.org/jeps/525)
- [JEP 533 — Structured Concurrency (Seventh Preview, JDK 27)](https://openjdk.org/jeps/533)
- [StructuredTaskScope — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [StructuredTaskScope.Joiner — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html)
- [Structured Concurrency — Java SE 26 Guide](https://docs.oracle.com/en/java/javase/26/core/structured-concurrency.html)
- [StructuredTaskScope — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [StructuredTaskScope.Joiner — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html)
- [StructuredTaskScope.Subtask — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html)
- [Structured Concurrency — Java SE 27 Guide](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html)
- [Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html)
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
