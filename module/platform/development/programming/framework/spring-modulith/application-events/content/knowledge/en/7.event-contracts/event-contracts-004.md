# Event Schema in Spring Modulith

## 1. An Event Schema Is a Contract Between Modules

In the **SPRING_MODULITH_APPLICATION_EVENTS** learning module, Spring Modulith modules communicate via application events to reduce direct coupling and preserve business boundaries. When the `orders` module publishes `OrderPlaced`, the `notifications`, `loyalty`, and `reporting` modules may listen to the same event. For modules to interpret the information consistently, the event needs a **clear schema**.

An **event schema** is the set of rules defining **what an event means and what valid data looks like**. A schema is not merely a list of fields in a Java class; it also encompasses the event name, business semantics, data types, requiredness, units of measurement, valid values, event identification, and version evolution rules.

For example, if `OrderPlaced` has a `total` field, consumers need to know:

- Is `total` the pre-tax subtotal or the final amount the customer actually pays?
- Is `350000` denominated in VND, USD, or another currency?
- Can it be `null` or negative?
- Is the value a snapshot at placement time or the current order total?
- When `OrderPlaced` is replayed, does the value remain unchanged?

If these questions go unanswered, two modules can **compile and run successfully yet misinterpret the same event**.

~~~mermaid
flowchart LR
    O["orders<br/>Publisher"] -->|"OrderPlacedV1"| C["Event contract<br/>Schema + semantics"]
    C --> N["notifications<br/>Email"]
    C --> L["loyalty<br/>Reward points"]
    C --> R["reporting<br/>Reports"]
~~~

A schema makes module boundaries explicit: the publisher owns the event; consumers rely on the event contract rather than reading the publisher's internal entities, repositories, or services directly.

### Lesson Objectives

After completing this lesson, you can design an event schema using Java records, explain nullability and invariant rules, recognize breaking compatibility changes, organize module APIs using named interfaces, test schemas during publishing and replay, and specify operational requirements for the Event Publication Registry, retries, and idempotency.

## 2. Components of an Event Schema

A schema can be divided into two groups: **identification metadata** and **business data**.

| Component | Example | Role |
| --- | --- | --- |
| Event type name | `OrderPlacedV1` | States the business fact that occurred. |
| Owner | Module `orders` | Identifies who publishes and governs the contract. |
| Event identifier | `eventId` as UUID | Distinguishes occurrences; supports tracing/idempotency. |
| Subject identifier | `orderId` as UUID | Links to the order; one order may emit multiple events. |
| Occurrence timestamp | `occurredAt` as `Instant` | Records business time, distinct from listener processing time. |
| Payload | `payableTotal`, `items` | Facts that consumers need when reacting. |
| Validation rules | `payableTotal >= 0`; non-empty `items` | Prevents publishing self-contradictory data. |
| Compatibility rules | Version/field evolution | Allows legacy consumers and old publications to keep working across upgrades. |

`eventId` and `occurredAt` are helpful design conventions, **not fields Spring requires on every Java event**. A minimal event such as `record OrderPlaced(UUID orderId) {}` is also a valid Spring application event.

Distinguish **application metadata** from transport/broker metadata. Spring's `ApplicationEventPublisher` can publish a plain Java object; Spring does not automatically wrap every object in a JSON envelope containing `eventId`, `schemaVersion`, and `payload`. If the system needs such an envelope, the development team must define it explicitly.

## 3. Naming Events After Facts That Happened

The event name is part of the schema because it determines which completed action consumers understand to have occurred.

| Name | Meaning | Notes |
| --- | --- | --- |
| `OrderPlaced` | An order was created according to `orders` rules. | Good domain event name. |
| `PaymentCaptured` | Payment funds were captured per `payments` workflow. | Clearer than a generic `PaymentUpdated`. |
| `ShipmentDispatched` | A package was handed over for shipping. | States a specific fact. |
| `SendOrderEmail` | Request to send an email. | Carries command semantics. |
| `UpdateReport` | Request to update a report. | Coupled to how a consumer works. |

Events should not contain consumer-control flags such as `shouldSendEmail` or `shouldAwardPoints`. The `orders` module only needs to state **the order was placed**, while each consumer decides its own reaction policy according to its responsibilities.

Likewise, do not use the same name `OrderCompleted` to mean "customer clicked place order" in this version, and then change it to mean "payment completed" in the next version. That is a change in **business semantics**, which can be more severe than changing a data type.

## 4. Illustrative Schema: OrderPlacedV1

Suppose the system needs to send a confirmation email listing purchased items while also compiling order-value statistics. The schema uses a **snapshot of data at placement time**.

~~~text
OrderPlacedV1
  eventId          : UUID              (required)
  orderId          : UUID              (required)
  occurredAt       : Instant           (required, UTC instant)
  currencyCode     : String            (required, 3-letter currency code)
  payableTotal     : BigDecimal        (required, >= 0)
  items            : List<OrderLine>   (required, non-empty)

OrderLine
  sku              : String            (required, non-blank)
  nameAtPurchase   : String            (required, non-blank)
  quantity         : int               (required, > 0)
  unitPrice        : BigDecimal        (required, >= 0)
~~~

**Business contract of the example:**

- `payableTotal` is the **locked-in amount payable by the customer** for the order, after discounts, taxes, or fees per the application's pricing rules.
- `unitPrice` is the locked-in unit price of the item at order placement time.
- `items` holds immutable snapshots, not JPA entities.
- `occurredAt` is the business timestamp when order creation was recorded, not when the email was sent.
- `eventId` remains unchanged across redeliveries of **the same event**.
- The event is published only when the `orders` module has accepted the order-creation action under business rules. For after-commit listeners, side effects trigger after the order-creation transaction commits.

You cannot mechanically assert that `payableTotal` equals the sum of `quantity * unitPrice` if orders also include discounts, taxes, shipping fees, or rounding adjustments. The full formula belongs in the domain model and must be tested separately.

### 4.1. Java Record for the Snapshot Item

File `orders/events/OrderLine.java`:

~~~java
package com.acme.shop.orders.events;

import java.math.BigDecimal;
import java.util.Objects;

public record OrderLine(
        String sku,
        String nameAtPurchase,
        int quantity,
        BigDecimal unitPrice
) {
    public OrderLine {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(nameAtPurchase, "nameAtPurchase");
        Objects.requireNonNull(unitPrice, "unitPrice");

        if (sku.isBlank() || nameAtPurchase.isBlank()) {
            throw new IllegalArgumentException("Blank product field");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException("unitPrice must be >= 0");
        }
    }
}
~~~

`OrderLine` does not depend on `ProductEntity` or `OrderItemEntity`. Separating this record lets consumers use public information without being tied to how the `orders` module stores data.

### 4.2. Java Record for the Event

File `orders/events/OrderPlacedV1.java`:

~~~java
package com.acme.shop.orders.events;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

public record OrderPlacedV1(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        String currencyCode,
        BigDecimal payableTotal,
        List<OrderLine> items
) {
    public OrderPlacedV1 {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
        Objects.requireNonNull(currencyCode, "currencyCode");
        Objects.requireNonNull(payableTotal, "payableTotal");
        Objects.requireNonNull(items, "items");

        if (!currencyCode.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid currency code format");
        }
        if (payableTotal.signum() < 0) {
            throw new IllegalArgumentException("payableTotal must be >= 0");
        }
        items = List.copyOf(items);
        if (items.isEmpty()) {
            throw new IllegalArgumentException("items must not be empty");
        }
    }
}
~~~

`[A-Z]{3}` only checks the **shape** of the currency code; if the application requires supported ISO 4217 codes, validate further against an appropriate policy or currency catalog.

`List.copyOf(items)` creates an unmodifiable list through the accessor and detaches it from the caller's list. Because `OrderLine` is a record containing immutable types, a consumer cannot mutate elements and affect other listeners.

**Records only guarantee shallow immutability by Java's structure.** If a component is `List<MutableObject>`, `List.copyOf` does not make those `MutableObject` instances immutable. For nested fields like `byte[]`, `Date`, or mutable objects, defend with appropriate copying/encapsulation or redesign.

### 4.3. Example Data in JSON for Schema Discussion

~~~json
{
  "eventId": "f3fda048-d795-4ca9-8623-182e5c5c0c65",
  "orderId": "3ae686d3-3f75-4c78-a40b-bb2473c4ee04",
  "occurredAt": "2026-11-25T08:00:00Z",
  "currencyCode": "VND",
  "payableTotal": 550000,
  "items": [
    {
      "sku": "SKU-A",
      "nameAtPurchase": "Fountain pen",
      "quantity": 2,
      "unitPrice": 150000
    },
    {
      "sku": "SKU-B",
      "nameAtPurchase": "Notebook",
      "quantity": 1,
      "unitPrice": 250000
    }
  ]
}
~~~

The JSON snippet is an **illustrative representation of the data**, not a format that `ApplicationEventPublisher` is required to produce. When using a publication store or sending to a broker, persistence/serialization format depends on actual technology and configuration; verify numeric types, timestamps, field names, and reconstruction of the Java record.

## 5. Data Type Rules You Should Not Overlook

### 5.1. Identifiers: UUID or String?

Use `UUID` in the record if the system identifies records by UUID. If the business ID is a string (`ORD-2026-001`), use `String` with clear formatting and semantic rules rather than forcing a synthetic UUID.

`eventId` and `orderId` are **different**: one order can go through many events; a failed publication that gets redelivered still carries **the same `eventId`**. Generating a new `eventId` on each retry breaks deduplication based on event identity.

### 5.2. Money: Value and Currency Are a Pair

Do not use `double` for monetary values because binary floating-point rounding can affect comparisons and calculations. `BigDecimal` or a dedicated `Money` type is much easier to control.

`payableTotal = 550000` is insufficient without `currencyCode = "VND"`. When multiple currencies exist, consumers must never add amounts across different currencies into a single sum.

Do not assume decimal scale or rounding rules from a field name alone; document and test the business calculation rules.

### 5.3. Time: Instant and Semantics

`Instant` represents an absolute point in time. Distinguish:

- `occurredAt`: when the business event occurred.
- `publishedAt`: when the application published the event, if explicitly recorded.
- `processedAt`: when a listener completed processing.
- `scheduledFor`: a future planned business timestamp, which carries different semantics.

When a consumer needs a calendar date in a time zone, apply an explicit zone-selection rule; do not derive a business date from an `Instant` while ignoring time zones.

### 5.4. Null, Optional, and Collections

Conventions should state clearly which fields are **required**, which may be **absent**, and what absence means.

Practical rules:

- Core fields such as `eventId`, `orderId`, and `occurredAt` are normally non-null.
- `items = []` and `items = null` do not mean the same thing. In the `OrderPlacedV1` example, an order must contain at least one line item.
- Avoid using `Optional<T>` as a field on persisted events by default; how serializers handle `Optional` depends on the library.
- If a field can be absent, define how consumers handle it and test the missing-value case.

### 5.5. Enums and Value Codes

Java enums are convenient for internal status codes, yet adding or renaming enum values can break persisted payloads and consumers. When values expand frequently or cross system boundaries, consider string codes with a supported-values list, an unknown-value policy, and compatibility rules.

## 6. A Schema Must Describe State at a Point in Time

Suppose when a customer places an order, a product is named "Fountain pen" and priced at 150,000 VND. The next day, the catalog renames it to "Premium Signature Pen" and raises the price. The email listener fails initially and is later replayed.

If the event carried only `orderId` and the listener read the **current** catalog, the email might misrepresent the historical transaction. When confirmation emails require locked-in values, the schema should include `nameAtPurchase`, `unitPrice`, and amounts per the placement contract.

However, snapshots are not always mandatory. If a listener only needs to update the latest shipping status, querying a public API may be more appropriate. Decide using three questions:

1. Does the consumer need **data as of event time** or **the latest state**?
2. Can it query a public API without violating module boundaries?
3. When the consumer runs late or replays hours later, will the result still be business-correct?

A "rich event" design is an option for snapshot-oriented schemas, not a rule that every event must copy the entire aggregate.

## 7. Schema Placement in Spring Modulith Architecture

A directory structure with clear ownership:

~~~text
com/acme/shop/
├── ShopApplication.java
├── orders/
│   ├── events/
│   │   ├── package-info.java
│   │   ├── OrderPlacedV1.java
│   │   └── OrderLine.java
│   └── internal/
│       ├── OrderService.java
│       └── OrderRepository.java
├── notifications/
│   ├── package-info.java
│   └── internal/
│       └── OrderPlacedListener.java
└── reporting/
    ├── package-info.java
    └── internal/
        └── RevenueProjectionListener.java
~~~

Under default module detection, `orders`, `notifications`, and `reporting` are application modules. Classes inside `orders.internal` belong to `orders`' implementation and must not be imported directly by consumers.

When events live in a subpackage `orders.events`, expose that package as a named interface:

~~~java
// orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
~~~

In the `notifications` module:

~~~java
// notifications/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.acme.shop.notifications;
~~~

This makes it explicit that `notifications` references the **event contract** published by `orders`. It has no reason to use `orders.internal.OrderRepository`. Spring Modulith provides `ApplicationModules.verify()` to check declared boundaries and dependencies.

If event contracts are few and small, you may place events directly in the root `orders` package, which belongs to the module's default API; `@NamedInterface` is not mandatory for every event.

## 8. The Publisher Must Emit Verified Data

A simplified example of the `orders` module:

~~~java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.events.OrderLine;
import com.acme.shop.orders.events.OrderPlacedV1;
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

    public OrderService(OrderRepository repository,
                        ApplicationEventPublisher events,
                        Clock clock) {
        this.repository = repository;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public UUID placeOrder(PlaceOrderCommand command) {
        Order order = Order.create(command);
        repository.save(order);

        var snapshots = order.lines().stream()
                .map(line -> new OrderLine(
                        line.sku(),
                        line.nameAtPurchase(),
                        line.quantity(),
                        line.unitPrice()
                ))
                .toList();

        var event = new OrderPlacedV1(
                UUID.randomUUID(),
                order.id(),
                clock.instant(),
                order.currencyCode(),
                order.payableTotal(),
                snapshots
        );

        events.publishEvent(event);
        return order.id();
    }
}
~~~

`OrderRepository`, `Order`, and `PlaceOrderCommand` are illustrative domain types that must be defined in a real application; a `Clock` bean and appropriate ID-generation rules are required. The goal of the code is to show **where the snapshot is created within the transaction**.

The publisher should construct the event from business-calculated and verified values. Do not let listeners recalculate totals from current price tables when the total was already locked in by `orders`.

**Transaction boundary:** calling `publishEvent` inside `@Transactional` does not mean **every** listener waits for commit. A plain `@EventListener` may execute synchronously during the publish call. To run post-business processing only after a successful commit, choose an appropriate transactional listener.

## 9. Listeners Consume the Public Schema

A `notifications` consumer:

~~~java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.events.OrderPlacedV1;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    private final ConfirmationSender confirmations;

    OrderPlacedListener(ConfirmationSender confirmations) {
        this.confirmations = confirmations;
    }

    @ApplicationModuleListener
    void on(OrderPlacedV1 event) {
        confirmations.sendOrderSummary(
                event.eventId(),
                event.orderId(),
                event.currencyCode(),
                event.payableTotal(),
                event.items()
        );
    }
}
~~~

`ConfirmationSender` is an example component owned by `notifications`. The listener needs only the `OrderPlacedV1` schema; it does not know how `orders` stores or calculates totals on its entities.

`@ApplicationModuleListener` supports **asynchronous after-commit** processing with a dedicated transaction for the listener in Spring Modulith. Sending emails via an external system still needs its own idempotency and error-handling policy; the listener's database transaction does not make email delivery atomic with the database.

Multiple listeners can subscribe to the same event type; the schema must be stable enough for every consumer to interpret correctly, without dumping every module's data into it indiscriminately.

## 10. Distinguishing Event Schema, Schema Version, and Serialization

Three related but non-identical concepts:

- **Event schema:** the contract covering event type, fields, data types, and meaning.
- **Version:** how changes to the contract are identified over time.
- **Serialization:** how a Java event is converted into storage or transport data and read back.

A plain in-process Spring application event can be handled as a Java object **without JSON**. When using a persistent Event Publication Registry or exporting events to messaging infrastructure, how data is written and restored depends on the persistence integration/serializer in use.

For example, a system using JSON might design its own envelope representation:

~~~json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "eventId": "f3fda048-d795-4ca9-8623-182e5c5c0c65",
  "payload": {
    "orderId": "3ae686d3-3f75-4c78-a40b-bb2473c4ee04",
    "occurredAt": "2026-11-25T08:00:00Z",
    "currencyCode": "VND",
    "payableTotal": 550000,
    "items": [
      {
        "sku": "SKU-A",
        "nameAtPurchase": "Fountain pen",
        "quantity": 2,
        "unitPrice": 150000
      },
      {
        "sku": "SKU-B",
        "nameAtPurchase": "Notebook",
        "quantity": 1,
        "unitPrice": 250000
      }
    ]
  }
}
~~~

This is only **an illustrative structure when designing a custom envelope**; it is not Spring Modulith's default format. The sample data satisfies `OrderPlacedV1`'s invariants. If data arriving across an integration boundary is missing required fields or violates invariants (such as `items=[]`), the system must reject it or apply an explicit invalid-data policy.

**Note:** putting `V1` in the Java class name and adding `schemaVersion: 1` to an envelope are both versioning choices; neither is something Spring Modulith requires you to provide.

### Where Should You Version?

There are three common approaches:

| Approach | Example | Considerations |
| --- | --- | --- |
| Rename type on breaking changes | `OrderPlacedV1` → `OrderPlacedV2` | Legacy consumers must retain a V1 listener during transition if needed. |
| Put version in an envelope | `eventType=OrderPlaced`, `schemaVersion=2` | Requires serializer/router to identify version and map appropriately. |
| Keep one type with compatible changes | Add an optional field with a default | Must verify compatibility in both Java and persisted data. |

There is no single universal choice for every project. If only Java modules deploy in a single binary, source changes can happen together; however, **persisted publications** from earlier versions and out-of-process integrations can still impose cross-deployment compatibility requirements.

## 11. Schema Evolution: Which Changes Are Safe?

A change is compatible when **consumers and related persisted data actually continue to be interpreted accurately**. That depends on Java APIs, serializers, persistence configuration, and how consumers use the event.

| Change | Risk | How to Handle |
| --- | --- | --- |
| Renaming `payableTotal` to `amount` | Consumer source code and serialized data may fail to read. | Treat as a breaking change unless transitional mapping exists. |
| Changing `BigDecimal` to `String` | Breaks consumer types, parsers, and arithmetic. | Create a new contract or an explicit migration. |
| Adding optional `couponCode` | Record constructor changes; old/new serializers may differ. | Verify source compatibility, defaults, and deserialization of legacy data. |
| Removing `currencyCode` | Consumers lose the unit of money. | Breaking change; avoid removing while monetary amounts remain. |
| Adding an enum value | Consumers with exhaustive switches or older deserializers may fail. | Define unknown-value handling and run real tests. |
| Changing the meaning of `occurredAt` | Logic bugs even though `Instant` type is unchanged. | Never reuse a field for different semantics. |
| Adding a required field with no default | Old publications lack that data. | Requires schema conversion or a new event version. |
| Adding a field used only internally by the publisher | Unnecessarily expands the public API. | Avoid if it does not serve consumers. |

### 11.1. Changing a Record Can Break Source Compatibility

Initially:

~~~java
public record OrderPlacedV1(UUID eventId, UUID orderId) {}
~~~

Later changed to:

~~~java
public record OrderPlacedV1(
        UUID eventId,
        UUID orderId,
        String currencyCode
) {}
~~~

Existing `new OrderPlacedV1(eventId, orderId)` calls no longer compile unless a compatibility constructor is also provided. Even after updating all Java call sites, publications serialized before deployment may omit `currencyCode`. Your actual serializer must handle missing values, or another migration/versioning strategy is required.

Adding an "optional" field is **not automatically compatible** merely because the application intends to use `null`. Compatibility must be proven by tests.

### 11.2. Version Events When Business Semantics Change

Suppose `OrderPlacedV1` means an order was created, while a new design requires "paid" status before treating placement as successful. This change affects business rules and consumers; consider introducing a new event like `OrderPaymentConfirmed` when it represents a different fact, instead of silently altering `OrderPlacedV1`'s definition.

Changing a version does not substitute for accurately defining the event name and business fact.

## 12. Strategy for Rolling Out Schema Changes

A safe workflow for an event used by multiple modules:

1. **Inventory consumers:** list which listeners receive `OrderPlacedV1` and which fields they use.
2. **Classify breaking vs. non-breaking:** evaluate Java types, semantics, persisted payloads, and external integrations.
3. **Design a transition path:** keep V1 as long as needed, support V2 in parallel, or transform payloads on read.
4. **Create legacy data fixtures:** store serialized event representations from the previous version and verify the new application can read them.
5. **Test publisher and consumers:** verify complete payloads, rollback, and idempotency for each version.
6. **Inspect the Event Publication Registry:** check whether old incomplete publications remain before dropping V1 support.
7. **Deploy and monitor:** watch for deserialization errors, publication backlogs, and unexpected behavior.
8. **Remove legacy compatibility when safe:** only once affected consumers and publications no longer need V1.

For small changes within a single application that does not persist events, the workflow can be lighter. Even then, verify against **the real runtime environment** rather than just reading source code.

### Do Not Infer Ordering from the Schema

A unique `eventId` provides identity, **not ordering guarantees**. `occurredAt` is also insufficient to guarantee delivery order, especially with clock differences or asynchronous listeners.

If consumers must apply update events for the same aggregate in order, you may need a monotonically increasing `aggregateVersion`, keyed synchronization, or sequential processing. The schema can carry a version, yet **the delivery mechanism and consumer still have to enforce ordering rules**.

## 13. Event Publication Registry and Schema Re-readability

Spring Modulith includes an **Event Publication Registry** to track event delivery to transactional event listeners. When configured with a suitable storage backend, the system can persist incomplete publications and handle recovery/replay per configured policies.

Persisting publications introduces an important requirement: **consumers in the current version must understand events written by previous versions**, if those publications still need to be replayed.

~~~mermaid
sequenceDiagram
    participant O as orders
    participant R as Publication Registry
    participant N as notifications
    participant S as Data Store

    O->>R: Record V1 publication (when configured)
    O->>S: Commit order
    R-->>N: Deliver OrderPlacedV1 after commit
    N->>N: Transient processing failure
    Note over R,N: Publication remains incomplete
    Note over O,N: New application version is deployed
    R-->>N: Re-read and redeliver V1 during recovery
    N-->>R: Mark complete after successful processing
~~~

This is a **logical diagram**. The registry is not a message broker, and event persistence, deserialization, or automatic replay depends on the Spring Modulith integration and actual configuration. You cannot infer durability or retry policies solely from calling `publishEvent`.

When designing schemas, anticipate:

- Can legacy events still deserialize into the current Java types?
- If multiple event versions exist, which listener handles each version?
- While legacy publications remain, is it safe to delete the V1 class or rename its package?
- Do consumers handle duplicates safely when the registry replays events?
- Is there tooling to observe incomplete publications by event type/schema version?

## 14. How Schemas Support Retries and Idempotency

A common scenario:

1. `OrderPlacedV1` is recorded; `orders` commits successfully.
2. The `notifications` listener sends the confirmation email successfully.
3. The application stops before processing is marked complete.
4. The publication is replayed.
5. The listener risks sending the email twice.

A schema with a stable `eventId` lets listeners establish a deduplication key, such as `(consumerName, eventId)`. An illustrative table:

~~~sql
CREATE TABLE consumed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id VARCHAR(36) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

A consumer can enforce a unique constraint and record the processing result in the same transaction when its side effect updates data in **the same database/transaction manager**. Do not use separate `exists` then `insert` checks under concurrency, because two threads can both observe "not yet present."

For external side effects like sending emails, there is no default atomic transaction spanning the database and the email provider. Use a downstream idempotency key (if supported) or design a dedicated delivery/reconciliation mechanism. Marking "processed" before actually sending and skipping all retries can **lose emails** if sending fails.

**A good schema helps identify duplicate deliveries; it does not by itself provide exactly-once delivery or exactly-once side effects.**

## 15. Privacy Is a Schema Constraint

Events can be received by multiple listeners and persisted for recovery. Therefore, adding a sensitive field to a schema affects not only the compiler, but also **data access scope and retention lifetime**.

Fields requiring careful consideration:

| Field | Risk | Suggested Design |
| --- | --- | --- |
| `customerEmail` | May be visible to consumers that do not need email, or leaked in logs. | Include only when a recipient snapshot is needed and controlled; otherwise use an appropriate API. |
| `shippingAddress` | Personal data that may change. | Include only what is truly necessary; control storage/access. |
| `paymentCardNumber` | Highly sensitive payment data. | Never place in shared application events. |
| `accessToken` | May leak via logs/registry. | Never put secrets in events. |
| `items` | May reveal purchasing behavior. | Limit full logging and restrict receiving consumers. |

Distinguish between **a consumer allowed to import the event contract** and **a consumer with a business justification to receive specific data**. A shared event with an overly rich payload expands data exposure beyond necessity. When consumers need substantially different data, consider splitting contracts/events with distinct business meanings or using controlled query APIs.

## 16. Testing Schemas: Multiple Layers of Defense

### 16.1. Testing Record Invariants and Immutability

~~~java
package com.acme.shop.orders.events;

import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderPlacedV1ContractTest {

    @Test
    void copiesInputItemsAndRejectsMutation() {
        var input = new ArrayList<OrderLine>();
        input.add(new OrderLine(
                "SKU-A", "Fountain pen", 2, new BigDecimal("150000")
        ));

        var event = new OrderPlacedV1(
                UUID.randomUUID(),
                UUID.randomUUID(),
                Instant.parse("2026-11-25T08:00:00Z"),
                "VND",
                new BigDecimal("300000"),
                input
        );

        input.clear();

        assertEquals(1, event.items().size());
        assertThrows(
                UnsupportedOperationException.class,
                () -> event.items().clear()
        );
    }

    @Test
    void rejectsMissingBusinessData() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new OrderLine(
                        "SKU-A", "Fountain pen", 0, BigDecimal.TEN
                )
        );
    }
}
~~~

These tests verify **contract** invariants. They do not yet prove that the event is published after business logic or handled properly by listeners.

### 16.2. Testing Publishers and Consumers by Module

Spring Modulith provides `@ApplicationModuleTest` and `PublishedEvents` to verify published application events. For order creation, verify that `OrderPlacedV1` carries the expected `orderId`, `currencyCode`, `payableTotal`, and `items` of the finalized order.

On the consumer side, test:

- A valid schema produces the expected email content or projection.
- When the order-creation transaction rolls back, **after-commit** listeners do not run.
- Reprocessing the same event multiple times causes no duplicate side effects.
- Listeners do not need to import internal repositories/entities from `orders`.

### 16.3. Testing Serialization and Replay

When using persisted publications, test with **the system's actual serializer and storage integration** to verify:

1. Serializing and deserializing a multi-line-item event yields equivalent data.
2. A serialized fixture from the previous version remains readable after an upgrade, if compatibility is promised.
3. Events with missing fields, invalid nulls, or unknown enums are handled under a clear policy.
4. Backlogged publications can be recovered without causing duplicate consumer side effects.

Tests comparing only hand-written JSON are **insufficient** if the real registry uses a different format or mapping.

### 16.4. Testing Module Boundaries

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTest {

    @Test
    void respectsApplicationModuleContracts() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This check catches boundary violations, such as `notifications` importing `orders.internal.OrderRepository`. Schema types should be exposed via the module's public API or an appropriate named interface.

## 17. Observing and Diagnosing Contract Errors

When a publication fails or fails to deserialize after deployment, logs should be informative enough to identify the source without leaking full payloads:

| Observable Field | Purpose |
| --- | --- |
| `eventType`, `schemaVersion` (if any) | Identifies the contract being read. |
| `eventId`, `orderId` | Traces the event and business entity. |
| `publisherModule`, `listenerName` | Pinpoints the emitter and failing consumer. |
| `occurredAt`, `processedAt` | Measures processing latency. |
| `attempt`, `errorCode` | Diagnoses retries and recurring failures. |
| `publicationStatus` | Identifies incomplete publications. |
| `payloadSize` | Warns if schemas grow excessively large. |

Example **application-defined** log format, not default Spring Modulith output:

~~~text
event=OrderPlacedV1 eventId=f3fd... listener=notifications status=FAILED attempt=1 reason=SMTP_TIMEOUT
event=OrderPlacedV1 eventId=f3fd... listener=notifications status=COMPLETED attempt=2
~~~

Do not log addresses, tokens, or entire line items unnecessarily. Monitor deserialization error rates, incomplete publication backlogs, processing latency, and events lacking listeners supporting their version.

## 18. Common Schema Design Mistakes

### 18.1. Ambiguous Fields

~~~java
public record OrderPlaced(UUID orderId, double amount) {}
~~~

`amount` lacks a currency, does not state whether tax is included, and `double` is unsuitable for business money. Use precise names, `BigDecimal`, a currency code, and documented semantics.

### 18.2. Passing Entities Instead of Data Contracts

~~~java
public record OrderPlaced(OrderEntity order) {}
~~~

The schema drags in persistence implementation, mutable state, and lazy loading. Consumers may fail after commit or become coupled to `orders` internals. Replace with an immutable, minimal, public snapshot record.

### 18.3. Silently Changing the Meaning of Existing Fields

The field name `occurredAt` remains unchanged, yet shifts from order creation time to email completion time. Daily reporting consumers will silently go wrong. Use an accurately named field/event type or a planned schema version.

### 18.4. Using One Event for Every Fact

`OrderChanged` with dozens of optional fields makes it hard for consumers to tell what actually changed. When the domain has distinct facts, consider separate schemas such as `OrderPlaced`, `OrderCancelled`, and `OrderShipped`.

### 18.5. Assuming Adding a Field Is Non-Breaking

A Java record changes its canonical constructor, legacy payloads lack the field, and serializers may not apply expected defaults. Test both source code and relevant persisted data.

### 18.6. Using `orderId` as the Deduplication Key for All Events

One order can emit many events. Consumers must identify the specific **event occurrence** or corresponding business key rather than assuming every `orderId` is processed at most once.

### 18.7. Mistaking a Complete Schema for Reliable Delivery

A well-crafted schema does not stop a process from crashing between sending an email and the registry marking completion. You still need transaction strategies, publication registry/recovery, idempotency, testing, and observability.

## 19. Checklist Before Publishing a New Event

| Question | What to Confirm |
| --- | --- |
| Which fact does the event describe? | Clear name and consistent emission conditions. |
| Which module owns it? | Contract is exported by the publishing module. |
| Who are the consumers? | Receiving modules know required fields without accessing internals. |
| Is there a distinct event ID? | Use a stable ID for tracing/replay when required by the domain. |
| Which fields are required vs. optional? | Clear nullability, emptiness, formatting, and invariants. |
| Are units and time semantics specified? | Consistent currency, amount semantics, and timezone/`Instant`. |
| Is the payload immutable? | Copy collections; never pass mutable entities. |
| Is any data sensitive or oversized? | Include only purposeful data; enforce limits and retention rules. |
| Can it be re-read after an upgrade? | Legacy schema fixtures, serializer, and listener compatibility. |
| What if the event is redelivered? | Consumers implement idempotency suited to their side effects. |
| What if the transaction rolls back? | Listeners use the phase matching business requirements. |
| What if a listener fails? | Registry/retry/recovery and monitoring configured as needed. |
| Are module tests in place? | Publisher, consumer, boundaries, schema, rollback, and replay tests. |

## 20. Hands-On Exercise: Evolving a Schema Across Versions

Start with `OrderPlacedV1` containing `eventId`, `orderId`, `occurredAt`, `currencyCode`, `payableTotal`, and `items`.

**Part A — Build the Contract**

1. Write the record and invariants as shown; verify non-empty `items`, `quantity > 0`, and `payableTotal >= 0`.
2. Create an order with 2 line items totaling 550,000 VND, and publish the event from the `orders` module.
3. Write a `notifications` listener that uses the snapshot to build confirmation content without accessing `OrderRepository`.
4. Test that the event remains unchanged when the caller mutates the input item list after constructing the record.

**Part B — Change the Schema**

The product team requests adding an optional discount code. Analyze adding `couponCode` to the record: which consumers use it, how absence is represented, whether old constructors still compile, and whether old publications can still be read back. Choose between keeping V1 with a verified compatibility strategy or creating V2 with a transition plan, and justify your decision.

**Part C — Verify Reliability**

1. Intentionally cause the `notifications` listener to fail on the first attempt.
2. Use the configured Event Publication Registry recovery mechanism to replay the publication.
3. Verify `eventId` stays unchanged across replay and the consumer does not send two emails if the prior attempt already succeeded.
4. Simulate a legacy-version payload and verify the system's serializer can read it under the new application version.
5. Log `eventType`, `eventId`, `listener`, status, and error without exposing sensitive data.

**Self-Check Questions:** Why can an event with plenty of Java fields still be a bad contract? When does adding an optional field become a breaking change? What is the difference between `eventId` and `orderId` during retries? Why must schema versions and the publication registry be designed together?

**Remember:** An event schema is a **public business contract with a lifecycle longer than a single method call**. In Spring Modulith, a clear schema enables publishers and listeners to communicate across module boundaries, while immutability, field semantics, versioning, serializer compatibility, retries, and idempotency determine whether the contract can operate reliably across after-commit processing and replay.
