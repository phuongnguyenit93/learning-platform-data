# Distinguishing Asynchronous Unit Tests from Race Condition Testing

In the **Asynchronous and Multithreaded** chapter of module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, we learn to use test doubles and Mockito to isolate dependencies in Java unit tests: stubbing, argument matchers, `verify`, `ArgumentCaptor`; distinguishing mocks, stubs, fakes, and spies; and verifying only meaningful interactions. When an SUT returns a `CompletableFuture`, it is easy to write a very stable test by stubbing the gateway to return a pending future and completing it on command. Yet does that test prove the program is **safe when two requests run concurrently**?

**Not yet.** Controlling a future's state proves reaction logic to **completion sequences**: no result yet means no event emitted; success continues; errors propagate cleanly. A **race condition** arises when business outcomes depend on how operations across multiple threads interleave—for example, two customers both seeing "one seat left" and both reserving it. To test race conditions, you must observe or force **overlapping operations on shared state** and verify overall invariants, not merely return two futures with stubbed values.

> **Principle:** asynchronous unit tests use mocks/futures to test **orchestration and completion timing**. Race condition testing checks **atomicity, ordering, and consistency under interleavings**. A concurrency test can still be unit-level if narrow in scope, yet the nature of its evidence differs from a unit test that only simulates completion.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **asynchronous**, **concurrent**, **parallel**, **race condition**, and **data race**.
2. Write JUnit 5/Mockito tests using real futures returned by mock collaborators to test pending, success, failure, and events.
3. Explain why `CompletableFuture.completedFuture(...)` or `thenReturn(...)` does not create contention on shared state.
4. Use `CountDownLatch` and `Future.get(timeout, unit)` to establish controlled start/read boundaries instead of `Thread.sleep(...)`.
5. Recognize **check-then-act** bugs: checking availability and decrementing count as two separate operations.
6. Use `AtomicInteger.compareAndSet` or an atomic repository operation to implement "a seat can be reserved at most once."
7. Understand the limits of a two-thread test: passing once does not prove a race cannot happen under any schedule or across processes/databases.
8. Identify the right test type: async unit, controlled-interleaving concurrency unit, stress/JCStress, transactional integration, and end-to-end.

## 2. Keywords: Asynchronous Does Not Mean Contended

| Concept | Meaning | Example |
| --- | --- | --- |
| **Asynchronous** | Caller can proceed without waiting immediately; outcome is represented by a future/callback. | `gateway.reserve(...).thenApply(...)`. |
| **Concurrent** | Multiple tasks have logically overlapping execution lifetimes and can interleave. | Two booking requests reading/updating remaining seats. |
| **Parallel** | Multiple tasks actually execute simultaneously on processing resources. | Two workers on two CPU cores. |
| **Race condition** | Correctness depends on the order or interleaving of operations. | Both requests succeed when only one seat remains. |
| **Data race (per Java Memory Model)** | Two conflicting accesses to shared data not ordered by a *happens-before* edge, with at least one write. | Two threads reading/writing a plain field without proper synchronization. |
| **Atomic operation** | Operation must appear as an indivisible action at the observable boundary. | CAS updating seat count, or a conditional SQL statement. |

The last two concepts are **not identical**. A sequence of `AtomicInteger.get()` then `decrementAndGet()` uses individual operations with proper memory visibility, yet still has a **business-level race** if both threads read "seat available" before decrementing. Freedom from data races on the `AtomicInteger` variable does not make the check-then-act rule atomic.

Conversely, a single-threaded application can still implement an async API: a test creates an incomplete `CompletableFuture` and calls `complete(...)` right on the test thread. That is very useful for testing step ordering, yet **does not put two inventory updates into real contention**.

### Two Kinds of Evidence from the Same Use Case

Suppose customers book tickets when only **1 seat** remains:

- **Asynchronous workflow testing:** While the gateway hasn't responded, do not emit `SeatReserved`; when it returns `RESERVED`, emit the matching event; on failure, emit nothing.
- **Contention testing:** When two customers simultaneously request a seat, **at most one** request is accepted; seat count never goes negative; the number of reservation events matches the requests genuinely accepted.

The first test can pass completely on a single thread, even if the real gateway layer has an overselling bug. The second test requires **one shared state** accessed by both requests.

## 3. Choosing Test Boundaries: What Is Real, What Is Mocked?

```mermaid
flowchart TB
    S["Real SeatBookingService"] --> G["SeatGateway"]
    S --> E["SeatEvents"]
    U["Unit async test"] -. "Mockito stub returns real CompletableFuture" .-> G
    U -. "verify(event) after completion" .-> E
    C["Concurrency test"] -. "Fake gateway with shared state + AtomicInteger/CAS" .-> G
    C -. "Thread-safe recording event sink" .-> E
    C --> T["Two real workers, sync gate, final invariants"]
```

In **unit async tests**, mocking `SeatGateway` avoids network/database dependencies while `SeatBookingService` runs real logic. In **concurrency tests**, if the goal is checking inventory atomicity, you must run **the real implementation of the contention mechanism** (or an equivalent minimal version under controlled conditions). If you simply stub:

```java
when(seats.tryReserve("B-1"))
        .thenReturn(CompletableFuture.completedFuture(
                SeatDecision.RESERVED));
when(seats.tryReserve("B-2"))
        .thenReturn(CompletableFuture.completedFuture(
                SeatDecision.RESERVED));
```

then **both are accepted simply because the test told the mock to return that**. It neither proves the real gateway oversells nor proves the real gateway is safe. Mockito is suited for **isolating the gateway**, yet that isolation removes the shared state where races live.

## 4. Java 17 Production Code: SUT with an Async Workflow

The example is designed to compile on Java 17. Types can live in separate files in the same package. `SeatGateway` is the asynchronous reservation port, and `SeatEvents` is the event-publishing port.

```java
import java.util.concurrent.CompletableFuture;

enum SeatDecision {
    RESERVED, SOLD_OUT
}

record SeatReserved(String bookingId) {}

record BookingResult(String bookingId, SeatDecision decision) {}

interface SeatGateway {
    CompletableFuture<SeatDecision> tryReserve(String bookingId);
}

interface SeatEvents {
    void publish(SeatReserved event);
}

final class SeatBookingService {
    private final SeatGateway seats;
    private final SeatEvents events;

    SeatBookingService(SeatGateway seats, SeatEvents events) {
        this.seats = seats;
        this.events = events;
    }

    CompletableFuture<BookingResult> book(String bookingId) {
        if (bookingId == null || bookingId.isBlank()) {
            return CompletableFuture.failedFuture(
                    new IllegalArgumentException("Invalid booking ID"));
        }

        CompletableFuture<SeatDecision> response =
                seats.tryReserve(bookingId);

        return response.thenApply(decision -> {
            if (decision == SeatDecision.RESERVED) {
                events.publish(new SeatReserved(bookingId));
            }
            return new BookingResult(bookingId, decision);
        });
    }
}
```

**SUT contract**:

1. Empty/blank ID → return failed future without calling gateway/publisher.
2. Gateway returns pending future → SUT result stays pending, nothing published yet.
3. Gateway returns `RESERVED` → matching result and emit one `SeatReserved` event.
4. Gateway returns `SOLD_OUT` → return rejected result, emit no reservation event.
5. Gateway future completes exceptionally → SUT future fails, nothing published.
6. `SeatEvents.publish` throws synchronously in callback → result future fails.

In this example, `thenApply` **has no `Async` suffix**. Callbacks can run on the thread attaching the stage or the thread completing the source future; no extra thread is required. `SeatGateway` is assumed never to return a **`null` future**, and to return a valid `SeatDecision` on normal completion. Atomicity of claiming a seat **does not live inside `SeatBookingService`**; it belongs to the underlying gateway/adapter contract.

## 5. Async Unit Test with Mockito: Checking Completion and Interactions

The following test class uses JUnit Jupiter and `MockitoExtension`. Futures returned by the mock `SeatGateway` are **real Java objects**, letting Java execute real completion and callback semantics. Each `@Test` gets fresh mocks; no state is shared across cases.

```java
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
class SeatBookingServiceTest {
    @Mock SeatGateway seats;
    @Mock SeatEvents events;

    private SeatBookingService sut;

    @BeforeEach
    void setUp() {
        sut = new SeatBookingService(seats, events);
    }

    @Test
    void completedSuccessPublishesCorrectEvent() {
        when(seats.tryReserve("B-1"))
                .thenReturn(CompletableFuture.completedFuture(
                        SeatDecision.RESERVED));

        BookingResult actual = sut.book("B-1").join();

        assertEquals(
                new BookingResult("B-1", SeatDecision.RESERVED),
                actual);
        verify(seats).tryReserve("B-1");
        verify(events).publish(new SeatReserved("B-1"));
    }

    @Test
    void pendingSourceDefersEventUntilCompletion() {
        CompletableFuture<SeatDecision> pending =
                new CompletableFuture<>();
        when(seats.tryReserve("B-2")).thenReturn(pending);

        CompletableFuture<BookingResult> result = sut.book("B-2");

        // No response yet: no event yet.
        assertFalse(pending.isDone());
        assertFalse(result.isDone());
        verifyNoInteractions(events);

        // The test itself decides when the outcome arrives.
        assertTrue(pending.complete(SeatDecision.RESERVED));

        assertEquals(
                new BookingResult("B-2", SeatDecision.RESERVED),
                result.join());
        verify(events).publish(new SeatReserved("B-2"));
    }

    @Test
    void soldOutDoesNotPublishSeatReserved() {
        when(seats.tryReserve("B-3"))
                .thenReturn(CompletableFuture.completedFuture(
                        SeatDecision.SOLD_OUT));

        BookingResult actual = sut.book("B-3").join();

        assertEquals(
                new BookingResult("B-3", SeatDecision.SOLD_OUT),
                actual);
        verifyNoInteractions(events);
    }

    @Test
    void failedSourceCompletesWithoutPublishing() {
        IllegalStateException failure =
                new IllegalStateException("Inventory unavailable");
        when(seats.tryReserve("B-4"))
                .thenReturn(CompletableFuture.failedFuture(failure));

        CompletableFuture<BookingResult> result = sut.book("B-4");

        CompletionException error = assertThrows(
                CompletionException.class, result::join);
        assertSame(failure, error.getCause());
        verifyNoInteractions(events);
    }

    @Test
    void pendingSourceMayFailLater() {
        CompletableFuture<SeatDecision> pending =
                new CompletableFuture<>();
        when(seats.tryReserve("B-5")).thenReturn(pending);

        CompletableFuture<BookingResult> result = sut.book("B-5");
        assertFalse(result.isDone());
        verifyNoInteractions(events);

        IllegalStateException failure =
                new IllegalStateException("Gateway disconnected");
        assertTrue(pending.completeExceptionally(failure));

        CompletionException error = assertThrows(
                CompletionException.class, result::join);
        assertSame(failure, error.getCause());
        verifyNoInteractions(events);
    }

    @Test
    void publisherFailureFailsDependentFuture() {
        when(seats.tryReserve("B-6"))
                .thenReturn(CompletableFuture.completedFuture(
                        SeatDecision.RESERVED));

        IllegalStateException failure =
                new IllegalStateException("Cannot publish");
        doThrow(failure)
                .when(events).publish(new SeatReserved("B-6"));

        CompletionException error = assertThrows(
                CompletionException.class,
                () -> sut.book("B-6").join());

        assertSame(failure, error.getCause());
        verify(events).publish(new SeatReserved("B-6"));
    }

    @Test
    void invalidIdStopsBeforeAnyDependencyCall() {
        CompletableFuture<BookingResult> result = sut.book("  ");

        CompletionException error = assertThrows(
                CompletionException.class, result::join);
        assertTrue(error.getCause() instanceof IllegalArgumentException);
        verifyNoInteractions(seats, events);
    }
}
```

### What Do These Checks Actually Prove?

| Source future state | Observed SUT behavior | Valid conclusion |
| --- | --- | --- |
| Completed `RESERVED` | Right result, mock publisher called | Workflow turns status into the right event. |
| Pending then `complete(RESERVED)` | No publish beforehand; published afterward | SUT does not emit events prematurely in controlled scenarios. |
| Completed `SOLD_OUT` | No publish | Rejected requests do not emit reservation notifications. |
| `failedFuture(error)` | Result future fails | Dependency errors propagate through the completion stage. |
| Pending then `completeExceptionally(error)` | Still no publish | Logic handles failures arriving after method return. |
| Publisher throws in callback | Result future fails | Synchronous side-effect errors are not treated as success. |

**None of the checks above prove** that two concurrent users cannot claim the same seat. Because `SeatGateway` is mocked, no seat-decrementing or overbooking-prevention logic runs. That is not a flaw in Mockito; it is an **intentional scope boundary** chosen for unit testing.

`verifyNoInteractions(events)` while the future is pending only means **no call has occurred at assertion time**. It does not guarantee the publisher will never be called: in `pendingSourceDefersEventUntilCompletion`, the test proceeds to complete the future and then expects the call.

## 6. Is Using a Pending Future Already "Multithreaded Testing"?

Not necessarily. Consider the key snippet:

```java
CompletableFuture<SeatDecision> pending = new CompletableFuture<>();
when(seats.tryReserve("B-2")).thenReturn(pending);

CompletableFuture<BookingResult> result = sut.book("B-2");
assertFalse(result.isDone());

pending.complete(SeatDecision.RESERVED);
assertEquals(SeatDecision.RESERVED, result.join().decision());
```

With non-async `thenApply`, when `complete(...)` runs on **the test thread**, `SeatBookingService`'s callback can run immediately on that same thread. We still verify the **incomplete → complete** order deterministically, yet no two threads contend to update shared state.

If the code uses `thenApplyAsync(..., executor)`, `complete(...)` may only enqueue work; you must drive or wait on the executor. **An asynchronous API** does not automatically create race conditions if no data is shared or no two activities interleave.

### Why Avoid `Thread.sleep`?

```java
// Avoid writing:
sut.book("B-2");
// Thread.sleep(200);
// verify(events).publish(new SeatReserved("B-2"));
```

200 ms is neither a signal that "the gateway finished" nor that "the worker completed." It depends on machine load and makes tests flaky. For async unit tests, `pending.complete(...)` is an explicit signal. For real workers, use `Future.get(timeout, unit)`, latches, or another fitting completion mechanism.

`Mockito.verify(mock, timeout(ms))` likewise only waits for an interaction within a bound; it creates no business relationship replacing completion. Avoid treating a passing `verify(timeout(...))` as proof the entire system is race-free.

## 7. A Business-Level Race: Check-Then-Act When One Seat Remains

Suppose inventory code does this:

```java
// ANTI-EXAMPLE: two separate actions do not form an atomic transaction.
if (remaining.get() > 0) {
    remaining.decrementAndGet();
    return true;
}
return false;
```

`remaining` is an `AtomicInteger`. Both `get()` and `decrementAndGet()` are **individually** atomic. Yet the combined "check then decrement" sequence is **not atomic**. Two threads can:

1. Thread A reads `remaining = 1`, concludes a seat is available.
2. Thread B also reads `remaining = 1`, concludes a seat is available.
3. Thread A decrements to `0`, returns success.
4. Thread B decrements to `-1`, also returns success.

```mermaid
sequenceDiagram
    participant A as Request A
    participant Stock as Shared remaining = 1
    participant B as Request B
    A->>Stock: get() → 1
    B->>Stock: get() → 1
    A->>Stock: decrementAndGet() → 0
    B->>Stock: decrementAndGet() → -1
    Note over A,B: Both report success despite only one seat
```

This failure is a **business-logic check-then-act race condition**, even though accesses to `AtomicInteger` are properly synchronized under the Java Memory Model. `volatile int remaining` likewise does **not** turn check and decrement into a single atomic operation.

A Mockito test stubbing the gateway to return `RESERVED` twice will never catch this mechanism. To reproduce it, you need a test allowing **two threads to both observe the initial data** before updating.

## 8. Forcing a Specific Interleaving with `CountDownLatch`

To **demonstrate the bug** instead of hoping the CPU happens to schedule it, we create a minimal implementation of the unsafe algorithm with a pause right after reading the seat count. `CountDownLatch` waits until **both threads have read** before allowing either to decrement.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

final class ForcedCheckThenActStock {
    private final AtomicInteger remaining = new AtomicInteger(1);
    private final CountDownLatch bothRead = new CountDownLatch(2);

    boolean take() throws InterruptedException {
        // Capture the check outcome before either thread decrements.
        boolean sawAvailableSeat = remaining.get() > 0;

        bothRead.countDown();
        if (!bothRead.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                    "Both participants did not reach the read phase");
        }

        if (sawAvailableSeat) {
            remaining.decrementAndGet();
        }
        return sawAvailableSeat;
    }

    int remaining() {
        return remaining.get();
    }
}
```

This is a **coordinated failure model for experimentation**, not a recommended production class. The latch ensures both calls inspected the positive state before either decremented. Never use `Thread.sleep` to "try making two threads run at once."

A JUnit 5 test reproducing that exact buggy schedule:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ForcedRaceDemonstrationTest {
    @Test
    void controlledInterleavingExposesOverselling() throws Exception {
        ForcedCheckThenActStock stock = new ForcedCheckThenActStock();
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            Future<Boolean> first = pool.submit(stock::take);
            Future<Boolean> second = pool.submit(stock::take);

            // WRONG outcome asserted deliberately to DEMONSTRATE the design flaw.
            assertTrue(first.get(10, TimeUnit.SECONDS));
            assertTrue(second.get(10, TimeUnit.SECONDS));
            assertEquals(-1, stock.remaining());
        } finally {
            pool.shutdownNow();
        }
    }
}
```

**Warning about test intent:** `controlledInterleavingExposesOverselling` intentionally proves **a flawed implementation oversells seats**. Asserting "both succeed and `-1` remains" is evidence of a bug, **not acceptance criteria for a correct product**. For a fixed system, the real requirement to guard is **at most one success and non-negative remaining seats**.

### Why Are Two Threads + Latch Stronger Than `sleep`?

- `newFixedThreadPool(2)` provides two workers so both calls can coexist.
- `CountDownLatch(2)` confirms both passed the read point.
- `await(5, SECONDS)` is a **safety limit** against hangs when workers are insufficient, not a business rule to "finish within 5 seconds."
- `Future.get(10, SECONDS)` awaits each task's completion and propagates worker exceptions to the test.
- `shutdownNow()` is in `finally` to release the executor even if an assertion fails.

This is a **forced-interleaving test**. It verifies one dangerous path, not that every possible race in production has been found.

## 9. Fixing the Design: An Atomic Seat-Reservation Operation

For state residing **within a single JVM**, a `compareAndSet` (CAS) loop can be used:

```java
import java.util.concurrent.atomic.AtomicInteger;

final class AtomicSeatStock {
    private final AtomicInteger remaining;

    AtomicSeatStock(int initialSeats) {
        if (initialSeats < 0) {
            throw new IllegalArgumentException(
                    "Seat count must not be negative");
        }
        this.remaining = new AtomicInteger(initialSeats);
    }

    boolean take() {
        while (true) {
            int observed = remaining.get();

            if (observed <= 0) {
                return false;
            }

            // Succeeds only if nobody changed the value from observed.
            if (remaining.compareAndSet(observed, observed - 1)) {
                return true;
            }

            // Another thread won; re-read and decide again.
        }
    }

    int remaining() {
        return remaining.get();
    }
}
```

For each successful `take()`, the CAS is the **linearization point**: at that instant the value transitions atomically from `observed` to `observed - 1`. If two threads both read `1`, only one CAS can change `1 → 0`; the other CAS fails, re-reads `0`, and returns `false`.

### Putting the Atomic Mechanism Behind the Async Port

`SeatBookingService` in section 4 does not need to know whether stock uses CAS, locks, or a database. It only calls `SeatGateway`:

```java
import java.util.concurrent.CompletableFuture;

final class AtomicSeatGateway implements SeatGateway {
    private final AtomicSeatStock stock;

    AtomicSeatGateway(AtomicSeatStock stock) {
        this.stock = stock;
    }

    @Override
    public CompletableFuture<SeatDecision> tryReserve(
            String bookingId) {
        SeatDecision decision = stock.take()
                ? SeatDecision.RESERVED
                : SeatDecision.SOLD_OUT;

        return CompletableFuture.completedFuture(decision);
    }
}
```

This is an **in-memory fake/adapter** for in-process contention testing. It **returns an already-completed future**, yet can still be invoked concurrently by two real workers so both threads contend on the same `AtomicSeatStock`. We do not mock `AtomicInteger` or stub `compareAndSet`: to test atomicity, **real atomic logic** must execute.

Because `AtomicSeatGateway` completes immediately on the calling thread, it does not simulate network gateway latency. Using a future only ensures it matches `SeatGateway`'s signature. Concurrency testing here focuses on **claiming seats**, not transport delay.

## 10. Testing Two Requests Genuinely Contending on Shared State

When two threads call the service concurrently, tests must observe not only individual future outcomes, but also **overall invariants**. The fake publisher records events using a collection supporting concurrent access:

```java
import java.util.List;
import java.util.concurrent.ConcurrentLinkedQueue;

final class RecordingSeatEvents implements SeatEvents {
    private final ConcurrentLinkedQueue<SeatReserved> events =
            new ConcurrentLinkedQueue<>();

    @Override
    public void publish(SeatReserved event) {
        events.add(event);
    }

    List<SeatReserved> recorded() {
        return List.copyOf(events);
    }
}
```

The test runs two calls via a two-worker executor. The `start` latch releases both tasks from a close starting gate; it **does not guarantee** two CPU cores execute at the exact same nanosecond, yet prevents the test from sequentially calling `book("B-1")` then `book("B-2")` on one thread.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AtomicSeatBookingConcurrencyTest {
    @Test
    void atMostOneBookingWinsForOneAvailableSeat()
            throws Exception {
        AtomicSeatStock stock = new AtomicSeatStock(1);
        SeatGateway seats = new AtomicSeatGateway(stock);
        RecordingSeatEvents events = new RecordingSeatEvents();
        SeatBookingService sut = new SeatBookingService(seats, events);

        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            Future<BookingResult> first = pool.submit(() -> {
                start.await();
                return sut.book("B-101").join();
            });

            Future<BookingResult> second = pool.submit(() -> {
                start.await();
                return sut.book("B-102").join();
            });

            start.countDown();

            BookingResult left = first.get(10, TimeUnit.SECONDS);
            BookingResult right = second.get(10, TimeUnit.SECONDS);

            int successCount =
                    (left.decision() == SeatDecision.RESERVED ? 1 : 0)
                    + (right.decision() == SeatDecision.RESERVED ? 1 : 0);

            assertEquals(1, successCount);
            assertEquals(0, stock.remaining());

            // Only the winning booking produces an event.
            assertEquals(1, events.recorded().size());

            BookingResult winner =
                    left.decision() == SeatDecision.RESERVED
                    ? left : right;

            assertEquals(
                    new SeatReserved(winner.bookingId()),
                    events.recorded().get(0));
        } finally {
            // If an error occurs before countdown, open the gate
            // to avoid leaving both workers waiting.
            start.countDown();
            pool.shutdownNow();
        }
    }
}
```

**Why this test is more valuable than two unit tests stubbing `RESERVED`:**

- Both `book(...)` calls actually execute in **two workers**, accessing **one** `AtomicSeatStock`.
- The single-seat rule is enforced by **real** CAS, not replaced by Mockito with fixed responses.
- The test checks invariants: **one request succeeds**, **0 seats remain**, **exactly one event** carrying the winning request's ID.
- `Future.get(timeout, unit)` returns only when the corresponding task completes or throws/times out, so the test never reads results mid-flight.

**Limitation:** one passing test run is not a formal proof across all interleavings. Here, atomicity primarily stems from **the CAS design**; the test provides empirical evidence for a concrete contract. If two requests arrive at **two different JVMs/instances**, an `AtomicInteger` inside one JVM is no longer a shared source of truth.

### Why Use a Recording Fake Instead of Mockito `@Mock` in Contention Tests?

A Mockito mock can record calls from multiple threads in some scenarios, yet you should not concurrently **re-stub, reset, `clearInvocations`, or verify** the same mock while tasks are still running. The `RecordingSeatEvents` fake backed by `ConcurrentLinkedQueue` lets the test inspect events after both futures complete, avoiding mid-flight mock configuration operations.

It still **does not simulate a real broker**, nor prove downstream event delivery. To test broker delivery/ack, test the adapter and broker appropriately at the integration layer.

## 11. Happens-Before: Why Waiting on the Right Signal Matters

The Java Memory Model defines *happens-before* relationships to explain when one thread's effects are **guaranteed to be consistently observable** from another thread. In our test examples:

| Mechanism | Meaning for tests |
| --- | --- |
| `CountDownLatch.countDown()` and successful `await()` | Actions prior to `countDown()` happen-before actions following the corresponding `await()`. |
| `ExecutorService.submit(...)` and `Future.get()` | Actions inside the task precede observing the result via a successful `get()` per `Future`'s memory consistency guarantee. |
| `AtomicInteger.get()/compareAndSet(...)` | Provides atomic/visibility semantics for **each individual operation**; CAS can combine checking and updating a value. |
| `ConcurrentLinkedQueue` | Allows multiple threads to add/read per the collection's concurrency contract; suited for recording fakes read after tasks finish. |
| `CompletableFuture.complete(...)` and dependent stages | Defines when results/stages complete and callbacks trigger; `join()` on the result stage lets the test observe after that stage finishes. |

**Happens-before does not mean "business-correct."** With `ForcedCheckThenActStock`, the latch ensures both threads read the stale value; that is precisely how it reproduces the overselling bug. Synchronizing observation timing does not fix a check-then-act algorithm.

### Visibility Differs from Atomicity

Example:

```java
volatile int remaining = 1;

// Still unsafe if two threads do this concurrently:
if (remaining > 0) {
    remaining--;  // non-atomic read-modify-write
}
```

`volatile` ensures visibility and certain access ordering, yet `remaining--` involves reading, computing, and writing—not an atomic operation. For a single counter inside one JVM, `AtomicInteger` or `synchronized` can solve it. For business data in a database, an atomic **database** operation or proper transaction/locking mechanism is required.

## 12. Can a Concurrency Test Be a Unit Test?

**Yes.** Test-layer boundaries and the kinds of bugs sought do not overlap identically:

- `SeatBookingServiceTest` with Mockito and pending `CompletableFuture` is an **asynchronous logic unit test**: no real multithreading, no shared inventory.
- `ForcedRaceDemonstrationTest` is a **unit-level experiment with two real threads**: a tiny failure model and a coordinated interleaving exposing non-atomic check-then-act.
- `AtomicSeatBookingConcurrencyTest` can also be viewed as a **unit / tiny in-memory integration test**: small real components collaborating on shared state with no network/DB.
- **Repository integration tests** are what verify SQL atomicity, locks, optimistic versions, and transactions when multiple connections reserve seats concurrently.
- **End-to-end tests** are needed to prove APIs across multiple apps/brokers/DBs do not oversell and downstream events reflect accurate outcomes.

In other words, the key distinction is not "two threads automatically equals an integration test," but rather **which objects are kept real and which invariants are observed**.

### What Are Manual-Executor Tests Used For?

If an SUT uses `thenApplyAsync(fn, executor)`, a `ManualExecutor` can hold `Runnable`s in a queue and let the test decide when to run them. That is great for proving "the callback has not run before the executor is triggered." Yet if runnables execute **one after another on the test thread**, it still cannot catch races because there is no true concurrent interleaving.

You can use a manual executor to **force logical ordering**, while shared-memory race conditions require real/coordinated interleavings or verifying the atomicity of the primitives used.

## 13. The Database Boundary: Single-JVM CAS Is Not Enough

In a multi-instance service, two requests may hit two processes and two database connections. Each process could have its own `AtomicInteger(1)` while system-wide inventory has only **one** seat. You must then use a **shared source of truth** and an atomic operation at the data layer.

Conceptual SQL example:

```sql
UPDATE seat_inventory
SET remaining = remaining - 1
WHERE seat_id = :seat_id
  AND remaining > 0;
```

When an adapter executes this, **affected row count** can determine which request won or lost per the database contract. Yet you must also verify transaction commit behavior, row locking/isolation, and real system data constraints. A unit test mocking the repository to return "1 row updated" does not prove two real connections cannot exceed the limit.

Protection options depending on model:

- Conditional updates / row locks in the database.
- Optimistic locking/versioning with bounded retries.
- Unique constraints / idempotency keys for non-repeatable operations.
- Serialized command processing or queues partitioned by aggregate key.
- Distributed locks when genuinely required, accounting for leases, timeouts, and fencing.

These are **system design choices**, not a checklist to apply all at once. One option may fit one database and contract while falling short across multiple services or different retry policies.

### What Should Integration Tests Verify?

For example, a test against a real DB can open **two independent transactions/connections**, coordinate both attempting to reserve the seat, and assert once both finish:

- Total successful bookings do not exceed initial seat count.
- Remaining inventory is non-negative.
- No two reservation rows claim the same specific seat if forbidden by contract.
- Failed operations do not emit success events.
- Retries with the same idempotency key do not duplicate side effects.

A mock `Repository` returning pre-configured answers provides zero evidence of transaction isolation or real commits; keep test layers distinct in reports.

## 14. Stress Tests, Exploring Multiple Schedules, and Their Limits

A latch-coordinated test can prove **one specific buggy schedule**. For harder-to-reproduce races, you often need more:

| Technique | Strength | Limitation |
| --- | --- | --- |
| **Deterministic interleaving** via latches/barriers/fakes with pause points | Clearly reproduces a dangerous schedule, easy to diagnose | Checks only the selected interleaving points. |
| **Stress tests** running many workers/iterations | Increases chance of hitting timing and contention bugs | Even passing thousands of times never proves absence of races. |
| **JCStress / Java Memory Model litmus tests** | Suited for studying concurrent operation outcomes, visibility, and ordering | Requires specialized setup/library; does not replace business contract tests. |
| **Integration tests with real DB/broker** | Tests locks, transactions, serialization, and delivery | Slower; requires fixtures, cleanup, and timeout management. |
| **Code review, invariants, and atomicity reasoning** | Explains why the algorithm preserves safety | Still needs tests to catch wiring or implementation bugs. |

**Do not write stress tests relying on "ran 10,000 times with zero errors, so it must be safe."** Rare schedules can still fail to appear. Nor should you make the ordinary unit suite painfully slow by spawning thousands of unmanaged threads. Instead, separate fast unit tests, coordinated race tests, and stress/integration tests run in appropriate environments.

### Separating Safety Timeouts from Business Conditions

`Future.get(10, TimeUnit.SECONDS)` in a concurrency test exists purely to **prevent infinite hangs**. It does not precisely verify a "system must respond under 10 seconds" SLA. If performance/latency testing is the goal, use proper measurement tools and a stable environment.

When workers hang, `shutdownNow()` sends an interrupt request; it does not guarantee non-interruptible I/O or loops stop immediately. Design test runnables to honor interrupts/latch releases, close executors/futures in `finally`, and use bounded durations.

## 15. Mockito in Tests That Actually Run Multiple Threads

Mockito helps in async unit tests, yet when real worker threads exist, extra discipline is needed:

1. **Stub before submitting tasks.** Never modify `when(...)` or `doReturn(...)` configurations while workers are using the same mock.
2. **Never `reset`/`clearInvocations` while tasks are still running.** Clearing history mid-flight can drop interactions or introduce races inside the fixture itself.
3. **Verify after a completion signal.** `Future.get(...)`, `CompletableFuture.join()` on the final stage, latches, or equivalents must match the exact business milestone you intend to check.
4. **Avoid premature `verifyNoInteractions`.** A mock not yet called at check time might still be called once a callback gets scheduled.
5. **Do not open `MockedStatic` on the test thread expecting it to apply on workers.** Mockito's static mock scope is managed per thread.
6. **Use thread-safe fakes when observing aggregate state.** `ConcurrentLinkedQueue`/`AtomicInteger` can fit better than piles of captors and resets in multithreaded tests.

Mockito's interaction recording helps when calls happen on workers, yet Mockito **does not make the SUT's shared state thread-safe**. A test passing with a mocked repository does not guarantee the real repository handles two requests atomically.

### When to Use `ArgumentCaptor`?

If the SUT constructs a command and passes it to a mock gateway, `ArgumentCaptor<Command>` helps inspect the sent payload. In our example, the gateway only takes `String bookingId`, so `verify(seats).tryReserve("B-1")` is clearer. In concurrency tests emitting multiple events, a thread-safe recording fake usually expresses the "exactly one event" invariant more cleanly; a captor is neither a synchronization mechanism nor a snapshot of mutable objects.

## 16. Misguided Checks That Lead to Over-Claiming

| What the test does | False conclusion | Fix by |
| --- | --- | --- |
| Stubbing two `completedFuture(RESERVED)` | "The gateway oversells seats." | Stubs are test-supplied data; run real shared inventory logic. |
| Testing one pending future then calling `complete` | "Tested contention between two threads." | Only tests callback timing; needs overlapping operations on shared state. |
| Running two workers reading `AtomicInteger` | "With AtomicInteger, overselling is impossible." | Check atomicity of **the entire check-then-act**; use CAS. |
| Using `Thread.sleep(100)` | "Both requests definitely overlapped." | Use latches/barriers to build sync points. |
| `verifyNoInteractions(events)` before completion | "The event is never sent." | Check after terminal state per contract. |
| Calling `Future.get(...)` then counting all events | "External consumer received them." | Fake only records events in test; needs broker/consumer integration. |
| Two threads ran once and passed | "No races remain in the system." | Add invariants, forced schedules, stress, and data-layer reviews/tests. |
| Using `volatile` on inventory variable | "`remaining--` is atomic." | Use CAS, locks, or conditional database updates. |
| Resetting mocks while workers are unfinished | "Cleaning up for test isolation." | Create per-test mocks; await completion before verifying/cleanup. |
| Using an `AtomicInteger` in each server instance | "Safe across a distributed system." | Enforce invariants at the shared data source, typically DB. |

## 17. Workflow for Deciding Which Test Is Needed

Before writing a test, ask:

1. **Which contract is in question?** Timely callbacks, error responses, or preventing overselling a seat?
2. **Is there real shared state?** If every collaborator is a mock returning fixed answers, the test never exercises that contention mechanism.
3. **Are you testing future state or operation atomicity?** For futures, use test-controlled pending/completion; for atomicity, test the synchronization implementation.
4. **Can you force the dangerous schedule?** Place latches right between read/check and write/act in a test seam or illustrative fake.
5. **How many workers/transactions access concurrently?** If two are needed, ensure they genuinely share the data source and can interleave.
6. **Are hang-prevention deadlines and cleanup in place?** Use `get(timeout, unit)` and close executors in `finally`.
7. **What are the final invariants?** Successful bookings ≤ capacity, non-negative inventory, no duplicate events.
8. **Is the safeguard at the right layer?** In-JVM CAS does not replace multi-instance DB conditional updates.
9. **Are you verifying too many details?** Prefer outputs and business side effects over helper call counts.
10. **Are test conclusions within scope?** Async unit tests do not speak for integration tests, and one passing concurrency test does not prove every interleaving is safe.

## 18. Self-Check Exercises

**Exercise 1.** A unit test stubs the gateway to return `new CompletableFuture<>()`, invokes the SUT, asserts the future is incomplete, then calls `complete(RESERVED)` and verifies publishing. What has the test proven?

**Answer:** It proves the SUT handles pending state and only publishes after receiving a success decision in a controlled scenario. It does not prove two requests contending for one seat are handled safely.

**Exercise 2.** Why can `AtomicInteger.get()` combined with `decrementAndGet()` still oversell?

**Answer:** Two individually atomic operations do not make the combined "if seats remain, decrement" step atomic. Two threads can both read `1` before either decrements.

**Exercise 3.** A test places two `CountDownLatch`es to force both threads to read before writing and observes `-1` seats. Does that prove every schedule fails?

**Answer:** No. It reproduces **one specific interleaving** that exposes the bug. That is very useful evidence for fixing the algorithm, though not an enumeration of all interleavings.

**Exercise 4.** With one seat and two requests, what three invariants should a concurrency test check?

**Hint:** Exactly one `RESERVED` booking, remaining seats equal to `0`, and **one** `SeatReserved` event matching the accepted booking.

**Exercise 5.** What do `CountDownLatch.await()` and `Future.get()` solve? Do they fix a check-then-act algorithm?

**Answer:** They deterministically synchronize and observe phases/completions. They **do not automatically make checking and updating inventory atomic**.

**Exercise 6.** Does `volatile int remaining` make `remaining--` safe when two threads decrement concurrently?

**Answer:** No. `volatile` provides visibility and certain ordering; decrementing is a multi-step operation. You need `AtomicInteger` CAS, locks, or an appropriate atomic operation.

**Exercise 7.** If `SeatBookingService` unit tests use `@Mock SeatGateway` and all cases pass, can you conclude two service instances across two JVMs will not oversell?

**Answer:** No. Unit tests excluded the gateway/DB implementation, and per-JVM CAS cannot protect shared DB counts. Real transaction/conditional update tests are needed.

**Exercise 8.** When is `ManualExecutor` appropriate, and when is it insufficient?

**Answer:** Appropriate when testing that callbacks run only after the test lets the executor execute tasks. If all tasks run sequentially on the test thread, it is insufficient for testing shared-memory contention across multiple threads.

**Exercise 9.** Why should you avoid calling `reset(mock)` while two workers are still running?

**Answer:** The mock's stubbing/history can be wiped mid-callback, causing errors and unreliable verification. Stub before submitting, wait for completion, and only then check and clean up.

**Exercise 10.** Is a concurrency test passing 10,000 times enough to prove the system never has a race?

**Answer:** No. Rare schedules may still not occur. You need invariant/atomicity reviews, forced-schedule tests, and proper integration tests; stress tests only add supporting evidence.

**Exercise 11.** A unit test verifies `verify(events).publish(new SeatReserved("B-1"))` after a successful future. Does that prove the broker/consumer received the event?

**Answer:** No. It only observes the SUT's call to the mock publisher. Testing delivery/processing requires appropriate adapter/broker/consumer tests.

**Exercise 12.** If a bug lies in the DB's SQL updating `remaining`, should you use a Mockito mock repository to prove the bug is fixed?

**Answer:** Insufficient. A mock repository only returns stubbed values. You must run the update against a real database/transaction with two competing connections, while keeping separate service-boundary tests for success/failure branches.

## Key Takeaways

**Asynchronous unit tests and race-condition tests answer two different questions.** Mockito returning real `CompletableFuture`s lets you verify the SUT **waits, completes, propagates errors, and emits/suppresses events** properly; it does not prove shared-state updates are atomic. To test races, create **real contention or coordinated interleavings**, synchronize with latches/futures, assert **overall invariants**, and keep real safeguards such as CAS, locks, or database conditional updates. A two-thread test can still be unit-scoped, yet **one passing run is not proof that all interleavings are safe**. Combine clearly scoped tests, avoid sleeps and overly granular verification, and protect the real business contract under refactoring.
