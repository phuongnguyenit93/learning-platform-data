# Testing Concurrency Without Relying on Sleep or Specific Schedules

Testing concurrent code requires verifying that outcomes remain correct when multiple threads execute work simultaneously. A reliable test must coordinate execution using synchronization primitives and assert program invariants; it should not assume which thread runs first, which runs second, or that a `Thread.sleep` duration is enough for an operation to finish.

In Java 21, you can use `CountDownLatch`, `CyclicBarrier`, `Phaser`, `BlockingQueue`, `Future`, and `CompletableFuture` to coordinate tests. Timeouts serve to bound waiting and report errors when progress stalls; timeouts are not a mechanism for ordering execution.

## 1. Why Does Thread.sleep Make Concurrent Tests Unreliable?

A test often starts by submitting a background task and sleeping for some time before checking:

~~~java
executor.submit(() -> service.process());

Thread.sleep(500);

assertTrue(service.isCompleted());
~~~

This does not prove the task started or finished. It merely pauses the test thread for 500 ms.

Results can vary between local machines and CI:

- On a fast machine, the task finishes before the test wakes up.
- On heavily loaded CI, the task has not started or finished yet.
- Changes in CPU count, garbage collection, or system load alter scheduling.
- Increasing sleep duration only slows down tests; it creates no synchronization guarantee.

`Thread.sleep` does not establish a happens-before relationship between threads and does not guarantee another thread performed a given action. `Thread.yield` is not a synchronization primitive either and does not guarantee which thread runs next.

Wait on a meaningful signal instead, such as a latch opening, an item appearing in a queue, or a `Future` completing.

## 2. Separating Synchronization Conditions from Time Limits

A concurrent test typically needs two distinct mechanisms:

- **Synchronization:** determines when a thread may proceed or confirms an event occurred.
- **Timeout:** limits waiting time so the test fails clearly if the event does not occur.

Example with `CountDownLatch`:

~~~java
CountDownLatch completed = new CountDownLatch(1);

Future<?> task = executor.submit(() -> {
    try {
        service.process();
    } finally {
        completed.countDown();
    }
});

assertTrue(
    completed.await(5, TimeUnit.SECONDS),
    "Task did not finish within the test deadline"
);

task.get(5, TimeUnit.SECONDS); // Propagate worker exceptions to the test.
~~~

The test thread waits for the exact `countDown` signal. Five seconds is only a bound to detect deadlocks or stalled tasks; the test does not depend on the task finishing within a fixed sleep window.

If `await` returns `false`, the test must fail. Do not proceed with assertions as though the task had completed.

## 3. Useful Synchronization Primitives in Tests

| Primitive | Usage in tests | When appropriate |
|---|---|---|
| `CountDownLatch` | Wait for one or more events; open a gate for multiple workers to start | Waiting for tasks to be ready, waiting for processing to finish |
| `CyclicBarrier` | Wait for a fixed group of threads to reach a point together | Synchronizing actors at the same phase |
| `Phaser` | Coordinate multiple phases with dynamic party counts | Testing multi-step workflows or dynamic task groups |
| `BlockingQueue` | Workers send results/events; test calls `poll(timeout)` to receive | Consumers, producers, message handlers |
| `Semaphore` | Verify limits on concurrent operations | Connection limits, admission control |
| `Future` | Retrieve results and wait for task completion with timeout | Tasks submitted via `ExecutorService` |
| `CompletableFuture` | Coordinate asynchronous results and perform bounded waits | Async APIs or multi-step pipelines |

Choose the primitive that accurately models the event under test. Do not introduce a latch merely to replace a sleep if the latch does not correspond to a real state or milestone in the flow.

## 4. CountDownLatch: Waiting for Tasks to Be Ready Before Starting

A start gate makes multiple workers wait together before the test lets them execute competing operations.

~~~java
int workers = 4;

CountDownLatch ready = new CountDownLatch(workers);
CountDownLatch start = new CountDownLatch(1);
List<Future<?>> tasks = new ArrayList<>();

try {
    for (int i = 0; i < workers; i++) {
        tasks.add(executor.submit(() -> {
            ready.countDown();

            if (!start.await(5, TimeUnit.SECONDS)) {
                throw new TimeoutException("Did not receive start signal");
            }

            service.performConcurrentOperation();
        }));
    }

    assertTrue(ready.await(5, TimeUnit.SECONDS));
} finally {
    start.countDown();
}

for (Future<?> task : tasks) {
    task.get(5, TimeUnit.SECONDS);
}
~~~

The test thread opens `start` only after all workers report ready. Calls are thus released close together and get a chance to contend on the same state.

A start gate does not guarantee every worker runs on the same CPU cycle or in a specific order. The scheduler still decides which thread runs first. This is desirable: the test verifies invariants across valid interleavings rather than relying on an assumed schedule.

The gate is always opened in `finally` so workers are not left stuck if an earlier assertion fails. Calling `Future.get` at the end also propagates worker exceptions back to the test thread.

## 5. Java 21 Example: Verifying Inventory Is Never Oversold

Suppose an item has only 10 units in stock while 100 concurrent requests attempt to reserve it. The invariants to maintain are:

- The number of successful reservations does not exceed initial stock.
- Available stock never becomes negative.
- If all requests are processed, total successful reservations equal the initial stock.

Reservation can be implemented using `AtomicInteger` and compare-and-set:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

final class Inventory {
    private final AtomicInteger available;

    Inventory(int initialStock) {
        if (initialStock < 0) {
            throw new IllegalArgumentException("initialStock must be >= 0");
        }
        this.available = new AtomicInteger(initialStock);
    }

    boolean tryReserve() {
        while (true) {
            int current = available.get();

            if (current == 0) {
                return false;
            }

            if (available.compareAndSet(current, current - 1)) {
                return true;
            }
        }
    }

    int available() {
        return available.get();
    }
}
~~~

Test using Java 21's virtual-thread-per-task executor:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

class InventoryConcurrencyTest {

    @Test
    @Timeout(value = 10, unit = TimeUnit.SECONDS)
    void doesNotOversell() throws Exception {
        int initialStock = 10;
        int callers = 100;

        Inventory inventory = new Inventory(initialStock);
        CountDownLatch ready = new CountDownLatch(callers);
        CountDownLatch start = new CountDownLatch(1);

        try (ExecutorService executor =
                 Executors.newVirtualThreadPerTaskExecutor()) {

            List<Future<Boolean>> attempts = new ArrayList<>();

            try {
                for (int i = 0; i < callers; i++) {
                    attempts.add(executor.submit(() -> {
                        ready.countDown();

                        if (!start.await(5, TimeUnit.SECONDS)) {
                            throw new TimeoutException(
                                "Did not receive start signal"
                            );
                        }

                        return inventory.tryReserve();
                    }));
                }

                assertTrue(
                    ready.await(5, TimeUnit.SECONDS),
                    "Not all workers became ready"
                );
            } finally {
                // Always release workers, even if assertions fail.
                start.countDown();
            }

            int successfulReservations = 0;

            for (Future<Boolean> attempt : attempts) {
                if (attempt.get(5, TimeUnit.SECONDS)) {
                    successfulReservations++;
                }
            }

            assertEquals(initialStock, successfulReservations);
            assertEquals(0, inventory.available());
        }
    }
}
~~~

The test does not demand which request wins or which thread runs first. It checks only the final outcome against the business invariants.

`Executors.newVirtualThreadPerTaskExecutor` is well suited for simulating many independent tasks in Java 21. Try-with-resources closes the executor after the Futures finish. JUnit's `@Timeout` acts as a test-level watchdog; individual latches and Futures still have their own timeouts to pinpoint which wait stalled.

A start gate increases contention among requests, though it does not prove every possible interleaving. For lock-free algorithms, concurrent data structures, or bugs triggered only by very narrow interleavings, supplement with stress tests or specialized tools.

## 6. Using Future.get Instead of Assuming a Task Has Finished

When submitting a task through `ExecutorService`, keep the `Future` to wait for the result:

~~~java
Future<Integer> result = executor.submit(() -> {
    return service.calculate();
});

int value = result.get(5, TimeUnit.SECONDS);

assertEquals(42, value);
~~~

`Future.get(timeout, unit)` has three key outcomes:

- Returns the value if the task completes within the deadline.
- Throws `TimeoutException` if the task has not completed.
- Throws `ExecutionException` if the task ended with an exception.

Calling `get()` without a timeout in tests risks deadlocks. When diagnosing why a task failed, preserve `ExecutionException` so JUnit displays the underlying cause.

Submitting a task happens-before the task starts; actions inside the task happen-before another thread successfully retrieves the result via `Future.get()`. This happens-before relationship lets the test read results safely once the task finishes.

## 7. Using BlockingQueue to Wait for Events

For producers/consumers or message handlers, a queue often expresses the condition under test better than a boolean flag paired with sleep.

~~~java
BlockingQueue<String> events = new LinkedBlockingQueue<>();

executor.submit(() -> {
    String result = service.processMessage("order-42");
    events.put(result);
    return null;
});

String result = events.poll(5, TimeUnit.SECONDS);

assertEquals("processed:order-42", result);
~~~

`poll(timeout, unit)` returns `null` if the deadline expires while the queue remains empty. Assert that the result is non-null or compare directly as shown; do not inspect contents before confirming an event arrived.

This pattern helps when testing that:

- A message consumer finished processing a message.
- A background worker emitted an event.
- A callback delivered a result to the test.
- An asynchronous pipeline produced output after multiple steps.

If events can arrive multiple times or out of order, check correlation IDs and payloads instead of expecting an arbitrary item.

## 8. CyclicBarrier and Phaser for Multi-Phase Synchronization

`CyclicBarrier` fits when a fixed number of parties must all reach a point before proceeding:

~~~java
CyclicBarrier barrier = new CyclicBarrier(3);

Callable<String> task = () -> {
    prepareLocalState();
    barrier.await(5, TimeUnit.SECONDS);
    return executeNextPhase();
};
~~~

Each task prepares its local state and waits for the other parties. Once all parties arrive, all are released to execute the next phase.

If one party times out or is interrupted, the barrier may enter a broken state and remaining parties receive `BrokenBarrierException`. Tests should treat that as a coordination failure rather than continuing to reuse a broken barrier as if it were intact.

`Phaser` is more flexible when the number of participating tasks changes or multiple phases are needed:

~~~java
Phaser phaser = new Phaser(1); // Test thread is the first party.

try (ExecutorService executor =
         Executors.newVirtualThreadPerTaskExecutor()) {
    phaser.register(); // Register party for the worker.

    Future<Integer> worker = executor.submit(() -> {
        return phaser.arriveAndAwaitAdvance();
    });

    int phase = phaser.arrive();
    phaser.awaitAdvanceInterruptibly(
        phase,
        5,
        TimeUnit.SECONDS
    );

    worker.get(5, TimeUnit.SECONDS);
}
~~~

The worker and test thread reach the phase in either order; the phase advances only when both have arrived. In real tests, explicitly define which party registers, which deregisters, and who completes the phase. If party counts mismatch, tests can wait forever; use timeout-bounded variants and clean up state in `finally`.

## 9. Testing Concurrency Limits with Semaphore

If a service must cap concurrent operations at N, you can check the invariant using an active counter and `Semaphore`:

~~~java
Semaphore permits = new Semaphore(3);
AtomicInteger active = new AtomicInteger();
AtomicInteger maxObserved = new AtomicInteger();

Callable<Void> task = () -> {
    permits.acquire();

    try {
        int now = active.incrementAndGet();
        maxObserved.accumulateAndGet(now, Math::max);

        try {
            service.performBoundedOperation();
        } finally {
            active.decrementAndGet();
        }
    } finally {
        permits.release();
    }

    return null;
};
~~~

After all Futures complete, assert:

~~~java
assertTrue(maxObserved.get() <= 3);
assertEquals(0, active.get());
~~~

In a complete test, use a latch or barrier so multiple tasks contend for permits together, and use `Future` with timeouts to wait for all tasks to finish.

Put `release()` inside `finally` so an exception does not leak a permit. Forgetting `release()` can leave subsequent tasks waiting forever until the test times out.

## 10. Verifying Happens-Before and Visibility

A common concurrency bug occurs when one thread writes data and another reads it without proper synchronization.

Primitives in `java.util.concurrent` provide memory consistency guarantees. For instance, actions before `countDown()` happen-before actions following a successful `await()` on the same latch.

~~~java
final class SharedState {
    int value;
}

SharedState state = new SharedState();
CountDownLatch published = new CountDownLatch(1);

Future<?> writer = executor.submit(() -> {
    state.value = 42;
    published.countDown();
});

assertTrue(published.await(5, TimeUnit.SECONDS));
assertEquals(42, state.value);

writer.get(5, TimeUnit.SECONDS);
~~~

Here, the test reads `value` after the latch opens. The happens-before relationship ensures the write is visible to the test thread. This example illustrates visibility via synchronization; in real applications, use `volatile` fields, locks, atomics, or concurrent collections aligned with data ownership and invariants.

Do not use sleep or yield to "wait for visibility." They do not create a memory barrier under the Java Memory Model contract.

## 11. Verifying Multiple Valid Outcomes Instead of Forcing One Order

When two independent tasks can run in multiple orders, tests should validate all outcomes permitted by the specification.

For example, if two workers record two independent events into a concurrent collection, the test can verify:

- Both events are present.
- Each event appears only once.
- No invalid intermediate state exists.
- If the specification does not mandate an order, do not assert a strict order.

Assert order only when a mechanism or contract truly guarantees that order, such as the same single-thread executor, an atomically assigned sequence number, or an explicit barrier.

Avoid assertions like "thread A must run before thread B" merely because a local test run happened to observe that order once. The scheduler makes no fixed-order guarantee across independent threads.

## 12. Creating Specific Interleavings When Needed to Catch Race Conditions

A start gate encourages tasks to contend together, but does not force them to pause at a specific instruction. When reproducing a narrow race condition, introduce synchronization checkpoints at business boundaries or use controllable test seams.

For example, for a read-modify-write operation:

1. Actor A reads the current value.
2. Actor B reads that same value.
3. The test waits for signals confirming both have read.
4. The test opens a gate allowing both to proceed with writing.
5. The test checks invariants after both finish.

Steps 3–4 can be expressed with two `CountDownLatch` instances: one counting how many actors reached the post-read point, and one allowing them to continue. Hooks should live in collaborators or test seams rather than adding `Thread.sleep` to production code.

This makes specific interleavings controllable and bugs reproducible. However, test seams must reflect true boundaries of the real operation; if a hook changes semantics or introduces unintended locking, the test may no longer model the production race.

## 13. JUnit Timeout Is a Watchdog, Not a Synchronization Tool

JUnit Jupiter provides `@Timeout` to bound the runtime of a test or lifecycle method:

~~~java
@Test
@Timeout(value = 5, unit = TimeUnit.SECONDS)
void asynchronousOperationCompletes() throws Exception {
    // Use latches/Futures/queues to wait for concrete events.
}
~~~

Apply timeouts at two levels:

- Local timeouts on `await`, `Future.get`, `poll`, or barriers to identify which wait stalled.
- Test-level `@Timeout` to protect the suite from a deadlocked or non-terminating test.

Set timeouts generously enough that slow CI does not produce false failures. Base values on realistic test duration and execution environment; never use timeouts to infer thread ordering.

A timeout also does not clean up workers automatically. When a test fails, open gates in `finally`, cancel Futures if appropriate, call `shutdownNow()`, or close the executor and await bounded termination. Tasks must respond to interruption rather than swallowing `InterruptedException` and running forever.

## 14. Cleaning Up Executors and Handling Interruption

A test that creates threads is responsible for terminating them, even when assertions fail.

With Java 21, `ExecutorService` implements `AutoCloseable`, allowing try-with-resources. On block exit, `close()` starts an orderly shutdown and waits for tasks to finish. Ensure tasks have exit paths and are not stuck on unreleased latches.

When tasks must be actively cancelled, use:

~~~java
future.cancel(true);
executor.shutdownNow();
boolean terminated =
    executor.awaitTermination(5, TimeUnit.SECONDS);
~~~

`cancel(true)` and `shutdownNow()` request interruption; they cannot force a task that ignores interrupts or is blocked in a non-interruptible native call to stop immediately. Tasks should propagate `InterruptedException` or restore the interrupt status if they cannot propagate it.

Never let a test method return while workers are still mutating shared state. Doing so corrupts subsequent tests and causes intermittent failures.

## 15. When to Use jcstress?

JUnit works well for business tests and integration tests that can be coordinated cleanly via latches, barriers, queues, or Futures. Yet some bugs stem from the Java Memory Model, CPU reordering, or extremely rare interleavings that are hard to trigger in a single unit test run.

OpenJDK `jcstress` is a specialized harness for studying concurrency correctness across the JVM, class libraries, and hardware. A `jcstress` test defines state, concurrent actors, observed outcomes, and permitted versus forbidden outcomes.

Consider `jcstress` when developing:

- Lock-free algorithms or concurrent data structures.
- Code using `volatile`, `VarHandle`, or compare-and-set with subtle invariants.
- Foundational libraries with critical memory-ordering contracts.
- Bugs appearing only under certain interleavings or CPU architectures.

`jcstress` runs many iterations probabilistically: observing no forbidden outcome in one run does not prove an outcome is impossible. It complements unit/integration tests rather than replacing standard business verification.

## 16. Checklist for Writing Stable Concurrent Tests

- [ ] Define invariants or permitted outcomes before writing the test.
- [ ] Use latches, barriers, phasers, queues, or Futures to coordinate.
- [ ] Use a start gate to launch competing operations closely together.
- [ ] Use timeouts so tests fail clearly when waits make no progress.
- [ ] Do not use `Thread.sleep` or `Thread.yield` as synchronization mechanisms.
- [ ] Do not assert execution order unless the contract guarantees order.
- [ ] Use test seams to steer specific interleavings only when truly needed.
- [ ] Wait for Futures to finish before inspecting shared state.
- [ ] Verify visibility through API-guaranteed happens-before relationships.
- [ ] Open gates and clean up executors in all exit paths.
- [ ] Ensure tasks respond to interruption and leave no lingering workers.
- [ ] Use `jcstress` for primitives/algorithms requiring deep Java Memory Model analysis.

## Official References

- [Java SE 21 API — java.util.concurrent package summary and memory consistency](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/package-summary.html)
- [Java SE 21 API — CountDownLatch](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CountDownLatch.html)
- [Java SE 21 API — CyclicBarrier](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CyclicBarrier.html)
- [Java SE 21 API — Phaser](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Phaser.html)
- [Java SE 21 API — ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [JUnit Jupiter — Timeout](https://docs.junit.org/5.13.0/api/org.junit.jupiter.api/org/junit/jupiter/api/Timeout.html)
- [OpenJDK jcstress — Java Concurrency Stress](https://github.com/openjdk/jcstress)
