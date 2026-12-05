# Event Evolution Rules in Spring Modulith

## 1. Why do we need event evolution rules?

When organizing inter-module communication using **Spring Modulith application events**, we often begin with a simple event like `OrderConfirmed`. Initially only the `notifications` module listens in order to send emails. Months later, the system needs to add `reporting`, `loyalty`, update event data, and possibly publish some events to a message broker to integrate external systems.

If events are not designed for evolution, every new requirement can force the publishing module to constantly alter its logic, couple listeners to internal entities, break old consumers, or render unprocessed publications unreadable.

**Event evolution rules** are a set of principles that help:

1. **Scale the number of recipients:** add new listeners without modifying the publisher's business logic.
2. **Extend contracts:** add data while controlling impact on existing listeners.
3. **Extend workflows:** add post-commit tasks without breaking business invariants that require immediate consistency.
4. **Expand integration scope:** select events to publish out-of-process and manage payload versions.
5. **Scale operations:** handle multiple listeners, failures, retries, duplicates, backlogged events, and application version upgrades.

This lesson belongs to the **Event Design** chapter of the `SPRING_MODULITH_APPLICATION_EVENTS` module. The goal is to design application event communication that reduces coupling and protects business boundaries, while clarifying the roles of publishers, post-commit listeners, the Event Publication Registry, retries, testing, and observability.

### 1.1. A simple, extensible flow

~~~mermaid
flowchart LR
    Orders[Orders module] --> P[ApplicationEventPublisher]
    P --> E[OrderConfirmed]
    E --> N[notifications listener]
    E --> R[New reporting listener]
    E --> L[New loyalty listener]
    E -. Selectively externalize .-> X[Integration adapter]
    X --> B[(Message broker)]
    B --> S[External system]
~~~

Here, `orders` only knows the fact that **the order was confirmed**. It does not need to call `NotificationService`, `ReportingService`, or `LoyaltyService`. Even so, listeners still depend on **event semantics and structure**, so extensibility requires careful contract management.

## 2. Distinguishing types of evolution

| Type of evolution | Example | Core rule |
| --- | --- | --- |
| **Add a consumer** | Add a `loyalty` listener | Never make the publisher aware of the listener's name or behavior |
| **Add a field to an event** | Add `salesChannel` to `OrderConfirmed` | Evaluate Java compatibility and serialization compatibility separately |
| **Add an event type** | Introduce `OrderReadyForShipment` | Create a new event when the new business meaning is genuinely distinct |
| **Change event meaning** | `OrderConfirmed` changes from “stock reserved” to “awaiting reservation” | Treat as a breaking contract change, even if the name and types stay identical |
| **Externalize an event** | Externalize `OrderConfirmed` to Kafka | Manage schema, routing, versioning, and data as a public contract |
| **Change processing timing** | Move listener to asynchronous post-commit | Evaluate transactions, consistency, rollbacks, and failures |
| **Add retry/recovery** | Replay incomplete publications | Consumers need idempotency; verify backlogged event payloads |

Not all forms carry equal risk. Adding an independent listener may impact only the receiving module; changing an event's semantics can require redesigning every consumer.

## 3. Preserving business semantics is the first rule

An event should express **what has happened**, have a **clear owner**, and carry semantics independent of how any listener processes it.

Examples in an e-commerce system:

- `OrderCreated`: an order has been created.
- `OrderConfirmed`: the order has met the `orders` module's confirmation criteria.
- `PaymentCaptured`: the `payments` module recorded successful payment capture.
- `OrderReadyForShipment`: the order met conditions for handover to logistics.
- `OrderCancelled`: the order has been validly cancelled.

These events may relate to one another, yet **must never be treated as synonymous**. If the “confirmed” criterion changes, evaluate whether the existing event still retains its original meaning.

### 3.1. When should you extend an existing event?

Extending an existing event is usually appropriate when:

- The underlying business fact **has not changed**.
- The new field merely supplies extra context, such as sales channel, timestamp, or category.
- Old consumers can still act correctly without knowing about the new field.
- The new data can be omitted or have a valid default for legacy messages.

Example: adding `salesChannel` to `OrderConfirmed` while the meaning “order confirmed” stays completely intact.

### 3.2. When should you create a new event?

Creating a new event is appropriate when:

- There is a **distinct business milestone**, such as `OrderPaid` vs. `OrderReadyForShipment`.
- The rule defining an outcome has changed in a way that could cause old consumers to misinterpret it.
- Consumers may need to react to two distinct facts at different times.
- The new payload/contract cannot be safely interpreted by existing consumers.

For example, do not “stretch the meaning” of `OrderConfirmed` to implicitly mean “packed and ready to ship.” Confirmation and shipment readiness can be days apart. Naming a new event to reflect the exact business milestone prevents listeners from acting prematurely.

### 3.3. Ownership does not change when adding consumers

If `orders` publishes `OrderConfirmed`, the `orders` module continues to own the conditions and timing of publication. Having `loyalty` register a new listener **does not** grant it authority to decide when an order is confirmed.

~~~text
orders:        decides whether the order is confirmed or not
notifications: decides how to send emails
reporting:     decides how to update metrics
loyalty:       decides which policy awards points
~~~

Each consumer manages its own data and outcomes. Never let `loyalty`'s listener directly modify `OrderRepository` or force the publisher to include internal details purely for points-calculation convenience.

## 4. Scaling the number of listeners without increasing publisher coupling

Spring provides `ApplicationEventPublisher` to publish events within the same application context. Spring Modulith adds module-based organization, listeners, and publication mechanisms suitable for transactional events.

Example contract published by the `orders` module:

~~~java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {}
~~~

If the event lives in the `orders.events` subpackage, the owning module can expose it via a named interface:

~~~java
// com/example/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

To restrict which types `reporting` may reference from `orders`:

~~~java
// com/example/shop/reporting/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.example.shop.reporting;
~~~

An internal listener in `reporting`:

~~~java
package com.example.shop.reporting.internal;

import com.example.shop.orders.events.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class SalesReportingListener {
    private final SalesProjectionService projections;

    SalesReportingListener(SalesProjectionService projections) {
        this.projections = projections;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        projections.recordConfirmedOrder(
            event.eventId(), event.orderId()
        );
    }
}
~~~

In this example, `SalesProjectionService` is an internal service in `reporting` that the application must define. `@ApplicationModuleListener` is Spring Modulith's annotation providing asynchronous, transaction-bound listener semantics executing in its own transaction. Dependencies, transaction management, and async execution must be configured appropriately for the Spring version in use.

To add a `loyalty` listener, the team can add a bean/listener in the `loyalty` module against the already-published `OrderConfirmed` contract. The `orders` service **does not need to be modified to know** the consumer list, provided the current event carries enough information and the listener does not demand semantic changes.

### 4.1. Do not equate “adding a listener” with “zero cost”

Every new listener still carries:

- Its own initialization and processing time.
- Coupling to the event's schema and semantics.
- Its own risks of failure, retries, duplicates, and backlogs.
- A need to monitor publication status if the task is critical.
- Potential load on databases or external services if concurrency is unbounded.

With the default synchronous `@EventListener`, a new listener can also lengthen the event-publishing request and fail the originating transaction if exceptions propagate. When moving to post-commit transactional listeners, evaluate eventual consistency and independent error handling.

## 5. Payload extension rules: compatibility is more than adding a field

In Java, extending a record/class **is a source-code API change**. When externalized to JSON/Avro/Protobuf, extending a payload is also a **wire contract** change. These two kinds of compatibility differ.

### 5.1. Initial internal event example

~~~java
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {}
~~~

Event publishing code:

~~~java
events.publishEvent(new OrderConfirmed(
    UUID.randomUUID(),
    orderId,
    Instant.now()
));
~~~

Suppose sales channel information must be added:

~~~java
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt,
    String salesChannel
) {}
~~~

**Important note:** adding `salesChannel` to the record removes the automatically generated three-argument constructor. Code calling `new OrderConfirmed(eventId, orderId, occurredAt)` must be updated or provided with a compatible constructor. Consumers calling old accessors such as `orderId()` may not need source edits, yet the whole application must still be rebuilt and run consistently.

If a transition period is needed, you can provide a three-argument constructor:

~~~java
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt,
    String salesChannel
) {
    public OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
    ) {
        this(eventId, orderId, occurredAt, "UNKNOWN");
    }
}
~~~

An auxiliary constructor does not automatically guarantee binary compatibility with precompiled artifacts or the active serializer. In a modular monolith, modules are typically built and released together, allowing the whole codebase to be verified. **Even so, never ignore event data already persisted as serialized payloads** in the registry or external consumers.

### 5.2. Contract change classification table

| Change | Typical impact | Recommended handling |
| --- | --- | --- |
| Add optional field | Old consumers may ignore it if the deserializer permits; Java producers/code need updates | Provide explicit default/nullability, test compatibility |
| Add required field | Old payloads lack the field; new consumers may reject them | New version or safe legacy-value reading strategy |
| Rename field | Consumers reading the old name fail or lose data | Overlap phase, alias/schema migration if supported |
| Remove field | Consumers still reading that field fail | Deprecate, monitor usage, then remove later |
| Change data type | Impacts serializers, validation, or arithmetic | Verify readability on both producer and consumer; usually requires a version |
| Change unit | `amount` from VND to minor units | Treat as a semantic change; introduce a new field stating the unit explicitly |
| Rename event type | Subscriptions/routing and consumer behavior may break | Transition policy or new event type |
| Change publish timing | Event may arrive before business preconditions consumers expect | Re-evaluate semantics; create a new event if needed |
| Restructure Java package | Internal listeners and class-name-serialized data may break | Use a stable public API; test reading legacy publications |
| Add consumer | Publisher can remain unchanged | Verify listener, concurrency, idempotency, and observability |

**No change is “universally safe” across all serializers.** For example, a JSON consumer configured to reject unknown properties will fail on a new field; Avro/Protobuf have their own schema evolution rules; compatibility must be tested against the exact codec and contract.

### 5.3. Illustrative JSON event before and after extension

V1 contract:

~~~json
{
  "eventId": "9f8d3bb0-3d26-4593-b293-9fc9cd2a0ac3",
  "eventType": "orders.confirmed",
  "schemaVersion": 1,
  "orderId": "e8a71a83-aeb9-47b3-b8de-3c31a2fd5eef",
  "occurredAt": "2026-11-25T08:00:00Z"
}
~~~

V2 adding an optional field:

~~~json
{
  "eventId": "8c3f6e8a-359c-4305-acba-f4df5bf4cf32",
  "eventType": "orders.confirmed",
  "schemaVersion": 2,
  "orderId": "e8a71a83-aeb9-47b3-b8de-3c31a2fd5eef",
  "occurredAt": "2026-11-25T08:05:00Z",
  "salesChannel": "MOBILE"
}
~~~

This is an **illustrative team-designed envelope**, not a JSON structure imposed by Spring Modulith. In real systems, you do not necessarily increment a major `schemaVersion` for every optional field: versioning follows organizational compatibility conventions, schema registries, and transports. The V1/V2 example helps practice migration testing.

For old consumers:

- If designed to ignore unknown fields, the consumer can still process V2.
- If enforcing strict exact schemas, the consumer may reject V2.
- If consumer business logic depends on a wrong default value, deserialization succeeds yet calculations still go wrong.

For new consumers:

- Must interpret V1 payloads lacking `salesChannel` under an explicit policy, such as `UNKNOWN` or skipping the new feature.
- Must never silently turn a missing field into a value that alters money, inventory, or confirmation criteria.
- Must test both V1 and V2 if stored messages or pending publications remain.

## 6. Separating intra-module contracts from external system contracts

An essential evolution rule is never letting external consumers' preferences dictate the internal domain model directly. Spring Modulith handles **application events** inside the application while also offering **event externalization** to select events and forward them to supported transports.

### 6.1. Two design strategies

**Strategy A — Externalize the domain event directly:** simple when the record already holds stable data sufficient for consumers without exposing internals. Changing event fields must then account for both internal listeners and external consumers.

**Strategy B — Separate integration DTOs:** a mapping layer transforms `OrderConfirmed` into an external DTO such as `OrderConfirmedIntegrationV1`. The domain event continues to express the business fact; the external schema has its own versions, format, and lifecycle.

~~~mermaid
flowchart LR
    Service[orders service] --> Internal[OrderConfirmed - domain event]
    Internal --> Local[Internal listeners]
    Internal --> Mapping[Mapping / externalization policy]
    Mapping --> Contract[orders.confirmed.v1 integration payload]
    Contract --> Broker[(Broker)]
    Broker --> Consumer[External consumer]
~~~

If external consumers need extra display fields that the domain event does not need, extending the DTO avoids back-pressure on the domain. If additional data must be looked up during mapping, account for transactions, consistency, and data availability timing; do not arbitrarily read mutable state and claim it is a publication-time snapshot.

### 6.2. An explicit integration DTO

~~~java
package com.example.shop.orders.integration;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmedIntegrationV1(
    UUID eventId,
    String eventType,
    int schemaVersion,
    UUID orderId,
    Instant occurredAt,
    String salesChannel
) {}
~~~

Adapter mapping the source event to the DTO:

~~~java
final class OrderIntegrationMapper {
    private OrderIntegrationMapper() {}

    static OrderConfirmedIntegrationV1 toV1(
        OrderConfirmed source,
        String salesChannel
    ) {
        return new OrderConfirmedIntegrationV1(
            source.eventId(),
            "orders.confirmed",
            1,
            source.orderId(),
            source.occurredAt(),
            salesChannel
        );
    }
}
~~~

The code is illustrative; `OrderConfirmed` must be imported, and `salesChannel` must originate from a semantically reliable source. If a DTO carries `V1` in its name yet undergoes breaking schema changes, `V1` becomes misleading: maintain consistent versioning and migration rules.

Spring Modulith provides mechanisms to select, map, and route externalized events. Exact configuration APIs depend on version and adapter type; having a separate DTO does not automatically configure mapping, serialization, or brokers. Wire the adapter with appropriate configuration/code and test against the real infrastructure.

### 6.3. A public contract does not mean a public entity

Do not define events like this:

~~~java
// Anti-pattern example: leaks the persistence model
public record OrderConfirmed(OrderJpaEntity order) {}
~~~

Entities can carry:

- Lazy relationships that cause errors when consumers or serializers access them.
- State that mutates over time, no longer serving as an event-time snapshot.
- Personal/sensitive information that should not be broadcast to every consumer.
- Database details and internal rules that other modules should not depend on.

Pass business identifiers, curated data, and necessary immutable snapshots. When consumers need extra queries, provide a public read API with a clear contract and access control.

## 7. Preserving module boundaries during evolution

Spring Modulith detects application modules by packages and verifies inter-module dependencies. As the system evolves, uphold these principles:

1. The publishing module owns the event and publication timing.
2. Receiving modules import only the publishing module's public contract or named interface.
3. Listeners do not access the publisher's internal repositories or implementations.
4. Each receiving module owns its downstream handling, state persistence, and retry mechanisms.
5. Changes to API/event definitions must be checked against dependent modules.

Example:

~~~text
com.example.shop
├── orders
│   ├── OrderOperations.java
│   ├── events
│   │   ├── package-info.java  (@NamedInterface("events"))
│   │   └── OrderConfirmed.java
│   └── internal
│       ├── OrderManagement.java
│       └── OrderRepository.java
├── notifications
│   ├── package-info.java
│   └── internal/OrderNotificationListener.java
├── reporting
│   └── internal/SalesReportingListener.java
└── loyalty
    └── internal/LoyaltyListener.java
~~~

When the `loyalty` module adds a listener, it is permitted to depend on `orders::events` if dependency constraints allow it. It must **not** import `orders.internal.OrderRepository` just to fetch extra details for calculating points.

Architecture test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTest {
    @Test
    void validatesModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`modules.verify()` can detect dependency violations against the declared model; it does not automatically verify external JSON compatibility, message ordering, transactions, or idempotency.

## 8. Evolving events in the context of transactions and processing timing

An event should only describe a fact genuinely established under business rules. If `orders` updates state inside a transaction, letting a listener run **before commit** can produce wrong outcomes if the transaction subsequently rolls back.

### 8.1. Comparing listener types when adding new tasks

| Mechanism | Primary semantics | Evolution risk |
| --- | --- | --- |
| Default `@EventListener` | Usually synchronous at publication time | New listeners can add latency or break the source transaction if exceptions propagate |
| `@TransactionalEventListener(AFTER_COMMIT)` | Executes after source transaction commits successfully | Runs outside the source transaction; post-commit failures must be managed separately |
| `@ApplicationModuleListener` | Spring Modulith's convenience annotation for async transactional listeners in their own transaction | Requires appropriate idempotency, observability, and recovery strategy |

For example, sending emails, updating reports, or awarding points can be post-commit tasks if eventual results are acceptable. Conversely, mandatory inventory checks before confirming an order should not rely solely on an async post-commit listener.

### 8.2. Every listener needs a failure plan

Adding a listener means adding another point where failure can occur:

~~~mermaid
sequenceDiagram
    participant O as orders
    participant TX as Transaction
    participant N as notifications
    participant R as reporting
    participant L as loyalty

    O->>TX: Update order + publish OrderConfirmed
    TX-->>O: Commit succeeds
    O-->>N: Event after commit
    O-->>R: Event after commit
    O-->>L: Event after commit
    N-->>N: Completed
    R-->>R: Transient failure
    L-->>L: Completed
    Note over R: Retry reporting publication if configured
~~~

Never let a failing email listener alter the already-committed fact that “the order was confirmed.” Receiving modules must clearly track in-progress, completed, or retry-needed states according to their domain rules.

## 9. Publication registry: evolution must account for backlogged events

When Spring Modulith uses the **Event Publication Registry** with an appropriate storage backend, the system can track publications targeted at transactional listeners and record when each listener finishes successfully.

One event with three listeners can correspond to **three independent publications**. `notifications` succeeding does not mean `reporting` has finished. Incomplete publications can be considered for replay under the corresponding API/configuration policy.

### 9.1. Why can schema upgrades cause failures?

Suppose:

1. An old version of `OrderConfirmed` is persisted in the registry.
2. `reporting` fails, leaving the publication incomplete.
3. A new version of the system deploys with renamed classes, removed fields, or changed data types.
4. The resubmission mechanism attempts to read the old payload using the new serializer/model.

If serialization is incompatible, the publication may fail to decode or listeners may misinterpret the data. That is why **checking only the current Java record/class is not enough**.

### 9.2. Safety rules when changing events with backlogged publications

- Check the event types and formats stored by the registry/backend.
- Determine how many incomplete publications exist for the event type about to change.
- Ensure the new code version can read old payloads, or prepare an explicit migration plan.
- Test resubmitting legacy publications in a test environment matching the real backend.
- If renaming packages/classes, evaluate impact on type discriminators/serialization metadata.
- Avoid deleting an old listener without a plan for publications still waiting on that listener.
- Never turn “retry succeeded” into creating **a new business action with a different meaning** from the original.

Exact steps depend on how the registry is configured (JDBC, JPA, MongoDB, or other supported backend), the Spring Modulith version, and the serializer in use. The registry helps manage processing state, yet **does not automatically solve every schema evolution or legacy data issue**.

### 9.3. Retries can produce duplicate side effects

A listener may send an email successfully yet crash before its publication is marked complete. The next resubmission may resend the email.

Idempotency key example:

~~~text
eventId = "evt-123"

notifications:
  receives evt-123 attempt 1
  provider sends email successfully
  application crashes before marking complete

notifications:
  receives evt-123 again
  checks or uses idempotency key
  does not send duplicate if already processed successfully
~~~

Keeping `eventId` only in memory is insufficient across restarts or multiple replicas. Checking and recording processed events should rely on durable storage, unique constraints, or an appropriate reliable synchronization mechanism. For external systems, partner-supported idempotency keys or reconciliation workflows are needed.

## 10. Designing for duplicates, late events, and out-of-order delivery

Scaling from one listener to multiple concurrent consumers typically brings **duplicates**, **ordering**, and **concurrency** challenges to the forefront.

### 10.1. Event ID and aggregate version solve different problems

| Field | Purpose |
| --- | --- |
| `eventId` | Identifies a specific event emission; supports deduplicating repeated processing |
| `aggregateId` or `orderId` | Identifies the related business aggregate |
| `aggregateVersion` | Captures change order on the same aggregate if consistently produced by the source |
| `occurredAt` | When the event occurred; useful for auditing, does not replace sequences |
| `correlationId` | Links events within a single request or workflow |
| `causationId` | Points to the event/command that triggered a new event when modeled |

Two events with different `eventId` values can belong to the same `orderId`; receiving the same `eventId` again is a duplicate of one event, whereas receiving an event for the same aggregate with a lower version is a **stale/out-of-order** issue. Do not handle both with a simple timestamp check.

### 10.2. Example versioned projection update

~~~java
// Illustrates business logic; repository and transactions are defined
// in the reporting module.
void apply(OrderStatusChanged event) {
    var projection = projections.find(event.orderId());
    if (projection != null
            && event.aggregateVersion() <= projection.version()) {
        return; // Duplicate event or older than the already applied state.
    }
    projections.save(
        new OrderView(
            event.orderId(),
            event.newStatus(),
            event.aggregateVersion()
        )
    );
}
~~~

The snippet above **is not sufficient for safety under concurrent threads**: you need transactions, optimistic locking, or unique/compare-and-set guards so two updates do not overwrite each other wrongly. Additionally, skipping missing versions depends on domain logic: some workflows must process every event sequentially rather than jumping straight to the latest state.

### 10.3. When externalizing events

With Kafka, routing by `orderId` as the partition key can group events for the same order into one partition when the producer uses consistent partitioning. Partition ordering does not guarantee **global** ordering across partitions, topics, retry paths, or multiple sources. External consumers must define their own version/state-machine and idempotency strategies.

Never assume end-to-end “exactly once” simply because a message broker supports transactions. Producers, the registry, brokers, consumer databases, and external services still have independent failure points.

## 11. Versioning and contract deprecation policies

When an event is used by multiple modules or external systems, define the contract's **lifecycle**.

### 11.1. An expand → migrate → contract workflow

~~~mermaid
flowchart LR
    A[Audit existing consumers] --> B[Expand: add compatible new field/type]
    B --> C[Deploy consumers reading both old and new]
    C --> D[Migrate: producer emits new contract]
    D --> E[Monitor legacy backlog/publications]
    E --> F[Contract: retire old contract with control]
~~~

Suppose `totalAmount` must change from a decimal to minor currency units:

1. **Audit:** which consumers currently use `totalAmount`, and which serializer is used?
2. **Expand:** add `totalAmountMinor` along with `currency`, retaining `totalAmount` during transition if feasible.
3. **Consumer migration:** new consumers understand both representations and prefer the new field.
4. **Producer migration:** emit new data for future messages; verify rounding rules, units, and historical data.
5. **Backlog:** inspect legacy messages remaining on the broker/registry before removing old reader code.
6. **Contract:** retire the old field after verifying every consumer is ready.

Keeping both fields simultaneously is a migration option, not a universal rule; if legacy data cannot be interpreted reliably, introduce a clear new event type/schema version.

### 11.2. Distinguishing schema version from semantic version

A serializer may still decode a payload while consumers break semantically if the meaning changes. Example:

- V1: `OrderConfirmed` is published only after stock has been reserved successfully.
- V2: `OrderConfirmed` is published immediately upon request receipt, before stock reservation.

The JSON might be **identical**, yet a shipping consumer handling V2 would start shipping too early. You need a **different event** reflecting the new state, or a contract change communicated, migrated, and tested via business workflows.

An event name is part of a semantic promise; never reuse an old name for a different business fact.

### 11.3. Documenting contracts as a shared asset

A minimal event catalog might include:

| Attribute | Example |
| --- | --- |
| Event type | `orders.confirmed` |
| Owning module | `orders` |
| Semantics | Order validly confirmed under current rules |
| Publication timing | Inside the order state-change transaction; consumers handle after commit |
| Required fields | `eventId`, `orderId`, `occurredAt` |
| Internal consumers | `notifications`, `reporting`, `loyalty` |
| External consumers | `shipping-service` if externalized |
| Versioning policy | Maintain legacy schema readability during transition |
| Failure policy | Registry/outbox for producer; consumer-side idempotency |
| Change approval owner | Team responsible for `orders` domain |

A catalog helps teams spot changes affecting multiple consumers early. You do not need a heavy governance tool; documentation can live alongside source code and be verified during reviews.

## 12. Security rules as events grow richer

“Adding just enough data” can tempt teams into putting fields into events that consumers do not need:

- Emails, home addresses, and phone numbers.
- Access tokens, auth keys, or sensitive payment data.
- Entire entities/aggregates including internal history.
- Internal fields used for pricing, risk scoring, or fraud checks.

Practical rules:

1. Add a field only when there is a **defined business need**.
2. For internal consumers, consider a public read API or appropriate data snapshot instead of importing entities.
3. For external consumers, enforce topic/queue authorization and data-category retention policies.
4. Never log raw sensitive payloads into logs/traces for debugging.
5. When a new field widens data-sharing scope, re-evaluate existing consumers rather than checking only the compiler.

Successful event evolution must preserve **information boundaries**, not merely Java package boundaries.

## 13. Testing extensibility

### 13.1. Testing the publishing module

For `orders`, verify:

- `OrderConfirmed` is published only when confirmation conditions hold.
- No spurious business outcome is published when the transaction rolls back.
- Events carry proper identifiers, timestamps, minimal data, and accurate semantics.
- Adding a new listener does not require editing `orders`' business behavior.

Spring Modulith provides `@ApplicationModuleTest` to test within module boundaries and inspect published events (e.g., via `PublishedEvents` per your version's API).

### 13.2. Contract testing

| Test | Purpose |
| --- | --- |
| Producer V2 → consumer V1 | Do old consumers tolerate the added field? |
| Producer V1 → consumer V2 | Do new consumers handle the missing field? |
| Event before/after class/package refactor | Can old persisted payloads still deserialize? |
| Event with unknown enum/value | Does the consumer fall back safely or route to error handling? |
| Old and new event types coexisting | Are there double-counts, duplicate emails, or duplicate shipments? |
| Different consumers reading one event | Does each party handle only its own responsibility? |

Do not test only Java objects after editing a record; run contract tests against **actual codecs** such as Jackson, Avro, or Protobuf and the receiving side's configuration where applicable.

### 13.3. Transaction and publication testing

Key cases:

1. Source transaction commits; post-commit listeners succeed.
2. Source transaction rolls back; no post-commit tasks act on nonexistent results.
3. Listener fails post-commit; incomplete publication remains observable/recoverable per config.
4. Resubmit the same `eventId`; consumer produces no duplicate side effects.
5. Deploy new code while the registry still holds publications using old payloads/event types.
6. With multiple listeners, one failing listener does not mask other listeners' completion status.
7. When externalized, broker goes down and recovers; events process per retry policy.

`ApplicationModules.of(...).verify()` checks **dependency structure**. It cannot replace tests for transactions, codecs, messaging infrastructure, or multi-instance operations.

### 13.4. Observing growth

Track published event counts, listener duration, pending publications, retry failures, duplicate rates, and consumer backlogs. As listeners are added, monitor metrics broken down by **event type and consumer/module** rather than a single application-wide error count.

Example application-designed structured log:

~~~json
{
  "eventType": "orders.confirmed",
  "eventId": "e6b43f7d-5c49-4f7b-a890-24e0155da141",
  "module": "reporting",
  "listener": "SalesReportingListener",
  "status": "retryable_failure",
  "attempt": 2
}
~~~

Illustrative field names and statuses are not Spring Modulith's default log schema. Avoid logging personal data; use `eventId` and appropriate trace/correlation IDs.

## 14. Example: evolving `OrderConfirmed` across three phases

**Context:** Initially the application only sends an email when an order is confirmed. Later it needs loyalty points and sales-channel reporting; eventually it must send an event to an external shipping system.

### Phase A — One event, one listener

~~~text
orders:
  OrderConfirmed(eventId, orderId, occurredAt)

notifications:
  on(OrderConfirmed) → send confirmation
~~~

Boundary: `orders` owns state; `notifications` owns sending notifications.

### Phase B — Adding listeners and optional data

~~~text
orders:
  OrderConfirmed(eventId, orderId, occurredAt, salesChannel?)

notifications:
  on(OrderConfirmed) → send confirmation

reporting:
  on(OrderConfirmed) → update sales by channel

loyalty:
  on(OrderConfirmed) → award points
~~~

Ensure `salesChannel` has valid values and is clearly modeled for legacy orders. `reporting` can use an `UNKNOWN` bucket in statistics if business policy permits; never guess `WEB`.

`loyalty` must guard against double-crediting points when the listener retries. `notifications` can continue using `orderId` without needing to know `salesChannel`.

### Phase C — Externalizing events for logistics

~~~text
orders event
    ├── notifications
    ├── reporting
    ├── loyalty
    └── integration mapper → orders.confirmed.v1 → broker → shipping
~~~

Before externalizing:

- Verify whether `OrderConfirmed` is genuinely the business milestone permitting shipment creation. If packing must finish first, introduce `OrderReadyForShipment` instead of silently changing the old event's meaning.
- Define an independent integration DTO/schema if external consumers have their own upgrade lifecycle.
- Configure externalization and publication/recovery backends appropriately.
- Design the shipping consumer to prevent duplicate shipments, handle legacy events, and handle schema errors.
- Test rollback conditions, broker failures, backlogged publications, duplicates, and ordering.

### Final decision table

| Requirement | Design decision |
| --- | --- |
| Add SMS alongside email on confirmation | Add a consumer or update `notifications` internally |
| Add points awarding | Add `loyalty` listener, idempotent by `eventId` or business key |
| Add sales channel to reporting | Extend contract with defaults/compatibility plan |
| Notify external logistics system | Externalize chosen contract; manage schema/versioning |
| Start shipping only after packing completes | Create a new event reflecting the `ReadyForShipment` milestone |
| Rename `orders.events` package | Check module dependencies and old serialized publications |
| Old listener failing before deploy | Verify compatibility and resubmission before retiring contract |

## 15. Anti-patterns to avoid

**Anti-pattern 1 — Every new consumer adds a new call in the publisher.**

~~~java
// Publisher is directly coupled to each recipient.
notifications.sendOrderConfirmed(order);
reporting.recordOrder(order);
loyalty.addPoints(order);
~~~

This forces `orders` to know downstream task details and can drag non-core failures into its transaction. Events let the publisher announce facts while listeners manage their own responsibilities. Keep direct API calls only for preconditions needing synchronous results before commit.

**Anti-pattern 2 — Turning an old event into a command with a different meaning.**

Changing `OrderConfirmed` to mean “confirmation requested” while keeping the name tricks consumers into believing the order is already valid, causing premature emails or shipments. Instead, use a command/request object or a new event with an accurate name and meaning.

**Anti-pattern 3 — Changing the schema and immediately deleting legacy reader code.**

Incomplete publications and messages still on the broker may carry legacy payloads. Audit backlogs, migrate, test serializers, and apply expand → migrate → contract.

**Anti-pattern 4 — Passing entire JPA entities through events to avoid schema evolution.**

This leaks persistence structure and couples consumers to mutable internal state. Use immutable event DTOs with curated data.

**Anti-pattern 5 — Using retries without idempotency.**

Retries can send two emails, award points twice, or create two shipments. Each receiving module must control duplicate processing and failures according to its own persistence capabilities.

**Anti-pattern 6 — Treating `@ApplicationModuleListener` as the solution for all consistency.**

Post-commit listeners cannot replace invariants that must hold before the originating transaction finishes. Choose synchronous vs. asynchronous based on business invariants.

**Anti-pattern 7 — Assuming adding a JSON field is always compatible.**

Strict-schema consumers, unknown enums, required fields, or different serializers may reject payloads. Test compatibility with the real codecs and actual code.

## 16. Practice exercise: evolving an event

### Problem statement

A Spring Modulith application has three modules: `orders`, `notifications`, and `reporting`. Current event:

~~~java
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {}
~~~

After launch, the business requests:

1. Add `loyalty` to award points when an order is confirmed.
2. Report revenue by `salesChannel`, though some older orders lack this data.
3. Send events to an external logistics system outside the application.
4. Ensure the `loyalty` listener does not award points twice when publications are replayed.
5. Preserve recoverability for incomplete publications created before the upgrade.
6. Create shipment orders only when an order reaches `READY_FOR_SHIPMENT`.

### Learner tasks

- **Design boundaries:** state which module owns the event fact, data, and processing tasks.
- **Select events:** decide whether to keep `OrderConfirmed` and whether to add `OrderReadyForShipment`.
- **Design contracts:** specify old fields, new fields, defaults, and the schema evolution plan.
- **Design listeners:** state annotations/transaction semantics, data owned by each module, retry behavior, and idempotency.
- **Design externalization:** identify which events go to the broker and standardize payload/schema versions.
- **Design tests:** list cases covering old/new schemas, rollbacks, retries, duplicates, and broker outages.
- **Design operations:** identify metrics/logs to monitor for diagnosing incomplete publications.

### Self-check hints

| Issue | Well-founded option |
| --- | --- |
| Awarding points | Add a listener in `loyalty`, persist processing markers by stable ID and unique constraint |
| Channel reporting | Add optional field interpreted as `UNKNOWN` when absent; test both old and new payloads |
| Sending to logistics | Prefer `OrderReadyForShipment` if shipment starts only after packing |
| Retries | Use an appropriate registry/outbox to track publications and protect consumers against duplicates |
| Deploying with backlogged events | Ensure new code reads old serialized payloads or provide a safe migration |
| Boundary protection | Receiving modules depend only on public events/APIs, never accessing `orders.internal` |

## 17. Checklist before accepting an event change

- [ ] Confirmed the module owning the event and precisely defined what happened.
- [ ] Does the extension preserve original business meaning? If different, considered creating a new event.
- [ ] Checked which internal consumers depend on the event and whether package boundaries are respected.
- [ ] Checked whether new tasks can run post-commit or require synchronous results before business decisions.
- [ ] Evaluated field additions/removals/renames on both the Java API **and** serialized payloads.
- [ ] Added schema compatibility tests between old and new producers/consumers.
- [ ] Event carries minimal data without exposing entities or sensitive info.
- [ ] Policies exist for retries, duplicates, late arrivals, and ordering.
- [ ] Backlogged publications or historical messages can still be read and processed properly.
- [ ] Externalized events have appropriate targets, routing, contracts, and versions.
- [ ] Monitoring is sufficient to identify which listener failed and which publications remain pending.
- [ ] Deprecation plan for old fields/events has clear milestones and acceptance criteria.

**Core rule:** event evolution must protect **business truth, ownership boundaries, and consumer interpretability**. Spring Modulith helps organize publishing and receiving application events, yet compatibility across semantics, schemas, transactions, and recovery still requires deliberate design and testing.
