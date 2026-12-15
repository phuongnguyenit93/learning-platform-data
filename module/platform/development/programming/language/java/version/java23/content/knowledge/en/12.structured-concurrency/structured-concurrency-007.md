# Joiner and Result and Error Handling Policies for Task Groups

Structured Concurrency groups subtasks with a shared goal into a scope (`StructuredTaskScope`). That scope helps the parent task wait for subtasks, handle errors, and cancel unneeded work as a single unit. `Joiner` is the component that determines the outcome of `join()`: which result to return, which tasks to wait for, and when to cancel the rest.

This topic was introduced as a preview in Java 21 and continued to be refined through Java 23 and subsequent JDK releases. Note the current milestone: JDK 27 is the latest GA release as of 29/11/2026 and provides Structured Concurrency in its seventh preview (JEP 533). JEP 543 has finalized the feature and was integrated into JDK 28; JDK 28 is currently still Early Access, not yet GA. The integrated JDK 28 API preserves the signatures of the JDK 27 preview, but is no longer marked preview. The examples below use the current API shape from JDK 27/JDK 28, not older incubator or preview APIs.

## 1. What Does Joiner Decide?

A `StructuredTaskScope` can run multiple `Callable` or `Runnable` tasks in separate threads, by default virtual threads. Each `fork(...)` call creates a subtask. The thread that opens the scope is the *scope owner*; this thread calls `fork`, `join`, and closes the scope.

When `join()` is called, the scope waits according to the `Joiner` policy. That policy can:

- Wait for all subtasks to succeed and return a list of results.
- Return any successful result and then cancel the remaining subtasks.
- Wait for all to succeed while letting the application retrieve results from each `Subtask` itself.
- Collect the state of all subtasks and cancel the scope when an optional condition is met.
- Define custom rules for result collection, error handling, and timeouts by implementing `Joiner`.

The current API has three type parameters:

```java
StructuredTaskScope<T, R, R_X extends Throwable>
StructuredTaskScope.Joiner<T, R, R_X extends Throwable>
```

| Parameter | Meaning |
| --- | --- |
| `T` | The result type returned by subtasks |
| `R` | The result type returned by `scope.join()` |
| `R_X` | The exception type that `scope.join()` can throw according to the Joiner's policy |

The `R_X` parameter was added in JDK 27. It clarifies the failure contract at compile time. Built-in Joiners usually throw `ExecutionException`; custom Joiners can declare a different exception type.

## 2. Lifecycle of a Task Group

The basic usage pattern is to open a scope in `try-with-resources`, fork the subtasks, call `join()` once to obtain the outcome, and then process the results before the scope closes:

```java
import java.util.concurrent.StructuredTaskScope;

public class StructuredScopeBasic {
    public static void main(String[] args)
            throws InterruptedException, java.util.concurrent.ExecutionException {
        try (var scope = StructuredTaskScope.open()) {
            var first = scope.fork(() -> {
                return loadProfile("user-101");
            });
            var second = scope.fork(() -> {
                return loadPermissions("user-101");
            });

            scope.join();

            System.out.println(first.get());
            System.out.println(second.get());
        }
    }

    static String loadProfile(String id) {
        return "profile:" + id;
    }

    static String loadPermissions(String id) {
        return "read,write";
    }
}
```

The default `open()` uses the `awaitAllSuccessfulOrThrow()` policy: if every subtask succeeds, `join()` returns `null`; if one subtask fails, the scope is cancelled and `join()` throws `ExecutionException`. Each task's individual result is read from `Subtask.get()` after `join()` succeeds.

Some structural rules to maintain:

1. Only the thread that opened the scope may call `fork`, `join`, and `close`.
2. Fork subtasks before calling `join`; do not fork more after joining.
3. Call `join()` to get the outcome before leaving the scope if subtasks were forked.
4. `Subtask.get()` only reads a successful result after the scope owner has joined. For a failed subtask, use `Subtask.exception()` after joining.
5. `close()` waits for child threads to finish. When the scope is cancelled, running threads are interrupted; subtasks must respond to interruption so the scope closes promptly.

## 3. Built-in Joiners

Java SE 27 and the API integrated for JDK 28 offer four commonly used options: `allSuccessfulOrThrow`, `anySuccessfulOrThrow`, `awaitAllSuccessfulOrThrow`, and `allUntil`.

| Joiner | Result of `join()` | When a subtask fails |
| --- | --- | --- |
| `allSuccessfulOrThrow()` | `List<T>` containing all results, in fork order | Cancels the scope and throws `ExecutionException` or a custom exception |
| `anySuccessfulOrThrow()` | Result of one succeeded subtask | Cancels the rest upon success; if all fail, throws an exception |
| `awaitAllSuccessfulOrThrow()` | `null` when all succeed | Cancels the scope and throws an exception; use saved `Subtask` handles to read results |
| `allUntil(predicate)` | List of `Subtask<T>` in fork order | Does not automatically throw an exception on subtask failure; predicate decides whether to cancel the scope |

### 3.1. `allSuccessfulOrThrow`: When All Same-Typed Results Are Needed

Use this Joiner when all subtasks must succeed and all return the same data type. `join()` returns the list of results directly, so there is no need to retain each `Subtask` just to call `get()` afterward.

```java
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public class JoinerAllSuccessful {
    static List<String> invokeAll(List<Callable<String>> tasks)
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>allSuccessfulOrThrow())) {
            tasks.forEach(scope::fork);
            return scope.join();
        }
    }
}
```

Results are returned in the order of `fork` calls, not the order in which threads complete. If any subtask fails, the Joiner cancels still-running subtasks and `join()` throws `ExecutionException`; the exception thrown by the subtask is the `cause` of this exception. If no subtasks were forked, the result is an empty list.

### 3.2. `anySuccessfulOrThrow`: When Only One Successful Result Is Needed

This policy fits when querying multiple replicas, providers, or fallback sources and only one valid result is required. Once one subtask succeeds, the scope cancels the remaining subtasks and `join()` returns that successful result.

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public class JoinerAnySuccessful {
    static String loadFromAnyReplica()
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>anySuccessfulOrThrow())) {
            scope.fork(() -> {
                return queryReplica("replica-a");
            });
            scope.fork(() -> {
                return queryReplica("replica-b");
            });
            scope.fork(() -> {
                return queryReplica("replica-c");
            });

            return scope.join();
        }
    }

    static String queryReplica(String name) {
        return "response from " + name;
    }
}
```

The Joiner does not guarantee which replica will win; the result is whichever subtask succeeds first according to completion timing. If all subtasks fail, `join()` throws `ExecutionException` with an exception from one failed subtask as its cause. If no subtasks were forked, the cause is `NoSuchElementException`.

Do not use this policy if you need to aggregate all responses, compare results across replicas, or enforce a specific priority order. When selection by data quality is needed, collect the required states first and apply business rules after `join()`.

### 3.3. `awaitAllSuccessfulOrThrow`: Subtasks with Different Result Types

When one subtask returns `User` and another returns `List<Order>`, they cannot all be collected directly into a `List<T>` with a single specific element type. Use `awaitAllSuccessfulOrThrow()` to wait for all to succeed, then read results through the saved `Subtask` handles.

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;
import java.util.concurrent.StructuredTaskScope.Subtask;

record User(String id, String name) {}
record Order(String id, long amount) {}
record Dashboard(User user, List<Order> orders) {}

public class JoinerDifferentTypes {
    static Dashboard loadDashboard(String userId)
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                Joiner.awaitAllSuccessfulOrThrow())) {
            Subtask<User> userTask = scope.fork(() -> loadUser(userId));
            Subtask<List<Order>> orderTask = scope.fork(() -> loadOrders(userId));

            scope.join();

            return new Dashboard(userTask.get(), orderTask.get());
        }
    }

    static User loadUser(String id) {
        return new User(id, "Lan");
    }

    static List<Order> loadOrders(String id) {
        return List.of(new Order("order-1", 250_000));
    }
}
```

If both succeed, `join()` returns `null` and `get()` retrieves the corresponding results. If one subtask fails, the scope is cancelled and `join()` throws an exception; do not call `get()` as if every subtask succeeded. This is the default policy of `open()` when no Joiner is passed.

### 3.4. `allUntil`: Collecting States and Applying a Cancellation Condition

`allUntil(predicate)` lets you inspect each subtask when it completes. A predicate returning `true` requests cancelling the scope. `join()` returns a list of `Subtask` handles in fork order, covering these states:

- `SUCCESS`: the subtask completed and has a result; read via `get()`.
- `FAILED`: the subtask failed; read the cause via `exception()`.
- `UNAVAILABLE`: the subtask had not run or had not completed at the time the scope was cancelled/timed out; do not call `get()` or `exception()` for this state.

Example of stopping when two replicas fail:

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;
import java.util.concurrent.StructuredTaskScope.Subtask;

public class JoinerCancelAfterFailures {
    static List<Subtask<String>> queryReplicas()
            throws InterruptedException {
        var failureCount = new AtomicInteger();
        var joiner = Joiner.<String>allUntil(subtask ->
                subtask.state() == Subtask.State.FAILED
                        && failureCount.incrementAndGet() >= 2);

        try (var scope = StructuredTaskScope.open(joiner)) {
            scope.fork(() -> {
                return queryReplica("replica-a");
            });
            scope.fork(() -> {
                return queryReplica("replica-b");
            });
            scope.fork(() -> {
                return queryReplica("replica-c");
            });
            scope.fork(() -> {
                return queryReplica("replica-d");
            });

            return scope.join();
        }
    }

    static String queryReplica(String name) throws Exception {
        if (name.endsWith("a") || name.endsWith("b")) {
            throw new IllegalStateException(name + " unavailable");
        }
        return "response from " + name;
    }
}
```

The predicate is invoked when a subtask completes, potentially on multiple threads concurrently. Therefore, the counter in the example uses `AtomicInteger`. When two failures occur, the scope is cancelled; still-running subtasks are interrupted. The result list may contain `UNAVAILABLE` for tasks that did not complete. `allUntil` does not automatically throw `ExecutionException` just because one subtask fails; the application reads each subtask's state and decides whether to continue, return partial results, or report an error.

After `join()` returns the state list, only call `get()` or `exception()` matching the corresponding state:

```java
static void reportOutcomes(List<Subtask<String>> outcomes) {
    for (Subtask<String> outcome : outcomes) {
        switch (outcome.state()) {
            case SUCCESS -> System.out.println("OK: " + outcome.get());
            case FAILED -> System.err.println("FAILED: " + outcome.exception());
            case UNAVAILABLE -> System.out.println("NOT COMPLETED");
        }
    }
}
```

If you want to wait for all to finish and collect both successes and failures, you can use `allUntil(subtask -> false)`. Because the predicate never requests early cancellation, the scope waits until subtasks complete or a configured timeout expires.

## 4. Mapping Subtask Failures to Application Exceptions

`allSuccessfulOrThrow` and `anySuccessfulOrThrow` have overloads accepting `Function<Throwable, R_X>`. Use this overload when the application's API needs to throw a domain-meaningful exception while keeping the original error as `cause`.

```java
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CompletionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public class JoinerMapException {
    static List<String> invokeAll(List<Callable<String>> tasks)
            throws InterruptedException, CompletionException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String, CompletionException>allSuccessfulOrThrow(
                        CompletionException::new))) {
            tasks.forEach(scope::fork);
            return scope.join();
        }
    }
}
```

Here, a subtask failure is wrapped in `CompletionException`. You can substitute a custom exception like `ProfileLookupException` or `ReplicaQueryException`. The mapping function should always return a non-`null` exception and set the received error as its cause to preserve diagnostic information.

For errors considered normal business outcomes, such as an optional service having no data, consider returning `Optional<T>` or a status-bearing result type instead of throwing an exception. If every error is thrown, a fail-fast Joiner cancels the remaining tasks; if an error can be handled as part of the outcome, modeling it in the return value makes the policy clearer.

## 5. Timeouts and Task Cancellation

You can configure a timeout, scope name, or `ThreadFactory` via `Configuration` when calling `open(...)`. The timeout begins counting from when the scope is opened; if it expires before or while `join()` is waiting, the scope is cancelled and incomplete subtasks are interrupted.

```java
import java.time.Duration;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public class JoinerTimeout {
    static List<String> fetchAll()
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>allSuccessfulOrThrow(),
                config -> config
                        .withName("replica-lookup")
                        .withTimeout(Duration.ofSeconds(2)))) {
            scope.fork(() -> {
                return queryReplica("replica-a");
            });
            scope.fork(() -> {
                return queryReplica("replica-b");
            });
            return scope.join();
        }
    }

    static String queryReplica(String name) {
        return "response from " + name;
    }
}
```

With default throwing Joiners, a timeout causes `join()` to throw `ExecutionException`; its cause (`cause`) is `CancelledByTimeoutException`. You can classify the error in `catch`:

```java
try {
    return fetchAll();
} catch (ExecutionException ex) {
    if (ex.getCause() instanceof StructuredTaskScope.CancelledByTimeoutException) {
        // Handle timeout according to application policy
    } else {
        // Handle failure of a subtask
    }
    throw ex;
}
```

With `allUntil`, a timeout can produce a list of subtasks with `UNAVAILABLE` state rather than throwing a timeout exception. Handling depends on the chosen Joiner; if implementing a custom Joiner, you must clearly define whether `timeout()` returns partial results or throws an exception.

Cancellation in Structured Concurrency is cooperative cancellation. The scope sends an interrupt to threads running subtasks, rather than forcibly stopping Java code at arbitrary instructions. Subtasks should use interruptible APIs, check for interruption in long loops, and close resources in `try-with-resources`. If a subtask gets stuck in uninterruptible I/O or ignores interrupts, `close()` may have to wait for a very long time, or even never finish.

## 6. Implementing a Custom Joiner When Built-in Policies Are Insufficient

`allUntil` covers many conditional stopping policies. Only implement `Joiner<T, R, R_X>` directly when you need control over how states are collected, how the final result is computed, or how timeouts are handled in ways the built-in factories cannot express.

The methods of `Joiner` have distinct lifecycle responsibilities:

| Method | Who calls it and when | Responsibility |
| --- | --- | --- |
| `onFork(Subtask)` | Scope owner, before creating the thread to run the subtask | Record the subtask or request immediate cancellation |
| `onComplete(Subtask)` | Thread running the subtask upon completion; or scope owner if thread creation fails | Collect result/error and optionally request cancelling the scope |
| `result()` | Called by `join()` when completed or the scope is cancelled | Produce the final result or throw the exception declared by `R_X` |
| `timeout()` | Called by `join()` when the configured timeout expires | Produce a result for the timeout case or throw an exception with cause `CancelledByTimeoutException` |

`onComplete` can be called concurrently by multiple threads and may run concurrently with `onFork`, `result`, or `timeout` on the scope-owning thread. Therefore, any state shared among callbacks must be thread-safe. Do not share the same Joiner instance across multiple scopes or reuse it after a scope closes. A Joiner should contain general coordination policy; business logic should live where results are processed after `join()`.

Key decisions when writing a custom Joiner:

1. Are results collected in fork order, completion order, or another criterion?
2. Does one subtask failure cancel the entire scope, or is it merely recorded to return a partial result?
3. Can the stopping condition trigger inside `onFork` or `onComplete`?
4. If a timeout occurs, is a partial result valid? How will unfinished subtasks be represented?
5. How are concurrent callbacks synchronized, and is a separate Joiner created for each scope?

## 7. Choosing a Policy by Problem

| Problem | Suitable Policy | Reason |
| --- | --- | --- |
| Concurrently fetching profile and permissions; both needed | `awaitAllSuccessfulOrThrow()` | Results have different types; keep each `Subtask` and call `get()` after joining |
| Calling multiple independent services returning the same type; all needed | `allSuccessfulOrThrow()` | Returns `List<T>` in fork order |
| Querying multiple replicas; one valid response suffices | `anySuccessfulOrThrow()` | Cancels the rest as soon as a successful result arrives |
| Batch processing, needing both succeeded results and errors | `allUntil(subtask -> false)` | Waits for all and inspects each `SUCCESS`/`FAILED` state |
| Stopping once a required failure count or success count is reached | `allUntil(predicate)` | Predicate controls cancellation; result contains subtask states |
| Complex quorum policies or custom timeout rules | Custom `Joiner` | Can collect states and define `result()`/`timeout()` directly |

There is no single best Joiner for every scenario. Choose based on how many results are needed and how one subtask's failure affects the value of the remaining subtasks. If one task's result is no longer needed once another fails or succeeds, an early-cancellation policy can save resources and reduce latency.

## 8. Things to Avoid When Reading Old Examples

The Structured Concurrency API evolved across multiple preview rounds. Some older examples are no longer valid for current JDKs:

- The `ShutdownOnFailure` and `ShutdownOnSuccess` classes, along with public constructors from earlier preview releases, are not part of the current API. Use `StructuredTaskScope.open(...)` with `Joiner`.
- `Joiner.anySuccessfulResultOrThrow()` was renamed to `anySuccessfulOrThrow()`.
- `allSuccessfulOrThrow()` now returns `List<T>` directly, rather than a stream of `Subtask` handles for the caller to map with `Subtask::get`.
- `Joiner.awaitAll()` is no longer in the JDK 27/28 API. If you need all succeeded/failed states, use `allUntil(subtask -> false)`.
- JDK 27 added the `R_X` type parameter, uses `ExecutionException` for default throwing Joiners, and replaced the old timeout callback with `timeout()`.

Therefore, do not copy Structured Concurrency examples written for Java 21–26 verbatim into JDK 27/28 projects. Check the `StructuredTaskScope`, `Joiner`, and `Subtask` signatures of the target JDK before applying them.

## 9. Version Status and Compilation

| JDK | JEP | Status |
| --- | --- | --- |
| Java 21 | JEP 453 | First preview |
| Java 22 | JEP 462 | Second preview |
| Java 23 | JEP 480 | Third preview |
| Java 24 | JEP 499 | Fourth preview |
| Java 25 | JEP 505 | Fifth preview; API redesigned around `open()` and `Joiner` |
| Java 26 | JEP 525 | Sixth preview |
| Java 27 | JEP 533 | Seventh preview; this is the status of the latest GA release as of 29/11/2026 |
| Java 28 | JEP 543 | Feature finalized and integrated; JDK 28 is still Early Access as of 29/11/2026 |

On JDK 27, preview must be enabled when compiling and running:

```bash
javac --enable-preview --release 27 JoinerAllSuccessful.java
java --enable-preview JoinerAllSuccessful
```

On JDK 28 Early Access with JEP 543, the API is out of preview so `--enable-preview` is not needed:

```bash
javac JoinerAllSuccessful.java
java JoinerAllSuccessful
```

JEP 543 does not change API signatures relative to JDK 27's JEP 533; when moving from JDK 27 to JDK 28, code using the API can stay unchanged and simply drop the preview flags. According to the published release schedule, JDK 28 is expected to reach GA in March 2027. Because JDK 28 is not yet GA as of 29/11/2026, only use Early Access builds for testing and compatibility preparation; verify the official release before making JDK 28 a production baseline.

## 10. References

- [JEP 480: Structured Concurrency (Third Preview)](https://openjdk.org/jeps/480) — status of the feature in Java 23.
- [JEP 505: Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505) — API redesign with `open()` and `Joiner` in Java 25.
- [JEP 525: Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525) — Java 26 adjustments.
- [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533) — preview API in JDK 27.
- [JEP 543: Structured Concurrency](https://openjdk.org/jeps/543) — feature finalization in JDK 28, unchanged API from the seventh preview.
- [StructuredTaskScope — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — scope, fork, join, close, configuration, and exceptions.
- [StructuredTaskScope.Joiner — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html) — built-in Joiners, `allUntil`, callbacks, and thread-safety requirements.
- [Structured Concurrency — Java SE 27 Core Libraries Guide](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html) — usage guide, error handling, and timeouts.
- [StructuredTaskScope.Joiner — JDK 28 Early Access API](https://download.java.net/java/early_access/jdk28/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html) — API signatures and status after JEP 543 integration.
- [StructuredTaskScope.Subtask — JDK 28 Early Access API](https://download.java.net/java/early_access/jdk28/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html) — `state()`, `get()`, and `exception()`.
- [JEP 543 finalizes Structured Concurrency in JDK 28 — InfoQ, 19/10/2026](https://www.infoq.com/news/2026/10/jep-543-jdk-28/) — confirms JDK 28 integrates the finalized version with no API changes from JDK 27.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — expected GA schedule for JDK 28.

When designing concurrency in modern Java applications, treat `Joiner` as the contract for the entire task group: it defines completion conditions, the result the parent task receives, and when to cancel remaining work. Choose the Joiner based on the business data and failure requirements, then process results after `join()` on the scope-owning thread.
