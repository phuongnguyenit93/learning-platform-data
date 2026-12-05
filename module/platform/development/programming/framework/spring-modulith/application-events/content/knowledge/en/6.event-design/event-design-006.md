# Event Identity in Spring Modulith Design

## 1. Why must events have identity?

In a modular architecture, a **domain event** announces that a business fact has occurred: `OrderPlaced`, `StockReserved`, `PaymentCaptured`, or `OrderConfirmed`. Spring Modulith enables application modules to communicate via Spring application events to reduce direct coupling to each other's services and repositories. However, sending only the message “an order was placed” without explicit identity makes it hard for receiving modules to answer:

- Which **occurrence** of `OrderPlaced` is this, or is it a redelivery of a previous one?
- Do `OrderPlaced → StockReserved → OrderConfirmed` belong to the same order flow?
- Which `OrderPlaced` **caused** `StockReserved` to be created?
- When a listener fails and retries, was the stock reservation already performed or not?
- When inspecting the Event Publication Registry, which business event does a publication record relate to?

**Event identity** is the design of identifying keys and relationships among the event, the business object, the originating request, and the causal chain. Proper identification supports tracing, testing, duplicate-processing detection, and error recovery. It is an essential part of the **SPRING_MODULITH_APPLICATION_EVENTS** module, which focuses on publishers, listeners, post-commit processing, the registry, retries, and reliable inter-module communication.

A foundational principle: **an event's ID is not synonymous with the business object's ID**. A single order can go through many different events; the same event can be handled by multiple listeners or reprocessed.

## 2. Four identifiers to distinguish

Consider order `ORD-1001`: a user places the order, the inventory module reserves stock, and the orders module confirms it. Each ID serves a distinct purpose:

| Field | Identifies | When does it change? | Used for |
| --- | --- | --- | --- |
| `eventId` | **One occurrence** of a specific event | Each new business event | Detecting duplicate events, logging, reconciliation |
| `aggregateId` / `orderId` | The affected **business object** | Remains constant over the object's lifecycle | Loading state, enforcing invariants, grouping data |
| `correlationId` | The **entire flow** or related business request | Usually preserved across steps in the same workflow | Correlating logs, business tracing, end-to-end latency |
| `causationId` | The **event or command that directly caused** the current event | Points to the immediate predecessor; may be empty on root events | Tracing cause-and-effect relationships |

Example flow:

```text
Order receipt:
    orderId       = ORD-1001
    eventType     = OrderPlaced
    eventId       = EVT-A
    correlationId = FLOW-91
    causationId   = null       (root event)

When stock reservation succeeds:
    orderId       = ORD-1001
    eventType     = StockReserved
    eventId       = EVT-B
    correlationId = FLOW-91
    causationId   = EVT-A

When the order is confirmed:
    orderId       = ORD-1001
    eventType     = OrderConfirmed
    eventId       = EVT-C
    correlationId = FLOW-91
    causationId   = EVT-B
```

`EVT-A`, `EVT-B`, and `EVT-C` are illustrative labels; real applications may use UUIDs. There are **three distinct events** all referencing **one order** and **one business flow**. If a listener receives `EVT-A` again, the redelivery still carries `eventId = EVT-A`; it does not become a new order placement merely because it is processed another time.

```mermaid
flowchart LR
    A["OrderPlaced<br/>eventId=EVT-A<br/>orderId=ORD-1001"]
    B["StockReserved<br/>eventId=EVT-B<br/>causationId=EVT-A"]
    C["OrderConfirmed<br/>eventId=EVT-C<br/>causationId=EVT-B"]
    A --> B --> C
```

Across all three events, `correlationId` is `FLOW-91`. **Correlation** answers “which shared workflow?”, while **causation** answers “which step directly triggered this step?”.

### 2.1. Distinguishing event ID from event type

`OrderPlaced` is the **event type**: the name of a class of business facts. `eventId` is the identifier of **one instance** of that type. Two customers placing two different orders can produce two `OrderPlaced` objects with two distinct `eventId` values. Even for the same order, if the business allows a milestone to occur multiple times, each actual occurrence needs its own ID.

Do not use the class name `OrderPlaced` or the string `"OrderPlaced"` as a deduplication key, as that collapses every instance of this type into one.

### 2.2. Distinguishing event ID from business ID

`orderId` answers “which order?”, whereas `eventId` answers “which event?”. For example, `OrderPlaced`, `OrderConfirmed`, and `OrderCancelled` can share the same `orderId` but never the same `eventId`.

In preventing duplicate confirmation emails, the **business key** `(orderId, notificationType)` is sometimes more important than `eventId`. Two events with different IDs could still lead to the same non-repeatable effect. Thus, event deduplication and business invariant protection are **two distinct layers of control**.

## 3. Designing an event contract with identity

A Java domain event should be immutable data with business meaning, published by its owning module. For example, the `ordering` module publishes `OrderPlaced`:

```java
// com/example/shop/ordering/OrderPlaced.java
package com.example.shop.ordering;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        UUID productId,
        int quantity,
        UUID correlationId,
        UUID causationId,
        Instant occurredAt) {

    public OrderPlaced {
        if (eventId == null || orderId == null || productId == null
                || correlationId == null || occurredAt == null) {
            throw new IllegalArgumentException("Missing event identity or data");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }
}
```

Using a `record` prevents fields from being reassigned after construction; the compact constructor checks required fields. `causationId` is allowed to be `null` when this is the root event. In systems that distinguish **command** IDs from event IDs, `causationId` on a root event can also reference the command ID if the contract specifies that. Pick and document one consistent convention.

Not every event is required to carry all four kinds of IDs. In a very small application, `eventId` and the business object key may be enough. When multiple modules react asynchronously, retries must be controlled, or multi-step workflows must be investigated, `correlationId` and `causationId` become valuable. Avoid turning metadata into a dumping ground of fields nobody manages or uses.

### 3.1. Dedicated metadata model when multiple events share a format

When many events use the same identity scheme, common values can be grouped into an immutable value object:

```java
package com.example.shop.eventcontract;

import java.time.Instant;
import java.util.UUID;

public record EventMetadata(
        UUID eventId,
        UUID correlationId,
        UUID causationId,
        Instant occurredAt) {

    public static EventMetadata root(UUID workflowId) {
        return new EventMetadata(UUID.randomUUID(), workflowId, null,
                Instant.now());
    }

    public static EventMetadata causedBy(EventMetadata previous) {
        return new EventMetadata(UUID.randomUUID(),
                previous.correlationId(), previous.eventId(), Instant.now());
    }
}
```

In this example, `eventcontract` is a public contract module that other modules are **allowed** to depend on; do not put `EventMetadata` in `ordering.internal` and have `inventory` import it. Nor is it necessary to create a shared module solely for one DTO when the number of events is still small. Verify actual dependency directions using Spring Modulith's architecture tools.

`EventMetadata.causedBy(previous)` illustrates how a downstream event gets a new ID while keeping the prior chain's correlation ID and pointing to its direct cause. It does not automatically propagate metadata across threads or listeners: the handler must extract IDs from the source event and pass them into the new event.

### 3.2. Do not embed entities or sensitive data in IDs

Event and correlation IDs should be **opaque** tokens: consumers should never infer state, email addresses, card numbers, or secret identifiers from the string structure. Include business IDs in payloads only when consumers have a reason to use them.

Do not pass JPA entities or Hibernate proxies inside an event in place of object keys; doing so leaks module details, risks lazy-loading failures after commit, and complicates serialization when using a persistent registry.

## 4. Where and when should an event ID be generated?

`eventId` should be created **when a new business fact is established**. The party responsible for publishing the event is responsible for assigning that ID; listeners only receive and use it without replacing it with a new ID for the event being handled.

A sound flow:

1. Receive a command and verify business preconditions.
2. Determine whether the state transition actually occurred.
3. Construct the event with a new `eventId` for that occurrence.
4. Publish the event within the publisher's transaction.
5. Post-commit listeners receive that exact event and the ID stored/delivered to them.

If the transaction rolls back, that publication never produced a committed milestone for post-commit consumers to handle. The next valid attempt can create a new event. What matters is that **a single committed milestone is never turned into multiple business events** simply because an HTTP request or message was resent.

### 4.1. UUIDs, time-ordered UUIDs, and auto-generated keys

| Identity approach | Pros | Considerations |
| --- | --- | --- |
| Random UUID, e.g. `UUID.randomUUID()` | Easy to generate independently across modules; negligible collision probability | Carries no reliable chronological order |
| UUIDv7/ULID when libraries and systems support them | Roughly time-sortable, helpful for storage/logs | Must not be treated as an authoritative timestamp or absolute commit order |
| Database sequence/identity | Simple within a centrally managed database | Must fetch ID from allocator; hard to keep unique across split systems |
| Composite key from business data | Useful for deduplicating a specific effect | Cannot replace event ID when the same business action has multiple valid occurrences |

Random UUIDs are a pragmatic default for most Spring Modulith examples. If business ordering is needed, use **state ordering, aggregate versions, or properly managed timestamps**; do not infer commit order from random UUID strings. Even time-ordered UUIDs do not guarantee execution order when processed asynchronously across multiple listeners.

### 4.2. Why shouldn't a listener generate a new ID?

Semantically wrong:

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    UUID eventId = UUID.randomUUID(); // Wrong if intended as the source event ID
    process(eventId, event.orderId());
}
```

Each retry generates a different ID, so the consumer fails to recognize the same source event. Instead:

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    process(event.eventId(), event.orderId());
}
```

If the listener publishes a **new outcome event**, such as `StockReserved`, it then generates a **new `eventId` for `StockReserved`**, sets `causationId = event.eventId()`, and inherits `correlationId`. That is a different business milestone, not changing `OrderPlaced`'s ID.

## 5. Distinguishing command retries, event replays, and new events

The following three scenarios are frequently confused:

| Scenario | `commandId` | `eventId` | Expected behavior |
| --- | --- | --- | --- |
| User places a new order | New command ID | New event ID if order creation succeeds | Create one order and one corresponding event |
| Client retries the same already-succeeded request | Same command ID | Do not create a new `OrderPlaced` | Return the first outcome; avoid creating a duplicate order |
| Listener reprocesses an incomplete publication | Not directly involved | **Keep the source event's ID** | Complete safely without applying duplicate side effects |
| A new business action occurs on the same order | Different command ID if applicable | New event ID | E.g., `OrderConfirmed` after `OrderPlaced` |

**`commandId`** or a **request idempotency key** identifies a logical request from a client. **`eventId`** identifies an event emitted from an accepted business change. If a request succeeds but the client loses connection and retries, the system must recognize it as the **same command** so it does not create duplicate orders and events.

Event identity solves only part of this problem. A business constraint or idempotency mechanism is also needed in the command handler.

### 5.1. Publisher avoiding new events when a client resends a request

```java
// com/example/shop/ordering/PlaceOrder.java
package com.example.shop.ordering;

import java.util.UUID;

public record PlaceOrder(
        UUID commandId,
        UUID productId,
        int quantity) {}
```

```java
// com/example/shop/ordering/internal/OrderingService.java
package com.example.shop.ordering.internal;

import com.example.shop.ordering.OrderPlaced;
import com.example.shop.ordering.PlaceOrder;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderingService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    OrderingService(OrderRepository orders,
                    ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public UUID place(PlaceOrder command) {
        // createIfAbsent must prevent races on commandId in the database.
        CreationResult result = orders.createIfAbsent(
                command.commandId(), command.productId(), command.quantity());

        if (result.newlyCreated()) {
            events.publishEvent(new OrderPlaced(
                    UUID.randomUUID(),
                    result.orderId(),
                    command.productId(),
                    command.quantity(),
                    command.commandId(),  // correlationId for this flow
                    null,                 // root event, no causing event
                    Instant.now()));
        }

        return result.orderId();
    }
}
```

`OrderRepository` and `CreationResult` in the example are **internal types requiring full implementation**. `createIfAbsent` must rely on a unique constraint on `commandId` and be protected when two requests race. You cannot simply `SELECT` to check and then `INSERT` without locking or database constraints.

A new request with the same `commandId` but a different payload must be rejected or handled according to an explicit policy; never silently return the result of a different command. Once the command has succeeded, a retry does not emit a new `OrderPlaced` because `newlyCreated() == false`.

The snippet focuses on **identity**: it omits repository schemas, full validation, concurrent insert handling, and other logic. In a real implementation, order creation and event publication must sit within an appropriate transaction; with a persistent registry, verify publication persistence configuration alongside transaction boundaries.

## 6. Preserving correlation ID and causation ID across modules

Suppose `ordering` publishes `OrderPlaced`; `inventory` handles it and publishes `StockReserved`.

```java
// com/example/shop/inventory/StockReserved.java
package com.example.shop.inventory;

import java.time.Instant;
import java.util.UUID;

public record StockReserved(
        UUID eventId,
        UUID orderId,
        UUID correlationId,
        UUID causationId,
        Instant occurredAt) {}
```

Once `OrderPlaced` has been processed successfully:

```java
StockReserved reserved = new StockReserved(
        UUID.randomUUID(),     // new eventId for StockReserved
        placed.orderId(),      // same business object
        placed.correlationId(),// preserve workflow ID
        placed.eventId(),      // OrderPlaced caused StockReserved
        Instant.now());

publisher.publishEvent(reserved);
```

`placed` is the source `OrderPlaced` event received by the listener, and `publisher` is the `ApplicationEventPublisher` injected into the `inventory` module.

If `fulfillment` goes on to produce `OrderConfirmed` from `StockReserved`, `OrderConfirmed.causationId` must point to **`StockReserved.eventId`**, rather than always pointing back to `OrderPlaced.eventId`. When you want to find the entire chain belonging to the same order journey, use `correlationId`.

This creates a clear causal graph, distinguishing:

- **One-to-many:** a single `OrderPlaced` can trigger `StockReserved` as well as an independent analytics reaction.
- **Many-to-one:** a downstream step may depend on multiple business conditions; in that case a single `causationId` may not suffice to represent all causes, requiring a relationship model or additional metadata.
- **Long chains:** `correlationId` connects every step, while `causationId` records the direct relationship.

Do not assume Spring automatically propagates these IDs across asynchronous threads. They are **fields in the event contract** actively created and forwarded by application code. Technical trace/span IDs from an observability system can coexist, but are a distinct concept.

## 7. Event ID, publication ID, and the Event Publication Registry

This is an important distinction in Spring Modulith.

**`eventId`** inside the `OrderPlaced` record is an **application-designed business identifier**. Meanwhile, the **Event Publication Registry** tracks event **publications** targeted at transactional event listeners. A single event can be delivered to multiple listeners and generate multiple separate publication tracking records.

```text
OrderPlaced
  eventId = EVT-A
       |
       +--> listener inventory       --> publication P-1
       |
       +--> listener notification    --> publication P-2
       |
       +--> listener analytics       --> publication P-3
```

| ID / key | Who defines or manages it? | Unit identified |
| --- | --- | --- |
| `eventId` in payload | Publishing application/module | A published business fact |
| Internal publication ID | Event Publication Registry mechanism | One delivery record of an event to a listener |
| Consumer/listener ID | Listener contract or framework | The party processing the publication |
| `(consumer, eventId)` | Consumer application | One application of an event's effect at that consumer |

**Do not assume the publication ID equals `eventId`** or can be used directly as a business idempotency key. Publication structure and storage depend on the Spring Modulith implementation/version; do not couple business logic to the registry's internal schema.

When the registry is configured with an appropriate durable storage implementation, the general flow is:

```mermaid
flowchart TD
    A["Publisher emits event<br/>eventId=EVT-A"] --> B["Registry tracks publication<br/>P-1 for inventory listener"]
    A --> C["Registry tracks publication<br/>P-2 for notification listener"]
    B --> D{Inventory listener}
    C --> E{Notification listener}
    D -->|Success| F[Complete P-1]
    E -->|Failure| G[P-2 remains incomplete]
    G --> H[Reprocess per policy]
    H --> E
```

Listeners can succeed or fail independently. The registry helps identify incomplete publications for observability and reprocessing. Automatic resubmission, retries, scheduling, and limits depend on the active configuration and version; **never infer “exactly once” merely from having a registry**.

If a publication is resent after a failure, the consumer must preserve the semantics of **the same source event**, meaning it reuses the `eventId` carried by the payload. Upon success, the system marks the publication complete via the registry mechanism, while duplicate-prevention constraints in the business database remain the consumer's responsibility.

## 8. Idempotency: event IDs must pair with business keys

**Idempotent** means applying the same operation multiple times still produces the same appropriate business outcome as executing it once. Event identity helps recognize an event delivered repeatedly, but **an event ID alone is not enough to prevent every duplicate effect**.

Two cases must be guarded separately:

1. **Same event redelivered:** `OrderPlaced(eventId=A, orderId=1001)` is processed twice. The consumer should detect that `(consumerName, A)` has already completed.
2. **Two events with different IDs but the same effect:** `OrderPlaced(eventId=A, orderId=1001)` and `OrderPlaced(eventId=B, orderId=1001)` may have been produced twice by the publisher. Even though `A ≠ B`, inventory must not deduct stock twice for order `1001`.

Therefore, combine:

- **Per-event deduplication:** unique `(consumerName, eventId)`.
- **Business invariant protection:** unique constraints or conditional updates on `orderId`, `paymentId`, `invoiceId`, etc.

### 8.1. Example inbox storing processed event IDs

With PostgreSQL, you can create a table:

```sql
CREATE TABLE consumed_event (
    consumer_name VARCHAR(120) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

A repository using `JdbcTemplate` to register processing:

```java
// inventory/internal/ConsumedEventRepository.java
package com.example.shop.inventory.internal;

import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class ConsumedEventRepository {

    private final JdbcTemplate jdbc;

    ConsumedEventRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    boolean registerOnce(String consumerName, UUID eventId) {
        int inserted = jdbc.update("""
                INSERT INTO consumed_event (consumer_name, event_id)
                VALUES (?, ?)
                ON CONFLICT (consumer_name, event_id) DO NOTHING
                """, consumerName, eventId);
        return inserted == 1;
    }
}
```

`ON CONFLICT DO NOTHING` is PostgreSQL syntax; other databases require an equivalent upsert. The repository must run **within the same transaction** as the consumer's business update. If the business operation fails and the transaction rolls back, the processed marker rolls back too so the next retry is not wrongly skipped.

### 8.2. Listener using both event ID and order key

```java
// inventory/internal/OrderPlacedListener.java
package com.example.shop.inventory.internal;

import com.example.shop.ordering.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    private final ConsumedEventRepository consumed;
    private final StockReservations stock;

    OrderPlacedListener(ConsumedEventRepository consumed,
                        StockReservations stock) {
        this.consumed = consumed;
        this.stock = stock;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        if (!consumed.registerOnce("inventory.OrderPlaced", event.eventId())) {
            return; // This event was already processed successfully.
        }

        // reserveOnce must guard against duplicate reservation/deduction per orderId.
        // Both registerOnce and reserveOnce must share the same transaction.
        stock.reserveOnce(event.orderId(),
                          event.productId(),
                          event.quantity());
    }
}
```

`StockReservations` is an internal business component to be implemented. `reserveOnce` should handle insufficient stock as an appropriate business outcome (`StockReservationRejected`) and never deduct inventory twice. If it emits an outcome event, that event must be produced within the stock-update transaction with a new ID and a `correlationId` inherited from the source event.

Spring Modulith's `@ApplicationModuleListener` combines an asynchronous transactional listener with its own transaction. This example relies on sharing that listener transaction; never allow `registerOnce` to commit separately before `reserveOnce` starts.

**Scenario to watch out for:** if `stock.reserveOnce(...)` calls an external system such as an email service or payment gateway, a JDBC transaction cannot automatically roll back actions that already occurred externally. Design idempotency keys on the target API, an outbox, or an appropriate recovery workflow. Never rely solely on `consumed_event` to claim end-to-end exactly-once execution.

## 9. Stable IDs across transactions and reprocessing

A rule worth verifying is that **IDs must remain stable across copies or processing attempts of the same event**. Specifically:

- Create the event with its ID at the publisher, then persist/pass that payload; do not regenerate the ID during serialization, logging, or dispatch.
- When a listener fails and a publication is reprocessed, use the **original event's `eventId`**.
- If the producer genuinely creates a **new event**, give it a new ID; never reuse an old ID for a different fact.
- If events must survive restarts, ensure the payload format and deserialization can restore IDs after an application upgrade.
- Do not build a system that relies on events arriving in order solely because IDs appear sequential.

Example timeline:

```text
T0: Order TX emits OrderPlaced(eventId=A).
T1: Order TX commits.
T2: Listener receives A, updates inventory, then hits a technical error.
T3: Listener TX rolls back; publication of A remains incomplete.
T4: Upon recovery, listener is invoked again with A.
T5: Consumer applies once and publication is marked complete.
```

If the TX at T2 genuinely rolls back, database changes in that transaction also roll back. If an external operation already succeeded before the error, a retry may hit the already-applied effect; at that point, idempotency on the **external system** or reconciliation logic preserves correctness.

Cases where **the consumer committed but the registry has not yet marked completion** can also cause the event to be invoked again. Therefore, an application cannot omit idempotency simply because listeners have their own transactions or the registry persists publications.

## 10. Event identity and event timestamps are not the same thing

An event can have several timestamps:

| Field / milestone | Meaning |
| --- | --- |
| `occurredAt` | When the publisher established the event during business processing |
| Commit time | When the originating transaction completed successfully |
| Publication registration time | When the delivery mechanism tracked the event for a listener |
| `receivedAt` | When the consumer began receiving/processing it |
| `processedAt` | When the consumer recorded successful processing |

`occurredAt` cannot replace `eventId` to distinguish events, because two events may share the same timestamp at recording resolution or clocks across machines can skew.

Nor does `eventId` guarantee business ordering. When you need to know which event is the latest for an aggregate, include a controlled incrementing `aggregateVersion`:

```java
public record OrderStatusChanged(
        UUID eventId,
        UUID orderId,
        long aggregateVersion,
        String newStatus) {}
```

For example, `aggregateVersion = 5` is its own business datum, **not** computed from `eventId`. If a consumer must detect out-of-order events, it must store and check the version under an appropriate policy. Adding a version does not automatically make asynchronous listeners execute in publication order.

## 11. Correlation IDs, tracing, and data security

A **business correlation ID** and a **technical trace ID** are related but distinct:

| Aspect | Correlation ID | Trace ID |
| --- | --- | --- |
| Typical scope | A long-running workflow, possibly spanning transactions and retries | A single trace observing instrumented operations |
| Created/managed by | Application convention/contract | Tracing infrastructure, e.g., Micrometer Tracing/OpenTelemetry |
| Propagated in events | Explicitly via payload/metadata | Requires instrumentation/context propagation |
| Used for | Finding all steps of the same business process | Analyzing latency, spans, and technical call graphs |

When listeners run asynchronously, the publisher's thread-local MDC or tracing context is not guaranteed to survive intact on the listener thread in every configuration. Passing `correlationId` as an event field makes business correlation explicit; tracing context should be propagated using mechanisms supported by the framework and instrumentation.

Example log during listener processing:

```json
{
  "module": "inventory",
  "eventType": "OrderPlaced",
  "eventId": "0ec5d69e-dfaf-4361-9a44-70e7e997de36",
  "orderId": "289b85bf-fbed-42ce-a5ad-4f9f211aec20",
  "correlationId": "915df36d-cb92-461b-a17a-e57aa3b3f35f",
  "consumer": "inventory.OrderPlaced",
  "outcome": "RESERVED"
}
```

IDs make it easy to locate related records without dumping entire payloads into logs. Avoid encoding email addresses, phone numbers, tokens, or sensitive data into correlation IDs. Nor should you assume having IDs means dashboards/metrics are ready; logging and observability must still be configured.

## 12. Evolving event contracts while preserving identity

When adding fields to `OrderPlaced`, business logic and event IDs must retain stable semantics. Key considerations:

1. **Do not change the meaning of `eventId` across versions.** If it originally meant occurrence ID, do not switch it to `orderId` out of convenience.
2. **Preserve source–target relationships.** Consumers emitting downstream events still set `causationId` to the source event ID that triggered them.
3. **Ensure incomplete publications remain readable.** When the registry persists payloads durably, upgrading classes/serializers requires evaluating legacy records still in storage.
4. **Never reuse an old event's ID for a replacement event with a different meaning.** When a new milestone occurs, generate a new ID and link via metadata.
5. **Define clear ownership.** The publishing module owns the semantic contract; receiving modules do not unilaterally “alter” events to fit their internal models.

In a single-build modular monolith, Java type changes may be caught by the compiler. However, when data is persisted for retries or sent over a broker, serialization compatibility and versioning must be explicitly managed. Stable identity is a prerequisite for reconciliation, **not a substitute** for contract version design.

## 13. Common mistakes

| Mistake | Why is it wrong? | How to fix |
| --- | --- | --- |
| Using `orderId` as `eventId` for every event | Multiple distinct milestones of the same order collapse into one | Give each occurrence its own `eventId`; keep `orderId` separate |
| Generating a new UUID every time a listener receives a retry | Retries look like different events | Use `event.eventId()` from the publisher |
| Deduplicating only by `eventId` when effects can collide | Two events with different IDs can still deduct stock twice | Also guard via `orderId`/business key |
| Using one ID for correlation and causation at every step | Loses direct causal links | Keep correlation constant; point causation to the immediate source event |
| Assuming UUIDs provide commit ordering | ID order does not reliably reflect processing order | Use versions, states, and explicit ordering rules |
| Treating the registry's publication ID as the domain event ID | The registry tracks per-publication/listener records | Separate business-layer identity from delivery-layer identity |
| Skipping retries because `@ApplicationModuleListener` is used | Post-commit and asynchronous execution do not eliminate failures | Configure registry, retry policy, idempotency, and monitoring |
| Recording inbox ID in a different transaction from business updates | May mark success when local changes never committed | Share the same transaction as local changes |
| Stuffing an entire entity into the event | Leaks internals; breaks persistence and serialization | Use an immutable, minimal payload as a public contract |
| Using `occurredAt` as a unique key | Timestamps cannot guarantee uniqueness | Use a real event ID |

## 14. Testing strategy for event identity

Tests should verify not only that an event **exists**, but also **correct IDs and relationships** across steps.

| Test scenario | Expectation |
| --- | --- |
| Two new orders placed | Two distinct `eventId` values; each carries its own `orderId` |
| Same command resent after commit | Does not create an extra order or a new `OrderPlaced` |
| Root `OrderPlaced` event | Non-null `eventId`, valid `correlationId`, `causationId` follows root convention |
| `StockReserved` emitted from `OrderPlaced` | New event ID; correlation ID preserved; causation ID equals source event ID |
| Listener receives the same `eventId` again | Does not deduct stock or apply the same effect twice |
| Two events with different IDs for the same `orderId` | Business invariant holds; no duplicate reservation |
| Listener fails mid-transaction | Processed marker and local update roll back together |
| Event reprocessed from registry | Payload preserves original ID; consumer outcome is idempotent |
| App upgraded while publications remain | Legacy event records can still be read/recovered or appropriately migrated |

### 14.1. Testing ID conventions directly in unit tests

Example testing that an outcome event has the proper causal relationship:

```java
import static org.assertj.core.api.Assertions.assertThat;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class EventIdentityTest {

    @Test
    void reservedEventKeepsCorrelationAndPointsToCause() {
        UUID orderId = UUID.randomUUID();
        UUID flowId = UUID.randomUUID();
        UUID placedEventId = UUID.randomUUID();

        OrderPlaced placed = new OrderPlaced(
                placedEventId, orderId, UUID.randomUUID(), 2,
                flowId, null, Instant.now());

        StockReserved reserved = new StockReserved(
                UUID.randomUUID(), orderId, placed.correlationId(),
                placed.eventId(), Instant.now());

        assertThat(reserved.eventId()).isNotEqualTo(placed.eventId());
        assertThat(reserved.orderId()).isEqualTo(placed.orderId());
        assertThat(reserved.correlationId()).isEqualTo(placed.correlationId());
        assertThat(reserved.causationId()).isEqualTo(placed.eventId());
    }
}
```

The illustrative test assumes importing `OrderPlaced` and `StockReserved` from their respective public APIs. It verifies the convention of constructed values; it **does not yet prove** a real workflow automatically propagates metadata correctly. In implementation, add integration tests invoking the real publisher and listener and checking IDs on actual emitted consumer events.

### 14.2. Architecture boundary tests

Spring Modulith can verify application module dependencies:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void checksModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Event records shared across modules must reside in a valid public API/named interface. If `inventory`'s listener imports `ordering.internal.OrderRepository` just to fetch an order ID, adjust the event contract or provide an appropriate public API. Architecture tests catch unwanted dependencies and cycles; add JUnit/Spring Modulith dependencies in a real project.

### 14.3. Testing retries and durable publications

For the Event Publication Registry, test against a real persistence configuration or equivalent test environment:

1. Publisher transaction commits and creates tracked publications.
2. Listener intentionally throws an exception; verify the publication remains incomplete.
3. Reprocess via the API/mechanism supported by your Spring Modulith version.
4. Compare `eventId` before and after retry: it must **remain unchanged**.
5. Inspect inventory, orders, or emails by business key: effects are not duplicated.
6. After the listener succeeds, verify the publication is marked complete in the registry.

Do not rely solely on fixed `Thread.sleep(...)` calls to wait for asynchronous listeners; wait on conditions with a timeout or use Spring Modulith's test support such as `@ApplicationModuleTest` and the event scenario API per your project version.

## 15. Practice exercise

**Context:** An application consists of `ordering`, `inventory`, `fulfillment`, and `notification` modules. When a customer places an order successfully, `ordering` publishes `OrderPlaced`. `inventory` reserves stock and publishes `StockReserved`. `fulfillment` confirms the order and publishes `OrderConfirmed`; `notification` sends confirmation after the order state has committed.

**Requirements:**

1. Define contracts `OrderPlaced`, `StockReserved`, and `OrderConfirmed` with `eventId`, `orderId`, `correlationId`, `causationId`, and `occurredAt`. Clearly assign the event owner.
2. At the publisher, generate `eventId` once per genuine business change. Use `commandId` from the request to prevent duplicate orders and events when a client retries.
3. When `inventory` publishes `StockReserved`, generate a new event ID, keep the correlation ID, and point the causation ID to `OrderPlaced.eventId`.
4. When `fulfillment` handles `StockReserved`, preserve `correlationId`; when creating `OrderConfirmed`, `causationId` must equal `StockReserved`'s ID.
5. Use `@ApplicationModuleListener` for a post-commit step, add an inbox table with unique `(consumerName, eventId)`, and enforce a business rule allowing stock reservation only once per `orderId`.
6. Trigger a failure in the listener and reprocess the publication per the project's Event Publication Registry configuration. Verify the original ID remains unchanged.
7. Produce logs containing `eventType`, `eventId`, `orderId`, `correlationId`, `causationId`, listener, and outcome to trace the entire flow.
8. Test two events with the same `orderId` but different `eventId` values; stock reservation or confirmation delivery must still preserve business invariants.

**Self-check questions:** If an `OrderPlaced` succeeded in `analytics` yet failed in `inventory`, how many business events occurred and what must the registry track? When retrying `inventory`, should a new `eventId` be generated? If two duplicate requests accidentally produce two events with different IDs for one `orderId`, which control layer prevents reserving stock twice?

**Completion criteria:** Learners can distinguish event, aggregate, correlation, causation, and publication IDs; build immutable records and publisher/listener code; preserve IDs across retries; verify idempotency at both event and business levels; and trace a cross-module flow.

## 16. Key takeaway

Event identity is the foundation for organizing reliable inter-module communication in Spring Modulith. **`eventId`** identifies a single occurred event; **`orderId`/aggregate ID** identifies the business object; **`correlationId`** links steps of the same workflow; **`causationId`** records direct causal relationships. The Event Publication Registry tracks publications to listeners, so publication IDs do not replace business event IDs. When handling post-commit execution and retries, keep the source event's ID stable, generate new IDs for genuinely new outcome events, and combine inbox/deduplication with business constraints, testing, and observability to prevent duplicate side effects.
