# Testing Cancellation, Unresponsive Tasks, and Work Leaks

Structured concurrency groups subtasks into a scope with an explicit lifetime. In Java 26, `StructuredTaskScope` can cancel still-running tasks when a task fails, when the `Joiner` policy has enough results, when a timeout expires, or when the scope is closed. Cancellation is delivered to task threads via interrupts.

A critical point to test carefully is that **interrupt is only a cooperative request to stop**. `StructuredTaskScope.close()` always waits for subtasks to finish, even when the scope has been cancelled. A task that ignores interrupts or gets stuck in an un-interruptible operation can cause `close()` to wait indefinitely. Structured concurrency prevents tasks forked inside the scope from silently outliving the scope, yet it cannot automatically manage threads or work that a task spawns outside the scope.

This article uses the JDK 26 API, where Structured Concurrency remains in its sixth preview (JEP 525). The final section documents changes in JDK 27 and the standardization status of JDK 28 so you avoid carrying old preview code into newer versions.

## 1. The Lifecycle That Must Be Tested

A scope is opened by an owner thread, usually in `try`-with-resources. The owner calls `fork()` to run subtasks, calls `join()` to receive results or errors, and then closes the scope. The `fork`, `join`, and `close` operations belong to the owner; subtasks must not control the parent's scope directly.

```mermaid
flowchart TD
    A["Owner opens StructuredTaskScope"] --> B["fork subtasks"]
    B --> C["join waits for outcome"]
    C --> D{"Result / event"}
    D -->|"All succeed"| E["Return result"]
    D -->|"One task fails"| F["Cancel running tasks"]
    D -->|"Joiner meets condition"| F
    D -->|"Timeout"| F
    E --> G["close"]
    F --> G
    G --> H["Interrupt unfinished tasks"]
    H --> I["Wait for all threads in scope to terminate"]
    I --> J["Owner continues"]
```

With the default `StructuredTaskScope.open()`, the scope uses the `awaitAllSuccessfulOrThrow` policy: wait for every task to succeed; if one task fails, cancel the remaining tasks and `join()` throws `StructuredTaskScope.FailedException`. Commonly used policies:

| Joiner in JDK 26 | Completion Condition | Outcome |
|---|---|---|
| `awaitAllSuccessfulOrThrow()` | All succeed or one task fails | `null` if all succeed; cancels scope and throws `FailedException` on error |
| `allSuccessfulOrThrow()` | All succeed or one task fails | `List<T>` results in fork order; cancels scope and throws `FailedException` on error |
| `anySuccessfulOrThrow()` | First task succeeds or all fail | Returns first successful result and cancels remaining tasks; throws `FailedException` if all fail |
| `awaitAll()` | All tasks finish | Does not automatically cancel scope and does not throw task errors via `join()` |

Choose a Joiner according to business completion criteria. Do not use `awaitAll()` if the requirement is to immediately cancel remaining tasks when one task fails.

## 2. Testing That a Failing Task Cancels Another Task

A solid test needs to verify three things: the slow task actually started, it received an interrupt when the other task failed, and it terminated before the scope finished closing. Use `CountDownLatch` for coordination rather than relying on `Thread.sleep()` and arbitrary timing.

The example below uses the JDK 26 API:

```java
import java.io.IOException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

static void failureCancelsSibling() throws InterruptedException {
    var siblingStarted = new CountDownLatch(1);
    var siblingInterrupted = new AtomicBoolean();
    var siblingFinished = new AtomicBoolean();

    try (var scope = StructuredTaskScope.open()) {
        scope.fork(() -> {
            siblingStarted.countDown();
            try {
                // Simulate a task waiting on interruptible I/O.
                new CountDownLatch(1).await();
                return "unexpected";
            } catch (InterruptedException e) {
                siblingInterrupted.set(true);
                throw e;
            } finally {
                siblingFinished.set(true);
            }
        });

        scope.fork(() -> {
            if (!siblingStarted.await(2, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Slow task did not start");
            }
            throw new IOException("Intentional failure for testing");
        });

        scope.join();
        throw new AssertionError("join() must report the subtask failure");
    } catch (StructuredTaskScope.FailedException e) {
        if (!(e.getCause() instanceof IOException)) {
            throw e;
        }
    }

    // close() waited for tasks in the scope to terminate before reaching here.
    if (!siblingInterrupted.get() || !siblingFinished.get()) {
        throw new AssertionError("Sibling task did not stop properly");
    }
}
```

The second task throws `IOException` only after the latch confirms the first task has started. The default Joiner cancels the scope upon detecting the failure; the thread waiting in `await()` receives `InterruptedException`, runs `finally`, and terminates. `join()` throws `FailedException` with the original error in `getCause()`. Then `close()` waits for the thread to finish before the owner proceeds.

Do not check `scope.isCancelled()` alone. That method can return `true` while the scope is in the middle of cancelling, before all threads receive the interrupt or terminate. The test must verify that the task ran its cleanup and exited.

## 3. Testing Scope-Wide Timeout

JDK 26 allows setting a timeout in the scope configuration using `withTimeout(Duration)`. The clock starts when the scope is opened, not when `join()` begins. Thus, scope creation time and the forking phase also consume the deadline.

```java
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

static void timeoutCancelsTasks() throws InterruptedException {
    var started = new CountDownLatch(1);
    var interrupted = new AtomicBoolean();
    var finished = new AtomicBoolean();
    boolean taskStarted = false;

    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<String>allSuccessfulOrThrow(),
            config -> config.withTimeout(Duration.ofSeconds(2)))) {

        scope.fork(() -> {
            started.countDown();
            try {
                new CountDownLatch(1).await();
                return "too late";
            } catch (InterruptedException e) {
                interrupted.set(true);
                throw e;
            } finally {
                finished.set(true);
            }
        });

        taskStarted = started.await(1, TimeUnit.SECONDS);
        scope.join();
        throw new AssertionError("join() must time out");
    } catch (StructuredTaskScope.TimeoutException expected) {
        // Default timeout cancels the scope and interrupts unfinished tasks.
    }

    if (!taskStarted || !interrupted.get() || !finished.get()) {
        throw new AssertionError("Task did not finish cleanup after timeout");
    }
}
```

In this example, `allSuccessfulOrThrow()` uses the default `onTimeout()` behavior: throwing `StructuredTaskScope.TimeoutException`. JDK 26 also lets a custom Joiner handle timeout without throwing an exception to return partial results from already-completed tasks. Use partial results only when business rules explicitly define missing data as acceptable.

A scope timeout is not a forced timeout for each individual I/O operation. It triggers cancellation and sends interrupts. If a task does not respond to interrupts, `join()` may report a timeout yet `close()` still must wait for that task to terminate.

## 4. Writing Tasks That Can Stop Safely

Subtasks should use interruptible waiting APIs, check stop signals in long loops, and close resources in `finally` or `try`-with-resources. When catching `InterruptedException`, there are two common ways to handle it:

- Clean up and rethrow the exception so the thread exits. This fits a subtask's `Callable` because `call()` allows throwing exceptions.
- If the current layer cannot throw `InterruptedException`, restore the interrupt status with `Thread.currentThread().interrupt()` before returning or throwing another exception.

Example:

```java
import java.io.IOException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

static String fetchReport(HttpClient client, HttpRequest request)
        throws IOException, InterruptedException {
    // send() is interruptible; InterruptedException propagates up from the subtask.
    HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString());
    return response.body();
}
```

If using an I/O API or third-party library that does not respond to interrupts, use that API's own timeout, a cancellation token if supported by the library, or close the blocking resource from a clearly designed management mechanism. Do not assume every blocking method automatically stops when its thread is interrupted.

When catching an interrupt that must be converted into an unchecked exception:

```java
try {
    performInterruptibleOperation();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Task requested to stop", e);
}
```

Do not swallow `InterruptedException` and keep running as though no cancellation request occurred. Doing so forces the Joiner and `close()` to wait on a task that was already asked to stop.

## 5. Testing a Task That Ignores Interrupts

This case requires dedicated testing because it exposes an important limit of structured concurrency. An uncooperative task can ignore interrupts:

```java
static void nonCooperativeTask() {
    while (true) {
        try {
            Thread.sleep(1_000);
        } catch (InterruptedException ignored) {
            // Anti-pattern: swallow interrupt and continue loop.
        }
    }
}
```

This snippet is intentionally broken and must not be run inside the normal test suite JVM. When the scope times out or is cancelled, the thread receives an interrupt yet continues looping. `close()` waits for that thread to finish and may therefore never return.

To test this scenario, run the case in **a child JVM process** watched by a watchdog in the parent process. Set a wait limit for the child process; if it expires, the parent process terminates the child process via OS mechanisms. Never run an infinite task inside the same test JVM hoping `close()` or a scope timeout can forcibly stop it. Java has no safe mechanism to arbitrarily force-stop a running thread.

Beyond intentionally ignoring interrupts, test for other points that can delay task termination:

- Waiting to acquire a `synchronized` monitor, because monitor entry does not respond to interrupts like `wait()` or `sleep()`.
- Native or third-party libraries making blocking calls without timeout/cancellation.
- Long CPU loops that do not check interrupt status or a stop condition.
- Cleanup waiting on another resource that itself is not released upon cancellation.
- A task holding a lock while performing long I/O, preventing other cleanup tasks from making progress.

Never use `Thread.stop()` to work around these cases. Fix the task's shutdown protocol, bound blocking operations with timeouts, and ensure resources can be released along a deterministic control path.

## 6. Detecting Work Escaping the Scope

A scope manages only the threads created by `scope.fork(...)`. If a subtask spawns another thread or submits work to a shared executor and returns, that work does not automatically become a subtask of the scope:

```java
scope.fork(() -> {
    Thread.startVirtualThread(this::rebuildSearchIndex);
    return "submitted rebuild work";
});
```

The forked subtask finishes right after returning the string, so the scope can close successfully while `rebuildSearchIndex()` keeps running. The new task is not inside the scope tree and is not automatically interrupted when the parent scope is cancelled. The same issue occurs with `executor.submit(...)`, asynchronous callbacks, or an external queue system.

If child work must finish together with the parent request, open a nested scope inside the subtask and join it before the parent subtask returns:

```java
static String buildResponse() throws InterruptedException {
    try (var scope = StructuredTaskScope.<String>open()) {
        var user = scope.fork(MyService::loadUser);
        var orders = scope.fork(MyService::loadOrders);

        scope.join();
        return user.get() + " | " + orders.get();
    }
}

static String handleRequest() throws InterruptedException {
    try (var scope = StructuredTaskScope.<String>open()) {
        var response = scope.fork(() -> buildResponse());
        scope.join();
        return response.get();
    }
}
```

The inner scope closes before the parent subtask finishes. Consequently, `buildResponse()`'s tasks belong to a child branch of the request-handling scope and do not escape the request's lifetime.

Not all work has to live with the request. If a task is intentionally handed off to run in the background after the request finishes, transfer ownership to a long-lived component responsible for managing queues, retries, cancellation, shutdown, and status observability. Never let a subtask silently spawn background work with no owner.

## 7. Verifying the Scope Closes Properly

`close()` has three behaviors that need testing:

1. If the scope is not yet cancelled, `close()` cancels the scope and interrupts unfinished tasks.
2. `close()` waits for all threads in the scope to terminate before the owner continues.
3. If tasks were forked yet the owner did not call `join()`, `close()` still closes the scope and then throws `IllegalStateException`.

Therefore, always call `join()` after the forking phase in normal control flow, even if the result is not needed. If the `try` body throws an exception before calling `join()`, `close()` attempts to cancel and wait for tasks; an exception from `close()` may also surface during block exit. Design control flow so the scope's outcome is observed and errors are handled explicitly.

Lifecycle tests should verify:

- Every forked task terminates before the method owning the scope returns.
- When one task fails or times out, the remaining tasks receive a stop request.
- `finally` blocks and `AutoCloseable.close()` on resources inside subtasks execute.
- No unmanaged threads, callbacks, or futures keep running after the parent scope closes.
- The owner calls `fork`, `join`, `close`, and reads `Subtask.get()` only in the proper order and on the right thread.

## 8. Observing Still-Running Tasks with Thread Dumps

Structured concurrency provides a tree of scopes and child threads to aid observability. Name scopes and thread factories when tracing is needed:

```java
var factory = Thread.ofVirtual().name("checkout-", 0).factory();

try (var scope = StructuredTaskScope.open(
        StructuredTaskScope.Joiner.awaitAllSuccessfulOrThrow(),
        config -> config.withName("checkout").withThreadFactory(factory))) {
    scope.fork(this::loadCart);
    scope.fork(this::loadProfile);
    scope.join();
}
```

While the application is running, take a JSON thread dump:

```bash
jcmd <PID> Thread.dump_to_file -format=json threads.json
```

JSON thread dumps show thread containers, parent/child relationships, and threads forked within a scope. When investigating hung work, look for surviving scopes, where the owner is waiting, what state subtasks are in, and their stack traces. If work is still running outside the expected scope container, check directly created threads or external executors.

A thread dump is a point-in-time snapshot; it does not prove a leak by itself. Take multiple dumps spaced over an interval, compare surviving threads/containers, and correlate logs of fork, cancel, cleanup, and completion timestamps.

## 9. API Versions and Changes to Know

Structured concurrency remains a preview feature in JDK 26 and JDK 27. Older APIs changed across preview rounds; do not use examples from JDK 21–25 without checking them against the JDK you are compiling with.

| Version | Status | API and Error Handling |
|---|---|---|
| JDK 26 | JEP 525, Sixth Preview | `StructuredTaskScope<T,R>`; `join()` may throw `FailedException` or `StructuredTaskScope.TimeoutException`; `Joiner.onTimeout()` handles timeout; `allSuccessfulOrThrow()` returns `List<T>` |
| JDK 27 | JEP 533, Seventh Preview | `StructuredTaskScope<T,R,R_X>`; default `join()` failures wrapped in `ExecutionException`; timeout has `CancelledByTimeoutException` as cause; `Joiner.timeout()` replaces `onTimeout()` |
| JDK 28 | JEP 543, official API integrated into mainline | API keeps JDK 27 shape; removes `--enable-preview` requirement when using JDK 28 builds with JEP 543 |

Several changes when moving from JDK 26 to JDK 27:

- `StructuredTaskScope` and `Joiner` gain the `R_X` type parameter, representing the exception type `join()` may throw.
- `FailedException` is no longer the standard scope exception type; default Joiners use `ExecutionException`, with the root cause in `getCause()`.
- `StructuredTaskScope.TimeoutException` is replaced by `CancelledByTimeoutException` as the cause of the `join()` exception.
- Callback `Joiner.onTimeout()` is replaced by the `Joiner.timeout()` method to produce a result or exception upon expiration.
- JDK 27 adds the `StructuredTaskScope.open(configOperator)` overload to use the default policy along with timeout/name/thread factory configuration.

As of 27/11/2026, JDK 28 has not reached GA. JEP 543 integrated the official API into the JDK 28 development branch without changing the API relative to JDK 27. Thus, you can test the stable API on JDK 28 early-access builds containing JEP 543; on JDK 27 GA, preview must still be enabled. Code compiled with JDK 26 or JDK 27 preview must be recompiled on the target JDK.

To test strictly on JDK 26, enable preview at both compile and run steps:

```bash
javac --release 26 --enable-preview -d out src/StructuredCancellationCheck.java
java --enable-preview -cp out StructuredCancellationCheck
```

On JDK 27, change the release level to `27` and keep preview enabled:

```bash
javac --release 27 --enable-preview -d out src/StructuredCancellationCheck.java
java --enable-preview -cp out StructuredCancellationCheck
```

With a JDK 28 early-access build that integrates JEP 543, compile and run against the official API without enabling preview:

```bash
javac -d out src/StructuredCancellationCheck.java
java -cp out StructuredCancellationCheck
```

Do not mix JDK 26 examples using `FailedException`/`TimeoutException` with JDK 27/28 examples using `ExecutionException`/`CancelledByTimeoutException`. Choose the exact API documentation of the JDK used to compile and run.

## 10. Pre-Production Testing Checklist

1. Test the happy path: every subtask completes and the owner reads results after `join()`.
2. Force one subtask to fail with a controlled error; verify the Joiner cancels remaining tasks.
3. Use a latch to confirm the slow task has started before triggering failure or timeout.
4. Verify tasks respond to interrupts, run cleanup, and terminate before the scope finishes closing.
5. Test timeout with a finite duration; confirm `join()` reports the exact error type of the target JDK.
6. Run a separate child process to test a task intentionally ignoring interrupts; put a watchdog in the parent process.
7. Hunt for work escaping the scope via `Thread.startVirtualThread`, callbacks, or external executors.
8. Verify all resources are closed when tasks succeed, fail, are cancelled, or time out.
9. Capture a JSON thread dump when a scope hangs; inspect container relationships and stack traces.
10. Recompile on the target JDK and verify code uses the exact preview/API status.

## 11. Key Points to Remember

- A Joiner, failure, or timeout can cancel a scope; cancellation sends interrupts to unfinished tasks.
- `close()` always waits for threads in the scope to finish. A task ignoring interrupts can make `close()` wait indefinitely.
- `isCancelled()` only indicates the scope is being or has been cancelled, not that every task has stopped.
- Use latches/barriers to test ordering and state; avoid using `sleep()` as a synchronization mechanism.
- Do not spawn threads or submit work to an external executor if that work must finish with the scope.
- Use nested scopes for sub-work that needs to share the same lifetime; transfer background work to a long-lived owner when business logic requires it.
- Observe the scope tree with JSON thread dumps and compare multiple snapshots when investigating still-running tasks.
- JDK 26 is sixth preview; JDK 27 is seventh preview with exception/API changes; JDK 28 has integrated the official API but is not yet GA as of 27/11/2026.

## References

- [Java SE 26 API: `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [Java SE 26 API: `StructuredTaskScope.Joiner`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html)
- [Java SE 26 Core Libraries: Structured Concurrency](https://docs.oracle.com/en/java/javase/26/core/structured-concurrency.html)
- [JEP 525: Structured Concurrency (Sixth Preview), JDK 26](https://openjdk.org/jeps/525)
- [Java SE 27 API: `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [JEP 533: Structured Concurrency (Seventh Preview), JDK 27](https://openjdk.org/jeps/533)
- [JDK 27 Release Notes: Structured Concurrency (Seventh Preview)](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [JEP 543: Structured Concurrency, JDK 28](https://openjdk.org/jeps/543)
- [OpenJDK: JEP 543 implementation — permanent API in JDK 28](https://www.mail-archive.com/core-libs-dev%40openjdk.org/msg75715.html)
- [JDK 26 jcmd documentation: `Thread.dump_to_file`](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html)
