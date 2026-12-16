# Avoiding `Thread.sleep` and Schedule-Dependent Tests

Unit tests for asynchronous and multithreaded code easily fall into a habit: calling `Thread.sleep(100)` to "give the worker time to run," then calling Mockito `verify(...)` or JUnit `assertEquals(...)`. This may pass on a developer laptop yet fail on CI when CPU is busy, GC pauses, threads get delayed, or a minor change shifts execution timing. Sometimes tests even **pass falsely**: observing zero calls on a mock simply because the callback never got a chance to run.

The solution is not raising `sleep` from 100 ms to 1 second. We need to **control events** and **observe the right completion point**: complete `CompletableFuture` on test command, use controllable `Executor`s, use `CountDownLatch`/`Phaser` when multiple threads are genuinely required, and put timers behind a mockable/fakeable `Scheduler`. Real wait durations should only serve as **safety bounds so tests don't hang**, never as proof of business behavior.

This lesson belongs to the **Asynchronous and Multithreaded** chapter of the Java test double and Mockito practice module: keep the SUT real, use mocks/stubs/fakes to isolate dependencies, know when to use `verify` and `ArgumentCaptor`, and avoid locking tests to thread ordering or non-contractual internal details.

## 1. Why Is `Thread.sleep` Not Synchronization?

Consider a service sending notifications on another thread:

~~~java
// Anti-pattern: illustrative pseudocode, not a recommended test.
service.submitAsync("ORD-17");

Thread.sleep(100); // Hoping the worker has already finished.
verify(notifier).send("ORD-17");
~~~

The implicit assumption is "the worker will definitely finish within 100 ms." Yet `sleep` only asks **the current thread to pause execution for an interval**; it makes no promise about any other thread's state.

Three failure modes:

1. **False negative:** the SUT is right, yet CI is overloaded and the callback finishes after 100 ms; Mockito reports `Wanted but not invoked`.
2. **False positive:** the test checks `verifyNoInteractions(notifier)` while the worker has not started yet; after the test finishes, the worker might still emit the forbidden notification.
3. **Wasted time:** every test waits 100–500 ms even when the logic takes microseconds or milliseconds, slowing down large suites noticeably.

~~~mermaid
sequenceDiagram
    participant T as Test thread
    participant W as Worker thread
    participant M as Mockito mock
    T->>W: submit work
    T->>T: Thread.sleep(100)
    Note over W: Scheduler may delay the worker
    T->>M: verify(send)
    Note over M: No call yet, so it fails
    W->>M: send(...) happens afterward
~~~

The issue is not merely sleeping too briefly. **`Thread.sleep` establishes no synchronization relationship (*happens-before*)** with the worker's actions. It does not guarantee the test thread sees results, state, or side effects produced by another thread in a deterministic order.

## 2. Distinguishing Four Questions When Testing Async Code

Before choosing a tool, clarify the requirement:

| Question to answer | Usually suitable tool | What NOT to do |
| --- | --- | --- |
| What does the SUT do while a future is **incomplete**, and then succeeds/fails? | Pending `CompletableFuture` actively completed via `complete`/`completeExceptionally` by the test. | `sleep` and guess the future is done. |
| What state is the SUT in when a callback is scheduled yet **not executed**? | Fake `Executor` with a queue, `runNext()`/`runAll()` on command. | Submit to common pool and rely on machine speed. |
| Do two real threads reach a sync point and finish properly? | `CountDownLatch`, `Phaser`, `Future.get(timeout)`, executor cleanup. | Wait an arbitrary number of milliseconds. |
| Do timeouts, retries, backoff, and deadlines happen after the right logical duration? | Inject controllable `Scheduler`/time source and "advance" it in the test. | Run hundreds of `Thread.sleep` calls to fake time. |

Also distinguish **asynchrony** from **multithreading**. A `CompletableFuture` can complete and run callbacks right on **the current thread**; a fake `Executor` can also execute tasks on the test thread. That is great for verifying **logic and event ordering**, yet **does not prove thread safety or true concurrent execution**.

## 3. Sample Service: Deciding an Order After Receiving a Future

We build a real SUT with an asynchronous dependency. `ApprovalPort` returns `CompletableFuture<Approval>`; once the future has a result, the service processes it on an injected `Executor` and emits an event only if the order is approved.

~~~java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

enum Approval {
    APPROVED,
    DENIED
}

record OrderDecision(String orderId, boolean accepted) {}

interface ApprovalPort {
    CompletableFuture<Approval> check(String orderId);
}

interface OrderEventSink {
    void confirmed(String orderId);
}

final class AsyncOrderService {
    private final ApprovalPort approvals;
    private final OrderEventSink events;
    private final Executor executor;

    AsyncOrderService(
            ApprovalPort approvals,
            OrderEventSink events,
            Executor executor) {
        this.approvals = Objects.requireNonNull(approvals);
        this.events = Objects.requireNonNull(events);
        this.executor = Objects.requireNonNull(executor);
    }

    CompletableFuture<OrderDecision> submit(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Invalid orderId");
        }

        return approvals.check(orderId).thenApplyAsync(status -> {
            Approval checked = Objects.requireNonNull(
                status, "ApprovalPort returned null"
            );
            if (checked == Approval.APPROVED) {
                events.confirmed(orderId);
                return new OrderDecision(orderId, true);
            }
            return new OrderDecision(orderId, false);
        }, executor);
    }
}
~~~

Illustrative contract:

- Invalid input → throws `IllegalArgumentException` before calling the port.
- While approval is **pending**, there is no final result and `confirmed` is not emitted.
- `APPROVED` → emits one confirmation event and returns `accepted = true`.
- `DENIED` → returns `accepted = false`, **does not send confirmation**.
- Failed future → output future completes exceptionally; `thenApplyAsync` callback does not run so `confirmed` is not emitted.
- If `events.confirmed(...)` throws an exception, the result future completes exceptionally; it must not be treated as success.

Key point for testability: **`Executor` is injected**, instead of hardcoding `CompletableFuture.supplyAsync(...)` on a global pool. Thus tests can control **when the callback executes**.

## 4. Fake Executor: Controlling the Queue Without Sleeping

A simple fake `Executor` can hold tasks instead of running them immediately:

~~~java
import java.util.ArrayDeque;
import java.util.Objects;
import java.util.concurrent.Executor;

final class ManualExecutor implements Executor {
    private final ArrayDeque<Runnable> queued =
        new ArrayDeque<>();

    @Override
    public void execute(Runnable task) {
        queued.addLast(Objects.requireNonNull(task));
    }

    int queuedCount() {
        return queued.size();
    }

    void runNext() {
        queued.removeFirst().run();
    }

    void runAll() {
        while (!queued.isEmpty()) {
            runNext();
        }
    }
}
~~~

**This fake is intentionally single-threaded for test usage**, has no thread safety, and does not simulate production executor scheduling. It fits unit tests needing control over *pending → enqueued → executed*. When testing **contention between real threads**, use the techniques in a later section.

Flow:

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant A as ApprovalPort mock
    participant F as Pending future
    participant E as ManualExecutor
    participant S as AsyncOrderService callback
    participant M as OrderEventSink mock
    T->>A: when(check(id)).thenReturn(pending)
    T->>S: submit(id)
    S->>A: check(id)
    A-->>S: pending
    T->>F: complete(APPROVED)
    F->>E: enqueue callback
    Note over T,E: Task not run yet, no event sent yet
    T->>E: runNext()
    E->>S: run callback
    S->>M: confirmed(id)
    S-->>T: result future completes
~~~

With the fake executor, the test never has to wait `50 ms`, `100 ms`, or any arbitrary duration. It decides **precisely** when the callback runs.

## 5. JUnit Jupiter + Mockito Unit Test: Completing Futures on Command

Configure JUnit Jupiter `MockitoExtension` and construct the real SUT with mocks:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class AsyncOrderServiceTest {
    @Mock ApprovalPort approvals;
    @Mock OrderEventSink events;

    @Test
    void choPhepDuyetChiSauKhiFutureVaCallbackHoanTat() {
        CompletableFuture<Approval> pending =
            new CompletableFuture<>();
        ManualExecutor executor = new ManualExecutor();
        AsyncOrderService service =
            new AsyncOrderService(approvals, events, executor);

        when(approvals.check("ORD-17")).thenReturn(pending);

        CompletableFuture<OrderDecision> result =
            service.submit("ORD-17");

        // Source future not done yet: no output or event.
        assertFalse(result.isDone());
        assertEquals(0, executor.queuedCount());
        verifyNoInteractions(events);

        // Release source future: callback is now scheduled.
        assertTrue(pending.complete(Approval.APPROVED));
        assertEquals(1, executor.queuedCount());
        assertFalse(result.isDone());
        verifyNoInteractions(events);

        // Run task on command, no sleep needed.
        executor.runNext();

        assertEquals(
            new OrderDecision("ORD-17", true),
            result.join()
        );
        verify(events).confirmed("ORD-17");
    }
}
~~~

This test proves three distinct facts:

1. `submit(...)` does not complete on its own while the port is still pending.
2. Completing the port **does not yet mean the callback ran** before the executor executes the task.
3. After running the callback, the result and event match the contract.

No `Thread.sleep` or `System.currentTimeMillis` checks are needed. `join()` at the end is safe in this structure because the test **already ran the task completing the future**; for work genuinely running on another thread, use a bounded wait.

### Testing the Rejection Branch

~~~java
@Test
void tuChoiThiKhongGuiXacNhanSauKhiWorkflowHoanTat() {
    CompletableFuture<Approval> pending =
        new CompletableFuture<>();
    ManualExecutor executor = new ManualExecutor();
    AsyncOrderService service =
        new AsyncOrderService(approvals, events, executor);

    when(approvals.check("ORD-18")).thenReturn(pending);

    CompletableFuture<OrderDecision> result =
        service.submit("ORD-18");

    pending.complete(Approval.DENIED);
    executor.runAll();

    assertEquals(
        new OrderDecision("ORD-18", false),
        result.join()
    );

    // Negative check ONLY after the workflow completed.
    verifyNoInteractions(events);
}
~~~

This rejection test belongs in the same `AsyncOrderServiceTest` class using the two declared `@Mock` fields. It not only checks output; it guards the business invariant that denying an order **must not emit a success event**.

**Do not place `verifyNoInteractions(events)` right after `submit(...)` and conclude it will never be sent.** While the future is pending, that assertion only says "not sent *at this moment*," not after processing finishes.

## 6. Failed Futures and Callback Exceptions

Trigger exceptions with `completeExceptionally(...)` instead of faking a delay and then throwing:

~~~java
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

// The following is a @Test method inside AsyncOrderServiceTest.
@Test
void approvalPortLoiThiKhongGuiEvent() {
    CompletableFuture<Approval> pending =
        new CompletableFuture<>();
    ManualExecutor executor = new ManualExecutor();
    AsyncOrderService service =
        new AsyncOrderService(approvals, events, executor);

    when(approvals.check("ORD-19")).thenReturn(pending);
    CompletableFuture<OrderDecision> result =
        service.submit("ORD-19");

    IllegalStateException failure =
        new IllegalStateException("Approval API unavailable");
    pending.completeExceptionally(failure);

    CompletionException thrown = assertThrows(
        CompletionException.class,
        result::join
    );

    assertSame(failure, thrown.getCause());
    assertEquals(0, executor.queuedCount());
    verifyNoInteractions(events);
}
~~~

With `thenApplyAsync(...)`, the callback is only applied when upstream completes **normally**. When upstream completes exceptionally, the dependent future transitions to failed without scheduling the approval handler.

Exception behavior across APIs:

| How future is awaited | Exception typically thrown | When to use |
| --- | --- | --- |
| `future.join()` | `CompletionException` wrapping source error (aside from some cancellation cases). | Synchronous checks when the future is already known to be complete. |
| `future.get(timeout, unit)` | `ExecutionException` wrapping source error, or `TimeoutException` if limit exceeded. | Work actually running on another thread, guarding against test hangs. |
| `future.get()` without deadline | Can wait forever if workflow never completes. | Avoid directly in tests where deadlocks are possible. |

When a callback throws an exception, `CompletableFuture` also transitions to exceptional completion; assert the error promised by the SUT's public API rather than thread pool internals.

## 7. Mocks Returning Already-Completed Futures Can Mask Races

This configuration is common:

~~~java
when(approvals.check("ORD-20")).thenReturn(
    CompletableFuture.completedFuture(Approval.APPROVED)
);
~~~

It is valid when the goal is solely processing **an already-available result**. Yet the source future is **completed from the start**, so it does not simulate a pending lifecycle or help test pre/post-callback logic.

Specifically:

- Non-async `thenApply(...)` can run the callback **immediately on the calling thread** when upstream is already complete.
- `thenApplyAsync(..., executor)` hands work to the executor, though if the executor is `Runnable::run` the callback still runs immediately.
- `CompletableFuture.completedFuture(...)` merely builds an already-done future; it does not verify any real worker or network call took place.

To test **decision logic** quickly, a completed future suffices. To test **pending behavior or event ordering**, create `new CompletableFuture<>()` and call `complete(...)` at the right time. To test **real concurrency**, run real threads with explicit synchronization points.

### `thenAnswer` with Delay Is Not a Pending Future

~~~java
import static org.mockito.AdditionalAnswers.answersWithDelay;

when(approvals.check("ORD-20")).thenAnswer(
    answersWithDelay(
        100L,
        invocation -> CompletableFuture.completedFuture(Approval.APPROVED)
    )
);
~~~

This blocks **the mock `check(...)` call itself before returning the future**, rather than returning a future immediately that completes 100 ms later. It slows down tests and fails to model the semantics of an async API returning a promise/future right away. When you want pending behavior, **create an incomplete future** instead of sleeping in an `Answer`.

## 8. When Threads Are Truly Needed: `CountDownLatch` as a Sync Signal

A fake executor is great for logic, yet does not test **scheduling between real threads**. When you must prove a worker reaches a specific point and awaits a signal, use `CountDownLatch`.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class WorkerWithLatchTest {
    @Test
    void workerChoTinHieuThayViChoSleep() throws Exception {
        ExecutorService pool = Executors.newSingleThreadExecutor();
        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        try {
            Future<String> task = pool.submit(() -> {
                entered.countDown();
                if (!release.await(2, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Did not receive release signal"
                    );
                }
                return "DONE";
            });

            // Proof the worker entered the exact checkpoint to inspect.
            assertTrue(entered.await(2, TimeUnit.SECONDS));
            assertFalse(task.isDone());

            // Deterministically release the worker.
            release.countDown();
            assertEquals("DONE", task.get(2, TimeUnit.SECONDS));
        } finally {
            // If assertions fail, always attempt to release worker and shut down pool.
            release.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

**The two `2-second` limits here are not `Thread.sleep` and not performance requirements.** They are solely *upper bounds* so the test fails clearly instead of hanging forever if the worker never reaches the checkpoint or never finishes.

`CountDownLatch` also establishes memory synchronization: worker actions prior to `countDown()` *happen-before* actions following a successful `await()` on the waiting thread. `Thread.sleep` has **no** such property.

Notes:

- A latch counted down to `0` does not reset; for multi-phase synchronization, consider `Phaser` or separate latches.
- Do not build busy-wait loops `while (!flag) {}` on unsynchronized fields, which both waste CPU and suffer memory visibility issues.
- If the test is interrupted, let it fail and clean up; do not swallow `InterruptedException` carelessly.
- If a pool must terminate completely in a large test harness, add `awaitTermination(...)` with a timeout after shutdown; never skip cleanup when assertions fail.

## 9. Coordinating Two Threads to Test Concurrent Scenarios

For a service callable by multiple threads, we sometimes want **two tasks to reach a starting gate together** before proceeding. This beats guessing they started via `sleep`.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class ConcurrentCounterTest {
    @Test
    void haiWorkerBatDauSauCungMotTinHieu() throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);
        AtomicInteger counter = new AtomicInteger();

        try {
            Future<?> first = pool.submit(() -> {
                ready.countDown();
                awaitStart(start);
                counter.incrementAndGet();
            });

            Future<?> second = pool.submit(() -> {
                ready.countDown();
                awaitStart(start);
                counter.incrementAndGet();
            });

            assertTrue(ready.await(2, TimeUnit.SECONDS));
            start.countDown();

            first.get(2, TimeUnit.SECONDS);
            second.get(2, TimeUnit.SECONDS);
            assertEquals(2, counter.get());
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }

    private static void awaitStart(CountDownLatch start) {
        try {
            if (!start.await(2, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Start signal timeout");
            }
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                "Worker interrupted", error
            );
        }
    }
}
~~~

With `AtomicInteger`, the result `2` is guaranteed by the primitive's thread safety. The test proves both tasks were staged and released together; however, it **does not guarantee every dangerous interleaving occurred**. If replaced with unsynchronized `int count++`, several runs might still return `2` despite the race.

To verify hard-to-reproduce races, rely on clear invariants, proper locks/atomics, dedicated stress testing, or concurrency model checking proportional to risk. **Increasing sleep counts or looping 10,000 times does not prove code is thread-safe.**

## 10. Fake Scheduler: Testing Timeouts Without a Real Clock

A timeout test tied purely to real wall-clock time is slow and varies across machines. If the SUT owns a **business deadline** or **retry backoff**, place scheduling behind an interface:

~~~java
import java.time.Duration;

interface DelayScheduler {
    void schedule(Duration delay, Runnable task);
}
~~~

The following fake scheduler uses **virtual milliseconds**, opens no threads, and never sleeps:

~~~java
import java.time.Duration;
import java.util.Comparator;
import java.util.Objects;
import java.util.PriorityQueue;

final class ManualScheduler implements DelayScheduler {
    private record Scheduled(
        long dueMillis, long sequence, Runnable action
    ) {}

    private final PriorityQueue<Scheduled> jobs =
        new PriorityQueue<>(
            Comparator.comparingLong(Scheduled::dueMillis)
                .thenComparingLong(Scheduled::sequence)
        );

    private long nowMillis;
    private long sequence;

    @Override
    public void schedule(Duration delay, Runnable task) {
        Objects.requireNonNull(delay);
        Objects.requireNonNull(task);
        if (delay.isNegative()) {
            throw new IllegalArgumentException("Negative delay");
        }

        long due = Math.addExact(
            nowMillis, delay.toMillis()
        );
        jobs.add(new Scheduled(due, sequence++, task));
    }

    void advanceBy(Duration amount) {
        Objects.requireNonNull(amount);
        if (amount.isNegative()) {
            throw new IllegalArgumentException("Cannot move time backward");
        }

        long target = Math.addExact(
            nowMillis, amount.toMillis()
        );

        while (!jobs.isEmpty()
                && jobs.peek().dueMillis() <= target) {
            Scheduled current = jobs.remove();
            nowMillis = current.dueMillis();
            current.action().run();
        }
        nowMillis = target;
    }
}
~~~

This fake suits **whole-millisecond** delays in the examples. When production requires nanosecond precision, jumping across absolute wall-clock instants, or recurring schedules, clarify the clock/scheduler contract and extend the fake accordingly; do not assume `Duration.toMillis()` preserves every resolution.

### Service Applying a Deadline to a Source Future

~~~java
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeoutException;

interface AsyncRemotePort {
    CompletableFuture<String> fetch(String key);
}

final class RemoteLookupService {
    private final AsyncRemotePort remote;
    private final DelayScheduler scheduler;

    RemoteLookupService(
            AsyncRemotePort remote,
            DelayScheduler scheduler) {
        this.remote = Objects.requireNonNull(remote);
        this.scheduler = Objects.requireNonNull(scheduler);
    }

    CompletableFuture<String> fetchWithDeadline(String key) {
        CompletableFuture<String> output =
            new CompletableFuture<>();

        remote.fetch(key).whenComplete((value, error) -> {
            if (error != null) {
                output.completeExceptionally(error);
            } else {
                output.complete(value);
            }
        });

        scheduler.schedule(Duration.ofMillis(100), () ->
            output.completeExceptionally(
                new TimeoutException("Business deadline exceeded")
            )
        );
        return output;
    }
}
~~~

A design detail: the service creates **its own output future** instead of calling `completeExceptionally` on the remote-owned source future. When the deadline hits, it fails the output with an error, yet **does not automatically cancel the remote request**, roll back side effects, or stop external threads. If the application needs cancellation/cleanup, design and test it separately.

### Unit Testing the Deadline with Virtual Time

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.TimeoutException;
import org.junit.jupiter.api.Test;

class RemoteLookupDeadlineTest {
    @Test
    void hetHanSauMotTramMiliGiayAo() {
        AsyncRemotePort remote = mock(AsyncRemotePort.class);
        CompletableFuture<String> pending =
            new CompletableFuture<>();
        when(remote.fetch("KEY-1")).thenReturn(pending);

        ManualScheduler scheduler = new ManualScheduler();
        RemoteLookupService service =
            new RemoteLookupService(remote, scheduler);

        CompletableFuture<String> result =
            service.fetchWithDeadline("KEY-1");

        scheduler.advanceBy(Duration.ofMillis(99));
        assertFalse(result.isDone());

        scheduler.advanceBy(Duration.ofMillis(1));
        CompletionException thrown = assertThrows(
            CompletionException.class,
            result::join
        );
        assertInstanceOf(
            TimeoutException.class, thrown.getCause()
        );
    }
}
~~~

No `Thread.sleep(100)` and no assertion that the real machine ran in 100 ms. The test protects **the deadline rule in logical time**. You can also add a branch where the remote completes before the deadline and confirm `output` retains the value once the scheduler passes the deadline; `CompletableFuture.complete(...)`/`completeExceptionally(...)` only take effect on the first successful completion.

**Note:** `Clock.fixed(...)` does **not** automatically control internal timers of `CompletableFuture.orTimeout(...)` or HTTP clients. For virtual time to work effectively, the SUT must **actually read the injected time source or scheduler**.

## 11. When to Use `Mockito.verify(..., timeout(...))`?

Mockito offers a **polling verification** mode for asynchronous interactions:

~~~java
import static org.mockito.Mockito.timeout;
import static org.mockito.Mockito.verify;

// When a worker may invoke the mock after the test thread:
verify(notifier, timeout(500)).send("ORD-17");
~~~

`timeout(500)` waits up to the specified interval to observe the desired invocation. It **does not slow down mocks**, **does not enforce a deadline on the SUT**, does not guarantee the worker finished **all tasks**, and does not replace business workflow synchronization.

Use it when:

- The public API exposes no future/latch to await directly.
- An event will genuinely occur from a worker and the test wants to await that **positive interaction**.
- A reasonable wait limit is used and the SUT/fixture are reliably cleaned up.

Do not use it as the default when the test **can actively await future completion**. A clearer test is usually:

~~~java
Future<?> work = service.submitWork("ORD-17");

work.get(2, TimeUnit.SECONDS); // Wait for workflow completion with a bound.
verify(notifier).send("ORD-17");
~~~

This is an illustrative snippet for a service returning `Future<?>`; the method and `notifier` belong to a concrete test environment. There is no reason to add `timeout(...)` once an appropriate completion signal has already arrived.

### `never()` Is Not a Guard Over the Future

~~~java
// Immediately after submit:
verify(notifier, never()).send("ORD-18");
~~~

Negative verification evaluates **at check time**. If the worker sends later, this assertion misses it. For a "rejected so never sent" branch, **wait for the workflow to complete** before calling `verifyNoInteractions(notifier)` or `verify(..., never())`.

**Do not** treat `timeout(...)` combined with negation as a substitute for knowing the workflow finished. Checking "did not happen within X milliseconds" and "must not happen per contract after processing completes" are two distinct requirements.

## 12. `ArgumentCaptor` in Async Code: Capturing Data After Synchronization

Suppose a service builds an event and calls a mock from an async callback:

~~~java
record OrderConfirmed(String orderId, long amountCents) {}

interface OrderPublisher {
    void publish(OrderConfirmed event);
}
~~~

Using `ArgumentCaptor` makes sense when checking the payload constructed by the SUT:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

// After waiting for the result Future to complete per contract:
ArgumentCaptor<OrderConfirmed> captor =
    ArgumentCaptor.forClass(OrderConfirmed.class);

verify(publisher).publish(captor.capture());

assertEquals("ORD-17", captor.getValue().orderId());
assertEquals(50_000L, captor.getValue().amountCents());
~~~

**A captor does not wait for callbacks.** Putting `verify(publisher).publish(captor.capture())` before the worker runs can fail. Synchronize first, capture second.

When multiple workers emit multiple events, `getAllValues()` collects arguments in the order Mockito recorded invocations; **observed order depends on actual execution scheduling** unless an ordering contract exists. Do not write `assertEquals(expectedList, captor.getAllValues())` when the domain only guarantees a set/multiset of events without ordering. Instead, compare by identifiers or counts, preserving multiplicity if duplicates are possible.

Also, if workers keep calling the mock after the test verifies, invocation history keeps mutating and tests become unpredictable. Wait for **the right completion point** and never re-stub/verify a mock concurrently while another worker accesses it uncontrollably.

## 13. JUnit's `assertTimeout` and `assertTimeoutPreemptively`

JUnit Jupiter provides two ways to check execution duration bounds:

| API | How it works | Limitations |
| --- | --- | --- |
| `assertTimeout(Duration, Executable)` | Measures execution time, fails if exceeded; runs on the calling thread. | **Does not abort code when time expires**; infinite blocks remain dangerous. |
| `assertTimeoutPreemptively(Duration, Executable)` | Runs executable on another thread and can fail with timeout before it finishes. | Affects `ThreadLocal`, transactions, security context, and cleanup; interrupted tasks may not stop immediately. |
| `Future.get(timeout, unit)` | Waits on future up to limit, then throws `TimeoutException`. | Does not cancel the work; timeout applies only to the caller's wait. |
| Fake scheduler/clock | Advances logical time immediately inside the test. | Tests only code using the injected scheduler/clock. |

JUnit's timeout APIs are useful as **safety nets** or for specific timing bounds, but do not replace controlling system state.

Example:

~~~java
import static org.junit.jupiter.api.Assertions.assertTimeout;

import java.time.Duration;
import org.junit.jupiter.api.Test;

@Test
void phepTinhNhanhKhongTreo() {
    assertTimeout(Duration.ofSeconds(2), () -> {
        // Illustrative test bound only.
        int total = Math.addExact(10, 20);
        org.junit.jupiter.api.Assertions.assertEquals(30, total);
    });
}
~~~

If you want to test the application's "100 ms timeout" policy, **the fake scheduler in section 10 is far more meaningful**. JUnit timeouts only observe test runtime; they do not confirm a business deadline triggered the right branch.

## 14. One Passing Concurrency Test Does Not Prove Absence of Races

Race bugs can appear only in rare interleavings. Several rules to avoid over-claiming:

- `Thread.sleep` cannot force two threads to "run at the exact right moment." It only delays the calling thread.
- A test spawning two threads and passing 100 times may still miss cases requiring locks or memory visibility.
- `ConcurrentHashMap`, `AtomicInteger`, locks, and immutable structures have explicit thread-safety contracts; design code around those invariants before writing tests.
- `CountDownLatch` helps place checkpoints, yet if a bug lies between two uncontrolled instructions, it can still be missed.
- If the goal is **linearizability**, read–modify–write races, or complex deadlocks, dedicated stress tests and concurrency instrumentation beyond plain JUnit/Mockito may be necessary.

### Memory Visibility: Why Is a Happens-Before Relationship Necessary?

In the Java Memory Model, proper synchronization lets another thread **observe** updates. For instance, `CountDownLatch.countDown()` before a successful `await()` publishes prior actions. Completing a `Future` and awaiting it via `Future.get()` likewise provides memory guarantees per `Future`'s contract.

Conversely:

~~~java
// Do not use for cross-thread synchronization:
private boolean done;
// Worker: done = true;
// Test: while (!done) { }  // May fail to observe the update reliably.
~~~

The `done` field is neither `volatile` nor properly synchronized; adding `Thread.sleep(50)` inside the wait loop is not a valid visibility fix. Use latches, futures, atomics, locks, or proper synchronization primitives.

## 15. Common Pitfalls and Diagnosis

| Symptom | Common cause | Fix |
| --- | --- | --- |
| `Wanted but not invoked` only on CI | Verified before callback ran; sleep guessed scheduler speed. | Wait for completion signal or control executor; verify afterward. |
| "Did not send" test passes, yet event appears later | Negative verification ran while work was pending. | Complete workflow or control executor before verifying. |
| Suite is slow despite simple logic | Every test sleeps 100–500 ms. | Use pending futures + `complete`, fake executor/scheduler. |
| `TimeoutException` on `Future.get(...)` | Worker never completed, deadlocked, or task wasn't run by scheduler. | Check dependency completion and fake executor queue; don't inflate timeouts endlessly. |
| Unexpected `CompletionException` | Callback threw or source future failed. | Assert the expected cause and test `completeExceptionally`. |
| `UnnecessaryStubbingException` | Stub prepared for a branch the async flow never took. | Stub per scenario instead of placing all stubs in shared setup. |
| `verifyNoInteractions` fails intermittently | Task still running during verify/reset, or tests share state. | Wait for quiescence, avoid shared mocks across tests, clean up workers. |
| Captor receives events in varying order | Workers execute without deterministic ordering. | Assert order only if contractual; otherwise compare sets/multisets. |
| Fake-executor test passes, production still races | Fake runs sequentially on test thread. | Add real concurrency tests with latches, and review thread safety. |
| Timeout test depends on wall clock | Relied on `Thread.sleep` or overly tight elapsed assertions. | Inject scheduler/clock; use wait bounds only as safety nets. |
| Executor hangs CI after a test fails | Forgot to cancel tasks/close pool in `finally`. | `shutdownNow()`, release latches, bounded await, and lifecycle cleanup. |
| Spy invokes real code on background thread | `when(spy.method())` invokes real method while stubbing; partial mock still does I/O. | Isolate I/O ports with mocks; use `doReturn` if a spy is truly needed. |

Diagnostic rule: **find the event the test should wait for**, not a larger millisecond number. If the system exposes no way to know "work has finished," that is usually an API/observability design issue, not a reason to add a longer `sleep`.

## 16. Practice Exercises: From Sleep to Signals

### Scenario A — Asynchronous Order Processing

Given `AsyncOrderService` from section 3, an existing test currently writes:

~~~java
service.submit("ORD-31");
Thread.sleep(200);
verify(events).confirmed("ORD-31");
~~~

**Tasks:**

1. Use `CompletableFuture<Approval> pending` to stub `ApprovalPort.check(...)`.
2. Use `ManualExecutor` to observe the callback getting queued.
3. Assert the result is incomplete before calling `pending.complete(APPROVED)`.
4. After the source future completes, assert the callback is queued yet no event was sent.
5. Call `executor.runNext()`, then assert `OrderDecision` and `verify(events).confirmed(...)`.
6. Add a `DENIED` test placing `verifyNoInteractions(events)` **after** the result future completes.

### Scenario B — Two Workers Writing Results

A `BatchProcessor` runs two tasks on a pool:

~~~java
ExecutorService pool = Executors.newFixedThreadPool(2);

// Insufficient:
// pool.submit(taskA);
// pool.submit(taskB);
// Thread.sleep(100);
// assertEquals(2, results.size());
~~~

**Tasks:**

1. Create `ready(2)` and `start(1)` latches.
2. Have each task call `ready.countDown()` and then wait on `start.await(...)`.
3. Have the test await `ready.await(...)` with a bound, trigger `start.countDown()`, and retrieve both `Future`s via `get(timeout, unit)`.
4. Assert results only after both futures complete; release latches and shut down the pool in `finally`.
5. If both tasks write to a shared unsynchronized `ArrayList`, identify the data hazard and pick a thread-safe structure or collect results after `get()`.

### Scenario C — Retry After Backoff

A service must retry **once** after `250 ms` on a transient remote failure.

**Tasks:**

1. Define `DelayScheduler` or use the scheduler from section 10.
2. Stub the remote to fail on the first call and succeed on the second (pick `thenReturn(...)`/`thenAnswer(...)` matching the API).
3. Before `advanceBy(249 ms)`, verify no retry call occurred yet.
4. After `advanceBy(1 ms)`, assert the retry ran and the final result is right.
5. Explain why `verify(mock, timeout(250).times(2))` does not prove **backoff timing was calculated accurately**, and why `Thread.sleep(250)` should not run in every test.

**Hint:** with a fake executor/scheduler, "not called yet" checks must tie to states the test **actively controls**. With real async code, negative assertions must await completion or ensure no task can still trigger interactions after the assertion point.

## 17. Checklist Before Accepting an Async Unit Test

- **Goal:** testing business branches, pending callbacks, timeouts, or real races?
- **Completion signal:** does the API return a `Future`/`CompletionStage` or expose an observable latch/signal?
- **No arbitrary sleeps:** was `Thread.sleep` replaced with a completion signal or scheduler/executor control?
- **Bounded wait:** when awaiting real threads, is there a wait limit to avoid infinite hangs?
- **Cleanup:** are latches released and executors shut down in `finally` or the right lifecycle hook?
- **Real SUT:** is the logic under test kept real, mocking only external dependencies?
- **Mock scope:** are Mockito mocks injected properly and stubs placed in the tests that use them?
- **Verification:** does verification run only after the responsible part of the workflow has completed?
- **Negative assertions:** did you avoid concluding "never sent" solely because it hasn't been sent yet?
- **Captor:** are payloads captured after completion, asserting order only when contractual?
- **Fake executor:** did you keep in mind that fake-executor tests do not prove production thread safety?
- **Time source:** does the SUT actually read the fake clock/scheduler, rather than merely creating a decorative `Clock.fixed`?
- **Visibility:** is memory visibility synchronized via Future/latch/atomic/lock rather than relying on sleep?
- **Test independence:** are no mocks, executors, or pending tasks shared across tests in a way that creates order dependencies?
- **CI:** if real-concurrency stress/integration tests are needed, are they categorized separately by cost and risk?

**References:** [Java 17 CompletableFuture](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html), [Java CountDownLatch](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CountDownLatch.html), [Java Future](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html), [JUnit Jupiter Assertions — timeout](https://junit.org/junit5/docs/current/user-guide/#writing-tests-assertions-timeouts), and [Mockito Javadoc](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/Mockito.html). Cross-check exact APIs against your project's JDK/JUnit/Mockito versions when applying them.

**Key takeaway:** `Thread.sleep` only makes **the test thread wait**; it tells you nothing about whether workers finished or data was published. Use pending `CompletableFuture`s to actively complete dependencies, `ManualExecutor` to control callbacks, `CountDownLatch` and `Future.get(timeout)` for real-thread tests, and fake schedulers for logical-time timeouts/backoff. **Wait for completion before verifying**, especially for forbidden interactions. Matching the tool to the risk makes Mockito unit tests fast, reliable, easy to diagnose, and resilient to refactoring.
