# Mocking CompletableFuture in Succeeded, Failed, or Pending States

In the **Asynchronous and Multithreaded** chapter of module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, we continue using test doubles and Mockito to isolate dependencies in Java unit tests. When a collaborator does not return a result immediately and instead returns a `CompletableFuture<T>`, the test must control **not only the returned value**, but also **the completion state and timing**. The three most important scenarios are: a future already completed successfully, one completed with an error, and **one still pending**.

A common mistake is calling `Thread.sleep(...)` hoping the task has run, and then calling `verify(...)`. Tests written this way can fail randomly when CI is slow, pass falsely when the callback hasn't run, or hang when `join()` waits on a future that never completes. A much more reliable approach is to let **Mockito mock the dependency port**, while **`CompletableFuture` is a real object controlled by the test**: `completedFuture(...)`, `failedFuture(...)`, or `new CompletableFuture<>()` followed by calling `complete(...)`/`completeExceptionally(...)` at the right moment.

> **Principle:** simulate *the collaborator returning a future*; there is no need to simulate *the internal mechanics of a future*. Inspect the state before completion; actively complete the future; and only then assert the SUT's outcome and interactions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the three primary states of `CompletableFuture` and choose how to construct test data accordingly.
2. Stub a method returning `CompletableFuture<T>` with Mockito without spawning threads or opening external connections.
3. Use `complete(...)` and `completeExceptionally(...)` to verify asynchronous responses and **the absence of side effects while the future is still pending**.
4. Distinguish errors **thrown synchronously when invoking the method** from futures that **complete exceptionally**; understand `CompletionException`, `ExecutionException`, and `CancellationException`.
5. Write JUnit 5 tests for success, rejection, failure, pending, cancellation, and callback-error branches.
6. Know when a controllable executor is needed, why not to rely on `Thread.sleep`, and when `verify(timeout(...))` is only a bounded wait tool rather than a replacement for proper synchronization.
7. Choose just-enough assertions and verifications, avoiding coupling to thread counts, scheduling order, or internal helpers.

## 2. The Three States to Simulate

`CompletableFuture<T>` is a Java object carrying a **result that will become available in the future**. An incomplete future can transition to normal completion, exceptional completion, or cancellation. Terminal states do not revert to pending.

| Scenario | Construction in Java 17 tests | `isDone()` | `join()` |
| --- | --- | --- | --- |
| **Success** | `CompletableFuture.completedFuture(value)` | `true` | Returns `value`. |
| **Failure** | `CompletableFuture.failedFuture(error)` | `true` | Typically throws `CompletionException` containing cause `error`. |
| **Pending** | `new CompletableFuture<T>()` | `false` | **Blocks the thread** until completed; do not call carelessly. |
| **Cancelled** | `pending.cancel(true)` | `true` | On the cancelled future itself, throws `CancellationException`. |

`completedFuture` and `failedFuture` create **already-terminated** futures without requiring a real thread to run. `new CompletableFuture<>()` creates a pending future that the test can trigger itself:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> pending = new CompletableFuture<>();

// Initially: pending.isDone() == false.
pending.complete("READY");

// From here on: pending.isDone() == true and pending.join() == "READY".
```

Or make it fail:

```java
CompletableFuture<String> pending = new CompletableFuture<>();

pending.completeExceptionally(
        new IllegalStateException("Remote dependency failed"));
```

`complete(...)` and `completeExceptionally(...)` return a `boolean` indicating whether the operation **actually transitioned the future from incomplete to a terminal state**. Once a future has completed, subsequent completion attempts normally do not alter the already-set outcome.

### Lifecycle Illustration

```mermaid
flowchart TD
    A["Incomplete future"] -->|"complete(value)"| B["Completed successfully"]
    A -->|"completeExceptionally(error)"| C["Completed exceptionally"]
    A -->|"cancel(...)"| D["Cancelled"]
    B --> E["Dependent stages are triggered"]
    C --> F["Dependent stages transition to failure<br/>or are handled via handle/exceptionally"]
    D --> G["Dependent stages may complete exceptionally"]
```

**Important:** `isDone() == true` is not enough to prove success. You must distinguish `isCompletedExceptionally()`, `isCancelled()`, and the contract-defined value or exception. A stage created by `thenApply(...)` has **its own state**; it can still be pending or fail due to its callback even if the source future succeeded.

## 3. Mockito Should Mock the Dependency, Not `CompletableFuture` Itself

Suppose we have an interface for reserving inventory:

```java
interface ReservationGateway {
    CompletableFuture<Reservation> reserve(
            String orderId, int quantity);
}
```

The clean choice is to **mock `ReservationGateway`**, and return a real future:

```java
ReservationGateway gateway = mock(ReservationGateway.class);

when(gateway.reserve("ORD-1", 2))
        .thenReturn(CompletableFuture.completedFuture(
                new Reservation("RES-1", true)));
```

Benefits:

- Mockito handles **stubbing** and recording the `reserve(...)` interaction.
- Real Java `CompletableFuture` handles completion, invoking callbacks, and error propagation.
- The test does not have to stub `CompletableFuture`'s own methods like `thenApply`, `join`, or `isDone`.
- It is easy to inspect the **incomplete state** and decide exactly when callbacks fire.

**Avoid writing by default:**

```java
// Anti-pattern: usually creates a broken fake future.
CompletableFuture<Reservation> future =
        mock(CompletableFuture.class);

// Without stubbing dozens of methods such as thenApply(...),
// code using this future easily receives null or unrealistic behavior.
```

In this anti-pattern, Mockito can return default values (`null`) for `thenApply(...)` instead of a real stage. That causes the test to check **how you configured the `CompletableFuture` mock**, rather than how the SUT uses an actual completion pipeline.

### Three Common Stub Patterns

```java
// 1. Already completed successfully:
when(gateway.reserve("ORD-1", 2))
        .thenReturn(CompletableFuture.completedFuture(
                new Reservation("RES-1", true)));

// 2. Already completed with an error:
when(gateway.reserve("ORD-2", 2))
        .thenReturn(CompletableFuture.failedFuture(
                new IllegalStateException("Gateway unavailable")));

// 3. Pending, controlled by the test:
CompletableFuture<Reservation> pending = new CompletableFuture<>();

when(gateway.reserve("ORD-3", 2))
        .thenReturn(pending);
```

These are illustrative stubbing snippets; place them in **separate tests** rather than putting all stubs in `@BeforeEach`. With `MockitoExtension` in strict stubbing mode, unused stubs can trigger `UnnecessaryStubbingException`. Configuring just the single scenario needed inside the relevant test is clearer and less error-prone.

## 4. Business Example: Confirming an Order After Successful Reservation

We build a **real SUT** named `OrderConfirmationService`. It calls the gateway to reserve inventory, and only then publishes a confirmation event if the reservation succeeded. The SUT must not publish an event before a result arrives, when the gateway fails, or when the quantity is rejected.

**Business contract:**

1. `orderId` must be non-null/non-blank; `quantity` must be greater than 0. Invalid input is represented as a **failed future**, rather than thrown directly from `confirm(...)`.
2. For valid input, the SUT calls `ReservationGateway.reserve(orderId, quantity)` exactly once.
3. While the gateway future is incomplete, the result future must also remain incomplete; **`OrderConfirmed` must not be published yet**.
4. When the gateway returns `Reservation(accepted = true)`, the SUT publishes `OrderConfirmed` with the matching order ID, reservation ID, and timestamp from `Clock`; then it returns `Confirmation`.
5. When the gateway returns `accepted = false`, the result future fails with `ReservationRejectedException` and does not publish a confirmation event.
6. When the gateway completes with an error, the result future propagates the error; no event is published.
7. If the publisher throws synchronously inside the callback, the result stage must complete exceptionally. The test **does not infer** whether a real broker received the event.

Diagram:

```mermaid
flowchart TD
    S["confirm(orderId, quantity)"] --> V{"Valid input?"}
    V -->|No| F["failedFuture(IllegalArgumentException)"]
    V -->|Yes| R["Gateway reserve() -> CompletableFuture"]
    R --> P{"Gateway future state"}
    P -->|Pending| W["Result pending<br/>do not publish"]
    P -->|Failed| X["Result failed<br/>do not publish"]
    P -->|Success| A{"Reservation accepted?"}
    A -->|No| J["Result failed<br/>ReservationRejectedException"]
    A -->|Yes| E["Publisher.publish(event)<br/>inside thenApply callback"]
    E --> C["Confirmation succeeded"]
```

### Java 17 Production Code

Place these types into separate Java files in the same package in a real project. They are shown together here for readability:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.concurrent.CompletableFuture;

record Reservation(String reservationId, boolean accepted) {}

record OrderConfirmed(
        String orderId,
        String reservationId,
        Instant confirmedAt) {}

record Confirmation(
        String orderId,
        String reservationId,
        Instant confirmedAt) {}

interface ReservationGateway {
    CompletableFuture<Reservation> reserve(
            String orderId, int quantity);
}

interface ConfirmationPublisher {
    void publish(OrderConfirmed event);
}

final class ReservationRejectedException extends RuntimeException {
    ReservationRejectedException(String message) {
        super(message);
    }
}

final class OrderConfirmationService {
    private final ReservationGateway gateway;
    private final ConfirmationPublisher publisher;
    private final Clock clock;

    OrderConfirmationService(
            ReservationGateway gateway,
            ConfirmationPublisher publisher,
            Clock clock) {
        this.gateway = gateway;
        this.publisher = publisher;
        this.clock = clock;
    }

    CompletableFuture<Confirmation> confirm(
            String orderId, int quantity) {

        if (orderId == null || orderId.isBlank() || quantity <= 0) {
            return CompletableFuture.failedFuture(
                    new IllegalArgumentException("Invalid order"));
        }

        CompletableFuture<Reservation> source =
                gateway.reserve(orderId, quantity);

        // Do not call join() or get() here: remain non-blocking.
        return source.thenApply(reservation -> {
            if (!reservation.accepted()) {
                throw new ReservationRejectedException(
                        "Reservation rejected");
            }

            Instant now = Instant.now(clock);
            publisher.publish(new OrderConfirmed(
                    orderId, reservation.reservationId(), now));

            return new Confirmation(
                    orderId, reservation.reservationId(), now);
        });
    }
}
```

**Notable design points:**

- `ReservationGateway` is a mocked **collaborator**; `OrderConfirmationService` runs real code.
- `Reservation`, `Confirmation`, and `OrderConfirmed` are **real data records**, suitable for value-based `equals` assertions.
- `Clock.fixed(...)` lets the test determine timestamps without static-mocking `Instant.now()`.
- The SUT uses `thenApply(...)`; if the source future is pending, the callback has not run and `confirm` returns a pending result future.
- If the source future is already completed, the callback **can run immediately during `thenApply`**. "An API returning a future" does not mean "guaranteed to run on another thread."
- The example assumes the gateway obeys the contract of **never returning a `null` future** and returning a valid `Reservation` on normal completion. If a collaborator can violate that contract, a dedicated handling strategy is needed.

`thenApply` is a transformation stage and does not force creating a new thread. If you want execution forced onto an executor, you can use `thenApplyAsync(..., executor)`; in that case, tests must control the scheduling or await completion per contract.

## 5. Complete Test Class: Succeeded, Failed, and Pending

The example uses JUnit Jupiter, `mockito-core`, `mockito-junit-jupiter`, and Java 17. `OrderConfirmationServiceTest.java` lives in the same package as the production code from section 4.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class OrderConfirmationServiceTest {
    private static final Instant FIXED_NOW =
            Instant.parse("2026-11-05T08:30:00Z");

    @Mock ReservationGateway gateway;
    @Mock ConfirmationPublisher publisher;

    private OrderConfirmationService sut;

    @BeforeEach
    void setUp() {
        Clock clock = Clock.fixed(FIXED_NOW, ZoneOffset.UTC);
        sut = new OrderConfirmationService(gateway, publisher, clock);
    }

    @Test
    void completedGatewayFutureProducesConfirmationAndEvent() {
        // Arrange: a real future already completed successfully.
        when(gateway.reserve("ORD-1", 2))
                .thenReturn(CompletableFuture.completedFuture(
                        new Reservation("RES-1", true)));

        // Act
        CompletableFuture<Confirmation> result =
                sut.confirm("ORD-1", 2);

        // Assert: non-async thenApply with an already-completed source,
        // so the result stage is already done in this example.
        assertTrue(result.isDone());
        assertEquals(
                new Confirmation("ORD-1", "RES-1", FIXED_NOW),
                result.join());

        verify(gateway).reserve("ORD-1", 2);
        verify(publisher).publish(
                new OrderConfirmed("ORD-1", "RES-1", FIXED_NOW));
    }

    @Test
    void failedGatewayFuturePropagatesCauseWithoutPublishing() {
        IllegalStateException failure =
                new IllegalStateException("Inventory unavailable");

        when(gateway.reserve("ORD-2", 2))
                .thenReturn(CompletableFuture.failedFuture(failure));

        CompletableFuture<Confirmation> result =
                sut.confirm("ORD-2", 2);

        assertTrue(result.isCompletedExceptionally());

        CompletionException thrown = assertThrows(
                CompletionException.class, () -> result.join());
        assertSame(failure, thrown.getCause());

        verify(gateway).reserve("ORD-2", 2);
        verifyNoInteractions(publisher);
    }

    @Test
    void pendingFutureDoesNotPublishUntilCompletedSuccessfully() {
        CompletableFuture<Reservation> pending =
                new CompletableFuture<>();

        when(gateway.reserve("ORD-3", 2)).thenReturn(pending);

        CompletableFuture<Confirmation> result =
                sut.confirm("ORD-3", 2);

        // Before source completion:
        assertFalse(pending.isDone());
        assertFalse(result.isDone());
        verify(gateway).reserve("ORD-3", 2);
        verifyNoInteractions(publisher);

        // Test actively triggers completion, no sleep.
        assertTrue(pending.complete(new Reservation("RES-3", true)));

        // Regular thenApply executes during completion.
        assertEquals(
                new Confirmation("ORD-3", "RES-3", FIXED_NOW),
                result.join());
        verify(publisher).publish(
                new OrderConfirmed("ORD-3", "RES-3", FIXED_NOW));
    }

    @Test
    void pendingFutureMayCompleteExceptionallyLater() {
        CompletableFuture<Reservation> pending =
                new CompletableFuture<>();
        when(gateway.reserve("ORD-4", 1)).thenReturn(pending);

        CompletableFuture<Confirmation> result =
                sut.confirm("ORD-4", 1);

        assertFalse(result.isDone());
        verifyNoInteractions(publisher);

        IllegalStateException failure =
                new IllegalStateException("Gateway disconnected");
        assertTrue(pending.completeExceptionally(failure));

        CompletionException thrown = assertThrows(
                CompletionException.class, () -> result.join());
        assertSame(failure, thrown.getCause());
        verifyNoInteractions(publisher);
    }

    @Test
    void unsuccessfulReservationFailsWithoutPublishing() {
        when(gateway.reserve("ORD-5", 1))
                .thenReturn(CompletableFuture.completedFuture(
                        new Reservation("RES-5", false)));

        CompletableFuture<Confirmation> result =
                sut.confirm("ORD-5", 1);

        CompletionException thrown = assertThrows(
                CompletionException.class, () -> result.join());

        assertTrue(
                thrown.getCause() instanceof ReservationRejectedException);
        assertEquals("Reservation rejected",
                thrown.getCause().getMessage());
        verify(gateway).reserve("ORD-5", 1);
        verifyNoInteractions(publisher);
    }

    @Test
    void publisherExceptionFailsDependentStage() {
        when(gateway.reserve("ORD-6", 2))
                .thenReturn(CompletableFuture.completedFuture(
                        new Reservation("RES-6", true)));

        OrderConfirmed expectedEvent =
                new OrderConfirmed("ORD-6", "RES-6", FIXED_NOW);

        // publish is void, so use doThrow.
        IllegalStateException publishFailure =
                new IllegalStateException("Publisher unavailable");
        doThrow(publishFailure)
                .when(publisher).publish(expectedEvent);

        CompletableFuture<Confirmation> result =
                sut.confirm("ORD-6", 2);

        CompletionException thrown = assertThrows(
                CompletionException.class, () -> result.join());
        assertSame(publishFailure, thrown.getCause());

        verify(gateway).reserve("ORD-6", 2);
        verify(publisher).publish(expectedEvent);
    }

    @Test
    void invalidInputReturnsFailedFutureWithoutCallingDependencies() {
        CompletableFuture<Confirmation> result =
                sut.confirm(" ", 2);

        // API contract chooses a failed future, not a direct throw.
        CompletionException thrown = assertThrows(
                CompletionException.class, () -> result.join());
        assertTrue(
                thrown.getCause() instanceof IllegalArgumentException);
        assertEquals("Invalid order", thrown.getCause().getMessage());

        verifyNoInteractions(gateway, publisher);
    }

    @Test
    void cancellingSourceFailsDependentStageWithoutPublishing() {
        CompletableFuture<Reservation> pending =
                new CompletableFuture<>();
        when(gateway.reserve("ORD-7", 1)).thenReturn(pending);

        CompletableFuture<Confirmation> result =
                sut.confirm("ORD-7", 1);

        assertTrue(pending.cancel(true));
        assertTrue(pending.isCancelled());

        // Source future is cancelled; dependent thenApply stage fails.
        CompletionException thrown = assertThrows(
                CompletionException.class, () -> result.join());
        assertTrue(thrown.getCause() instanceof CancellationException);
        verifyNoInteractions(publisher);
    }
}
```

These tests use **real futures**, so `thenApply` and failure propagation are executed by Java's real implementation. Each test gets its own mock collaborators managed by `MockitoExtension`, without shared static mocks or leftover state from previous runs.

### From a Business Perspective, What Do These Eight Cases Prove?

| Case | Future returned by mock gateway | Key assertion |
| --- | --- | --- |
| Immediate success | `completedFuture(accepted=true)` | Correct confirmation, publisher receives expected event. |
| Immediate failure | `failedFuture(error)` | Result future fails, nothing published. |
| Pending then success | `new CompletableFuture<>()` → `complete(value)` | No publish beforehand; confirmation and event afterward. |
| Pending then failure | `new CompletableFuture<>()` → `completeExceptionally(error)` | Error propagates, nothing published. |
| Gateway returns rejection | `completedFuture(accepted=false)` | SUT turns result into business error, nothing published. |
| Publisher throws | `completedFuture(accepted=true)` + `doThrow` | Callback fails; result future fails. |
| Invalid input | Gateway not called | Returns failed future with validation cause; no I/O. |
| Source cancelled | `new CompletableFuture<>()` → `cancel(true)` | Dependent stage fails, nothing published. |

In the pending case, **`verifyNoInteractions(publisher)` before `complete`** only asserts that no event has been published *up to that point*. It is **not** a guarantee that "the publisher will never be called": the test itself proceeds to call `complete(...)` and then expects it to be called.

## 6. Simulating an Already-Completed Successful Future

The simplest syntax:

```java
when(gateway.reserve("ORD-1", 2))
        .thenReturn(CompletableFuture.completedFuture(
                new Reservation("RES-1", true)));
```

The SUT calls the gateway and receives an already-available result. In this example using non-`Async` `thenApply`, the callback can run as soon as the stage is attached. Therefore, the test should check **values and side effects**, not assert that "there must be a new thread."

This is also why unit tests with already-completed futures are very fast: they require neither an executor nor wall-clock time. However, they **do not catch** bugs that only appear when the future is still pending or completes after the SUT returns. Hence, separate pending test cases are needed.

### Do Not Merely Stub a Result and Assert Against the Stub Itself

```java
// Low educational value: the test only calls the mock directly and reads what it stubbed.
CompletableFuture<Reservation> value =
        gateway.reserve("ORD-1", 2);
assertEquals("RES-1", value.join().reservationId());
```

This assertion does not test `OrderConfirmationService` logic at all. In a valuable unit test, **Act must invoke the real SUT** and assert how the SUT transforms the gateway result into a confirmation/event.

## 7. Simulating a Failed Future and Distinguishing Synchronous Errors

A method returning `CompletableFuture<T>` can fail in at least two different ways:

**Way A — The method returns a future already completed with an error:**

```java
IllegalStateException failure =
        new IllegalStateException("Gateway unavailable");

when(gateway.reserve("ORD-2", 2))
        .thenReturn(CompletableFuture.failedFuture(failure));

CompletableFuture<Confirmation> result =
        sut.confirm("ORD-2", 2);

// confirm() returns a future; the error surfaces on join().
CompletionException error = assertThrows(
        CompletionException.class, () -> result.join());
assertSame(failure, error.getCause());
```

**Way B — The collaborator method itself throws immediately when called:**

```java
when(gateway.reserve("ORD-2", 2))
        .thenThrow(new IllegalStateException("Synchronous failure"));

// With the SUT in section 4, reserve(...) throws before any source future
// is returned, so confirm(...) also throws directly:
assertThrows(IllegalStateException.class,
        () -> sut.confirm("ORD-2", 2));
```

These two snippets are **alternative scenarios**, not to be combined in the same test. The difference affects the contract:

- `failedFuture`: the method returns normally with a **failed** future; the caller inspects the future/stage.
- `thenThrow`: no future exists yet; the exception propagates directly up the call stack unless the SUT catches and converts it.
- If an API promises to **always return a future**, it must decide whether to catch synchronous collaborator errors and convert them into failed futures. The production example in section 4 only converts input validation into a failed future; it **does not catch** unexpected synchronous exceptions thrown by the gateway.

Do not use `thenThrow(...)` to test an **asynchronous completion failure** branch if the collaborator's contract is to report errors via the future. That could make you test **a different code path** from reality.

### `join()`, `get()`, and Exceptions Have Different Shapes

| How to read result | Succeeded future | Exceptionally completed future | Pending future |
| --- | --- | --- | --- |
| `join()` | Returns value. | Usually throws `CompletionException`, cause in `getCause()`. | Waits **with no default timeout**. |
| `get()` | Returns value. | Throws `ExecutionException`, cause in `getCause()`; also declares `InterruptedException`. | Waits **with no default timeout**. |
| `get(timeout, unit)` | Returns value. | `ExecutionException` if failed. | Can throw `TimeoutException` if incomplete after wait. |
| `getNow(fallback)` | Returns value. | May throw `CompletionException`. | Returns `fallback`; non-blocking. |

When calling `join()` **directly on a cancelled future**, Java throws `CancellationException`. For a **dependent stage** from `thenApply`, source cancellation typically completes the dependent exceptionally, and `dependent.join()` can throw `CompletionException` with `CancellationException` as its cause, as seen in the full test class.

Do not write `assertThrows(IllegalStateException.class, result::join)` for a future failed with `IllegalStateException`: you normally need to check `CompletionException` **and** `getCause()`. Assert exception types at the proper abstraction level without swallowing the root cause.

## 8. Pending Future: Controlling Exactly When Callbacks Run

This is central when testing asynchronous workflows. A test using only `completedFuture` does not prove the SUT **waits for the right moment** before emitting an event. You need to create a pending future:

```java
CompletableFuture<Reservation> pending = new CompletableFuture<>();
when(gateway.reserve("ORD-3", 2)).thenReturn(pending);

CompletableFuture<Confirmation> result =
        sut.confirm("ORD-3", 2);

// No result from gateway yet.
assertFalse(result.isDone());
verifyNoInteractions(publisher);

// Only now does the gateway "respond".
pending.complete(new Reservation("RES-3", true));

assertEquals(
        new Confirmation("ORD-3", "RES-3", FIXED_NOW),
        result.join());
verify(publisher).publish(
        new OrderConfirmed("ORD-3", "RES-3", FIXED_NOW));
```

Here `FIXED_NOW` and `sut`/mocks are initialized just as in the full test class. Calling `pending.complete(...)` **is the deterministic synchronization signal**. There is no need to sleep 100ms waiting for the "gateway" because there is no real gateway.

### Pending Then Failed

```java
CompletableFuture<Reservation> pending = new CompletableFuture<>();
when(gateway.reserve("ORD-4", 1)).thenReturn(pending);

CompletableFuture<Confirmation> result = sut.confirm("ORD-4", 1);

assertFalse(result.isDone());
verifyNoInteractions(publisher);

pending.completeExceptionally(
        new IllegalStateException("Inventory timeout"));

assertThrows(CompletionException.class, () -> result.join());
verifyNoInteractions(publisher);
```

In the full test, we also check `thrown.getCause()` so we do not mistake a timeout error for a validation error or a `NullPointerException` caused by an SUT bug.

### Checking Time Bounds Without Blocking Forever

When a future is **intentionally still pending**, **do not call `join()`** just to verify it is waiting: the test thread will block until something completes it. Use `assertFalse(result.isDone())` instead. If you must await a real task that may complete from another thread, use a bounded wait such as `get(timeout, unit)`, but do not turn short timeouts into a benchmark of machine/CI speed.

If you want to test business-level timeouts, inject a **controllable clock/scheduler/timer abstraction** or test the timeout component separately. Swapping `Clock` alone does not control internal timers of `CompletableFuture.orTimeout(...)`; those timeout APIs rely on the library's real scheduling mechanism.

## 9. Completing the Source Does Not Mean Every Callback Always Runs on Another Thread

The name `CompletableFuture` often leads learners to think all callbacks run "in the background." In reality, it depends on the operator:

| Operator | Meaning | What to watch out for in tests |
| --- | --- | --- |
| `thenApply(fn)` | Transforms result when source succeeds. | Can run immediately on the thread attaching the stage or the thread completing the source. |
| `thenApplyAsync(fn)` | Schedules callback asynchronously on the default executor. | Introduces scheduling; do not assume the test thread is the callback thread. |
| `thenApplyAsync(fn, executor)` | Schedules via the specified executor. | **A controllable executor can be injected**. |
| `thenCompose(fn)` | Chains another operation returning a future/stage, avoiding nested futures. | Result awaits the next stage as well; suited for async publishers. |
| `handle((value, error) -> ...)` | Handles both success and failure. | Can turn an error into a success; must test the fallback contract. |
| `exceptionally(error -> ...)` | Deliberate recovery on error. | If returning a fallback, the result future can succeed even when source failed. |
| `whenComplete((value, error) -> ...)` | Observes completion for side effects. | Does not alter the result by default, though the callback can throw. |

**Important example:** in `OrderConfirmationService`, `publisher.publish(...)` sits inside `thenApply`, without `Async`. When the test runs `pending.complete(reservation)` on the test thread, the callback can execute right inside that `complete(...)` call. For code using `thenApplyAsync` on a separate executor, `complete(...)` may **only enqueue the work**; you must wait or advance the executor before calling `verify(publisher)`.

Do not rely on `Thread.currentThread().getName()` as part of the contract unless the business requirement specifies a particular executor/thread.

## 10. When Scheduling Control Is Needed: A Manual Executor in Tests

One way to test scheduled callbacks is to supply a controllable `Executor`. The pattern below uses no `Thread.sleep`, creates no worker threads, and lets the test decide **when runnables actually run**.

```java
import java.util.ArrayDeque;
import java.util.Queue;
import java.util.concurrent.Executor;

final class ManualExecutor implements Executor {
    private final Queue<Runnable> tasks = new ArrayDeque<>();

    @Override
    public void execute(Runnable task) {
        tasks.add(task);
    }

    int queuedTasks() {
        return tasks.size();
    }

    void runAll() {
        Runnable task;
        while ((task = tasks.poll()) != null) {
            task.run();
        }
    }
}
```

Standalone JUnit 5 test:

```java
import java.util.concurrent.CompletableFuture;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ManualExecutorTest {
    @Test
    void asyncCallbackRunsOnlyWhenExecutorIsAdvanced() {
        ManualExecutor executor = new ManualExecutor();
        CompletableFuture<String> source = new CompletableFuture<>();

        CompletableFuture<String> mapped =
                source.thenApplyAsync(String::toUpperCase, executor);

        // Completing the source only enqueues the callback onto the controlled executor.
        assertTrue(source.complete("ready"));
        assertFalse(mapped.isDone());
        assertEquals(1, executor.queuedTasks());

        // Actively execute the queued tasks.
        executor.runAll();

        assertTrue(mapped.isDone());
        assertEquals("READY", mapped.join());
    }
}
```

This example tests **the scheduling semantics of a sample stage**. When applied to a real SUT, inject the executor via constructor or an execution abstraction, then assert outputs/side effects after `runAll()`. There is no need to verify every `execute(...)` call on the executor unless that itself is a contract to protect.

**Limitation:** this `ManualExecutor` runs tasks on the test thread and does not prove thread safety, race freedom, visibility, or production executor behavior. It lets you test **phase ordering** deterministically. True thread-safety requirements still need appropriate concurrency/integration tests.

### Is a Direct Executor "Real Async"?

You can use `Executor direct = Runnable::run;` in tests to eliminate non-determinism and run tasks immediately on the current thread. That is a **test executor**, not representative of a production executor. If you need to prove a callback **has not run yet** before the executor is triggered, `ManualExecutor` is more useful than a direct executor.

## 11. Verify Only After the Future Reaches the Appropriate State

For incomplete tasks, assertion order matters:

```mermaid
flowchart TD
    A["Stub gateway to return pending future"] --> B["Invoke SUT"]
    B --> C["Assert result is not done"]
    C --> D["Verify not yet published"]
    D --> E["Test calls complete or completeExceptionally"]
    E --> F["Await/check completion in a controlled way"]
    F --> G["Assert result and verify business interactions"]
```

Common mistakes:

**Mistake A — Verifying too early and blaming the SUT for not publishing:**

```java
CompletableFuture<Reservation> pending = new CompletableFuture<>();
when(gateway.reserve("ORD-X", 1)).thenReturn(pending);

sut.confirm("ORD-X", 1);

// No reservation yet; not publishing is the right behavior here.
verifyNoInteractions(publisher);
```

This snippet only checks the intermediate state. You must add a case completing the future if the contract requires publishing upon success.

**Mistake B — Using `Thread.sleep` to wait for callbacks:**

```java
// Avoid:
// Thread.sleep(200);
// verify(publisher).publish(expectedEvent);
```

200ms is not a business signal. The test can be disrupted by CPU load or executor scheduling. Use `pending.complete(...)` + stage completion, or a controllable scheduler/executor.

**Mistake C — Treating `verify(timeout(...))` as proof of liveness:**

Mockito provides `verify(mock, timeout(ms))` to **wait up to a bound** for an interaction to appear. This API is occasionally useful for code whose scheduler you do not control, but it does not replace awaiting **the future representing the business outcome**, and can make tests slow or sensitive to CI load.

If the SUT returns `CompletableFuture<Confirmation> result`, prefer **awaiting or controlling `result` completion** before calling `verify`. For pending cases, do not use `timeout` as a way to fake completion: it does not make a future complete.

### Mockito Verification and Asynchronous Boundaries

`verify(publisher).publish(event)` after `result` succeeds proves that the publisher call made by the SUT in its pipeline occurred. It **does not prove** the message was received by a broker if the publisher is just a mock, nor that an out-of-process consumer processed it. Likewise, `verifyNoInteractions(publisher)` after a failed future only protects the SUT boundary in that scenario.

## 12. Cancellation Differs from Timeout and Business Rejection

`cancel(true)` on a `CompletableFuture` has the semantics of **completing the future with cancellation**. In `CompletableFuture`'s implementation, the `mayInterruptIfRunning` parameter **carries no guarantee of interrupting a running worker thread** in the way newcomers might expect from other `Future` APIs.

For example:

```java
CompletableFuture<Reservation> pending = new CompletableFuture<>();
CompletableFuture<String> dependent =
        pending.thenApply(Reservation::reservationId);

pending.cancel(true);

assertTrue(pending.isCancelled());
assertTrue(dependent.isCompletedExceptionally());
```

If you call `pending.join()`, you get `CancellationException` directly. For `dependent`, you usually get `CompletionException` wrapping `CancellationException` on `join()`, as shown in the full test. Tests must therefore specify whether they are **inspecting the source future or a dependent stage**.

**Do not conflate:**

- **Cancellation:** cancelling at the future API level; does not automatically mean external processing stopped.
- **Timeout:** a wait/scheduling time limit was exceeded; does not guarantee the remote request did not finish.
- **Gateway failure:** the API reported a specific error; the contract decides whether to retry or fail.
- **Reservation rejected:** business logic explicitly rejected even though the gateway future **completed normally** with `accepted=false`.

Distinguishing these clearly helps pick the right tool among `failedFuture`, `completeExceptionally`, `cancel`, or concrete business return values.

## 13. Error Contracts: Do Not Accidentally Swallow Errors with `exceptionally`

Error-recovery callback example:

```java
CompletableFuture<String> source =
        CompletableFuture.failedFuture(
                new IllegalStateException("Unavailable"));

CompletableFuture<String> recovered =
        source.exceptionally(error -> "FALLBACK");

assertEquals("FALLBACK", recovered.join());
```

Here the source failed, yet the new future **completes successfully** because the callback returned a fallback. This is valid if the contract allows it. However, a test that only checks no exception was thrown might miss the application using a fallback against policy.

With `handle((value, error) -> ...)`, the callback runs on both success and failure paths. If the SUT maps errors to a result state such as `OrderStatus.PENDING_RETRY`, write tests with explicit expected data and verify that **`OrderConfirmed` is not emitted** without a successful reservation.

### `thenCompose` When the Next Step Is Also Asynchronous

In the main SUT, `ConfirmationPublisher.publish(...)` is `void` so the exercise focuses on the gateway's future. If a real publisher returns `CompletionStage<SendAck>`, use a pipeline capable of awaiting the second step:

```java
import java.util.concurrent.CompletionStage;

record SendAck(String brokerRecordId) {}

interface AsyncConfirmationPublisher {
    CompletionStage<SendAck> publish(OrderConfirmed event);
}

// Snippet inside a method returning CompletionStage<SendAck>
// given source is CompletableFuture<Reservation>.
return source.thenCompose(reservation -> {
    OrderConfirmed event = new OrderConfirmed(
            orderId, reservation.reservationId(), Instant.now(clock));
    return asyncPublisher.publish(event);
});
```

This is an **alternative design snippet**, not code to paste directly into `OrderConfirmationService` in section 4 since that class uses a `void` publisher interface. `thenCompose` chains dependent stages, avoiding nested `CompletableFuture<CompletableFuture<T>>`. The SUT then needs separate tests for the publisher's future in all three states (success, failed, pending) if the contract requires awaiting the ack.

A `SendAck` only means what the adapter contract defines; it may prove the broker acknowledged at some level, **not by itself that a consumer processed it**.

## 14. Test Doubles for Async Code: Choosing the Right Type

In unit tests, the **role** of a test double drives the choice, not the library name:

| Subject | Choice | Why |
| --- | --- | --- |
| `ReservationGateway` with I/O | Mockito `@Mock` | Isolates network/DB, stubs returning futures in controlled states. |
| `CompletableFuture<Reservation>` returned by gateway | **Real future** | Uses real Java semantics and controlled completion. |
| `ConfirmationPublisher` with I/O | Mockito `@Mock` | Verifies events without sending real messages. |
| `Reservation`/`Confirmation`/`OrderConfirmed` | Real records | Value-based equality, no need to mock DTOs. |
| `Clock` | `Clock.fixed(...)` | Deterministic time without static mocking. |
| Executor if `thenApplyAsync` is used | Manual/direct executor in unit tests | Controls when tasks run, avoiding sleeps. |
| Gateway with complex stateful simulation | Dedicated in-memory fake | Makes sense if multiple requests need stateful response logic. |
| Spy on a real network client | **Avoid by default** | A spy may invoke real methods and cause unintended side effects. |

One `@Mock ReservationGateway` serves both as a **stub** via `thenReturn(pending)` and as a **mock/test spy** via `verify(gateway).reserve(...)`. There is no need for `Mockito.spy(realGateway)` just to record interactions.

### When Is `ArgumentCaptor` Needed?

If the SUT constructs a complex request object and passes it to the gateway, `ArgumentCaptor<Request>` is helpful for inspecting the sent payload. In our current example, the gateway takes `String orderId` and `int quantity`, so `verify(gateway).reserve("ORD-3", 2)` is shorter and clearer. Only use a captor when the contract involves objects with multiple fields or relationships to inspect; do not add machinery that adds no assertion value.

## 15. Pitfalls That Make Tests Hang or Flake

| Symptom | Common cause | Fix |
| --- | --- | --- |
| Test hangs on `result.join()` | Future is incomplete and nobody completes it. | Assert `assertFalse(isDone())` before completion; actively call `complete(...)`. |
| SUT throws `NullPointerException` on `thenApply` | Unstubbed gateway mock method returns `null` by default. | Stub the exact invocation, check matchers/arguments, never return a `null` future. |
| `verify(publisher)` fails intermittently | Callback runs on an executor the test didn't properly await. | Await the result future or use a manual executor. |
| `verifyNoInteractions` passes too early | Future is still pending; callback hasn't run yet. | Check again after completion per contract. |
| Test suite only uses `completedFuture`, missing pending bugs | Intermediate state is never tested. | Add pending-future tests completing both successfully and exceptionally. |
| Using `thenThrow` instead of `failedFuture` | Tests synchronous throw instead of a failed future. | Match the failure mode defined by the API contract. |
| `assertThrows(IllegalStateException, result::join)` fails | `join()` wraps the error in `CompletionException`. | Assert the wrapper and `getCause()`. |
| `cancel(true)` yet network stays active | `CompletableFuture` cancellation does not guarantee interrupting I/O. | Design an explicit cancellation protocol for the adapter if needed. |
| Tests use millisecond timeouts on CI | Dependent on scheduling/wall-clock time. | Control completion/scheduler; use reasonable budgets in integration tests. |
| Stubbing all cases in `@BeforeEach` | Many stubs go unused; strictness raises errors. | Stub per test case instead of sprinkling `lenient()`. |
| Test calls `reset(mock)` while task is running | Clears invocations/stubs mid-callback, causing races. | Complete/synchronize first; create fresh mocks per test. |
| Mocking `CompletableFuture` itself and its methods | Real completion semantics don't run; easily returns `null`. | Return real Java futures from mock collaborators. |
| Asserting thread names or non-business callback counts | Couples test to scheduler internals. | Assert outcomes, states, and meaningful side effects. |

### Notes on Mutable State and Multithreading

Mockito can record interactions from different threads, but **re-stubbing, resetting, or calling `clearInvocations` while threads are still invoking the same mock** easily creates races and flaky tests. Do not share static mocks or a mutable `@Mock` across parallel tests. When callbacks run on another thread, wait until **the task has finished** before reading captors or checking results.

If the SUT uses `CompletableFuture` to mutate a shared collection, tests must check thread-safety of the collection and synchronization points; do not assume `ArrayList` is thread-safe merely because `CompletableFuture` is used.

## 16. Workflow for Writing Tests with `CompletableFuture`

A repeatable workflow for each use case:

1. **Identify boundaries:** what is the real SUT; which collaborator returns a future; which collaborator performs I/O to mock?
2. **Write the state contract:** on success, failure, and pending, what must the SUT return and whom must it call or not call?
3. **Choose real futures:** `completedFuture(value)`, `failedFuture(error)`, or `new CompletableFuture<>()`.
4. **Stub the exact invocation on the mock collaborator:** `when(gateway.reserve(...)).thenReturn(future)`; avoid extra stubs.
5. **Run the real SUT:** capture the result future rather than reading directly from the mock gateway's future.
6. **If pending, assert pre-completion:** `assertFalse(result.isDone())` and `verifyNoInteractions(publisher)` if publishing is not allowed yet.
7. **Actively complete:** `pending.complete(value)` or `completeExceptionally(error)`; if using a manual executor, advance it at the right moment.
8. **Read the post-completion outcome:** `join()` for success; `assertThrows(CompletionException.class, ...)` and inspect the cause on failure.
9. **Verify meaningful interactions:** right gateway arguments, right event published on success, none on failure; avoid verifying non-contract helpers.
10. **Add integration tests if needed:** real threads, real timeouts, broker acks, I/O cancellation, or network hazards are not proven by mocks.

## 17. Self-Check Exercises

**Exercise 1.** A method `ReservationGateway.reserve(...)` returns `CompletableFuture<Reservation>`. Write Mockito stubbing to return an immediately accepted reservation.

**Answer:**

```java
when(gateway.reserve("ORD-1", 2))
        .thenReturn(CompletableFuture.completedFuture(
                new Reservation("RES-1", true)));
```

**Exercise 2.** Why should you use `CompletableFuture.failedFuture(error)` instead of `thenThrow(error)` if the gateway reports errors **via the completion stage**?

**Answer:** `failedFuture` simulates the method returning normally with a future in the failed state. `thenThrow` simulates the method throwing directly before returning any future, exercising a different control path.

**Exercise 3.** You need to verify an SUT does not publish before the gateway finishes. How should the future be created?

**Hint:** Create `CompletableFuture<Reservation> pending = new CompletableFuture<>()`, stub the gateway to return `pending`, invoke the SUT, assert `result.isDone() == false` and no publisher interactions; then call `pending.complete(...)` and assert the result/publish.

**Exercise 4.** What happens if you call `result.join()` while `result` is still pending?

**Answer:** It blocks the thread until `result` completes, potentially hanging the test if nobody completes it. To check pending state, use `assertFalse(result.isDone())`.

**Exercise 5.** A future completes with `IllegalStateException`. Does `join()` usually throw that exception directly or a wrapper?

**Answer:** Typically `CompletionException` containing `IllegalStateException` in `getCause()`. `get()` typically uses `ExecutionException`.

**Exercise 6.** A test uses `thenApplyAsync(fn, executor)` and called `pending.complete(value)`; can you always call `verify(publisher)` right away?

**Answer:** No. The callback may only have been scheduled onto the executor. Await completion of the result stage or use a manual executor and run the task yourself.

**Exercise 7.** When the gateway future has `accepted=false` yet completes normally, how does the example SUT handle it?

**Answer:** The `thenApply` callback throws `ReservationRejectedException`, causing the **dependent stage** to fail without calling the publisher. The business rejection branch should be tested separately from connection/gateway errors.

**Exercise 8.** Does `cancel(true)` on a `CompletableFuture` guarantee stopping a running network thread?

**Answer:** No. It is a future completion/cancellation operation with no guarantee of interrupting network operations. If real I/O cancellation is required, the adapter must expose a corresponding cancellation contract.

**Exercise 9.** Why is `verifyNoInteractions(publisher)` while the future is still pending insufficient to prove no publish happens in the success state?

**Answer:** Because the callback may publish after the future completes. You must also test the phase after `complete(...)`, or a failure scenario where completion finishes without ever calling the publisher.

**Exercise 10.** Why not mock `CompletableFuture.class` and stub `thenApply` and `join` method by method?

**Answer:** A mocked future lacks natural completion semantics; unstubbed methods can return `null`. Use real Java futures for results and mock the collaborator that returns them.

**Exercise 11.** If the publisher throws an error when the callback runs, what happens to the SUT's result future?

**Answer:** With `thenApply` in the example, an error inside the callback causes the dependent stage to complete exceptionally. `join()` typically throws `CompletionException` wrapping the publisher error, while the `publish` invocation itself is still recorded by Mockito.

**Exercise 12.** A test wants to verify the SUT **waits for a real broker ack** before reporting success. Is `@Mock AsyncPublisher` alone enough?

**Answer:** No. A mock only tests how the SUT handles the future returned by the fake publisher. An adapter/broker integration test is needed to verify acknowledgement contracts against real infrastructure.

## Key Takeaways

**To test APIs returning `CompletableFuture`, mock the collaborator while returning real futures from the test.** `completedFuture(value)` simulates an immediate result; `failedFuture(error)` simulates failed completion; `new CompletableFuture<>()` lets you keep it pending and call `complete(...)` or `completeExceptionally(...)` yourself. Do not call `join()` without a guarantee of completion; do not use `Thread.sleep(...)` instead of synchronization; distinguish synchronous throws from stage `CompletionException`s. Only `verify` business interactions after the appropriate completion point, and use a controllable executor if the SUT schedules callbacks explicitly. This keeps Java/Mockito unit tests **deterministic, readable, and resilient to refactoring**, while preserving a clear boundary between unit-testing the SUT's async logic and testing real I/O or multithreaded systems.
