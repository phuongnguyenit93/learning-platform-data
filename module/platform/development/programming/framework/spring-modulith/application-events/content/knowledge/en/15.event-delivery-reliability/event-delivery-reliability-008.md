# Acknowledgment Points in Spring Modulith Event Delivery

An order has been saved to the database, an `OrderPlaced` event has been published, and the `notification` listener begins sending an email. If the system stops right then, what counts as **succeeded**? Simply because `publishEvent(...)` returned normally, can you conclude the email was sent? If a broker replied with an ACK, can you conclude the receiving module updated its database? If one listener succeeds while another fails, where is the event considered completed?

These questions lead to the concept of the **acknowledgment point** (or *completion point*): a checkpoint in an event delivery chain where **a component confirms a specific condition has been met**. Picking the wrong acknowledgment point invites two opposite failure modes: **lost work** when acknowledging too early, or **duplicate processing** when acknowledging too late relative to side effects.

This **“Acknowledgment Point”** lesson belongs to the **Event Delivery Reliability** chapter of `SPRING_MODULITH_APPLICATION_EVENTS`. Within Spring Modulith inter-module communication via application events, we will examine publishers, after-commit listeners, the Event Publication Registry, retries, testing, and event delivery observability to reduce coupling while protecting business boundaries.

> **Core principle:** Every ACK is valid only within the **scope of the component issuing the ACK**. “Broker received the message”, “listener finished running”, and “external business work completed” are three distinct assertions.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Explain what an **acknowledgment point** is and distinguish ACKs across publisher, transaction, registry, broker, consumer, and target systems.
2. Identify **transaction boundaries** and the moments when events can be lost or reprocessed.
3. Analyze the impact of ACKing **before**, **during**, or **after** business processing.
4. Understand how the Event Publication Registry records publications and marks completion for eligible listeners.
5. Design consumers that avoid marking completion before critical database updates commit.
6. Understand why **idempotency** is needed when retrying after a successful side effect whose ACK was not recorded.
7. Distinguish message broker ACKs from application event outcomes in Spring Modulith.
8. Propose tests, metrics, and operational runbooks verifying acknowledgment points match business commitments.

## 2. An “Acknowledgment” Must Specify Subject, Object, and Condition

A statement like “event E1 was ACKed” lacks **critical information**. You must know:

- **Who acknowledges?** Database, publisher, executor, event publication registry, broker, listener, or partner API?
- **What is acknowledged?** Persisting an event, accepting a task, receiving a message, committing an update, or completing an action?
- **Acknowledged for whom?** A specific listener, a consumer group, a partner, or the entire workflow?
- **Is the ACK durable?** If the process dies one second after the ACK, is the evidence still recoverable?
- **What happens without an ACK?** Automatic retry, manual monitoring, dead-letter queue, reconciliation, or accepted loss?

Example sequence of steps:

~~~text
T1  OrderingService writes the order
T2  OrderingService calls publishEvent(OrderPlaced)
T3  Database commits the ordering transaction
T4  Notification listener starts processing
T5  Email provider reports request accepted
T6  Listener returns normally
T7  Registry marks publication completed (if configured accordingly)
~~~

At T2, calling publish **does not prove T3 happened**. At T5, a provider returning success **does not necessarily prove the recipient read the email**. At T6, the listener only proves its own logic returned per contract. At T7, the registry only records **that the corresponding publication completed per its mechanics**; it does not substitute for proof of external outcomes.

### Matrix of Acknowledgment Points

| Point | Confirming party | What can be concluded | What **cannot yet** be concluded |
| --- | --- | --- | --- |
| `publishEvent(...)` returns | Spring event dispatch at publisher | Configured dispatch progressed until method return | Transaction committed; async listener finished |
| Database commit succeeds | Transaction manager / database | Data inside transaction committed | Email sent; broker received message |
| Executor accepts task | `TaskExecutor` | Work entered scheduling queue | Task is durably saved; handler completed |
| Event publication saved | Registry / persistence | Publication record exists per storage mechanism | Listener succeeded |
| Registry marks completed | Registry | Listener/publication completed per registry lifecycle | All external side effects occurred once |
| Broker confirms producer write | Broker | Message accepted per producer/broker semantics | Consumer processed and committed data |
| Consumer ACK / commit offset | Consumer / broker | Consumption position confirmed per protocol | Business record is definitely accurate |
| Partner returns HTTP 2xx | External API | Partner responded per API contract | Final downstream business work completed |

**The most common mistake** is substituting a transport-layer acknowledgment point for a **business** acknowledgment point.

## 3. One Event Sent to Multiple Modules Has Multiple Completion Points

Suppose `ordering` emits `OrderPlaced` for `notification`, `analytics`, and `loyalty`:

~~~mermaid
flowchart LR
    O["ordering<br/>OrderPlaced E1"] --> P["Spring event dispatch"]
    P --> N["notification<br/>Send email"]
    P --> A["analytics<br/>Write metric"]
    P --> L["loyalty<br/>Evaluate points"]
    N --> NC["Completion N"]
    A --> AC["Completion A"]
    L --> LC["Completion L"]
~~~

Each consumer owns a separate piece of work. **Completion in `analytics` does not mean `notification` completed.** When using the Event Publication Registry with supported listeners, publication status must be checked **per listener/target**, not just as one aggregate status per event ID.

Identifiers to keep distinct:

| Identifier | Example | Function |
| --- | --- | --- |
| `eventId` | E1 | Single occurrence of a business event |
| `aggregateId` | O100 | Related order/product/account |
| `listenerId` | `notification.on(OrderPlaced)` | Specific receiver |
| `publicationId` | P-n | Trace of one publication managed by the registry |
| `correlationId` | R42 | Links multiple steps in the same flow |

Depending on implementation, the registry maintains its own identifiers and statuses; **never assume `eventId` and `publicationId` are identical**. When one event fans out to multiple listeners, “is it ACKed?” must be answered per relevant target.

## 4. Separating the Publisher’s Emit Point from Commit Point

In Spring, an application event can be published **inside an as-yet-uncommitted transaction**:

~~~java
package com.example.shop.ordering.internal;

import com.example.shop.ordering.events.OrderPlaced;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderingService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    OrderingService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock
    ) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public UUID placeOrder(OrderDraft draft) {
        UUID orderId = orders.insert(draft);

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                orderId,
                clock.instant()
        ));

        return orderId;
    }
}
~~~

In this example, `OrderRepository`, `OrderDraft`, and the `Clock` bean are abstractions to implement in a real project. The method returning `orderId` **does not mean the transaction has committed right at the `return` statement**: Spring’s transaction interceptor still has to complete the commit as the proxy invocation exits.

### Two Different Layers of Truth

1. **Publisher calls publish:** a Java object was handed to the event infrastructure.
2. **Database commits:** order state was durably persisted by the transaction manager.

With a synchronous `@EventListener`, the handler usually runs immediately inside `publishEvent(...)` and sees the still-open transaction. If the handler sends an email and the transaction later rolls back, the email **is not automatically recalled**.

With `@TransactionalEventListener(phase = AFTER_COMMIT)`, the handler triggers only after the source transaction commits successfully, provided the event was published inside a valid transaction. This solves **business timing**, yet does not automatically recover listeners if the process crashes.

## 5. Early ACK vs. Late ACK: Trading Off Loss and Duplication

Suppose message M1 should cause a consumer to insert a database row.

### 5.1. ACK Before Processing — Risks Losing Work

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant D as Consumer DB
    B->>C: Send M1
    C-->>B: ACK M1 (too early)
    Note over B,C: Broker treats M1 as handled per policy
    C--xD: Process crashes before INSERT
    Note over B,D: M1 may not be redelivered
~~~

If the broker accepted the ACK and drops redelivery responsibility, a consumer crash before persisting data causes **lost business outcomes**. This window characterizes designs prioritizing **at-most-once**.

### 5.2. ACK After Processing — Risks Duplicate Processing

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant D as Consumer DB
    B->>C: Send M1
    C->>D: INSERT + COMMIT
    D-->>C: Succeeded
    Note over C,B: Consumer crashes before ACK
    B->>C: Redeliver M1 upon recovery
    C->>D: Risk of 2nd INSERT
~~~

Waiting until after commit to ACK avoids confirming unpersisted work, yet **does not eliminate re-receiving the message**. Without seeing an ACK, the broker can redeliver per protocol and recovery policy. The consumer must handle duplicates safely.

### 5.3. Where to Place ACK Depends on the Guarantee

| Strategy | Typical target ACK point | Trade-off |
| --- | --- | --- |
| At-most-once | ACK/commit offset **before** task per protocol | Can lose outcome if crash happens after ACK |
| At-least-once | Finish task **before** ACK; redeliver if un-ACKed | Can re-execute after crash between side effect and ACK |
| Business effectively-once | Duplicate-safe processing, updates/markers in proper transaction | Delivery may repeat, yet outcomes are deduplicated |
| Exactly-once in a narrow scope | Specialized transaction/protocol integration | Does not automatically span email, external APIs, or multiple systems |

**No single ACK timestamp solves every failure window simultaneously across two systems not sharing a transaction.**

## 6. The Confirmation Chain in Spring Modulith

In an application with the Event Publication Registry properly configured for its version/dependencies/persistence, the lifecycle typically distinguishes:

~~~mermaid
flowchart TD
    A["Publisher emits event in transaction"] --> B["Register publication for supported listeners"]
    B --> C{"Source transaction"}
    C -->|Rollback| X["No committed business event"]
    C -->|Commit| D["Publication eligible after commit"]
    D --> E["Listener performs work"]
    E --> F{"Listener succeeded?"}
    F -->|Yes| G["Mark publication completed"]
    F -->|No| H["Publication incomplete"]
    H --> I["Recovery / resubmission per configuration"]
    I --> E
~~~

This is a **conceptual model** of the flow with a registry and matching listeners, not runnable API code or the default setup of every Spring Modulith version. Which transaction stores publications, when completion is marked, how resubmission works, and available statuses depend on your implementation and configuration.

### 6.1. Persisting a Publication Does Not Equal Completion

**Publication recorded** means infrastructure holds a trace of pending work. **Publication completed** means infrastructure considers the corresponding listener finished. Distinguish these two states in dashboards and operations.

If the source transaction rolls back, a publication recorded inside that transaction should not be treated as a durable “order placed successfully” event. If you need **durable records of failed attempts**, design separate data flows and transactions.

### 6.2. Listener Return Is a Critical Acknowledgment Point

In a model where the registry tracks listener invocations, infrastructure typically marks completion when the listener finishes **successfully** per contract. Therefore:

- If the listener **throws an exception**, infrastructure can keep the publication incomplete for inspection/retry per configuration.
- If the listener **catches the error and returns normally**, infrastructure can treat it as successful even though business work remains undone.
- If the listener only **submits another task to a queue** and returns, completion can be marked **before the real work ends**.

Especially dangerous is:

~~~java
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        emailSender.sendConfirmation(event.orderId());
    } catch (RuntimeException failure) {
        log.warn("Email failed but ignored", failure);
    }
    // Handler returns normally even though side effect failed.
}
~~~

This pattern **must be avoided when retries/recovery are required**. Swallowing errors strips infrastructure of a clear signal separating failed publications from completed ones. If failures may genuinely be skipped, model a distinct *best-effort* policy rather than blurring “succeeded” and “ignored error”.

## 7. Event Contracts and Module Boundaries

Example `ordering` exposing a public contract:

~~~java
// com/example/shop/ordering/events/OrderPlaced.java
package com.example.shop.ordering.events;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {
    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
~~~

If `ordering.events` is a module subpackage, expose it via a named interface:

~~~java
// com/example/shop/ordering/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.ordering.events;
~~~

And restrict the consuming module:

~~~java
// com/example/shop/analytics/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "ordering::events"
)
package com.example.shop.analytics;
~~~

`analytics` depends on the **contract**, not `ordering.internal.OrderRepository` or `OrderEntity`. This protects architectural boundaries whether delivery is best-effort or recovery-backed. **ACK points** are a runtime concern; **named interfaces** are a dependency-organization concern. Never treat one as replacing the other.

### Why Is `eventId` Needed?

`orderId` identifies the aggregate; a single order can emit many different events. `eventId` identifies **a specific occurrence of an event**. When a publication is reprocessed, the consumer can use the same `eventId` as a deduplication key. Minting a new event ID on each retry for the same publication makes deduplication harder.

## 8. Listener Completing Internal Data Writes

An `analytics` consumer needs to increment accepted-order metrics. The consumer’s database should ensure the **processed-event marker** and **metric update** share the same transaction.

~~~java
package com.example.shop.analytics.internal;

import com.example.shop.ordering.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderAnalyticsListener {

    private final OrderStatistics statistics;

    OrderAnalyticsListener(OrderStatistics statistics) {
        this.statistics = statistics;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        statistics.applyPlacedOnce(event.eventId(), event.orderId());
    }
}
~~~

~~~java
package com.example.shop.analytics.internal;

import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderStatistics {

    private final ProcessedEventRepository processedEvents;
    private final OrderMetricsRepository metrics;

    OrderStatistics(
            ProcessedEventRepository processedEvents,
            OrderMetricsRepository metrics
    ) {
        this.processedEvents = processedEvents;
        this.metrics = metrics;
    }

    @Transactional
    public void applyPlacedOnce(UUID eventId, UUID orderId) {
        boolean firstProcessing =
                processedEvents.insertIfAbsent("analytics.order-placed", eventId);

        if (!firstProcessing) {
            return;
        }

        metrics.recordAcceptedOrder(orderId);
    }
}
~~~

`ProcessedEventRepository`, `OrderMetricsRepository`, and their methods are **example application abstractions**, not Spring Modulith APIs. Implement them with transactional storage. `@ApplicationModuleListener` already provides after-commit, async, new-transaction semantics; a service method with default `@Transactional` joins the listener’s transaction when properly configured, or starts its own when called via proxy.

### Conditions for the Logic Above to Be Truly Idempotent

- A unique constraint exists on `(consumer_name, event_id)` in the database.
- Marking processed and updating metrics execute in **the exact same real transaction**.
- When two workers process the same event concurrently, `insertIfAbsent` must be atomic. One feasible approach on PostgreSQL is `INSERT ... ON CONFLICT DO NOTHING` and checking inserted row count.
- If the metric update fails, the transaction rolls back **the processed marker too**, giving subsequent attempts a chance to retry.
- Non-duplicate errors must never be swallowed and treated as completed.

An illustrative table layout:

~~~sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(120) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

This DDL uses `UUID` for supporting databases; adjust for other engines. It mitigates **duplicate processing**, not guaranteeing publications are always delivered. Registry persistence and consumer persistence solve two separate halves.

## 9. Acknowledgment Point of `@ApplicationModuleListener`

`@ApplicationModuleListener` is Spring Modulith’s composed annotation for after-commit, asynchronous, new-transaction inter-module reactions. It fits well when `ordering` should not know how `analytics` is implemented.

~~~java
@ApplicationModuleListener
void on(OrderPlaced event) {
    statistics.applyPlacedOnce(event.eventId(), event.orderId());
}
~~~

Here, the intended understanding is:

1. **The source transaction committed** before the listener runs under after-commit semantics.
2. The listener executes inside the consumer’s transaction boundary.
3. When listener logic **completes successfully**, publication tracking (if configured) has a basis to mark completion.
4. If the listener throws an error, the publication can remain incomplete depending on registry and recovery mechanics.

**Version/configuration note:** persistence details, transaction boundaries, and resubmission of incomplete publications depend on your Spring Modulith version and dependencies. Never assume the annotation alone enables durable registries or recovery jobs.

### Sequence Diagram for One Publication

~~~mermaid
sequenceDiagram
    participant O as ordering
    participant DB as Publisher DB
    participant R as Publication Registry
    participant A as analytics listener
    participant AD as Analytics DB
    O->>DB: Write Order in transaction
    O->>R: Record publication (if configured)
    O->>DB: Commit
    DB-->>O: Commit succeeded
    R-->>A: Trigger after-commit processing
    A->>AD: Write marker + metric in transaction
    AD-->>A: Commit succeeded
    A-->>R: Listener finishes
    R->>R: Mark publication completed
~~~

This diagram shows **conceptual milestones**, not asserting identical internal I/O ordering or transaction sharing across all configurations. Crucially, **the business marker and registry completion are not inherently one single atomic commit** in all models.

## 10. The Failure Window Between Side Effect and ACK

This is the central reliability scenario:

~~~text
T1 Listener receives OrderPlaced(E1).
T2 Listener writes a notification record and consumer transaction commits.
T3 Process stops before publication is marked completed.
T4 Recovery finds E1 still incomplete.
T5 Listener may receive E1 again.
~~~

Without deduplication, the consumer might create two notification records. When E1’s marker and business effect share the same transaction, reprocessing at T5 recognizes E1 was already applied and exits safely.

**Distinction to keep in mind:** on reprocessing, the listener should **return normally** if the event was already applied and state is valid. That lets the registry mark completion rather than endlessly retrying an event whose business goal already succeeded.

### Matrix of Failure Windows

| When process stops | Business data | Publication / ACK | Handling direction |
| --- | --- | --- | --- |
| Before publisher commits | Order may roll back | In-transaction publication does not durably exist | Do not treat “order placed” event as valid |
| After publisher commits, before listener runs | Order saved | May remain pending if registry is durable | Recover if configured |
| Inside consumer transaction before commit | No durable consumer outcome yet | Incomplete | Retries can reprocess |
| After consumer commit, before registry completion | Consumer outcome exists | May stay incomplete | Deduplicate by event ID |
| After registry completion | Consumer deemed handled per listener contract | Completed | Normally no need to retry that publication |
| After sending email, before saving send proof | Email may have been sent | Completion missing | Retry may double-send; requires API idempotency or verification workflow |

No single `COMPLETED` status row explains **everything that happened outside the system**. You must know what the listener defines as “success”.

## 11. External Side Effects Make ACKs Harder

For a local SQL update, the dedup marker and business data share a single transaction. For **emails, webhooks, or payment APIs**, a local database typically cannot participate atomically with external systems.

Example:

~~~text
1. Listener sends email request to provider.
2. Provider processes email and returns 200 OK.
3. Listener crashes before marking publication completed.
4. Recovery reruns listener.
5. Provider may receive a second send request.
~~~

An HTTP ACK from a provider may merely mean **the request was accepted**, not proving the email reached the recipient’s inbox. If requirements need “sent” or “delivered” proof, define extra states/protocols (result webhooks, status polling, reconciliation).

### Risk-Mitigation Strategies

1. **Idempotency key:** if supported by the provider, pass a stable key derived from `eventId` or a business operation ID. Check the provider’s contract for key retention duration and uniqueness scope.
2. **Local work record:** move from direct calls to stateful `PENDING → SENDING → SENT/FAILED` rows with a unique key; a separate worker dispatches and reconciles with the external system.
3. **Outbox/inbox:** persist outbound intents or inbound states in the database for recovery.
4. **Reconciliation:** when outcomes are ambiguous due to timeouts, query state from the target system rather than blindly resending unconditionally.
5. **Accept limits:** if an external system supports neither idempotency nor status queries, never promise “never sends twice” based solely on local transactions/registries.

## 12. When Is a Broker ACK Sent?

In-JVM Spring application events do not natively carry broker-style ACKs like Kafka or RabbitMQ. **Broker ACKs** appear only when integrating messaging infrastructure or externalization.

~~~mermaid
flowchart LR
    I["Internal event<br/>OrderPlaced"] --> X["Integration adapter"]
    X --> B[("Broker")]
    B --> C["External consumer"]
    X -.->|"Producer confirmation"| B
    C -.->|"Consumer ACK / offset"| B
~~~

Separate the two directions:

- **Producer confirmation:** broker confirms accepting a record per producer/broker mechanics.
- **Consumer acknowledgment:** consumer reports which message position/unit can be considered received/processed per protocol.

They **do not happen at the same time** nor mean the same thing. Even after a producer gets a durable confirmation, the consumer may not have started processing yet.

### 12.1. With RabbitMQ: Delivery Tag ACKs

With manual acknowledgements, a consumer typically:

1. Receives a message with a `deliveryTag` on a channel.
2. Validates the payload and runs the business transaction.
3. Once work completes per policy, calls ACK for the delivery tag.
4. On failure, chooses NACK/requeue/dead-letter according to error type and policy.

Pseudocode:

~~~text
receive M1 (deliveryTag = D1)
try:
    validate(M1)
    commitBusinessChangeOnce(M1.eventId)
    basicAck(D1)                 # After DB processing succeeds
catch TransientFailure:
    basicNack(D1, policy)        # Apply appropriate retry/backoff/requeue
catch InvalidMessage:
    rejectOrDeadLetter(D1)      # Do not retry infinitely
~~~

This is **pseudocode**, not runnable Java method signatures. `basicAck` reflects delivery state on the broker channel, not an audit proof that a customer received an email. Losing the channel before ACK can trigger redelivery per broker rules.

### 12.2. With Kafka: Offset Commit Point

In Kafka, consumer groups use offsets to track read progress. For a record at offset `N`, committing the next offset generally indicates the group moved past `N` to `N + 1` in that partition.

~~~text
Poll record M1 at offset N
Validate M1
Apply business change and commit DB
Commit offset N + 1
~~~

Committing the offset **before** business changes risks skipping messages on crash: leaning toward at-most-once. Committing **after** business changes risks re-reading on crash between the two steps: leaning toward at-least-once with duplicates.

These examples illustrate **operation ordering models**. Auto-commit, rebalances, batching, retries, transactions, Spring Kafka containers, and broker versions change exact details. Notably, enabling `enable.auto.commit=true` is not automatic proof of end-to-end at-most-once or at-least-once guarantees.

## 13. Acknowledgment Across a Database-to-Broker Bridge

A familiar scenario is `ordering` committing an order in its database and wanting to send an integration message to a shipping service.

### 13.1. Dual-Write Without a Shared Transaction

~~~text
DB commits Order successfully
    |
    +-- Process crashes before producer sends message
          |
          +-- Order saved, yet shipping service never knows
~~~

Or in reverse:

~~~text
Broker accepts message successfully
    |
    +-- Ordering DB transaction rolls back
          |
          +-- Partner processes an order that does not validly exist
~~~

No placement of `publishEvent` or broker ACK alone can give **two independent systems** a shared atomic commit.

### 13.2. Transactional Outbox

A common solution is writing **order state and outbox message inside the same database transaction**, then having a relay publish the outbox to the broker:

~~~mermaid
sequenceDiagram
    participant O as ordering
    participant DB as Database + Outbox
    participant R as Outbox relay
    participant B as Broker
    participant C as External consumer
    O->>DB: Save Order + Outbox message in same transaction
    DB-->>O: Commit
    R->>DB: Read unsent outbox rows
    R->>B: Publish M1
    B-->>R: Producer confirmation
    R->>DB: Update relay status
    B->>C: Deliver M1
    C->>C: Idempotent processing
~~~

This is an **illustrative** architecture. If the relay crashes after the broker accepts M1 but before marking the outbox sent, the relay may resend M1. Therefore, consumers still need idempotency.

Spring Modulith’s Event Publication Registry can address publication tracking appropriately for supported listeners/infrastructure, yet **do not automatically equate the registry with an arbitrary outbox or a message broker ACK**. When externalizing, verify exact mechanisms, storage, transactions, and retries in use.

## 14. ACKs and Retries Define Delivery Semantics

| ACK condition | When failure occurs | Expected delivery semantics |
| --- | --- | --- |
| ACK before processing; broker does not redeliver | Work may be lost | At-most-once at consumer boundary |
| ACK after processing; un-ACKed redelivered | May deliver multiple times | At-least-once if work is durably persisted and recovered |
| Handler succeeds, registry completion unrecorded | May run again | Requires idempotent consumer |
| No durable publication, in-memory async only | Crash can lose tasks | Best-effort, no durable delivery claim |
| Consumer receives multiple times, updates DB once | Duplicates delivered, business effect stays 1x | Effectively-once within protected data scope |

**Exactly-once** does not emerge automatically by moving an ACK to the end of a listener method. A system can achieve strong guarantees within a specific transaction/broker boundary without automatically extending “exactly once” to external side effects like emails.

### When Should You Retry?

- Timeouts, dropped connections, overload: bounded retries with backoff/jitter and concurrency limits.
- Invalid schema, missing permissions, permanent business violations: do not retry infinitely.
- Ambiguous partner responses: query status where possible before retrying.
- Already-processed events: idempotent no-op and clean ACK per policy.

Never send a permanently failing event into an unbounded retry loop; it clogs queues, increases load, and starves valid events behind it.

## 15. Dead-Lettering Is Another Operational Acknowledgment Point

In brokered systems, consumers can route malformed or unprocessable messages to a dead-letter queue (DLQ), quarantine, or investigation workflow.

This is a **state decision**: the system stops retrying endlessly on the main path, yet **it does not mean the message’s business work completed**.

| State | Can we say “done”? |
| --- | --- |
| Message ACKed after success | Completed per consumer processing contract |
| Message moved to DLQ | Classified/routed to error path, **business effect likely unachieved** |
| Message dropped due to bad schema | Stopped attempting, yet audit/alerts may still be needed |
| Message replayed from DLQ | A fresh execution; must preserve idempotency and event identity |

DLQs may hold sensitive data; enforce access controls, retention, redaction, and auditing. Replays should have identity, authorization, and trails to avoid duplicating effects after manual remediation.

## 16. False Acknowledgments from Swallowing Errors or Early Return

Three common failure patterns:

### 16.1. Catching Exceptions and Returning Normally

~~~java
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        externalService.call(event.orderId());
    } catch (Exception failure) {
        // Swallowing errors and faking success: very dangerous.
    }
}
~~~

If the registry relies on normal handler completion, this is a **false ACK**: the handler failed yet returned as if it succeeded. If work may be skipped, model the skip policy explicitly; if retries are needed, do not hide errors.

### 16.2. Fire-and-Forget Subtasks

~~~java
@ApplicationModuleListener
void on(OrderPlaced event) {
    executor.execute(() -> externalService.call(event.orderId()));
    // Handler exits before externalService.call(...) finishes.
}
~~~

Inspect this pattern closely: the listener may be marked completed right after submission, while actual work sits in an in-memory executor vulnerable to crashes. When durable tracking is required, persist a work item/outbox for a separate worker or wait for the real result per contract.

### 16.3. Spreading Side Effects and ACKs Across Transactions

~~~text
Consumer DB: COMMIT notification record
Email API:    SEND accepted
Registry:     mark COMPLETED
~~~

These three lines are not inherently inside one atomic transaction. Design must clearly identify **the boundary the listener commits to**, while downstream steps have their own owners, durable state, and recovery.

## 17. Testing Acknowledgment Points

Tests must prove **which facts are recorded at each milestone** and how the system behaves if stopped right between two milestones.

### 17.1. Testing That the Publisher Emitted the Event

Spring Modulith provides `PublishedEvents` to verify emitted events in module tests:

```java
package com.example.shop.ordering;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.ordering.events.OrderPlaced;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderPublisherTest {

    @Autowired OrderFacade orders;

    @Test
    void publishesOrderPlaced(PublishedEvents events) {
        UUID orderId = orders.placeOrder(validOrderRequest());

        assertThat(events.ofType(OrderPlaced.class))
                .extracting(OrderPlaced::orderId)
                .contains(orderId);
    }

    private PlaceOrderRequest validOrderRequest() {
        // Build fixture matching your project's business and repository rules.
        throw new UnsupportedOperationException("Provide project fixture");
    }
}
```

`OrderFacade`, `PlaceOrderRequest`, and `validOrderRequest()` are illustrative components to implement in a specific app. This test verifies **publishing**; it does not prove the transaction committed, the registry completed, or external brokers/consumers ACKed.

### 17.2. Testing Transaction Commit and Rollback

For `AFTER_COMMIT` listeners, verify:

1. Real transaction commits → listener fires in the right phase.
2. Transaction rolls back after publish → after-commit listener produces **no** side effects.
3. With no source transaction, transactional listeners do **not** run by default unless an explicit fallback is designed.

To avoid false conclusions, note that `@Transactional` tests typically roll back at method end. To observe after-commit callbacks, commit explicitly via a Spring service or `TransactionTemplate`, and await with timeouts for async listeners.

### 17.3. Testing Failures Before and After Business Updates

| Fault injection point | Expected state with registry/recovery | Guarantee required at consumer |
| --- | --- | --- |
| Before consumer writes DB | Publication remains incomplete for retry | No side effect yet |
| Inside consumer transaction | Error rolls back transaction | Marker and updates roll back together |
| After consumer commit, before registry completion | Incomplete publication may remain | Retry does not double updates |
| After broker accept, before relay marks sent | Relay may resend | External consumer uses event ID / idempotency |
| Schema-invalid message | No infinite retries | Quarantine/DLQ, audit, and proper access control |
| Executor queue full | Task is not assumed accepted | Appropriate backpressure/recovery/alerts |

Tests for real crash windows require an integration environment capable of stopping processes, preserving storage, and restarting; pure unit tests **cannot prove crash durability**.

### 17.4. Testing Module Architecture

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTest {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This verifies packages/named interfaces and module dependencies, **not** listener ACKs or completion. Pair architectural tests with behavioral and infrastructure tests.

## 18. Observability: Measuring Each Acknowledgment Point Instead of One “Delivered” Flag

With multiple targets and steps, `delivered=true` is too vague. Define metrics, logs, and traces per stage.

| Milestone | Suggested metric or telemetry |
| --- | --- |
| Publisher creates event | Count by event type, `eventId`, safe aggregate ID |
| Source transaction commits | Succeeded/failed transaction counts for use case |
| Registry records publication | Pending publications per listener |
| Listener starts | Start timestamp, consumer identity, attempt count |
| Consumer DB commits | Newly applied vs. deduplicated event counts |
| Publication completed | Completion count and latency to completion |
| Broker publish confirmed | Producer confirmation success/failure counts |
| Broker consumer ACK | ACK/NACK/requeue/DLQ counts per topic/queue |
| External workflow completed | Business effect status and reconciliation outcomes |

### 18.1. Latencies to Distinguish

- `occurredAt → publishedAt`: from business fact to publish.
- `publishedAt → listenerStartedAt`: dispatch/queueing delay.
- `listenerStartedAt → listenerFinishedAt`: processing duration.
- `transactionCommittedAt → publicationCompletedAt`: post-commit completion latency.
- `brokerConfirmedAt → externalConsumerCompletedAt`: integration latency.

These metrics form an observational model; Spring Modulith does not provide all fields or metrics out of the box. Instrument appropriately and avoid logging sensitive payloads.

### 18.2. Metrics to Catch Wrong ACKs

- `publicationCompleted` rises while `businessEffectSucceeded` does not rise correspondingly.
- Pending publications spike or max pending age crosses thresholds.
- Retries for a listener surge.
- Deduplicated events rise after a recovery wave.
- Broker producer confirmations succeed while consumer lag or DLQ counts grow.

Never compare total publishes against the **sum of all consumer ACKs** under fan-out: one event can legitimately create multiple publications. Compare by event type and **consumer identity**.

## 19. Acknowledgment Point Design Checklist

Before shipping a new listener, answer:

1. **What counts as success?** Handler return, DB commit, external API acceptance, or final business completion?
2. **Who records and stores that state?** Event Publication Registry, consumer database, broker, or another system?
3. **If a crash occurs right before ACK, who reprocesses?** Are durable storage/recovery and operational ownership in place?
4. **If a crash occurs right after the side effect but before ACK, is retry safe?** Are idempotency keys/unique constraints/reconciliation present?
5. **For unrecoverable errors, is classification clear?** Retry, DLQ, incident, or manual review?
6. **Are there multiple consumers?** Does each listener track independent state?
7. **Do all side effects share one transaction?** If not, where are the stateful intermediate steps?
8. **Is the event emitted inside a valid transaction?** Do `AFTER_COMMIT`/`AFTER_ROLLBACK` fire under the right conditions?
9. **Are crash windows and observability tested?** Not just happy paths.
10. **Which reliability model applies?** At-most-once, at-least-once, effectively-once, or a durable stateful workflow?

Do not slap retries onto every event and consider the design complete. **Retries are safe only when re-execution preserves invariants and avoids unintended side effects.**

## 20. Hands-On Exercise: Finding Bad ACKs in an Ordering Flow

**Context:** `ordering` publishes `OrderPlaced`. `analytics` writes order metrics to a database, `notification` sends emails via a provider, and `shippingintegration` publishes messages to a broker. The system must recover from transient errors without double-counting metrics.

### Part A — Map Acknowledgment Points

1. Trace `OrderPlaced(E1)` from the source transaction to the three listeners.
2. Mark **order commit**, **publication write**, **listener start**, **consumer commit**, **provider ACK**, **broker ACK**, and **publication completion**.
3. Indicate which checkpoints represent *infrastructure success* vs. *business success*.
4. Explain why `analytics` finishing does not imply email and broker steps finished.

### Part B — Implement a Safe DB-Writing Consumer

1. Expose `ordering.events.OrderPlaced` via `@NamedInterface("events")`.
2. Write the `analytics` listener using `@ApplicationModuleListener`.
3. In the same consumer transaction, write `(consumer_name, event_id)` and update the order count.
4. Add a unique constraint so processing the same event twice never increments the metric twice.
5. Let the listener throw errors when business operations fail rather than catching and swallowing.

### Part C — Inject Failures Around ACKs

1. Inject an error **before** consumer commit; verify neither marker nor business effect exists.
2. Simulate failure **after** commit but **before** registry completion; reprocess E1 and verify metrics do not double.
3. For email, simulate provider returning success followed by process crash; describe using idempotency keys or reconciliation.
4. For the broker, simulate pre-processing ACK vs. post-processing ACK; compare loss vs. duplicate risks.
5. Inspect pending publications, retry counts, dedup counts, and DLQ status if applicable.

### Part D — Acceptance Criteria

| Criterion | Evidence |
| --- | --- |
| Modules know only public contracts | `ApplicationModules.verify()` PASS |
| Publisher emits events accurately | `PublishedEvents` contains expected event and aggregate ID |
| No reaction on source transaction rollback | `AFTER_COMMIT` integration test PASS |
| Marker and data update are atomic | Transaction test + unique constraint |
| Retrying E1 does not increment metrics twice | Idempotency test PASS |
| Failing listener is not falsely ACKed | Publication stays incomplete or enters error state per config |
| Broker ACK distinguished from consumer completion | Logs/metrics per checkpoint |
| Recovery exists for critical tasks | Post-failure reprocessing test from storage |

## 21. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| “`publishEvent` returning means the event was reliably delivered.” | Only reflects current dispatch step; async, commit, registry, and side effects are separate points |
| “Database committed means the email was definitely sent.” | Local transactions do not span external email providers |
| “Registry saved the publication means the listener finished.” | Publication recorded and completed are two distinct states |
| “Listener threw no exception so it definitely succeeded.” | Handler might swallow errors or offload work and return early |
| “Broker ACK means the consumer wrote to its database.” | Producer confirm, consumer ACK, and DB commit differ |
| “ACKing after processing means duplicates are impossible.” | Crash after side effect but before ACK triggers redelivery |
| “ACKing before processing cannot lose messages.” | Classic work-loss window on crashes |
| “`@Async` creates a durable acknowledgment point.” | In-memory executors do not persist durable jobs |
| “Using Event Publication Registry gives exactly-once.” | Recovery may reprocess publications; consumers still need idempotency |
| “Moving a message to DLQ means business succeeded.” | DLQ only routes error handling; business effect may not have occurred |
| “One event ID corresponds to one single completion state.” | One event can have multiple independent listeners/publications |
| “Generating a new event ID per retry is harmless.” | Breaks deduplication and tracing of the same publication |

## 22. Self-Check

**Question 1. What is an acknowledgment point?**

It is a checkpoint where a component records that a specific condition has been satisfied. You must specify subject, target, meaning, durability, and policy when no ACK arrives.

**Question 2. Does `publishEvent(...)` returning normally prove an async listener finished?**

No. It may only show dispatch or scheduling occurred per config. The async listener may still be running or queued.

**Question 3. Why can ACKing before the consumer writes to its DB lose results?**

Because the broker may treat the message as finished and stop redelivering. If the consumer crashes after ACK but before commit, no automatic recovery remains for that message.

**Question 4. Why can ACKing after the consumer writes to its DB create duplicates?**

Because the consumer may commit successfully and crash before ACKing. The broker/registry can redeliver, requiring idempotency to avoid doubling results.

**Question 5. In Spring Modulith, what can the Event Publication Registry confirm?**

Per configuration, the registry records publications and marks them completed upon successful execution of supported listeners. That does not automatically prove external side effects reached final completion.

**Question 6. A listener calls an email provider successfully then crashes before completion; how do you prevent duplicate emails on retry?**

Prefer provider idempotency keys/status queries or a durable stateful sending workflow. If unsupported by the provider, acknowledge the guarantee limits and define a duplicate-handling policy.

**Question 7. An event goes to both `notification` and `analytics`; does `analytics` completing mean `notification` completed?**

No. Each listener/publication has independent state and side effects; track by consumer identity.

**Question 8. Why should exceptions never be swallowed in critical listeners?**

Because infrastructure can interpret a normal method return as success and mark completion, losing retry/recovery opportunities even though business work remains undone.

## 23. Conclusion

**An acknowledgment point is the boundary between “reached a technical milestone” and “fulfilled a concrete commitment”.** In Spring Modulith, publishers, source transactions, after-commit listeners, the Event Publication Registry, and messaging infrastructure confirm different things. Distinguishing between **event published**, **publication stored**, **listener executed**, **consumer transaction committed**, and **external system completed side effect** is the bedrock of reliable event delivery design.

ACKing too early risks losing work; ACKing after processing without idempotency risks duplicates on retries. For high-reliability modules, use **stable event contracts, clear transaction boundaries, appropriate publication persistence/recovery, idempotent consumers, and per-listener observability**. Above all, write down explicitly **what each ACK confirms and what remains unguaranteed**, rather than relying on an annotation name or a generic “success” status for the entire workflow.
