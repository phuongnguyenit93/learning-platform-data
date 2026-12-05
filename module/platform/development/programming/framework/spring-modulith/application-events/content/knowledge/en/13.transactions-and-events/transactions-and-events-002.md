# Event Publishing Timing in Spring Modulith Transactions

## 1. Why Must Publishing Timing Be Defined?

In a system structured with **Spring Modulith**, the `orders` module can use `ApplicationEventPublisher` to publish `OrderPlaced` so `notifications` or `inventory` can react. Decoupling communication via events reduces direct cross-module calls, yet one question determines correctness:

**When is the event published relative to the business transaction, and when does the listener actually process it?**

Suppose an order creation workflow is:

1. Validate order placement preconditions.
2. Save the order to the database.
3. Publish the `OrderPlaced` event.
4. Commit the order creation transaction.
5. The listener sends a confirmation email.

If the email is sent immediately at step 3 while the commit at step 4 fails, the customer receives an email for an order that does not exist. Changing this to manually "wait until commit completes before calling `publishEvent`" introduces an event-loss window if the process crashes between the commit and the publish call.

Therefore, the topic **"Publishing Timing"** in the **"Transactions and Events"** chapter does not just ask which line calls the API. It encompasses **when publishing happens in the execution flow**, **when data changes become durable**, **the listener's phase**, **how publications are persisted**, and **when side effects are confirmed complete**.

This lesson is within the scope of **SPRING_MODULITH_APPLICATION_EVENTS**: practicing publishers, listeners, post-commit processing, the event publication registry, retries, testing, and observing reliable event delivery in a modular architecture.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish between `publishEvent(...)`, `flush`, database `commit`, and when a listener executes.
- Choose `@EventListener`, `@TransactionalEventListener`, or `@ApplicationModuleListener` based on business goals.
- Explain the `BEFORE_COMMIT`, `AFTER_COMMIT`, `AFTER_ROLLBACK`, and `AFTER_COMPLETION` phases.
- Understand why **publishing inside a transaction and consuming after commit** is usually suitable for inter-module communication.
- Know when a new transaction is needed and when non-database side effects should not run before commit.
- Analyze the failure windows between commit, event delivery, and listener completion.
- Test commits, rollbacks, publishing outside a transaction, retries, and pending publications.

> **Key principle:** "Having called `publishEvent`" does not mean "the database has committed"; "the listener was invoked" also does not mean "the side effect has completed."

## 2. Four Timing Milestones to Distinguish

A single business operation has at least four milestones that must be named clearly:

| Symbol | Milestone | What is guaranteed | What is **not** yet guaranteed |
|---|---|---|---|
| **T1 – Business transition** | Domain/service establishes the change, e.g., creating a valid `Order` | Business rules have been evaluated in memory/current transaction | Data has been durably committed |
| **T2 – Publish call** | `ApplicationEventPublisher.publishEvent(OrderPlaced)` | The event enters Spring's application mechanism; matching listeners can be notified per their semantics | Post-commit listeners have run; the transaction has committed |
| **T3 – Transaction commit** | Transaction manager commits successfully | Changes in that transaction are persisted under database guarantees | All consumers have processed it; external email/API calls have succeeded |
| **T4 – Consumer completion** | Listener and/or downstream work finishes | The step defined as completion has succeeded | Other independent post-processing steps have also completed |

For the **publish in transaction, handle after commit** model, the typical logical sequence is:

```mermaid
sequenceDiagram
    autonumber
    participant C as Caller
    participant O as OrderService
    participant DB as Database / TX
    participant EP as Spring Event Infrastructure
    participant N as Notifications listener
    C->>O: placeOrder(command)
    O->>DB: Begin TX, save order
    O->>EP: publishEvent(OrderPlaced)
    Note over EP,N: AFTER_COMMIT listener has not executed yet
    O->>DB: Commit TX
    alt Commit succeeds
        DB-->>EP: Transaction after-commit callback
        EP-->>N: Deliver event to listener
        N->>N: Process business logic in appropriate context
    else Rollback
        DB-->>EP: Rollback callback
        Note over EP,N: AFTER_COMMIT listener does not execute
    end
    O-->>C: Business result
```

This diagram shows a **conceptual sequence**; response timing, async scheduling, and callbacks may vary depending on annotations, the transaction manager, and executors. With asynchronous listeners, the order-creation operation may return before the listener finishes processing.

### 2.1. The Word "Publish" Can Mean Two Different Actions

In discussions, people often say "publish after commit" to mean **consumers are notified after commit**. In Java code, however, the `publishEvent(...)` call usually sits **before commit**. These two statements only conflict if you fail to distinguish:

- **Publish call:** the publisher hands the event to Spring's infrastructure.
- **Dispatch/handling phase:** the listener actually runs based on transaction conditions.
- **Publication persistence:** if the registry is enabled, recording the pending work using the configured storage mechanism.
- **External delivery:** if a broker or external service is involved, when data actually reaches its destination.

During design reviews, write precisely "call publish inside TX" and "listener runs `AFTER_COMMIT`", instead of just writing "publish after commit".

## 3. Listener Execution Timing Depends on the Annotation

Spring Framework and Spring Modulith support listening mechanisms with distinct characteristics.

| Mechanism | Typical timing | Relationship to publisher transaction | When to use |
|---|---|---|---|
| Synchronous `@EventListener` | When `publishEvent(...)` is called | May run immediately while publisher transaction is open | Internal reactions requiring synchronicity, with no non-rollbackable side effects |
| `@TransactionalEventListener(phase = BEFORE_COMMIT)` | Callback before commit | Transaction has not committed yet; errors can affect commit | Checks/preparation work that must occur in this phase |
| `@TransactionalEventListener(phase = AFTER_COMMIT)` | After successful commit | Cannot roll back the source transaction | Post-processing that should start only once data is committed |
| `@TransactionalEventListener(phase = AFTER_ROLLBACK)` | After rollback | Source data was not committed | Cleanup/observing rollback outcomes as needed |
| `@TransactionalEventListener(phase = AFTER_COMPLETION)` | When transaction finishes, success or failure | Must distinguish outcome if behavior depends on it | Cleanup/recording completion |
| `@ApplicationModuleListener` | Per Modulith semantics: transactional after-commit, async, and separate processing transaction | Suitable for inter-module listeners | Independent processing across business capabilities |

**Default:** `@TransactionalEventListener` uses the `AFTER_COMMIT` phase when no phase is specified. `@EventListener` does **not** automatically wait for database commit.

Typically, `@ApplicationModuleListener` is a meta-annotation for a post-commit transactional listener that runs asynchronously and executes in its own transaction (according to the supported release behavior). Verify the exact version in use before relying on executor/transaction defaults to meet SLAs.

### 3.1. In-Process Application Events Differ from Broker Messages

`ApplicationEventPublisher` is an API for publishing events within the Spring application context. It does not automatically send messages to Kafka/RabbitMQ, is not an event store, and does not automatically make non-database operations atomic.

If an adapter later forwards events to a broker, you must additionally define **when messages are sent to the broker**, **outbox/registry behavior**, broker acknowledgements, and retry mechanisms. Never assume "the Spring event was published so the broker received it" without an explicit integration contract.

## 4. Illustrative Example: Publisher Emits Inside a Transaction

A public event representing the fact that an order has been placed:

```java
// orders/OrderPlaced.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {
    public OrderPlaced {
        if (eventId == null || orderId == null || occurredAt == null) {
            throw new IllegalArgumentException("Required event fields missing");
        }
    }
}
```

The record carries no JPA entities, tokens, or unnecessary customer data. `eventId` helps trace a single fact across redeliveries; `orderId` identifies the related order; `occurredAt` records when the fact was created by convention, **not a global commit ordering guarantee**.

Publisher in the `orders` module:

```java
// orders/internal/OrderService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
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
        // 1. Domain validates command and creates order state.
        Order order = orders.save(Order.place(command));

        // 2. Publish fact INSIDE TX, before TX commits.
        publisher.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                order.id(),
                clock.instant()
        ));

        // 3. Spring TransactionInterceptor proceeds to commit
        //    if the method returns normally and is not marked rollback-only.
        return order.id();
    }
}
```

Types `Order`, `OrderRepository`, and `PlaceOrderCommand` are sample domain types; running this in a real application requires defining them along with a `Clock` bean, transaction manager, and persistence setup. `@Transactional` takes effect only when calls pass through the appropriate AOP/transaction proxy mechanism.

**Key rules for placing the publish call:**

- Do not publish `OrderPlaced` **before** the domain verifies that the order can be created, if the event means "the order has been placed."
- Usually call publish **inside the transaction** after establishing the state change; transactional listeners will fire in their configured phases.
- Do not implicitly treat `OrderPlaced` as `PaymentCaptured` or `StockReserved`. Each fact asserts only what the owning module has actually guaranteed.

### 4.1. Publishing After `save(...)` Is Still Not After Commit

A repository's `save(...)` method may merely place changes into the persistence context or issue partial SQL. Even `saveAndFlush(...)` or `EntityManager.flush()` is **not a commit**: flushing synchronizes SQL to the database within the transaction, yet the transaction can still roll back.

Therefore, calling a synchronous `@EventListener` after `saveAndFlush(...)` does not make sending emails safe. If the final commit fails, external side effects do not disappear automatically.

### 4.2. When an Event Is *Created* Is Also Part of the Domain Contract

An event gets `occurredAt = Instant.now()` right before commit. That is not the exact commit timestamp. If the domain requires per-aggregate ordering, you can include an `orderVersion` consistently managed by the owning module rather than treating timestamps as a strict total order.

An event published inside a transaction but read by a consumer after commit might observe **newer** data than the snapshot at event creation time. If a consumer needs exact values as of the fact's time, the contract may need a minimal snapshot or state version.

## 5. What Happens If You Use a Synchronous `@EventListener`?

A simple listener:

```java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class EagerNotificationListener {

    private final EmailGateway email;

    EagerNotificationListener(EmailGateway email) {
        this.email = email;
    }

    @EventListener
    void on(OrderPlaced event) {
        email.sendOrderReceived(event.orderId());
    }
}
```

`EmailGateway` is merely an illustrative adapter. If the event is published inside the order creation transaction, `on(...)` is invoked synchronously by default when the publisher emits the event (unless a multicaster/async setup is configured differently). This introduces two risks:

1. **Failure after side effect:** The email is sent, then the order commit fails; the customer receives inaccurate information.
2. **Exception propagates to the source transaction:** An email error throwing an exception can cause `placeOrder(...)` to fail and roll back the database transaction, even though order creation does not truly depend on email delivery.

In certain problems, a synchronous listener is intentional and participates in the transaction to preserve an invariant **within the same database**. However, if it is a mandatory core rule required before commit, an explicit synchronous service/domain call may be clearer than an event; do not use events merely to disguise a call stack.

**Avoid using synchronous `@EventListener` for emails, HTTP requests, or external payments** if the business cannot accept side effects occurring before the order transaction commits.

## 6. Post-Commit Processing with `@TransactionalEventListener`

The most direct mechanism to ensure a listener starts only once the transaction has committed is `@TransactionalEventListener`.

```java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class AfterCommitNotificationListener {

    private final NotificationService notifications;

    AfterCommitNotificationListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPlaced event) {
        notifications.scheduleOrderReceived(event.orderId(), event.eventId());
    }
}
```

In this example:

- The publisher calls `publishEvent(...)` while the source transaction is active.
- Spring registers event handling via transaction synchronization.
- Source transaction commits successfully → the post-commit callback triggers.
- Source transaction rolls back → the listener method at `AFTER_COMMIT` **does not run**.
- If no matching transaction exists, the listener normally does not run by default because `fallbackExecution=false`.

**Post-commit does not mean failures disappear.** A listener can still throw an exception, lose its database connection, or the process can shut down before execution. Do not rely solely on a post-commit callback if requirements forbid losing events across restarts/crashes.

### 6.1. Writing Data After Commit Still Requires a New Transaction

An important detail of transaction synchronization: an `AFTER_COMMIT` callback runs after the transaction has committed, yet some transaction resources may still remain bound to the thread until cleanup finishes. A persistence call inside the callback may look like it is joining the old transaction's resources, but **there will be no subsequent commit for that transaction**.

Consequently, when a post-commit listener must **write to the database**, ensure the operation uses an appropriate new transaction. Example of a service that persists a notification job:

```java
package com.example.shop.notifications.internal;

import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
class NotificationService {

    private final NotificationJobRepository jobs;

    NotificationService(NotificationJobRepository jobs) {
        this.jobs = jobs;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void scheduleOrderReceived(UUID orderId, UUID eventId) {
        // insertIfAbsent is a hypothetical API implemented atomically in the DB.
        jobs.insertIfAbsent(orderId, "ORDER_RECEIVED", eventId);
    }
}
```

This matters when using a **plain post-commit `@TransactionalEventListener` that does not establish a new transaction on its own**. If you use Modulith's `@ApplicationModuleListener`, which already provides an independent transaction per the annotation's semantics, do not mechanically add `REQUIRES_NEW` at every layer and create unnecessary extra transactions. Testing actual propagation on the running system provides essential evidence.

### 6.2. Throwing an Exception After Commit: Which Transaction Is Affected?

When a post-commit listener runs synchronously and throws, the exception can surface on the call stack finalizing the commit; the caller may even receive an error. **The already committed data of the original transaction cannot be rolled back simply because the post-commit callback failed.** That is why you must never infer "HTTP returned an exception = order was not created."

With an asynchronous `@ApplicationModuleListener`, errors typically occur on the listener's execution thread rather than the HTTP request's call stack; they must be observed via exception handling, the registry, and monitoring rather than expecting the response to reflect them.

When designing an order creation API, return a reference ID for the recorded state and provide a lookup mechanism if the client is unsure whether the request succeeded, alongside command idempotency when needed.

## 7. Transaction Phases and Their Specific Effects

### 7.1. `BEFORE_COMMIT` – Before Commit, Not Yet a Durable Fact

```java
@TransactionalEventListener(phase = TransactionPhase.BEFORE_COMMIT)
void beforeCommit(OrderPlaced event) {
    // Perform only operations suitable for a transaction preparing to commit.
}
```

Certain preparation logic, checks, or writes **within the same transaction** may be placed in this phase when clearly justified. However:

- Commit has not completed yet; the database can still reject the commit.
- The callback may run while the transaction is preparing to commit, without guaranteeing all resources are durable.
- An exception here can lead to a rollback, depending on the transaction manager and how the exception is thrown.
- It is unsuitable for sending emails/SMS implying the fact has already committed.

If it is a core business condition, consider placing it directly in the domain/service rather than hiding preconditions in an event listener.

### 7.2. `AFTER_COMMIT` – After Successful Commit

```java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void afterCommit(OrderPlaced event) {
    // Start post-processing: email, notification job, analytics...
}
```

This is the appropriate phase for side effects that should happen only after source data has committed. **It does not mean side effects are guaranteed to be delivered**, and new database writes require their own transaction when appropriate.

### 7.3. `AFTER_ROLLBACK` – When the Transaction Rolls Back

```java
@TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
void afterRollback(OrderPlaced event) {
    // Record metrics or cleanup without relying on a committed fact.
}
```

This phase does not turn the event into an "order placed" fact. It can be used to clean up or measure failures of transaction-bound work; it must not send a success notification to the customer. Writing a durable audit record after rollback may require an independent transaction or an appropriate observability mechanism, since the source transaction was rolled back.

### 7.4. `AFTER_COMPLETION` – After Either Commit or Rollback

```java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMPLETION)
void afterCompletion(OrderPlaced event) {
    // General cleanup; the event signature alone does not indicate outcome.
}
```

`AFTER_COMPLETION` executes whenever the transaction terminates, not only on success. Therefore, never use it unconditionally for actions requiring a committed fact. If you need the exact outcome, use the specific phase or a transaction synchronization callback that receives completion status.

### Phase Selection Table

| Business question | Phase/mechanism to consider |
|---|---|
| "Send an email only when the order was saved successfully?" | `AFTER_COMMIT` or `@ApplicationModuleListener` |
| "Update an invariant in the same database before commit?" | Domain/service call inside the transaction; `BEFORE_COMMIT` if a hook is genuinely needed |
| "Clean up resources on rollback?" | `AFTER_ROLLBACK` |
| "Clean up resources regardless of outcome?" | `AFTER_COMPLETION` |
| "Does another module need an immediate result to decide whether to commit?" | Synchronous API/use case; do not arbitrarily move it to async after-commit |
| "Must we recover events if the app crashes after commit?" | Persistent publication registry or appropriate transactional outbox |

## 8. `@ApplicationModuleListener`: Timing and Processing Boundaries

Spring Modulith provides `@ApplicationModuleListener` to support the asynchronous post-commit listener pattern using a separate transaction for the receiving module's work. Example:

```java
// notifications/internal/OrderPlacedListener.java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    private final ConfirmationService confirmations;

    OrderPlacedListener(ConfirmationService confirmations) {
        this.confirmations = confirmations;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        confirmations.schedule(
                event.orderId(), event.eventId()
        );
    }
}
```

This pattern provides:

1. **Publisher retains ownership of the fact:** `orders` does not inject `notifications` services.
2. **Listener does not run for rollbacks:** post-processing requires a committed fact.
3. **Execution decoupling:** the consumer can process asynchronously without blocking the order creation request for long.
4. **Transaction isolation:** write failures in `notifications` do not retroactively turn the committed `orders` transaction into a failure.
5. **Publication tracking support:** when an appropriate registry is configured, processing failures can be tracked for recovery.

**Verify:** asynchronicity follows the application's configured executor/transaction manager and release version; `@ApplicationModuleListener` does not automatically provide infinite retries, guarantee exactly-once delivery, send events to a broker, or replace explicit cross-module business requirement definitions.

### 8.1. Listener Completion Does Not Mean the Whole Workflow Is Complete

If `ConfirmationService.schedule(...)` creates a durable **notification job**, the listener's publication may be considered complete once the job is persisted, even before the delivery worker sends the email. That is a valid contract if the team agrees on the milestones:

- Milestone A: `OrderPlaced` has committed.
- Milestone B: Notifications has recorded the job.
- Milestone C: The email provider has accepted the email.
- Milestone D: The customer reads the email (cannot be inferred from B/C).

Monitoring publication registry metrics alone is not sufficient to infer latency at C or D. Each milestone has its own status and failure path.

### 8.2. Placing Transactions in the Right Layer

A service in the same module may carry `@Transactional` to clarify an independent use case, yet if Modulith's listener already opens its own transaction, a service with `REQUIRED` propagation typically joins that transaction. Avoid sprinkling `REQUIRES_NEW` everywhere. Test job commits, rollbacks when the service throws, and publication completion to understand actual behavior.

## 9. Anti-Pattern: Manually Publishing After the Transactional Method Returns

A common idea is to move `publishEvent` outside the `@Transactional` method:

```java
// Example with a failure window, not a reliable publication pattern.
public UUID placeAndNotify(PlaceOrderCommand command) {
    UUID orderId = transactionalOrderService.placeOrder(command);
    publisher.publishEvent(new OrderPlaced(
            UUID.randomUUID(), orderId, clock.instant()
    ));
    return orderId;
}
```

If `placeOrder(...)` returns and actually commits before control returns, the publisher then calls `publishEvent`. While the event is not sent before commit, this creates a **new failure window**:

```text
1. DB commit succeeds
2. JVM/process terminates or server loses power
3. The publisher.publishEvent(...) line never executes
4. The order exists, but there is no record of downstream work needed
```

Moreover, if the listener is `@TransactionalEventListener` and `publishEvent` is called outside any transaction, the listener may **fail to trigger** by default because `fallbackExecution=false`.

Thus, for **reliable publication**, do not simply move the publish line after the method. The generally appropriate pattern is to **publish inside the source transaction** and let listeners process after commit, combined with a persistent registry/outbox when losing work on application crashes is unacceptable.

### 9.1. Does Manual `TransactionSynchronization.afterCommit()` Solve Everything?

You can register a callback with `TransactionSynchronizationManager` to run code after commit. However, if that callback only calls an external system or an in-memory publisher without a durable work record, the process can still die after commit and before the callback finishes. That is a system-level failure window, not merely a phase-selection bug.

Also recognize that after-commit callbacks can execute before transaction resources have been fully cleaned up. When writing new data, use an appropriate new transaction or let the framework manage the context properly.

Never build a custom "guaranteed after-commit" callback and claim exactly-once semantics without a recovery strategy and idempotency.

## 10. How the Registry Closes the Post-Processing Failure Window

Spring Modulith supports an **event publication registry** to record that an event needs processing by matching listeners. When backed by durable persistence such as JDBC/JPA depending on the release, incomplete publications can be tracked and recovered.

A logical workflow:

```mermaid
flowchart TD
    A["Publisher updates order in TX_A"] --> B["publishEvent(OrderPlaced) in TX_A"]
    B --> C["Record pending publication per configuration"]
    C --> D{"TX_A commits?"}
    D -->|"Rollback"| E["Do not treat fact as committed"]
    D -->|"Commit"| F["AFTER_COMMIT listener is triggered"]
    F --> G{"Listener succeeds?"}
    G -->|"Yes"| H["Mark publication completed"]
    G -->|"No"| I["Publication remains incomplete"]
    I --> J["Observe / classify error / resubmit"]
    J --> F
```

This diagram describes the **logical guarantee goal**; exact record-write timing, schema, serializer, statuses, and resubmission mechanisms must be verified against your Spring Modulith version and configured infrastructure. Do not assume all listeners and all transaction types are tracked identically by the registry.

### 10.1. Limitations of the Registry

The registry does not automatically guarantee:

- Event delivery to an external broker unless the application implements an appropriate adapter/outbox.
- That a listener will never be invoked more than once.
- That side effects such as emails/payments **occur strictly once**.
- Infinite automatic retries or reasonable backoff across every release.
- That old events always deserialize cleanly after package/schema changes.
- That payload data ceases to exist in databases/logs/backups after processing.

The registry solves **recording and detecting incomplete deliveries** according to its configured storage capabilities. Business correctness still requires idempotency, error handling workflows, and testing.

### 10.2. Pre-Commit Publishing and Publication Persistence

If recording the publication can be integrated appropriately with the business transaction, the system reduces the risk of an order committing without a corresponding delivery record. This must be validated with tests covering rollbacks, commits, restarts, legacy data, and the right transaction manager.

If business data writes to database A while publications are stored in database B or broker C, you cannot assume an atomic commit across all three. In that case, consider a **transactional outbox** in the same business database or another reliable coordination model.

## 11. Each Moment Has Its Own Failure Mode

| Scenario | Was `publishEvent` called? | Did source TX commit? | Should `AFTER_COMMIT` listener run? | Recovery approach |
|---|---|---|---|---|
| Validation fails before publishing | No | No valid change | No | Return command error; do not emit false fact |
| Synchronous `@EventListener` throws inside TX | Yes | May roll back | No if rolled back | Fix synchronous handler; review any side effects already performed |
| Database error during commit | Possibly | No | No | Check transaction and database outcome |
| Commit succeeds, process dies before dispatch | Yes | Yes | Must be delivered on recovery if durability is guaranteed | Registry/outbox + resubmission mechanism |
| Post-commit listener encounters DB error | Yes | Yes | Triggered but failed | Retry/resubmit after addressing root cause |
| Side effect occurred, completion not yet marked | Yes | Yes | May be invoked again | Idempotency + reconciliation with external system |
| Published outside a transaction | Yes | No source TX | Not by default for transactional listeners | Add a valid transaction or deliberately evaluate fallback |
| Old publication cannot deserialize | Yes, from prior release | Possibly committed | Cannot be processed | Compatibility migration/upcaster; review before replay |

Analyzing with this table avoids a common mistake: treating a listener error as an order-creation failure, or treating a committed order as proof that "the email was definitely sent."

### 11.1. Preserve Error Signals So Infrastructure Recognizes Failure

If a listener fails to process an event yet catches the exception and exits normally, the publication management mechanism may treat the publication as completed.

```java
// Anti-pattern: turns a real failure into a fake success.
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        confirmations.schedule(event.orderId(), event.eventId());
    } catch (RuntimeException ex) {
        log.warn("Scheduling failed", ex);
        // Does not rethrow and does not record a business failure state.
    }
}
```

When an error needs retrying, allow the exception to propagate or rethrow it after safeguarded logging:

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        confirmations.schedule(event.orderId(), event.eventId());
    } catch (TransientSchedulingException ex) {
        log.warn("schedule-failed eventId={} type=TRANSIENT",
                 event.eventId());
        throw ex;
    }
}
```

The snippets above are fragments of a listener that already has its dependencies and logger. `TransientSchedulingException` is an illustrative application exception.

If "do not send" is a valid business decision (for example, the customer opted out of this notification type), the service can record an intentional skip result and complete normally. **A valid business skip is different from swallowing a transient error**.

## 12. Idempotency Tied to Timing and Multiple Deliveries

An event `OrderPlaced(eventId=A)` can be redelivered due to crashes, timeouts, or resubmission. The same fact can be consumed multiple times; publishing timing does not replace deduplication strategies.

| Goal | Reference key | Meaning |
|---|---|---|
| Each consumer processes each fact at most once per stored state | `(consumerId, eventId)` | Retrying the same event produces no new side effect |
| One confirmation email job per order | `(orderId, notificationType)` | Multiple events can map to the same business task |
| Multiple valid reservations per order | `reservationRequestId` | Do not use only `orderId` if business allows multiple stock holds |
| Calling a payment API | Provider-recognized idempotency key | Prevents creating two transactions for the same request |

Example jobs table:

```sql
CREATE TABLE notification_jobs (
    id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    notification_type VARCHAR(40) NOT NULL,
    source_event_id UUID NOT NULL,
    status VARCHAR(30) NOT NULL,
    CONSTRAINT uq_notification_per_order
        UNIQUE (order_id, notification_type)
);
```

This constraint is suitable **when** business rules require one `ORDER_RECEIVED` email per order. It is not a universal key design for every notification or every event.

### 12.1. The "Sent but Completion Not Recorded" Failure Point

```mermaid
sequenceDiagram
    participant L as Listener
    participant P as External provider
    participant R as Publication registry
    L->>P: Send request with idempotency key
    P-->>L: Provider performed action
    Note over L,R: JVM dies before marking completed
    R-->>L: Resubmit incomplete publication
    L->>P: Repeat same request
    Note over L,P: Provider/consumer must dedup or reconcile
```

This is why **you cannot promise exactly-once side effects** simply because events are processed after commit or a registry exists. If an external API supports idempotency keys, use them and track their expiration windows; otherwise, design reconciliation and accept the practical boundaries.

## 13. How Does Transaction Propagation Affect Events?

Spring's propagation modes can complicate answering "which transaction am I currently in?"

### 13.1. `REQUIRED` – Joining an Existing Transaction

A default `@Transactional` method with `REQUIRED` propagation joins an existing transaction when called in an active transactional context. An event published inside this method binds to the **actual active transaction**, not necessarily one started by that method itself.

If an inner method marks the transaction rollback-only, even if the outer method catches or does not throw an exception, the final commit can still fail/roll back. In that case, `AFTER_COMMIT` listeners do not run.

### 13.2. `REQUIRES_NEW` – Independent Transaction

`REQUIRES_NEW` suspends the current transaction and starts a new one when supported by the transaction manager configuration. If you publish an event inside the new transaction:

- Transactional event listeners bind to that new transaction.
- The new transaction **can commit**, while the outer transaction subsequently rolls back.
- An `OrderPlaced` event emitted from the new transaction may no longer reflect the final outcome of the outer transaction's workflow.

Risk example:

```java
@Transactional
public void checkout() {
    // Outer transaction may roll back.
    paymentService.authorizeWithRequiresNew(...);
    // Later checkout fails; the payment fact already committed independently.
}
```

This can be valid if the system models two independent business facts with proper compensation. Never assume a new transaction "follows" the outer transaction's commit.

### 13.3. Self-Invocation and Proxies

Placing `@Transactional` on a method does not automatically guarantee a transaction if invoked via `this.method()` within the same bean under default proxy mode. When no transaction is active, a default `@TransactionalEventListener` may ignore the event.

Tests must exercise the real application call path rather than instantiating a service directly and calling methods; when needed, use integration tests with the Spring container and transaction manager. Do not work around this by carelessly enabling `fallbackExecution=true`, as that can cause events to execute even without a protecting commit.

## 14. When Listeners Read Data

An event might carry only `orderId`; a post-commit listener then queries data through the `orders` module's public read API. This typically reduces payload size but introduces a **temporal consistency question**.

Example:

1. `OrderPlaced(orderId=O)` is published in TX_A.
2. TX_A commits.
3. Another transaction updates order O.
4. The listener runs later and reads the latest state of O.

The listener is reacting to the `OrderPlaced` fact, yet the data it reads may not be the snapshot at the moment the fact was emitted. This is not necessarily a bug: if the consumer needs **current state**, that approach fits. If the consumer needs **values fixed at T1/T3**, include a minimal snapshot, an aggregate version, or a stable business record preserved by the owner.

Do not confuse `AFTER_COMMIT` with "every consumer sees the exact same data snapshot as of commit time." Isolation levels, replication lag, versioning, and the consumer's own transaction all affect reads.

### 14.1. Read Replicas Can Lag

If a consumer reads from an asynchronous replica, after a commit on the primary, the replica might not have applied the change yet. A post-commit listener may still fail to find the order even though the source transaction committed. You need to:

- Read from a source with appropriate consistency guarantees.
- Accept lag and retry with backoff.
- Or carry a minimal data snapshot in the event, if domain and security rules allow.

Never treat "committed" as synonymous with "readable on every replica."

## 15. Using Events for Cross-Module Workflows: Do Not Confuse Commit with Process Completion

After `OrderPlaced`, `inventory` may need to reserve stock and `payments` process payment. A post-commit event **does not** combine those steps into a single transaction.

Example state machine:

```text
Order: PENDING
  --(StockReserved + PaymentCaptured)--> CONFIRMED
  --(StockReservationRejected)-------> CANCELLED
  --(PaymentFailed)------------------> PAYMENT_FAILED
```

Only when the `CONFIRMED` state is actually established and committed should the `orders` module emit `OrderConfirmed` if that name means "confirmation conditions have been satisfied."

If the UI requires an immediate answer "order is definitely confirmed within the request," an asynchronous multi-event post-commit workflow does not meet that requirement. Change the response contract (e.g., `PENDING` status), or choose appropriate synchronous/transactional coordination with clear error handling.

**Publishing timing is governed by the business truth the event asserts, not by a desire to minimize service calls.**

## 16. Testing Publishing Timing and Listener Phases

Separate tests into three distinct groups:

1. **Publisher contract:** the event is emitted when the domain establishes a valid fact.
2. **Transaction phase:** post-commit listeners run only when the transaction actually commits.
3. **Reliability:** the registry detects incomplete publications, supports replay, and consumers avoid duplicate side effects.

### 16.1. Testing Publishers with Spring Modulith

Spring Modulith provides `@ApplicationModuleTest` and `PublishedEvents` to verify events emitted within a test context.

```java
// Test in a package with access to the OrderService implementation.
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.orders.OrderPlaced;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderPublisherTests {

    @Autowired OrderService orders;
    @Autowired PublishedEvents events;

    @Test
    void publishesOrderPlacedForValidCommand() {
        // Application-defined fixture; not a Modulith API.
        PlaceOrderCommand command = OrderFixtures.validCommand();
        var id = orders.placeOrder(command);

        assertThat(events.ofType(OrderPlaced.class))
                .anySatisfy(event ->
                        assertThat(event.orderId()).isEqualTo(id));
    }
}
```

This test confirms that the publisher **emitted the event**. It does not prove the transaction committed, that post-commit listeners ran, or that the registry durably persisted the publication. `OrderFixtures`, the datasource, and the domain model must be defined in the application.

### 16.2. Testing Commit and Rollback with `TransactionTemplate`

For a **synchronous** listener in the `AFTER_COMMIT` phase, you can use `TransactionTemplate` and a probe in the test context. The structurally complete test example below assumes the application already has a datasource, transaction manager, test starters, and Spring Boot configuration:

```java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import java.util.UUID;
import java.util.concurrent.CopyOnWriteArrayList;
import com.example.shop.orders.OrderPlaced;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
class TransactionPhaseTests {

    @Autowired TransactionTemplate transactions;
    @Autowired ApplicationEventPublisher publisher;
    @Autowired AfterCommitProbe probe;

    @Test
    void receivesOnlySuccessfullyCommittedEvent() {
        probe.clear();

        var committed = new OrderPlaced(
                UUID.randomUUID(), UUID.randomUUID(), Instant.now());

        transactions.executeWithoutResult(status ->
                publisher.publishEvent(committed));

        assertThat(probe.received()).contains(committed);

        probe.clear();

        var rolledBack = new OrderPlaced(
                UUID.randomUUID(), UUID.randomUUID(), Instant.now());

        transactions.executeWithoutResult(status -> {
            publisher.publishEvent(rolledBack);
            status.setRollbackOnly();
        });

        assertThat(probe.received()).doesNotContain(rolledBack);
    }

    @Component
    static class AfterCommitProbe {

        private final CopyOnWriteArrayList<OrderPlaced> events =
                new CopyOnWriteArrayList<>();

        @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
        void record(OrderPlaced event) {
            events.add(event);
        }

        void clear() {
            events.clear();
        }

        java.util.List<OrderPlaced> received() {
            return java.util.List.copyOf(events);
        }
    }
}
```

**Limitation:** The probe uses a **synchronous** `@TransactionalEventListener` to verify the phase; it does not represent the scheduling and completion mechanics of an asynchronous `@ApplicationModuleListener`. This tests phase behavior, not the publication registry or external side effects.

Note that `@SpringBootTest` must pick up the nested `@Component` probe via component scanning or specific test context configuration. If the test context does not register this bean, declare the probe in a `@TestConfiguration` with a matching bean or place the class in a scanned package. Fixture wiring must be verified when integrating into a project.

### 16.3. Be Careful with `@Transactional` on Test Methods

In Spring Test, a `@Transactional` test method typically rolls back upon completion. If a test publishes an event inside the test transaction without actually committing, `AFTER_COMMIT` listeners do not run, leading authors to mistakenly think the annotation is broken.

To test commits, you can:

- Use `TransactionTemplate` as shown in the example.
- Use Spring Test's transaction management utilities such as `TestTransaction` where appropriate.
- Separate the test's transaction from the test method's transaction if needed.

For async listeners, wait on a **business condition with a timeout**, not a fixed `Thread.sleep(...)`. Prove that the listener is registered via the **commit branch** before using the rollback branch as evidence of non-execution.

### 16.4. Testing Publishing Outside a Transaction

Emit an event via `publisher.publishEvent(...)` from a non-transactional method and verify:

- Default `@TransactionalEventListener` does not execute.
- If the team intentionally enabled `fallbackExecution=true`, behavior differs and must be tested separately.
- Synchronous `@EventListener` can still receive the event even without a transaction.

Do not enable fallback solely to "fix a test" if doing so undermines post-commit-only semantics.

### 16.5. Testing Crashes, Registry, and Replay

When reliable event delivery is required, test with the registry persistence starter and a real database:

| Case | Expectation to verify |
|---|---|
| Publisher TX commits and listener succeeds | Publication is marked completed in the registry |
| Publisher TX rolls back | No valid publication is processed as a committed fact |
| Listener throws an exception | Publication is identified as incomplete |
| Resubmit once error is resolved | Listener reprocesses and completes |
| Side effect succeeded but completion failed | Idempotency prevents duplicate business effects |
| Pending event from an older version | Serializer/migration reads it or handles error cleanly |
| Two listeners with different outcomes | Each listener's publication is tracked accurately |

Do not hardcode hypothetical registry APIs; exact capabilities and methods depend on the version/starter. In-memory tests cannot replace restart/crash and transactional persistence tests when the system makes durability guarantees.

## 17. Common Mistakes Regarding Publishing Timing

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Thinking `publishEvent` commits the database | Event API is not a transaction manager | Distinguish publish call from commit |
| Thinking `saveAndFlush` equals commit | Flush can still roll back | Perform irreversible consequences only after commit |
| Using synchronous `@EventListener` to send emails | Email may be sent before rollback | Use a post-commit listener or an appropriate job model |
| Calling publish after the transactional method returns to "be safe" | Creates a crash window between commit and publish | Publish inside TX + durable registry/outbox when needed |
| Using `AFTER_COMPLETION` as `AFTER_COMMIT` | Completion includes rollback | Choose the right phase |
| Writing DB inside `AFTER_COMMIT` callback without a new TX | Source transaction already committed; writes may not commit | Use an appropriate new transaction, or `@ApplicationModuleListener` |
| Overusing `REQUIRES_NEW` | Events commit independently of outer transaction | Choose propagation based on ownership/invariants |
| Publishing outside a transaction while expecting `AFTER_COMMIT` listener to run | Transactional listener lacks synchronization | Ensure a real transaction; use fallback only intentionally |
| Catching exceptions inside a listener and ignoring them | Publication may be falsely marked complete | Rethrow recoverable errors or record explicit business outcome |
| Assuming after-commit provides exactly-once | Crash after side effect still triggers replay | Registry + idempotency + reconciliation |
| Assuming consumers after commit read exact publish-time snapshot | Data may have been updated or replicas may lag | Snapshot/version or explicit consistency policy |
| Enabling async without monitoring queues and errors | Side effects may lag or tasks be rejected | Configure executor, backlog metrics, alerts, and recovery |

## 18. Decision Process for Publishing Timing in a New Use Case

When designing an inter-module event, answer in order:

1. **What fact occurred?** Pick a past-tense name and describe the business state the event asserts.
2. **Who decides the fact?** The module owning the invariants, data, and transaction.
3. **When is the fact valid?** After which validation/state transition inside the transaction?
4. **Where is publish called?** Typically inside the transactional use case right after establishing the fact.
5. **When does the consumer need the outcome?** Can it wait until after commit, or must it run synchronously before returning?
6. **Which phase fits?** `AFTER_COMMIT` for side effects based on persisted data; other phases for explicit purposes.
7. **Does the consumer need its own transaction?** If writing to the database after commit, ensure a real transaction.
8. **What if the process dies after commit?** Enable a durable registry/outbox and SLA-compliant recovery if missed work is unacceptable.
9. **What if the listener runs twice?** Choose a business key/idempotency strategy and reconciliation.
10. **Which tests prove it?** Publisher contract, commit/rollback, no-TX, failure/retry/replay, and publication status.
11. **Which milestones are monitored?** Separate business commit, incomplete publications, listener completion, and external delivery.
12. **Are there security requirements?** Keep event payloads minimal; govern data in the registry, logs, and backups.

### Exercise 1 – Choosing a Phase

For the following four requirements, propose an appropriate phase or mechanism and explain why:

- Send an email once the order is saved successfully.
- Record metrics on rolled-back transactions.
- Check a mandatory invariant before the order is persisted.
- Schedule an analytics job after the business transaction succeeds.

**Hint:** Email and analytics jobs typically fit `AFTER_COMMIT`; rollback metrics can use `AFTER_ROLLBACK`; core invariants belong synchronously in the domain/service rather than relying on an event hook by default.

### Exercise 2 – Timeline Analysis

Given the method:

```java
@Transactional
public void placeOrder(Command command) {
    Order order = repository.save(Order.from(command));
    publisher.publishEvent(new OrderPlaced(
            UUID.randomUUID(), order.id(), Instant.now()
    ));
    performMoreWorkThatMayThrow();
}
```

Analyze the case where `performMoreWorkThatMayThrow()` throws an exception causing a rollback. Compare the behavior of synchronous `@EventListener`, `@TransactionalEventListener(AFTER_COMMIT)`, and `@ApplicationModuleListener`. Which one can cause invalid side effects? Which event might remain in the registry if persistence is configured?

### Exercise 3 – Post-Commit Failure

The order committed, the listener called the email provider and sent successfully, yet the process crashed before recording completion. After restart, the event is resubmitted. Propose:

- An appropriate idempotency key.
- Where to store/check delivery status.
- A test confirming no duplicate emails are generated under the contract.
- A metric to detect stuck publications.

### Exercise 4 – Writing Commit/Rollback Tests

Design two tests for `OrderPlaced` using `TransactionTemplate`:

- Events published in a **committed** transaction are received by a synchronous `AFTER_COMMIT` probe.
- Events published in a **rolled-back** transaction are not received by the probe.

Then add an integration test for an asynchronous `@ApplicationModuleListener` by awaiting a notification job with a timeout. Explain why `PublishedEvents` proves only the publish call.

## 19. Review Checklist

- [ ] Event name describes a fact that the owning module actually established.
- [ ] Publisher sits in the proper use case and transaction boundary.
- [ ] `save`/`flush` is not confused with commit.
- [ ] Synchronous `@EventListener` performs no irreversible side effects before commit unless allowed by business rules.
- [ ] Transactional listener phase matches intent; `AFTER_COMPLETION` is not confused with `AFTER_COMMIT`.
- [ ] Publishing outside a transaction and `fallbackExecution` have been considered.
- [ ] Post-commit listeners write to DB inside a new/appropriate transaction.
- [ ] `REQUIRES_NEW` is not overused to cause unintended independent commits.
- [ ] When durability is needed, a registry/outbox and recovery plan are in place.
- [ ] Retries/idempotency protect side effects on event redelivery.
- [ ] Commit, rollback, listener failure, and legacy/replay events are tested.
- [ ] Incomplete publications, processing latency, and consumer SLAs are monitored.
- [ ] Unnecessary sensitive data is excluded from events, logs, and the registry.

## 20. Summary

**Publishing timing** is part of the communication contract for application events. In Spring Modulith, a common pattern is to **establish the fact and call `ApplicationEventPublisher.publishEvent(...)` inside the source transaction**, then use `@TransactionalEventListener(AFTER_COMMIT)` or `@ApplicationModuleListener` so receiving modules process **after a successful commit**. Clearly distinguish the publish call, transaction commit, listener callback, and side effect completion.

Synchronous `@EventListener` can run before commit; `saveAndFlush` does not replace commit; writing to the database from an after-commit callback requires an appropriate transaction. When the business demands reliable event delivery across crashes and retries, combine a durable registry/outbox, idempotency, commit/rollback tests, and observability. The ultimate goal is not merely firing events "at the right line", but **protecting business truth and module boundaries throughout the entire processing lifecycle**.
