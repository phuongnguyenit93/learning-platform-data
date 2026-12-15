# Timeouts, Cooperative Cancellation, and Interruption

Structured concurrency groups subtasks belonging to the same task into a **StructuredTaskScope**. A scope has a clear owner, lifetime, and coordination policy. When a task fails, enough results have been obtained, a deadline expires, or the owner thread is interrupted, the scope can stop accepting new tasks and ask still-running tasks to finish via interruption.

This mechanism is **cooperative cancellation**. Java sends an interrupt signal to child threads; each task must respond to that signal and finish on its own. The JVM does not forcibly kill threads. Therefore, a timeout only determines when cancellation begins. When the scope finishes closing also depends on whether tasks stop properly.

In module **JAVA_VERSION_JAVA26**, Structured Concurrency is included in JDK 26 in its sixth preview under **JEP 525**. As of 27-11-2026, JDK 27 has continued the API in its seventh preview under **JEP 533**. This article covers shared timeout, cancellation, and interruption semantics, provides exact JDK 26 examples for the module content, and highlights differences to know when running on current JDK 27.

## 1. API Status and Which Version to Choose

Structured Concurrency remains a **preview API**, not yet a stable Java SE API. The classes and related types reside in module `java.base`, package `java.util.concurrent`. No incubator module is required, but preview must be enabled on both the compiler and the JVM.

| JDK | JEP | Status and Notable Changes |
|---|---|---|
| Java 19–20 | JEP 428, 437 | Incubator API; do not use old incubator examples as templates for the current API |
| Java 21–24 | JEP 453, 462, 480, 499 | Early preview rounds; the API underwent many changes |
| Java 25 | JEP 505 | Fifth preview; API design reorganized around `open`, `Joiner`, `fork`, `join`, `close` |
| Java 26 | JEP 525 | Sixth preview; adds timeout configuration and timeout handling via `Joiner.onTimeout()` |
| Java 27 | JEP 533 | Seventh preview; further changes API return/exception types and renames `Joiner.onTimeout()` to `Joiner.timeout()` |

Do not copy examples from older previews that use `ShutdownOnFailure`, `ShutdownOnSuccess`, `shutdown()`, `joinUntil(...)`, or `throwIfFailed()`. The current API uses `StructuredTaskScope.open(...)`, `Joiner`, `fork()`, `join()`, and `close()`. Read the documentation of the exact JDK you are compiling with before using preview examples or libraries.

## 2. Three Sources Triggering Cancellation

In the current API, a scope can be cancelled for three main reasons:

1. **Joiner policy:** The Joiner decides which outcome is sufficient to finish the work. For example, `allSuccessfulOrThrow()` cancels the scope when one task fails; `anySuccessfulOrThrow()` cancels remaining tasks once a successful result arrives.
2. **Scope timeout:** Configuration `withTimeout(Duration)` sets a time limit for the scope. When it expires before or while `join()` is waiting, the scope is cancelled.
3. **Closing the scope:** `close()`, typically called automatically by `try-with-resources`, cancels the scope if not already cancelled, interrupts unfinished tasks, and waits for them to terminate.

Cancelling the scope prevents starting additional tasks in the scope and sends interrupts to threads running unfinished tasks. The `isCancelled()` method indicates whether the scope has been or is being cancelled. A `true` value does not mean every child thread has received the interrupt or finished stopping; that process may still be underway.

There is no public `scope.cancel()` or `scope.shutdown()` method in the current API. Joiner policies, timeouts, and the `close()` lifecycle are the mechanisms controlling cancellation.

## 3. When Does the Scope Timeout Start?

In JDK 26, create a scope with timeout configuration as follows:

    Duration timeout = Duration.ofSeconds(3);

    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<String>allSuccessfulOrThrow(),
            config -> config.withTimeout(timeout))) {

        scope.fork(() -> fetchProfile());
        scope.fork(() -> fetchOrders());

        List<String> results = scope.join();
        return results;
    }

The timeout starts when the scope is opened, not when the program calls `join()`. Setup time, forking tasks, and waiting for results all come out of the same budget. If the timeout expires during the forking phase, tasks forked afterward may not be started; `join()` will process the outcome according to the timeout policy.

If the application has an absolute deadline as an `Instant`, compute the remaining duration before opening the scope:

    Duration remaining = Duration.between(Instant.now(), deadline);

    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<String>allSuccessfulOrThrow(),
            config -> config.withTimeout(remaining))) {
        // fork subtasks
        // join
    }

Compute the deadline at the proper coordination layer so nested work shares the remaining time budget, instead of each layer starting a full new timeout on its own.

A scope timeout is not a hard kill. Upon expiration, the scope is cancelled and interrupts unfinished tasks. `join()` returns a result or throws an exception according to the Joiner; afterward, `close()` still must wait for all child threads to terminate. If a task ignores interruption or gets stuck in an un-interruptible operation, scope closing time can exceed the deadline by a long margin, or even indefinitely.

## 4. Handling Timeouts in JDK 26

In JDK 26, `StructuredTaskScope.Joiner` has an `onTimeout()` method. The default implementation throws `StructuredTaskScope.TimeoutException`. Therefore, with the standard `allSuccessfulOrThrow()` Joiner, when a timeout occurs, `join()` throws `StructuredTaskScope.TimeoutException`.

Complete example:

    import java.time.Duration;
    import java.util.List;
    import java.util.concurrent.StructuredTaskScope;

    public class ScopeTimeout26 {

        static String fetchProfile() throws InterruptedException {
            Thread.sleep(500);
            return "profile";
        }

        static String fetchOrders() throws InterruptedException {
            Thread.sleep(5000);
            return "orders";
        }

        static List<String> loadDashboard() throws InterruptedException {
            Duration timeout = Duration.ofSeconds(2);

            try (var scope = StructuredTaskScope.open(
                    StructuredTaskScope.Joiner.<String>allSuccessfulOrThrow(),
                    config -> config.withTimeout(timeout))) {

                scope.fork(ScopeTimeout26::fetchProfile);
                scope.fork(ScopeTimeout26::fetchOrders);

                return scope.join();
            }
        }

        public static void main(String[] args) {
            try {
                System.out.println(loadDashboard());
            } catch (StructuredTaskScope.TimeoutException e) {
                System.out.println("Dashboard exceeded allowed time");
            } catch (StructuredTaskScope.FailedException e) {
                System.out.println("A task failed: " + e.getCause());
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                System.out.println("Calling thread was interrupted");
            }
        }
    }

Compile and run with JDK 26:

    javac --enable-preview --release 26 -encoding UTF-8 -d out src/ScopeTimeout26.java
    java --enable-preview -cp out ScopeTimeout26

In this example, the profile-fetching task can finish before the deadline, whereas fetching orders takes longer. When the timeout expires, the scope cancels the orders task. The default Joiner handles timeout by throwing `TimeoutException`; upon exiting the `try` block, `close()` waits for the interrupted task to actually finish.

### Returning Already Available Results on Timeout

Not every application needs to fail completely on timeout. JDK 26 lets a Joiner customize timeout handling. If `onTimeout()` does not throw an exception, `join()` proceeds to call `result()`; the Joiner can return results of tasks that finished before the deadline.

The built-in `allUntil(predicate)` Joiner can return a list of `Subtask` handles. When the scope is cancelled or expires, unfinished tasks have state `UNAVAILABLE`; only call `get()` on tasks in state `SUCCESS`.

    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<String>allUntil(
                    subtask -> false
            ),
            config -> config.withTimeout(Duration.ofSeconds(2)))) {

        scope.fork(() -> fetchProfile());
        scope.fork(() -> fetchOrders());

        List<StructuredTaskScope.Subtask<String>> subtasks = scope.join();

        for (var subtask : subtasks) {
            if (subtask.state() == StructuredTaskScope.Subtask.State.SUCCESS) {
                System.out.println(subtask.get());
            }
        }
    }

A partial-result policy must be designed explicitly. Do not treat a list missing elements as full success; the caller needs to know which data is missing and decide whether business processing can proceed with it.

## 5. Interruption Is a Request to Stop

Java does not forcibly terminate a running thread. When a scope is cancelled, it calls `interrupt()` on threads executing unfinished tasks. This is a request for code inside the thread to proactively finish its work and release resources.

Some waiting operations can respond directly by throwing `InterruptedException`, for example:

- `Thread.sleep(...)`
- `Object.wait(...)`
- `Thread.join(...)`
- Certain queue-taking or lock-waiting operations in concurrency APIs
- I/O operations on an `InterruptibleChannel` may close the channel and throw `ClosedByInterruptException`

If a task performs CPU-bound computation or calls an API that does not automatically respond to interruption, it should check the interrupt status at safe points:

    static long calculate(long limit) throws InterruptedException {
        long total = 0;

        for (long i = 0; i < limit; i++) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Subtask was cancelled");
            }

            total += expensiveStep(i);
        }

        return total;
    }

`isInterrupted()` reads the status without clearing it. Conversely, `Thread.interrupted()` both checks and clears the current thread's interrupt status; use it only when that behavior is genuinely needed. For long loops, check at work boundaries where stopping is safe so overly frequent checks do not hurt performance.

## 6. Writing Subtasks to Stop Cooperatively and Release Resources

If a task uses interruptible operations, let `InterruptedException` propagate out of the Callable after cleanup completes:

    static String loadRemoteData() throws InterruptedException {
        try {
            Thread.sleep(10_000);
            return "remote-data";
        } finally {
            releaseTemporaryResource();
        }
    }

When the scope cancels the task, `sleep` throws `InterruptedException`. The `finally` block still runs to release resources, and then the thread terminates. For HTTP clients, sockets, or other resources, use APIs with timeouts or suitable close/cancel capabilities; never let a task get stuck in an un-interruptible call.

If you need to catch `InterruptedException` to clean up, rethrow the exception after cleanup:

    static Result perform() throws InterruptedException {
        try {
            return blockingOperation();
        } catch (InterruptedException e) {
            cleanup();
            throw e;
        }
    }

If the current layer cannot throw `InterruptedException` and must convert it into another exception, restore the interrupt status before throwing:

    try {
        performBlockingWork();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException("Operation interrupted", e);
    }

Do not catch `InterruptedException` and ignore it to continue work as if nothing happened. Operations throwing `InterruptedException` usually have already cleared the interrupt status; if you ignore the exception, upper layers may no longer see the cancellation request.

## 7. Interruption of the Owner Thread and Child Threads

Distinguish two cases:

| Case | Behavior |
|---|---|
| Child thread cancelled by scope | Receives interrupt; task must respond and finish |
| Owner thread interrupted while calling `join()` | `join()` throws `InterruptedException`; owner's interrupt status is cleared when the exception is thrown |
| Owner lets `InterruptedException` exit the `try` block | `close()` cancels the scope, interrupts remaining tasks, and waits for them to finish |
| Owner catches the exception and continues in the scope | `join()` may be called again because the previous call ended with `InterruptedException`; decide clearly whether you truly want to keep waiting |
| Owner interrupted while `close()` is waiting | `close()` continues waiting for all child threads to finish, then returns with interrupt status set |

Example of handling interruption in the owner:

    static List<String> loadAll() throws InterruptedException {
        try (var scope = StructuredTaskScope.open(
                StructuredTaskScope.Joiner.<String>allSuccessfulOrThrow())) {

            scope.fork(() -> fetch("profile"));
            scope.fork(() -> fetch("orders"));

            return scope.join();
        }
    }

If the upper-layer method can propagate `InterruptedException`, declare `throws InterruptedException` and let the exception bubble up. If it must be converted to another exception, restore the interrupt status before converting as shown in the previous section.

In JDK 26, `join()` can be called again if the previous call was interrupted. This helps when interruption is only transient and the application has a policy to keep waiting. However, if interruption means the caller requested to cancel the request, the simpler and clearer approach is to let the exception exit the `try` block; `close()` will cancel the remaining tasks.

## 8. `close()` Is Not an Instant Stop Command

`close()` is the point that guarantees child tasks do not outlive the scope. When closing, the scope:

1. Cancels the scope if it has not already been cancelled.
2. Prevents starting any additional tasks.
3. Interrupts threads executing unfinished tasks.
4. Waits for all those threads to terminate before allowing the owner thread to continue.

This prevents thread leaks: a child task cannot silently keep running after parent work has left the scope. Yet it also means `close()` can wait a long time if a task does not respond to interrupts.

Do not treat a scope timeout as a guarantee that the method will return after exactly N seconds. The timeout triggers cancellation after N seconds; cleanup time is still needed. If a task gets stuck in a library or I/O that does not support interruption, configure an individual timeout for that operation, close the associated resource upon cancellation, or replace it with an API that supports real cancellation.

Nor should you skip `join()` after forking. The API requires the owner to call `join()` to obtain the outcome; `close()` will close and cancel the scope, but throws `IllegalStateException` after closing if the owner forked without attempting to join.

## 9. Using `isCancelled()` During a Long Forking Phase

Some workloads create many subtasks over a list. While the owner is still forking, a subtask might fail or a timeout might cause the scope to be cancelled. `isCancelled()` lets the owner stop spawning unnecessary extra work:

    try (var scope = StructuredTaskScope.open()) {
        for (var item : items) {
            if (scope.isCancelled()) {
                break;
            }

            scope.fork(() -> process(item));
        }

        scope.join();
    }

`isCancelled()` only observes state; it does not cancel the scope itself. When it returns `true`, some child threads may not have received the interrupt or finished yet. Do not use this value as a check that every task has stopped.

## 10. Key Differences When Moving from JDK 26 to JDK 27

JDK 27 is the current release as of 27-11-2026 and continues Structured Concurrency in its seventh preview under JEP 533. The principles of timeouts, cooperative cancellation, interruption, and `close()` waiting for tasks to finish remain the same. However, the API and exceptions changed; do not compile JDK 26 code verbatim with JDK 27.

| Aspect | JDK 26 — JEP 525, Preview 6 | JDK 27 — JEP 533, Preview 7 |
|---|---|---|
| StructuredTaskScope type | `StructuredTaskScope<T,R>` | `StructuredTaskScope<T,R,R_X extends Throwable>` |
| Timeout configuration | `open(joiner, config -> config.withTimeout(duration))` | Adds `open(config -> config.withTimeout(duration))` |
| Joiner timeout callback | `onTimeout()` | `timeout()` |
| Timeout with default Joiner | `StructuredTaskScope.TimeoutException` | `ExecutionException` with cause `StructuredTaskScope.CancelledByTimeoutException` |
| Subtask error with default Joiner | `StructuredTaskScope.FailedException` | `ExecutionException` |
| API still preview | Yes | Yes |

Example configuring timeout with JDK 27's default Joiner:

    import java.time.Duration;
    import java.util.concurrent.ExecutionException;
    import java.util.concurrent.StructuredTaskScope;

    static void runTasks() throws InterruptedException {
        try (var scope = StructuredTaskScope.<String>open(
                config -> config.withTimeout(Duration.ofSeconds(3)))) {

            scope.fork(() -> fetch("profile"));
            scope.fork(() -> fetch("orders"));

            scope.join();

        } catch (ExecutionException e) {
            if (e.getCause()
                    instanceof StructuredTaskScope.CancelledByTimeoutException) {
                System.out.println("Scope timed out");
            } else {
                System.out.println("Subtask failed: " + e.getCause());
            }
        }
    }

In JDK 27, a custom Joiner decides the timeout outcome via `timeout()`. If the outcome is an exception, the API adds `CancelledByTimeoutException` as the cause. Therefore, when upgrading JDKs, check the exception types of `join()`, the generic types of `StructuredTaskScope`, and the timeout callback name before editing code.

## 11. Compiling for the Right Preview Release

Structured Concurrency is a preview API in both JDK 26 and JDK 27. `--add-modules` is not needed because the API is in `java.base`; you must use the matching JDK release in both compiler and runtime.

For the JDK 26 example:

    javac --enable-preview --release 26 -encoding UTF-8 -d out src/ScopeTimeout26.java
    java --enable-preview -cp out ScopeTimeout26

For the JDK 27 example:

    javac --enable-preview --release 27 -encoding UTF-8 -d out src/ScopeTimeout27.java
    java --enable-preview -cp out ScopeTimeout27

The `--enable-preview` flag must be present in both steps. Class files depending on JDK 26 preview cannot be run on JDK 27 simply by adding the preview flag; recompile for the target release and update the code for that release's API.

When using an IDE or build tool, check the JDK separately for the compiler, test worker, and application runner. Enabling preview only in the compiler while forgetting the JVM running tests will fail when loading classes that depend on preview features.

## 12. Design Mistakes to Avoid

- **Catching and ignoring InterruptedException:** loses the cancellation signal and can make `close()` wait a very long time.
- **Using tasks with no stopping point:** CPU-bound loops that do not check interrupts or blocking APIs without timeouts can prevent a scope from closing.
- **Treating timeout as a hard deadline:** timeout initiates cancellation, while cleanup duration still depends on the tasks.
- **Spawning threads outside the scope for child work:** those threads do not belong to the scope's lifetime and can outlive scope closing.
- **Using APIs from older previews:** types like `ShutdownOnFailure`, `ShutdownOnSuccess`, `shutdown()`, or `joinUntil()` in older articles are not the current API pattern.
- **Calling get() before join():** Subtask outcomes must only be read after the owner has joined and the subtask completed successfully.
- **Using isCancelled() as confirmation that all tasks stopped:** cancelled state may be recorded before all child threads are interrupted or terminated.

## 13. Pre-Production Checklist

1. Choose the exact JDK release and verify which preview round Structured Concurrency is in.
2. Set the scope timeout according to the budget of the overall work, measured from when the scope opens.
3. Choose a Joiner matching the requirement: all succeed, first success, or accepting partial results.
4. Ensure all tasks can respond to interruption.
5. For I/O operations, set timeouts or provide a mechanism to close/cancel resources.
6. Use `finally` or try-with-resources inside subtasks for cleanup.
7. Let InterruptedException propagate or restore interrupt status when translating to another exception.
8. Always close scopes with try-with-resources and call join after forking.
9. Measure scope closing duration under cancellation conditions to detect uncooperative tasks.
10. When upgrading from JDK 26 to JDK 27, update the Joiner timeout callback and exception mapping.

## Official Documentation

- [JEP 525 — Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525): scope of Structured Concurrency changes in JDK 26.
- [Java SE 26 API — StructuredTaskScope](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): contract of `open`, `fork`, `join`, `isCancelled`, `close`, and timeout.
- [Java SE 26 API — StructuredTaskScope.Joiner](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html): Joiner policies, `onTimeout()`, `allUntil()`, and partial results.
- [Java SE 26 API — StructuredTaskScope.Configuration](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Configuration.html): configuring timeouts with `withTimeout(Duration)`.
- [Java SE 26 API — Thread Interruption](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Thread.html): meaning of interrupt status, `InterruptedException`, `isInterrupted()`, and `Thread.interrupted()`.
- [Oracle — Structured Concurrency, Java SE 26 Core Libraries](https://docs.oracle.com/en/java/javase/26/core/structured-concurrency.html): workflow for using scope, join, and close.
- [JEP 533 — Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): subsequent API changes in JDK 27.
- [Java SE 27 API — StructuredTaskScope](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): current API, timeout, cancellation, interruption, and `close()`.
- [Java SE 27 API — StructuredTaskScope.Joiner](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html): `timeout()` callback, result policies, and Joiner exceptions in the seventh preview.
- [Java SE 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): confirms Structured Concurrency is seventh preview under JEP 533.

As of 27-11-2026, Structured Concurrency remains a preview API. The principles to preserve are that timeout initiates cancellation, interruption is only a cooperative request, tasks must stop themselves, and `close()` waits for all tasks to finish. Use the exact API of JDK 26 or JDK 27 and do not rely on examples from older previews.
