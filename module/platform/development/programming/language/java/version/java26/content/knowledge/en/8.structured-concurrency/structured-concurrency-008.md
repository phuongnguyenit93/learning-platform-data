# Partial Failures and Propagating Errors to the Parent Task

In a data aggregation task, multiple subtasks can execute concurrently: fetching a profile, reading orders, loading notifications, and querying recommendations. Some subtasks are mandatory; if even one fails, the parent task must fail. Other subtasks are merely supplementary; the application can still return a partial result and record the missing data.

Structured Concurrency provides an explicit boundary to group subtasks, wait for results, and decide how to handle failures. `StructuredTaskScope.join()` is the point where the parent task receives results or exceptions from the task group. `Joiner` defines the policy when one or more subtasks complete or fail.

In Java 26, this API is in its sixth preview via JEP 525. By JDK 27, the seventh preview via JEP 533 changed how `join()` declares exceptions. JEP 543 moved the API to final status in JDK 28; however, as of 27-11-2026, JDK 28 is still Early Access. This article explains Java 26 behavior while prioritizing policies and patterns that remain compatible with the final API so you avoid depending on superseded preview designs.

## Learning Objectives

After this lesson, you will be able to:

- Explain how exceptions from subtasks are propagated to the owner thread via `join()`.
- Distinguish fail-fast policies, needing at least one successful result, and collecting partial results.
- Preserve the original exception as the cause when translating technical errors into business exceptions of the parent task.
- Read `SUCCESS`, `FAILED`, and `UNAVAILABLE` states and access results or exceptions only when the state permits.
- Understand the role of `Joiner`, cancelling still-running tasks, and requiring subtasks to respond to interruption.
- Distinguish Java 26 sixth preview, Java 27 seventh preview, and the JDK 28 final API.

## 1. Error Boundary Between Child Tasks and the Parent Task

When the owner thread opens a `StructuredTaskScope`, it becomes the parent of subtasks created with `fork(...)`. Subtasks execute concurrently on separate threads; by default, the JDK uses virtual threads. The owner thread finishes its setup work, then calls `join()` to receive a collective outcome from the scope.

A subtask can:

- Complete successfully and return a value.
- Throw an exception or error.
- Have no available result because the scope was cancelled before the subtask completed or before it ran.

When a subtask fails, the exception does not jump directly onto the owner thread's call stack. `Joiner` observes the completion state, decides whether to cancel other subtasks, and produces the result or exception for `join()`. The owner receives the exception at `join()` and can translate it into a business-layer failure.

```text
Owner thread (parent task)
    │
    ├── fork() ──> Subtask A ──> succeeded
    │
    ├── fork() ──> Subtask B ──> IOException
    │
    ├── fork() ──> Subtask C ──> still running
    │
    └── join()
          │
          ├── Joiner applies completion/failure policy
          ├── may cancel Subtask C via interruption
          └── returns result or throws exception to owner
```

This is a key difference from launching independent tasks and letting them run in the background. A scope has a lifetime bound to the `try` block, and `close()` waits for child threads to terminate before the owner exits the scope.

## 2. Default Policy: Every Subtask Must Succeed

With `StructuredTaskScope.open()` and no `Joiner` argument, the default policy is equivalent to `Joiner.awaitAllSuccessfulOrThrow()`. The scope waits for all subtasks to succeed; if one subtask fails, the scope is cancelled and `join()` throws an exception.

Example of a profile page concurrently requiring user info and an order list:

```java
import java.util.List;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Subtask;

record User(String id, String name) {}
record Order(String id, long total) {}
record Profile(User user, List<Order> orders) {}

static Profile loadProfile(String userId)
        throws InterruptedException, ProfileLoadException {
    try (var scope = StructuredTaskScope.open()) {
        Subtask<User> user = scope.fork(() -> userService.find(userId));
        Subtask<List<Order>> orders =
                scope.fork(() -> orderService.findByUser(userId));

        // If a subtask fails, join() propagates the failure to the owner.
        scope.join();

        // Read results only after join() succeeds.
        return new Profile(user.get(), orders.get());
    } catch (StructuredTaskScope.FailedException e) {
        throw new ProfileLoadException(
                "Cannot load complete profile for user " + userId,
                e.getCause());
    }
}

final class ProfileLoadException extends Exception {
    ProfileLoadException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

The example above uses the Java 26 sixth preview API. When both subtasks succeed, the owner calls `get()` to retrieve data and construct `Profile`. If a subtask throws an exception, `join()` throws `StructuredTaskScope.FailedException`; the original exception is preserved in `getCause()`. The scope cancels the still-running subtask via interruption.

`Subtask.get()` may only be called after the owner has joined and the subtask is in state `SUCCESS`. If the subtask failed, use `exception()` after joining to retrieve the original exception. Never call `get()` on the failure branch.

### Translating Technical Failures into Parent Business Failures

Exceptions from the HTTP, database, or filesystem layer should generally not become the public contract of a service layer. The owner can preserve the cause while wrapping it in an exception describing the business operation:

```java
catch (StructuredTaskScope.FailedException e) {
    Throwable cause = e.getCause();

    if (cause instanceof java.io.IOException io) {
        throw new ProfileLoadException(
                "Profile service could not read data", io);
    }

    throw new ProfileLoadException(
            "Cannot complete profile request", cause);
}
```

Preserving the cause ensures logs, telemetry, and upper error handlers can still trace the root failure. Do not log only a message and drop the original exception; doing so loses the subtask failure's stack trace.

## 3. JDK 28 Final API: Propagating Failures via `ExecutionException` or Custom Exception

JDK 27 added a third type parameter `R_X` to `StructuredTaskScope<T, R, R_X extends Throwable>`. This parameter describes the exact exception that `join()` can throw. JEP 543 finalizes this API in JDK 28 without changing the API shape introduced in the seventh preview.

Under the JDK 28 default policy, `join()` throws `ExecutionException` if a subtask fails. The subtask's exception resides in `getCause()`:

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Subtask;

static Profile loadProfile(String userId)
        throws InterruptedException, ProfileLoadException {
    try (var scope = StructuredTaskScope.open()) {
        Subtask<User> user = scope.fork(() -> userService.find(userId));
        Subtask<List<Order>> orders =
                scope.fork(() -> orderService.findByUser(userId));

        scope.join();
        return new Profile(user.get(), orders.get());
    } catch (ExecutionException e) {
        throw new ProfileLoadException(
                "Cannot load complete profile for user " + userId,
                e.getCause());
    }
}
```

If you want `join()` to throw a custom business exception directly, use `Joiner.awaitAllSuccessfulOrThrow(Function)`:

```java
import java.util.List;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;
import java.util.concurrent.StructuredTaskScope.Subtask;

static Profile loadProfile(String userId)
        throws InterruptedException, ProfileLoadException {
    var joiner = Joiner.<Object, ProfileLoadException>
            awaitAllSuccessfulOrThrow(cause ->
                    new ProfileLoadException(
                            "Cannot load complete profile for user " + userId,
                            cause));

    try (var scope = StructuredTaskScope.open(joiner)) {
        Subtask<User> user = scope.fork(() -> userService.find(userId));
        Subtask<List<Order>> orders =
                scope.fork(() -> orderService.findByUser(userId));

        scope.join(); // Throws ProfileLoadException if any subtask fails.
        return new Profile(user.get(), orders.get());
    }
}
```

`Object` is the common result type of the scope so subtasks returning different types can be forked. `awaitAllSuccessfulOrThrow` fits when you need to retain individual subtask handles to read typed results after all succeed. The `Joiner`'s exception-mapping function should construct a new exception with the input exception as its cause.

## 4. One Failure Cancels the Remaining Subtasks

Fail-fast is the right policy when a result is meaningful only if every mandatory component succeeds. For example, a valid invoice cannot be generated if customer info or billing data is missing. When one subtask fails, continuing to wait for the others merely wastes resources.

When a scope is cancelled:

1. No new subtasks are accepted.
2. Unfinished subtasks are cancelled; running threads are interrupted.
3. `join()` wakes up with a result or exception according to the `Joiner` policy.
4. `close()` still waits for child threads to finish before the owner leaves the block.

Interrupt-based cancellation is a cooperative requirement. Every subtask should use interruptible APIs and exit promptly upon receiving the signal. Never swallow `InterruptedException` and keep looping or waiting on an un-interruptible operation. If a subtask uses a network client or driver with its own timeout, configure that timeout so scope closing time has a practical bound.

If multiple subtasks fail almost simultaneously, do not rely on completion order to assume which exception will definitely be chosen as the cause. Treat the reported exception as a representative cause of the failed join; if business logic requires aggregating all errors, use the partial-results collection policy described in the next section.

## 5. Partial Failures: Keeping Successful Results and Recording Failures

Not every subtask is mandatory. A dashboard can display account info and alerts even if product recommendations fail to load. In such cases, default fail-fast is too strict: a secondary failure would cancel the remaining work and prevent the owner from handling successful results as intended.

`Joiner.allUntil(_ -> false)` waits for every subtask to finish and returns the list of handles in fork order. The predicate always returns `false`, so it never asks to cancel the scope on failure. The owner inspects each subtask's state after `join()` and decides what to display.

The example below uses Java 26 sixth preview; `allUntil` and subtask states remain available in the JDK 28 final API:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;
import java.util.concurrent.StructuredTaskScope.Subtask;

record PartResult(String name, String content) {}
record PartFailure(String name, Throwable cause) {}
record Dashboard(List<PartResult> parts, List<PartFailure> failures) {}

static Dashboard loadDashboard() throws InterruptedException {
    try (var scope = StructuredTaskScope.open(
            Joiner.<PartResult>allUntil(subtask -> false))) {

        Subtask<PartResult> profile = scope.fork(() ->
                new PartResult("profile", profileService.loadSummary()));
        Subtask<PartResult> alerts = scope.fork(() ->
                new PartResult("alerts", alertService.loadRecent()));
        Subtask<PartResult> recommendations = scope.fork(() ->
                new PartResult("recommendations", recommendationService.load()));

        // allUntil(false) waits for subtasks to finish; owner retains handles below.
        scope.join();

        List<PartResult> successful = new ArrayList<>();
        List<PartFailure> failed = new ArrayList<>();

        collect("profile", profile, successful, failed);
        collect("alerts", alerts, successful, failed);
        collect("recommendations", recommendations, successful, failed);

        return new Dashboard(List.copyOf(successful), List.copyOf(failed));
    }
}

static void collect(
        String name,
        Subtask<PartResult> subtask,
        List<PartResult> successful,
        List<PartFailure> failed) {

    switch (subtask.state()) {
        case SUCCESS -> successful.add(subtask.get());
        case FAILED -> failed.add(new PartFailure(name, subtask.exception()));
        case UNAVAILABLE -> failed.add(new PartFailure(
                name, new IllegalStateException("Subtask has no result yet")));
    }
}
```

In this example, no timeout is configured and the predicate does not cancel the scope, so subtasks are awaited until completion. The `profile`, `alerts`, and `recommendations` variables hold handles so the owner can attach component names to errors. If there is a timeout or the scope is cancelled by another policy, `UNAVAILABLE` indicates no usable result is available.

Rules for reading states:

| State | Meaning | How to Handle |
|---|---|---|
| `SUCCESS` | Subtask completed successfully | Call `get()` to retrieve the result |
| `FAILED` | Subtask threw an exception/error or failed to start a thread | Call `exception()` to retrieve the cause |
| `UNAVAILABLE` | Result is unavailable, e.g., did not finish before scope was cancelled | Do not call `get()` or `exception()`; treat as missing data |

After collecting, the owner can return a dashboard missing some sections, record warnings by component name, or decide to fail the entire operation if a minimum data threshold is not met. Business policy resides in the owner; `Joiner` only decides when the scope continues or cancels and which handles are returned.

## 6. Choosing a Joiner by Business Requirement

| Policy | Joiner | Behavior on Failure |
|---|---|---|
| All subtasks mandatory, different result types | `awaitAllSuccessfulOrThrow()` or `open()` | Cancels remaining work and throws exception to owner |
| All subtasks mandatory, same result type | `allSuccessfulOrThrow()` | Cancels when one subtask fails; returns `List<T>` if all succeed |
| Only one successful result needed | `anySuccessfulOrThrow()` | Cancels remaining work when one succeeds; throws only if all fail |
| Want to collect successes and failures of each part | `allUntil(_ -> false)` | Waits for completion, returns list of `Subtask<T>` for owner to inspect states |
| Want to cancel upon reaching completion or failure threshold | `allUntil(predicate)` | Predicate decides when to cancel; must be safe for concurrent invocation |

Joiners returning a non-`null` result can spare the owner from manually tracking individual handles. If different result types are needed, read individual `Subtask` handles after joining or wrap result variants in a common type. Do not use `anySuccessfulOrThrow` if business logic requires aggregating all successful results; this Joiner stops as soon as one qualifying result arrives.

### Selective Error Translation Inside a Subtask

Some failures can be recovered with a default value. For example, if recommendations fail to load, return an empty list, while a profile failure must still fail the parent task. You can handle the specific error inside the Callable:

```java
Subtask<List<String>> recommendations = scope.fork(() -> {
    try {
        return recommendationService.load();
    } catch (java.io.IOException recoverable) {
        return List.of();
    }
});
```

In this case, the subtask completes successfully with the fallback value, so the default Joiner does not cancel the other subtasks. Handle only errors that business rules explicitly permit replacing with a fallback. Never catch all `Throwable`, never hide programming bugs, and never swallow interruption. If you need to display a warning that a fallback was used, return a result type carrying metadata such as `Result<T>(value, warning)` rather than treating degraded data as normal.

## 7. Using a Custom Joiner to Set a Cancellation Threshold

In systems reading data from multiple replicas, you may want to continue when one replica fails but stop once enough results arrive or failures exceed a threshold. `Joiner.allUntil(predicate)` supports cancellation decisions based on each completing subtask.

Example stopping after two replicas fail:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.StructuredTaskScope.Joiner;
import java.util.concurrent.StructuredTaskScope.Subtask;

AtomicInteger failures = new AtomicInteger();

var joiner = Joiner.<String>allUntil(subtask ->
        subtask.state() == Subtask.State.FAILED
                && failures.incrementAndGet() >= 2);
```

A Joiner's `onComplete` can be invoked concurrently from multiple threads. Therefore, counters must be thread-safe; never use a plain `int` and increment it directly from the predicate. When the predicate returns `true`, the scope cancels unfinished subtasks. The returned list may contain `UNAVAILABLE` for subtasks that had not finished or finished after the scope was cancelled.

If business logic requires at least two replicas to succeed, the predicate can similarly track the count of `SUCCESS` results. Define clear behavior for timeouts, when all replicas fail, and when the scope is cancelled before reaching the required count. `Joiner` is where concurrency policy lives; the owner remains responsible for interpreting states and building the business response.

## 8. Distinguishing Subtask Errors, `join()` Errors, and Timeouts

Not every exception at the parent means a subtask failed:

| Error Source | Where the Owner Receives It | How to Handle |
|---|---|---|
| Subtask Callable/Runnable throws exception | `join()` per Joiner policy; cause is preserved or subtask transitions to `FAILED` | Map to business error or collect partially |
| Owner thread interrupted while waiting | `join()` throws `InterruptedException` | Usually propagate interruption; do not merge into ordinary service failure |
| Scope timeout | Result/exception per Joiner and JDK version timeout configuration | Distinguish timeout from child service error |
| Failed to create thread for subtask | `fork()` may throw `RejectedExecutionException`; with some Joiners, handle may be `FAILED` | Treat as task-launch error; do not assume Callable ran |
| Error closing scope or structure violation | `close()` or scope API throws corresponding exception | Verify owner thread, scope order, and whether `join()` was called |

If `join()` throws `InterruptedException`, let the parent method declare and propagate it unless there is a clear business reason to handle it locally. If you must catch it without rethrowing, restore the interrupt status with `Thread.currentThread().interrupt()` before returning or transferring control. Do not wrap interruption into `ProfileLoadException` as though a remote service returned an error.

In Java 26, timeout is represented by `StructuredTaskScope.TimeoutException` and callback `Joiner.onTimeout()`. In the JDK 28 final API, timeout is represented via `StructuredTaskScope.CancelledByTimeoutException` as the cause of the exception thrown by the Joiner; the Joiner method is `timeout()`. When upgrading, keep timeout branches separate from subtask exceptions so root causes are not misattributed.

## 9. Lifecycle Constraints and Cancellation Safety

Several rules hold across all policies:

- Only the owner thread that opened the scope may call `fork()`, `join()`, and `close()`.
- Call `join()` after forking to obtain the scope's outcome; never read `get()` or `exception()` before the owner has joined.
- Do not fork additional subtasks after joining.
- Use `try`-with-resources so the scope always closes, even when the owner handles an exception.
- When a scope is cancelled, unfinished subtasks are interrupted; child code must respond to interruption and release resources.
- `close()` waits for child threads to finish. If a subtask gets stuck in a non-interruptible operation, closing the scope can block indefinitely.
- When using a timeout, remember it starts per scope configuration, and the Joiner decides the outcome of `join()` upon expiration.

Never use a scope as a mechanism to launch background tasks and leave them running. Child work must belong to the parent task's lifetime and terminate before the parent leaves the scope. If a task must live independently past the request, design a background-job component with its own lifecycle rather than keeping it inside the request's scope.

## 10. Preview Status and API Changes from Java 26 to JDK 28

Structured Concurrency has gone through multiple preview rounds. Status directly relevant to this module:

| JDK | JEP | Status | Notable Exception Differences |
|---|---|---|---|
| Java 26 | JEP 525 | 6th Preview | `join()` throws `StructuredTaskScope.FailedException`; timeout uses `TimeoutException` and `Joiner.onTimeout()` |
| Java 27 | JEP 533 | 7th Preview | Adds generic type `R_X`; Joiner declares `join()` exception type; defaults to `ExecutionException` and `CancelledByTimeoutException` |
| Java 28 | JEP 543 | Final | Preserves 7th preview API shape; `StructuredTaskScope` no longer requires enabling preview |

JDK 28 has integrated JEP 543 and finalized Structured Concurrency, though as of 27-11-2026 JDK 28 is still Early Access; GA is announced for 03-2027. Therefore, do not treat an EA build as a stable production runtime. Released GA builds of JDK 26 and JDK 27 still require enabling preview to use `StructuredTaskScope`.

When upgrading code from Java 26 to the JDK 28 final API, note:

- Change `catch (StructuredTaskScope.FailedException e)` to `catch (ExecutionException e)` when using the default Joiner, or declare a custom exception type via `R_X` and a matching Joiner.
- `StructuredTaskScope` has three type parameters `T, R, R_X` instead of two `T, R`.
- Timeout is reported via `CancelledByTimeoutException` as cause; the final API uses `Joiner.timeout()` instead of `onTimeout()`.
- `Joiner.awaitAll()` existed in the Java 26 preview but is gone in the final API. Use `Joiner.allUntil(_ -> false)` if you need to wait for all subtasks and obtain handles to inspect states.
- `Joiner.allUntil` remains a solid choice for collecting partial results; the predicate must be thread-safe because it can be called concurrently.

## 11. Compiling and Running by JDK

For code using Java 26 preview Structured Concurrency, both compiler and runtime must be JDK 26. Example:

```bash
javac --release 26 --enable-preview -Xlint:preview DashboardService.java
java --enable-preview DashboardService
```

With Java 27 seventh preview, use JDK 27 for both steps and keep `--enable-preview`:

```bash
javac --release 27 --enable-preview -Xlint:preview DashboardService.java
java --enable-preview DashboardService
```

With the final API in JDK 28, `--enable-preview` is not needed. However, at present use JDK 28 Early Access only for evaluation and upgrade testing; wait for the GA release and verify your deployment environment's support policy before using it in production.

If a project cannot yet use preview features and cannot upgrade to a JDK with the final API, do not expose preview `StructuredTaskScope` in production library contracts. Continue using the official concurrency APIs available in your target JDK with explicit Future management, task cancellation, and executor shutdown policies.

## 12. Practice Exercise

You are building a dashboard API with three parts: user profile, alerts, and recommendations. The profile is mandatory data; alerts and recommendations may be missing and the dashboard can still be displayed.

**Requirements:**

1. Create three subtasks running in parallel to load the three pieces of data.
2. Write a fail-fast version using `StructuredTaskScope.open()`; if the profile or any part fails, explain how the error travels through `join()` to the owner.
3. Write a partial-failure-tolerant version using `Joiner.allUntil(_ -> false)`; collect the `SUCCESS`, `FAILED`, and `UNAVAILABLE` states.
4. Preserve the original exception of each failed part and attach the data part's name to the failure report.
5. If the profile fails, throw business exception `DashboardUnavailableException`; if only alerts or recommendations fail, return the dashboard along with the list of missing parts.
6. Test cancelling the scope when two parts fail; use a thread-safe counter inside the predicate.
7. Test interrupting the owner thread during join and distinguish `InterruptedException` from subtask failures.
8. Compare Java 26 sixth preview code with the JDK 28 final API; explain the change from `FailedException` to `ExecutionException` or the exception type declared by `R_X`.

**Expected Outcomes:**

- The fail-fast version cancels remaining running subtasks on a mandatory failure and propagates the cause to the owner.
- The partial-failure version still collects successful results and records each part's failure.
- The owner never calls `get()` when state is not `SUCCESS`, nor `exception()` when state is not `FAILED`.
- Parent business exceptions preserve the original cause.
- Subtasks respond to interruption so `close()` does not hang on cancellation.
- Learners do not use `Joiner.awaitAll()` in code targeting the JDK 28 final API.

## References

- [JEP 525: Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525): status and API changes of Structured Concurrency in Java 26.
- [StructuredTaskScope — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): default fail-fast, `FailedException`, scope lifecycle, and handling causes.
- [StructuredTaskScope.Joiner — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html): `allSuccessfulOrThrow`, `anySuccessfulOrThrow`, `awaitAll`, `allUntil`, and thread-safety requirements.
- [StructuredTaskScope.Subtask.State — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.State.html): meanings of `SUCCESS`, `FAILED`, and `UNAVAILABLE`.
- [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): generic exception type changes and exception handling in Java 27.
- [StructuredTaskScope — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): `ExecutionException`, `R_X`, and error causes.
- [JEP 543: Structured Concurrency](https://openjdk.org/jeps/543): finalizing the API in JDK 28.
- [StructuredTaskScope — JDK 28 Early Access API](https://cr.openjdk.org/~alanb/sc-jdk28/api/java.base/java/util/concurrent/StructuredTaskScope.html) and [StructuredTaskScope.Joiner — JDK 28 Early Access API](https://cr.openjdk.org/~alanb/sc-jdk28/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html): final API, exception types, joiners, and collecting subtask states.
- [Structured Concurrency — Java SE 27 Core Libraries](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html): scope model, fork/join/close, and error handling.
