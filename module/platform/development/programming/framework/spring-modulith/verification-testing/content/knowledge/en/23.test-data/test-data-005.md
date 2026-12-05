# Stable Identifiers for Events and Entities

> **Chapter:** Test data  
> **Learning Module:** `SPRING_MODULITH_VERIFICATION_TESTING` — verify Spring Modulith architectural boundaries with `ApplicationModules` and module dependency rules; practice `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates to prevent illegal dependencies and regressions.

## 1. The Problem: One Order, Many IDs — Which Ones Must Stay Stable?

An order in `orders` has `orderId = A`. When placed successfully, the module emits `OrderPlaced` with `eventId = E1`. The broker delivers the event to `billing` twice because the first delivery was unacknowledged. If the consumer relies on a **stable `eventId`** for the same event, it can recognize the second delivery as a duplicate and avoid recording two payments.

However, if the sender calls `UUID.randomUUID()` **every time it re-sends** the same event, the redelivery carries `eventId = E2`. The consumer treats it as a new event and easily creates duplicate side effects. Conversely, if every event for an order uses `eventId = orderId`, the system might confuse `OrderPlaced` with `OrderCancelled` — two distinct business events belonging to the same entity.

Tests suffer from the exact same mistakes:

- Calling a fixture invokes `UUID.randomUUID()` every time, causing `expectedEventId` to mismatch the real event and making logs hard to reproduce.
- An entire suite shares one hardcoded UUID for every row in the same database, causing key collisions when running in parallel.
- A test compares two entity instances across every field to conclude they share the same identity, even after state changed.
- A consumer test sends a "duplicate event" yet generates a brand-new `eventId`, failing to test idempotency at all.
- An `@ApplicationModuleTest` only asserts "an event was published", without checking `eventId`, `orderId`, and correlation between input and output.

**Learning goal:** clearly distinguish **which identifiers must stay the same and which must differ** across entities, commands, events, redeliveries, and test scenarios.

After this lesson, you will be able to:

1. Distinguish `entity/aggregate ID`, `event ID`, `correlation ID`, `causation ID`, `idempotency key`, and transport message ID.
2. Create fixtures with stable IDs so assertions and CI reports are reproducible, without causing DB test collisions.
3. Write Java/JUnit tests proving entity IDs stay constant, events carry their own identities, and the payload of a logical event does not change on redelivery.
4. Test consumer deduplication against duplicate delivery; understand why in-memory dedup differs from production unique constraints and transactions.
5. Use `@ApplicationModuleTest` and `PublishedEvents` to verify event ID, entity ID, and correlation against the module contract.
6. Integrate identity tests into unit, event, DB/integration, and architectural quality gates without touching another module's `internal` package.

## 2. Map of Identifier Types

These ID types commonly appear side by side in event-driven systems:

| Identifier | Owner | When does it stay the same? | When is a new ID needed? |
| --- | --- | --- | --- |
| **Entity/aggregate ID** (`orderId`) | `Order` aggregate in `orders` | Across the entire lifecycle of the **same order** | When creating a **different** order |
| **Domain event ID** (`eventId`) | One **logical event occurrence**, e.g., `OrderPlaced` | When storing, replaying, or redelivering **the exact same event** | When a **new business event** occurs |
| **Correlation ID** (`correlationId`) | A tracked flow/request/business workflow | May stay the same across multiple messages in the same flow | When starting a new flow per tracing conventions |
| **Causation ID** (`causationId`) | Links the event/action that directly caused the current message | Preserves the direct cause of an event | When a new event has a different direct cause |
| **Idempotency key** | A business command requested by the caller to take effect at most once | When **retrying the same command** per contract | When the caller genuinely requests a new action |
| **Transport message ID** | Broker or transport layer | Depends on broker; may not survive republishing | May differ per envelope/delivery |
| **Publication/registry ID** | Infrastructure tracking event publication, if present | Per the registry's contract | Should not be conflated with business `eventId` |

**Never treat these IDs as equivalent simply because they share the `UUID` type.** Two values may happen to match in a contrived fixture while carrying entirely different semantics.

### 2.1. An Illustrative Timeline

```text
Client command:
  orderId = O1, correlationId = C1, idempotencyKey = K1

orders creates order:
  Entity Order(id = O1)

orders publishes OrderPlaced:
  eventId = E1, orderId = O1, correlationId = C1

Broker delivers OrderPlaced attempt #1:
  eventId = E1, orderId = O1

Broker redelivers the exact same event:
  eventId = E1, orderId = O1       <- do NOT mint E2

orders handles a cancellation request in another workflow:
  OrderCancelled(eventId = E2, orderId = O1, correlationId = C2)

A new order:
  Order(id = O2)                   <- distinct from O1
```

`E1` and `E2` differ because they represent **two events**. `O1` stays constant because both events concern **the same order**. `C1` and `C2` may match or differ depending on workflow definitions; never use correlation ID as a unique event key.

```mermaid
flowchart LR
    CMD["PlaceOrderCommand\norderId O1 · correlation C1"] --> AGG["Order aggregate\norderId O1"]
    AGG --> EVT["OrderPlaced\neventId E1 · orderId O1"]
    EVT --> D1["Delivery #1\nE1"]
    EVT --> D2["Delivery #2 (retry)\nE1"]
    D1 --> CON["billing consumer\nprocess once by E1"]
    D2 --> CON
    AGG --> CXL["OrderCancelled\neventId E2 · orderId O1"]
```

## 3. Stability in Tests vs. Uniqueness in Production

Distinguish two goals:

- **Test determinism:** same scenario, same inputs, same fake generator → same expected IDs, keeping tests readable and failures reproducible.
- **Production uniqueness:** two newly created entities/events never receive colliding IDs within business, database, or messaging scope.

A set of constant UUIDs in **isolated unit tests** is usually ideal:

```java
static final UUID ORDER_ID = UUID.fromString(
        "11111111-1111-1111-1111-111111111111");
static final UUID EVENT_ID = UUID.fromString(
        "22222222-2222-2222-2222-222222222222");
static final UUID CORRELATION_ID = UUID.fromString(
        "33333333-3333-3333-3333-333333333333");
```

Never reuse that same `EVENT_ID` for **every distinct logical event** inserted into the same dedup/outbox table; otherwise genuinely different events would appear as duplicates.

### 3.1. Choosing IDs by Test Type

| Test type | ID strategy to consider | Reason |
| --- | --- | --- |
| Pure unit test | Named constant UUIDs | Clear assertions, no DB collisions |
| Multi-event unit test | A **distinct UUID per logical event** | Proves event occurrences are distinguished |
| Single-event `@ApplicationModuleTest` | Fake generator returning fixed `EVENT_ID` | Checks event published by real service has expected ID |
| Consumer duplicate test | **Same `eventId` and same payload** across two deliveries | Truly exercises replay/dedup |
| Multi-valid-event consumer test | Distinct ID per event; may share correlation | Avoids conflating same workflow with same event |
| Parallel DB integration test | Per-test IDs, or isolated schemas/containers | Prevents primary-key/cleanup collisions |
| Event publication registry/outbox test | Publication IDs and states per real contract | Verifies transactions/retries without imposing custom IDs on framework |
| Property-based test | Reproducible generator/seed or saved failing input | Enables investigating a counterexample |

**A fixed ID is not wrong.** What is wrong is using it at **too broad a scope** or for an object it does not represent.

### 3.2. Meaningful Identity Is Not the Same as a Business Key

`orderId` is the entity's identity; `sku` is a product code, `customerId` is a customer's identity, and `requestId` may identify a single attempt. Using `sku` as an event dedup key is wrong because multiple orders can purchase the same SKU.

For an aggregate, reading the same order twice may return Java objects at different memory addresses or with different versioned fields. They still refer to the same entity when they share `orderId`. Conversely, two orders with identical SKU and quantity are not the same entity if their `orderId` differs.

## 4. Designing Sample APIs/Events with Explicit Identities

Suppose a Spring Boot app in package `com.example.shop` contains:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   ├── Order.java
│   ├── PlaceOrderCommand.java
│   ├── OrderPlaced.java
│   ├── OrderPlacementService.java
│   ├── OrderStore.java
│   ├── EventIdGenerator.java
│   └── OrdersRuntimeConfiguration.java
├── inventory/
│   ├── StockQuery.java
│   └── internal/StockJpaRepository.java
└── billing/
    └── BillingOrderConsumer.java

src/test/java/com/example/shop/
├── ModuleArchitectureTest.java
├── orders/
│   ├── OrderIdentityFixtures.java
│   ├── OrderIdentityTest.java
│   └── OrderModuleEventIdentityTest.java
└── billing/BillingOrderConsumerTest.java
```

By typical Spring Modulith conventions, `orders`, `inventory`, and `billing` are application modules from direct subpackages of the application root. `inventory.StockQuery` and `orders.OrderPlaced` are published module APIs when dependency policy allows; never go through `inventory.internal` merely to set up test data.

### 4.1. Command Carries Order Identity and Correlation

`src/main/java/com/example/shop/orders/PlaceOrderCommand.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record PlaceOrderCommand(
        UUID orderId,
        UUID correlationId,
        String sku,
        int quantity
) {}
```

`orderId` here is caller-assigned per this illustrative contract; in another project, the server might mint the ID after receiving the command. `correlationId` tracks a flow and is **not yet an idempotency key**. The example record does not self-validate so the application service checks inputs before any side effects.

### 4.2. Entity/Aggregate Keeps Its Own Identity

`src/main/java/com/example/shop/orders/Order.java`:

```java
package com.example.shop.orders;

import java.util.Objects;
import java.util.UUID;

public record Order(UUID id, String sku, int quantity) {

    public Order {
        Objects.requireNonNull(id, "order id");
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }
}
```

To keep the example concise, `Order` here is an **immutable domain snapshot**. In a real application, an aggregate may be a mutable class containing a state machine, aggregate version, repository/JPA mapping, and business methods. Business identity remains `id`; never infer that `record.equals(...)` (comparing all components) defines entity identity once state mutates.

### 4.3. Event Has Its Own ID and References `orderId`

`src/main/java/com/example/shop/orders/OrderPlaced.java`:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        UUID correlationId,
        String sku,
        int quantity,
        Instant occurredAt
) {
    public OrderPlaced {
        Objects.requireNonNull(eventId, "event id");
        Objects.requireNonNull(orderId, "order id");
        Objects.requireNonNull(correlationId, "correlation id");
        Objects.requireNonNull(occurredAt, "occurredAt");
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid OrderPlaced");
        }
    }
}
```

Field meanings:

- `eventId` identifies **one business event occurrence**, not the order.
- `orderId` identifies the aggregate whose state relates to the event.
- `correlationId` links activities belonging to the same workflow/trace.
- `occurredAt` captures the business/action timestamp when the event occurred. On redelivery, **never alter this timestamp** because it remains the same logical event.

Making the event immutable discourages payload mutation after publishing, though it does not by itself handle transactions, retries, or schema evolution.

### 4.4. Talking to External Modules Through APIs

`src/main/java/com/example/shop/inventory/StockQuery.java`:

```java
package com.example.shop.inventory;

public interface StockQuery {
    boolean available(String sku, int quantity);
}
```

`orders` only asks "is stock available?"; inventory record IDs and table/JPA implementations in `inventory.internal` never need to appear in commands or `OrderPlaced`.

## 5. Separating Event ID Generation from the Service

A common mistake is calling `UUID.randomUUID()` inline in many places, forcing unit tests to guess random values or mock static methods. A more testable design **injects a generator**.

`src/main/java/com/example/shop/orders/EventIdGenerator.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

@FunctionalInterface
interface EventIdGenerator {
    UUID nextEventId();
}
```

Order persistence port owned by `orders`:

```java
package com.example.shop.orders;

interface OrderStore {
    void save(Order order);
}
```

Application service:

```java
package com.example.shop.orders;

import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import com.example.shop.inventory.StockQuery;

@Service
public class OrderPlacementService {

    private final StockQuery stock;
    private final OrderStore store;
    private final EventIdGenerator eventIds;
    private final Clock clock;
    private final ApplicationEventPublisher publisher;

    public OrderPlacementService(StockQuery stock, OrderStore store,
                                 EventIdGenerator eventIds, Clock clock,
                                 ApplicationEventPublisher publisher) {
        this.stock = stock;
        this.store = store;
        this.eventIds = eventIds;
        this.clock = clock;
        this.publisher = publisher;
    }

    public OrderPlaced place(PlaceOrderCommand command) {
        Objects.requireNonNull(command, "command");
        Objects.requireNonNull(command.correlationId(), "correlationId");

        // Constructor checks orderId, sku, and quantity before external calls.
        Order order = new Order(
                command.orderId(), command.sku(), command.quantity());

        if (!stock.available(order.sku(), order.quantity())) {
            throw new IllegalStateException("Out of stock");
        }

        store.save(order);

        OrderPlaced event = new OrderPlaced(
                eventIds.nextEventId(),
                order.id(),
                command.correlationId(),
                order.sku(),
                order.quantity(),
                Instant.now(clock)
        );
        publisher.publishEvent(event);
        return event;
    }
}
```

This service illustrates **event identity and flow**, not a complete production implementation. Succeeding at `save` while failing to `publish` can drop events; transactions/outbox/event publication registry must be designed when delivery guarantees are required. It also **lacks command idempotency when a caller submits the same command twice**: if needed, build command deduplication and retain/reuse the original logical event.

### 5.1. Production Generator and Clock

Example configuration in `orders`:

```java
package com.example.shop.orders;

import java.time.Clock;
import java.util.UUID;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class OrdersRuntimeConfiguration {

    @Bean
    EventIdGenerator eventIdGenerator() {
        return UUID::randomUUID;
    }

    @Bean
    Clock orderClock() {
        return Clock.systemUTC();
    }
}
```

In production, each **new logical event** calls the generator to receive a new ID. Once an event is created and persisted/published, **retries must reuse the event with the same `eventId`**, rather than calling the generator to mint a new ID. Random UUIDs are a common strategy, not a mathematical guarantee or a substitute for business idempotency; enforce uniqueness at the storage layer.

## 6. Test Fixtures: Named Fixed IDs Without Mixing Semantics

`src/test/java/com/example/shop/orders/OrderIdentityFixtures.java`:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

final class OrderIdentityFixtures {

    static final UUID ORDER_ID = UUID.fromString(
            "11111111-1111-1111-1111-111111111111");
    static final UUID EVENT_ID = UUID.fromString(
            "22222222-2222-2222-2222-222222222222");
    static final UUID CORRELATION_ID = UUID.fromString(
            "33333333-3333-3333-3333-333333333333");
    static final Instant OCCURRED_AT =
            Instant.parse("2026-01-01T09:00:00Z");

    private OrderIdentityFixtures() {}

    static PlaceOrderCommand command() {
        return new PlaceOrderCommand(
                ORDER_ID, CORRELATION_ID, "SKU-001", 2);
    }

    static OrderPlaced placedEvent() {
        return new OrderPlaced(
                EVENT_ID, ORDER_ID, CORRELATION_ID,
                "SKU-001", 2, OCCURRED_AT);
    }
}
```

Characteristics of this fixture:

1. Constant names clarify the **ID role**, rather than generic `ID1`/`ID2`.
2. `ORDER_ID`, `EVENT_ID`, and `CORRELATION_ID` differ so any assertion checking the wrong field is caught immediately.
3. The fixture holds an event payload consistent with the command and chosen timestamp.
4. Every call to `placedEvent()` creates a new object representing the **same logical event** — ideal for testing redelivery.
5. These constants suit unit tests or single-event tests. Never reuse `EVENT_ID` for multiple distinct events in the same database.

### 6.1. Should You Derive Deterministic UUIDs from Scenario Names?

When you have many test cases yet still want reproducible data:

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;

static UUID stableIdFor(String scenarioKey) {
    return UUID.nameUUIDFromBytes(
            scenarioKey.getBytes(StandardCharsets.UTF_8)
    );
}
```

For example, `stableIdFor("ORD-PLACED-001:event")` differs from `stableIdFor("ORD-PLACED-002:event")` when keys are distinct and non-colliding. This is a technique for **deterministic fixture IDs**, not a default production identity strategy. Teams must keep scenario/namespace keys unique within test scope; this helper does not solve re-creating logical events on retry.

If a test uses random IDs, capture them in variables and log them on failure:

```java
UUID orderId = UUID.randomUUID();
UUID eventId = UUID.randomUUID();
// Reuse these exact variables across Given, When, and Then.
```

Never call `UUID.randomUUID()` a second time in `Then` to compare against an ID created in `When`.

## 7. JUnit Unit Test: Proving Three ID Types Are Never Swapped

`src/test/java/com/example/shop/orders/OrderIdentityTest.java`:

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.springframework.context.ApplicationEventPublisher;
import com.example.shop.inventory.StockQuery;

class OrderIdentityTest {

    @Test
    void keepsEntityIdentityAndAssignsSeparateEventIdentity() {
        AtomicReference<Order> persisted = new AtomicReference<>();
        OrderStore store = persisted::set;
        List<Object> emitted = new ArrayList<>();
        ApplicationEventPublisher publisher = emitted::add;
        StockQuery available = (sku, quantity) -> true;
        EventIdGenerator eventIds = () -> OrderIdentityFixtures.EVENT_ID;

        Clock fixedClock = Clock.fixed(
                OrderIdentityFixtures.OCCURRED_AT, ZoneOffset.UTC);
        OrderPlacementService service = new OrderPlacementService(
                available, store, eventIds, fixedClock, publisher);

        PlaceOrderCommand command = OrderIdentityFixtures.command();
        OrderPlaced event = service.place(command);

        assertNotNull(persisted.get());
        assertEquals(command.orderId(), persisted.get().id());
        assertEquals(command.orderId(), event.orderId());
        assertEquals(OrderIdentityFixtures.EVENT_ID, event.eventId());
        assertEquals(command.correlationId(), event.correlationId());
        assertEquals(OrderIdentityFixtures.OCCURRED_AT, event.occurredAt());
        assertNotEquals(event.orderId(), event.eventId());
        assertNotEquals(event.eventId(), event.correlationId());

        assertEquals(1, emitted.size());
        assertSame(event, emitted.get(0));
    }
}
```

What this test verifies:

- The persisted entity's `orderId` equals `orderId` from the command.
- `OrderPlaced.orderId` references that entity, **never** mistakenly using `eventId`.
- `eventId` is supplied by the generator and differs from `orderId` and `correlationId`.
- `occurredAt` comes from `Clock.fixed`, independent of local/CI machine speed.
- The object returned by the service matches the published event in this simple example.

**Never write non-deterministic assertions like `assertNotEquals(UUID.randomUUID(), event.eventId())`.** That proves nothing about the generator contract and makes failures opaque.

### 7.1. Verifying New Events Receive New IDs

A test generator can yield a sequence of predictable IDs:

```java
UUID firstId = UUID.fromString(
        "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");
UUID secondId = UUID.fromString(
        "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb");

var ids = new java.util.ArrayDeque<>(List.of(firstId, secondId));
EventIdGenerator eventIds = ids::removeFirst;
```

Given **two new valid business actions** and two distinct entities, a test can assert the first event receives `firstId` and the second receives `secondId`; both may share a `correlationId` if part of the same workflow. Never use this test to claim re-sending the exact same command should emit a new event — **command retry** is a separate idempotency requirement.

### 7.2. Event ID Remains Unchanged Across Redelivery

A simple semantic check:

```java
@Test
void replayOfTheSameLogicalEventKeepsItsIdentity() {
    OrderPlaced firstDelivery = OrderIdentityFixtures.placedEvent();
    OrderPlaced secondDelivery = OrderIdentityFixtures.placedEvent();

    assertNotSame(firstDelivery, secondDelivery);
    assertEquals(firstDelivery, secondDelivery);
    assertEquals(firstDelivery.eventId(), secondDelivery.eventId());
    assertEquals(firstDelivery.occurredAt(), secondDelivery.occurredAt());
}
```

This is **an additional method inside `OrderIdentityTest`**, sharing the same JUnit imports. It only proves the fixture models two deliveries of the same event. It **does not yet prove the consumer prevents duplicate side effects** — that requires the tests in the next section.

## 8. Consumer Deduplication: A Stable ID Must Yield a Stable Effect

Suppose `billing` reacts to `orders.OrderPlaced`. Because `OrderPlaced` is published in the root package of `orders`, `billing` can consume it through the contract when policy allows.

**Requirement:** redelivering the same event may invoke message reception multiple times, yet **business side effects must not be applied repeatedly**.

### 8.1. A Port Describing Idempotent Effects

Minimal production code for `billing`:

```java
package com.example.shop.billing;

import com.example.shop.orders.OrderPlaced;

interface BillingEffects {
    void applyOnce(OrderPlaced event);
}

final class BillingOrderConsumer {

    private final BillingEffects effects;

    BillingOrderConsumer(BillingEffects effects) {
        this.effects = effects;
    }

    void on(OrderPlaced event) {
        effects.applyOnce(event);
    }
}
```

`BillingEffects` is a **contract**: the production implementation must perform deduplication and safe side effects. This snippet is a plain Java consumer, **not yet** a Spring listener registered with `@ApplicationModuleListener` or a broker; wiring and transactions depend on real design.

### 8.2. An In-Memory Fake Suffices for Unit-Testing Semantics

`src/test/java/com/example/shop/billing/BillingOrderConsumerTest.java`:

```java
package com.example.shop.billing;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import com.example.shop.orders.OrderPlaced;

class BillingOrderConsumerTest {

    private static final UUID ORDER_ID = UUID.fromString(
            "11111111-1111-1111-1111-111111111111");
    private static final UUID EVENT_ID = UUID.fromString(
            "22222222-2222-2222-2222-222222222222");
    private static final UUID CORRELATION_ID = UUID.fromString(
            "33333333-3333-3333-3333-333333333333");

    private static OrderPlaced placedEvent() {
        return new OrderPlaced(
                EVENT_ID, ORDER_ID, CORRELATION_ID,
                "SKU-001", 2,
                Instant.parse("2026-01-01T09:00:00Z")
        );
    }

    private static final class RecordingEffects
            implements BillingEffects {

        private final Map<UUID, OrderPlaced> seen = new HashMap<>();
        private final List<UUID> billedOrders = new ArrayList<>();

        @Override
        public void applyOnce(OrderPlaced event) {
            OrderPlaced previous =
                    seen.putIfAbsent(event.eventId(), event);

            if (previous == null) {
                billedOrders.add(event.orderId());
            } else if (!previous.equals(event)) {
                throw new IllegalArgumentException(
                        "Same eventId with conflicting payload");
            }
        }
    }

    @Test
    void duplicateDeliveryDoesNotDuplicateBilling() {
        RecordingEffects effects = new RecordingEffects();
        BillingOrderConsumer consumer = new BillingOrderConsumer(effects);

        consumer.on(placedEvent());
        consumer.on(placedEvent());

        assertEquals(1, effects.billedOrders.size());
        assertEquals(List.of(ORDER_ID), effects.billedOrders);
        assertEquals(1, effects.seen.size());
    }

    @Test
    void sameEventIdWithChangedPayloadIsRejected() {
        RecordingEffects effects = new RecordingEffects();
        BillingOrderConsumer consumer = new BillingOrderConsumer(effects);
        consumer.on(placedEvent());

        OrderPlaced conflicting = new OrderPlaced(
                EVENT_ID, ORDER_ID, CORRELATION_ID,
                "SKU-001", 99,
                Instant.parse("2026-01-01T09:00:00Z"));

        assertThrows(IllegalArgumentException.class,
                () -> consumer.on(conflicting));
        assertEquals(1, effects.billedOrders.size());
    }
}
```

The first test uses **two objects carrying the same `eventId` and same payload** — genuine duplicate delivery. The second test catches **same ID with altered payload**, a dangerous failure mode if retries regenerate events or serialization/migration paths violate the contract.

**Critical limitation:** `RecordingEffects` uses only `HashMap` and `ArrayList`; it is neither thread-safe nor safe across multiple instances, and handles no crash recovery. It purely illustrates **identity semantics in tests**. Never treat this fake as a production exactly-once solution.

### 8.3. Never Use `orderId` Instead of `eventId` to Dedup Every Event

One order can legitimately emit multiple events: `OrderPlaced(E1, O1)` and `OrderCancelled(E2, O1)`. Deduping by `orderId` risks accidentally dropping `OrderCancelled`. Conversely, if **two `OrderPlaced` events arrive with different `eventId`s for the same `orderId`**, event-level dedup treats them as **two distinct events**. A rule like "each order is placed once" must be protected by **business/idempotency constraints**, not event dedup alone.

## 9. Production Deduplication Needs a Database and Transactions

In systems with multiple consumer instances or broker redeliveries, an in-memory `Set<UUID>` is insufficient. A common pattern uses a `processed_events` table keyed uniquely by **consumer name + event ID**.

PostgreSQL example:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    payload_digest VARCHAR(64) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

When different consumers subscribe to the same event, `consumer_name` gives each consumer its own receipt set. `payload_digest` is optional for detecting retries with the same `eventId` but altered content. Projects must define explicit canonicalization/hashing and contract versioning rather than comparing hashes of unstable serialized bytes.

### 9.1. One Atomic Operation, Not Two Separate Steps

Conceptual flow:

```text
BEGIN TRANSACTION
  1. Attempt to insert receipt (consumer, eventId) under unique constraint.
  2. If receipt is new:
       execute the event's business side effect.
     If receipt already exists:
       compare payload per policy; do not apply side effect again.
COMMIT

If side effect fails:
  ROLLBACK both receipt and side effect in the same transaction.
```

This is **transactional pseudocode**, not directly executable SQL. Unique-conflict handling and transaction states depend on your driver/database/ORM. Crucially, the receipt and side effect **must share an appropriate atomicity boundary**. If you commit the receipt before executing the side effect, a crash in between permanently drops the message.

Example conditional insert in PostgreSQL:

```sql
INSERT INTO processed_events (
    consumer_name, event_id, payload_digest, processed_at
) VALUES (
    'billing', :event_id, :payload_digest, :processed_at
)
ON CONFLICT (consumer_name, event_id) DO NOTHING;
```

The application must inspect the inserted row count, treat `0` as a duplicate, and execute side effects within the **same transaction**. Never charge payment twice simply because two message envelopes arrived. For side effects outside the DB (such as calling a payment gateway), rely on external idempotency contracts, outbox/inbox patterns, or durable workflows; a local DB transaction alone cannot make an external HTTP call atomic.

### 9.2. Do Not Equate "At-Least-Once Delivery" with "Exactly-Once Effect"

Brokers can deliver a message multiple times under at-least-once semantics. The practical goal is **effectively-once business effects** via dedup/idempotency, not claiming the network provides exactly-once delivery. Tests should verify:

1. Delivering the same event twice applies only one side effect.
2. A different event with a different `eventId` is still processed.
3. Failed processing is retried and never prematurely marked complete.
4. Two consumers racing on the same event cannot bypass the unique/transaction boundary.
5. Altered payloads sharing an `eventId` follow explicit conflict policy rather than being silently swallowed.

## 10. Command Idempotency Is a Distinct Problem

`correlationId` commonly traces activities across a flow. It **does not make a command idempotent**. If an API must prevent client retries from placing an order twice, define a separate `idempotencyKey`.

Conceptual request example:

```text
POST /orders
Idempotency-Key: K1
Correlation-ID: C1
Body: { orderId: O1, sku: SKU-001, quantity: 2 }

Retry of the same request:
Idempotency-Key: K1   <- unchanged
Body: { orderId: O1, sku: SKU-001, quantity: 2 }
```

What must be protected:

- Two requests with the **same key and same body** are treated as one logical command per policy; never create two `Order`s or two new `OrderPlaced` events.
- If the **same key carries a different payload**, apply an explicit conflict-rejection or validation policy instead of silently treating it as the earlier request.
- If a caller sends a **new** business request, it needs a new key even when sharing correlation/workflow IDs.
- After crashes/retries, durable state must return or recover the previous result. A local `HashMap` is not enough.

`OrderPlacementService` in Section 5 **has no idempotency layer**: calling `place(command)` twice is not inherently safe. To test command idempotency, add a port/service/DB unique key and test against doubles/real repositories per business contract. Never tweak fixtures so two calls accidentally mint the same `eventId` and pretend idempotency is solved.

| Repetition scenario | Key suited for recognition | Primary check |
| --- | --- | --- |
| Retry of same HTTP command | `idempotencyKey` (plus payload fingerprint per policy) | Never apply business effect twice |
| Broker redelivery of same logical event | `eventId` + consumer scope | Consumer side effect not duplicated |
| Two distinct events on one order | **Two distinct event IDs** sharing `orderId` | Not erroneously merged into one event |
| Multiple events in one workflow | Shared `correlationId` | Traces flow; never used for dedup |
| Reading entity after state changes | `orderId` stays constant | Same entity across versions |

## 11. `@ApplicationModuleTest`: Asserting IDs on Events Published by the Real Service

Unit tests already exercised the service directly. With Spring Modulith, use `@ApplicationModuleTest` to verify Spring context, dependency wiring, and event publication within `orders` module scope.

### 11.1. Test-Only Beans with Fixed Generator and Clock

`src/test/java/com/example/shop/orders/OrderEventIdentityTestConfig.java`:

```java
package com.example.shop.orders;

import java.time.Clock;
import java.time.ZoneOffset;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import com.example.shop.inventory.StockQuery;

@TestConfiguration(proxyBeanMethods = false)
class OrderEventIdentityTestConfig {

    @Bean
    @Primary
    StockQuery availableStock() {
        return (sku, quantity) -> true;
    }

    @Bean
    @Primary
    OrderStore orderStore() {
        return order -> {};
    }

    @Bean
    @Primary
    EventIdGenerator fixedEventIds() {
        return () -> OrderIdentityFixtures.EVENT_ID;
    }

    @Bean
    @Primary
    Clock testClock() {
        return Clock.fixed(
                OrderIdentityFixtures.OCCURRED_AT,
                ZoneOffset.UTC
        );
    }
}
```

These beans belong strictly to test scope. When a project already defines multiple beans, mock definitions, or profile-specific configs, choose bean-replacement/`@Primary` mechanics appropriate for your Spring Boot version to avoid ambiguity. This fixed generator **suits single-event scenarios only**; multi-event tests need a generator yielding distinct IDs.

### 11.2. Module Test Using `PublishedEvents`

`src/test/java/com/example/shop/orders/OrderModuleEventIdentityTest.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
@Import(OrderEventIdentityTestConfig.class)
class OrderModuleEventIdentityTest {

    @Autowired
    OrderPlacementService service;

    @Test
    void publishesEventWithStableBusinessIdentity(PublishedEvents published) {
        PlaceOrderCommand command = OrderIdentityFixtures.command();

        service.place(command);

        assertThat(published.ofType(OrderPlaced.class))
                .anySatisfy(event -> {
                    assertThat(event.eventId())
                            .isEqualTo(OrderIdentityFixtures.EVENT_ID);
                    assertThat(event.orderId())
                            .isEqualTo(command.orderId());
                    assertThat(event.correlationId())
                            .isEqualTo(command.correlationId());
                    assertThat(event.occurredAt())
                            .isEqualTo(OrderIdentityFixtures.OCCURRED_AT);
                });
    }
}
```

`PublishedEvents` is Spring Modulith's test utility for observing events emitted by the application. `anySatisfy` here proves **an event with matching identity/payload exists**, not that there is only a single event. When the business contract demands **exactly one** event, add a count assertion using the API compatible with your library version.

**Crucial point:** calling `OrderIdentityFixtures.placedEvent()` and asserting that fixture has the right ID **does not prove the service published the event**. The test above invokes `OrderPlacementService.place(...)` first, then inspects events captured by the framework.

### 11.3. When Listeners Use `@ApplicationModuleListener`

Spring Modulith provides `@ApplicationModuleListener` for module event handling, commonly paired with asynchronous execution and transactional event publication. This introduces key differences:

- Publisher tests only prove the event was **published**, not that listeners **committed side effects**.
- Because listeners often trigger after commit, a test running inside an uncommitted transaction may never observe the expected execution timing.
- Publication retries in reliability infrastructure preserve the logical event's business identity, while internal publication-registry IDs are not automatically the payload's `eventId`.
- Delivery/consumer tests require an observable completion condition with a timeout rather than fixed `Thread.sleep(...)`.

For integrations with databases, brokers, or transactional listeners, write integration tests reflecting the real Spring Modulith/DB semantics used in the project.

## 12. DB Identity: JPA-Generated vs. Application-Assigned Are Not the Same

Entity identities can be assigned in several places:

| ID assignment strategy | Testing consideration |
| --- | --- |
| Caller supplies `orderId` in command | Can assert exact ID before/after persistence; backend must enforce uniqueness |
| Service generates UUID when creating entity | Inject generator or capture the returned ID to reuse in assertions |
| JPA `@GeneratedValue` from DB | ID may appear only after persist/flush; never assume a hardcoded fixture UUID |
| Business key like `orderNumber` | May have a unique constraint without being the primary/entity ID |
| Composite key | Keep all identity components stable and check tenant/scope boundaries |

When JPA assigns IDs, tests like this are semantically broken:

```java
// Wrong when the DB genuinely generates random/sequence IDs.
assertEquals(FIXED_ORDER_ID, savedEntity.getId());
```

Instead, assert that `getId()` was assigned and use **that assigned ID** to read the entity back, or mock/inject a generator if the contract expects a predetermined ID. With JPA, watch out for managed/detached state, flushing, and transactions; two instances with the same ID do not imply `==` or identical mutable fields.

### 12.1. Table for Testing Unique Event IDs

Illustrative PostgreSQL schema:

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL
);

CREATE TABLE order_outbox (
    event_id UUID PRIMARY KEY,
    order_id UUID NOT NULL REFERENCES orders(id),
    event_type VARCHAR(100) NOT NULL,
    payload JSONB NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL
);
```

`orders.id` and `order_outbox.event_id` are **two separate identity spaces**. One order can produce multiple events/outbox rows; never put a naive unique constraint on `order_id` in the outbox table if the domain allows multiple event types per order.

A DB test should verify:

1. Inserting a new event `E1` for order `O1` succeeds.
2. A second insert with the same `E1` is rejected by the unique constraint or handled via contract-compliant upsert/idempotency logic.
3. Another valid event `E2` for the same `O1` succeeds when business rules allow.
4. Reading back `E1`'s payload shows the exact `orderId`, event type, and timestamp as created.
5. Rows belonging to other tests are untouched by cleanup.

This is an **example schema**: real designs may use Spring Modulith's event publication registry, a custom outbox, an event store, or a broker, with different databases/migrations. Never create an illustrative table to "replace" reliability infrastructure already present in the project.

### 12.2. Testing Database Duplicates with an Intentional Key

For `processed_events`, minimal data to test duplicates is the **same `consumer_name` and same `event_id`** inserted twice. To test two independent consumers, use the **same `event_id` with different `consumer_name`s**; the composite primary key in the example allows each consumer to process the event once.

Never use two random UUIDs in a negative duplicate test — that never enters the unique-conflict branch. Conversely, when testing two distinct events, never reuse the same `eventId`, which triggers an unintended conflict.

### 12.3. Cleanup and Parallel Execution

If multiple integration tests share a DB and all reuse a constant `EVENT_ID`, they can FAIL with duplicates even when production code is right. Solutions by scope:

- Give each test its own ID or namespace; capture real IDs so assertions stay consistent.
- Use transaction rollback or targeted cleanup by created IDs.
- Use isolated schemas/containers when strong isolation is required.
- Never let Test A depend on event/receipt rows inserted by Test B.
- Never run whole-table `DELETE FROM processed_events` while other tests execute concurrently.

When idempotency testing requires **intentional ID repetition**, repeat only within **the same isolated scenario**, never leaking across scenarios.

## 13. Relationship Between Event ID, Timestamp, Version, and Ordering

Identity and ordering are two distinct concepts. A UUID does not inherently tell you which event happened first:

- `eventId` identifies the event.
- `occurredAt` records creation time on the business clock; two events can share a timestamp or experience clock skew.
- `aggregateVersion` (if used) captures update ordering **within a single aggregate**.
- Broker sequence/offset captures ordering within a specific partition or subscription, without replacing entity identity.

When testing ordering, use data with **explicit ordering** and matching assertions — for example, same `orderId` `O1` with versions 3 and 4 — rather than relying on UUID sorting or `HashMap` iteration order.

### 13.1. Testing That Payloads Stay Unchanged on Retry

If the same `eventId` is redelivered with a new `occurredAt` or a changed quantity, it is no longer a faithful copy of the original event. A consumer may need to detect payload conflicts for investigation rather than silently treating it as a valid duplicate.

For immutable/serialized events, distinguish:

1. **Redelivery:** same logical event, preserving ID and business data.
2. **Schema evolution:** a newer representation of the same event may add optional fields/versions; comparison policies need explicit canonicalization/compatibility rules.
3. **Correction event:** a new business event correcting an earlier result, carrying a **new `eventId`** and proper causation/correlation links.

Never replay an event by calling `new OrderPlaced(UUID.randomUUID(), ..., Instant.now())` when the intent is retrying an existing event.

## 14. Common Identity Mistakes in Test Data

| Symptom | What is wrong? | Fix |
| --- | --- | --- |
| Assertion calls `UUID.randomUUID()` again in `Then` | Expected ID differs from created ID | Store ID in fixture/variable and reuse it |
| Every `OrderPlaced` sets `eventId = orderId` | Conflates event identity with entity identity | Assign distinct `eventId` per logical event |
| Retrying the same event mints a new `eventId` | Consumer cannot detect duplicates | Persist/reuse original event object or payload/ID |
| Consumer dedups by `correlationId` | Distinct events in the same workflow get dropped | Dedup by `eventId` + consumer scope |
| Consumer dedups by `orderId` across all event types | Later events for the same order get dropped | Use `eventId`; enforce business uniqueness separately |
| Two distinct logical events share fixture `EVENT_ID` in one DB test | Unintended unique conflict | Assign two distinct, scenario-deterministic IDs |
| Duplicate test uses two random IDs | Never exercises redelivery | Reuse exact same ID and same payload |
| `assertSame` on entity after DB query | Two Java instances can differ | Compare `orderId`/relevant business state |
| Comparing event timestamp against a second `Instant.now()` | Non-deterministic | Inject `Clock.fixed` and keep expected instant |
| Test dedups with a `HashSet` and calls it production exactly-once | Fails to test concurrency/crashes/DB | Unique receipts + transactions + integration tests |
| JPA test asserts a hardcoded ID when DB uses `@GeneratedValue` | Breaks persistence contract | Assert an ID was generated and reuse that ID |
| Ignores two messages with same ID but different payload | Duplicate suppression hides corrupt data | Define explicit collision/conflicting-payload policy |
| SQL cleanup truncates entire outbox/processed events table | Breaks concurrent tests | Clean up by scenario IDs or isolate database |
| Event fixture imports another module's internal JPA entity | Coupling and implementation leakage | Use published event contracts/DTOs |

## 15. Respecting Spring Modulith Architecture in Identity Design

`orders` owns `Order`, `OrderPlaced`, and its `orderId`/`eventId` assignment rules. `billing` can receive `OrderPlaced` through `orders`'s public API, without needing access to `orders.internal.OrderJpaRepository` to confirm an event was processed.

Structural test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This verification is completely distinct from ID tests:

- `ApplicationModules.verify()` checks static **dependencies/module APIs**, needing no seeded `Order` or event payloads.
- `OrderIdentityTest` checks **identity semantics** of services and test fixtures.
- `@ApplicationModuleTest` checks Spring wiring and **publishing events** within a module.
- Consumer tests check **duplicate delivery → no duplicate side effects**.
- Database/integration tests check real uniqueness, transactions, outbox/inbox, and concurrency.

Never widen `@NamedInterface` over an entire internal JPA package or loosen `@ApplicationModule(allowedDependencies = ...)` solely to let tests reach repositories easily. If build subprojects must share data fixtures, place them in **test source sets/test-scoped artifacts**, never turning them into production APIs.

### 15.1. A Negative Architectural Probe

On a test branch, create a `public` type in `orders.internal` and make `billing` production code import it directly. Under the default module API policy, Java may compile while `ApplicationModules.verify()` must FAIL if modules are properly detected.

Fix it to use the `orders.OrderPlaced` event contract or a small reviewed public API. **Never merge violating code**. This probe proves the architectural gate works, whereas duplicate-delivery tests prove identity/runtime behavior works — two distinct objectives.

## 16. CI: Identity Tests Are a Behavioral Gate Alongside the Structural Gate

A trustworthy pipeline runs not only `verify()`, but also tests covering IDs and redelivery handling:

```mermaid
flowchart TD
    PR["Commit / PR"] --> C["Compile main + test"]
    C --> A["ApplicationModules.verify()"]
    A -->|"FAIL"| F["CI FAIL"]
    A --> U["Unit: OrderIdentityTest"]
    U --> M["@ApplicationModuleTest: PublishedEvents"]
    M --> R["Consumer replay/duplicate tests"]
    R --> DB["DB/outbox/inbox/integration"]
    DB --> P["Required checks PASS"]
    U -->|"FAIL"| F
    M -->|"FAIL"| F
    R -->|"FAIL"| F
    DB -->|"FAIL"| F
```

With **Maven Wrapper**:

```bash
# Run architectural test separately.
./mvnw -B -Dtest=ModuleArchitectureTest test

# Run JUnit suite in project lifecycle.
./mvnw -B verify
```

With **Gradle Wrapper** with `useJUnitPlatform()` enabled:

```bash
./gradlew test --tests 'com.example.shop.ModuleArchitectureTest'
./gradlew check
```

`mvn verify` runs `*IT` integration tests only if Maven Failsafe/matching lifecycle plugins are configured; Gradle `check` needs custom `integrationTest` tasks wired in if present. Select the right subproject containing tests in multi-module Maven/Gradle builds.

### 16.1. When Tests Fail, Reports Must Make Identities Reproducible

Retain JUnit XML/HTML reports and controlled logs. For each failure, record:

- Scenario name, test class, commit/version, and JDK/build tool.
- Test fixture `orderId`, `eventId`, and `correlationId` when free of sensitive data.
- Which event is a **new logical event** and which message is a **duplicate delivery**.
- Expected vs. actual payloads/IDs and side-effect counts.
- Relevant database constraints, transactions, or retry policies.
- Reproduction command and post-fix result.

Avoid logging full payloads containing customer info, secrets, or real personal events. Meaningfully named synthetic test IDs and scenario-focused reports enable diagnosis without exposing sensitive data.

### 16.2. Distinguish Two Very Different "Negative" Checks

| Test | When designed properly, what does JUnit report? |
| --- | --- |
| Deliver same event twice; assert billing records once | **PASS** |
| Same `eventId` with altered payload; assert consumer rejects | **PASS** |
| Two events with distinct IDs; assert two valid side effects | **PASS** when required by business contract |
| Intentionally add dependency from `billing` to `orders.internal` | **`ModuleArchitectureTest` FAILS**, CI FAILS |
| Consumer drops dedup and bills twice | **`BillingOrderConsumerTest` FAILS**, CI FAILS |

Do not confuse "negative input test PASSES when rejecting properly" with "introducing an intentional architectural violation to confirm the gate FAILS".

## 17. Hands-On Exercise: Designing Stable IDs from Producer to Consumer

**Context:** `ShopApplication` with modules `orders`, `inventory`, and `billing`; `orders` publishes `OrderPlaced` as in the examples. Use Maven or Gradle per your real project.

### Part A — Build an Identity Matrix

1. Document definitions and owners for `orderId`, `eventId`, and `correlationId`.
2. Add `idempotencyKey` to commands if the business API requires retry protection; never substitute `correlationId`.
3. Diagram two deliveries of the **same event**: which IDs/payload fields remain identical?
4. Diagram an `OrderCancelled` event for the **same order**: which ID must differ?
5. Write down an explicit rule: entity identity must never be derived from `eventId`, and `correlationId` must never serve as a dedup key.

### Part B — Build Deterministic Unit Fixtures

1. Define distinct constants `ORDER_ID`, `EVENT_ID`, and `CORRELATION_ID`.
2. Build consistent `PlaceOrderCommand` and `OrderPlaced` fixtures.
3. Inject a fixed-ID `EventIdGenerator` and `Clock.fixed` into `OrderPlacementService`.
4. Assert the saved `Order`'s ID matches the command ID, while `eventId` differs from both `orderId` and `correlationId`.
5. Call the event fixture twice; assert the two objects are distinct Java instances representing the same logical event identity and payload.

### Part C — Module/Event and Duplicate-Delivery Testing

1. Write an `@ApplicationModuleTest` in the `orders` package; import test-only config with `StockQuery` stub, generator, and clock.
2. Invoke the real service; use `PublishedEvents` to verify `eventId`, `orderId`, `correlationId`, and timestamp.
3. Build a `billing` consumer or fake `BillingEffects`; deliver the **same event** twice.
4. Assert a single side effect; then send the same `eventId` with an altered quantity and test the conflict-detection policy.
5. Add a **different event** with a different `eventId`; confirm it is not erroneously ignored just because it shares the same `correlationId`.

### Part D — Database/CI Quality Gates

1. Create a matching migration/test database with a unique key on `processed_events(consumer_name, event_id)` or your active mechanism.
2. Test duplicate inserts, two consumer scopes, concurrency, and rollback of side effects together with receipts if supported by your stack.
3. Use distinct IDs or transaction/schema isolation for independent integration tests.
4. Run `ApplicationModules.verify()`; introduce a temporary illegal import into `internal` on a test branch to confirm the CI architectural gate FAILS.
5. Restore boundaries, run unit/module/event/database suites, and confirm CI required checks PASS.

### Acceptance Checklist

- [ ] A table clearly distinguishes `orderId`, `eventId`, `correlationId`, `idempotencyKey`, and transport IDs.
- [ ] An entity keeps the same ID across state changes, while new entities receive distinct IDs.
- [ ] A logical event keeps the same `eventId` across redeliveries; new events receive new IDs.
- [ ] Test fixtures are deterministic and avoid constant IDs that collide across integration tests.
- [ ] Generator and `Clock` are injected, with unit tests verifying event/aggregate identities.
- [ ] `@ApplicationModuleTest` observes really published events rather than merely inspecting manually constructed event fixtures.
- [ ] Consumer replay tests prove duplicate deliveries produce no duplicate side effects and catch payload conflicts.
- [ ] Production dedup is backed by unique constraints and transactions, not merely an in-memory `HashSet`.
- [ ] Database tests distinguish application-assigned IDs from JPA/DB-generated IDs.
- [ ] Architectural tests catch imports bypassing module APIs and CI required checks reflect FAIL.

## 18. Self-Check Questions

1. Why shouldn't `orderId` and `eventId` be set equal in fixtures?
2. If a broker delivers the same `OrderPlaced` twice, which field must remain constant for the consumer to recognize the duplicate?
3. Why is `correlationId` unsuitable as a unique key to dedup all events in a workflow?
4. Does a replay test calling `UUID.randomUUID()` twice actually test duplicate handling?
5. When two `Order`s share the same SKU and quantity, are they necessarily the same entity?
6. When an event is republished after a network failure, why shouldn't `occurredAt` and `eventId` be changed arbitrarily?
7. What does `@ApplicationModuleTest` with `PublishedEvents` verify, and what does it fail to verify regarding listeners/DB commits?
8. Why is a fake consumer using a `HashMap` insufficient to prove idempotency across multiple production instances?
9. For a DB to protect effectively-once processing, what transactional relationship must exist between the dedup receipt and the side effect?
10. When JPA uses `@GeneratedValue`, why does asserting an ID after save differ from hardcoding an ID before save?
11. If the same `eventId` appears with a different payload, should it be treated as a normal duplicate or a conflict requiring a policy?
12. Why does running `ApplicationModules.verify()` alone not prove broker redelivery won't record side effects twice?
13. If a test switches `billing` to import `orders.internal` and `verify()` still PASSES, what should you inspect regarding test discovery/module detection and named interfaces?

**Key Takeaway:** **Entity ID** follows one entity across its lifecycle; **event ID** identifies one specific business event occurrence and remains unchanged on redelivery; **correlation ID** links activities within a flow; **idempotency key** protects command retries per contract. In tests, use scoped deterministic IDs, fixed clocks, identical payloads for duplicate delivery, and distinct IDs for distinct logical events. Pair `@ApplicationModuleTest`/event/DB tests with `ApplicationModules.verify()` and CI quality gates to protect both identity correctness and module boundaries.
