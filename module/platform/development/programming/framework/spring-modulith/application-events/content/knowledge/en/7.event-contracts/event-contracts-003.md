# Event Contract Consumers in Spring Modulith

In a modular monolith architecture, one module can emit an event to announce that a business fact has just occurred. Other modules receive the event and react according to their own responsibilities. A **contract consumer** is a component that relies on a published contract to interpret an event, make decisions, and perform work it owns.

For example, the `ordering` module emits `OrderPlaced` when an order is recorded; `notification` uses this contract to send a confirmation, while `analytics` uses it to update reports. Both are consumers of **the same contract**, yet they have different purposes, data needs, processing deadlines, and failure policies.

This lesson belongs to the **Event Contracts** chapter of `SPRING_MODULITH_APPLICATION_EVENTS`. It focuses on organizing inter-module communication in Spring Modulith via application events, reducing coupling and protecting business boundaries, while preparing for publishers/listeners, after-commit processing, the Event Publication Registry, retries, testing, and observing reliable event delivery.

## 1. Learning Objectives

After this lesson, you will be able to:

- Identify the **publisher**, **event contract**, and **consumer** in a Spring Modulith architecture.
- Explain which parts of the publishing module a consumer is permitted to depend on and why event contracts must be exposed explicitly.
- Distinguish each consumer's data requirements, business expectations, and error-handling responsibilities.
- Design listeners using `@ApplicationModuleListener` and understand post-commit transaction boundaries.
- Assess the impact of adding, modifying, or removing fields in an event contract across multiple consumers.
- Build **idempotency**, retry, processing-state, and observability policies per consumer.
- Plan contract tests on both the publishing and consuming sides without equating publishing with successful processing.

## 2. Who Is the Contract Consumer?

Consider the ordering flow:

~~~mermaid
flowchart LR
    O["ordering<br/>Publisher"] --> E["OrderPlaced<br/>Event Contract"]
    E --> N["notification<br/>Consumer"]
    E --> A["analytics<br/>Consumer"]
    E --> L["loyalty<br/>Consumer"]
~~~

In the diagram, the arrows illustrate **the event's information flow**. At the source-code level, consumers depend on the `OrderPlaced` type published by `ordering`; the publisher does not need to import listener classes. The diagram does not imply that consumers run concurrently or have finished by the time `publishEvent(...)` returns.

Three roles must be distinguished:

| Role | What Does It Own? | What Should It Not Have to Know? |
| --- | --- | --- |
| **Publisher** — `ordering` | Conditions for emitting `OrderPlaced`, business semantics, and event data | How many listeners exist; email or reporting internals |
| **Contract** — `OrderPlaced` | Structure and meaning of published data, compatibility rules | How each consumer implements side effects |
| **Consumer** — `notification`, `analytics`, `loyalty` | Deciding whether to react, how to process, recording outcomes and errors | Publisher's internal entities/repositories |

A consumer is not necessarily an external system. In Spring Modulith, it is typically **an application module in the same JVM** with a listener method receiving a Java object. When events are externalized to Kafka, RabbitMQ, or another system, an external application can also become a consumer, though transport contracts and deployment differ.

### Examples of Different Consumer Needs

| Consumer | Needs to Know | Reaction | Latency / Error Tolerance |
| --- | --- | --- | --- |
| `notification` | Order ID, recipient, or how to look up contact details via an allowed API | Send confirmation | Can retry; must consider duplicate sends |
| `analytics` | Order ID, timestamp, and possibly a snapshot of order value | Update statistics | Usually tolerates short delays; must avoid double-counting |
| `loyalty` | Order ID, customer, point-accrual conditions | Credit reward points | Needs idempotency control and business rule checks |
| `audit` | Event ID, timestamp, event type | Write controlled business audit log | Requires clear traceability and retention policy |

**A single event is not required to contain every piece of data any consumer might ever want.** Publisher and consumers must agree on which fields belong to the shared language; sensitive data or implementation-specific details should not be added merely for one consumer's convenience.

## 3. Consumers Depend on the Contract, Not the Implementation

Suppose a Spring Boot application has root package `com.example.shop` and direct application modules `ordering`, `notification`, and `analytics`:

~~~text
com.example.shop
├── ShopApplication.java
├── ordering/
│   ├── OrderFacade.java                    # Default API
│   ├── events/
│   │   ├── package-info.java               # Named interface "events"
│   │   └── OrderPlaced.java                # Published contract
│   └── internal/
│       ├── OrderingService.java
│       ├── OrderRepository.java
│       └── OrderEntity.java
├── notification/
│   ├── package-info.java                   # Dependency restriction
│   └── internal/
│       ├── OrderNotificationListener.java
│       └── ReceiptDelivery.java
└── analytics/
    └── internal/
        ├── OrderAnalyticsListener.java
        └── OrderMetrics.java
~~~

Under default module detection, the **root package** of an application module is its default public API; other subpackages are considered internal unless intentionally exposed. Because `OrderPlaced` resides in `ordering.events`, this package must be exposed via a **named interface**:

~~~java
// com/example/shop/ordering/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.ordering.events;
~~~

For the `notification` module, which needs only the event contract, dependencies can be restricted:

~~~java
// com/example/shop/notification/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "ordering::events"
)
package com.example.shop.notification;
~~~

`ordering::events` means the consumer may depend on **the `events` named interface of module `ordering`**. It does not grant permission to use types in `ordering.internal` or arbitrarily call `OrderFacade`. Architectural constraints are checked by Spring Modulith; the Java compiler does not inherently enforce `allowedDependencies` policies.

Example imports to avoid:

~~~java
import com.example.shop.ordering.internal.OrderRepository;
import com.example.shop.ordering.internal.OrderEntity;
~~~

Even if those internal classes were declared `public` and the Java code compiled, the consumer would still cross module boundaries. The right fix is designing an **appropriate event payload** or an **explicitly exposed query API**, rather than opening a repository just so a listener can fetch data.

### Dependency Direction vs. Event Execution Direction

~~~mermaid
flowchart TD
    subgraph PUB["ordering"]
       S["OrderingService"]
       C["OrderPlaced : public event contract"]
       S -->|"publish"| C
    end
    subgraph CON["notification"]
       R["OrderNotificationListener"]
       D["ReceiptDelivery"]
       R --> D
    end
    R -->|"Java dependency: import contract"| C
~~~

In this diagram, `OrderingService` does not call `ReceiptDelivery`. The `notification` module references the event contract, while Spring's event infrastructure dispatches the event to the listener at runtime. This **reduces coupling in the publisher → consumer direction**, rather than eliminating all dependencies.

## 4. Consumers Must Understand Both Contract Structure and Semantics

A good contract tells you not only "what fields are in the record," but also defines **what happened**, **when that fact takes effect**, **what consumers may infer**, and **what they may do with the data**.

A basic event:

~~~java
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

| Field | Publisher Commitment | How Consumers Should Use It |
| --- | --- | --- |
| `eventId` | Identifies **a single event occurrence** | Tracing and deduplication when receiving the same event again |
| `orderId` | Identifies the related order | Business correlation; do not confuse with event ID |
| `occurredAt` | Timestamp when the event was recorded in the domain | Ordering/time analysis; do not treat as listener execution time |

For example, `OrderPlaced` does **not automatically mean** "the order is paid" or "already shipped." If `notification` needs to send a "Payment succeeded" email, it should listen to an appropriate event such as `PaymentCaptured` or check the corresponding business condition instead of reinterpreting `OrderPlaced`.

### Distinguishing Business Fact Time from Processing Time

Consumers must distinguish:

- **Event occurrence time** (`occurredAt`): when the publisher recorded the fact under domain rules.
- **Transaction commit time**: publisher data is durably persisted upon successful commit.
- **Listener delivery time**: depends on sync/async mechanics, queues, and load.
- **Listener completion time**: after the consumer's side effect/transaction completes as defined.

Do not use `occurredAt` as a substitute for when the email finished sending or when reports were updated. Separating these timestamps supports accurate metrics and late-event handling.

## 5. What May a Consumer Request from the Contract?

The publisher owns the business fact, yet the contract serves multiple consumers. Therefore, when designing a contract, **real consumer needs must be considered** without transferring business ownership to consumers.

Before finalizing an event, ask:

1. **What decision does the consumer make upon receipt?** For example, sending confirmation emails, awarding points, or recording statistics.
2. **What data is required to make the right decision?** Order ID, event type, timestamp, customer ID, or an amount snapshot?
3. **What data should be queried via a public API?** Is a post-commit lookup acceptable?
4. **Does it need the state at event time or the latest state?** Snapshots preserve meaning at occurrence time; queries fetch current values.
5. **If the contract changes, which consumers are affected?** Is a migration path or schema version needed?
6. **Are latency and duplicate handling acceptable?** Policies are documented in each consumer's operational standards.

For instance, if `analytics` wants to report order value at placement time:

- Querying the order hours later might yield a changed value due to adjustments or refunds.
- You can add a snapshot such as `totalAmount` and `currency` to a semantically appropriate business event, provided the publisher owns and guarantees those values.
- Consumers should not access `OrderEntity` or the entire JPA object graph.

There is no absolute rule that events may only carry IDs, nor any default justification to copy an entire entity. **Choose payloads based on semantics, verified needs, stability, and security requirements.**

### When Should a Need Not Bloat the Shared Contract?

If only one consumer asks for a hyper-specific technical field, such as a persistence table name or SMTP configuration, that field does not belong in the shared business language. Better options include a dedicated API, a separate event with distinct semantics, or logic inside the consumer itself.

Adding fields to a public event carries long-term cost: other consumers may start depending on them. **The wider the contract, the harder it is to change safely.**

## 6. One Event — Multiple Consumers, Multiple Processing Policies

A successful order placement may trigger different reactions:

~~~text
OrderPlaced(E-100, O-200)
    |
    +-- notification: send confirmation email
    |
    +-- analytics: add one order to reports
    |
    +-- loyalty: create a reward-points evaluation request
~~~

Each listener must own **its own error handling and business outcome**. For instance:

| What Happens | `notification` | `analytics` | `loyalty` |
| --- | --- | --- | --- |
| Event arrives after a few seconds | Usually acceptable | Usually acceptable | Depends on points policy |
| Event is redelivered | Avoid duplicate emails if possible | Do not double-count | Do not create two point grants |
| Dependent service temporarily fails | Retry or support manual intervention | Retry statistics processing | Retry/compensate per points state |
| Required data is missing | Use an allowed API or raise a handleable error | Verify snapshot contract | Reject/record missing-precondition state |

Do not emit multiple events just because each consumer wants its own custom-named callback when all react to the same business fact. Conversely, if two events represent genuinely distinct business milestones (`OrderPlaced` and `OrderPaid`), do not merge them just to reduce class count.

## 7. Writing Consumers in Spring Modulith

In Spring Modulith, a consuming module's listener can receive events via `@ApplicationModuleListener`. For example, `notification` does not need to know about `ordering`'s repository:

~~~java
package com.example.shop.notification.internal;

import com.example.shop.ordering.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {

    private final ReceiptDelivery delivery;

    OrderNotificationListener(ReceiptDelivery delivery) {
        this.delivery = delivery;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        delivery.sendConfirmationOnce(
                event.eventId(),
                event.orderId()
        );
    }
}
~~~

`ReceiptDelivery` is an abstraction owned by **the notification module**. The `sendConfirmationOnce(eventId, orderId)` method represents a **business-layer idempotency requirement**; it is a custom illustrative API, **not a built-in Spring Modulith method**. The real implementation must enforce duplicate prevention according to the email provider and database constraints.

### What Does `@ApplicationModuleListener` Provide?

This annotation combines Spring Modulith's transactional listener mechanics: reacting in the **after-commit phase**, supporting **asynchronous** processing, and running in a **new transaction** for listener logic. Actual behavior depends on the event infrastructure, transactions, and the application's executor/async configuration. Do not infer that the annotation alone provides persistence, retries, or "exactly-once" processing.

Suppose the publisher calls:

~~~java
events.publishEvent(new OrderPlaced(
        UUID.randomUUID(),
        orderId,
        clock.instant()
));
~~~

This snippet only shows that the event is handed to Spring's event system. When called inside an active transaction, the transaction **may not have committed yet** at publish time. With an after-commit listener, the consumer should react only after the publisher commits successfully; if the publisher rolls back, `AFTER_COMMIT` listeners do not run for that event.

### When to Use a Different Listener?

| Mechanism | Typical Timing / Characteristics | Suitable When |
| --- | --- | --- |
| Standard `@EventListener` | By default, synchronous execution at publish time | Immediate reaction in the current flow is needed and transaction consequences are well understood |
| `@TransactionalEventListener(AFTER_COMMIT)` | Reacts after commit; by default does not run without a transaction | Consumer must react only to committed data |
| `@ApplicationModuleListener` | Combines after-commit, async, and a new transaction as configured | Independent reactions across application modules |
| Consumer via message broker | Receives payload after externalization/transport | Consumer runs out-of-process or needs separate integration |

On `@TransactionalEventListener`, `fallbackExecution = true` is an explicit choice when you want the listener to run even without an active transaction; the default is `false`. For an `AFTER_COMMIT` callback that needs to write new data, open an appropriate new transaction rather than assuming the source transaction is still open for writes.

## 8. Transaction Boundaries Are Part of Consumer Expectations

Consider the ordering service:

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
        UUID orderId = orders.save(draft);
        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                orderId,
                clock.instant()
        ));
        return orderId;
    }
}
~~~

`OrderRepository`, `OrderDraft`, and the `Clock` bean are illustrative components; the goal of the example is to show **the publisher emitting an event inside a business transaction**. Calling `publishEvent` does not by itself confirm that the transaction has committed.

~~~mermaid
sequenceDiagram
    participant O as ordering
    participant DB as Database
    participant E as Spring events
    participant N as notification
    O->>DB: Persist order in transaction
    O->>E: publish OrderPlaced
    alt Commit succeeds
        O->>DB: Commit
        E-->>N: After commit: on(OrderPlaced)
        N->>N: Send confirmation
    else Rollback
        O->>DB: Rollback
        Note over E,N: AFTER_COMMIT listener is not triggered
    end
~~~

What consumers **can expect** must be stated clearly:

1. `OrderPlaced` represents a business state validated by the publisher.
2. When configured as `AFTER_COMMIT` and published inside a transaction, the consumer reacts only when that transaction commits.
3. After commit, a listener failure cannot "retroactively roll back" the already-completed ordering transaction.
4. Consumers may finish after the publisher and may be reprocessed when recovery mechanisms are configured.

If the business requires an operation to **succeed before confirming the order**, an after-commit consumer is not the sole appropriate mechanism. Instead, use a synchronous facade/command or an explicitly designed stateful workflow with compensation.

## 9. Consumers Must Proactively Implement Idempotency

An event may be reprocessed when the application retries after an error, when an adapter replays a message, or when a process stops at a sensitive moment. Therefore, consumers should assume **duplicate delivery is possible** unless stronger system-wide guarantees are proven.

### 9.1. Distinguishing Event ID from Aggregate ID

Example:

~~~text
OrderPlaced(eventId=E1, orderId=O10)
OrderPaid  (eventId=E2, orderId=O10)
~~~

Two different events both relate to order `O10`. Deduplicating by `orderId` could accidentally block the valid second event. Deduplicating by `eventId` identifies each occurrence independently. When a consumer handles multiple event types, the deduplication key can combine `consumerName` and `eventId`.

### 9.2. Designing Local Processing Transactions

For a consumer writing solely to its own database, a common pattern is:

1. Start the consumer's transaction.
2. Insert a marker `(consumer_name, event_id)` protected by a unique constraint.
3. Perform the consumer's business update in **the same transaction**.
4. Commit; if a key conflict indicates the event was already processed, skip per policy.

Illustrative table schema:

~~~sql
CREATE TABLE consumed_event (
    consumer_name VARCHAR(120) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

The DDL uses the `UUID` type where supported by the database; adjust the data type for other engines. **Recording the marker and performing the business update must share the same transaction** to avoid marking an event as processed while losing the business outcome on crash. Handle unique constraint violations properly when multiple workers compete.

### 9.3. External Side Effects Are Harder

For sending emails or calling external APIs:

~~~text
Email sent successfully
       |
       v
Application crashes before recording "processed"
       |
       v
Retry may send the email again
~~~

You cannot assume a local database transaction wraps an external email system. If the receiver supports an **idempotency key**, pass `eventId` with a stable key; otherwise, define an appropriate operational policy and acknowledge duplicate-avoidance limits during specific failure windows.

**Idempotency is the consumer's design responsibility**, not an automatic guarantee from an event name or listener annotation.

## 10. Consumers and the Event Publication Registry

Spring Modulith provides an **Event Publication Registry** to track publications to supported listeners when the application configures an appropriate persistence component. The registry can record publications needing processing, mark them complete, and identify incomplete publications to support recovery strategies.

This directly affects consumers:

- When a listener succeeds, infrastructure can mark the publication complete according to the active registry mechanism.
- When a listener fails, the publication can remain incomplete for inspection and re-execution.
- When **retries or resubmission** occur, the consumer must safely handle receiving the same event multiple times.

The registry is only one link in reliability. Distinguish:

| Question | Responsible Component |
| --- | --- |
| Which event did the publisher create? | Publisher and event contract |
| Which publications need/completed listener processing? | Event Publication Registry and application configuration |
| When are failed publications re-run? | Recovery/resubmission mechanism and operational policy |
| Does re-running create duplicate results? | Consumer's idempotency logic |
| Do external systems receive messages? | Externalization adapter, broker, and external consumers |

Do not conclude that having a registry gives every event an **exactly-once** guarantee, or that `@Async` alone persists publications across crashes. Actual delivery guarantees depend on versions, dependencies, storage, transactions, and configuration.

## 11. Contract Compatibility from the Consumer Perspective

Within the same modular monolith, publisher and consumers are typically deployed in a single build; changing a Java record can make incompatible usages **fail at compile time**. Yet successful compilation is **not enough** if a field's meaning has changed.

Initial example:

~~~java
public record OrderPlaced(UUID eventId, UUID orderId, Instant occurredAt) {}
~~~

Later, the publisher changes the meaning of `occurredAt` from "order acceptance timestamp" to "payment completion timestamp" while keeping the name and type unchanged. `analytics` may keep running and silently produce wrong reports.

### Contract Change Matrix

| Change | Risk for Internal Consumers | How to Handle |
| --- | --- | --- |
| Adding a new field to a Java record | Constructors, deserialization, or related consumer code may need updates | Audit all consumers, update fixtures, and run contract tests |
| Renaming/changing field type | Accessor call sites may fail to compile | Coordinated migration, simultaneous updates, or transitional API |
| Changing field semantics while keeping the same type | **Silent semantic bug**, hard to catch via compiler | Document semantics and add business-case tests |
| Changing event emission timing | Consumers may execute under different state assumptions | Align on business milestone and test commit/rollback |
| Removing an event or replacing event type | Legacy listeners stop receiving expected signals | Review consumers and transition along a roadmap |
| Adding a new consumer | No publisher changes needed if the contract suffices | Enforce boundaries, resources, and error handling for the new consumer |

For integration events over a broker, consumers may run independent versions. There you must manage **schema versions, serialization, compatibility, and version coexistence windows**. Do not infer from in-JVM Java record compilation checks that external consumers enjoy the same safety net.

### What Does Consumer-Driven Contract Mean?

This is a practice where a consumer states **the parts of the contract it genuinely depends on** and writes tests to detect changes that break those needs. It helps publishers understand impact when evolving events; it does not mean each consumer can unilaterally redefine the business fact.

For example, `analytics` may state verifiable expectations:

- `orderId` is non-null and stable for a recorded order.
- `occurredAt` uses a consistent time reference and reflects order acceptance time.
- Reprocessing the same event does not double-increment report metrics.

`notification` may hold a different set of expectations: valid order ID, triggered only after commit, an accurate recipient lookup mechanism, and an email-failure handling strategy.

## 12. Testing Contracts from Both Sides

To protect consumers, combine **architecture checks**, **publisher tests**, **listener unit tests**, and **runtime integration tests with transactions**.

### 12.1. Verifying Modules Stay Within API Boundaries

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifyPublicContracts() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This test detects dependencies on internal types, cyclic dependencies, or `allowedDependencies` violations according to the module model and configured rules. It does **not** test email side effects or listener reliability.

### 12.2. Verifying the Publisher Emits the Right Contract

Spring Modulith provides `PublishedEvents` to inspect events published during a module test:

~~~java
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

    @Autowired
    OrderFacade orders;

    @Test
    void publishesOrderPlaced(PublishedEvents publishedEvents) {
        PlaceOrderRequest request = validOrderRequest();
        UUID orderId = orders.placeOrder(request);

        assertThat(publishedEvents.ofType(OrderPlaced.class))
                .extracting(OrderPlaced::orderId)
                .contains(orderId);
    }

    private PlaceOrderRequest validOrderRequest() {
        // Provide a valid fixture matching the application's specific domain.
        throw new UnsupportedOperationException("Create test fixture");
    }
}
~~~

This illustrates how to use the testing API; `validOrderRequest()` must be implemented for the actual domain, so this is **not yet a complete runnable test**. A `PublishedEvents` assertion proves the event was **published in the test context**, not that every consumer received or completed it.

### 12.3. Unit Testing Consumer Logic

For example, verifying the `notification` listener invokes its own module service and passes `eventId` for deduplication:

~~~java
package com.example.shop.notification.internal;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import com.example.shop.ordering.events.OrderPlaced;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderNotificationListenerTest {

    @Test
    void delegatesEventIdentityToDelivery() {
        ReceiptDelivery delivery = mock(ReceiptDelivery.class);
        OrderNotificationListener listener =
                new OrderNotificationListener(delivery);
        OrderPlaced event = new OrderPlaced(
                UUID.randomUUID(),
                UUID.randomUUID(),
                Instant.parse("2026-11-25T08:00:00Z")
        );

        listener.on(event);

        verify(delivery).sendConfirmationOnce(
                event.eventId(),
                event.orderId()
        );
    }
}
~~~

The test above verifies **the logic passing the contract into the consumer service**. Because it calls the listener method directly, it does not verify `@ApplicationModuleListener` transaction phases, async execution, or the registry.

### 12.4. Integration Tests for Commit, Rollback, and Retry

Minimum scenarios:

| Scenario | What to Verify |
| --- | --- |
| Publisher commits successfully | After-commit listener reacts and persists its outcome |
| Publisher rolls back after publishing | `AFTER_COMMIT` listener does **not** perform side effects |
| Consumer succeeds | Completion status matches the configured registry mechanism |
| Consumer hits a transient failure | Error is recorded; recovery or retry runs per policy |
| Retry with the same event ID | No duplicate business outcome created |
| Two consumers listen to the same event | Each consumer has independent outcomes/state per mechanism |
| Consumer stops processing events | Alerting or a backlog-detection workflow catches stuck publications |

A testing trap: if the test itself uses `@Transactional` and rolls back at the end, `AFTER_COMMIT` listeners may **not run** even when production code is right. Trigger real commits/rollbacks via appropriate transaction boundaries (such as a `@Transactional` Spring service, `TransactionTemplate`, or proper test transaction setup), and await results properly when listeners are async.

## 13. Observability from the Consumer Perspective

When multiple consumers exist, a single log line saying "published OrderPlaced" is not enough to confirm system health. Observe **per event and per consumer**.

Examples of useful fields:

| Field | Purpose |
| --- | --- |
| `eventId` | Correlate multiple processing attempts of the same event |
| `orderId` | Link the event to order business state |
| `consumerName` / listener ID | Distinguish `notification` from `analytics` |
| `occurredAt` and processing time | Measure end-to-end latency |
| `attempt` / retry count | Detect persistently failing listeners |
| `status` and error category | Detect backlogs and classify incidents |
| `correlationId` or trace ID | Trace flow across related components |

Useful metrics typically include **incomplete publication count**, **latency from event to completion**, **success/failure rate per listener**, and **retry counts**. Depending on the system, trigger alerts when the backlog crosses a threshold or a specific error type spikes.

Do not dump entire sensitive payloads into logs for "easy debugging." Consumers should log only necessary identifiers, safe fields, and error codes while complying with privacy and data-retention rules.

## 14. Common Consumer Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Importing `ordering.internal.OrderRepository` to fetch extra data | Breaks module boundaries and increases coupling | Use the event payload or a public query API |
| Inferring `OrderPlaced` means paid | Triggers actions in the wrong business state | Define and test event semantics; use the event at the right milestone |
| Sending emails via synchronous `@EventListener` before commit | May send confirmations for orders that subsequently roll back | Choose an after-commit listener when business rules require it |
| Treating `publishEvent` as proof of consumer completion | Misses failures and backlogs | Separate publish, delivery, processing, and completion |
| Deduplicating every event by `orderId` | May skip other valid events for the same order | Distinguish `eventId` from aggregate ID |
| Recording processed markers outside the data-update transaction | Lost results or false completion states | Use a shared transaction and appropriate unique constraints |
| Retrying emails without caring about duplicates | Users receive multiple emails | Idempotency keys or clearly bounded retry policies |
| Changing a field's meaning without notifying consumers | Subtle semantic failures | Contract tests and change governance |
| Assuming `@Async` replaces a registry/broker | Unfinished work may be lost on crash | Design persistence and recovery as required |
| Testing listeners only via direct method calls | Misses transaction/async configuration bugs | Add integration tests under real runtime behavior |

## 15. Hands-On Exercise: Three Consumers of One Contract

**Context:** Application `com.example.shop` has module `ordering` emitting `OrderPlaced`, while `notification`, `analytics`, and `loyalty` implement three distinct reactions.

### Part A — Define Responsibilities

1. For each consumer, specify **required inputs**, **side effects**, **latency tolerance**, **success criteria**, and **duplicate handling**.
2. Identify which data truly belongs in `OrderPlaced` and which data should come from a public query API or be managed by the consumer itself.
3. Explain why `ordering` should not directly invoke the three consuming services when those are purely post-commit reactions.

### Part B — Create the Contract and Listeners

1. Create `OrderPlaced(UUID eventId, UUID orderId, Instant occurredAt)` in `ordering.events`.
2. Expose `ordering.events` via `@NamedInterface("events")`.
3. Restrict module `notification` with `allowedDependencies = "ordering::events"`.
4. Write `@ApplicationModuleListener` in `notification.internal`, using only the event contract and a service owned by `notification`.
5. Add an `analytics` listener without modifying the publishing module; verify Java import direction.

### Part C — Protect the Contract Under Failure

1. Create an architecture test `ApplicationModules.of(ShopApplication.class).verify()`.
2. Verify the publisher emits events with the expected `orderId` and `eventId`.
3. Trigger a transaction rollback after publishing; after-commit listeners must produce no side effects.
4. Simulate the email listener failing after commit; observe incomplete publications under the configured infrastructure.
5. Reprocess the same `eventId` in each consumer, verifying statistics and reward points are not double-counted.
6. Try altering the semantics of `occurredAt` without changing its type; explain why compilation can still PASS while consumers may misinterpret it.

### Part D — Suggested Acceptance Table

| Criterion | Expected Evidence |
| --- | --- |
| Consumer modules know only the public contract | `verify()` PASSES, no internal imports |
| Each consumer handles its own business logic | Listener/service code resides in the owning module |
| Event has stable semantics | Clear definition of `OrderPlaced` and its three fields |
| Rollback leaves no after-commit side effects | Transaction integration test PASSES |
| Retries do not duplicate outcomes | Idempotency test with the same `eventId` PASSES |
| Consumer failures are diagnosable | Logs/metrics/registry accurately identify event and listener |

## 16. Self-Check Questions

**Question 1. Does an `OrderPlaced` consumer need to know whether the publisher uses JDBC or JPA?**

No. That is an implementation detail of `ordering`. The consumer needs only the event contract and, if genuinely required, permitted public APIs.

**Question 2. Can a consumer request adding fields to an event?**

Yes, based on clear business needs. However, the publisher owns the semantics of the fact; adding fields must weigh stability, security, and other consumers.

**Question 3. Must two listeners receiving `OrderPlaced` finish at the same time?**

No. Each listener has its own processing policy and completion time. When async, execution order and completion timing depend on the runtime executor.

**Question 4. Why is `eventId` usually more important to consumers during retries than relying solely on `orderId`?**

Because one order can generate multiple valid events. `eventId` identifies the specific occurrence; `orderId` identifies the business aggregate.

**Question 5. Is `PublishedEvents` confirming an event sufficient to prove the consumer sent the email successfully?**

No. It verifies event emission in the test. You must test listeners, transactions, delivery infrastructure, and error handling independently.

**Question 6. Does the Event Publication Registry eliminate the need for consumer idempotency?**

No. With retries and failure windows after side effects, consumers still need protection against duplicate processing.

## 17. Conclusion

An event contract consumer is the party that **reads and interprets a published business fact** and takes responsibility for its corresponding reaction. In Spring Modulith, consumers should depend on the publisher's public API or named interfaces, keep internal services/repositories inside their owning modules, and use application events to extend reactions without forcing the publisher to know every listener.

A contract is valuable when consumers share a unified understanding of **data semantics, when the event takes effect, transaction boundaries, and reprocessing conditions**. Achieving reliable event delivery requires combining appropriate after-commit listeners, the Event Publication Registry and recovery strategies when configured, per-consumer idempotency, architectural/behavioral testing, and per-`eventId` observability. Together, these elements allow multiple modules to evolve independently while preserving business accountability and consistency.
