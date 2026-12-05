# Commits and Rollbacks When Using Application Events in Spring Modulith

## 1. Why Do Commits and Rollbacks Determine Event Correctness?

In a Spring Modulith system, an application event is typically published when a module completes a business action. For example, the `orders` module confirms an order and publishes `OrderConfirmed` so `notifications` sends a notification, `reporting` updates metrics, and `loyalty` awards points.

Problems arise when an event is published **inside an uncommitted transaction**. If the transaction later rolls back yet a listener already sent an email or called an external service, the customer may receive a notification for an order that was never actually confirmed.

Conversely, if you wait for the database to commit and only then publish an event via an unpersisted operation, the process can crash in between: the order is confirmed, yet listeners never receive the notification.

That is why the lesson **Commits and Rollbacks**, in the **Transactions and Events** chapter of the `SPRING_MODULITH_APPLICATION_EVENTS` module, must tightly couple event publishing and listening to **transaction boundaries**, **dispatch methods**, the **event publication registry**, **retries**, **testing**, and **observability**. The overall goal is inter-module communication through application events without creating direct coupling or distorting business truth.

### 1.1. Running Scenario

~~~text
Client: POST /orders/{orderId}/confirm
           |
           v
    orders.confirm(orderId)
           |
           +-- BEGIN TRANSACTION
           +-- Validate confirmation conditions
           +-- Transition Order state to CONFIRMED
           +-- publishEvent(OrderConfirmed)
           +-- COMMIT or ROLLBACK
                       |
              When COMMIT succeeds
                       v
              notifications listener
              reporting listener
              loyalty listener
~~~

In this model, we need to answer:

1. Does `publishEvent(...)` commit the database?
2. Can a listener execute **before commit**?
3. On rollback, which listeners are invoked or skipped?
4. If commit succeeds but a listener fails, can the order be rolled back?
5. How are publications recorded and replayed after an application shutdown?
6. If the same event is reprocessed, how do we avoid sending duplicate emails or awarding points twice?

**Core mindset:** the fact that an event was *published* does not prove the transaction *committed*, and a committed transaction does not prove all listeners *completed*.

## 2. Three Boundaries to Distinguish

| Boundary | Content | Responsible party |
| --- | --- | --- |
| **Source transaction** | Business state update and source data persistence | Publishing module, e.g. `orders` |
| **Dispatch and publication** | Selecting listeners, scheduling execution, tracking progress if a registry is enabled | Spring event infrastructure and Spring Modulith |
| **Listener transaction or side effect** | Updating receiving module's data, sending emails, or forwarding messages to a broker | Receiving module/handler |

A database transaction protects only the resources participating in the **corresponding transaction manager**. It does not automatically cover:

- An HTTP request to a partner system.
- An email provider accepting or delivering an email.
- A transaction in an external system's database.
- An asynchronous thread executing after commit.
- A Kafka consumer having processed a message.

With the same database and transaction manager, synchronous operations participating in the source transaction **can** commit or roll back together; however, that is a transaction design choice, not an inherent property of every listener.

### 2.1. Logical Sequence Diagram

~~~mermaid
sequenceDiagram
    participant API as HTTP API
    participant Orders as orders service
    participant DB as Business DB
    participant Pub as ApplicationEventPublisher
    participant Listener as AFTER_COMMIT listener

    API->>Orders: confirm(orderId)
    Orders->>DB: BEGIN
    Orders->>DB: UPDATE Order
    Orders->>Pub: publishEvent(OrderConfirmed)
    Note over Pub,Listener: Register handling per transaction phase
    Orders->>DB: COMMIT
    alt Commit succeeds
        DB-->>Orders: committed
        Pub-->>Listener: Run AFTER_COMMIT listener
        Listener->>Listener: Downstream work
    else Rollback
        DB-->>Orders: rolled back
        Note over Pub,Listener: AFTER_COMMIT is not executed
    end
    Orders-->>API: Result per API contract
~~~

This diagram illustrates the logical transaction event flow without prescribing response timing relative to an asynchronous listener. With a synchronous post-commit callback, the request may still be waiting; with an async listener, work may run after the response has been returned.

## 3. Default `@EventListener`: Invoking Listeners Does Not Wait for Commit

Spring Framework provides `ApplicationEventPublisher` and `@EventListener`. With the default synchronous event multicaster, an `@EventListener` runs **immediately when the publisher emits the event**, typically on the same thread and inside the source transaction.

### 3.1. Immutable Event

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

### 3.2. Publisher Inside a Transaction

~~~java
package com.example.shop.orders.internal;

import com.example.shop.orders.events.OrderConfirmed;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderManagement {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    OrderManagement(OrderRepository orders,
                    ApplicationEventPublisher publisher,
                    Clock clock) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        var order = orders.findById(orderId).orElseThrow();
        order.requireCanConfirm();
        order.confirm();

        publisher.publishEvent(new OrderConfirmed(
            UUID.randomUUID(), orderId, clock.instant()
        ));
    }
}
~~~

`OrderRepository`, the `Order` aggregate, and the `Clock` bean are hypothetical components. When using JPA, changes on managed entities are flushed/committed via the persistence context; with other mechanisms, an explicit repository save may be required.

### 3.3. A Synchronous Listener Can Run Before Commit

~~~java
package com.example.shop.orders.internal.audit;

import com.example.shop.orders.events.OrderConfirmed;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderAuditListener {

    private final OrderAuditRepository audits;

    OrderAuditListener(OrderAuditRepository audits) {
        this.audits = audits;
    }

    @EventListener
    void on(OrderConfirmed event) {
        audits.appendConfirmation(
            event.eventId(), event.orderId()
        );
    }
}
~~~

If the synchronous listener participates in the **same database transaction** and uses the appropriate transaction manager, the audit write can roll back together with the order. That is an intentional design choice when auditing is part of the source transaction.

However, if `audits.appendConfirmation(...)` were replaced with an email-sending call, the email **cannot be recalled automatically when the database rolls back**. That is a side effect outside transaction boundaries.

### 3.4. Exceptions from Synchronous Listeners Affect the Publisher

When the multicaster executes synchronous listeners, an unhandled exception can propagate back through `publishEvent(...)`. If that exception causes the `@Transactional` method to exit with a rollback-triggering error, the source transaction rolls back according to Spring's transaction rules.

~~~java
@EventListener
void on(OrderConfirmed event) {
    if (auditStorageUnavailable()) {
        throw new IllegalStateException("Audit storage unavailable");
    }
}
~~~

Here `IllegalStateException` is a runtime exception, which generally triggers a rollback under default rollback rules. However, never generalize that **every exception** causes a rollback:

- Default rules typically roll back on `RuntimeException` and `Error`.
- Checked exceptions may not trigger a rollback by default; `rollbackFor` or equivalent rules can be configured.
- If an exception is caught and swallowed without marking rollback-only, the transaction may still commit.
- Spring's proxy/transaction interceptor must actually be applied.
- Calls to other resources may have their own error semantics.

Therefore, a synchronous listener can influence rollback decisions, yet **you should not hide critical business invariants behind a hard-to-trace list of listeners**.

## 4. `@TransactionalEventListener`: Binding Listeners to Transaction Outcomes

When a listener must perform work only if the source transaction reaches a specific outcome, use Spring Framework's `@TransactionalEventListener`.

| Transaction phase | Timing | When is it suitable? |
| --- | --- | --- |
| `BEFORE_COMMIT` | Before the source transaction commits | Final checks or intentional operations that must complete prior to commit |
| `AFTER_COMMIT` | After the source transaction commits successfully | Notifications, projections, or consequences valid only once business changes committed |
| `AFTER_ROLLBACK` | After the transaction rolls back | Cleanup/observability or compensating actions suited to a failed transaction |
| `AFTER_COMPLETION` | After the transaction ends, regardless of commit or rollback | Resource cleanup or instrumentation with outcome-independent semantics |

**`AFTER_COMMIT` is the default phase** when using `@TransactionalEventListener` without specifying `phase`.

### 4.1. Why Is `AFTER_COMMIT` Safer for Emails?

~~~java
package com.example.shop.notifications.internal;

import com.example.shop.orders.events.OrderConfirmed;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class ConfirmationNotificationListener {

    private final ConfirmationEmailSender sender;

    ConfirmationNotificationListener(ConfirmationEmailSender sender) {
        this.sender = sender;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderConfirmed event) {
        sender.sendConfirmation(event.eventId(), event.orderId());
    }
}
~~~

With a valid source transaction:

- If commit succeeds, the post-commit callback executes.
- If rollback occurs, the `AFTER_COMMIT` listener method does not execute.
- Failure in the post-commit callback **cannot revert an already committed source transaction back to rolled-back state**.

Still, `@TransactionalEventListener` does **not provide a durable queue by default**. If the application dies before the callback finishes, work can be lost without a registry or appropriate publication persistence mechanism.

### 4.2. `AFTER_COMMIT` Is Not Automatically Asynchronous

A standard `@TransactionalEventListener(AFTER_COMMIT)` listener can still run on the thread finalizing the transaction, so slow work can affect response latency. **After commit** describes *when*, whereas **async** describes *where/how* it executes.

To decouple execution time, combine an async executor appropriate for your Spring version/annotations or use Spring Modulith's `@ApplicationModuleListener`. When switching to async, you must manage separate transactions, exceptions, context propagation, and recovery.

### 4.3. What Happens When There Is No Transaction?

By default, `@TransactionalEventListener` processes events only when an appropriate transaction exists; if the publisher emits the event **outside a transaction**, the listener normally **will not be invoked**, unless `fallbackExecution = true` is configured.

~~~java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT,
    fallbackExecution = true
)
void on(OrderConfirmed event) {
    // Can be invoked even if publishEvent runs outside a transaction.
}
~~~

**Warning:** When falling back, there is no source commit to wait for. Enable fallback only when non-transactional behavior is explicitly defined and valid; never use it to mask a bug in a service that was supposed to be `@Transactional`.

## 5. `BEFORE_COMMIT`: Being About to Commit Does Not Guarantee Success

A `BEFORE_COMMIT` listener can be used when performing a final step inside the transaction before commit. Yet after that callback runs, commit can still fail due to database constraints, optimistic locking, integrity violations, or storage infrastructure issues.

~~~java
@TransactionalEventListener(phase = TransactionPhase.BEFORE_COMMIT)
void verifyRequiredAudit(OrderConfirmed event) {
    auditPolicy.check(event.orderId());
}
~~~

**Notes:**

1. Business logic must not assume `BEFORE_COMMIT` means **already committed**.
2. Exceptions from a pre-commit callback can prevent commit, depending on transaction handling.
3. If the callback calls an external system and the database subsequently rolls back, that external side effect is not undone.
4. Core aggregate invariants should live in the aggregate/service for readability and testability; do not abuse listeners as a hidden validation mechanism.

### 5.1. Flush Differs from Commit

In JPA, `flush()` pushes changes from the persistence context to the database within the current transaction, but **it does not commit the transaction**. An event emitted after `saveAndFlush(...)` can still belong to a transaction that later rolls back.

~~~java
@Transactional
public void confirm(UUID orderId) {
    var order = orders.findById(orderId).orElseThrow();
    order.confirm();
    orders.saveAndFlush(order);
    publisher.publishEvent(new OrderConfirmed(
        UUID.randomUUID(), orderId, clock.instant()
    ));
    // A subsequent RuntimeException can still cause a rollback.
}
~~~

This snippet illustrates a Spring Data JPA-style repository, not a recommendation to flush before every event publication. When listeners must react **only after the transaction commits**, choose `AFTER_COMMIT` rather than using `flush()` as a sign of success.

## 6. `AFTER_COMMIT`: New Database Writes Require a New Transaction

An important trap in Spring transaction synchronization: when an `AFTER_COMMIT` callback runs, the source transaction has already committed, yet **some transaction resources may still remain bound to the thread**.

If a listener writes to the database via a repository without **opening a new transaction**, that operation will not necessarily commit as the author expects. Therefore, when the receiving module needs to modify data after commit, explicitly establish a **new write transaction**.

### 6.1. Example: Updating a Projection After Commit

~~~java
package com.example.shop.reporting.internal;

import com.example.shop.orders.events.OrderConfirmed;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class SalesProjectionListener {

    private final SalesProjectionWriter writer;

    SalesProjectionListener(SalesProjectionWriter writer) {
        this.writer = writer;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderConfirmed event) {
        writer.updateFor(event);
    }
}
~~~

Separate the DB write into another Spring bean:

~~~java
package com.example.shop.reporting.internal;

import com.example.shop.orders.events.OrderConfirmed;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
class SalesProjectionWriter {

    private final SalesProjectionRepository projections;

    SalesProjectionWriter(SalesProjectionRepository projections) {
        this.projections = projections;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void updateFor(OrderConfirmed event) {
        projections.applyIdempotently(
            event.eventId(),
            event.orderId()
        );
    }
}
~~~

`applyIdempotently(...)` is a project-defined method, not a generated Spring Data API. It must guard against duplicate processing in case the listener retries.

Technical note: `writer.updateFor(...)` calls **another Spring bean** so the transaction proxy can apply `REQUIRES_NEW`. Calling a `@Transactional` method via `this.method()` within the same bean under standard proxy mode may bypass the transaction interceptor.

### 6.2. Why Separate the Source Transaction and the Listener Transaction?

~~~mermaid
sequenceDiagram
    participant O as orders
    participant DB as Database
    participant L as reporting listener
    participant W as SalesProjectionWriter

    O->>DB: BEGIN TX1
    O->>DB: Update Order
    O->>O: publish OrderConfirmed
    O->>DB: COMMIT TX1
    DB-->>O: committed
    O-->>L: AFTER_COMMIT callback
    L->>W: updateFor(event)
    W->>DB: BEGIN TX2 (REQUIRES_NEW)
    W->>DB: Update projection
    W->>DB: COMMIT TX2
    W-->>L: success
~~~

**TX1 and TX2 are not one atomic transaction.** If TX1 succeeds and TX2 fails, the order remains confirmed; the projection must retry or be rebuilt according to the chosen reliability level.

### 6.3. `REQUIRES_NEW` Differs from "Reusing the Old Transaction"

`Propagation.REQUIRES_NEW` requests an independent transaction separate from any existing one. It does not extend the source transaction; the receiving module's data commits or rolls back **according to the new transaction**. When multiple listeners handle the event, each listener can have its own outcome.

Opening a new transaction does not solve every failure on its own: "TX2 committed, yet the publication was not marked complete" can still occur, so idempotency on resubmission remains necessary.

## 7. When Are `AFTER_ROLLBACK` and `AFTER_COMPLETION` Used?

Not every reaction to an event concerns success alone. Spring allows handling different transaction termination branches, but you must distinguish **observing failure** from **compensating business actions already executed in external systems**.

### 7.1. `AFTER_ROLLBACK` for Recording Failure Outcomes

~~~java
package com.example.shop.orders.internal;

import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class OrderRollbackObserver {

    private final OrderFailureMetrics metrics;

    OrderRollbackObserver(OrderFailureMetrics metrics) {
        this.metrics = metrics;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
    void on(OrderConfirmationAttempted event) {
        metrics.incrementRollback(event.orderId());
    }
}
~~~

`OrderConfirmationAttempted` and `OrderFailureMetrics` are application-defined contracts/components. If `OrderConfirmed` represents an accomplished fact, publishing it and handling it in `AFTER_ROLLBACK` creates semantic confusion. For observing a **confirmation attempt**, name the event to reflect what actually occurred (such as `OrderConfirmationAttempted`) or use dedicated transaction instrumentation.

In-memory metrics or telemetry might not need a new database transaction; if a rollback callback must **persist a durable database record**, open an appropriate new transaction since the source transaction rolled back.

### 7.2. `AFTER_COMPLETION` Does Not Automatically Distinguish Success vs. Failure

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMPLETION)
void clearRequestScopedCache(OrderConfirmationAttempted event) {
    cacheCleaner.clearLocalReference(event.orderId());
}
~~~

This suits cleanup tasks appropriate **regardless of outcome**. Never use `AFTER_COMPLETION` to send an "order confirmed" notification when rolled-back transactions also enter this branch.

### 7.3. Rollback Does Not Undo Non-Database Side Effects

Example:

~~~text
BEGIN TRANSACTION
  UPDATE orders ...
  CALL paymentProvider.charge(...)
  then a DB constraint fails
ROLLBACK TRANSACTION
~~~

The `orders` database rolls back, yet the payment provider may **have already charged the customer**. If the design requires compensation, you need a workflow that checks the external transaction outcome, issues a refund or reconciles, with its own state and retries. Never assume an `AFTER_ROLLBACK` callback can automatically "reverse" external calls.

In distributed workflows, *compensation* is typically **a new business action** that itself can fail and require recovery, not an atomic rollback of the original database.

## 8. `@ApplicationModuleListener`: Post-Commit, Async, and Dedicated Transaction

Spring Modulith provides `@ApplicationModuleListener` to simplify writing transactional application event listeners for modules. This annotation combines the intent of **post-commit execution**, **asynchrony**, and a **separate transaction** for the listener according to Spring Modulith's infrastructure and version in use.

~~~java
package com.example.shop.loyalty.internal;

import com.example.shop.orders.events.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class LoyaltyOrderListener {

    private final LoyaltyPointsService points;

    LoyaltyOrderListener(LoyaltyPointsService points) {
        this.points = points;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        points.awardForConfirmedOrder(
            event.eventId(),
            event.orderId()
        );
    }
}
~~~

`LoyaltyPointsService` is an internal service of `loyalty` that must implement idempotent logic. The `OrderConfirmed` event must be a contract exposed by the `orders` module (public API package or named interface) so other modules are permitted to reference it.

### 8.1. Differences When a Listener Fails

| Listener | Execution timing | How can errors impact the flow? |
| --- | --- | --- |
| Synchronous `@EventListener` | In the publish path, usually before commit | Errors can propagate to the publisher and trigger source rollback |
| `@TransactionalEventListener(AFTER_COMMIT)` | After commit; not async by default | Cannot roll back committed source transaction; can affect error response if synchronous callback throws |
| `@ApplicationModuleListener` | Post-commit, async, own processing transaction | Source already committed; listener errors must be observed and recovered appropriately |

Specifically, **do not claim every post-commit exception is completely invisible to HTTP callers**. If the callback runs synchronously while finalizing the transaction, an exception can affect the HTTP response even though the database data already committed. The crucial fact is that **a committed transaction cannot be rolled back by that exception**.

### 8.2. Async Does Not Automatically Carry Over the Source Transaction

An asynchronous thread does not automatically inherit the imperative transaction of the event-publishing thread. The listener must create its own transaction when writing to the database; `ThreadLocal` values such as MDC, security context, or tenant context should likewise not be assumed to propagate automatically.

Do not pass mutable JPA entities through events expecting to access lazy fields after commit. Pass IDs or required immutable snapshots, then open an appropriate query transaction inside the receiving module.

### 8.3. Spring Modulith Does Not Replace Invariant Design

If reserving stock is a mandatory prerequisite before confirming an order, do not emit `OrderConfirmed` and then let a post-commit listener decide whether stock was sufficient. That synchronous rule must be enforced in the source business flow, or the workflow should be modeled as an explicit state machine—for example, `PENDING_RESERVATION` before becoming `CONFIRMED`.

## 9. Spring Transaction Propagation: Impact on Events

Understanding `@Transactional` on the event-publishing service helps avoid false deductions about commits and rollbacks.

### 9.1. `REQUIRED` Joins an Existing Transaction

`Propagation.REQUIRED` is usually the default. When a method is called within an existing transaction, it can participate in the **same physical transaction**.

~~~java
@Transactional
public void checkout(UUID orderId) {
    orders.confirm(orderId); // Joins existing TX if using REQUIRED.
    billing.prepareInternalInvoice(orderId);
}
~~~

If `orders.confirm(...)` publishes `OrderConfirmed`, an `AFTER_COMMIT` listener **does not necessarily run when `confirm` returns**. It waits for the outer transaction wrapping `checkout(...)` to finish. If `billing.prepareInternalInvoice(...)` fails and the outer transaction rolls back, the `AFTER_COMMIT` callback will not run.

### 9.2. `REQUIRES_NEW` Creates an Independent Commit Point

A `REQUIRES_NEW` method can commit independently while the outer transaction continues.

~~~text
TX1 checkout begins
  |
  +-- TX2 (REQUIRES_NEW) writes data / publishes event
  |       |
  |       +-- TX2 COMMIT -> TX2's AFTER_COMMIT listeners may run
  |
  +-- TX1 continues, then ROLLBACK
~~~

Consequently, an event from TX2 may be processed even if TX1 later rolls back. This is **not a Spring bug**, but the consequence of choosing an independent transaction. If a business fact is true only after the entire checkout succeeds, do not emit that event from an inner transaction that commits early without a matching business boundary.

### 9.3. `NESTED`/Savepoints Do Not Mean an Independent New Transaction

`Propagation.NESTED`, when supported by the transaction manager, typically uses savepoints within a physical transaction. Rolling back to a savepoint versus rolling back the entire transaction has different semantics from `REQUIRES_NEW`.

Do not assume a transactional event listener gets an "independent `AFTER_COMMIT` for a savepoint" like a standalone transaction. Check your Spring version/transaction manager support and choose an explicit design if business logic requires separate commit milestones.

### 9.4. Marking Rollback-Only and `UnexpectedRollbackException`

A method joining an existing transaction can mark it rollback-only. Even if outer code catches the exception and continues, the transaction ultimately cannot commit. When the outer method tries to commit, Spring may throw `UnexpectedRollbackException` to prevent the caller from believing the commit succeeded.

An event emitted inside that transaction **does not become a committed fact**. For `AFTER_COMMIT` listeners, the callback does not run on this rollback outcome.

### 9.5. `@Transactional` Through Spring Proxies

If a service calls its own `@Transactional` method via `this.otherMethod()` under default AOP proxy mode, the interceptor may not apply. Example:

~~~java
@Service
class OrderService {

    void confirmFromBatch(UUID id) {
        confirm(id); // Self-invocation, likely bypasses proxy.
    }

    @Transactional
    public void confirm(UUID id) {
        // May lack a transaction when called as above.
    }
}
~~~

If an event is handled only by a `@TransactionalEventListener` when a transaction is active, a self-invocation bug can prevent the listener from **ever running**. Verify actual transactional entry points, extract separate service beans where appropriate, or use `TransactionTemplate` when explicit control is needed.

## 10. The Event Publication Registry Connects the Source Transaction to Listeners

The hard problem is not only picking `AFTER_COMMIT`, but also **what happens if the application crashes right after commit**.

Spring Modulith provides an **event publication registry** to record publications destined for transactional listeners and track completion. When configured with a durable backend compatible with the source transaction, the registry identifies incomplete publications for policy-driven recovery/resubmission.

### 10.1. One Event, Multiple Publications

~~~text
OrderConfirmed E-123
   |
   +-- publication P1 -> notifications listener
   |
   +-- publication P2 -> reporting listener
   |
   +-- publication P3 -> loyalty listener
~~~

If `notifications` completes while `reporting` fails, publication P1 can be marked completed while P2 remains pending. The registry tracks **each listener's responsibility**, rather than just one global "event done" flag.

### 10.2. Commit and Rollback with a Persistent Registry

~~~mermaid
flowchart TD
    A[BEGIN orders transaction] --> B[Update Order state]
    B --> C[Publish OrderConfirmed]
    C --> D[Registry writes managed publications]
    D --> E{Source TX commits?}
    E -->|No| F[ROLLBACK data and publication in same transaction]
    E -->|Yes| G[COMMIT data and publication]
    G --> H[Listener processes post-commit]
    H --> I{Succeeded?}
    I -->|Yes| J[Mark publication completed]
    I -->|No| K[Publication needs inspection / resubmit]
    K --> H
~~~

This diagram illustrates the principle when **the registry backend genuinely participates in the appropriate source transaction**. Never assume every backend/storage engine and every configuration automatically shares such an atomic transaction.

### 10.3. The Registry Does Not Automatically Make Every Listener Durable

This mechanism applies to transactional event listeners managed by Spring Modulith according to version and configuration. A plain synchronous Spring `@EventListener` does not turn into a durable message queue merely by adding a registry dependency.

For reliable deployment, verify:

- Which Spring Modulith version is the project using?
- Is the publication registry backend configured as JDBC, JPA, MongoDB, or another supported store?
- Does the transaction manager coordinate **both business writes and publication writes**?
- Can the serializer deserialize stored events across future deployments?
- Which listeners are tracked by the registry?
- How are restart, retry, and resubmission policies triggered and operated?

### 10.4. When Is a Publication Considered Completed?

When a listener completes normally according to the tracking mechanism's semantics, the corresponding publication can be marked completed.

**Do not swallow exceptions from mandatory tasks:**

~~~java
@ApplicationModuleListener
void on(OrderConfirmed event) {
    try {
        points.awardForConfirmedOrder(
            event.eventId(), event.orderId()
        );
    } catch (RuntimeException ex) {
        log.error("Award points failed", ex);
        // Wrong if it returns normally when points were not awarded.
    }
}
~~~

If a retryable error is caught and ignored, the framework may assume the listener succeeded and mark the publication completed even though the business outcome was not achieved. The proper approach is to rethrow the error after contextual logging, or transition to an explicit failure-tracking workflow.

~~~java
@ApplicationModuleListener
void on(OrderConfirmed event) {
    try {
        points.awardForConfirmedOrder(
            event.eventId(), event.orderId()
        );
    } catch (RuntimeException ex) {
        log.error(
            "Could not award points, eventId={}",
            event.eventId(),
            ex
        );
        throw ex;
    }
}
~~~

Avoid calling a manual "mark completed" API unless you have precisely verified the publication/target and success contract. For standard managed listeners, letting the framework observe the processing outcome is preferable.

## 11. Failure Windows Between Commit, Side Effects, and Completion

A system can fail at **any** interval:

| Failure point | Business status | Risk | Design needed |
| --- | --- | --- | --- |
| Before source transaction commits | Data not committed | Synchronous listener already called external system too early | Post-commit for side effects or compensation model |
| Source TX rolls back | Order not confirmed | Event was already emitted in memory | Do not treat `publishEvent` as proof of commit |
| After commit but before listener invocation | Order confirmed | Work lost if events live only in RAM | Durable registry/outbox |
| While listener writes to DB | Source order committed | Receiving module can roll back independently | Explicit listener transaction, retries |
| Side effect succeeded but completion not recorded | Source order committed, task likely occurred | Retries cause duplicates | Idempotency/deduplication |
| Publication completed but broker consumer has not processed | Producer delivered per adapter semantics | Downstream lag or failure | Consumer ACK/offset/monitoring |
| Old event resubmitted after newer event | Aggregate state may have advanced | Out-of-order application | Versioning/state machine/ordering |

### 11.1. The Hardest Crash-Window Diagram

~~~mermaid
sequenceDiagram
    participant Reg as Registry
    participant L as Loyalty listener
    participant DB as Loyalty DB

    Reg-->>L: Deliver OrderConfirmed E-123
    L->>DB: BEGIN TX2
    L->>DB: Award points and record eventId
    L->>DB: COMMIT TX2
    Note over L,Reg: Process crashes before marking completed
    Reg->>Reg: Publication remains incomplete
    Reg-->>L: Resubmit E-123
    L->>DB: Check whether eventId was processed
    DB-->>L: Already present, skip awarding points
    L-->>Reg: Success
    Reg->>Reg: Mark completed
~~~

This scenario demonstrates that **durability and processing exactly once are not the same problem**. The registry detects work that needs recovery; the listener must tolerate receiving the same event again.

## 12. Retries and Idempotency After Commit

### 12.1. Why Can Retries Never Be Eliminated Completely?

A listener may time out calling an external system. A timeout does not tell you whether the operation failed or actually succeeded with a lost response. Retrying may execute the operation twice.

Never promise end-to-end `exactly-once` simply because an event registry or a transactional broker is used. Across the source transaction, listener, destination database, and external providers, independent failure points still exist.

### 12.2. Using `eventId` to Prevent Duplicate Processing

Example table recording applied events in the `loyalty` database:

~~~sql
CREATE TABLE loyalty_processed_events (
    event_id VARCHAR(36) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
~~~

Pseudocode inside the receiving module's transaction:

~~~text
on OrderConfirmed(event):
    BEGIN TX loyalty
      INSERT event.eventId into loyalty_processed_events
      if unique conflict occurs:
          do not award points again
      if new insert succeeds:
          award points for orderId per loyalty policy
    COMMIT TX loyalty
    finish listener
~~~

**Crucial point:** recording the `eventId` marker and updating points must be coordinated within the **same local transaction** whenever feasible. If you check existence and update outside a transaction, two workers can concurrently see "not yet processed" and award points twice.

For emails or external payment providers, a local DB transaction does not protect API calls already made. You need provider-supported idempotency keys, reconcilable delivery states, or appropriate compensation workflows.

### 12.3. Do Not Generate a New `eventId` on Resubmit

**Resubmission** means redelivering the publication of an **existing event**. Generating a new `UUID.randomUUID()` for the same task on retry causes consumers to treat it as a brand-new event and breaks deduplication.

An order can legitimately emit multiple events over time; avoid using `orderId` as a universal substitute for `eventId`. Pick the idempotency key matching business semantics: the same `eventId`, or a unique business key such as "at most one confirmation point award per order."

### 12.4. Late-Arriving Messages and Ordering

After rollbacks, retries, or restarts, an older publication may be processed **after a newer event**. If a consumer maintains state:

- Use `aggregateVersion` or a meaningful sequence if stale events must be detected.
- Apply optimistic locking or compare-and-set on concurrent updates.
- Do not treat event or publication timestamps as a global total order.
- If strict step-by-step ordering is required, design a validated buffer/state machine or keyed dispatcher.

The registry tracks publications; it is **not implicitly** a workflow engine or a global FIFO queue.

## 13. Dual Writes and Differences from a Transactional Outbox

Even when a producer waits for commit before sending a message to a broker, the **dual write** problem still exists:

~~~text
BEGIN TX database
  UPDATE orders ...
COMMIT TX database

send Kafka message
~~~

If the application crashes right after `COMMIT` and before sending to Kafka, the message may never reach the broker. If it sends **before commit**, the broker may receive a message for a transaction that later rolls back.

### 13.1. What Does the Registry Solve?

With appropriate externalization, Spring Modulith's event publication registry can persist the **delivery obligation** inside the source transaction, then track whether the adapter succeeds in forwarding it. When sending fails, incomplete publications can be inspected and resubmitted under the configured mechanism/policy.

### 13.2. How Does a Dedicated Outbox Differ?

A **transactional outbox** stores a message/outbox record in the same source transaction, and an independent dispatcher reads and forwards messages to the broker with retries, claiming, multi-instance coordination, and other operational features. Actual guarantees depend on the implementation.

| Characteristic | Event publication registry + transactional listener | Dedicated outbox |
| --- | --- | --- |
| Tracks publications tied to source transaction | Yes, when backend is configured properly | Yes, by outbox design |
| Records processing per listener/target | Core focus of the registry | Depends on outbox data model |
| Recovery after send failure | Can support resubmission | Usually includes dispatcher and retry policy |
| Multi-instance coordination, claiming, ordering | Must be evaluated per backend/version | Depends on the outbox engine |
| Guarantees external consumer processed | No | No |

Do not assume every externalization mode in every Spring Modulith version supports outbox semantics identically. Before choosing a backend or integrating a dedicated outbox, check the documentation and dependencies for your project's version.

### 13.3. Broker Accepted Does Not Equal Consumer Processed

When an externalizer completes its send task, the producer-side registry may mark the publication completed according to adapter semantics. That **does not prove** the external consumer updated its database or finished business processing.

Therefore, track separately:

1. **Business database committed** at the producer.
2. **Publication registered** in the registry/outbox.
3. **Broker accepted** the message per transport acknowledgements.
4. **Consumer processed** and committed/ACKed its own progress.

Never infer from a single completed status that every downstream system is synchronized.

## 14. Testing Commits and Rollbacks Properly

Testing application events requires separating:

- Does the publisher emit the right event when business preconditions hold?
- Is the listener triggered in the right commit/rollback phase?
- Does the receiving module's new transaction commit?
- Can publications in the registry be recovered?
- Do retries avoid duplicate side effects?

### 14.1. The Trap of `@Transactional` Tests

Spring Test normally rolls back a `@Transactional` test transaction when the test ends. If a test merely calls the publisher and waits for an `AFTER_COMMIT` listener, the callback may **never execute**, even when production configuration is correct.

Example controlling commits with Spring Test:

~~~java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.transaction.TestTransaction;
import org.springframework.transaction.annotation.Transactional;

@SpringBootTest
@Transactional
class AfterCommitFlowTest {

    @Autowired OrderManagement orders;
    @Autowired SalesProjectionRepository projections;

    @Test
    void processesOnlyAfterSourceCommit() {
        UUID orderId = createValidOrderFixture();

        orders.confirm(orderId);

        TestTransaction.flagForCommit();
        TestTransaction.end(); // Commit the test transaction.

        // If the listener is async, wait via condition polling with a timeout.
        awaitProjection(orderId);
        assertThat(projections.existsFor(orderId)).isTrue();
    }

    private UUID createValidOrderFixture() {
        throw new UnsupportedOperationException("Provide test fixture");
    }

    private void awaitProjection(UUID orderId) {
        throw new UnsupportedOperationException("Wait with timeout");
    }
}
~~~

This is an **integration test skeleton**: `OrderManagement`, the repository, fixtures, and wait helper must be implemented in the project. `TestTransaction` works only when Spring Test manages the test's transaction; `@Transactional` must be configured appropriately. Do not treat this skeleton as a standalone runnable test.

If the listener runs asynchronously, assert the **eventual outcome using a condition with a timeout** (such as Awaitility), rather than fixed `Thread.sleep(...)`. Query from an independent transaction if you want to verify the database actually committed.

### 14.2. Testing Rollbacks

Tests should verify:

1. A source transaction published an event and then rolled back.
2. The source database did not persist the success state.
3. The `AFTER_COMMIT` listener produced **no** downstream effects.
4. Any `AFTER_ROLLBACK` callback (if declared) ran once as specified by the test.
5. No committed publication remains for a non-existent source outcome if the registry backend participates in the source transaction as designed.

Do not assume "no email appeared in the test" solely from an unverified mock; confirm that the listener was properly registered and the transaction actually rolled back.

### 14.3. Testing Listener Failure After Source Commit

Scenario:

~~~text
Source TX commits OrderConfirmed
reporting listener starts
reporting DB fails
listener throws RuntimeException
source remains CONFIRMED
reporting publication remains pending (with appropriate registry)
DB recovers -> resubmit publication
projection is written once
~~~

This test proves **transaction independence** and **recovery**. Inspect the source DB, receiving module DB, and registry state rather than only asserting a mock listener was called.

### 14.4. Test Matrix

| Case | Expected outcome |
| --- | --- |
| Publish in transaction and commit | `AFTER_COMMIT` listener runs as configured |
| Publish then roll back | No post-commit side effects occur |
| Publish outside transaction | Transactional listener does not run unless fallback is enabled |
| Synchronous listener throws runtime exception | Verify source transaction rollback rules |
| `AFTER_COMMIT` listener writes DB | Opens new transaction and actually commits |
| `AFTER_COMMIT` listener fails | Cannot roll back already committed source data |
| Two listeners, one fails | Publications/processing states are tracked independently |
| Process dies after commit | Publication remains recoverable if registry is configured properly |
| Reprocess same `eventId` | Side effects are not duplicated |
| Old event processed after newer event | Consumer does not overwrite valid newer state |
| Schema change while old publications remain | Deserializes cleanly or has an explicit migration path |

### 14.5. Verifying Module Boundaries

Spring Modulith provides `ApplicationModules` to verify source-code dependencies:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTest {

    @Test
    void verifiesBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This is a structural check across application modules; **it does not replace** tests for commits/rollbacks, registry persistence, asynchrony, or idempotency. `@ApplicationModuleTest` and `PublishedEvents` help verify events emitted within a module, yet they do not by themselves prove post-commit listeners succeeded.

## 15. Observing Transactions and Events in Production

When investigating an incident like "order confirmed but notification never arrived," analyze by **state milestone** rather than checking only publisher method logs.

### 15.1. Four Operational Questions

**Source business logic:** Did the transaction actually commit? What state is the order in? Was there a rollback from a constraint violation or rollback-only flag?

**Publication:** Was the event published inside the proper transaction? Is the listener tracked by the registry? Are there incomplete publications by event and target?

**Listener:** Did the handler run? Were there exceptions, timeouts, duplicates, version/schema incompatibilities, or a missing new write transaction?

**External systems:** Did the broker accept the message? Is there consumer backlog/lag? Did the email provider return a result? Did a side effect happen whose response was lost?

### 15.2. Signals to Measure

| Metric / telemetry | Purpose |
| --- | --- |
| `order_confirmed_committed_total` | Count of successfully committed confirmation outcomes, with accurate instrumentation |
| `event_publications_incomplete` | Number of publications still awaiting processing |
| `event_publication_oldest_age` | Age of the oldest incomplete publication |
| `listener_failures_total` | Failure rate by listener/event type |
| `listener_processing_duration` | Post-commit processing latency |
| `listener_retries_total` | Redelivery frequency |
| `event_duplicates_skipped_total` | Duplicate events detected and skipped by consumers |
| `broker_consumer_lag` | Whether external consumers are keeping up with producers |

These are **illustrative metric names**, not claims that Spring Modulith emits these exact names out of the box. Choose corresponding metrics sources and avoid high-cardinality or personal data in labels.

### 15.3. Structured Logs by Event and Publication

~~~json
{
  "eventType": "OrderConfirmed",
  "eventId": "12aa30a5-a78d-43cb-a98d-dc69623e31b7",
  "aggregateId": "16cc7f1b-38f0-4b46-baa9-d963be8a9294",
  "module": "reporting",
  "listener": "SalesProjectionListener",
  "phase": "AFTER_COMMIT",
  "publicationState": "incomplete",
  "attempt": 2,
  "errorCategory": "database_timeout"
}
~~~

The log schema above is application-defined; actual states in the publication registry depend on the backend and version. Avoid logging full payloads containing private information. Use `eventId`/correlation IDs to connect milestones, without confusing `traceId` with proof of commit.

## 16. Common Misconceptions

### "Returning from `publishEvent` means the order committed"

False. Events are often emitted inside a running transactional method. The database can roll back on a later line or during commit.

### "`saveAndFlush` equals commit"

False. Flushing is not committing. External calls must still wait for commit if they are valid only after source data is durable.

### "Synchronous `@EventListener` always runs after commit"

False. Under default configuration, synchronous listeners usually run right when the event is published, before the source transaction finishes.

### "`@TransactionalEventListener(AFTER_COMMIT)` is automatically async"

False. Transaction phase and thread/executor are separate concepts; callbacks may still execute on the thread completing the transaction.

### "In `AFTER_COMMIT`, repository writes commit automatically"

False. Source transaction resources may still be bound to the thread; new writes require an explicit transaction, such as calling another bean with `REQUIRES_NEW`.

### "An exception after commit rolls back the source operation"

False. A committed transaction cannot be rolled back. Post-commit failures must be monitored and handled separately.

### "`@Async` inherits the publisher's transaction"

False for standard imperative transactions. A separate thread needs its own transaction and must not rely on the source thread's request/transaction context.

### "Putting `@Transactional` on a method and calling `this.method()` is enough"

Not necessarily. Self-invocation under default proxies can bypass the transaction interceptor, causing events to publish without the expected transaction.

### "Having a registry means every event retries indefinitely"

False. The registry tracks publications within its supported scope; recovery/resubmission depends on version, backend, and configured policies. Infinite retries can also overload systems or loop bad data.

### "Registry completed means external systems finished processing"

False. Completion on the producer or listener side covers only the tracked task; broker ACKs, consumer transactions, and partner side effects have separate lifecycles.

### "Source transaction committed, so the listener definitely runs exactly once"

False. Crashes can happen before the listener runs, or after the side effect succeeded but before completion was recorded. Publication persistence, retries, and idempotency are still required.

## 17. Hands-On Exercise: Safe Order Confirmation Across Commits and Rollbacks

### 17.1. Context

A Spring Modulith application has three application modules:

- `orders` owns orders and confirmation state.
- `notifications` sends confirmation emails.
- `loyalty` awards points when an order is confirmed.

Initially, the service executes:

~~~java
@Transactional
public void confirm(UUID orderId) {
    var order = orders.findById(orderId).orElseThrow();
    order.confirm();
    publisher.publishEvent(new OrderConfirmed(
        UUID.randomUUID(), orderId, clock.instant()
    ));
}
~~~

Both listeners currently use `@EventListener` and directly invoke the email provider / award points. In production:

1. Some orders rolled back due to constraints, yet emails were still sent.
2. When the `loyalty` database went down temporarily, order confirmation requests failed due to the listener exception.
3. After restarts, some orders had committed while listeners had not finished.
4. Some orders received loyalty points twice when operators replayed events.

### 17.2. Redesign Requirements

1. Keep order confirmation validation inside the `orders` transaction; publish `OrderConfirmed` only after the aggregate establishes valid state.
2. Ensure emails are sent only when the source transaction commits successfully.
3. Move `loyalty` processing to post-commit handling with its own transaction if eventual consistency is acceptable.
4. Configure a persistent publication registry and recovery policy matching reliability requirements.
5. Design a stable `eventId` so listeners can detect duplicates.
6. In `loyalty`, record the processed event marker in the same transaction that awards points.
7. With the email provider, evaluate idempotency keys or send/reconciliation workflows.
8. Add tests for commit, rollback, listener failure, resubmission, and crash windows.
9. Monitor incomplete publications and each module's independent business outcomes.

### 17.3. Sound Flow Design

~~~mermaid
flowchart TD
    A[API requests confirm] --> B[orders: BEGIN TX]
    B --> C[Check invariants + update Order]
    C --> D[Publish OrderConfirmed]
    D --> E[Registry records publication if configured]
    E --> F{Source TX outcome}
    F -->|ROLLBACK| G[No post-commit notification]
    F -->|COMMIT| H[notifications: post-commit handling]
    F -->|COMMIT| I[loyalty: own processing transaction]
    H --> J{Email succeeded?}
    J -->|No| K[Retry / reconcile per policy]
    J -->|Yes| L[Publication complete]
    I --> M{Points awarded?}
    M -->|No| N[Publication needs recovery]
    M -->|Yes| O[Publication complete]
~~~

### 17.4. Acceptance Checklist

- [ ] Source transaction commits/rolls back strictly per business rules.
- [ ] No confirmation emails are sent for rolled-back transactions.
- [ ] Post-commit listener failures never discard committed source data.
- [ ] DB-writing listeners use their own transaction with verifiable commit results.
- [ ] Registry records publications per listener and exposes observability.
- [ ] Resubmission mechanism exists for incomplete publications as configured.
- [ ] Reprocessing the same `eventId` does not award points twice.
- [ ] Producer completion is distinguished from email provider delivery success.
- [ ] Tests actually commit transactions in Spring Test.
- [ ] Non-transactional publishing and self-invocation cases are tested.
- [ ] Logs include `eventId`, listener, and error status without leaking personal data.

## 18. Self-Check Questions

1. Does `publishEvent(...)` returning normally prove the database committed? Why?
2. Why can synchronous `@EventListener` send an email even when the source transaction rolls back?
3. When does `@TransactionalEventListener(AFTER_COMMIT)` execute and when is it skipped?
4. What is the difference between `AFTER_COMMIT` and `@Async`?
5. Why should database writes inside a post-commit callback consider `REQUIRES_NEW`?
6. When `confirm()` joins a larger `checkout()` transaction, which milestone do post-commit listeners wait for?
7. How can `REQUIRES_NEW` lead to an event being processed even though the outer transaction rolls back?
8. Does `@TransactionalEventListener(AFTER_ROLLBACK)` automatically roll back an external email send?
9. How does the registry help when the application stops after commit but before the listener processes?
10. Why does the registry not automatically guarantee a consumer executes strictly once?
11. When a listener awards points successfully but crashes before marking complete, how must resubmission behave?
12. Why cannot `saveAndFlush(...)` replace waiting for commit?
13. How do you test a post-commit listener when `@Transactional` tests normally roll back automatically?
14. Why cannot a single metric `"publication pending = 0"` prove that all external workflows have completed?

## 19. Reference Documentation and Concluding Principles

To implement with APIs and dependencies matching your version, consult the official documentation:

- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): transaction phases, fallback execution, and reactive transaction context.
- [Spring Framework — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html): `REQUIRED`, `REQUIRES_NEW`, `NESTED`, and transactional implications.
- [Spring Framework — TransactionSynchronization](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/support/TransactionSynchronization.html): semantics of after-commit callbacks and transaction resources.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): transactional listeners, event publication registry, and related integration mechanisms.

**Remember:** Commits and rollbacks determine **which business facts actually exist**. Application events must align with the transaction phase that matches those semantics. With Spring Modulith, the event publication registry connects the source transaction with listener responsibilities, yet real-world reliability still demands separate transactions for post-commit consequences, recovery mechanisms, idempotency, versioning, and testing failure points. Never substitute business design with the assumption that emitting an event, running a listener, or marking a publication completed means all systems are consistent.
