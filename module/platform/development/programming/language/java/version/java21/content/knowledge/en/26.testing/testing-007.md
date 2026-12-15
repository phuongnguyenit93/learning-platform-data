# Testing Timeouts, Cancellation, Interruption, and Cleanup

Asynchronous tasks and concurrent operations must behave deterministically when timeouts expire, when callers cancel work, or when threads receive interrupts. A solid test must verify both observable outcomes and resource release: whether the task stops, whether the executor terminates, whether locks or connections are released, and whether the interrupt status is preserved properly.

In Java 21, you can test these behaviors using JUnit Jupiter, `Future`, `ExecutorService`, `CountDownLatch`, `Thread`, `CompletableFuture`, and timeout APIs from I/O libraries. The key principle is establishing deterministic synchronization with latches or barriers, bounding waits for the test itself, and always running cleanup even when assertions fail.

## 1. Distinguishing Timeout, Cancellation, and Interruption

These three concepts are related but not synonymous:

| Concept | Meaning | What to test |
|---|---|---|
| Timeout | An operation or caller waited beyond the allowed duration | API returns or throws a timeout result on time |
| Cancellation | A request was made to cancel a task or computation | The task receives the cancel request and terminates if possible |
| Interruption | A thread is asked to stop waiting or respond to cancellation via the interrupt flag | Code responds to interruption per contract |
| Cleanup | Releasing resources and state after success, error, timeout, or cancel | Resources are closed/released exactly once with no orphaned tasks |

For example, `Future.get(timeout, unit)` throws `TimeoutException` when the caller waits past the deadline. That does not automatically cancel the task. To request that the task stop, the caller must call `future.cancel(true)` or use the operation's dedicated cancellation mechanism.

Similarly, `cancel(true)` requests interrupting the thread running the task if the implementation supports doing so. An interrupt is not a forced thread kill; the task must cooperate and respond.

## 2. Testing Timeout with Future.get

`Future.get(timeout, unit)` lets the caller bound how long it waits for a result. When time expires, it throws `TimeoutException`, though the task may continue running.

JUnit Jupiter example testing timeout without assuming the task stops automatically:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.*;
import org.junit.jupiter.api.Test;

class FutureTimeoutTest {
    @Test
    void getTimesOutWhileTaskKeepsRunning() throws Exception {
        ExecutorService executor =
                Executors.newSingleThreadExecutor();

        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        try {
            Future<String> future = executor.submit(() -> {
                started.countDown();
                release.await();
                return "done";
            });

            assertTrue(started.await(1, TimeUnit.SECONDS));

            assertThrows(
                    TimeoutException.class,
                    () -> future.get(50, TimeUnit.MILLISECONDS)
            );

            // A get timeout does not cancel the task automatically.
            assertFalse(future.isDone());

            release.countDown();
            assertEquals("done", future.get(1, TimeUnit.SECONDS));
        } finally {
            release.countDown();
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(
                    1, TimeUnit.SECONDS));
        }
    }
}
```

Two latches let the test control when the task starts and when it is permitted to finish. The test does not need `Thread.sleep()` to guess how far the task has progressed.

In real tests, the 50 ms timeout here merely illustrates a short wait. On CI or heavily loaded machines, choose a wait long enough to reduce flaky tests while keeping an overall bound so tests never hang forever.

## 3. Testing cancel(true) and Interrupt-Responsive Tasks

Calling `future.cancel(true)` requests cancellation and sends an interrupt to the executing thread if the task has started. The task must respond to the interrupt by exiting, rethrowing `InterruptedException`, or propagating the cancellation signal according to contract.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.*;
import org.junit.jupiter.api.Test;

class FutureCancellationTest {
    @Test
    void cancelInterruptsRunningTaskAndRunsCleanup()
            throws Exception {
        ExecutorService executor =
                Executors.newSingleThreadExecutor();

        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch cleaned = new CountDownLatch(1);

        try {
            Future<?> future = executor.submit(() -> {
                started.countDown();
                try {
                    new CountDownLatch(1).await();
                } finally {
                    cleaned.countDown();
                }
            });

            assertTrue(started.await(1, TimeUnit.SECONDS));
            assertTrue(future.cancel(true));

            assertTrue(cleaned.await(1, TimeUnit.SECONDS));
            assertTrue(future.isCancelled());
            assertThrows(
                    CancellationException.class,
                    future::get
            );
        } finally {
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(
                    1, TimeUnit.SECONDS));
        }
    }
}
```

The test verifies three separate facts:

- The cancel request was accepted.
- The task entered the `finally` block, meaning task cleanup ran.
- The Future transitioned to cancelled state and `get()` throws `CancellationException`.

Do not check only `future.isCancelled()` and conclude the thread stopped. Future state reflects the Future itself; to verify the task cleaned up, use an independent signal such as a latch or resource state.

### 3.1. cancel(false) vs. cancel(true)

- `cancel(false)` does not attempt to interrupt a running thread. If the task has not started, it may be prevented from running; if already running, it typically continues.
- `cancel(true)` attempts to interrupt a running thread if possible.
- If the task has already completed, `cancel` usually returns `false` because there is nothing left to cancel.
- Once a Future is cancelled, calling `get()` throws `CancellationException`.

A `true` return from `cancel(true)` indicates the Future transitioned to cancelled state; it is not proof that all task side effects were rolled back or that the thread stopped immediately.

## 4. Testing Code That Handles InterruptedException

Operations such as `Thread.sleep`, `Object.wait`, `Thread.join`, and many waiting APIs in `java.util.concurrent` can throw `InterruptedException`. When this exception is thrown, the thread's interrupt status is usually cleared.

If a method can propagate `InterruptedException` to its caller, declare and propagate it:

```java
void awaitWork() throws InterruptedException {
    blockingOperation();
}
```

If it cannot propagate the exception, restore the interrupt status before returning or translating the error:

```java
void process() {
    try {
        blockingOperation();
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        return;
    }
}
```

Tests should verify behavior at the right boundary. The example below confirms a worker receives an interrupt, runs cleanup, and restores the interrupt status when handling the exception locally:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;

class InterruptionTest {
    @Test
    void workerRestoresInterruptStatusAndCleansUp()
            throws Exception {
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch cleaned = new CountDownLatch(1);
        AtomicBoolean interruptRestored = new AtomicBoolean();

        Thread worker = Thread.ofPlatform().unstarted(() -> {
            try {
                started.countDown();
                new CountDownLatch(1).await();
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                interruptRestored.set(
                        Thread.currentThread().isInterrupted());
            } finally {
                cleaned.countDown();
            }
        });

        worker.start();
        try {
            assertTrue(started.await(1, TimeUnit.SECONDS));

            worker.interrupt();
            worker.join(1_000);

            assertFalse(worker.isAlive());
            assertTrue(cleaned.await(1, TimeUnit.SECONDS));
            assertTrue(interruptRestored.get());
        } finally {
            worker.interrupt();
            worker.join(1_000);
        }
    }
}
```

The test uses `isInterrupted()` to read the flag without clearing it. Conversely, `Thread.interrupted()` is a static method that checks and clears the current thread's interrupt status; calling it in production or test code can alter the behavior under test.

If the method under test declares `throws InterruptedException`, the test can verify the exception propagates upward without requiring the method to restore the interrupt flag itself. Restoring the flag typically belongs to the layer that catches the exception and decides not to propagate it further.

## 5. Do Not Swallow Interrupts

A common mistake is catching `InterruptedException` and ignoring it:

```java
try {
    blockingOperation();
} catch (InterruptedException ignored) {
    // Wrong: cancellation signal is discarded.
}
```

In that case, the task may keep working even though the caller requested a stop. If the method cannot propagate the exception, restore the interrupt flag or translate it into an appropriate exception while preserving the interrupt status.

Task processing loops should also check for interruption:

```java
void processItems(Iterable<Item> items)
        throws InterruptedException {
    for (Item item : items) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Task was requested to stop");
        }

        process(item);
    }
}
```

Not every operation stops automatically upon interrupt. A long CPU-bound computation must poll the interrupt flag periodically; a library or native call may have its own cancellation rules. Tests should simulate the real type of work the application performs.

## 6. Distinguishing assertTimeout and assertTimeoutPreemptively

JUnit Jupiter offers two ways to check execution duration:

| API | How it works | Consequence |
|---|---|---|
| `assertTimeout(duration, executable)` | Runs the executable on the test-calling thread and checks elapsed time after it finishes | Does not forcibly stop the executable on timeout |
| `assertTimeoutPreemptively(duration, executable)` | Runs the executable on a different thread and aborts/interrupts on timeout | Can interrupt the task, provided the task responds |

Example with `assertTimeout`:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class TimeoutAssertionTest {
    @Test
    void operationCompletesWithinBudget() {
        assertTimeout(Duration.ofSeconds(1), () -> {
            calculateResult();
        });
    }
}
```

This fits operations expected to complete when you want to verify total duration. If the operation hangs, the assertion only reports the overrun after the executable returns; it is not a watchdog capable of stopping code.

Example with `assertTimeoutPreemptively`:

```java
@Test
void interruptibleOperationHasAnUpperBound() {
    assertTimeoutPreemptively(
            Duration.ofSeconds(1),
            () -> interruptibleOperation()
    );
}
```

This is useful when bounding test duration, but use it only with code that tolerates running on another thread and responds to interruption. It can cause problems if code depends on `ThreadLocal`, thread-bound transactions, security contexts, or thread-scoped state. If the executable ignores interrupts, the execution thread may continue running after the assertion has already failed.

For complex concurrency tests, it is usually better to coordinate workers with latches, bound waits at each step, and perform explicit cleanup rather than relying solely on preemptive timeouts.

## 7. Testing CompletableFuture Timeouts

`CompletableFuture.orTimeout(timeout, unit)` completes the future exceptionally with `TimeoutException` if it has not completed before the deadline. `completeOnTimeout(value, timeout, unit)` completes the future normally with a fallback value when time expires.

Neither method automatically guarantees that the underlying computation or I/O has stopped. If the future is wired to a running task, design cancellation for the source task separately.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.*;
import org.junit.jupiter.api.Test;

class CompletableFutureTimeoutTest {
    @Test
    void orTimeoutCompletesFutureExceptionally() {
        CompletableFuture<String> future =
                new CompletableFuture<>();

        assertThrows(
                CompletionException.class,
                () -> future.orTimeout(30, TimeUnit.MILLISECONDS)
                             .join()
        );

        assertTrue(future.isCompletedExceptionally());
    }

    @Test
    void completeOnTimeoutUsesFallback() {
        CompletableFuture<String> future =
                new CompletableFuture<>();

        String result = future.completeOnTimeout(
                "fallback", 30, TimeUnit.MILLISECONDS
        ).join();

        assertEquals("fallback", result);
    }
}
```

These tests verify the `CompletableFuture`'s state. If the future represents a real I/O operation, add tests confirming the underlying operation is cancelled or closed through the API the application uses.

## 8. Testing Cleanup on Success, Error, and Timeout

Resources such as streams, sockets, file handles, locks, or connections must be released along every path. For resources implementing `AutoCloseable`, prefer try-with-resources:

```java
String readConfig() throws IOException {
    try (var input = Files.newInputStream(configPath)) {
        return new String(input.readAllBytes(), StandardCharsets.UTF_8);
    }
}
```

Tests can use a fake resource to verify `close()` is called even when the operation throws:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;

class ResourceCleanupTest {
    static class FakeResource implements AutoCloseable {
        final AtomicBoolean closed = new AtomicBoolean();

        void use() throws IOException {
            throw new IOException("simulated failure");
        }

        @Override
        public void close() {
            closed.set(true);
        }
    }

    @Test
    void resourceIsClosedWhenOperationFails() {
        FakeResource resource = new FakeResource();

        assertThrows(IOException.class, () -> {
            try (resource) {
                resource.use();
            }
        });

        assertTrue(resource.closed.get());
    }
}
```

When passing an existing resource into try-with-resources as shown, the variable must be final or effectively final. This style works well when a test needs to inspect the resource's state after the try block.

For resources not implementing `AutoCloseable`, place release calls in `finally`. Avoid cleaning up only at the end of the happy path, because timeouts or exceptions bypass that release logic.

## 9. Cleaning Up ExecutorService in Tests

Executors must be shut down after a test finishes so workers or queued tasks do not outlive the test's scope.

Explicit cleanup helper:

```java
static void stopExecutor(ExecutorService executor)
        throws InterruptedException {
    executor.shutdown();

    if (!executor.awaitTermination(1, TimeUnit.SECONDS)) {
        executor.shutdownNow();

        if (!executor.awaitTermination(1, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                    "Executor did not terminate after shutdownNow");
        }
    }
}
```

Meaning:

- `shutdown()` stops accepting new tasks while allowing already-submitted tasks to finish.
- `awaitTermination` waits for the executor to terminate within the allowed deadline.
- `shutdownNow()` attempts to stop running tasks via interruption and returns waiting tasks that had not started; it does not guarantee running tasks will stop.
- If the executor fails to terminate, the test should fail loudly rather than silently leaving workers alive.

Java 21 allows using `ExecutorService` in try-with-resources because the interface implements `AutoCloseable`. `close()` initiates an orderly shutdown and waits for tasks to finish. This is convenient for finite, cooperative tasks; if tasks might hang, design cancellation and bounded waits before closing the executor.

In timeout tests, use `finally` to release latches and trigger shutdown even when assertions fail. Do not rely on test execution order or JVM exit to hide thread leaks.

## 10. Testing Cleanup of Locks and Shared State

When code uses `ReentrantLock`, ensure unlocking happens in `finally`. Tests can verify another thread can acquire the lock after the first operation fails.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.*;
import java.util.concurrent.locks.ReentrantLock;
import org.junit.jupiter.api.Test;

class LockCleanupTest {
    @Test
    void lockIsReleasedWhenOperationThrows() throws Exception {
        ReentrantLock lock = new ReentrantLock();

        assertThrows(IllegalStateException.class, () -> {
            lock.lock();
            try {
                throw new IllegalStateException("failure");
            } finally {
                lock.unlock();
            }
        });

        assertTrue(lock.tryLock(1, TimeUnit.SECONDS));
        lock.unlock();
    }
}
```

This test confirms the lock is released after an exception. With intrinsic monitors from `synchronized`, the JVM releases the monitor when exiting the block even on exception; you still need to test that business state was not left partially updated.

Do not rely solely on checking `isLocked()` while another thread might concurrently modify the lock. Using `tryLock` with a timeout or a deterministic synchronization protocol yields more reliable assertions.

## 11. Testing with Virtual Threads in Java 21

Virtual threads still obey Java's interruption and cancellation semantics. You can use `Executors.newVirtualThreadPerTaskExecutor()` to run test tasks:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.*;
import org.junit.jupiter.api.Test;

class VirtualThreadCancellationTest {
    @Test
    void virtualThreadRespondsToCancellation() throws Exception {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {
            CountDownLatch started = new CountDownLatch(1);
            CountDownLatch cleaned = new CountDownLatch(1);
            CountDownLatch release = new CountDownLatch(1);

            Future<?> future = executor.submit(() -> {
                started.countDown();
                try {
                    release.await();
                } finally {
                    cleaned.countDown();
                }
            });

            try {
                assertTrue(started.await(1, TimeUnit.SECONDS));
                assertTrue(future.cancel(true));
                assertTrue(cleaned.await(1, TimeUnit.SECONDS));
                assertTrue(future.isCancelled());
            } finally {
                release.countDown();
                future.cancel(true);
            }
        }
    }
}
```

The example uses try-with-resources to close the executor after the test. A task waiting on a latch exits upon receiving an interrupt and executes its `finally` block.

Do not assume every I/O library or native call responds to interruption the same way `CountDownLatch.await()` does. Check the cancellation contract of the real API and add integration tests for relevant drivers, clients, or resources.

## 12. Avoiding Flaky Tests Caused by Timing and Scheduling

Concurrent tests easily become unstable when they depend on machine scheduling timing. These practices reduce flakiness:

- Use `CountDownLatch`, `CyclicBarrier`, or `Phaser` to establish when threads have reached specific checkpoints.
- Put timeouts on every waiting call in tests, including `await`, `get`, `join`, and `awaitTermination`.
- Avoid using `Thread.sleep()` to assume a task has started or been interrupted.
- Do not assert execution durations against thresholds too close to theoretical minimums.
- Ensure every latch has a release path in `finally`.
- Do not share executors or mutable state across tests without isolation.
- When testing deadlines, use a monotonic clock such as `System.nanoTime()` to measure elapsed time.

A timeout test should have two layers of protection: the timeout of the operation under test and an overall test-suite timeout. If a buggy operation fails to respond to cancellation, the outer bound surfaces the hung test instead of occupying a worker indefinitely.

## 13. Handling Interruption of the Test Thread Itself

A test framework or runtime environment may interrupt the test-executing thread during shutdown or timeout. Do not clear the interrupt status accidentally.

If a test catches `InterruptedException` solely to clean up before propagating the error, restore the interrupt status when appropriate:

```java
try {
    worker.join(1_000);
} catch (InterruptedException ex) {
    worker.interrupt();
    Thread.currentThread().interrupt();
    throw ex;
}
```

In practice, if a test method declares `throws InterruptedException`, you can let the exception propagate after performing necessary cleanup. Never catch and ignore the exception just to keep the test running.

Distinguish the test thread from worker threads: interrupting the test thread does not automatically interrupt workers. If a test is interrupted, explicitly cancel Futures or call `worker.interrupt()` during cleanup.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking `Future.get(timeout)` cancels the task | The task may keep running after timeout | Call `cancel(true)` when policy requires cancellation |
| Thinking `cancel(true)` forcibly kills the thread | The task may ignore interrupts | Write cooperative tasks and verify cleanup |
| Catching and ignoring `InterruptedException` | Cancellation signal is lost | Propagate or restore the interrupt status |
| Using `Thread.sleep` to synchronize tests | Depends on scheduler, prone to flakiness | Use latches/barriers and bounded waits |
| Checking only that the Future is cancelled | Does not prove task cleanup ran | Check a latch, resource state, or executor termination |
| Using `assertTimeout` for code that can hang | Assertion will not stop hanging code | Use preemptive timeout carefully or manage task/cancellation directly |
| Using `assertTimeoutPreemptively` with transactions/thread-locals | Code runs on another thread; context can be lost | Use non-preemptive timeouts or design the test appropriately |
| Not shutting down executors | Threads and tasks leak into other tests | Clean up in `finally` or try-with-resources |
| Thinking `shutdownNow()` guarantees executor termination | Tasks may not respond to interrupts | Await termination with a bound and fail if not terminated |

## 15. Test Design Process for Timeouts and Cancellation

When testing an operation that may time out or be cancelled, follow this sequence:

1. Identify the contract: does timeout return an exception, a fallback, or a partial result?
2. Determine whether timeout limits only caller waiting or must request cancellation of the background task.
3. Add a deterministic signal indicating the task has started, such as a latch.
4. Wait using bounded APIs so the test cannot hang indefinitely.
5. Send cancellation or interrupt via the exact API used in production.
6. Verify the task responds, cleanup runs, and Future/thread states match expectations.
7. Close resources and executors in `finally` or try-with-resources.
8. Run the test repeatedly in a representative CI environment to catch scheduling dependencies.

A reliable test verifies behavior both before and after cancellation: the caller receives the expected timeout/cancellation, the worker responds per contract, and resources are not retained. Checking only exceptions while skipping cleanup can let severe application bugs slip through.

## References

- [JUnit 5 User Guide — Assertions and Timeout Assertions](https://junit.org/junit5/docs/current/user-guide/)
- [Oracle Java SE 21 API — Future](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html)
- [Oracle Java SE 21 API — ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Oracle Java SE 21 API — Thread](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html)
- [Oracle Java SE 21 API — CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [Oracle Java SE 21 API — CountDownLatch](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CountDownLatch.html)
