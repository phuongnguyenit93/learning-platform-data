# Rich Events in Spring Modulith Application Events Design

## 1. What is a rich event?

In Spring Modulith's modular architecture, a module can notify other modules of business events via **Spring application events**. For example, the Orders module publishes `OrderPlaced`, while the Notifications, Loyalty, and Reporting modules each decide how to react.

A **rich event** contains not only the business object's identifier, but also carries **a meaningful set of data captured at the time the event occurred**, enough for intended consumers to perform most of their work without calling back into the publishing module.

Two forms of an event for the same fact:

~~~java
// Thin event: indicates which order was created.
public record OrderPlaced(UUID orderId) {}

// Rich event: includes a snapshot of the necessary information.
public record OrderPlacedDetails(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        String currency,
        BigDecimal total,
        List<OrderItemSnapshot> items
) {}
~~~

Both can be **application events** if published via `ApplicationEventPublisher`. The difference lies in **data contract design**: a thin event forces listeners to query for extra details when needed; a rich event pushes a defined set of information to consumers right inside the event message.

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, this lesson focuses on deciding **what data an event should carry** to protect business boundaries, limit coupling, support post-commit processing, and maintain retryability, testability, and observability of event delivery.

> “Rich” does not mean “containing the entire entity.” A good event provides **sufficient, intentional, and stable information** for a business fact.

## 2. Example: what information does the notifications module need?

Suppose a customer places an order with two products. After the order is successfully created:

- `notifications` sends a confirmation email with product names, quantities, and total amount.
- `loyalty` calculates points based on the eligible amount.
- `reporting` updates revenue statistics by order placement time.

If the event only carries `orderId`, each listener may have to call `orders`' order-lookup API.

~~~mermaid
flowchart LR
    O["orders<br/>OrderPlaced(orderId)"] --> E(("Event"))
    E --> N["notifications"]
    E --> L["loyalty"]
    E --> R["reporting"]
    N -. "getOrder(orderId)" .-> O
    L -. "getOrder(orderId)" .-> O
    R -. "getOrder(orderId)" .-> O
~~~

Those lookup calls are not necessarily wrong, but they carry several consequences: consumers depend on the lookup API's response time, must handle transient API failures, and may read **the order state at processing time**, which differs from the state when the event occurred.

If the event carries an appropriate data snapshot, listeners can operate more independently:

~~~mermaid
flowchart LR
    O["orders<br/>OrderPlaced with snapshot"] --> E(("Event"))
    E --> N["notifications<br/>Build email content"]
    E --> L["loyalty<br/>Calculate points"]
    E --> R["reporting<br/>Record metrics"]
~~~

The goal is not to eliminate every inter-module call. The goal is to **deliver the right facts of the event so consumers can run their business logic at the appropriate time**.

## 3. Distinguishing thin events and rich events

| Criterion | Thin event | Rich event |
| --- | --- | --- |
| Payload | Usually only contains `orderId`, `eventId`, timestamp. | Also includes snapshots of facts needed by consumers. |
| Listener work | Often must call query APIs for extra details. | Can process from the payload without querying back. |
| Runtime dependency | May depend on the publisher's query availability. | Reduces runtime query coupling, increases data contract coupling. |
| Historical accuracy | Reading current data may differ from event time. | Can preserve exact values as of event time. |
| Size | Usually small. | Can be larger; needs control. |
| Contract changes | Fewer fields; generally easier to maintain. | More fields; requires disciplined compatibility management. |
| Privacy | Lower risk of carrying unnecessary data. | Must weigh personal data and sensitive information. |
| Publication storage/replay | Usually lighter. | Must consider serialization, storage footprint, and reading old events. |

An event is not automatically better just because it has more fields. Evaluate who consumes it, when it is consumed, whether the data mutates, and how reliable event delivery needs to be.

## 4. Two kinds of information in a rich event: identifiers and snapshots

### 4.1. Identifiers for correlation and deduplication

An event typically needs keys to tie it to the business flow:

- **`eventId`**: stable identifier of the *event occurrence*, supporting logging, reconciliation, and idempotency. If the system replays the same event, it must keep the same `eventId`.
- **`orderId`**: order identifier; may appear across multiple events such as `OrderPlaced`, `OrderConfirmed`, and `OrderCancelled`.
- **`occurredAt`**: timestamp when the business fact was recorded, distinct from when a consumer receives or processes the event.
- **Aggregate version** (if needed): helps consumers distinguish the order of state changes on the same object.

Not every system needs all of these fields. For example, for a once-per-order event like `OrderPlaced`, `orderId` may be a sufficient business idempotency key for a consumer that creates a single record. However, when one order can have multiple valid events of the same type, `orderId` alone cannot distinguish occurrences.

### 4.2. Snapshots for facts true at publication time

An event snapshot should reflect **values confirmed by business logic** at publication time, such as:

- Product code and name **at the time of purchase**.
- Finalized quantities and unit prices.
- Currency and total amount calculated under business rules.
- Applied discount/tax policies if consumers need exact calculations.
- Order placement timestamp for period-based reporting.

If product prices change afterward, confirmation emails or historical reports must still use the finalized price, not the current catalog list price.

Conversely, data used purely to display a user's current profile may be better fetched via a public API when needed. Depending on the goal, **snapshots and references can coexist** in one event.

## 5. Designing an immutable record in Java

The `OrderPlaced` contract example provides the finalized data of an order. Here, `items` is a collection of immutable elements containing no JPA entities.

~~~java
package com.example.shop.orders.events;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        String currencyCode,
        BigDecimal totalAmount,
        List<OrderItemSnapshot> items
) {
    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
        Objects.requireNonNull(currencyCode, "currencyCode");
        Objects.requireNonNull(totalAmount, "totalAmount");
        Objects.requireNonNull(items, "items");

        if (currencyCode.isBlank()) {
            throw new IllegalArgumentException("currencyCode is blank");
        }
        if (totalAmount.signum() < 0) {
            throw new IllegalArgumentException("totalAmount is negative");
        }
        items = List.copyOf(items);
    }
}
~~~

A snapshot element can be declared independently:

~~~java
package com.example.shop.orders.events;

import java.math.BigDecimal;
import java.util.Objects;

public record OrderItemSnapshot(
        String sku,
        String productNameAtPurchase,
        int quantity,
        BigDecimal unitPrice
) {
    public OrderItemSnapshot {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(productNameAtPurchase, "productNameAtPurchase");
        Objects.requireNonNull(unitPrice, "unitPrice");

        if (sku.isBlank() || productNameAtPurchase.isBlank()) {
            throw new IllegalArgumentException("Missing product identity");
        }
        if (quantity <= 0 || unitPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid quantity or price");
        }
    }
}
~~~

Points to note:

1. A `record` automatically generates `final` fields and accessors, but **does not automatically copy mutable objects** passed into it.
2. `List.copyOf(items)` produces a list whose structure cannot be modified via the event's accessor; the `OrderItemSnapshot` elements are also records holding immutable types.
3. `BigDecimal`, `UUID`, `Instant`, and `String` are suitable for immutable data in this example.
4. The condition `totalAmount >= 0` is an illustrative policy. Refunds, price adjustments, or other event types need invariants appropriate to themselves.
5. Validating that **the total matches line items** must account for discounts, shipping fees, taxes, and rounding rules; do not implicitly enforce `sum(quantity * unitPrice) == totalAmount` for every order.

### Why not pass the entire entity?

Do not define:

~~~java
// Do not use a live entity as a shared payload across modules.
public record OrderPlaced(OrderJpaEntity order) {}
~~~

An `OrderJpaEntity` may contain lazy collections, bidirectional relationships, mutable state, and ORM details. When a listener runs **after commit** or **asynchronously**, the original persistence session may already be closed; reading a lazy property risks errors. At the same time, consumers become coupled to the internal structure of the `orders` module.

An event built with records/snapshots creates an **explicit data contract**, easy to test and easy to evaluate for serializability and persistence.

## 6. Placing the event contract in the publishing module

In Spring Modulith, each module should own the events that describe the business facts it establishes:

~~~text
com.example.shop
├── orders/
│   ├── events/
│   │   ├── package-info.java
│   │   ├── OrderPlaced.java
│   │   └── OrderItemSnapshot.java
│   └── internal/
│       ├── OrderService.java
│       ├── OrderRepository.java
│       └── OrderJpaEntity.java
├── notifications/
│   └── internal/
│       └── OrderPlacedListener.java
├── loyalty/
│   └── internal/
│       └── OrderPointsListener.java
└── reporting/
    └── internal/
        └── OrderRevenueListener.java
~~~

You can expose the event package via a named interface:

~~~java
// orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

And declare allowed consumer dependencies:

~~~java
// notifications/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.example.shop.notifications;
~~~

Then `notifications` depends on `OrderPlaced` and `OrderItemSnapshot`, **without importing** `orders.internal.OrderRepository`. This is a primary architectural benefit of rich events: reducing the need to create back-query paths merely for post-business notifications.

However, rich events **increase coupling to the public schema**. Changing `OrderItemSnapshot` without considering listeners still impacts modules. Expand the contract only when there is a clear consumption requirement.

## 7. Capturing the snapshot when business logic completes

The publisher should build the event from **business-confirmed data**, typically inside the publishing module's transaction.

~~~java
package com.example.shop.orders.internal;

import com.example.shop.orders.events.OrderItemSnapshot;
import com.example.shop.orders.events.OrderPlaced;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderService(OrderRepository orders,
                        ApplicationEventPublisher publisher,
                        Clock clock) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public UUID placeOrder(PlaceOrderCommand command) {
        Order order = Order.createFrom(command);
        orders.save(order);

        var itemSnapshots = order.lines().stream()
                .map(line -> new OrderItemSnapshot(
                        line.sku(),
                        line.nameAtPurchase(),
                        line.quantity(),
                        line.unitPrice()
                ))
                .toList();

        var event = new OrderPlaced(
                UUID.randomUUID(),
                order.id(),
                clock.instant(),
                order.currencyCode(),
                order.totalAmount(),
                itemSnapshots
        );

        publisher.publishEvent(event);
        return order.id();
    }
}
~~~

`Order`, `OrderRepository`, and `PlaceOrderCommand` are illustrative domain types; in a real application, they, ID generation rules, and an appropriate `Clock` bean must be defined. The pattern here is:

- The `orders` module decides when `OrderPlaced` is valid.
- The publisher captures `itemSnapshots` **while the required business data is available**.
- The snapshot is created before the event leaves the transaction and before asynchronous listeners run.
- Consumers do not need to access `orders` entities to retrieve purchase-time prices and quantities.

### An important point about publication timing

Calling `publishEvent(event)` inside a transaction **does not mean the event is only delivered after commit to every type of listener**. A default synchronous `@EventListener` may receive it immediately before commit.

For post-commit business handling, Spring offers `@TransactionalEventListener(phase = AFTER_COMMIT)`, while Spring Modulith provides `@ApplicationModuleListener` to support post-commit, asynchronous listeners in their own transaction.

If the order-placement transaction rolls back, post-commit listeners should not execute side effects for an order that was not created. The choice of listener and transaction must match the fact the event expresses.

## 8. How consumers use a rich event

### 8.1. Building an email from the snapshot

~~~java
package com.example.shop.notifications.internal;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmationListener {

    private final ConfirmationSender sender;

    OrderConfirmationListener(ConfirmationSender sender) {
        this.sender = sender;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        sender.sendOrderSummary(
                event.eventId(),
                event.orderId(),
                event.currencyCode(),
                event.totalAmount(),
                event.items()
        );
    }
}
~~~

The example intentionally omits the customer's email address from `OrderPlaced`. In a real application, decide how to obtain the recipient address: use an address snapshot if the business requires guaranteeing the recipient as of order placement while meeting security requirements, or use an appropriate public API to look it up at send time. That decision is separate from providing a pricing snapshot.

Especially when emails may be sent multiple times due to retries, `ConfirmationSender` needs a way to prevent duplicate sends using `eventId` or an appropriate business key.

### 8.2. Updating revenue figures

~~~java
package com.example.shop.reporting.internal;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class RevenueProjectionListener {

    private final RevenueProjection projection;

    RevenueProjectionListener(RevenueProjection projection) {
        this.projection = projection;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        projection.recordOrder(
                event.eventId(),
                event.orderId(),
                event.occurredAt(),
                event.currencyCode(),
                event.totalAmount()
        );
    }
}
~~~

The `reporting` module does not need to read current product prices. It can record the finalized amount from the event while clearly distinguishing **order placement time** from **projection update time**.

Note that an official revenue report may need to rely on a **payment succeeded** event rather than **order created**. This example only fits an “ordered value” metric. The event name must reflect the exact metric definition.

## 9. When should a field be added to a rich event?

Do not add data just because the system already has it on an entity. Each new field should answer at least one concrete question:

1. **Which consumer uses it?** If there is no consumer or actual need yet, keep the payload small.
2. **Is the state at occurrence time required?** Sale price, finalized tax, and product name at purchase are typically historical data.
3. **Can consumers fetch the data via a public API?** If fetching later is still accurate and does not create excessive operational coupling, a reference may suffice.
4. **Does the data change frequently?** Continuously updated values may not make sense as a snapshot inside an occurred event.
5. **Is the data sensitive?** Email, address, phone number, payment info, or health data require defined purpose, usage scope, retention period, and protection measures.
6. **What are the size and serialization characteristics?** Lists of thousands of rows or attachments should not be shoved into an event solely for convenience.
7. **Does the field expose internals?** Do not put `OrderJpaEntity`, `EntityManager`, ORM state, or endpoint-specific DTOs into an event contract.
8. **Can the contract be evolved safely?** Account for listeners on different versions and publications awaiting replay.

Example classification table:

| Proposed field | Include? | Reason |
| --- | --- | --- |
| `eventId` | Usually yes if tracking/deduplication is needed. | Identifies the event occurrence. |
| `orderId` | Yes. | Core business identifier. |
| `totalAmount`, `currencyCode` | Yes when consumers need the finalized price. | Accurately captures historical values. |
| `items` with sku, quantity, unitPrice | Yes when emails/invoices/projections need line details. | Reduces back-queries and preserves the snapshot. |
| `JpaOrderEntity` | No. | Leaks implementation, is mutable, and may depend on a session. |
| `customerPasswordHash` | No. | Unrelated to the event and highly sensitive. |
| Full `shippingAddress` | Only when truly needed, with appropriate safeguards. | Personal data carries risk when persisted/replayed. |
| Invoice PDF as byte[] | Usually avoid; use a controlled storage reference. | Large payload, hard to operate, costly to store. |

## 10. Rich events, privacy, and sensitivity

An application event can be delivered to **multiple listeners**. If a snapshot includes unnecessary personal information, every consumer authorized to receive the event gains access to that data.

Example event containing:

~~~text
OrderPlaced(
  orderId,
  customerEmail,
  fullShippingAddress,
  paymentCardNumber,
  orderItems,
  totalAmount
)
~~~

This is a dangerous contract: `loyalty` and `reporting` might only need `orderId` and `totalAmount`, yet they also see addresses and card data.

The right approach is **data minimization**:

- Never include full payment card details or authentication secrets in events.
- Include personal data only when there is a clear business purpose and usage authorization.
- If consumer groups have very different data needs, consider **events with distinct semantics** or separate controlled contracts/access flows.
- Design retention, logging, access, and data policies in the Event Publication Registry if payloads are stored for retries.
- Do not log entire rich payloads just for debugging; prefer `eventId`, `orderId`, event type, and processing status.

Note that adding multiple separate events solely for access control requires care: events must still represent meaningful facts or well-designed integration events, avoiding inconsistent variants of the same transaction.

## 11. Payload size and performance

A small ID-only event is cheap to construct and easy to pass through Spring's event mechanism. A rich event can increase:

- Memory allocated to build and hold the snapshot.
- Serialization/deserialization work when publication persistence is configured.
- Registry storage footprint when there are many listeners or backlogged publications.
- Compatibility complexity when events are replayed from previously stored data.
- Log volume if the application accidentally logs entire payloads.

**There is no single fixed size limit** suited to every Spring Modulith application. The choice depends on event volume, consumer count, storage backend, retention policy, and system recovery requirements.

Recommended practices:

1. Measure the serialized event size using the intended serializer/backend.
2. Measure publication volume under normal and peak loads.
3. Determine data growth when a backlog builds up due to failing listeners.
4. Do not pack images, PDFs, large byte arrays, or unbounded lists into events; use references with controlled access and lifecycle.
5. Set sensible business limits on lists inside events and decide how abnormally large orders should be handled.
6. Test both performance and compatibility when changing schemas.

If an event must be exported to an external message broker, it must also follow the receiving platform's limits and conventions. **A rich Spring application event does not automatically become an integration event**, nor does it inherently provide a stable wire format for external systems.

## 12. Event Publication Registry, replay, and schema compatibility

Spring Modulith supports the **Event Publication Registry** to track event delivery to transactional event listeners. When a persistence mechanism is configured, the registry can store pending publications and record when consumers finish processing them.

A rich event increases the value of this mechanism because the payload holds enough snapshot data for consumers to reprocess even if source state has changed. However, it also raises the bar for reading stored data.

~~~mermaid
sequenceDiagram
    autonumber
    participant O as orders
    participant R as Publication Registry
    participant N as notifications
    participant DB as Consumer DB

    O->>O: Create OrderPlaced with snapshot
    O->>R: Record publication when persistence is configured
    O->>O: Commit order
    R-->>N: Deliver event after commit
    N->>DB: Record processing and apply side effect
    alt Consumer succeeds
        N-->>R: Publication completed
    else Consumer fails
        Note over R: Publication remains incomplete
        R-->>N: Replay via recovery mechanism
    end
~~~

The diagram illustrates the logical flow, not every mandatory internal call of each Spring Modulith version. Publication persistence and recovery capabilities depend on the backend, configuration, and how recovery is implemented.

### Issues when changing schemas

Suppose the first version of the event is:

~~~java
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        BigDecimal totalAmount
) {}
~~~

A later version replaces `totalAmount` with `paymentSummary`, which has a completely different structure. If publications from the old version are still in the registry, the new application may fail to read the payload, depending on how the serializer and persistence behave.

Handling strategies to consider:

- Prefer changes compatible with stored data and existing listeners.
- Do not change the semantics of an existing field while keeping the same name.
- Use explicit contract versioning for breaking changes, such as a new event name `OrderPlacedV2` or a governed versioning mechanism.
- Inspect pending publications before deploying and prepare a migration/legacy-schema reading strategy when needed.
- Test serialization/deserialization and replay against contract data from earlier versions.
- Keep `eventId` stable when replaying the same event; do not generate a new ID per retry attempt.

Adding an optional field is not always automatically safe for every serializer. Verify with the application's actual serializer configuration, especially for Java records and persisted event publications.

## 13. Consumer idempotency: an unavoidable responsibility

Rich events reduce consumer back-queries, **but do not prevent duplicate event delivery**. What can happen:

1. The listener awards points successfully.
2. The application stops before the registry marks processing complete.
3. The event is replayed.
4. The listener awards points a second time if idempotency is missing.

A deduplication table can store the key pair:

~~~sql
CREATE TABLE consumed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(36) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Safe usage requires placing the mark-as-processed operation **in the same transaction** as the consumer's business data update, when both share the same database/transaction manager. Inserting the unique key must be handled **atomically** so two concurrent workers cannot both pass an `exists -> insert` check.

For external side effects outside the database, such as emails or webhooks, database transactions alone cannot guarantee exactly-once execution. Leverage the external service's idempotency key if available, or build an appropriate dispatch and reconciliation workflow.

The rule can be outlined as:

~~~text
On OrderPlaced(event):
  1. Check/record unique (consumer, eventId) using an atomic mechanism.
  2. Apply business data changes within the appropriate transaction.
  3. After success, let the publication mechanism mark the listener complete.
  4. On retry with the same eventId, recognize it was processed and skip duplicate side effects.
~~~

**Note:** the flow above illustrates one pattern for same-database side effects; marking “consumed” too early and then failing on an external side effect can prevent proper retries. Design state and update ordering according to the nature of each integration.

## 14. Testing rich event design

Tests should go beyond asserting that “`publishEvent` was called.”

### 14.1. Testing whether the snapshot reflects the right point in time

Create an order with finalized prices, publish the event, and then change the product name/price in the catalog. Verify that `OrderPlaced` still holds the information **as of order placement time**.

Example test for list immutability:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderPlacedContractTest {

    @Test
    void eventKeepsIndependentSnapshotOfItems() {
        var originalItems = new ArrayList<OrderItemSnapshot>();
        originalItems.add(new OrderItemSnapshot(
                "SKU-1", "Cotton shirt", 2, new BigDecimal("150000")
        ));

        var event = new OrderPlaced(
                UUID.randomUUID(),
                UUID.randomUUID(),
                Instant.parse("2026-01-01T00:00:00Z"),
                "VND",
                new BigDecimal("300000"),
                originalItems
        );

        originalItems.clear();

        assertEquals(1, event.items().size());
        assertThrows(
                UnsupportedOperationException.class,
                () -> event.items().clear()
        );
    }
}
~~~

The example assumes the test resides in the same package as the contract records or has imported `OrderPlaced` and `OrderItemSnapshot`. The focus is verifying that `List.copyOf` prevents mutating the list via an external reference.

### 14.2. Module-level publisher tests

Spring Modulith provides `@ApplicationModuleTest` and `PublishedEvents` to observe published events. Verify that a valid order-creation action produces `OrderPlaced` with **the exact `orderId`, total amount, currency, and line items**; also verify that a transaction rollback produces no post-commit side effects.

### 14.3. Testing that consumers do not call internal APIs

Use mocks or test doubles for consuming services to verify listeners can build emails or projections from the event. Verify architecture with `ApplicationModules.of(ShopApplication.class).verify()` to catch listener modules depending directly on a publisher's internal package.

### 14.4. Testing replay and version upgrades

Keep serialized fixtures of the old event schema, then verify the new application version reads and processes them according to the compatibility plan. Deliver the same `eventId` twice to verify consumers do not duplicate side effects. When using the registry, test the recovery path with real persistence rather than only calling listener methods directly.

## 15. Monitoring rich events in operations

Rich events provide plenty of diagnostic data, yet you should not log the entire payload by default. A balanced set of observability fields:

| Log/metric field | How it is used |
| --- | --- |
| `eventType`, `eventId` | Trace a single event across publisher and consumers. |
| `aggregateId` / `orderId` | Correlate the event with the business object. |
| `occurredAt`, `processedAt` | Measure latency from occurrence to processing. |
| `listener`, `attempt` | Identify which consumer failed and how many attempts occurred. |
| `publicationStatus` | Track incomplete/completed publication states. |
| `payloadVersion`, `payloadSize` | Spot compatibility risks or abnormal payload growth. |

Example application-designed logs:

~~~text
event=OrderPlaced eventId=99b... orderId=41c... payloadVersion=1 listener=notifications attempt=1 status=FAILED
event=OrderPlaced eventId=99b... orderId=41c... payloadVersion=1 listener=notifications attempt=2 status=COMPLETED
event=OrderPlaced eventId=99b... orderId=41c... payloadVersion=1 listener=reporting attempt=1 status=COMPLETED
~~~

These log lines are illustrative examples, not Spring Modulith's default format. Logging, metrics, tracing, and registry monitoring must be configured accordingly. Do not log addresses, payment info, or full item lists unless there is a controlled operational need.

## 16. Common design mistakes

### 16.1. Turning a rich event into a full copy of the aggregate

~~~java
public record OrderPlaced(Order order) {}
~~~

**Problem:** leaks the internal model, propagates entity changes, and harms serialization and asynchronous listener operations.

**Improvement:** use an immutable snapshot DTO, selecting only fields needed for the contract.

### 16.2. Too little snapshot, still requiring back-queries for historical data

`OrderPlaced(orderId)` forces emails to query current prices, resulting in emails showing the wrong total after a price list update.

**Improvement:** include the **finalized** total and line-item details in the event if consumers require this historical data.

### 16.3. Too much snapshot, increasing data risk

Putting full addresses, customer profiles, payment tokens, and internal attributes into a shared event for multiple consumers.

**Improvement:** analyze each consumer's requirements and include only genuinely needed data; apply safeguards, access control, and retention policies when personal data is present.

### 16.4. Turning an event into a command with instructions for consumers

~~~java
public record OrderPlaced(
        UUID orderId,
        boolean sendEmail,
        boolean awardPoints,
        boolean updateReport
) {}
~~~

**Problem:** the publisher is deciding other modules' internal work, eroding responsibility boundaries.

**Improvement:** keep events focused on describing business facts; `notifications`, `loyalty`, and `reporting` each decide their own reaction policies.

### 16.5. Ignoring schema changes for persisted publications

Changing the payload type prevents pending legacy publications from deserializing on replay.

**Improvement:** test compatibility with the actual serializer and prepare a versioning/migration plan before rollout.

### 16.6. Assuming a snapshot guarantees exactly-once processing

A snapshot reduces reliance on source data, but events can still be delivered multiple times or a listener can fail after applying a side effect.

**Improvement:** combine appropriate registry/recovery, consumer transactions, idempotency, and observability.

## 17. Decision workflow: thin vs. rich event

~~~mermaid
flowchart TD
    A["Start from a business event"] --> B{"Do consumers need facts at exact occurrence time?"}
    B -->|"Yes"| C["Choose an immutable snapshot for historical facts"]
    B -->|"No"| D{"Is there a public API to query safely when processing?"}
    D -->|"Yes"| E["An ID/reference may suffice"]
    D -->|"No, or operational dependency is too high"| F["Consider adding purposeful fields to the event"]
    C --> G{"Is the payload sensitive/too large/hard to version?"}
    F --> G
    E --> H["Confirm consumers and required consistency level"]
    G -->|"Yes"| I["Trim data, split contracts, or use controlled references"]
    G -->|"No"| H
    I --> H
    H --> J["Test publishing, consuming, retries, replay, and observability"]
~~~

A practical approach is to start with **the minimal payload that satisfies the use case**, then add fields based on clear requirements and compatibility cost assessments. Do not pick thin or rich events because of trends; choose based on **business semantics, when data is needed, and desired consumer independence**.

## 18. Practice exercise: confirmation email and revenue report

Design the processing flow for an order with two products:

- `SKU-A`: 2 items, unit price `150000 VND`.
- `SKU-B`: 1 item, unit price `250000 VND`.
- Finalized total (excluding discounts/taxes/fees in this exercise): `550000 VND`.

Requirements:

1. Design `OrderPlaced` with `eventId`, `orderId`, `occurredAt`, `currencyCode`, `totalAmount`, and two `OrderItemSnapshot` items.
2. The publisher in `orders.internal` builds the snapshot from finalized values and publishes within the order-creation transaction.
3. The `notifications` listener generates confirmation content from the snapshot without importing `OrderRepository`.
4. The `reporting` listener records revenue by `occurredAt`, deduplicating when the same `eventId` is processed multiple times.
5. Simulate changing catalog prices after the order is created; verify the email and report still use the finalized prices.
6. Simulate a listener failure and replay via the configured recovery mechanism; verify recorded data is not duplicated.
7. Try adding a `discountAmount` field to the contract; evaluate the impact on consumers and on reading old persisted publications.

**Self-check questions:** If emails need a recipient address while reporting does not, should the address go into the shared event? When is querying via a separate API acceptable, and when is a snapshot required? If events are persisted for replay, how will you test schema changes?

**Key takeaway:** Rich events enable Spring Modulith consumers to process a business fact from an **immutable snapshot**, reducing back-query dependencies and preserving historical accuracy. In return, a larger contract must be governed for size, sensitive information, versioning, and replayability. For post-commit communication, combine `@ApplicationModuleListener`, the Event Publication Registry when delivery state must be persisted, recovery, idempotency, testing, and observability to achieve appropriate reliability.
