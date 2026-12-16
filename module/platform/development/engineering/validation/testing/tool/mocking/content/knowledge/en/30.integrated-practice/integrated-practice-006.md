# Testing Asynchronous Tasks Without Real-Time Waiting

## 1. Integrated Problem: Async Does Not Mean Tests Must Sleep

A Java service may call an async API, process the outcome in a `CompletableFuture`, persist data, and emit an event. When writing Mockito unit tests, an unreliable habit is **starting the task and calling `Thread.sleep(500)`**, hoping the worker finishes before `verify(...)`.

~~~java
// Approach NOT TO USE as a synchronization strategy:
service.reserveAsync(command);
Thread.sleep(500);
verify(publisher).publish("ORD-1");
~~~

If CI is slow, 500 ms may not be enough; if fast, the test wastes half a second. Worse, sleeping **never proves** the task reached a specific step—it merely pauses **the thread running the test**.

We can design far stronger tests by **controlling events** instead of waiting on the wall clock:

1. Create an **incomplete** `CompletableFuture` and return it from a Mockito stub.
2. Let the service build its async pipeline and verify side effects **have not occurred yet**.
3. Explicitly call `complete(...)` or `completeExceptionally(...)` to trigger the outcome.
4. Use a manual `Executor` to **queue tasks** and run one step deterministically with `runNext()`.
5. `assert` results and `verify` interactions after an **explicit completion point**.
6. For scheduled tasks, use **virtual time / a fake scheduler** instead of sleeping 5 real seconds.

~~~text
JUnit test thread
   |
   +-- Arrange: gateway mock returns incomplete future
   |
   +-- service.reserveAsync(command)
   |      |
   |      +-- gateway.checkStockAsync(...) ---> Future PENDING
   |      |
   |      +-- thenApplyAsync(..., manualExecutor)
   |
   +-- assert result not done; store/publisher untouched
   |
   +-- pending.complete(true) -----------------+
   |                                            |
   +-- ManualExecutor has 1 queued task <------+
   |
   +-- manualExecutor.runNext()
   |      |
   |      +-- store.save(...)
   |      +-- publisher.publish(...)
   |      +-- result completes
   |
   +-- assert result; verify exact interactions
~~~

This is an **integrated practice** lesson in the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module: using mock/stub/spy/fake appropriately, combining `ArgumentCaptor`, `verify`, `InOrder`, and explicit completion control to isolate dependencies and test real Java logic without creating refactor-fragile tests.

**Goal:** build a *deterministic* test suite — where outcomes are governed by the test scenario rather than CPU speed, thread scheduling, network latency, or system wall-clock time.

## 2. Distinguishing Three Things Often Lumped Together as "Waiting"

| Need | Unreliable approach | Better approach |
| --- | --- | --- |
| Choose **when an external API responds** | Call a real server and wait on network. | Mock returns an incomplete `CompletableFuture`; test explicitly calls `complete`. |
| Choose **when a continuation executes** | Rely on thread-pool scheduling. | Inject `Executor`; use `ManualExecutor` in unit tests. |
| Test **retry after 5 seconds** | `Thread.sleep(5000)`. | Inject `Scheduler`; fake scheduler advances virtual time. |
| Test success/failure callbacks | Wait for an external library to fire a callback. | Use `ArgumentCaptor` to capture the callback and invoke it manually. |
| Wait for a real worker in integration tests | Sleep a guessed duration. | `Future.get(timeout)`, `CompletableFuture.allOf(...)`, or a proper latch. |
| Ensure two requests process in a given order | Use different sleep durations or trust submit order. | Control completion and executor explicitly; use `InOrder` only when order is guaranteed. |

**Note:** `Future.get(...)` is not always wrong. When testing real thread pools, it is a valid bounded wait protected by a timeout. In this unit-test lesson, we can **eliminate real waiting altogether** by controlling futures and task queues.

## 3. Designing Real Objects and Test Double Boundaries

We build a **stock reservation** workflow:

- `StockGateway`: external port returning `CompletableFuture<Boolean>` indicating stock availability.
- `ReservationStore`: saves a reservation **only when stock is sufficient**.
- `ReservationEvents`: emits an event after saving succeeds.
- `ReservationService`: **real production code** calling the gateway and chaining `thenApplyAsync(...)`.
- `Executor`: dependency running continuations, injected via constructor.

Scenario contract:

| Condition | `CompletableFuture<Decision>` result | Interactions worth checking |
| --- | --- | --- |
| Null command, blank ID, or non-positive quantity | Completes exceptionally with `IllegalArgumentException`. | Zero calls to gateway/store/events. |
| Gateway pending | `Decision` not yet produced. | No store write, no event emitted. |
| Gateway returns `false` | `Decision(id, false)`. | No store write, no event emitted. |
| Gateway returns `true` | `Decision(id, true)`. | Saves reservation before publishing event. |
| Gateway completes exceptionally | Result future fails. | No store write, no event emitted. |
| Saving reservation throws | Result future fails. | No success event emitted. |
| Publishing event throws | Result future fails. | Store save was called; do not assume transaction rollback. |
| Two independent requests complete out of order | Each future gets its own outcome. | Do not enforce submit-order globally unless required by business rules. |

### Why Inject `Executor`?

~~~java
// Hard to control scheduling:
return stockGateway.checkStockAsync(id, quantity)
    .thenApplyAsync(this::handleStock);

// Easy to control and verify:
return stockGateway.checkStockAsync(id, quantity)
    .thenApplyAsync(this::handleStock, executor);
~~~

In the first form, the continuation uses a default executor outside direct test control. In the second, the application supplies a real thread pool while tests supply a **queued fake executor**. This is a clean *test seam*: it preserves business logic and keeps unit tests off real threads.

However, **a manual executor does not prove the service is thread-safe**. It verifies logic branches and execution schedules when tasks run in test-chosen order. True concurrency invariants still need dedicated tests with multiple workers and real shared state.

## 4. Selected Test Pattern and Constraints

In this example file:

- **Java 17**, **JUnit Jupiter 5**, **Mockito 5**.
- Uses `@ExtendWith(MockitoExtension.class)` with `@Mock` and `@Captor`.
- Starts zero Spring contexts, HTTP servers, timers, or thread pools in manual-executor tests.
- Uses zero `Thread.sleep`, `Future.get(timeout)`, or `Awaitility.await` real-time waits in the main examples.
- `join()` is **called only after the test has verified the future is complete**; calling `join()` on a pending future on the test thread hangs the test.
- Pipeline exceptions are inspected via `CompletionException.getCause()`.
- Save/publish actions are verified just enough per contract without locking down internal details.

### Reference Maven Dependencies

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.mockito</groupId>
        <artifactId>mockito-junit-jupiter</artifactId>
        <version>5.15.2</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

These are **pinned versions for illustration**, not claimed as the newest releases. Projects need Surefire or a test runner supporting JUnit Jupiter. Awaitility is omitted because **no polling or sleeping is needed here**.

## 5. Two Test Doubles That Control Time and Progress

### 5.1. `ManualExecutor`: Continuation Scheduler Without Spawning Threads

~~~java
static final class ManualExecutor implements Executor {
    private final Deque<Runnable> queued = new ArrayDeque<>();

    @Override
    public void execute(Runnable command) {
        queued.addLast(command);
    }

    int pendingTasks() {
        return queued.size();
    }

    void runNext() {
        if (queued.isEmpty()) {
            throw new AssertionError("No pending tasks to run");
        }
        queued.removeFirst().run();
    }
}
~~~

When code calls `executor.execute(runnable)`, the fake executor **only enqueues the runnable** without executing it right away. Tests can assert `pendingTasks() == 1` before calling `runNext()`. The key benefit is not merely "running fast," but giving the test **exact control over when continuations run**.

Because no real worker threads are spawned, `ArrayDeque` is enough: all manual executor operations happen on the **JUnit test thread**. If sharing a fake executor across multiple threads, guard the queue or pick a thread-safe structure; never assume it is production thread-safe.

### 5.2. `VirtualScheduler`: Advancing Five Seconds Without Waiting

For retries or timeouts, we need to control **logical time**. A `VirtualScheduler` holds tasks keyed by due timestamp:

~~~text
Virtual now = 0 ms
   |
   +-- schedule(retry, +5000 ms) --> retry not called yet
   |
   +-- advanceBy(4999) ---------> still not called
   |
   +-- advanceBy(1) ------------> runs retry directly in test
                                     |
                                     v
                                   result completes
~~~

Unlike `Thread.sleep(5000)`, advancing virtual time never forces tests to **wait five real seconds**. Tests prove retry **never fires before its deadline** and **fires right at its deadline**, provided the fake scheduler's logic is sound.

We place both test doubles in one self-contained JUnit file so the entire execution flow is easy to follow.

## 6. Complete Example: Service, Callback Adapter, Fake Executor, and Scheduler

Create `src/test/java/demo/AsyncTaskWithoutSleepingTest.java`. Small classes and records are included inline so learners do not have to run external services or browse other files.

~~~java
package demo;

import java.util.ArrayDeque;
import java.util.Comparator;
import java.util.Deque;
import java.util.PriorityQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;
import java.util.function.BiConsumer;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class AsyncTaskWithoutSleepingTest {

    record Command(String id, int quantity) {}
    record Decision(String id, boolean accepted) {}

    interface StockGateway {
        CompletableFuture<Boolean> checkStockAsync(
            String id, int quantity);
    }

    interface ReservationStore {
        void save(String id, int quantity);
    }

    interface ReservationEvents {
        void publish(String id);
    }

    static final class ReservationService {
        private final StockGateway stock;
        private final ReservationStore store;
        private final ReservationEvents events;
        private final Executor executor;

        ReservationService(
                StockGateway stock,
                ReservationStore store,
                ReservationEvents events,
                Executor executor) {
            this.stock = stock;
            this.store = store;
            this.events = events;
            this.executor = executor;
        }

        CompletableFuture<Decision> submit(Command command) {
            if (command == null
                    || command.id() == null
                    || command.id().isBlank()
                    || command.quantity() <= 0) {
                return CompletableFuture.failedFuture(
                    new IllegalArgumentException(
                        "Invalid reservation request"));
            }

            CompletableFuture<Boolean> stockReply =
                stock.checkStockAsync(
                    command.id(), command.quantity());

            return stockReply.thenApplyAsync(available -> {
                if (!available) {
                    return new Decision(command.id(), false);
                }

                // Save must succeed before publishing event.
                store.save(command.id(), command.quantity());
                events.publish(command.id());
                return new Decision(command.id(), true);
            }, executor);
        }
    }

    // Spawns no threads; holds Runnables for test-driven execution.
    static final class ManualExecutor implements Executor {
        private final Deque<Runnable> queued =
            new ArrayDeque<>();

        @Override
        public void execute(Runnable command) {
            queued.addLast(command);
        }

        int pendingTasks() {
            return queued.size();
        }

        void runNext() {
            if (queued.isEmpty()) {
                throw new AssertionError("No tasks to run");
            }
            queued.removeFirst().run();
        }

        void runAll() {
            while (!queued.isEmpty()) {
                runNext();
            }
        }
    }

    // Callback port of a legacy library.
    interface CallbackStockPort {
        void check(
            String id,
            int quantity,
            BiConsumer<Boolean, Throwable> callback);
    }

    // Adapter bridging callback to CompletableFuture.
    static final class CallbackStockAdapter
            implements StockGateway {
        private final CallbackStockPort port;

        CallbackStockAdapter(CallbackStockPort port) {
            this.port = port;
        }

        @Override
        public CompletableFuture<Boolean> checkStockAsync(
                String id, int quantity) {
            CompletableFuture<Boolean> result =
                new CompletableFuture<>();

            port.check(id, quantity, (available, failure) -> {
                if (failure != null) {
                    result.completeExceptionally(failure);
                } else if (available == null) {
                    result.completeExceptionally(
                        new IllegalStateException(
                            "Callback returned no status"));
                } else {
                    result.complete(available);
                }
            });
            return result;
        }
    }

    interface DelayedScheduler {
        void schedule(Runnable task, long delayMillis);
    }

    // Virtual time: tasks run when test calls advanceBy(...).
    static final class VirtualScheduler
            implements DelayedScheduler {
        private record TimedTask(
            long dueMillis,
            long order,
            Runnable task) {}

        private final PriorityQueue<TimedTask> tasks =
            new PriorityQueue<>(
                Comparator.comparingLong(TimedTask::dueMillis)
                    .thenComparingLong(TimedTask::order));
        private long nowMillis;
        private long nextOrder;

        @Override
        public void schedule(Runnable task, long delayMillis) {
            if (delayMillis < 0L) {
                throw new IllegalArgumentException(
                    "Invalid delay duration");
            }
            tasks.add(new TimedTask(
                nowMillis + delayMillis,
                nextOrder++,
                task));
        }

        long nowMillis() {
            return nowMillis;
        }

        int pendingTasks() {
            return tasks.size();
        }

        void advanceBy(long millis) {
            if (millis < 0L) {
                throw new IllegalArgumentException(
                    "Cannot move time backward");
            }
            long target = nowMillis + millis;
            while (!tasks.isEmpty()
                    && tasks.peek().dueMillis() <= target) {
                TimedTask item = tasks.remove();
                nowMillis = item.dueMillis();
                item.task().run();
            }
            nowMillis = target;
        }
    }

    interface RetryStockPort {
        boolean check(String sku);
    }

    static final class TemporaryStockFailure
            extends RuntimeException {
        TemporaryStockFailure(String message) {
            super(message);
        }
    }

    // Retries ONCE only, after exactly 5000 ms virtual time.
    static final class RetryOnceService {
        private final RetryStockPort port;
        private final DelayedScheduler scheduler;

        RetryOnceService(
                RetryStockPort port,
                DelayedScheduler scheduler) {
            this.port = port;
            this.scheduler = scheduler;
        }

        CompletableFuture<Boolean> check(String sku) {
            CompletableFuture<Boolean> result =
                new CompletableFuture<>();
            try {
                result.complete(port.check(sku));
            } catch (TemporaryStockFailure transientFailure) {
                scheduler.schedule(() -> {
                    try {
                        result.complete(port.check(sku));
                    } catch (RuntimeException secondFailure) {
                        result.completeExceptionally(secondFailure);
                    }
                }, 5_000L);
            } catch (RuntimeException firstFailure) {
                result.completeExceptionally(firstFailure);
            }
            return result;
        }
    }

    @Mock
    StockGateway stock;

    @Mock
    ReservationStore store;

    @Mock
    ReservationEvents events;

    @Mock
    CallbackStockPort callbacks;

    @Captor
    ArgumentCaptor<BiConsumer<Boolean, Throwable>>
        capturedCallback;

    private ManualExecutor executor;
    private ReservationService service;

    @BeforeEach
    void setUp() {
        executor = new ManualExecutor();
        service =
            new ReservationService(stock, store, events, executor);
    }

    @Test
    void submit_whenStockReplyIsPending_hasNoSideEffects() {
        CompletableFuture<Boolean> pending =
            new CompletableFuture<>();
        when(stock.checkStockAsync("ORD-1", 2))
            .thenReturn(pending);

        CompletableFuture<Decision> result =
            service.submit(new Command("ORD-1", 2));

        assertFalse(result.isDone());
        assertEquals(0, executor.pendingTasks());
        verify(stock).checkStockAsync("ORD-1", 2);
        verifyNoInteractions(store, events);

        // Do not join(): result is still incomplete.
    }

    @Test
    void submit_whenStockIsAvailable_waitsForManualExecutor() {
        CompletableFuture<Boolean> pending =
            new CompletableFuture<>();
        when(stock.checkStockAsync("ORD-2", 1))
            .thenReturn(pending);

        CompletableFuture<Decision> result =
            service.submit(new Command("ORD-2", 1));

        assertTrue(pending.complete(true));
        assertFalse(result.isDone());
        assertEquals(1, executor.pendingTasks());
        verifyNoInteractions(store, events);

        executor.runNext();

        assertTrue(result.isDone());
        assertEquals(
            new Decision("ORD-2", true), result.join());
        assertEquals(0, executor.pendingTasks());

        InOrder effects = inOrder(store, events);
        effects.verify(store).save("ORD-2", 1);
        effects.verify(events).publish("ORD-2");
    }

    @Test
    void submit_whenStockIsUnavailable_returnsRejectedWithoutWriting() {
        CompletableFuture<Boolean> pending =
            new CompletableFuture<>();
        when(stock.checkStockAsync("ORD-3", 3))
            .thenReturn(pending);

        CompletableFuture<Decision> result =
            service.submit(new Command("ORD-3", 3));

        pending.complete(false);
        assertEquals(1, executor.pendingTasks());
        executor.runNext();

        assertEquals(
            new Decision("ORD-3", false), result.join());
        verifyNoInteractions(store, events);
    }

    @Test
    void submit_whenGatewayFails_completesExceptionallyWithoutWriting() {
        CompletableFuture<Boolean> pending =
            new CompletableFuture<>();
        when(stock.checkStockAsync("ORD-4", 1))
            .thenReturn(pending);
        CompletableFuture<Decision> result =
            service.submit(new Command("ORD-4", 1));

        IllegalStateException failure =
            new IllegalStateException("gateway offline");
        assertTrue(pending.completeExceptionally(failure));

        assertTrue(result.isCompletedExceptionally());
        assertEquals(0, executor.pendingTasks());
        CompletionException actual = assertThrows(
            CompletionException.class, result::join);
        assertSame(failure, actual.getCause());
        verifyNoInteractions(store, events);
    }

    @Test
    void submit_whenStoreThrows_doesNotPublishSuccess() {
        CompletableFuture<Boolean> pending =
            new CompletableFuture<>();
        when(stock.checkStockAsync("ORD-5", 2))
            .thenReturn(pending);
        IllegalStateException failure =
            new IllegalStateException("store failed");
        doThrow(failure).when(store).save("ORD-5", 2);

        CompletableFuture<Decision> result =
            service.submit(new Command("ORD-5", 2));

        pending.complete(true);
        executor.runNext();

        CompletionException actual = assertThrows(
            CompletionException.class, result::join);
        assertSame(failure, actual.getCause());
        verify(store).save("ORD-5", 2);
        verifyNoInteractions(events);
    }

    @Test
    void submit_whenPublishThrows_doesNotPretendSuccess() {
        CompletableFuture<Boolean> pending =
            new CompletableFuture<>();
        when(stock.checkStockAsync("ORD-6", 1))
            .thenReturn(pending);
        IllegalStateException failure =
            new IllegalStateException("publish failed");
        doThrow(failure).when(events).publish("ORD-6");

        CompletableFuture<Decision> result =
            service.submit(new Command("ORD-6", 1));

        pending.complete(true);
        executor.runNext();

        CompletionException actual = assertThrows(
            CompletionException.class, result::join);
        assertSame(failure, actual.getCause());
        verify(store).save("ORD-6", 1);
        verify(events).publish("ORD-6");
        // Mockito does not prove the store operation rolled back.
    }

    @Test
    void submit_whenBCompletesFirst_canProcessBThenA() {
        CompletableFuture<Boolean> replyA =
            new CompletableFuture<>();
        CompletableFuture<Boolean> replyB =
            new CompletableFuture<>();
        when(stock.checkStockAsync("A", 1))
            .thenReturn(replyA);
        when(stock.checkStockAsync("B", 1))
            .thenReturn(replyB);

        CompletableFuture<Decision> resultA =
            service.submit(new Command("A", 1));
        CompletableFuture<Decision> resultB =
            service.submit(new Command("B", 1));

        replyB.complete(true);
        assertEquals(1, executor.pendingTasks());
        executor.runNext();
        assertEquals(new Decision("B", true), resultB.join());
        assertFalse(resultA.isDone());

        replyA.complete(true);
        executor.runNext();
        assertEquals(new Decision("A", true), resultA.join());

        // This order is test-driven, not an assumption
        // about production thread scheduling.
        InOrder emitted = inOrder(events);
        emitted.verify(events).publish("B");
        emitted.verify(events).publish("A");
    }

    @Test
    void submit_whenSourceCompletesTwice_runsContinuationOnce() {
        CompletableFuture<Boolean> pending =
            new CompletableFuture<>();
        when(stock.checkStockAsync("ORD-7", 1))
            .thenReturn(pending);

        CompletableFuture<Decision> result =
            service.submit(new Command("ORD-7", 1));

        assertTrue(pending.complete(true));
        assertFalse(pending.complete(false));
        assertEquals(1, executor.pendingTasks());

        executor.runAll();
        assertEquals(
            new Decision("ORD-7", true), result.join());
        verify(store, times(1)).save("ORD-7", 1);
        verify(events, times(1)).publish("ORD-7");
    }

    @Test
    void submit_whenGatewayAlreadyCompleted_stillQueuesWork() {
        when(stock.checkStockAsync("ORD-8", 1))
            .thenReturn(CompletableFuture.completedFuture(true));

        CompletableFuture<Decision> result =
            service.submit(new Command("ORD-8", 1));

        assertEquals(1, executor.pendingTasks());
        assertFalse(result.isDone());
        verifyNoInteractions(store, events);

        executor.runNext();
        assertEquals(
            new Decision("ORD-8", true), result.join());
        verify(store).save("ORD-8", 1);
        verify(events).publish("ORD-8");
    }

    @Test
    void submit_whenCommandIdIsBlank_failsWithoutCallingPorts() {
        CompletableFuture<Decision> result =
            service.submit(new Command(" ", 1));

        CompletionException failure = assertThrows(
            CompletionException.class, result::join);
        assertInstanceOf(
            IllegalArgumentException.class,
            failure.getCause());
        verifyNoInteractions(stock, store, events);
        assertEquals(0, executor.pendingTasks());
    }

    @Test
    void submit_whenQuantityIsZero_failsWithoutCallingPorts() {
        CompletableFuture<Decision> result =
            service.submit(new Command("ORD-9", 0));

        CompletionException failure = assertThrows(
            CompletionException.class, result::join);
        assertInstanceOf(
            IllegalArgumentException.class,
            failure.getCause());
        verifyNoInteractions(stock, store, events);
    }

    @Test
    void submit_whenCallbackSaysAvailable_publishesAfterManualStep() {
        ReservationService callbackService =
            new ReservationService(
                new CallbackStockAdapter(callbacks),
                store, events, executor);

        CompletableFuture<Decision> result =
            callbackService.submit(new Command("CALLBACK", 2));

        verify(callbacks).check(
            eq("CALLBACK"), eq(2),
            capturedCallback.capture());

        assertFalse(result.isDone());
        assertEquals(0, executor.pendingTasks());

        // Test actively fires the callback that an external
        // library would otherwise invoke at an arbitrary time.
        capturedCallback.getValue().accept(true, null);

        assertEquals(1, executor.pendingTasks());
        executor.runNext();

        assertEquals(
            new Decision("CALLBACK", true), result.join());
        verify(store).save("CALLBACK", 2);
        verify(events).publish("CALLBACK");
    }

    @Test
    void submit_whenCallbackSignalsFailure_propagatesError() {
        ReservationService callbackService =
            new ReservationService(
                new CallbackStockAdapter(callbacks),
                store, events, executor);

        CompletableFuture<Decision> result =
            callbackService.submit(new Command("CALLBACK-ERR", 1));

        verify(callbacks).check(
            eq("CALLBACK-ERR"), eq(1),
            capturedCallback.capture());

        IllegalStateException failure =
            new IllegalStateException("callback rejected");
        capturedCallback.getValue()
            .accept(null, failure);

        CompletionException actual = assertThrows(
            CompletionException.class, result::join);
        assertSame(failure, actual.getCause());
        assertEquals(0, executor.pendingTasks());
        verifyNoInteractions(store, events);
    }

    @Test
    void retry_whenFirstAttemptFails_waitsForFiveSecondsVirtualTime() {
        RetryStockPort retryPort = mock(RetryStockPort.class);
        VirtualScheduler clock = new VirtualScheduler();
        RetryOnceService retryService =
            new RetryOnceService(retryPort, clock);

        when(retryPort.check("SKU-RETRY"))
            .thenThrow(new TemporaryStockFailure("temporarily offline"))
            .thenReturn(true);

        CompletableFuture<Boolean> result =
            retryService.check("SKU-RETRY");

        assertFalse(result.isDone());
        assertEquals(1, clock.pendingTasks());
        verify(retryPort, times(1)).check("SKU-RETRY");

        clock.advanceBy(4_999L);
        assertFalse(result.isDone());
        assertEquals(4_999L, clock.nowMillis());
        verify(retryPort, times(1)).check("SKU-RETRY");

        clock.advanceBy(1L);
        assertEquals(5_000L, clock.nowMillis());
        assertTrue(result.isDone());
        assertTrue(result.join());
        verify(retryPort, times(2)).check("SKU-RETRY");
        assertEquals(0, clock.pendingTasks());
    }

    @Test
    void retry_whenSecondAttemptFails_propagatesFinalFailure() {
        RetryStockPort retryPort = mock(RetryStockPort.class);
        VirtualScheduler clock = new VirtualScheduler();
        RetryOnceService retryService =
            new RetryOnceService(retryPort, clock);
        IllegalStateException finalFailure =
            new IllegalStateException("second attempt failed");

        when(retryPort.check("SKU-FAIL"))
            .thenThrow(new TemporaryStockFailure("retryable"))
            .thenThrow(finalFailure);

        CompletableFuture<Boolean> result =
            retryService.check("SKU-FAIL");

        assertFalse(result.isDone());
        clock.advanceBy(5_000L);
        CompletionException actual = assertThrows(
            CompletionException.class, result::join);
        assertSame(finalFailure, actual.getCause());
        verify(retryPort, times(2)).check("SKU-FAIL");
    }
}
~~~

This is **a self-contained test file with 15 `@Test` methods**, consisting of:

- 11 tests exercising `ReservationService` with futures and the manual executor (validation, success, rejection, errors, ordering, duplicate completion).
- 2 tests using `@Captor` to drive callbacks manually.
- 2 tests using `VirtualScheduler` to verify retries without wall-clock waiting.

No network, database, or real time is used. All fake state and executors follow per-test lifecycle; `MockitoExtension` provides fresh mocks and captors for each run.

Running in a Maven project with compatible Surefire/JUnit Platform:

~~~powershell
mvn -Dtest=AsyncTaskWithoutSleepingTest test
~~~

The **expected** result is `15 tests, 0 failures, 0 errors` in a compatible environment. This is an expectation from the illustrative code, **not an actual Maven execution output** recorded while authoring this lesson.

## 7. Sequence Analysis: One Future, Two Completion Points

Consider `submit_whenStockIsAvailable_waitsForManualExecutor`. There are **two distinct control points**:

1. The gateway's future completes via `pending.complete(true)`.
2. The service's continuation executes when the test calls `executor.runNext()`.

~~~text
Moment           Gateway Future   Queue       Service Future   Store/Event
--------------------------------------------------------------------------
Just submitted   PENDING          0 tasks     PENDING          Not called
complete(true)   SUCCESS          1 task      PENDING          Not called
runNext()        SUCCESS          0 tasks     SUCCESS          Called
~~~

Because the service uses `thenApplyAsync(..., executor)`, gateway completion **does not mean** the service's processing step has executed. The first future supplies the data; the manual executor controls when the continuation runs.

~~~java
assertTrue(pending.complete(true));
assertFalse(result.isDone());
assertEquals(1, executor.pendingTasks());
verifyNoInteractions(store, events);

executor.runNext();

assertTrue(result.isDone());
assertEquals(new Decision("ORD-2", true), result.join());
~~~

This code has two strengths:

- **No guessing scheduler timing:** before `runNext()`, the continuation cannot call store/events because the fake executor only queues tasks.
- **No blocking the test thread:** after `runNext()`, the service's future is already complete, so `join()` simply reads the value.

If `thenApply(...)` were used instead of `thenApplyAsync(..., executor)`, the continuation might run immediately on the thread calling `complete(...)` or whichever thread finished the source, depending on state and path. The test would **lose the ability to hold the continuation in this queue**. Choosing async APIs and `Executor` seams should stem from service design, not just to add extra test steps.

### Notes on `isDone()` and `isCompletedExceptionally()`

- `isDone() == false`: future is still incomplete; **unsafe to call `join()`** unless another actor guarantees completion.
- `isDone() == true`: future finished normally, exceptionally, or via cancellation.
- `isCompletedExceptionally() == true`: failed or cancelled; inspect exception when reading the result.
- `complete(value)` returns `true` if this call transitioned the future to completed; `false` if it was already completed.

Therefore, never use `assertTrue(result.isDone())` as the sole check on a happy path. Read the value or inspect the failure cause:

~~~java
assertTrue(result.isDone());
assertEquals(new Decision("ORD-2", true), result.join());
~~~

On failure:

~~~java
assertTrue(result.isCompletedExceptionally());
CompletionException error = assertThrows(
    CompletionException.class, result::join);
assertInstanceOf(
    IllegalStateException.class, error.getCause());
~~~

In Java, `CompletableFuture.join()` throws `CompletionException` on normal async failures, whereas `get()` wraps failures in `ExecutionException`. Both readers use different wrapper classes; do not assert wrapper types without checking which API is called.

## 8. Testing That Failure Branches Never Emit Success Events

Async tests can accidentally verify only that **the gateway was called**, missing **broken downstream behavior**. Check branches against the contract:

| Failure source | Service future | Does inventory continuation run? | Valid side effects |
| --- | --- | --- | --- |
| Invalid command input | Failed future upfront. | Never scheduled. | Zero dependency calls. |
| Gateway future `completeExceptionally(...)` | Failed future. | `thenApplyAsync` does not run because source failed. | No save, no event. |
| Gateway returns `false` | Completed future with `Decision(false)` after continuation. | Yes, takes rejection branch. | No save, no event. |
| `store.save(...)` throws | Failed future when continuation runs. | Entered continuation, stopped before event. | Only failed save call observed. |
| `events.publish(...)` throws | Failed future when continuation runs. | Passed save step. | Save was called; real state beyond mocks unproven. |

When the gateway fails, the test must **not call** `executor.runNext()` if `pending.completeExceptionally(...)` enqueues no normal continuation:

~~~java
pending.completeExceptionally(
    new IllegalStateException("gateway offline"));

assertTrue(result.isCompletedExceptionally());
assertEquals(0, executor.pendingTasks());
verifyNoInteractions(store, events);
~~~

Seeing queue size `0` here comes from using `thenApplyAsync` in the sample service. If code uses `handleAsync(...)` or `exceptionallyAsync(...)` for error handling, failure branches **can enqueue tasks**. Do not blindly copy `queue == 0` expectations onto every async pipeline without reading its stages.

### Do Not Confuse Publish Errors With Rollback

In `submit_whenPublishThrows_doesNotPretendSuccess`, the test verifies:

~~~java
verify(store).save("ORD-6", 1);
verify(events).publish("ORD-6");
~~~

and the result completes exceptionally. This is **not proof that a real transaction rolled back**. A mock repository writes no database; a mock publisher sends no broker message. Proving transaction/outbox boundaries and publish-failure recovery requires integration tests or dedicated business design.

## 9. Driving Two Requests to Complete Out of Order

Suppose the service receives request A before B. When both use an async gateway, outcomes **can finish in a different order than submission**:

~~~text
submit(A) -> FutureA waiting
submit(B) -> FutureB waiting

complete(B, true) -> enqueue(B)
runNext()         -> save(B), publish(B), resultB DONE

complete(A, true) -> enqueue(A)
runNext()         -> save(A), publish(A), resultA DONE
~~~

This scenario uses neither `Thread.sleep(50)` for B nor `Thread.sleep(100)` for A. The test **explicitly constructs the ordering using two futures** and manual executor steps.

Within this controlled test:

~~~java
InOrder emitted = inOrder(events);
emitted.verify(events).publish("B");
emitted.verify(events).publish("A");
~~~

is a justified verification. Yet **never infer that production always emits B before A**: that was a specific interleaving chosen by the test, not a scheduler guarantee. If business rules require only that **each request emits its corresponding event**, check the result set or per-ID interactions without enforcing a global order.

### Distinguishing Kinds of Ordering

| Order | Guaranteed in this example? | Reason |
| --- | --- | --- |
| `store.save(id)` before `events.publish(id)` for **one successful request** | Yes. | Service invokes both sequentially inside the continuation. |
| A always finishes before B because A was submitted first | No. | Gateway/workers may complete in any order. |
| B published before A in `submit_whenBCompletesFirst...` | Yes within the **controlled scenario**. | Test runs B's continuation before completing A. |
| `ArgumentCaptor.getAllValues()` always matches submit order | Should not be assumed. | Reflects Mockito recording order, not automatic business order. |
| Two independent events stay ordered on a multi-worker pool | No, without extra constraints. | No happens-before ordering enforced between tasks. |

## 10. Capturing and Triggering Callbacks With `ArgumentCaptor`

Many legacy libraries accept callbacks instead of returning `CompletableFuture`:

~~~java
interface CallbackStockPort {
    void check(
        String id,
        int quantity,
        BiConsumer<Boolean, Throwable> callback);
}
~~~

When an external library dictates callback timing, coordination can be awkward. Rather than relying on a real network callback, Mockito captures **the callback object passed by the service/adapter**:

~~~java
verify(callbacks).check(
    eq("CALLBACK"),
    eq(2),
    capturedCallback.capture());

assertFalse(result.isDone());
capturedCallback.getValue().accept(true, null);

assertEquals(1, executor.pendingTasks());
executor.runNext();
assertEquals(
    new Decision("CALLBACK", true), result.join());
~~~

Here:

1. `CallbackStockAdapter` creates a future and passes a callback to the mock `CallbackStockPort`.
2. Because the mock method has no real implementation, the callback **has not run yet** when `check(...)` returns.
3. `ArgumentCaptor` grabs the callback so the test decides when to deliver the signal.
4. Success callback `accept(true, null)` completes the gateway future.
5. `ManualExecutor` holds the downstream step until `runNext()`.

This combines **test doubles**, **captors**, and **futures** without spinning up threads to simulate networking.

### Callback Error Case

~~~java
IllegalStateException failure =
    new IllegalStateException("callback rejected");
capturedCallback.getValue().accept(null, failure);

CompletionException actual = assertThrows(
    CompletionException.class, result::join);
assertSame(failure, actual.getCause());
verifyNoInteractions(store, events);
~~~

The sample adapter checks `available == null` when no error was passed, avoiding pushing `null` into a pipeline expecting `Boolean`. Enforcing callback contracts belongs to the **real adapter**, not mock "smarts."

### When Do You Want `doAnswer(...)`?

If you want the mock to fire the callback **immediately when the service calls the dependency**, Mockito supports:

~~~java
doAnswer(invocation -> {
    BiConsumer<Boolean, Throwable> callback =
        invocation.getArgument(2);
    callback.accept(true, null);
    return null;
}).when(callbacks).check(
    eq("CALLBACK"), eq(2), any());
~~~

This condensed snippet assumes `callbacks` and the `BiConsumer` import. It fits when simulating synchronous/immediate callbacks. However, a **captor** is more useful when you want to verify state **before** the callback fires, trigger it after an assertion, or invert callback order across multiple requests.

**Never invoke the callback twice unless explicitly testing how the adapter handles duplicate signals.** Here `CompletableFuture.complete(...)` lets only the first call win, yet that would not make side effects of a second callback harmless if the callback performed other work.

## 11. From `ManualExecutor` to Virtual Time: Testing Retries

For scheduled tasks, an incomplete future alone is not enough when a service uses `ScheduledExecutorService.schedule(...)` or a retry library. Tests need control over **when tasks become due**.

In `RetryOnceService`, when the first check throws `TemporaryStockFailure`, the service schedules a task **5,000 ms of logical time later**:

~~~java
when(retryPort.check("SKU-RETRY"))
    .thenThrow(new TemporaryStockFailure("temporarily offline"))
    .thenReturn(true);

CompletableFuture<Boolean> result =
    retryService.check("SKU-RETRY");
~~~

At this point the first call has occurred and the second is not due yet. The test advances the virtual clock:

~~~java
clock.advanceBy(4_999L);

assertFalse(result.isDone());
verify(retryPort, times(1)).check("SKU-RETRY");

clock.advanceBy(1L);

assertTrue(result.join());
verify(retryPort, times(2)).check("SKU-RETRY");
~~~

What this proves:

- **Before due time:** at 4,999 ms virtual time, only one port call occurred.
- **At due time:** advancing 1 more ms executes the retry task.
- **Outcome:** retry returns `true` and the future completes.
- **No real waiting:** both clock advances are synchronous method calls in the test.

### Explaining the Priority Queue

`VirtualScheduler` stores `TimedTask(dueMillis, order, task)`. When `advanceBy(delta)` runs:

1. Computes `target = nowMillis + delta`.
2. Picks tasks with `dueMillis <= target` in earliest-deadline order.
3. Advances current virtual time to each task's deadline before running it, allowing tasks to schedule follow-up work.
4. Once all due tasks finish, advances current virtual time to `target`.

The `order` tie-breaker ensures two tasks sharing a deadline run in registration order rather than arbitrary priority-queue order.

**Limits of the lesson's fake scheduler:** it does not model complex cancellation, multi-threaded schedulers, clock jumps, extreme `long` overflow, fairness, or long-running task drift. When testing timeouts/retries built on a framework with its own virtual scheduler, use the **framework's official test scheduler** rather than hand-rolling one with different semantics.

### Does Hardcoding "5 Seconds" Make the Test Brittle?

Not necessarily. If the **contract** mandates retrying after 5 seconds, checking the deadline is appropriate. If 5 seconds is merely a configurable default, inject `Duration retryDelay`:

~~~java
RetryOnceService(
    RetryStockPort port,
    DelayedScheduler scheduler,
    Duration retryDelay) {
    // Store retryDelay and pass it to schedule(...).
}
~~~

This is a **refactoring suggestion**, not a constructor in the sample file. In real code, tests verify timing against the configured value instead of locking logic to a constant outside business requirements.

## 12. When Should You Still Use Real Threads and Timeouts?

Sometimes the goal is not just branching logic, but **real executor integration, thread safety, or deadlocks**. In those cases, a fake executor running everything on the JUnit thread **cannot prove**:

- Workers can run concurrently without losing data.
- Which thread executes a real callback.
- Whether `ThreadLocal`, transaction context, or MDC propagates properly.
- Whether an overloaded executor applies the right rejection policy.
- Whether real schedulers, cancellation, and interrupts behave properly.

For those goals, write separate integration/concurrency tests with a real executor:

~~~java
ExecutorService pool = Executors.newFixedThreadPool(2);

try {
    CompletableFuture<Decision> first =
        serviceWithRealExecutor.submit(
            new Command("ORD-A", 1));
    CompletableFuture<Decision> second =
        serviceWithRealExecutor.submit(
            new Command("ORD-B", 1));

    CompletableFuture.allOf(first, second)
        .get(10, TimeUnit.SECONDS);

    assertTrue(first.join().accepted());
    assertTrue(second.join().accepted());
} finally {
    pool.shutdownNow();
    pool.awaitTermination(5, TimeUnit.SECONDS);
}
~~~

This is a **sketch**, assuming a service injected with `pool` and stubbed gateways returning appropriate results; it is not a standalone `@Test` outside the example file. `get(timeout)` here is a **bounded completion wait**, not "sleeping 10 seconds." Once the tasks finish, the test proceeds immediately.

### Timeouts Guard Tests—They Do Not Create Ordering

| API | What it is for | Do not misinterpret as |
| --- | --- | --- |
| `future.get(10, SECONDS)` | Wait for future completion, failing if timeout expires. | Always spending 10 seconds. |
| `CountDownLatch.await(10, SECONDS)` | Wait until workers reach a `countDown` point. | All work **after that point** is finished. |
| `CompletableFuture.allOf(...).get(...)` | Wait for source futures, surfacing source failures. | Any *fire-and-forget* side tasks also finished. |
| `verify(mock, timeout(1000))` | Wait for an interaction to appear within the limit. | Whole pipeline and side effects are durable. |
| `Thread.sleep(1000)` | Pause the test thread for a duration. | Worker definitely finished. |
| `ManualExecutor.runNext()` | Run a queued task known to the test. | Proof that a real thread pool is race-free. |
| `VirtualScheduler.advanceBy(1000)` | Advance logical time and run due tasks. | Accuracy of real OS clocks or schedulers. |

**Principle:** choose synchronization mechanisms matching what you intend to prove. Never adopt an API merely because a test happened to turn green when you added it.

## 13. Comparing the Test Doubles Used in This Lesson

| Component | Test double type | Why chosen |
| --- | --- | --- |
| `StockGateway` | **Mockito mock + stub** returning incomplete future. | Isolates external dependency and gives explicit outcome control. |
| `ReservationStore` | **Mockito mock**, verify save call. | Checks orchestration without touching a database. |
| `ReservationEvents` | **Mockito mock**, occasionally with `InOrder`. | Checks event emission and meaningful ordering. |
| `CallbackStockPort` | **Mockito mock + `ArgumentCaptor`** grabbing callback. | Manually triggers success or failure. |
| `ManualExecutor` | **Fake executor** holding a real queue. | Controls continuation scheduling without real threads. |
| `VirtualScheduler` | **Fake scheduler** holding virtual time. | Tests retries/deadlines without real waiting. |
| `ReservationService` | **Real object**. | Runs production logic under test. |
| Spy if a legacy collaborator has real logic worth keeping | **Mockito spy**, only with specific justification. | Unneeded here; risks invoking unintended real side effects. |

**Do not mock `ReservationService` itself.** If a test stubs `service.submit(...)` and verifies it returns what the test stubbed, it checks only Mockito configuration, not business logic.

### When Is a Fake Better Than a Mock?

If a test checks state changing across **many consecutive operations**, a `Map`-backed fake repository is often clearer than complex `when(...).thenReturn(...)` chains. Still, stateful fakes must be created **fresh per test** and made thread-safe if used across real threads.

### When to Use `ArgumentCaptor` Instead of Matchers?

When the service builds a complex payload/event:

~~~java
ArgumentCaptor<Event> eventCaptor =
    ArgumentCaptor.forClass(Event.class);

verify(publisher).publish(eventCaptor.capture());
Event event = eventCaptor.getValue();
assertEquals("ORD-10", event.orderId());
~~~

This sketch assumes an `Event` and matching publisher method, outside the main example file. In the practice file, `@Captor` captures the callback because a callback has no convenient literal `equals` to compare against. For `events.publish("ORD-2")`, `verify(events).publish("ORD-2")` is shorter and clearer than a captor.

## 14. Pitfalls That Make Async Tests Flaky or Brittle

| Symptom | Common cause | Fix |
| --- | --- | --- |
| `Wanted but not invoked` on CI while passing in IDE | Verified before worker finished. | Await completion per contract or inject controllable executor. |
| Tests containing `Thread.sleep(500)` | Guessed timing without happens-before. | Incomplete futures, latches, or manual executor. |
| Test hangs forever at `join()` | Nobody completed the future, or manual executor never ran the continuation. | Assert state, `complete(...)`, and `runNext()` before `join()`. |
| Test asserts `result.isDone()` and misses error branch | `isDone` includes exceptional/cancelled states. | Call `join` or check `isCompletedExceptionally` and cause. |
| Calling `complete(...)` twice expecting two side effects | Only one completion wins on a `CompletableFuture`. | Check return value of `complete`; verify once. |
| `InOrder` fails intermittently across multiple workers | Test enforces unguaranteed cross-thread order. | Use `InOrder` only when synchronous or strictly contracted. |
| Retry tests use `sleep(5000)` | Slow suite, still exposed to scheduler jitter. | Fake/virtual scheduler and `advanceBy`. |
| Using `verify(timeout(...))` and claiming DB write finished | Only saw call start, not commit. | Wait for workflow future and test real transactions in integration. |
| Callback never fires | Mock callback port has no real implementation. | `ArgumentCaptor` or `doAnswer` to invoke manually. |
| Callback delivers error yet test expects success event | Failed to separate exceptional path. | `completeExceptionally` or `callback.accept(null, error)`; `verifyNoInteractions`. |
| Resetting/re-stubbing mocks while workers still call them | Concurrent mutation of mock state/history. | Stub upfront, await completion, verify afterward. |
| Sharing `ArrayDeque` fake executor across threads | Fake itself races, causing spurious failures. | Keep operations on JUnit thread or use thread-safe queues. |
| One test depends on another test's state | `static` mocks/futures/schedulers or unclean executor. | Per-test fixtures via `@BeforeEach`; clear scope/cleanup. |
| Tests only verify constructor call counts | Locked to implementation, fails to guard outputs. | Assert outcomes and business side effects; verify counts only per contract. |

### Subtle Bug: Completing the Source Without Running the Continuation

~~~java
pending.complete(true);

// WRONG while ManualExecutor still holds the task:
assertEquals(new Decision("ORD-2", true), result.join());
~~~

With `thenApplyAsync(..., manualExecutor)`, `join()` **hangs forever** because the test thread itself is the one supposed to call `executor.runNext()`. That is not a "slow test"; it is a logic deadlock in the test script.

Written properly:

~~~java
pending.complete(true);
assertEquals(1, executor.pendingTasks());
executor.runNext();
assertEquals(new Decision("ORD-2", true), result.join());
~~~

Or use a conditional driver loop for multi-continuation pipelines, with a clear iteration cap so tests never loop infinitely.

### Avoid Overloading Tests With Unnecessary Verifications

When a rule says only **do not emit events on gateway failure**, `verifyNoInteractions(events)` suffices without checking every getter, mapper, or private method. Likewise, when only the final result matters, prefer `assertEquals(...)` on `Decision`.

Avoid adding `verifyNoMoreInteractions(...)` on every mock out of habit if it makes tests fail on contract-preserving refactors. Verify interactions at **important boundaries**.

## 15. From These Unit Tests to Proper Integration Tests

Zero-sleep techniques shine when testing **orchestration logic**. With real dependencies, layer responsibilities clearly:

| What to protect | Appropriate test layer | Synchronization approach |
| --- | --- | --- |
| If out of stock, do not save reservation. | Unit test `ReservationService` with mocked gateway/store. | `pending.complete(false)`, `executor.runNext()`. |
| If in stock, save before emitting event. | Service unit test; outbox integration test if atomicity needed. | Manual executor in unit; real transaction/broker in integration. |
| Callback adapter converts errors to failed futures. | Adapter unit test with captured callback. | `callback.accept(null, error)`. |
| Retry does not run before deadline. | Unit test with virtual scheduler. | `advanceBy(4_999)` then `advanceBy(1)`. |
| Real scheduler actually wakes tasks. | Scheduler integration test. | Future/latch/bounded timeout, never guessed sleep. |
| Repository commits/rolls back properly on publish failure. | Transaction/outbox integration test. | Sync on commit / inspect persistent state. |
| Two workers updating same entity avoid lost updates. | Concurrent integration/domain test with real state. | Barrier/latch to force contention, assert invariants. |
| Real messaging client delivers callbacks and retries per contract. | Adapter integration/contract test. | Test server/container, explicit event sync. |

A unit test running a fake executor on the test thread **will not catch every race bug**. That does not diminish its value: it removes irrelevant nondeterminism so logic branches are verified cleanly. True concurrency properties belong in **another layer with real state and real scheduling**.

## 16. Step-by-Step Practice Workflow

### Step 1 — Identify Which Completion Matters

For an async API, determine whether the returned future signals **request accepted**, gateway called, persisted, or event published. If the service resolves the future **too early** before a *fire-and-forget* side effect, awaiting the future is not enough to verify that side effect.

In `ReservationService.submit(...)`, the continuation runs both `store.save` and `events.publish` before returning `Decision`. Therefore, after `executor.runNext()` and `result.join()`, all interactions on a happy path have executed.

### Step 2 — Extract Nondeterministic Points Into Dependencies

Check whether the service creates `Executors.newFixedThreadPool(...)`, calls `ScheduledExecutorService.schedule(...)`, reads `Instant.now()`, or opens network connections directly. If so, consider injecting `Executor`, `Scheduler`, `Clock`, or suitable port interfaces.

The aim is creating **small, meaningful seams**, not turning the service into a class cluttered with test-only hooks.

### Step 3 — Configure Mocks Before Act

~~~java
CompletableFuture<Boolean> pending =
    new CompletableFuture<>();
when(stock.checkStockAsync("ORD-2", 1))
    .thenReturn(pending);

CompletableFuture<Decision> result =
    service.submit(new Command("ORD-2", 1));
~~~

Never re-stub `stock` while continuations run. When testing two requests, create **two separate futures** and stub each ID independently.

### Step 4 — Assert State Before the Signal

~~~java
assertFalse(result.isDone());
assertEquals(0, executor.pendingTasks());
verifyNoInteractions(store, events);
~~~

This is a critical assertion: the service **must not trigger side effects before learning stock is available**.

### Step 5 — Trigger Completion Intentionally

~~~java
pending.complete(true);
assertEquals(1, executor.pendingTasks());
executor.runNext();
~~~

To test failure branches, swap `complete(true)` for `completeExceptionally(error)`. To test out-of-stock, use `complete(false)`.

### Step 6 — Assert Outcome, Then Verify Contractual Interactions

~~~java
assertEquals(new Decision("ORD-2", true), result.join());

InOrder effects = inOrder(store, events);
effects.verify(store).save("ORD-2", 1);
effects.verify(events).publish("ORD-2");
~~~

Do not add verifications just to lock down call counts of every method. In this happy-path branch, saving before publishing is an explicit constraint of the service, making `InOrder` meaningful.

### Step 7 — Run the Full Class, Then Progress Up Integration Layers

Run every test in the class, not just one method. Then add concurrency/integration tests for properties the manual executor cannot prove. When CI detects a failure, diagnose whether it is a **service-branch bug** or a **synchronization/infrastructure bug** before editing.

## 17. Extended Exercises

1. **Diagnosing sleep:** replace a test using `Thread.sleep(300)` with an incomplete `CompletableFuture`. Explain why the new version is independent of CI speed.
2. **Pre-completion state:** with `ORD-1`, assert the gateway was called while store/events remained uncalled while the future was pending.
3. **Two control gates:** complete the source with `true` without calling `executor.runNext()`. Predict `pendingTasks`, `result.isDone`, and store call count.
4. **Testing false:** modify a test to `pending.complete(false)`, assert `Decision(false)` and `verifyNoInteractions(store, events)`.
5. **Gateway failure:** use `completeExceptionally` and check the `CompletionException` cause. Why is the executor queue empty in this `thenApplyAsync` pipeline?
6. **Store failure:** stub `doThrow(...)` on `store.save`. Verify zero events emitted and failed result.
7. **Publish failure:** stub `events.publish` to throw. What does the unit test **not** prove about database rollback?
8. **Inverted order:** submit A then B, complete B before A, run tasks one by one. When is using `InOrder` to verify ordering justified?
9. **Duplicate completion:** call `complete(true)` then `complete(false)` on the same future; assert the second returns `false` and verify only one save.
10. **Already-completed future:** stub `CompletableFuture.completedFuture(true)`. With `ManualExecutor`, does the continuation run immediately? Why or why not?
11. **Capturing callbacks:** use `@Captor` to grab the callback from `CallbackStockPort`, assert state before firing, then invoke `accept(true, null)`.
12. **Callback error:** invoke `accept(null, error)`; verify the future fails with zero side effects.
13. **Virtual clock:** schedule a retry after 5,000 ms. `advanceBy(4_999)` must not retry yet; 1 more ms must retry.
14. **Attempt limit:** modify `RetryOnceService` to allow up to three attempts. Design scheduler assertions at 1 s, 2 s, and 4 s without sleeping.
15. **Timeout:** extend the service using `CompletableFuture.orTimeout(...)`. Why is a real-time timeout hard to control via `ManualExecutor`? Propose a scheduler/clock abstraction or framework test scheduler.
16. **Cancellation:** add logic to cancel a request before the gateway future finishes. Define clearly whether cancellation prevents side effects and write tests verifying actual behavior.
17. **Executor rejection:** build a fake executor that throws `RejectedExecutionException` on `execute`. Determine how the pipeline fails and whether side effects occur.
18. **Real transactions:** design an integration test where store succeeds and publisher fails. Which invariants require a real DB/broker rather than Mockito?
19. **Thread safety:** use a two-worker executor and a barrier to test concurrent updates to real state; explain why a sequential `ManualExecutor` cannot catch lost-update bugs.
20. **Refactor-resilient tests:** remove an unneeded `verifyNoMoreInteractions`, keeping assertions and verifications strictly on business-meaningful interactions.

### Async Test Review Checklist

- Is the **real business object** exercised, mocking only proper boundary dependencies?
- Does the test control **when async sources complete**?
- Which executor runs continuations, and does the test control it?
- Can the test assert **no side effects** occurred before the source responded?
- Are `join()`/`get()` called only after a reliable completion signal?
- When errors wrap inside `CompletionException`, does the test check **`getCause()`**?
- Are happy paths, rejections, and exceptional paths all tested?
- Is there an actual ordering contract justifying `InOrder`?
- Is `ArgumentCaptor` used to trigger callbacks or inspect payloads rather than needlessly?
- For retries/timeouts, is a **controllable scheduler** used instead of `Thread.sleep`?
- When real workers are used, are timeouts, cancellation, and executor shutdown in place?
- Are mock calls ever misrepresented as durable DB commits or broker deliveries?
- Do mocks/spies/fakes/schedulers stay isolated per `@Test` without leaking across the suite?
- Do test names state condition, action, and outcome without tying to implementation details?
- Do tests guard the contract sufficiently without verifying every internal step?

## 18. Conclusion

Reliable async testing does not require **waiting longer**. By moving `Executor` and `Scheduler` behind replaceable boundaries, stubbing gateways with incomplete `CompletableFuture` instances, capturing callbacks via `ArgumentCaptor`, and stepping continuations explicitly, tests control **event ordering** rather than guessing wall-clock timings.

This technique is especially valuable when practicing Mockito: it cleanly separates **stubbing dependency outcomes**, **driving the real pipeline**, **asserting state**, and **verifying contractual interactions**. It also exposes clear limits: manual executors and virtual schedulers do not replace integration tests for transactions, thread safety, real timers, or real networks.

**Completion criteria:** learners can build a sleep-free JUnit 5/Mockito test driving futures and a manual executor, check pre-/post-completion states, verify success/failure branches, handle callbacks, and test virtual-time retries, while explaining when real executors or infrastructure tests are required.

**Takeaway:** **Arrange incomplete futures → Act on the real service → assert zero side effects → signal completion → step continuations with a controlled executor → assert outcomes and verify just enough.** For retries or timeouts, drive **logical time** instead of sleeping. Fast tests are a nice bonus; the primary goal is **knowing the exact conditions and causes behind every outcome**.
