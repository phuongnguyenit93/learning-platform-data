# Testing Virtual-Thread Tasks Based on Guaranteed Behavior

## Objective

Virtual threads in Java 21 allow running many tasks with lower thread overhead, especially when tasks frequently wait on I/O. When testing, it is important to verify the behaviors the application must guarantee: correct results, error propagation to the caller, concurrent task coordination, and responsiveness to cancellation.

If a component's contract requires tasks to run on virtual threads, tests should also verify the execution thread type. However, tests should not depend on carrier counts, internal thread names, scheduler ordering, or exact scheduling timing. This lesson uses JUnit Jupiter, `Future`, `CountDownLatch`, and stable Java 21 thread APIs to write deterministic tests with minimal timing sensitivity.

## 1. Testing Observable Contracts

A good test focuses on outcomes or effects meaningful to the caller. For tasks running on virtual threads, contracts that typically need verification include:

- The task returns the expected result or produces the right side effect.
- Task exceptions are propagated through the result-retrieval mechanism.
- Independent tasks can make concurrent progress when the design requires concurrency.
- The task responds to interruption when the caller requests cancellation.
- If the architecture requires virtual threads, execution actually occurs on a virtual thread.
- Resources and task state are properly cleaned up when the task completes or fails.

Do not write tests requiring the scheduler to pick a specific carrier, virtual threads to run in a fixed order, or the platform thread count to equal an exact number. Those details are not part of the `newVirtualThreadPerTaskExecutor()` contract.

## 2. Testing That a Task Executes on a Virtual Thread

`Thread.currentThread().isVirtual()` indicates whether the current thread is a virtual thread. If an internal API or infrastructure component guarantees task execution on virtual threads, you can check this condition directly inside the task.

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class VirtualThreadExecutionTest {
    @Test
    void taskRunsOnVirtualThread() throws Exception {
        try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
            boolean virtual = executor.submit(
                    () -> Thread.currentThread().isVirtual())
                    .get(2, TimeUnit.SECONDS);

            assertTrue(virtual);
        }
    }
}
```

The assertion sits inside the task, so it checks the actual execution thread. Calling `Thread.currentThread().isVirtual()` on the JUnit test thread only tells you what kind of thread the test runner is using; it does not prove a submitted task ran on a virtual thread.

Assert `isVirtual()` only when the thread type is part of the contract under test. If the application only requires correct business results and does not expose the thread type, tests should focus on results rather than locking the implementation to virtual threads.

## 3. Testing Directly Created Virtual Threads

When code uses `Thread.startVirtualThread()` or a builder, you can pair it with `FutureTask` to retrieve results and exceptions cleanly:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.FutureTask;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class DirectVirtualThreadTest {
    @Test
    void unstartedVirtualThreadRunsTaskAfterStart() throws Exception {
        FutureTask<Boolean> task = new FutureTask<>(
                () -> Thread.currentThread().isVirtual());

        Thread worker = Thread.ofVirtual()
                .name("test-worker")
                .unstarted(task);

        worker.start();

        assertTrue(task.get(2, TimeUnit.SECONDS));
        worker.join();
    }
}
```

`FutureTask` holds the callable's result, while `Thread` executes it. `get()` includes a timeout so the test does not wait indefinitely if the task fails to finish. `join()` waits for the thread to terminate before the test exits.

There is no need to assert the worker's thread name or ID. The name in the example only helps when reading logs during failure investigation.

## 4. Testing Business Results, Not Just Thread Type

Thread type is only an execution property. More important tests usually verify whether the task returns the right result and preserves business rules.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class VirtualTaskResultTest {
    @Test
    void taskReturnsExpectedBusinessResult() throws Exception {
        try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
            var result = executor.submit(() -> calculateTotal(120, 30));

            assertEquals(150, result.get(2, TimeUnit.SECONDS));
        }
    }

    private static int calculateTotal(int subtotal, int fee) {
        return subtotal + fee;
    }
}
```

In a real application, replace `calculateTotal()` with the business operation under test. If logic does not depend on threads, extract the business logic so it can be tested directly; only add executor tests where execution behavior needs verification.

## 5. Coordinating Concurrent Tasks Without Relying on `Thread.sleep()`

Do not use `Thread.sleep()` to assume task A ran before task B or that the scheduler switched threads. Sleep only pauses a thread for a duration; it provides no synchronization guarantee.

`CountDownLatch` lets a test wait until tasks reach a defined point. The following example verifies that two tasks both start before the test allows them to proceed:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import org.junit.jupiter.api.Test;

class VirtualTaskConcurrencyTest {
    @Test
    void independentTasksCanReachWorkPointConcurrently() throws Exception {
        CountDownLatch bothStarted = new CountDownLatch(2);
        CountDownLatch release = new CountDownLatch(1);

        try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
            Future<String> first = executor.submit(() -> awaitRelease("first", bothStarted, release));
            Future<String> second = executor.submit(() -> awaitRelease("second", bothStarted, release));

            try {
                assertTrue(bothStarted.await(5, TimeUnit.SECONDS),
                        "Both tasks must reach the sync point before being released");
            } finally {
                release.countDown();
            }

            assertEquals("first", first.get(2, TimeUnit.SECONDS));
            assertEquals("second", second.get(2, TimeUnit.SECONDS));
        }
    }

    private static String awaitRelease(String value,
                                       CountDownLatch bothStarted,
                                       CountDownLatch release)
            throws InterruptedException, TimeoutException {
        bothStarted.countDown();
        if (!release.await(30, TimeUnit.SECONDS)) {
            throw new TimeoutException("Test did not release task in time");
        }
        return value;
    }
}
```

If an executor runs tasks sequentially on a single worker, the first task would wait on `release` and the second task could never decrement the latch to 0; the test would fail after the timeout. With a virtual-thread-per-task executor, both tasks can advance together to the synchronization point.

The timeout in the test is only a safety bound so the test does not hang. It does not claim the scheduler must finish within an exact wall-clock window on every machine. What the test guarantees is that both tasks have the opportunity to make progress before the test releases the latch.

## 6. Testing Exceptions from Tasks

When submitting a `Callable`, an exception thrown inside the task is captured in the `Future`. The caller receives `ExecutionException` when calling `get()`; the original cause can be inspected via `getCause()`.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class VirtualTaskExceptionTest {
    @Test
    void taskFailureIsReportedThroughFuture() {
        try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
            var failed = executor.submit(() -> {
                throw new IllegalArgumentException("invalid input");
            });

            ExecutionException exception = assertThrows(
                    ExecutionException.class,
                    () -> failed.get(2, TimeUnit.SECONDS));

            assertInstanceOf(IllegalArgumentException.class, exception.getCause());
            assertEquals("invalid input", exception.getCause().getMessage());
        }
    }
}
```

The test confirms errors are propagated to the caller via `Future`, rather than assuming exceptions are automatically thrown on the JUnit thread. If the application has a layer that translates exceptions into business errors, check both the error type and any information that must be preserved.

## 7. Testing Cancellation via Cooperative Interruption

`Future.cancel(true)` requests task cancellation and may send an interrupt to the executing thread. It does not forcibly terminate arbitrary code. Tasks must call interrupt-responsive blocking APIs or check their interrupt status at safe points.

The following test verifies that a task enters a wait state, receives a cancellation request, and observes `InterruptedException`:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class VirtualTaskCancellationTest {
    @Test
    void taskRespondsToCancellationInterrupt() throws Exception {
        CountDownLatch enteredWait = new CountDownLatch(1);
        CountDownLatch interruptObserved = new CountDownLatch(1);

        try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
            Future<?> task = executor.submit(() -> {
                enteredWait.countDown();
                try {
                    new CountDownLatch(1).await();
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    interruptObserved.countDown();
                }
            });

            assertTrue(enteredWait.await(2, TimeUnit.SECONDS));
            assertTrue(task.cancel(true));
            assertTrue(interruptObserved.await(2, TimeUnit.SECONDS),
                    "Task must observe interrupt before finishing");
        }
    }
}
```

The test uses a latch to know the task has entered the wait before calling `cancel(true)`. A second latch confirms the task actually observed the interrupt; checking only that `cancel()` returns `true` is insufficient to prove task cleanup ran.

In production, a `catch (InterruptedException)` block usually cleans up resources in `finally`, propagates the exception upward, or exits according to the cancellation contract. Restoring the interrupt status is appropriate when code does not propagate `InterruptedException` but wants to preserve the signal for upper layers.

## 8. Testing Task Cleanup on Completion or Failure

Tasks running on virtual threads often have their own lifecycle, yet resources they use still need proper closing: streams, sockets, transactions, locks, or contexts. Verify the cleanup effect rather than merely checking that the thread ended.

Example using `try-with-resources` to ensure a resource closes whether the task succeeds or throws:

```java
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;

class VirtualTaskCleanupTest {
    @Test
    void resourceIsClosedWhenTaskFails() {
        AtomicBoolean closed = new AtomicBoolean();

        try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
            var task = executor.submit(() -> {
                try (TestResource resource = new TestResource(closed)) {
                    throw new IllegalStateException("work failed");
                }
            });

            ExecutionException failure = assertThrows(
                    ExecutionException.class,
                    () -> task.get(2, TimeUnit.SECONDS));
            assertInstanceOf(IllegalStateException.class, failure.getCause());
        }

        assertTrue(closed.get());
    }

    private static final class TestResource implements AutoCloseable {
        private final AtomicBoolean closed;

        private TestResource(AtomicBoolean closed) {
            this.closed = closed;
        }

        @Override
        public void close() {
            closed.set(true);
        }
    }
}
```

In a real project, replace `TestResource` with the resource abstraction under test or an observable mock/fake. Assertions should confirm resources are closed, transactions are rolled back, or contexts are cleared according to contract.

## 9. Avoid Testing Scheduler Implementation Details

The virtual-thread scheduler is a JDK runtime component. Application tests should not lock onto details that can vary by JDK, configuration, or environment:

- Exact number of carrier threads.
- Carrier thread names or IDs.
- Exact ordering among concurrent tasks.
- Exact time before the scheduler puts a task on CPU.
- That a specific virtual thread always runs on the same carrier.
- That the number of live virtual threads equals the number of platform threads.

If you need to test performance, load capacity, or high task counts, use separate benchmarks/load tests in a controlled environment. Unit tests should check correctness and synchronization with latches, barriers, futures, or appropriate primitives.

## 10. When Should You Assert `isVirtual()`?

Not every test involving virtual threads needs to call `isVirtual()`:

| Component type | Should you assert `isVirtual()`? | Reason |
|---|---|---|
| Infrastructure designed to always run tasks on virtual threads | Yes | Thread type is part of the execution contract |
| Business service that only needs correct results | Usually no | Thread type is an implementation detail of the caller |
| Code using an externally injected `ExecutorService` | Only if executor configuration is part of the contract | Tests should respect the injected abstraction |
| Adapter choosing platform vs. virtual threads by configuration | Yes, in tests for each configuration | Verifies configuration is applied properly |
| Throughput or latency benchmark | Do not use simple unit assertions | Needs measurement under suitable workloads and environments |

If thread type is configurable, test both branches or verify wiring at the composition root. Avoid adding `isVirtual()` checks into business logic just to make tests pass.

## 11. Common Testing Mistakes

| Mistake | Why it is unreliable | Appropriate approach |
|---|---|---|
| Using `Thread.sleep()` to wait for a task to start | Does not guarantee the task reached the checkpoint | Use `CountDownLatch`, `Phaser`, or `Future` |
| Checking only that `Future.cancel(true)` returns `true` | Does not prove the task observed the interrupt or cleaned up | Use a sync signal from the task to confirm behavior |
| Asserting a fixed carrier thread count | Scheduler behavior may change across runtimes and configurations | Assert task outcomes or clearly scoped metrics |
| Asserting output order of concurrent tasks | Scheduling order is not guaranteed | Verify the result set or specific synchronization conditions |
| Asserting only `isVirtual()` | Does not verify business outcomes | Verify results, exceptions, and side effects as well |
| Calling `Future.get()` without a timeout in tests | Tests can hang indefinitely on errors | Use reasonable timeouts on waits |
| Assuming a cancelled `Future` means code has stopped | The task may not yet have reacted to the interrupt | Observe completion or cleanup explicitly |
| Running large load tests inside unit tests | Results depend on machine speed and make test suites slow/flaky | Separate benchmarks and load tests from unit tests |

## 12. Checklist for Virtual-Thread Task Tests

Before finalizing a test suite, verify:

1. Are tests checking observable behavior or guaranteed execution contracts?
2. Is `isVirtual()` asserted only when thread type is a requirement of the component?
3. Are task results and exceptions retrieved via `Future` or an equivalent mechanism?
4. Does synchronization between the test thread and tasks use latches/barriers instead of sleep?
5. Do all wait operations in tests have timeouts to prevent hanging the suite?
6. Do cancellation tests confirm the task actually observes interrupts or executes cleanup?
7. Are resources closed when tasks succeed, fail, or are cancelled?
8. Do tests avoid depending on carrier counts, thread IDs, thread names, and scheduler order?
9. Are benchmarks and load tests separated from unit tests?

## Conclusion

Testing tasks running on virtual threads should focus on behaviors the application must guarantee: results, exceptions, concurrent coordination, cancellation, and cleanup. Check `Thread.currentThread().isVirtual()` only when thread type is part of the contract. Use `Future` to retrieve results, `CountDownLatch` to synchronize at deterministic points, and timeouts so tests never wait forever. Avoid relying on sleep, carrier counts, or scheduler ordering. These principles keep tests stable on Java 21 and decoupled from runtime implementation details.
