# Immutable Events in Spring Modulith

## 1. Why should events be immutable?

In a modular architecture, an **application event** is a message describing a business fact that has occurred, such as `OrderPlaced` or `PaymentCompleted`. The publishing module announces what happened; interested modules receive and handle it according to their own responsibilities.

An event is considered **immutable** when its meaningful state **cannot be changed after creation**. The exact same event passed to multiple listeners, processed asynchronously, or retried must carry the exact same original business data.

In the `SPRING_MODULITH_APPLICATION_EVENTS` learning module, immutability helps achieve the following goals:

- **Protecting module boundaries:** listeners receive a clear data contract without holding and directly mutating the publisher's internal entities.
- **Preventing unintended modifications:** one listener cannot mutate the payload and cause another listener to see different data.
- **Supporting post-commit and asynchronous processing:** the event is a snapshot of necessary data at publication time, independent of objects continuing to be mutated on other threads.
- **Simplifying testing and reprocessing:** multiple deliveries of the same event can be reconciled via `eventId`, `orderId`, and original values.
- **Easier version control:** the event contract has explicitly defined fields and types, facilitating intentional changes.

Example: when an order is finalized with a total of 250,000 VND, the `OrderPlaced` event should always reflect that finalized state. If other code mutates the total via a shared reference after the event is published, the billing module might see a different value from the notifications module.

> **An immutable event does not guarantee that event delivery succeeds.** Immutability belongs to payload design; transactions, the Event Publication Registry, retries, and idempotency address other aspects of reliable event delivery.

## 2. Immutability has multiple levels

In Java, there is a difference between **cannot reassign a reference** and **cannot mutate the data state that the reference points to**.

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>();
source.add("SKU-01");

final List<String> items = source;
// items = new ArrayList<>();  // Reference cannot be reassigned.
items.add("SKU-02");          // List contents can still be mutated.
```

The `final` keyword only prevents reassigning the variable or field. It **does not freeze** the referenced `ArrayList` object.

| Concept | Meaning | Example |
| --- | --- | --- |
| `final` field | The field's reference or value cannot be reassigned after initialization | `private final List<String> items` |
| Unmodifiable object | Mutation operations cannot succeed through that interface | `List.copyOf(items)` |
| Shallow immutability | Fields cannot be reassigned, but nested objects inside can still mutate | `record Event(List<MutableItem> items)` |
| Practically deep immutability | All data observable through the event's components remains stable | `record Event(List<ImmutableItem> items)` with defensive list copy and immutable items |

For an event to be genuinely safe when shared across multiple listeners, you must consider **collections**, **arrays**, **nested objects**, **getters/accessors**, and **references reused from business entities**.

## 3. Why are Java records a good fit?

Since Java 16, `record` has been a concise way to declare a value-carrying data type. Java automatically provides the canonical constructor, accessors, `equals()`, `hashCode()`, and `toString()` based on record components.

Example event containing only immutable types:

```java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt) {
}
```

Record component fields are `private final`; accessors like `orderId()` return the component's value. `UUID` and `Instant` are immutable types. If inputs are valid, this payload has stable state after initialization.

The fields here have distinct roles:

- `eventId`: identifies **the specific event occurrence**, useful for correlating publications and deduplicating processing.
- `orderId`: identifies **the business object** described by the event; one order can have many different events.
- `occurredAt`: the timestamp when the business logic or publisher recorded the event, **not automatically the transaction commit time or listener receipt time**.

Records reduce boilerplate, but **do not provide deep immutability by default**. If a component is a `List`, `Map`, array, or mutable object, its internal contents can still be mutated.

### 3.1. Do not use JPA entities as event payloads

One anti-pattern is publishing a module's entity object directly:

```java
// Example NOT recommended for use
public record OrderPlaced(OrderEntity order) {}

// orders mutates the entity after publishing the event:
publisher.publishEvent(new OrderPlaced(order));
order.setStatus(OrderStatus.CANCELLED);
```

Two problems arise:

1. The payload holds a **direct reference to a mutable object**. Values observed by listeners may differ from the data when the event was published.
2. `OrderEntity` is a data-implementation detail of the `orders` module. If the `inventory` module has to import that entity type, the event contract leaks internal coupling and may violate Spring Modulith boundaries.

JPA entities may also contain lazy relationships, proxies, circular references, or sensitive data. Those factors make events hard to test and can cause issues when a publication persistence mechanism needs to store the payload durably.

Use **values extracted and snapshotted** from the entity; include only fields that consuming modules genuinely need.

## 4. Designing an immutable event with nested data

Suppose the `orders` module must announce the list of ordered items so the `inventory` module can reserve stock. A clear payload may include `eventId`, `orderId`, `occurredAt`, and line items.

Java 17+ example:

```java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        List<LineItem> items) {

    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
        Objects.requireNonNull(items, "items");

        items = List.copyOf(items);
        if (items.isEmpty()) {
            throw new IllegalArgumentException("items must not be empty");
        }
    }

    public record LineItem(UUID productId, int quantity) {
        public LineItem {
            Objects.requireNonNull(productId, "productId");
            if (quantity <= 0) {
                throw new IllegalArgumentException(
                    "quantity must be positive");
            }
        }
    }
}
```

Key design points here:

1. `OrderPlaced` is a record, so components cannot be reassigned after construction.
2. `items = List.copyOf(items)` creates an unmodifiable list that will not change simply because the caller continues modifying the **source list**.
3. Each element is a `LineItem`, a record containing only immutable `UUID` and `int`. Therefore elements also have no mutable state for listeners to alter.
4. Each record's compact constructor validates inputs at creation time, preventing events with a null `eventId` or invalid item quantities.
5. `List.copyOf` rejects `null` elements; no null element can sneak into `items`.

Note: `List.copyOf` creates a **structural copy or reuses an already unmodifiable list** per its API contract. The key guarantee is that callers cannot alter the event's list via the source list and the event provides no mutating operations. `List.copyOf` **does not deep-clone each element**, making immutable `LineItem` essential.

### 4.1. Verifying the event cannot be mutated after creation

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

UUID productId = UUID.randomUUID();
List<OrderPlaced.LineItem> source = new ArrayList<>();
source.add(new OrderPlaced.LineItem(productId, 2));

OrderPlaced event = new OrderPlaced(
    UUID.randomUUID(),
    UUID.randomUUID(),
    Instant.now(),
    source
);

source.clear();                 // Modifies only the source list.
assert event.items().size() == 1;

// event.items().clear();       // UnsupportedOperationException.
// event.items().get(0).quantity = 3; // Cannot assign to a record component.
```

The example uses `assert` to illustrate the idea; in automated tests, use JUnit assertions rather than relying on the JVM `-ea` flag.

## 5. Common immutability traps

### 5.1. Record containing a mutable collection

```java
import java.util.List;

// Anti-pattern: record is only shallowly immutable.
public record BadOrderPlaced(List<String> productCodes) {}
```

```java
List<String> codes = new java.util.ArrayList<>();
codes.add("SKU-01");
BadOrderPlaced event = new BadOrderPlaced(codes);

codes.add("SKU-02");       // event.productCodes() also observes SKU-02.
event.productCodes().clear(); // Listeners can mutate the payload.
```

The fix is defensive copying in the constructor:

```java
public record BetterOrderPlaced(List<String> productCodes) {
    public BetterOrderPlaced {
        productCodes = List.copyOf(productCodes);
    }
}
```

Because `String` is immutable, a list of strings copied as shown meets this example's stability requirements.

### 5.2. `Collections.unmodifiableList` does not create a snapshot

```java
List<String> source = new java.util.ArrayList<>();
source.add("SKU-01");
List<String> view = java.util.Collections.unmodifiableList(source);

source.add("SKU-02");
// view still observes SKU-02 because it only wraps the same source list.
```

`Collections.unmodifiableList(source)` blocks mutations **through the view**, but does not protect against other code mutating `source`. When constructing an event, create an independent snapshot, such as `List.copyOf(source)`.

### 5.3. `List.copyOf` does not freeze mutable elements

```java
class MutableLine {
    int quantity;
    MutableLine(int quantity) { this.quantity = quantity; }
}

public record LeakyEvent(List<MutableLine> lines) {
    public LeakyEvent {
        lines = List.copyOf(lines);
    }
}
```

Even though elements cannot be added to or removed from `lines`, callers or listeners can still modify `event.lines().get(0).quantity`. Use a `record LineItem(...)` with immutable components, or perform a controlled **deep copy** when inputs are mutable objects.

### 5.4. Arrays and mutable date/time types

```java
public record UnsafePayload(byte[] checksum) {}
```

The record constructor stores the input array reference; the `checksum()` accessor returns that same array. Callers or listeners can mutate the bytes. If an array is truly required, you must **clone on receipt and clone on return**:

```java
import java.util.Objects;

public record SafePayload(byte[] checksum) {
    public SafePayload {
        checksum = Objects.requireNonNull(checksum).clone();
    }

    @Override
    public byte[] checksum() {
        return checksum.clone();
    }
}
```

Additional note: arrays have reference-based `equals()`; a record containing an array retains default `equals()`/`hashCode()` semantics based on array reference comparison. If you need comparison by **byte contents**, consider another value type or explicitly implement appropriate semantics.

Similarly, `java.util.Date` is mutable; use `java.time.Instant`, `LocalDate`, or an immutable time type matching the business semantics. For `Map<K,V>`, `Map.copyOf` only protects the map's structure; keys and values must be evaluated separately.

## 6. Creating a snapshot at the publisher boundary

An event is a **report of what has happened**. Therefore, the publisher should snapshot stable business data right at the moment it decides to publish, rather than passing references to entities or collections still managed by the ORM.

Suppose the orders module has an `Order` entity, where each line has `productId` and `quantity`. The snippet below illustrates building an event from the newly saved data:

```java
// Illustrative snippet in OrderService; Order/Repository are internal types.
@Transactional
public UUID placeOrder(PlaceOrderCommand command) {
    Order order = repository.create(command);

    var lines = order.getLines().stream()
        .map(line -> new OrderPlaced.LineItem(
            line.getProductId(),
            line.getQuantity()))
        .toList();

    var event = new OrderPlaced(
        UUID.randomUUID(),
        order.getId(),
        java.time.Instant.now(),
        lines
    );

    publisher.publishEvent(event);
    return order.getId();
}
```

`OrderPlaced.LineItem` and `OrderPlaced` snapshot **values**, not entities. The snippet relies on illustrative `repository.create(...)` and `Order` APIs, not a complete runnable application.

Two design decisions should be kept separate:

- **What happens at publication time:** the payload is constructed from current business state. The example's `occurredAt` is when the event object is created, not necessarily the transaction commit time.
- **What happens at processing time:** listeners may run after commit or later upon retry. Current database data when a listener runs may have kept changing, whereas the snapshot inside the event remains fixed.

If a listener needs to process the exact **product quantities at placement time**, the event should carry those quantities. If a listener needs the **latest state**, it can receive only `orderId` and read via an appropriate public API, accepting that the read state may differ from when the event was published.

### 6.1. Small payloads with clear business meaning

Not every event needs to carry all line items. Choose data based on processing needs and desired inter-module independence:

| Payload design | Suitable when | Trade-off |
| --- | --- | --- |
| `OrderPlaced(UUID eventId, UUID orderId)` | Listeners only need the order ID to perform a follow-up step | May require calling an API/query to fetch details |
| `OrderPlaced(..., List<LineItem> items)` | Inventory needs the exact quantities at order creation time | Larger payload; more contract fields to manage |
| Passing the full `OrderEntity` in the event | Should not be used as an inter-module contract | Leaks implementation, mutable data, lazy-loading and serialization risks |

Avoid copying sensitive personal data or unnecessary contents into events, especially when the system may persist publications or export diagnostic information.

## 7. Immutable events and module boundaries

For a listener in the `inventory` module to use `OrderPlaced` validly, the event type must reside in `orders`' **published API**. Place the event directly in the `orders` root package, or in `orders.events` exposed via a named interface:

```java
// orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

To allow `inventory` to reference only this group of events, use:

```java
// inventory/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.example.shop.inventory;
```

Then the `inventory` module depends on the **immutable value contract `orders::events`**, not on `orders`' internal repositories, services, or entities.

```mermaid
flowchart LR
    O["orders.internal / OrderService"] -->|"publishEvent"| E["orders::events / Immutable OrderPlaced"]
    E -->|"listen"| I["inventory / Listener"]
    E -->|"listen"| B["billing / Listener"]
    O -.->|"no need to import"| I
    O -.->|"no need to import"| B
```

An immutable contract helps restrict cross-module data mutation. It **does not replace** architectural verification with `ApplicationModules.of(ShopApplication.class).verify()`, nor does it stop one module from calling another module's repository directly if boundary rules are not enforced in the project.

## 8. Immutable events in post-commit, asynchronous, and retry processing

In the Spring Framework, `ApplicationEventPublisher.publishEvent(event)` publishes an event; by itself it does not mean every listener runs asynchronously or after commit. A standard `@EventListener` executes synchronously during publication by default.

With Spring Modulith, `@ApplicationModuleListener` is a convenient choice for handling cross-module events after commit, asynchronously, and in a separate transaction when configured appropriately:

```java
package com.example.shop.inventory.internal;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {
    private final StockReservationService reservationService;

    OrderPlacedListener(StockReservationService reservationService) {
        this.reservationService = reservationService;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        reservationService.reserveOnce(
            event.eventId(),
            event.orderId(),
            event.items()
        );
    }
}
```

`StockReservationService.reserveOnce(...)` is a **hypothetical** internal business API in the inventory module. It must be implemented to handle transactions, deduplication, and stock updates according to actual policy.

### 8.1. One event, multiple processing timestamps

```mermaid
sequenceDiagram
    participant O as Orders Publisher
    participant T as Transaction
    participant E as Immutable OrderPlaced
    participant I as Inventory Listener
    participant B as Billing Listener
    O->>T: Save order, publish OrderPlaced
    T-->>O: Commit succeeds
    E-->>I: Deliver event data after commit
    E-->>B: Deliver event data after commit
    Note over I,B: Each listener reads the same snapshot
```

The diagram shows two listeners configured for post-commit execution. Execution order and completion times across listeners can vary; do not assume the inventory listener always runs before the billing listener.

Because listeners may run concurrently or long after the publisher created the event, immutability reduces the risk of *data races caused by mutating a shared payload*. However, event immutability **does not make database operations inside listeners automatically thread-safe** and does not replace business data synchronization rules.

### 8.2. Event Publication Registry, retries, and idempotency

When the order-creation transaction commits but a listener fails, an immutable event ensures that reprocessing uses **the exact same business data**. Spring Modulith provides the **Event Publication Registry** to track publications to transactional event listeners when the application configures an appropriate persistence mechanism.

The registry can record incomplete publications to support detection and reprocessing. Retry mechanics, replay schedules, trigger timing, and durable storage depend on the specific version, dependencies, and configuration. Using an immutable record or adding a listener annotation alone **does not automatically guarantee** automatic retries, at-least-once, or exactly-once delivery in every scenario.

Immutability and **idempotency** complement each other:

- **Immutability:** `eventId`, `orderId`, and `items` always carry the same content when reprocessing the same publication.
- **Idempotency:** listeners check processing keys, unique constraints, or business state so stock is not reserved or payment charged twice when an event is redelivered.
- **Observability:** monitor incomplete publication counts, lag duration, failure counts, and duplicate counts to confirm the system operates properly.

Do not generate a new `eventId` on each **retry of the same event**: doing so prevents listeners from recognizing a redelivery. Only when a **new** business event occurs should the new event receive its own identifier.

## 9. Version compatibility and persistence

An immutable event is an **inter-module contract**, so structural changes to the record must be managed like API changes.

Example initial event:

```java
public record OrderPlaced(UUID eventId, UUID orderId) {}
```

Later, the business wants to add `occurredAt`. Changing the constructor to three components can force all instantiation sites and some listeners to be updated:

```java
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        java.time.Instant occurredAt) {}
```

Applications running from the same codebase can update synchronously in one build, but **previously persisted event publications** (if any) or external systems consuming the event may still rely on the old payload version. Consider:

1. **Has the business meaning changed?** Changing from “order created” to “order paid” is a semantic change; do not just alter old contents while keeping the name `OrderPlaced`.
2. **Are there pending publications?** If the registry stores serialized payloads, upgrading event types or serializers can affect recovery/republication.
3. **Is an event version needed?** A new event type or contract version can be introduced for breaking changes, paired with a tested migration procedure.
4. **Should only optional fields be added?** That depends on domain rules and serialization mechanics; do not assume `null` is a valid default for all data.

**Technical note:** Standard Spring application events are passed as in-process objects. **Serialization/deserialization** for persistence or replay depends on the Event Publication Registry mechanism and configured converters. An immutable record does not by itself guarantee serialization compatibility across all versions.

## 10. Testing immutability properties

A solid design should include dedicated tests for payload state alongside tests for event publication and consumption flows.

### 10.1. Testing defensive protection of source and returned lists

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderPlacedTest {

    @Test
    void eventKeepsStableItemsSnapshot() {
        var original = new ArrayList<OrderPlaced.LineItem>();
        original.add(new OrderPlaced.LineItem(UUID.randomUUID(), 2));

        var event = new OrderPlaced(
            UUID.randomUUID(),
            UUID.randomUUID(),
            Instant.parse("2026-01-01T00:00:00Z"),
            original
        );

        original.clear();
        assertEquals(1, event.items().size());
        assertThrows(UnsupportedOperationException.class,
            () -> event.items().clear());
        assertEquals(2, event.items().get(0).quantity());
    }

    @Test
    void eventRejectsInvalidQuantities() {
        assertThrows(IllegalArgumentException.class,
            () -> new OrderPlaced.LineItem(UUID.randomUUID(), 0));
    }
}
```

The test above ensures callers cannot mutate the list inside the event via the source reference and listeners cannot alter the event's collection. The immutable `LineItem` type protects element data as well.

### 10.2. Other necessary test categories

| Test type | What to verify |
| --- | --- |
| Event unit tests | Constructor rejects invalid data; nested data cannot be mutated inadvertently |
| Publisher tests | Payload accurately reflects business state at publish time; `eventId` is created once |
| Module boundary tests | Listeners import only published event contracts; do not use publisher entities/repositories |
| After-commit tests | Post-commit listeners perform no business work when the publisher's transaction rolls back |
| Retry/idempotency tests | Redelivering the same event does not duplicate work; payload remains unchanged across attempts |
| Persistence/compatibility tests | If using a persistent registry, data can be stored and recovered under the active configuration and version |

Do not rely on a record's `final` fields as sole proof of immutability. Explicitly try mutating input collections, nested elements, and data returned by accessors in tests.

## 11. Checklist before publishing an immutable event

1. **The event describes a business fact:** named in past-occurrence form (`OrderPlaced`, `PaymentCompleted`), with appropriate timestamp and identifiers.
2. **No internal entities carried:** payload uses value types, not JPA entities or mutable objects shared across modules.
3. **Nested data is also immutable:** a `record` is insufficient if it contains `List<MutableItem>`, a `Map` with mutable values, or an array.
4. **Snapshot at the publishing boundary:** use `List.copyOf`/`Map.copyOf` as appropriate, convert mutable items to immutable DTOs, and guard accessors if needed.
5. **Validate inputs:** prevent unexpected `null` values, negative quantities, or payloads missing mandatory business data.
6. **Protect module APIs:** expose events via the API package or `@NamedInterface`; verify `allowedDependencies` and `ApplicationModules.verify()`.
7. **Design processing timing:** align listeners with transactions, avoiding confusion between publish time and post-commit processing.
8. **Prepare for reprocessing:** events have stable IDs, listeners enforce idempotency policies, and appropriate publication tracking and failure observability are in place.
9. **Manage contract changes:** assess impact on listeners, backlogged publications, and serialization if applicable.

**Key takeaway:** An immutable event is an **unchangeable snapshot of what happened in the business domain**, expressed through a small, clear data contract safe to share across modules. Java `record`s provide a strong foundation, but mutable components must be actively snapshotted. In Spring Modulith, this design supports low-coupling communication; end-to-end reliability still requires post-commit processing, publication tracking, retries, idempotency, testing, and observability.
