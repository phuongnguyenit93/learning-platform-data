# Event Metadata

> **Chapter:** Event Model  
> **Scope:** `SPRING_MODULITH_APPLICATION_EVENTS` — organizing communication across Spring Modulith modules via application events to reduce coupling and protect business boundaries, while designing publishers, post-commit listeners, the Event Publication Registry, retries, tests, and observability for reliable event processing.

## 1. Why Do Events Need Metadata?

In an e-commerce application split into `Orders`, `Billing`, and `Notifications` modules, an `OrderConfirmed` event might carry only the confirmed order's ID:

```java
public record OrderConfirmed(UUID orderId) {}
```

This shape tells `Billing` **which order** was confirmed, yet when something goes wrong, it is hard to answer:

- **Which event occurrence** is this? Is the listener receiving the exact same event again?
- **When** did the event occur? How long was listener processing delayed?
- Which request, job, or **event chain** does this event belong to?
- Which **contract version** does the payload belong to after new code is deployed?
- Under concurrent processing, which **state version** of the order does this event correspond to?
- How do we tell whether invoice creation failed in the publisher, the Event Publication Registry, or a specific listener?

**Event metadata** consists of attributes describing an event's *identity, origin, timing, causal relationships, context, and interpretation rules*. Metadata helps modules understand and operate events; the **business payload** describes the business fact the event announces.

```mermaid
flowchart LR
    P["Orders\npublisher"] --> E["OrderConfirmed\nmetadata + payload"]
    E --> B["Billing\nlistener"]
    E --> N["Notifications\nlistener"]
    E -. "eventId / correlationId" .-> O["Logs, metrics,\ntraces, recovery"]
```

In Spring Modulith, metadata is especially valuable because listeners can execute **after commit**, **asynchronously**, or be **reprocessed** after errors. A successful HTTP request does not prove every listener finished. Metadata supplies the keys linking the originating event, processing attempts, and operational outcomes.

## 2. Distinguishing Business Payload from Metadata

An `OrderConfirmed` event may contain two categories of data:

| Category | Examples | Question It Answers |
|---|---|---|
| **Business payload** | `orderId`, `confirmedTotal`, `currency` | What happened in business terms? |
| **Event metadata** | `eventId`, `occurredAt`, `correlationId`, `schemaVersion` | Which occurrence is this, when did it happen, which flow does it belong to, and which contract defines it? |

This separation is a **design convention**, not a rigid rule. `orderId` is both a **business identifier** and commonly used as an **aggregate identifier** for tracing events. `occurredAt` sometimes carries business meaning too—for instance, when a payment was recorded.

What matters is that the event carries enough **semantics** for consumers to process it accurately, rather than just nicely named fields.

### 2.1. Event Type vs. Event Instance

`OrderConfirmed` is an **event type**; each valid order confirmation creates a distinct **event instance**:

```text
Event type: OrderConfirmed
  ├─ eventId = 5b4... ; orderId = A100 ; occurredAt = T1
  ├─ eventId = 1ac... ; orderId = A101 ; occurredAt = T2
  └─ eventId = 7e9... ; orderId = A102 ; occurredAt = T3
```

When a listener is retried, it may receive **the exact same event instance** with the same `eventId` as before. If the publisher emits a new event following a new business transition, that new event needs its own identity. Never confuse `eventId` with `orderId`: a single order can generate multiple events of different types or multiple valid events over time.

## 3. Common Metadata Categories

| Attribute | Meaning | Priority | Notes |
|---|---|---|---|
| `eventId` | Unique identifier of one **event occurrence** | High for retries/tracing | Keep stable when reprocessing the same event |
| `eventType` | Event category, e.g., `OrderConfirmed` | Inferable from Java type | Needs explicit naming when externalized |
| `occurredAt` | Timestamp when the business noticed the fact | High for latency analysis | Not automatically the commit timestamp |
| `aggregateId` / `orderId` | Identifier of the source business entity | High | Does not replace `eventId` |
| `aggregateVersion` | State version of the source aggregate | Depends on ordering needs | Not synonymous with schema version |
| `correlationId` | Identifies an entire chain of related actions | Useful for tracing | Typically preserved across multiple events |
| `causationId` | Event/command that triggered the current event | Depends on workflow | Direct causal link |
| `schemaVersion` | Version of the event structure/contract | Needed for payload evolution | Does not automatically solve compatibility |
| `source` / `producerModule` | Module emitting the event | Useful at system boundaries | Can be inferred via internal contracts |
| `tenantId` | Tenant scope in multi-tenant systems | Architecture-dependent | Requires authorization and data isolation |
| `traceId` / `spanId` | IDs generated by tracing systems | Primarily observability | Never use in place of business keys |

**Not every event needs all of these fields.** Select metadata based on business, recovery, and operational needs. Unnecessary fields bloat the contract and increase data-exposure risk.

## 4. Event ID: Identity of an Occurrence

`eventId` identifies **a specific event**:

```java
public record OrderConfirmed(
        UUID eventId,
        UUID orderId
) {}
```

Each time `Orders` performs a **valid confirmation transition**, it creates a new `eventId`. When a listener reprocesses **the same event**, `eventId` must remain unchanged.

Example:

```text
Orders emits OrderConfirmed(eventId=E-42, orderId=O-9)
  ├─ Billing processes E-42 first time -> timeout
  ├─ Billing retries E-42               -> reprocesses
  └─ Billing receives E-42 again        -> must prevent duplicate invoice
```

If a retry recreates the event using `UUID.randomUUID()`, the listener may see it as a **different event** and bypass ID-based deduplication. Proper retry handling preserves **the original event identity**; if a business request is retried, the publisher must also decide whether that request should produce a **new event** based on **business invariants**.

### 4.1. Event ID and Idempotency Are Not Completely Identical

In the rule "each order has at most one invoice", `orderId` is a very strong **business idempotency key** because it reflects the domain invariant. `eventId` prevents reprocessing the exact same event, yet two events with different IDs could still exist for the same `orderId` due to concurrent requests or publisher bugs.

| Mechanism | What It Prevents | Limitation |
|---|---|---|
| Keying by `eventId` | Reprocessing the exact same event instance | Does not by itself block two distinct events for the same order |
| Unique constraint on `invoice.order_id` | Two invoices for the same order under the example rule | Unsuitable if the domain allows multiple invoices per order |
| Unique `(consumerId, eventId)` in a processed-events table | Tracks which events each consumer already processed | Must share a transaction with the protected DB side effects |
| Idempotency key on external APIs | Reduces duplicate side effects at remote receivers | Depends on the external service's idempotency contract |

If a listener performs non-DB actions such as sending an email or calling a payment gateway, merely saving `eventId` in the application database **does not create an atomic transaction** with the external system. Combine idempotent APIs, business state checks, controlled retries, and monitoring.

## 5. Timestamps: `occurredAt`, `publishedAt`, `processedAt`

Three timestamps are frequently confused:

| Timestamp | Who Sets It? | Meaning |
|---|---|---|
| `occurredAt` | Publisher/domain | When the business occurrence was recorded in application logic |
| `publishedAt` | Dispatch/publication store layer, if recorded | When the event was published or the publication persisted |
| `processedAt` | Listener or processing tracker | When a processing attempt reached its target status |

Inside a transaction, `occurredAt` may be captured **before commit**. If the transaction rolls back, that event must not be treated as a **committed** business fact elsewhere; post-commit listeners prevent reacting to rolled-back transactions.

```mermaid
sequenceDiagram
    participant O as Orders
    participant DB as Database
    participant B as Billing
    O->>O: occurredAt = now()
    O->>DB: Update Order and publish event (transaction A)
    DB-->>O: Commit A
    O-->>B: Post-commit listener receives event
    B->>B: Start processing
    B->>DB: Commit invoice (transaction B)
    B->>B: processedAt = now()
```

By preserving `occurredAt` and measuring processing time, you can calculate **end-to-end latency from event occurrence to reaction completion**. This latency depends on commit time, executor scheduling, retries, and system load.

**Prefer `Instant` in UTC** for exchanged timestamps, avoiding timezone-less `LocalDateTime`. When you need deterministic time in tests, inject a `Clock` instead of calling `Instant.now()` directly across classes. In multi-node deployments, clock skew can affect metrics; synchronize clocks and never infer strict cross-node ordering solely from timestamps.

## 6. Correlation ID and Causation ID: Stitching Business Flows Together

Suppose:

1. A client submits an order confirmation request with `correlationId = C-77`.
2. `Orders` confirms and emits `OrderConfirmed(eventId = E-1)`.
3. `Billing` listens to `E-1` and emits `InvoiceIssued(eventId = E-2)`.
4. `Notifications` listens to `E-2` to send an email.

`correlationId` stays constant across the related flow. `causationId` pinpoints **the immediate predecessor that caused** an event.

```mermaid
flowchart TD
    R["Request C-77"] --> E1["OrderConfirmed\nid: E-1\ncorrelation: C-77"]
    E1 --> E2["InvoiceIssued\nid: E-2\ncorrelation: C-77\ncausation: E-1"]
    E2 --> N["Notifications\nSend invoice notification"]
```

Distinctions:

- **`correlationId`:** ID grouping multiple steps of a single task/flow; not necessarily equal to any event ID.
- **`causationId`:** ID of the command/event that directly triggered the current event. If commands lack IDs, you can use a disciplined command/request ID.
- **`traceId`:** ID from distributed tracing; helpful for diagnostics, yet may not exist or stay constant across restarts, retries, and long-running reprocessing.

There is no single standard requiring `causationId` on every event. Simple workflows may need only `eventId` and `correlationId`; long event chains benefit from `causationId` to reconstruct causal graphs.

### 6.1. Why Not Rely Solely on MDC / `ThreadLocal`?

`@ApplicationModuleListener` typically executes asynchronously. Across thread handoffs, `ThreadLocal` and MDC values do not automatically follow. When replaying publications after a restart, the originating HTTP request no longer exists at all.

If an ID is required for **business correlation, idempotency, or auditing**, consider placing it directly in the **event contract**, or ensure transport/persistent metadata reliably carries and restores it. Tracing context should be configured via appropriate observability tools, without **replacing required business data inside the event**.

## 7. Event Version vs. Aggregate Version

These two versions answer two different questions:

| Field | Question | Example |
|---|---|---|
| `schemaVersion` / `eventVersion` | Which contract version do the payload and semantics of **this event type** follow? | `OrderConfirmed v2` adds `confirmedTotal` |
| `aggregateVersion` | Which numbered change is this for **the source business entity**? | Order `O-9` moved to version `12` |

**Schema version** serves event evolution: adding fields, renaming fields, or evolving contracts. **Aggregate version** can assist ordering, stale-event checks, or gap detection if the domain maintains a meaningful, consistent version.

Example:

```java
public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        long orderVersion,
        Instant occurredAt
) {}
```

Here `orderVersion` is the **business state version** of the order, not the version of the Java record layout. If an order emits multiple events across updates, each event can carry an incrementing source-state version. However:

- JPA's `@Version` has its own semantics and may update only at flush/commit; never assume reading it before flush always gives the final version.
- Having an incrementing version **does not automatically ensure listeners receive or execute in order** under async dispatch, retries, or multiple workers.
- If strict per-aggregate ordering is needed, design explicit guards, serialization, gap handling, and concurrency policies.

### 7.1. Event Contracts Must Stay Compatible with Persisted Data

When Spring Modulith uses a durable publication store, incomplete publications from **an earlier application version** may exist. After deployment, new listener code may need to read events serialized by the previous version.

Therefore, payload changes must evaluate:

1. Is the added field optional or required?
2. Can the active serializer/deserializer read older versions?
3. Did the event's meaning change or only extra info get added?
4. Will pending publications be migrated, kept backward-compatible, or drained before deployment?

Merely adding a `schemaVersion` field **does not create migrations automatically**. Teams must write compatibility rules, test legacy payloads, and coordinate rollout procedures. For purely in-memory events, persisting a schema version may be unnecessary if cross-release compatibility is not needed; Java types and an event catalog may suffice.

## 8. Source Context, Tenant, and Security Data

In multi-tenant applications or sensitive domains, metadata may require `tenantId`, `sourceModule`, `actorId`, or `requestId`. Careful selection is essential:

| Field | When Useful? | Risk If Used Uncontrolled |
|---|---|---|
| `tenantId` | Listeners must partition data by tenant | Cross-tenant access without proper validation and isolation |
| `sourceModule` | Events are externalized or have multiple producers | Can become redundant with the event type internally |
| `actorId` | Audits need to record who initiated the action | Contains personal info; requires retention policies |
| `requestId` | Links events back to originating requests | Request lifecycle may end before listener runs |
| `traceId` | Correlates telemetry with runtime behavior | Should not be treated as a durable business identifier |

**Metadata never grants authorization on its own.** Having `tenantId` in an event does not mean consumers can freely query all data for that tenant. Every module must still enforce authorization, data isolation, and sensitive-data protection.

Never place access tokens, passwords, cookies, card numbers, or unnecessary personal payloads inside metadata. Events may be logged, persisted in the Event Publication Registry, or delivered to many listeners. When contact details are needed, prefer reference IDs plus authorized APIs on the owning module rather than copying sensitive data.

## 9. Designing an Immutable Event Contract with Minimal Metadata

A practical Spring Modulith example can start with `eventId`, `orderId`, `occurredAt`, and `correlationId`:

```java
package com.acme.shop.orders.events;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        UUID correlationId
) {
    public OrderConfirmed {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
        Objects.requireNonNull(correlationId, "correlationId");
    }
}
```

A `record` makes fields immutable by reference and minimizes boilerplate. `UUID` and `Instant` are suitable immutable types. For payloads holding collections or mutable objects, implement defensive copies if genuine immutability is required.

In Spring, `ApplicationEventPublisher` can publish POJOs/`record`s directly without extending `ApplicationEvent`. The metadata fields in the Java example above are **application-designed contract conventions**, not mandatory field names that Spring Modulith automatically inspects for retries.

### 9.1. Where Does the Publisher Create Metadata?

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
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderService(
            OrderRepository orders,
            ApplicationEventPublisher publisher,
            Clock clock
    ) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId, UUID correlationId) {
        Order order = orders.findById(orderId).orElseThrow();
        boolean changed = order.confirmIfAllowed();
        if (!changed) {
            return; // No new fact => do not publish a new event.
        }

        publisher.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                order.getId(),
                Instant.now(clock),
                correlationId
        ));
    }
}
```

This example assumes `confirmIfAllowed()` returns `true` **only when a valid state transition occurs**. Where business rules forbid re-confirmation, the method could instead throw an exception rather than returning `false`. Generate `correlationId` at the task boundary (controller/job/upstream consumer) and pass it into the service; never accept an unvalidated external ID and treat it as proof of authorization.

**Transaction note:** The event is constructed **inside the source transaction**; if the transaction rolls back, order data is not committed. Use commit-bound listeners when reactions must only proceed after source changes succeed.

### 9.2. Listener Using Metadata for Its Intended Purpose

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
        invoices.issueIfAbsent(
                event.orderId(),
                event.eventId(),
                event.correlationId()
        );
    }
}
```

`@ApplicationModuleListener` is Spring Modulith's convenience annotation for transactional listeners running **after commit**, **asynchronously**, and **in a new transaction**. Asynchronous execution must be enabled/configured appropriately, such as with `@EnableAsync` and a bounded executor. `Billing` manages its own data; it never needs to import internal entities or repositories from `Orders`.

Here:

- `orderId` is the business identifier used to issue the invoice and enforce the invariant "at most one invoice per order."
- `eventId` helps detect duplicate event processing and trace individual emissions.
- `correlationId` ties logs and traces between `Orders` and `Billing`.

In the database, checking "no invoice exists yet" before inserting **is not enough under concurrency**. Enforce a unique constraint on the proper business key and handle conflicts cleanly.

## 10. Should Metadata Live Inside the Event or in an Envelope?

There are two common approaches.

### 10.1. Metadata as Fields on Each Specific Event

```java
public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        UUID correlationId
) {}
```

Pros: simple, explicit typing, and `on(OrderConfirmed event)` listeners receive everything directly. Cons: multiple event types may repeat the same metadata fields and creation rules.

### 10.2. Wrapping the Event Payload in an Envelope

```java
public record EventMetadata(
        UUID eventId,
        Instant occurredAt,
        UUID correlationId,
        String eventType,
        int schemaVersion
) {}

public record EventEnvelope<T>(
        EventMetadata metadata,
        T payload
) {}

public record OrderConfirmedPayload(UUID orderId) {}
```

An envelope separates shared metadata from the business payload. It works well when serializing, externalizing, or integrating with systems expecting a uniform message structure.

**However, there is a major trade-off in Spring application events:** If every publisher emits `EventEnvelope<T>`, the runtime event class is always `EventEnvelope`. Because of type erasure, listener routing for `EventEnvelope<OrderConfirmedPayload>` **must not be assumed to behave identically** to listeners directly accepting `OrderConfirmed` across all registration and serialization modes. Verify matching, routing, and module dependencies against your Spring version.

Consequently, for internal Spring Modulith communication, a concrete event `record` containing needed metadata is usually clearer. If you use an envelope, build a dedicated adapter layer so business listeners accept concrete event types, or rely on an explicitly tested routing mechanism.

## 11. In-Event Metadata vs. Infrastructure Metadata

An event-driven system may contain **multiple metadata layers**:

```mermaid
flowchart TB
    A["Event contract\nOrderConfirmed(eventId, orderId, occurredAt, ...)"]
    B["Event Publication Registry\npublication ID, listener, processing state"]
    C["Runtime observability\ntraceId, spanId, duration, logs"]
    D["External messaging (if applicable)\nheaders, topic, offset, partition"]
    A --> B
    A --> C
    A -. "when externalized" .-> D
```

| Layer | Purpose | Examples |
|---|---|---|
| **Event contract** | Describes the occurrence and business/correlation info listeners need | `eventId`, `orderId`, `occurredAt` |
| **Event Publication Registry** | Tracks publications for transactional listeners and completion state | Publication ID, listener target, completion state |
| **Tracing/logging** | Diagnoses execution paths and performance | `traceId`, `spanId`, duration |
| **Broker headers** (if externalized) | Carries routing and message-handling metadata | Message key, content type, correlation header |
| **Event catalog** | Documents **event types** and contracts at the architectural level | Owner, consumers, schema, semantics |

In particular, **the Event Publication Registry ID does not necessarily match the application-defined `eventId`**. Never write code assuming the registry extracts `eventId` from your record to identify publications, retries, or deduplication. Both the registry and the business event can own their own identifiers.

Nor does Spring Modulith automatically forward every metadata field onto a broker when externalizing; mapping to message headers, serializers, and schemas must be configured and tested per messaging technology.

## 12. Metadata and Module Boundaries in Spring Modulith

Metadata can become part of a **public contract** depended on by multiple modules. For instance, `OrderConfirmed` belongs to `Orders`, and `Billing` can consume it without referencing internal `OrderRepository` or `OrderEntity` classes.

```text
com.acme.shop
├── orders
│   ├── events
│   │   ├── package-info.java        # @NamedInterface("events")
│   │   └── OrderConfirmed.java     # Public event contract
│   └── internal
│       ├── OrderService.java
│       └── OrderRepository.java
└── billing
    ├── package-info.java           # allowedDependencies = "orders::events"
    └── internal
        └── OrderConfirmedListener.java
```

Example named interface declaration:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

And dependency restriction from `Billing`:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.acme.shop.billing;
```

Under the default closed-module layout, placing an event inside a subpackage named `events` **does not automatically export it as API**; `@NamedInterface` or an equivalent allowed-API layout makes the contract explicit.

Additional note: if metadata contains a custom Java type such as `OrderContext`, that type must also be a **legitimately accessible contract type** with compatibility rules. Avoid putting JPA entities, lazy proxies, or internal mutable objects inside metadata; doing so binds consumers to `Orders` implementation details.

Verification test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void verifyModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test detects disallowed module dependencies or dependency cycles, yet **does not prove listener reliability or proper metadata handling**; separate business and transaction tests are still needed.

## 13. Role of Metadata in Retries and the Event Publication Registry

A classic scenario:

1. `Orders` commits a confirmed order and `OrderConfirmed(E-42, O-9)`.
2. `Billing` processes it and creates the invoice, then the application crashes before the publication is marked complete.
3. Upon recovery, the incomplete publication is redelivered to `Billing`'s listener.
4. Without deduplication, `Billing` could create a second invoice.

```mermaid
sequenceDiagram
    participant O as Orders
    participant R as Publication Registry
    participant B as Billing
    participant DB as Database
    O->>R: Publish E-42 in source transaction
    O->>DB: Commit Orders
    R-->>B: Deliver E-42 post-commit
    B->>DB: Create invoice for O-9
    DB-->>B: Commit invoice
    Note over B,R: Crash before completing publication
    R-->>B: Resubmit E-42
    B->>DB: Check deduplication key O-9
    DB-->>B: Invoice already exists
    B-->>R: Reprocessing completed
```

Spring Modulith provides the **Event Publication Registry** to track publications to transactional event listeners when an appropriate persistence store is configured. To improve reliability, configure a **persistent event publication store** and a policy for reprocessing incomplete publications.

Metadata supports distinct responsibilities:

| Metadata / Key | Role During Retries |
|---|---|
| `eventId` | Correlates emissions with retry attempts and logs; prevents reprocessing the same event where appropriate |
| `orderId` | Enforces the business invariant "one invoice per order" |
| `correlationId` | Links retries back to the originating request or workflow |
| `occurredAt` | Computes event age and processing latency |
| `schemaVersion` | Enables reading persisted events from older releases if designed for |

**Metadata alone does not guarantee exactly-once delivery.** Duplicate delivery can occur after failures. You still need idempotent listeners, data constraints, retry configuration, and observability. The Event Publication Registry is neither an event store for event sourcing nor a replacement for a message broker in cross-process communication.

### 13.1. Database-Backed Deduplication Example

```java
@Service
public class InvoiceService {

    private final InvoiceRepository invoices;

    public InvoiceService(InvoiceRepository invoices) {
        this.invoices = invoices;
    }

    @Transactional
    public void issueIfAbsent(
            UUID orderId,
            UUID eventId,
            UUID correlationId
    ) {
        if (invoices.existsByOrderId(orderId)) {
            return;
        }

        invoices.save(Invoice.forOrder(
                orderId, eventId, correlationId
        ));
    }
}
```

This illustrates the logic; a production system must add a **unique constraint** on `invoice.order_id` if the business invariant permits at most one invoice per order. Two concurrent listeners can both pass `existsByOrderId`, so checking before inserting **is not sufficient by itself**.

## 14. Observing Events via Metadata

When listeners run asynchronously after commit, metadata lets you answer "Where is the invoice for order O-9?" along a clear correlation chain.

### 14.1. Structured Logging

Example structured log entry with dedicated fields:

```json
{
  "eventType": "OrderConfirmed",
  "eventId": "e42a68f0-ec1e-4b47-ad47-791f68e06ee9",
  "orderId": "b6028fa9-1e4e-4797-9ff2-625ee1e0f39c",
  "correlationId": "fd76b7db-0441-449f-a027-9ddb333c4a7b",
  "listener": "BillingOrderConfirmedListener",
  "processingStatus": "RETRYING",
  "attempt": 2,
  "errorCategory": "DATABASE_TIMEOUT"
}
```

These fields represent an **application-chosen log schema**, not a default format emitted automatically by Spring Modulith. Do not log entire events containing sensitive data, tokens, or unnecessary personal details.

### 14.2. Metrics and Traces

| Signal | Correlation Key | Goal |
|---|---|---|
| Incomplete publication count | Event type, listener | Detect backlogs |
| Oldest incomplete publication age | Time, listener | Alert on processing SLA breaches |
| Event → completion latency | `occurredAt`, completion time | Measure eventual consistency |
| Retry count | Event type, listener, error category | Spot persistent failures |
| Business errors per consumer | Module and event type | Pinpoint broken handlers |
| Cross-module traces | `correlationId`/trace context | Trace emission and consumption flows |

**Avoid using `eventId`, `orderId`, or `correlationId` as metric labels** if your metrics backend charges or struggles with high cardinality; those belong in structured logs and trace attributes. Metrics should stick to low-cardinality labels like `eventType`, `listener`, or `outcome`.

With async execution and retries, plan how trace context and correlation propagate across threads, transactions, and restarts; never assume an MDC value set during an HTTP request will still exist later inside a listener.

## 15. What Should Metadata Tests Cover?

A test checking only that the publisher called `publishEvent` does not prove metadata is accurate or events are reliably handled. Partition tests by guarantee:

| Scenario | Expected Evidence |
|---|---|
| Valid order confirmation | Correct event type, accurate `orderId`, non-null `eventId` |
| Deterministic clock | `occurredAt` matches `Clock.fixed(...)` |
| Single business request | `correlationId` propagates cleanly across publisher/consumer |
| No new state transition | No new event emitted, or handled per clear idempotency contract |
| Source transaction rolls back | `AFTER_COMMIT` listeners trigger no side effects |
| Successful commit | Listener triggers post-commit and writes accurate output |
| Listener retried for same event | `eventId` unchanged; invoice is not duplicated |
| Stuck publications | Detectable and resubmittable per registry configuration |
| Legacy event payload version | New listener/serializer deserializes it or runs defined migration |
| Asynchronous listener | Correlation is searchable and behavior does not rely on implicit ordering |
| Boundary check | Event contract lives in a public package; no imports of another module's internals |

### 15.1. Testing the Publisher with `PublishedEvents`

Spring Modulith provides `@ApplicationModuleTest` and `PublishedEvents` to verify emitted events. Skeleton example:

```java
@ApplicationModuleTest
class OrderEventMetadataTests {

    @Autowired
    OrderService orders;

    @Test
    void publishesEventWithCorrelation(PublishedEvents events) {
        UUID orderId = createConfirmableOrder();
        UUID correlationId = UUID.randomUUID();

        orders.confirm(orderId, correlationId);

        assertThat(
                events.ofType(OrderConfirmed.class)
                        .matching(OrderConfirmed::correlationId, correlationId)
                        .matching(OrderConfirmed::orderId, orderId)
        ).hasSize(1);
    }

    private UUID createConfirmableOrder() {
        // Replace with a fixture from the domain under implementation.
        throw new UnsupportedOperationException("Provide fixture");
    }
}
```

This example is **a skeleton to adapt per project**, needing fixtures, imports, dependencies, and API versions matching your setup. To test timestamps independently of wall-clock time, configure `Clock.fixed(...)` as a Spring bean in tests and compare `occurredAt` against the fixed instant.

### 15.2. Testing Transactions and the Registry

With `@TransactionalEventListener` or `@ApplicationModuleListener`, tests must produce a **real commit**. If a test uses a wrapping transaction that rolls back after execution, `AFTER_COMMIT` listeners may not be called. For async listeners, wait for completion conditions using appropriate utilities such as `Scenario`, rather than a fixed `Thread.sleep(...)`.

Registry tests should use real persistence and recovery mechanisms. Simulate listener failure, inspect incomplete publications, then reprocess the same event and verify no duplicate side effects occur.

## 16. Common Design Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Using `orderId` as `eventId` | Multiple events for one order look identical | Separate event instance ID from aggregate ID |
| Generating a new `eventId` on every retry | Cannot recognize the same event on redelivery | Reuse the original event payload/ID |
| Treating `occurredAt` as commit timestamp | Miscalculates when data became durable | Distinguish event creation from transaction commit |
| Treating `schemaVersion` as business order | Skips or misorders events | Use aggregate sequence/version if ordering is required |
| Relying solely on timestamps for strict ordering | Clock skew and async execution invert order | Design explicit ordering/gap handling |
| Using `traceId` as an idempotency key | Traces are not durable business identifiers | Use event or business idempotency keys |
| Placing JPA entities inside metadata | Boundary leaks, lazy loading, hard serialization | Use immutable IDs/value objects in the public API |
| Putting tokens/PII inside metadata | Sensitive data leaks to logs, registry, consumers | Minimize payloads and enforce data protection |
| Assuming `ApplicationEventPublisher` persists durably | Risk of lost post-commit work on crash | Configure Event Publication Registry + store + recovery |
| Assuming metadata guarantees exactly-once | Duplicate side effects during retries | Use idempotency and unique constraints |
| Putting high-cardinality IDs in metric labels | Inflates cost and load on monitoring systems | Put IDs in logs/traces; keep metric labels low-cardinality |
| Using `EventEnvelope<?>` without testing listener dispatch | Routing mismatches from generics/serialization | Verify matching or use concrete event types |

## 17. Practice Exercise: Designing Metadata for `OrderConfirmed`

**Context:** A Spring Boot application using Spring Modulith has `Orders`, `Billing`, and `Notifications`. `Orders` emits an order-confirmed event, `Billing` generates an invoice post-commit, and `Notifications` sends a confirmation; failed events must be traceable and reprocessable.

**Requirements:**

1. Define a public `OrderConfirmed` record in an API/named interface package of `Orders` with `eventId`, `orderId`, `occurredAt`, and `correlationId`.
2. Use an injectable `Clock` to produce consistent, testable timestamps.
3. When a confirmation request begins, generate or accept a validated `correlationId` and pass it through the required layers.
4. Emit the event only when the order transitions successfully inside `Orders`' transaction.
5. Use `@ApplicationModuleListener` so `Billing` processes post-commit and creates the invoice in a separate transaction; configure a suitable executor.
6. Enforce idempotency on `orderId` with a unique constraint while also recording `eventId` for tracing.
7. Configure the Event Publication Registry with a persistent publication store; verify detection of incomplete publications and policy-driven resubmission.
8. Write tests for publisher, rollback, retries, concurrency, correlation, and deserialization of pending events across version changes.
9. Add structured logs indexed by `eventId`/`correlationId`, metrics by event type and listener, and alerts for stuck publications.

**Acceptance Criteria:**

| Criterion | Verification Method |
|---|---|
| Each event instance has its own `eventId` | Test generating two valid business events |
| Retrying the same event preserves its ID | Test resubmitting the same payload |
| Timestamps are meaningful and testable | Test with `Clock.fixed(...)` |
| Correlation propagates across modules | Test/structured logs on publisher and listener |
| Rollbacks produce no side effects in post-commit listeners | Integration test with real commit/rollback |
| Invoices are not duplicated under redelivery | Idempotency + unique constraint tests |
| Incomplete publications are observable | Persistent registry and recovery tests |
| Metadata contains no unnecessary sensitive data | Review contract, logs, and data policies |

### Self-Check Questions

1. How do `eventId` and `orderId` differ? When is each used as a deduplication key?
2. Why is `occurredAt` not necessarily the transaction commit timestamp?
3. How does `correlationId` differ from `causationId` and `traceId`?
4. Why is `aggregateVersion` not the same as `schemaVersion`?
5. Why should async/retried listeners not rely solely on MDC for correlation?
6. Does the Event Publication Registry automatically use `eventId` as the publication identifier?
7. Why must legacy payload compatibility be tested when durable publications exist?
8. Why is a unique constraint still needed even when the listener calls `existsByOrderId`?
9. When should events be wrapped in an envelope, and what must be tested when using `EventEnvelope<T>` in Spring?
10. Should `eventId` be placed in metric labels or log/trace attributes? Why?

## 18. Key Takeaways

**Event metadata** clarifies **which occurrence an event is, when it happened, which workflow it belongs to, where it came from, and which contract version applies**. The most commonly useful fields are `eventId`, `occurredAt`, business identifiers, and `correlationId`; others such as causation, schema version, aggregate version, tenant, or tracing context depend on system needs.

In **Spring Modulith**, metadata is part of the contract that publishers and listeners must agree upon, especially when cross-module communication happens **post-commit, asynchronously, or with retries**. It supports observability, testing, and idempotency, yet **does not by itself guarantee durable delivery or exactly-once execution**. Reliability must be built concurrently through crisp module boundaries, a persistent Event Publication Registry, proper transactions, data-layer deduplication, and recovery tests.

### References

- [Spring Framework — Standard and Custom Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html#context-functionality-events): `ApplicationEventPublisher` and Spring listeners.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener` and transaction phases.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener` and Event Publication Registry.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): module boundaries and permitted APIs.
