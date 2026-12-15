# Structured Concurrency

## Cooperative Cancellation, Interruption, and Tasks Unresponsive to Cancellation

Structured Concurrency manages a group of subtasks as a single unit of work. When a task fails, a `Joiner` decides enough results are available, a timeout occurs, or the scope closes, incomplete tasks may be cancelled. **Cancellation in Java is a cooperative mechanism:** the scope sends an interrupt signal to the task's thread; running code must recognize that signal, clean up resources, and exit. Java does not forcibly stop a thread merely because `interrupt()` was called.

As of 29-11-2026, JDK 27 is the latest GA release and Structured Concurrency is still in its seventh preview under [JEP 533](https://openjdk.org/jeps/533). This practice uses the Java 27 API: `StructuredTaskScope<T, R, R_X extends Throwable>`, `open(...)`, `Joiner`, `Subtask`, `isCancelled()`, and `Configuration`. Preview must be enabled when compiling and running on JDK 27 itself.

**Next roadmap step:** [JEP 543](https://openjdk.org/jeps/543) finalizes Structured Concurrency in JDK 28. JDK 28 is currently in Early Access, not yet a GA release. The final API in JDK 28 still requires task code to cooperate with interruption; the notable difference is the rule for `close()` when `join()` has already produced an outcome. The main section below accurately describes JDK 27 behavior, followed by the specific difference in JDK 28.

### What Does Cancelling a Scope Do?

In Java 27, cancelling a `StructuredTaskScope` has three effects:

1. Prevents new threads from starting within the scope.
2. Sends an interrupt to threads currently running incomplete subtasks.
3. Wakes up `join()` so the scope owner receives the outcome according to the chosen policy, if the cancellation originated from the policy or a timeout.

Cancelling a scope does not mean all threads have immediately terminated. `isCancelled()` may return `true` while interrupt delivery is still in progress or while threads are still cleaning up. The scope is only completely closed once child threads have finished.

Common causes of cancellation:

| Cause | Behavior |
|---|---|
| A subtask fails with default `open()` | The scope cancels unfinished subtasks; `join()` throws `ExecutionException` with the failed subtask's error as its cause. |
| `Joiner` policy has enough results | For example, `anySuccessfulOrThrow()` receives the first successful result and cancels the remaining subtasks. |
| `Joiner.allUntil(...)` predicate returns `true` | The scope is cancelled when the stop condition is satisfied. |
| Scope timeout expires | The scope is cancelled; with the default Joiner, `join()` throws `ExecutionException` with `CancelledByTimeoutException` as its cause. |
| Scope closes while subtasks are still running | `close()` cancels the scope and sends interrupts to incomplete subtasks. |
| Owner thread is interrupted during `join()` | `join()` throws `InterruptedException`; when the exception exits the try-with-resources block, `close()` cancels remaining subtasks. |

Do not confuse `join()` being interrupted with the scope having been automatically cancelled. In Java 27, `join()` throws `InterruptedException` and allows the owner to call `join()` again if it wishes to keep waiting. If the owner lets the exception exit the `try` block, `close()` performs the cancellation. If catching the exception inside the `try` block and continuing work, the scope remains open until the owner decides to close it.

### `close()` Is the Boundary Guaranteeing Subtasks Have Finished

A scope should be opened inside try-with-resources:

```java
try (var scope = StructuredTaskScope.open()) {
    scope.fork(taskA);
    scope.fork(taskB);

    scope.join();
    // Process results after join.
}
// Only continues after close() finishes.
```

With the Java 27 preview API, `close()` executes in this order:

1. Cancels the scope if the scope has not already been cancelled.
2. Interrupts threads running incomplete subtasks.
3. Waits for all threads of the scope to terminate.

Therefore, even when `join()` throws an exception, the owner flow does not continue outside the scope before child threads have terminated. This is a key guarantee of structured concurrency: child work does not silently continue after the parent task has left the management boundary.

Usage rules to remember:

- Only the thread that opened the scope (the scope owner) may call `fork`, `join`, and `close`.
- After `join()` yields an outcome, no more subtasks may be forked.
- After forking subtasks, the owner must attempt to call `join()` to receive an outcome. If exiting the `try` block without calling `join`, `close()` still closes and waits for subtasks, and then throws `IllegalStateException` to report misuse.
- `join()` may only be called once to get an outcome, unless the previous call threw `InterruptedException`; in that case, the owner may retry calling it.
- Do not delegate closing the scope to another management thread. `close()` is the owner's operation.

If the owner itself is interrupted while `close()` is waiting for child threads, Java 27 keeps waiting until they terminate and then completes `close()` with the interrupt status restored. `close()` does not throw `InterruptedException` to abandon waiting.

### Interruption Is a Cooperative Signal

`Thread.interrupt()` sets the interrupt status on the target thread. What happens next depends on what the thread is doing:

| Thread State | Typical Reaction |
|---|---|
| Calling `Thread.sleep`, `Object.wait`, or `Thread.join` | The method throws `InterruptedException` and clears the interrupt status before throwing. |
| Waiting on an `InterruptibleChannel` | The channel is closed and the I/O operation throws `ClosedByInterruptException`; the interrupt status remains set. |
| Waiting in a `Selector` | The selection operation wakes up early and the interrupt status is set. |
| Running CPU computation without calling interruptible APIs | Does not stop automatically; code must check `Thread.currentThread().isInterrupted()`. |
| Running an API or library without interruption support | May continue blocking or running until the API finishes on its own. |

`InterruptedException` is a flow-control signal. When a method throws this exception, the interrupt status has already been cleared. Therefore:

- If the method can propagate `InterruptedException` upward, clean up and rethrow the exception.
- If it must be converted into another exception or cannot propagate upward, call `Thread.currentThread().interrupt()` before continuing or throwing a new exception.
- Do not catch `InterruptedException` and ignore it. Doing so often leaves the task running after the scope requested it to stop.
- `Thread.currentThread().isInterrupted()` only checks the flag without clearing it. `Thread.interrupted()` both checks and clears the flag; only use it when that behavior is explicitly desired.

### Writing Subtasks That Can Stop Quickly

Waiting calls with interruption support usually throw `InterruptedException` themselves. Tasks should let the exception propagate while using `finally` or try-with-resources to release resources:

```java
static String callRemoteService() throws InterruptedException {
    try {
        // Simulates a waiting call that can be interrupted.
        Thread.sleep(30_000);
        return "response";
    } catch (InterruptedException e) {
        System.out.println("Task received stop request");
        // Perform required cleanup here.
        throw e;
    }
}
```

If a task performs long CPU computations, check the interrupt flag periodically at safe boundaries:

```java
static long calculate() throws InterruptedException {
    long result = 0;

    for (long i = 0; i < Long.MAX_VALUE; i++) {
        if ((i & 0x3FFF) == 0
                && Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("calculation cancelled");
        }

        result += i;
    }

    return result;
}
```

The check interval depends on per-iteration cost and the stop latency acceptable to the application. Checking too rarely makes the scope wait longer; checking too frequently can increase loop overhead.

If the current layer cannot propagate `InterruptedException` and must wrap it in another exception, restore the interrupt status:

```java
try {
    performInterruptibleOperation();
} catch (InterruptedException e) {
    cleanup();
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Operation interrupted", e);
}
```

Do not call `Thread.interrupted()` just to check in a regular loop, because it clears the flag. Use `isInterrupted()` when you want to preserve the signal for subsequent handling layers.

### Practice: One Failing Subtask Stops the Remaining Subtask

The example below creates two subtasks. The first subtask waits a long time; the second waits for the first to start and then throws an error. The default Joiner cancels the scope when a subtask fails and sends an interrupt to the remaining subtask.

```java
import java.io.IOException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

public class CooperativeCancellation {

    static String slowService(CountDownLatch started)
            throws InterruptedException {
        started.countDown();
        try {
            Thread.sleep(60_000);
            return "slow result";
        } catch (InterruptedException e) {
            System.out.println("slowService: received interrupt and exiting");
            throw e;
        }
    }

    static String failingService(CountDownLatch started)
            throws InterruptedException, IOException {
        started.await();
        throw new IOException("remote service unavailable");
    }

    public static void main(String[] args) {
        CountDownLatch started = new CountDownLatch(1);

        try (var scope = StructuredTaskScope.<String>open()) {
            scope.fork(() -> slowService(started));
            scope.fork(() -> failingService(started));

            scope.join();
        } catch (InterruptedException e) {
            // join() cleared the interrupt status when throwing the exception.
            Thread.currentThread().interrupt();
            System.err.println("Request-handling thread interrupted");
        } catch (ExecutionException e) {
            System.err.println("Subtask failed: " + e.getCause());
        }
    }
}
```

When `failingService` throws `IOException`, the default `join()` throws `ExecutionException`. The scope cancels the incomplete subtask; `slowService` receives the interrupt from `Thread.sleep`, prints the cleanup message, and rethrows `InterruptedException`. When the `try` block exits, `close()` waits for that thread to finish before letting `main` proceed.

Log line ordering may vary because the two subtasks run concurrently. What to observe is that the original error is preserved in `ExecutionException.getCause()`, while interruption is used to tell the sibling to stop.

### Cancellation Due to Timeout

A timeout is one way to bound the time of a task group. The timeout starts when the scope is opened; if it expires before or while `join()` is waiting, the scope is cancelled and unfinished subtasks receive an interrupt.

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

static String loadWithTimeout() throws InterruptedException {
    try (var scope = StructuredTaskScope.<String>open(
            config -> config.withTimeout(Duration.ofMillis(300)))) {

        var task = scope.fork(() -> callRemoteService());
        scope.join();
        return task.get();
    } catch (ExecutionException e) {
        if (e.getCause() instanceof StructuredTaskScope.CancelledByTimeoutException) {
            System.err.println("Scope timed out");
            return "timeout";
        }
        throw new IllegalStateException("Subtask failed", e.getCause());
    }
}
```

The example assumes `callRemoteService()` can be interrupted and returns promptly. A scope timeout is not a mechanism to forcibly terminate a hung API; `close()` must still wait for child threads to finish. For network or database I/O, configure dedicated timeouts on the HTTP client, socket, JDBC driver, or corresponding API. When a library provides its own cancel API, integrate it into the subtask's cleanup.

### Monitoring the Scope During the Fork Phase

A scope may be cancelled before the owner finishes forking the entire task list, for instance when a subtask finishes very early and the Joiner already has an outcome. `isCancelled()` allows the owner to stop creating more work:

```java
try (var scope = StructuredTaskScope.<String>open()) {
    for (var request : requests) {
        if (scope.isCancelled()) {
            break;
        }
        scope.fork(() -> call(request));
    }

    // Outcome must still be retrieved after forking.
    scope.join();
}
```

`isCancelled()` only indicates that the scope has been cancelled or is in the process of cancelling. It does not guarantee that all child threads have received the interrupt or terminated yet. Do not use it as a substitute for `join()` or `close()`.

### When a Task Does Not Respond to Interruption

An interrupt cannot force a thread to stop at an arbitrary Java instruction. Two common failure modes:

**Ignoring `InterruptedException`:**

```java
static void badTask() {
    while (true) {
        try {
            Thread.sleep(1_000);
        } catch (InterruptedException ignored) {
            // Wrong: exception is swallowed, loop continues.
        }
    }
}
```

`Thread.sleep` clears the interrupt status when throwing `InterruptedException`. Because the code ignores the exception and loops again, the stop signal is lost and the task keeps running. When the scope closes, `close()` waits on this thread forever.

**Blocked in an operation without interruption support:**

```java
static Result callLegacyLibrary() {
    return legacyClient.waitForResponseWithoutTimeout();
}
```

If a library does not respond to interrupts, has no timeout, and has no cancel/close API to wake up the call, the scope cannot make the thread finish. Even though `isCancelled()` returns `true`, `close()` can still wait indefinitely.

Practical consequences:

- The owner thread stays stuck in `close()` and cannot return a response or continue processing.
- Resources held by the subtask, such as connections or locks, may remain unreleased.
- If multiple requests encounter unresponsive tasks simultaneously, held threads and resources can accumulate, causing resource exhaustion.
- Virtual threads do not change this rule. Virtual threads are lighter than platform threads, but an unterminated virtual thread still retains its execution state and associated resources.

There is no safe API to forcibly kill an arbitrary thread. Do not use `Thread.stop()` or similar approaches to deal with hung tasks.

### Designing Tasks So They Do Not Hang on Scope Cancellation

For I/O calls or external libraries, prepare an exit path before placing a task inside a scope:

1. **Set timeouts on the I/O API itself.** A scope timeout bounds the group's time; HTTP request, socket read, or database query timeouts bound the blocking operation itself.
2. **Use APIs that support interruption.** For example, `Thread.sleep`, `BlockingQueue.take`, `CountDownLatch.await`, and operations on `InterruptibleChannel` have documented interruption response rules.
3. **Close resources in cleanup.** Use try-with-resources and `finally`; if the library requires calling `cancel`, `close`, or `abort`, perform it upon receiving a stop signal.
4. **Check interrupts in CPU loops.** Stop at a point where safe termination is possible rather than waiting for the entire computation to finish.
5. **Do not swallow exceptions.** Propagate `InterruptedException` upward or restore the interrupt status if converting to another exception.
6. **Verify driver/library behavior.** Read the documentation for the version in use and test timeout, network disconnect, shutdown, and cancellation scenarios. Do not assume every method named `close` or `cancel` interrupts an active call.

Example managing a closeable resource:

In the following example, `Connection` is an application abstraction with `close()` and `readWithTimeout(...)`; it is not a specific JDK class.

```java
static Response readResponse(Connection connection)
        throws IOException, InterruptedException {
    try (connection) {
        while (true) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("response read cancelled");
            }

            // The read API needs its own timeout or unblocking mechanism.
            ResponseChunk chunk = connection.readWithTimeout(Duration.ofSeconds(2));
            if (chunk.isLast()) {
                return chunk.toResponse();
            }
            process(chunk);
        }
    }
}
```

Checking the interrupt inside the loop only takes effect after `readWithTimeout` returns. A timeout or cancel API at the I/O layer is still necessary to wake up a blocking read call.

### Distinguishing `join()`, `close()`, and Owner Interruption

| Event | What Happens | What to Do |
|---|---|---|
| Subtask fails | Default Joiner cancels unfinished siblings; `join()` throws `ExecutionException`. | Inspect `getCause()` to handle the original error; let `close()` wait for cleanup. |
| Owner is interrupted during `join()` | `join()` throws `InterruptedException` and clears the interrupt status. | Usually propagate the exception upward; try-with-resources closes the scope. If wrapping the exception, restore the status. |
| Owner is interrupted during `close()` | Java 27 keeps waiting for all child threads; after waiting finishes, `close()` restores the interrupt status. | Do not treat interruption as a reason to skip waiting for cleanup. |
| Owner exits `try` block after forking without calling `join()` | `close()` cancels and waits for subtasks, then throws `IllegalStateException`. | Always call `join()` to get the outcome, even if the scope was already cancelled during forking. |
| Subtask ignores interrupt | Thread does not finish; `close()` may wait indefinitely. | Fix the task, add timeout/cancel on the blocking API, or isolate the work at a different boundary. |

### Difference in `close()` Between JDK 27 and JDK 28

Structured Concurrency changed across preview rounds. In particular, do not apply JDK 28's `close()` rule backward to JDK 27:

| Version | Scope Closing Rule |
|---|---|
| JDK 27 GA — JEP 533, seventh preview | `close()` cancels the scope if not already cancelled, interrupts incomplete subtasks, and waits for all threads to finish. This rule applies even if `join()` already produced an outcome. |
| JDK 28 Early Access — JEP 543, finalized API | `close()` only cancels the scope if `join()` has not completed with an outcome; afterward it still waits for all threads to finish. If `join()` already has an outcome, `close()` does not automatically cancel remaining subtasks. |

This difference matters when writing a custom `Joiner` that can produce an outcome while some subtasks are still running. With JDK 27, `close()` cancels them; with JDK 28's final API, if `join()` already completed with an outcome, the owner must ensure the policy handled remaining subtasks as intended. In both versions, `close()` still waits for threads to finish; a subtask unresponsive to interruption can still hang scope closing.

JDK 27 is the latest GA release as of 29-11-2026. JDK 28 Early Access has integrated JEP 543 but is not yet GA, so use JDK 27 with preview flags for this practice; evaluate the final API on JDK 28 EA in a test environment and wait for the GA release before adopting it as a production baseline.

### Compiling and Running on JDK 27

Structured Concurrency is a preview feature in JDK 27, so preview must be enabled at both compile and run steps:

```bash
javac --enable-preview --release 27 -d out CooperativeCancellation.java
java --enable-preview -cp out CooperativeCancellation
```

Use `javac` and `java` from the same JDK 27. Do not use JDK 27's `--enable-preview` to run preview class files compiled from another release. If using JDK 28 EA with the finalized API, follow JDK 28's documentation and flags; the final API no longer requires preview flags.

### Recommended Cancellation Handling Workflow

1. Open the scope in try-with-resources and manipulate the scope only from the owner thread.
2. Choose a Joiner that accurately reflects result requirements: need all, need only one successful result, or stop when a predicate is satisfied.
3. Write every subtask to respond to interruption; check CPU loops and let interruptible APIs propagate `InterruptedException` upward.
4. Set timeouts on both the scope and I/O APIs; prepare how to close/cancel blocking resources.
5. Call `join()` after forking; retrieve results after joining and handle `ExecutionException.getCause()`.
6. Let `close()` finish before returning a response; monitor slow-closing scopes caused by unresponsive subtasks.
7. Use `isCancelled()` to avoid forking extra work once the scope is cancelled, but do not use it in place of join/close.
8. Test cases where a subtask fails, the owner is interrupted, timeouts occur, I/O clients hang, and libraries ignore interruption.

### Official References

- [StructuredTaskScope — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [StructuredTaskScope.Joiner — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html)
- [Structured Concurrency — Java SE 27 Core Libraries Guide](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html)
- [Thread — Java SE 27 API, Thread Interruption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html)
- [InterruptedException — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/InterruptedException.html)
- [StructuredTaskScope — Java SE 28 Early Access API](https://cr.openjdk.org/~alanb/sc-jdk28/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533)
- [JEP 543: Structured Concurrency](https://openjdk.org/jeps/543)
