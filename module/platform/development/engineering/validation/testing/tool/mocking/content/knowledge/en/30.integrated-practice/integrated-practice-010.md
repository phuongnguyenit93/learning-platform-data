# Reviewing a Test Suite: Clarity, Isolation, and Fault Detection

A Java unit test suite can contain hundreds of lines of `when(...).thenReturn(...)` and `verify(...)` and still let business bugs slip through. Conversely, a smaller suite that targets the right behaviors, isolates the right boundaries, and guards key invariants protects refactoring far better. Before declaring any suite "done," **review its quality using evidence**, rather than merely counting green tests or line-coverage percentages.

This lesson is part of the integrated practice chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module: using test doubles and Mockito to isolate dependencies in Java unit tests—from stubbing and argument matchers to `verify` and `ArgumentCaptor`; distinguishing mock, stub, fake, and spy; testing interactions just enough and avoiding tests that break on valid refactoring.

We will review a test suite for an **order cancellation service with refunds**. First we inspect tests that are **green yet weak**, then build the real SUT, retest the business branches, score the three axes **clarity – isolation – fault detection**, and plan risk-based improvements. Examples use **Java 17, JUnit Jupiter (JUnit 5), and Mockito**, requiring no Spring context or database connection.

> **Scope:** "Review" here is an engineering process learners perform directly on test code. The example does not claim a distributed system has transactions, refunds, or "exactly once" event delivery; those guarantees require dedicated design and testing at proper boundaries.

## 1. Three Questions That Determine Test Suite Quality

Read each test and answer three questions:

| Evaluation axis | Core question | Expected evidence |
| --- | --- | --- |
| **Clarity** | Can a reader immediately see *Given–When–Then* and which rule is protected without chasing multiple helpers? | Descriptive test name, concise setup, clear outputs/exceptions and side effects. |
| **Isolation** | Does it run the **real SUT** without depending on network, DB, wall-clock time, thread scheduling, other tests, or unintended global state? | Dependencies injected via interfaces; fresh mocks/fakes/clocks per test; deterministic lifecycle and cleanup. |
| **Fault detection** | If the SUT breaks in a way users care about, which test turns red? | Strong output assertions, required/forbidden action checks, distinct test data, concrete mutation examples. |

The three axes relate to each other yet **do not replace one another**. A readable test that mocks the SUT itself has zero fault-detection power. A well-isolated test calling only `assertNotNull(result)` is too weak. A test packed with `verifyNoMoreInteractions(...)` catches every implementation tweak yet lacks maintainability.

~~~mermaid
flowchart TD
    R["Review a unit test"] --> C{"Clear contract and scenario?"}
    C -->|No| CR["Fix name, Given–When–Then,<br/>fixture/helper"]
    C -->|Yes| I{"Real SUT and dependencies<br/>isolated properly?"}
    I -->|No| IR["Fix wiring, mock/fake,<br/>clock/lifecycle"]
    I -->|Yes| D{"Catches specific business<br/>deviations?"}
    D -->|No| DR["Add assertions,<br/>negative branches, mutation probe"]
    D -->|Yes| P["More trustworthy test<br/>worth keeping"]
~~~

**The goal of reviewing is not adding more verifications**, but selecting checks that are clear, independent, and sensitive to critical bugs.

## 2. A 15-Minute Review Process for a Test Class

Review in **two passes** instead of reading top-to-bottom in one go:

**Pass 1 — understand the contract before inspecting Mockito APIs.** Read test names, inputs, return values, exceptions, and actions that must happen or stay forbidden. Note missing cases. Identify which class must actually run production code.

**Pass 2 — inspect test mechanics.** Check `@Mock`, `@InjectMocks`, constructor wiring, stubbing, matchers, `@BeforeEach`, `@TestInstance`, spies, fakes, time sources, and cleanup. For every `verify`, ask: "Is this contractual or an implementation detail?"

Quick reading checklist:

1. Is the **SUT** a real object or `mock(Sut.class)`?
2. Does **Act** call an SUT API rather than calling a mock and asserting its own stubbed value?
3. Does **stubbing** cover only dependencies used by that branch—not redundant or overly broad?
4. Do **assertions** verify distinguishing values, not merely "non-null"?
5. Do **verifications** check the right ports/arguments after the SUT finishes, without locking down internal implementation?
6. Does **isolation** avoid static mutable state, real time, external I/O, test-order dependence, and background threads?
7. Does **scope** avoid confusing "Mockito received the call" with "real DB/provider committed"?
8. Which **hypothetical bug** turns this test red? If you cannot name one, improve the test.

Never conclude "10 tests → good." A class with 10 differently named tests that all mock the SUT and assert canned outputs **protects zero production logic**.

## 3. Ready-to-Use Review Scorecard

Score each criterion **0–2** to prioritize improvements; this is an **internal learning scale**, not a mandatory industry standard:

| Score | Clarity | Isolation | Fault detection |
| --- | --- | --- | --- |
| **0** | Behavior unclear; helpers hide Act/assert. | Mocks SUT or hits uncontrolled I/O/global state. | Tests stubs only, trivial assertions, or missing checks. |
| **1** | Understandable yet noisy setup or hard-to-follow data. | Uses test doubles, yet keeps real time, shared fixtures, or vague teardown. | Catches some bugs, yet misses key branches or payloads. |
| **2** | Given–When–Then and expectations read standalone. | Real SUT, properly isolated dependencies, per-test state, clear sync. | Asserts outcomes + side-effect invariants, catches high-risk mutations. |

**Do not sum scores to declare a test "perfect."** If fault detection scores 0 while the other two score 2, the test still needs fixing. Attach **one piece of evidence** and **one action**:

~~~text
Test: thanhToanTuChoiThiKhongLuuVaKhongGui
Clarity: 2 — Given payment=false, Then DECLINED; immediately clear.
Isolation: 2 — Real SUT, gateway/store/publisher mocks; fixed clock.
Fault detection: 2 — asserts outcome; verifyNoInteractions(store, events).
Action: keep; do not add verifications on private helpers.
~~~

When reviewing a full suite, add two columns: "business impact if bug escapes" and "cost to fix." Prioritize payment, state persistence, and event-emission tests over minor read-only helpers.

## 4. Sample SUT: Order Cancellation Service With Refunds

To evaluate test quality meaningfully, we need a clear business story:

- User requests cancellation of a paid order.
- If request data is invalid, call zero dependencies.
- Order does not exist → return `NOT_FOUND`.
- Order is already cancelled → return `ALREADY_CANCELLED`, **never refund again**.
- Order has already shipped → return `NOT_CANCELLABLE`.
- Order is confirmed and paid amount is valid → request refund.
- Refund declined → return `REFUND_DECLINED`, do not save cancellation or emit event.
- Refund accepted → save cancellation, emit event with timestamp from `Clock`, return `CANCELLED`.
- Exceptions from refund, store, or publisher **propagate** in this sample service; the service must never swallow them into a fake success.

~~~mermaid
flowchart TD
    A["Cancel request"] --> V{"Valid input?"}
    V -->|No| E["IllegalArgumentException<br/>zero port calls"]
    V -->|Yes| L{"OrderLookup.find"}
    L -->|Missing| N["NOT_FOUND"]
    L -->|Already cancelled| C["ALREADY_CANCELLED<br/>no second refund"]
    L -->|Already shipped| H["NOT_CANCELLABLE"]
    L -->|CONFIRMED| P{"Amount > 0?"}
    P -->|No| X["IllegalStateException"]
    P -->|Yes| R{"RefundPort.refund"}
    R -->|false| D["REFUND_DECLINED"]
    R -->|true| S["CancellationStore.save"]
    S -->|Error| SE["Exception propagates<br/>publish not called"]
    S -->|OK| U["CancellationPublisher.publish"]
    U -->|Error| UE["Exception propagates<br/>save already called"]
    U -->|OK| F["CANCELLED"]
~~~

This is a **synchronous model for practicing unit tests**; it does not handle concurrent-request idempotency or distributed transactions spanning refund–database–broker. Such limits belong in review notes to avoid claiming more than the evidence supports.

## 5. Java 17 Domain and Dependency Ports

These types fit in package `example.cancellation` under `src/main/java`. If placed in one file, keep one `public` type matching the filename and make the rest package-private for the exercise.

~~~java
package example.cancellation;

import java.time.Instant;
import java.util.Optional;

record CancelRequest(String orderId, String reason) {}

enum OrderState {
    CONFIRMED,
    SHIPPED,
    CANCELLED
}

record OrderSnapshot(
    String orderId,
    OrderState state,
    long paidMinorUnits
) {}

enum CancelStatus {
    CANCELLED,
    NOT_FOUND,
    ALREADY_CANCELLED,
    NOT_CANCELLABLE,
    REFUND_DECLINED
}

record CancelOutcome(
    String orderId,
    CancelStatus status,
    long refundedMinorUnits
) {}

record CancelledRecord(
    String orderId,
    String reason,
    long refundMinorUnits
) {}

record OrderCancelledEvent(
    String orderId,
    String reason,
    long refundMinorUnits,
    Instant occurredAt
) {}

interface OrderLookup {
    Optional<OrderSnapshot> findById(String orderId);
}

interface RefundPort {
    boolean refund(String orderId, long amountMinorUnits);
}

interface CancellationStore {
    void save(CancelledRecord record);
}

interface CancellationPublisher {
    void publish(OrderCancelledEvent event);
}

final class RefundUnavailableException
        extends RuntimeException {
    RefundUnavailableException(String message) {
        super(message);
    }
}

final class StorageUnavailableException
        extends RuntimeException {
    StorageUnavailableException(String message) {
        super(message);
    }
}

final class PublishUnavailableException
        extends RuntimeException {
    PublishUnavailableException(String message) {
        super(message);
    }
}
~~~

**Review note:** `RefundPort.refund(...)` returns `boolean`; `CancellationStore.save(...)` and `CancellationPublisher.publish(...)` are `void` methods. Error stubbing therefore uses `thenThrow(...)` and `doThrow(...)` respectively. `OrderCancelledEvent.occurredAt` uses an `Instant` from an **injected `Clock`**, letting tests control time.

`Optional<OrderSnapshot>` returned by `findById` must be **non-null** in real implementations, returning `Optional.empty()` when absent. Never write a fake returning `null` and then mistake a contract violation for a Mockito bug.

## 6. Real Implementation Under Test

`CancelOrderService` is the SUT. If placing it in its own `CancelOrderService.java` file, start with `package example.cancellation;` followed by imports before the class declaration.

~~~java
import java.time.Clock;
import java.util.Objects;
import java.util.Optional;

public final class CancelOrderService {
    private final OrderLookup orders;
    private final RefundPort refunds;
    private final CancellationStore store;
    private final CancellationPublisher publisher;
    private final Clock clock;

    public CancelOrderService(
            OrderLookup orders,
            RefundPort refunds,
            CancellationStore store,
            CancellationPublisher publisher,
            Clock clock) {
        this.orders = Objects.requireNonNull(orders);
        this.refunds = Objects.requireNonNull(refunds);
        this.store = Objects.requireNonNull(store);
        this.publisher = Objects.requireNonNull(publisher);
        this.clock = Objects.requireNonNull(clock);
    }

    public CancelOutcome cancel(CancelRequest request) {
        if (request == null
                || request.orderId() == null
                || request.orderId().isBlank()
                || request.reason() == null
                || request.reason().isBlank()) {
            throw new IllegalArgumentException(
                "Thông tin hủy đơn không hợp lệ"
            );
        }

        String orderId = request.orderId().trim();
        String reason = request.reason().trim();

        Optional<OrderSnapshot> found =
            orders.findById(orderId);

        if (found.isEmpty()) {
            return new CancelOutcome(
                orderId, CancelStatus.NOT_FOUND, 0L
            );
        }

        OrderSnapshot order = found.get();

        if (order.state() == OrderState.CANCELLED) {
            return new CancelOutcome(
                orderId, CancelStatus.ALREADY_CANCELLED, 0L
            );
        }

        if (order.state() == OrderState.SHIPPED) {
            return new CancelOutcome(
                orderId, CancelStatus.NOT_CANCELLABLE, 0L
            );
        }

        if (order.paidMinorUnits() <= 0L) {
            throw new IllegalStateException(
                "Số tiền hoàn không hợp lệ"
            );
        }

        long amount = order.paidMinorUnits();
        if (!refunds.refund(orderId, amount)) {
            return new CancelOutcome(
                orderId, CancelStatus.REFUND_DECLINED, 0L
            );
        }

        store.save(new CancelledRecord(
            orderId, reason, amount
        ));

        publisher.publish(new OrderCancelledEvent(
            orderId, reason, amount, clock.instant()
        ));

        return new CancelOutcome(
            orderId, CancelStatus.CANCELLED, amount
        );
    }
}
~~~

This lesson assumes `OrderSnapshot.state()` is one of the three enum values above and lookup returns a snapshot matching `orderId`; for simplicity, the service does not cross-check `found.get().orderId()` against the requested key. If project contracts require defending against lookup returning a mismatched ID or null state, add validation and dedicated tests rather than assuming adapters never err.

**Business-integrity warning:** `refunds.refund(...)` runs **before** `store.save(...)` and `publisher.publish(...)`. If save or publish throws, the refund may already have happened. Unit tests prove only **call order within a synchronous SUT**, not compensating transactions, outboxes, or exactly-once refunds. Reviews must flag this as an **architectural risk**, never claiming a mock suite proves transactional safety.

## 7. A Green Yet Weak Test: How Reviews Catch It Quickly

Intentionally flawed example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class WeakCancelOrderTest {
    @Test
    void cancelSuccessful() {
        CancelOrderService service =
            mock(CancelOrderService.class);

        CancelRequest request =
            new CancelRequest("ORD-17", "customer");

        CancelOutcome expected = new CancelOutcome(
            "ORD-17", CancelStatus.CANCELLED, 5_000L
        );

        when(service.cancel(request)).thenReturn(expected);

        assertEquals(expected, service.cancel(request));
        verify(service).cancel(request);
    }
}
~~~

This test passes even if `CancelOrderService.cancel(...)` **deletes the refund and persistence calls**, because **zero lines of production implementation execute**. The test only confirms Mockito returns what the test itself configured.

Sample review score:

| Criterion | Score | Evidence |
| --- | --- | --- |
| Clarity | 1/2 | Shows success name and expected value, yet hides whether an order existed or refund occurred. |
| Isolation | 0/2 | Mocks **the SUT itself** instead of dependencies; leaves no real code under test. |
| Fault detection | 0/2 | Completely blind to bugs inside `cancel`. |

**Meaningful fix:** construct a real `CancelOrderService` with mocked `OrderLookup`, `RefundPort`, `CancellationStore`, and `CancellationPublisher`; inject `Clock.fixed(...)` to remove real-time dependence. Then assert output **and** verify critical business side effects.

Another weak test even with a real SUT:

~~~java
// Anti-pattern: assertion far too weak for a refund scenario.
CancelOutcome result = service.cancel(request);
assertNotNull(result);
~~~

If the service returns `REFUND_DECLINED` instead of `CANCELLED`, the test still passes. **Running the real SUT is necessary, not sufficient.**

## 8. Rewriting the Happy Path: Clear Given–When–Then and Proper Isolation

A test class using JUnit Jupiter and `MockitoExtension`:

~~~java
package example.cancellation;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CancelOrderServiceHappyPathTest {
    @Mock OrderLookup orders;
    @Mock RefundPort refunds;
    @Mock CancellationStore store;
    @Mock CancellationPublisher publisher;

    private CancelOrderService service;

    private final Instant now =
        Instant.parse("2026-01-10T10:00:00Z");

    @BeforeEach
    void setUp() {
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);
        service = new CancelOrderService(
            orders, refunds, store, publisher, clock
        );
    }

    @Test
    void daThanhToanVaRefundDuocThiHuyLuuVaPhatEvent() {
        // GIVEN — declare only the responses needed for the happy path.
        when(orders.findById("ORD-17"))
            .thenReturn(Optional.of(new OrderSnapshot(
                "ORD-17", OrderState.CONFIRMED, 5_000L
            )));
        when(refunds.refund("ORD-17", 5_000L))
            .thenReturn(true);

        // WHEN — real SUT; reason has whitespace to test trimming.
        CancelOutcome actual = service.cancel(
            new CancelRequest(" ORD-17 ", " customer asked ")
        );

        // THEN — both output and key side effects.
        assertEquals(
            new CancelOutcome(
                "ORD-17", CancelStatus.CANCELLED, 5_000L
            ),
            actual
        );
        verify(refunds).refund("ORD-17", 5_000L);
        verify(store).save(new CancelledRecord(
            "ORD-17", "customer asked", 5_000L
        ));
        verify(publisher).publish(new OrderCancelledEvent(
            "ORD-17", "customer asked", 5_000L, now
        ));
    }
}
~~~

Why this test is strong:

- **Real SUT:** `new CancelOrderService(...)`, never mocking `cancel`.
- **Concrete stubs:** exact refund `5_000L`, no `anyLong()` hiding amount bugs.
- **Distinguishing input:** whitespace in request; expects normalized ID and reason.
- **Fixed clock:** event timestamp always matches `now` on any machine.
- **Outputs and side effects:** checks both caller-visible outcome and refund/save/publish commands.

The rewritten test needs **no spies**, no static mocking, no real payment calls, and no sleeping. It gives a solid baseline for reviewing the remaining branches.

## 9. Minimal Test Setup: Do Not Carry Stubs From One Scenario to Another

Reviews must inspect `@BeforeEach` carefully. Setup like this creates noise:

~~~java
@BeforeEach
void setUp() {
    service = new CancelOrderService(
        orders, refunds, store, publisher, clock
    );

    // Happy-path stubs forced onto every test:
    when(orders.findById("ORD-17"))
        .thenReturn(Optional.of(
            new OrderSnapshot(
                "ORD-17", OrderState.CONFIRMED, 5_000L
            )
        ));
    when(refunds.refund("ORD-17", 5_000L))
        .thenReturn(true);
}
~~~

An "invalid request" test never calls `orders`; a "not found" test never calls `refunds`. Under strict stubbing, unused stubs raise `UnnecessaryStubbingException`. **Never resolve this by marking every stub `lenient()`.**

Balanced fixture suggestion:

~~~java
private CancelRequest validRequest() {
    return new CancelRequest(
        " ORD-17 ", " customer asked "
    );
}

private void givenConfirmedOrder(long paidMinorUnits) {
    when(orders.findById("ORD-17"))
        .thenReturn(Optional.of(
            new OrderSnapshot(
                "ORD-17", OrderState.CONFIRMED, paidMinorUnits
            )
        ));
}
~~~

That helper fits when multiple tests share the same state and key, yet **must not be called** in `NOT_FOUND` or `ALREADY_CANCELLED` tests. Those tests stub their own distinct states. Repeating a few lines when preconditions determine the branch keeps each test self-explanatory.

`@BeforeEach` should construct only the SUT and stable objects like `Clock.fixed(...)`; branch-specific stubs belong inside each test or clearly named `given...` helpers.

## 10. Reviewing Coverage by **Contract Matrix**, Not Test Count

A suite must cover branches with distinct business effects. Matrix for `CancelOrderService`:

| Scenario | Minimal stub | Output / exception | Interactions to verify |
| --- | --- | --- | --- |
| `null` request or blank orderId/reason | No stubs | `IllegalArgumentException` | Zero calls to any port. |
| Order not found | Lookup returns `Optional.empty()` | `NOT_FOUND` | No refund/save/publish. |
| Already cancelled | Lookup returns `CANCELLED` | `ALREADY_CANCELLED` | Never refund again. |
| Already shipped | Lookup returns `SHIPPED` | `NOT_CANCELLABLE` | No refund/save/publish. |
| Paid amount `0`/negative | Lookup returns `CONFIRMED` with bad amount | `IllegalStateException` | No refund/save/publish. |
| Refund declined | Lookup `CONFIRMED`, refund returns `false` | `REFUND_DECLINED` | No save/publish. |
| Refund infra error | Lookup has order, refund throws | Exception propagates | No save/publish. |
| Save error | Lookup/refund succeed; store throws | Exception propagates | No publish. |
| Publish error | Lookup/refund/save succeed; publisher throws | Exception propagates | Save **was called**. |
| Success | Lookup has order, refund `true` | `CANCELLED` with right total | Refund once, save and event with exact payload/time. |

The matrix forces reviewers to ask: **"Which invariant does this test protect?"** If distinct business scenarios are all checked via `assertNotNull(...)`, evidence is missing.

## 11. Reviewed Sample Test Suite

This class extends the happy path using the exact Java 17 types from Sections 5–6. In real projects, keep **one final suite**, rather than maintaining both a separate happy-path class and a duplicate full suite.

~~~java
package example.cancellation;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CancelOrderServiceTest {
    @Mock OrderLookup orders;
    @Mock RefundPort refunds;
    @Mock CancellationStore store;
    @Mock CancellationPublisher publisher;

    private final Instant now =
        Instant.parse("2026-01-10T10:00:00Z");

    private CancelOrderService service;

    @BeforeEach
    void setUp() {
        service = new CancelOrderService(
            orders,
            refunds,
            store,
            publisher,
            Clock.fixed(now, ZoneOffset.UTC)
        );
    }

    private CancelRequest validRequest() {
        return new CancelRequest(
            " ORD-17 ", " customer asked "
        );
    }

    private void givenOrder(
            OrderState state, long amount) {
        when(orders.findById("ORD-17"))
            .thenReturn(Optional.of(
                new OrderSnapshot("ORD-17", state, amount)
            ));
    }

    @Test
    void requestSaiThiKhongGoiCongNgoai() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.cancel(
                new CancelRequest("ORD-17", "  ")
            )
        );

        verifyNoInteractions(
            orders, refunds, store, publisher
        );
    }

    @Test
    void khongTimThayThiKhongRefund() {
        when(orders.findById("ORD-17"))
            .thenReturn(Optional.empty());

        CancelOutcome result =
            service.cancel(validRequest());

        assertEquals(
            new CancelOutcome(
                "ORD-17", CancelStatus.NOT_FOUND, 0L
            ),
            result
        );
        verifyNoInteractions(refunds, store, publisher);
    }

    @Test
    void daHuyThiKhongRefundLanHai() {
        givenOrder(OrderState.CANCELLED, 5_000L);

        CancelOutcome result =
            service.cancel(validRequest());

        assertEquals(
            new CancelOutcome(
                "ORD-17", CancelStatus.ALREADY_CANCELLED, 0L
            ),
            result
        );
        verifyNoInteractions(refunds, store, publisher);
    }

    @Test
    void daGiaoHangThiKhongDuocHuy() {
        givenOrder(OrderState.SHIPPED, 5_000L);

        CancelOutcome result =
            service.cancel(validRequest());

        assertEquals(
            new CancelOutcome(
                "ORD-17", CancelStatus.NOT_CANCELLABLE, 0L
            ),
            result
        );
        verifyNoInteractions(refunds, store, publisher);
    }

    @Test
    void tienDaTraKhongHopLeThiKhongRefund() {
        givenOrder(OrderState.CONFIRMED, 0L);

        assertThrows(
            IllegalStateException.class,
            () -> service.cancel(validRequest())
        );
        verifyNoInteractions(refunds, store, publisher);
    }

    @Test
    void refundTuChoiThiKhongLuuKhongPhatEvent() {
        givenOrder(OrderState.CONFIRMED, 5_000L);
        when(refunds.refund("ORD-17", 5_000L))
            .thenReturn(false);

        CancelOutcome result =
            service.cancel(validRequest());

        assertEquals(
            new CancelOutcome(
                "ORD-17", CancelStatus.REFUND_DECLINED, 0L
            ),
            result
        );
        verifyNoInteractions(store, publisher);
    }

    @Test
    void refundNemExceptionThiKhongLuuKhongPhatEvent() {
        givenOrder(OrderState.CONFIRMED, 5_000L);
        when(refunds.refund("ORD-17", 5_000L))
            .thenThrow(
                new RefundUnavailableException("Provider down")
            );

        RefundUnavailableException thrown = assertThrows(
            RefundUnavailableException.class,
            () -> service.cancel(validRequest())
        );

        assertEquals("Provider down", thrown.getMessage());
        verifyNoInteractions(store, publisher);
    }

    @Test
    void saveNemExceptionThiKhongPhatEvent() {
        givenOrder(OrderState.CONFIRMED, 5_000L);
        when(refunds.refund("ORD-17", 5_000L))
            .thenReturn(true);

        doThrow(new StorageUnavailableException("DB down"))
            .when(store).save(new CancelledRecord(
                "ORD-17", "customer asked", 5_000L
            ));

        StorageUnavailableException thrown = assertThrows(
            StorageUnavailableException.class,
            () -> service.cancel(validRequest())
        );

        assertEquals("DB down", thrown.getMessage());
        verifyNoInteractions(publisher);
    }

    @Test
    void publishNemExceptionThiSaveDaDuocYeuCau() {
        givenOrder(OrderState.CONFIRMED, 5_000L);
        when(refunds.refund("ORD-17", 5_000L))
            .thenReturn(true);

        doThrow(new PublishUnavailableException("Broker down"))
            .when(publisher).publish(new OrderCancelledEvent(
                "ORD-17", "customer asked", 5_000L, now
            ));

        PublishUnavailableException thrown = assertThrows(
            PublishUnavailableException.class,
            () -> service.cancel(validRequest())
        );

        assertEquals("Broker down", thrown.getMessage());

        // Do not claim DB committed or rolled back.
        verify(store).save(new CancelledRecord(
            "ORD-17", "customer asked", 5_000L
        ));
    }

    @Test
    void refundDuocThiLuuPhatEventVaTraCancelled() {
        givenOrder(OrderState.CONFIRMED, 5_000L);
        when(refunds.refund("ORD-17", 5_000L))
            .thenReturn(true);

        CancelOutcome actual =
            service.cancel(validRequest());

        assertEquals(
            new CancelOutcome(
                "ORD-17", CancelStatus.CANCELLED, 5_000L
            ),
            actual
        );
        verify(refunds).refund("ORD-17", 5_000L);
        verify(store).save(new CancelledRecord(
            "ORD-17", "customer asked", 5_000L
        ));
        verify(publisher).publish(new OrderCancelledEvent(
            "ORD-17", "customer asked", 5_000L, now
        ));
    }
}
~~~

**Review commentary on this suite:**

- Every test calls **`CancelOrderService.cancel(...)` on the real SUT**.
- Minimal shared fixture: wiring and fixed clock; each test adds branch-specific stubs.
- `givenOrder(...)` stubs only lookup; it does not assume `refund == true` for tests expecting `false` or an exception.
- "Not found," "already cancelled," and "shipped" branches all forbid refund, store, and publisher.
- `void` method exceptions use `doThrow(...)`, never `when(store.save(...))`.
- `verify(refunds).refund(...)` is deliberate: **refund count and amount** are high-risk business invariants.
- Fixed clock gives events exact expected `Instant` values without wall-clock sleeps.

This is a **sample for learners to review**, not complete production validation. If refunds can have an "outcome unknown" status or cancellations span multiple transactions, expand the contract and adjust tests accordingly.

## 12. Fault Detection: Imagining Meaningful Mutations

To check whether tests genuinely guard logic, ask the inverse question:

> "If someone breaks one production line in a business-meaningful way, which test turns red?"

| Hypothetical mutation in `CancelOrderService` | Test expected to catch it | Evidence type |
| --- | --- | --- |
| Remove `request.reason().isBlank()` validation | `requestSaiThiKhongGoiCongNgoai` | Exception + zero port calls. |
| Skip trimming `orderId` | Lookup stubs `"ORD-17"` and output check; happy path. | Distinguishing data. |
| Allow cancelling `SHIPPED` orders | `daGiaoHangThiKhongDuocHuy` | Status + no refund. |
| Refund a second time for `CANCELLED` orders | `daHuyThiKhongRefundLanHai` | Negative verification. |
| Refund `4_000` instead of `5_000` | Happy path with concrete stub + `verify(refunds)`. | Interaction argument. |
| Still save when refund returns `false` | `refundTuChoiThiKhongLuuKhongPhatEvent` | Negative verification. |
| Still publish when save fails | `saveNemExceptionThiKhongPhatEvent` | Exception + negative verification. |
| Forget to call publisher | Happy path `verify(publisher)`. | Critical interaction. |
| Publish event with untrimmed reason | Happy path `verify(publisher).publish(expected)`. | Value-based record payload. |
| Use `Instant.now()` instead of injected clock | Happy path expected event timestamp `now`; likely fails. | Time control. |
| Swallow refund exception and return `CANCELLED` | `refundNemExceptionThiKhongLuuKhongPhatEvent` | Exception + side effect. |

This table does not mean **mutation testing was executed**. It is a **manual mutation review**: predicting how tests react to broken code. If your project uses a tool like PIT, verify empirically in a dedicated workflow. Never present theoretical checks as executed mutation-tool results.

### "Having Coverage" Does Not Equal "Catching Bugs"

A test passing through `if (order.state() == SHIPPED)` achieves line and branch coverage, yet if it asserts only `assertNotNull(result)`, a wrong status still passes. **Coverage tells you which code ran; fault detection depends on test assertions and oracles.**

Do not run full builds inside authoring steps; when applying this in real repos, test reports and mutation results provide **supplementary evidence**, never replacing contract review.

## 13. Clarity: Naming, Test Data, and Right-Sized Abstraction

Compare:

~~~java
// Too vague:
@Test
void test1() {
    prepare(1, true, false);
    runAndCheck(4);
}
~~~

with:

~~~java
@Test
void refundTuChoiThiKhongLuuKhongPhatEvent() {
    givenOrder(OrderState.CONFIRMED, 5_000L);
    when(refunds.refund("ORD-17", 5_000L))
        .thenReturn(false);

    CancelOutcome result = service.cancel(validRequest());

    assertEquals(CancelStatus.REFUND_DECLINED, result.status());
    verifyNoInteractions(store, publisher);
}
~~~

The second version is slightly longer, yet reviewers immediately read **Given (paid order, refund false)**, **When (cancel)**, and **Then (no save/no publish)**. Naming a helper `givenOrder` is far clearer than `prepare(1, true, false)`.

Practical improvements:

1. **Test name = context + expected behavior**, never just `"shouldWork"`.
2. **Distinguishing data:** `5_000L` refund, `ORD-17` ID, reason with whitespace to exercise trimming.
3. **Never hide Act** inside a helper like `executeAndAssertEverything()`.
4. **Keep key assertions inside the test**, instead of delegating to an opaque `verifyStandardThings()`.
5. **Extract wiring and stable fixtures**, while leaving branch-deciding stubs visible inside each test or concise helpers.

Do not chase DRY to the point of deleting every `when(...)` line. Tests are living documentation and must explain themselves.

## 14. Isolation: More Than Just Having `@Mock`

**Isolation** spans multiple dimensions:

| Factor | Risk | Good practice |
| --- | --- | --- |
| **Object under test** | Mocking SUT skips real logic. | Instantiate real SUT via constructor / controlled `@InjectMocks`. |
| **I/O** | Unintended HTTP/DB/broker calls in unit tests. | Mock boundary interfaces; integration-test adapters separately. |
| **Time** | `Instant.now()` / `Thread.sleep(...)` cause drift. | Inject `Clock` or fake scheduler when time is contractual. |
| **Random/UUID** | Non-reproducible expected values across runs. | Inject ID sources; use controlled seeds/fakes. |
| **Threads** | Verifying before callbacks complete; leaked tasks. | Wait on futures/latches or controllable executors; clean up. |
| **Test order** | Test A's leftover state makes Test B pass/fail. | Fresh fixture per test; zero order dependence. |
| **Global/static** | `MockedStatic`, singleton caches, system properties leak state. | Explicit scopes with `try-with-resources` / restore in `finally`. |
| **Spring context** | Local `@Mock` fails to replace Spring bean used by SUT. | Use version-appropriate bean overrides or pure JUnit + Mockito. |

In this example, all outbound ports are fresh per-test mocks and `Clock.fixed(...)` provides immutable time. **There is zero networking, database, broker, or real sleeping.**

However, **isolation does not mean stripping out collaborator logic everywhere**. When testing how an HTTP adapter builds requests, **the adapter itself must run** against a test server or contract harness; mocking the adapter makes the test meaningless. Identify your SUT before deciding what to replace.

## 15. Choosing Mock, Stub, Fake, or Spy Based on What Needs Verification

| Test double | Strength | When to use | Sign of misuse |
| --- | --- | --- | --- |
| **Stub** (can be a Mockito mock stubbed only) | Supplies deterministic inputs. | Lookup returns `Optional.of(...)`, refund returns `false`. | Test calls stub directly and asserts its own canned value. |
| **Mock** | Records interactions for `verify`, `ArgumentCaptor`. | Proving zero refunds or exact save/publish payloads. | Verifying every internal call, making tests brittle. |
| **Fake** | Lightweight stateful implementation, typically in-memory. | Asserting final state or combining multiple read/write calls. | Reimplementing a complex production database. |
| **Spy** | Runs real implementation while intercepting select calls. | Legacy code genuinely requiring partial mocking under tight control. | Spying on the SUT itself and stubbing the method under test. |

Example stateful recording fake:

~~~java
import java.util.ArrayList;
import java.util.List;

final class InMemoryCancellationStore
        implements CancellationStore {
    private final List<CancelledRecord> saved =
        new ArrayList<>();

    @Override
    public void save(CancelledRecord record) {
        saved.add(record);
    }

    List<CancelledRecord> savedRecords() {
        return List.copyOf(saved);
    }
}
~~~

Test using a fresh fake each run:

~~~java
InMemoryCancellationStore fakeStore =
    new InMemoryCancellationStore();

CancelOrderService service = new CancelOrderService(
    orders, refunds, fakeStore, publisher,
    Clock.fixed(now, ZoneOffset.UTC)
);

// After Arrange + successful service.cancel(validRequest()):
assertEquals(
    List.of(new CancelledRecord(
        "ORD-17", "customer asked", 5_000L
    )),
    fakeStore.savedRecords()
);
~~~

This snippet is **part of a test already configured with mocks `orders/refunds/publisher` and `now`**, not a standalone runnable file. It verifies **fake state**, not real SQL or transactions.

With a single `save(...)` method and record `equals`, `verify(store).save(expected)` can be simpler than a fake. Never introduce a fake just to show off extra test-double varieties.

## 16. Interactions and `ArgumentCaptor`: Just Enough to Guard Contracts

On the happy path, because `CancelledRecord` and `OrderCancelledEvent` are `record` types, verifying against expected values is clean:

~~~java
verify(store).save(new CancelledRecord(
    "ORD-17", "customer asked", 5_000L
));

verify(publisher).publish(new OrderCancelledEvent(
    "ORD-17", "customer asked", 5_000L, now
));
~~~

When payloads have many dynamic fields, timestamps, or lack suitable `equals`, `ArgumentCaptor` inspects what the SUT constructed:

~~~java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

// Placed after service.cancel(validRequest()) succeeds:
ArgumentCaptor<OrderCancelledEvent> captor =
    ArgumentCaptor.forClass(OrderCancelledEvent.class);

verify(publisher).publish(captor.capture());

OrderCancelledEvent event = captor.getValue();
assertAll(
    () -> assertEquals("ORD-17", event.orderId()),
    () -> assertEquals("customer asked", event.reason()),
    () -> assertEquals(5_000L, event.refundMinorUnits()),
    () -> assertEquals(now, event.occurredAt())
);
~~~

This is an **alternative** to `verify(publisher).publish(expectedEvent)`; you do not need both. The captor reads the call recorded on the **mock publisher** after the real SUT executes—it does not intercept calls inside production code directly.

### Do We Need `InOrder`?

If the contract mandates **never publish before requesting save**, add a dedicated ordering test:

~~~java
import static org.mockito.Mockito.inOrder;

import org.mockito.InOrder;

// After invoking SUT on the happy path:
InOrder order = inOrder(store, publisher);
order.verify(store).save(new CancelledRecord(
    "ORD-17", "customer asked", 5_000L
));
order.verify(publisher).publish(new OrderCancelledEvent(
    "ORD-17", "customer asked", 5_000L, now
));
~~~

Never force `lookup → refund → save → publish` strictly just to make tests look "tight." When business logic can safely reorder reads or add caching without changing outcomes, extra ordering assertions make valid refactors fail.

**Refund count** has financial impact; verifying `verify(refunds).refund("ORD-17", 5_000L)` on the happy path and `verifyNoInteractions(refunds)` when already cancelled is well justified—unlike counting calls to getters or loggers.

## 17. Argument Matchers and Default Answers: How Tests Turn Falsely Green

In Mockito, unstubbed primitive-returning methods return defaults—for example, `boolean` defaults to `false`. Forgetting:

~~~java
when(refunds.refund("ORD-17", 5_000L))
    .thenReturn(false);
~~~

allows the `REFUND_DECLINED` test to pass anyway via default `false`—even though Arrange failed to state "provider declined." **Write explicit stubs** so scenarios stay self-documenting, and verify outcomes/interactions to avoid relying on defaults.

Overly broad matchers also let bugs pass unnoticed:

~~~java
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.anyString;

// Risky when amount accuracy matters:
when(refunds.refund(anyString(), anyLong()))
    .thenReturn(true);
~~~

If the service accidentally refunds `4_000L` instead of `5_000L`, the stub still returns `true`. If the test only asserts status `CANCELLED`, the wrong amount escapes. In refund business tests, prefer:

~~~java
when(refunds.refund("ORD-17", 5_000L))
    .thenReturn(true);

verify(refunds).refund("ORD-17", 5_000L);
~~~

When matchers are genuinely needed, apply matchers to every parameter in that invocation:

~~~java
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.anyString;

// When test ignores orderId yet requires exact amount:
when(refunds.refund(anyString(), eq(5_000L)))
    .thenReturn(true);
~~~

**Never** mix matchers and raw literals like `when(refunds.refund(anyString(), 5_000L))`. And never pass matchers as business data into `CancelRequest`.

## 18. Strict Stubbing, Lifecycle, and Shared Setup

`MockitoExtension` manages `@Mock` lifecycles in JUnit Jupiter. Under strict stubbing, Mockito flags:

| Symptom | Typical cause | Preferred fix |
| --- | --- | --- |
| `UnnecessaryStubbingException` | Declared stub unused by the test's branch. | Delete or move stub out of `@BeforeEach` into the specific test. |
| `PotentialStubbingProblem` | Mock called with arguments differing from strict stub. | Check ID, amount, method/overload, and which mock was injected. |
| `Wanted but not invoked` | `verify(...)` expected a call that did not occur. | Check which branch SUT entered, wiring, or async completion. |
| `InvalidUseOfMatchersException` | Matcher used outside stubbing/verify or mixed with literals. | Wrap remaining literals in `eq(...)` or drop unnecessary matchers. |
| `NoInteractionsWanted` | Forbidden port actually received a call. | Distinguish production bug from overly broad verification. |

Setup **to avoid**:

~~~java
@BeforeEach
void prepareAll() {
    // Even invalid-input tests do not use these stubs:
    when(orders.findById("ORD-17"))
        .thenReturn(Optional.of(...));
    when(refunds.refund("ORD-17", 5_000L))
        .thenReturn(true);
}
~~~

`Optional.of(...)` above is shorthand illustrating shared setup, **not valid Java as-is**; substitute a real `OrderSnapshot` if compiling. Fix by removing stubs from `prepareAll`, not by sprinkling `lenient()` or `Mockito.reset(mock)` after each test.

### `@InjectMocks` and Spring Do Not Mean Mocking the SUT

`@InjectMocks CancelOrderService service` constructs/injects a **real SUT** with mock dependencies; it **differs from** `@Mock CancelOrderService service`. Prefer explicit constructors when you want visible dependencies and `Clock.fixed(...)` injection.

In `@SpringBootTest`, a local `@Mock` does not automatically override a Spring bean; use bean-override mechanisms like `@MockitoBean` (Spring Framework 6.2+) or legacy equivalents when testing contexts. **Never mock the service bean when testing service business logic.** When the SUT is a controller, mocking the service dependency is completely appropriate.

## 19. Reviewing Async Cases and Resource Leaks

A solid synchronous suite does not guarantee safety once a service adopts `CompletionStage` or worker threads. When reviewing async tests, ask:

- **Is there a future/completion signal** covering the entire workflow under test?
- Does `verifyNoInteractions(...)` run **after** the workflow completes, not right after `submit(...)` before callbacks run?
- Are arbitrary `Thread.sleep(...)` calls used to "wait for workers"?
- Can executors, threads, sockets, or global mocks leak past test completion?
- Do timeouts **bound waiting** to prevent hangs, without using wall-clock time as a business oracle?
- Do tests intend to verify true thread-safety/interleaving or only async logic? Fake executors do not prove thread safety.

Proper completion-waiting skeleton:

~~~java
import java.util.concurrent.TimeUnit;

// Illustrates a separate async SUT with this contract:
CancelOutcome actual = asyncService.cancelAsync(request)
    .toCompletableFuture()
    .get(2, TimeUnit.SECONDS);

// Once the future representing the full workflow has completed:
assertEquals(CancelStatus.CANCELLED, actual.status());
verify(publisher).publish(expectedEvent);
~~~

`asyncService`, `request`, and `expectedEvent` belong to a **separate async fixture**, not variables in Section 6's synchronous `CancelOrderService`.

If a future signals only "request accepted" while event emission runs *fire-and-forget*, `get(...)` on that future **is insufficient** to prove downstream interactions finished. Design explicit completion signals or inject controllable executors/schedulers.

### Cleanup Must Run Even When Assertions Fail

With real pools:

~~~java
ExecutorService pool = Executors.newSingleThreadExecutor();
try {
    // Coordinate workers via Future/CountDownLatch with timeout.
    // Assert after confirming workflow completion.
} finally {
    pool.shutdownNow();
}
~~~

This **skeleton** requires `java.util.concurrent.ExecutorService` and `Executors` imports. In real tests, release latches inside `finally` and call bounded `awaitTermination(...)` so background threads never interfere with subsequent tests.

## 20. Unit-Test Fault-Detection Boundaries vs. System Risks

Never claim a `CancelOrderService` unit test verified real refunds or real transactions just because mocks received the right calls. Distinguish:

| Risk | What Mockito unit tests prove | Additional tests needed |
| --- | --- | --- |
| Double refund when order is `CANCELLED` | Does not call mock refund on this branch. | Idempotency/concurrency tests under concurrent requests. |
| Service sends wrong amount | `RefundPort.refund` receives exact amount from given snapshot. | Payment provider contract: units, request IDs, status/error mapping. |
| Refund succeeds yet DB save fails | Exception propagates without publishing in sync demo. | Transaction/saga/compensation/reconciliation per real architecture. |
| Save succeeds yet broker fails | Java mock received `save`; publisher mock threw. | Outbox and retry/consumer contracts if required. |
| Wrong event timestamp | `Clock.fixed` + payload timestamp verification. | Serializer/timezone/schema in adapter/event contract tests. |
| HTTP endpoint returns wrong status | Service logic returns exact `CancelStatus`. | Controller/MVC tests with real status mapping. |
| Duplicate events on retry | SUT called once; observes only that test's calls. | Idempotent publisher/consumer + integration/load/concurrency tests. |

Boundary clarity is an **evidence discipline**: tests prove only what actually executed and was observed. You cannot prove an adapter has no bugs when the adapter itself was replaced by a mock.

## 21. Re-Scoring and Prioritizing Improvements by Risk

Suggested review priority order:

| Priority | Finding | Rationale |
| --- | --- | --- |
| **P0** | SUT itself mocked; test runs zero production logic. | False-green test; zero business coverage. |
| **P0** | Refund/save/publish missing negative verification on forbidden branches. | Risks financial loss or wrong notifications. |
| **P1** | Asserts status without checking refund amount / key payloads. | Data corruption escapes despite right status. |
| **P1** | Test hits real I/O or depends on clock/threads/test order. | Flakiness and data risk; non-independent suite. |
| **P1** | Shared fixture creates unused stubs or overrides results. | Hard to read; occasionally masks wrong branches. |
| **P2** | Vague test names, opaque helpers, duplicated wiring. | Raises reading and maintenance costs. |
| **P2** | Verifying unrequired call order, read counts, or logs. | Valid refactoring turns tests red. |

Prioritize by **failure impact and likelihood of escape**, not lines of test code edited. Fixing a double-refund gap outweighs renaming `givenOrder(...)`.

### Before and After Review

| Criterion | Before: `WeakCancelOrderTest` | After: `CancelOrderServiceTest` |
| --- | --- | --- |
| Real SUT | No | Yes. |
| Branch setup | Stubbed SUT output directly | Stubs lookup/refund per branch. |
| Distinguishing data | Weak | Clear amount, ID, reason, timestamp. |
| Failure branches | None | Validation, not found, shipped, already cancelled, declined, exceptions. |
| Forbidden effects | None | Negative verification on exact ports. |
| Time | Unchecked | Fixed clock; event timestamp oracle. |
| Infrastructure boundaries | Unstated | Explicitly notes DB/provider/broker limits. |
| Refactor resilience | Catches no logic changes | Guards outcomes and business side effects rather than private calls. |

Not every test class needs as many tests as this example. A pure function may need only value assertions; a transactional adapter needs real integration tests. **Review according to the SUT's contract.**

## 22. Practice Exercises: Reviewing a Flawed Suite Yourself

### Exercise A — Evaluate a Green Yet Misguided Test

Given:

~~~java
@Test
void cancelled() {
    CancelOrderService sut = mock(CancelOrderService.class);

    when(sut.cancel(new CancelRequest("ORD-17", "customer")))
        .thenReturn(new CancelOutcome(
            "ORD-17", CancelStatus.CANCELLED, 5_000L
        ));

    assertEquals(
        CancelStatus.CANCELLED,
        sut.cancel(new CancelRequest(
            "ORD-17", "customer"
        )).status()
    );
}
~~~

**Task:** score all three axes 0–2, name one production mutation this test fails to catch, and rewrite it using the real SUT and port mocks. **Hint:** dropping the refund call cannot fail the original test; in the rewrite, assert the outcome and `verify(refunds).refund("ORD-17", 5_000L)`.

### Exercise B — Remove Redundant Shared Setup

This fixture serves both invalid-input and happy-path tests:

~~~java
@BeforeEach
void setUp() {
    service = new CancelOrderService(
        orders, refunds, store, publisher, clock
    );
    when(orders.findById("ORD-17"))
        .thenReturn(Optional.of(new OrderSnapshot(
            "ORD-17", OrderState.CONFIRMED, 5_000L
        )));
    when(refunds.refund("ORD-17", 5_000L))
        .thenReturn(true);
}
~~~

**Task:** move both stubs into the tests that use them; explain why invalid-input tests need no stubs and why marking everything `lenient()` is not the preferred fix.

### Exercise C — Protect the No-Double-Refund Invariant

Write a test for an `OrderState.CANCELLED` order:

1. Lookup returns the cancelled snapshot.
2. `service.cancel(validRequest())` returns `ALREADY_CANCELLED`.
3. `verifyNoInteractions(refunds, store, publisher)`.
4. Name a mutation that turns the test red: removing the `ALREADY_CANCELLED` check.

**Bonus:** When two concurrent requests both observe `CONFIRMED`, does this synchronous test prove no double refund occurs? **No.** Idempotency/locking and dedicated concurrency/integration tests are required.

### Exercise D — Compare `ArgumentCaptor` vs. Expected Record

Try checking `OrderCancelledEvent` both ways: (1) `verify(publisher).publish(new OrderCancelledEvent(...))` and (2) `ArgumentCaptor<OrderCancelledEvent>` asserting each field. Pick the more readable option when `record.equals` suffices, and describe a dynamic-payload case without suitable `equals` where a captor is worthwhile.

### Exercise E — Tighten Overly Broad Matchers

Current test:

~~~java
when(refunds.refund(anyString(), anyLong()))
    .thenReturn(true);
assertEquals(
    CancelStatus.CANCELLED,
    service.cancel(validRequest()).status()
);
~~~

**Task:** add proper lookup setup, stub refund with `"ORD-17"` and `5_000L`, assert refunded amount, and verify store/publisher payloads. Give an example where "refund `4_000` instead of `5_000`" escapes the original version.

### Exercise F — Review Isolation

A suite uses `Clock.systemUTC()` to assert timestamps against `Instant.now()`, `Thread.sleep(200)` to wait for async events, and a `static List<CancelledRecord> saved` mutated by multiple tests.

**Task:** identify every source of flakiness and propose `Clock.fixed`, completion signals, and per-test fixture state with proper cleanup. Distinguish business unit tests from event-adapter integration tests.

### Exercise G — Score and Present Evidence

Pick three tests of your own. For each, fill out:

~~~text
Test name:
Contract:
Real SUT:
Replaced dependencies:
Key assertions / verifications:
Dangerous mutation caught:
Nondeterminism / shared state:
Clarity / Isolation / Fault detection (0..2):
Single highest-priority change:
~~~

If you score fault detection `2/2`, you must name **at least one meaningful bug** and the assertion catching it. Never cite "the test is green" as sole proof.

## 23. Acceptance Checklist When Reviewing a Unit Test Suite

- **Purpose:** Can you state one business contract per test?
- **Real SUT:** Does the test execute the real implementation instead of stubbing the SUT method itself?
- **Naming:** Do names express *when → expected outcome* instead of `test1`/`success`?
- **Given–When–Then:** Are branch conditions, Act, and expectations visible in the same test?
- **Fixtures:** Does `@BeforeEach` handle mainly SUT/wiring without stubbing every branch?
- **Data:** Are distinguishing values used so arithmetic, ID, or normalization bugs fail tests?
- **Dependencies:** Are mocks, stubs, fakes, and spies chosen per responsibility?
- **No external I/O:** Do unit tests avoid unintended real HTTP, DB, or broker calls?
- **Clocks/IDs:** Are time and randomness controlled when part of the contract?
- **Isolation:** Do mocks/fakes start fresh per test with zero test-order dependence?
- **Async:** Do tests await completion signals and clean up threads/executors instead of sleeping?
- **Assertions:** Do tests assert key statuses, amounts, exceptions, or state?
- **Side effects:** Do tests verify refund/save/event amounts, payloads, and preconditions?
- **Negative paths:** Do missing/cancelled/shipped/declined paths forbid downstream interactions?
- **Captors:** Used only when inspecting complex payloads, not just because the API exists?
- **Matchers:** Tight enough so wrong IDs or amounts fail?
- **Strictness:** Unused/mismatched stubs fixed at the source rather than enabling global leniency?
- **Verifications:** Avoid using `verifyNoMoreInteractions` and `InOrder` to freeze every implementation detail?
- **Fault detection:** Can you name specific bugs/mutations each test catches?
- **Boundaries:** Avoid claiming DB commits, exactly-once refunds, or broker delivery from mocked unit tests?
- **Risk-based review:** Prioritize financial loss, corrupted state, and wrong events ahead of minor formatting tweaks?
- **Regression:** When working in real repos, run targeted tests, full suites, and inspect test discovery/reports?
- **Maintainability:** Can valid refactors preserving the contract succeed without spurious test failures?

**References:** [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/), [Mockito API](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/Mockito.html), [Mockito `ArgumentCaptor`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/ArgumentCaptor.html), [Mockito `MockitoExtension`](https://javadoc.io/doc/org.mockito/mockito-junit-jupiter/latest/org/mockito/junit/jupiter/MockitoExtension.html), [Mockito `Strictness`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/quality/Strictness.html), and [Java 17 `Clock.fixed`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html#fixed(java.time.Instant,java.time.ZoneId)). Cross-check docs with your project's actual dependency versions when applying.

**Takeaway:** Reviewing a test suite balances **clarity** (readable contracts), **isolation** (real SUT, controlled dependencies and time, zero state leaks), and **fault detection** (strong outcome assertions, key side-effect checks, and forbidden-branch guards). A green test that merely confirms its own stubbed data protects nothing in production. A test verifying every internal detail likewise creates maintenance drag. Use scenario matrices, test against meaningful hypothetical mutations, and choose doubles matching each boundary: your Mockito suite will **catch real bugs while remaining resilient to refactoring**.
