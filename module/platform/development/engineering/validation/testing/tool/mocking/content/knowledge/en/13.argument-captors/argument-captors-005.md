# Capturing Outgoing DTOs, Entities, and Messages

## 1. Why capture arguments instead of just verifying a call occurred?

In the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module, the goal of Java unit testing is to use test doubles and Mockito to isolate dependencies while still verifying real business behavior. When the object under test **creates** a DTO, entity, or message internally and hands it off to a repository/API/event bus, the test usually does not already have a reference to that object.

For example:

~~~java
OrderEntity entity = new OrderEntity(...);
repository.save(entity);

OrderPlacedMessage event = new OrderPlacedMessage(...);
eventBus.publish(event);
~~~

Writing only:

~~~java
verify(repository).save(any(OrderEntity.class));
verify(eventBus).publish(any(OrderPlacedMessage.class));
~~~

allows the test to pass even when the entity records the **wrong customer or wrong total**, or the event carries the **wrong order ID**. Both verifications only prove that a call occurred with an object of the right type—not that the data inside is correct.

Mockito's **`ArgumentCaptor<T>`** retrieves the argument passed to the mock during the Act step so JUnit assertions can inspect key properties:

~~~java
ArgumentCaptor<OrderEntity> entityCaptor =
    ArgumentCaptor.forClass(OrderEntity.class);

verify(repository).save(entityCaptor.capture());

OrderEntity savedArgument = entityCaptor.getValue();
assertEquals("C-42", savedArgument.customerId());
assertEquals(5_500L, savedArgument.totalCents());
~~~

**Core point:** a captor captures **the argument reference passed at the mock boundary**. It does not read the database, listen to a real broker, deep-snapshot a mutable object, or prove that external side effects succeeded.

This lesson belongs to the **Argument Captors** chapter and focuses on three kinds of data commonly found in a service:

1. **Entities sent to a repository** — what values are requested to be saved?
2. **DTOs sent to an API/adapter** — what data is the recipient asked to deliver?
3. **Messages/events published outward** — does the event accurately describe what happened?

### After this lesson you will be able to

- Create captors with `ArgumentCaptor.forClass(...)` or `@Captor`.
- Capture an entity from `repository.save(...)`, a DTO from an email gateway, and an event from a publisher.
- Use `capture()` inside `verify(...)`, then read `getValue()` or `getAllValues()`.
- Compare data across boundaries to catch mapping bugs, wrong totals, or mismatched correlation IDs.
- Distinguish **the argument passed into `save`** from **the value returned by the repository** after saving.
- Recognize the mutable-object trap: a captor holds a reference, **not a historical snapshot**.
- Choose among captor, `eq(expected)`, and `argThat(...)` so tests are strong without locking onto implementation details.

> **Illustrative environment:** Java 17+, JUnit Jupiter, and Mockito. All examples run real service logic with mocks at the boundaries. They do not require a Spring `ApplicationContext`, database, or real message broker.

## 2. Distinguishing what to observe at each boundary

The data may all be Java objects, but each boundary carries a different responsibility:

| Boundary | Argument kind | Contract worth checking | Do not infer |
| --- | --- | --- | --- |
| `OrderRepository.save(entity)` | Entity/domain persistence model | Right customer, order, line items, total, and status at save time | Database committed, or a generated ID was assigned by DB |
| `ReceiptGateway.send(dto)` | DTO for receipt-sending adapter | Right recipient, order ID, amount | Email was actually sent/received |
| `OutboundEventBus.publish(message)` | Integration message | Right event ID, order ID, customer, total, and required payload | Message entered broker or consumer processed it |
| `OrderIdSource.nextOrderId()` | Takes no arguments | Provides deterministic test IDs | Can use a captor to capture return value; a captor only captures **arguments** |

For an order-processing test, `verify(repository).save(any(...))` is too broad if the goal is proving **the entity was built correctly**. Yet `verify(repository).save(expectedEntity)` can be inconvenient if the entity is mutable or does not define value-based `equals`. A captor is a readable choice when inspecting **several individual properties**.

Checks should come from the contract. For instance, **total amount and order ID** usually need to be exact; metadata unrelated to the test requirement may not need checking. A captor does not force you to assert every field in a class.

## 3. Running example: placing an order, saving an entity, publishing an event, and sending an email

Consider a small order-placement feature. Upon receiving a request, the service must:

1. Validate customer, email, and line items.
2. Compute the total from quantity and unit price; perform no I/O if input is invalid.
3. Generate an order ID, create an `OrderEntity`, and pass it to `OrderRepository.save(...)`.
4. Based on the entity returned by the repository, build an `OrderPlacedMessage` and send it to the event bus.
5. Build a `ReceiptEmail` and pass it to the email gateway.
6. Return an `OrderSummary` to the caller.

The test goal is to verify **three payloads at three boundaries**. There is no real repository or email server.

### 3.1. Data types

Place the following types in package `example.orders`. Small `record`s model value-based immutable data; `OrderEntity` is a class representing a persistence-boundary entity to illustrate needing to check multiple getters.

~~~java
package example.orders;

import java.util.List;

record OrderLine(String sku, int quantity, long unitPriceCents) {}

record PlaceOrderRequest(
    String customerId,
    String email,
    List<OrderLine> lines
) {}

enum OrderStatus {
    PLACED
}

final class OrderEntity {
    private final String id;
    private final String customerId;
    private final List<OrderLine> lines;
    private final long totalCents;
    private final OrderStatus status;

    OrderEntity(
        String id,
        String customerId,
        List<OrderLine> lines,
        long totalCents,
        OrderStatus status
    ) {
        this.id = id;
        this.customerId = customerId;
        this.lines = List.copyOf(lines);
        this.totalCents = totalCents;
        this.status = status;
    }

    String id() { return id; }
    String customerId() { return customerId; }
    List<OrderLine> lines() { return lines; }
    long totalCents() { return totalCents; }
    OrderStatus status() { return status; }
}

record ReceiptEmail(
    String recipient,
    String orderId,
    long amountCents
) {}

record OrderPlacedMessage(
    String eventId,
    String orderId,
    String customerId,
    long totalCents,
    List<OrderLine> lines
) {
    OrderPlacedMessage {
        lines = List.copyOf(lines);
    }
}

record OrderSummary(String orderId, long totalCents) {}
~~~

Here, `OrderEntity` is a minimal persistence model, **not a full JPA entity**: a real JPA entity may need a no-arg constructor, mappings, managed/detached states, database-generated IDs, and its own lifecycle. This lesson focuses on **arguments sent to the repository**, not testing JPA.

### 3.2. Dependency ports

~~~java
package example.orders;

interface OrderIdSource {
    String nextOrderId();
    String nextEventId();
}

interface OrderRepository {
    OrderEntity save(OrderEntity entity);
}

interface ReceiptGateway {
    void send(ReceiptEmail email);
}

interface OutboundEventBus {
    void publish(OrderPlacedMessage message);
}
~~~

The `save(...)` call returns an `OrderEntity` representing the state the repository provides after saving. In tests, we will stub this return value. With a real repository, the returned value may be a different object from the one passed in (for example, when an adapter merges or copies the entity).

### 3.3. Real service under test

~~~java
package example.orders;

final class PlaceOrderService {
    private final OrderIdSource ids;
    private final OrderRepository repository;
    private final OutboundEventBus events;
    private final ReceiptGateway receipts;

    PlaceOrderService(
        OrderIdSource ids,
        OrderRepository repository,
        OutboundEventBus events,
        ReceiptGateway receipts
    ) {
        this.ids = ids;
        this.repository = repository;
        this.events = events;
        this.receipts = receipts;
    }

    OrderSummary place(PlaceOrderRequest request) {
        if (request == null
                || request.customerId() == null
                || request.customerId().isBlank()
                || request.email() == null
                || request.email().isBlank()
                || request.lines() == null
                || request.lines().isEmpty()) {
            throw new IllegalArgumentException("Invalid order");
        }

        long total = 0L;
        for (OrderLine line : request.lines()) {
            if (line == null
                    || line.sku() == null
                    || line.sku().isBlank()
                    || line.quantity() <= 0
                    || line.unitPriceCents() < 0) {
                throw new IllegalArgumentException("Invalid line");
            }

            long lineTotal = Math.multiplyExact(
                line.unitPriceCents(), line.quantity()
            );
            total = Math.addExact(total, lineTotal);
        }

        if (total <= 0) {
            throw new IllegalArgumentException("Invalid total");
        }

        OrderEntity candidate = new OrderEntity(
            ids.nextOrderId(),
            request.customerId(),
            request.lines(),
            total,
            OrderStatus.PLACED
        );

        OrderEntity stored = repository.save(candidate);

        OrderPlacedMessage message = new OrderPlacedMessage(
            ids.nextEventId(),
            stored.id(),
            stored.customerId(),
            stored.totalCents(),
            stored.lines()
        );
        events.publish(message);

        receipts.send(new ReceiptEmail(
            request.email(),
            stored.id(),
            stored.totalCents()
        ));

        return new OrderSummary(
            stored.id(), stored.totalCents()
        );
    }
}
~~~

**Meaning of the boundaries:**

- `OrderEntity candidate` is **created inside the service**: the test cannot reference this object directly before Act, but can capture the argument passed to `save`.
- `OrderPlacedMessage` and `ReceiptEmail` are also built inside the service, so captors allow inspecting what was handed to both adapters.
- `stored` is the result from the repository. Using it to create the message and email shows how post-save values can affect downstream output data.

**Intentional limitations:** this illustrative code omits transactions, an outbox, email-failure handling, authorization, and idempotency guarantees. Those requirements need separate design and tests. `Math.addExact`/`multiplyExact` catch arithmetic overflow, but do not replace real monetary business rules in production systems.

### 3.4. Observation diagram

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant S as Real PlaceOrderService
    participant R as OrderRepository mock
    participant E as OutboundEventBus mock
    participant M as ReceiptGateway mock
    T->>S: place(request)
    S->>S: Create OrderEntity
    S->>R: save(entity)
    Note over R: Captor checks input entity
    R-->>S: stored entity
    S->>E: publish(OrderPlacedMessage)
    Note over E: Captor checks message
    S->>M: send(ReceiptEmail)
    Note over M: Captor checks DTO
    S-->>T: OrderSummary
    T->>T: Assertions on 3 payloads and result
~~~

## 4. Complete test: capturing entity, DTO, and event together

Place the test class in `src/test/java/example/orders/PlaceOrderServiceTest.java`. Use `MockitoExtension` to initialize mocks while keeping the service a real object.

~~~java
package example.orders;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class PlaceOrderServiceTest {
    @Mock OrderIdSource ids;
    @Mock OrderRepository repository;
    @Mock OutboundEventBus events;
    @Mock ReceiptGateway receipts;

    private PlaceOrderService service;

    @BeforeEach
    void setUp() {
        service = new PlaceOrderService(
            ids, repository, events, receipts
        );
    }

    @Test
    void capturesEntityEmailDtoAndOutboundMessage() {
        List<OrderLine> lines = List.of(
            new OrderLine("BOOK-1", 2, 1_500L),
            new OrderLine("PEN-1", 1, 2_500L)
        );
        PlaceOrderRequest request = new PlaceOrderRequest(
            "C-42", "buyer@example.test", lines
        );

        // Arrange: test controls IDs and repository response.
        when(ids.nextOrderId()).thenReturn("ORD-204");
        when(ids.nextEventId()).thenReturn("EVT-204");
        when(repository.save(any(OrderEntity.class)))
            .thenAnswer(invocation ->
                invocation.getArgument(0, OrderEntity.class)
            );

        // Act: execute the real service logic once.
        OrderSummary actual = service.place(request);

        // Assert 1: result returned to caller.
        assertEquals(new OrderSummary("ORD-204", 5_500L), actual);

        // Assert 2: capture data sent to the three boundaries.
        ArgumentCaptor<OrderEntity> entityCaptor =
            ArgumentCaptor.forClass(OrderEntity.class);
        ArgumentCaptor<OrderPlacedMessage> eventCaptor =
            ArgumentCaptor.forClass(OrderPlacedMessage.class);
        ArgumentCaptor<ReceiptEmail> emailCaptor =
            ArgumentCaptor.forClass(ReceiptEmail.class);

        verify(repository).save(entityCaptor.capture());
        verify(events).publish(eventCaptor.capture());
        verify(receipts).send(emailCaptor.capture());

        OrderEntity saved = entityCaptor.getValue();
        OrderPlacedMessage published = eventCaptor.getValue();
        ReceiptEmail emailed = emailCaptor.getValue();

        // Assert 3: entity requested to be saved.
        assertAll(
            () -> assertEquals("ORD-204", saved.id()),
            () -> assertEquals("C-42", saved.customerId()),
            () -> assertEquals(5_500L, saved.totalCents()),
            () -> assertEquals(OrderStatus.PLACED, saved.status()),
            () -> assertEquals(lines, saved.lines())
        );

        // Assert 4: outbound event.
        assertAll(
            () -> assertEquals("EVT-204", published.eventId()),
            () -> assertEquals("ORD-204", published.orderId()),
            () -> assertEquals("C-42", published.customerId()),
            () -> assertEquals(5_500L, published.totalCents()),
            () -> assertEquals(lines, published.lines())
        );

        // Assert 5: receipt DTO.
        assertAll(
            () -> assertEquals(
                "buyer@example.test", emailed.recipient()
            ),
            () -> assertEquals("ORD-204", emailed.orderId()),
            () -> assertEquals(5_500L, emailed.amountCents())
        );

        // Assert 6: the same transaction must share the same ID and amount.
        assertEquals(saved.id(), published.orderId());
        assertEquals(saved.id(), emailed.orderId());
        assertEquals(saved.totalCents(), published.totalCents());
        assertEquals(saved.totalCents(), emailed.amountCents());
    }
}
~~~

The dataset computes:

- Books: `2 × 1,500 = 3,000` cents.
- Pens: `1 × 2,500 = 2,500` cents.
- Total: **5,500 cents**.

The test catches bugs if the service miscalculates, saves the wrong entity, publishes an event with wrong contents, or sends a receipt email with a mismatched amount.

### Why don't we need to stub `publish` or `send`?

Both `OutboundEventBus.publish(...)` and `ReceiptGateway.send(...)` are `void` methods on default Mockito mocks. Without custom stubbing, they produce no real side effects yet **still record invocations**, so `verify(...capture())` works.

### Why is `thenAnswer` needed for `save`?

`OrderRepository.save(...)` is a method **with a return value**. Without stubbing, Mockito normally returns `null` for `OrderEntity`; the code would fail at `stored.id()`. Since this test is not testing how a persistence adapter constructs a new entity, we use a simple answer that **returns the received argument**:

~~~java
when(repository.save(any(OrderEntity.class)))
    .thenAnswer(inv -> inv.getArgument(0, OrderEntity.class));
~~~

This stubbing merely simulates a repository response sufficient for the flow. **Verification with a captor** after Act is what inspects the entity data.

**Do not recreate complex persistence workflows inside `thenAnswer`** if the test only targets service mapping.

## 5. Reading each captor separately: three different business questions

### 5.1. Entity sent to repository: what did the service intend to save?

~~~java
ArgumentCaptor<OrderEntity> entityCaptor =
    ArgumentCaptor.forClass(OrderEntity.class);

verify(repository).save(entityCaptor.capture());

OrderEntity candidate = entityCaptor.getValue();
assertEquals("C-42", candidate.customerId());
assertEquals(OrderStatus.PLACED, candidate.status());
assertEquals(5_500L, candidate.totalCents());
~~~

The captor proves **the service passed an object with the fields above to the mock repository**. It does not prove:

- A real database wrote the record.
- A transaction committed.
- The entity received a real generated ID.
- JPA cascades/constraints/triggers behaved as expected.

For a service unit test, that is the appropriate level of observation; real persistence guarantees belong in integration tests.

### 5.2. DTO sent to adapter: what is the recipient asked to receive?

~~~java
ArgumentCaptor<ReceiptEmail> emailCaptor =
    ArgumentCaptor.forClass(ReceiptEmail.class);

verify(receipts).send(emailCaptor.capture());

ReceiptEmail dto = emailCaptor.getValue();
assertEquals("buyer@example.test", dto.recipient());
assertEquals("ORD-204", dto.orderId());
assertEquals(5_500L, dto.amountCents());
~~~

Here `ReceiptEmail` is a DTO. The test does not need to verify that an email server received a message; it only checks **the data the service asked the adapter to send**.

If an email template is rendered inside the adapter, write a dedicated unit test for the template/adapter. Avoid checking email HTML inside `PlaceOrderService` tests unless rendering is that class's responsibility.

### 5.3. Message sent to event bus: what does the event say?

~~~java
ArgumentCaptor<OrderPlacedMessage> eventCaptor =
    ArgumentCaptor.forClass(OrderPlacedMessage.class);

verify(events).publish(eventCaptor.capture());

OrderPlacedMessage message = eventCaptor.getValue();
assertEquals("EVT-204", message.eventId());
assertEquals("ORD-204", message.orderId());
assertEquals("C-42", message.customerId());
assertEquals(5_500L, message.totalCents());
~~~

The captor inspects the event payload constructed by the service. If the consumer contract requires a version, event type, timestamp, or idempotency key, those may be important fields to check individually.

**Do not equate a `publish` invocation with broker delivery.** A broker could fail after receiving the call, or a consumer might not have processed it yet. Mock-based unit tests only protect the content and emission decision of the class under test.

## 6. Distinguishing the entity passed into `save` from the entity returned by `save`

A common conceptual mistake: reading `entityCaptor.getValue()` and calling it "the successfully saved entity." It is actually **the argument passed into `repository.save`**.

Consider three concepts:

| Value | Source | Can the `save` captor retrieve it? |
| --- | --- | --- |
| `candidate` | Built by the service before calling the repository | **Yes**, because it is the argument |
| `stored` | Returned by `repository.save(candidate)` | **Not directly** via the argument captor; this is a return value |
| Actual database record | Persistence engine | **No**, requires integration testing |

Suppose the repository has a contract to **return a different entity** containing a normalized or newly generated ID. We can configure the test response to check whether the service uses post-save data:

~~~java
when(repository.save(any(OrderEntity.class)))
    .thenAnswer(invocation -> {
        OrderEntity requested =
            invocation.getArgument(0, OrderEntity.class);

        return new OrderEntity(
            "DB-204", // ID simulated by the test as returned by repository
            requested.customerId(),
            requested.lines(),
            requested.totalCents(),
            requested.status()
        );
    });
~~~

If this is used **instead of** the stubbing in section 4, then:

- `entityCaptor.getValue().id()` is still `"ORD-204"` — the ID the service passed into `save`.
- `OrderSummary.orderId()` will be `"DB-204"` because the service uses `stored.id()`.
- `ReceiptEmail.orderId()` and `OrderPlacedMessage.orderId()` should also be `"DB-204"` per the example code.

When replacing the stubbing, you must also **update the expected assertions** for the output/event/email accordingly; do not keep the expectations from the main test in section 4. This is a **separate scenario** meant to test the relationship between repository input and output.

A real persistence adapter may return the same instance, an updated instance, or a new instance depending on its contract. **Never assume `save` always returns the same reference**, and do not treat captured data as a snapshot before persistence mutates an entity.

## 7. Checking consistency across multiple boundaries

The biggest advantage of captors when a service creates multiple payloads is comparing **relationships between them**, not just asserting each object in isolation.

For example, if the service gets the total right, yet the event records a different amount than the email, two downstream systems will hold conflicting views of the transaction. We should check:

~~~java
assertEquals(saved.id(), published.orderId());
assertEquals(saved.id(), emailed.orderId());
assertEquals(saved.totalCents(), published.totalCents());
assertEquals(saved.totalCents(), emailed.amountCents());
~~~

These assertions protect **cross-boundary invariants**. Sometimes they are even more helpful than hard-coding the same value three times.

However, beware of being **consistently wrong**: if all three payloads carry a miscalculated total of 5,000 cents, cross-comparisons still pass. Therefore, the test should also include an **independent expectation** derived from the fixture:

~~~java
assertEquals(5_500L, saved.totalCents());
~~~

Combine both:

1. **Independent expectation**: the right total for the input is 5,500 cents.
2. **Cross-boundary consistency**: repository, event, and email agree on the same order ID and amount.

Do not only assert that objects agree with one another while forgetting to check whether they are **business-correct**.

## 8. Does ArgumentCaptor capture one call or multiple calls?

`getValue()` is typically used when verifying **one call**. If the same method is called multiple times, `getAllValues()` returns the list of captured values in the order of matching invocations.

Example where the service processes two orders in the same test. This is **another test**; it can be added as an extra method inside `PlaceOrderServiceTest` from section 4:

~~~java
@Test
void capturesAllPublishedMessagesAcrossTwoOrders() {
    when(ids.nextOrderId())
        .thenReturn("ORD-205", "ORD-206");
    when(ids.nextEventId())
        .thenReturn("EVT-205", "EVT-206");
    when(repository.save(any(OrderEntity.class)))
        .thenAnswer(inv ->
            inv.getArgument(0, OrderEntity.class)
        );

    PlaceOrderRequest first = new PlaceOrderRequest(
        "C-1", "one@example.test",
        List.of(new OrderLine("BOOK-1", 1, 3_000L))
    );
    PlaceOrderRequest second = new PlaceOrderRequest(
        "C-2", "two@example.test",
        List.of(new OrderLine("PEN-1", 2, 1_000L))
    );

    service.place(first);
    service.place(second);

    ArgumentCaptor<OrderPlacedMessage> eventsCaptor =
        ArgumentCaptor.forClass(OrderPlacedMessage.class);

    verify(events, times(2)).publish(eventsCaptor.capture());

    List<OrderPlacedMessage> messages =
        eventsCaptor.getAllValues();

    assertEquals(2, messages.size());
    assertEquals("ORD-205", messages.get(0).orderId());
    assertEquals("EVT-205", messages.get(0).eventId());
    assertEquals(3_000L, messages.get(0).totalCents());

    assertEquals("ORD-206", messages.get(1).orderId());
    assertEquals("EVT-206", messages.get(1).eventId());
    assertEquals(2_000L, messages.get(1).totalCents());
}
~~~

**Notes on call counts:**

- `verify(events, times(2)).publish(eventsCaptor.capture())` requires **two matching invocations** and captures their arguments.
- If the call happened only once, verification will fail; do not call `getAllValues()` and guess why an element is missing.
- When multiple values are captured, `getValue()` typically returns the **last captured value**, which is no substitute for `getAllValues()` when each event must be checked.
- Element order in `getAllValues()` reflects **invocation order on the mock in this test**. Do not use indices 0/1 to enforce ordering if the contract does not require it. For systems with nondeterministic order, match by ID/map or an appropriate set comparison.

### When a method accepts a list

If a publisher has `publishBatch(List<OrderPlacedMessage>)`, that is **one call with one list**, not two `publish(message)` calls. The captor must capture the **list argument** and assert its contents, rather than expecting `times(2)`.

Conversely, if `publishBatch(...)` is called twice, `getAllValues()` returns **two lists**. Always distinguish "number of mock calls" from "number of elements inside a DTO/collection."

## 9. Using `@Captor` and generic types for complex payloads

Instead of creating captors inside each test method, Mockito supports `@Captor`. This is useful when the same payload type is captured across multiple tests.

~~~java
import org.mockito.Captor;

@ExtendWith(MockitoExtension.class)
class CaptorFieldsExample {
    @Mock OutboundEventBus events;
    @Captor ArgumentCaptor<OrderPlacedMessage> eventCaptor;

    @Test
    void capturesMessage() {
        OrderPlacedMessage message = new OrderPlacedMessage(
            "EVT-1", "ORD-1", "C-1", 1_000L,
            List.of(new OrderLine("SKU-1", 1, 1_000L))
        );

        events.publish(message);

        verify(events).publish(eventCaptor.capture());
        assertEquals("EVT-1", eventCaptor.getValue().eventId());
    }
}
~~~

The snippet above is a **standalone test class** illustrating the annotation; when placing in a separate file, add the JUnit/Mockito imports shown in the main test class in section 4. `MockitoExtension` initializes both `@Mock` and `@Captor`.

### With generics: avoid raw-type abuse

Suppose an API accepts a list of messages:

~~~java
interface BatchEventBus {
    void publishBatch(List<OrderPlacedMessage> messages);
}
~~~

With `@Captor`, you can keep the generic declaration readable:

~~~java
@Mock BatchEventBus batchEvents;
@Captor ArgumentCaptor<List<OrderPlacedMessage>> batchCaptor;

// After real code has called batchEvents.publishBatch(...):
verify(batchEvents).publishBatch(batchCaptor.capture());

List<OrderPlacedMessage> messages =
    batchCaptor.getValue();
~~~

This is a **snippet placed inside a test class with the corresponding fields**; make sure there is an Act step calling `publishBatch` before verifying. Creating a captor with `ArgumentCaptor.forClass(List.class)` can cause Java to emit **generic type erasure/raw type** warnings when assigning to `ArgumentCaptor<List<OrderPlacedMessage>>`. `@Captor` is usually more convenient with nested generics.

The captor does not fully verify element types inside the list at runtime; the test still needs assertions on element contents to prove the payload is correct.

## 10. Major trap: captors hold references, not snapshots

For immutable DTOs (`record`s) and entities that do not change after sending, `getValue()` is fairly straightforward. With **mutable JPA entities** or messages with setters, there is a subtle issue:

> Mockito records the **object reference** that was passed; if the object is modified after the call, when you capture and read it later you may see the **new state**, not the state at call time.

Standalone example:

~~~java
interface MutableSink {
    void accept(MutablePayload payload);
}

static final class MutablePayload {
    String status;

    MutablePayload(String status) {
        this.status = status;
    }
}

@Test
void captorSeesLaterMutation() {
    MutableSink sink = mock(MutableSink.class);
    MutablePayload payload = new MutablePayload("NEW");

    sink.accept(payload);
    payload.status = "UPDATED"; // Mutated after invocation.

    ArgumentCaptor<MutablePayload> captor =
        ArgumentCaptor.forClass(MutablePayload.class);

    verify(sink).accept(captor.capture());

    // Captor returns the same object, now in UPDATED state.
    assertSame(payload, captor.getValue());
    assertEquals("UPDATED", captor.getValue().status);
}
~~~

Place `MutableSink` and nested class `MutablePayload` inside a test class along with the `@Test` method above; JUnit/Mockito imports match section 4. The test only sees the **mutated reference**; you must not conclude that `sink.accept(...)` received a payload with status `UPDATED` at the moment it was called.

### When you need to check data *right at call time*

There are three solutions:

1. **Prefer immutable payloads**, such as `record`s with immutable fields and collections. If you want to inspect a published event, immutable messages are usually good design.
2. **Take a snapshot inside an `Answer`** at the moment the mock is called.
3. **Use a stateful fake or an integration test** when what needs verification is durable storage across multiple operations.

Example snapshotting a mutable property into a separate variable:

~~~java
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<String> statusAtSend =
    new AtomicReference<>();

doAnswer(invocation -> {
    MutablePayload received =
        invocation.getArgument(0, MutablePayload.class);

    statusAtSend.set(received.status);
    return null; // accept(...) method returns void.
}).when(sink).accept(any(MutablePayload.class));

MutablePayload payload = new MutablePayload("NEW");
sink.accept(payload);
payload.status = "UPDATED";

assertEquals("NEW", statusAtSend.get());
verify(sink).accept(payload);
~~~

In a real test, create `sink = mock(MutableSink.class)` and declare `MutablePayload` as in the previous example, then configure `doAnswer` **before the Act step**. `statusAtSend` is a **separate snapshot** recorded at invocation time, unlike the reference held in a captor.

Do not use `AtomicReference` just because there might be multiple threads: in this example it is simply a convenient holder for the lambda. If there is genuinely asynchronous processing, the test needs proper synchronization to avoid race conditions.

### `List.copyOf` is not a deep copy

In the order example, `OrderEntity` and `OrderPlacedMessage` call `List.copyOf(lines)`. That creates a list that cannot be modified through the `List` API, yet **does not deep-copy each element**. Because `OrderLine` is a `record` composed of immutable values, the example is safe. If elements were mutable entities, the test would still need to watch out for elements being mutated after sending.

## 11. Capturing not just to inspect objects, but to check data relationships

Imagine the service accidentally builds an event with the right order ID yet the wrong customer:

~~~java
new OrderPlacedMessage(
    eventId, stored.id(),
    "WRONG-CUSTOMER", // Bug
    stored.totalCents(),
    stored.lines()
);
~~~

A test that only verifies:

~~~java
verify(events).publish(any(OrderPlacedMessage.class));
~~~

can still pass. A captor lets you dissect and pinpoint the bug:

~~~java
OrderPlacedMessage published = eventCaptor.getValue();

assertEquals("C-42", published.customerId());
assertEquals(saved.customerId(), published.customerId());
~~~

Similarly, when an email is sent to the wrong address:

~~~java
ReceiptEmail emailed = emailCaptor.getValue();
assertEquals("buyer@example.test", emailed.recipient());
~~~

A balance: the test does not have to assert **every internal field** of the entity. Only check fields whose incorrect modification would break business rules or integration contracts. For instance, if the entity later adds `createdByIp` solely for logging, a test focused on total-amount correctness does not necessarily need an assertion for the new field.

### Mutation-thinking: which bugs will the test catch?

| Change in service | Which assertion should fail? |
| --- | --- |
| Dropping the `quantity` multiplication in total calculation | `saved.totalCents() == 5_500L` or `OrderSummary` |
| Saving entity with customer `C-99` | `saved.customerId() == "C-42"` |
| Sending email to a different address | `emailed.recipient()` |
| Event uses a different order ID than the entity | `published.orderId() == saved.id()` |
| Event has a different total than the email | Cross-checks on amount |
| Empty event ID when contract requires an ID | Assertion on `published.eventId()` |
| Refactoring how DTOs are constructed while keeping the same payload | Test should still pass if contract holds |
| Adding a pure helper before publishing | Captor needs no change if payload is unchanged |

This is how to evaluate test strength: a business bug at a boundary must make the test fail; a valid implementation refactor should not turn the test red.

## 12. Capturing in error branches: should there be a payload or not?

Not every flow produces all three payloads. If input is invalid, the service must stop **before calling any dependency**:

~~~java
@Test
void invalidLineDoesNotCreateExternalSideEffects() {
    PlaceOrderRequest invalid = new PlaceOrderRequest(
        "C-42",
        "buyer@example.test",
        List.of(new OrderLine("BOOK-1", 0, 1_500L))
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> service.place(invalid)
    );

    verifyNoInteractions(ids, repository, events, receipts);
}
~~~

Here **no captor is needed**, because the requirement is **no call** to capture. `verifyNoInteractions(...)` expresses the contract far better than an empty captor or `getValue()`.

### Repository throws an error: no event and no email sent

~~~java
@Test
void repositoryFailureDoesNotPublishOrEmail() {
    when(ids.nextOrderId()).thenReturn("ORD-207");
    when(repository.save(any(OrderEntity.class)))
        .thenThrow(new IllegalStateException(
            "storage unavailable"
        ));

    PlaceOrderRequest request = new PlaceOrderRequest(
        "C-42",
        "buyer@example.test",
        List.of(new OrderLine("BOOK-1", 1, 5_500L))
    );

    IllegalStateException thrown = assertThrows(
        IllegalStateException.class,
        () -> service.place(request)
    );

    assertEquals("storage unavailable", thrown.getMessage());

    ArgumentCaptor<OrderEntity> captor =
        ArgumentCaptor.forClass(OrderEntity.class);

    // Save was requested even though the mock repository threw.
    verify(repository).save(captor.capture());
    assertEquals(5_500L, captor.getValue().totalCents());

    // Do not publish event or send email when save did not complete.
    verifyNoInteractions(events, receipts);
}
~~~

**Why does capture still work?** Mockito records the `save(...)` invocation before stubbing throws the exception. The test can inspect the argument passed to the repository even though the call ended in an error.

**Why not stub `ids.nextEventId()`?** The code only calls it **after `save` returns successfully**. In this error branch, execution never reaches it; stubbing the event ID would be redundant and might trigger strict stubbing warnings.

### When there is no call, `getValue` has no valid data

Avoid writing:

~~~java
ArgumentCaptor<ReceiptEmail> captor =
    ArgumentCaptor.forClass(ReceiptEmail.class);

// If receipts.send(...) never happened:
verify(receipts).send(captor.capture()); // Verification fails.
ReceiptEmail email = captor.getValue();   // Never reaches this line.
~~~

If the expectation is **do not send email**, choose `verifyNoInteractions(receipts)` or `verify(receipts, never()).send(any(...))` according to the contract scope. Captors are for when **a sent argument is what needs checking**, not when an operation is forbidden.

## 13. Captor, `eq`, and `argThat`: choose the least complex option

`ArgumentCaptor` is not the default choice for every test. Start by asking **what must be true?**

| Need | Suitable technique | Example |
| --- | --- | --- |
| Data is completely known and has good `equals` | Literal or `eq(expected)` | `verify(events).publish(expectedMessage)` |
| Only one or two properties must satisfy a condition | `argThat(...)` | `argThat(e -> e.totalCents() == 5_500L)` |
| Object built inside service; multiple fields need checking | **`ArgumentCaptor` + assertions** | Capture `OrderEntity` |
| Need to compare multiple payloads sent across adapters | Multiple captors and relational assertions | Entity ID = event order ID = email order ID |
| Multiple calls requiring inspection of each payload | `times(n)` + `getAllValues()` | Two events with two order IDs |
| Need to verify an action was **not called** | `verifyNoInteractions` or `never` | Do not publish when save fails |
| Need to verify actual database state | Integration test | Transaction commit and DB-generated ID |

For example, if `OrderPlacedMessage` is a record and all fields are known:

~~~java
OrderPlacedMessage expected = new OrderPlacedMessage(
    "EVT-204",
    "ORD-204",
    "C-42",
    5_500L,
    List.of(
        new OrderLine("BOOK-1", 2, 1_500L),
        new OrderLine("PEN-1", 1, 2_500L)
    )
);

verify(events).publish(expected);
~~~

This is a value check **more concise than a captor**, thanks to the record's `equals`. If a dynamic field such as a timestamp/event ID is not fixed yet must satisfy a rule, `argThat` or a captor avoids locking down the entire object.

Example with `argThat`:

~~~java
verify(events).publish(argThat(message ->
    message != null
        && "ORD-204".equals(message.orderId())
        && message.totalCents() == 5_500L
        && message.eventId() != null
        && !message.eventId().isBlank()
));
~~~

**Balance:** use a captor when separating multiple assertions helps explain failures. Use literal/`eq` when the object is straightforward. Use `argThat` when the predicate is genuinely short and few properties need checking.

### Avoid using a captor as a stubbing matcher

The following style is not preferred:

~~~java
ArgumentCaptor<OrderEntity> captor =
    ArgumentCaptor.forClass(OrderEntity.class);

when(repository.save(captor.capture()))
    .thenAnswer(inv -> inv.getArgument(0, OrderEntity.class));
~~~

In stubbing, a matcher like `any(OrderEntity.class)` usually communicates intent better. Captors belong primarily in **verification after Act**, where failing to call the method causes the test to fail clearly. In particular, using a captor only in stubbing and then reading its value can make "method was not called" failures harder to diagnose.

Prefer instead:

~~~java
when(repository.save(any(OrderEntity.class)))
    .thenAnswer(inv -> inv.getArgument(0, OrderEntity.class));

// After Act:
verify(repository).save(captor.capture());
~~~

The final snippet assumes `captor` was already declared as in the previous example.

## 14. Matchers in the same invocation: do not mix `eq` with literals

In the main example, `save`, `publish`, and `send` each take only **one** parameter, so `verify(mock).method(captor.capture())` is uncomplicated.

For a method with multiple parameters:

~~~java
interface AuditGateway {
    void record(String tenantId, OrderPlacedMessage message);
}
~~~

If capturing the second parameter, the first parameter must also use a matcher:

~~~java
ArgumentCaptor<OrderPlacedMessage> captor =
    ArgumentCaptor.forClass(OrderPlacedMessage.class);

verify(audit).record(
    eq("tenant-main"),
    captor.capture()
);
~~~

Wrong:

~~~java
verify(audit).record(
    "tenant-main", // literal mixed with capture() matcher
    captor.capture()
);
~~~

Because `capture()` is an argument matcher, Mockito requires **all arguments in the same invocation** to be represented with matchers: `eq(...)`, `any(...)`, `argThat(...)`, `capture()`, etc.

If all arguments have concrete expected values, no matchers are needed:

~~~java
verify(audit).record(
    "tenant-main", expectedMessage
);
~~~

The final syntax assumes `expectedMessage` is a message prepared in the test and compared via `equals()`.

### Nulls and argument types

- Mockito's `any(OrderEntity.class)` only matches **non-null** objects of the right type; avoid broad `any()` if the contract forbids null.
- `captor.capture()` does not replace null checks. When reading `getValue()`, you may need `assertNotNull(...)` before calling getters for clearer errors.
- With `getAllValues()`, check the expected count and any ordering constraint relevant to the contract.

## 15. Common mistakes when capturing DTOs/entities/messages

| Symptom | Possible cause | How to fix |
| --- | --- | --- |
| Captor has no value, verification fails | Code did not call mock or called a different instance | Check constructor injection, Act step, control flow |
| Mockito reports `Wanted but not invoked` | Wrong method or wrong arguments on mock | Read actual invocations, identify the right boundary |
| `getValue()` is not the expected event | Multiple calls occurred; `getValue()` gets the last value | Use `times(n)` + `getAllValues()` |
| Captured entity has post-save ID even though it didn't before | Mutable entity mutated in-place by repository/mock | Captors hold references; snapshot at invocation time if needed |
| Message list changed after publishing | Shared mutable list or elements | Use immutable payloads or appropriate copies |
| Test only asserts entity = event, both having the wrong total | Missing independent expected value from input | Combine asserting exact expected values with cross-checks |
| Test passes even though email went to wrong recipient | Only verified `send(any(...))` | Capture DTO and assert recipient |
| Test uses captor without assertions | Collected argument without proving anything | Assert business-critical fields |
| Matcher error when capturing second parameter | Mixed literal with `capture()` | Use `eq(...)` for literal arguments |
| `NullPointerException` in getter assertions | Captured value was null | Assert `assertNotNull` before reading |
| Test expects real persisted data | Mockito does not run a persistence engine | Use DB and transaction integration tests |
| Generic `@Captor` hits raw-type warning | Unsafely assigned `forClass(List.class)` | Use `@Captor ArgumentCaptor<List<T>>` |
| Hard-to-maintain tests capturing everything | Over-verifying fields outside the contract | Capture only key boundaries; pick literals or `argThat` when enough |

A subtle design mistake is **using captors to test implementation rather than the contract**. For instance, forcing every entity to go through a specific setter sequence or call a particular internal mapper. Refactoring to a valid constructor/builder would break the test needlessly. Captors should focus on **data actually crossing boundaries**, not the internal steps used to assemble it.

## 16. When do you need `InOrder` or `verifyNoMoreInteractions`?

A captor protects **argument contents**. It does not inherently prove call **order** or the absence of extra calls.

If the contract requires **saving the order before publishing the event**, you can combine it with:

~~~java
InOrder ordered = inOrder(repository, events);

ordered.verify(repository).save(any(OrderEntity.class));
ordered.verify(events).publish(any(OrderPlacedMessage.class));
~~~

This is a separate example; import `org.mockito.InOrder` and static `inOrder`/`any` if placed in its own file. Do not add `InOrder` to every captor test since the ordering of some helpers is not contractual.

**Do not automatically append `verifyNoMoreInteractions(...)` to every mock.** It can fail tests when code adds a legitimate call, such as metrics or an unrelated lookup. Only use it when the requirement genuinely forbids any additional interactions.

In the order-placement example, if the contract forbids emitting two events for one order, `verify(events).publish(captor.capture())` checks **exactly one matching call to that method**. However, other non-matching calls or other methods on the mock could still exist; choose the exact count/scope checks when enforcing anti-duplication constraints. Ensuring the real system avoids processing duplicate events still requires idempotency design and appropriate tests.

### Invocation order is not a committed transaction

Even when `ordered.verify(repository)...` followed by `ordered.verify(events)...` both pass, we only know the `save` invocation on the mock happened before the `publish` invocation on the mock. You cannot infer that the database committed before the broker received the event. If the contract demands atomicity/reliability across two systems, consider transactions/outbox patterns and integration tests.

## 17. Practice exercises

**Exercise A — capture entity:** Use `ArgumentCaptor<OrderEntity>` to retrieve the argument of `repository.save(...)`. Given two line items priced at 1,500 cents × 2 and 2,500 cents × 1, write assertions checking total amount, customer ID, line items, and status.

**Exercise B — capture DTO:** Capture `ReceiptEmail` after `service.place(...)`. Verify recipient `buyer@example.test`, order ID, and amount 5,500 cents. Why is verifying `send(any(ReceiptEmail.class))` insufficient?

**Exercise C — capture event:** Capture `OrderPlacedMessage` and check event ID, order ID, customer, total, and line items. Explain why the test does not prove the message was received by a broker.

**Exercise D — cross-boundary consistency:** Use three captors to assert entity order ID equals event order ID and email order ID; and total amounts across all three payloads match. Add an independent assertion from the fixture to guard against all three being wrong together.

**Exercise E — two events:** Call `service.place(...)` twice with different IDs. Use `times(2)` and `getAllValues()` to inspect both events. If the two calls could execute asynchronously with no order guarantee, how would you change the assertion?

**Exercise F — mutable entity:** A mock repository receives a `MutableOrder` entity, and then the test or code changes the object's status from `NEW` to `SAVED`. Which status does the captor see at the end? How can you capture the value **at the exact moment `save` was called**?

**Exercise G — generic `@Captor`:** An adapter exposes `publishBatch(List<OrderPlacedMessage>)`. Write the `@Captor ArgumentCaptor<List<OrderPlacedMessage>>` declaration and verify a batch has exactly two events. Why doesn't `times(2)` on `publishBatch` mean the batch has two elements?

**Exercise H — repository error:** When `repository.save(...)` throws `IllegalStateException`, no email or event is allowed. Which part should use a captor and which part should use `verifyNoInteractions(...)`?

**Exercise I — choosing a tool:** For three scenarios—"the whole expected record is known", "only need order ID to have prefix ORD-", and "need to check seven interconnected fields"—choose among `eq`/literal, `argThat`, and `ArgumentCaptor`. Explain your maintainability criteria.

**Exercise J — catching a mapping bug:** The service computes the right total in `OrderSummary` yet uses a different value when constructing `OrderPlacedMessage`. Will a test asserting only `OrderSummary` catch the bug? Propose a captor assertion to catch it.

### Answer hints

| Exercise | Key points |
| --- | --- |
| A | `verify(repository).save(captor.capture())`; check `5_500L`, `C-42`, status `PLACED`, lines |
| B | Capture DTO and assert recipient/orderId/amount; broad matcher only checks argument type |
| C | Capture `OrderPlacedMessage`; mock only records publish invocation, does not run a real broker |
| D | Cross-compare plus `assertEquals(5_500L, saved.totalCents())` from fixture |
| E | `verify(events, times(2)).publish(captor.capture())`, `getAllValues()`; if unordered, compare by orderId/map |
| F | Captor may see **post-mutation** state; take an immutable snapshot in `doAnswer` at invocation |
| G | `@Captor ArgumentCaptor<List<OrderPlacedMessage>> batchCaptor`; one batch is one call with one list |
| H | Capture input sent to `save` if needed; use `verifyNoInteractions(events, receipts)` to forbid side effects |
| I | Literal/`eq` for concrete records; `argThat` for short rules; captor for multiple assertions |
| J | Not guaranteed; must capture the event and compare `totalCents` against expected and entity/output |

## 18. Pre-commit test checklist

- [ ] I am running the **real service**, mocking only boundaries that need isolation.
- [ ] I understand the distinction between DTO, entity, and outbound message at each boundary.
- [ ] I capture **after Act**, inside `verify(mock).method(captor.capture())`.
- [ ] I only call `getValue()` after the matching verification succeeds.
- [ ] For multiple calls, I use `times(n)` and `getAllValues()` when needed.
- [ ] I have asserted key business fields: IDs, recipient, amount, status, and correlation IDs.
- [ ] I have at least one independent expected value from the fixture, not just cross-comparisons among payloads.
- [ ] I do not confuse the argument to `save` with the return value of `save` or an actual database record.
- [ ] I know captors store references, not automatic snapshots of mutable entities.
- [ ] If payloads contain mutable collections, I have evaluated reference-sharing risks.
- [ ] I prefer `@Captor` when needing safe, readable generic declarations.
- [ ] I use `eq` for remaining literals if the same invocation already uses `capture()`.
- [ ] I do not use a captor just to repeat an assertion expressible concisely with literal/`eq`.
- [ ] For forbidden branches, I use negative verification rather than trying to capture a nonexistent call.
- [ ] I do not treat a captor as proof of real transactions, emails, or event delivery.
- [ ] The test will continue passing after valid refactors as long as boundary payloads keep the right contract.

### References

- [Mockito ArgumentCaptor — `capture`, `getValue`, `getAllValues`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/ArgumentCaptor.html)
- [Mockito `@Captor` — injection and generics](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Captor.html)
- [Mockito API — `verify`, `when`, and `doAnswer`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [Mockito ArgumentMatchers — `eq` and `any`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/ArgumentMatchers.html)
- [JUnit Jupiter User Guide — assertions and test lifecycle](https://docs.junit.org/current/user-guide/)

---

**Takeaway:** `ArgumentCaptor` is used to **observe the exact data a real service passes to mocks at its boundaries**. Capture the entity in `save`, the DTO in `send`, and the message in `publish`; check important fields and consistency among them. Do not mistake captured arguments for committed state, remember mutable-object risks, and skip captors whenever literal/`eq` or `argThat` expresses the contract more clearly. A good unit test protects outgoing data while surviving valid refactoring.
