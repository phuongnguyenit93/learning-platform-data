# Event Example

Application events allow modules within the same Spring Modulith application to notify one another about a business event that has occurred. The emitting module publishes only the required data via an event contract; receiving modules register listeners and react according to their own responsibilities. This communication style reduces direct coupling between modules and lets each module own its own data and business rules.

This article builds an end-to-end example: the `orders` module creates an order and emits `OrderPlaced`; the `inventory` module receives the event after the order-creation transaction commits and reserves stock. The example illustrates the contract, publisher, listeners, transactions, idempotency, testing, and operational observability points.

## 1. Problem statement and module boundaries

Suppose an e-commerce application has two modules:

- **Orders:** manages orders, order lines, pricing, and order status.
- **Inventory:** manages stock, reservations, and stock-allocation rules.

When a customer places an order, Orders must notify Inventory to reserve the corresponding quantities. Orders should not access Inventory's internal repositories or database tables. Likewise, Inventory does not need to know how Orders constructs entities or calculates totals.

Business flow:

1. Orders validates the request and creates the order in the `PENDING_INVENTORY` status.
2. Orders persists the order within a transaction and publishes `OrderPlaced`.
3. The Orders transaction commits.
4. Inventory's listener receives the event and requests stock reservation in its own transaction.
5. Inventory emits `InventoryReserved` or `InventoryRejected` based on the business outcome.
6. Orders receives the outcome and transitions the order status accordingly.

```mermaid
sequenceDiagram
    participant Client
    participant O as Orders module
    participant DB1 as Orders database
    participant I as Inventory module
    participant DB2 as Inventory database
    Client->>O: Place order
    O->>DB1: Save order (PENDING_INVENTORY)
    O->>O: Publish OrderPlaced
    O->>DB1: Commit
    Note over O,I: Listener is triggered after commit
    O-->>I: OrderPlaced
    I->>DB2: Reserve stock in local transaction
    I-->>O: InventoryReserved / InventoryRejected
```

The order can remain in a pending state for a brief period. This is a business state explicitly designed to represent eventual consistency between the two modules.

## 2. Designing the event contract

An event should describe what happened, use immutable data, and include only the information consumers need. Example:

```java
package com.example.orders.events;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

public record OrderPlaced(
    UUID eventId,
    UUID orderId,
    String orderNumber,
    Instant occurredAt,
    List<OrderLineData> lines
) {
    public OrderPlaced {
        lines = List.copyOf(lines);
    }
}

public record OrderLineData(
    UUID productId,
    int quantity,
    BigDecimal unitPrice
) {}
```

Each field serves a clear purpose:

| Field | Meaning |
|---|---|
| `eventId` | Unique identifier of the event emission; stays the same on retry or replay |
| `orderId` | Order identifier in the Orders module |
| `orderNumber` | Order code usable in logs or operational support |
| `occurredAt` | Timestamp when the event occurred in UTC |
| `lines` | Snapshot of line items Inventory needs to reserve stock |
| `productId` | Product identifier managed by Inventory |
| `quantity` | Quantity requested to reserve |
| `unitPrice` | Price at order placement time if consumers need it for their business logic |

Include `unitPrice` in the event only if consumers genuinely need it. Inventory typically needs only product ID and quantity; keeping payloads small reduces coupling and avoids exposing unnecessary data.

Never place JPA entities, Hibernate proxies, repositories, `EntityManager`, HTTP requests, or `SecurityContext` inside an event. Those objects are tied to runtime or persistence lifecycles and can leak data outside the contract. An event is a data snapshot at the moment a business fact occurred, not a reference to an object that may continue mutating.

## 3. Creating an event from domain state

A factory method can live on the event itself or in an application-layer mapper. Factory example:

```java
public static OrderPlaced from(Order order, Instant occurredAt) {
    var lines = order.lines().stream()
        .map(line -> new OrderLineData(
            line.productId(),
            line.quantity(),
            line.unitPrice()
        ))
        .toList();

    return new OrderPlaced(
        UUID.randomUUID(),
        order.id(),
        order.number(),
        occurredAt,
        lines
    );
}
```

This is an illustrative factory body; in real code, place the method in the appropriate class and inject a `Clock` if time needs to be controlled in tests. If the event is persisted in an outbox or publication store, the event ID must be generated once and saved with the event. Never generate a new ID on every dispatcher retry.

## 4. Publishing the event in an application service

Spring provides `ApplicationEventPublisher` to publish application events. The Orders module invokes the publisher after completing domain changes inside a transaction:

```java
package com.example.orders;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderManagement {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    OrderManagement(
        OrderRepository orders,
        ApplicationEventPublisher events,
        Clock clock
    ) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public UUID placeOrder(PlaceOrderCommand command) {
        Order order = Order.place(command);
        orders.save(order);

        events.publishEvent(OrderPlaced.from(order, clock.instant()));
        return order.id();
    }
}
```

Types like `Order`, `OrderRepository`, `PlaceOrderCommand`, and `Clock` represent application components. The example highlights the transaction boundary: the event is published while the order-creation transaction is active. When the listener actually executes depends on the listener type.

`publishEvent()` does not write the event to a broker by itself nor create a transaction. It sends the event into the application event infrastructure within the same application context. If there is no matching listener, the event is not automatically stored for later processing.

## 5. Processing after commit with `@TransactionalEventListener`

If a listener should run only when the source transaction commits, `@TransactionalEventListener` can be used. The default phase is `AFTER_COMMIT`:

```java
@Component
class InventoryOrderListener {

    private final InventoryReservationService reservations;

    InventoryOrderListener(InventoryReservationService reservations) {
        this.reservations = reservations;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPlaced event) {
        reservations.reserve(
            event.eventId(),
            event.orderId(),
            event.lines()
        );
    }
}
```

When the Orders transaction rolls back, the `AFTER_COMMIT` listener is not called for that transaction. Only upon successful commit does the listener execute Inventory's work.

A post-commit listener cannot roll back the already committed source transaction. If stock reservation fails, the order still exists; the system must record the failure and handle it via retries or by emitting an appropriate business outcome.

If the listener writes data, let the target service open its own transaction:

```java
@Service
class InventoryReservationService {

    @Transactional
    public void reserve(
        UUID sourceEventId,
        UUID orderId,
        List<OrderLineData> lines
    ) {
        // Check idempotency, verify stock, and create reservation.
    }
}
```

Do not rely on Orders' finished transaction to write Inventory data. The Inventory service owns its own transactions and invariants.

## 6. Using `@ApplicationModuleListener` in Spring Modulith

Spring Modulith provides `@ApplicationModuleListener` to express a module-boundary listener. This annotation is designed for asynchronous execution and a separate transaction according to the corresponding Spring Modulith/Spring Framework semantics. In common versions, it combines async execution, a post-commit transactional listener, and `REQUIRES_NEW` propagation.

Example:

```java
@Component
class InventoryOrderListener {

    private final InventoryReservationService reservations;

    InventoryOrderListener(InventoryReservationService reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        reservations.reserve(
            event.eventId(),
            event.orderId(),
            event.lines()
        );
    }
}
```

Choose one listener declaration approach suited to your requirements. Do not place both `@TransactionalEventListener` and `@ApplicationModuleListener` on the same method without understanding the meta-annotations and semantics of the version in use. Configure the executor, transaction manager, and persistence implementation appropriately.

With an async listener, the caller does not wait for completion and does not receive exceptions directly as in a synchronous call. If reliability across restarts is required, configure persistent Event Publication Registry storage and design the listener to be idempotent.

## 7. Keeping the consumer idempotent

Events can be redelivered after retries, restarts, or acknowledgment failures. Inventory must avoid creating two reservations for the same event. Processed event IDs can be persisted in an Inbox or guarded with an appropriate unique business key.

Illustrative repository interface:

```java
public interface ProcessedEventRepository {
    boolean insertIfAbsent(String consumerName, UUID eventId);
}
```

`insertIfAbsent` must be implemented using a unique constraint and an atomic database operation. Do not rely solely on `existsByEventId()` followed by `save()` without a constraint, because two concurrent workers can both pass the check.

Inside the Inventory transaction:

1. Attempt to insert `(consumerName, eventId)` into the Inbox.
2. If it already exists, exit as an already-processed duplicate.
3. If the insert succeeds, verify stock and create the reservation.
4. Commit both the Inbox entry and the reservation in the same transaction.

If reservation fails and the transaction rolls back, the Inbox entry rolls back as well, allowing the event to be retried. If the transaction committed yet the message is redelivered, the Inbox prevents duplicate business effects.

For two distinct events with identical payloads, Inventory must still process them according to business rules. Never use a payload hash as the unique identifier of an event.

## 8. Emitting outcome events from the Inventory module

After reserving stock, Inventory can emit an outcome event. Example:

```java
public record InventoryReserved(
    UUID eventId,
    UUID sourceEventId,
    UUID orderId,
    UUID reservationId,
    Instant occurredAt
) {}

public record InventoryRejected(
    UUID eventId,
    UUID sourceEventId,
    UUID orderId,
    String reasonCode,
    Instant occurredAt
) {}
```

`sourceEventId` links the outcome back to the original `OrderPlaced`. The outcome's `eventId` is its own ID because this is a new event. `reasonCode` should be a stable business code such as `INSUFFICIENT_STOCK`, not an arbitrary exception message.

The Inventory service can publish the outcome after updating state:

```java
@Transactional
public void reserve(UUID sourceEventId, UUID orderId, List<OrderLineData> lines) {
    // Idempotency and stock checks are performed within the transaction.

    Reservation reservation = inventory.reserve(orderId, lines);
    reservations.save(reservation);

    events.publishEvent(new InventoryReserved(
        UUID.randomUUID(),
        sourceEventId,
        orderId,
        reservation.id(),
        clock.instant()
    ));
}
```

If listeners must receive the outcome only after the Inventory transaction commits, listeners handling `InventoryReserved` should use `@TransactionalEventListener(AFTER_COMMIT)` or `@ApplicationModuleListener` as appropriate. For systems requiring durable publication, configure the registry/outbox so events are not lost between commit and dispatch.

## 9. Orders receiving outcomes and updating state

The Orders module owns the order state. It receives outcome events and performs valid state transitions:

```java
@Component
class InventoryResultListener {

    private final OrderResultService results;

    InventoryResultListener(OrderResultService results) {
        this.results = results;
    }

    @ApplicationModuleListener
    void on(InventoryReserved event) {
        results.markInventoryReserved(
            event.sourceEventId(),
            event.orderId(),
            event.reservationId()
        );
    }

    @ApplicationModuleListener
    void on(InventoryRejected event) {
        results.rejectForInventory(
            event.sourceEventId(),
            event.orderId(),
            event.reasonCode()
        );
    }
}
```

`OrderResultService` must check the current state and idempotency. For instance, an order already in `CANCELLED` should not transition back to `READY_FOR_PAYMENT` just because a late `InventoryReserved` event arrives. If an event is duplicated, state must not be mutated or trigger side effects again.

## 10. Order state diagram

Event-driven workflows need to model intermediate states explicitly:

```mermaid
stateDiagram-v2
    [*] --> PENDING_INVENTORY
    PENDING_INVENTORY --> READY_FOR_PAYMENT: InventoryReserved
    PENDING_INVENTORY --> REJECTED: InventoryRejected
    READY_FOR_PAYMENT --> PAID: PaymentAuthorized
    READY_FOR_PAYMENT --> CANCELLED: OrderCancelled
    PENDING_INVENTORY --> CANCELLED: OrderCancelled
```

Never assume all events arrive in order or only once. State transitions must reject invalid events, handle stale events per policy, and flag cases requiring reconciliation.

## 11. Testing emitted events

Spring Modulith provides test support for verifying cross-module events. `@ApplicationModuleTest` boots a module-scoped test context; `Scenario` triggers actions and waits for async events without `Thread.sleep()`.

```java
@ApplicationModuleTest
class OrdersEventTests {

    @Autowired
    Scenario scenario;

    @Autowired
    OrderManagement orders;

    @Test
    void publishesOrderPlaced() {
        UUID orderId = UUID.randomUUID();
        PlaceOrderCommand command = TestCommands.placeOrder(orderId);

        scenario.stimulate(() -> orders.placeOrder(command))
            .andWaitForEventOfType(OrderPlaced.class)
            .matching(event -> event.orderId().equals(orderId))
            .toArrive();
    }
}
```

This example illustrates Spring Modulith's Scenario API; command types and order creation details should match the application. Assertions can be added for event ID, timestamp, line item count, and other contract fields. `Scenario` is useful when waiting for events emitted by async listeners.

## 12. Testing transaction commit and rollback

Because events are published inside a transaction while `AFTER_COMMIT` listeners run only after commit, test both branches:

| Scenario | Expected outcome |
|---|---|
| Orders transaction commits | Inventory listener is triggered |
| Orders transaction rolls back | Post-commit listener does not run |
| Inventory succeeds | Reservation and Inbox commit together |
| Inventory fails | Reservation and Inbox roll back if incomplete |
| Outcome event emitted | Orders receives it after Inventory commits |
| Orders listener fails | Publication failure is observable and recoverable per configuration |

Rollback tests should explicitly roll back the source transaction and verify no reservation was created. Note: a test method annotated with `@Transactional` rolls back by default when finished, which can prevent `AFTER_COMMIT` listeners from running. When testing the commit branch, commit the test transaction explicitly or invoke the use case in its own transaction.

## 13. Testing module boundaries

Event contracts should reside in an API package published by the Orders module. Inventory depends only on that event contract and never imports internal entities or repositories from Orders.

Spring Modulith can verify module structure:

```java
class ModularityTests {

    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

This test verifies dependencies against the module structure recognized by Spring Modulith. It does not replace testing event semantics or serialization. Combine architecture tests with unit and integration tests for contracts.

## 14. Event Publication Registry and recovery

The Event Publication Registry tracks publications of application events to managed listeners. With an appropriate persistence implementation, the registry records publications and completion status so the application can identify unfinished publications.

In this example, verify that:

- `OrderPlaced` is recorded for the Inventory listener according to registry configuration.
- Successful listener execution marks the publication completed.
- Failed listener execution does not mistakenly mark the publication completed.
- Incomplete publications can be recovered via supported APIs.
- When a listener is invoked again, the Inbox prevents duplicate reservations.

The registry does not replace consumer idempotency and does not create a distributed transaction between Orders and Inventory. It tracks publications; each listener still executes within the local transaction of the receiving module.

Never update the registry's internal tables directly to handle failed publications. Use the recovery/resubmission API appropriate for your Spring Modulith version.

## 15. When is an Outbox or externalization needed?

The example above uses application events within a single application. If events need to be sent to an external broker, add an externalization adapter or outbox depending on reliability requirements.

A transactional outbox writes the event intent in the same transaction as Orders' changes. A dispatcher sends the event to the broker after commit. If the process stops after commit, the outbox retains the event for sending. If the broker received it yet confirmation was lost, the dispatcher may resend; consumers still need idempotency.

Do not confuse the Event Publication Registry with an outbox:

| Mechanism | Role |
|---|---|
| Application event | Communication within the application context |
| Event Publication Registry | Tracks publications to Spring Modulith listeners |
| Outbox | Persists outbound event/message intent atomically with the business transaction |
| Broker | Transports messages between processes/services |

Choose the mechanism based on actual topology. There is no need to add a broker if modules only communicate within the same modular monolith and operational requirements are met by application events and the registry.

## 16. Logging and observability

Logs should carry enough identifiers to trace a flow:

- `eventId` of the current event.
- `sourceEventId` or `causationId` to link back to the source event.
- `orderId` and `reservationId`.
- Module/listener name and processing outcome.
- `correlationId`, if present.
- Timestamp when the event occurred and when the listener completed.

Useful metrics include event counts by type, listener processing duration, incomplete publication counts, retry counts, duplicate counts, and elapsed time from `occurredAt` until order status updates.

Never log full payloads if they contain personal or sensitive data. Never use `orderId` or `eventId` as high-cardinality metric labels; use logs/traces for specific identifiers and metric labels for bounded values like event type, listener, or outcome.

## 17. Common mistakes

- **Publishing before saving changes:** listeners may observe events for a transaction that later rolls back.
- **Using entities as payloads:** brings along lazy loading, circular references, and persistence coupling.
- **Treating publish as processed:** `publishEvent()` does not prove listeners finished.
- **Swallowing exceptions in listeners:** publications may be treated as completed even though business work failed.
- **Lacking idempotency:** retries or redeliveries create duplicate reservations.
- **Arbitrarily sharing transactions across modules:** blurs ownership of invariants.
- **Not modeling pending states:** APIs report an order as complete before stock is reserved.
- **Relying on async events to return synchronous results:** callers cannot tell whether listeners finished.
- **Skipping rollback tests:** events or listeners run in the wrong phase undetected.
- **Not monitoring incomplete publications:** listener failures can linger unnoticed.

## 18. Event implementation checklist

- [ ] The event describes a business fact that has occurred.
- [ ] The contract is immutable, small, and contains no entities/runtime objects.
- [ ] Includes a stable event ID, timestamp, and required business IDs.
- [ ] The emitting module owns the source data and invariants.
- [ ] The event is published inside the appropriate transaction.
- [ ] The listener runs in the proper phase: synchronous, `AFTER_COMMIT`, or asynchronous module listener.
- [ ] The receiving module owns its own transaction and invariants.
- [ ] The consumer is idempotent under duplicate deliveries.
- [ ] Business outcomes are represented as distinct events.
- [ ] The state machine handles stale/duplicate events properly.
- [ ] Module boundaries are verified with architecture tests.
- [ ] Commit, rollback, async listeners, and publication recovery are tested.
- [ ] Logs, metrics, and alerts exist for event processing failures.
- [ ] Outbox/externalization is added when cross-process/broker communication is needed.

The `OrderPlaced` example shows how one module publishes a business change and another module reacts without accessing each other's internal data. In Spring Modulith, clear event contracts, in-transaction publishing, post-commit listeners, local transactions, and idempotency create a communication flow that is easy to test and recover. When scaling out to a broker is needed, externalization or an outbox can be added while preserving the business event's semantics.
