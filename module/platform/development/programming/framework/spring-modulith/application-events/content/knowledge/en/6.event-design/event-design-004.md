# Minimal Events in Spring Modulith Design

## 1. What is a minimal event?

In Spring Modulith, an application event is how a module announces **a business fact that has occurred** so other modules can react autonomously without the publisher calling each listener directly. For the `SPRING_MODULITH_APPLICATION_EVENTS` learning module, minimal event design is the foundation for reducing coupling, preserving business boundaries, and building out post-commit processing, the Event Publication Registry, retries, testing, and delivery observability.

A **minimal event** is an event contract containing **the least data necessary that is still sufficient for consumers to carry out their responsibilities correctly**. “Minimal” does not mean an event always contains only a single ID. What we optimize for is minimal coupling to the publisher's internal details, semantic clarity, and the ability to process accurately when an event is delayed or redelivered.

For example, an order is created successfully:

```java
package com.example.shop.orders;

import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(UUID orderId) {
    public OrderPlaced {
        Objects.requireNonNull(orderId, "orderId");
    }
}
```

This can be a **sufficient contract** if all consumers only need to know which order was just placed, can query the relevant state through the `orders` module's public API, and do not need to distinguish multiple occurrences of the same operation. However, if per-event deduplication, historical data reconstruction, or strict ordering is required, a single-ID payload may be **too little**. Base your choice on real requirements rather than applying a single template.

## 2. Choosing fewer fields to protect module boundaries

Suppose a system has three modules:

- `orders` saves orders and publishes `OrderPlaced`.
- `notifications` sends notifications to customers.
- `reporting` updates order statistics.

If `orders` publishes an entire `OrderEntity` object containing JPA relationships, payment data, addresses, and internal flags, every consumer becomes deeply coupled to how `orders` implements persistence. Whenever the repository/entity changes, the other modules must change too.

With a minimal event, `orders` only exposes **data with stable business meaning**; receiving modules process using their own APIs or call an intentionally designed public API.

```mermaid
flowchart LR
  subgraph O["Orders module"]
    S["Order creation service"]
    E["Public API: OrderPlaced(orderId)"]
    R["Internal Entity / Repository"]
    S --> R
    S -->|"publish"| E
  end
  subgraph N["Notifications module"]
    L["Listener"]
  end
  subgraph P["Reporting module"]
    Q["Listener"]
  end
  E -->|"event"| L
  E -->|"event"| Q
```

**The publisher owns the event name and semantics.** Consumers should not import `orders.internal.OrderEntity` or `orders.internal.OrderRepository`. In Spring Modulith's default structure, shared event types should reside in the publishing module's **base package**, or in a subpackage exposed via a **named interface**.

## 3. Three questions to find the minimal payload

Before defining the record, answer in order:

1. **What happened?** For example, “the order has been accepted” rather than “please send an email.”
2. **Which object does the consumer need to identify?** For instance, `orderId`; this may suffice for updating a projection or invalidating a cache.
3. **Does the consumer need data as of occurrence time, or only the current state?** If it needs the total at order placement time, sending only `orderId` and reading the current total minutes later may yield the wrong result.

This shows that event design depends on the consumer's **semantics and consistency requirements**:

| Need | Minimal payload that may suffice | Reason |
| --- | --- | --- |
| Invalidate cache per order | `orderId` | Consumer only needs the key to evict |
| Reload current read model | `orderId` | Consumer can read the authoritative source via a public API |
| Record revenue **at placement time** | `orderId`, `totalAmount`, `currency`; possibly an event ID | The order's current value may have changed by the time the listener runs |
| Update a read model in an out-of-order stream | `orderId`, `aggregateVersion`, or re-reading the authoritative source | Prevents older events from overwriting newer state |
| Perform an external action subject to retries | `eventId`/idempotency key plus required data | Consumer must recognize already-processed events |

The examples in the table are **requirements-driven designs**, not a mandatory field list from Spring Modulith. Adding a field is only valuable when it clarifies processing behavior.

## 4. From an overloaded event to a minimal event

### 4.1. Overloaded design

The example below illustrates a contract that should not be published across modules:

```java
// Avoid modeling an event with the entire implementation structure.
public record OrderPlaced(
        OrderEntity order,
        CustomerEntity customer,
        PaymentEntity payment,
        HttpServletRequest request,
        EntityManager entityManager
) {}
```

Types tied to ORM, requests, and transaction contexts introduce risks:

- Consumers learn `orders`' internal structure and packages.
- Lazy loading can fail when listeners run after commit.
- Data may have mutated since publication; consumers do not see a fixed snapshot.
- The publication persistence serializer may be unable to save/reload the object graph.
- The payload contains sensitive data or references to objects that only exist during the current request.

### 4.2. Purposeful minimal design

When the goal is simply to tell a search index to reload the latest state:

```java
package com.example.shop.orders;

public record OrderPlaced(UUID orderId) {}
```

In real code, still retain the `orderId != null` check as shown in section 1. When consumers need a snapshot:

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        BigDecimal totalAmount,
        String currencyCode
) {}
```

The second pattern has **more fields yet may be the right minimum** for revenue reporting at placement time. You must precisely define whether the amount is pre- or post-discount, which currency code applies, and whether tax/shipping are included; simple field names do not substitute for a semantic contract.

**Rule:** Pass only an ID when consumers can genuinely retrieve the required data afterward while preserving event semantics. Choose an immutable snapshot when historical data at publication time is part of the business outcome.

## 5. Publisher and listener demo with a single ID

For a search feature needing **latest-state synchronization**, a single-ID event is often an ideal fit.

### 5.1. Publisher in the `orders` module

```java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.UUID;

@Service
class OrderCreationService {
    private final OrderRepository orderRepository;
    private final ApplicationEventPublisher publisher;

    OrderCreationService(
            OrderRepository orderRepository,
            ApplicationEventPublisher publisher
    ) {
        this.orderRepository = orderRepository;
        this.publisher = publisher;
    }

    @Transactional
    public UUID place(PlaceOrderCommand command) {
        UUID orderId = orderRepository.create(command);
        publisher.publishEvent(new OrderPlaced(orderId));
        return orderId;
    }
}
```

`OrderRepository` and `PlaceOrderCommand` here are illustrative implementation types; a real application must define them and expose an appropriate **order-creation API** at the module boundary. Publishing an event inside a `@Transactional` method does not mean the event is already committed: the transaction can still roll back after `publishEvent(...)` is called.

### 5.2. Listener in the receiving module

```java
package com.example.shop.search.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderSearchListener {
    private final OrderSearchProjection projection;

    OrderSearchListener(OrderSearchProjection projection) {
        this.projection = projection;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Assumes projection loads current state via a public API
        // and then upserts by orderId; reprocessing creates no extra records.
        projection.refreshCurrentOrder(event.orderId());
    }
}
```

Spring Modulith's `@ApplicationModuleListener` supports asynchronous listeners triggered after commit and running in a separate transaction. This design avoids direct dependencies from `orders` to `search`; the listener references only the public event.

`projection.refreshCurrentOrder(...)` is an **illustrative API**, not a complete implementation: it must specify how to fetch the latest state, handle deleted/cancelled orders, and update idempotently. If the projection simply overwrites with current state, re-running the event with the same `orderId` generally avoids duplicate outcomes; if it **increments a counter**, reprocessing can corrupt data.

## 6. Do not confuse a minimal payload with event delivery guarantees

An `OrderPlaced(orderId)` event carries little data, yet it **does not automatically guarantee** post-commit execution, durability, retries, or exactly-once semantics.

| Mechanism | Related behavior | Does a single-ID payload solve it? |
| --- | --- | --- |
| Default `@EventListener` | Typically runs synchronously on publish | No; publisher can be affected by slow/failing listeners |
| `@TransactionalEventListener(AFTER_COMMIT)` | Invoked after the publisher's transaction commits | No; requires using the right listener type and transaction |
| `@ApplicationModuleListener` | Asynchronous listener, delivered post-commit, separate transaction | No; failures and duplicate processing remain possible |
| Event Publication Registry | Tracks incomplete publications for supported listeners/infrastructure | No; requires configuring persistence and recovery policies |
| Consumer-side idempotency | Prevents applying the same operation multiple times | Depends on logic; may need an `eventId` or stable business key |

In a Spring Modulith setup with an appropriately configured Event Publication Registry, the registry tracks publications for supported transactional listeners. When a listener fails, incomplete records can drive reprocessing per the configured or operational recovery mechanism. **The registry does not automatically make external side effects exactly-once**, and not every listener is tracked by default.

A good minimal event must still provide enough information for **safe consumer reprocessing**. If an idempotency key cannot be derived from the business semantics, add a stable `eventId`.

## 7. When must you add `eventId`?

If an order only ever has **one** `OrderPlaced` event across its lifecycle, `(eventType, orderId)` can sometimes serve as a business key to prevent duplicate processing. However, that assumption must be verified: does the system allow reordering, editing, recreating with the same ID, or emitting multiple distinct events of the same kind on one aggregate?

If you need to distinguish **each event occurrence**, the payload can include `eventId`:

```java
package com.example.shop.orders;

import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(UUID eventId, UUID orderId) {
    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
    }
}
```

Critical condition: **retrying/replaying the same event must keep the same `eventId`**. Never generate a fresh UUID inside the listener on each retry and use it for deduplication.

Example deduplication table for a consumer using PostgreSQL:

```sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(120) NOT NULL,
    event_id UUID NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

A consumer can record that it processed the event and update business data **within the same transaction**. Conflicting inserts must be handled according to the database/ORM rules. When making external HTTP or email calls, a lock in the consumer's database **is not enough to guarantee external side effects happen only once**; where possible, use an idempotency key on the receiving side or a reconciliation mechanism.

**Do not add `eventId` merely to decorate the payload.** Add it when an event identity has clear operational value: deduplication, log correlation, recovery, or linking processing outcomes.

## 8. When must you add a snapshot, version, or timestamp?

### 8.1. Snapshot: consumers need the truth at occurrence time

Example requirement: “whenever a new order is placed, add the exact amount confirmed **at placement time** to daily revenue.” If `reporting` receives `orderId` and queries the current total after the customer has edited the order, the report may record the wrong historical value.

The solution is to put **just enough** data into the event:

```java
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        BigDecimal placedTotal,
        String currencyCode
) {}
```

You do not have to snapshot all line items or customer addresses. Only include values needed for consumers to compute the correct result. Specify when the snapshot is captured and define `placedTotal` (whether taxes, fees, and discounts are included).

### 8.2. Version: consumers may receive events out of order

If a read model applies `OrderPlaced` and then `OrderCancelled`, and listeners process asynchronously or retry, arrival order may differ from publication order.

```text
Source: OrderPlaced(version=1) → OrderCancelled(version=2)
Target: OrderCancelled(version=2) → OrderPlaced(version=1)
```

If state is overwritten blindly, the target could revert to “placed” after already being cancelled. Adding `aggregateVersion` or **re-reading the latest state** from the source can solve this. Versions are only useful when the publisher manages them consistently and increments them on relevant business changes; do not assume every JPA `@Version` is accurate at all publication moments before flush.

### 8.3. Timestamp: use when serving a concrete requirement

An `occurredAt` field helps with time-based reporting, auditing, latency measurement, and operational analytics. However, distinguish **when the event occurred in business terms**, **when the publisher constructed the object**, **when the transaction committed**, and **when the consumer received the event**.

These timestamps can differ. Calling `Instant.now()` inside a transaction is not the commit timestamp; nor can timestamps automatically substitute for sequences to guarantee ordering, especially across multiple instances with different clocks.

### 8.4. Is other metadata mandatory?

`correlationId`, `causationId`, `tenantId`, and `schemaVersion` can all be necessary in specific systems. Yet each field expands the contract and processing responsibilities. Define the purpose and generation rule for every field before adding it to the payload; avoid copying auth tokens, sessions, or the entire HTTP request context.

## 9. Minimal events must be unambiguous and evolvable

Even a small event is an **inter-module API**. If `OrderPlaced` changes meaning from “request received” to “paid,” consumers may keep running yet execute wrong business logic even though the data types did not change.

Contract rules:

1. **The event name expresses a fact that occurred**, not a method name or command telling consumers what to do.
2. **Fields have fixed semantics**: which order `orderId` identifies, which unit `placedTotal` uses, and which fields can be null.
3. **Never expose internal entities**: do not put JPA entities, repositories, lazy proxies, or request/transaction objects into events.
4. **Do not depend on mutable state**: use `record`s holding immutable types, with defensive copies if lists/maps are present.
5. **Consider compatibility when events are persisted**: if the Event Publication Registry or a broker serializes events, renaming packages, classes, or fields can make old publications unreadable.
6. **Do not treat version numbers as magic**: adding `schemaVersion` helps only when a conversion/legacy-reading strategy already exists.

If consumers increasingly need very different data, consider defining more specific business events or exposing a public query API. Avoid creating a single `EverythingChanged` type with a massive payload to appease every consumer.

### Example contract with a named interface

If a project organizes events in `orders.events`, that subpackage can be exposed via `@NamedInterface`:

```java
// File: orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

Every event needed by other modules must reside in the module's public API according to convention or an appropriate named interface. Receiving modules import `orders.events.OrderPlaced`, but should not import `orders.internal.OrderRepository`.

## 10. Testing minimal events with concrete scenarios

Do not judge “minimal” solely by field count. Write a requirements matrix before finalizing the contract:

| Consumer | Business condition | Is a single `orderId` event enough? | What else is needed? |
| --- | --- | --- | --- |
| Cache invalidator | Evict the order's cache on notification | Yes | Nothing mandatory |
| Search projector | Load latest order state, upsert by key | Yes, if source API and update strategy fit | May need version if applying snapshots |
| Notification sender | Send exactly one confirmation email | Not always sufficient | Deduplication strategy; `eventId` when needed |
| Revenue projector | Add original amount at placement time | Usually not | Currency/amount snapshot, duplicate control |
| Audit log | Record event with timestamp and actor per requirements | Not always sufficient | `occurredAt`, appropriate actor, controlled data |

Then test these scenarios:

- **Commit/rollback:** post-commit listeners produce no side effects when the publisher's transaction rolls back.
- **Duplicate delivery:** delivering the same event twice still yields the correct outcome.
- **Delay:** source state changes before the consumer receives the event; the result still matches “current” or “historical” intent.
- **Out-of-order:** if events can be applied out of order, the consumer knows how to avoid overwriting newer data.
- **Restart/recovery:** the payload can be read back from the real publication store and still contains enough data to complete.
- **Module boundaries:** consumers do not need to import the publisher's internal entities/repositories.
- **Sensitive data:** payloads, logs, and publication stores contain no fields beyond what is required.

An architecture test using Spring Modulith:

```java
import com.example.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundariesTest {
    @Test
    void verifiesModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test verifies inter-module dependencies according to Spring Modulith's model. It **does not** replace integration tests for transactions, event delivery, the registry, and retries. For reliable event delivery, track incomplete publication counts, oldest publication age, retry counts, and listener completion latency using the system's monitoring capabilities.

## 11. Practice exercise: choosing payloads for three requirements

Suppose the `orders` module publishes `OrderPlaced`. Examine each case in turn:

**Requirement A — Evict cache when a new order appears.** The consumer only needs the cache key. Proposal: `OrderPlaced(UUID orderId)`. If the listener runs again, evicting the same key yields the same effect.

**Requirement B — Send confirmation email with the exact total at placement time.** Needs `orderId`, amount/currency at placement time, and a duplicate-send prevention strategy. Proposal: `OrderPlaced(UUID eventId, UUID orderId, BigDecimal placedTotal, String currencyCode)`. The email address should be handled per data ownership and security requirements—for instance, looked up via the customer module's API or included as an authorized snapshot if historical accuracy is required.

**Requirement C — Sync a state projection that may receive events late.** If the consumer only reads **current state**, `orderId` may suffice. If the consumer relies on snapshot data and incremental updates, a properly managed business identifier/version is required along with logic to ignore stale events.

These three cases illustrate one principle: **the same business fact does not force every consumer to read data the same way**, yet all must rely on a consistent contract. When designing shared events, choose a payload that meets known requirements with the lowest acceptable coupling.

## 12. Minimal event design checklist

Before finalizing an event for inter-module use, check:

1. Does the event state clearly **which business fact occurred** and which module owns it?
2. Which fields are **actually used by consumers**? Can any field be removed without breaking correctness?
3. For data omitted from the event, can consumers **read it via a public API** without altering historical meaning?
4. Does the payload pass **entities, repositories, mutable objects, request contexts, or secrets**?
5. Does the event carry sufficient **identity for idempotency**, and does it keep the same ID across retries/replays?
6. Does the system need a **snapshot, version, or timestamp** to avoid skew from delayed or out-of-order processing?
7. Can the event be **read back after a restart** if stored in the Event Publication Registry or a broker?
8. Do publisher and consumers preserve **module package/API boundaries** when implementing listeners?
9. Do tests cover **post-commit, rollback, duplicate delivery, recovery, and monitoring** as required?

**Key takeaway:** A good minimal event has **enough information to process accurately and minimal coupling to internal implementation**. Start with a business identifier when sufficient, and add snapshots, versions, timestamps, or event IDs only when a concrete requirement justifies them. Spring Modulith helps organize publishers and listeners across module boundaries; durability and reliability also require post-commit transactions, the registry, controlled retries, idempotency, and real-world testing.
