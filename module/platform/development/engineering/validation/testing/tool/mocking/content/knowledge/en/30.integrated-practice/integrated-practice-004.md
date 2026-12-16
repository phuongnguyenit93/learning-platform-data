# Capturing Published Events and Verifying Their Contents

## Learning Objectives

A Mockito unit test can confirm that the SUT called `publisher.publish(...)`. Yet **a publish call existing** does not guarantee **the event contains the right data**. For example, a service could send exactly one event while placing the wrong order ID, total amount, timestamp, event type, or item list inside it. When business logic constructs payloads dynamically, we must **capture the actual arguments sent** and verify their fields against the contract.

In the **Integrated Practice** chapter of the test doubles and Mockito module, this lesson combines stubbing, argument matchers, `verify`, `ArgumentCaptor`, stateful fakes, JUnit 5, and testable design to solve a complete scenario:

- Use `ArgumentCaptor<OrderEvent>` and `@Captor` to capture events passing through a mock publisher.
- Distinguish **`verify(publisher).publish(expected)`** from **capturing to inspect contents** when payloads are created inside the SUT.
- Use `getValue()` for a single event and `getAllValues()` for multiple events, understanding **invocation order**.
- Verify event type, event ID, order ID, customer ID, item list, total amount, and `occurredAt`.
- Use `Clock.fixed(...)` and `Supplier<String>` to control time/IDs, avoiding tests coupled to real clocks or random UUIDs.
- Combine a **stateful fake repository** with **Mockito mocks for the payment gateway and event publisher**.
- Test the happy path, payment replay, duplicate order ID, validation failure, payment failure, and publish failure.
- Build a simple **collecting fake publisher** when the goal is observing an event stream across multiple steps.
- Understand when `InOrder` helps and when checking ordering/interaction details makes tests brittle.
- Distinguish an **event sent to a mock** from an **event that reached a real message broker or consumer**; recognize limits around transactions, outboxes, asynchrony, and concurrency.

Examples use **Java 17+, JUnit Jupiter 5, and Mockito with `MockitoExtension`**. Key types are declared in full within the lesson. This tests logic on the **real SUT** without starting a Spring Context or connecting to a real database or broker.

## 1. Business Requirements to Protect

Consider a small two-step order workflow:

1. **`place(command)`**: creates an order in `PLACED` state and publishes `OrderPlaced`.
2. **`pay(orderId)`**: collects payment via the payment port, transitions the order to `PAID`, and publishes `OrderPaid`.

Rules:

- Order ID, customer ID, and item list must be valid.
- Total amount equals the sum of `quantity × unitPriceCents`, using overflow-detecting arithmetic.
- The same order ID must not create two new orders.
- Successful payment may publish `OrderPaid` **only after the payment port call succeeds**.
- Calling `pay` a second time for an already `PAID` order returns the current state **without charging or publishing again**.
- If payment fails, **no** `OrderPaid` is created.
- If the publisher fails, the unit test must reflect the exception and current state; do not falsely claim the workflow rolled back.

### What an Event Must Contain

| Field | `OrderPlaced` | `OrderPaid` | Meaning |
|---|---|---|---|
| `eventId` | Yes | Yes | Unique identifier per publication |
| `orderId` | Yes | Yes | Key linking the event to the order |
| `customerId` | Yes | No in this example | Subscribers may need the order owner |
| `lines` | Yes | No in this example | Snapshot of ordered items |
| `totalCents` | Yes | Yes | Total amount in cents |
| `occurredAt` | Yes | Yes | Timestamp when the event occurred in the workflow |

This is a **sample contract**. Production events may also require `schemaVersion`, correlation ID, tenant ID, or consumer-specific fields. Publish only genuinely needed data; **never include payment card details, tokens, or secrets in events**.

## 2. Distinguishing Levels of Test Evidence

| Check | Evidence gained | Not yet proven |
|---|---|---|
| `verify(publisher).publish(any())` | One call matched the matcher | Every field of the payload is accurate |
| `verify(publisher).publish(expected)` | Event equals `expected` per `equals` | Broker/consumer received the event |
| `ArgumentCaptor` + assertions | Actual object sent by SUT to publisher, inspected in detail | Event serializes and transmits successfully |
| Collecting fake publisher | List of events sent by SUT to the fake | Real message broker works |
| Contract/integration test | Real adapter/serialization/broker behavior | Does not replace unit tests of business branches |

A quality unit test typically combines **asserting business outputs** and **verifying emitted events**. Verifying only a generic call lets events pass with missing or wrong critical fields.

## 3. Data Models and Domain Events

Use Java `record` types so data carries value-equality semantics:

```java
import java.time.Instant;
import java.util.List;

record OrderLine(
    String sku,
    int quantity,
    long unitPriceCents
) {}

record PlaceOrder(
    String orderId,
    String customerId,
    List<OrderLine> lines
) {}

enum OrderStatus {
    PLACED,
    PAID
}

record Order(
    String orderId,
    String customerId,
    long totalCents,
    OrderStatus status
) {}
```

To carry two event types over a single port, use a Java 17 `sealed interface`:

```java
import java.time.Instant;
import java.util.List;

sealed interface OrderEvent
        permits OrderPlaced, OrderPaid {
    String eventId();
    String orderId();
    Instant occurredAt();
}

record OrderPlaced(
    String eventId,
    String orderId,
    String customerId,
    List<OrderLine> lines,
    long totalCents,
    Instant occurredAt
) implements OrderEvent {
    public OrderPlaced {
        // Immutable snapshot, preventing caller from mutating List after publish.
        lines = List.copyOf(lines);
    }
}

record OrderPaid(
    String eventId,
    String orderId,
    long totalCents,
    Instant occurredAt
) implements OrderEvent {}
```

**Why does `OrderPlaced` copy `lines`?** If the event holds a reference to a caller's mutable `ArrayList`, event contents could change **after `publish` was called**. `List.copyOf` creates an unmodifiable snapshot through that list, which suffices because `OrderLine` is also a record of immutable values.

`PlaceOrder` is an input record containing the list passed by the caller. The SUT validates it before creating the event; this example does not share commands across threads. If an input snapshot is needed right upon request arrival, production code can add defensive copying at the boundary.

## 4. Declaring Dependency Ports

```java
import java.util.Optional;

interface OrderRepository {
    Optional<Order> findById(String orderId);
    void insert(Order order);
    void update(Order order);
}

interface PaymentGateway {
    void capture(String orderId, long totalCents);
}

interface EventPublisher {
    void publish(OrderEvent event);
}
```

`OrderRepository` manages order state, `PaymentGateway` represents the charging side effect, and `EventPublisher` is the **event emission boundary**.

In tests:

- The repository can use an **in-memory fake**, because this exercise tests a multi-step `place → pay → repay` flow and needs persisted state.
- The payment gateway uses a **Mockito mock**, avoiding real charges while observing capture counts.
- The event publisher uses a **Mockito mock** to capture arguments or a **collecting fake** when reading the event list as a stream.

Never mock `OrderWorkflowService`: it holds the exact rules under test.

## 5. Real SUT: Creating Orders and Emitting Two Event Types

```java
import java.time.Clock;
import java.util.List;
import java.util.Objects;
import java.util.function.Supplier;

final class OrderWorkflowService {
    private final OrderRepository orders;
    private final PaymentGateway payments;
    private final EventPublisher publisher;
    private final Clock clock;
    private final Supplier<String> eventIds;

    OrderWorkflowService(
            OrderRepository orders,
            PaymentGateway payments,
            EventPublisher publisher,
            Clock clock,
            Supplier<String> eventIds) {
        this.orders = Objects.requireNonNull(orders);
        this.payments = Objects.requireNonNull(payments);
        this.publisher = Objects.requireNonNull(publisher);
        this.clock = Objects.requireNonNull(clock);
        this.eventIds = Objects.requireNonNull(eventIds);
    }

    Order place(PlaceOrder command) {
        validate(command);

        long totalCents = 0L;
        for (OrderLine line : command.lines()) {
            long lineTotal = Math.multiplyExact(
                line.unitPriceCents(),
                (long) line.quantity()
            );
            totalCents = Math.addExact(
                totalCents, lineTotal
            );
        }

        if (orders.findById(command.orderId()).isPresent()) {
            throw new IllegalStateException("Order already exists");
        }

        Order created = new Order(
            command.orderId(),
            command.customerId(),
            totalCents,
            OrderStatus.PLACED
        );

        orders.insert(created);

        publisher.publish(new OrderPlaced(
            eventIds.get(),
            created.orderId(),
            created.customerId(),
            command.lines(),
            created.totalCents(),
            clock.instant()
        ));

        return created;
    }

    Order pay(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Invalid order ID");
        }

        Order current = orders.findById(orderId)
            .orElseThrow(() ->
                new IllegalArgumentException("Order not found")
            );

        if (current.status() == OrderStatus.PAID) {
            return current; // Safe replay in a sequential flow.
        }

        payments.capture(
            current.orderId(),
            current.totalCents()
        );

        Order paid = new Order(
            current.orderId(),
            current.customerId(),
            current.totalCents(),
            OrderStatus.PAID
        );

        orders.update(paid);

        publisher.publish(new OrderPaid(
            eventIds.get(),
            paid.orderId(),
            paid.totalCents(),
            clock.instant()
        ));

        return paid;
    }

    private void validate(PlaceOrder command) {
        if (command == null
                || command.orderId() == null
                || command.orderId().isBlank()
                || command.customerId() == null
                || command.customerId().isBlank()
                || command.lines() == null
                || command.lines().isEmpty()) {
            throw new IllegalArgumentException("Invalid order");
        }

        for (OrderLine line : command.lines()) {
            if (line == null
                    || line.sku() == null
                    || line.sku().isBlank()
                    || line.quantity() <= 0
                    || line.unitPriceCents() <= 0) {
                throw new IllegalArgumentException(
                    "Invalid order line"
                );
            }
        }
    }
}
```

Design decisions to note:

1. **Validation** and calculations execute on the real SUT.
2. `Math.multiplyExact`/`Math.addExact` prevent silent overflow. On overflow, `ArithmeticException` occurs before repository writes or event creation.
3. `eventIds` and `clock` are **injected**, letting tests control values that become part of the payload.
4. `OrderPlaced` is constructed **after calling `insert`**, and `OrderPaid` after `capture` and `update`.
5. If the publisher throws after the repository mutated state, the sample code **does not automatically roll back**. This limitation should be tested and may require transactions/outbox in production.
6. Duplicate-ID checks and payment replay illustrate a **sequential** flow only. Do not infer atomicity under concurrency.

## 6. Small Fake Repository for Multi-Step Testing

A Mockito mock repository returns `Optional.empty()` on every read unless stubbed statefully. To preserve the real relationship among `insert`, `update`, and `findById`, build a fake:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

final class InMemoryOrderRepository
        implements OrderRepository {
    private final Map<String, Order> state = new HashMap<>();

    @Override
    public Optional<Order> findById(String orderId) {
        return Optional.ofNullable(state.get(orderId));
    }

    @Override
    public void insert(Order order) {
        Objects.requireNonNull(order);
        if (state.putIfAbsent(order.orderId(), order) != null) {
            throw new IllegalStateException("Duplicate order ID");
        }
    }

    @Override
    public void update(Order order) {
        Objects.requireNonNull(order);
        if (!state.containsKey(order.orderId())) {
            throw new IllegalStateException("Missing order");
        }
        state.put(order.orderId(), order);
    }

    int size() {
        return state.size();
    }
}
```

This fake implements **just a few port rules** without simulating SQL, database transactions, version checks, or locking. Backed by `HashMap`, it is not designed for concurrency safety.

### Why Use a Fake Instead of Chained `thenReturn`?

If you write:

```java
when(orders.findById("ORD-7"))
    .thenReturn(
        Optional.empty(),
        Optional.of(placedOrder),
        Optional.of(paidOrder)
    );
```

the test depends strictly on the **exact number of reads**. If the SUT adds an extra read for logging/checks, the canned responses advance prematurely. A fake returns whatever was **actually inserted or updated**, fitting multi-step workflow tests much better.

When a test needs only a single state lookup, a simple mock/stub remains appropriate; you do not have to write fakes for every repository.

## 7. JUnit 5 Fixture: Mocks, Fake, `Clock`, and Deterministic IDs

Create the fixture used in the tests below:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderWorkflowServiceEventsTest {
    @Mock PaymentGateway payments;
    @Mock EventPublisher publisher;

    @Captor ArgumentCaptor<OrderEvent> eventCaptor;

    private InMemoryOrderRepository orders;
    private OrderWorkflowService service;
    private Instant frozen;
    private AtomicInteger eventSequence;

    @BeforeEach
    void setUp() {
        orders = new InMemoryOrderRepository();
        frozen = Instant.parse("2026-01-02T03:04:05Z");
        eventSequence = new AtomicInteger();

        service = new OrderWorkflowService(
            orders,
            payments,
            publisher,
            Clock.fixed(frozen, ZoneOffset.UTC),
            () -> "EVT-" + eventSequence.incrementAndGet()
        );
    }

    private PlaceOrder sampleCommand() {
        return new PlaceOrder(
            "ORD-7",
            "CUS-3",
            List.of(
                new OrderLine("SKU-A", 2, 2_000L),
                new OrderLine("SKU-B", 1, 1_500L)
            )
        );
    }

    // Add the @Test methods from Sections 8–14 to this class.
}
```

**Why does this setup keep tests reliable?**

- `@ExtendWith(MockitoExtension.class)` initializes `@Mock` and `@Captor` before each test.
- A fresh fake repository is created in `@BeforeEach`, preventing state leaks across tests.
- `Clock.fixed(...)` supplies a deterministic `Instant`; no `Thread.sleep` needed.
- `AtomicInteger` serves as a **test-only fake ID source**: `"EVT-1"`, `"EVT-2"`. It does not represent a production ID generation strategy.
- Tests stub only dependencies needing responses. `PaymentGateway.capture` returns `void`; Mockito mocks **perform no real charge** by default, so happy-path tests need no `doNothing(...)`.

## 8. Practice 1: Capturing a Single Event With `@Captor`

Add the following method to `OrderWorkflowServiceEventsTest`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;

// Inside OrderWorkflowServiceEventsTest:
@Test
void publishesFullOrderPlacedPayload() {
    Order created = service.place(sampleCommand());

    assertEquals(
        new Order("ORD-7", "CUS-3", 5_500L, OrderStatus.PLACED),
        created
    );
    assertEquals(1, orders.size());
    verifyNoInteractions(payments);

    // Capture the exact object passed by SUT to EventPublisher.publish.
    verify(publisher).publish(eventCaptor.capture());

    OrderPlaced published = assertInstanceOf(
        OrderPlaced.class,
        eventCaptor.getValue()
    );

    assertEquals("EVT-1", published.eventId());
    assertEquals("ORD-7", published.orderId());
    assertEquals("CUS-3", published.customerId());
    assertEquals(5_500L, published.totalCents());
    assertEquals(frozen, published.occurredAt());
    assertEquals(
        sampleCommand().lines(),
        published.lines()
    );
}
```

This is the **centerpiece of the lesson**:

1. `verify(publisher).publish(eventCaptor.capture())` declares a verification on the **mock publisher**.
2. `capture()` acts as an argument matcher that records **the argument of the matching call**.
3. `getValue()` returns the captured argument; in a single-event scenario, that is the sole event.
4. `assertInstanceOf(OrderPlaced.class, ...)` verifies the subtype and returns it cast to that type.
5. Asserting individual fields catches bad payloads even when `publish` was called.
6. Asserting the returned `Order` and fake state protects business logic beyond event construction.

**Note:** `eventCaptor.capture()` is called inside `verify`, **never inside production code**. The captor only observes calls already received by a Mockito mock.

## 9. When Is Direct `verify(expected)` Clearer Than a Captor?

Because `OrderPlaced` is a `record`, Java supplies value-based `equals` across all fields. With fixed `Clock` and ID generator, you can build the expected event directly:

```java
OrderPlaced expected = new OrderPlaced(
    "EVT-1",
    "ORD-7",
    "CUS-3",
    sampleCommand().lines(),
    5_500L,
    frozen
);

service.place(sampleCommand());

verify(publisher).publish(expected);
```

This snippet is **the body of one test** using Section 7's fixture.

This is usually the shortest approach when:

- The event has meaningful `equals`; `record` fits well.
- All time and ID fields are test-controlled.
- The contract requires **the entire payload** to match, not just selected fields.

**Use a captor when** payloads contain dynamic fields, you need to inspect multiple events, or you need specialized assertions such as cross-field relationships. Do not use a captor just because you learned `ArgumentCaptor` if `verify(expected)` is already clear and complete.

## 10. Practice 2: Capturing Two Events With `getAllValues()`

Now run **place → pay** on the same real SUT and fake repository:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import java.util.List;
import org.junit.jupiter.api.Test;

// Inside OrderWorkflowServiceEventsTest:
@Test
void publishesPlacedThenPaidWithCorrectContent() {
    Order placed = service.place(sampleCommand());
    Order paid = service.pay("ORD-7");

    assertEquals(OrderStatus.PLACED, placed.status());
    assertEquals(OrderStatus.PAID, paid.status());
    assertEquals(
        OrderStatus.PAID,
        orders.findById("ORD-7").orElseThrow().status()
    );

    verify(payments).capture("ORD-7", 5_500L);

    // Both events pass through the same publish(OrderEvent) method.
    verify(publisher, times(2))
        .publish(eventCaptor.capture());

    List<OrderEvent> published =
        eventCaptor.getAllValues();

    assertEquals(
        List.of(
            new OrderPlaced(
                "EVT-1",
                "ORD-7",
                "CUS-3",
                sampleCommand().lines(),
                5_500L,
                frozen
            ),
            new OrderPaid(
                "EVT-2",
                "ORD-7",
                5_500L,
                frozen
            )
        ),
        published
    );
}
```

Here:

- `times(2)` verifies there were **exactly two `publish` calls**, since every call to that method takes `OrderEvent` and the captor matches them.
- `getAllValues()` returns **the list of captured arguments** in the invocation order observed when verifying on that mock.
- Both records use `equals` to check **count, order, type, and contents** simultaneously.
- The fake repository confirms the final state is `PAID`, while the payment mock guards the charge command.
- `eventSequence` advances only when the SUT creates an event; the test catches missing or extra events via the expected list.

**Do not interpret** this order as consumer delivery order over a broker. It is strictly the order in which the SUT called the **mock publisher** in a sequential test.

### `getValue()` vs. `getAllValues()`

| API | Purpose | Caution |
|---|---|---|
| `getValue()` | Retrieves the most recently captured value | With multiple calls, may ignore earlier events |
| `getAllValues()` | Retrieves the list of all captured values | Must verify exact call count and consider ordering |
| `ArgumentCaptor.forClass(...)` | Creates a captor via Java code | Suitable when not using `MockitoExtension` |
| `@Captor` | Declares a captor via annotation | Requires appropriate Mockito initialization/extension |

If testing **two events**, calling only `eventCaptor.getValue()` and asserting it is `OrderPaid` leaves the first `OrderPlaced` payload unverified.

## 11. `ArgumentCaptor.forClass` Without Annotations

An equivalent approach inside a small test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

ArgumentCaptor<OrderEvent> captor =
    ArgumentCaptor.forClass(OrderEvent.class);

service.place(sampleCommand());

verify(publisher).publish(captor.capture());

OrderPlaced event = org.junit.jupiter.api.Assertions
    .assertInstanceOf(OrderPlaced.class, captor.getValue());

assertEquals("ORD-7", event.orderId());
assertEquals(5_500L, event.totalCents());
```

This is a **test-body snippet** using Section 7's fixture; a local variable can replace the `@Captor` field. You do not need to create both for the same assertion.

### Should You Capture While Stubbing?

No. Captors are primarily for **post-Act verification**. To stub responses based on inputs, use matchers or `thenAnswer`; never use `capture()` to simulate return values from a publisher.

A test might use `ArgumentMatcher.argThat(...)` to express a matching predicate:

```java
verify(publisher).publish(
    org.mockito.ArgumentMatchers.argThat(
        event -> event instanceof OrderPlaced placed
            && placed.totalCents() == 5_500L
    )
);
```

Yet such a matcher checks **only one field**. It could miss a wrong `orderId`, `customerId`, or `lines`. When event contents form the core contract, use record equality or a captor with full-field assertions.

## 12. Practice 3: Duplicate Order ID Produces No Extra Event

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;

// Inside OrderWorkflowServiceEventsTest:
@Test
void duplicateOrderIdDoesNotPublishAgain() {
    service.place(sampleCommand());

    IllegalStateException error = assertThrows(
        IllegalStateException.class,
        () -> service.place(sampleCommand())
    );

    assertEquals("Order already exists", error.getMessage());
    assertEquals(1, orders.size());

    verify(publisher, times(1))
        .publish(eventCaptor.capture());
    assertEquals(
        "EVT-1",
        eventCaptor.getValue().eventId()
    );
    verifyNoInteractions(payments);
}
```

This scenario protects two invariants:

1. **State:** the fake contains only one order.
2. **Events:** no second `OrderPlaced` is emitted for the same order ID.

`verify(publisher, times(1)).publish(eventCaptor.capture())` counts all calls to `publish(OrderEvent)` on the mock publisher, rather than matching only one specific payload. When the goal is "at most one event total," this is stronger than writing `verify(publisher).publish(expected)` without checking whether another call happened with different arguments.

**Business note:** `place` in this example chooses to **reject** existing order IDs. Another API might return the existing order idempotently; tests must reflect **actual contracts**, not a one-size-fits-all rule.

## 13. Practice 4: Repeated Payment Never Charges or Publishes Again

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;

// Inside OrderWorkflowServiceEventsTest:
@Test
void paidReplayDoesNotProduceSecondPaidEvent() {
    service.place(sampleCommand());

    Order paidFirst = service.pay("ORD-7");
    Order paidAgain = service.pay("ORD-7");

    assertEquals(paidFirst, paidAgain);
    assertEquals(OrderStatus.PAID, paidAgain.status());

    verify(payments, times(1))
        .capture("ORD-7", 5_500L);

    verify(publisher, times(2))
        .publish(eventCaptor.capture());

    assertEquals(2, eventCaptor.getAllValues().size());
    assertEquals(
        OrderPaid.class,
        eventCaptor.getAllValues().get(1).getClass()
    );
}
```

This test checks **no duplicate event/charge occurs** in a sequential flow. `times(2)` is the **total** publish count (`OrderPlaced` + `OrderPaid`), not two `OrderPaid` events.

If you need to protect the full payload, use the expected-list assertion from Section 10 instead of checking only the class of the second event. A test can be shorter when **each scenario focuses on one requirement**, but must not omit important fields.

## 14. Practice 5: Failed Validation Emits Zero Events

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

import java.util.List;
import org.junit.jupiter.api.Test;

// Inside OrderWorkflowServiceEventsTest:
@Test
void invalidOrderDoesNotTouchExternalPorts() {
    PlaceOrder invalid = new PlaceOrder(
        " ", "CUS-3",
        List.of(new OrderLine("SKU-A", 2, 2_000L))
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> service.place(invalid)
    );

    assertEquals(0, orders.size());
    assertEquals(0, eventSequence.get());
    verifyNoInteractions(payments, publisher);
}
```

Because the repository is a fake rather than a Mockito mock, `verifyNoInteractions(orders)` does not apply. With a fake, assert **its state remains empty**. For the two mocked side-effect ports, `verifyNoInteractions` guards the rule **invalid input must never charge or publish**.

### Overflow Test

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

import java.util.List;
import org.junit.jupiter.api.Test;

// Inside OrderWorkflowServiceEventsTest:
@Test
void arithmeticOverflowCannotPublishAnOrder() {
    PlaceOrder huge = new PlaceOrder(
        "ORD-OVERFLOW",
        "CUS-3",
        List.of(new OrderLine(
            "SKU-A", 2, Long.MAX_VALUE
        ))
    );

    assertThrows(
        ArithmeticException.class,
        () -> service.place(huge)
    );

    assertEquals(0, orders.size());
    verifyNoInteractions(payments, publisher);
}
```

`Math.multiplyExact` catches amounts exceeding `long` range **before** inserting or publishing. This illustrates testing the **absence of an event** when business preconditions fail.

## 15. Practice 6: Payment Failure Produces No `OrderPaid`

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;

// Inside OrderWorkflowServiceEventsTest:
@Test
void paymentFailureDoesNotPublishPaidEvent() {
    service.place(sampleCommand());

    doThrow(new IllegalStateException("payment declined"))
        .when(payments).capture("ORD-7", 5_500L);

    IllegalStateException error = assertThrows(
        IllegalStateException.class,
        () -> service.pay("ORD-7")
    );

    assertEquals("payment declined", error.getMessage());
    assertEquals(
        OrderStatus.PLACED,
        orders.findById("ORD-7").orElseThrow().status()
    );
    verify(payments).capture("ORD-7", 5_500L);

    // Only the prior OrderPlaced was published.
    verify(publisher, times(1))
        .publish(eventCaptor.capture());
    assertInstanceOf(
        OrderPlaced.class,
        eventCaptor.getValue()
    );
}
```

**How to read this:** Mockito stubs an exception on the payment gateway; it never mocks `OrderWorkflowService`. The SUT executes its real error branch and never reaches creating `OrderPaid`.

Some tests merely verify `capture` was called and claim payment succeeded. That is a **wrong inference**: a mock call can throw, or a real gateway can fail. Here, we inspect **order state and event type** after the error, not just interactions.

## 16. Publisher Failure: Calling Publish Does Not Mean the Event Was Delivered

An important lesson about unit-test scope:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.isA;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;

// Inside OrderWorkflowServiceEventsTest:
@Test
void publisherFailureLeavesInsertedStateInThisExample() {
    doThrow(new IllegalStateException("bus unavailable"))
        .when(publisher).publish(isA(OrderPlaced.class));

    assertThrows(
        IllegalStateException.class,
        () -> service.place(sampleCommand())
    );

    // Fake repository already inserted before publish failed.
    assertEquals(1, orders.size());
    verify(publisher).publish(isA(OrderPlaced.class));
    verifyNoInteractions(payments);
}
```

**This test does not prove a production database will commit or roll back.** It strictly reflects the sample SUT running against a non-transactional fake: `insert` mutated in-memory state before `publish` threw.

Similar cases apply to payment:

- Payment may have been captured externally before the repository update failed.
- The repository may transition to `PAID` while event publishing fails.
- Retries lacking an idempotency key at the payment gateway can cause duplicate charges.

For workflows requiring strong consistency, production designs may need a **transactional outbox**, idempotency keys, retry/deduplication, unique constraints, or compensation. Mockito unit tests do not replace integration tests against real transactions and brokers.

## 17. Snapshot Verification: Preventing Payload Mutation After Publish

Because `PlaceOrder` holds a reference to the caller-supplied list, we must make sure `OrderPlaced` stores an immutable snapshot:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

// Inside OrderWorkflowServiceEventsTest:
@Test
void publishedLinesAreNotAffectedByCallerMutation() {
    List<OrderLine> mutable = new ArrayList<>();
    mutable.add(new OrderLine("SKU-A", 2, 2_000L));

    service.place(
        new PlaceOrder("ORD-7", "CUS-3", mutable)
    );

    // Caller mutates the list AFTER the SUT already published.
    mutable.clear();

    verify(publisher).publish(eventCaptor.capture());
    OrderPlaced event = org.junit.jupiter.api.Assertions
        .assertInstanceOf(OrderPlaced.class, eventCaptor.getValue());

    assertEquals(
        List.of(new OrderLine("SKU-A", 2, 2_000L)),
        event.lines()
    );

    // The event's list rejects mutation via standard List APIs.
    assertThrows(
        UnsupportedOperationException.class,
        () -> event.lines().clear()
    );
}
```

This test guards a data invariant: **events cannot be altered by callers after emission**. Note it does not guarantee deeply nested objects are immutable if a field holds a mutable class; here `OrderLine` is a record of primitives/Strings, so it suffices.

Do not capture a payload and mutate it inside a test expecting the SUT to react. Instead, verify the event already holds an immutable snapshot.

## 18. Event Ordering: `getAllValues` and `InOrder`

Distinguish two kinds of ordering:

1. **Order of events on the same mock publisher:** `getAllValues()` lets you compare `[OrderPlaced, OrderPaid]`.
2. **Order across different ports:** `InOrder` helps when the requirement is **never publish payment confirmation before requesting capture**.

Example verifying business-meaningful ordering:

```java
import static org.mockito.ArgumentMatchers.isA;
import static org.mockito.Mockito.inOrder;

import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

// Inside OrderWorkflowServiceEventsTest:
@Test
void paidEventComesAfterPaymentCapture() {
    service.place(sampleCommand());
    service.pay("ORD-7");

    InOrder order = inOrder(publisher, payments);

    order.verify(publisher)
        .publish(isA(OrderPlaced.class));
    order.verify(payments)
        .capture("ORD-7", 5_500L);
    order.verify(publisher)
        .publish(isA(OrderPaid.class));
}
```

This test does not dictate ordering across every fake repository call, count validation helpers, or force a specific internal collection type. It checks **only the ordering critical to what "PAID" means**.

**Caution:** `InOrder` checks invocation order under Mockito and this test's single-threaded execution, not consumer delivery order on a distributed broker. In multi-threaded SUTs, recorded event order can differ from assumed business order; handle synchronization and delivery contracts separately.

## 19. Collecting Fake Publisher: An Alternative to Captors

Sometimes a test wants to inspect the **entire list of events** over a long workflow. Instead of attaching a captor to a Mockito mock, you can write a collecting fake publisher:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

final class CollectingEventPublisher implements EventPublisher {
    private final List<OrderEvent> published =
        new ArrayList<>();

    @Override
    public void publish(OrderEvent event) {
        published.add(Objects.requireNonNull(event));
    }

    List<OrderEvent> events() {
        // Do not expose the mutable internal list reference.
        return List.copyOf(published);
    }

    int count() {
        return published.size();
    }
}
```

This is a **collecting fake**: `publish` appends to an in-memory list. It is not a message broker and does not simulate network acknowledgments.

### Unit Test Using a Collecting Fake

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class OrderWorkflowCollectingPublisherTest {
    @Test
    void collectsCompleteEventStream() {
        InMemoryOrderRepository orders =
            new InMemoryOrderRepository();
        PaymentGateway payments = mock(PaymentGateway.class);
        CollectingEventPublisher events =
            new CollectingEventPublisher();

        Instant frozen = Instant.parse(
            "2026-01-02T03:04:05Z"
        );
        AtomicInteger seq = new AtomicInteger();
        OrderWorkflowService service = new OrderWorkflowService(
            orders,
            payments,
            events,
            Clock.fixed(frozen, ZoneOffset.UTC),
            () -> "EVT-" + seq.incrementAndGet()
        );

        List<OrderLine> lines =
            List.of(new OrderLine("SKU-A", 2, 2_000L));
        service.place(
            new PlaceOrder("ORD-7", "CUS-3", lines)
        );
        service.pay("ORD-7");

        assertEquals(
            List.of(
                new OrderPlaced(
                    "EVT-1", "ORD-7", "CUS-3",
                    lines, 4_000L, frozen
                ),
                new OrderPaid(
                    "EVT-2", "ORD-7", 4_000L, frozen
                )
            ),
            events.events()
        );
        assertEquals(2, events.count());
        verify(payments).capture("ORD-7", 4_000L);
    }
}
```

Advantages of a collecting fake:

- No `verify(...)` or `ArgumentCaptor` needed to read events.
- Fits multi-step tests where **the event list is an observable output**.
- `events()` returns an immutable list, preventing tests from accidentally mutating fake state.

Disadvantages:

- It is an implementation to maintain; it **does not record Mockito invocations**.
- When verifying a single call and single payload, `verify(publisher).publish(expected)` is usually shorter.
- `ArrayList` is not thread-safe; if the SUT publishes from multiple workers, the fake must be redesigned with proper synchronization, or use another test mechanism.

## 20. Choosing Mock + Captor vs. Collecting Fake

| Situation | Consider |
|---|---|
| Single event using a record with proper `equals` | Direct `verify(publisher).publish(expected)` |
| Payload has dynamic fields or needs targeted assertions | `ArgumentCaptor` |
| One `publish` method emits multiple events needing order/content checks | Captor `getAllValues()` or collecting fake |
| Needs cross-port interaction checks and `InOrder` | Mockito mocks + `InOrder` |
| Needs to inspect event stream as post-workflow state | Collecting fake |
| Needs to prove real serializer/broker/consumer | Contract/integration tests, **not just mocks/fakes** |
| Needs only to confirm zero publishes on negative path | `verifyNoInteractions(publisher)` with mock or `events().isEmpty()` with fake |

**Do not turn a collecting fake into a giant fake broker.** A `List<OrderEvent>` suffices to collect events; do not add retry queues, partitions, offsets, acks, dead-letters, or transactions just to write unit tests.

## 21. Common Pitfalls with `ArgumentCaptor`

### 21.1. Capturing Is Not Asserting

```java
verify(publisher).publish(eventCaptor.capture());
```

only verifies the invocation and captures the argument. If the test **never calls `getValue()` and asserts contents**, it does not protect important event fields. Whenever published contents matter, add proper assertions.

### 21.2. Do Not Capture From the Wrong Mock

```java
// WRONG target: orders is a fake, not a Mockito mock.
// verify(orders).insert(...);
```

A captor must attach to a method call on a **Mockito mock/spy**; it does not automatically intercept calls on arbitrary Java objects. For a fake repository, assert state via `findById` and `size`.

### 21.3. A Narrow-Matcher `verify` Can Miss Other Events

```java
verify(publisher).publish(
    org.mockito.ArgumentMatchers.isA(OrderPlaced.class)
);
```

If the SUT also emits `OrderPaid` at the wrong time, verifying a single `OrderPlaced` **can still PASS**. When the contract forbids extra events, verify **total call count/stream** with a `times(n)` captor and value list, or another deliberate verification.

### 21.4. Avoid Reusing a Captor Unclearly Across Phases

```java
verify(publisher).publish(eventCaptor.capture());
// ... then verify again across invocations with the same captor ...
```

A captor accumulates values across multiple `capture()`/verification passes on the same instance. In multi-phase tests, **capture once after Act finishes**, or create a fresh local captor per verification group. Do not assume `getAllValues()` holds only the latest calls if the test captures repeatedly.

### 21.5. Matcher `eq` Does Not Replace Full Payload Verification

With `OrderPlaced`, `verify(...).publish(expected)` uses `equals`. Choosing `argThat` to inspect only `totalCents` lets a wrong `orderId` slip through. When event emission is a contract, match the assertion level to the contract.

## 22. Dynamic Events: Controlling IDs and Time to Prevent Flakiness

A test-unfriendly design calls directly:

```java
new OrderPlaced(
    java.util.UUID.randomUUID().toString(),
    orderId,
    customerId,
    lines,
    totalCents,
    java.time.Instant.now()
);
```

Tests cannot predict `eventId` and `occurredAt`, tempting authors either to skip asserting two critical fields or to assert flaky time windows.

In our sample SUT, we inject:

```java
private final Clock clock;
private final java.util.function.Supplier<String> eventIds;
```

and invoke:

```java
eventIds.get();
clock.instant();
```

In tests:

```java
Clock.fixed(frozen, ZoneOffset.UTC);
() -> "EVT-" + eventSequence.incrementAndGet();
```

**This does not force production to use simple sequential IDs.** In production wiring, pass `Clock.systemUTC()` and `() -> UUID.randomUUID().toString()` or a suitable generator. Tests simply **replace the exact sources of nondeterminism** with predictable ones.

If you cannot modify a legacy SUT, a captor can still verify:

- `eventId` is non-blank and matches expected format.
- `occurredAt` is non-null.
- Remaining business fields are accurate.

Still, **prefer injection** whenever time/ID sources are natural dependencies; before/after time-window checks are more fragile than `Clock.fixed`.

## 23. Async Events: Wait for Completion Before Capturing

Suppose production code executes:

```java
CompletableFuture<Void> task =
    CompletableFuture.runAsync(
        () -> publisher.publish(event),
        workerExecutor
    );
```

If the test immediately runs:

```java
verify(publisher).publish(event);
```

before the task executes, verification can FAIL even though the task would publish moments later.

Safer when `task` genuinely represents **completion of the publish work**:

```java
task.get(3, java.util.concurrent.TimeUnit.SECONDS);
verify(publisher).publish(event);
```

**Watch out:**

- `get(timeout)` waits only for that future stage. If the SUT returns a future that completes **before publishing**, awaiting that future does not prove publishing finished.
- Mockito **instance mocks** can be invoked by workers when the same mock reference was injected; stub before submitting and verify after the task ends.
- `verify(publisher, timeout(500)).publish(...)` waits for **the invocation to appear**, not for the full pipeline to succeed.
- `MockedStatic`/`MockedConstruction` opened on the JUnit thread **do not automatically propagate scope to worker threads**.
- With real async publishers, clarify the contract: "method called," "message enqueued," "broker ack," and "consumer processed" are distinct completion levels.

Never use `Thread.sleep(100)` as the primary synchronization mechanism. Controlling executors/futures or proper synchronization primitives is deterministic.

## 24. What Happens When Publish Throws an Exception?

In the synchronous example, `publisher.publish(...)` returns `void` and may throw an exception. In real systems, however:

- A call may succeed in the application while the broker never acks.
- A publish command may be retried, causing duplicate delivery.
- A network timeout may leave the caller **uncertain** whether the broker received the event.
- Consumers may process an event multiple times, requiring idempotent consumers.

Therefore distinguish:

| Concept | Meaning | Can Mockito unit tests prove it? |
|---|---|---|
| **Invoked** | SUT called `EventPublisher.publish` | Yes, via `verify`/captor |
| **Payload built** | Event object has accurate fields | Yes, via record equality/captor |
| **Persisted to outbox** | Event record saved in transaction | Only against fake/port at unit level; real transaction needs integration |
| **Sent to broker** | Adapter communicated with broker | Needs adapter contract/integration tests |
| **Broker acknowledged** | Broker confirmed receipt | Needs adapter/integration/runtime semantics |
| **Consumed/processed** | Consumer executed business action | Needs consumer or appropriate E2E tests |

Never report "events were published to Kafka" merely because `verify(publisher).publish(...)` PASSED when `publisher` is a Mockito mock.

## 25. Transactional Outbox: Limits of the Synchronous Example

`OrderWorkflowService.place` executes:

```text
orders.insert(created)
         ↓
publisher.publish(OrderPlaced)
```

If the second step fails, the fake already holds the order. When those two steps are a **real database write and real broker publish**, they cannot be treated as an automatic atomic transaction.

A common design is the **transactional outbox**:

```mermaid
flowchart TD
    A["OrderWorkflowService"] --> B["Transaction: save Order + OutboxEvent"]
    B --> C["Commit in the same database"]
    C --> D["Separate outbox publisher"]
    D --> E["Message broker"]
    E --> F["Consumer with dedup/idempotency"]
```

The idea is committing **both the order and the event record** in one database transaction, then letting a worker publish from the outbox. If the publisher fails, the outbox row remains available for retry.

**Yet an outbox does not automatically guarantee end-to-end exactly-once delivery:** the publisher may resend after a timeout, so consumers still need deduplication/idempotency. This lesson focuses on verifying **payload creation and port delivery**, not testing full outbox infrastructure.

If production adopts an outbox, business tests should verify the exact **event payload written to the outbox port** instead of insisting on calling a broker directly; the outbox adapter has its own tests.

## 26. Refactor Resilience: Verify Just Enough

Avoid verifying non-contractual details such as:

```java
// Illustrative over-verification; orders is currently a fake.
verify(orders).findById("ORD-7"); // Invalid on a fake.
verify(orders).insert(created);
verify(orders).update(paid);
verifyNoMoreInteractions(orders, payments, publisher);
```

On a fake repository, these `verify` calls are **not even valid for the tool**. Even if the repository were a Mockito mock, they pin tests to internal read/write counts.

Prioritize instead:

1. **SUT return values:** `Order` has accurate total and status.
2. **State** in the fake: order persisted and transitioned to `PAID`.
3. **Event contents:** exact type, ID, order, amount, lines, timestamp.
4. **Critical side effects:** payment captured once; no event/charge on failure branches.
5. **Ordering only where meaningful:** `OrderPaid` never precedes payment capture.

A refactoring that changes how many times `findById` is called while preserving behavior must not break business unit tests. Conversely, dropping `OrderPaid` or sending the wrong amount must FAIL the tests.

## 27. Mutation Exercise: Do Your Tests Protect the Event Contract?

After writing tests, temporarily apply each mutation to production code and then revert it.

### Mutation A — Replace Event Amount With 0

```diff
- created.totalCents(),
+ 0L,
  clock.instant()
```

`publishesFullOrderPlacedPayload` and `publishesPlacedThenPaidWithCorrectContent` must FAIL because `OrderPlaced.totalCents` is wrong, even though `publish` was still called.

### Mutation B — Skip Publishing `OrderPaid`

```diff
- publisher.publish(new OrderPaid(
-     eventIds.get(), paid.orderId(),
-     paid.totalCents(), clock.instant()
- ));
  return paid;
```

The multi-event test must FAIL: `times(2)` fails and the expected list lacks the event. A test asserting only `paid.status() == PAID` would miss this bug.

### Mutation C — Change Customer ID in the Event

```diff
- created.customerId(),
+ "UNKNOWN",
  command.lines(),
```

If a test only verifies `publish(any())`, this mutation goes undetected. A captor checking `customerId` will FAIL.

### Mutation D — Publish `OrderPaid` Before Payment Capture

```diff
+ publisher.publish(new OrderPaid(
+     eventIds.get(), current.orderId(),
+     current.totalCents(), clock.instant()
+ ));
  payments.capture(current.orderId(), current.totalCents());
```

`paidEventComesAfterPaymentCapture` must FAIL in `InOrder`; the payment-failure test may also catch an `OrderPaid` event emitted despite capture throwing.

### Mutation E — Remove Defensive Copy of Lines

```diff
  public OrderPlaced {
-     lines = List.copyOf(lines);
  }
```

`publishedLinesAreNotAffectedByCallerMutation` must FAIL: the event's list can be `clear()`-ed after the service returns. This is a **payload snapshot** bug.

### Mutation F — Remove Replay Branch for Already-Paid Orders

```diff
- if (current.status() == OrderStatus.PAID) {
-     return current;
- }
```

`paidReplayDoesNotProduceSecondPaidEvent` must FAIL because payment and publishing occur a second time.

**Never leave intentional mutations in source code after the exercise.** The goal is evaluating whether tests catch business/event-contract bugs rather than merely passing through a mock invocation.

## 28. Common Troubleshooting Table When Capturing Events

| Symptom | Possible cause | Fix |
|---|---|---|
| `ArgumentCaptor.getValue()` has no value | Missing `verify(...capture())` or no matching call | Invoke real SUT first, then verify/capture |
| Captor shows only the last event | Used `getValue()` when multiple calls happened | Use `getAllValues()` and assert the full list |
| Captor list contains duplicate events | Re-captured the same call multiple times | Use a fresh local captor or capture once after Act |
| Test PASSES despite wrong customer ID | Only `verify(publish(any()))` | Assert payload via record equality or captor |
| Test FAILS due to millisecond drift | Used real `Instant.now()` | Inject `Clock.fixed` |
| Test FAILS randomly on IDs | Used random UUID then asserted literal | Inject an ID generator or assert sensible invariants |
| Fake repository misses updates | Fake only returned static stubs | Stateful in-memory fake with real `insert/update/find` |
| `verify(orders)` throws `NotAMock` | `orders` is a real Java fake | Assert state; do not call `Mockito.verify(fake)` |
| Repeated payment emits second paid event | SUT lacks replay branch | Test `pay` twice, checking gateway and event stream |
| Event payload mutates after publish | Event kept caller's mutable list | `List.copyOf` and test snapshot |
| `verify(timeout(...))` PASSES yet task failed | Observed call start, didn't wait for completion | Await future per contract and assert outcome |
| Test claims broker received event using mocks | Confused evidence levels | Real contract/integration tests |
| `verifyNoMoreInteractions` fails after valid refactor | Test over-verified helpers | Keep checks on contractual outputs and side effects |
| Publisher fails yet state stayed modified | Sample SUT lacks transaction/outbox | Design proper workflow and integration tests |

## 29. Practice Completion Checklist

1. **SUT is a real object**, never `mock(OrderWorkflowService.class)` returning canned results.
2. **Clear event schema:** each event type carries the exact data consumers need.
3. **Right double per port:** fake repository for state, mock payment/publisher for side effects.
4. **Concrete inputs:** tenant/customer/order/SKU/amount distinguish valid from broken behavior.
5. **No unnecessary default stubs:** stub only when a dependency needs to respond.
6. **Proper `@Captor` or `forClass` lifecycle:** capture from Mockito mocks after Act.
7. **Single event:** `getValue()` and assert type, ID, business fields, timestamp.
8. **Multiple events:** `getAllValues()` + `times(n)` + expected list when order is contractual.
9. **Do not check only event counts:** wrong contents are still bugs.
10. **Do not check only payloads:** duplicate/payment-failure branches must verify **zero extra events**.
11. **Eliminate nondeterminism:** inject `Clock` and event ID generator.
12. **Check collection mutation:** events need snapshots when wrapping mutable inputs.
13. **Do not over-verify** repository internals, formatters, or helpers.
14. **Never use `Thread.sleep` for async synchronization**; wait on futures/completion per contract.
15. **Do not call mocks a real broker:** unit tests do not prove delivery, commit, or consumption.
16. **Add higher test levels** for transactions, outboxes, retries, persistence, and concurrency as needed.

## 30. Self-Check Knowledge Questions

**Q1.** Why is `verify(publisher).publish(any())` insufficient to prove published event contents are accurate?

**A:** Because a broad matcher only confirms a matching call occurred; it does not protect `orderId`, `customerId`, total amount, event type, or timestamp. You need direct equality or a captor with assertions.

**Q2.** When is `verify(publisher).publish(expected)` clearer than `ArgumentCaptor`?

**A:** When the event is a record/value object with proper `equals` and dynamic fields are test-controlled, such as via `Clock.fixed` and a deterministic ID generator.

**Q3.** What does `@Captor` do and what does it require?

**A:** It declares an `ArgumentCaptor` initialized by Mockito. With JUnit Jupiter, `MockitoExtension` or equivalent Mockito initialization must be active; otherwise the field remains uninitialized.

**Q4.** When a publisher receives two events, can `getValue()` inspect both?

**A:** No. It returns only the last captured value; `getAllValues()` returns the complete list to assert count, order, and contents.

**Q5.** Why use a fake repository instead of chaining `thenReturn(empty, placed, paid)`?

**A:** Because a fake reads from actual inserted/updated state, avoiding rigid coupling to how many times the SUT reads the repository.

**Q6.** Why must a payment-failure test check that the publisher received only `OrderPlaced`?

**A:** Because business logic must never announce "paid" when `PaymentGateway.capture` throws. Verifying payment was called does not prove payment succeeded.

**Q7.** Does `getAllValues()` represent the order in which consumers receive events on a broker?

**A:** No. It reflects the Mockito invocation order captured on the mock in that test; brokers and consumers have separate delivery contracts.

**Q8.** Why should `OrderPlaced` use `List.copyOf(lines)`?

**A:** So the event retains an immutable snapshot of the list at creation time, preventing callers from mutating a list after publish and altering the event payload.

**Q9.** If the event publisher throws after `orders.insert`, does the fake still holding data prove a production transaction committed?

**A:** No. It only shows call ordering and state in a non-transactional fake; production requires integration tests for DB/outbox semantics.

**Q10.** When should you use `InOrder` instead of merely inspecting the event list?

**A:** When verifying ordering **across multiple collaborators**, such as payment capture happening before `OrderPaid`. Do not force internal steps when order is not part of the contract.

**Q11.** Does `verify(publisher, times(1)).publish(expected)` catch any extra wrong event sent with a different payload?

**A:** Not necessarily. It counts invocations **matching `expected`**; another publish call with a different payload could still happen. To forbid extra events, check the total `publish` call count with a captor or a matching verification.

**Q12.** What is the ultimate goal of practicing event capture?

**A:** **Keep the workflow real, isolate external ports, and verify both event contents and non-emission cases**, so tests catch business bugs without mirroring internal implementation.

### Takeaways

- **`ArgumentCaptor` inspects the exact data the SUT passes into a mock publisher**, not merely that a call happened.
- For one event, use `getValue()`; for multiple events, use **`getAllValues()` and assert count/contents/ordering** per contract.
- **Record equality** is often shorter than a captor when payloads are deterministic; avoid heavier tools when direct `verify` suffices.
- **Fake repository for state; Mockito mocks for payment and event side effects** let you test multi-step workflows without a real database or broker.
- **Injecting `Clock.fixed` and an ID generator** keeps event payloads stable and prevents flaky tests.
- Test both **events that must exist** (success) and **events that must not exist** (validation, duplicates, payment failure).
- **Publishing to a mock is not broker ack or consumer processing**; transactions, outboxes, deduplication, and asynchrony need testing at the proper level.
- Strong unit tests guard **payloads and observable behavior** without over-constraining how the SUT structures internal helpers.
