# Mocking Event Publishers and Distinguishing Sending from Actual Delivery

In the **External Dependencies** chapter of module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, we learn how to use **test doubles** and **Mockito** to isolate dependencies in Java unit tests. A common dependency is an **event publisher**: after completing a business step, the SUT constructs an event such as `OrderCreatedEvent` and calls `publisher.publish(event)` to notify other systems.

Mockito clearly checks **what payload the SUT passed to the publisher**, how many times it was called, and whether it was **not called** when business logic failed. However, you must distinguish this evidence from downstream stages: **whether the adapter sent the request to the broker**, **whether the broker accepted/persisted the message**, **whether the consumer received the message**, or **whether the consumer processed it and wrote the final state**. A `verify(publisher).publish(...)` call **proves nothing** beyond the mock boundary.

> **Key takeaway:** Mocking the publisher verifies **the intent and interaction to publish an event at the SUT boundary**. Proving that a message actually reached the broker, was received by a consumer, and produced business outcomes requires tests at the appropriate adapter, broker, and consumer boundaries—none of which can be replaced by a Mockito `verify`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **calling `publish`**, **sending to a broker**, **broker acknowledgement**, **consumer receipt**, and **successful consumer processing**.
2. Mock `EventPublisher` and verify events with `verify`, `ArgumentCaptor`, and business-field assertions.
3. Test branches where no event may be published: invalid input, out of stock, persistence failure.
4. Use `doThrow(...)` with a `void` `publish(...)` method to simulate errors at the publisher boundary and interpret the scope of the result accurately.
5. Understand the risks of duplicate delivery, uncertain timeouts, retries, **idempotency**, and the **transactional outbox**.
6. Choose unit tests, adapter tests, integration/contract tests, and end-to-end tests based on the **evidence needed**, avoiding tests brittle to refactoring.

## 2. Distinguishing Five Levels of "Sent" and "Received"

In everyday conversation, "the event was published" can mean many things. When designing tests, name the exact level you want to verify:

| Level | What Is Actually Proven | Appropriate Testing Example |
| --- | --- | --- |
| **L1 — SUT calls port** | The SUT invoked `EventPublisher.publish(event)` with the right arguments. | Mockito unit test, `verify`, `ArgumentCaptor`. |
| **L2 — Adapter sends request** | The real adapter turns the event into a message and calls the broker/transport client API. | Adapter unit/contract test with a fake/mock client. |
| **L3 — Broker acknowledges** | The broker returns an acknowledgement per system configuration/contract. | Integration test with a real broker; checks send outcome and ack policy. |
| **L4 — Consumer receives** | The handler/subscriber receives the message through the event channel. | Consumer integration test or test with real broker and listener. |
| **L5 — Consumer processes** | The consumer performed the expected side effect or state transition. | Integration/end-to-end test asserting final state, plus retry/idempotency as needed. |

A `Mocked EventPublisher` in a unit test normally observes only **L1**. It opens no connections, writes no records to a topic/queue, confirms no offsets, invokes no real consumer, and guarantees no downstream business completion.

```mermaid
flowchart LR
    S["Real SUT"] -->|L1: publish(event)| P["EventPublisher port"]
    P -->|L2: send message| A["Adapter / client"]
    A -->|L3: acknowledgement| B["Broker"]
    B -->|L4: delivery| C["Consumer"]
    C -->|L5: business action| D["DB / final state"]
    T["Mockito unit test"] -. "verify / capture" .-> P
```

This diagram shows a chain of **responsibilities**; it does not claim every system always has a broker or every step runs synchronously. One adapter may return as soon as it enqueues into an internal buffer; another may wait for a broker acknowledgement. Consumers typically run independently and may receive the message **after** the publisher has returned.

### Does "Publisher Did Not Throw" Mean Delivered?

**No.** Given the interface:

```java
interface EventPublisher {
    void publish(OrderCreatedEvent event);
}
```

returning normally from `publish(...)` only means **this method did not throw a synchronous exception at that moment**. Its meaning depends on the **real adapter's contract**:

- It might merely place the message in an in-memory buffer and return.
- It might wait for a synchronous send API.
- It might send successfully without knowing anything about consumer processing.
- It might return and later report errors via callbacks, futures, or monitoring.

With a **mock**, the absence of an exception proves even less: an unstubbed `void` method on a regular Mockito mock **does nothing** by default. That does not mean "the broker accepted it."

## 3. Choosing the Right Mock Boundary

Suppose placing an order involves validating the request, checking stock, computing the total, creating the order, calling the repository to save, and requesting publication of `OrderCreatedEvent`.

What should stay real in this unit test:

- **`OrderWorkflowService`:** the SUT containing input validation, total calculation, and save/publish ordering.
- **`PlaceOrderCommand`, `StoredOrder`, and `OrderCreatedEvent`:** real data via Java records.
- **`Clock.fixed(...)`:** a real clock with a fixed value, avoiding reliance on system wall-clock time.

What should be replaced with test doubles:

- **`StockPort`:** stubbed to return in-stock or out-of-stock.
- **`OrderIds`:** stubbed to supply fixed order IDs and event IDs.
- **`OrderStore`:** mocked to verify the saved record and simulate storage failures.
- **`EventPublisher`:** mocked to capture the event the SUT asks to publish.

```mermaid
flowchart TB
    Test["JUnit 5 + Mockito"] --> SUT["Real OrderWorkflowService"]
    SUT --> Stock["StockPort mock"]
    SUT --> IDs["OrderIds mock"]
    SUT --> Store["OrderStore mock"]
    SUT --> Publisher["EventPublisher mock"]
    Publisher -. "No real broker/consumer" .-> Broker["Broker and consumer outside unit test"]
    Test -. "ArgumentCaptor + verify" .-> Publisher
```

`Mockito.mock(EventPublisher.class)` is not a consumer. Nor should you `Mockito.spy(...)` a real publisher that performs I/O: a spy can invoke real behavior and cause unit tests to send unintended messages.

## 4. Defining the Business Contract Before Writing Mocks

This lesson uses a minimal yet observable order placement policy:

1. `customerId` and `sku` must not be `null`/blank; `quantity` and `unitPriceVnd` must be positive.
2. The SUT queries `StockPort.available(sku, quantity)`; if out of stock, **do not save and do not publish an event**.
3. Total amount equals `quantity * unitPriceVnd`, using `Math.multiplyExact` to avoid silent `long` overflow.
4. A new order is created with `OrderState.AWAITING_PAYMENT`. The event carries order ID, event ID, business fields, and a deterministic timestamp.
5. The SUT calls `OrderStore.save(order)` before calling `EventPublisher.publish(event)`.
6. If `save` throws a synchronous exception, **do not call the publisher**.
7. If `publish` throws an exception, the `save` call has already happened. Unit tests **do not claim transaction commit or rollback** at the database/broker layer.

The order record and event share `orderId` and `totalVnd` so downstream consumers can correlate them. A separate `eventId` lets consumers implement deduplication per contract. Real systems must define which event ID stays fixed across retries rather than generating a fresh ID for every retry attempt of the same event.

## 5. Java 17 Production Code

The following definitions can live in separate files in the same package. This is **real** business code exercised by the Mockito tests in the next section, not something to mock.

```java
import java.time.Clock;
import java.time.Instant;

enum OrderState {
    AWAITING_PAYMENT
}

record PlaceOrderCommand(
        String customerId,
        String sku,
        int quantity,
        long unitPriceVnd) {}

record StoredOrder(
        String orderId,
        String customerId,
        String sku,
        int quantity,
        long totalVnd,
        OrderState state,
        Instant createdAt) {}

record OrderCreatedEvent(
        String eventId,
        String orderId,
        String customerId,
        String sku,
        int quantity,
        long totalVnd,
        Instant occurredAt,
        int schemaVersion) {}

record OrderAccepted(String orderId, long totalVnd) {}

interface StockPort {
    boolean available(String sku, int quantity);
}

interface OrderIds {
    String nextOrderId();
    String nextEventId();
}

interface OrderStore {
    void save(StoredOrder order);
}

interface EventPublisher {
    void publish(OrderCreatedEvent event);
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}

final class OrderWorkflowService {
    private final StockPort stock;
    private final OrderIds ids;
    private final OrderStore store;
    private final EventPublisher publisher;
    private final Clock clock;

    OrderWorkflowService(
            StockPort stock,
            OrderIds ids,
            OrderStore store,
            EventPublisher publisher,
            Clock clock) {
        this.stock = stock;
        this.ids = ids;
        this.store = store;
        this.publisher = publisher;
        this.clock = clock;
    }

    OrderAccepted place(PlaceOrderCommand command) {
        if (command == null
                || command.customerId() == null
                || command.customerId().isBlank()
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0
                || command.unitPriceVnd() <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        if (!stock.available(command.sku(), command.quantity())) {
            throw new OutOfStockException(command.sku());
        }

        long total = Math.multiplyExact(
                (long) command.quantity(), command.unitPriceVnd());

        String orderId = ids.nextOrderId();
        String eventId = ids.nextEventId();
        Instant now = Instant.now(clock);

        StoredOrder order = new StoredOrder(
                orderId,
                command.customerId(),
                command.sku(),
                command.quantity(),
                total,
                OrderState.AWAITING_PAYMENT,
                now);

        OrderCreatedEvent event = new OrderCreatedEvent(
                eventId,
                orderId,
                command.customerId(),
                command.sku(),
                command.quantity(),
                total,
                now,
                1);

        store.save(order);
        publisher.publish(event);
        return new OrderAccepted(orderId, total);
    }
}
```

### What This Code Has and Does Not Have

**Has:** validation, stock check, total calculation, order/event creation, calling `save` then `publish`, returning the result when both calls complete normally.

**Does not have:** a real database, real broker, transaction boundary, outbox, retries, consumers, exactly-once guarantees, or broker acknowledgements. That omission is **intentional** to show precisely what unit tests can and cannot assert.

`OrderStore.save` returning `void` is a **port designed for this lesson**, not representative of every Spring Data repository. If a real repository returns an entity with a generated ID, use a different contract or move persistence handling into an appropriate adapter.

## 6. Complete Unit Tests: Capturing the Requested Event

Assume the project includes JUnit Jupiter, `mockito-core`, and `mockito-junit-jupiter`. Test class in the same package as the types above:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class OrderWorkflowServiceTest {
    private static final Instant FIXED_NOW =
            Instant.parse("2026-10-15T09:30:00Z");

    @Mock StockPort stock;
    @Mock OrderIds ids;
    @Mock OrderStore store;
    @Mock EventPublisher publisher;
    @Captor ArgumentCaptor<OrderCreatedEvent> eventCaptor;

    private OrderWorkflowService sut;

    @BeforeEach
    void setUp() {
        Clock clock = Clock.fixed(FIXED_NOW, ZoneOffset.UTC);
        sut = new OrderWorkflowService(
                stock, ids, store, publisher, clock);
    }

    @Test
    void publishesEventWithCorrectBusinessFields() {
        // Arrange: stub only the dependencies the SUT will use.
        when(stock.available("SKU-BAG", 2)).thenReturn(true);
        when(ids.nextOrderId()).thenReturn("ORD-101");
        when(ids.nextEventId()).thenReturn("EVT-101");

        // Act: execute the real service, with no real broker.
        OrderAccepted actual = sut.place(new PlaceOrderCommand(
                "C-7", "SKU-BAG", 2, 150_000L));

        // Assert: returned result and order requested to be saved.
        assertEquals(new OrderAccepted("ORD-101", 300_000L), actual);
        verify(store).save(new StoredOrder(
                "ORD-101",
                "C-7",
                "SKU-BAG",
                2,
                300_000L,
                OrderState.AWAITING_PAYMENT,
                FIXED_NOW));

        // Capture the exact argument passed by the SUT to the publisher.
        verify(publisher).publish(eventCaptor.capture());
        OrderCreatedEvent published = eventCaptor.getValue();

        assertEquals("EVT-101", published.eventId());
        assertEquals("ORD-101", published.orderId());
        assertEquals("C-7", published.customerId());
        assertEquals("SKU-BAG", published.sku());
        assertEquals(2, published.quantity());
        assertEquals(300_000L, published.totalVnd());
        assertEquals(FIXED_NOW, published.occurredAt());
        assertEquals(1, published.schemaVersion());
    }

    @Test
    void invalidInputMustNotReachAnyCollaborator() {
        PlaceOrderCommand invalid =
                new PlaceOrderCommand(" ", "SKU-BAG", 2, 150_000L);

        assertThrows(
                IllegalArgumentException.class,
                () -> sut.place(invalid));

        verifyNoInteractions(stock, ids, store, publisher);
    }

    @Test
    void outOfStockMustNotSaveOrPublish() {
        when(stock.available("SKU-BAG", 2)).thenReturn(false);

        assertThrows(OutOfStockException.class,
                () -> sut.place(new PlaceOrderCommand(
                        "C-7", "SKU-BAG", 2, 150_000L)));

        verify(stock).available("SKU-BAG", 2);
        verifyNoInteractions(ids, store, publisher);
    }

    @Test
    void saveFailureMustNotCallPublisher() {
        when(stock.available("SKU-BAG", 2)).thenReturn(true);
        when(ids.nextOrderId()).thenReturn("ORD-103");
        when(ids.nextEventId()).thenReturn("EVT-103");

        // OrderStore.save(...) is void, so use doThrow.
        doThrow(new IllegalStateException("Store unavailable"))
                .when(store).save(any(StoredOrder.class));

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.place(new PlaceOrderCommand(
                        "C-7", "SKU-BAG", 2, 150_000L)));

        assertEquals("Store unavailable", error.getMessage());
        verify(store).save(any(StoredOrder.class));
        verifyNoInteractions(publisher);
    }

    @Test
    void publisherFailureDoesNotProveStoreRolledBack() {
        when(stock.available("SKU-BAG", 2)).thenReturn(true);
        when(ids.nextOrderId()).thenReturn("ORD-104");
        when(ids.nextEventId()).thenReturn("EVT-104");

        doThrow(new IllegalStateException("Publish unavailable"))
                .when(publisher).publish(any(OrderCreatedEvent.class));

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.place(new PlaceOrderCommand(
                        "C-7", "SKU-BAG", 2, 150_000L)));

        assertEquals("Publish unavailable", error.getMessage());

        // Proves the save call happened before the publisher failed.
        verify(store).save(any(StoredOrder.class));
        verify(publisher).publish(any(OrderCreatedEvent.class));
    }

    @Test
    void multipleCallsProduceTwoCapturedEventValues() {
        when(stock.available("SKU-A", 1)).thenReturn(true);
        when(stock.available("SKU-B", 1)).thenReturn(true);
        when(ids.nextOrderId()).thenReturn("ORD-A", "ORD-B");
        when(ids.nextEventId()).thenReturn("EVT-A", "EVT-B");

        sut.place(new PlaceOrderCommand(
                "C-7", "SKU-A", 1, 100_000L));
        sut.place(new PlaceOrderCommand(
                "C-8", "SKU-B", 1, 200_000L));

        verify(publisher, times(2)).publish(eventCaptor.capture());
        List<OrderCreatedEvent> events =
                eventCaptor.getAllValues();

        assertEquals(2, events.size());
        assertEquals("EVT-A", events.get(0).eventId());
        assertEquals("ORD-A", events.get(0).orderId());
        assertEquals(100_000L, events.get(0).totalVnd());
        assertEquals("EVT-B", events.get(1).eventId());
        assertEquals("ORD-B", events.get(1).orderId());
        assertEquals(200_000L, events.get(1).totalVnd());

        // getValue() returns only the last captured argument.
        assertEquals(events.get(1), eventCaptor.getValue());
    }
}
```

### Reading the Happy-Path Test with Arrange–Act–Assert

- **Arrange:** mock stock to return in-stock; ID source to return fixed IDs; `Clock.fixed` keeps the timestamp deterministic. Do not stub `publisher.publish(...)` just to "make it succeed": a `void` method on a regular mock does nothing by default.
- **Act:** the real SUT creates the order, calls `store.save(...)`, then calls `publisher.publish(...)`.
- **Assert:** `verify(store).save(expected)` verifies the save request with exact values. `verify(publisher).publish(eventCaptor.capture())` verifies the matching call and captures the argument. `getValue()` lets you inspect event ID, order ID, total amount, timestamp, and version.
- **Valid conclusion:** the SUT invoked the publisher mock with accurate business data in this scenario.
- **Invalid conclusion:** the real broker received a message, the consumer processed it, or the transaction committed.

In `publisherFailureDoesNotProveStoreRolledBack`, even though the test sees `store.save` was called, **you cannot infer whether data committed or rolled back**. A mock repository has no real transactions. Nor does a `void` method throwing from the publisher prove the broker did not receive the message: real-world errors often leave delivery outcomes uncertain.

## 7. Why Capture the Object Instead of Just Using `any()`?

`verify(publisher).publish(any(OrderCreatedEvent.class))` shows that the mock received a non-`null` event, yet ignores its contents. In event-driven systems, the **payload** is usually the critical contract for consumers:

| Field | Purpose | Bugs Tests Should Catch |
| --- | --- | --- |
| `eventId` | Identifies the event, supports deduplication | Generating unstable IDs or missing ID. |
| `orderId` | Links the event to the aggregate/order | Sending a different order ID than the saved order. |
| `customerId` | Supports business correlation | Attaching the wrong customer. |
| `sku`, `quantity` | Business data needed downstream | Dropped or swapped fields. |
| `totalVnd` | Order monetary value | Sending an uncomputed or wrong total. |
| `occurredAt` | Business occurrence time | Using an uncontrolled clock or inconsistent timestamps. |
| `schemaVersion` | Helps consumers manage contract versions | Forgetting to bump version on compatible schema changes per policy. |

A test need only verify **fields belonging to the contract**. For instance, if `traceId` is metadata attached by an adapter at send time, SUT unit tests should not assume an exact trace ID format unless business rules require it.

### Choosing Among Direct `verify`, `argThat`, and Captor

**Compare the record directly** when all values are known:

```java
verify(publisher).publish(new OrderCreatedEvent(
        "EVT-101", "ORD-101", "C-7",
        "SKU-BAG", 2, 300_000L, FIXED_NOW, 1));
```

Because Java records implement value-based `equals` across components in this example, this approach is concise and strong.

**Use `argThat` for one clear condition:**

```java
import static org.mockito.ArgumentMatchers.argThat;

verify(publisher).publish(argThat(event ->
        event != null
                && event.orderId().equals("ORD-101")
                && event.totalVnd() == 300_000L));
```

This condition intentionally guards only two fields. It will not catch a wrong `customerId` or `schemaVersion`. Avoid hiding large multi-assertion blocks inside a hard-to-read lambda.

**Use `ArgumentCaptor`** when you want field-level assertion messages for diagnosing failures, or when comparing multiple values across the event, saved order, and return result:

```java
ArgumentCaptor<OrderCreatedEvent> events =
        ArgumentCaptor.forClass(OrderCreatedEvent.class);

verify(publisher).publish(events.capture());

OrderCreatedEvent sent = events.getValue();
assertEquals("ORD-101", sent.orderId());
assertEquals(300_000L, sent.totalVnd());
```

This is an excerpt **after the SUT has run**. `@Captor` merely tells Mockito to initialize the captor; it captures no calls until `verify(...capture())` runs.

## 8. Testing That No Event Is Published: Negative Verification in the Right Place

In business logic, **not publishing an event** can matter even more than publishing:

- Invalid order data → do not check stock, do not save, do not publish.
- Out of stock → do not save, do not publish.
- Synchronous store failure → do not publish an order-created event.
- Business failure detected before persistence → must not emit a success event.

Mockito provides:

```java
verifyNoInteractions(publisher);
```

This proves that **within the publisher mock's interaction history, no calls occurred** up to the point of verification. If you only want to forbid one event type while allowing others, use `never()` for the appropriate method or argument:

```java
import static org.mockito.Mockito.never;

// Illustrative example if the mock might legitimately be called elsewhere:
verify(publisher, never()).publish(any(OrderCreatedEvent.class));
```

**Distinguish from the real system:** a Mockito test does not prove "no message will ever appear on the broker." It proves only that the SUT did not call the publisher mock in that specific test path. Real systems may have background outbox workers, other producers, or delayed messages; those lie outside the current mock's scope.

### Do Not Clear/Reset Mocks Before Negative Verification

`Mockito.clearInvocations(publisher)` wipes prior call history; `reset(publisher)` wipes both stubbing and history. Calling either and then `verifyNoInteractions(publisher)` can pass even though **the publisher was called before clearing**. To protect "not published in this scenario," use a fresh mock per test and verify before erasing any trace.

## 9. Verifying Save-Then-Publish Order: Useful but Limited

In the example, a simple contract requires **not publishing before `save` completes normally**. You can check the order of the two calls:

```java
import org.mockito.InOrder;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.inOrder;

// Placed after the SUT finishes a successful scenario.
InOrder sequence = inOrder(store, publisher);

sequence.verify(store).save(any(StoredOrder.class));
sequence.verify(publisher).publish(any(OrderCreatedEvent.class));
```

This snippet belongs in a test that has `store` and `publisher` variables. It verifies only **the call order at the Mockito boundary**, not that the database transaction committed before the message was sent. In many systems, `save(...)` only stages changes in a persistence context; SQL/commit happens later.

**When to use `InOrder`?** When the contract genuinely mandates sequential interaction (e.g., one step must not run before another). If code is refactored to write both the order and an outbox record in a single transaction, publishing moves to a separate worker and old unit tests enforcing `save → publish` may no longer fit. **Tests should evolve with the new contract**, rather than locking in old implementations forever.

For the rule "if synchronous save fails, do not call publisher," `saveFailureMustNotCallPublisher` in Section 6 expresses it more directly.

## 10. How `void` Publishers and Asynchronous Publishers Differ

A `void publish(Event)` interface is simplest, yet **does not express in Java's type system** waiting for broker acknowledgement. If business logic needs to know when sending completes under a specific guarantee, an asynchronous API can be used:

```java
import java.util.concurrent.CompletionStage;

record SendAck(String brokerRecordId) {}

interface AsyncEventPublisher {
    CompletionStage<SendAck> publish(OrderCreatedEvent event);
}

final class AsyncOrderNotifier {
    private final AsyncEventPublisher publisher;

    AsyncOrderNotifier(AsyncEventPublisher publisher) {
        this.publisher = publisher;
    }

    CompletionStage<String> notifyBroker(OrderCreatedEvent event) {
        return publisher.publish(event)
                .thenApply(SendAck::brokerRecordId);
    }
}
```

In this design, **`SendAck` must have a clear definition**: it indicates *which send condition the adapter reports as satisfied*, not automatically "the consumer processed it." If the adapter completes the future as soon as the message enters an internal buffer, that is all it guarantees. If it completes after broker ack, it says more, yet still does not prove downstream processing.

### Unit Test Simulating Acknowledgement Over Time

```java
import java.time.Instant;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class AsyncOrderNotifierTest {
    @Test
    void completesWhenPublisherFutureCompletes() {
        AsyncEventPublisher publisher =
                mock(AsyncEventPublisher.class);
        AsyncOrderNotifier sut = new AsyncOrderNotifier(publisher);

        OrderCreatedEvent event = new OrderCreatedEvent(
                "EVT-201", "ORD-201", "C-7",
                "SKU-BAG", 2, 300_000L,
                Instant.parse("2026-10-15T09:30:00Z"), 1);

        CompletableFuture<SendAck> pending = new CompletableFuture<>();
        when(publisher.publish(event)).thenReturn(pending);

        CompletionStage<String> result = sut.notifyBroker(event);
        assertFalse(result.toCompletableFuture().isDone());

        // The test controls when the future completes; NO real broker.
        pending.complete(new SendAck("BROKER-REC-7"));

        assertEquals("BROKER-REC-7",
                result.toCompletableFuture().join());
        verify(publisher).publish(event);
    }
}
```

The test proves `AsyncOrderNotifier` wires up the response of a **mocked** collaborator into the returned result properly. It **does not prove the broker emits a real ack**. Verifying adapter behavior when the client succeeds/fails or the broker acknowledges requires real adapter/broker tests matching the chosen transport's contract.

### Timeouts and Indeterminate State

A real publisher can send a message successfully yet miss the acknowledgement due to a dropped connection. If the producer observes a timeout and retries, the broker may already hold the first message. Therefore:

- **"Timeout" does not always mean "definitely not sent."**
- **"Broker ack received" does not always mean "consumer processed."**
- **"Consumer received message" does not always mean "side effect committed."**

Never write a unit test with `thenThrow(new TimeoutException(...))` and conclude the system produces no duplicates; that guarantee requires a delivery/idempotency strategy and testing against real system behavior.

## 11. Retries, Duplicate Delivery, and Idempotency: What Mockito Cannot Guarantee Alone

In many messaging systems, retries and redeliveries are an expected reality. Commonly confused terms:

| Term | Meaning | Example Question to Verify |
| --- | --- | --- |
| **At-most-once** | One attempt; may drop messages rather than resending. | Can the business tolerate lost events? |
| **At-least-once** | Resends when uncertain; consumers may see duplicates. | Does the handler process repeated `eventId`s safely? |
| **Idempotency** | Re-processing the same intent/event does not duplicate side effects. | If `EVT-101` arrives twice, does it create two charges? |
| **Exactly-once** | Belongs to a specific guarantee scope of a system/transport. | Does the guarantee cover the broker, stream processing, or external DBs too? |

Never treat "Kafka/RabbitMQ guarantees exactly-once so we don't need idempotency" as a universal rule. Brokers, transaction mechanisms, and consumers each have distinct guarantee scopes; side effects in external databases or services often lie **outside** that scope.

### Why Is `eventId` Worth Checking?

Suppose `OrderCreatedEvent` has `eventId = "EVT-101"`. When retrying **this same event**, the producer should preserve that ID by design rather than generating `EVT-102` on the second attempt, if downstream uses the ID for deduplication. Unit tests can catch buggy ID generation in the SUT, but **do not prove** the consumer implemented deduplication properly.

An idempotent consumer typically:

1. Receives an event with a stable ID.
2. Checks whether the ID was already processed using storage with appropriate consistency.
3. Executes the business action and records the event as processed **within a reliable transaction boundary**, when possible.
4. Acknowledges/commits message receipt per the transport contract.

If checking "already processed?" and performing the business action happen in two non-atomic steps, two workers can still race. This is why concurrency/transaction tests belong in integration testing; Mockito `verify(publisher, times(1))` cannot guarantee downstream never processes twice.

## 12. Transactional Outbox: When DB Save and Broker Send Are Not Atomic

In `OrderWorkflowService`, the SUT calls:

```java
store.save(order);
publisher.publish(event);
```

Two separate steps can create the **dual-write problem**:

- Database saves the order successfully, but publisher/broker fails → the order exists while the event is lost or unsent.
- Publisher sends successfully, but the database commit fails → downstream receives an event for an uncommitted order.
- Publisher times out after the broker already accepted the message → retrying can create duplicates.

**Transactional outbox** is a design pattern: instead of publishing directly during the order-creation transaction, the application writes both **the order and an outbox event record** in the same database transaction; a separate worker later reads the outbox and sends messages. Once the broker acknowledges per contract, the worker marks the entry sent or schedules retries. This reduces the risk of committing an order without an event trace to emit, though it **does not by itself eliminate duplicate delivery**.

```mermaid
flowchart LR
    S["Order service"] --> T["DB transaction"]
    T --> O["Order row"]
    T --> X["Outbox row"]
    X --> W["Outbox worker"]
    W --> B["Broker"]
    B --> C["Consumer"]
    W -. "retry if needed" .-> X
```

### How Do Unit Tests Change with an Outbox?

The SUT contract can shift from "call publisher directly" to "append event to outbox":

```java
interface OutboxStore {
    void append(OrderCreatedEvent event);
}
```

In a unit test of the new order-creation flow, you can capture:

```java
ArgumentCaptor<OrderCreatedEvent> eventCaptor =
        ArgumentCaptor.forClass(OrderCreatedEvent.class);

// After the SUT calls outbox.append(event):
verify(outbox).append(eventCaptor.capture());

assertEquals("ORD-101", eventCaptor.getValue().orderId());
assertEquals("EVT-101", eventCaptor.getValue().eventId());
```

This is an **excerpt for the alternative outbox design**; it does not run directly against `OrderWorkflowService` from Section 5 because that class calls `publisher`. Unit tests only prove the SUT **requested writing to the outbox**. Proving the order and outbox **commit atomically** requires real transaction/DB integration tests. Then test the worker separately for sending/retries, and the consumer separately for idempotency.

**Do not keep `verify(publisher).publish(...)` in order-creation unit tests** after refactoring the contract to an outbox, because publishing then belongs to a different worker.

## 13. Testing Consumers: Calling a Handler in a Unit Test Still Isn't Broker Delivery

To illustrate the subject under test on the receiving side, suppose we have a handler:

```java
interface NotificationPort {
    void enqueueOrderNotice(String customerId, String orderId);
}

final class OrderCreatedHandler {
    private final NotificationPort notifications;

    OrderCreatedHandler(NotificationPort notifications) {
        this.notifications = notifications;
    }

    void onEvent(OrderCreatedEvent event) {
        notifications.enqueueOrderNotice(
                event.customerId(), event.orderId());
    }
}
```

The following unit test tests **handler logic**, not the message path:

```java
import java.time.Instant;

import org.junit.jupiter.api.Test;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class OrderCreatedHandlerTest {
    @Test
    void convertsReceivedEventIntoNotificationRequest() {
        NotificationPort notifications = mock(NotificationPort.class);
        OrderCreatedHandler sut =
                new OrderCreatedHandler(notifications);

        OrderCreatedEvent event = new OrderCreatedEvent(
                "EVT-101", "ORD-101", "C-7",
                "SKU-BAG", 2, 300_000L,
                Instant.parse("2026-10-15T09:30:00Z"), 1);

        // Test invokes the handler directly: NO broker.
        sut.onEvent(event);

        verify(notifications)
                .enqueueOrderNotice("C-7", "ORD-101");
    }
}
```

This test proves: **if** the handler receives a valid event, it calls the notification port with the right data. It **does not prove** the listener subscribed to the right topic, serializers/deserializers are compatible, the broker delivered the message, ack after processing worked, or redelivery works.

To test that **messages actually reach the consumer**, run the listener/adapter and required transport, send the message via the same mechanism as production, and wait for an observable outcome (such as a persisted status row or an enqueued notice), instead of merely calling `onEvent(...)` from the test.

## 14. The Right Testing Ladder for Broker-Backed Systems

| Test Type | Real Components | Can Conclude | Should Not Conclude |
| --- | --- | --- | --- |
| **Producer unit test** | Real SUT + records/events; mocked publisher | Event fields are right; publish/no-publish branches work. | The broker received the message. |
| **Producer adapter test** | Real adapter serialization/mapping; fake or appropriate embedded transport | Topic/key/headers/payload handed to client are right. | Production broker or consumer received it. |
| **Broker integration test** | Adapter and real test broker | Connectivity, serialization, send/ack/read under test broker and config. | Every production environment matches the test setup. |
| **Consumer unit test** | Real handler; mocked/faked downstream ports | Logic for valid events and error branches works. | The listener is triggered by the broker. |
| **Consumer integration test** | Listener, serializer, broker, and appropriate persistence | Event is received with observable outcomes and scenario-based retries. | Every production network/failure scenario is covered. |
| **End-to-end test** | Required workflow components | Order is created, message flows across, and target business state changes. | Absolute correctness for every untested race/failure. |

### Waiting Properly for Asynchronous Events

In integration tests, a consumer may process after an indeterminate delay. Avoid `Thread.sleep(1000)` assuming one second always suffices: on slow CI runners tests become flaky; on fast machines tests waste time.

Wait until **an observable condition** with a bounded timeout—for instance, "the consumer repository has a record for `orderId`"—or use a test-controlled completion latch/listener. Timeout here is a test bound, **not definitive proof the message was lost**; when a test times out, inspect logs, correlation IDs, and broker state to diagnose the cause.

When delivery guarantees must be tested, simulate meaningful conditions: broker unavailable, consumer failing between processing and ack, redelivery with the same `eventId`, or publisher timing out after the broker persisted the record. Those cases belong in integration/contract tests, not reproduced via a mock returning static values.

## 15. Test Doubles: Mock, Stub, Fake, and Spy in an Event Context

Several options fit depending on scope:

| Type / Role | Example | When Appropriate |
| --- | --- | --- |
| **Mock publisher** | `@Mock EventPublisher publisher` + `verify(...)` | Verifying whether the SUT publishes with the right payload. |
| **Stub publisher** | `doThrow(...).when(publisher).publish(...)` | Testing synchronous exception-handling branches. |
| **Fake publisher** | In-memory publisher collecting events into a `List` | Multi-step tests wanting to inspect requested events; no real broker. |
| **Spy publisher** | `spy(realPublisher)` | Usually **avoid** on I/O publishers: risks real sending. |
| **Real adapter + broker** | Real publisher implementation in integration tests | Need to prove real sending, ack, serialization, and delivery. |

### A Fake Recording Events Is Not a Broker

Example of a minimal in-memory fake:

```java
import java.util.ArrayList;
import java.util.List;

final class RecordingEventPublisher implements EventPublisher {
    private final List<OrderCreatedEvent> published =
            new ArrayList<>();

    @Override
    public void publish(OrderCreatedEvent event) {
        published.add(event);
    }

    List<OrderCreatedEvent> publishedEvents() {
        return List.copyOf(published);
    }
}
```

In a synchronous test, you can inject this fake into the SUT and assert the list of events. However, the fake writes only to RAM **inside the test process**; it does not serialize, connect to a broker, or model partitions, offsets, acks, retention, redelivery, authorization, or network failures.

**Caution:** `ArrayList` is not thread-safe. If the SUT publishes from multiple threads, design a thread-safe fake with deterministic synchronization points, or use appropriate test infrastructure. Never infer from this fake that a production broker guarantees ordering.

## 16. Common Mistakes and How to Fix Them

| Test Symptom | Mistake | Adjustment |
| --- | --- | --- |
| `verify(publisher).publish(any())` passes and test reports "consumer received" | Equating port call with delivery | Conclude L1 only; add L3–L5 integration tests. |
| Leaving `void` publisher unstubbed and assuming the broker succeeded | Default `void` mock does nothing | Use mocks to verify interaction; adapter tests for real sending. |
| Test checks only the number of `publish` calls | Payload may be wrong | Compare event record or use `ArgumentCaptor` to inspect fields. |
| Event timestamp assertion drifts with machine clock | SUT calls `Instant.now()` directly | Inject `Clock.fixed(...)`. |
| `doThrow` then concluding the message definitely never reached the broker | Real timeouts/errors can leave uncertain outcomes | Check adapter contract; test retries/idempotency. |
| `verifyNoInteractions(publisher)` after `clearInvocations` | Erased the history that needed checking | Use a fresh mock and verify before clearing. |
| Only verifying publisher without testing failed save branch | Might publish even when save fails | Test store throwing; assert no publish. |
| `verify(publisher, times(1))` then claiming exactly-once | Mockito only counts SUT calls in the test | Design dedup; test consumer/transactions. |
| Mocking consumer inside producer test and verifying consumer | Two objects do not wire themselves through a broker | Test consumer separately or integrate via a real broker. |
| Spying on a real producer adapter | Risks I/O/side effects | Mock interface; run real adapter only in integration tests. |
| Test enforces save/publish order after switching to outbox | Locks down old implementation | Update test to new contract: atomic order + outbox write. |
| Mutable event modified after publish | Captor holds a reference, not a snapshot | Prefer immutable records or snapshot at invocation time. |

### `ArgumentCaptor` Holds a Reference, Not a Snapshot

In this lesson `OrderCreatedEvent` is a record with immutable components, so capturing is safe. However, if a publisher receives a mutable event object and the SUT mutates it **after** calling `publish`, the captor observes the object's final state. `capture()` **does not automatically copy at publish time**.

To inspect data **at the exact moment of the call**, you can use `doAnswer(...)` to snapshot key fields into an immutable record, or make events immutable from the start. Avoid building a complicated `Answer` solely to replace `ArgumentCaptor` when payloads are already immutable.

### Do You Need `verifyNoMoreInteractions`?

Do not use `verifyNoMoreInteractions(publisher)` by default in every test. Check for **no unexpected calls** only when that is a genuine requirement, e.g., an operation is permitted to emit **strictly one event** and no other types. `verify(publisher).publish(expected)` by default checks that there is exactly one call **matching that argument**, which does not by itself rule out other methods or calls on the mock.

If the goal is preventing duplicate events, define clearly **duplicates within what scope**: a single SUT call, a transaction, a resent message, or a consumer-side effect. Each scope requires a different test.

## 17. Checklist When Testing Event Publishers

Before concluding an event-driven test is complete, ask:

1. **Am I proving L1, L2, L3, L4, or L5?** Name tests and reports to match the scope.
2. **Is the real SUT running?** Never mock `OrderWorkflowService.place(...)` and then verify the mock returned the stubbed value.
3. **Is the publisher truly the boundary to isolate?** Mock the interface instead of spying on an I/O adapter.
4. **Did I inspect the payload?** Event ID, aggregate ID, money amounts, domain fields, timestamp/version per contract.
5. **Are expected values independent?** Avoid deriving expectations from the SUT itself or hiding wrong data behind `any()`.
6. **Are non-publishing branches tested?** Validation, out of stock, save failure.
7. **When publishing fails, does the test draw conclusions at the right level?** Knows only exception/mock interaction; does not infer DB rollback or that the broker missed the message.
8. **Is the API synchronous or asynchronous?** If using futures, test completion and failure per contract; do not assume consumer processing.
9. **Is there duplicate message risk?** Stable event IDs, retries, and consumer idempotency must be designed/tested at the right layer.
10. **Is there a dual-write problem?** Consider a transactional outbox and integration tests for order/outbox atomicity.
11. **Is the test overly coupled to implementation?** Verify important interactions; limit counting helpers/orders outside the contract.
12. **Do we need real consumer tests?** Test through the listener/adapter and broker when the requirement is "received/processed."
13. **Are async resources/tasks awaited with bounded waits?** Avoid arbitrary sleeps; check end conditions.
14. **When refactoring to an outbox, did test contracts update accordingly?** Do not keep verifying direct publisher calls if the new service writes only to the outbox.

## 18. Self-Check Exercises

**Exercise 1.** `verify(publisher).publish(new OrderCreatedEvent(...))` passes. What conclusion is accurate?

**Answer:** The SUT called `publish` on the mock with matching arguments in that test run. You cannot conclude that the real broker received it or the consumer processed it.

**Exercise 2.** The publisher is an interface with `void publish(OrderCreatedEvent event)`. Do you need `doNothing()` just to test a successful publish case?

**Answer:** No. A `void` method on a regular mock does nothing by default. Run the SUT, then `verify`/capture the right payload.

**Exercise 3.** You want to know the actual `orderId` and `totalVnd` sent by the SUT instead of just verifying `any()`. What should you use?

**Hint:**

```java
ArgumentCaptor<OrderCreatedEvent> captor =
        ArgumentCaptor.forClass(OrderCreatedEvent.class);

verify(publisher).publish(captor.capture());

assertEquals("ORD-101", captor.getValue().orderId());
assertEquals(300_000L, captor.getValue().totalVnd());
```

**Exercise 4.** The SUT rejects an out-of-stock order before saving. Why is `verifyNoInteractions(publisher)` needed?

**Answer:** Because an order-created success event must not be emitted when no valid order exists. This verifies a **blocked side effect** at the SUT boundary; it does not verify the broker has no messages from other sources.

**Exercise 5.** `store.save(order)` was called; then the mock publisher throws `IllegalStateException`. Can you conclude the DB automatically rolled back?

**Answer:** No. A mock repository has no real transactions. You must inspect transaction/adapter setup and integration tests to know actual commit/rollback behavior.

**Exercise 6.** A real publisher times out after the broker already persisted the message. What can retrying cause?

**Answer:** Duplicate messages or repeated side effects in the consumer. You need stable event IDs, a retry strategy, and idempotent handling per contract, with appropriate tests.

**Exercise 7.** A test calls `handler.onEvent(event)` directly and then verifies a notification port. What does it prove?

**Answer:** It proves handler logic when **invoked directly with that event**. It does not prove the broker delivers messages, the listener subscribes properly, or consumer ack works.

**Exercise 8.** With a transactional outbox, what should the order-creation service's unit tests usually verify instead of `publisher.publish(...)`?

**Answer:** Requesting both order and outbox event writes, checking payload/IDs. Whether order + outbox **commit in the same transaction** requires database integration tests.

**Exercise 9.** Two `publish` calls are captured in one test. Should you use `getValue()` or `getAllValues()` to inspect both?

**Answer:** `getAllValues()` after `verify(publisher, times(2)).publish(captor.capture())`; `getValue()` returns only the last argument.

**Exercise 10.** Should you use `verifyNoMoreInteractions(publisher)` in every case to guarantee exactly-once?

**Answer:** No. It checks unverified mock interactions within the test scope; it does not guarantee exactly-once delivery/processing on the broker/consumer. Use it only when forbidding extra calls is a real contract requirement.

**Exercise 11.** If the adapter returns `CompletionStage<SendAck>`, does a completed future guarantee the consumer finished business processing?

**Answer:** No. Read the adapter's `SendAck` contract: it may correspond only to broker send/persistence. Consumer processing is a separate step.

**Exercise 12.** A business requirement states "emit an OrderCreated event so downstream creates a notification." Which test layers should exist?

**Hint:** Producer unit tests verify the event; adapter/broker integration tests verify send/ack and serialization; consumer unit tests verify handler logic; integration/end-to-end tests observe that the notification is actually created if the requirement demands cross-system proof.

## Remember

**A Mockito mock of `EventPublisher` observes only the call boundary from the SUT.** Use `verify(publisher).publish(expected)` or `ArgumentCaptor` to assert the payload, `verifyNoInteractions` for branches that must not publish, and `doThrow` to test synchronous failures. Never equate **called publish** with **broker received**, **consumer received**, or **downstream business completed**. For delivery, retry, idempotency, and DB/broker atomicity requirements, design clear boundaries (such as an outbox) and add appropriate adapter, integration/contract, or end-to-end tests. Testing at the right level yields more trustworthy evidence and keeps Mockito tests from breaking over details outside the SUT's scope.
