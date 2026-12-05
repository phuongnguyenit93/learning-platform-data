# Field Semantics in Spring Modulith Event Contracts

## 1. An Event Field Must Have Clear Business Meaning

In a Spring Boot application structured with Spring Modulith, the `orders` module may emit an `OrderPlaced` event so that the `inventory` module reserves stock and the `billing` module begins payment processing. The two consuming modules do not need to know how `orders` stores entities, structures repositories, or manages internal transactions. They need an **event contract** clear enough to understand *what happened* and *what data is guaranteed*.

An event contract consists of more than a Java class name and the types of its fields. Each field also needs **semantics**: whether the field represents an entity or an event occurrence, at what point in time the value was captured, whether it is required, what rules govern changes, whether it can be used for deduplication, and who is responsible for supplying it.

For example, reading just `id` or `time` leaves the receiver unsure whether it is `orderId` or `eventId`, or whether the time reflects when the user clicked a button or when the transaction committed. Misusing a field can cause severe bugs even when the program compiles cleanly:

- Inventory uses `eventId` instead of `orderId` to identify the order needing stock reservation.
- Billing uses the order's *current* total instead of the total at the time the order was accepted.
- A listener generates a new `eventId` on each retry, losing the ability to recognize a replayed event.
- The system orders business updates by `occurredAt`, even though clocks or execution timing do not guarantee alignment with the true order of changes.

Within the scope of `SPRING_MODULITH_APPLICATION_EVENTS`, understanding field semantics is a prerequisite for publishers, listeners, after-commit processing, the Event Publication Registry, retries, testing, and observing reliable event delivery.

> **Principle:** Every field must answer three questions: *What does it describe? At what point in time is its value determined? What guarantees about this field may the receiver rely on?*

## 2. Common Field Categories

There is no mandatory field list for every Spring application event. Spring Modulith does not require every event to carry `eventId`, `schemaVersion`, or `correlationId`. The design team selects fields based on business requirements, operability, and compatibility with consumers.

| Category | Example Fields | Common Meaning |
| --- | --- | --- |
| **Event identity** | `eventId`, `eventType` | Distinguishes one event occurrence from others |
| **Business identity** | `orderId`, `paymentId`, `customerId` | Identifies the affected business object or entity |
| **Time** | `occurredAt`, `publishedAt`, `processedAt` | Separates business occurrence, publishing, and processing times |
| **Business content** | `items`, `quantity`, `totalPayable`, `currencyCode` | Facts that listeners use to fulfill their responsibilities |
| **Flow context** | `correlationId`, `causationId` | Links events and actions belonging to the same workflow |
| **Versioning** | `schemaVersion`, `aggregateVersion` | Expresses contract version or entity state version |
| **Source and scope** | `sourceModule`, `tenantId` | Provides emitter context or data boundary when genuinely needed |

A small event `OrderCancelled(UUID eventId, UUID orderId, Instant occurredAt)` may suffice for one application. Another event may need line items or currency details so receivers handle historical state accurately. Do not include fields merely because they often appear in architectural templates.

## 3. How Does eventId Differ from orderId?

### 3.1. eventId: Identifier for a Single Occurrence

`eventId` identifies **one specific business event**. If the same order emits `OrderPlaced`, then `OrderPaid`, then `OrderShipped`, those are normally **three distinct events**, each with its own `eventId`.

Example:

```text
orderId = 7f5d... (one order)

eventId = 10a1...  OrderPlaced
eventId = 20b2...  PaymentCompleted
eventId = 30c3...  OrderShipped
```

This identifier helps with testing, log correlation, diagnostics, and deduplication. When **redelivering the same prior event**, the listener must receive the same `eventId`; generating a new ID per retry can cause the system to mistake a replay for a new business event.

`eventId` should not be mistaken for an exactly-once delivery guarantee. Listeners must still design **idempotency** because they may see the same event again after failures, retries, or republication mechanisms.

### 3.2. orderId: Identifier for the Business Entity

`orderId` identifies **the order** that the event refers to. It tells receivers which object to process and correlate with their own business data. Multiple events can legitimately carry the same `orderId` because they describe different changes to the same order.

| Scenario | `eventId` | `orderId` |
| --- | --- | --- |
| Initial order creation | New ID for `OrderPlaced` | New order's ID |
| Payment for that order | New ID for `PaymentCompleted` | Still the same order ID |
| Retrying `OrderPlaced` processing | **Preserves the old event's ID** | Preserves the old order ID |
| User creates another order | New ID | New order ID |

If a listener manages stock reservation per order, `orderId` can serve as the business key ensuring an order is not reserved twice. `eventId` can simultaneously serve as the deduplication key **for a specific event type and consumer**. Keys must be chosen according to business rules; one key is not automatically right for every listener.

### 3.3. Application-Defined IDs vs. Registry IDs

`eventId` inside the record belongs to **your application's self-declared contract**. Do not assume it is the ID of the Event Publication Registry record. The registry mechanism may track each publication for transactional listeners using its own storage metadata. The meaning and relationship between the two IDs must be determined from your actual integration.

## 4. occurredAt, publishedAt, committedAt, and processedAt

Timestamps are one of the most easily misunderstood areas of an event contract.

| Field | Meaning When Declared | Who Typically Sets It? |
| --- | --- | --- |
| `occurredAt` | When the publisher determined the business event occurred | Publishing module |
| `publishedAt` | When the publish call was executed, if recorded by the application | Publisher or observability layer |
| `committedAt` | When the transaction committed successfully, if the system actually captures this timestamp | Transaction/infrastructure, not automatically in the event |
| `processedAt` | When a listener processed or completed its work, as defined | Consumer or observability system |

Example processing flow:

```mermaid
sequenceDiagram
    participant P as Orders Publisher
    participant T as Transaction
    participant L as Inventory Listener
    P->>P: Create OrderPlaced, occurredAt = t1
    P->>T: publishEvent in transaction, t2
    T-->>P: Commit succeeds, t3
    T-->>L: Trigger after-commit listener
    L->>L: Complete stock reservation, processedAt = t4
    Note over P,L: t1, t2, t3, t4 may differ
```

Do not claim that `occurredAt` is always the commit time. If the event is created with `clock.instant()` inside a transaction, the timestamp is normally captured **before** the transaction commits, and the transaction could even roll back. With a listener that runs only after commit, the event is processed once the commit succeeds, yet `occurredAt` still holds the previously captured timestamp.

Use `java.time.Instant` for absolute timestamps, agreeing on UTC interpretation during storage and exchange. Do not convert a timezone-less `LocalDateTime` into an absolute instant without a clear timezone convention.

**Do not rely on timestamps to guarantee ordering:** node clocks can drift, two events can share the same clock resolution, and asynchronous listeners can finish out of order. If the order of changes to an entity matters, design an explicit versioning or business-sequence mechanism and enforce update ordering accordingly.

## 5. Business Data: Values, Units, and Captured State

Field names should align with **business rules**. In an `OrderPlaced` event, receivers may need:

- `items`: the line items at the moment the order was accepted; each line contains `productId` and `quantity`.
- `totalPayable`: total amount the buyer must pay as determined by `orders` when finalizing the order.
- `currencyCode`: currency unit applying to `totalPayable`, e.g., `VND` or `USD`.

### 5.1. Avoid Ambiguous Field Names

| Confusing Name | Clearer Name | What to Document in the Contract |
| --- | --- | --- |
| `id` | `eventId` or `orderId` | Whether it is the event's ID or the order's ID |
| `amount` | `totalPayable` | Whether tax, fees, and discounts are included; at which step it is calculated |
| `price` | `unitPrice` or `finalUnitPrice` | List price vs. unit price after discounts |
| `time` | `occurredAt` | When the business fact occurred per the publisher's definition |
| `count` | `quantity` | Product quantity, unit of measure, and validity rules |
| `status` | `orderStatusAfterChange` | State before vs. after the event |

Good names reduce confusion, yet documentation is still essential: `totalPayable` may or may not include shipping depending on the domain. Do not leave each listener to guess.

### 5.2. Currency and Decimal Numbers

If a payload carries money, use `BigDecimal` for decimal values instead of `double` to avoid binary floating-point rounding errors in financial calculations. Also **always express the currency unit**, because the number `100` does not say whether it is 100 VND or 100 USD.

```java
import java.math.BigDecimal;

BigDecimal totalPayable = new BigDecimal("250000");
String currencyCode = "VND";
```

Do not assume you can derive the total by multiplying `quantity` by current catalog prices: selling prices, discounts, taxes, and fees may have changed after the order was placed. If a listener operates on values **as of placement time**, the payload should include the locked-in values or use a contract querying an equivalent historical record.

### 5.3. Choosing ID-Only vs. Snapshot

| Payload | Benefits | Limitations to Understand |
| --- | --- | --- |
| `orderId` only | Small event, fewer fields to govern | Consumer may need to call a public API to read more and might see newer state |
| `orderId` plus `items` | Inventory has the item list at event time | Larger contract; fields require stability and versioning |
| `orderId`, `totalPayable`, `currencyCode` | Billing receives finalized monetary facts | Publisher must clearly define what is included in the total |
| Carrying the entire JPA `Order` entity | Unsuitable as a cross-module contract | Leaks internals, may be mutable/lazy, hard to serialize and keep compatible |

Include **what consumers need** in the event while avoiding scattering sensitive, unrelated, or stale-prone data across modules.

## 6. Example OrderPlaced Contract as a Java Record

This is an illustrative contract for Java 17+ with intentionally chosen fields. `eventId` distinguishes the event; `orderId` identifies the order; `occurredAt` is the business timestamp; `lines` is the line-item snapshot; `totalPayable` and `currencyCode` are the finalized payment figures.

```java
package com.example.shop.orders.events;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Currency;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        List<Line> lines,
        BigDecimal totalPayable,
        String currencyCode) {

    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
        Objects.requireNonNull(lines, "lines");
        Objects.requireNonNull(totalPayable, "totalPayable");
        Objects.requireNonNull(currencyCode, "currencyCode");

        lines = List.copyOf(lines);
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("lines must not be empty");
        }
        if (totalPayable.signum() < 0) {
            throw new IllegalArgumentException("totalPayable must be >= 0");
        }
        Currency.getInstance(currencyCode); // Validate currency code.
    }

    public record Line(UUID productId, int quantity) {
        public Line {
            Objects.requireNonNull(productId, "productId");
            if (quantity <= 0) {
                throw new IllegalArgumentException("quantity must be > 0");
            }
        }
    }
}
```

In this example, `record` ensures field references cannot be reassigned after construction. `List.copyOf(lines)` creates an unmodifiable list and avoids depending on subsequent mutations to the source list; each `Line` is also a record of immutable components.

**Immutability must account for nested data:** `List.copyOf` does not deep-copy elements. If `Line` were a class with setters or contained mutable collections, the payload could still be mutated internally. `BigDecimal`, `UUID`, `Instant`, and `String` are suitable types for immutable value data in this example.

The `totalPayable >= 0` rule is an example choice (allowing zero-amount orders under certain promotions), not a built-in Spring Modulith rule. If the domain forbids zero-amount orders, adjust validation accordingly.

### 6.1. The Publisher Defines Field Semantics at Emission Time

A service in the `orders` module can construct the event after persisting order data within the transaction:

```java
// Excerpt from orders.internal.OrderService.
@Transactional
public UUID placeOrder(PlaceOrderCommand command) {
    Order order = repository.create(command);

    var lines = order.lines().stream()
        .map(line -> new OrderPlaced.Line(
            line.productId(),
            line.quantity()))
        .toList();

    OrderPlaced event = new OrderPlaced(
        UUID.randomUUID(),           // ID for this event occurrence.
        order.id(),                  // Stable order ID.
        clock.instant(),            // Timestamp captured at publisher.
        lines,                      // Line-item snapshot.
        order.totalPayable(),       // Finalized amount.
        order.currencyCode()        // Currency unit of totalPayable.
    );

    events.publishEvent(event);
    return order.id();
}
```

This is illustrative code: `Order`, `repository.create(...)`, `PlaceOrderCommand`, and `clock`/`events` are components supplied by the application. Real validation, persistence, and transactions must be implemented to run end-to-end.

A crucial question is **when does `OrderPlaced` truly mean "order placed"?** If the system considers an order valid only after the transaction commits, use an appropriate transactional listener type, such as after-commit handling, so business reactions do not execute for transactions that ultimately roll back.

In particular, `ApplicationEventPublisher.publishEvent(...)` **does not by itself guarantee** that every listener runs after commit. A standard `@EventListener` runs synchronously by default; the chosen listener mechanism determines when and in which transaction the event is processed.

## 7. correlationId, causationId, and Tracing Information

Beyond business data, some systems need to know **within which workflow** an event was created and **by which action/event it was caused**. Two concepts are commonly used:

- **`correlationId`:** an identifier linking steps of **the same processing flow**. For example, Checkout request #A leading to `OrderPlaced`, `PaymentRequested`, and `PaymentCompleted` can share the same correlation ID.
- **`causationId`:** identifier of the **event or command that directly triggered the current event**. If `PaymentCompleted` is produced while handling `PaymentRequested`, `PaymentCompleted`'s causation ID can point to `PaymentRequested`'s event ID.

```mermaid
flowchart LR
    A["CheckoutCommand<br/>correlationId=C"] --> B["OrderPlaced<br/>eventId=E1<br/>correlationId=C"]
    B --> D["PaymentRequested<br/>eventId=E2<br/>correlationId=C<br/>causationId=E1"]
    D --> F["PaymentCompleted<br/>eventId=E3<br/>correlationId=C<br/>causationId=E2"]
```

These fields are **application conventions**, not fields required by `ApplicationEventPublisher` or every Spring Modulith event. Decide where correlation IDs are initialized, how they are propagated, and when they are reset. For an initial step with no parent event, `causationId` may not exist; do not invent a synthetic ID and call it the cause.

**Distinguishing from `traceId`:** a trace ID from Micrometer Tracing/OpenTelemetry tracks distributed execution spans. Traces can change across processing attempts, especially when a listener is retried later. A business correlation ID should remain stable across the workflow being tracked; do not assume trace ID and correlation ID are the same value by default.

Fields like `sourceModule`, `initiatedBy`, and `tenantId` should only be added if consumers or operations truly require them. `tenantId` must be clearly defined as either a data boundary or business context and checked against access permissions in real deployments.

## 8. How Does schemaVersion Differ from aggregateVersion?

**`schemaVersion`** represents the version of the *event contract's shape and semantics* defined by the application, such as renaming fields or adding information. **`aggregateVersion`** (or `orderVersion`) can represent the *state version of a business aggregate* after a change.

| Field | What Is Versioned? | Example |
| --- | --- | --- |
| `schemaVersion` | Contract of the `OrderPlaced` type | Structure v1 has only `orderId`; v2 adds `occurredAt` |
| `aggregateVersion` | State of the order | Order state transitions from version 7 to version 8 |

The two version types **do not replace each other**. One v2 schema can carry events for thousands of orders at different aggregate versions. One order can also undergo sequential business changes while still emitting events under the same schema.

Spring Modulith does not automatically add `schemaVersion` or `aggregateVersion` to user-defined event records. Use them only when the contract and consuming systems genuinely need them. If ordered processing is required, `aggregateVersion` can help detect stale or gapped events; **having a version field alone is not enough to guarantee ordered event delivery**. Consumers must still define policies for skipped or out-of-order versions.

### 8.1. Changing a Contract Without Breaking Consumers

Suppose the initial version is:

```java
public record OrderPlacedV1(UUID eventId, UUID orderId) {}
```

Later the `billing` module needs the total amount and currency code:

```java
public record OrderPlacedV2(
    UUID eventId,
    UUID orderId,
    java.math.BigDecimal totalPayable,
    String currencyCode) {}
```

Using V1/V2 names here merely illustrates **two incompatible contracts**; projects are not required to put version numbers in event names.

In Java, adding components to a `record` alters the canonical constructor and instantiation sites, so every publisher/consumer must be checked at build time. If the Event Publication Registry persists pending publications via serialization, changing the record or serializer configuration can also affect **recovering legacy events** after an upgrade.

When changing a contract, answer:

1. Are any consumers still using old fields or old semantics?
2. Are there pending publications or historical events that still need to be re-read?
3. Does a new field have a **business-accurate** default for legacy data?
4. Do we need to support both event shapes side by side or add a conversion adapter?
5. Do tests prove the transition and reprocessing behavior after an upgrade?

Do not merely increment a `schemaVersion` value without defining how consumers handle differences between schemas.

## 9. How Field Semantics Affect Retries and the Event Publication Registry

A listener in the `inventory` module can fail after the `orders` transaction has already committed. Spring Modulith provides an **Event Publication Registry** to track publications to transactional event listeners when the application configures appropriate storage infrastructure. Incomplete publications can serve as the basis for reprocessing mechanisms according to the active policies and version.

```mermaid
sequenceDiagram
    participant O as Orders
    participant R as Publication Registry
    participant I as Inventory Listener
    O->>O: Create OrderPlaced(E1, O1, t1)
    O->>R: Record publication in transaction
    O-->>O: Commit order
    R-->>I: Listener receives event E1
    I--xR: Failure while reserving stock
    Note over R,I: Publication incomplete
    R-->>I: Reprocess event E1 per policy
    I-->>R: Succeeded, mark complete
```

This diagram is conceptual and assumes the registry is backed by persistence and resubmission has been set up. **Do not assume** that simply adding a listener annotation enables all persistence and automatic retry features. Actual recovery, retry schedules, and behavior depend on the Spring Modulith version and configuration.

Field semantics during this process:

- `eventId` **stays the same** when reprocessing the same `OrderPlaced`, aiding log correlation and deduplication.
- `orderId` still points to **the same order**; listeners can use it as a key to avoid duplicate stock reservations.
- `occurredAt` preserves the original event time, rather than being replaced by the retry time.
- `totalPayable` and `lines` must be immutable snapshots so different business data is not returned across attempts.
- `processedAt`, retry timestamps, and attempt counts belong in **consumer-specific processing state or telemetry**, since they vary per attempt.

In a system with multiple listeners, the same `eventId` may appear across multiple consumers. Each consumer needs its own tracking and deduplication policy. Do not use a single global "eventId processed" flag that blocks other legitimate listeners from handling the same event.

## 10. Common Field Design Mistakes

| Problematic Design | Risk | Adjustment |
| --- | --- | --- |
| Undocumented `id`, `timestamp`, `data` | Receivers misinterpret meaning | Name fields by business semantics and document conventions |
| Using `double amount` for money | Floating-point decimal rounding errors | Use `BigDecimal` with `currencyCode` and unit rules |
| Emitting only `orderId` while requiring historical price processing | Later queries may read updated prices | Carry finalized monetary snapshots or query a valid historical source |
| Carrying `OrderEntity`/JPA proxies in events | Leaks internals, mutation/lazy loading, hard to store | Use immutable records/DTOs with minimal data |
| Setting `occurredAt = Instant.now()` on every retry | Loses original business timestamp | Capture timestamp once at the publisher; preserve payload across retries |
| Generating a new `eventId` when replaying the same event | Consumers struggle to recognize reprocessing | Preserve the original event ID |
| Using `schemaVersion` to infer order sequence | Confuses contract version with aggregate version | Use a dedicated sequence/business-version field if genuinely needed |
| Placing passwords, tokens, or excess personal data in payloads | Data leaks via logs, registry, debugging | Include only necessary data; control storage and logs |
| Adding a mutable `status` field without point-in-time clarity | Listeners confuse current state vs. post-change state | Express "status after event" or use distinct event types |

### 10.1. Do Not Confuse Events with Commands

`OrderPlaced` should describe **a fact that has happened** per `orders`' business definition. `ReserveStock` is a **request to perform an action**: the receiver may accept or reject it. When naming events and choosing fields, decide whether you are announcing a state change or issuing a command requiring a result.

If an order may only be confirmed when stock reservation succeeds, an after-commit listener cannot roll back an already-committed order-creation transaction. You may need a synchronous API or a multi-step workflow with a pending-confirmation state. The `orderStatus` field semantics and event emission timing must reflect that business choice.

## 11. Testing Field Semantics

Do not test only Java types. Confirm that **every field carries the right semantics** across processing paths.

| Test | What to Verify |
| --- | --- |
| Event contract | Required fields are provided, values are valid, names and units are accurate |
| Publisher | `eventId` is generated once; `orderId` comes from the created order; `occurredAt` uses the appropriate `Clock` |
| Snapshot | Mutating source lists after event creation does not alter `lines`; `totalPayable` is the finalized amount |
| Module boundaries | Consumers import only published contracts, without using publisher's internal entities/repositories |
| After commit | With after-commit listeners, publisher rollback does not trigger business processing |
| Retries and idempotency | Redelivering the same `eventId` produces no duplicate side effects |
| Compatibility | Consumers still understand unprocessed legacy-version events during contract upgrades |

JUnit example for aspects testable directly:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderPlacedContractTest {

    @Test
    void eventKeepsOriginalBusinessSnapshot() {
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        Instant occurredAt = Instant.parse("2026-01-01T10:00:00Z");

        var source = new ArrayList<OrderPlaced.Line>();
        source.add(new OrderPlaced.Line(UUID.randomUUID(), 2));

        var event = new OrderPlaced(
            eventId, orderId, occurredAt, source,
            new BigDecimal("250000"), "VND");

        source.clear();

        assertEquals(eventId, event.eventId());
        assertEquals(orderId, event.orderId());
        assertEquals(occurredAt, event.occurredAt());
        assertEquals(1, event.lines().size());
        assertEquals(0,
            new BigDecimal("250000").compareTo(event.totalPayable()));
        assertEquals("VND", event.currencyCode());
        assertThrows(UnsupportedOperationException.class,
            () -> event.lines().clear());
    }
}
```

The test above verifies only part of the data contract. To verify **after-commit** behavior and the registry, write integration tests running with the transaction manager, publication store, and listeners configured as in the real application.

## 12. Design Checklist and Exercise

Before an event is consumed by another module, verify:

1. **Event name states a business fact:** receivers know precisely what happened.
2. **Field names clarify roles:** `eventId` differs from `orderId`; `occurredAt` differs from `processedAt`.
3. **Every value has units and constraints:** money has `currencyCode`; quantities specify units and bounds; statuses have clear rules.
4. **Payload is an appropriate snapshot:** no JPA entities exposed; avoid mutable objects and unnecessary sensitive data.
5. **Tracing context is not confused:** correlation/causation follow application conventions, not equated by default with trace ID.
6. **Versions carry distinct meanings:** schema version differs from aggregate version; contract changes plan for consumers and backlog publications.
7. **Retry-safe fields remain stable:** `eventId` and `occurredAt` stay unchanged when reprocessing the same event; each listener has proper idempotency.
8. **Module boundaries stay protected:** events belong to the public API or an appropriate named interface, verified with `ApplicationModules.verify()`.

**Exercise:** Design a `PaymentCompleted` contract for the `billing` module and define the semantics of at least six fields. Distinguish `paymentId`, `orderId`, and `eventId`; justify choices for `amount`/`currencyCode`, `occurredAt`, and `correlationId`. Then describe what stays the same and what changes if the `orders` listener processes that exact `PaymentCompleted` event twice.

**Remember:** A reliable event contract starts with **consistent data semantics**: every field states clearly which event, which entity, which point in time, and which snapshot it represents. On that foundation, Spring Modulith can coordinate modules via application events; publishers, after-commit listeners, the Event Publication Registry, retries, idempotency, testing, and observability then have the information required to run processing flows under control.
