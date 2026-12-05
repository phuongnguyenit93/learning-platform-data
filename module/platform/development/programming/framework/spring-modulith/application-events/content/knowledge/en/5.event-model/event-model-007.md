# Event Payloads in Spring Modulith

## 1. What Is a Payload and Why Does Its Design Matter?

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events let a publishing module announce a business fact without knowing which modules will handle it. For example, the `orders` module publishes `OrderPlaced`; `notifications` sends an email and `reporting` updates reports. Receiving modules only need to understand **the event's data contract**.

The **payload** is the data carried by an event. It describes *what happened*, *which business entity was affected*, and *the minimum information needed for receivers to react accurately*. A well-designed payload reduces coupling between modules and supports post-commit processing, publication tracking, retries, and testing. A poorly designed payload can expose entities, force listeners to depend on the publisher's transaction state, or make persisted legacy events impossible to recover after code changes.

Example event:

```json
{
  "eventId": "c56c44f5-4bdb-4e85-b31e-e08cbcc5193e",
  "orderId": "588fa778-c3a6-4fb0-a93d-4c9af16c399a",
  "orderVersion": 1,
  "occurredAt": "2026-11-25T08:00:00Z",
  "totalAmount": 125000.00,
  "currencyCode": "VND"
}
```

This is a **JSON illustration** of a business data structure, not a claim that Spring Modulith transmits events as JSON by default. For Spring application events inside the same JVM, publishers normally pass **Java objects**; whether they are persisted or serialized to JSON or another format depends on the configured registry, serializer, or integration channel.

### Business Payloads and Spring's `PayloadApplicationEvent`

In Spring Framework, you can publish a plain Java object via `ApplicationEventPublisher.publishEvent(Object)`:

```java
events.publishEvent(orderPlaced); // orderPlaced is an already created OrderPlaced object.
```

If the passed object does not extend `ApplicationEvent`, Spring can wrap it in `PayloadApplicationEvent<?>` inside the event dispatch layer. Listeners declaring a parameter of type `OrderPlaced` still receive the `OrderPlaced` payload normally. Therefore, distinguish:

- **Business payload:** fields such as `eventId`, `orderId`, and `totalAmount` on `OrderPlaced`.
- **`PayloadApplicationEvent`:** the wrapper class Spring Framework uses to represent arbitrary published objects inside its application event mechanism.

In most Spring Modulith scenarios, an immutable `record` or data class is sufficient; there is no need to extend `ApplicationEvent` just to create a domain event.

## 2. A Payload Must Express a Business Fact

The event name and its fields must jointly describe **something that happened**. For example:

| Event | What the Payload Should Express | Meaning |
| --- | --- | --- |
| `OrderPlaced` | Order ID, essential order placement details | The order has been accepted/recorded under business rules |
| `PaymentCaptured` | Payment ID, order ID, amount and currency | A capture transaction was recorded as successful |
| `StockReserved` | Reservation ID, order ID, reservation details | Stock was reserved according to business rules |
| `OrderCancelled` | Order ID, reason or status if needed | The order has been cancelled |

Events such as `SendEmailNow` or `RefreshDashboard` lean toward **commands** aimed at a specific listener. If the goal is reducing coupling between modules, publish a fact such as `OrderPlaced` and let receiving modules decide whether to send an email or refresh a dashboard. If you genuinely want to issue a command, model it explicitly as a command with its own contract and response expectations, rather than treating every message implicitly as a business event.

A payload should contain only data reflecting the event that occurred and values required to process it. Never put execution-control objects such as `EntityManager`, `ApplicationContext`, `HttpServletRequest`, thread contexts, or Java callbacks inside a payload.

## 3. Building Immutable Payloads with Java `record`

In a default Spring Modulith architecture, a shared event typically lives in **the publishing module's base package** or an exposed **named interface**, so listeners in other modules can import it without referencing internal packages. For example, placing the file at `com.example.shop.orders.OrderPlaced`:

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        long orderVersion,
        Instant occurredAt,
        BigDecimal totalAmount,
        String currencyCode
) {
    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
        Objects.requireNonNull(totalAmount, "totalAmount");
        Objects.requireNonNull(currencyCode, "currencyCode");

        if (orderVersion < 1) {
            throw new IllegalArgumentException("orderVersion must be positive");
        }
        if (totalAmount.signum() < 0) {
            throw new IllegalArgumentException("totalAmount must not be negative");
        }
        if (currencyCode.isBlank()) {
            throw new IllegalArgumentException("currencyCode must not be blank");
        }
    }
}
```

Each field plays a distinct role:

| Field | Role | Notes |
| --- | --- | --- |
| `eventId` | Identifies **one occurrence of the event** | Kept unchanged across retries or replays of the same event; supports deduplication |
| `orderId` | Identifies **the business entity** | Different events for the same order can share `orderId` |
| `orderVersion` | Change version/sequence of **the order** | Used to detect stale events, provided versions are properly managed and monotonically increasing |
| `occurredAt` | Timestamp when the event was recorded at the source | Must have an agreed definition; does not automatically equal database commit time |
| `totalAmount` | Business value at order placement time | `BigDecimal` fits monetary amounts; must be paired with a currency unit |
| `currencyCode` | Currency unit | Define a standard code (e.g., ISO 4217) and validation rules |

**Not every event needs all six fields.** Add fields only when they serve an identifiable requirement. For instance, an event used purely for cache invalidation might need only `orderId`; a financial reporting flow needs amount, currency, and relevant business details.

Using a `record` ensures component references are `final`, yet **does not automatically provide deep immutability** for objects held by the record. `UUID`, `Instant`, `String`, and `BigDecimal` are suitable immutable types. If a payload contains a `List`, `Map`, or mutable custom object, apply defensive copying appropriately.

### Payloads Containing Lists of Elements

Suppose you need to send a snapshot of order lines to an analytics module:

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

public record OrderLineSnapshot(
        String productCode,
        int quantity,
        BigDecimal unitPrice
) {
    public OrderLineSnapshot {
        Objects.requireNonNull(productCode, "productCode");
        Objects.requireNonNull(unitPrice, "unitPrice");
        if (quantity <= 0 || unitPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
    }
}

public record OrderItemsSnapshot(List<OrderLineSnapshot> items) {
    public OrderItemsSnapshot {
        items = List.copyOf(Objects.requireNonNull(items, "items"));
    }
}
```

`List.copyOf(...)` creates an unmodifiable list and copies its structure; each `OrderLineSnapshot` element also consists of immutable components. If elements themselves are mutable objects, copying only the list **is not enough**: copy or freeze each element too.

## 4. Publishing Events from the Data-Owning Module

The publisher should build the payload from business data established inside its own module. The illustrative example below assumes `OrderRepository` and `OrderEntity` live in an internal package, while `OrderPlaced` is a public contract:

```java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;

@Service
class PlaceOrderService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    PlaceOrderService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock
    ) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public UUID place(OrderEntity order) {
        OrderEntity saved = orders.save(order);

        OrderPlaced event = new OrderPlaced(
                UUID.randomUUID(),
                saved.getId(),
                saved.getVersion(),
                Instant.now(clock),
                saved.getTotalAmount(),
                saved.getCurrencyCode()
        );

        events.publishEvent(event);
        return saved.getId();
    }
}
```

This is an illustrative snippet; a real project needs a `Clock` bean, repository/entity definitions, and a public API calling the service. In practice, avoid exposing `OrderEntity` in a module API signature where other modules could manipulate internal entities directly.

Notes on payload creation timing:

- Capture **business-finalized values** rather than passing a still-mutating aggregate directly.
- Publishing an event inside the publisher's transaction **does not mean the transaction has committed**. Listeners use `@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)` or `@ApplicationModuleListener` to execute post-commit when required.
- `Instant.now(clock)` is when the application created the event; it is not a guarantee of commit time or strict global order across instances.
- If `saved.getVersion()` uses JPA-managed optimistic locking, ensure the version placed in the event reflects the intended state, as version values may only increment upon flush. When strict event sequence numbers are needed, manage an explicit business sequence/version rather than assuming a JPA field is accurate at every moment.
- If a request is retried as **a new business invocation**, enforce a policy against emitting duplicate events; `UUID.randomUUID()` merely generates a fresh ID and cannot tell whether two requests have the same business intent.

## 5. Thin Payload or Rich Payload?

There are two common strategies when choosing payload contents:

A **Thin payload** carries only identifiers and minimal metadata:

```java
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

A post-commit listener uses `orderId` to query the data-owning module's API. This keeps payloads small, minimizes schema coupling, and avoids duplicating data. However, the listener must reach back to the source data during processing, which can add latency or observe state changes made afterward.

A **Rich payload** carries an additional snapshot of meaningful values at emission time, such as `totalAmount`, `currencyCode`, or line items. This lets listeners build read models, send notifications, or record audits using historical data faithful to the event, with fewer callbacks to the publisher. The trade-off is larger payloads, broader contract surfaces, and extra responsibility for data protection and version compatibility.

| Criterion | Thin Payload | Rich Payload |
| --- | --- | --- |
| Size | Small, easy to transport/store | Grows with field and item counts |
| Runtime coupling | Listeners often query the data source | Listeners can process more independently |
| Historical data | Source may have changed by read time | Snapshot reflects values recorded at emission |
| Contract changes | Fewer fields typically mean less impact | Must manage compatibility across more fields |
| Sensitive data | Lower exposure risk with IDs alone | Requires evaluating access control, retention, logging |

**There is no universally optimal choice.** Start from concrete consumer needs:

- Sending an email stating "order recorded for amount X" needs the amount **at placement time**, so snapshotting the amount is often better than querying current totals later.
- Refreshing a cache with **the latest state** usually needs only the ID plus re-querying the source, or versioned events to avoid applying stale updates.
- An audit system recording historical traces requires fields accurately capturing facts at emission time rather than recomputing from mutable entities later.
- If you must pass thousands of line items or binary blobs, consider splitting, referencing durable resources, or choosing another transport instead of growing a single application event unboundedly.

Passing `orderId` so a consumer can query does not violate module boundaries as long as the consumer calls a **well-designed public API**. Conversely, letting a consumer directly import `orders.internal.OrderRepository` to fetch extra data couples it to implementation internals.

## 6. Separating Identifiers and Tracing Information

Several fields are frequently confused with one another:

```text
eventId       = event identifier (kept identical when retrying the same event)
orderId       = business aggregate identifier
orderVersion  = aggregate version (detects stale data)
schemaVersion = payload structure/contract version, if a versioning policy is used
correlationId = request/workflow chain identifier, if tracing is needed
occurredAt    = timestamp when the business event was created/recorded
```

Example of an order with three events:

| Event | `eventId` | `orderId` | `orderVersion` |
| --- | --- | --- | --- |
| `OrderPlaced` | `e-001` | `o-100` | 1 |
| `OrderPaid` | `e-002` | `o-100` | 2 |
| `OrderCancelled` | `e-003` | `o-100` | 3 |

The IDs in this table are illustrative labels, not valid UUIDs. Each event has its own `eventId`; all three affect `orderId`. If a consumer receives version 3 before version 2, it can check `orderVersion` to avoid overwriting a newer projection with stale state.

**Note:** `orderVersion` is meaningful only if the publisher guarantees monotonic increments for relevant changes. Never substitute `occurredAt` by default: clocks across nodes can skew, timestamps can collide, and retries can happen late.

`correlationId`, `causationId`, `tenantId`, and `schemaVersion` are **optional per requirements**. Adding them requires clear definitions:

- `correlationId` links events/operations within a flow; it does not uniquely identify an event.
- `causationId` identifies the triggering event/command that caused a subsequent event, useful for root-cause tracing.
- `tenantId` assists multi-tenant querying and data-boundary checks; it does not replace authorization checks.
- `schemaVersion` indicates contract version, distinct from aggregate version. Adding a version number without logic to read older records does not solve compatibility on its own.

Avoid copying entire tracing baggage blobs or request auth credentials into payloads, as that risks leaking data and coupling events to HTTP request contexts. Define business metadata and operational metadata deliberately according to real needs.

## 7. Durability, Retries, and Idempotency Depend on Payload

In Spring Modulith, `@ApplicationModuleListener` supports post-commit, asynchronous listeners executing in their own transactions. The Event Publication Registry tracks publications for eligible listeners when appropriate persistence/configuration is set up. The payload determines **whether, after a processing failure or application restart, a listener still has enough information to reprocess**.

Example listener updating summary statistics:

```java
package com.example.shop.reporting.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderReportingListener {
    private final OrderSummaryProjection projection;

    OrderReportingListener(OrderSummaryProjection projection) {
        this.projection = projection;
    }

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        projection.upsertIfNewer(
                event.orderId(),
                event.orderVersion(),
                event.totalAmount(),
                event.currencyCode()
        );
    }
}
```

`OrderSummaryProjection.upsertIfNewer(...)` is a hypothetical domain method. It must inspect the stored version and apply only newer events so retrying an older event never corrupts state. If a consumer must record an action **at most once per event**, consider a processed-event table with a unique constraint on `eventId`, updating both business state and the processed marker in the same consumer transaction.

For external systems such as email or HTTP payment APIs, there is no shared database transaction simply from publishing an event. Even when the registry sees a listener failed and replays it, the external side effect may already have succeeded right before the failure. In those cases, include a **stable identifier/idempotency key** in the payload and ensure the target supports deduplication or reconciliation.

Key rules:

1. **Retrying the same event must keep the exact same `eventId` and business data**; generating a new UUID on every retry destroys duplicate detection.
2. **Delivery may repeat or arrive late**: design idempotent listeners, check versions, and use transactions for local database updates.
3. **Payloads must be independent of the originating transaction**: avoid relying on lazy-loading entities, persistence contexts, or request-scoped beans that are invalid post-commit.
4. **The registry is not an exactly-once contract**: persisting/recovering publications is only part of reliability; side-effect semantics must still be verified.
5. **Emission time vs. commit state**: events emitted inside a transaction should trigger post-commit handling when required by the business; the payload alone does not create that guarantee.

## 8. Payloads Must Be Compatible with Persistence and Replay

An application event handled solely synchronously in memory has different requirements from one persisted in the Event Publication Registry or sent via a message broker. Once persisted and replayed, a payload becomes **data that outlives a single application release**.

Risky changes include:

| Change | Risk |
| --- | --- |
| Renaming the event class or its package | Stored records may fail to map to the new event type, depending on serializer/registry |
| Deleting or renaming a field | Consumers or older persisted data lose required fields/semantics |
| Changing `amount` from `BigDecimal` to another type | Alters arithmetic rules, formatting, precision, or deserialization |
| Changing a field's unit while keeping its name | Consumers misinterpret values even though the payload still parses |
| Adding a required field without a default | Older persisted payloads may fail deserialization |
| Changing the meaning of `OrderPlaced` | Existing consumers continue running yet perform wrong business actions |

Contract maintenance principles:

- Explicitly document **types, units, nullability, valid ranges, semantics, and snapshot timing**.
- Treat persisted payloads as active contract versions whenever upgrading the application.
- When adding fields, verify defaults/backward compatibility with old persisted events and ensure older listeners can safely ignore new fields.
- When changing semantics significantly, consider introducing a new event type with an explicit migration plan.
- Test **round-trip serialization/deserialization using the actual technology of your registry or integration channel**, including reading older stored records.
- Ensure new deployments do not strand pending unprocessed publications due to schema or class incompatibilities.

There is no single fixed serialization format or versioning mechanism across all Spring Modulith setups. Reading older events depends on version, registry backend, serializer, and deployment setup. Simply placing `schemaVersion = 2` on a record **does not automatically generate** migration logic from version 1.

### Never Accidentally Pass a JPA Entity

Example to avoid:

```java
// Avoid crossing module boundaries with a managed entity as the payload.
public record OrderPlaced(OrderEntity order) {}
```

Risks include:

- Consumers couple to ORM details and internal package structures.
- The entity may mutate after emission time.
- Accessing lazy-loaded attributes post-commit can fail.
- Object graphs can be huge, cyclic, or contain data that should never appear in an event.
- The publication store's serializer may struggle to persist, proxy, or deserialize entities.

Replace it with **IDs and a sufficient immutable snapshot**; if a consumer needs the latest state, use the data-owning module's public API.

## 9. Protecting Data and Optimizing Size

Not every entity attribute should become an event field. Events can appear in logs, publication stores, backups, or future integrations, giving payloads broader exposure than local service variables.

Never put passwords, access tokens, secret keys, or credentials into events. For emails, phone numbers, addresses, financial records, and personal identifiers, include them only with a justified business need and proper controls. Never log full payloads if they hold sensitive data; logs typically need only `eventId`, `orderId`, event type, processing status, and timestamps.

For payloads holding collections, watch **field counts, list sizes, object graph depth, copying overhead, and serialization speed** when persisted. Oversized payloads consume memory, slow down processing, bloat registry storage, and delay retries. Select essential fields, enforce size bounds, and reference durable storage for large blobs when needed.

Immutable payloads also simplify debugging: one `eventId` always corresponds to the exact same business content, making log correlation, auditing, and retries meaningful.

## 10. Testing Payload Design

A test checking only that `publishEvent(...)` was invoked is insufficient for reliable event delivery. For payloads, test both the data contract and execution scenarios.

| Test Category | What to Verify |
| --- | --- |
| Payload construction | Required fields valid; `eventId`/`orderId`/currency unambiguous; invalid negatives rejected |
| Immutability | Components cannot be mutated; lists/maps use defensive copying where needed |
| Module boundaries | Consumers depend only on public events/APIs without importing internal repositories/entities |
| Transactions | Post-commit events carry expected data; rollbacks trigger no post-commit listener side effects |
| Idempotency | Delivering the same `eventId` multiple times produces no unintended duplicate outcomes |
| Ordering | Older event versions arriving late do not overwrite newer projections |
| Recovery | Incomplete publications can be deserialized and reprocessed from stored payloads per registry config |
| Schema evolution | Newly deployed versions can deserialize older persisted payloads that still need processing |
| Sensitive data | Payloads and logs contain no data beyond defined needs |

Example unit test verifying validation against invalid values:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderPlacedTest {

    @Test
    void rejectsNegativeAmount() {
        assertThrows(IllegalArgumentException.class, () -> new OrderPlaced(
                UUID.randomUUID(),
                UUID.randomUUID(),
                1L,
                Instant.parse("2026-11-25T08:00:00Z"),
                new BigDecimal("-10.00"),
                "VND"
        ));
    }
}
```

Unit tests verify constructors, while integration tests evaluate transaction lifecycles, Event Publication Registry configuration, and real retry/replay behavior. If your application persists serialized events, write dedicated tests verifying deserialization of payloads created by previous versions.

## 11. Design Scenario: Sending Emails and Updating Reports

Requirement: after an order is recorded, `notifications` sends a confirmation email, while `reporting` updates revenue reports. Choose the payload for `OrderPlaced`.

A sensible design keeps `eventId` for deduplication, `orderId` to identify the order, `orderVersion` to detect stale events, `occurredAt` to analyze emission time, plus `totalAmount` and `currencyCode` as the snapshot needed by reporting. If `notifications` needs the email address, consider fetching it through the customer-owning module's public API, or include email data only after reviewing historical accuracy, access control, and retention needs.

Processing flow:

```mermaid
sequenceDiagram
    participant O as orders
    participant DB as Database
    participant E as Event handling
    participant N as notifications
    participant R as reporting

    O->>DB: Save order in transaction
    O->>E: publish OrderPlaced (immutable payload)
    O->>DB: Commit
    E-->>N: Deliver event post-commit
    E-->>R: Deliver event post-commit
    N->>N: Send confirmation, deduplicate
    R->>R: Upsert projection by orderVersion
    Note over E,R: Errors and retries can lead to late/duplicate processing
```

When an Event Publication Registry is configured, monitor incomplete publications and establish reprocessing policies. Listeners remain responsible for idempotency, stale-data checks, and handling external system failures. Even with a clean payload, an in-memory application event **does not automatically become a durable cross-process message**.

## 12. Checklist Before Finalizing an Event Payload

1. **Factually accurate:** Do the event name and fields accurately reflect the business action that occurred?
2. **Sufficient and concise:** Does each field serve a specific consumer or operational need? Are any fields redundant or oversized?
3. **Stable:** Does the payload use immutable data instead of entities/proxies, beans, or request objects?
4. **Bounded:** Does the event sit in the publisher's public API without listeners depending on internal publisher packages?
5. **Identifiable:** Do `eventId`, aggregate ID, business version, and timestamps have distinct semantics and stay stable across retries?
6. **Historical:** Do consumers need a point-in-time snapshot or the latest state? Was thin vs. rich payload chosen accordingly?
7. **Compatible:** Is there a strategy to deserialize legacy events if a registry or broker persists payloads?
8. **Reliable:** Have retries, duplicates, out-of-order arrivals, rollbacks, and restart recovery been accounted for?
9. **Secure:** Are payloads and logs restricted to authorized, necessary, size-bounded data?

**Key takeaway:** A payload is **the contract between modules**. For Spring Modulith application events, a small, immutable, semantically clear payload that remains safe across retries forms the foundation for loosely coupled publisher-listener communication. Post-commit transactions, the Event Publication Registry, recovery mechanisms, and tests add operational reliability; they do not replace thoughtful event data design.
