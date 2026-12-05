# Causation Identifier: Tracing Cause in Application Event Chains

## 1. The problem: why was this event created?

Suppose an e-commerce application is divided into `order`, `payment`, and `notification` modules following Spring Modulith architecture. After a user confirms an order, the system might run the following sequence:

1. The `order` module creates the order and publishes `OrderPlaced`.
2. The `payment` module receives `OrderPlaced`, records the payment, and publishes `PaymentRecorded`.
3. The `notification` module receives `PaymentRecorded` and notifies the user.

When an error occurs at step 3, knowing only `paymentId` or the notification timestamp is usually **not enough** to answer: which payment event triggered this notification, which order triggered that payment event, and what initial request did the user submit?

A **causation identifier** (commonly named `causationId`) is an identifier referencing the **direct cause** that gave rise to a message or event. By placing this identifier in each domain event's metadata, we can trace backwards along the causal chain—even when listeners run asynchronously, execute post-commit, or are retried.

This lesson belongs to the **Event Design** chapter of the **SPRING_MODULITH_APPLICATION_EVENTS** learning module. The focus is on designing clear event contracts so communication across Spring Modulith modules reduces coupling while remaining causally traceable, supporting testing, observability, and reliable event-processing recovery.

> `causationId` is an **application-designed metadata convention**. Neither Spring Framework nor Spring Modulith automatically adds a field named `causationId` to every published POJO/record by default. To preserve the causal chain, you must actively create and pass metadata in the event contract or an equivalent envelope.

## 2. Distinguishing four key identifiers

Fields commonly found in event-driven systems carry distinct meanings:

| Field | Meaning | When does it usually change? | Example |
| --- | --- | --- | --- |
| `eventId` | Identifier of **this exact event** | Each time a **new event** is created | `E-200` on `PaymentRecorded` |
| `causationId` | ID of the **message/command/event that directly caused** the current event | When the event is produced by a different cause | `E-100` (ID of `OrderPlaced`) |
| `correlationId` | ID used to group steps of **the same business flow** | Usually constant throughout the workflow | `C-900` for the order-placement flow |
| `traceId` | ID of a distributed observability trace, e.g. per OpenTelemetry/W3C Trace Context | Follows instrumented trace scope, sampling, and propagation | A trace ID of an HTTP request |

Illustrating with an example:

```text
HTTP PlaceOrderCommand (commandId = CMD-9)
       |
       v
OrderPlaced
  eventId       = EVT-101
  causationId   = CMD-9
  correlationId = CMD-9
       |
       v
PaymentRecorded
  eventId       = EVT-202
  causationId   = EVT-101
  correlationId = CMD-9
       |
       v
NotificationQueued
  eventId       = EVT-303
  causationId   = EVT-202
  correlationId = CMD-9
```

In this example, the application chooses the **originating command ID** as the `correlationId` for the entire flow. That is a simple convention, not a mandatory rule. Another project may generate a dedicated `correlationId` for the workflow even when a request ID already exists.

### 2.1. Two distinct observability questions

- **Correlation:** “Which steps belong to the same order placement?” → filter by one `correlationId`.
- **Causation:** “Which event **directly** gave rise to this specific `PaymentRecorded` event?” → read its `causationId` and look up the record with the matching `eventId`.

Using `correlationId` alone tells you multiple records belong to the same workflow, but **cannot distinguish parent–child relationships**. Using `causationId` alone without a distinct ID per event makes it hard to pinpoint nodes in the chain and handle duplicate deliveries.

### 2.2. Causation ID differs from idempotency key

A client-supplied `Idempotency-Key` typically helps an API recognize a resent request. `causationId` identifies the cause of an event. The two purposes can share the same value at the first step **if that is an explicit application convention**, but they are not identical by default.

In particular, **do not use `causationId` alone to deduplicate events**: the same source event can legitimately produce **multiple child events**, all sharing the same `causationId` yet each having its own `eventId`.

## 3. Reading a causal chain through a diagram

```mermaid
flowchart TD
    C["PlaceOrderCommand<br/>id CMD-9"]
    O["OrderPlaced<br/>eventId EVT-101<br/>cause CMD-9<br/>corr CMD-9"]
    P["PaymentRecorded<br/>eventId EVT-202<br/>cause EVT-101<br/>corr CMD-9"]
    A["AnalyticsUpdated<br/>eventId EVT-203<br/>cause EVT-101<br/>corr CMD-9"]
    N["NotificationQueued<br/>eventId EVT-303<br/>cause EVT-202<br/>corr CMD-9"]
    C --> O
    O --> P
    O --> A
    P --> N
```

The diagram shows **fan-out**: a single `OrderPlaced` can simultaneously cause `PaymentRecorded` and `AnalyticsUpdated`. The two child events have:

- **Different** `eventId` values (`EVT-202` and `EVT-203`).
- **The same** `causationId` (`EVT-101`).
- **The same** `correlationId` (`CMD-9`).

That is completely valid: one direct cause can lead to multiple outcomes.

If `PaymentRecorded` is reprocessed due to a listener failure, the original event remains `EVT-202` with cause `EVT-101`. **Retrying the same publication is not a new business event**, so never arbitrarily generate a new `eventId`/`causationId` for the event being redelivered.

### 3.1. Conventions for the first event

The root event also needs a defined cause by convention. There are three common patterns:

| Scenario | Causation convention |
| --- | --- |
| Event published from a command carrying an ID | `causationId = commandId` |
| Scheduled job without a client command | Generate a `jobExecutionId` or `commandId` representing that run |
| Self-triggered event with unknown cause | Allow `causationId = null` and mark it as root, **if the contract schema permits** |

In this lesson's Java examples, we choose to **require a command ID even at the root**. Consequently, every event has a non-null `causationId`, eliminating any need to guess provenance from timestamps or threads.

To avoid ambiguity between command IDs and event IDs, an application can add `causationType` (e.g. `COMMAND`/`EVENT`) or use domain-prefixed IDs. When using plain UUIDs, document clearly that the causation ID may refer to either a command or an event.

## 4. Invariants an event contract should uphold

Sufficient metadata for a Spring Modulith architecture can adhere to the following rules:

1. **Every new business event has a unique `eventId`.** Never reuse an ID for two different events.
2. **`causationId` points to the direct cause**, not automatically to the root. For a child event, it usually equals the parent event's `eventId`.
3. **`correlationId` is inherited** across steps of the same workflow. When a genuinely new workflow starts, a new correlation ID can be created and linked to the prior workflow if needed.
4. **Metadata is immutable** once the event is created/published. An event undergoing retry or replay must retain its original ID and business occurrence timestamp.
5. **Never assume events arrive in order**: the system may receive a child event before query records for the parent event exist. IDs enable late correlation once data appears.
6. **Never equate business IDs with registry/broker IDs**: `eventId` belongs to the application contract; infrastructure-managed message IDs or publication IDs may differ.
7. **Never put sensitive data into IDs or logs**: use opaque UUIDs/tokens free of emails, phone numbers, credentials, or secret payloads.

### 4.1. Timestamps cannot replace causation IDs

Two events with close timestamps are not necessarily causally related. Asynchronous processing, retries, and multiple workers can make log order differ from event creation order. `occurredAt` is useful for observability, yet **does not replace the `eventId → causationId` link**.

Similarly, `traceId` is valuable for observability but may be lost across queues/jobs or trace retention windows; correlation/causation metadata is a business contract with its own lifecycle and should not depend entirely on tracing context.

## 5. Designing shared metadata in Spring Modulith

Consider the `com.example.shop` application with `events` (metadata contract), `order`, `payment`, and `notification` modules:

```text
com.example.shop
├── ShopApplication.java
├── events/
│   └── EventMetadata.java            stable, shared API
├── order/
│   ├── OrderPlaced.java              event owned by order
│   └── OrderManagement.java          publisher
├── payment/
│   ├── PaymentRecorded.java          event owned by payment
│   └── internal/
│       └── PaymentOnOrderPlaced.java  listener creating next event
└── notification/
    └── internal/
        └── PaymentNotificationListener.java
```

`events` is a module providing **a small metadata contract**, preventing `order` and `payment` from having to import each other's internal implementation types merely to pass identifiers. As a system grows, carefully bound the shared module's API so it does not turn into a dumping ground for every business entity.

### 5.1. Immutable `EventMetadata` record

File `src/main/java/com/example/shop/events/EventMetadata.java`:

```java
package com.example.shop.events;

import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record EventMetadata(
        UUID eventId,
        UUID correlationId,
        UUID causationId,
        Instant occurredAt) {

    public EventMetadata {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(correlationId, "correlationId");
        Objects.requireNonNull(causationId, "causationId");
        Objects.requireNonNull(occurredAt, "occurredAt");

        if (eventId.equals(causationId)) {
            throw new IllegalArgumentException(
                    "An event cannot directly cause itself");
        }
    }

    // First event originating from a command with a stable ID.
    public static EventMetadata fromCommand(UUID commandId, Clock clock) {
        Objects.requireNonNull(commandId, "commandId");
        Objects.requireNonNull(clock, "clock");

        return new EventMetadata(
                UUID.randomUUID(),
                commandId,
                commandId,
                clock.instant());
    }

    // New event directly caused by another event.
    public static EventMetadata causedBy(
            EventMetadata parent,
            Clock clock) {

        Objects.requireNonNull(parent, "parent");
        Objects.requireNonNull(clock, "clock");

        return new EventMetadata(
                UUID.randomUUID(),
                parent.correlationId(),
                parent.eventId(),
                clock.instant());
    }
}
```

Benefits of the record and factory methods:

- `eventId` is generated **once when a new event is formed**.
- `fromCommand()` sets `causationId` to the command's ID; the example also chooses the command ID as `correlationId`.
- `causedBy()` automatically inherits `correlationId` while taking the **parent's `eventId`** as the child's `causationId`.
- `occurredAt` represents the event creation time per the injected clock, **not** transaction commit time or broker delivery time.
- Passing `Clock` into the factory makes time deterministic in tests without relying on the wall-clock.

The example uses `UUID.randomUUID()` for brevity. When integrating a broker or identifying events across multiple systems, align on ID generation policies, serialization, uniqueness, and contract versioning.

### 5.2. Business data is not tracing metadata

Events also carry **their own payload** such as `orderId`, `amount`, or `paymentId`. These business IDs locate entities and enforce domain rules; they **do not substitute for `eventId`**:

- A single `orderId` can produce `OrderPlaced`, `OrderCancelled`, `OrderPaid`, etc., with distinct `eventId` values.
- A retry processing `OrderPlaced` retains **the same `eventId`**, even across multiple attempts.
- One event can have multiple consumers; each consumer tracks its own processing status while referencing the same source event.

## 6. End-to-end example: propagating `causationId` across modules

### 6.1. `order` module creates the root event

File `src/main/java/com/example/shop/order/OrderPlaced.java`:

```java
package com.example.shop.order;

import com.example.shop.events.EventMetadata;
import java.util.UUID;

public record OrderPlaced(EventMetadata metadata, UUID orderId) {}
```

File `src/main/java/com/example/shop/order/OrderManagement.java`:

```java
package com.example.shop.order;

import com.example.shop.events.EventMetadata;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderManagement {

    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderManagement(ApplicationEventPublisher publisher, Clock clock) {
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public UUID placeOrder(UUID commandId, UUID orderId) {
        // Real app: validate and persist the order with a repository here.
        var metadata = EventMetadata.fromCommand(commandId, clock);
        publisher.publishEvent(new OrderPlaced(metadata, orderId));
        return orderId;
    }
}
```

Register a shared `Clock` in the application's root package (e.g. `ShopApplication.java`):

```java
package com.example.shop;

import java.time.Clock;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }

    @Bean
    Clock eventClock() {
        return Clock.systemUTC();
    }
}
```

`OrderManagement` publishes the event **inside the order-processing transaction**. The sample intentionally omits persistence details. In a real project, ensure a proper transaction manager and actual order persistence so the event reflects committed business state.

If the command arrives via HTTP, the controller/command-handler layer must determine `commandId` per the API's idempotency contract. Never generate a new `commandId` on each HTTP retry of **the same business command** when the goal is request recognition and deduplication.

### 6.2. `payment` module receives the event and emits a child event

File `src/main/java/com/example/shop/payment/PaymentRecorded.java`:

```java
package com.example.shop.payment;

import com.example.shop.events.EventMetadata;
import java.util.UUID;

public record PaymentRecorded(EventMetadata metadata, UUID orderId) {}
```

File `src/main/java/com/example/shop/payment/internal/PaymentOnOrderPlaced.java`:

```java
package com.example.shop.payment.internal;

import com.example.shop.events.EventMetadata;
import com.example.shop.order.OrderPlaced;
import com.example.shop.payment.PaymentRecorded;
import java.time.Clock;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class PaymentOnOrderPlaced {

    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    PaymentOnOrderPlaced(ApplicationEventPublisher publisher, Clock clock) {
        this.publisher = publisher;
        this.clock = clock;
    }

    @ApplicationModuleListener
    void on(OrderPlaced source) {
        // Demo: assumes payment business logic has been recorded successfully.
        // Real systems require verification, persistence, idempotency, and payment error handling.

        var metadata = EventMetadata.causedBy(source.metadata(), clock);
        publisher.publishEvent(
                new PaymentRecorded(metadata, source.orderId()));
    }
}
```

The key line is `EventMetadata.causedBy(source.metadata(), clock)`:

```text
source.metadata().eventId()       = E1
source.metadata().correlationId() = C1

child.metadata().eventId()       = E2     (new)
child.metadata().causationId()   = E1     (parent event)
child.metadata().correlationId() = C1     (inherited)
```

We create **new metadata for the new event**; never copy `OrderPlaced`'s metadata verbatim onto `PaymentRecorded`, because doing so would assign both events the same `eventId` and corrupt the causal graph.

`@ApplicationModuleListener` is Spring Modulith's way to declare an asynchronous listener invoked after commit in its own transaction (typically equivalent to combining `@Async`, `@TransactionalEventListener`, and `@Transactional(propagation = REQUIRES_NEW)`). Because listeners may run on a different thread, reading causation from the **event payload** is far more reliable than reading a `ThreadLocal` or MDC set on the HTTP thread.

### 6.3. `notification` module traces the received chain

File `src/main/java/com/example/shop/notification/internal/PaymentNotificationListener.java`:

```java
package com.example.shop.notification.internal;

import com.example.shop.payment.PaymentRecorded;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class PaymentNotificationListener {

    private static final Logger log =
            LoggerFactory.getLogger(PaymentNotificationListener.class);

    @ApplicationModuleListener
    void on(PaymentRecorded event) {
        var meta = event.metadata();

        log.info(
                "Payment notification: eventId={} causationId={} "
                        + "correlationId={} orderId={}",
                meta.eventId(),
                meta.causationId(),
                meta.correlationId(),
                event.orderId());

        // Demo: notification sending logic goes here.
        // Real systems need duplicate-send prevention.
    }
}
```

Here the listener sees `PaymentRecorded`'s `eventId` and `causationId` pointing back to `OrderPlaced`. To trace back to the initial command, the system looks up `OrderPlaced` by that `eventId` and reads the parent event's `causationId`.

Prerequisite: records needed for lookup must be retained long enough. **The `causationId` field does not automatically create an event history store.** Without persisting events/audit logs or linking records, logs only allow tracing within the retained data window.

### 6.4. How are dependency boundaries preserved?

```mermaid
flowchart LR
    subgraph Static["Java type dependencies"]
        P["payment"] --> O["order: OrderPlaced"]
        N["notification"] --> PE["payment: PaymentRecorded"]
        O --> M["events: EventMetadata"]
        P --> M
        PE --> M
    end
```

This is the **static dependency graph**: receiving modules import event contracts owned by publishing modules. Meanwhile, **runtime execution flow** is `order → payment → notification`. `order` does not need to import `PaymentOnOrderPlaced`, and `payment` does not need to import `PaymentNotificationListener`.

For `ApplicationModules.verify()`, dependencies must still go through the target module's **published API**; placing events in the root package of `order`/`payment` is a simple way to satisfy default boundaries. If you move event types into a subpackage, declare an appropriate named interface.

## 7. Propagation: carrying `causationId` across processing boundaries

“Propagation” means **forwarding metadata** step by step so every new event knows the event/command that directly created it.

| Handoff | Reliable practice | Common mistake |
| --- | --- | --- |
| Controller → command handler | Pass `commandId` / workflow context as a typed parameter | Reading a request ID from logs and treating it as command ID |
| Command handler → root event | Call `EventMetadata.fromCommand(commandId, clock)` | Failing to generate cause, leaving the event unrooted |
| Event → `@ApplicationModuleListener` | Read metadata from the event passed into the listener | Relying on `ThreadLocal` from the publisher thread |
| Listener → new event | Call `causedBy(parent.metadata(), clock)` | Copying the parent's `eventId` verbatim onto the child |
| Event → external broker/queue | Serialize metadata in payload or headers per contract | Sending only domain payload and dropping metadata across processes |
| Broker → external consumer | Parse/validate metadata and preserve IDs on reprocessing | Generating a new `eventId` every time the broker redelivers |
| Listener → logs/tracing | Attach IDs from the current event to logs/spans | Assuming `traceId` automatically substitutes for `causationId` |

### 7.1. Why not rely completely on MDC or ThreadLocal?

Suppose a controller puts `causationId` into `MDC`. A listener running with `@Async` may execute on a different thread pool where the HTTP thread's MDC is not automatically inherited or old context has been cleared/reused.

Therefore, **the source of truth is metadata inside the event**. MDC is merely a presentation layer for searchable logs. Inside a listener, you can temporarily put IDs from the event into MDC:

```java
try (var correlation = org.slf4j.MDC.putCloseable(
             "correlationId", event.metadata().correlationId().toString());
     var causation = org.slf4j.MDC.putCloseable(
             "causationId", event.metadata().causationId().toString())) {

    // Logs emitted in this block carry tracing context.
    // Still read metadata directly from the event when publishing child events.
}
```

Micrometer Tracing/OpenTelemetry context propagation can carry trace/span context across threads or transports when configured properly. They support observability, yet do not replace the domain contract's `eventId` and `causationId` requirements.

### 7.2. Fan-in and complex workflows

If a step requires **two or more independent causes** (for example, publishing `ShipmentReady` only when both `PaymentRecorded` and `StockReserved` have completed), a single `causationId` field cannot describe the whole causal graph.

Options include:

- Choosing one **direct trigger** as `causationId` and storing other prerequisites in a dedicated field or correlation record.
- Defining `causationIds` as a set of parent IDs if the contract and tracing tools support multi-parent relationships.
- Recording a “process step depends on event IDs” audit table inside a workflow/process manager.

If a project decides to keep a single `causationId` field, document clearly that it represents the **final direct trigger**, not an exhaustive list of all satisfied business preconditions.

## 8. Causation identifier with transactions, registry, and retries

### 8.1. Publishing events inside a transaction and processing post-commit

With `@ApplicationModuleListener`, listeners are invoked by default after the source transaction commits successfully, asynchronously, and typically in their own transaction. This suits many inter-module tasks: sending notifications, updating projections, and performing follow-up work once source data is finalized.

Crucial requirement: a real source transaction must exist and the event must be published inside it. If published outside a transaction, `@TransactionalEventListener` will not fire by default unless configured for non-transactional fallback. Tests must therefore cover both commit and rollback cases.

Timeline:

```mermaid
sequenceDiagram
    participant O as order
    participant DB as Database
    participant R as Registry (if configured)
    participant P as payment listener

    O->>DB: Begin TX, save order
    O->>O: Create OrderPlaced(E1, cause=C1, corr=C1)
    O->>R: Record publication for listener in TX
    O->>DB: Commit TX
    DB-->>P: Transaction committed
    P->>P: Process E1 and emit PaymentRecorded(E2, cause=E1)
    P-->>R: Mark listener complete on success
```

The diagram shows **the case where the Event Publication Registry is configured**; writing the publication corresponds to transactional listeners managed by the registry. Implementation details, status update timing, and completion storage modes depend on the Spring Modulith version and configuration.

### 8.2. Is a publication ID a causation ID?

**No.** Spring Modulith's Event Publication Registry tracks **the delivery of an event to each listener**. A single root event can generate multiple distinct publication records for eligible listeners.

| Object | What can it be used for? | Do not confuse with |
| --- | --- | --- |
| `OrderPlaced.metadata.eventId` | Immutable domain event ID | Publication database row ID |
| `OrderPlaced.metadata.causationId` | Tracing to the command/event that produced `OrderPlaced` | Listener ID |
| `OrderPlaced.metadata.correlationId` | Grouping a related workflow | Mandatory HTTP trace ID |
| Registry publication record | Publish/delivery status to **one specific listener** | Application-owned domain event ID |
| Listener ID | Identifying the event's consumer/handler | Business cause of the event |

The registry stores the serialized event (when an appropriate persistence backend and serializer are configured). Because this example's metadata lives inside the event itself, it is preserved alongside the event payload for reprocessing. **`causationId` is not built-in metadata automatically added by the registry**.

### 8.3. Rules when a listener fails and is retried

If `PaymentOnOrderPlaced` handles `OrderPlaced` with `eventId = E1` and fails:

1. The publication may remain in an incomplete/failed state to be redelivered per the active mechanism.
2. When reprocessing **the same `OrderPlaced(E1)`**, it still carries `eventId = E1`, the original `causationId`, and the original `correlationId`.
3. Do not generate a new `OrderPlaced` just to represent a second attempt; attempt count is operational data of the consumer/publication.
4. If the listener already produced a side effect before crashing prior to marking completion, retries may repeat the side effect. `eventId` enables designing idempotent consumers.

Spring Modulith supports the Event Publication Registry, publication tracking, and ways to recover incomplete publications. **Do not assume retries are always automatic across every version/configuration**. Configure persistence, a resubmission policy, and verify concrete behavior; in multi-instance deployments, account for concurrent processing contention.

### 8.4. A retry is not a new event

```text
OrderPlaced E1 -> payment listener attempt 1: FAILED
               -> payment listener attempt 2: SUCCESS

This is one event E1 processed twice.
Do not create E1' just because attempt 2 occurs.
```

Conversely, a **genuinely new** business occurrence such as a customer return or refund request creates a new event `RefundRequested(E3)`, with `causationId` pointing to the command/event that directly triggered the refund decision.

## 9. Idempotency: keeping causality accurate across duplicate deliveries

Suppose a listener receives `OrderPlaced(E1)`, records payment, and publishes `PaymentRecorded(E2)`, but the application crashes before the registry marks `E1` delivery complete. After restart, `E1` is redelivered. If the listener runs blindly again, it may:

- Charge payment twice.
- Emit `PaymentRecorded(E3)` for the same payment decision.
- Send two emails because a downstream consumer receives both `E2` and `E3`.

This problem is not solved solely by having an accurate `causationId`.

### 9.1. Consumer deduplication key

A common design uses a table:

```sql
CREATE TABLE processed_event (
    listener_name VARCHAR(200) NOT NULL,
    event_id      VARCHAR(36)  NOT NULL,
    processed_at  TIMESTAMP    NOT NULL,
    PRIMARY KEY (listener_name, event_id)
);
```

One event may be validly handled by multiple listeners, so the `(listener_name, event_id)` key separates each consumer's state. Listeners should check/insert the marker **in the same transaction** as business updates when sharing the same database; on supporting databases, the unique constraint prevents two concurrent attempts from both inserting the marker successfully.

Specifically:

- Mark as processed only when the corresponding business side effect is secured. Marking too early before an error can cause retries to skip work wrongly.
- If the listener calls an external system like a payment gateway or email provider, a database transaction **cannot make the external call automatically exactly-once**. Use provider idempotency keys, transaction status/reconciliation, or an appropriate pattern.
- If one event legitimately yields two outcomes in the same listener, do not use `causationId` as a global unique key for child events: multiple siblings sharing one parent is normal.
- When a listener emits downstream events, emit downstream events **once per decided business outcome**. To survive crashes reliably, combine markers, side effects, and outbox mechanisms within properly scoped transactions and replay strategies.

### 9.2. `causationId` in incident investigation

A log record might look like:

```json
{
  "service": "shop-monolith",
  "module": "payment",
  "handler": "PaymentOnOrderPlaced",
  "eventType": "OrderPlaced",
  "eventId": "e63a7187-1e9c-49db-a19c-bd58030e2092",
  "causationId": "e3f95767-47b4-4d2f-a0cc-9e69854a882d",
  "correlationId": "e3f95767-47b4-4d2f-a0cc-9e69854a882d",
  "attempt": 2,
  "result": "RETRY_SUCCEEDED"
}
```

This is an **application-designed illustrative log**: keys `eventId`, `causationId`, `attempt`, and `handler` are not necessarily fields Spring Modulith emits automatically. `attempt` comes from a processing/registry counter or operational context; it **should not** live inside the domain event's immutable metadata.

## 10. Testing causation contracts with JUnit

The best testing verifies **causal invariants** where metadata is constructed, and then verifies that publishers and listeners receive the right metadata at runtime.

### 10.1. Pure Java tests for event metadata

```java
package com.example.shop.events;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class EventMetadataTests {

    private final Clock clock = Clock.fixed(
            Instant.parse("2026-01-01T10:00:00Z"),
            ZoneOffset.UTC);

    @Test
    void childPointsToImmediateParentAndKeepsCorrelation() {
        UUID commandId = UUID.randomUUID();
        EventMetadata root = EventMetadata.fromCommand(commandId, clock);
        EventMetadata child = EventMetadata.causedBy(root, clock);

        assertEquals(commandId, root.causationId());
        assertEquals(commandId, root.correlationId());
        assertEquals(root.eventId(), child.causationId());
        assertEquals(root.correlationId(), child.correlationId());
        assertNotEquals(root.eventId(), child.eventId());
        assertEquals(Instant.parse("2026-01-01T10:00:00Z"),
                child.occurredAt());
    }

    @Test
    void siblingsCanShareSameCauseButHaveDifferentIds() {
        EventMetadata parent =
                EventMetadata.fromCommand(UUID.randomUUID(), clock);

        EventMetadata first = EventMetadata.causedBy(parent, clock);
        EventMetadata second = EventMetadata.causedBy(parent, clock);

        assertEquals(parent.eventId(), first.causationId());
        assertEquals(parent.eventId(), second.causationId());
        assertNotEquals(first.eventId(), second.eventId());
    }
}
```

### 10.2. Testing that the publisher preserves the command ID

Use Mockito to capture published events:

```java
package com.example.shop.order;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.context.ApplicationEventPublisher;

class OrderManagementTests {

    @Test
    void publishesEventCausedByCommand() {
        ApplicationEventPublisher publisher =
                mock(ApplicationEventPublisher.class);
        Clock clock = Clock.fixed(
                Instant.parse("2026-01-01T10:00:00Z"),
                ZoneOffset.UTC);
        OrderManagement order = new OrderManagement(publisher, clock);
        UUID commandId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();

        order.placeOrder(commandId, orderId);

        var captor = ArgumentCaptor.forClass(OrderPlaced.class);
        verify(publisher).publishEvent(captor.capture());

        var event = captor.getValue();
        assertEquals(orderId, event.orderId());
        assertEquals(commandId, event.metadata().causationId());
        assertEquals(commandId, event.metadata().correlationId());
        assertNotNull(event.metadata().eventId());
    }
}
```

This test does not run Spring transactions; it only proves the publisher **packages metadata properly**. In a real application, add integration tests covering `@ApplicationModuleListener` and the Event Publication Registry if configured.

### 10.3. Integration matrix to verify

| Scenario | Expectation for causation and behavior |
| --- | --- |
| Command emits `OrderPlaced(E1)` | `E1.causationId = commandId` |
| Listener handling `E1` emits `PaymentRecorded(E2)` | `E2.causationId = E1.eventId`, correlation inherited |
| Two listeners handle the same `E1` | Two new events get different IDs yet share cause `E1` |
| Transaction creating `E1` rolls back | Post-commit listener does not treat it as committed |
| Listener fails after commit | Eligible publication remains retrievable/reprocessable via registry |
| Retry `E1` | `E1` metadata unchanged; consumer avoids duplicating side effects |
| Event received after HTTP context vanishes | Causation read from event, independent of MDC |
| Parent event expired from retention | System reports “parent not found” rather than fabricating links |
| Legacy event lacks metadata | Clear compatibility/migration policy exists |

Do not conclude “tests guarantee exactly-once” merely because events carry `eventId`/`causationId`. Actual guarantees depend on transactional persistence, consumer idempotency, and external systems' behavior.

## 11. Common mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Setting `causationId = correlationId` on every event | All events point to the root, losing parent–child links | New events take `eventId` of their direct cause |
| Using `orderId` as `eventId` | One order can emit many different events | Generate independent `eventId`; keep `orderId` in payload |
| Copying parent metadata verbatim onto child events | Child gets duplicate ID matching parent | Create new metadata via `causedBy()` factory |
| Generating a new `eventId` on each retry of the same event | Duplicate deliveries become unrecognizable | Keep original event unchanged; separate `attempt` from domain metadata |
| Using `causationId` for system-wide deduplication | Two valid child events share the same cause | Deduplicate by `eventId` plus consumer identifier |
| Assuming Spring Modulith attaches `causationId` automatically | Event publishing API does not do this automatically | Define fields/envelope and pass explicitly |
| Equating registry publication ID with event ID | One event can have multiple publications per listener | Keep domain IDs and infrastructure IDs separate |
| Passing IDs only via MDC | Async listeners may run on other threads | Put IDs inside serialized events or headers |
| Putting tokens/emails inside IDs/logs | Risks data exposure | Use opaque IDs, define retention, and limit logs |
| Treating `traceId` as `causationId` | Trace reflects observability scope, not necessarily parent event | Trace business flows via immutable IDs in the contract |
| Using one cause ID for multi-parent workflows without notes | Cannot reconstruct all causal prerequisites | Support multiple parents or record prerequisites |
| Putting an entire JPA entity in an event to “look up cause” | Leaks module boundaries and adds coupling | Use event metadata plus stable IDs/payloads |

## 12. Practice exercise: building a causal chain for an order flow

**Context:** the `com.example.booking` application contains `reservation`, `billing`, and `email` modules. On receiving `ConfirmReservationCommand`, `reservation` publishes `ReservationConfirmed`; `billing` processes it and publishes `InvoiceCreated`; `email` publishes `ConfirmationEmailQueued` after receiving `InvoiceCreated`.

### Requirements

1. Create `EventMetadata` with `eventId`, `causationId`, `correlationId`, and `occurredAt`.
2. Give `ConfirmReservationCommand` a `commandId`; use it as the root event's cause and correlation.
3. When `billing` receives `ReservationConfirmed`, create a **new** `InvoiceCreated` with causation pointing to `ReservationConfirmed.eventId`.
4. When `email` receives `InvoiceCreated`, create the third event with cause pointing to `InvoiceCreated.eventId`.
5. Add an `analytics` listener receiving `ReservationConfirmed` and publishing `ReservationViewed`; determine its `causationId` and how it differs from `InvoiceCreated.eventId`.
6. Write unit tests verifying all parent–child edges and correlation across the workflow.
7. Simulate the `billing` listener failing once and retrying; identify which IDs must stay unchanged, and propose valid idempotency keys for each listener.

### Expected outcome

```text
Command C1
  └── ReservationConfirmed E1
         ├── InvoiceCreated E2
         │      └── ConfirmationEmailQueued E3
         └── ReservationViewed E4

E1.causationId = C1
E2.causationId = E1
E3.causationId = E2
E4.causationId = E1

E1/E2/E3/E4.correlationId = C1
E1, E2, E3, E4 each have their own eventId
```

When retrying `E1`, the original event keeps `eventId = E1`. For the `billing` consumer, `(billing-listener, E1)` can guard against processing the same message multiple times; however, to protect actual invoice issuance, a business/idempotency key on invoice creation plus appropriate transaction/outbox handling is still required.

## 13. Checklist when designing a causation identifier

- Does the event have a **unique and immutable `eventId`**?
- Does the event have a **`causationId` pointing to the exact direct cause**?
- Is the root event convention from commands/jobs documented clearly, including cases with no parent?
- Do events in the same workflow keep a **stable `correlationId`**?
- During fan-out, do child events get distinct IDs despite sharing the same parent?
- Do asynchronous/post-commit listeners read metadata **from the event** rather than relying solely on ThreadLocal/MDC?
- On retry/replay, is the source event ID preserved while attempts are tracked separately?
- Does each consumer implement idempotency suited to its task and listener?
- Does the Event Publication Registry (if used) have clear persistence backend, recovery policy, retention, and observability?
- Is event/log history sufficient to trace causes with reasonable retention?
- Do tests cover root, child, fan-out, rollback, retry, and missing-parent-record cases?
- Does the event schema have a versioning/migration strategy if multiple systems consume it or legacy events are persisted?

**Key takeaway:** `correlationId` answers “which single business journey?”, whereas `causationId` answers “which step directly created this step?”. While Spring Modulith enables modules to communicate through application events, these two identifiers alongside `eventId` allow accurate tracing without forcing publishers to know their consumers. Reliable delivery still requires dedicated handling for transactions, the registry, retries, idempotency, and observability.

### References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, Event Publication Registry, externalization, and publication handling.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): inter-module dependency boundaries.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener` behavior and transaction phases.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): definition of `traceparent` and trace identifiers in distributed tracing.
- [CloudEvents Specification](https://github.com/cloudevents/spec/blob/v1.0.2/cloudevents/spec.md): an example envelope standard containing `id`, `source`, `type`, and extension metadata when externalizing events. Do not treat `causationId` as a required core CloudEvents attribute.
