# Distinguishing Business Processing Order from Internal Implementation Details

## 1. Why "Right Call Order" Does Not Guarantee "Right Business Logic"

A Java unit test using Mockito can record every call to mocks and verify them in the exact order of the current code:

~~~java
InOrder order = inOrder(
        catalog, inventory, payments, repository, events);

order.verify(catalog).unitPrice("BOOK-1");
order.verify(inventory).reserve("BOOK-1", 2);
order.verify(payments).charge("ORD-42", amount);
order.verify(repository).save(expectedOrder);
order.verify(events).publish(expectedEvent);
order.verifyNoMoreInteractions();
~~~

The test looks "strict" because it lists every step. Yet suppose the engineering team changes how pricing is fetched, adds caching, or computes tax with a different algorithm without **changing the ordering contract**. The test might break simply because the catalog lookup order shifted or a valid interaction was added.

Conversely, if the service **charges payment before reserving stock**, and stock turns out to be unavailable, that change has **serious business consequences**. A test that fails to verify the *reserve before charge* relationship could let that bug slip through.

The core lesson:

> **Only constrain ordering when a before/after relationship is a business correctness condition; do not constrain ordering merely because today's code happens to run that way.**

This lesson belongs to the **Business Logic Testing** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module: practicing test doubles and Mockito to isolate dependencies in Java unit tests, from stubbing and argument matchers to `verify` and `ArgumentCaptor`; distinguishing mock, stub, fake, and spy; and verifying just enough interaction to avoid brittle tests during refactoring. Its specific focus is **distinguishing business processing order from internal implementation details**.

After this lesson, you will be able to:

1. Translate business requirements into **ordering relationships to protect**, rather than copying method call sequences verbatim.
2. Distinguish **mandatory** order, **interchangeable** order, and order with **insufficient information to decide**.
3. Use `InOrder` to verify causal relationships across appropriate mocks, paired with outcome assertions.
4. Write tests for both happy paths and failure branches: reserve, charge, save order, publish event, and release reservation on payment failure.
5. Understand why `InOrder` only verifies observable calls, without proving the database committed or events reached the broker.
6. Avoid overly broad `verifyNoMoreInteractions`/`times`/matchers without a business justification.
7. Design tests that allow valid refactoring while still catching unsafe ordering mistakes.

## 2. How Do "Business Order" and "Implementation Order" Differ?

**Business processing order** is a before/after relationship that, if violated, causes external outcomes or state to no longer satisfy requirements.

For example, in an order-placement workflow:

- Stock must be reserved **before** requesting payment.
- After payment is declined, reserved stock must be released.
- Publish the `OrderPlaced` event only once the order state has been recorded per the storage contract.
- When input is invalid, zero external side effects may occur.

**Internal implementation order** merely describes how the code chooses to organize its work:

- Whether `normalizeSku` runs before or after `parseQuantity`, as long as validation is correct.
- Computing subtotal before or after building an intermediate value object.
- Using a helper to construct a DTO before or after preparing log contents.
- Checking a cache before a pure calculation vs. recomputing, if performance/caching is not part of the contract.
- Splitting a private method into two smaller methods during refactoring.

| Question | Business order | Implementation order |
| --- | --- | --- |
| Who cares? | Business domain, users, integrated systems | Code readers, compiler, module organization |
| Can changing order break outcomes or external effects? | **Yes** | Usually **no**, provided the contract holds |
| Should it be protected with `InOrder`? | Yes, when collaborator boundaries express the relation | Usually no |
| Example | `reserve → charge` | `calculateSubtotal → buildDto` |
| Should tests stay green after valid refactoring? | Provided business relations hold | **Yes** |
| Does order alone prove the business outcome? | No, still needs assertions and negative verification | No |

An ordering is not inherently "right" or "wrong" across every system. For instance, "save order before deducting stock" might be valid in a **pending-order** workflow, yet wrong in a workflow that only records an order after reserving stock. The **system's concrete contract** dictates which orderings require verification.

## 3. A Litmus Test for Deciding Whether to Verify Order

Before adding `InOrder`, ask four questions:

1. **If these two operations are swapped, could state or external effects become wrong?**
2. **Does any business spec, invariant, compliance rule, or failure scenario demand this order?**
3. **Do both operations sit at observable boundaries (mocks, events, persisted state)?**
4. **During valid implementation refactoring, should tests preserve or drop this constraint?**

Decision table:

| Two activities | Constrain order? | Reason |
| --- | --- | --- |
| Reserve stock before charging payment | **Yes** if that is the sales policy | Avoids charging for unavailable stock |
| Payment succeeds before recording a paid order | **Yes** if saved order status claims payment succeeded | Must not persist paid status when charge failed |
| Persist order before publishing `OrderPlaced` | **Yes** at event-emission level, if contract defines it so | Consumers should not see an unsaved order |
| Release reserved stock after payment declined | **Yes** | Returns held resources |
| Validate input before calling external ports | **Yes** | Blocks side effects on invalid requests |
| Compute tax before or after building DTO | Usually **no** | Computed result matters more than helper order |
| Call mapper before logger | Usually **no** | Pure code-organization detail |
| Read catalog before checking cache | **Depends on contract** | Cache hit rate / request limits may be real requirements |
| Write audit before or after payment | **Depends on audit policy** | Some systems mandate intent audits before sensitive actions |

If you do not yet know whether an order belongs to the contract, **do not infer it from source code and lock tests to it**. Clarify the policy and consequences of reordering first.

## 4. Modeling with Before/After Relations Instead of a Rigid List

Many developers imagine business order as a strict linear sequence:

~~~text
validate -> loadPrice -> calculate -> reserve -> charge -> save -> publish
~~~

Yet business logic usually requires only a **set of directed relations**:

~~~mermaid
flowchart LR
    V["Valid validation"] --> R["Reserve inventory"]
    R --> P["Charge payment"]
    P --> S["Save order"]
    S --> E["Request event publish"]
    Q["Load unit price"] --> P
    X["Calculate total"] --> P
~~~

The diagram states:

- `reserve` must happen before `charge`.
- `charge` succeeds before `save`.
- `save` before `publish`.
- Price and total must be available before charging.
- Yet the order **between** reading price and other preparation steps can be left to the implementation, subject to reservation, error, and rollback constraints.

Therefore, tests do not need to mimic **an entire linearization** of the graph. A few core verifications can suffice to protect the critical edges.

### 4.1. Common mistake: locking an entire pipeline just because it exists

~~~java
InOrder everyCall = inOrder(
        prices, inventory, payments, orders, events);

everyCall.verify(prices).unitPrice("BOOK-1");
everyCall.verify(inventory).reserve("BOOK-1", 2);
everyCall.verify(payments).charge("ORD-42", amount);
everyCall.verify(orders).save(expectedOrder);
everyCall.verify(events).publish(expectedEvent);
everyCall.verifyNoMoreInteractions();
~~~

Suppose the project adds a cache lookup or logger step before/after reading the price. If you add that mock to the list and verify everything, the test quickly turns into a line-by-line transcript of the implementation.

A better pattern is picking **business-meaningful events**, such as `inventory.reserve`, `payments.charge`, `orders.save`, and `events.publish`, and verifying the relationships needing protection.

### 4.2. Note: a single relation edge may warrant its own test

If the requirement is simply "do not charge before reserving stock," `InOrder(inventory, payments)` directly expresses that invariant. There is no need to drag catalog, logger, mapper, metrics, and cache into the same verification.

## 5. What Does Mockito `InOrder` Actually Check?

`InOrder` verifies **invocation order** on the selected mocks:

~~~java
InOrder businessOrder = inOrder(inventory, payments);

businessOrder.verify(inventory).reserve("BOOK-1", 2);
businessOrder.verify(payments).charge("ORD-42", amount);
~~~

It verifies that a matching `reserve` call occurred **before** a matching `charge` call in the interaction history of those mocks.

Understand its limits:

- `InOrder` sees **calls to Mockito mocks**, not real external system state.
- `InOrder` checks **relative order**, without asserting that no other calls occurred in between.
- Unless all interactions are constrained, unrelated calls may exist.
- Verifying order does not replace `assertEquals`, `assertThrows`, or forbidden-interaction checks.
- Call order does not prove operations **durably completed** (commit, broker ack, successful delivery).

### 5.1. `InOrder` can span multiple mocks

~~~java
InOrder sequence = inOrder(inventory, payments, orders, events);

sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge("ORD-42", amount);
sequence.verify(orders).save(expectedOrder);
sequence.verify(events).publish(expectedEvent);
~~~

Here `InOrder` checks a business chain across dependency boundaries, not merely call order on a single mock.

### 5.2. `InOrder` only checks what was requested

If there is another call on another mock that the test does not mention, `InOrder` does not fail over that call. This is a **helpful property** to avoid over-constraining the implementation, yet it also means you must add explicit verification when unintended interactions are truly forbidden.

For example, if after payment fails the service **must not** save the order or publish an event:

~~~java
verifyNoInteractions(orders, events);
~~~

This check addresses a different requirement than `InOrder`: **preventing side effects**, rather than ordering permitted side effects.

### 5.3. `InOrder.verifyNoMoreInteractions` differs from `Mockito.verifyNoMoreInteractions`

`sequence.verifyNoMoreInteractions()` checks for invocations **after the last verified invocation** in the order being checked. It does not necessarily catch all earlier unverified invocations.

`Mockito.verifyNoMoreInteractions(mock1, mock2)` is stricter for the passed mocks: it checks there are no remaining **unverified** interactions anywhere in the recorded history.

Do not use either method as a "clean test certificate." Only forbid extra interactions when the **business contract** genuinely forbids them.

## 6. From Prose Requirements to Test Contracts

Example requirement:

> When a customer orders 2 books and stock is available, the system must reserve stock before charging payment; only after payment succeeds may it save the order and request publishing the event. If payment is declined, the system must release the reserved stock and neither save nor publish a successful order.

Translated into observable rules:

| Rule | Input/branch | What to assert or verify |
| --- | --- | --- |
| Do not charge before securing stock | In stock | `reserve` occurs before `charge` |
| Do not save successful order before payment | Payment succeeds | `charge` before `save` |
| Publish event only after recording order | Success | `save` before `publish` |
| Do not publish event when declined | Payment fails | `verifyNoInteractions(orders, events)` |
| Release stock after payment declined | Payment fails | `charge` before `release` |
| Do not charge when stock cannot be reserved | Out of stock | No `charge` |
| Do not call dependencies on invalid request | Validation fails | `verifyNoInteractions(...)` |
| Total and order data accurate | Success | `assertEquals(expectedOrder, actual)` |

Notice: this business chain **does not require** tests to verify private method names, mappers, logs, or `BigDecimal` arithmetic step order, provided outputs and invariants hold.

## 7. Running Example: `PlaceOrderService` with Five Ports

We write a Java 17 ordering service. Five collaborators are injected:

- `PricePort`: looks up unit price for an SKU.
- `InventoryPort`: reserves and releases inventory.
- `PaymentPort`: charges payment and returns a transaction receipt.
- `OrderStore`: persists paid orders.
- `OrderEvents`: requests publishing the `OrderPlaced` event.

These interfaces are **dependency boundaries**; in unit tests they are replaced with Mockito mocks. `PlaceOrderService` is the real SUT.

### 7.1. Success flow

~~~mermaid
sequenceDiagram
    participant C as Caller
    participant S as PlaceOrderService
    participant Price as PricePort
    participant Inv as InventoryPort
    participant Pay as PaymentPort
    participant DB as OrderStore
    participant Ev as OrderEvents

    C->>S: place(request)
    S->>S: validate
    S->>Price: unitPrice(sku)
    Price-->>S: 50.00
    S->>Inv: reserve(sku, 2)
    Inv-->>S: true
    S->>Pay: charge(orderId, 100.00)
    Pay-->>S: PaymentReceipt(PAY-9)
    S->>DB: save(PlacedOrder)
    S->>Ev: publish(OrderPlaced)
    S-->>C: PlacedOrder
~~~

In the sample implementation, price is fetched before reserving. The lesson's tests **deliberately avoid locking price lookup order against other pure calculations**; the core invariant is the relation reserve → charge → save order → request event publish.

### 7.2. Payment declined branch

~~~mermaid
sequenceDiagram
    participant S as PlaceOrderService
    participant Inv as InventoryPort
    participant Pay as PaymentPort
    participant DB as OrderStore
    participant Ev as OrderEvents

    S->>Inv: reserve(sku, qty)
    Inv-->>S: true
    S->>Pay: charge(orderId, total)
    Pay--xS: PaymentDeclinedException
    S->>Inv: release(sku, qty)
    Note over DB,Ev: No save, no publish
~~~

This is a minimal **compensation** mechanism: releasing reserved inventory when the payment gateway declines. In production, release failures, retries, and idempotency need their own policies; this lesson does not assume a single `release` call always succeeds in a real system.

### 7.3. Intentional contract and limitations

In this lesson, `OrderStore.save` is a **synchronous** call modeling acceptance of saving the order. Verifying `save` before `publish` only proves **the service requests save before publish**; it does not prove the database durably committed before consumers receive the event. For data and event atomicity requirements, consider a **transactional outbox** and appropriate integration tests.

## 8. Java 17 Production Code

Create `src/main/java/com/example/orders/PlaceOrderService.java`:

~~~java
package com.example.orders;

import java.math.BigDecimal;
import java.util.Objects;

public final class PlaceOrderService {
    private final PricePort prices;
    private final InventoryPort inventory;
    private final PaymentPort payments;
    private final OrderStore orders;
    private final OrderEvents events;

    public PlaceOrderService(
            PricePort prices,
            InventoryPort inventory,
            PaymentPort payments,
            OrderStore orders,
            OrderEvents events) {
        this.prices = Objects.requireNonNull(prices);
        this.inventory = Objects.requireNonNull(inventory);
        this.payments = Objects.requireNonNull(payments);
        this.orders = Objects.requireNonNull(orders);
        this.events = Objects.requireNonNull(events);
    }

    public PlacedOrder place(PlaceOrderRequest request) {
        if (request == null
                || request.orderId() == null
                || request.orderId().isBlank()
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid order request");
        }

        BigDecimal unitPrice = Objects.requireNonNull(
                prices.unitPrice(request.sku()),
                "Unit price is required");

        if (unitPrice.signum() <= 0) {
            throw new IllegalArgumentException(
                    "Unit price must be positive");
        }

        BigDecimal total = unitPrice.multiply(
                BigDecimal.valueOf(request.quantity()));

        if (!inventory.reserve(
                request.sku(), request.quantity())) {
            throw new OutOfStockException(request.sku());
        }

        PaymentReceipt payment;
        try {
            payment = Objects.requireNonNull(
                    payments.charge(request.orderId(), total),
                    "Payment receipt is required");
        } catch (PaymentDeclinedException ex) {
            inventory.release(
                    request.sku(), request.quantity());
            throw ex;
        }

        PlacedOrder order = new PlacedOrder(
                request.orderId(),
                request.sku(),
                request.quantity(),
                total,
                payment.paymentId());

        orders.save(order);
        events.publish(new OrderPlaced(
                order.orderId(), order.total(), order.paymentId()));

        return order;
    }
}

record PlaceOrderRequest(
        String orderId, String sku, int quantity) {}

record PaymentReceipt(String paymentId) {}

record PlacedOrder(
        String orderId, String sku, int quantity,
        BigDecimal total, String paymentId) {}

record OrderPlaced(
        String orderId, BigDecimal total, String paymentId) {}

interface PricePort {
    BigDecimal unitPrice(String sku);
}

interface InventoryPort {
    boolean reserve(String sku, int quantity);
    void release(String sku, int quantity);
}

interface PaymentPort {
    PaymentReceipt charge(String orderId, BigDecimal amount);
}

interface OrderStore {
    void save(PlacedOrder order);
}

interface OrderEvents {
    void publish(OrderPlaced event);
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String message) {
        super(message);
    }
}
~~~

Points to observe:

- **Validation** at the top: invalid input touches no ports.
- Price is loaded before reserving; invalid unit prices trigger no reservation.
- `inventory.reserve(...)` must succeed before `payments.charge(...)` is called.
- `PaymentDeclinedException` leads to `inventory.release(...)` and propagates out; never reaches saving or publishing.
- After successful payment, the service creates an immutable `PlacedOrder` record and emits an immutable `OrderPlaced` record.
- `OrderStore` and `OrderEvents` are external mocked ports; tests verify requested calls, not real I/O results.

**Important limitation:** the sample code intentionally compensates only when `PaymentPort` throws `PaymentDeclinedException`. Timeouts with unknown payment status, exceptions during order saving, or release failures require dedicated policies such as reconciliation, idempotency, and saga/outbox. Do not treat this minimal try/catch as complete production transaction handling.

## 9. JUnit 5 and Mockito Configuration for Practice

Example `build.gradle` (Groovy DSL) with Java 17:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.15.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

This is a **fixed illustrative set of versions**, not claiming to be the latest. Layout:

~~~text
src/
├── main/java/com/example/orders/
│   └── PlaceOrderService.java
└── test/java/com/example/orders/
    └── PlaceOrderServiceTest.java
~~~

Run from the project root directory:

~~~powershell
# Windows PowerShell
.\gradlew.bat test --tests "com.example.orders.PlaceOrderServiceTest"
~~~

~~~bash
# Linux/macOS
./gradlew test --tests 'com.example.orders.PlaceOrderServiceTest'
~~~

All tests use mocks and do not call real payment, inventory, database, or event broker systems.

## 10. Unit Test Suite: Verifying All Business Relations

Place in `src/test/java/com/example/orders/PlaceOrderServiceTest.java`:

~~~java
package com.example.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class PlaceOrderServiceTest {
    @Mock PricePort prices;
    @Mock InventoryPort inventory;
    @Mock PaymentPort payments;
    @Mock OrderStore orders;
    @Mock OrderEvents events;

    private PlaceOrderService service;

    @BeforeEach
    void setUp() {
        service = new PlaceOrderService(
                prices, inventory, payments, orders, events);
    }

    private PlaceOrderRequest request() {
        return new PlaceOrderRequest("ORD-42", "BOOK-1", 2);
    }

    private BigDecimal total() {
        return new BigDecimal("100.00");
    }

    private PlacedOrder expectedOrder() {
        return new PlacedOrder(
                "ORD-42", "BOOK-1", 2, total(), "PAY-9");
    }

    @Test
    void successfulOrderPreservesBusinessSequence() {
        when(prices.unitPrice("BOOK-1"))
                .thenReturn(new BigDecimal("50.00"));
        when(inventory.reserve("BOOK-1", 2))
                .thenReturn(true);
        when(payments.charge("ORD-42", total()))
                .thenReturn(new PaymentReceipt("PAY-9"));

        PlacedOrder actual = service.place(request());

        PlacedOrder expected = expectedOrder();
        OrderPlaced expectedEvent =
                new OrderPlaced("ORD-42", total(), "PAY-9");

        assertEquals(expected, actual);

        InOrder sequence =
                inOrder(inventory, payments, orders, events);

        sequence.verify(inventory)
                .reserve("BOOK-1", 2);
        sequence.verify(payments)
                .charge("ORD-42", total());
        sequence.verify(orders)
                .save(expected);
        sequence.verify(events)
                .publish(expectedEvent);
    }

    @Test
    void paymentDeclineReleasesReservationAndNeverStoresOrder() {
        when(prices.unitPrice("BOOK-1"))
                .thenReturn(new BigDecimal("50.00"));
        when(inventory.reserve("BOOK-1", 2))
                .thenReturn(true);
        when(payments.charge("ORD-42", total()))
                .thenThrow(new PaymentDeclinedException(
                        "Payment declined"));

        PaymentDeclinedException error = assertThrows(
                PaymentDeclinedException.class,
                () -> service.place(request()));

        assertEquals("Payment declined", error.getMessage());

        InOrder sequence = inOrder(inventory, payments);
        sequence.verify(inventory)
                .reserve("BOOK-1", 2);
        sequence.verify(payments)
                .charge("ORD-42", total());
        sequence.verify(inventory)
                .release("BOOK-1", 2);

        verifyNoInteractions(orders, events);
    }

    @Test
    void outOfStockDoesNotChargeOrCreateOrder() {
        when(prices.unitPrice("BOOK-1"))
                .thenReturn(new BigDecimal("50.00"));
        when(inventory.reserve("BOOK-1", 2))
                .thenReturn(false);

        OutOfStockException error = assertThrows(
                OutOfStockException.class,
                () -> service.place(request()));

        assertEquals("Out of stock: BOOK-1", error.getMessage());

        verify(inventory).reserve("BOOK-1", 2);
        verifyNoInteractions(payments, orders, events);
    }

    @Test
    void invalidRequestStopsBeforeAllDependencies() {
        PlaceOrderRequest invalid =
                new PlaceOrderRequest("ORD-42", " ", 2);

        assertThrows(
                IllegalArgumentException.class,
                () -> service.place(invalid));

        verifyNoInteractions(
                prices, inventory, payments, orders, events);
    }

    @Test
    void orderResultAndEventContentAreAlsoPartOfContract() {
        when(prices.unitPrice("BOOK-1"))
                .thenReturn(new BigDecimal("50.00"));
        when(inventory.reserve("BOOK-1", 2))
                .thenReturn(true);
        when(payments.charge("ORD-42", total()))
                .thenReturn(new PaymentReceipt("PAY-9"));

        PlacedOrder result = service.place(request());

        assertEquals("ORD-42", result.orderId());
        assertEquals(total(), result.total());
        assertEquals("PAY-9", result.paymentId());

        verify(events).publish(
                new OrderPlaced(
                        result.orderId(),
                        result.total(),
                        result.paymentId()));
    }
}
~~~

`MockitoExtension` creates fresh mocks per test lifecycle. `@BeforeEach` only wires the **real SUT** from those mocks; stubbings live in the test that actually uses them, preventing `UnnecessaryStubbingException` on the validation branch.

### 10.1. Success test verifies two contract layers

First, verify the business outcome:

~~~java
assertEquals(expected, actual);
~~~

Next, verify the sequence across **side-effecting ports**:

~~~java
InOrder sequence =
        inOrder(inventory, payments, orders, events);

sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge("ORD-42", total());
sequence.verify(orders).save(expected);
sequence.verify(events).publish(expectedEvent);
~~~

The test **excludes `PricePort` from `InOrder`**, because in this example the focus is on meaningful ordering across reserving, charging, saving, and publishing. When a specific policy requires fetching or locking a price at a fixed point, write **a separate invariant** for that policy.

### 10.2. Payment-declined test checks compensation

The test verifies:

1. `reserve` is called before `charge`.
2. When `charge` throws `PaymentDeclinedException`, `release` occurs afterward.
3. `orders` and `events` **receive zero calls**.

It does not need to know which local variables the SUT creates, which mapper it calls, or the exact `catch` structure. Internal refactoring stays valid as long as those three requirements hold.

### 10.3. Out-of-stock test needs no `InOrder`

If stock cannot be reserved, the only relevant action is checking `reserve`. Afterward, there must be **no** charging, saving, or event publishing.

~~~java
verify(inventory).reserve("BOOK-1", 2);
verifyNoInteractions(payments, orders, events);
~~~

There is no pair of permitted operations whose order needs comparing, so `InOrder` adds no value. **Do not put `InOrder` into every test just because you know the API.**

### 10.4. What does the validation test check?

For invalid requests, the service must throw `IllegalArgumentException` **before** touching any external port. `verifyNoInteractions(...)` protects that rule without constructing an order chain.

This is an example of a **negative invariant**: "zero external effects" matters more than "which effect runs first."

### 10.5. Why skip `InOrder` in the event-payload test?

`orderResultAndEventContentAreAlsoPartOfContract` emphasizes that **accurate payloads** still need verification. It uses `verify(events).publish(expectedEvent)` without `InOrder`, because another test already protects the sequence of external effects. Separating goals keeps failure messages clear and avoids multiple tests locking the same sequence.

## 11. Counterexample: Two Implementations with Identical Output Yet Different Safety

Consider two simplified ways of placing an order:

~~~java
// CORRECT UNDER THE LESSON'S CONTRACT:
if (!inventory.reserve(sku, qty)) {
    throw new OutOfStockException(sku);
}
PaymentReceipt payment = payments.charge(orderId, total);
~~~

And:

~~~java
// WRONG: charges before knowing stock is available.
PaymentReceipt payment = payments.charge(orderId, total);

if (!inventory.reserve(sku, qty)) {
    throw new OutOfStockException(sku);
}
~~~

If a test merely stubs every call to succeed and asserts the final `PlacedOrder` equals expected, **both versions can produce the same output**. Yet the second version risks charging money before confirming stock exists.

`InOrder` catches the business-relation bug:

~~~java
InOrder sequence = inOrder(inventory, payments);
sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge("ORD-42", total());
~~~

If `charge` actually runs before `reserve`, the ordering verification fails.

### 11.1. Workflow bugs differ from formula bugs

Conversely, if the order is right yet the SUT calculates 90.00 instead of 100.00:

~~~java
sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge("ORD-42", total());
~~~

verifying `charge` with a **concrete** amount catches the bug. However, if you only write `any(BigDecimal.class)`, the ordering still passes and the wrong amount goes undetected.

Therefore, verify **both business outcomes and critical arguments**, rather than trusting an interaction sequence alone.

## 12. When Is Call-Count Verification Part of Business Logic?

Some call counts genuinely matter:

- Payment is called **once** for a non-retried request (to prevent double charging).
- Inventory release runs once after a cancelled reservation.
- Do not emit two events for the same order if the contract prohibits duplicates.
- Limit retries to at most `N` times against an unstable dependency.

In those cases:

~~~java
verify(payments, times(1))
        .charge("ORD-42", total());

verify(events, never())
        .publish(any(OrderPlaced.class));
~~~

makes sense. However, do not verify exact call counts on mappers, cache reads, or helpers unless the count directly relates to limits, cost, or required correctness.

### 12.1. Distinguishing "no event sent" from "wrong event not sent"

~~~java
verify(events, never())
        .publish(new OrderPlaced("ORD-X", total(), "PAY-9"));
~~~

only forbids **one event with specific content**. Other events could still be emitted.

On the payment-failure branch, if the contract is "publish no success event at all," it is clearer to write:

~~~java
verifyNoInteractions(events);
~~~

or, when valid failure events exist and only `OrderPlaced` is forbidden, use dedicated methods/event types designed to distinguish them clearly. Avoid forbidding the entire publisher if business logic actually requires a `PaymentRejected` event.

### 12.2. `InOrder` with `times(n)`

`InOrder.verify(mock, times(n))` can be used when a consecutive group of calls or exact count belongs to the contract. Yet it makes the test stricter than minimal verification. Ask whether the test needs an **exact count**, **ordering**, or both.

Do not add `times(1)` to every line just to look strict; `verify(mock).method(...)` already checks for one matching call by default.

## 13. Matchers and `ArgumentCaptor`: Checking Data at the Right Depth

Using imprecise matchers can turn a good ordering test into an overly loose one.

For example:

~~~java
sequence.verify(payments)
        .charge(anyString(), any(BigDecimal.class));
~~~

can pass even if the SUT charges the wrong order ID or wrong amount. If those two parameters belong to the contract, use concrete values:

~~~java
sequence.verify(payments)
        .charge("ORD-42", new BigDecimal("100.00"));
~~~

When a method has multiple arguments and you want a matcher in one position, follow the rule that **all arguments in the same call must be matchers**:

~~~java
sequence.verify(payments)
        .charge(eq("ORD-42"), any(BigDecimal.class));
~~~

Only do this if there is a real reason to permit any amount. In this example, the amount must be exact, so concrete verification is better.

### 13.1. Captor for SUT-constructed data

If `PlacedOrder` is assembled by the SUT from multiple sources and the test wants to inspect each field:

~~~java
ArgumentCaptor<PlacedOrder> captor =
        ArgumentCaptor.forClass(PlacedOrder.class);

verify(orders).save(captor.capture());

PlacedOrder saved = captor.getValue();

assertEquals("ORD-42", saved.orderId());
assertEquals(new BigDecimal("100.00"), saved.total());
assertEquals("PAY-9", saved.paymentId());
~~~

A captor checks **content**, without proving `save` happened before `publish`. When both are needed, combine `InOrder` with a captor:

~~~java
InOrder sequence = inOrder(orders, events);

ArgumentCaptor<PlacedOrder> captor =
        ArgumentCaptor.forClass(PlacedOrder.class);

sequence.verify(orders).save(captor.capture());
sequence.verify(events).publish(any(OrderPlaced.class));

assertEquals(new BigDecimal("100.00"),
        captor.getValue().total());
~~~

In production, if the payload is a **mutable** object modified after the call, `ArgumentCaptor` holds the reference rather than copying state at invocation time. Use immutable DTOs or `doAnswer` to snapshot at call time if data history matters.

## 14. Choosing Interaction Verification vs. State Assertions?

`InOrder` is not the only way to test business rules. A fake repository or state-simulating double can express requirements in a way less coupled to how the SUT invokes methods.

Example fake inventory:

~~~java
final class InMemoryInventory implements InventoryPort {
    private int available;
    private int reserved;

    InMemoryInventory(int available) {
        this.available = available;
    }

    @Override
    public boolean reserve(String sku, int quantity) {
        if (quantity > available) {
            return false;
        }
        available -= quantity;
        reserved += quantity;
        return true;
    }

    @Override
    public void release(String sku, int quantity) {
        reserved -= quantity;
        available += quantity;
    }

    int available() {
        return available;
    }

    int reserved() {
        return reserved;
    }
}
~~~

When payment is declined, asserting:

~~~java
assertEquals(0, fakeInventory.reserved());
assertEquals(10, fakeInventory.available());
~~~

can protect **restored state** more clearly than just verifying `release` was called. However, the fake must be designed per contract. It does not prove a real DB or distributed inventory updated successfully.

| Goal | Usually suitable approach |
| --- | --- |
| Stock must be reserved before payment | `InOrder(inventory, payments)` |
| Payment must not be called when out of stock | `verifyNoInteractions(payments)` |
| Total amount and order status are right | `assertEquals(expected, actual)` |
| Saved/published payload is exact | `verify(...expected)` or `ArgumentCaptor` |
| After failure, inventory returns to initial state | In-memory fake + state assertions |
| Ensure DB transaction commits before event is processed | Integration test, outbox, and transaction mechanisms |
| Know event reached a real broker | Contract/integration test with adapter |
| Data displayed properly after multiple steps | Assert public state/output |

Choose test doubles based on **the question to answer**, not the number of Mockito features you can use.

## 15. "Save Before Publish" Does Not Prove Commit Before Publish

This test:

~~~java
InOrder sequence = inOrder(orders, events);

sequence.verify(orders).save(expectedOrder);
sequence.verify(events).publish(expectedEvent);
~~~

proves the SUT **called `save` before `publish`**. It **does not** prove:

- The transaction had committed when `save(...)` returned.
- The broker acknowledged receiving the event successfully.
- Consumers see only committed records.
- There is no gap leaving an order saved yet unpublished if the publisher fails.

For instance, in Spring/JPA applications, `repository.save(...)` might only attach an entity to the persistence context; transaction commit can happen **after the service method returns**. If the service emits an event before the transaction commits, a consumer could receive the event while the row is not yet visible.

### 15.1. Transactions and outbox are integration contracts

When the requirement is **reliably saving an order and emitting an event**, a production solution may be:

1. In one transaction, write the order and an **outbox event**.
2. Commit the transaction.
3. A separate worker reads the outbox and publishes to the broker.
4. Mark sent or retry with idempotency.

That is a **transaction and delivery** relationship that cannot be fully proved with `InOrder` across two Mockito mocks. Unit tests protect decision logic on what to write; integration tests protect commit/outbox/broker behavior.

### 15.2. Do not force unit tests to carry distributed guarantees

If an SUT test only has five mocks and checks call order, describe accurately that it protects **invocation history**. Do not name a test `eventIsAlwaysDeliveredAfterDatabaseCommit` when no real transaction or broker is tested.

A better name:

~~~java
void requestsEventPublicationAfterOrderSave()
~~~

because the name reflects the evidence the test actually gathers.

## 16. Valid Refactoring: Which Tests Should Stay Green?

Suppose `PlaceOrderService` is refactored:

- Replacing two price helpers with a single pure function.
- Extracting a `buildPlacedOrder(...)` method.
- Adding logging or metrics.
- Optimizing config lookups without changing business output.
- Changing an internal formula while keeping exact results.
- Changing how `OrderPlaced` is constructed while keeping payload and publish timing.

Provided invariants remain intact, business tests should **continue to pass**.

Conversely, the following changes must cause tests to fail:

- `payments.charge` is called before `inventory.reserve` succeeds.
- SUT records the order as paid when `charge` is declined.
- SUT emits `OrderPlaced` before calling save under the lesson's contract.
- SUT forgets `release` after payment failure.
- SUT miscalculates the total or uses the wrong order ID.
- SUT calls the gateway on invalid input.

### 16.1. A "mutation" experiment without special tools

Try swapping two lines in a copy of the sample implementation:

~~~java
// Deliberate bug during practice on a copy of the code:
PaymentReceipt payment = payments.charge(orderId, total);
boolean reserved = inventory.reserve(sku, quantity);
~~~

Run `successfulOrderPreservesBusinessSequence`. It should fail because the invariant is violated.

Then revert. Rename an internal helper or extract a pure calculation method without changing the reserve/charge sequence. Tests should still pass. This is a self-check confirming tests protect the **business contract** rather than clinging to code structure.

## 17. Failure Branches and Compensation State Must Be Specified Clearly

The most critical processing order often shows up **when errors happen**:

| Where does failure occur? | Requirement in lesson model | What the test needs to check |
| --- | --- | --- |
| Validation | Do not call external boundaries | `verifyNoInteractions` on all mocks |
| Price lookup returns invalid data | Do not reserve stock, do not charge | No `reserve`, `charge`, `save`, `publish` |
| Reserve reports out of stock | Do not charge | No `charge`, `save`, `publish` |
| Charge declined | Release held stock; do not save, do not publish | `reserve → charge → release`, zero interactions on store/events |
| Save fails | Needs dedicated refund/stock policy | **Not fully defined in lesson**, do not invent fake assertions |
| Publish fails | Needs retry/outbox mechanism | **Not fully defined in lesson**, do not infer full transaction integrity |
| Release fails | Can lose state or mask original exception | Needs compensation strategy and failure recording |

**Avoid writing tests that enforce unspecified behavior.** For example, if the product has not defined refunding after an `OrderStore.save` failure, do not arbitrarily add a `refund` verification and treat it as a requirement. Turn the question into a business or architectural decision first.

### 17.1. Beware of compensation failures

In the implementation:

~~~java
catch (PaymentDeclinedException ex) {
    inventory.release(sku, quantity);
    throw ex;
}
~~~

if `release` also throws an error, the release exception can replace the original payment exception. That is a limitation to highlight and design production behavior around per rollback/retry policy. Mockito can simulate both failures, yet **tests must follow a defined contract** instead of guessing the right behavior.

## 18. Common Mistakes When Using `InOrder` for Business Testing

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Refactoring helpers breaks tests despite right output | Test verifies internal methods/order | Remove constraints not belonging to the contract |
| Test passes even though payment runs before reserve | Missing required order verification | Add `InOrder(inventory,payments)` |
| Test passes even when publishing on payment error | Only verified permitted call sequence | Add negative verification on store/events |
| Test passes even with wrong amount | Overly broad `any(BigDecimal.class)` | Verify exact value or assert right total |
| Test fails after adding logging/metrics | `verifyNoMoreInteractions` used too broadly | Forbid only meaningful interactions |
| 2 calls occurred yet test expected 1 | Call-count check policy undefined | State deduplication or retry rule clearly |
| `InOrder` passes yet DB didn't commit | Mockito only records invocations | Integration tests for transactions/outbox |
| `InOrder` fails even though all methods ran | Wrong before/after relation or test enforces needless order | Distinguish business bug from over-verification |
| Matcher throws `InvalidUseOfMatchersException` | Mixing matchers and raw values | Use `eq(...)` for fixed arguments |
| Unused stubbing in failure tests | Stubbed catalog/payment in unused branch | Stub only calls the branch actually visits |
| Captor reads same state twice | SUT reused a mutable DTO | Immutable payloads or snapshot at invocation |
| Spy calls real API/DB | Unstubbed method on spy runs real implementation | Mock I/O ports instead of spying real adapters |
| Tests pass alone, suite fails | Mocks/Answers/fakes share state | Fresh fixtures per test |
| Ordering test flaky under async | Verified before work completed | Synchronize on completion, control executor |

### 18.1. Reading failure messages at the right problem layer

If `InOrder` reports:

~~~text
Wanted after previous invocation:
payments.charge("ORD-42", 100.00)
But was invoked before:
inventory.reserve("BOOK-1", 2)
~~~

ask first: "**Are these two operations required to run in this order?**"

- If yes, it is likely a bug in the SUT or test data.
- If no, the test is locking implementation order; fix the test.
- If unclear, clarify the business contract before picking a side.

Never fix a failing ordering test by blindly deleting `InOrder`, nor by forcing code back into an old sequence if that sequence is unnecessary.

## 19. Checklist for Designing an Ordering Test

Before writing code:

1. Write one business sentence containing **"before," "after," "only when," or "must not."**
2. Identify boundaries to observe: inventory, payment, repository, events, or public state.
3. Distinguish **right outcomes**, **mandatory order**, and **forbidden interactions**.
4. Put only related mocks into `InOrder`.
5. Assert outputs/exceptions before or alongside necessary verifications.
6. Choose matchers specific enough to protect IDs, amounts, and critical payloads.
7. Do not use `verifyNoMoreInteractions` as a reflex.
8. Test failure branches, especially compensation and disallowed side effects.
9. Ask whether the test will still pass under valid helper changes or internal optimizations.
10. If real commits/delivery are required, add integration/contract tests instead of piling on mock verifications.

A minimal pattern:

~~~java
// Arrange
when(inventory.reserve("BOOK-1", 2)).thenReturn(true);
when(payments.charge("ORD-42", total))
        .thenReturn(new PaymentReceipt("PAY-9"));

// Act
PlacedOrder actual = service.place(request);

// Assert
assertEquals(expected, actual);

// Verify ONLY business edges.
InOrder order = inOrder(inventory, payments);
order.verify(inventory).reserve("BOOK-1", 2);
order.verify(payments).charge("ORD-42", total);
~~~

In the full SUT from Section 8, this pattern also needs `PricePort` stubbed so the service can reach reserve/charge. The snippet above only illustrates the **shape of a contract test**, not a complete test method to paste directly into Section 10's suite.

## 20. Practice Exercises

### Exercise 1 — Classify ordering

Classify the following pairs as "business order," "implementation detail," or "insufficient information": reserve stock / charge payment, write log / build DTO, save order / publish event, check cache / read catalog, validate / call payment. Explain the consequences of swapping each order.

### Exercise 2 — Write invariants instead of code descriptions

Given the chain `loadPrice → calculate → reserve → charge → save → publish`, write **three minimal before/after relations** that the lesson's sales system must preserve. Do not mention private helper names.

### Exercise 3 — Minimal `InOrder`

Write a test verifying only that `inventory.reserve` happens before `payments.charge`. Explain why `PricePort`, logger, or helpers do not need to be brought into verification if no requirement asks for them.

### Exercise 4 — Ordering mutation

Intentionally move `charge` ahead of `reserve` in a copy of the lesson's SUT. Run the success test and identify which verification catches the bug. Then revert.

### Exercise 5 — Payment declined

Stub `PaymentPort.charge` to throw `PaymentDeclinedException`. Assert the error, verify `reserve → charge → release`, and verify zero interactions with `OrderStore` or `OrderEvents`.

### Exercise 6 — Out of stock must not pay

Stub `reserve` to return false, assert `OutOfStockException`, and prove `PaymentPort` is not called. Explain why `InOrder` is unnecessary in this test.

### Exercise 7 — Overly broad matchers

Change `verify` `charge("ORD-42", 100.00)` to `charge(anyString(), any(BigDecimal.class))`. Then intentionally send a wrong order ID or amount. Analyze which tests might pass falsely and how to fix them.

### Exercise 8 — Captor combined with ordering

Use `ArgumentCaptor<PlacedOrder>` inside `sequence.verify(orders).save(captor.capture())`, then verify `events.publish(...)` happens afterward. Assert the right `orderId`, `total`, and `paymentId`.

### Exercise 9 — Fake checking compensation

Replace `InventoryPort` with `InMemoryInventory` and simulate payment declined. Assert available and reserved inventory return to their initial state. Compare this against merely verifying `release`.

### Exercise 10 — Effect of `verifyNoMoreInteractions`

Add a valid metrics call in the service. If an old test verified all mocks with `verifyNoMoreInteractions`, analyze why it might fail unnecessarily. Rewrite it to forbid only wrong business effects.

### Exercise 11 — Commit is not the same as `save` invocation

Suppose `OrderStore.save` uses JPA inside an open transaction, while `events.publish` sends immediately to a broker. Explain why `InOrder(save,publish)` does not prove the consumer will see the committed row. Propose an integration test or transactional outbox.

### Exercise 12 — Redesigning tests after refactoring

Split `PlaceOrderService` into multiple pure helpers, add a cache, and move the mapper into a separate class while preserving `reserve → charge → save → publish`. Identify which tests should still pass and which verifications should be removed as implementation-coupled.

## 21. End-of-Lesson Checklist

- [ ] Can explain the difference between business order and internal implementation order.
- [ ] Does not write `InOrder` merely to transcribe every call in source code.
- [ ] Knows how to select pairs of operations that must preserve before/after relationships.
- [ ] Knows `InOrder` verifies invocations on mocks, without proving commits or delivery.
- [ ] Knows `InOrder` can verify relative order without constraining every call.
- [ ] Distinguishes `InOrder.verifyNoMoreInteractions` from `Mockito.verifyNoMoreInteractions`.
- [ ] Combines outcome assertions with meaningful interaction verifications.
- [ ] Can write the `reserve → charge → save → publish` test on the success flow.
- [ ] Can write the `reserve → charge → release` test when payment is declined.
- [ ] Uses `verifyNoInteractions` to forbid saving orders and emitting events on errors.
- [ ] Avoids overly broad matchers that lose checks on IDs, amounts, or payloads.
- [ ] Knows when `ArgumentCaptor` helps inspect data constructed by the SUT.
- [ ] Knows when fakes and state assertions are clearer than interaction verification.
- [ ] Does not constrain order of mappers, helpers, logging, or caching unless part of the contract.
- [ ] Knows how to analyze refactors/mutations to check test durability.
- [ ] Does not infer a repository committed from a `save` call on a mock.
- [ ] Recognizes cases requiring an outbox, transaction, or integration tests.
- [ ] Can explain why good tests **catch real business bugs** while still permitting valid implementation changes.

**Remember:** business processing order is a **contract about causality and external effects**, whereas internal implementation order is a design choice that can evolve. Use Mockito `InOrder` to protect constraints like **reserving stock before charging** and **saving the order before requesting event publication**; combine outcome assertions with forbidden-interaction checks. Do not turn tests into line-by-line snapshots of code: durable tests fail when business logic is wrong and stay green under valid refactoring.
