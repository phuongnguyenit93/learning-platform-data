# The Role of the Event Publication Registry in Spring Modulith

## 1. Why Is the Event Publication Registry Needed?

In a Spring Modulith application, modules use **application events** to communicate without directly calling each other's implementations. The `orders` module can publish `OrderPlaced`; the `notifications` module sends a confirmation, `loyalty` awards points, and `analytics` updates reporting data. This is a suitable model for **reducing coupling** and **protecting business boundaries**.

However, an important question arises when handlers run after commit and asynchronously:

> The order has been saved successfully, but the application process stops before the listener completes. What does the system rely on to know which work is still unfinished?

Spring Modulith's **Event Publication Registry** is a mechanism for **recording and tracking the publication of events to transactional event listeners**. With an appropriately configured persistent store, the registry shows which publications have not yet completed processing and provides a basis for **recovering/replaying** work after a failure.

~~~mermaid
flowchart LR
    O["orders<br/>Order created"] --> E(("OrderPlaced"))
    E --> R["Event Publication Registry<br/>Record publication"]
    R --> N["notifications<br/>Handler"]
    R --> L["loyalty<br/>Handler"]
    R --> A["analytics<br/>Handler"]
    N -->|"Completed"| R
    L -. "Error / incomplete" .-> R
    A -->|"Completed"| R
~~~

The diagram illustrates **the publication-tracking role**; it does not mean the registry is a message broker actively routing all messages across the network.

In the **Publication Registry** chapter of the **SPRING_MODULITH_APPLICATION_EVENTS** learning module, this article explains the architectural role, transaction boundaries, publication lifecycle, error recovery, limitations of the registry, and how to test and observe reliable event delivery.

## 2. Distinguishing Event, Publication, and Business Outcome

Three concepts are often mixed up:

| Concept | Example | Meaning |
| --- | --- | --- |
| **Event** | `OrderPlaced(eventId, orderId, occurredAt)` | A business fact that has occurred, described as data. |
| **Publication** | A tracking record of `OrderPlaced` targeting the notifications listener | The attempt/work of delivering **one event to one listener** tracked by the registry. |
| **Business side effect** | Confirmation email sent, reward points recorded | The outcome that the consumer is responsible for executing. |

One event can correspond to **multiple publications**, because multiple transactional listeners may be interested in it. And a publication marked as completed is not a standalone guarantee that every side effect in an external service was executed **exactly once** under all failure scenarios.

For example, an order emits `OrderPlaced(E-101)` and has three consuming modules:

~~~text
Event: OrderPlaced(eventId=E-101, orderId=O-101)

Publication for notifications : COMPLETED
Publication for loyalty       : INCOMPLETE
Publication for analytics     : COMPLETED
~~~

This is a **logical state representation** to explain the concept, not a mandatory table name or physical state value set across all Spring Modulith versions.

Key point: **a failure in loyalty must not turn the two already-completed publications of notifications and analytics into work that must be re-executed**. The registry enables tracking per listener, rather than only knowing "the event was emitted" as a single global flag.

## 3. The Problem the Registry Solves: The Post-Commit Gap

If you only use `ApplicationEventPublisher` with asynchronously executing listeners:

1. The orders module saves the order in transaction T1.
2. Orders publishes `OrderPlaced`.
3. T1 commits.
4. Post-commit listeners are scheduled.
5. The application stops before the listeners finish.

If the application event only exists in memory without durable tracking information, a new process **cannot reliably know** which post-processing tasks were left unfinished.

~~~mermaid
sequenceDiagram
    autonumber
    participant O as orders / T1
    participant DB as Database
    participant E as Application events
    participant N as notifications

    O->>DB: Save order
    O->>E: publishEvent(OrderPlaced)
    O->>DB: COMMIT
    Note over E,N: Process stops before listener completes
    Note over DB,N: Order exists but email may not have been sent
~~~

**The registry is designed to reduce the risk of losing track of publications**, by storing information about the work to be delivered to transactional listeners and recording completion, provided that the appropriate storage integration and transaction setup are configured.

### Does Not Mean "Enabling the Registry Makes Losing Events Impossible"

Risks still exist if:

- The publisher never calls `publishEvent` due to a logic bug.
- No persistent backend is configured or the backend is unavailable.
- Writing business data and writing the publication do not share a reliable transaction boundary.
- Publications are stored but there is no actual recovery process.
- Event/consumer schema or identifier changes prevent old publications from being processed.
- A handler swallows an exception and reports success even though the side effect did not complete.

The registry is **one component in a reliability design**, not a replacement for overall transaction design, idempotency, or operations.

## 4. The Registry's Place in Spring Modulith Architecture

The architecture can be viewed in terms of four responsibilities:

~~~mermaid
flowchart TB
    B["Business module<br/>orders"] -->|"publishEvent(OrderPlaced)"| S["Spring Application Events"]
    S --> R["Event Publication Registry<br/>Tracking per transactional listener"]
    S --> N["Transactional listener<br/>notifications"]
    S --> L["Transactional listener<br/>loyalty"]
    R -. "Track publication" .-> N
    R -. "Track publication" .-> L
    N -. "Completed" .-> R
    L -. "Error / incomplete" .-> R
    R --> P[("Persistent publication store<br/>when configured")]
    R --> K["Recovery / republication<br/>when triggered"]
~~~

- **Publisher** owns the business fact and the event contract.
- **Spring event infrastructure** receives `publishEvent` and dispatches the event to matching listeners.
- **Transactional listener** determines processing at the appropriate transaction phase; `@ApplicationModuleListener` is intended for post-commit, asynchronous processing in a separate transaction.
- **Registry + storage** records relevant publications and their completion status; recovery mechanisms use this information to process unfinished work.

You should not imagine that the registry exposes an API for every module to directly call `registry.sendEmail()` or `registry.awardPoints()`. Business rules still live inside the consumers; the registry only tracks **event delivery**.

## 5. How Does the Registry Tie into Transactional Event Listeners?

In Spring, there are several ways to register listeners:

| Type | Common Timing | Meaning for Publication Tracking |
| --- | --- | --- |
| `@EventListener` | Synchronous right when published under default configuration. | Does not by default carry transactional semantics or durable registry tracking. |
| `@TransactionalEventListener` | Default in the `AFTER_COMMIT` phase; other phases can be chosen. | The listener type tied to transactions; the registry is designed to track corresponding transactional event publications. |
| `@ApplicationModuleListener` | Spring Modulith: after commit, asynchronous, separate transaction. | The familiar choice for inter-module communication requiring publication tracking. |

Example listener for sending email:

~~~java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmationListener {

    private final ConfirmationService confirmations;

    OrderConfirmationListener(ConfirmationService confirmations) {
        this.confirmations = confirmations;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        confirmations.sendForOrder(
                event.eventId(),
                event.orderId()
        );
    }
}
~~~

`ConfirmationService` is a component implemented by the project. The annotation does not provide an email-sending function or an automatic deduplication lock.

**Note on transactions:** `@TransactionalEventListener` by default **does not run** if the publisher publishes an event outside an active transaction. `fallbackExecution = true` can be used when appropriate, but doing so requires re-evaluating expectations around post-commit-only execution.

In applications requiring durable publications, you should **create and publish events at clear business transaction boundaries**, and test both commit and rollback.

## 6. Publication Lifecycle: From Recording to Completion

A conceptual lifecycle has these steps:

1. The publisher creates `OrderPlaced` with the appropriate data contract.
2. The publisher calls `ApplicationEventPublisher.publishEvent(event)` inside a transaction.
3. The registry-enabled infrastructure identifies relevant transactional listeners and **records publications** according to the configured backend.
4. The business transaction commits, making the business fact take effect.
5. The post-commit listener executes the consuming module's work.
6. If the listener succeeds, the registry **marks the publication completed** via the supported mechanism.
7. If the listener fails or the process stops, the publication may remain **incomplete**.
8. Recovery/republication tools can use incomplete publications to retry processing.

~~~mermaid
stateDiagram-v2
    [*] --> Recorded: Record publication
    Recorded --> RolledBack: Business transaction rolls back
    Recorded --> Pending: Business transaction commits
    Pending --> Processing: Listener triggered
    Processing --> Completed: Listener succeeds
    Processing --> Pending: Error / incomplete
    Pending --> Processing: Recovery / republication
    Completed --> [*]
    RolledBack --> [*]
~~~

**This is a conceptual state machine for learning purposes**, not the exact set of states exported verbatim by the Spring Modulith API.

If a rollback occurs, a publication recorded **in the same transaction** as the business logic is typically rolled back as well. If recording the publication uses an incompatible storage or transaction manager, you cannot automatically assume that outcome.

### When Is It Considered Completed?

In the tracking model, a transactional listener is marked completed when the registry's processing mechanism confirms the listener succeeded. However, if the listener swallows an error or returns before the side effect actually finishes, that completion mark may **not reflect the desired business state**.

Therefore, defining what counts as "handler succeeded" is the consumer's responsibility, especially for tasks calling email services, webhooks, or external payment APIs.

## 7. Relationship Between Publication and the Originating Transaction

Suppose `OrderService.placeOrder` runs in transaction T1:

~~~java
package com.acme.shop.orders.events;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        Instant occurredAt
) {
    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(customerId, "customerId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
~~~

~~~java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.events.OrderPlaced;
import java.time.Clock;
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
    public UUID placeOrder(PlaceOrderCommand command) {
        Order saved = orders.save(Order.create(command));

        publisher.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                saved.getId(),
                saved.getCustomerId(),
                clock.instant()
        ));

        return saved.getId();
    }
}
~~~

The types `Order`, `OrderRepository`, `PlaceOrderCommand`, and the `Clock` bean are illustrative components that must be defined according to the actual application. The example assumes `save` returns an order with a stable ID.

Transactional meaning:

- T1 is responsible for **accepting and saving the order**.
- `publishEvent` occurs within T1, serving as the basis for transactional event publication.
- The `@ApplicationModuleListener` handles post-business processing **after T1 commits**.
- If T1 rolls back, post-commit listeners should not perform side effects for a nonexistent order.
- With an appropriate registry backend and transaction setup, recording the publication can be commit-synchronized with the business data.

**No single `publishEvent` call automatically creates a distributed transaction** across orders, loyalty, notifications, or an email system. The atomicity of saving the order and storing the publication must be evaluated against the **specific data source, integration, and transaction manager**.

## 8. Why Record Publications Within the Same Commit Boundary?

Consider a commonly seen design:

~~~text
Step 1: Save the order and COMMIT.
Step 2: Call publishEvent(OrderPlaced).
~~~

If the process stops **between the two steps**, the order already exists, yet the event may never have been published or stored anywhere. There is no publication to recover.

~~~mermaid
sequenceDiagram
    participant O as OrderService
    participant DB as Database
    participant E as Event Infrastructure

    O->>DB: INSERT order; COMMIT
    Note over O,E: Crash window between commit and publish
    O-xE: publishEvent has not occurred yet
~~~

A more reliable pattern when a business transaction exists is to **record the delivery information within the same transaction boundary**, then process it after commit. Spring Modulith's registry supports tracking publications under this model when the storage integration and transactions are properly configured.

Therefore, you should avoid "commit first, publish later" as two disconnected operations without a durable linking mechanism if the business requirement is not to silently lose post-processing work.

### A Case the Registry Cannot Rescue

If the order-creation code path **never calls** `publishEvent`, the registry cannot infer that an `OrderPlaced` event ought to exist.

For example, two code branches:

~~~java
if (order.isExpress()) {
    orders.save(order);
    // Forgot to publish OrderPlaced.
} else {
    orders.save(order);
    publisher.publishEvent(new OrderPlaced(...));
}
~~~

This is a business bug in the publisher, not an event-delivery failure. All use-case branches must be tested and, when needed, committed business data should be reconciled against event/consumer trails to detect gaps.

## 9. Fan-Out: One Event Can Have Multiple Publications

One `OrderPlaced` is observed by three listeners:

~~~text
OrderPlaced(E-101)
    ├── notifications.on(OrderPlaced) : INCOMPLETE
    ├── loyalty.on(OrderPlaced)       : COMPLETED
    └── analytics.on(OrderPlaced)     : COMPLETED
~~~

Each consumer has its own processing status and errors. The registry makes it possible to track **the delivery of an event per listener** rather than having only a global "this event is done" flag.

This is especially necessary when:

- Notifications calls the email provider and times out.
- Loyalty writes points to its own database and succeeds.
- Analytics writes a projection and succeeds.

If you blindly replay to every handler, the two tasks that already succeeded risk being executed again. With publication tracking, recovery can target **the unfinished branch**, though consumers must still be designed for idempotency because a processing run that already performed its side effect may still have failed before its completion was recorded.

### Do Not Assume Fixed-Order Fan-Out

`@ApplicationModuleListener` methods run asynchronously. There is no basis to assume notifications always completes before loyalty or vice versa. If the business logic requires "award points only after payment succeeds," listen to a `PaymentCaptured` event owned by the payments module or orchestrate the workflow explicitly; do not use `@Order` to impose completion order on async handlers.

## 10. The Registry Is Not a General-Purpose Message Broker or Queue

Distinguish clearly:

| Component | Purpose | Should Not Be Confused With |
| --- | --- | --- |
| `ApplicationEventPublisher` | Publishes events through Spring's application event system. | A durable broker or outbox by default. |
| **Event Publication Registry** | Records and tracks publications to transactional listeners. | A distributed queue with consumer groups/partitions/offsets. |
| Transactional outbox | Stores intended outbound messages within the business transaction. | All listener management features of Spring Modulith. |
| Kafka/RabbitMQ or similar broker | Transports messages via broker mechanisms with their own configuration and guarantees. | JVM-internal `publishEvent`. |
| Consumer idempotency ledger | Ensures a business side effect is not applied multiple times. | The registry marking event delivery as completed. |

The Event Publication Registry **does not automatically provide** features such as multi-process durable topics, partition ordering, consumer group rebalancing, history replay for newly added subscribers, or cross-network event broadcasting.

If the system needs to send events to independent services, you must design an appropriate integration event, externalization, outbox, or broker mechanism. Having a registry inside a Modulith application does not automatically make `OrderPlaced` appear in every other service.

## 11. Persistence Choices and Configuration Responsibilities

Spring Modulith provides publication storage integrations suited to different persistence technologies, depending on the version and dependency set the application uses. In a real application, the development team must choose a **supported storage backend**, configure transactions, and verify the storage/recovery mechanism.

A truly reliable setup needs to answer:

1. **Which backend holds the publications?** A relational database, another data store, or a non-persistent implementation?
2. **How are publications committed?** Tied to the same database/transaction manager as the business change, or an independent write?
3. **Who creates the storage schema?** Are migration processes/built-in defaults controlled in production?
4. **How does publication volume grow?** Each event can generate multiple entries per listener.
5. **What data is stored?** Does the event payload contain sensitive information requiring protection/retention rules?
6. **How is recovery triggered?** Startup, scheduler, operational action, or an appropriate API?
7. **Does the running version support all required features?** Do not infer package names, dependency names, APIs, or properties from examples of another version.
8. **Is the test environment equivalent to production?** A test running only with in-memory events does not verify durable storage.

Example desired setup at an **architectural** level:

~~~text
orders database
    ├── Business records: orders, order_items
    └── Persistent publications: delivery status to each listener
        (stored via an integration supported by Spring Modulith)

Business transaction T1:
    persist(order) + record(publications) -> COMMIT

After commit:
    handle(listener publication)
    -> mark completed / leave incomplete
~~~

This is a **conceptual diagram** and omits hypothetical table names, dependencies, or configuration properties because those elements must be chosen for the actual library version and persistence integration.

### Multiple Data Sources Are a Critical Boundary

If business data commits in database A while the registry writes publications in database B without an atomic commit mechanism between them, this can happen:

~~~text
A: Order COMMITTED
B: Record publication FAILED
=> Order exists but there is no publication to recover.
~~~

A regular `@Transactional` does not automatically turn two data sources into a distributed transaction. When reliability is required, you must verify the transaction manager, storage, and publication-recording design actually provide the needed guarantees.

## 12. Does the Registry Automatically Retry Every Failed Event?

**You should not assume that.** The registry tracks incomplete publications, while **the schedule, manner, and conditions of republication** depend on the Spring Modulith version/features, configuration, and recovery mechanism the application uses.

For example, a publication fails because the email provider loses connectivity. You need to answer:

- Is the event still durably stored?
- By what criteria is a publication considered incomplete?
- Is there a republication mechanism on startup or on a schedule?
- Which component triggers recovery, and with what permissions?
- Is retry frequency bounded and backed off?
- When failure is caused by invalid data rather than a timeout, how do you stop retrying?
- Is the identified listener still compatible after deployment?
- How are overdue publications alerted on, quarantined, and handled manually?

~~~mermaid
flowchart TD
    I["Incomplete publication"] --> V{"Payload and listener still compatible?"}
    V -->|"No"| Q["Quarantine and fix schema/consumer"]
    V -->|"Yes"| C{"Is the error retryable?"}
    C -->|"No"| Q
    C -->|"Yes"| R["Choose bounded retry schedule"]
    R --> D["Consumer checks idempotency"]
    D --> E{"Processing succeeded?"}
    E -->|"Yes"| F["Publication completed"]
    E -->|"No"| G{"Retry budget remaining?"}
    G -->|"Yes"| R
    G -->|"No"| Q
~~~

This is a **recommended recovery workflow**, not a claim that Spring Modulith ships all of these branches, policies, and schedule storage mechanisms out of the box.

### Do Not Handle Poison Events with Infinite Retries

If a consumer cannot deserialize an event because the schema changed, retrying endlessly only produces the same error and adds load. You need a path for permanently failed publications: preserve the trail, alert, fix code/adapters/migrations, or perform controlled reconciliation.

## 13. Idempotency: A Mandatory Piece When Recovery Exists

A very important scenario:

1. The registry has an `OrderPlaced(E-101)` publication for loyalty.
2. Loyalty awards the points successfully and commits the data.
3. The application stops before the publication is marked completed.
4. The publication is recovered.
5. Loyalty receives `OrderPlaced(E-101)` again.

If the listener unconditionally awards points again, the same event causes the customer to be awarded points twice. The registry lets you know the publication **lacks a completion mark**, but **cannot determine whether the previous side effect already executed** across every failure window.

Therefore, the consumer must be **idempotent**: processing the same event multiple times for the same task still yields a business result equivalent to once.

### Which Idempotency Key Is Appropriate?

- `eventId`: a stable identifier for a single occurrence of an event.
- `orderId`: the order identifier, which may appear across multiple events.
- `consumerName` or `effectType`: distinguishes independent tasks reacting to the same event.

If multiple consumers share a tracking store, the key typically needs the form **`(consumerName, eventId)`**. Notifications marking `E-101` done must never accidentally cause loyalty to skip `E-101`.

## 14. Idempotency Example with a Points Ledger

A ledger table can use a unique constraint:

~~~sql
CREATE TABLE loyalty_awards (
    event_id VARCHAR(36) PRIMARY KEY,
    order_id VARCHAR(36) NOT NULL,
    customer_id VARCHAR(36) NOT NULL,
    awarded_points BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL
);
~~~

The loyalty service can run a single transaction that writes the ledger together with the points change:

~~~java
package com.acme.shop.loyalty.internal;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class LoyaltyAwardService {

    private final AwardLedger awards;
    private final LoyaltyBalances balances;

    LoyaltyAwardService(
            AwardLedger awards,
            LoyaltyBalances balances
    ) {
        this.awards = awards;
        this.balances = balances;
    }

    @Transactional
    public void creditOnce(OrderPlaced event) {
        // insertIfAbsent is an illustrative API that must be implemented ATOMICALLY.
        boolean firstTime = awards.insertIfAbsent(
                event.eventId(), event.orderId(), event.customerId()
        );

        if (!firstTime) {
            return;
        }

        // Record ledger entry and update points in the same transaction.
        balances.addPointsAtomically(event.customerId(), 20L);
    }
}
~~~

`AwardLedger`, `LoyaltyBalances`, and the methods in the example are not Spring Modulith APIs; they are illustrative internal classes. The example uses `customerId` from the event as the key to look up the loyalty account; a real project must verify permissions, customer–account relationships, and appropriate point-awarding rules.

**What matters is not the method name** but the atomic boundary:

- Record the processed event marker and record the points in the **same database transaction** when appropriate.
- A unique constraint acts as the deduplication guard across concurrent workers.
- Do not just check `exists` and then insert in two unlocked operations.
- If the database throws a duplicate-key exception and the transaction is marked rollback-only, handle it according to the database/transaction behavior; do not catch the exception and keep writing arbitrarily.
- If the points-awarding transaction rolls back, the marker write must also roll back so recovery still has a chance to retry.

In this example, `@ApplicationModuleListener` already has its own transaction semantics. If the internal service also has `@Transactional`, you need to understand its default propagation and how calls pass through Spring proxies to avoid accidental nested transaction issues.

## 15. External Side Effects Cannot Be Made Atomic by the Registry

Consider sending an email:

~~~text
1. Notification listener calls the email provider.
2. Provider accepts the request and sends the email.
3. Connection drops before the response returns.
4. Listener records an error/timeout.
5. Publication remains incomplete.
6. Recovery calls to send the email again.
~~~

The application cannot be sure from a timeout alone whether the first email was sent. This is an **indeterminate outcome**, not simply "unprocessed."

For services outside the database, appropriate strategies must be added:

| Strategy | Effect | Limitation |
| --- | --- | --- |
| Downstream-supported idempotency key | Downstream recognizes duplicate requests. | Depends on the API, key retention window, and how downstream defines retries. |
| Stateful delivery log | Tracks `PENDING`, `SENT`, `FAILED`, or similar states. | Must handle the crash window between status write and network call. |
| Outbox/dispatcher for sending tasks | Manages a sending flow with persistence, retry, and reconciliation. | The dispatcher can still deliver duplicates after a crash. |
| Reconciliation with provider | Verifies actual status when the call outcome is unclear. | Depends on lookup data exposed by the provider. |
| Accepting controlled at-least-once | Does not silently drop tasks even though duplicates are possible. | User experience/reconciliation must tolerate duplicates. |

**The registry tracks publications; it cannot replace an email provider's idempotency contract or a distributed transaction with an external system.**

## 16. Post-Commit and Separate Transaction: Why Does It Matter to the Registry?

With `@ApplicationModuleListener`, reactive work is only valid after the originating business transaction commits, and the listener runs asynchronously in a separate transaction.

~~~mermaid
sequenceDiagram
    autonumber
    participant API as Client
    participant O as OrderService
    participant DB as DB / T1
    participant R as Registry
    participant N as Notifications / T2

    API->>O: placeOrder
    O->>DB: INSERT order
    O->>R: Record publication (when configured)
    O->>DB: COMMIT T1
    R-->>N: Trigger OrderPlaced after commit
    N->>N: Send confirmation / record task
    alt Success
        N-->>R: Mark publication completed
    else Error
        Note over R: Publication remains incomplete
    end
    O-->>API: orderId
~~~

The diagram conveys **boundary semantics**, not an exact call trace of internal classes; callback and completion positions vary by integration/version.

What must be distinguished:

- **T1** is the order-creation transaction.
- **T2** is the transaction for listener processing, if the listener is configured as `@ApplicationModuleListener`.
- The registry tracks publications from event emission; it does not mean T1 and T2 commit together.
- A failure in T2 **does not roll back T1** once committed.
- If T2 needs to read data committed in T1, consistency also depends on data sources/replicas and isolation; after-commit does not automatically carry the publisher's snapshot.

When using `@TransactionalEventListener(AFTER_COMMIT)` alone, the callback does not create a new transaction for DB writes by default. If you need to persist data in a separate transaction, you can call another service with `@Transactional(propagation = REQUIRES_NEW)` as appropriate. Do not equate an after-commit callback with an automatically existing DB write transaction.

## 17. Event Schema and Listener Identity Affect Recovery

Publications stored for replay have a **lifecycle longer than a single JVM run**. Therefore, a code change can break the ability to process previously recorded publications.

Common risks:

- Renaming the `OrderPlaced` package/class.
- Changing a `UUID` type to `String` without a mapping.
- Adding a required field absent from older payloads.
- Renaming a listener bean/method when the backend uses listener identity to map publications.
- Removing a listener while publications are still pending for it.
- Changing serializers without checking existing stored data.

Example record change:

~~~java
// Contract when the publication was created:
public record OrderPlaced(UUID eventId, UUID orderId) {}

// New contract:
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        String currencyCode
) {}
~~~

Even if the whole codebase compiles after updating, already-serialized data may lack `currencyCode`. You should not assume the serializer will supply a valid default or that a Java record is automatically compatible.

A safe upgrade plan:

1. Check incomplete publications before deploying.
2. Save fixtures of old payloads using the actual serializer.
3. Test deserialization and listener routing on the new version.
4. For breaking changes, consider parallel V1/V2, adapters, or migration.
5. Keep the event identifier stable across replays of the same publication.
6. Monitor deserialization errors and orphaned publications with no matching listener after deployment.

The registry **can store data for recovery**, but keeping that data readable is the application's compatibility-design responsibility.

## 18. Observability: What Does the Registry Provide for Operations?

To answer "the order was created but no email arrived," you need to know not only that the event was published, but **what state the notifications publication is in**.

A useful set of signals:

| Signal | Meaning |
| --- | --- |
| `eventType`, `eventId` | Identifies the event to trace. |
| `orderId` | Correlates the publication with business data. |
| `listenerId` / `consumerModule` | Identifies which consumer is still incomplete. |
| `publicationCreatedAt` | Computes publication age. |
| `publicationCompletionAt` | Identifies when processing finished. |
| `incompletePublications` | Counts outstanding backlog work. |
| `oldestIncompleteAge` | Detects unusually long-stuck work. |
| `retryAttempts`, `lastError` | Diagnoses recurring errors or poison events when recorded by the app. |
| `executorQueueDepth` | Identifies async processing bottlenecks if an executor queue is used. |
| `deserializeFailures` | Detects schema incompatibility after deployment. |

Not every field above is stored or exported as a metric by a default registry backend. Some must be **added by the application via logging, tracing, metrics, and reconciliation procedures**.

Example application-defined log convention:

~~~text
event=OrderPlaced eventId=E-101 listener=notifications status=INCOMPLETE attempt=1 error=MAIL_TIMEOUT
event=OrderPlaced eventId=E-101 listener=loyalty status=COMPLETED attempt=1
event=OrderPlaced eventId=E-101 listener=notifications status=COMPLETED attempt=2
~~~

This is an **illustrative** log format, not a default Spring Modulith format.

**Do not log entire event payloads containing personal info or sensitive data** just for debugging. When publications are stored long-term, you also need access control, retention policies, and post-completion purging aligned with system requirements.

## 19. How to Investigate a Stuck Publication

An investigation flow can move from business state to the registry and then to the consumer:

~~~mermaid
flowchart TD
    A["Order committed, side task unfinished"] --> B{"Did publisher publish the event?"}
    B -->|"No"| P["Fix code path and reconcile business data"]
    B -->|"Yes"| C{"Does registry have a publication for the listener?"}
    C -->|"No"| D["Check transaction, registry integration, listener discovery"]
    C -->|"Yes"| E{"Is publication completed?"}
    E -->|"Yes"| F["Reconcile side effect/downstream"]
    E -->|"No"| G["Inspect consumer error, schema, and recovery mechanism"]
    G --> H["Controlled retry + idempotency"]
    H --> I["Verify completion and clear backlog"]
~~~

Specific steps:

1. **Confirm primary business state:** Did the order commit, or did the transaction roll back?
2. **Verify the publisher:** Did the use case create and publish the event under the right conditions?
3. **Verify the listener:** Is the bean registered, and do the event type and transaction phase match?
4. **Verify the registry:** Is the backend storing publications, and is there an entry for the target consumer?
5. **Inspect incomplete state:** Are there delivery errors, serializer errors, DB errors, or an overloaded executor?
6. **Check actual side effects:** Email/provider delivery or reward points may already have completed even though the registry has not recorded completion.
7. **Decide on replay:** Ensure idempotency and load control before reprocessing.
8. **Reconcile after retry:** Verify consumer business outcome is correct, publication is completed, and no duplicate data was created.
9. **Fix the root cause:** Publisher code bug, wrong transaction setup, missing registration, incompatible schema, or missing retry policy.
10. **Add a regression test:** Prevent recurrence of the exact failure window encountered.

Do not create **a new event with `UUID.randomUUID()`** to arbitrarily replace a backlogged publication. If you are only redelivering the same business fact, preserve the event identity and determine which consumer actually has not processed it.

## 20. Testing the Event Publication Registry Across Layers

### 20.1. The Publisher Actually Published the Event

Spring Modulith provides `@ApplicationModuleTest` and `PublishedEvents` to verify a module's application events.

~~~java
package com.acme.shop.orders;

import com.acme.shop.orders.events.OrderPlaced;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrdersModuleTest {

    @Autowired
    OrderService orders;

    @Test
    void publishesOrderPlaced(PublishedEvents published) {
        var command = TestOrders.validOrder(); // Project fixture.
        UUID orderId = orders.placeOrder(command);

        assertThat(published.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
                .hasSize(1);
    }
}
~~~

`OrderService` and `TestOrders` must be imported/defined to match the real project. This test verifies **it was published**, but **does not prove** that the publication is persisted or that listeners completed.

### 20.2. Commit and Rollback

Test transaction T1:

- When T1 commits, post-commit listeners are triggered and publications are tracked as configured.
- When T1 rolls back, `AFTER_COMMIT` listeners do not run.
- If business data and publications share the same transaction, those changes roll back together.

In the Spring test framework, tests annotated with `@Transactional` typically roll back at the end. If you wait for an after-commit listener while the test transaction is still open, the listener cannot run yet. Use a real committing transaction or `TestTransaction` appropriately.

### 20.3. Listener Fails After Order Commit

Create a listener that intentionally throws an exception:

1. Create an order and commit successfully.
2. Make notifications fail.
3. Verify the order still exists.
4. Check the registry still holds an incomplete notifications publication.
5. Trigger recovery via the mechanism the application selected.
6. Verify the publication completes after successful processing.

Do not swallow the exception inside the listener and then claim you tested registry failure behavior.

### 20.4. Crash/Restart with Persistent Storage

The most important test for durability:

1. Start the application with a persistent database and persistent registry backend.
2. Create an order and block the listener before completion.
3. Confirm T1 committed and an incomplete publication exists.
4. Stop the test process during this failure window.
5. Restart the application against the same persistent database.
6. Trigger recovery/republication per the configured mechanism.
7. Verify the consumer processes successfully and the publication is recorded as completed.

Use a test environment isolated from production. Avoid crash-testing by shutting down a user-serving system.

### 20.5. Retrying the Same eventId Must Not Create Duplicate Side Effects

Let the consumer write points successfully, then simulate completion not being saved. After replay, verify the ledger/balance does not increase again. For email or external APIs, test idempotency policies, unknown states, and reconciliation against the real API.

### 20.6. Version Upgrade Testing

Save publication fixtures using the serializer active in V1; verify whether V2 can read them back, match the right listener, and complete them. Testing against real persistence is more valuable than deserializing hand-written JSON if the backend uses a different format.

## 21. Comparing the Registry with the Transactional Outbox

Both approaches share the goal of **reducing the risk of losing post-commit work**, though they have different focuses.

| Criterion | Event Publication Registry | Transactional Outbox |
| --- | --- | --- |
| Primary target | Publications of application events to transactional listeners. | Messages intended to be transmitted outward. |
| Coupling to consumer | Tracks publications to Modulith listeners. | Depends on dispatcher/broker/consumer design. |
| Module integration | Supports Spring Modulith's event model. | Often used when publishing messages to external systems. |
| Persistence | Requires a supported backend and proper transaction setup. | Outbox record committed alongside the business record. |
| Recovery | Recovers/republishes incomplete publications. | Dispatcher/CDC reads outbox and retries message delivery. |
| Deduplication | Consumer still needs idempotency. | Consumer also needs idempotency since dispatch can repeat. |

Conceptual manual outbox example:

~~~sql
BEGIN;

INSERT INTO orders(order_id, status)
VALUES (:orderId, 'CREATED');

INSERT INTO outbox_events(
    event_id, event_type, payload, created_at
) VALUES (
    :eventId, 'OrderPlaced', :payload, CURRENT_TIMESTAMP
);

COMMIT;
~~~

A dispatcher reads the outbox after commit and sends it over the chosen integration transport. If the dispatcher sends successfully but stops before marking completion, the message may be sent again.

**Not every application needs both a registry and an outbox.** Choose based on whether consumers are internal or external, durability needs, deployment topology, transactions, and operations. If combining multiple layers, clearly specify which layer owns which tracking/acknowledgement to avoid uncontrolled duplicate emission.

## 22. Common Misconceptions About the Registry's Role

### 22.1. "With the registry, you never lose an event"

False. The publisher might fail to publish, storage could be misconfigured, transactions might not be atomic, or publications could be purged or never recovered. The registry helps **track and support recovery**; it does not fix every bug.

### 22.2. "Every `@EventListener` automatically gets a durable publication"

Do not assume this. The registry ties into the **transactional event publication** mechanism; ordinary synchronous listeners are not by default tracked as durable publications.

### 22.3. "Automatic infinite retries with backoff"

There is no basis to infer a retry schedule, limits, or backoff merely from having the registry. You must select an appropriate recovery mechanism and configure/verify operations.

### 22.4. "Completed means the email was definitely sent exactly once"

No. A network side effect may succeed while the response times out, or a listener may inaccurately report success. Idempotency and downstream reconciliation are still required.

### 22.5. "If loyalty fails, the order rolls back"

Incorrect if the orders transaction already committed and loyalty executes post-commit in a separate transaction. A consumer error must be handled/recovered without retroactively canceling an existing order.

### 22.6. "Just change isolation to SERIALIZABLE"

Isolation protects concurrent data transactions; it **does not automatically make events durably stored**, create recovery, or solve duplicate processing.

### 22.7. "Stored publications will remain readable across every upgrade"

Not by default. Serializer/schema, listener identity, package/class names, and migrations are compatibility constraints.

### 22.8. "The registry replaces a broker or distributed queue"

No. It serves Spring Modulith's publication tracking and does not automatically provide consumer groups, partitions, offsets, or cross-process message delivery.

## 23. Design and Operations Checklist

| Question | What to Confirm |
| --- | --- |
| Does the publisher emit the true business fact? | Event is only published on valid order-creation branches. |
| Is the event emitted in a real transaction? | Verify `@Transactional`, Spring proxies, and commit/rollback tests. |
| Is the listener of a tracked type? | Choose an appropriate transactional listener / `@ApplicationModuleListener`. |
| Does the registry have persistence? | Storage backend is configured, not just assumed from annotations. |
| Do publications and business data share an appropriate commit boundary? | Check data source/transaction manager and failure windows. |
| Do multiple consumers receive one event? | Track completion status per listener. |
| Can consumers tolerate replay? | Idempotency by event/consumer or a true business key. |
| Does real recovery exist? | Trigger mechanism, schedule, retry count, and backoff/limits are verified. |
| Is there handling for permanent failures? | Quarantine/manual remediation instead of infinite retries. |
| Are events still readable after deployment? | Fixture tests from older versions using the real serializer. |
| Is registry data sensitive? | Access control, retention, logging, and safe purging. |
| Is there sufficient observability? | Incomplete count/age, listener errors, attempts, and completion. |
| Are restart/crash scenarios tested? | Use a persistent database and actual recovery. |
| Is there a reconciliation process? | Compare event/consumer outcomes against committed business data. |

## 24. Hands-On Exercise: An Incomplete Publication

### Context

The application has three modules:

- `orders` creates an order and publishes `OrderPlaced(eventId, orderId, occurredAt)`.
- `notifications` receives the event to send a confirmation email.
- `loyalty` receives the same event to award points.

Requirement: **once an order commits, post-processing work must have an auditable trail**, and replaying a publication must not duplicate side effects.

### Implementation Requirements

1. Create an immutable `OrderPlaced` record with a stable `eventId` and `customerId` for the points-awarding workflow.
2. In `OrderService.placeOrder`, use `@Transactional` to save the order and publish the event.
3. Register two `@ApplicationModuleListener` methods in notifications and loyalty, each module owning its own task.
4. Choose a persistence backend supported by your Spring Modulith version; configure the registry and verify publications are stored.
5. When orders commits, let notifications succeed while loyalty throws an exception.
6. Inspect the registry: the notifications publication is completed, and the loyalty publication is incomplete under the configured mechanism.
7. Trigger recovery/republication for the loyalty publication and verify the result.
8. Create a deduplication ledger table keyed by `eventId` or `(consumerName,eventId)`, ensuring points are not awarded twice on replay.
9. Simulate a crash/restart mid-processing, keeping the persistent database across the new run.
10. Change the event schema in a test environment to check compatibility with old publications.
11. Add metrics/logs for `eventId`, listener, publication status, backlog age, and latest error.
12. Reconcile that each consumer processed the event according to business rules, rather than looking solely at committed order status.

### Self-Check Questions

- Why can one `OrderPlaced` create multiple publications?
- Do "publication completed" and "email delivered" mean the same thing across every failure window?
- If the publisher never called `publishEvent`, can the registry reconstruct that event on its own?
- When the process stops after loyalty awards points but before completion is recorded, what mechanism prevents points from being awarded twice?
- Why can writing business data in database A and publications in database B break atomicity?
- If a new version removes an old listener while publications are still pending, what must be done before replaying?
- What different responsibilities do the registry, a transactional outbox, and Kafka solve?

**Remember:** The **Event Publication Registry** helps Spring Modulith **record, track, and support recovery for delivering application events to each transactional listener**. With appropriate persistence and transaction boundaries, it reduces the risk that an order commits while post-processing work silently vanishes. However, actual reliability also depends on publishers emitting the right events, idempotent consumers, schema compatibility, an actively operated recovery mechanism, crash/restart testing, and observability. The registry is a publication-tracking foundation — not a broker, not a distributed transaction, and not an automatic guarantee of exactly-once side effects.
