# Testing Time, Cancellation, and Reproducible Concurrency

Time-related and concurrency defects rarely occur in a fixed order. A test might pass consistently on a developer's laptop yet fail intermittently in CI because the scheduler alters execution order, a wait duration is too short, the system clock jumps, a task marked cancelled keeps running, or the test forgets to clean up threads.

This lesson in the **Testing and Quality** chapter of the **Java 27 and Related Knowledge** module focuses on three capabilities:

1. **Testing time**: verifying deadlines, TTLs, retries, debouncing, and timestamps without depending on how long the real-world clock runs.
2. **Testing cancellation**: distinguishing *a cancel request*, *a cancelled Future state*, *an interrupt signal*, and *a task actually stopping and releasing resources*.
3. **Reproducible concurrency testing**: controlling synchronization points with latches, barriers, futures, or fake schedulers; asserting correctness conditions rather than guessing execution order with `Thread.sleep()`.

Java SE 27 APIs such as `Clock`, `Instant`, `Duration`, `System.nanoTime()`, `ExecutorService`, `Future`, `CompletableFuture`, `CountDownLatch`, `CyclicBarrier`, `Phaser`, `Thread.ofVirtual()`, and `ScheduledExecutorService` remain applicable. The unit test examples use **JUnit Jupiter 6.x**, an external testing library outside the JDK whose dependency must be declared in the project's build tool. No Java preview features are required.

> **Key goal:** eliminate sources of randomness in unit tests while maintaining a layer of integration/stress tests for genuine scheduling-dependent bugs. "Reproducible" does not mean every race condition can always be reproduced in a single run.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **wall-clock time**, **elapsed time**, **scheduler delay**, and **test timeout**.
- Inject `Clock` or `InstantSource` into business logic and test expiration boundaries accurately.
- Test scheduled tasks using a **manual/virtual scheduler** whose time can be advanced explicitly.
- Know when `System.nanoTime()` is a better choice than `Instant.now()`.
- Use `@Timeout`, `assertTimeout`, and `assertTimeoutPreemptively` while accounting for thread modes and cleanup.
- Distinguish `Future.cancel(true)`, `CompletableFuture.cancel(true)`, and `Thread.interrupt()`.
- Verify that a cancelled task actually terminates and closes its resources.
- Use `CountDownLatch` to force one thread to reach a specific checkpoint before signaling another.
- Use `CyclicBarrier` / `Phaser` for multi-round synchronization instead of reusing an already-opened latch.
- Avoid conflating concurrency correctness testing with performance benchmarking or stress testing.
- Design bounded teardown and collect diagnostic data when a test hangs.
- Write modern tests for virtual threads without relying on carrier-thread identity or scheduling order.

## 2. Four Meanings of "Time" in Testing

### 2.1. Comparison Table

| Kind of Time | Example | Typical Java Source | How to Test |
|---|---|---|---|
| **Wall clock** | Login session expires at 09:00 UTC | `Instant.now(clock)`, `Clock` | Use `Clock.fixed` / `Clock.offset` |
| **Elapsed time** | An operation waited 250 ms | `System.nanoTime()` | Inject a fake monotonic time source or test bounded waits |
| **Scheduler delay** | Send a reminder after 5 minutes | `ScheduledExecutorService.schedule` | Inject a scheduler with `advanceBy` |
| **Test timeout** | Prevent a test from hanging over 10 seconds | JUnit `@Timeout` / `Future.get(timeout)` | Use as an outer guard, never as business logic |

These mechanisms cannot substitute for one another. Injecting `Clock.fixed` lets business logic observe a fixed `Instant`, yet **does not make `ScheduledExecutorService` execute a task after 5 virtual minutes**. Conversely, `Future.get(1, SECONDS)` only caps how long a caller waits for a result; it does not alter a token's expiration timestamp.

### 2.2. Do Not Use Thread.sleep as a Test Correctness Condition

~~~java
// Prone to flakiness: depends on scheduler and CI load.
startAsyncWork();
Thread.sleep(100);
assertEquals("DONE", service.status());
~~~

If the work takes 120 ms on a busy CI runner, the test fails even though the feature works. When the test runs fast, it can also silently mask a race condition whenever the worker happens to finish in time.

Replace with a **causal signal**:

~~~java
// Illustrative helper: worker calls done.countDown()
// after updating status.
CountDownLatch done = new CountDownLatch(1);
startAsyncWork(done);

assertTrue(done.await(5, TimeUnit.SECONDS));
assertEquals("DONE", service.status());
~~~

This is a structural pattern; `startAsyncWork` and `service` are defined by the application. The 5-second timeout serves as a **safety cap on failure**; the `countDown` event is what establishes that work reached the checkpoint to assert.

### 2.3. Distinguishing "Not Sleeping" from "Not Blocking"

A test calling `CountDownLatch.await` still **blocks intentionally** while waiting for a signal. That is fine when bounded by a deadline and signaled reliably by another thread. The goal is not eliminating all waiting; the goal is waiting for the **right condition** rather than sleeping an arbitrary duration and hoping the condition became true.

## 3. Clock and InstantSource: Testing Deadlines with Simulated Time

### 3.1. Avoid Calling System Time Directly in Business Logic

~~~java
final class ExpirationPolicy {
    boolean validUntil(java.time.Instant deadline) {
        return java.time.Instant.now().isBefore(deadline);
    }
}
~~~

The code above is hard to test at nanosecond boundaries because `Instant.now()` keeps advancing. Use dependency injection with `Clock`:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

record Permit(Instant expiresAt) {}

final class PermitPolicy {
    private final Clock clock;

    PermitPolicy(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    boolean isActive(Permit permit) {
        return Instant.now(clock).isBefore(permit.expiresAt());
    }
}
~~~

Under this policy:

- Before `expiresAt` → permit is active.
- Exactly at `expiresAt` → expired.
- After `expiresAt` → expired.

Choosing `isBefore` rather than `!isAfter` is a **business decision**; tests must reflect that contract.

### 3.2. JUnit Testing the Three Boundary Points

Save production class `PermitPolicy` and record `Permit` as above. Test `PermitPolicyTest.java`:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class PermitPolicyTest {
    @Test
    void expiresExactlyAtDeadline() {
        Instant deadline =
                Instant.parse("2030-01-01T00:00:00Z");

        Clock atDeadline = Clock.fixed(deadline, ZoneOffset.UTC);
        Permit permit = new Permit(deadline);

        Clock before = Clock.offset(
                atDeadline, Duration.ofNanos(-1));
        Clock after = Clock.offset(
                atDeadline, Duration.ofNanos(1));

        assertTrue(new PermitPolicy(before).isActive(permit));
        assertFalse(new PermitPolicy(atDeadline).isActive(permit));
        assertFalse(new PermitPolicy(after).isActive(permit));
    }
}
~~~

The test requires no `Thread.sleep` and does not depend on the CI runner's timezone because it uses UTC `Instant`s. Every run observes identical timestamps as long as the implementation honors the contract.

### 3.3. Clock Is a Wall-Clock Source, Not a Scheduler

Appropriate factory methods include `Clock.fixed(instant, zone)`, `Clock.offset(base, duration)`, and `Clock.systemUTC()`. For use cases needing only an instant without a zone, `InstantSource` is an even lighter current abstraction than `Clock`.

Do not confuse `Clock.offset` with fast-forwarding time across every thread in the JVM. It only changes readings when code queries **that specific `Clock` instance**. Code calling `Instant.now()` directly or real timers is unaffected.

### 3.4. Testing Timezones and DST

If the business rule says "the last day of the month in the user's timezone," then `LocalDate`, `ZonedDateTime`, and `ZoneId` can matter more than a bare `Instant`.

~~~java
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneId;

ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
Clock fixed = Clock.fixed(
        java.time.Instant.parse("2030-04-30T17:00:00Z"),
        zone);

LocalDate businessDate = LocalDate.now(fixed);
~~~

For domains in Daylight Saving Time regions, add tests covering moments where local clocks repeat or skip an hour. Never mutate machine-wide timezones via `TimeZone.setDefault` in parallel tests: that is global state that can interfere with other tests.

## 4. Elapsed Time: System.nanoTime Is Not Instant.now

### 4.1. Why Use nanoTime for Durations?

`System.nanoTime()` is designed to measure elapsed time and does not represent a calendar timestamp. Two readings are meaningful only when taking their **difference** from the same time source.

~~~java
long started = System.nanoTime();
performWork();
long elapsed = System.nanoTime() - started;
~~~

`started` is not an epoch timestamp; never convert it directly into an `Instant`. Actual timer granularity and scheduling still depend on the runtime and OS.

The wall clock can jump due to clock synchronization or system administration. Therefore, for **elapsed-time timeouts**, a monotonic source like `nanoTime` is generally preferable to subtracting two `System.currentTimeMillis` readings.

### 4.2. Building a Mockable Ticker

`Clock` serves business instants; when testing elapsed-time logic, you can inject a `LongSupplier` as a ticker source:

~~~java
import java.time.Duration;
import java.util.Objects;
import java.util.function.LongSupplier;

final class ElapsedDeadline {
    private final LongSupplier ticker;
    private final long started;
    private final long budgetNanos;

    ElapsedDeadline(LongSupplier ticker, Duration budget) {
        this.ticker = Objects.requireNonNull(ticker);
        Objects.requireNonNull(budget);

        if (budget.isNegative()) {
            throw new IllegalArgumentException("negative budget");
        }

        this.budgetNanos = budget.toNanos();
        this.started = ticker.getAsLong();
    }

    boolean expired() {
        return ticker.getAsLong() - started >= budgetNanos;
    }
}
~~~

Production instantiates `new ElapsedDeadline(System::nanoTime, duration)`. Tests can drive the numbers directly:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class ElapsedDeadlineTest {
    @Test
    void expiresAfterSyntheticElapsedTime() {
        AtomicLong nanos = new AtomicLong(10_000L);

        ElapsedDeadline deadline = new ElapsedDeadline(
                nanos::get, Duration.ofMillis(50));

        assertFalse(deadline.expired());

        nanos.addAndGet(TimeUnit.MILLISECONDS.toNanos(49));
        assertFalse(deadline.expired());

        nanos.addAndGet(TimeUnit.MILLISECONDS.toNanos(1));
        assertTrue(deadline.expired());
    }
}
~~~

Here the test **does not wait 50 real milliseconds**. It is a precisely verifiable unit of logic.

### 4.3. Notes on Overflow and Contracts

`Duration.toNanos()` can throw `ArithmeticException` if the duration is too large; the example assumes finite timeouts fitting in `long`. With `nanoTime()`, difference comparisons work reliably across reasonable elapsed durations; do not design century-long deadlines around it.

If multiple threads read/write a fake `AtomicLong`, incrementing the counter is thread-safe, yet **does not** make code execute in a deterministic scheduling order. Those are two separate properties.

## 5. Fake Scheduler for Testing Timers Without Real Waiting

### 5.1. Why Clock.fixed Is Not Enough for Delayed Tasks

Code like:

~~~java
scheduler.schedule(task, 5, TimeUnit.MINUTES);
~~~

depends on a **scheduler**. Injecting `Clock.fixed` into business logic will not cause a real scheduler to fire callbacks immediately. To test retry, backoff, or reminders, inject a scheduling interface.

### 5.2. A Small Application Abstraction

~~~java
import java.time.Duration;

@FunctionalInterface
interface TimerScheduler {
    void schedule(Runnable task, Duration delay);
}
~~~

The production adapter can delegate to `ScheduledExecutorService`:

~~~java
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

record ExecutorTimerScheduler(
        ScheduledExecutorService executor)
        implements TimerScheduler {

    public void schedule(Runnable task, Duration delay) {
        if (delay.isNegative()) {
            throw new IllegalArgumentException("negative delay");
        }
        executor.schedule(
                task, delay.toNanos(), TimeUnit.NANOSECONDS);
    }
}
~~~

Note: the adapter above discards the `ScheduledFuture<?>` returned by scheduling. When business logic needs to **cancel a timer**, the interface should return a cancellation handle so that behavior can be tested rather than discarding it. The next example tests only execution timing, not timer cancellation.

### 5.3. Complete Example: Manual Scheduler in JUnit

Save `ManualSchedulerTest.java`:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.Comparator;
import java.util.Objects;
import java.util.PriorityQueue;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class ManualSchedulerTest {

    interface TimerScheduler {
        void schedule(Runnable action, Duration delay);
    }

    static final class ManualScheduler implements TimerScheduler {
        private record Job(long whenNanos,
                           long sequence,
                           Runnable action) {}

        private final PriorityQueue<Job> queue =
                new PriorityQueue<>(
                        Comparator.comparingLong(Job::whenNanos)
                                .thenComparingLong(Job::sequence));

        private long currentNanos;
        private long nextSequence;

        @Override
        public void schedule(Runnable action, Duration delay) {
            Objects.requireNonNull(action);
            Objects.requireNonNull(delay);

            if (delay.isNegative()) {
                throw new IllegalArgumentException("negative delay");
            }

            long due = Math.addExact(
                    currentNanos, delay.toNanos());
            queue.add(new Job(due, nextSequence++, action));
        }

        void advanceBy(Duration duration) {
            Objects.requireNonNull(duration);
            if (duration.isNegative()) {
                throw new IllegalArgumentException("negative duration");
            }

            long target = Math.addExact(
                    currentNanos, duration.toNanos());

            while (!queue.isEmpty()
                    && queue.peek().whenNanos() <= target) {

                Job next = queue.remove();
                currentNanos = next.whenNanos();
                next.action().run();
            }

            currentNanos = target;
        }

        int queuedTasks() {
            return queue.size();
        }
    }

    static final class Reminder {
        private final TimerScheduler scheduler;
        private final AtomicInteger sent = new AtomicInteger();

        Reminder(TimerScheduler scheduler) {
            this.scheduler = scheduler;
        }

        void remindAfter(Duration delay) {
            scheduler.schedule(sent::incrementAndGet, delay);
        }

        int sentCount() {
            return sent.get();
        }
    }

    @Test
    void reminderRunsAtExactDeadline() {
        ManualScheduler scheduler = new ManualScheduler();
        Reminder reminder = new Reminder(scheduler);

        reminder.remindAfter(Duration.ofMinutes(5));

        scheduler.advanceBy(Duration.ofMinutes(4));
        assertEquals(0, reminder.sentCount());
        assertEquals(1, scheduler.queuedTasks());

        scheduler.advanceBy(Duration.ofMinutes(1));
        assertEquals(1, reminder.sentCount());
        assertEquals(0, scheduler.queuedTasks());
    }
}
~~~

This test starts no threads or real timers. `ManualScheduler` breaks ties between two jobs due at the same timestamp using `sequence`. If a callback schedules another job within the same `advanceBy` window, the scheduler continues processing jobs in that defined order.

**Intentional limitation:** this manual scheduler is strictly for **single-threaded** tests. It does not simulate races across callbacks, verify thread safety of `ScheduledThreadPoolExecutor`, or support cancellation or fixed-rate scheduling. Those belong to separate integration and concurrency tests.

### 5.4. Testing a Retry/Backoff Policy with a Scheduler

The same interface can drive a flow like:

~~~text
Attempt 1 --fails--> schedule +100 ms
Attempt 2 --fails--> schedule +200 ms
Attempt 3 --succeeds--> schedule no more
~~~

Instead of waiting 300 real milliseconds, the test calls `advanceBy(99 ms)` and `advanceBy(1 ms)` and checks attempt counts; similarly at 200 ms. This is **logical-time testing**, ideal for retry budgets, debouncing, and TTL refresh.

Rules such as maximum retries, jitter seeds, idempotency, and cancellation must be designed explicitly. If an application uses exponential backoff with random jitter, inject a controllable seeded/sequenced random source in tests rather than relying on live randomness.

## 6. JUnit Timeouts: assertTimeout, Preemptive Timeouts, and @Timeout

### 6.1. JUnit Jupiter Is External to the JDK

The annotations and assertions below come from `org.junit.jupiter.api`. A compatible JUnit Jupiter 6.x version is needed in your build system; Java SE does not bundle JUnit.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class TimeoutExamples {
    @Test
    void smallCalculationFinishes() {
        assertTimeout(Duration.ofSeconds(2), () -> {
            int sum = 1 + 2;
            assertEquals(3, sum);
        });
    }
}
~~~

### 6.2. assertTimeout Does Not Preemptively Interrupt

`assertTimeout(duration, executable)` runs on the **calling thread**, then evaluates elapsed time. If the executable gets stuck in a call that never returns, `assertTimeout` cannot stop it at the deadline.

It fits finite computations whose duration you want to check; it is not a **watchdog capable of reclaiming resources** from a deadlock.

### 6.3. assertTimeoutPreemptively Uses Another Thread

~~~java
assertTimeoutPreemptively(
        Duration.ofSeconds(2),
        () -> potentiallyBlockingOperation());
~~~

`assertTimeoutPreemptively` runs the executable on **another thread** and can fail early once the timeout expires. However, requesting interruption **does not guarantee** the running task actually stops right away.

In particular, with frameworks using `ThreadLocal` for transactions, security contexts, or request contexts, code running on another thread may **no longer share the transaction** of the test thread. For example, a test relying on framework-managed rollback could accidentally commit real data even after the assertion times out.

Therefore, **do not replace every `assertTimeout` with `assertTimeoutPreemptively`**. Prefer APIs with active deadlines/cancellation, non-hanging tests, and runner-level guards on failure.

### 6.4. @Timeout and ThreadMode

~~~java
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

class BoundedConcurrencyTest {
    @Test
    @Timeout(
            value = 10,
            unit = TimeUnit.SECONDS,
            threadMode = Timeout.ThreadMode.SAME_THREAD)
    void finishesWithinGuard() {
        // Concurrent tests must bound every await/get
        // and clean up resources in finally.
    }
}
~~~

`@Timeout` applies to test/lifecycle methods per the annotation's scope. Thread modes include `SAME_THREAD`, `SEPARATE_THREAD`, and `INFERRED`. Under `SAME_THREAD`, the test runs on the test thread and the framework attempts to interrupt it on expiration. Under `SEPARATE_THREAD`, it runs on another thread with the same `ThreadLocal` caveats as preemptive timeouts. `INFERRED` follows JUnit configuration.

**Configure timeouts with reasonable headroom.** Limits set too close to CI load cause flaky failures. Timeouts are only a hang-protection guard, never the sole condition for success.

### 6.5. Layered Timeouts

~~~text
Business deadline:     500 ms (application semantics)
Future.get(timeout):   2 s   (caller wait limit)
JUnit @Timeout:        10 s  (guard when test malfunctions)
CI job timeout:        longer (guards the entire process)
~~~

These numbers are only examples of layering; real values depend on the suite. A test should not wait for JUnit's outer timeout before running cleanup, because child threads might keep running afterward.

## 7. Cancellation: Four Distinct Events

### 7.1. Cancelling Is Not Killing a Thread

When calling `future.cancel(true)`, distinguish:

1. Caller **requests cancellation**.
2. Future may transition to the **cancelled** state.
3. Implementation may **interrupt the running thread** to ask it to stop.
4. **The task actually finishes** and releases resources.

These four events do not necessarily occur instantaneously or together.

~~~mermaid
flowchart TD
    A[Caller requests cancel] --> B{Future implementation}
    B --> C[Future marked cancelled]
    B --> D[May interrupt running thread]
    D --> E{Task cooperates?}
    E -->|Yes| F[Task exits and cleans up]
    E -->|No| G[Task may keep running]
    C --> H[Caller observes CancellationException]
~~~

An assertion like `assertTrue(future.isCancelled())` **does not prove** the work stopped or released its connections, locks, or files.

### 7.2. Future.cancel(true) Is Cooperative

Per the `Future` contract, `mayInterruptIfRunning` lets the implementation attempt an interrupt if it knows the executing thread. There is no universal guarantee that every implementation or every kind of I/O will react immediately.

`cancel(false)` generally avoids interrupting an already-running task while preventing unstarted ones from starting. Even `cancel(true)` cannot guarantee thread exit if the task code does not cooperate.

### 7.3. Tasks Must Handle InterruptedException

A worker blocked in `CountDownLatch.await()`, `BlockingQueue.take()`, or `Thread.sleep()` can receive `InterruptedException`. Typically, when a method cannot propagate the exception to its caller, restore the interrupt status and **exit**:

~~~java
void runWorker(BlockingQueue<String> queue) {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            String item = queue.take();
            process(item);
        }
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
    } finally {
        closeWorkerResources();
    }
}
~~~

In this snippet, `process` and `closeWorkerResources` are hypothetical application methods. If `process` blocks indefinitely inside an API that ignores interruption, a cancel request still cannot make the task exit. Design explicit timeouts/cancellation at the I/O layer and close resources per contract.

Never catch `InterruptedException` and loop forever as if no stop signal arrived.

### 7.4. Thread.interrupted() vs. isInterrupted()

- `Thread.currentThread().isInterrupted()` **reads** the interrupt flag.
- `Thread.interrupted()` checks **and clears** the current thread's interrupted status.

Accidentally calling `Thread.interrupted()` in a loop condition can consume the flag and break cancellation logic. When catching `InterruptedException`, many blocking methods have already cleared the flag; if you do not propagate the exception, restoring it with `Thread.currentThread().interrupt()` is usually appropriate.

## 8. Complete JUnit Example: Testing Future Cancellation

The test below pins the checkpoint that the worker **has started** before requesting cancellation. It avoids sleeping to guess whether the worker is running.

Save `CancellationTest.java`:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.CancellationException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

class CancellationTest {

    @Test
    @Timeout(value = 10, unit = TimeUnit.SECONDS)
    void cancellationInterruptsCooperativeWorker() throws Exception {
        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch neverRelease = new CountDownLatch(1);
        CountDownLatch observedInterrupt = new CountDownLatch(1);

        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Future<?> work = executor.submit(() -> {
                entered.countDown();

                try {
                    neverRelease.await();
                } catch (InterruptedException interrupted) {
                    observedInterrupt.countDown();
                    Thread.currentThread().interrupt();
                }
            });

            assertTrue(entered.await(3, TimeUnit.SECONDS),
                    "Worker must reach the synchronization point");

            assertTrue(work.cancel(true));
            assertTrue(work.isCancelled());

            assertThrows(CancellationException.class, work::get);

            assertTrue(observedInterrupt.await(3, TimeUnit.SECONDS),
                    "The worker should observe interruption");
        } finally {
            // Clean up even if an assertion fails.
            neverRelease.countDown();
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(
                    3, TimeUnit.SECONDS));
        }
    }
}
~~~

### 8.1. What Do the Assertions Verify?

- `entered.await(...)` confirms the worker **reached** `countDown()`.
- `work.cancel(true)` requests cancellation of a `Future` created by `ExecutorService.submit`.
- `isCancelled()` and `CancellationException` verify the **future's state**.
- `observedInterrupt.await(...)` verifies the **worker handled `InterruptedException`**.
- `awaitTermination(...)` verifies no tasks remain running in the executor after cleanup.

This test relies on the behavior of this specific standard executor, **not a proof that every `Future` implementation everywhere interrupts**. If a task refuses to cooperate, the test fails at the interrupt/termination assertions rather than hanging forever.

### 8.2. Why Use Separate Latches?

`entered` marks "task started"; `neverRelease` parks the task at a blocking point; `observedInterrupt` provides observable evidence that the task reacted to cancellation.

Having only `entered` does not guarantee the worker is already inside `await()` during the exact microsecond the caller invokes cancel, yet because the next statement is `await`, an interrupt arriving right before or during `await` still results in handling `InterruptedException`.

### 8.3. Teardown Must Not Mask Primary Failures

For brevity, the example asserts `awaitTermination` inside `finally`. In larger projects, an exception thrown during cleanup can **mask the original assertion failure**. Use a test fixture or pattern that attaches cleanup errors as suppressed exceptions while capturing details of still-running tasks for diagnostics. Above all, **never skip cleanup**.

## 9. CompletableFuture.cancel Differs from ExecutorService Futures

### 9.1. Do Not Assume mayInterruptIfRunning Interrupts Work

In `CompletableFuture`, cancellation is treated as a form of **exceptional completion**. Per the Java SE 27 contract, `cancel(mayInterruptIfRunning)` **does not use that parameter to interrupt** an underlying computation.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;

class CompletableFutureCancellationTest {
    @Test
    void cancelChangesCompletionState() {
        CompletableFuture<String> value = new CompletableFuture<>();

        assertTrue(value.cancel(true));
        assertTrue(value.isCancelled());
        assertTrue(value.isCompletedExceptionally());

        assertThrows(CancellationException.class, value::join);
    }
}
~~~

The test proves the future is cancelled and `join` reflects that state. It does **not** prove any underlying thread was interrupted.

### 9.2. CompletableFuture Timeouts Are Also Completions

~~~java
CompletableFuture<String> result = fetchAsync();

CompletableFuture<String> timed =
        result.orTimeout(2, TimeUnit.SECONDS);
~~~

`orTimeout` completes **the target `CompletableFuture` itself** exceptionally with `TimeoutException` if not finished in time. It returns **this**, not an independent future. `completeOnTimeout` behaves similarly, completing with a fallback value on timeout.

Consequently, if `result` is shared, applying a timeout to it affects other callers too. And even when the future completes due to timeout, the underlying HTTP/SQL request or computation may still keep running.

### 9.3. Future.get(timeout) Does Not Mean Cancel

~~~java
try {
    String value = future.get(500, TimeUnit.MILLISECONDS);
} catch (java.util.concurrent.TimeoutException timeout) {
    // Caller stopped waiting; task may still continue running.
}
~~~

`get(timeout)` bounds only **how long the caller waits**. If the contract requires aborting the work, perform explicit cancellation and cleanup afterward; never equate `TimeoutException` with task cancellation.

### 9.4. Testing Completion Directly Without a Real Executor

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;

class CompletionStageTest {
    @Test
    void dependentStageWaitsForExplicitCompletion() {
        CompletableFuture<String> source = new CompletableFuture<>();
        CompletableFuture<String> upper =
                source.thenApply(String::toUpperCase);

        assertFalse(upper.isDone());

        source.complete("ready");

        assertEquals("READY", upper.join());
    }
}
~~~

This tests **state propagation**. It avoids scheduling, threads, and sleeps, making it ideal for business pipelines that do not require real concurrency in unit tests.

When you need to test callback scheduling, inject a controllable `Executor`. Never assume `thenApplyAsync` always runs on a new thread: execution depends on the supplied executor, and a direct executor runs right on the caller thread.

## 10. Reproducible Concurrency Testing with CountDownLatch

### 10.1. Causal Order vs. Scheduler Order

Define the required checkpoints:

~~~text
Worker starts
    |
    v
Worker reaches barrier ------- test sees "entered"
    |
    | Test performs assertions
    v
Test releases worker ---------- worker continues
    |
    v
Worker reports completion
~~~

A test that **controls synchronization checkpoints** is far more reliable than:

~~~java
// Unreliable:
Thread.sleep(200);
assertTrue(workerProbablyStarted);
~~~

### 10.2. CountDownLatch Is a One-Shot Gate

~~~java
CountDownLatch ready = new CountDownLatch(1);
CountDownLatch go = new CountDownLatch(1);
~~~

`ready.countDown()` signals; `ready.await()` blocks until the count reaches zero. Once opened, a latch cannot be reset to closed. For multi-phase coordination, use `CyclicBarrier`, `Phaser`, or an explicit stage/future protocol.

### 10.3. Happens-Before and Memory Visibility

Per the `CountDownLatch` contract, actions in a thread **before `countDown`** happen-before actions following a successful `await` in another thread.

This lets tests safely read state published before the signal. It does not grant blanket safety to arbitrarily read/write shared objects before and after; production code must still protect invariants with atomics, locks, `volatile`, or safe publication.

### 10.4. Bounded Latch Waits

~~~java
assertTrue(ready.await(5, TimeUnit.SECONDS),
        "The worker did not reach the expected state");
~~~

Deadlines can still expire under heavy CI load. Pick timeouts with sufficient headroom, include context in failure messages, and avoid tiny millisecond budgets when OS thread scheduling is involved.

## 11. Complete JUnit Example: Controlled Start of Multiple Threads

Save `ConcurrentCounterTest.java`:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

class ConcurrentCounterTest {

    @Test
    @Timeout(value = 15, unit = TimeUnit.SECONDS)
    void incrementsAreVisibleAfterAllWorkersComplete()
            throws Exception {

        int workers = 4;
        int iterations = 10_000;
        AtomicInteger counter = new AtomicInteger();

        CountDownLatch ready = new CountDownLatch(workers);
        CountDownLatch start = new CountDownLatch(1);

        ExecutorService executor =
                Executors.newFixedThreadPool(workers);

        try {
            List<Future<?>> tasks = new ArrayList<>();

            for (int i = 0; i < workers; i++) {
                tasks.add(executor.submit(() -> {
                    ready.countDown();
                    start.await();

                    for (int n = 0; n < iterations; n++) {
                        counter.incrementAndGet();
                    }
                    return null;
                }));
            }

            assertTrue(ready.await(5, TimeUnit.SECONDS),
                    "Every worker must reach the start gate");

            start.countDown();

            for (Future<?> task : tasks) {
                task.get(5, TimeUnit.SECONDS);
            }

            assertEquals(workers * iterations, counter.get());
        } finally {
            start.countDown();
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(
                    5, TimeUnit.SECONDS));
        }
    }
}
~~~

### 11.1. Why Does Pool Size Matter?

If you set `workers = 8` on a 4-thread pool and wait for `ready` to reach 0 before opening `start`, the first 4 tasks occupy all 4 worker threads waiting at the gate, and the remaining 4 tasks never start to count down. The result is a **deadlock inside the test harness itself**.

In the example, pool size matches the number of tasks awaiting the gate. Never rely on the default common pool with unknown parallelism when all tasks must arrive at a barrier concurrently.

### 11.2. What Does This Test Prove?

With `AtomicInteger`, the final sum must equal `4 × 10,000` if all four tasks finish normally. `Future.get` also establishes memory consistency so the caller observes results written by the tasks.

However, do **not** conclude that passing once proves a hand-rolled `value++` counter is always right. Races may simply not trigger on one particular schedule. Stress repetition improves bug exposure, while correctness must rely on proper synchronization/JMM design and specialized concurrency tests.

### 11.3. When the Test Fails

When `Future.get` throws `ExecutionException`, inspect `getCause()` to separate internal worker failures from timeouts or cancellations. Never log and swallow exceptions to let a test pass.

For unfinished tasks, `get(timeout)` ensures bounded failure; `shutdownNow` requests interruption, so tasks must still cooperate with interrupts to avoid stalling teardown.

## 12. CyclicBarrier and Phaser: Multi-Phase Coordination

### 12.1. Choosing the Right Primitive

| Primitive | Characteristic | Useful When |
|---|---|---|
| `CountDownLatch` | One-shot, counts down to zero | Workers are ready, finished, or test opens a single gate |
| `CyclicBarrier` | Fixed party count rendezvous, reusable | Threads must meet at each round |
| `Phaser` | Multi-phase, dynamic participant registration/deregistration | Concurrent pipelines with multiple rounds or dynamic participants |
| `CompletableFuture` | Result/exception stages and dependencies | Testing async pipelines by outcome |
| `BlockingQueue` | Data exchange with backpressure | Producer–consumer, verifying handoffs |
| `Semaphore` | Caps concurrent permits | Verifying max concurrent permits |

No primitive makes the OS scheduler completely deterministic. They establish the **partial causal ordering** required by the test.

### 12.2. Example: Two Threads Rendezvous via CyclicBarrier

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class BarrierTest {
    @Test
    void bothParticipantsReachRendezvous() throws Exception {
        CyclicBarrier barrier = new CyclicBarrier(2);

        Thread worker = Thread.ofVirtual().start(() -> {
            try {
                barrier.await(3, TimeUnit.SECONDS);
            } catch (Exception exception) {
                throw new RuntimeException(exception);
            }
        });

        try {
            barrier.await(3, TimeUnit.SECONDS);
            worker.join(java.time.Duration.ofSeconds(3));
            assertFalse(worker.isAlive());
        } finally {
            worker.interrupt();
            worker.join(java.time.Duration.ofSeconds(3));
        }
    }
}
~~~

This short example introduces the primitive. **Uncaught exceptions in a child thread** do not automatically fail a JUnit test unless captured. In production-quality tests, use `Future`, `CompletableFuture`, or an `AtomicReference<Throwable>` to propagate worker exceptions back to the test thread and assert on them.

### 12.3. Caution When a Barrier Breaks

If any participant times out or is interrupted, `CyclicBarrier` enters the broken state and other waiting threads receive `BrokenBarrierException`. Tests must treat that as a real failure signal and clean up workers; never catch it and pretend the run succeeded.

`Phaser` fits scenarios where participants register/deregister dynamically. In tests, prefer bounded `awaitAdvanceInterruptibly(phase, timeout, unit)` or an outer guard; `arriveAndAwaitAdvance` has no built-in timeout and can hang if a participant is missing.

## 13. Virtual Threads: Test Behavior, Not Carrier Threads

### 13.1. Testing Under Standard Concurrency Contracts

Java 27 provides stable virtual threads. `Thread.ofVirtual()` and `Executors.newVirtualThreadPerTaskExecutor()` fit I/O concurrency well, yet **do not** automatically eliminate data races or deadlocks.

~~~java
Thread worker = Thread.ofVirtual().start(() -> {
    // Work that may wait on I/O per contract.
});
worker.join();
~~~

In tests, prefer `join(Duration)` or bounded waits with proper cleanup. Never assert that a virtual thread runs on a particular carrier thread or OS thread; scheduling can change freely.

### 13.2. Cancellation Remains Cooperative

~~~java
Thread worker = Thread.ofVirtual().start(() -> {
    try {
        blockingOperation();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    }
});
~~~

This snippet assumes `blockingOperation` declares `InterruptedException`. How a task responds to interruption remains a contract matter; virtual threads do not automatically make every form of I/O cancellable.

### 13.3. ExecutorService.close Can Wait

Modern `ExecutorService` implements `AutoCloseable`, and `close()` awaits task termination. In normal application code, `try`-with-resources is usually appropriate.

**However, when testing cancellation of hung tasks**, simply writing:

~~~java
try (var executor =
             java.util.concurrent.Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> waitWithoutCancellation());
}
~~~

can cause the test to **hang inside `close()`** if the task never exits. That snippet illustrates a failure mode, not a pattern to copy; `waitWithoutCancellation` is hypothetical.

Design tasks with explicit stop signals, cleanup, and timeouts. When testing cancellation, bound teardown waits; `shutdownNow` only requests interruption and cannot guarantee arbitrary tasks exit on their own.

### 13.4. ThreadLocal and Preemptive Test Timeouts

When testing transaction frameworks or `ThreadLocal`-based code, JUnit's `SEPARATE_THREAD` / `assertTimeoutPreemptively` alters execution context relative to production. Do not bypass behavioral accuracy just because a preemptive timeout makes a test "fast and green."

## 14. Boundary Race Conditions Worth Testing

### 14.1. Cancellation Racing with Completion

A task can finish almost simultaneously with a cancel request. Under `CompletableFuture`, when `complete`, `completeExceptionally`, and `cancel` race, only one terminal transition wins.

Therefore, tests should not rigidly assume `cancel` **must** win under every schedule:

~~~java
CompletableFuture<String> future = new CompletableFuture<>();

// If two threads concurrently call complete("ok") and cancel(true),
// the test must accept any valid terminal state,
// not force one winner without enforced causal ordering.
~~~

If a business rule mandates "once cancellation is accepted, callbacks must produce no further side effects," introduce an application-managed state/cancellation token and test that contract directly rather than relying solely on `isCancelled`.

### 14.2. Timeout Arriving Right as Result Becomes Ready

Test scenarios such as:

- Result arrives before deadline.
- Result completes **exactly** at deadline.
- Timeout triggers first, followed by a late result.
- Cancellation occurs first, followed by a callback attempting completion.
- Task throws an exception while being cancelled.
- Cleanup fails after the task has already entered a terminal state.

Exact precedence must be specified. For `Instant` deadlines, assert boundaries with `Clock.fixed`. For scheduler deadlines, a manual scheduler can order same-timestamp events using sequence numbers; tests should explicitly document that tie-breaking policy.

### 14.3. Task Continuing After Future Cancellation

In some designs, cancelling a `CompletableFuture` does not stop the running computation. Upstream callbacks or side effects may still fire after the consumer observes cancellation.

Tests should separate two claims:

1. "The future no longer delivers a result to waiters."
2. "No further side effects execute in the system."

The second claim requires real lifetime/cancellation management; it is far stronger than `future.isCancelled()`.

## 15. Propagating Child-Thread Errors and Avoiding False Greens

### 15.1. Exceptions in Threads Do Not Automatically Fail JUnit Tests

~~~java
Thread worker = Thread.ofVirtual().start(() -> {
    throw new IllegalStateException("worker failed");
});

worker.join();
~~~

An uncaught exception in a worker may go to an uncaught-exception handler, yet `join()` does not rethrow it to the test. Simply calling `join` and ending the test risks a **false green test**.

### 15.2. Prefer Future.get to Propagate Failures

~~~java
try (var executor =
             java.util.concurrent.Executors.newVirtualThreadPerTaskExecutor()) {
    java.util.concurrent.Future<Integer> task =
            executor.submit(() -> {
                throw new IllegalStateException("worker failed");
            });

    org.junit.jupiter.api.Assertions.assertThrows(
            java.util.concurrent.ExecutionException.class,
            () -> task.get(3, java.util.concurrent.TimeUnit.SECONDS));
}
~~~

In this example, the task does not hang and `get` has a deadline. In tests, inspect **cause** when verifying the specific domain exception.

### 15.3. Verifying the Exact Cause

~~~java
ExecutionException failure = assertThrows(
        ExecutionException.class,
        () -> task.get(3, TimeUnit.SECONDS));

assertInstanceOf(IllegalStateException.class,
        failure.getCause());
~~~

This snippet belongs inside a class with `task` and matching imports. Avoid overly broad `assertThrows(Exception.class, ...)` that treats every worker failure as expected. `TimeoutException`, `CancellationException`, and `ExecutionException` carry distinct meanings.

### 15.4. Capturing Exceptions with CompletableFuture

~~~java
CompletableFuture<String> response = new CompletableFuture<>();
response.completeExceptionally(
        new IllegalArgumentException("bad request"));

CompletionException failure = assertThrows(
        CompletionException.class,
        response::join);

assertInstanceOf(IllegalArgumentException.class,
        failure.getCause());
~~~

With `join`, exceptional completion is typically wrapped in `CompletionException` (with exceptions such as `CancellationException`). Test the error contract and cause, not implementation-dependent stack-trace formatting.

## 16. Levels of Determinism and Specialized Tools

### 16.1. Three Complementary Test Tiers

| Tier | Techniques | Characteristics |
|---|---|---|
| **Unit logic** | Fake clock, fake scheduler, explicitly completed futures | Highly reproducible; tests business boundaries |
| **Concurrency integration** | Latches/barriers, bounded executors, real threads, fake I/O | Verifies thread interactions across constructed schedules |
| **Stress / concurrency correctness research** | Repetition, randomized scheduling, jcstress, fault injection | Broadens interleaving coverage without guaranteeing exhaustiveness |

For lock-free algorithms, atomics, and subtle Java Memory Model rules, a JUnit test passing "1,000 times" still does not prove correctness. **jcstress** is an OpenJDK project built specifically to study concurrency outcomes under the JMM; it is a useful complement when validating heavy interleaving scenarios.

### 16.2. RepeatedTest Does Not Prove Correctness

~~~java
@org.junit.jupiter.api.RepeatedTest(100)
void repeatedConcurrencyScenario() {
    // Each invocation still needs independent setup/teardown.
}
~~~

Repetition can expose rare failures, yet remains tied to the host machine's scheduler. If a race only surfaces on a different architecture or JIT optimization, 100 local runs are no guarantee.

### 16.3. When Is Fault Injection Needed?

Add controlled tests for:

- A worker throwing an exception **before** calling `countDown`.
- Cancellation arriving while a task awaits a lock or I/O.
- An executor rejecting tasks after shutdown.
- Timeout expiring while the system is flushing or committing.
- One of several async branches failing while siblings continue.
- Retry callbacks firing twice due to duplicate events or at-least-once delivery.

Fault injection actively forces rare conditions; it is far more reliable than hoping the OS scheduler triggers them by chance.

## 17. Designing Safe Fixtures and Teardown

### 17.1. Each Test Owns Its Resources

A concurrency test should clearly define:

- Who creates executors, threads, sockets, and temporary files?
- Who opens gates/latches if an assertion fails?
- Who closes resources?
- How long until cleanup is considered failed?
- Can another test observe leftover state?

In particular, never share **one static executor** across tests if any test calls `shutdownNow` on it. That creates order dependencies across tests.

### 17.2. Wrap Blocking Protocols in try/finally

~~~java
CountDownLatch release = new CountDownLatch(1);
ExecutorService executor = Executors.newSingleThreadExecutor();

try {
    Future<?> task = executor.submit(() -> {
        release.await();
        return null;
    });

    // Test steps that may throw AssertionError.
} finally {
    release.countDown();
    executor.shutdownNow();
    if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
        throw new AssertionError("Worker did not terminate");
    }
}
~~~

This snippet sits inside a method declaring `throws Exception`; it is not a full class. `release.countDown()` is vital because it gives the worker an exit path even when main assertions fail.

### 17.3. Never Busy-Wait Indefinitely

~~~java
// Avoid:
while (!state.isReady()) {
    // burns CPU; no timeout
}
~~~

If application code must poll state because no event exists, use bounded polling with a monotonic deadline and backoff; for unit tests, prefer improving the API to expose a `Future`, latch, or event whenever feasible.

### 17.4. Controlling Parallel Test Execution

JUnit can run tests in parallel when enabled in project config. Tests touching global locale/timezone, static singletons, or shared database state can interfere with one another.

Prefer isolated test fixtures, dependency injection, and scoped resources. If global state is unavoidable, apply JUnit isolation/serialization controls rather than inserting `Thread.sleep`.

## 18. Diagnostics When Concurrency Tests Hang or Flake

### 18.1. Gathering Useful Information

When a test hangs in CI, before blindly raising timeouts:

1. Record **JDK vendor/build**, OS, CPU quota, worker count, and any test seed.
2. Log latch/phaser state, active threads, and executor queues if exposed.
3. Capture a JVM thread dump while the test is still hung.
4. Check whether a worker awaits a lock or signal no remaining thread can send.
5. Check whether child-thread exceptions were swallowed.
6. Verify teardown is not stuck on an uncloseable executor or resource.

### 18.2. jcmd and ThreadMXBean

HotSpot JDKs provide `jcmd` diagnostic commands to inspect thread dumps; exact support varies by JDK distribution.

~~~bash
jcmd -l
jcmd <pid> Thread.print
~~~

These are diagnostic commands, not something to run inside normal unit tests. In containers or CI, attach permissions may be restricted and commands can vary across non-HotSpot JVMs.

`ThreadMXBean` in `java.lang.management` also lets you inspect threads and certain lock deadlocks. Do not assume every logical deadlock (waiting on a socket, unopened latch, or producer-less queue) shows up as a monitor deadlock detected by `findDeadlockedThreads`.

### 18.3. Distinguishing Test Timeouts from Real Deadlocks

A test timing out due to a 5-second CI pause does not necessarily have a deadlock. Conversely, a true lock-interaction hang can persist even at nearly 0% CPU.

Inspect thread states, stack traces, lock owners, latches, and external dependencies together. Never treat raising a timeout from 5 seconds to 60 seconds as a root-cause fix when tests consistently hang at the same spot.

## 19. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `Thread.sleep(100)` to await an event | Flaky across machines/CI | Use latches, futures, callback signals |
| Calling `Instant.now()` directly in TTL logic | Hard to test expiration boundaries | Inject `Clock` or `InstantSource` |
| Assuming `Clock.fixed` advances timers | Real scheduler still waits | Inject a fake scheduler with `advanceBy` |
| Using `currentTimeMillis` to measure elapsed time | Wall clock can jump | Use `System.nanoTime` or a ticker |
| Treating `System.nanoTime` as an epoch timestamp | Wrong semantics | Use only differences between readings |
| Treating `assertTimeout` as a hard stop | Code can keep hanging | API deadlines + outer watchdog |
| Using `assertTimeoutPreemptively` for transaction tests | Breaks thread-local transaction context | Choose thread mode carefully |
| Extremely tight JUnit timeouts | False failures under CI load | Guard timeouts with headroom |
| Calling `Future.get(timeout)` and assuming cancellation | Worker may keep running | Explicitly cancel and clean up as needed |
| Calling `CompletableFuture.cancel(true)` expecting thread interrupt | CF ignores flag for interrupting tasks | Cancellation tokens / real I/O cancellation |
| Asserting only `future.isCancelled()` | Does not prove worker stopped | Observe interruption/termination |
| Swallowing `InterruptedException` | Task ignores stop signal | Propagate or restore flag + exit |
| Using `Thread.interrupted()` thinking it only reads | Accidentally clears flag | Prefer `isInterrupted()` |
| Worker throws yet test only calls `thread.join()` | False green test | `Future.get` / outcome channel |
| Pool smaller than tasks awaiting start barrier | Deadlock in test harness | Size pool adequately or redesign gate |
| Not releasing latch in `finally` | Worker hangs after assertion fail | Always release/clean up in `finally` |
| Using `ExecutorService.close` with uncooperative tasks | Test can hang forever | Stop signal + bounded teardown |
| Asserting arbitrary scheduling order | Flaky tests | Assert causal order, not scheduler order |
| Using a manual scheduler to test races | No real concurrency exercised | Add concurrency integration/stress tests |
| Using `@RepeatedTest` as proof of race freedom | Does not cover all interleavings | JMM reasoning + jcstress when needed |
| Sharing mutable static executors/clocks across tests | Order-dependent tests | Per-test fixtures and isolation |
| Only increasing timeouts on hung tests | Hides root causes | Capture thread dumps and diagnostics |

## 20. Checklist for Designing a Reliable Concurrency Test

1. **Contract:** does the test verify final values, ordering, cancellation, cleanup, or deadlines?
2. **Clock:** can wall-clock logic accept an injected `Clock`/`InstantSource` instead of real time?
3. **Elapsed:** does duration logic use a mockable monotonic time source?
4. **Scheduler:** can scheduled tasks advance logical time explicitly?
5. **Causal synchronization:** are latches/barriers/future signals used instead of `sleep`?
6. **Wait bounds:** does every `await`/`get` have an appropriate guard timeout?
7. **Pool capacity:** are there enough workers for all tasks that must reach a barrier?
8. **Data visibility:** do latches, locks, atomics, and publication satisfy the Java Memory Model?
9. **Cancellation:** are both future state **and** worker resource release tested rather than equated?
10. **Interrupts:** does code catching `InterruptedException` propagate or restore-and-exit?
11. **Terminal races:** is the outcome specified when completion races with timeout/cancel?
12. **Error propagation:** do worker exceptions reach the test via `Future.get`/completion stages?
13. **Virtual threads:** does the test avoid asserting carrier identity?
14. **Cleanup:** even when assertions fail, are latches released and executors/tasks shut down?
15. **No global leaks:** is no static mutable state, timezone, or active thread leaked to subsequent tests?
16. **JUnit thread mode:** could preemptive timeouts disrupt `ThreadLocal`/transactions?
17. **Stress tier:** are deterministic unit, integration, and JMM stress tests clearly separated?
18. **Diagnostics:** are logs/seeds/thread dumps sufficient when CI fails?
19. **Measurement:** do timing checks compare the right clocks and avoid razor-thin latency thresholds?
20. **Dependency status:** do examples use only stable JDK + current JUnit Jupiter APIs without preview/legacy dependencies?

## 21. Self-Check Questions

1. Why does `Thread.sleep(100)` fail to prove a task completed?
2. Which API calls does `Clock.fixed` control, and which schedulers does it not control?
3. If a permit expires exactly at `Instant deadline`, how many boundary cases should tests cover?
4. When should you prefer `System.nanoTime` over `Instant.now`?
5. Why can a `nanoTime()` reading never be treated as Unix epoch nanoseconds?
6. What is the benefit of a `LongSupplier`/ticker in unit tests for elapsed time?
7. Can a manual scheduler detect a data race between two real executor workers?
8. How do `assertTimeout` and `assertTimeoutPreemptively` differ in thread execution and stopping behavior?
9. Why can `@Timeout(threadMode = SEPARATE_THREAD)` be dangerous with `ThreadLocal`-based transactions?
10. Does `Future.get(timeout)` automatically call `cancel` on timeout?
11. Does `Future.cancel(true)` guarantee that all native/I/O code stops immediately?
12. Does `CompletableFuture.cancel(true)` guarantee interrupting a running task?
13. Why does a cancellation test need a latch confirming the worker reacted to interruption?
14. How do `CountDownLatch` and `CyclicBarrier` differ in reusability?
15. Why can a four-thread pool with eight tasks awaiting a start gate deadlock a test?
16. What happens-before relationship exists after `CountDownLatch.countDown` and a successful `await`?
17. Why does calling only `Thread.join` fail to guarantee JUnit observes worker exceptions?
18. How can `ExecutorService.close()` become a problem when tasks ignore cancellation?
19. In a race between `complete` and `cancel`, should a test assert one winner or accept the valid terminal outcome set?
20. Why does passing 1,000 `@RepeatedTest` iterations still fail to prove a lock-free algorithm correct?
21. When a concurrency test hangs in CI, what diagnostics should be collected before raising the timeout?
22. Which thread-scheduling rules do virtual threads change, and which rules about data races and cancellation do they **not** change?

## 22. Official Current References

- [Java SE 27 API — Clock](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Clock.html): injecting clocks, `fixed`, `offset`, and deterministic date/time unit tests.
- [Java SE 27 API — InstantSource](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/InstantSource.html): timezone-independent injectable instant source.
- [Java SE 27 API — Instant](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Instant.html): timestamp boundaries and exact comparisons.
- [Java SE 27 API — Duration](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Duration.html): expressing timeouts/delays with explicit units.
- [Java SE 27 API — System](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.html): `nanoTime()` and `currentTimeMillis()`.
- [Java SE 27 API — Future](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Future.html): `cancel`, `get(timeout)`, cancellation state, and memory consistency.
- [Java SE 27 API — CompletableFuture](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletableFuture.html): cancellation as exceptional completion, timeouts, and dependent actions.
- [Java SE 27 API — ExecutorService](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html): shutdown, `shutdownNow`, `awaitTermination`, lifecycle, and `close`.
- [Java SE 27 API — ScheduledExecutorService](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ScheduledExecutorService.html): delayed scheduling and `ScheduledFuture`.
- [Java SE 27 API — CountDownLatch](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CountDownLatch.html): one-shot barrier, memory effects, bounded await.
- [Java SE 27 API — CyclicBarrier](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CyclicBarrier.html): thread rendezvous and broken barriers.
- [Java SE 27 API — Phaser](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Phaser.html): multi-phase synchronization with dynamic participants.
- [Java SE 27 API — Thread](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html): interruption, virtual threads, and bounded joins.
- [Java SE 27 API — ThreadMXBean](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/ThreadMXBean.html): thread diagnostics and deadlock inspection.
- [Java SE 27 JLS — Chapter 17, Threads and Locks](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-17.html): Java Memory Model, happens-before, and data races.
- [JUnit Jupiter 6.1.3 — Timeouts](https://docs.junit.org/6.1.3/writing-tests/timeouts.html): `@Timeout`, `ThreadMode`, test lifecycle, and timeout configuration.
- [JUnit Jupiter 6.1.3 — Assertions](https://docs.junit.org/6.1.3/api/org.junit.jupiter.api/org/junit/jupiter/api/Assertions.html): `assertTimeout`, `assertTimeoutPreemptively`, `assertThrows`, and `assertInstanceOf`.
- [OpenJDK jcstress](https://openjdk.org/projects/code-tools/jcstress/): concurrency stress-testing harness for Java Memory Model outcomes.

**Scope note:** these examples illustrate mechanics rather than representing a test suite executed against a real application. They rely strictly on stable Java SE 27 APIs and JUnit Jupiter 6.x; some snippets are structural fragments meant to be placed in a class with proper imports, while complete test classes can be placed into a JUnit-configured project to execute. No Structured Concurrency preview or removed APIs are used.
