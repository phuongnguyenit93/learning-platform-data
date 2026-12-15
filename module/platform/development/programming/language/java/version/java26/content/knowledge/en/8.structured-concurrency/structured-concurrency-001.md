# Structured Concurrency 6th Preview in Java 26, 7th Preview in Java 27

A request often needs to call multiple services or execute several independent steps concurrently. Using disconnected threads and `Future` instances can allow subtasks to keep running after the parent method has returned, cause errors to be discovered only when someone reads a `Future`, or leave one branch holding resources even though its result is no longer needed.

**Structured concurrency** organizes subtasks into a group whose lifetime is bounded within the scope of the parent task. The parent task creates a scope, forks subtasks, waits for results according to a defined policy, and then closes the scope. The scope manages result aggregation, error propagation, and cancellation of subtasks that are no longer needed. This API complements virtual threads: virtual threads provide lightweight execution, whereas structured concurrency defines the relationship and lifetime between tasks.

## 1. Status by JDK Version

| Version | JEP | Status | Key Points |
|---|---|---|---|
| JDK 26 | JEP 525 | Sixth Preview | `StructuredTaskScope<T,R>`; `join()` uses `FailedException` when the joiner reports a failure; provides `Joiner.onTimeout()` |
| JDK 27 | JEP 533 | Seventh Preview | Adds exception type parameter `R_X`; uses `ExecutionException` by default; `Joiner.timeout()` replaces `onTimeout()` |
| JDK 28 | JEP 543 | Final, official API | Keeps the seventh preview design; JDK 27 code can drop the preview flag and recompile |

Structured concurrency is no longer an incubator API in the versions listed in the table above. JDK 26 and JDK 27 still require enabling preview; JDK 28 standardizes the API. When a project targets JDK 26, you must write code against the JDK 26 signatures. When upgrading to JDK 27, you need to fix the incompatibilities described in the later sections.

## 2. Parent-Child Model of a Task Group

A `StructuredTaskScope` represents a high-level operation, such as handling an HTTP request. Each call to `fork()` creates a subtask running concurrently within the scope. The parent task calls `join()` to wait for results or another completion condition. The scope is typically used in a `try-with-resources` block; upon exiting the block, `close()` guarantees that the threads executing the subtasks have terminated.

```mermaid
flowchart TD
    A[Parent request] --> B[Open StructuredTaskScope]
    B --> C[fork: load profile]
    B --> D[fork: load orders]
    B --> E[fork: load permissions]
    C --> F[join: apply result policy]
    D --> F
    E --> F
    F --> G[Aggregate results or handle error]
    G --> H[close: wait for subtasks to finish]
    H --> I[Return response]
```

The key point is that the lifetime of subtasks is bounded by the scope. Parent code cannot exit `close()` while a subtask's thread is still running. This prevents subtasks from accidentally outliving the parent operation.

## 3. JDK 26 API: Sixth Preview

In JDK 26, `StructuredTaskScope` has two type parameters:

```java
StructuredTaskScope<T, R>
```

- `T`: the result type of the subtasks forked in the scope.
- `R`: the result type returned by `join()`.

By default, `StructuredTaskScope.open()` creates a scope that can accept subtasks returning different types. The default joiner waits for all subtasks to succeed; if one subtask fails, the scope requests cancellation of the remaining unfinished subtasks and `join()` throws `StructuredTaskScope.FailedException` with the original exception as its cause.

### 3.1. Fan-out/Fan-in Example on JDK 26

The example below loads a user profile and order list concurrently. The two tasks return different types, so we keep the `Subtask` handles to read results after `join()` succeeds:

```java
import java.util.List;
import java.util.concurrent.StructuredTaskScope;

record User(String name) {}
record Order(String id) {}
record Profile(User user, List<Order> orders) {}

final class ProfileService {
    static Profile loadProfile(String userId) throws InterruptedException {
        try (var scope = StructuredTaskScope.open()) {
            StructuredTaskScope.Subtask<User> user =
                    scope.fork(() -> fetchUser(userId));
            StructuredTaskScope.Subtask<List<Order>> orders =
                    scope.fork(() -> fetchOrders(userId));

            // Default joiner: wait for all to succeed; on failure, cancel remaining branches.
            scope.join();

            return new Profile(user.get(), orders.get());
        } catch (StructuredTaskScope.FailedException ex) {
            throw new ProfileLoadException(ex.getCause());
        }
    }

    private static User fetchUser(String userId) {
        return new User("User " + userId);
    }

    private static List<Order> fetchOrders(String userId) {
        return List.of(new Order("order-1"), new Order("order-2"));
    }

    static final class ProfileLoadException extends RuntimeException {
        ProfileLoadException(Throwable cause) {
            super("Cannot load profile", cause);
        }
    }
}
```

This example follows the JDK 26 API. `join()` must complete successfully before calling `Subtask.get()`. If one branch fails, `FailedException` carries the original exception in `getCause()`; the remaining branch is interrupted so it has a chance to stop early.

### 3.2. Joiner Policies in JDK 26

`Joiner` determines when the scope finishes and what result is returned from `join()`. Commonly used factories:

| JDK 26 Joiner | Behavior |
|---|---|
| `Joiner.allSuccessfulOrThrow()` | Waits for all to succeed and returns `List<T>` in fork order; failure in one branch cancels the scope and `join()` throws `FailedException` |
| `Joiner.awaitAllSuccessfulOrThrow()` | Waits for all to succeed without automatically aggregating results; read each `Subtask.get()` after `join()`; failure cancels the scope and throws `FailedException` |
| `Joiner.anySuccessfulOrThrow()` | Returns the result of the first branch to succeed, then cancels the remaining branches; if all fail, throws `FailedException` |
| `Joiner.awaitAll()` | Waits for every branch to finish, even when a branch fails; does not automatically cancel the scope when a branch fails |
| `Joiner.allUntil(predicate)` | Allows a predicate to decide when to stop early; the result is a list of `Subtask` handles for inspecting states |

Example of picking the first successful result, suitable when querying two interchangeable replicas or endpoints:

```java
import java.util.concurrent.StructuredTaskScope;

static String fetchFromAnyReplica() throws InterruptedException {
    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<String>anySuccessfulOrThrow())) {
        scope.fork(() -> queryReplica("replica-a"));
        scope.fork(() -> queryReplica("replica-b"));

        // Return the first successful result; the remaining branch is cancelled.
        return scope.join();
    } catch (StructuredTaskScope.FailedException ex) {
        throw new ReplicaUnavailableException(ex.getCause());
    }
}
```

Do not choose `awaitAll()` simply because you want to wait for all subtasks. This joiner does not cancel the scope when a branch fails and returns only `null`; the code must retain the `Subtask` handles itself and inspect the state of each branch. This API has been removed in JDK 27. For new code targeting JDK 27/28, choose a current Joiner with the appropriate policy, for example `allUntil(_ -> false)` if you truly need to wait for all subtasks and inspect each `Subtask` individually.

### 3.3. Timeout in JDK 26

JDK 26 allows configuring a timeout when opening a scope using the overload that takes a `Joiner` and a configuration operator:

```java
import java.time.Duration;
import java.util.concurrent.StructuredTaskScope;

try (var scope = StructuredTaskScope.open(
        StructuredTaskScope.Joiner.<String>allSuccessfulOrThrow(),
        config -> config.withTimeout(Duration.ofSeconds(2)))) {

    scope.fork(() -> queryServiceA());
    scope.fork(() -> queryServiceB());
    var results = scope.join();
}
```

The timeout starts counting from the moment the scope is opened. If it expires before or while `join()` is waiting, the scope is cancelled. In JDK 26, `Joiner.onTimeout()` is called; the default implementation throws `StructuredTaskScope.TimeoutException`. A custom Joiner can handle timeout according to its own policy.

## 4. Lifetime and Concurrency Guarantees

### 4.1. Owner Thread

The thread that opens the scope is the *owner thread*. Only the owner thread may call `fork()`, `join()`, and `close()`. Do not hand the scope off to another thread to fork or close on its behalf. Once `join()` has been called, no further `fork()` calls are allowed.

If at least one subtask has been forked, `join()` must be called to obtain the outcome before closing the scope. Use `try-with-resources` to ensure `close()` is called even when an exception occurs.

### 4.2. Cancellation via Interrupt

When a Joiner decides to stop early, the scope stops starting new threads and sends an interrupt to unfinished subtasks. An interrupt is a request to stop, not a forced thread termination. Subtask code must:

- Use blocking APIs that respond to interrupts whenever possible.
- Never swallow `InterruptedException`; clean up resources and then propagate it or restore the interrupt status according to the method's contract.
- Close sockets, streams, files, or active resources when cancelled.
- Avoid infinite CPU loops that do not check the interrupt status.

`close()` still waits for child threads to finish, even if the scope has been cancelled. If a subtask ignores interrupts or gets stuck in a non-interruptible API, `close()` can block indefinitely. Therefore, designing subtasks to be stoppable is critical for cancellation to be effective.

### 4.3. Memory Consistency

Actions performed by the owner thread prior to forking have a *happens-before* relationship with actions in the thread executing the subtask. Subtask results are published to the owner thread when `join()` completes or when the owner calls a valid `Subtask.get()` after joining. You do not need to build manual visibility mechanisms merely to pass immutable data prepared before forking; mutable data shared across multiple threads still requires proper synchronization.

## 5. Combining with ScopedValue and Virtual Threads

By default, a scope uses one virtual thread per subtask. You can configure a different `ThreadFactory`, name the scope, or set a timeout via `Configuration`. Thus, virtual threads are a convenient default of the API, while the structured concurrency model remains the parent-child relationship and completion policy.

When opening a scope, the API captures the owner thread's current `ScopedValue` bindings. Threads created via `fork()` inherit those bindings. Accordingly, bind the request ID or trace context **before opening the scope**:

```java
import java.lang.ScopedValue;
import java.util.concurrent.StructuredTaskScope;

private static final ScopedValue<String> REQUEST_ID = ScopedValue.newInstance();

static void handleRequest(String requestId) throws InterruptedException {
    ScopedValue.where(REQUEST_ID, requestId).run(() -> {
        try (var scope = StructuredTaskScope.open()) {
            scope.fork(() -> {
                audit(REQUEST_ID.get());
                return null;
            });
            scope.fork(() -> {
                loadData(REQUEST_ID.get());
                return null;
            });
            scope.join();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new RequestInterruptedException(ex);
        } catch (StructuredTaskScope.FailedException ex) {
            throw new RequestFailedException(ex.getCause());
        }
    });
}
```

This example illustrates context inheritance under JDK 26; the `audit`, `loadData`, and application exception types need to be defined in your project. The scope captures bindings upon opening; if bindings change between opening the scope and forking, the JDK may throw `StructureViolationException`. Values shared via `ScopedValue` should be immutable, or all access to them must be synchronized.

## 6. JDK 27: Seventh Preview and API Changes

JEP 533 continues the JDK 26 model while improving the exception type declaration of `join()`. This is a breaking change to note when upgrading, because error-handling code written for JDK 26 will no longer compile as is.

### 6.1. Adding the `R_X` Type Parameter

In JDK 26, the two type parameters of the scope are:

```java
StructuredTaskScope<T, R>
StructuredTaskScope.Joiner<T, R>
```

In JDK 27, both gain `R_X`, which is the exception type that `join()` may throw:

```java
StructuredTaskScope<T, R, R_X extends Throwable>
StructuredTaskScope.Joiner<T, R, R_X extends Throwable>
```

`Joiner.result()` in JDK 27 declares `throws R_X`. This lets the compiler know the exact exception that can escape `join()` and enforces checked exception handling when the default policy uses `ExecutionException`.

### 6.2. `FailedException` Replaced by `ExecutionException` by Default

| Aspect | JDK 26, Preview 6 | JDK 27, Preview 7 |
|---|---|---|
| Scope type | `StructuredTaskScope<T,R>` | `StructuredTaskScope<T,R,R_X>` |
| Joiner type | `Joiner<T,R>` | `Joiner<T,R,R_X>` |
| Default exception from join when a subtask fails | `StructuredTaskScope.FailedException` | `ExecutionException` |
| Cause | Exception from the failed subtask | Exception from the failed subtask |
| `join()` interrupted | `InterruptedException` | `InterruptedException` |
| Timeout with standard Joiner | `TimeoutException` from default `onTimeout()` | `ExecutionException` with `CancelledByTimeoutException` as cause |

JDK 27 example for the same profile-loading scenario:

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

record User(String name) {}
record Order(String id) {}
record Profile(User user, List<Order> orders) {}

final class ProfileService27 {
    static Profile loadProfile(String userId)
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open()) {
            StructuredTaskScope.Subtask<User> user =
                    scope.fork(() -> fetchUser(userId));
            StructuredTaskScope.Subtask<List<Order>> orders =
                    scope.fork(() -> fetchOrders(userId));

            scope.join();
            return new Profile(user.get(), orders.get());
        }
    }

    private static User fetchUser(String userId) {
        return new User("User " + userId);
    }

    private static List<Order> fetchOrders(String userId) {
        return List.of(new Order("order-1"), new Order("order-2"));
    }
}
```

The key difference in this example is that `ExecutionException` is a checked exception, so the method signature must declare or handle it. If you want to translate the failure into an application-specific exception, catch `ExecutionException` and inspect `getCause()`.

### 6.3. Joiners with Explicit Exception Types

The standard Joiner factories in JDK 27 provide overloads taking a `Function<Throwable, R_X>` to translate the original exception into the exception type desired by the application:

```java
import java.util.concurrent.CompletionException;
import java.util.concurrent.StructuredTaskScope;

try (var scope = StructuredTaskScope.open(
        StructuredTaskScope.Joiner
                .<String, CompletionException>anySuccessfulOrThrow(CompletionException::new))) {

    scope.fork(() -> queryReplica("replica-a"));
    scope.fork(() -> queryReplica("replica-b"));

    String result = scope.join();
}
```

If all subtasks fail, the Joiner applies the exception-supplying function to the original exception and `join()` throws the resulting exception. For Joiners without a supplying function, the standard factories use `ExecutionException` as the default exception. `InterruptedException` caused by the owner thread being interrupted still needs to be handled separately.

### 6.4. `timeout()` Replaces `onTimeout()`

JDK 26 had a `void` method `Joiner.onTimeout()`, invoked when the timeout expired. JDK 27 replaces it with `Joiner.timeout()`, which returns `R` or throws `R_X`. As a result, the timeout outcome follows the same type system as normal results.

With standard Joiners, a timeout leads to `ExecutionException` with `StructuredTaskScope.CancelledByTimeoutException` as its cause. A custom Joiner can return a fallback result or throw its declared exception type. When writing a custom Joiner, you must implement both `result()` and `timeout()`, ensuring thread safety because `onComplete()` may be called concurrently by multiple subtasks.

### 6.5. `open(configOperator)` and Other Changes

JDK 26 already had `open(joiner, configOperator)` to combine a Joiner with timeout configuration, scope name, or a `ThreadFactory`. JDK 27 adds `open(configOperator)`, allowing you to configure the default scope without passing a Joiner explicitly:

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

try (var scope = StructuredTaskScope.open(
        config -> config.withName("profile-request")
                        .withTimeout(Duration.ofSeconds(2)))) {
    scope.fork(() -> fetchUser("u-42"));
    scope.fork(() -> fetchOrders("u-42"));
    scope.join();
} catch (ExecutionException ex) {
    // May be a subtask failure or a timeout; inspect getCause().
}
```

In JDK 27, JDK 26's `Joiner.awaitAll()` is gone. `Joiner.allUntil(predicate)` still supports the policy of waiting until a predicate requests scope cancellation; if the predicate always returns `false`, the scope waits for all branches to finish and `join()` returns the list of `Subtask` handles for the caller to inspect their states. Use this pattern only when you genuinely need to collect both successes and failures.

## 7. JDK 28: Official API

JEP 543 promotes Structured Concurrency to an official API in JDK 28 after seven preview rounds. The API keeps the JDK 27 design, including the three type parameters `T`, `R`, `R_X`, default `ExecutionException`, and `Joiner.timeout()`. For code already written for JDK 27 preview 7, the release change is mainly dropping `--enable-preview` and recompiling with JDK 28.

Do not take JDK 26 code and simply drop the preview flag to run on JDK 28. You must first migrate the changes from JDK 26 to the JDK 27 API: exception types, the third type parameter, Joiner timeout handling, and the `open`/Joiner factories. JDK 28 standardizes the JDK 27 API; it does not make the JDK 26 API compatible as is.

## 8. Compiling and Running by JDK Version

### JDK 26

Structured Concurrency is in its sixth preview. Compile and run with JDK 26, enabling preview at both steps:

```bash
javac --release 26 --enable-preview ProfileService.java
java --enable-preview ProfileService
```

### JDK 27

Structured Concurrency is in its seventh preview. Preview must also be enabled at both compile time and runtime, and the source code must use the JDK 27 API:

```bash
javac --release 27 --enable-preview ProfileService27.java
java --enable-preview ProfileService27
```

### JDK 28

Structured Concurrency is final. Compiling and running with JDK 28 requires no `--enable-preview` flag:

```bash
javac --release 28 ProfileService27.java
java ProfileService27
```

Do not run JDK 26 preview bytecode on JDK 27 or 28. Upgrade the source code to the target API, recompile with the target JDK, and run integration tests. If using Maven or Gradle, enable preview for both the compile task and the JVM running tests/application when on JDK 26/27.

## 9. When Should You Use It?

| Scenario | Suitable Policy |
|---|---|
| A request requires all data branches to succeed | Default Joiner or `allSuccessfulOrThrow()` |
| Branches return different types | `awaitAllSuccessfulOrThrow()` and then read each `Subtask.get()` |
| Multiple replicas exist and only the first successful result is needed | `anySuccessfulOrThrow()` |
| A timeout is needed for the entire task group | `Configuration.withTimeout(Duration)` |
| Request ID or trace context is needed in all branches | Bind `ScopedValue` before opening the scope |
| Branches have side effects and you need to know all branches have finished | An appropriate wait-all Joiner, then inspect subtask states |

Structured concurrency fits groups of related tasks serving a single parent operation. For independent background work that needs to outlive the request, choose an execution mechanism with its own lifetime. Do not use a scope to launch fire-and-forget tasks expecting them to continue after the scope closes.

## 10. Implementation Checklist

- [ ] Use the exact signatures and exceptions of the target JDK: JDK 26, 27, or 28.
- [ ] Open and close the scope on the same owner thread.
- [ ] Every scope that has forked subtasks calls `join()` before closing.
- [ ] Do not fork additional subtasks after calling `join()`.
- [ ] Choose a Joiner matching the actual requirement: all succeed, first success, or collecting all states.
- [ ] Subtasks respond to interrupts and release resources when cancelled.
- [ ] Set a timeout when there is a time limit for the entire operation; handle the timeout cause according to the target JDK.
- [ ] Bind `ScopedValue` before opening the scope; use immutable or synchronized values when sharing.
- [ ] On JDK 26/27, enable preview at both compile time and runtime; on JDK 28, use the final API without preview flags.
- [ ] Load-test and verify downstream service limits; virtual threads do not make external resources infinite.

## References

- [JEP 525: Structured Concurrency (Sixth Preview, JDK 26)](https://openjdk.org/jeps/525)
- [JEP 533: Structured Concurrency (Seventh Preview, JDK 27)](https://openjdk.org/jeps/533)
- [JEP 543: Structured Concurrency (JDK 28)](https://openjdk.org/jeps/543)
- [Java SE 26 API: StructuredTaskScope](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [Java SE 26 API: StructuredTaskScope.Joiner](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html)
- [Java SE 26 Core Libraries Guide: Structured Concurrency](https://docs.oracle.com/en/java/javase/26/core/structured-concurrency.html)
- [Java SE 27 API: StructuredTaskScope](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [Java SE 27 API: StructuredTaskScope.Joiner](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html)
