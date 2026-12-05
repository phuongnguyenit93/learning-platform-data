# Domain Events and Integration Events

> **Chapter:** Internal and Integration Events  
> **Module:** `SPRING_MODULITH_APPLICATION_EVENTS` — organizing communication between Spring Modulith modules using application events, reducing direct coupling and protecting business boundaries; practicing publishers, listeners, post-commit processing, Event Publication Registry, retries, testing, and observing reliable event delivery.

## 1. One Fact, Two Communication Boundaries

An e-commerce application has application modules `Orders`, `Billing`, and `Notifications`. After an order is confirmed, Billing issues an invoice and Notifications sends a confirmation. Outside the application, a Fulfillment service runs in an independent process and needs to know when orders are confirmed.

Two types of relationships emerge here:

1. **Inside the business domain or application:** Orders announces a fact that occurred to modules within the same application.
2. **Crossing application boundaries:** the system publishes a stable contract to an external service, potentially via Kafka, RabbitMQ, or another integration mechanism.

```mermaid
flowchart LR
    subgraph APP["Spring Boot / Spring Modulith"]
        O["Orders\nconfirm order"] --> D(("Domain event\nOrderConfirmed"))
        D --> B["Billing"]
        D --> N["Notifications"]
        D --> A["Integration adapter\ncontract translation"]
    end
    A --> I(("Integration event\nOrderConfirmedV1"))
    I --> M["Message broker"]
    M --> F["Fulfillment service"]
```

A **domain event** records a meaningful occurrence in the business model. An **integration event** is an event designed as an **exchange contract across system or bounded-context boundaries**, so consumers without shared internal deployment can still understand and process it.

The two may describe **the exact same fact**, yet they do not necessarily share the same Java class, data fields, emission timing, granularity, or delivery guarantees.

## 2. What Is a Domain Event?

A domain event describes **a business fact that has occurred** within a domain or bounded context:

- `OrderConfirmed`: an order was confirmed.
- `PaymentCaptured`: funds were successfully captured.
- `StockReserved`: inventory has been reserved.
- `InvoiceIssued`: an invoice was issued.

The event is emitted by the component **with authority to determine that fact**: Orders owns `OrderConfirmed`, Payments owns `PaymentCaptured`. Names typically use past tense because they express **what happened**, not a request to perform work.

### 2.1. Example Domain Event in Orders

```java
package com.acme.shop.orders.events;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        BigDecimal confirmedAmount,
        String currency,
        Instant occurredAt
) {}
```

Meaning of the fields:

| Field | Role |
|---|---|
| `eventId` | Identifier of a single event emission; preserved on reprocessing |
| `orderId` | Identifier of the aggregate/business entity |
| `confirmedAmount` | Order value at confirmation time, if consumers truly need this snapshot |
| `currency` | Currency unit of the confirmed amount |
| `occurredAt` | Timestamp when business logic observed the fact; not the commit timestamp by default |

Events should be immutable, carrying **IDs and necessary snapshots**; avoid passing JPA entities, repositories, lazy proxies, or internal Orders object graphs directly to other modules.

A domain event **does not need** to extend Spring's `ApplicationEvent`. When an application uses `ApplicationEventPublisher`, a plain Java `record` can be published directly.

### 2.2. A Domain Event Is Not a Command

| Concept | Example | Meaning |
|---|---|---|
| **Command** | `ConfirmOrder` | Request asking Orders to try confirming an order; can be rejected |
| **Domain event** | `OrderConfirmed` | Orders confirms that the business state transition occurred |
| **Query** | `GetOrderStatus` | Request to return current information |

If a customer sends `ConfirmOrder` but the order is ineligible for confirmation, **never** create `OrderConfirmed` merely because the method was called. Events must reflect a real fact per domain rules.

## 3. What Is an Integration Event?

An integration event is an event message intended for **consumers outside the producer's deployment or ownership boundary**, typically via a broker or integration system. It needs a data and semantic contract usable **without depending on internal Java classes, database schemas, or the producer's deployment lifecycle**.

An integration event may include:

- **Contract type name and version:** e.g., `orders.order-confirmed.v1`.
- **Identity and timing:** `eventId`, `occurredAt`, entity identifiers.
- **Data needed by consumers:** compact snapshots, currency codes, published statuses.
- **Correlation metadata:** `correlationId`, `causationId` when workflows require them.
- **Transport metadata:** topic/routing key, message key, content type, schema version per integration channel.

Example contract decoupled from the Java domain model:

```java
package com.acme.shop.orders.integration;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

// External message contract version 1.
public record OrderConfirmedV1(
        UUID eventId,
        UUID orderId,
        String confirmedAmount,
        String currency,
        Instant occurredAt
) {}
```

In practice, non-Java consumers do not need to know this record. The primary contract may be **JSON Schema, Avro, Protobuf**, or an agreed wire format; the Java class is simply the producer's mapping representation.

**An integration event is not necessarily "pushing the raw domain event straight to Kafka."** A domain event may contain details suited only for internal use. External contracts have independent lifecycles and compatibility criteria.

## 4. Comparing Domain Events and Integration Events

| Criterion | Domain event | Integration event |
|---|---|---|
| Purpose | Record a fact in the business model | Broadcast a fact across system/bounded-context boundaries |
| Primary scope | Domain/module or modules within the same application | Consumers outside the application or deployed independently |
| Owner | Module owning the business truth | Producer/team owning the integration contract |
| Representation | Java record/value object is a natural fit | Language-agnostic schema payload |
| Granularity | Close to domain language and model | Optimized for external consumer needs and security |
| Versioning | Can evolve with the application if internal-only | Must account for non-simultaneous consumer deployments |
| Transport | Spring application events are one option | Broker, HTTP/webhook, event stream, or integration mechanism |
| Transactions | Can be emitted inside the business transaction | Must solve source commit alongside outbound delivery |
| Delivery | Depends on listener type and configured registry | Depends on broker, sender, retries, and acknowledgements |
| Reliability | Not durable by default just by being a domain event | Not exactly-once by default just by going through a broker |
| Security | Module boundaries and internal access rules | Trust boundaries, public data rules, consumer authorization |

This classification is about **intent and contract boundaries**, not a mandate that every event must have two objects. In small systems, the same event type can serve both roles if its contract is designed for compatibility and kept stable; however, make that choice deliberately.

## 5. Where Do Application Events Fit in the Picture?

Spring Framework uses `ApplicationEventPublisher` to dispatch **application events** to listeners in the same `ApplicationContext`. This is a **delivery mechanism**, not a business classification.

A single `OrderConfirmed` can simultaneously be:

1. **A domain event** because it describes that an order was confirmed.
2. **A Spring application event** because it is published via `ApplicationEventPublisher`.
3. **An inter-module contract** if Billing listens to it through Orders' public API.

**It becomes an integration event** in an architectural sense only when used as an exchange contract across a corresponding integration boundary—for example, translated and emitted to a broker.

```mermaid
flowchart TB
    D["Domain event:\nOrderConfirmed"] --> P["Spring ApplicationEventPublisher"]
    P --> L["Internal listeners:\nBilling / Notifications"]
    P --> X["Externalization adapter"]
    X --> I["Integration contract:\nOrderConfirmedV1"]
    I --> T["Transport / broker"]
```

Calling `publishEvent` **does not by itself** send to Kafka, execute listeners asynchronously, or guarantee replay after a crash. Those properties are determined by configuration and infrastructure.

## 6. Module Boundaries: Who Publishes, Who Sees the Data?

In Spring Modulith, each application module owns its data and behavior. Under the **closed module** convention, public types in the base package form the default API; subpackages are internal unless exported via a **named interface**.

Example:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderConfirmed.java       # Public domain event for other modules
│   ├── internal
│   │   ├── OrderService.java
│   │   └── OrderRepository.java
│   └── integration
│       ├── OrderConfirmedV1.java    # Contract published externally
│       └── OrderEventRelay.java     # Adapter/bridge
├── billing
│   ├── package-info.java
│   └── internal
│       └── OrderConfirmedListener.java
└── notifications
    └── internal
        └── ConfirmationListener.java
```

Marking the domain event package as accessible:

```java
// orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

Restricting Billing to depend only on the `orders::events` contract:

```java
// billing/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.acme.shop.billing;
```

Billing is allowed to import `OrderConfirmed` from the public API. It **must not** import `orders.internal.OrderRepository` merely because the repository happens to be `public` in Java.

An integration adapter inside Orders may access both the domain event and the external contract since it belongs to the owning module. If you implement the adapter in a separate integration module, expose the inter-module API and manage dependencies accordingly.

### 6.1. Do Not Leak Internal Models via Integration Events

A contract should never contain:

```java
// Inappropriate: exposing persistence model externally.
public record OrderConfirmedExternal(OrderJpaEntity order) {}
```

External consumers should never have to understand JPA relationships, lazy-loading, DB column names, or internal Orders values. Expose **business identifiers** and data consumers need, paired with clear semantics, units, and versions.

## 7. Publishing Domain Events Inside the Source Transaction

Example in the Orders module:

```java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.events.OrderConfirmed;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock
    ) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();

        // True only when a valid state transition actually occurs.
        if (!order.confirmIfAllowed()) {
            return;
        }

        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                order.getId(),
                order.getConfirmedAmount(),
                order.getCurrencyCode(),
                Instant.now(clock)
        ));
    }
}
```

Assume `Order` is an entity managed within the transaction. `confirmIfAllowed()` must enforce business invariants and handle already-confirmed states; if a request is repeated or state does not change, **do not publish a new event**. Account for optimistic locking/concurrency so two concurrent requests cannot produce two events for a single transition.

The event is **published inside the transaction**, while source data is not yet committed. Therefore, consumers with independent side effects—especially broker-sending adapters—must choose a mechanism that **processes only after commit**.

## 8. Internal Listeners and Integration Adapters Have Different Responsibilities

Billing processes the event to create Billing's own data:

```java
package com.acme.shop.billing.internal;

import com.acme.shop.orders.events.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmedListener {

    private final InvoiceService invoices;

    OrderConfirmedListener(InvoiceService invoices) {
        this.invoices = invoices;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        invoices.issueIfAbsent(event.orderId(), event.eventId());
    }
}
```

The integration adapter receives **the same domain event**, then deliberately maps it to the external contract:

```java
package com.acme.shop.orders.integration;

import com.acme.shop.orders.events.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderEventRelay {

    private final ExternalEventPort externalEvents;

    OrderEventRelay(ExternalEventPort externalEvents) {
        this.externalEvents = externalEvents;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed domainEvent) {
        OrderConfirmedV1 integrationEvent = new OrderConfirmedV1(
                domainEvent.eventId(),
                domainEvent.orderId(),
                domainEvent.confirmedAmount().toPlainString(),
                domainEvent.currency(),
                domainEvent.occurredAt()
        );

        // Application-defined port; concrete adapter sends to the broker.
        externalEvents.publish(
                "orders.order-confirmed.v1",
                domainEvent.orderId().toString(),
                integrationEvent
        );
    }
}
```

Example interface for the outbound message port:

```java
package com.acme.shop.orders.integration;

public interface ExternalEventPort {

    /**
     * Returns only after the broker confirms receipt of the message,
     * or throws an exception on send failure.
     */
    void publish(String destination, String messageKey, Object payload);
}
```

`ExternalEventPort` is an **illustrative application abstraction**, not a built-in Spring Modulith interface. A concrete Kafka/RabbitMQ adapter must implement it and uphold the acknowledgement semantics stated in the contract; if the method returns before broker confirmation and the listener is marked complete, a message-loss window can appear.

Spring Modulith's `@ApplicationModuleListener` combines a **post-commit transactional event listener**, **asynchronous execution**, and a **new transaction**. Enable/configure appropriate async execution, such as `@EnableAsync` with a bounded executor.

The code above illustrates the path; it **does not automatically provide the broker adapter, message serializer, registry persistence, or recovery job**. In a real application, configure these explicitly and test failure paths.

## 9. Why Separate Domain → Integration Mapping?

If you send raw `OrderConfirmed` externally, a small change in the domain model becomes a breaking contract change for every consuming system. A mapping layer lets each side evolve under control.

For instance, Orders later changes its internal structure:

```text
New domain event version:
OrderConfirmed(eventId, orderId, pricingSnapshot, confirmedAt)

Integration contract stays unchanged:
OrderConfirmedV1(eventId, orderId, confirmedAmount, currency, occurredAt)
```

The adapter extracts stable values from `pricingSnapshot` and produces a compatible integration payload. External consumers do not have to deploy simultaneously with Orders.

| Design decision | Benefit | Trade-off |
|---|---|---|
| Reuse one event type internally and externally | Less mapping code; fits small, stable contracts | Domain becomes coupled to external consumers |
| Separate domain event and integration event | Independent governance of versions, security, payloads, and change cadence | Extra mapping, test, and documentation effort |
| Combine multiple domain events into one integration event | Reduces noise; provides externally meaningful semantics | Requires tracking state and aggregation timing |
| Split one domain event into multiple integration events | Serves diverse consumer needs | Increases number of contracts and lifecycle management |

For systems with multiple independent consumers or sensitive data, separating mapping is usually worthwhile. For small applications with fully controlled contracts, sharing a single record can still be a valid choice.

### 9.1. An Integration Event Is Not a Full Database Snapshot

An `OrderConfirmedV1` event should not include every customer detail, address, payment token, or JPA entity "just in case it's needed later." Provide **the minimum data with stable semantics**; sensitive data requires explicit sharing justification and protection policies.

If Fulfillment needs the shipping address, consider a Fulfillment-specific integration contract or authorized access mechanism. Avoid turning events into a broadcast channel exposing personal data to every consumer on the topic.

## 10. Transactions and the Dual-Write Problem

Consider an unsafe implementation:

```java
@Transactional
public void confirm(UUID orderId) {
    orders.confirm(orderId);                  // Write to database
    kafkaPublisher.send(orderConfirmedV1);    // Send to broker immediately
}
```

If the broker accepts the event while the database rolls back, external systems receive `OrderConfirmedV1` for an order that was **never confirmed**. Conversely, the database might commit while sending to the broker fails, leaving Fulfillment unaware.

This is the **dual-write problem**: two systems (database and broker) do not participate in a single ordinary atomic transaction.

### 10.1. What Does Post-Commit Sending Solve?

A post-commit listener will not send events for rolled-back transactions. However, **in-memory post-commit sending alone is not durable enough**: the application can stop after committing to the database but before the listener finishes sending.

```mermaid
sequenceDiagram
    participant O as Orders
    participant DB as Database
    participant A as Post-commit adapter
    participant K as Broker
    O->>DB: Write Order (transaction A)
    DB-->>O: Commit succeeded
    Note over O,A: Application may crash here
    O-->>A: Invoke post-commit listener
    A->>K: Send OrderConfirmedV1
    K-->>A: Ack
```

To ensure post-commit work **can be recovered**, add durable publication/outbox state persisted inside the source transaction.

### 10.2. Event Publication Registry and Transactional Outbox

Spring Modulith provides the **Event Publication Registry** to track publications for transactional event listeners when a corresponding storage mechanism is configured. With a **persistent event publication store** and proper transactions, incomplete publications can be detected and reprocessed per policy.

```mermaid
flowchart TD
    P["Orders updates state and publishes"] --> R["Persist durable publication\nin source transaction"]
    R --> C{"Source commit succeeded?"}
    C -->|No| X["Roll back state and publication"]
    C -->|Yes| A["Listener/adapter processes after commit"]
    A --> B{"Broker confirmed receipt?"}
    B -->|Yes| D["Mark publication completed"]
    B -->|No| U["Publication incomplete"]
    U --> Q["Recovery / resubmit"]
    Q --> A
```

This approach resembles the **transactional outbox**: durably recording the intent to send a message alongside the source data change, then sending externally afterward.

Distinguish:

- **Publication registry** is Spring Modulith's specific mechanism for managing publications for eligible listeners.
- **Transactional outbox** is a general design pattern; a standalone outbox may store a serialized integration record that a worker/CDC relays to a broker.
- Depending on Spring Modulith version, externalization config, serializer, and publication store type, the internal pipeline differs. Test co-transactional persistence, completion marking, and resubmission in your actual stack.

**Do not claim "exactly once" solely because a registry or broker exists.** If the broker received the message but the app crashed before marking the publication complete, retries can send **the same integration event again**.

### 10.3. Failure-Point Matrix

| Failure point | Scenario | Expected handling |
|---|---|---|
| Before DB commit | Orders rolls back | No external event sent; source publication also rolls back if co-transactional |
| After commit, before send | Process crashes | Durable publication remains pending; recovery reprocesses |
| Broker rejects or times out | Receipt uncertain | Publication remains incomplete and retries safely |
| Broker received, not yet marked complete | Process crashes | May resend; consumer must be idempotent |
| Listener processed and committed, ack lost | Broker/consumer redelivery | Consumer deduplication or business idempotency |
| Old event schema fails deserialization | New code deployed | Compatibility tests, migrations, or backlog handling strategy |

Reliability of the **internal Billing listener** and the **externalization adapter** must be evaluated separately; each consumer can succeed or fail independently.

## 11. Using Spring Modulith's Event Externalization Capabilities

Beyond writing a custom adapter, Spring Modulith offers **event externalization** to select application events destined for supported messaging systems. Specific integrations (such as Kafka, AMQP/RabbitMQ, or others supported by your version) require the corresponding module dependencies and routing/serialization configuration.

Architecturally, the flow involves:

1. The publisher emits an application event in the source transaction.
2. Externalization configuration **selects which event types are eligible for external emission**.
3. The system determines destination/routing key and converts the event into an appropriate message form.
4. After commit, infrastructure sends it via the message broker.
5. With an appropriate publication registry/persistent store, incomplete publications are tracked and can be resubmitted.

**Do not externalize every domain event by default.** Some events contain internal details or matter only to one module. Use an allowlist to select events, map or project to an integration contract, and explicitly define destinations, schemas, and security.

For instance, a design specification might look like:

```text
Internal event:   com.acme.shop.orders.events.OrderConfirmed
External event:   orders.order-confirmed.v1
Destination:      orders.confirmed.v1
Message key:      orderId
Payload:          OrderConfirmedV1
Consumer:         Fulfillment (external system)
Reliability:      persistent publication store + recovery + consumer idempotency
```

This is a **design documentation template**, not a YAML file read automatically by Spring Modulith. Configuration APIs, auto-configuration, and exact mapping mechanisms must be verified against your actual framework version and integration adapter; avoid copying syntax from another version unverified.

### 11.1. Choosing Between Built-In Externalization and a Custom Adapter

| Option | When it fits | What to verify |
|---|---|---|
| Spring Modulith event externalization | Selecting and routing events to a framework-supported broker | Module version, routing, serializer, registry, ack, recovery |
| `@ApplicationModuleListener` + adapter | Custom transformation logic, enrichment, routing, or specialized control needed | Transactions, ack, errors, retries, stable IDs |
| Dedicated outbox + worker/CDC | Complex integration requirements, custom infra, or specialized delivery policies | Atomic write, polling/CDC, relay, dedup, operations |

These options can achieve similar outcomes, yet **must not be treated as equivalent in guarantees** without actually testing crashes, acks, and retries.

## 12. Designing Integration Events for Independently Deployed Consumers

An external consumer may still be running an older version when the producer deploys a new one. Integration events therefore require clear **compatibility** rules.

### 12.1. Naming and Versioning

Example:

```text
Event type:       orders.order-confirmed
Schema version:   1
Destination:      orders.confirmed.v1
Message key:      orderId
Event ID:         UUID
Time:             UTC / ISO-8601
Currency:         ISO 4217
```

There is no mandatory rule that the version must appear in the topic name. You can version in schema/headers or event types. Pick one consistent convention aligned with your tech stack and operational policies.

### 12.2. Compatible vs. Breaking Contract Changes

| Change | Risk | Control |
|---|---|---|
| Adding an optional field | Older consumers/serializers might reject new fields | Test backward/forward compatibility for the format |
| Removing/renaming a field | Older consumers lose required data | Versioning/migration or transition period |
| Changing currency unit | Consumers miscalculate despite valid parsing | Document units explicitly; treat semantic changes as breaking |
| Changing meaning of "confirmed" | Consumers misinterpret the trigger | Introduce a new event or transition roadmap |
| Changing timestamp format | Parsing/precision discrepancies | Explicit schema and historical data tests |
| Changing partition/message key | Per-order ordering changes | Test ordering and partitioning |
| Changing replay behavior | Consumers may see duplicate messages | Preserve `eventId` and idempotency |

**Event version is different from aggregate version.** `schemaVersion` governs the serialization contract; `aggregateVersion` represents the mutation sequence of an aggregate when needed by business logic. Never use `schemaVersion` to infer order-processing sequence.

### 12.3. Example JSON Schema Payload

A message sent to the broker might serialize as:

```json
{
  "eventType": "orders.order-confirmed",
  "schemaVersion": 1,
  "eventId": "120ca5b1-a9c0-46da-b786-3aa50c773a25",
  "orderId": "8a73a650-b1da-4513-b5aa-34caa5d64a9a",
  "confirmedAmount": "259900.00",
  "currency": "VND",
  "occurredAt": "2026-11-25T08:00:00Z"
}
```

This is an **illustrative payload**, not a mandatory standard imposed by Spring Modulith. In this example, the adapter converts internal `BigDecimal` to a string using `toPlainString()` to keep a consistent decimal representation; consumers must specify parsing, units, and rounding rules. Do not infer exact specification guarantees solely from sample JSON; maintain real schemas and tests.

## 13. Identity, Correlation, and Idempotency Across Boundaries

| Value | Role | Suggested rule |
|---|---|---|
| `eventId` | Identifies one event instance | Keep stable when resending the same event |
| `orderId` | Business key | Use as message key when per-order ordering is needed |
| `correlationId` | Links steps in the same workflow | Never replaces authentication/authorization |
| `causationId` | Points to the direct event/command that caused this event | Useful in long event chains |
| `traceId` | Telemetry tracing | Do not use as a business idempotency key |
| `schemaVersion` | Contract interpretation | Never use in place of aggregate sequence |

The producer **may** preserve the same `eventId` from domain event to integration event when both contracts describe the exact same occurrence. If one domain event splits into multiple integration events with distinct meanings, establish clear identity rules: each logical message may need its own ID while carrying `causationId` linking back to the originating domain event.

### 13.1. Consumers Must Handle Duplicates

Suppose Fulfillment receives `OrderConfirmedV1(eventId = E-42, orderId = O-9)` twice due to retries. Depending on business needs:

- Use a `processed_events(consumer_id, event_id)` table with a unique constraint.
- Add a unique constraint on the business action, such as one stock reservation per `orderId` and action type.
- Record "event processed" and DB side effects in the **same transaction** whenever possible.
- For downstream calls to other services, use idempotency keys and compensation/reconciliation policies.

One consumer deduplication approach (pseudocode):

```text
transaction:
  if processed_events.contains(consumerId, eventId):
      return
  reserveInventoryIfAllowed(orderId)
  processed_events.insert(consumerId, eventId) // unique
commit
acknowledge message only after commit
```

**Guard against race conditions:** two concurrent consumers may both observe an event as unprocessed. Unique constraints, locking, or atomic inserts must protect data—not a standalone `exists(...)` check before writing.

Never promise "end-to-end exactly once" relying solely on a broker mechanism; DB side effects and external APIs still need their own protections.

## 14. Ordering and Consistency Across Events

If Orders emits `OrderConfirmed` and later `OrderCancelled`, an external system may need to know **the order of events for the same order**. Under async processing or multiple partitions:

- Two events may be sent/received out of order due to retries or concurrency.
- Absolute order cannot be inferred from `occurredAt` alone across multiple clock sources.
- Using `orderId` as message key helps preserve partition locality/ordering when supported by the broker, yet does not solve every retry or multi-producer case.
- A monotonically increasing `aggregateVersion` or per-aggregate business sequence helps consumers detect late or missing events if generated faithfully by the domain.

### 14.1. Example: Consumers Must Not Update Blindly

Suppose Fulfillment already processed `OrderCancelled(orderId=O-9, version=12)`. If it later receives a redelivered `OrderConfirmed(orderId=O-9, version=11)`, it must not revert the status to confirmed because that event is stale.

Consumers need explicit rules:

1. Check version/sequence if provided by the contract.
2. Ignore events older than already-applied state.
3. Define how to handle **gaps** (receiving version 13 before seeing 12).
4. Consider compensating events or state resynchronization when events are missing.

These requirements belong to **integration flow semantics**; merely adding an event listener annotation does not solve them.

## 15. Reliability and Observability on Both Sides

For communication between modules and external services, distinguish metrics at each hop:

```mermaid
flowchart LR
    O["Orders\nsource commit"] --> R["Registry / outbox\npending publication"]
    R --> A["Externalization\nadapter"]
    A --> K["Broker\nack"]
    K --> F["Fulfillment\nprocess + commit"]
    F --> Q["Consumer ack"]
```

| Observation point | Useful metric/log | Meaning |
|---|---|---|
| Orders | `eventType`, `eventId`, `orderId`, `occurredAt` | Identifies source emission and business trigger |
| Publication registry | Incomplete publication count, oldest age, error status | Reveals internal backlog |
| Adapter/externalization | Attempt count, latency, broker ack/fail | Diagnoses outbound dispatch |
| Broker | Lag, retries, partitions, dead-letter per infra | Detects transport issues |
| Fulfillment consumer | Processed `eventId`, status, latency, side effect | Verifies receiver business outcome |
| End-to-end | `correlationId`, trace context | Connects source and destination across hops |

Do not use high-cardinality values like `eventId`, `orderId`, or `correlationId` as metric labels; they belong in logs/traces. Metric labels should favor bounded values such as `eventType`, consumer, outcome, destination, and error category.

When events cross a broker, tracing context may travel in message headers; when consumers run asynchronously or restart, do not assume the source HTTP request's MDC still exists. Correlation IDs required for business tracing should be durable data propagated consistently.

**Distinguish broker ack from consumer completion:** broker receipt confirmation **does not prove** Fulfillment reserved inventory or saved state successfully. Maintain metrics and reconciliation on both producer and consumer sides.

## 16. Testing Contracts and Failure Modes That Must Be Proven

An application with a simple test asserting the publisher called `publishEvent(...)` still has not proven that integration events are delivered properly or recoverable.

### 16.1. Testing Domain Events and Module Boundaries

In Spring Modulith, you can use `@ApplicationModuleTest` and `PublishedEvents` to verify Orders emits the right domain event:

```java
@ApplicationModuleTest
class OrderDomainEventTests {

    @Autowired
    OrderService orders;

    @Test
    void publishesOnValidTransition(PublishedEvents publishedEvents) {
        UUID orderId = createConfirmableOrder();
        orders.confirm(orderId);

        assertThat(publishedEvents.ofType(OrderConfirmed.class)
                .matching(OrderConfirmed::orderId, orderId))
                .hasSize(1);
    }

    private UUID createConfirmableOrder() {
        // Requires real Orders fixture in the project.
        throw new UnsupportedOperationException("Provide test fixture");
    }
}
```

This is an **illustrative skeleton**; add project-appropriate fixtures and imports. Test already-confirmed orders, invalid states, and concurrency to avoid emitting unintended events.

Verifying module boundaries:

```java
@Test
void modulesRespectTheirBoundaries() {
    ApplicationModules.of(ShopApplication.class).verify();
}
```

This verifies code dependencies against the Spring Modulith model; it **does not by itself prove** events reached the broker.

### 16.2. Testing the Adapter / Domain-to-Integration Mapping

For `OrderEventRelay`, verify that:

1. A valid `OrderConfirmed` produces the exact expected `OrderConfirmedV1`.
2. `eventId`, `orderId`, `currency`, and `occurredAt` are not altered incorrectly.
3. Destination and message key match the contract.
4. No sensitive fields or internal entities leak into the payload.
5. New contracts can read older data per compatibility policy.

At the unit-test level, fake/mock `ExternalEventPort` to verify payloads. At the integration-test level, use broker infrastructure or suitable test containers to verify routing, serialization, and acknowledgements.

### 16.3. Testing Commit, Crash, Retry, and Recovery

| Scenario | Guarantee to verify |
|---|---|
| Orders rolls back | No external side effects produced for uncommitted events |
| Orders commits, listener hasn't run yet | Publication persists when persistent store is configured |
| Broker send fails | Publication is not mistakenly marked completed |
| Broker receives, app crashes before completion | Resubmit may send duplicates, yet consumer is idempotent |
| Listener/adapter retries same event | Reuses identity/contract without creating a new logical event |
| Consumer receives duplicate | Business side effect occurs once via guarding key |
| V1 schema still present when V2 code deploys | Deserialization/migration succeeds |
| Events arrive out of order | Consumer handles version/sequence as designed |
| Broker acks but consumer fails | Consumer-side observability and retries exist |

For `@ApplicationModuleListener`, write integration tests with a **real committed transaction**, avoiding wrapping the test in a transaction that rolls back and prevents `AFTER_COMMIT` listeners from firing. For async execution, wait on conditions using Spring Modulith's `Scenario` API or bounded polling instead of fixed `Thread.sleep(...)`.

For the registry, use **real persistence** and test resubmitting remaining records after a restart. Tests that merely mock a `publish` method do not prove recovery.

## 17. When Is an Integration Event Unnecessary?

Not every domain event needs to go outside. Consider:

| Case | Suggested choice |
|---|---|
| Billing reacts inside the same Spring Modulith app | Internal application/domain event with an appropriate listener |
| Notifications is also a module in the same app | Internal application events may suffice |
| Fulfillment runs separately and needs order confirmations | Integration event over appropriate infrastructure |
| External system needs to **query** latest state on demand | A query API may fit better than events |
| Information is strictly an Orders implementation detail | Keep the event internal; do not externalize |
| External service requires stable version/format | Use a governed integration contract |
| Workflow requires an atomic transaction with another process's operation | Re-evaluate workflow, saga/orchestration, or compensation design; broker events do not create distributed transactions |

The choice depends on **owner, required consistency, change cadence, trust/security boundaries, and independent consumer lifecycles**.

## 18. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Domain event is just another name for Spring application event" | Domain event is a business concept; application event is Spring's delivery mechanism |
| "Integration event must be the same object as domain event" | You can map or share depending on contracts and boundaries |
| "Calling `publishEvent` sends directly to Kafka" | Requires externalization/adapter, destination, and real transport |
| "Sending inside `@Transactional` rolls back the broker too" | DB and broker do not typically share one atomic transaction |
| "Post-commit listeners can never lose events" | Crashes between commit and dispatch remain a risk without persisted publications |
| "The registry gives end-to-end exactly-once" | Retries and redeliveries can occur; consumers must be idempotent |
| "Broker ack means Fulfillment finished processing" | Broker ack only confirms a transport stage |
| "Events with the same name mean the same thing everywhere" | Each bounded context may have distinct terminology/definitions |
| "Changing a Java field is enough to change external schemas" | Format, compatibility, serializers, and consumers must be managed |
| "Consumers receive events in exact emission order" | Async execution, partitions, retries, and concurrency can reorder events |
| "Integration events should carry the whole OrderEntity" | Exposes implementation, sensitive data, and creates tight coupling |
| "Event Publication Registry is an event sourcing store" | The registry tracks publications; event sourcing uses event streams as the state store |

## 19. Practice Exercise: Separating Domain Events from Integration Events

**Context:** a Spring Boot/Spring Modulith application has Orders, Billing, and Notifications. An independent Fulfillment service must receive order confirmation events via a broker.

**Practice tasks:**

1. Identify the owner of `OrderConfirmed` and state the exact business conditions for emitting it.
2. Create an immutable domain event `OrderConfirmed` inside Orders' API/named interface.
3. Have `OrderService` emit the domain event only on valid state transitions within a transaction.
4. Implement an `@ApplicationModuleListener` in Billing to issue invoices idempotently after commit.
5. Create an integration contract `OrderConfirmedV1` independent of Orders' entities and repositories.
6. Write an adapter mapping `OrderConfirmed` to `OrderConfirmedV1`, specifying destination and message key.
7. Integrate the broker via Spring Modulith externalization or a port/adapter with a send-confirmation contract.
8. Configure a persistent Event Publication Registry or suitable outbox mechanism, then define retry/recovery policies.
9. Add unique constraints, a processed-events table, or idempotency keys for Fulfillment.
10. Write tests for commit/rollback, mapping/schemas, broker failures, crashes, retries, duplicate messages, and ordering.
11. Log by `eventId`/`correlationId` and add metrics/alerts for publication backlogs, broker delivery, and consumer lag.
12. Document the domain event, integration contract v1, owner, consumers, schema compatibility, and deprecation process.

### 19.1. Acceptance Criteria

| Criterion | How to verify |
|---|---|
| Orders is the source of truth for `OrderConfirmed` | Domain review + publisher tests |
| Billing does not depend on Orders internals | `ApplicationModules.verify()` |
| Rolled-back Orders transactions emit no external events | Rollback integration test |
| External contract contains no JPA entities/details | Contract review and serializer tests |
| Broker send failures are not falsely marked complete | Broker failure + registry tests |
| Pending publications are reprocessed | Persistent registry/recovery test |
| Duplicate deliveries do not cause Fulfillment to double-reserve | Idempotency and unique constraint tests |
| V1 remains readable when producer code upgrades | Compatibility tests with historical payloads |
| Failures can be traced to where processing broke | Logs, metrics, tracing, and producer/consumer reconciliation |

### Self-Check Questions

1. How do domain events differ from integration events in **purpose** and **contract boundary**?
2. Why can `OrderConfirmed` be both a domain event and a Spring application event?
3. When should you create a separate `OrderConfirmedV1` instead of sending `OrderConfirmed` straight to a broker?
4. Why is sending to a broker directly inside a DB transaction a dual-write risk?
5. What does an `AFTER_COMMIT` listener solve, and what crash gap remains?
6. How are the Event Publication Registry and a transactional outbox similar and different?
7. Why does a broker acknowledgement not prove the consumer completed business processing?
8. When a broker redelivers an event, why must `eventId` stay stable and why do consumers need idempotency?
9. Can `schemaVersion` replace `aggregateVersion` for checking event order?
10. Which tests actually prove an integration event can recover after failures?

## 20. Summary

A **domain event** publishes a **business-domain fact**; an **integration event** presents that fact as a **stable contract exchanged across system boundaries**. Spring application events are the in-application event transport mechanism and can distribute domain events across Spring Modulith application modules.

To deliver events externally with reliability, clearly decide **owners, contract mapping, commit boundaries, publication durability, retries, idempotency, versioning, ordering, and observability**. Spring Modulith provides supporting mechanisms like `@ApplicationModuleListener`, the Event Publication Registry, and event externalization, while persistence/broker configuration, crash testing, and duplicate handling remain the system's responsibility.

### References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event communication, transactional listeners, Event Publication Registry, and event externalization.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): application modules, API boundaries, named interfaces, and inter-module dependencies.
- [Spring Framework — Standard and Custom Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html#context-functionality-events): `ApplicationEventPublisher` and `@EventListener`.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener` processing phases.
