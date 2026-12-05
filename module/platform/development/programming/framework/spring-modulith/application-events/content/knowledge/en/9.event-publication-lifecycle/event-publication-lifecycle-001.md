# Creating Events in the Spring Modulith Publication Lifecycle

## 1. Event creation is the first step of the publication lifecycle

In Spring Modulith, business modules exchange information via **application events** to reduce direct calls and protect module boundaries. For example, the `orders` module confirms that an order has been placed, then publishes an `OrderPlaced` event; the `notifications` module sends a notification, `loyalty` evaluates awarding points, and `audit` records the activity.

The processing lifecycle of an event can be viewed across multiple steps:

~~~mermaid
flowchart LR
    A["Business processing<br/>and condition checks"] --> B["Create<br/>OrderPlaced object"]
    B --> C["Publish<br/>publishEvent"]
    C --> D["Commit<br/>transaction"]
    D --> E["After-commit<br/>listener"]
    E --> F["Process / record<br/>outcome"]
~~~

The diagram illustrates the **typical flow when using after-commit listeners**, not a mandatory order for every listener type. A standard synchronous `@EventListener` may run immediately at `publishEvent`, before the transaction commits; `@ApplicationModuleListener` processes after commit according to the Spring Modulith model.

**Creating an event** means **constructing an object that describes a business fact**. This is distinct from **publishing an event**, which passes that object to `ApplicationEventPublisher`, and also distinct from **handling an event in a listener**, which performs a reaction in another module.

~~~java
// (1) Create the event object in the JVM.
OrderPlaced event = new OrderPlaced(
        eventId, orderId, occurredAt, totalAmount
);

// (2) Publish the created object through Spring infrastructure.
applicationEventPublisher.publishEvent(event);
~~~

The constructor call only creates data in memory. It **does not register listeners, does not send messages to a broker, does not store a publication record, and does not guarantee that any side effect has completed**.

This lesson belongs to the **Event Publication Lifecycle** chapter of `SPRING_MODULITH_APPLICATION_EVENTS`, focusing on how to determine **when to create an event**, **what data to create it from**, **how to maintain consistency with transactions**, and **how to design events for safe redelivery**.

## 2. When is an event allowed to exist?

Starting an action is not the same as a fact that has already occurred. Distinguish between:

| Business state | Should `OrderPlaced` be created? | Why |
| --- | --- | --- |
| Customer submits an order creation request | Not yet | It is still just a command/request. |
| Invalid request, rejected | No | The order has not been accepted. |
| Calculating pricing and checking rules | Not yet | The outcome could still fail. |
| Order data has been confirmed by business logic for persistence | Can create the object inside the transaction | This is when enough information is available to describe the fact expected to be committed. |
| Transaction saving the order rolls back | No **committed** `OrderPlaced` exists | The event object may have been created in the JVM, but it does not represent a durably persisted order. |
| Transaction commits successfully | The order-placed fact is established | After-commit listeners can react according to configuration. |

The condition for creating an event must originate from the **module that owns the business logic**, such as `orders` confirming the order was created, `payments` confirming payment was captured, or `shipping` confirming the package was handed over.

Do not publish `OrderPlaced` as soon as the API receives an HTTP request. That name states that **the order has been successfully placed**, not that **the user wants to place an order**. When you need to describe an incoming request being processed, use a command such as `PlaceOrder`.

### Business rules that give rise to an event

Example order creation sequence:

1. Read the request and validate the input data.
2. Check limits/business rules required before accepting the order.
3. Create the order aggregate and calculate the final price.
4. Persist the order to the repository within a transaction.
5. Construct `OrderPlaced` from the finalized values.
6. Call `publishEvent` inside the transaction so after-commit listeners receive the proper transactional semantics.
7. The transaction commits, and then after-commit listeners begin processing.

The exact sequence may vary depending on the aggregate design or ID generation strategy. The **semantic invariant** is that the publisher must not emit `OrderPlaced` for a rejected business case and must not treat an object created before a rollback as a committed order.

## 3. Distinguishing event, aggregate, and publication

These three objects often appear close together, yet have different roles:

| Object | Example | Role |
| --- | --- | --- |
| **Business aggregate/entity** | `Order` | Holds the state and invariants of the order. |
| **Event object** | `OrderPlaced` | Immutable snapshot of a fact that occurred, passed between modules. |
| **Event publication record** | Record managed by the Event Publication Registry when configured | Tracks event delivery to each listener and completion status. |

Do not equate `Order` with `OrderPlaced`. An entity is often updated across multiple transactions; an event must describe a specific point in time.

Likewise, do not create your own `event_publications` table just because you need to call `new OrderPlaced(...)`. Spring Modulith provides the **Event Publication Registry** and its persistence integrations for tracking publications. Instantiating a Java object **does not automatically activate** that persistence mechanism.

A single event can be dispatched to **multiple listeners**, so the processing state of `notifications` and `loyalty` may differ. The order may have committed, sending the email may have failed, while loyalty points were recorded successfully.

## 4. Define the event contract before writing the constructor

Before creating an event, answer: what do listeners need to know in order to react without accessing the publishing module's implementation?

Example of a minimal contract:

~~~text
OrderPlaced
  eventId         : UUID        - event identifier
  orderId         : UUID        - order identifier
  occurredAt      : Instant     - business occurrence timestamp
  currencyCode    : String      - currency code
  totalAmount     : BigDecimal  - finalized total amount
~~~

These fields mean:

- **`eventId`**: identifies the *event occurrence*; if the same event is retried, it must keep the same ID. This is not a Spring-mandated field.
- **`orderId`**: references the order. A single order can emit multiple different events.
- **`occurredAt`**: the timestamp when the event was established in business terms, not necessarily when a consumer processes it.
- **`currencyCode`**: the unit of the amount; a value like `500000` has no financial meaning without a currency unit.
- **`totalAmount`**: the amount finalized by `orders` rules, not the current catalog price.

A good contract also specifies required/optional fields, data immutability, valid value ranges, what sensitive information is allowed to be published, and how the schema evolves across versions.

**Avoid using an entire JPA entity as the payload** just because the constructor is easy to write:

~~~java
// Avoid: leaks internal details, mutable, lazy loading.
public record OrderPlaced(OrderEntity order) {}
~~~

A listener running after commit or on another thread may encounter a detached entity, lazy loading issues, or observe mutated state. An event should be a self-contained object carrying meaningful data.

## 5. Designing immutable records in Java

In modern Java, a `record` is a convenient choice for data-carrying events. Example:

~~~java
package com.acme.shop.orders.events;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        String currencyCode,
        BigDecimal totalAmount
) {
    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
        Objects.requireNonNull(currencyCode, "currencyCode");
        Objects.requireNonNull(totalAmount, "totalAmount");

        if (!currencyCode.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid currency code");
        }
        if (totalAmount.signum() < 0) {
            throw new IllegalArgumentException(
                    "totalAmount must be non-negative"
            );
        }
    }
}
~~~

The conditions above are illustrative invariants. `[A-Z]{3}` only checks the format of the currency code and does not verify that the code belongs to a business-supported list. `totalAmount >= 0` fits a standard order-placement example; refund or adjustment events may require different rules.

Because `UUID`, `Instant`, `String`, and `BigDecimal` are immutable types, this record is safe for sharing data across listeners at the object level.

### Does a record automatically make everything immutable?

No. A `record` only makes its fields `final`; components holding mutable objects can still be modified.

If an event contains a list of items:

~~~java
package com.acme.shop.orders.events;

import java.util.List;
import java.util.Objects;
import java.util.UUID;

public record OrderItemsCaptured(
        UUID eventId,
        UUID orderId,
        List<OrderLineSnapshot> items
) {
    public OrderItemsCaptured {
        Objects.requireNonNull(items, "items");
        items = List.copyOf(items);
        if (items.isEmpty()) {
            throw new IllegalArgumentException("items must not be empty");
        }
    }
}
~~~

`List.copyOf` creates a list that cannot be modified via the accessor, but it **does not deep-copy the elements**. In this example, `OrderLineSnapshot` must also be immutable (for instance, a record containing only `String`, `int`, `BigDecimal`). For nested mutable objects or `byte[]`, apply defensive copying or choose different data types.

### Do not put entities or services inside an event

A payload should not contain an `EntityManager`, repository, Spring bean, `HttpServletRequest`, lazy proxy, transaction context, or callback. These components do not describe a business fact and are generally unsuitable for persisting or replaying an event.

## 6. Event ownership by business module

A simple structure:

~~~text
com/acme/shop/
├── ShopApplication.java
├── orders/
│   ├── events/
│   │   ├── package-info.java
│   │   └── OrderPlaced.java
│   └── internal/
│       ├── OrderService.java
│       ├── OrderRepository.java
│       └── Order.java
├── notifications/
│   └── internal/
│       └── OrderPlacedListener.java
└── loyalty/
    └── internal/
        └── LoyaltyPointsListener.java
~~~

`orders` owns `OrderPlaced`, because this module decides the conditions under which an order succeeds. Other modules only **consume the exposed event contract**, not `orders`' internal services or repositories.

With Spring Modulith, you can expose the `orders.events` package via a named interface:

~~~java
// orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
~~~

A consumer can restrict its dependencies:

~~~java
// notifications/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.acme.shop.notifications;
~~~

If the contract surface is small, the event can also be placed directly in the root `orders` package as part of the module's default API. Package placement is a design choice, but **do not let `notifications` define an event describing a fact owned by `orders`**.

## 7. Creating an event from finalized business state

Suppose the order-placement use case has validated input and calculated totals. A service in the `orders` module can construct `OrderPlaced` once the final data is available.

~~~java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.events.OrderPlaced;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository repository;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderService(
            OrderRepository repository,
            ApplicationEventPublisher events,
            Clock clock
    ) {
        this.repository = repository;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public UUID placeOrder(PlaceOrderCommand command) {
        Order order = Order.createFrom(command);
        Order persisted = repository.save(order);

        OrderPlaced event = new OrderPlaced(
                UUID.randomUUID(),
                persisted.getId(),
                clock.instant(),
                persisted.getCurrencyCode(),
                persisted.getTotalAmount()
        );

        events.publishEvent(event);
        return persisted.getId();
    }
}
~~~

The types `Order`, `OrderRepository`, and `PlaceOrderCommand` are illustrative domain types; they must be defined and provided in a real project. The example assumes `repository.save` returns an entity with its assigned ID and finalized total amount.

**Reasons for constructing the event after creating state:**

1. Do not emit an event when request validation fails.
2. Use the actual `orderId` of the persisted object.
3. Capture the total amount and currency computed by business rules, avoiding consumers recalculating from current data.
4. Tie publication to the transaction updating the order, enabling after-commit listeners to react only when the transaction succeeds.

If the ID is database-generated, ensure it is available at the time the event is constructed according to the actual persistence mechanism. If the project uses application-assigned IDs, the ID can be determined as soon as the aggregate is instantiated.

### Do not confuse object validity with transaction success

The call `new OrderPlaced(...)` may succeed, and `publishEvent(event)` may be invoked, yet the transaction **can still roll back**. Creating a valid object is a necessary condition; it does not prove that the order record has been committed.

With `@ApplicationModuleListener` or `@TransactionalEventListener(AFTER_COMMIT)`, processing is bound to transaction commit. By contrast, a regular synchronous `@EventListener` may run **before commit**, which must be considered when side effects are hard to undo.

## 8. Event creation and event publication: two separate responsibilities

A design may separate **producing event data** from **emitting the event**. Example:

~~~java
final class OrderEventFactory {

    private final Clock clock;

    OrderEventFactory(Clock clock) {
        this.clock = clock;
    }

    OrderPlaced placed(Order order) {
        return new OrderPlaced(
                UUID.randomUUID(),
                order.getId(),
                clock.instant(),
                order.getCurrencyCode(),
                order.getTotalAmount()
        );
    }
}
~~~

The factory here illustrates centralizing event construction rules. It is optional: if there is only a simple event, creating the record directly in the application service is clear enough.

When using a factory, avoid **auto-publishing events inside a constructor** or a getter method. Creating and publishing are two decisions with different semantics:

- Creating data should be easy to test as a pure operation from state and a clock/ID generator.
- Publishing requires the right business and transactional timing.
- An object constructed for testing, previewing, or calculation **does not necessarily have to be published**.
- If the business transaction fails, an unpublished event object must not be treated as a real publication.

Some projects choose to have aggregates record internal domain events, which the application service then collects and publishes at the use-case boundary. This pattern is also valid if the publication point, duplicate-prevention strategy, and transaction relationship are clearly defined.

## 9. Choosing the timing and data source for an event

### 9.1. Historical data requires a snapshot

If a confirmation email must include the price at the time of purchase, the event should include a snapshot of the price and line items once they are finalized. A delayed listener might read an updated price table if the event only contains `orderId`.

### 9.2. Current data can be queried later

A consumer that only needs the latest customer status can look it up through the **public API** of the module owning that information. Do not stuff every customer field into the event and inadvertently broadcast personal data to many listeners.

### 9.3. Distinguishing thin events and fat events

| Creation approach | Payload example | Best suited when |
| --- | --- | --- |
| Thin event | `orderId`, `eventId`, `occurredAt` | Consumers only need an identifier or have a stable query API. |
| Fat (data-rich) event | ID, timestamp, finalized price, line item snapshot | Consumers need historical facts and want to avoid callback queries. |

Both options involve trade-offs. Fat events increase listener independence but enlarge the contract and persisted publications. Thin events are compact but can create runtime query dependencies. Choose based on **the fact that needs to be communicated and consumers' data requirements**, not by maximizing field count.

## 10. Event identity, timestamp, and correlation

When creating an event, distinguish three concepts:

**`eventId`** identifies a *single event occurrence*. If the same event is redelivered to a listener due to retry/replay, it must retain the same `eventId` so consumers recognize it as the same event.

**`aggregateId`** (for example, `orderId`) is the business object's ID. One order can emit `OrderPlaced`, `OrderPaid`, `OrderCancelled`; do not apply a single "process each `orderId` only once" rule across all of those events.

**`correlationId`** is an identifier linking operations belonging to the same request or multi-step workflow, if the application chooses to carry it. Multiple events originating from one request can be distinguished by their individual `eventId` values while sharing a common `correlationId` for tracing.

~~~text
command PlaceOrder (correlationId = C-100)
    ├── OrderPlaced (eventId = E-101, orderId = O-1)
    └── OrderReservationRequested (eventId = E-102, orderId = O-1)

retry delivery of OrderPlaced:
    eventId remains E-101
~~~

`occurredAt` should reflect the business timestamp recorded according to the system's rules. It differs from **when a listener processes the event**, which may arrive seconds/minutes later or after system recovery. Do not overwrite `occurredAt = Instant.now()` on every replay, as doing so alters history.

### Generate the ID before or after saving?

If the event references an entity with a database-generated ID, create the event after obtaining the stable ID. If the system uses application-generated UUIDs, `orderId` can be assigned when instantiating the entity. Avoid creating an event with a temporary ID and mutating the event object afterward: an event should be immutable as soon as it is constructed.

## 11. Transactions and effective events

Suppose the `placeOrder()` method is annotated with `@Transactional`:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as OrderService
    participant DB as Orders DB
    participant P as Event Publisher
    participant L as After-commit listener

    C->>O: placeOrder(command)
    O->>DB: Save order (within transaction)
    O->>O: new OrderPlaced(...)
    O->>P: publishEvent(event)
    alt Commit succeeds
        O->>DB: COMMIT
        P-->>L: Trigger after-commit processing
        O-->>C: orderId
    else Transaction rolls back
        O->>DB: ROLLBACK
        Note over P,L: After-commit listener does not process that event
        O-->>C: Error / failure result
    end
~~~

The diagram illustrates semantics and **does not promise the ordering of asynchronous callbacks relative to sending the HTTP response**. Once the transaction finishes, after-commit listeners can be scheduled and run independently; `placeOrder` returning does not mean every listener has finished running.

### Three listener types to distinguish

| Listener | Relationship to publishing transaction | Consequence for the newly created event |
| --- | --- | --- |
| `@EventListener` | By default, invoked synchronously on publish. | Can execute even if the transaction subsequently rolls back. |
| `@TransactionalEventListener` | Defaults to `AFTER_COMMIT`; supports other phases. | Runs in the corresponding phase only when a transaction is active; by default does not run if there is no transaction. |
| `@ApplicationModuleListener` | In Spring Modulith, processes asynchronously after commit with its own transaction. | Suitable for cross-module work after the originating business transaction commits. |

`@TransactionalEventListener` has a `fallbackExecution` setting when no transaction is present; the default is `false`. Do not assume a transactional listener will automatically run when the publisher operates outside a transaction.

Do not attempt to send an email or call a payment gateway directly while creating `OrderPlaced` if that side effect is only valid after commit. If the transaction rolls back after the email has been sent, the system will produce a false confirmation.

## 12. Listeners receiving the created event

Example of the `notifications` module consuming the public contract:

~~~java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    private final ConfirmationSender sender;

    OrderPlacedListener(ConfirmationSender sender) {
        this.sender = sender;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        sender.sendConfirmation(
                event.eventId(),
                event.orderId(),
                event.currencyCode(),
                event.totalAmount()
        );
    }
}
~~~

`ConfirmationSender` is an internal interface/service of the `notifications` module that must be implemented in the real application.

**Responsibilities are clearly separated:**

- `orders`: decides when an order is valid to emit `OrderPlaced`.
- `orders.events`: structure and semantics of the event contract.
- `notifications`: conditions and logic for sending confirmations.
- `loyalty`: policy for calculating points from an order.
- Spring Modulith infrastructure: coordinates event delivery and, when configured, tracks publications.

The publisher does not need to know the class name `OrderPlacedListener` or how many listeners receive the event.

## 13. Creating an event does not automatically guarantee durable delivery

In standard Spring, `ApplicationEventPublisher` dispatches events through the **in-process** application event infrastructure. It is not a message broker or a persistent event log by default.

Spring Modulith provides the **Event Publication Registry** to help track event delivery to transactional event listeners. When an appropriate persistent store is configured, the system can record incomplete publications and mark them completed once the listener succeeds.

Steps to distinguish:

| Moment | Meaning |
| --- | --- |
| `new OrderPlaced(...)` | The event object is created in memory. |
| `publishEvent(event)` | Spring infrastructure is asked to publish the event. |
| Record publication (if using registry/persistence) | The system stores tracking data for delivering the event to the corresponding listener. |
| Order-creation transaction commits | The originating business fact is established. |
| After-commit listener processes | Each consumer performs its work. |
| Registry marks complete | That specific consumer has finished according to the registry mechanism. |
| Recovery/republication | Handles incomplete publications according to configured tooling and policies. |

Simply declaring an event record does not mean the registry is configured. Furthermore, the Event Publication Registry **does not automatically guarantee exactly-once execution for external side effects**.

If the application only publishes events in memory and stops before listeners receive/process them, you cannot assume the system will automatically recover that publication. Durability depends on the delivery mechanism, storage configuration, transactions, and operational setup.

## 14. Retries and idempotency start with how events are created

An event can be redelivered because a listener fails or the process stops before the registry records completion:

~~~text
1. orders creates OrderPlaced(eventId=E-1) and commits.
2. notifications sends the email successfully.
3. The application stops before the publication is marked completed.
4. The publication is replayed by the recovery mechanism.
5. notifications receives OrderPlaced(eventId=E-1) again.
~~~

If the consumer does not deduplicate, the customer may receive two emails. Therefore, an event should have a **stable identifying key**. Consumers must choose an idempotency key matching business semantics, such as `(consumerName, eventId)` or `(orderId, notificationType)`.

Example tracking table:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id VARCHAR(36) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

When the side effect is writing data to **the same database**, recording the processed marker and performing the business update can be placed inside the same transaction for atomic deduplication, combined with a unique constraint.

For sending emails or calling external APIs, a database transaction does not create atomicity with the external service. You need a dedicated strategy such as a downstream-supported idempotency key, delivery/reconciliation state, or a sending mechanism designed to tolerate retries. Marking "sent" before actually sending the email risks losing notifications if sending fails.

**Do not generate a new `eventId` when reprocessing the same publication.** A new ID misleads deduplication mechanisms into treating it as a new event. Only create a new event with a new ID if it is **genuinely a new business occurrence**.

### Difference between command retry and delivery retry

Two HTTP requests to place an order may be two different **command invocations**, whereas two deliveries of the same `OrderPlaced` are **delivery attempts** of a single event.

If a user submits `PlaceOrder` twice due to a timeout, preventing duplicate orders typically requires a **command idempotency key** or order-level business rules. `eventId` only helps consumers detect duplicate deliveries of an **already-created event**; it does not automatically prevent creating two distinct aggregates.

## 15. Common mistakes at event creation time

### 15.1. Creating the event before confirming validity

~~~java
// Semantically wrong: the event states the order has been placed,
// yet business logic may still reject it right afterward.
events.publishEvent(new OrderPlaced(...));
validateAndSaveOrder(command);
~~~

Only create and publish `OrderPlaced` after business logic has validated the data so the transaction can commit. Separate validation errors from facts that have already occurred.

### 15.2. Using `Instant.now()` inside every listener

Each listener executes at a different moment, skewing historical data. Capture `occurredAt` **once when creating the event**; consumers can store a separate `processedAt` if they need to track latency.

### 15.3. Attaching the snapshot to a mutable entity

~~~java
// Order data may change after publish.
new OrderPlaced(orderEntity);
~~~

The snapshot should hold finalized immutable data. Do not rely on the publisher's persistence context lifecycle inside an asynchronous listener.

### 15.4. Creating an event on every read

A getter like `getOrderDetails()` should not silently create and publish `OrderPlaced`. Events must arise from **state-changing business operations with clear conditions**, not from reads.

### 15.5. Emitting multiple times because an application service is retried

If an entire application service method is retried, a business operation can execute multiple times unless command idempotency is enforced. Having an `eventId` on the record alone does not prevent duplicate orders. Dedicated protection is needed for the order-creation use case.

### 15.6. Assuming every listener is after-commit

A plain `@EventListener` does not share the default semantics of `@ApplicationModuleListener`. Choose the annotation based on transactional requirements, not the event's name.

### 15.7. Too much sensitive data in the event

Events may be consumed by multiple modules and stored for replay. Do not put tokens, card details, or unnecessary personal data into a shared event; logs should likewise avoid dumping the entire payload.

### 15.8. Event name does not reflect the actual fact

`OrderPlaced` and `PaymentCaptured` are not the same. If the business requires waiting for payment before confirming the order, emit the event at the appropriate time or define distinct states/events rather than blurring the meaning of `OrderPlaced`.

## 16. Testing the event creation step

### 16.1. Testing constructors and invariants

~~~java
package com.acme.shop.orders.events;

import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderPlacedContractTest {

    @Test
    void createsValidEvent() {
        UUID orderId = UUID.randomUUID();
        Instant occurredAt =
                Instant.parse("2026-11-25T08:00:00Z");

        var event = new OrderPlaced(
                UUID.randomUUID(),
                orderId,
                occurredAt,
                "VND",
                new BigDecimal("550000")
        );

        assertEquals(orderId, event.orderId());
        assertEquals(occurredAt, event.occurredAt());
        assertEquals("VND", event.currencyCode());
    }

    @Test
    void rejectsInvalidTotal() {
        assertThrows(IllegalArgumentException.class, () ->
                new OrderPlaced(
                        UUID.randomUUID(),
                        UUID.randomUUID(),
                        Instant.now(),
                        "VND",
                        new BigDecimal("-100")
                )
        );
    }
}
~~~

This test verifies the **data contract**; it does not yet verify publication timing or transaction commit.

### 16.2. Testing whether the publisher creates the right event

Spring Modulith supports `@ApplicationModuleTest` and `PublishedEvents` to verify events published by a module. Checks should include:

- A valid command produces exactly one `OrderPlaced` with the finalized `orderId` and amount.
- A rejected command **does not emit** `OrderPlaced`.
- `occurredAt` uses a controlled clock so tests stay deterministic.
- Snapshot fields match business data at confirmation time.
- The publishing module does not import implementations from `notifications`/`loyalty`.

Example of verification using `PublishedEvents`:

~~~java
@ApplicationModuleTest
class OrderModuleEventsTest {

    @Autowired
    OrderService orders;

    @Test
    void publishesPlacedEvent(PublishedEvents events) {
        // Valid fixture is defined by your project.
        var command = OrderFixtures.validPlaceOrder();
        UUID orderId = orders.placeOrder(command);

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
                .hasSize(1);
    }
}
~~~

This example requires the appropriate JUnit, AssertJ, Spring injection, Spring Modulith test support imports, and an `OrderFixtures` fixture in the project. `PublishedEvents` verifies **that the event was published**; it does not itself assert that asynchronous listeners have finished.

### 16.3. Testing commit and rollback

For after-commit listeners, integration tests are needed:

1. Save an order and publish the event inside a valid transaction.
2. Verify that after-commit listeners process the event when the transaction commits.
3. Force the transaction to roll back after publish; verify that after-commit listeners produce no side effects.
4. Simulate a listener failure and verify incomplete publications/recovery when the corresponding registry is configured.

Transaction and recovery semantics cannot be fully proven simply by mocking `ApplicationEventPublisher` in a unit test.

### 16.4. Testing Spring Modulith boundaries

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTest {

    @Test
    void verifiesDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

Ensure `OrderPlaced` belongs to the public API or a named interface of the `orders` module, and that listeners do not directly access internal repositories or entities. A public Java package name does not mean Spring Modulith boundaries automatically allow every dependency.

## 17. Observability from creation through processing

Observability should distinguish at least three signals:

1. **Event constructed:** a valid object was created in the `orders` module; it may still be data inside an uncommitted transaction.
2. **Event published:** `publishEvent` was called; after-commit consumers may not have finished yet.
3. **Listener completed:** the consumer processed successfully and publication status was recorded if the registry is in use.

Example application-defined log lines:

~~~text
event=OrderPlaced eventId=E-1 orderId=O-1 stage=CREATED
event=OrderPlaced eventId=E-1 orderId=O-1 stage=PUBLISHED
event=OrderPlaced eventId=E-1 listener=notifications stage=COMPLETED
event=OrderPlaced eventId=E-1 listener=loyalty stage=FAILED attempt=1
~~~

This is not a built-in Spring Modulith log format. `CREATED` or `PUBLISHED` in logs also **does not mean the transaction has committed**. In production, clearly log `orderId`, `eventId`, event type, listener, timestamp, status, and errors according to policies that avoid exposing sensitive data.

When high reliability is required, monitor incomplete publications, processing duration, retry counts, and deserialization errors when recovering older events. The Event Publication Registry helps track event delivery when persistence and recovery are configured; dashboards and alerts still require application-level setup.

## 18. Checklist before emitting a new event

| Question | Expected answer |
| --- | --- |
| What happened does the event describe? | Clear name and semantics of the business fact. |
| Which module owns it? | The module that establishes the fact, not a downstream consumer module. |
| When must the event NOT be created? | Validation failure, rejected business logic, or no valid state change. |
| Is the data finalized? | Payload contains appropriate ID, timestamp, and historical values. |
| Is the payload immutable? | No mutable entities exposed; defensive copying where needed. |
| What operations are in the transaction? | Data persistence and publication align with the intended transaction boundary. |
| Does the listener need after-commit? | Choose `@ApplicationModuleListener` or an appropriate transactional listener. |
| Is there a stable eventId? | Present when needed for tracing/retries/idempotency; replays keep the same ID. |
| Is there private data or an oversized payload? | Minimize payload and control retention/access. |
| Is recovery required? | Configure the publication registry/persistence and replay strategy. |
| Can consumers tolerate redelivery? | Have an idempotency key and logic suited to the side effect. |
| Are there tests? | Constructor, publisher, rollback, consumer, replay, and module boundaries. |

## 19. Hands-on exercise: emitting OrderPlaced at the right time

Build the `orders` and `notifications` modules for the following requirement:

**Business rule:** A customer places an order totaling `550000 VND`. The `orders` module accepts the order only when all line items are valid. `notifications` must send a confirmation **only after the order commits**.

Implementation requirements:

1. Define `OrderPlaced(eventId, orderId, occurredAt, currencyCode, totalAmount)` as an immutable record with clear invariants.
2. In `OrderService.placeOrder` annotated with `@Transactional`, validate the order, save it, construct `OrderPlaced` from the finalized total, and publish it via `ApplicationEventPublisher`.
3. Place the event in the `orders` API, for example `orders.events` with `@NamedInterface("events")`.
4. Place the `@ApplicationModuleListener` for `notifications` inside the `notifications` module; do not import `orders.internal`.
5. Use `Clock.fixed(...)` in tests to prove `occurredAt` is captured at creation time and does not change when processed late.
6. Force order creation to fail after publish and roll back the transaction; verify the after-commit listener does not send a confirmation.
7. Simulate a listener failure after successfully sending the email; design idempotency for redelivery with the same `eventId`.
8. If the Event Publication Registry is enabled, inspect incomplete publications and run recovery using the configured mechanism.

**Questions to answer:** Why is `new OrderPlaced(...)` not `publishEvent(...)`? When a transaction rolls back, an event object may have been created in memory, so is the business event considered completed? Why must delivery retries keep the same `eventId`? If two duplicate HTTP requests create an order, is `eventId` enough to prevent creating two orders?

**Key takeaway:** Creating an event in Spring Modulith is the step of **capturing a business fact with immutable data** at the right module boundary and business moment. Turning an event object into reliable event delivery also involves publishing, committing, listeners, the registry, retries, and error handling. Designing the event properly from creation—in name, data, ID, timestamp, transaction alignment, and deduplication—helps modules communicate with low coupling, testability, and operational observability and recoverability.
