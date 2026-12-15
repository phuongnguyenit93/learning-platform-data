# Testing Overload, Timeouts, and Interruption While Waiting

## 1. Goal: prove behavior and protect the test suite from hanging

A test for `BlockingDeque` must do more than verify the right element comes out. It must also answer three questions: when conditions are not met, does the operation avoid finishing incorrectly; when conditions are satisfied, does it proceed; and when interrupted, does the task exit properly?

In concurrent programs, a "works on my machine" result can come from a lucky execution order. Conversely, an infinitely waiting test can stall the entire test suite when a bug occurs. Therefore, you must verify both **the operation contract** and **wait bounds for the test suite itself**.

Overload in this article refers to a producer trying to add work when a bounded deque is full. It differs from a consumer waiting because the deque is empty, though both require testing wait paths and interrupt paths.

## 2. Build a behavior matrix before writing code

On `BlockingDeque`, add/remove methods have non-waiting, waiting, and timed-waiting forms. `takeFirst`/`takeLast` wait for data; `putFirst`/`putLast` wait for space; timed `poll` returns `null` if nothing is retrieved; timed `offer` returns `false` if nothing is inserted. Waiting calls can throw `InterruptedException`. [BlockingDeque contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingDeque.html)

| Scenario | Stimulus created by test | What must be verified |
| --- | --- | --- |
| Full deque | Try non-waiting `offer` | Returns `false`, existing data intact |
| Full deque | Call `add` | Throws `IllegalStateException`, nothing added |
| Empty deque | Call `take`, then add data | Has not completed before adding; then retrieves and removes item |
| Full deque | Call `put`, then remove an item | Has not completed before space opens; then inserts successfully |
| No data/space for entire wait | Call timed `poll`/`offer` | Returns `null`/`false`, state unchanged |
| Condition still unmet | Interrupt thread executing waiting call | Throws `InterruptedException`; task exits |
| Multiple producers/consumers | Run a bounded batch with job IDs | Capacity respected, no loss/duplication outside defined policy |

Both ends should be covered. Do not pack too many conditions into one case: a timeout test should not simultaneously have a random producer inserting data, because then both getting an item and timing out would be valid outcomes.

## 3. Three distinct timeouts that are easy to confuse

For example, `queue.pollFirst(40, MILLISECONDS)` observed via `future.get(5, SECONDS)` involves at least two independent timeouts:

- **Business timeout of the operation:** the 40 ms `pollFirst` uses to wait for an element.
- **Guard timeout of the test suite:** the 5 seconds spent waiting for the task to finish and failing if it stalls.

There is also an observation window such as `get(80, MILLISECONDS)` to verify a task has not reported completion during a period with no data/space.

`Future.get` timing out throws `TimeoutException` on the observer thread; it does not cancel the task and does not prove the deque call returned. Cancellation is a separate operation. Exceptions thrown inside the task are observed via `ExecutionException`, with the root cause in `getCause()`. [Future documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html)

Therefore, never write a test saying "catching `TimeoutException` from `Future.get` means `poll` timed out properly." To test `poll`'s timeout, you must obtain **the task's `null` return value**; if the 5-second guard timeout expires first, the test fails.

## 4. Coordinate ordering with signals, not sleep guesses

A fragile pattern is starting a thread, calling `sleep(100)`, and assuming it has entered `takeFirst()`. A heavily loaded machine might not have scheduled the new thread yet. A fast machine might complete another branch before you observe it.

Use signals like `CountDownLatch` to know a task reached a specific point. However, a latch placed right before a deque call **only confirms that point was reached**, not that at some later instant the thread is in `WAITING` state.

A sound contract-level test keeps the success condition impossible: no producer while testing `take` on an empty deque; no consumer while testing `put` on a full deque. After observing that the task has not reported completion, the test explicitly changes one condition and awaits the result with a guard timeout.

This tests observable behavior without depending on internal thread names, lock implementation, or JVM thread states at a sampled moment. A finite observation window is still not a mathematical proof over every possible schedule.

## 5. Standalone test suite runnable on Java 17+

Save the full program below as `DequeWaitingTest.java`. It uses only the JDK, requiring no JUnit or external libraries. The `check` helper always runs; there is no need for `-ea` as with the `assert` keyword.

`Running` manages a worker task: signals start, captures the result via `FutureTask`, bounds every result wait, and cleans up the thread in `close()`. Using `FutureTask` brings task exceptions back to the test thread instead of merely printing and ignoring them. [FutureTask documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/FutureTask.html)

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.BlockingDeque;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.FutureTask;
import java.util.concurrent.LinkedBlockingDeque;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class DequeWaitingTest {
    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    private static final class Running<T> implements AutoCloseable {
        final CountDownLatch started = new CountDownLatch(1);
        final FutureTask<T> result;
        final Thread thread;

        Running(Callable<T> action) {
            result = new FutureTask<>(() -> {
                started.countDown();
                return action.call();
            });
            thread = new Thread(result, "deque-test-worker");
            thread.setDaemon(true);
            thread.start();
        }

        void awaitStarted() throws InterruptedException {
            check(started.await(5, TimeUnit.SECONDS), "worker did not start");
        }

        void stillPending() throws Exception {
            awaitStarted();
            try {
                result.get(80, TimeUnit.MILLISECONDS);
                throw new AssertionError("operation completed unexpectedly");
            } catch (TimeoutException expected) {
                // The operation has not reported completion.
            }
        }

        T get() throws Exception {
            return result.get(5, TimeUnit.SECONDS);
        }

        @Override
        public void close() throws InterruptedException {
            thread.interrupt();
            thread.join(5000);
            check(!thread.isAlive(), "worker leaked");
        }
    }

    private static <T> T guarded(Callable<T> action) throws Exception {
        try (Running<T> running = new Running<>(action)) {
            running.awaitStarted();
            return running.get();
        }
    }

    private static void capacity() {
        BlockingDeque<Integer> q = new LinkedBlockingDeque<>(2);
        check(q.offerLast(1), "insert 1");
        check(q.offerLast(2), "insert 2");
        check(!q.offerFirst(3), "full offer must fail");
        try {
            q.addLast(4);
            throw new AssertionError("full add must throw");
        } catch (IllegalStateException expected) {
            // Expected for a full deque.
        }
        check(q.remainingCapacity() == 0, "capacity changed");
        check(new ArrayList<>(q).equals(List.of(1, 2)), "data changed");
    }

    private static void timeouts() throws Exception {
        BlockingDeque<Integer> q = new LinkedBlockingDeque<>(1);
        check(guarded(() -> q.pollFirst(40, TimeUnit.MILLISECONDS)) == null,
                "empty pollFirst must return null");
        check(guarded(() -> q.pollLast(40, TimeUnit.MILLISECONDS)) == null,
                "empty pollLast must return null");
        check(q.isEmpty(), "poll created an element");
        check(q.offerLast(10), "initial insert");
        check(!guarded(() -> q.offerFirst(20, 40, TimeUnit.MILLISECONDS)),
                "full timed offerFirst must fail");
        check(!guarded(() -> q.offerLast(30, 40, TimeUnit.MILLISECONDS)),
                "full timed offerLast must fail");
        check(new ArrayList<>(q).equals(List.of(10)), "timed offer changed data");
    }

    private static void unblock(boolean first) throws Exception {
        BlockingDeque<Integer> q = new LinkedBlockingDeque<>(1);
        try (Running<Integer> take = new Running<>(
                () -> first ? q.takeFirst() : q.takeLast())) {
            take.stillPending();
            check(q.offerLast(7), "supply element");
            check(take.get() == 7, "wrong element");
            check(q.isEmpty(), "take did not remove element");
        }

        check(q.offerLast(10), "fill deque");
        try (Running<Void> put = new Running<>(() -> {
            if (first) q.putFirst(20); else q.putLast(20);
            return null;
        })) {
            put.stillPending();
            check(Integer.valueOf(10).equals(q.pollFirst()), "remove original");
            put.get();
            check(new ArrayList<>(q).equals(List.of(20)), "put lost element");
        }
    }

    private static void expectInterrupted(Running<?> running) throws Exception {
        running.stillPending();
        running.thread.interrupt();
        try {
            running.get();
            throw new AssertionError("operation ignored interrupt");
        } catch (ExecutionException expected) {
            check(expected.getCause() instanceof InterruptedException,
                    "wrong failure: " + expected.getCause());
        }
    }

    private static void interrupts(boolean first) throws Exception {
        BlockingDeque<Integer> q = new LinkedBlockingDeque<>(1);
        try (Running<Integer> take = new Running<>(
                () -> first ? q.takeFirst() : q.takeLast())) {
            expectInterrupted(take);
            check(q.isEmpty(), "interrupted take changed data");
        }

        check(q.offerLast(10), "fill deque");
        try (Running<Void> put = new Running<>(() -> {
            if (first) q.putFirst(20); else q.putLast(20);
            return null;
        })) {
            expectInterrupted(put);
            check(new ArrayList<>(q).equals(List.of(10)),
                    "interrupted put changed data");
        }
    }

    public static void main(String[] args) throws Exception {
        capacity();
        System.out.println("capacity PASS");
        timeouts();
        System.out.println("timeouts PASS");
        for (boolean first : new boolean[] {true, false}) {
            String end = first ? "first" : "last";
            unblock(first);
            System.out.println("unblock-" + end + " PASS");
            interrupts(first);
            System.out.println("interrupt-" + end + " PASS");
        }
        System.out.println("ALL PASS");
    }
}
```

Compile and run:

```shell
javac -encoding UTF-8 DequeWaitingTest.java
java DequeWaitingTest
```

Output when all cases pass:

```text
capacity PASS
timeouts PASS
unblock-first PASS
interrupt-first PASS
unblock-last PASS
interrupt-last PASS
ALL PASS
```

If any check fails or a guard timeout expires, the program exits with an error rather than printing `ALL PASS`. Output lines are printed by the main thread after checks complete, so there is no need to predict interleaved print order across threads.

## 6. What does each test group actually prove?

### 6.1. capacity: overload does not corrupt queued data

The deque has capacity 2 and holds `[1, 2]`. Adding a third element at the front via `offerFirst` must fail, and `addLast` must throw the right exception. The test verifies the contents remain `[1, 2]`, rather than checking only return values.

Checking post-state catches bugs such as accidentally evicting an old element to make room or inserting in the wrong branch. Copying via `ArrayList` here is well-defined because no other thread is mutating the deque.

This is a controlled functional overload case. It is neither a throughput benchmark nor a memory-pressure test adding millions of elements.

### 6.2. timeouts: must retrieve the result from the timed operation itself

Two `poll` calls run on an empty deque with no producer. Two timed `offer` calls run on a full deque with no consumer. The test suite awaits actual results via `guarded`, then checks that data remains untouched.

The 5-second timeout guards the test suite in case a buggy call hangs. It does not alter the 40 ms timeout of the operation under test. This verifies outcomes and termination; it does not test millisecond-level timing precision.

### 6.3. unblock: when the condition is satisfied, the call proceeds

For `take`, the test starts empty, observes it is still pending, and only then supplies `7`. For `put`, the deque already holds `10`; only after observing it is still pending does it remove `10` to free space.

These two checks complement each other. Testing only timeouts/interrupts without testing successful resumption can miss a class of bugs where a waiting call fails to wake when the condition changes.

With a capacity-1 deque, this test focuses on waiting conditions at each end. It does not prove multi-element ordering across both ends; a separate test with larger capacity is needed to distinguish `first` from `last` ordering.

### 6.4. interrupts: verify the interrupt cause, not just Future state

No side makes the empty deque non-empty or the full deque non-full in this case. After observing the task is still pending, the test thread calls `interrupt()` directly on the worker thread and awaits the exception forwarded by `FutureTask`.

`cancel(true)` is not used here because once a `Future` is cancelled, observing `CancellationException` only confirms the `Future`'s cancelled state; it does not prove the inner code reacted with an `InterruptedException`. This test needs to inspect the failure cause from the deque call.

The latch and observation window do not guarantee the interrupt signal arrives after a specific machine instruction inside the method. It may arrive right before or during the wait; the deque condition remains unsatisfiable either way. If you need to test an exact internal point of a custom class, design a dedicated coordination hook instead of treating this pattern as proof of internal scheduling.

### 6.5. close: every branch must clean up

`try-with-resources` calls `close` even if an assertion or task fails. The thread is interrupted, joined for up to 5 seconds, and checked to ensure it is no longer alive. In production applications, handling `InterruptedException` usually follows the task-management layer's propagation/flag-restoration rules; in this test suite, the cause is forwarded for inspection.

`setDaemon(true)` is only a safety net so a buggy thread does not keep the JVM alive after the test suite reports failure. It does not replace thread cleanup: `close` still enforces that no worker thread leaks. For hung code that ignores interruption, process/CI-level timeouts are also needed to stop the entire suite.

## 7. Checking timing without creating flaky tests

Never write `elapsedMillis == 40`. Actual elapsed time is affected by timer resolution, CPU scheduling, GC, and runtime environment. A wait timeout is not a promise that the caller's next statement runs at that exact instant.

If you need to observe duration, use the difference between two `System.nanoTime()` calls, suitable for elapsed intervals; do not use it as wall-clock date/time. [System.nanoTime documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.html#nanoTime())

The snippet below illustrates measuring a single call; `q` is an empty deque owned by the test case and the enclosing method must handle `InterruptedException`:

```java
long started = System.nanoTime();
Integer item = q.pollFirst(40, TimeUnit.MILLISECONDS);
long elapsedNanos = System.nanoTime() - started;
if (item != null) {
    throw new AssertionError("Unexpected element");
}
// Record elapsedNanos for diagnostics or evaluation against a defined budget.
```

If setting an upper bound on duration in CI, leave environment headroom and distinguish progress failures from an overloaded test machine. Do not pick a tight threshold near 40 ms and treat minor overshoots as concurrency bugs.

Conversely, do not make thresholds so wide that they hide real bugs. Contract testing, application latency-budget checks, and performance benchmarking are three distinct goals; each requires its own execution setup and criteria.

## 8. Scaling up to reconciled load tests

A full deque in a small unit test does not prove the whole system handles overload properly. To test an application pipeline, you can structure a bounded load run as follows:

1. Give every job a unique ID; fix producer count, consumer count, total job count, and capacity in the test configuration.
2. Hold consumers behind a test-controlled start gate. Let producers attempt insertions via `offer` to reach fullness deterministically without depending on CPU speed.
3. Record accepted IDs and rejected IDs separately. If no consumer has started and capacity is 3, the first three additions succeed and subsequent ones follow the full-queue policy.
4. Open the gate for consumers, process the admitted set, and await completion under an overall timeout.
5. Reconcile: every accepted ID reached a definite terminal state without duplicate processing; rejected IDs were never acknowledged as succeeded. For policies permitting dropping/coalescing, the corresponding reason must be recorded.

After the controlled gated test, run contention tests with producers and consumers active together. Repetition increases the odds of hitting bad schedules, though it does not turn a load test into a formal proof of concurrency correctness.

Do not claim "capacity was never exceeded" just because a sampler saw `size()` stay small. Sampling can miss brief states; it is useful for telemetry, while job-ID reconciliation and invariants must be checked independently.

When reconciling a full pipeline, distinguish at least: admitted, waiting, running, succeeded, failed, and cancelled by policy. An empty deque does not mean all jobs finished: consumers may still be processing items already removed.

## 9. Edge cases worth adding to your application test suite

| Additional case | Defect it can catch |
| --- | --- |
| Element/space appears before timeout expires | Timed branch fails to resume even though condition is met |
| Interrupting timed `poll`/`offer` | Interrupts ignored in timed variants |
| Interrupt already pending before call | Only handles interrupts arriving after waiting begins |
| Timeout expires right before producer adds data | Confuses timed-out result with later data; cancels wrong task |
| Multiple threads stopped while deque is full | Producers fail to exit, hanging shutdown |
| All workers re-enqueue failed items into full deque | Dependency cycle leaves nobody freeing space |
| New work and interrupt occur close together | Overly strict assertions about outcomes the schedule cannot guarantee |

For races between adding data and interruption, do not enforce a single outcome if the application contract makes no such guarantee. Check the set of allowed outcomes and reconcile data: the element may have been successfully taken before the interrupt signal, or the task may exit due to interruption. Policy for already-taken work must be defined by the application.

Never use `Thread.stop`, forcibly kill threads, or abandon failing threads to make a test suite "green." Also never merely print a stack trace on a worker thread and report the test passed; errors must propagate back to the thread driving the test suite.

## 10. Reinforcement exercises

- Add a `pollLast(1, SECONDS)` case on an empty deque; the test supplies exactly one element after the task signals start. Verify receiving the element before the guard timeout and an empty deque afterward.
- Add a timed `offerFirst` case on a full deque; free space and verify insertion succeeds. Keep the operation timeout generous enough that you test the contract rather than machine speed.
- Add two interrupt cases for timed `pollFirst` and `offerLast`, verifying the `InterruptedException` cause through `Future` like the existing interrupt cases.
- Replace the application's response to `false` with a branch that intentionally reports success. Design the reconciliation check so the test suite catches that discrepancy.

A useful test suite for waiting paths needs a clear entry condition, an actor that changes the condition or interrupts, reconciled outcomes, and a bounded resource-cleanup path.
