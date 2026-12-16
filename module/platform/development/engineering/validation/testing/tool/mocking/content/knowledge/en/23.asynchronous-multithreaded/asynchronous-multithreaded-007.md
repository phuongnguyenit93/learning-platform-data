# Synchronizing Tests with Latches, Futures, or Appropriate Wait Conditions

In Java unit tests, a synchronous call usually has a clear endpoint: invoke the method, receive the return value, then `assertEquals(...)` and `verify(...)`. With asynchronous code, a method can **return before the work completes**. If the test verifies immediately, it can fail simply because the worker has not been scheduled yet; if the test uses `Thread.sleep(...)`, it might pass on a fast machine and fail when CI is under heavy load.

To test reliably, **synchronize on a signal that the work has actually reached a well-defined state**: `Future.get(timeout, unit)` to await a result, `CountDownLatch` to coordinate a progress checkpoint, or a bounded wait condition when the API does not expose a completion signal. Mockito is still used to simulate dependencies and verify interactions, but waiting and cross-thread data visibility rules must be designed explicitly.

> Principle: **wait for a deterministic event/condition, never for an arbitrary guessed duration**. Every wait operation in tests should have a time bound and resource cleanup.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why `Thread.sleep(...)` and immediate verification after submitting work produce flaky tests.
2. Choose `CompletableFuture`/`Future.get(timeout)` when the SUT returns a handle to the work.
3. Use `CountDownLatch` to know when a worker has reached a checkpoint and actively release it to continue.
4. Use an injected executor to test business logic with a **direct executor** before testing real threads.
5. Use `@Mock` and Mockito to stub dependencies and verify after a reliable synchronization point.
6. Distinguish `ExecutionException`, `CompletionException`, `TimeoutException`, and `CancellationException`.
7. Choose polling/Awaitility or `Mockito.verify(timeout(...))` in the right scenarios, understanding their limits.
8. Understand *happens-before* relationships and avoid reading/writing non-thread-safe state.
9. Clean up executors, release latches, close scopes, and prevent tests from leaking work into subsequent tests.
10. Test asynchronous behavior and multithreaded scenarios without locking tests to non-contractual scheduling order.

## 2. Why Are Asynchronous Tests Often Flaky?

Example:

```java
executor.execute(() -> audit.recorded("SKU-1", true));
verify(audit).recorded("SKU-1", true);
```

`Executor.execute(...)` only **submits** the task to the executor; it does not guarantee the task has already executed when the `verify` line runs. If the worker has not received CPU time yet, Mockito reports a missing invocation even though the production code may be completely right.

A common "fix":

```java
executor.execute(() -> audit.recorded("SKU-1", true));
Thread.sleep(200);
verify(audit).recorded("SKU-1", true);
```

This is still wrong from a synchronization standpoint:

- 200 ms is not a completion contract: on a slow CI runner, the task might run after 200 ms.
- On a fast machine, the test wastes the full 200 ms even after the task already finished.
- It does not check whether the worker threw an exception.
- A fixed delay creates no **causal relationship** guaranteeing safe state reads.
- If the worker stalls, the test only gets an indirect failure at `verify`, making root-cause diagnosis harder.

When a `Future` exists, wait for it to complete; when you need to control a checkpoint inside a worker, use a latch; when only observing state without a signal, use a bounded wait condition.

## 3. Choosing the Synchronization Tool for the Problem

| Guarantee needed | Preferred tool | Points to watch out for |
| --- | --- | --- |
| A task returns a result | `Future.get(timeout, unit)` | Observes both the task's value and any exception |
| Processing chain has an async result | `CompletableFuture` / `CompletionStage` | Must await **the final stage** containing the asserted behavior |
| Worker reached a defined checkpoint | `CountDownLatch.await(timeout, unit)` | Worker must call `countDown()` at the right moment |
| Pause worker so test can inspect intermediate state | Two latches: `entered` and `release` | Always release `release` in `finally` |
| Multiple workers must meet at a phase | `CyclicBarrier` or `Phaser` | Specify exact party count and use a timeout |
| No completion handle, yet observable state exists | Bounded polling / Awaitility | State reads must be thread-safe; condition must be stable |
| Only want to wait for a Mockito interaction to appear | `verify(mock, timeout(ms))` | Useful, yet does not replace joining the entire task |
| Async logic without testing real thread scheduling | Inject `Executor` and use `Runnable::run` | Fast, deterministic; does not test multithreaded races |

**There is no single best technique for every test.** Pick the synchronization point **closest to the contract your assertion must prove**, and separate logic tests from scheduling/concurrency tests whenever possible.

## 4. A Timeline View: Submission Is Not Completion

```mermaid
sequenceDiagram
    participant Test as JUnit test
    participant SUT as AsyncReservationService
    participant Worker as Executor worker
    participant Mock as InventoryPort mock
    Test->>SUT: reserve(request)
    SUT->>Worker: submit supplier
    SUT-->>Test: CompletableFuture (incomplete)
    Worker->>Mock: hasStock(sku, quantity)
    Mock-->>Worker: true
    Worker->>Worker: record audit, build result
    Worker-->>Test: CompletableFuture completes
    Test->>Test: future.get(timeout)
    Test->>Test: assert result, verify mock
```

If the test verifies after receiving the `CompletableFuture` yet before it completes, the outcome depends on scheduling. If the test waits for the future that completes **after** the side effects being checked, assertions stand on solid ground.

Note: a future is only strong enough when it genuinely represents **all the work the test needs to observe**. If a method returns a future after writing to the database while spawning a fire-and-forget email task elsewhere, `future.get()` on the database step **does not** prove the email was sent.

## 5. Running Example: An Executor-Backed Reservation Service

We use Java 17 with dependencies that touch no real infrastructure. `InventoryPort` reports whether stock is available, and `ReservationAudit` records an event about the outcome. The service accepts an `Executor` via constructor so tests can select the right execution model.

### 5.1. Models and Ports

```java
record ReservationRequest(String sku, int quantity) {}
record ReservationResult(String sku, boolean accepted) {}

interface InventoryPort {
    boolean hasStock(String sku, int quantity);
}

interface ReservationAudit {
    void recorded(String sku, boolean accepted);
}
```

### 5.2. Real Service

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

final class AsyncReservationService {
    private final InventoryPort inventory;
    private final ReservationAudit audit;
    private final Executor executor;

    AsyncReservationService(
            InventoryPort inventory,
            ReservationAudit audit,
            Executor executor) {
        this.inventory = Objects.requireNonNull(inventory);
        this.audit = Objects.requireNonNull(audit);
        this.executor = Objects.requireNonNull(executor);
    }

    CompletableFuture<ReservationResult> reserve(
            ReservationRequest request) {
        // Synchronous validation: do not push invalid input to the worker.
        if (request == null
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid reservation request");
        }

        return CompletableFuture.supplyAsync(() -> {
            boolean available = inventory.hasStock(
                    request.sku(), request.quantity());

            ReservationResult result =
                    new ReservationResult(request.sku(), available);
            audit.recorded(request.sku(), available);

            return result;
        }, executor);
    }
}
```

Contract of this **minimal example**:

1. Invalid input throws `IllegalArgumentException` **immediately on the caller thread**, without scheduling a task.
2. Valid input executes on the injected executor.
3. The service calls `InventoryPort.hasStock(...)` with the exact SKU and quantity.
4. Once the result is known, the service calls `ReservationAudit.recorded(...)`, and then completes `CompletableFuture<ReservationResult>`.
5. If `inventory` or `audit` throws an exception, the future **completes exceptionally**.

In production, merely checking `hasStock` does not reserve inventory; this example is designed to practice asynchronous mechanics. Real inventory systems must address data consistency, transactions, reservation IDs, and races when multiple requests buy the same item.

## 6. JUnit 5 + `MockitoExtension`: Fixture with a Managed Executor

The following example uses **a single worker thread** to simplify awaiting work. One worker verifies **asynchronous execution**, not safety under multiple concurrent workers.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class AsyncReservationServiceTest {
    @Mock InventoryPort inventory;
    @Mock ReservationAudit audit;

    private ExecutorService executor;
    private AsyncReservationService service;

    @BeforeEach
    void setUp() {
        executor = Executors.newSingleThreadExecutor();
        service = new AsyncReservationService(
                inventory, audit, executor);
    }

    @AfterEach
    void tearDown() throws InterruptedException {
        executor.shutdownNow();
        if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
            throw new AssertionError("Executor did not terminate");
        }
    }

    // Place the @Test methods below inside this class.
}
```

**Why not create a single static executor shared across the whole suite?** Tasks from an earlier test can keep running and call mocks in a later test, causing hard-to-reproduce bugs. Each test should own and clean up its own executor, or use a test utility with well-defined lifecycle management.

`shutdownNow()` only attempts to interrupt running tasks and drops queued tasks; it **does not guarantee** every task stops voluntarily. Workers must honor interrupts or have latches released. If a test fails before releasing `release`, the test's `finally` block must ensure the latch is released before cleanup.

## 7. Using `Future.get(timeout)`: Testing the Success Branch

When the future covers both the lookup and the audit, wait for the future to finish before verifying:

```java
@Test
void duHangThiFutureTraAcceptedVaAuditDuocGhi()
        throws Exception {
    when(inventory.hasStock("SKU-1", 2)).thenReturn(true);

    CompletableFuture<ReservationResult> future =
            service.reserve(new ReservationRequest("SKU-1", 2));

    ReservationResult actual = future.get(5, TimeUnit.SECONDS);

    assertEquals(new ReservationResult("SKU-1", true), actual);
    verify(inventory).hasStock("SKU-1", 2);
    verify(audit).recorded("SKU-1", true);
}
```

`future.get(5, TimeUnit.SECONDS)`:

- **Waits** until the stage completes or the 5-second limit expires.
- Returns the real value when completed normally.
- Throws `ExecutionException` if the task completed with an exception, or `TimeoutException` if the deadline passed.
- Does not turn a stuck task into a stopped task merely because the waiter timed out.

In `AsyncReservationService`, `audit` is called **before** the supplier returns `ReservationResult`. Thus, once `get(...)` returns, we know the audit step has finished. If the service's contract were changed to dispatch audit in a detached task after the future completes, a **separate completion signal** for audit would be needed if tests assert on it.

### Testing the Out-of-Stock Branch

```java
@Test
void hetHangThiFutureTraRejectedVaAuditFalse()
        throws Exception {
    when(inventory.hasStock("SKU-1", 2)).thenReturn(false);

    ReservationResult actual =
            service.reserve(new ReservationRequest("SKU-1", 2))
                    .get(5, TimeUnit.SECONDS);

    assertEquals(new ReservationResult("SKU-1", false), actual);
    verify(audit).recorded("SKU-1", false);
}
```

These two tests verify **two opposing business outcomes**, not just waiting on asynchronous work.

## 8. `Future.get` and Exceptions Occurring on a Worker Thread

An exception thrown **inside the supplier** is not necessarily thrown directly by `service.reserve(...)`. `CompletableFuture` captures it and completes exceptionally; `get(...)` throws `ExecutionException` whose `getCause()` is the original error.

```java
@Test
void inventoryLoiThiFutureHoanTatExceptionVaKhongGhiAudit()
        throws Exception {
    when(inventory.hasStock("SKU-1", 2))
            .thenThrow(new IllegalStateException("Inventory unavailable"));

    CompletableFuture<ReservationResult> future =
            service.reserve(new ReservationRequest("SKU-1", 2));

    ExecutionException error = assertThrows(
            ExecutionException.class,
            () -> future.get(5, TimeUnit.SECONDS));

    IllegalStateException cause =
            assertInstanceOf(IllegalStateException.class, error.getCause());
    assertEquals("Inventory unavailable", cause.getMessage());
    verifyNoInteractions(audit);
}
```

**This is not equivalent:**

```java
// Wrong expectation if the error occurs on the worker:
assertThrows(IllegalStateException.class,
        () -> service.reserve(new ReservationRequest("SKU-1", 2)));
```

In the valid-input scenario, `reserve(...)` simply returns a future; the inventory error appears **when reading the future's result**. Synchronous validation errors are a separate case; see section 9.

### Distinguishing `get` and `join`

| API | Success | Exceptionally completed future | Incomplete future |
| --- | --- | --- | --- |
| `get()` | Returns value | `ExecutionException` (checked) | Waits forever if never completed |
| `get(timeout, unit)` | Returns value | `ExecutionException` | `TimeoutException` upon deadline |
| `join()` | Returns value | Typically `CompletionException` (unchecked) | Waits forever if never completed |

`InterruptedException` can occur if the thread waiting via `get(...)` is interrupted. `CancellationException` can be thrown if the future was cancelled. In **unit tests**, prefer `get(timeout, unit)` when using futures so tests never hang forever.

## 9. Invalid Input: Proving No Task Is Scheduled

Because validation in the example runs before `supplyAsync(...)`, input errors occur **synchronously**:

```java
@Test
void inputKhongHopLeThiKhongGoiPortNao() {
    assertThrows(IllegalArgumentException.class,
            () -> service.reserve(
                    new ReservationRequest(" ", 2)));

    verifyNoInteractions(inventory, audit);
}
```

With the current code, no task is submitted if `reserve(...)` throws during validation. Therefore `verifyNoInteractions(...)` is not an assertion that "the task hasn't had time to run yet"; it rests on **a structural contract: no scheduling happens on invalid input**.

To verify non-submission separately from the two ports, you can inject a test `Executor` that counts tasks. Usually unnecessary when business behavior and code are simple, though useful if scheduling itself is a contract to guard.

## 10. `CountDownLatch`: Controlling a Checkpoint Inside the Worker

`CountDownLatch` is a **one-shot** synchronizer. Threads waiting in `await()` proceed once the count reaches 0, or on timeout/interruption. In tests, latches have two common patterns:

- **Signal arrival at a checkpoint:** worker calls `entered.countDown()`, test calls `entered.await(timeout)`.
- **Hold the worker at a checkpoint:** worker waits on `release.await(timeout)`, test decides when to call `release.countDown()`.

Combining two latches allows the test to construct a **deterministic** intermediate state:

```text
Test thread                      Worker thread
-----------                      -------------
service.reserve()                inventory.hasStock(...)
                                  entered.countDown()
entered.await() succeeds          release.await()
assert future is not done yet     [intentionally blocked]
assert no audit yet
release.countDown() ------------> worker resumes
future.get(timeout)              audit.recorded(...), return result
assert and verify after completion
```

There is no longer any need for `Thread.sleep(200)` hoping the worker pauses in the right spot.

## 11. Complete Two-Latch Example: Inspecting Before and After Releasing

This example uses `doAnswer(...)` to make the mock `InventoryPort` **pause at a known point**. Each latch has a distinct responsibility:

```java
@Test
void latchKiemSoatThoiDiemTruocVaSauAudit()
        throws Exception {
    CountDownLatch entered = new CountDownLatch(1);
    CountDownLatch release = new CountDownLatch(1);

    doAnswer(invocation -> {
        entered.countDown();
        try {
            if (!release.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Timed out waiting for test to release worker");
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                    "Worker interrupted", interrupted);
        }
        return true;
    }).when(inventory).hasStock("SKU-1", 2);

    CompletableFuture<ReservationResult> future =
            service.reserve(new ReservationRequest("SKU-1", 2));

    try {
        // Wait for the exact event: worker entered inventory's Answer.
        assertTrue(entered.await(5, TimeUnit.SECONDS),
                "Worker did not reach the expected checkpoint");

        // Worker is held before returning true to the service.
        assertFalse(future.isDone());
        verifyNoInteractions(audit);
    } finally {
        // Must release the worker even if assertions above fail.
        release.countDown();
    }

    assertEquals(
            new ReservationResult("SKU-1", true),
            future.get(5, TimeUnit.SECONDS));
    verify(inventory).hasStock("SKU-1", 2);
    verify(audit).recorded("SKU-1", true);
}
```

### Why Is This Example More Reliable Than `sleep`?

1. `entered.await(...)` proves the worker **actually entered `hasStock`**, rather than relying on lucky scheduling.
2. `release` blocks the worker **before the inventory response is returned**.
3. Because `audit.recorded(...)` follows `inventory.hasStock(...)` in the same supplier, `audit` cannot run before `release.countDown()`.
4. `finally` guarantees the worker is released if `assertFalse` or `verifyNoInteractions` fails.
5. `future.get(...)` guarantees the work finishes before final assertions/verifications.

**Two timeouts serve different purposes:** `entered.await(5s)` prevents the test from hanging if the worker never arrives; `release.await(10s)` is a circuit breaker so the worker is not stuck forever if the test crashes before releasing. These 5/10-second figures are merely illustrative safety deadlines; tune them to your runner, and **never treat them as mandatory sleep durations**.

### `CountDownLatch` Does Not Verify Correctness by Itself

A latch `countDown()` does not prove the data is right. The test must still assert `ReservationResult` and `audit` interactions. A latch is an **orchestration mechanism**, not a business assertion.

## 12. Happens-Before: Why Does a Properly Placed Signal Matter?

The Java Memory Model defines *happens-before* relationships between synchronization actions. With `CountDownLatch`:

- Worker actions **before** `countDown()` *happen-before* actions on another thread **after the corresponding `await()` returns successfully**.
- This does not guarantee that worker actions **after `countDown()`** have finished when the test exits `await()`.

Example:

```java
StringBuilder buffer = new StringBuilder();
CountDownLatch done = new CountDownLatch(1);

executor.execute(() -> {
    buffer.append("READY");  // Write before countDown.
    done.countDown();         // Publish completion checkpoint.
});

assertTrue(done.await(5, TimeUnit.SECONDS));
assertEquals("READY", buffer.toString());
```

Here only **one worker writes**, and the test reads **only after `await` succeeds**, so the happens-before edge suffices to read everything written prior to `countDown`. This is **not** an excuse to share a `StringBuilder` across multiple concurrent writers: that would still race.

**Anti-example:**

```java
executor.execute(() -> {
    done.countDown();
    buffer.append("READY"); // Happens AFTER the signal.
});
```

After `done.await(...)`, the test has no guarantee `append` has run. The fix is to place `countDown` **after the side effect** being synchronized, or use a future representing the whole task.

`Future.get(...)` after task completion likewise provides visibility guarantees for the result and actions performed inside the task per Java's concurrency contract. Do not build tests relying on CPU cache luck or assuming plain Java fields synchronize across threads automatically.

## 13. `CompletableFuture` Completed Manually by the Test: No Real Worker Needed

Not every async test needs to spawn threads. If a dependency returns `CompletionStage<T>`, we can create an **incomplete** `CompletableFuture<T>`, inject it via the mock, and explicitly call `complete(...)` from the test thread. This tests asynchronous coordination logic without depending on schedulers.

### 13.1. Service Consuming a Dependency Stage

```java
import java.util.Objects;
import java.util.concurrent.CompletionStage;

record PriceQuote(String sku, long totalMinor) {}

interface PricePort {
    CompletionStage<Long> basePrice(String sku);
}

final class AsyncPriceQuoteService {
    private final PricePort prices;

    AsyncPriceQuoteService(PricePort prices) {
        this.prices = Objects.requireNonNull(prices);
    }

    CompletionStage<PriceQuote> quote(String sku) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Blank SKU");
        }

        return prices.basePrice(sku).thenApply(base -> {
            if (base == null || base < 0) {
                throw new IllegalStateException(
                        "Invalid base price");
            }
            return new PriceQuote(sku, Math.addExact(base, 100L));
        });
    }
}
```

`PricePort` is an external dependency. Real `AsyncPriceQuoteService` adds a 100-minor-unit processing fee once the base price is supplied.

### 13.2. Testing Controlled Success

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class AsyncPriceQuoteServiceTest {
    @Test
    void futureChoPhanHoiRoiMoiTaoQuote() throws Exception {
        PricePort prices = mock(PricePort.class);
        CompletableFuture<Long> pending = new CompletableFuture<>();
        when(prices.basePrice("SKU-1")).thenReturn(pending);

        AsyncPriceQuoteService service =
                new AsyncPriceQuoteService(prices);

        CompletableFuture<PriceQuote> result =
                service.quote("SKU-1").toCompletableFuture();

        assertFalse(result.isDone()); // No price response yet.
        pending.complete(1_200L);     // Actively emit signal.

        assertEquals(
                new PriceQuote("SKU-1", 1_300L),
                result.get(5, TimeUnit.SECONDS));
        verify(prices).basePrice("SKU-1");
    }
}
```

Here there is **no real executor and no sleep**. `pending.complete(...)` allows the dependent stage to finish; the test uses `get(timeout)` to read the final outcome.

### 13.3. Testing an Error Outcome

```java
@Test
void futureGiaLoiThiQuoteCungHoanTatException()
        throws Exception {
    PricePort prices = mock(PricePort.class);
    CompletableFuture<Long> pending = new CompletableFuture<>();
    when(prices.basePrice("SKU-1")).thenReturn(pending);

    AsyncPriceQuoteService service =
            new AsyncPriceQuoteService(prices);
    CompletableFuture<PriceQuote> result =
            service.quote("SKU-1").toCompletableFuture();

    pending.completeExceptionally(
            new IllegalStateException("Price service unavailable"));

    ExecutionException error = assertThrows(
            ExecutionException.class,
            () -> result.get(5, TimeUnit.SECONDS));
    assertInstanceOf(
            IllegalStateException.class, error.getCause());
}
```

This test requires imports for `ExecutionException`, `assertThrows`, and `assertInstanceOf`. It belongs in the same test class from section 13.2 if combined into one file. You can also use `CompletableFuture.failedFuture(error)` (Java 9+) to represent an immediate error response when you do **not** need to test completion timing.

**Do not assume `thenApply(...)` always runs on a separate thread.** With `CompletionStage`, callbacks without an `Async` suffix can execute on the thread completing the stage or another thread depending on circumstances. Assert **results and stage dependency order**, not thread names.

## 14. Injecting a Direct Executor: Testing Business Logic Without Real Scheduling

An `Executor` can run tasks **immediately on the caller thread**:

```java
java.util.concurrent.Executor direct = Runnable::run;

InventoryPort inventory = mock(InventoryPort.class);
ReservationAudit audit = mock(ReservationAudit.class);
AsyncReservationService service =
        new AsyncReservationService(inventory, audit, direct);

when(inventory.hasStock("SKU-1", 2)).thenReturn(true);

ReservationResult result =
        service.reserve(new ReservationRequest("SKU-1", 2))
                .join();

assertEquals(new ReservationResult("SKU-1", true), result);
verify(audit).recorded("SKU-1", true);
```

`Runnable::run` is a method reference equivalent to `task -> task.run()`. Thus `CompletableFuture.supplyAsync(..., direct)` executes immediately when `execute(...)` is called; the future is normally already complete before `reserve(...)` returns in this example.

**Benefits:** testing validation, results, and port orchestration is very fast, requiring no thread pool or synchronization.

**Limitations:** this test **does not prove** the code works when multiple workers run concurrently. Nor does it catch races or deadlocks caused by parallel scheduling. Ideally, have **a fast logic suite using a direct executor** plus **controlled concurrency tests using a real executor** when parallelism is part of the contract.

There is no need to turn every `CompletableFuture` into synchronous production code; injecting an executor is a seam that lets tests choose the degree of concurrency to observe.

## 15. Awaiting a Condition: When the API Exposes No Completion Handle

Some systems accept callbacks or mutate external state without returning a `Future` to the caller. In such cases, tests can only observe **readable state**, such as an `AtomicReference`, a thread-safe fake repository, or an event sink.

Wait conditions must:

1. **Have an upper time bound**.
2. **Check the target state itself**, rather than sleeping for N milliseconds.
3. **Read data in a thread-safe way** (e.g., `AtomicReference`, `AtomicInteger`, synchronized collections, or a lock-protected snapshot).
4. Stop early once the condition is met.
5. On deadline expiration, report clearly which condition remained unsatisfied.

### 15.1. Awaitility as an Optional Library

If the project includes Awaitility, you can write:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicReference;

import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;

AtomicReference<String> status =
        new AtomicReference<>("PENDING");

executor.execute(() -> status.set("DONE"));

await()
        .atMost(Duration.ofSeconds(5))
        .pollInterval(Duration.ofMillis(20))
        .untilAsserted(() -> assertEquals("DONE", status.get()));
```

`Awaitility` is **not part of the JDK, JUnit, or Mockito**; it requires a separate test dependency such as `org.awaitility:awaitility` at a compatible version. The example uses `AtomicReference` to guarantee visibility between the worker and test threads.

Polling can be helpful when state updates via callbacks lack an explicit signal. However, if a reliable `CompletableFuture` or latch is available, **prefer that signal**; do not add polling merely because it looks concise.

### 15.2. Writing Custom Polling Without an External Library

If you need pure JDK code, use a loop with a **deadline** (using `System.nanoTime()` for elapsed durations):

```java
static void waitUntil(
        java.util.function.BooleanSupplier condition,
        long timeoutNanos) throws InterruptedException {

    long deadline = System.nanoTime() + timeoutNanos;
    while (!condition.getAsBoolean()) {
        if (System.nanoTime() - deadline >= 0) {
            throw new AssertionError("Condition not met before deadline");
        }
        Thread.sleep(10); // Only to pace polling intervals.
    }
}
```

This is **conditional polling with a deadline**, quite different from `Thread.sleep(200)` followed by assuming the task finished. Note that for huge timeouts, adding to `nanoTime` could overflow; for typical test bounds of a few seconds this is negligible. When high precision is needed, use a well-tested wait library or a standard synchronization API.

Do not use polling to paper over an SUT that completely lacks a completion signal. If the condition stems from a clear event, consider designing the API to return a future or emit a signal for callers and tests.

## 16. `Mockito.verify(timeout(...))`: Waiting for an Interaction to Appear

Mockito provides timed verification:

```java
import static org.mockito.Mockito.timeout;
import static org.mockito.Mockito.verify;

executor.execute(() -> audit.recorded("SKU-1", true));

verify(audit, timeout(1_000))
        .recorded("SKU-1", true);
```

`timeout(1_000)` is expressed in **milliseconds** and waits/polls for the expected invocation to appear within a bounded duration. It is useful for "eventually" events when an API returns no future and the test only needs to prove **an interaction occurred**.

### Yet Timeout Verification Does Not Replace `Future.get`

- Verification can succeed **before the entire workflow finishes**.
- If the worker throws an exception on a step after the verified call, the test might miss it.
- `verify(timeout(...).times(1))` does not prove there will be **no second call** later.
- Negative verification simply because "no call appeared within a few milliseconds" is not proof that work finished.
- The test may leave tasks running after the test method exits, leaking into subsequent tests.

**Preference:** if a future represents the work, call `future.get(timeout)` **and then** normal `verify(...)`. Use `timeout(...)` when the contract itself is an eventually observable interaction with no suitable completion handle.

### How to Check "No Interactions"?

`verifyNoInteractions(audit)` while a worker **has not finished yet** only proves no call happened *up to that moment*, not that one will never happen. To assert a "never emits audit" branch, wait for **the workflow to complete** or hold the worker at a deterministic checkpoint where auditing cannot yet occur before verifying.

`Mockito.after(ms)` has wait-the-full-window semantics and can help with certain negative assertions, yet it still only speaks about **the observation window**, not the infinite future. Avoid using "wait 100 ms then never" as a substitute for a completion signal in a flow you can control.

## 17. Cancellation, Timeout, and Cleanup Are Three Separate Things

Distinguish clearly:

| Action | What does it do? | What does it NOT guarantee? |
| --- | --- | --- |
| `future.get(5, SECONDS)` | Test thread waits at most 5 seconds | Does not stop the worker on timeout |
| `future.cancel(true)` | Marks the future cancelled per API | For `CompletableFuture`, `mayInterruptIfRunning` is **not** a mechanism to interrupt a running worker |
| `executor.shutdown()` | Stops accepting new tasks, lets accepted tasks finish per lifecycle | Does not interrupt running tasks |
| `executor.shutdownNow()` | Attempts to interrupt running tasks and returns unstarted tasks | Workers ignoring interrupts may keep running |
| `CountDownLatch.countDown()` | Releases waiting threads when count hits 0 | Does not cancel or terminate work after that checkpoint |
| JUnit `@Timeout` | Enforces a limit on the test per Jupiter config | Does not replace cleanup for test-created workers/HTTP/resources |

### Always Provide Cleanup When Assertions Fail

Wrong:

```java
CountDownLatch release = new CountDownLatch(1);
assertTrue(something()); // If this fails, release is never counted down.
release.countDown();
```

Better:

```java
CountDownLatch release = new CountDownLatch(1);
try {
    assertTrue(something());
} finally {
    release.countDown();
}
```

For executors, always use `@AfterEach` or `finally` to shut down and await termination within a bound. If workers are waiting on a condition, release the condition before cleanup. If a worker was interrupted, handle `InterruptedException` properly: in application code restore the interrupt flag when not rethrowing; in tests you may let it propagate if the method declares `throws InterruptedException`.

## 18. A Done Future Does Not Mean Success

`isDone()` returns `true` when the future **terminates in any state**: success, exception, or cancellation. Therefore:

```java
assertTrue(future.isDone());
```

**does not prove** the result is right. To check properly:

- Success: `assertEquals(expected, future.get(timeout))`.
- Exception: `ExecutionException` and inspect `getCause()`.
- Cancel: `assertTrue(future.isCancelled())` and verify matching cancellation semantics.
- Timeout: treat `TimeoutException` as a **waiting failure**, not automatically as a business timeout.

A test can actively check:

```java
CompletableFuture<String> future = new CompletableFuture<>();
future.cancel(true);

assertTrue(future.isDone());
assertTrue(future.isCancelled());
assertThrows(java.util.concurrent.CancellationException.class,
        future::join);
```

This tests **`CompletableFuture`'s cancellation API**; it does not prove an HTTP request was aborted or a supplier running on an executor stopped. In real workflows, stopping work requires an explicit cancellation mechanism on the dependency.

## 19. Do Not Lose Exceptions in Fire-and-Forget Tasks

A task submitted with:

```java
executor.execute(() -> {
    throw new IllegalStateException("Worker failed");
});
```

can terminate with an error on another thread; if the test only verified an earlier call, the error might never show up in assertions. This is why **it is better to return a `Future`/`CompletionStage`**, or provide an error sink/exception handler that tests inspect.

Example when using `ExecutorService.submit(...)`:

```java
java.util.concurrent.Future<?> task = executor.submit(() -> {
    throw new IllegalStateException("Worker failed");
});

ExecutionException failure = assertThrows(
        ExecutionException.class,
        () -> task.get(5, TimeUnit.SECONDS));
assertInstanceOf(
        IllegalStateException.class, failure.getCause());
```

`submit(...)` wraps errors into the `Future`. Without calling `get()` or observing an error sink, a test can silently miss worker failures.

When event publishing is fire-and-forget by API design, define an explicit **error-observation contract**: callback/Promise, outbox, log/metric, retry queue, or status query endpoint. Unit tests should not rely on stack traces printed by workers as pass/fail criteria.

## 20. Mockito and Multithreading: Avoid Stubbing/Resetting While a Mock Is Being Called

Mockito can generally **record calls from worker threads**, and once synchronization finishes, the test can `verify(...)` mocks used in the task. However, do not treat every Mockito operation as safe while threads concurrently mutate configuration:

- Set up `when(...)`/`doAnswer(...)` **before submitting tasks**.
- Never call `Mockito.reset(mock)` or alter stubbing **concurrently** while workers are calling the mock.
- Do not verify prematurely before the task reaches completion, unless intentionally testing a synchronized intermediate checkpoint.
- Keep mocks/fixtures scoped to one test run; avoid sharing static mocks across parallel tests.
- If an `Answer` writes to a collection accessed by multiple workers, use a thread-safe structure or proper synchronization.

Dangerous example:

```java
List<String> observed = new ArrayList<>();

doAnswer(invocation -> {
    observed.add(invocation.getArgument(0));
    return null;
}).when(audit).recorded(anyString(), anyBoolean());
```

With matching static imports, this compiles because `getArgument(0)` infers `String` from `List<String>.add(...)`. **The real problem is shared data:** multiple workers can write concurrently into `ArrayList`, which is **not thread-safe**. Do not confuse a runtime synchronization bug with a method-signature or Mockito-syntax issue.

Use a collection with suitable concurrency semantics:

```java
java.util.List<String> observed =
        new java.util.concurrent.CopyOnWriteArrayList<>();

doAnswer(invocation -> {
    observed.add(invocation.getArgument(0, String.class));
    return null;
}).when(audit).recorded(anyString(), anyBoolean());
```

This example requires static imports `org.mockito.Mockito.doAnswer`, `org.mockito.ArgumentMatchers.anyString`, and `anyBoolean`. `CopyOnWriteArrayList` is convenient for small write counts, though suboptimal under heavy writes. If a test only needs to assert mock calls after `Future.get()`, **there is no need for an extra `observed` list**; Mockito already records interaction history for verification.

**Remember:** thread safety of data structures you create inside `Answer` is **not automatically guaranteed by Mockito**.

## 21. Static/Construction Mock Scopes and Tasks Running on Other Threads

A trap in modern Mockito: `mockStatic(...)` and `mockConstruction(...)` usually have scopes **bound to the thread that opened them**. If you open a scoped mock on the JUnit thread and the service hands work off to another executor, do not assume that static/constructor mock applies on the worker.

Conceptual example:

```java
try (MockedStatic<ClockApi> clock = mockStatic(ClockApi.class)) {
    // This scoped mock is created on the current thread.
    executor.execute(() -> ClockApi.now());
    // No guarantee a worker on another thread sees this static mock.
}
```

`ClockApi` is an illustrative class name, not a JDK API. If async code needs deterministic time, **inject `java.time.Clock`** into the service or adapter instead of depending on whether static mocking propagates across threads.

Similarly, replace calling `new HttpClient(...)` inside a worker with an injected factory/adapter when it is an external dependency to simulate. **Dependency injection** keeps tests free of static/constructor mocking's thread-local scopes.

## 22. Real Multithreading Differs from "One Asynchronous Task"

`newSingleThreadExecutor()` is good for testing async completion and callbacks, yet it creates **no multiple workers contending on shared data**. When the contract requires correctness under concurrency, tests must actually arrange multiple tasks running concurrently.

### Synchronizing the Starting Point with Latches

A concurrency test pattern:

```java
ExecutorService pool = Executors.newFixedThreadPool(2);
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch start = new CountDownLatch(1);

try {
    java.util.concurrent.Future<String> first = pool.submit(() -> {
        ready.countDown();
        if (!start.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Start gate timeout");
        }
        return "FIRST";
    });

    java.util.concurrent.Future<String> second = pool.submit(() -> {
        ready.countDown();
        if (!start.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Start gate timeout");
        }
        return "SECOND";
    });

    assertTrue(ready.await(5, TimeUnit.SECONDS));
    start.countDown();

    assertEquals("FIRST", first.get(5, TimeUnit.SECONDS));
    assertEquals("SECOND", second.get(5, TimeUnit.SECONDS));
} finally {
    start.countDown(); // Release workers even if ready/assert fails.
    pool.shutdownNow();
    pool.awaitTermination(5, TimeUnit.SECONDS);
}
```

In this pattern, both workers reach the `start` gate before running the code under test. It **increases the chance** of triggering races when contending operations sit right after `await`, though it cannot guarantee two CPU instructions execute at the exact same nanosecond. To test atomicity, tests must still assert state invariants after both `Future`s finish.

### Common Mistakes That Deadlock This Pattern

- Creating a **1-thread** pool with `ready = new CountDownLatch(2)`: the second worker cannot run while the first worker blocks the thread.
- Having the test call `start.await()` instead of `start.countDown()` with nobody to open the gate.
- Calling `first.get()` before `start.countDown()`: the test waits on a task that is waiting on the test.
- Omitting `finally`, leaving workers stuck forever if an assertion fails.

`CountDownLatch` is one-shot; when multiple rounds/phases are needed, `CyclicBarrier` or `Phaser` can be a better fit. With a barrier, calculate the exact number of participants and set a timeout to avoid deadlocks if one participant fails.

## 23. Do Not Assert Ordering of Independent Operations

A brittle multithreaded test often writes:

```java
InOrder order = inOrder(mockA, mockB);
order.verify(mockA).event("A");
order.verify(mockB).event("B");
```

If two events are emitted by two independent workers and business rules **do not require A before B**, this test is asserting scheduler timing, not the contract. When CI CPU speed changes, the order can flip even though the code is correct.

Better options:

- **Verify each individually:** await both futures, then `verify(mockA).event("A")` and `verify(mockB).event("B")`.
- **Count invocations:** `verify(mock, times(2)).event(...)` if both tasks must emit the same kind of event.
- **Check datasets:** use a thread-safe sink and compare as a set if order is meaningless.
- **Check contractual order:** use latches or real dependency logic, then `InOrder` strictly for that required business relationship.

**Do not use `verifyNoMoreInteractions(...)` to forbid any side activity at the end of a task**, unless "no further events emitted" is genuinely part of the contract.

## 24. A Test Timeout Is Not a Business Operation Timeout

Two concepts easily confused:

1. **Test timeout:** `future.get(5, SECONDS)` merely states the test refuses to wait longer than 5 seconds.
2. **Business timeout:** the system sets a deadline on an inventory/HTTP call and must transition state or return a defined error once the deadline expires.

Suppose a test writes:

```java
assertThrows(TimeoutException.class,
        () -> future.get(1, TimeUnit.MILLISECONDS));
```

This only tests that the `Future` did not finish in 1 ms—very flaky and **proves nothing about business timeout handling in the SUT**. Never test business timeouts using tiny wall-clock runtimes.

To test business timeouts, design a controllable mechanism: dependency returns an incomplete future, a scheduler/clock is injected to trigger the deadline, and the test advances virtual time or fires the timeout callback. If real time must be used, pick a stable deadline and categorize that test clearly.

Do not use JUnit `@Timeout` as a stand-in for testing whether the SUT handles timeouts at the domain layer.

## 25. Diagnostic Table for Async Errors with Mockito

| Symptom | Common cause | How to fix |
| --- | --- | --- |
| `Wanted but not invoked` only on CI | Verifying before worker runs | Await future/latch then verify |
| Test passes after adding `sleep(500)` yet still flakes occasionally | Relying on guessed time | Replace with bounded completion signal |
| Future completed, yet audit is missing | Audit runs in a detached task after future | Use a future/stage or signal representing **the actual** audit step |
| `ExecutionException` on `get(...)` | Worker threw an exception | Inspect `getCause()`, do not just increase timeout |
| `CompletionException` on `join()` | Stage completed exceptionally | Inspect root cause |
| `TimeoutException` on `get(timeout)` | Task stuck, unscheduled, or deadline too tight | Check latches/executor, log state, clean up resources |
| Test hangs forever | `get()` without timeout, unreleased latch, pool out of threads | Add timeouts and `finally` release |
| `verifyNoInteractions` passes, then event fires after test | Negative check ran before completion | Wait for workflow to finish or hold port per contract |
| Intermittent `UnnecessaryStubbingException` | Test exited before worker called stub | Wait for task completion before Mockito teardown |
| Shared data read wrongly or missing | Data race on `ArrayList`/plain fields | Use latches/futures, `AtomicReference`, or thread-safe structures |
| Mockito static mock has no effect on worker | Scoped mock is bound to creating thread | Inject DI port/Clock/factory |
| Multi-thread test always runs sequentially | 1-thread pool or tasks blocked improperly | Provide enough workers and synchronize start gate |
| Test depends on order of independent events | Overly strict `InOrder` | Verify each event or compare sets |
| Test finishes yet JVM does not exit | Executor still has non-daemon threads, workers waiting | Shutdown, release latches, awaitTermination |
| Cancelled future yet worker keeps running | `CompletableFuture.cancel(true)` does not interrupt supplier | Use explicit cancellation protocol; clean up executor |

**Debugging strategy:** determine whether the failure lies in **Arrange** (wrong stub), **submission** (task not scheduled), **execution** (worker threw), **completion** (future incomplete), **visibility** (unsafe state read), or **verification** (test observed at the wrong moment).

## 26. Practice Exercises

Suppose the application has an `AsyncEmailService` sending notifications through an `EmailGateway` and returning `CompletableFuture<SendResult>`. The gateway has:

```java
record EmailRequest(String recipient, String subject) {}
record SendResult(String recipient, boolean accepted) {}

interface EmailGateway {
    boolean send(String recipient, String subject);
}
```

Build `AsyncEmailService` taking `EmailGateway` and `Executor` via constructor. For valid input, the service calls the gateway inside `CompletableFuture.supplyAsync(...)` and returns `SendResult`; invalid input throws `IllegalArgumentException` synchronously.

### Requirements

1. **Test logic with direct executor:** inject `Runnable::run`, stub `send(...)` to return `true`; assert `SendResult` and verify arguments.
2. **Test with real executor:** use `newSingleThreadExecutor`, invoke service, wait on `future.get(5, SECONDS)`; do not use `Thread.sleep`.
3. **Test gateway failure:** stub `thenThrow(new IllegalStateException("SMTP unavailable"))`, await future and assert `ExecutionException.getCause()`.
4. **Test invalid input:** assert `IllegalArgumentException` and verify no gateway calls.
5. **Two latches:** inside a gateway `doAnswer`, call `entered.countDown()` then wait on `release.await(...)`; from the test, verify the future is incomplete after `entered`, and finally release `release` in `finally`.
6. **Mock verification:** compare verifying right after `sendAsync(...)` with verifying after `get(timeout)`. Explain why the first is flaky.
7. **Condition waiting:** if the service only fires a callback instead of returning a future, create an `AtomicReference<SendResult>` and use Awaitility/bounded polling; explain why `ArrayList` is unsuitable when multiple workers write concurrently.
8. **Thread safety:** add a two-worker test using `ready`/`start` latches; check outcomes as **a set**, not enforcing order when two emails are independent.
9. **Cleanup:** ensure the executor is shut down and latches released even when an assertion fails mid-test.
10. **Design:** if you can modify the API, propose returning `CompletionStage<SendResult>` so callers and tests can observe completion/exceptions instead of hard-to-control fire-and-forget.

### Self-Check Questions

- Why is `Future.get(timeout)` better than `Thread.sleep(200)` when a service returns a future?
- Should `CountDownLatch.countDown()` be placed before or after an action for `await()` to prove what the test needs?
- Why does `verify(mock, timeout(...))` not by itself prove the entire workflow finished?
- Does `get(timeout)` throwing `TimeoutException` mean SMTP timed out?
- How do `CompletableFuture.join()` and `get()` differ when a worker throws an error?
- Why must `release` be released inside `finally`?
- Does a test using `Runnable::run` detect multithreaded races?
- When two events are independent, why does `InOrder` easily produce flaky tests?
- Why might `mockStatic(...)` opened on the JUnit thread not apply to a worker thread?

## 27. Checklist Before Delivering an Async Unit Test

1. Does the test run the **real SUT**, mocking/faking I/O dependencies at boundaries?
2. Does the test clearly know **which signal proves work is complete**?
3. Are `Future.get(timeout)`, latches, or bounded condition waits used instead of guessed sleeps?
4. Does the awaited stage cover **the side effects the test intends to verify**?
5. Are **success, rejection, and exceptions** tested individually rather than just `isDone()`?
6. Is `verifyNoInteractions` called only after an appropriate sync point or when the contract guarantees no scheduling?
7. Does `doAnswer` use thread-safe shared state if multiple workers invoke it?
8. Are mocks stubbed **before tasks start** and never reset while workers run?
9. Do executors have clear lifecycles, shut down in `finally`/`@AfterEach`?
10. Do all worker-blocking latches have a **release path even on test failure**?
11. Do concurrency tests have enough workers participating without deadlocking on pool/barrier sizes?
12. Is ordering asserted only when it is a **business contract**?
13. Is a test timeout confused with a business timeout?
14. Are static/constructor mock scopes dependent on threads?
15. Are final results asserted with business data, not merely that Mockito saw a call?

If any item is unclear, add a **meaningful completion signal** to the design before increasing `sleep`s or timeouts. A clean synchronization point usually clarifies responsibilities in both production and test code.

## 28. Summary

**Reliable asynchronous tests must wait for observable completion, not guessed durations.** `Future.get(timeout, unit)` fits when the SUT returns a result; `CountDownLatch` fits when controlling start/resume checkpoints; bounded condition waits fit when the API exposes no completion handle. `Mockito.verify(timeout(...))` helps for eventually observable interactions, yet does not replace waiting on the entire workflow.

Separate business logic tests using a **direct executor** from scheduling/concurrency tests using real workers, check exceptions surfaced by futures, guarantee happens-before when reading state, and always clean up executors and release latches. Combined with just-enough Mockito stubbing and verification on the **real SUT**, these practices help test suites catch real async bugs with minimal sensitivity to machine speed or CI scheduling.
