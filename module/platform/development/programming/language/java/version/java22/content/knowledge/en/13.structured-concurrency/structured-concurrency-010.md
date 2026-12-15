# Testing Success, Partial Failure, Timeout, and Task Leaks

## 1. Verifying Both Outcomes and Lifecycle

A concurrent method can return the right data and still leave work running past its intended lifetime. Therefore, testing Structured Concurrency needs to observe at least two categories of properties:

- **Outcomes:** what data is returned, what errors propagate, and how timeouts are classified.
- **Lifecycle:** which tasks ran, which tasks received cancellation requests, whether cleanup executed, and whether any task threads remain alive after closing the scope.

This article belongs to the Structured Concurrency chapter of the Java 22 module, while focusing on knowledge that still applies in modern Java. Structured Concurrency existed in Java 22 as a preview and continued changing its API. **The illustrative code in this article uses JDK 27**, where the feature remains in its seventh preview per reference documentation dated 2026-11-25. See [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html).

Do not use class names, method names, or exception types from older preview rounds to infer the behavior of the JDK 27 examples.

## 2. Defining the Contract Before Writing Assertions

Suppose a method loads profile and inventory to construct page data. Both components are mandatory.

Initial test matrix:

| Scenario | Controlled Setup | Outcome to Assert | Lifecycle Property |
| --- | --- | --- | --- |
| All succeed | Two dependencies return deterministic data | Composite object contains both exact values | Tasks have finished |
| One mandatory component fails | Task A is running and waiting; B throws marker error | Original error is preserved in cause | A receives cancellation and runs cleanup |
| Report allowing partial failure | One source returns data, one source throws error | Keep success and failure separately per policy | Tasks complete before scope finishes closing |
| Timeout | One dependency waits until cancelled | Distinguish expiration from business error | No tasks belonging to scope remain running after close |
| One success suffices to conclude | One candidate is already waiting, another returns valid result | Returns winning candidate's result | Remaining candidate is cancelled and stops |

“Partial failure” has no single expected outcome for every method. With mandatory data, the aggregating method may have to fail. With per-source independent reporting, preserving partial data may be the right contract.

In JDK 27, the scope's default policy requires tasks to succeed and throws if any task fails. `allUntil(task -> false)` serves collecting outcomes; `anySuccessfulOrThrow()` serves needing a single success. These policies require different assertions; see [`Joiner` specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html).

## 3. Controlling Events with Latches

### 3.1. Why Adding `sleep` Alone Makes Tests Unreliable

The following reasoning pattern does not guarantee event ordering:

```text
launch task
sleep 50 ms
assume task has started
trigger error in another task
```

A busy CI machine might not schedule the first task within 50 ms. The test then exercises a different execution schedule than intended.

Instead, the first task signals `entered.countDown()`. The failing task awaits that signal before throwing.

```mermaid
sequenceDiagram
    participant P as Coordinator thread
    participant A as Waiting task
    participant B as Failing task
    P->>A: fork
    P->>B: fork
    A->>B: entered.countDown()
    A->>A: wait at gate
    B->>B: await entered completes
    B-->>P: throw predetermined error
    P->>A: scope requests cancellation
    A->>A: receive interrupt and run finally
    P->>P: close scope then verify no tasks remain
```

`CountDownLatch` provides a one-shot waiting signal. Actions before `countDown()` have a happens-before relationship with actions after the corresponding `await()` completes successfully. See [`CountDownLatch`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CountDownLatch.html).

### 3.2. Coordination Wait Limits Differ from Application Deadlines

In the illustrative code:

- Latches used to establish event ordering have a 5-second wait limit.
- Normal cases give the scope a 10-second budget.
- The timeout case sets a 100 ms budget and intentionally holds one dependency incomplete.

These numbers serve the test fixture, not performance benchmarks. If a latch is not opened within the wait limit, the test reports a missing setup event rather than hanging indefinitely.

A top-level test-process timeout in CI is still necessary. A scope's deadline cannot replace that limit if a bug causes a task to ignore cancellation.

## 4. Illustrative Test Suite Using JDK 27

The example below requires no testing library outside the JDK. The `check` helper throws `AssertionError`, so it does not depend on the `-ea` flag.

`loadPage` is the application method under test. The passed-in `Callable` arguments serve as dependency test doubles to inject errors, hold a task at a point, or return deterministic data.

`Tracker` tracks the threads that actually execute dependencies. `BlockingProbe` simulates a dependency that responds to interruption and records cleanup execution.

Save the code as `StructuredConcurrencyChecks.java` if you want to practice:

```java
import java.time.Duration;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.CancelledByTimeoutException;
import java.util.concurrent.StructuredTaskScope.Joiner;
import java.util.concurrent.StructuredTaskScope.Subtask.State;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public class StructuredConcurrencyChecks {
    private static final Duration NORMAL_BUDGET = Duration.ofSeconds(10);

    record Page(String profile, int stock) {}

    static Page loadPage(
            Callable<String> profileCall,
            Callable<Integer> stockCall,
            Duration budget
    ) throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                config -> config.withTimeout(budget))) {
            var profile = scope.fork(profileCall);
            var stock = scope.fork(stockCall);

            scope.join();
            return new Page(profile.get(), stock.get());
        }
    }

    public static void main(String[] args) throws Exception {
        successReturnsBothValues();
        partialFailureCancelsSibling();
        partialReportKeepsSuccessfulValue();
        timeoutHasExpectedCause();
        firstSuccessStopsLoser();
        System.out.println("5 checks passed");
    }

    static void successReturnsBothValues() throws Exception {
        var tracker = new Tracker();
        var bothEntered = new CountDownLatch(2);

        Page actual = loadPage(
                tracker.wrap(() -> {
                    bothEntered.countDown();
                    awaitSignal(bothEntered, "both dependencies entered");
                    return "Alice";
                }),
                tracker.wrap(() -> {
                    bothEntered.countDown();
                    awaitSignal(bothEntered, "both dependencies entered");
                    return 12;
                }),
                NORMAL_BUDGET
        );

        check(actual.equals(new Page("Alice", 12)), "wrong page data");
        check(tracker.threads.size() == 2, "expected both dependencies");
        tracker.assertStopped();
    }

    static void partialFailureCancelsSibling() throws Exception {
        var tracker = new Tracker();
        var slow = new BlockingProbe();
        var original = new IllegalStateException("stock-down");

        try {
            try {
                loadPage(
                        tracker.wrap(slow::run),
                        tracker.wrap(() -> {
                            awaitSignal(slow.entered, "profile entered");
                            throw original;
                        }),
                        NORMAL_BUDGET
                );
                throw new AssertionError("expected dependency failure");
            } catch (ExecutionException failure) {
                check(failure.getCause() == original, "lost original cause");
            }

            check(slow.sawInterrupt.get(), "profile did not observe interrupt");
            check(slow.cleaned.get(), "profile cleanup did not run");
            tracker.assertStopped();
        } finally {
            slow.release.countDown();
        }
    }

    static void partialReportKeepsSuccessfulValue() throws Exception {
        var tracker = new Tracker();
        var original = new IllegalArgumentException("one-source-down");

        try (var scope = StructuredTaskScope.open(
                Joiner.<String>allUntil(task -> false),
                config -> config.withTimeout(NORMAL_BUDGET))) {
            scope.fork(tracker.wrap(() -> "profile-data"));
            scope.fork(tracker.<String>wrap(() -> {
                throw original;
            }));

            var subtasks = scope.join();

            check(subtasks.size() == 2, "missing report item");
            check(subtasks.get(0).state() == State.SUCCESS,
                    "successful source was discarded");
            check(subtasks.get(0).get().equals("profile-data"),
                    "wrong partial value");
            check(subtasks.get(1).state() == State.FAILED,
                    "failure was hidden");
            check(subtasks.get(1).exception() == original,
                    "wrong source failure");
        }

        tracker.assertStopped();
    }

    static void timeoutHasExpectedCause() throws Exception {
        var tracker = new Tracker();
        var slow = new BlockingProbe();

        try {
            try {
                loadPage(
                        tracker.wrap(slow::run),
                        tracker.wrap(() -> 12),
                        Duration.ofMillis(100)
                );
                throw new AssertionError("expected timeout");
            } catch (ExecutionException failure) {
                check(failure.getCause() instanceof CancelledByTimeoutException,
                        "wrong timeout cause");
            }

            if (slow.entered.getCount() == 0) {
                check(slow.sawInterrupt.get(),
                        "started dependency did not observe interrupt");
                check(slow.cleaned.get(), "started dependency was not cleaned");
            }
            tracker.assertStopped();
        } finally {
            slow.release.countDown();
        }
    }

    static void firstSuccessStopsLoser() throws Exception {
        var tracker = new Tracker();
        var loser = new BlockingProbe();

        try {
            String winner;
            try (var scope = StructuredTaskScope.open(
                    Joiner.<String>anySuccessfulOrThrow(),
                    config -> config.withTimeout(NORMAL_BUDGET))) {
                scope.fork(tracker.wrap(loser::run));
                scope.fork(tracker.wrap(() -> {
                    awaitSignal(loser.entered, "loser entered");
                    return "valid-result";
                }));

                winner = scope.join();
            }

            check(winner.equals("valid-result"), "wrong winning value");
            check(loser.sawInterrupt.get(), "loser did not observe interrupt");
            check(loser.cleaned.get(), "loser cleanup did not run");
            tracker.assertStopped();
        } finally {
            loser.release.countDown();
        }
    }

    static final class BlockingProbe {
        final CountDownLatch entered = new CountDownLatch(1);
        final CountDownLatch release = new CountDownLatch(1);
        final AtomicBoolean sawInterrupt = new AtomicBoolean();
        final AtomicBoolean cleaned = new AtomicBoolean();

        String run() throws InterruptedException {
            try {
                entered.countDown();
                release.await();
                return "released";
            } catch (InterruptedException interrupted) {
                sawInterrupt.set(true);
                throw interrupted;
            } finally {
                cleaned.set(true);
            }
        }
    }

    static final class Tracker {
        final ConcurrentLinkedQueue<Thread> threads =
                new ConcurrentLinkedQueue<>();
        final AtomicInteger active = new AtomicInteger();

        <T> Callable<T> wrap(Callable<T> task) {
            return () -> {
                threads.add(Thread.currentThread());
                active.incrementAndGet();
                try {
                    return task.call();
                } finally {
                    active.decrementAndGet();
                }
            };
        }

        void assertStopped() {
            check(active.get() == 0, "dependency body is still running");
            for (Thread thread : threads) {
                check(!thread.isAlive(), "subtask thread is still alive");
            }
        }
    }

    static void awaitSignal(CountDownLatch signal, String event)
            throws InterruptedException {
        check(signal.await(5, TimeUnit.SECONDS),
                "setup event not observed: " + event);
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Compile and run using the **exact JDK 27 toolchain**, enabling preview at both steps:

```shell
javac --enable-preview --release 27 StructuredConcurrencyChecks.java
java --enable-preview StructuredConcurrencyChecks
```

If all assertions pass, the program is expected to print:

```text
5 checks passed
```

The commands and preview API in the example target Java 27, not compiling backward to Java 22. See [current Structured Concurrency guide](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html).

## 5. Understanding What Each Check Tests

### 5.1. Success: Complete Data and Not Accidentally Sequential

Both dependencies wait for `bothEntered` to reach 0 before returning data. If a change causes the code to finish calling the first dependency before calling the second, the signal never completes and the test fails after the setup wait limit.

The assertion on `Page` verifies aggregated data; the recorded thread count verifies both dependencies actually ran. Finally, `assertStopped()` confirms lifecycle termination.

This is a purposeful coordination test, not a check that code runs faster than an arbitrary millisecond threshold.

### 5.2. Mandatory Partial Failure: Preserving Root Error and Cancelling Sibling

The failing task waits on `slow.entered`, ensuring the other dependency entered its body before throwing.

The test checks three distinct things:

1. `ExecutionException` preserves the exact marker error object in its cause.
2. The waiting dependency observed `InterruptedException`.
3. Both the `finally` block and the thread lifecycle finished.

Do not catch generic `Exception` and treat any error as expected. If the method fails to throw, `AssertionError` must escape and fail the check.

### 5.3. Partial Report: Not Losing the Succeeded Part

The report case uses `allUntil(task -> false)` and does not request cancellation on source error. The handle list is checked in fork order, not completion order.

Always inspect state before calling `get()` or `exception()`. These two methods have different preconditions; see [`Subtask`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html).

If the application converts handles into a report DTO, assert on that DTO in your real test suite: source name, data, error, and missing-data state. The demonstration retains handles to keep the mechanism clear.

### 5.4. Timeout: Cancellation May Occur Before a Dependency Starts

Timeout begins when the scope opens. In an environment with scheduling delays, a task might not even start before the scope is cancelled.

Therefore, the timeout check always verifies the timeout cause, but only requires `BlockingProbe` interruption and cleanup **if the probe actually entered its body**. It does not require the started-dependency count to equal two.

The mandatory failure check earlier is the one that explicitly tests “already started before being cancelled”, via the latch handshake.

Under JDK 27's default policy, timeout is reported via `ExecutionException` with cause `CancelledByTimeoutException`; see [timeout cause specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.CancelledByTimeoutException.html) and [timeout configuration](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Configuration.html).

### 5.5. One Success: The Losing Candidate Must Also Stop

Having the right result from the winning candidate is not enough to prove correct lifecycle coordination. `firstSuccessStopsLoser` forces the losing candidate to start before the winning candidate returns.

After the scope closes, the test checks that the losing candidate received interruption, ran cleanup, and left no live threads. This covers the early-success exit path, distinct from failure or timeout exit paths.

If the application requires acceptance criteria on data, add a case where one candidate returns very quickly but fails the criteria while another returns valid data. In that case, the returned value must satisfy the business rule.

## 6. Detecting Task Leaks at the Right Moment

### 6.1. After `join` Is Not Yet After All Threads Have Stopped

A scope can reach a conclusion when one task fails or one candidate succeeds. Remaining tasks still need time to respond to the cancellation request.

`close()` waits for task threads belonging to the scope to finish. Therefore, the “no tasks running” assertion in the example is placed **after exiting try-with-resources**, or after `loadPage` has returned or thrown past scope closure.

Placing the assertion immediately after `join()` inside the block can fail on a task that is legitimately cleaning up. See [scope close contract](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html#close()).

### 6.2. Active Counter Reaching Zero Does Not Prove Threads Terminated

`active` reaches 0 when the dependency body exits `finally`. The thread may still be finishing coordination steps.

Thus, `Tracker` checks both the counter and `Thread.isAlive()` on recorded thread references. There is no need to add a sleep after a scope has closed properly per contract.

Fixture data must also be safe for concurrent access. The example uses [`ConcurrentLinkedQueue`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ConcurrentLinkedQueue.html) to store thread references and [`AtomicInteger`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html) to update the counter.

### 6.3. Coverage Only Extends to Managed Work

The illustrative `Tracker` tracks wrapped dependencies. It does not automatically detect work a dependency spawns elsewhere.

For example, a dependency that submits work to another executor and returns can allow its body and scope thread to finish while the submitted task keeps running. In that case, track the submitted task and its cancellation contract as well.

In a real application, attach work to a request or task-group identifier, record start/end events, and verify no active tasks remain for that group once the call completes.

Avoid concluding based on total JVM thread count. That is shared across many unrelated components and does not isolate the lifecycle of the request under test.

## 7. Timeout Testing Is Not Performance Benchmarking

An assertion like “the method must finish in exactly 100 ms” mixes multiple goals:

- Whether the scope used the right deadline.
- Whether the dependency responded to cancellation.
- Whether the test machine scheduled CPU promptly.
- How long resource cleanup took.

The test suite above focuses on outcome classification and post-timeout cleanup. Measuring latency against SLAs requires a separate benchmark with an appropriate environment and statistical criteria.

If you still need a total duration cap on an integration test, use a justified tolerance while recording timestamps: scope open, dependency start, cancellation observed, cleanup finished, and method return. When measuring intervals within the JVM, use a monotonic clock like `System.nanoTime()`.

With JDK 27's `allUntil(task -> false)`, timeout does not automatically make `join()` throw an exception; it can return a list containing `UNAVAILABLE` entries. Tests for that path must verify the partial-data contract rather than reusing `loadPage`'s exception assertions.

Per [`Subtask.State`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.State.html), `UNAVAILABLE` can appear when a task has not finished or its outcome was not recorded before scope cancellation. Do not treat this state as `SUCCESS`, and do not require it to always be `FAILED` with an `InterruptedException`.

## 8. Bringing Checks Into Real Applications

The example uses a `cleaned` flag as a marker that `finally` ran; it does not prove a real network connection or resource was released.

At the integration level, add observations tied to specific dependencies:

| Dependency or Resource | What to Observe |
| --- | --- |
| HTTP connections | How the client responds to cancellation, closes bodies, and finishes calls |
| Database queries | Timeout/cancel per driver contract and connection reusability |
| Concurrency-limiting permits | Permits are returned on both success and failure |
| Buffers or closeable resources | Release/close operations are actually invoked |
| Work submitted to another executor | No tasks or callbacks for the request remain after completion |
| Nested scopes | Child calls finish and leave no work outside managed boundaries |

Interruption is a cooperative request. A dependency that ignores interrupts can make `close()` wait for a long time. In code catching `InterruptedException`, propagate it or restore interrupted status per the proper contract; see [Thread Interruption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html#interruption).

To test a dependency that deliberately refuses cancellation, use a separate test process with an overall timeout and diagnostics capture before process termination. Do not put an infinite, interrupt-ignoring fake into the same process as the entire test suite without safeguards.

When a test framework uses a separate thread to enforce test timeouts, create and use the scope completely inside the thread executing that test case. Do not create a scope on a fixture thread and then fork, join, or close from a different thread.

## 9. Hasty Conclusions Tests Easily Make Wrongly

| Hasty Conclusion | Evidence Needed |
| --- | --- |
| “Returned the right DTO so there are no leaks” | Verify active work after scope closure |
| “Got `ExecutionException` so it timed out” | Inspect cause according to active policy |
| “Called interrupt so the task stopped” | Observe cleanup and actual termination |
| “Saw no `InterruptedException` so cancellation failed” | Determine whether the task even started before cancellation |
| “Counter hit 0 so all threads are dead” | Check termination of threads belonging to the test case |
| “One source failed so it must always fail fast” | Cross-check whether contract requires all or allows partial data |
| “Repeating many times proves correctness” | Deterministically create key event orderings |

A useful test suite should pinpoint what broke when someone changes the policy, drops the root error, ignores cancellation, or detaches work from the request's lifecycle. Every assertion should tie to an observable property of that contract.
