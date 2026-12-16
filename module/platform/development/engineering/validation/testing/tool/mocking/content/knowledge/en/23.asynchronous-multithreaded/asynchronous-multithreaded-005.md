# Injecting an `Executor` or Scheduler to Control Execution Timing

> **Asynchronous and Multithreaded — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> A Java unit test can use Mockito to stub and `verify` dependencies, yet still be flaky if actual work runs at an unpredictable time: sometimes on a thread pool, sometimes after the test has finished, or after an arbitrary `sleep`. To test asynchronous code reliably, you need to **control when a task is accepted, started, completed, or cancelled**. This lesson shows how to inject an `Executor` and a scheduler abstraction into the SUT, write a manual executor and a virtual-time scheduler to run tasks on demand from the test, and combine JUnit 5, Mockito, `CompletableFuture`, `ArgumentCaptor`, and just-enough verification. It also distinguishes **deterministic orchestration tests** from **real concurrency tests**—two goals that cannot substitute for one another.

## 1. Learning Objectives

After this lesson, you should be able to:

1. Explain why `CompletableFuture.supplyAsync(...)` or `ExecutorService.submit(...)` using a real pool can couple tests to thread scheduling.
2. Inject `Executor` instead of creating thread pools inside business methods; use a **queued-but-not-yet-run** fake to test pre/post-execution boundaries.
3. Handle `CompletableFuture` success, failure, rejected scheduling, and completion timing.
4. Know why calling `Mockito.verify(mock)` immediately after submitting a task can be too early, even when the SUT is correct.
5. Inject a scheduler abstraction for **delayed** tasks and test with `advanceBy(Duration)` without waiting on a real clock.
6. Test cancellation, due-time task ordering, and policies forbidding effects after cancellation.
7. Distinguish a fake executor/scheduler from true parallelism, thread safety, `happens-before`, and thread-local context propagation.
8. Choose the right mock, stub, fake, or integration test to avoid assertions coupled to implementation details.

The examples use **Java 17+**, **JUnit Jupiter**, and **Mockito 5.x**. Tests run with plain JUnit/Mockito; no Spring, third-party schedulers, `Thread.sleep`, or network access are required.

## 2. Sources of Non-Determinism in Asynchronous Code

Suppose an order service creates orders like this:

```java
class OrderService {
    CompletableFuture<Receipt> create(OrderRequest request) {
        return CompletableFuture.supplyAsync(() -> {
            // Look up price, save order, publish event...
            return new Receipt("ORD-1");
        });
    }
}
```

When no executor is passed, `supplyAsync` uses `CompletableFuture`'s default executor per JDK rules. Tests have **no control** over when the work runs.

The following test contains a race:

```java
CompletableFuture<Receipt> result = sut.create(request);

// Work may still be running: verifying too early.
verify(repository).save(any(SavedOrder.class));

assertEquals("ORD-1", result.join().orderId());
```

If the task has not reached `save` when `verify` runs, the test fails. If the scheduler happened to run fast enough, it passes. That is a **flaky test**: the outcome depends on CPU scheduling rather than the business contract.

### Why Does `Thread.sleep` Not Fix the Root Cause?

```java
sut.create(request);
Thread.sleep(100);
verify(repository).save(any(SavedOrder.class));
```

After 100 ms, there is no guarantee the task has finished on every machine. Increasing 100 to 2000 ms slows down the suite and can still fail when CI is overloaded. `sleep` also does not prove the event was processed or the task completed; it merely pauses the current thread for a duration.

Better approaches:

- If you need to **check results once the task finishes**, await `CompletableFuture.join()` or `get(timeout, unit)` before verifying.
- If you need to **precisely control when work runs**, inject `Executor` and use a manual executor.
- If you need to **test delays/cancellation**, inject a scheduler and use virtual time.
- If you need to **test true concurrent execution**, write an integration/concurrency test with explicit synchronization instead of relying on `sleep`.

## 3. How Do `Executor`, `ExecutorService`, and a Scheduler Differ?

| API | Responsibility | Application in tests |
| --- | --- | --- |
| `java.util.concurrent.Executor` | Accepts a `Runnable` via `execute(...)`, decides how to run it. | Smallest seam; can use a direct or manual executor. |
| `ExecutorService` | Adds `submit`, lifecycle, shutdown, and `Future`. | Needed for managed pools, shutdown tests, task completion. |
| `ScheduledExecutorService` | Runs once after a delay or periodically. | Production adapter for reminders, retries, timeouts. |
| `CompletableFuture` | Represents result/exception/completion of async work. | Assert pre-run state, `join`, and cause afterward. |
| `Clock` | Provides current instant to business logic. | `Clock.fixed` tests timestamps/TTLs; **does not trigger schedulers**. |
| `DelayScheduler` abstraction | Schedules a callback after a `Duration` and returns a cancellation handle. | Virtual-time fake is cleaner than mocking all of `ScheduledExecutorService`. |

`Executor` does not require spawning a new thread. For example:

```java
Executor direct = Runnable::run;
```

makes `execute(command)` **run the command immediately on the calling thread**. This is useful for some simple tests, but insufficient when you want to prove work **has not run yet before the scheduler is triggered**.

## 4. Injecting `Executor` into the SUT Constructor

The design should let **the SUT decide what to do**, while the executor decides **when and on which thread to do it**.

```java
final class AsyncOrderService {
    private final Executor executor;
    private final PriceCatalog prices;
    private final OrderRepository repository;

    AsyncOrderService(
            Executor executor,
            PriceCatalog prices,
            OrderRepository repository) {
        this.executor = executor;
        this.prices = prices;
        this.repository = repository;
    }

    CompletableFuture<OrderReceipt> createAsync(OrderRequest request) {
        validate(request);

        return CompletableFuture.supplyAsync(() -> {
            // Still the SUT's real logic.
            BigDecimal price = prices.unitPrice(request.sku());
            BigDecimal total = price.multiply(
                    BigDecimal.valueOf(request.quantity()));

            repository.save(new SavedOrder(
                    request.orderId(), total));

            return new OrderReceipt(
                    request.orderId(), total);
        }, executor);
    }
}
```

The snippet above is an illustrative outline; section 7 contains full type definitions and validation.

An implementation to avoid:

```java
CompletableFuture<OrderReceipt> createAsync(OrderRequest request) {
    ExecutorService pool = Executors.newSingleThreadExecutor();

    // SUT creates its own pool so tests cannot control it.
    return CompletableFuture.supplyAsync(() -> doWork(request), pool);
}
```

Besides making tests non-deterministic, this places **pool management and shutdown** responsibility inside every business call, easily leaking threads if resources are not closed properly.

### Principle of Executor Ownership

If a component **receives an injected executor**, it typically **must not shut down the executor itself**, because the pool may be shared across components or managed by a framework. The composition/application layer that creates the pool owns the shutdown policy. When a test creates a real pool, it must close it properly according to lifecycle to avoid leaking threads.

## 5. Manual Executor: Enqueue Tasks First, Run on Test Command Later

A small fake implementing `Executor` can store `Runnable`s in a queue:

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Objects;
import java.util.concurrent.Executor;

final class ManualExecutor implements Executor {
    private final Deque<Runnable> queue = new ArrayDeque<>();

    @Override
    public void execute(Runnable command) {
        queue.addLast(Objects.requireNonNull(command));
    }

    int pendingCount() {
        return queue.size();
    }

    void runNext() {
        Runnable next = queue.removeFirst();
        next.run();
    }

    void runAll() {
        while (!queue.isEmpty()) {
            runNext();
        }
    }
}
```

This is a **fake executor running on the test thread**:

- Calling `execute(...)` only **enqueues**; it does not run the `Runnable` yet.
- `runNext()` runs exactly one task from the queue.
- `runAll()` drains remaining tasks, including tasks enqueued while another task runs.
- When run manually, logic inside the `Runnable` executes **on the thread calling `runNext()`**. This is intentional for testability, and **does not simulate real parallel execution**.
- `ArrayDeque` here is **not thread-safe**; the fake is intended for controlled single-thread tests. If a test enqueues and drains from multiple threads, synchronization or a different design is required.

### Verifying Pre/Post-Execution Boundaries

```java
ManualExecutor executor = new ManualExecutor();
AsyncOrderService sut = new AsyncOrderService(
        executor, prices, repository);

CompletableFuture<OrderReceipt> future =
        sut.createAsync(validRequest());

assertEquals(1, executor.pendingCount());
assertFalse(future.isDone());

// Before calling runNext(): dependencies have not been used yet.
verifyNoInteractions(prices, repository);

executor.runNext();

// Check results only after running the task.
assertTrue(future.isDone());
OrderReceipt receipt = future.join();
assertEquals("ORD-73", receipt.orderId());
```

This excerpt uses types from the complete example in section 7. Determinism does not come from the CPU being "fast enough"; the test itself decides **when work runs**.

## 6. Three States to Separate: Submitted, Executed, Completed

A common conceptual error is treating the SUT calling `executor.execute(...)` as equivalent to dependencies having received the data.

```mermaid
flowchart TD
    A[Caller invokes SUT] --> B[Synchronous validation]
    B -->|Invalid| X[Immediate exception, nothing enqueued]
    B -->|Valid| C[Submit Runnable to Executor]
    C -->|Rejected| Y[RejectedExecutionException per API]
    C -->|Accepted| D[Task sits in queue]
    D --> E[Test actively calls runNext]
    E --> F[SUT business logic runs]
    F -->|Success| G[Future completes with result]
    F -->|Exception| H[Future completes exceptionally]
    G --> I[Assert and verify]
    H --> I
```

Define the **contract at each moment**:

| Moment | Appropriate assertion | What not to extrapolate |
| --- | --- | --- |
| Right after submit with manual executor | `future.isDone() == false`, queue holds task, dependencies uncalled. | Do not conclude how long the task takes in production. |
| After `runNext()` succeeds | `future.join()` returns result, data saved/events emitted properly. | Do not conclude code is thread-safe under parallel load. |
| After task throws an error | Future completes exceptionally; no success effects after failure point. | Do not assume the exception is thrown synchronously from `createAsync`. |
| Executor rejects immediately on submit | Submit call can throw `RejectedExecutionException` synchronously. | Do not confuse rejection with exceptions occurring **inside** the task. |

`CompletableFuture` separates the **work registration phase** from the **work completion phase**. This is the core of deterministic test design.

## 7. Complete Example: Java 17 + JUnit 5 + Mockito + `ManualExecutor`

An order creation service needs to:

1. Validate `orderId`, `sku`, and `quantity` before submitting.
2. Fetch price from `PriceCatalog`.
3. Compute total and create `SavedOrder`.
4. Persist via `OrderRepository`.
5. Publish `OrderCreated` **only after saving succeeds**.
6. Return `CompletableFuture<OrderReceipt>` to the caller.
7. If the repository fails, complete the future exceptionally and **do not emit the success event**.

Below is **one self-contained test class**, needing no real thread pool. Mockito mocks the dependency ports, `ManualExecutor` is a queued fake, and the SUT is the real object:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class AsyncOrderServiceTest {

    record OrderRequest(
            String orderId, String sku, int quantity) { }

    record SavedOrder(String orderId, BigDecimal total) { }

    record OrderCreated(String orderId, BigDecimal total) { }

    record OrderReceipt(String orderId, BigDecimal total) { }

    interface PriceCatalog {
        BigDecimal unitPrice(String sku);
    }

    interface OrderRepository {
        void save(SavedOrder order);
    }

    interface EventPublisher {
        void publish(OrderCreated event);
    }

    static final class ManualExecutor implements Executor {
        private final Deque<Runnable> queue = new ArrayDeque<>();

        @Override
        public void execute(Runnable command) {
            queue.addLast(Objects.requireNonNull(command));
        }

        int pendingCount() {
            return queue.size();
        }

        void runNext() {
            queue.removeFirst().run();
        }

        void runAll() {
            while (!queue.isEmpty()) {
                runNext();
            }
        }
    }

    static final class AsyncOrderService {
        private final Executor executor;
        private final PriceCatalog catalog;
        private final OrderRepository repository;
        private final EventPublisher publisher;

        AsyncOrderService(
                Executor executor,
                PriceCatalog catalog,
                OrderRepository repository,
                EventPublisher publisher) {
            this.executor = executor;
            this.catalog = catalog;
            this.repository = repository;
            this.publisher = publisher;
        }

        CompletableFuture<OrderReceipt> createAsync(
                OrderRequest request) {
            // Validation runs IMMEDIATELY on the calling thread.
            if (request == null
                    || request.orderId() == null
                    || request.orderId().isBlank()
                    || request.sku() == null
                    || request.sku().isBlank()
                    || request.quantity() <= 0) {
                throw new IllegalArgumentException(
                        "invalid order request");
            }

            // Only now schedule the business logic.
            return CompletableFuture.supplyAsync(() -> {
                BigDecimal price =
                        catalog.unitPrice(request.sku());

                if (price == null || price.signum() < 0) {
                    throw new IllegalStateException(
                            "invalid catalog price");
                }

                BigDecimal total = price.multiply(
                                BigDecimal.valueOf(
                                        request.quantity()))
                        .setScale(2, RoundingMode.HALF_UP);

                SavedOrder saved = new SavedOrder(
                        request.orderId(), total);

                repository.save(saved);
                publisher.publish(new OrderCreated(
                        request.orderId(), total));

                return new OrderReceipt(
                        request.orderId(), total);
            }, executor);
        }
    }

    @Mock PriceCatalog catalog;
    @Mock OrderRepository repository;
    @Mock EventPublisher publisher;

    @Captor ArgumentCaptor<SavedOrder> savedCaptor;

    private ManualExecutor executor;
    private AsyncOrderService sut;

    @BeforeEach
    void setUp() {
        executor = new ManualExecutor();
        sut = new AsyncOrderService(
                executor, catalog, repository, publisher);
    }

    static OrderRequest validRequest() {
        return new OrderRequest("ORD-73", "BOOK", 2);
    }

    @Test
    void task_chua_chay_thi_future_chua_hoan_tat() {
        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        CompletableFuture<OrderReceipt> future =
                sut.createAsync(validRequest());

        // Assert state BEFORE running the task.
        assertFalse(future.isDone());
        assertEquals(1, executor.pendingCount());
        verifyNoInteractions(catalog, repository, publisher);

        executor.runNext();

        // Assert state AFTER running the task.
        assertTrue(future.isDone());
        OrderReceipt actual = future.join();

        assertAll("order receipt",
                () -> assertEquals("ORD-73", actual.orderId()),
                () -> assertEquals(
                        new BigDecimal("250.00"), actual.total())
        );

        verify(repository).save(savedCaptor.capture());
        assertEquals(
                new SavedOrder(
                        "ORD-73", new BigDecimal("250.00")),
                savedCaptor.getValue());

        verify(publisher).publish(
                new OrderCreated(
                        "ORD-73", new BigDecimal("250.00")));
    }

    @Test
    void validation_loi_thi_khong_duoc_submit_task() {
        OrderRequest invalid =
                new OrderRequest("ORD-73", "BOOK", 0);

        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> sut.createAsync(invalid));

        assertEquals("invalid order request",
                error.getMessage());

        assertEquals(0, executor.pendingCount());
        verifyNoInteractions(catalog, repository, publisher);
    }

    @Test
    void loi_luu_du_lieu_hoan_tat_future_ngoai_le() {
        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        IllegalStateException storageError =
                new IllegalStateException("storage unavailable");

        doThrow(storageError).when(repository)
                .save(any(SavedOrder.class));

        CompletableFuture<OrderReceipt> future =
                sut.createAsync(validRequest());

        // Not run yet: no exception from inside the task yet.
        assertFalse(future.isDone());
        verifyNoInteractions(catalog, repository, publisher);

        executor.runNext();

        assertTrue(future.isCompletedExceptionally());

        CompletionException wrapped = assertThrows(
                CompletionException.class, future::join);

        assertSame(storageError, wrapped.getCause());
        verify(repository).save(new SavedOrder(
                "ORD-73", new BigDecimal("250.00")));

        // After a save failure, the success event must not be published.
        verifyNoInteractions(publisher);
    }

    @Test
    void hai_task_chi_chay_khi_duoc_drain() {
        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));
        when(catalog.unitPrice("PEN"))
                .thenReturn(new BigDecimal("5.00"));

        CompletableFuture<OrderReceipt> first =
                sut.createAsync(
                        new OrderRequest("ORD-73", "BOOK", 2));

        CompletableFuture<OrderReceipt> second =
                sut.createAsync(
                        new OrderRequest("ORD-74", "PEN", 3));

        assertEquals(2, executor.pendingCount());
        assertFalse(first.isDone());
        assertFalse(second.isDone());

        // ManualExecutor here runs FIFO.
        executor.runNext();

        assertAll("after first task",
                () -> assertTrue(first.isDone()),
                () -> assertFalse(second.isDone()),
                () -> assertEquals(
                        new BigDecimal("250.00"),
                        first.join().total())
        );

        verify(repository).save(new SavedOrder(
                "ORD-73", new BigDecimal("250.00")));

        executor.runAll();

        assertEquals(0, executor.pendingCount());
        assertTrue(second.isDone());
        assertEquals(
                new BigDecimal("15.00"),
                second.join().total());

        verify(repository).save(new SavedOrder(
                "ORD-74", new BigDecimal("15.00")));

        verify(publisher, times(2))
                .publish(any(OrderCreated.class));
    }

    @Test
    void executor_tu_choi_task_truoc_khi_nghiep_vu_chay() {
        Executor rejecting = command -> {
            throw new RejectedExecutionException("queue full");
        };

        AsyncOrderService rejectingService =
                new AsyncOrderService(
                        rejecting, catalog, repository, publisher);

        // supplyAsync delegates to executor.execute;
        // rejection at submit time can throw synchronously.
        RejectedExecutionException error = assertThrows(
                RejectedExecutionException.class,
                () -> rejectingService.createAsync(validRequest()));

        assertEquals("queue full", error.getMessage());
        verifyNoInteractions(catalog, repository, publisher);
    }

    @Test
    void gia_catalog_khong_hop_le_khong_duoc_luu() {
        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("-1.00"));

        CompletableFuture<OrderReceipt> future =
                sut.createAsync(validRequest());

        executor.runNext();

        CompletionException error = assertThrows(
                CompletionException.class, future::join);

        assertInstanceOf(
                IllegalStateException.class, error.getCause());

        assertEquals("invalid catalog price",
                error.getCause().getMessage());

        verifyNoInteractions(repository, publisher);
    }
}
```

### Reading the Test Results

| Test | Controlled aspect | Proven contract |
| --- | --- | --- |
| `task_chua_chay_thi_future_chua_hoan_tat` | ManualExecutor queue. | No mock I/O before `runNext`; price and event exact afterward. |
| `validation_loi_thi_khong_duoc_submit_task` | No enqueue when validation fails. | Error thrown synchronously, dependencies untouched. |
| `loi_luu_du_lieu_hoan_tat_future_ngoai_le` | Run task with throwing repository. | Future fails and success event is not published. |
| `hai_task_chi_chay_khi_duoc_drain` | Two tasks in FIFO queue. | Second task is still incomplete after running only the first. |
| `executor_tu_choi_task_truoc_khi_nghiep_vu_chay` | Executor actively rejects. | No business logic runs if scheduling fails immediately. |
| `gia_catalog_khong_hop_le_khong_duoc_luu` | Invalid data returned inside task. | Future fails, nothing saved and nothing published. |

### Several Important Details

**First: stubbing resides inside each test.** Validation/rejection tests do not stub `catalog` because `catalog` is never used. This keeps tests compatible with strict stubbing: avoiding `UnnecessaryStubbingException` from unused setup.

**Second: do not mock `Executor` just to `verify(executor).execute(any())`.** A mock `Executor` by default **does not run the `Runnable`**; the future may never complete. `ManualExecutor` lets you observe both submission and the outcome once executed.

**Third: `CompletableFuture` has two failure paths.** Validation errors before `supplyAsync` are thrown **synchronously**. Errors inside the supplier after the task runs typically make the future **complete exceptionally**, and `join()` throws `CompletionException` wrapping the cause. An executor rejecting at `execute(...)` can throw `RejectedExecutionException` right upon submit.

**Fourth: simulation does not prove parallelism.** The fake runs sequentially on the test thread. This is an intentional choice for testing orchestration logic, but it cannot catch data races that only appear when multiple tasks genuinely run concurrently.

## 8. `CompletableFuture.join()`, `get()`, and Inspecting Errors

Two common ways to wait:

```java
OrderReceipt receipt = future.join();
```

and:

```java
OrderReceipt receipt = future.get(
        2, TimeUnit.SECONDS);
```

Differences in API contracts:

| API | Success | Task error | Time limit |
| --- | --- | --- | --- |
| `join()` | Returns value. | Usually throws `CompletionException` with original cause. | Takes no direct timeout. |
| `get()` | Returns value. | Throws `ExecutionException` wrapping cause; also declares `InterruptedException`. | `get(timeout, unit)` overload throws `TimeoutException`. |
| `isDone()` | Returns completion status boolean. | `true` even on exceptional completion/cancellation. | Does not wait. |
| `isCompletedExceptionally()` | Indicates whether the future completed with an exception or was cancelled. | Does not expose the cause. | Does not wait. |

In tests with a **manual executor**, after `runNext()` the task has already executed synchronously to completion, so `future.join()` **needs no timeout to wait on threads**. With a real executor, if you have no hard control guaranteeing completion, `get(timeout, unit)` lets the test fail in bounded time rather than hanging indefinitely.

### Pattern for Asserting Task Exceptions

```java
CompletableFuture<OrderReceipt> failed = sut.createAsync(request);
manualExecutor.runNext();

CompletionException wrapped = assertThrows(
        CompletionException.class, failed::join);

assertInstanceOf(
        IllegalStateException.class, wrapped.getCause());
```

Do not write:

```java
// Wrong if the error occurs INSIDE the supplier:
// assertThrows(IllegalStateException.class,
//         () -> sut.createAsync(request));
```

Calling `createAsync` can return a future normally at scheduling time, while the actual error arises when the task executes later. Always distinguish **future creation time** from **task execution time**.

## 9. Direct Executor: Simple, Yet Masks Asynchronous Boundaries

Another option:

```java
Executor direct = Runnable::run;

AsyncOrderService sut = new AsyncOrderService(
        direct, catalog, repository, publisher);
```

With a direct executor, `CompletableFuture.supplyAsync(..., direct)` can execute the supplier **right inside the `createAsync` call**. When `createAsync` returns, the future is usually already done; checking:

```java
assertFalse(future.isDone());
```

no longer holds.

**A direct executor is appropriate** if the goal is solely to test calculations and business logic along a deterministic synchronous path. **`ManualExecutor` is more appropriate** if you want to verify "not run yet until the test triggers it."

Do not call a direct executor "simulating another thread." It creates no real concurrency. If a bug depends on `ThreadLocal`, lost context, or race conditions, a direct executor can **hide the bug**.

## 10. Scheduler: When Work Must Run After a `Duration`

`Executor` governs **when to start a submitted task**; a scheduler also handles **due times**. Business examples:

- After 10 minutes, send a payment reminder email.
- After 30 seconds, retry an unanswered request.
- When the payment deadline arrives, mark the order overdue.
- If the user cancels the reminder before due time, **do not send it**.
- If two tasks have different due times, verify which runs first when due.

If code directly writes:

```java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

scheduler.schedule(
        () -> notifier.sendReminder(orderId),
        10, TimeUnit.MINUTES);
```

then unit tests cannot wait 10 real minutes to verify. A simple mock scheduler that never runs callbacks also fails to prove the reminder logic works.

### Extracting a Small Interface Tailored to Application Needs

```java
interface Cancellation {
    boolean cancel();
}

interface DelayScheduler {
    Cancellation schedule(Runnable task, Duration delay);
}
```

Instead of coupling the SUT to all of `ScheduledExecutorService` with its many methods, this interface expresses only **the two required behaviors**:

- Schedule a task to run after a delay.
- Cancel a pending task before it executes.

The production adapter can use `ScheduledExecutorService.schedule(...)` and return a `Cancellation` wrapping `ScheduledFuture.cancel(false)`. Tests can use a **virtual-time fake** to call `advanceBy(...)` without waiting in real time.

## 11. Virtual-Time Fake Scheduler: `advanceBy(Duration)`

A fake scheduler for this lesson should:

1. Store the task and its **due time** (measured in virtual time).
2. Not run the task immediately when `schedule` is called.
3. Run tasks only when the test calls `advanceBy(...)` past their due times.
4. Skip tasks that were cancelled.
5. If multiple tasks share a due time, use a deterministic registration sequence in the fake.
6. Create no threads and never call `Thread.sleep`.

Java example:

```java
import java.time.Duration;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

final class ManualDelayScheduler implements DelayScheduler {
    private Duration now = Duration.ZERO;
    private long nextSequence;
    private final List<Job> jobs = new ArrayList<>();

    private static final class Job implements Cancellation {
        final Duration due;
        final long sequence;
        final Runnable task;
        boolean cancelled;
        boolean executed;

        Job(Duration due, long sequence, Runnable task) {
            this.due = due;
            this.sequence = sequence;
            this.task = task;
        }

        @Override
        public boolean cancel() {
            if (executed || cancelled) {
                return false;
            }
            cancelled = true;
            return true;
        }
    }

    @Override
    public Cancellation schedule(Runnable task, Duration delay) {
        Objects.requireNonNull(task);
        Objects.requireNonNull(delay);

        if (delay.isNegative()) {
            throw new IllegalArgumentException("negative delay");
        }

        Job job = new Job(
                now.plus(delay), nextSequence++, task);
        jobs.add(job);
        return job;
    }

    void advanceBy(Duration step) {
        if (step.isNegative()) {
            throw new IllegalArgumentException("negative step");
        }

        Duration target = now.plus(step);

        while (true) {
            Job next = jobs.stream()
                    .filter(job -> !job.cancelled
                            && !job.executed
                            && job.due.compareTo(target) <= 0)
                    .min(Comparator
                            .comparing((Job job) -> job.due)
                            .thenComparingLong(job -> job.sequence))
                    .orElse(null);

            if (next == null) {
                break;
            }

            now = next.due;
            next.executed = true;
            next.task.run();
        }

        now = target;
    }
}
```

**Intentional limitations:** this fake simulates one-shot scheduling and cancellation in **single-thread** tests. It does not simulate multi-worker executors, periodic `scheduleAtFixedRate` schedules, changing real clocks, blocking tasks, interrupts, or thread safety. If a callback throws an exception, `advanceBy` throws that exception and will not necessarily advance time to `target`; that scenario needs an explicit policy if extending the fake.

### An Example Timeline

```text
Virtual time t = 0
  schedule(reminder, delay=10 minutes)
  pending = 1; no call to sendReminder yet

advanceBy(9 minutes)
  t = 9 minutes; not sent yet

advanceBy(1 minute)
  t = 10 minutes; callback runs once

cancel() after callback ran
  returns false per the fake's Cancellation contract
```

Tests following this timeline run **almost instantaneously**, because zero real-world minutes elapse.

## 12. Complete Example: JUnit 5 + Mockito + Virtual Scheduler + Cancellation

This is an **independent self-contained test file**, separate from the executor example in section 7. The SUT `ReminderService` decides **what to send and after how long**; fake `ManualDelayScheduler` decides **when callbacks run**; Mockito mocks the notification port for verification.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.time.Duration;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReminderServiceTest {

    interface Cancellation {
        boolean cancel();
    }

    interface DelayScheduler {
        Cancellation schedule(Runnable task, Duration delay);
    }

    interface ReminderPort {
        void sendReminder(String orderId);
    }

    static final class ReminderService {
        private final DelayScheduler scheduler;
        private final ReminderPort reminders;

        ReminderService(
                DelayScheduler scheduler, ReminderPort reminders) {
            this.scheduler = scheduler;
            this.reminders = reminders;
        }

        Cancellation remindAfter(
                String orderId, Duration delay) {
            if (orderId == null || orderId.isBlank()
                    || delay == null || delay.isNegative()) {
                throw new IllegalArgumentException(
                        "invalid reminder");
            }

            return scheduler.schedule(
                    () -> reminders.sendReminder(orderId), delay);
        }
    }

    static final class ManualDelayScheduler
            implements DelayScheduler {

        private Duration now = Duration.ZERO;
        private long sequence;
        private final List<Job> jobs = new ArrayList<>();

        private static final class Job implements Cancellation {
            final Duration due;
            final long sequence;
            final Runnable task;
            boolean cancelled;
            boolean executed;

            Job(Duration due, long sequence, Runnable task) {
                this.due = due;
                this.sequence = sequence;
                this.task = task;
            }

            @Override
            public boolean cancel() {
                if (cancelled || executed) {
                    return false;
                }
                cancelled = true;
                return true;
            }
        }

        @Override
        public Cancellation schedule(
                Runnable task, Duration delay) {
            Objects.requireNonNull(task);
            Objects.requireNonNull(delay);

            if (delay.isNegative()) {
                throw new IllegalArgumentException("negative delay");
            }

            Job job = new Job(
                    now.plus(delay), sequence++, task);
            jobs.add(job);
            return job;
        }

        int pendingCount() {
            return (int) jobs.stream()
                    .filter(job -> !job.cancelled && !job.executed)
                    .count();
        }

        void advanceBy(Duration step) {
            if (step.isNegative()) {
                throw new IllegalArgumentException("negative step");
            }

            Duration target = now.plus(step);

            while (true) {
                Job due = jobs.stream()
                        .filter(job -> !job.cancelled
                                && !job.executed
                                && job.due.compareTo(target) <= 0)
                        .min(Comparator
                                .comparing((Job job) -> job.due)
                                .thenComparingLong(job -> job.sequence))
                        .orElse(null);

                if (due == null) {
                    break;
                }

                now = due.due;
                due.executed = true;
                due.task.run();
            }

            now = target;
        }
    }

    @Mock ReminderPort reminders;

    @Test
    void chi_gui_sau_khi_da_den_han() {
        ManualDelayScheduler scheduler =
                new ManualDelayScheduler();

        ReminderService sut =
                new ReminderService(scheduler, reminders);

        Cancellation ticket = sut.remindAfter(
                "ORD-73", Duration.ofMinutes(10));

        assertEquals(1, scheduler.pendingCount());
        verifyNoInteractions(reminders);

        scheduler.advanceBy(Duration.ofMinutes(9));

        // Not 10 virtual minutes yet: still no email.
        verifyNoInteractions(reminders);

        scheduler.advanceBy(Duration.ofMinutes(1));

        verify(reminders).sendReminder("ORD-73");
        assertEquals(0, scheduler.pendingCount());

        // Cannot cancel a task that has already run.
        assertFalse(ticket.cancel());
    }

    @Test
    void huy_truoc_han_khong_duoc_gui() {
        ManualDelayScheduler scheduler =
                new ManualDelayScheduler();

        ReminderService sut =
                new ReminderService(scheduler, reminders);

        Cancellation ticket = sut.remindAfter(
                "ORD-74", Duration.ofMinutes(10));

        assertTrue(ticket.cancel());
        assertFalse(ticket.cancel());

        scheduler.advanceBy(Duration.ofHours(1));

        verifyNoInteractions(reminders);
        assertEquals(0, scheduler.pendingCount());
    }

    @Test
    void task_den_han_som_phai_chay_truoc() {
        ManualDelayScheduler scheduler =
                new ManualDelayScheduler();

        ReminderService sut =
                new ReminderService(scheduler, reminders);

        sut.remindAfter("LATE", Duration.ofMinutes(10));
        sut.remindAfter("EARLY", Duration.ofMinutes(2));

        scheduler.advanceBy(Duration.ofMinutes(2));

        verify(reminders).sendReminder("EARLY");
        verify(reminders, never()).sendReminder("LATE");

        scheduler.advanceBy(Duration.ofMinutes(8));

        var order = inOrder(reminders);
        order.verify(reminders).sendReminder("EARLY");
        order.verify(reminders).sendReminder("LATE");
    }

    @Test
    void dau_vao_sai_khong_duoc_lap_lich() {
        ManualDelayScheduler scheduler =
                new ManualDelayScheduler();

        ReminderService sut =
                new ReminderService(scheduler, reminders);

        IllegalArgumentException error = assertThrowsExactly(
                IllegalArgumentException.class,
                () -> sut.remindAfter(
                        "", Duration.ofMinutes(10)));

        assertEquals("invalid reminder", error.getMessage());
        assertEquals(0, scheduler.pendingCount());
        verifyNoInteractions(reminders);
    }
}
```

### Meaning of Each Assertion

- **Before due time:** `verifyNoInteractions(reminders)` proves no reminder call happened yet.
- **At due time:** the fake executes the callback and `verify(reminders).sendReminder(...)` observes the expected effect.
- **Cancelled:** advancing an entire virtual hour still emits no notification.
- **Two different due times:** the 2-minute task runs before the 10-minute task; `InOrder` here checks the fake's explicit due-time policy.
- **Invalid input:** the service fails before calling the scheduler, leaving the queue empty.

Although you can use `ArgumentCaptor<Runnable>` on a mock scheduler to capture the callback and call `run()`, the fake above is a better fit when testing **due times, ordering, and cancellation**. Captors for simple callbacks are still useful, but they do not provide virtual time or cancellation state by themselves.

## 13. Mocking a Scheduler with `ArgumentCaptor<Runnable>`: When Is It Enough?

If the requirement is simply "did the service register a task with the right callback" without complex due times, a mock scheduler can be shorter than a fake.

Example of a simple abstraction:

```java
interface TaskSubmitter {
    void submit(Runnable task);
}

class BackgroundNotifier {
    private final TaskSubmitter submitter;
    private final ReminderPort reminders;

    BackgroundNotifier(
            TaskSubmitter submitter, ReminderPort reminders) {
        this.submitter = submitter;
        this.reminders = reminders;
    }

    void enqueueReminder(String orderId) {
        submitter.submit(
                () -> reminders.sendReminder(orderId));
    }
}
```

In the test:

```java
TaskSubmitter submitter = mock(TaskSubmitter.class);
ReminderPort reminders = mock(ReminderPort.class);

BackgroundNotifier sut =
        new BackgroundNotifier(submitter, reminders);

sut.enqueueReminder("ORD-73");

ArgumentCaptor<Runnable> task =
        ArgumentCaptor.forClass(Runnable.class);

// Verify submitted, while callback hasn't run yet.
verify(submitter).submit(task.capture());
verifyNoInteractions(reminders);

// Test actively triggers the callback.
task.getValue().run();

verify(reminders).sendReminder("ORD-73");
```

This technique is valuable when:

1. The SUT only schedules a single simple callback.
2. There is no need to simulate time, cancellation, or a multi-task queue.
3. The test wants to verify **submitting** and **executing the callback** are two separate phases.

However, if `submitter` handles multiple callbacks or requeuing, a queued fake is easier to read than chains of captors and manual `run()` calls. And remember that **capturing a callback does not mean the task ran**: only after `task.getValue().run()` should you verify the effects of the callback body.

## 14. `Clock.fixed` Does Not Automatically Make a Task Run

There is a trap when both time and scheduling are involved:

```java
Clock clock = Clock.fixed(
        Instant.parse("2026-03-18T10:00:00Z"),
        ZoneOffset.UTC);
```

This clock provides a **fixed instant**, yet it does not drive a real `ScheduledExecutorService`. If the scheduler uses its own internal timer/clock, changing the `Clock` injected into the SUT **does not automatically cause `schedule(..., 10, MINUTES)` to fire immediately**.

Distinguish clearly:

- **Reading current time:** `Clock` / `Instant.now(clock)`.
- **Scheduling a callback after a delay:** `DelayScheduler` or `ScheduledExecutorService`.
- **Controlling virtual time in tests:** a fake scheduler with `advanceBy(...)`.
- **Testing timeouts managed by a library/`CompletableFuture`:** inspect that API's own timing mechanism.

### When `Clock` and a Virtual Scheduler Need to Stay in Sync

A system with a rule "send email exactly when `dueAt` computed from `Instant.now(clock)` arrives" may need **one shared virtual time source**. If the test advances scheduler time while `Clock.fixed` stands still, code reading the clock inside the callback might see that time is "not due yet."

There are two approaches:

1. Use a fake `MutableClock` controlled jointly by the test and scheduler.
2. Design a `TimeSource + Scheduler` abstraction sharing a single virtual clock to keep them synchronized.

Do not carelessly pair a `Clock.fixed` with a real scheduler and assume it is complete virtual time.

## 15. `thenApply` and `thenApplyAsync` Are Not the Same

When a `CompletableFuture` chain has multiple stages, where each runs depends on the API you pick:

```java
CompletableFuture<String> first =
        CompletableFuture.supplyAsync(
                () -> "BOOK", executor);

CompletableFuture<String> transformed =
        first.thenApply(String::toLowerCase);
```

`thenApply(...)` does not ask for a new executor. Depending on completion state, the action can run on the thread completing the previous stage or the thread registering the callback if the future is already complete. Do not write tests assuming every `thenApply` enqueues a separate task.

With `thenApplyAsync(...)`:

```java
CompletableFuture<String> transformed =
        first.thenApplyAsync(
                String::toLowerCase, executor);
```

you have **explicitly specified the executor for the next stage**. `ManualExecutor` can receive an additional task:

```text
Start:        1 supplyAsync task
runNext():    supplyAsync completes, thenApplyAsync is enqueued
runNext():    thenApplyAsync completes
```

This is why you should not hardcode `pendingCount() == 1` for **an entire** chain if a valid implementation may enqueue additional stages. Assert business state, and assert task counts only when that count is part of the contract under test.

### Do Not Assume Every Continuation Uses the Injected Executor

If code calls `thenApplyAsync(fn)` **without passing an executor**, that stage may use the default executor, escaping your manual queue. To control the whole pipeline, inspect **every `*Async(...)` call site** and pass the appropriate executor wherever the contract requires it.

## 16. Timeouts, Retries, and `CompletableFuture.orTimeout`

A commonly misunderstood case:

```java
CompletableFuture<Result> result =
        callExternalService().orTimeout(
                5, TimeUnit.SECONDS);
```

`orTimeout` uses `CompletableFuture`/JDK's internal timer mechanism. Injecting a `Clock.fixed` into the service **does not mean** you control `orTimeout`'s clock. Similarly, `CompletableFuture.delayedExecutor(...)` has its own scheduling logic; if code uses that API directly, a plain `ManualExecutor` generally cannot control the deadline.

If a system needs to test **timeouts or retries after a duration** without waiting in real time, extract the timeout/scheduler cleanly into a seam:

```java
interface RetryScheduler {
    Cancellation retryAfter(
            Runnable operation, Duration delay);
}
```

The SUT decides **when and whether to retry**; the scheduler determines **when the retry callback runs**. A virtual-time fake can verify:

- Before 5 seconds, no retry happens.
- At 5 seconds, the first retry runs.
- On success, no further retries are scheduled.
- Once cancelled, callbacks do not run.
- Once max attempts are reached, stop and return a meaningful error.

**Do not use `verify(timeout(500))` as the default way to test a 5-second wait policy.** Mockito's `timeout(...)` waits in real time; it does not alter the scheduler and remains subject to CPU scheduling.

## 17. Deterministic Orchestration Tests vs. Real Multithreaded Tests

`ManualExecutor` and `ManualDelayScheduler` provide determinism by **not running in parallel**. That is great for business logic, but comes with limitations.

| Concern | Manual executor/scheduler | Real-thread tests |
| --- | --- | --- |
| Correct logic under controlled order | Very well suited. | Possible, though harder to reproduce. |
| No side effects before task is triggered | Easy to assert accurately. | Depends on when the task actually gets scheduled. |
| Virtual-time delays/cancellations | Fake scheduler is the right fit. | May require real time, easily slow/flaky. |
| Data races between two workers | **Cannot detect.** | Detectable with proper stress/concurrency tests. |
| Deadlocks from real locks or blocking | Usually undetected. | Requires tests with real workers and guard timeouts. |
| Thread-local transaction/security/MDC context | Can be masked by running on the test thread. | Needs integration tests with real thread/transaction context. |
| Load, backpressure, pool queue capacity | Simple fakes do not simulate these. | Needs tests with real pool/queue configuration. |
| Correctness of `ScheduledExecutorService` adapter | Does not test the adapter itself. | Test adapter/integration separately if important. |

### `happens-before` and Observing State

When real code runs concurrently across threads, one thread updating a variable and another reading it **requires Java Memory Model visibility rules**. Using an unsynchronized plain boolean to "wait for a task to finish" is dangerous.

`CompletableFuture`/`Future` provide completion mechanisms for callers to await; primitives such as `CountDownLatch`, `BlockingQueue`, `Semaphore`, or proper synchronization establish reason-able ordering and visibility.

**Mockito verification does not automatically substitute for multithreaded synchronization.** If you verify before a `Future` completes, you still have a race. Never reset or re-stub a mock concurrently while a task on another thread is invoking that mock.

## 18. When a Real Executor Must Be Tested: Bounded Waits

A small example with a real executor:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

@Test
void test_thread_pool_real() throws Exception {
    ExecutorService executor =
            Executors.newSingleThreadExecutor();

    try {
        Future<Integer> result =
                executor.submit(() -> 2 + 3);

        // Bound the wait time to avoid hanging the test forever.
        assertEquals(5, result.get(2, TimeUnit.SECONDS));
    } finally {
        executor.shutdownNow();
    }
}
```

This snippet is only a **thread-pool integration illustration**, not an orchestration test for section 7's example. Using `get(timeout)` ensures bounded failure. `shutdownNow()` attempts to interrupt tasks, yet **does not guarantee immediately stopping tasks** that ignore interrupts; for important resources, apply an appropriate `awaitTermination` policy.

### If You Need Two Threads to Actually Overlap

Use synchronization gates such as `CountDownLatch` to stage the scenario instead of `Thread.sleep(...)`:

```java
CountDownLatch started = new CountDownLatch(1);
CountDownLatch release = new CountDownLatch(1);

Future<?> task = pool.submit(() -> {
    started.countDown();

    if (!release.await(2, TimeUnit.SECONDS)) {
        throw new IllegalStateException("not released");
    }
    return null;
});

assertTrue(started.await(2, TimeUnit.SECONDS));

// By here we know the task has reached the wait point.
release.countDown();
task.get(2, TimeUnit.SECONDS);
```

The example assumes `pool` is an already-created `ExecutorService` that will be shut down, the test declares `throws Exception` or handles checked exceptions, and `CountDownLatch` and `TimeUnit` are imported. In real usage, put `release.countDown()` in `finally` so the task is not deadlocked if an assertion fails mid-test. `CountDownLatch` tells the test **the starting milestone**, rather than guessing with a sleep duration.

## 19. Cancellation: Cancelling a Schedule, Cancelling a Future, and Interrupts Are Three Different Things

Three concepts easily confused:

1. **Cancelling an unrun task in a fake scheduler:** `Cancellation.cancel()` can guarantee the callback is not invoked because the fake checks the flag.
2. **`CompletableFuture.cancel(...)`:** marks the future as completed via cancellation; **you cannot assume running work is interrupted or side effects stopped**.
3. **`Future.cancel(true)`** on a task in `ExecutorService`: requests cancellation and may attempt to interrupt the worker; the code must cooperate with interruption and may already have produced some effects.

Therefore, a test like:

```java
future.cancel(true);
verifyNoInteractions(payment);
```

is not general proof that a payment running on a worker will **never be invoked**. Payment might already have been sent before cancellation occurred, or the task may not have checked the cancellation signal.

If business policy requires **not processing a cancelled task**, the SUT needs a state/cancellation token, checkpoints before side effects, and race handling. Using a fake scheduler tests the **cancel-before-run** branch; real concurrency tests or integration protocol tests are needed to guard **cancel-during-run** if critical.

## 20. Spring `@Async` and Framework Executors

In Spring applications, `@Async` typically runs via proxies/interceptors and a framework-configured executor. A unit test instantiating the SUT with `new` **does not test the `@Async` proxy**. Conversely, a Spring context test receives the proxied bean, and calls through the proxy test proper wiring.

Practical approach:

- To test **task business logic**, keep it in a plain service with an injected `Executor`/dependencies, using `ManualExecutor` or a direct executor.
- To verify **`@Async` actually uses the configured executor**, write a small Spring integration test using a test executor or observing completion per contract.
- To test **propagation of security context, MDC, or transactions**, run a test through the proxy and real threads as configured; fakes running on the test thread can hide context-loss bugs.
- Do not assume `Mockito.verify(service)` works cleanly on an arbitrary Spring AOP proxy; verify boundary mocks or public outcomes.

Do not reach for `@SpringBootTest` for every logic test just because the app uses Spring. Match the test layer to the behavior you want to protect.

## 21. Choosing Between Mock Executor, Fake Executor, and Real Pool

| Goal | Choice | Reason |
| --- | --- | --- |
| Verify SUT calls `execute` with one callback. | Mockito mock + `ArgumentCaptor<Runnable>`. | Concise for a single callback with no lifecycle needs. |
| Verify task hasn't run yet, then run it. | `ManualExecutor`. | Explicit queue and `runNext()` step. |
| Verify two tasks in controlled order. | `ManualExecutor` with `runNext()`/`runAll()`. | Test selects execution milestones. |
| Verify callback after 10 minutes and pre-due cancellation. | `ManualDelayScheduler` + `advanceBy`. | No real-time waiting. |
| Test calculations independent of timing. | Direct executor `Runnable::run`. | Simple, though doesn't model pending state. |
| Test real thread pool and shutdown. | Real `ExecutorService`, bounded timeout, cleanup. | Tests threading/lifecycle mechanics. |
| Test races/deadlocks/context propagation. | Concurrency/integration tests with explicit sync. | Sequential fakes are insufficient. |
| Test cross-service retry/idempotency. | Fake clock/scheduler for orchestration; adapter contract tests. | Combines logic and external effects. |

**Rule of thumb:** do not pick a heavier tool than the test goal requires. Mocking a simple method can suffice for business logic unit tests; a queued fake is needed when *timing* is a requirement; a real pool is needed when *concurrency* is a requirement.

## 22. Common Mistakes and Fixes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| SUT creates `Executors.newCachedThreadPool()` inside a method. | Tests cannot control timing; risk of leaking threads. | Inject executor; manage pools at the composition root. |
| Calling `verify` right after `supplyAsync(...)` on a real pool. | Race because work may not have run yet. | Await future completion or use `ManualExecutor`. |
| Adding `Thread.sleep(100)` before `verify`. | Flaky, slow, and still offers no completion guarantee. | Synchronize via `Future`/latch or fake scheduling. |
| Default mock `Executor` then calling `join()`. | Task never runs; future may hang. | Fake executor that runs tasks, or an `Answer` intentionally running callbacks. |
| Using direct executor to claim thread safety. | Everything runs on one thread, masking races. | Write dedicated concurrency tests. |
| Using `Clock.fixed` expecting real scheduled tasks to fire. | Clock does not drive schedulers. | Virtual-time fake scheduler. |
| Treating `isDone() == true` as success. | Future may have completed exceptionally or been cancelled. | `join`/`get` and inspect value/cause. |
| Expecting synchronous throws for errors inside supplier. | Actual error lives inside the future. | `assertThrows(CompletionException, future::join)`. |
| Leaving futures incomplete at test end. | Invocations may occur after `verify`; leaked tasks. | Drain manual queue or await bounded completion. |
| Using `verify(timeout(...))` instead of controlling scheduler. | Still depends on wall-clock time. | Inject scheduler and use `advanceBy`. |
| Treating `cancel(true)` as a guarantee no side effects occurred. | Cancellation has distinct race/interrupt semantics. | Design a cancellation contract and test each case. |
| Resetting mocks while workers are still running. | Lost stubbing/history or race conditions. | Wait for all tasks to finish before cleanup. |
| Using a fake scheduler to test `@Async` context propagation. | Same-thread execution hides context-loss bugs. | Real Spring/concurrency integration test. |
| Verifying exact internal task counts on every refactor. | Brittle tests despite valid behavior. | Pin task counts/timing only when part of the contract. |
| Forgetting to shut down test-created executor pools. | Leaked threads and hanging test suites. | `finally`, shutdown, and await if needed. |

## 23. Checklist for Designing an Asynchronous Unit Test

1. **Identify sources of non-deterministic timing:** executors, timers, retries, event loops, or framework schedulers.
2. **Identify the goal:** business logic, start timing, deadlines, cancellation, or real concurrency?
3. **Inject execution boundaries** instead of `new Thread`/`new ScheduledExecutorService` inside business methods.
4. **Instantiate the real SUT**, mocking/stubbing ports such as repositories, gateways, or event publishers.
5. **Pick direct, manual, or virtual scheduler** based on the goal; do not force one style on every test.
6. **With a manual executor, assert state before `runNext`** if "not yet executed" is part of the contract.
7. **Drain tasks before final assertions**; avoid calling `join` on a future nobody is executing if it would hang.
8. **Distinguish sync and async errors:** validation/submission-rejection errors differ from errors inside the supplier.
9. **Assert values/exceptions produced by the SUT**, not just `verify(executor).execute(...)`.
10. **Verify key side effects after task completion**, such as persisting before publishing an event.
11. **Use `ArgumentCaptor` for callbacks or requests when needed**, without coupling to every implementation detail.
12. **For delays, use `advanceBy(Duration)`**; test before due time, at due time, and after cancellation.
13. **Do not confuse `Clock.fixed` with a virtual scheduler**, especially when code both reads time and schedules tasks.
14. **If a pipeline has multiple `*Async` stages**, verify which executor each stage uses.
15. **For real concurrency**, use latches/`Future` with timeouts and test thread visibility/races separately.
16. **Manage resource lifecycles:** shut down test-owned pools, never shut down shared injected pools.
17. **Never leave tasks running after the test ends** or stub/reset mocks while tasks are still executing.
18. **Do not apply `lenient` strictness broadly** to mask late invocations; fix timing and fixtures instead.
19. **Review cancellation semantics:** cancel-before-run, cancel-during-run, and already-committed side effects differ.
20. **Keep verification minimal and contract-driven**, so refactoring internal algorithms does not break tests.

## 24. Self-Check Questions

**1. Why can `verify(repository).save(...)` right after `supplyAsync(...)` fail even when the SUT is right?**  
Because the task may not have started on the executor when the test runs verification. Await completion or inject a fake executor to control timing.

**2. Does `Thread.sleep(500)` guarantee a task has finished running?**  
No. Execution times and CPU scheduling vary across test machines. Use `Future`, a latch, or a manual executor.

**3. Does `Executor direct = Runnable::run` spawn another thread?**  
No. It runs the callback synchronously on the calling thread. Useful for pure logic, not for testing concurrency.

**4. What does a `ManualExecutor` whose `execute(...)` only enqueues let you verify?**  
It lets you confirm no side effects happen before `runNext` and business logic executes only after `runNext`.

**5. With an unstubbed Mockito mock `Executor`, will `CompletableFuture.supplyAsync` run the supplier?**  
Normally no. The mock `execute` method just records the call and does not execute the `Runnable`; the future can stay pending forever.

**6. Will an error inside `supplyAsync`'s supplier be caught by `assertThrows(IllegalStateException, () -> sut.createAsync(...))`?**  
No, if the error occurs after scheduling succeeds. You must run the task and check completion and the exception via `future.join()` or `get()`.

**7. Does `isDone()` returning `true` mean the future succeeded?**  
No. The future can complete normally, exceptionally, or via cancellation. Read the result/cause per contract.

**8. Why is testing a scheduler with `advanceBy(Duration.ofMinutes(10))` more reliable than waiting 10 real minutes?**  
Because the test itself controls virtual time and callbacks, independent of external timers or CPU load.

**9. Does `Clock.fixed` make a real `ScheduledExecutorService` run due tasks automatically?**  
No. A `Clock` only supplies time to code reading it; the scheduler has its own timing mechanism.

**10. Can `ArgumentCaptor<Runnable>` replace a virtual fake scheduler?**  
Only when capturing and running a single simple callback. It does not model due times, ordering by deadline, or cancellation.

**11. Does cancelling a `CompletableFuture` guarantee a payment request was never sent?**  
No. Side effects may have already started; cancelling a future does not guarantee interrupting or rolling back in-flight work.

**12. Does `ManualExecutor` catch data races between two tasks running concurrently?**  
No. It executes sequentially on the test thread. Real concurrency/integration tests are required to catch races and visibility bugs.

**13. With `thenApplyAsync(fn, executor)`, can the manual queue receive another task after the supply stage finishes?**  
Yes. Because the async continuation is scheduled separately onto the executor. Do not assume every pipeline produces only one task.

**14. Why shouldn't you use `verify(timeout(500))` to test a 5-second retry?**  
Mockito `timeout` waits in real time, does not control deadlines, and is prone to flakiness. Inject a scheduler and advance virtual time instead.

**15. When using a real pool in a test, what must you do after finishing?**  
Shut down any pool owned by the test and, if needed, await termination with a bound. Never shut down shared executors managed by the application/framework.

**16. Do `verifyNoInteractions(payment)` before `runNext` and after `runNext` mean the same thing?**  
No. Beforehand it proves the task has not produced effects yet. Afterward it is only valid if the current branch's contract actually forbids calling `payment`.

**17. What error can strict `MockitoExtension` report if a test stubs a dependency but never runs the pending task?**  
The stub may go unused, leading to `UnnecessaryStubbingException` at the end of the test. Ensure the test drains/awaits work properly rather than blindly enabling `lenient`.

**18. Why do unit tests using fake executors still need some real-thread tests?**  
Because fakes do not simulate lost thread-local context, races, deadlocks, backpressure, or real pool shutdown behavior.

**19. What should a proper reminder cancellation test do?**  
Schedule the task, call `cancel()` before due time, advance virtual time past the deadline, and verify no reminder was sent. Cancel-during-run requires a separate contract and test.

**20. What is the single most important principle of this lesson?**  
**Separate the "when to run" decision from business logic so tests can control it.** Use injected executors/schedulers and controlled fakes for orchestration; use real concurrency tests only when multithreaded behavior itself must be proven.

**Conclusion:** Injecting an `Executor` or scheduler is a **design-for-testability** practice, not merely a trick to make tests fast. `ManualExecutor` separates submission from execution and future completion; a virtual-time scheduler tests delays, ordering, and cancellation without `Thread.sleep`. Combining them with a real SUT, Mockito mocks/stubs at boundaries, JUnit assertions, and just-enough verification produces asynchronous unit tests that are **deterministic, easy to diagnose, and resilient to refactoring**. At the same time, remember that sequential fakes do not prove thread safety, transaction context propagation, or real executor effects: those guarantees require dedicated integration or concurrency tests.
