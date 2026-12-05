# Correlation Identifier

## 1. Why do events need a correlation identifier?

In a **modular monolith**, one business request can generate multiple application events. For example, when the system records that an order has been paid, the `orders` module publishes `OrderPaid`; the `loyalty` module awards points and publishes `PointsGranted`; the `notifications` module then sends a notification. These steps may run across different transactions and execution threads.

When a customer reports “I paid, yet I haven't received a points notification,” merely knowing that `OrderPaid` and `PointsGranted` exist is not enough. Operators need to answer: **which events, publication records, retry attempts, and log lines belong to the same workflow?**

A **correlation identifier (correlation ID, `correlationId`)** is an identifier kept **constant across operations belonging to the same business flow**. Every event in the chain carries that identifier so related steps can be found, correlated, and traced.

Example:

~~~mermaid
flowchart LR
    R["Payment recording request<br/>correlationId = C-42"] --> O["orders<br/>OrderPaid<br/>eventId = E-1"]
    O --> L["loyalty<br/>PointsGranted<br/>eventId = E-2"]
    L --> N["notifications<br/>Handle notification"]
    O -.-> CID["correlationId = C-42"]
    L -.-> CID
    N -.-> CID
~~~

Values `C-42`, `E-1`, and `E-2` are illustrative symbols; production systems should use a high-uniqueness format such as UUID. **The chain shares one `correlationId`**, whereas **each event has its own `eventId`**.

For the `SPRING_MODULITH_APPLICATION_EVENTS` module, correlation IDs are an event contract design element that reduces direct inter-module coupling while supporting observability of post-commit listeners, inspection of failed publications, and analysis of retries. By itself, a correlation ID **does not provide a retry mechanism or delivery guarantees**; it supplies the context to understand them.

After this lesson, you should be able to:

- Distinguish `correlationId`, `eventId`, `causationId`, business keys, and tracing `traceId`.
- Identify where to initialize and how to propagate a correlation ID across events, including across asynchronous `@ApplicationModuleListener`s.
- Design immutable events carrying sufficient metadata to trace a processing chain post-commit and during recovery.
- Write logs and tests verifying correlation chains without confusing correlation IDs with deduplication keys.

## 2. Distinguishing different types of identifiers

Systems often include several identifiers within a single event, each answering a different question:

| Field | Question answered | Stability scope | Example |
| --- | --- | --- | --- |
| `correlationId` | Which tasks belong to the same workflow? | Constant across the entire chain of related events | UUID of the payment recording flow |
| `eventId` | Which event occurrence is this? | Unique to one logical event; preserved when replaying that event | UUID of `OrderPaid` |
| `causationId` | Which event directly led to this event? | Points to `eventId` of the immediate causing event | `PointsGranted.causationId = OrderPaid.eventId` |
| `orderId` / business key | Which business entity is being processed? | Follows the entity/business rule | Order UUID |
| `traceId` | Which technical spans of a distributed trace relate? | Follows active tracing context | ID managed by the tracing system |
| `publicationId` | Which delivery record targets a specific listener? | Follows the record in the publication registry | Internal ID managed by the registry |

Key distinctions to remember:

1. **`eventId` is not `correlationId`.** Two events produced in the same workflow have different `eventId` values, yet usually share one `correlationId`.
2. **`causationId` is not `correlationId`.** Two sibling events both triggered by `OrderPaid` may share `causationId`, yet each has its own `eventId`; both share `correlationId`.
3. **`orderId` does not replace `correlationId`.** A single order can pass through multiple independent workflows: placement, payment, refund, dispute handling. Those workflows may require distinct correlation IDs.
4. **`traceId` is not automatically a business correlation ID.** A technical trace may end when the HTTP request finishes; a listener retried the next day or a message received in another process may have a new trace.
5. **The Event Publication Registry's ID is not your designed event ID.** The registry tracks delivery records per listener; do not rely on the registry's internal ID structure to represent a business flow.

A correlation ID is typically an **opaque identifier string**: recipients compare, log, and forward it without parsing its contents. UUIDs are a common choice, though an organization-managed string can also work if length, syntax, and trusted origin are standardized.

## 3. Choosing the boundary of a correlation ID

The hardest question is what “**the same workflow**” means in a concrete system. If every tiny operation generates a new correlation ID, chain tracing breaks. If a single ID covers a customer's entire lifetime, result sets become too broad and lose the ability to distinguish individual operations.

Practical conventions:

| Scenario | Typically appropriate rule |
| --- | --- |
| An order placement triggers inventory check and confirmation | All events caused by that placement share the same correlation ID |
| One event triggers multiple reaction events across modules | Each child event gets its own `eventId` and inherits the parent's `correlationId` |
| Listener fails and receives **the same old event** again | Keep the old event's `eventId` and `correlationId` intact |
| User actively initiates a new refund operation on the same order | Usually create a new correlation ID for the refund flow; link to the order via business key |
| Scheduled job scans 1,000 independent orders | May use a `batchId` to link the entire run plus a separate correlation ID per order, per operational needs |
| Partner operation includes a validated request ID | May adopt or map upstream IDs per policy; validate origin and format before trusting |

**Do not automatically treat every event with the same `orderId` as having the same correlation.** A correlation ID describes **one causal/execution flow**, whereas a business key describes **the object that flows act upon**.

When parent and child workflows span multiple days, you can also keep `workflowId` or `parentCorrelationId` for higher-level linking. Do not add such fields until there is a concrete tracing need and clear convention.

## 4. Placing metadata right in the event contract

In Spring Modulith, modules should communicate via public, immutable, semantically meaningful event types. The correlation ID should be **carried inside the payload or durable metadata alongside the event**, rather than living only in variables of the current request.

Example where `orders` publishes an event after confirming payment succeeded:

~~~java
// com/example/shop/orders/OrderPaid.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPaid(
        UUID eventId,
        UUID correlationId,
        UUID causationId,
        UUID orderId,
        UUID customerId,
        Instant occurredAt
) {
    public OrderPaid {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(correlationId, "correlationId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(customerId, "customerId");
        Objects.requireNonNull(occurredAt, "occurredAt");
        // causationId = null when this is the root event of the chain.
    }
}
~~~

Design choices in this example:

- `record` makes the payload resistant to accidental mutation after publication.
- `eventId` uniquely identifies a logical event; **never regenerate this ID when retrying the same event**.
- `correlationId` is mandatory so listeners do not have to guess context from an active request.
- `causationId` may be `null` when there is no immediate preceding event; if the application requires strict non-nullability, model it with another metadata type.
- `occurredAt` represents when the business event occurred, not when a listener runs or is retried.
- `orderId` and `customerId` supply the data consumers need to act; do not pass JPA entities, Spring beans, or internal mutable objects.

A shared contract like `EventMetadata` can also be used when many events need the same structure. However, avoid forcing every module to depend on a “common” library containing business entities and services. A small, stable metadata type with clear ownership rules suffices.

If events are persisted durably, externalized, or exchanged with other systems, **metadata serialization/deserialization must be tested** for the active backend and library versions. Changing the correlation ID's data type can make legacy publication records unreadable without a compatibility strategy.

## 5. Sample flow: orders → loyalty → notifications

Suppose the `orders` module publishes `OrderPaid` after recording a valid payment. `loyalty` awards points for the paid order, publishes `PointsGranted`, and `notifications` sends an email announcing the points. Each module owns its own data and behavior.

~~~mermaid
sequenceDiagram
    participant API as Ingress
    participant O as orders
    participant R as Event Publication Registry
    participant L as loyalty
    participant N as notifications
    API->>O: Record payment (correlationId=C1)
    O->>O: Commit OrderPaid change
    O-->>R: Publication of OrderPaid (C1, E1)
    R-->>L: OrderPaid (C1, E1)
    L->>L: Credit points in separate transaction
    L-->>R: Publication of PointsGranted (C1, E2, cause=E1)
    R-->>N: PointsGranted (C1, E2)
    N->>N: Record/send notification
~~~

The diagram shows **causal relationships**, omitting details of when the registry writes publications within the source transaction. When a durable registry is configured properly, publication records for transactional listeners are written according to Spring Modulith's transaction mechanism and used to detect incomplete runs.

### 5.1. Generating the correlation ID at the workflow entry point

The entry point may be an HTTP controller, a verified webhook, a scheduler, or a listener starting a new workflow. That entry point must establish **the canonical correlation ID for the run**.

Example in a handler receiving **already verified** payment results:

~~~java
// Illustrative method at the boundary receiving valid payment information
public void onVerifiedPayment(UUID orderId) {
    UUID correlationId = UUID.randomUUID();
    orderPaymentService.recordVerifiedPayment(orderId, correlationId);
}
~~~

A real application must verify webhook signatures, inspect the transaction, and deduplicate payment requests before marking an order paid. If the operation is triggered by a prior business step, **pass the existing correlation ID** rather than generating a new one arbitrarily.

For client-supplied HTTP headers such as `X-Correlation-ID`, do not trust the value blindly: limit length, validate format, avoid characters that can corrupt logs, and distinguish external IDs from internal IDs. A safe option is to generate an internal UUID and store the partner's ID under its own name (`externalRequestId`) if reconciliation is needed.

### 5.2. Publisher creates the root event with the passed-in correlation ID

~~~java
// com/example/shop/orders/internal/OrderPaymentService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPaid;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderPaymentService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderPaymentService(OrderRepository orders,
                               ApplicationEventPublisher publisher,
                               Clock clock) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public void recordVerifiedPayment(UUID orderId, UUID correlationId) {
        OrderEntity order = orders.findById(orderId).orElseThrow();
        if (order.isPaid()) {
            return; // Transaction already recorded; do not emit a new event.
        }
        order.markPaid(); // Check rules and update state.

        publisher.publishEvent(new OrderPaid(
                UUID.randomUUID(), // dedicated eventId for OrderPaid
                correlationId,      // Preserved from the boundary
                null,               // Root event has no causationId
                order.getId(),
                order.getCustomerId(),
                Instant.now(clock)));
    }
}
~~~

`OrderRepository`, `OrderEntity`, and the `Clock` bean are assumed components. The snippet focuses on event design: payment verification and atomicity when two callbacks arrive concurrently must be handled by separate business logic/constraints.

**`publishEvent(...)` does not mean the transaction has committed.** Regular synchronous listeners can run immediately; post-commit listeners will only run after the source transaction commits successfully. If the source transaction rolls back, `AFTER_COMMIT` listeners will not be invoked as if payment completed.

### 5.3. Consumer inherits the correlation ID when publishing the next event

`loyalty` publishes an event in its own public API:

~~~java
// com/example/shop/loyalty/PointsGranted.java
package com.example.shop.loyalty;

import java.time.Instant;
import java.util.UUID;

public record PointsGranted(
        UUID eventId,
        UUID correlationId,
        UUID causationId,
        UUID orderId,
        UUID customerId,
        int points,
        Instant occurredAt
) {}
~~~

The `loyalty` listener consumes `orders`' event API:

~~~java
// com/example/shop/loyalty/internal/OrderPaidListener.java
package com.example.shop.loyalty.internal;

import com.example.shop.orders.OrderPaid;
import com.example.shop.loyalty.PointsGranted;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPaidListener {
    private final LoyaltyLedger ledger;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    OrderPaidListener(LoyaltyLedger ledger,
                      ApplicationEventPublisher publisher,
                      Clock clock) {
        this.ledger = ledger;
        this.publisher = publisher;
        this.clock = clock;
    }

    @ApplicationModuleListener
    void on(OrderPaid parent) {
        // Returns true when a new reward entry is actually recorded.
        if (!ledger.creditOnce(parent.orderId(), parent.customerId(), 10)) {
            return;
        }

        publisher.publishEvent(new PointsGranted(
                UUID.randomUUID(),   // Child event gets a new eventId
                parent.correlationId(), // Preserve correlationId
                parent.eventId(),      // Record direct cause
                parent.orderId(),
                parent.customerId(),
                10,
                Instant.now(clock)));
    }
}
~~~

`LoyaltyLedger.creditOnce(...)` is an illustrative contract. Implement it with an appropriate unique constraint on the order/reward role, ensuring **ledger entry and balance update occur in the same transaction**, while handling concurrency if two listeners execute simultaneously.

Spring Modulith's `@ApplicationModuleListener` provides an asynchronous listener pattern executing after commit and in a new transaction (`REQUIRES_NEW`). The application must configure appropriate async/executor support, such as enabling `@EnableAsync` if needed. Within the listener's transaction, crediting points and publishing `PointsGranted` should commit together; if a persistent Event Publication Registry is used, publications for child events must also be recorded consistently.

**Never copy `parent.eventId()` into `PointsGranted.eventId`**: those are two distinct events. The child event must receive a new ID; `parent.eventId()` belongs in `causationId`. `correlationId` remains preserved.

### 5.4. Final listener reads the correlation ID directly from the event

~~~java
// com/example/shop/notifications/internal/PointsNotificationListener.java
package com.example.shop.notifications.internal;

import com.example.shop.loyalty.PointsGranted;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class PointsNotificationListener {
    private static final Logger log =
            LoggerFactory.getLogger(PointsNotificationListener.class);
    private final NotificationService notifications;

    PointsNotificationListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void on(PointsGranted event) {
        String previous = MDC.get("correlationId");
        MDC.put("correlationId", event.correlationId().toString());
        try {
            log.info("Handling PointsGranted eventId={} causationId={} orderId={}",
                    event.eventId(), event.causationId(), event.orderId());
            notifications.sendPointsNoticeOnce(
                    event.orderId(), event.customerId(), event.points());
        } finally {
            if (previous == null) {
                MDC.remove("correlationId");
            } else {
                MDC.put("correlationId", previous);
            }
        }
    }
}
~~~

For the correlation ID to actually appear in logs, logging configuration must output the MDC key `correlationId` (for example in the log pattern or JSON structured logging). `NotificationService` and other beans in the example are illustrative contracts; email delivery side effects require their own idempotency mechanism.

**Why read the ID from the event:** an `@ApplicationModuleListener` may run on a different thread from the original HTTP request. `MDC` is typically thread-local; values on the publisher thread are not guaranteed to appear automatically on the listener thread. Moreover, during a retry or restart, the original thread no longer exists. Restoring from the persisted event is the reliable source of context.

## 6. Event metadata and technical context are not the same thing

An HTTP request may carry:

- `X-Correlation-ID`: an application/partner convention, possibly generated or validated at the boundary.
- `traceparent` per W3C Trace Context: metadata for the tracing system to link technical spans.
- `X-Request-ID`: identifies one specific HTTP request, not necessarily spanning the entire event workflow.

In a system with Micrometer Tracing/OpenTelemetry, `traceId` shows latency and relationships between spans. Meanwhile, the application-chosen `correlationId` can persist **across asynchronous runs and retries** even when a new technical trace is started.

An event in the DB might be recovered many hours later. At that point:

~~~text
Day 1:
  correlationId = C1
  eventId       = E1
  traceId       = T1
  listener fails before completing

Day 2:
  correlationId = C1   # Inherited from the same replayed event
  eventId       = E1   # Still logical event E1
  traceId       = T2   # Technical trace may differ
~~~

Do not assume Spring Modulith automatically synchronizes `correlationId` with the tracing framework. If spans/traces must be linked when processing on another thread, configure the corresponding propagation/instrumentation and verify its behavior. Even with tracing in place, **recording a correlation ID in the event** enables business-level tracing beyond trace retention windows.

When designing logs and metrics:

1. Log `correlationId`, `eventId`, `causationId`, and necessary business keys in **access-controlled logs/audit events**.
2. Record delivery states: received, succeeded, failed, resubmitted; use timestamps and latency for reconciliation.
3. For metrics systems, **do not use UUID correlation IDs as labels/tags on time series**: the huge number of unique values causes cardinality explosions. Use event name, module name, status, and error category as metric tags; keep detailed IDs in logs/traces.
4. Never embed emails, tokens, payment info, or personal data in correlation IDs, and never dump sensitive payloads verbatim into logs.

## 7. Role in retries and the Event Publication Registry

Spring Modulith's **Event Publication Registry** helps track publications to transactional listeners, identify incomplete publications, and support recovery depending on implementation/configuration. It is not a mechanism that automatically generates `correlationId`, `eventId`, or `causationId` for your domain events. Those fields must be designed into the event contract and preserved during serialization, persistence, and recovery.

An example incident:

~~~mermaid
sequenceDiagram
    participant O as orders
    participant R as Publication Registry
    participant L as loyalty
    O->>R: OrderPaid(E1, C1) publication recorded
    R-->>L: Deliver OrderPaid(E1, C1)
    L--xR: Processing fails, publication incomplete
    Note over R,L: After bug fix / triggering recovery
    R-->>L: Redeliver OrderPaid(E1, C1)
    L->>L: Credit points idempotently
    L-->>R: Complete publication
~~~

When redelivering **the same event**, the event ID and correlation ID must remain unchanged. If the listener subsequently emits a new event `PointsGranted`, the new event receives its own `eventId` and `causationId = E1`. This allows querying the entire chain, including segments that previously failed.

Notes:

- **Correlation ID is not an idempotency key.** Multiple valid events in the same workflow share the same correlation ID; deduplicating all events by this ID would drop events.
- When processing an event in one listener, you can use `eventId` as the key indicating the event was processed, or a business key such as `(orderId, rewardType)` when business rules require single execution. These two key types solve different problems.
- **Redelivery can occur even after external side effects succeed** if the process stops before the registry records completion. Listeners therefore need idempotency; the publication registry does not by itself deliver exactly-once guarantees for sending emails or calling external APIs.
- Choose a durable registry implementation (e.g., JDBC/JPA), ensure transaction management, and configure an appropriate resubmission policy. Never assume every failed event retries infinitely just because `@ApplicationModuleListener` is used.
- For dead-letter/reconciliation records, retain the original correlation ID and event ID in error records so operators can see the exact link to the source event.

Do not generate a fresh `correlationId` every time a listener starts processing. Doing so breaks the link across failed attempts, retries, and child events when searching logs.

## 8. Fan-out, fan-in, and new workflows

### 8.1. One event triggers multiple listeners

For example, `OrderPaid(E1, C1)` triggers `loyalty` and `reporting` simultaneously:

~~~text
OrderPaid      eventId=E1, correlationId=C1, causationId=null
├── PointsGranted   eventId=E2, correlationId=C1, causationId=E1
└── RevenueRecorded eventId=E3, correlationId=C1, causationId=E1
~~~

Both child events share the correlation ID because they belong to one flow, and share the causation ID because they were directly triggered by the same parent event. They **do not share an event ID**, as they are two distinct events. Completion order of the two async listeners is not guaranteed, so causality must not be inferred solely from timestamps.

### 8.2. Multiple events contribute to creating a new event

For example, a workflow combines `PaymentCaptured` and `StockReserved` before publishing `OrderReadyToShip`. Here causality has **multiple inputs**: a single `causationId` field cannot describe every cause. You can store a list of `causationIds` or workflow state with the IDs of involved events, depending on tracing needs.

Do not arbitrarily pick the correlation ID of whichever event arrived last if the two events came from independent workflows. Define explicitly **which workflow owns the join**, the business linking key, and how both flows are referenced. That is a domain design decision, not automatic Spring Modulith behavior.

### 8.3. Forwarding to external systems

If application events are externalized via Kafka/RabbitMQ or another HTTP service, `correlationId` must be forwarded in the payload or message headers per the target system's contract. Ensure external consumers can read the ID and pass it into subsequent events, while validating header values coming from untrusted parties.

**`ApplicationEventPublisher`** fundamentally delivers events only within the same Spring application. Adding `correlationId` does not automatically turn an event into an inter-process message or solve durable broker distribution.

## 9. Testing strategy for correlation identifiers

Tests must verify both the **event contract** and listener behavior. They can be divided into tiers:

| Tier | What to assert | How to verify |
| --- | --- | --- |
| Publisher unit test | Root event carries the boundary's exact correlation ID | Capture `publishEvent` argument and inspect `OrderPaid` |
| Listener unit test | Child event inherits correlation, generates new event ID, and sets causation ID properly | Stub ledger success, capture `PointsGranted` |
| Post-commit integration test | Listener runs only when source transaction commits | Test real commit and await async execution with timeout |
| Retry/resubmission | Replayed event preserves IDs and correlates in logs | Induce listener failure, recover publication, inspect metadata |
| Idempotency | Receiving the same event twice does not create two rewards | Unique constraint + concurrency integration test |
| Observability | Logs contain correlation and event IDs even on another thread | Capture structured logs/MDC inside listener |

### 9.1. Example listener unit test

Illustrating testing with JUnit 5, Mockito, and AssertJ. `LoyaltyLedger` returns `true` when points are actually credited:

~~~java
package com.example.shop.loyalty.internal;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.Mockito.*;

import com.example.shop.loyalty.PointsGranted;
import com.example.shop.orders.OrderPaid;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.context.ApplicationEventPublisher;

class OrderPaidListenerTest {

    @Test
    void propagatesCorrelationAndRecordsCausation() {
        LoyaltyLedger ledger = mock(LoyaltyLedger.class);
        ApplicationEventPublisher publisher =
                mock(ApplicationEventPublisher.class);
        Clock clock = Clock.fixed(
                Instant.parse("2026-01-02T03:04:05Z"), ZoneOffset.UTC);
        when(ledger.creditOnce(any(), any(), anyInt()))
                .thenReturn(true);

        UUID correlationId = UUID.randomUUID();
        UUID parentEventId = UUID.randomUUID();
        OrderPaid parent = new OrderPaid(
                parentEventId, correlationId, null,
                UUID.randomUUID(), UUID.randomUUID(),
                Instant.now(clock));

        new OrderPaidListener(ledger, publisher, clock).on(parent);

        ArgumentCaptor<PointsGranted> captor =
                ArgumentCaptor.forClass(PointsGranted.class);
        verify(publisher).publishEvent(captor.capture());
        PointsGranted child = captor.getValue();

        assertThat(child.correlationId()).isEqualTo(correlationId);
        assertThat(child.causationId()).isEqualTo(parentEventId);
        assertThat(child.eventId()).isNotEqualTo(parentEventId);
        assertThat(child.orderId()).isEqualTo(parent.orderId());
    }
}
~~~

The test above calls the listener method directly to verify **metadata propagation**, without starting Spring async or transactions. The event classes and `OrderPaidListener` are illustrative types defined in this lesson. To verify transaction commits, the Event Publication Registry, retries, and thread handoffs, you need integration tests running a Spring context with a real persistence backend or compatible test database.

### 9.2. Commonly overlooked scenarios

1. **Missing correlation ID:** publishers must not emit events missing correlation per the contract; verify validation at the boundary and constructor.
2. **Event replay:** the same logical payload must preserve `eventId` and `correlationId`; track attempt count/processing time only in separate metadata.
3. **New child event:** new ID, preserved correlation, causation pointing to the exact parent event.
4. **Asynchronous listener:** never rely on the HTTP thread's MDC to infer correlation.
5. **Rollback:** post-commit events must not be treated as completed if the originating transaction rolls back.
6. **Multiple listeners:** each consumer handles idempotently, sharing correlation while having its own publication record if supported by the registry.
7. **Deploying new versions:** persisted legacy events must still deserialize correlation/causation under the chosen convention.

## 10. Common mistakes

**Generating an ID inside each listener.** This breaks the causal chain. Initialize at the workflow boundary, then pass it unchanged through events.

**Using `UUID.randomUUID()` as `correlationId` for every new event.** This gives every event a different identifier and destroys correlation value. `UUID.randomUUID()` should be used for the new event's `eventId`; `correlationId` comes from the parent.

**Using `orderId` as the correlation ID for every workflow.** Order placement, payment, and refund workflows on the same order collapse into a single noisy stream that is hard to analyze.

**Using correlation ID for deduplication.** One workflow contains many valid events. Deduplicate using `eventId` or a business key tied to the protected effect.

**Relying solely on `MDC` or `ThreadLocal`.** Async listeners, recovery jobs, and process restarts lose old thread context. Carry the ID in persisted event data.

**Assuming the registry generates business IDs.** The registry tracks publications; it does not define event contracts or causal links for you.

**Putting UUIDs into metric labels.** The huge cardinality of IDs can cause cardinality explosions. Keep IDs in structured logs/traces and use bounded tags for metrics.

**Blindly trusting externally supplied IDs.** Unvalidated IDs can scramble tracing, enable log injection, or collide; validate and separate external sources from internal ones.

## 11. Practice exercise

Design an `orders → loyalty → notifications` flow using Spring Modulith application events. A payment recording has correlation ID `C1` and produces `OrderPaid(E1)`. `loyalty` emits `PointsGranted(E2)`; `notifications` sends an email upon receiving the event.

Requirements:

1. Include `correlationId`, `eventId`, and `causationId` in both public events. Clarify which fields are inherited and which are newly generated.
2. Update the publisher to accept a correlation ID from the boundary and set `causationId = null` for the root event.
3. Update the `loyalty` listener to use `@ApplicationModuleListener`, credit points idempotently, and emit a child event carrying the same correlation ID.
4. Log `correlationId`, `eventId`, and `causationId` when `notifications` receives the event; ensure MDC is restored or cleared upon completion.
5. Induce a listener failure after the order commits, then recover the publication. Verify that the correlation ID and event ID remain unchanged on replay, and points are not credited twice.
6. Try a new refund operation for **the same `orderId`**: decide when to create a new correlation ID, and explain the difference between a workflow ID and a business key.

**Self-check questions:**

- Why does `PointsGranted` need a different `eventId` from `OrderPaid` while sharing the same `correlationId`?
- If the same event is retried on another thread, why can't you rely solely on the initial request's MDC?
- If `OrderPaid` is delivered to two independent listeners, should you use the correlation ID or event ID to distinguish the two child events?
- Which recovery tasks does the Event Publication Registry help with, and what must business listeners still handle themselves?

## 12. Technical summary

A **correlation identifier** is valuable when every module participating in a workflow **actively preserves it in event metadata**. `eventId` identifies each individual event; `causationId` describes the event that caused the next; business keys identify domain entities; and `traceId` reflects technical tracing context. Properly distinguishing these identifiers improves both API design and reliable operational monitoring.

With Spring Modulith, combine immutable events, post-commit `@ApplicationModuleListener`s, a durably configured Event Publication Registry, idempotent listeners, and structured logs to follow a workflow across transactions, failures, and retries. **The correlation ID helps find and understand what happened; reliable delivery and correctness still depend on transactions, the registry, controlled retries, and business rules.**

**Further reading (official documentation):**

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Application Module Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Framework — Application Events and Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [W3C Trace Context — Traceparent](https://www.w3.org/TR/trace-context/)
