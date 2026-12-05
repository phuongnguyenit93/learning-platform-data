# Integrating the Publication Registry with Transactions in Spring Modulith

## 1. The Problem: Business Data Committed but Events Missed

In a **Spring Modulith** architecture, the `orders` module creates an order and emits `OrderPlaced`, while `inventory` reserves stock and `notifications` schedules a notification task. Communicating via application events lets the emitting module avoid calling receiving modules' internal services directly. However, there is a serious scenario to address:

1. The `orders` module commits the order successfully.
2. The application prepares to run post-commit listeners.
3. The JVM stops or the server loses connectivity before listeners finish.
4. The order exists, yet post-processing work may not have executed.

If every event lives only in memory, restarting the application will not automatically recover lost tasks. Spring Modulith's **Event Publication Registry** helps track event publishing to transactional listeners; when configured with an appropriate persistence mechanism, the registry can record incomplete publications for observation and recovery.

The **"Integrating with Transactions"** topic in the **"Publication Registry"** chapter explains how to bind *recording a publication* to the business transaction, distinguish the publisher's and consumer's transactions, and analyze remaining failure windows. This is a key part of **SPRING_MODULITH_APPLICATION_EVENTS**: practicing publishers, listeners, post-commit processing, the registry, retries, testing, and observing reliable inter-module events without breaking business boundaries.

### Learning Objectives

You will be able to:

- Explain why `publishEvent(...)`, recording a publication, committing, delivering to a listener, and marking completed are distinct actions.
- Understand the conditions for **business writes and publication records** to succeed together or roll back together in one transaction.
- Choose `@ApplicationModuleListener`, `@TransactionalEventListener`, and propagation compatible with publication recording.
- Know which failure windows the registry solves and how it **does not** solve exactly-once side effects.
- Design idempotent listeners, recovery/resubmission policies, and monitoring for incomplete publications.
- Test transaction commit/rollback, listener failures, restart/replay, old schemas, and failures between side effect and completion.

> **Key Takeaway:** The registry is only as reliable as the transactions and persistence actually configured. You cannot merely add a dependency and claim every event is recorded atomically, retried automatically, or delivered exactly once.

## 2. The Big Picture: Two Transactions and One Publication Record

Consider an order and a listener scheduling a notification job. The desired model is:

- **TX_A – publisher's transaction:** creates the order and registers corresponding publications for transactional listeners.
- **After TX_A commits:** listeners are allowed to begin processing the established fact.
- **TX_B – consumer's transaction:** writes the notification job or updates state owned by the notifications module.
- **Completion:** when the listener succeeds per contract and infrastructure records the outcome, the publication leaves the recovery set.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Orders service
    participant DB as Database
    participant R as Event publication registry
    participant L as Notification listener
    C->>O: placeOrder(command)
    O->>DB: BEGIN TX_A; insert Order
    O->>R: publishEvent(OrderPlaced)
    R->>DB: Write publication in TX_A per configuration
    alt TX_A commits successfully
        O->>DB: COMMIT TX_A
        DB-->>L: After commit, start processing
        L->>DB: BEGIN TX_B; insert notification job
        L->>DB: COMMIT TX_B
        L-->>R: Processing succeeded
        R->>DB: Record completed
    else TX_A rolls back
        O->>DB: ROLLBACK TX_A
        Note over DB,L: Do not process fact as committed
    end
```

This is a **conceptual diagram**, not a mandatory specification across every Spring Modulith version. When completion is updated, which transaction updates the publication, and listener delivery schedules depend on the release, listener type, and infrastructure configuration. Verify these points on the actual application being deployed.

### 2.1. Five Milestones Often Collapsed Into One

| Milestone | What Happens | Meaning | Should Not Infer |
|---|---|---|---|
| T1 | Service constructs valid business state | Fact can be published per domain rules | Database committed |
| T2 | `ApplicationEventPublisher.publishEvent(event)` | Event enters Spring's mechanism and may be recorded for listeners | Consumers processed it |
| T3 | Publisher transaction commits | Source data finalized; publication durable if same transaction and matching persistence | All listeners finished |
| T4 | Listener starts and executes | Consumer runs post-commit use case | External side effect happened exactly once |
| T5 | Publication marked completed | Registry knows listener work finished per active mechanism | Whole multi-module workflow finished |

A logger printing "`OrderPlaced published`" at T2 is not enough to prove T3 committed. A publication recorded completed at T5 does not necessarily prove an email reached the customer if the listener only scheduled an email job.

## 3. Why Record Publications in the Same Business Transaction?

Compare three implementation approaches.

### Approach A — Commit First, Publish Manually Afterward

```java
// Failure window exists between business commit and publish.
public UUID createAndPublish(PlaceOrderCommand command) {
    UUID id = orderService.placeOrderInOwnTransaction(command);
    publisher.publishEvent(new OrderPlaced(
            UUID.randomUUID(), id, clock.instant()
    ));
    return id;
}
```

If the transaction in `placeOrderInOwnTransaction(...)` commits and the JVM dies before `publisher.publishEvent(...)`, the order is saved with no publication. Moreover, publishing outside a transaction may not trigger `@TransactionalEventListener` when `fallbackExecution` is off.

### Approach B — Publish Inside Transaction, Keep Events Only in Memory

```java
@Transactional
public UUID placeOrder(PlaceOrderCommand command) {
    Order order = orders.save(Order.place(command));
    publisher.publishEvent(new OrderPlaced(
            UUID.randomUUID(), order.id(), clock.instant()
    ));
    return order.id();
}
```

This can pair nicely with `AFTER_COMMIT` listeners so facts are ignored on rollback. Yet without durable publication recording, the application can still die after commit and before listeners finish; an in-memory event cannot recover.

### Approach C — Publish Inside Transaction with a Same-Transaction Durable Registry

With publication registration properly wired into **TX_A** and stored in the matching transactional resource:

- Business commit succeeds → business data and required publication records commit together.
- Business rolls back → both business changes and corresponding publication records roll back.
- Crash after commit before consumer → incomplete records can still be found for reprocessing.

**This is the single most important guarantee to test when integrating the registry with transactions.** If business writes and publication writes go through **two uncoordinated databases or transaction managers**, never assume they commit atomically.

### 3.1. Why "Same Database" Is Not a Sufficient Answer

Two repositories connecting to the same database server are not guaranteed to participate in **the same Spring transaction**. Check:

1. Does the publisher actually have an active transaction when calling `publishEvent(...)`?
2. Does registry persistence use the exact `DataSource`, `EntityManagerFactory`, and transaction manager?
3. Does any `REQUIRES_NEW` or async setting detach publication writing from TX_A?
4. Is the registry schema present with full write privileges?
5. Do rollback tests confirm **no corresponding publication** remains after TX_A rolls back?
6. Do commit tests confirm publications can be recovered after the process stops?

With multiple data sources, sharing a server/host name does not prove atomicity. To guarantee atomic delivery across two independent resources, use proper transaction coordination or change the design, such as writing an outbox inside the business database.

## 4. Does the Registry Track "Event Emitted" or "Listener Completed"?

One event can be delivered to multiple listeners. Therefore the meaningful state is usually **each publication per listener**, not just a single global flag on the event.

Suppose `OrderPlaced(eventId=A)` is handled by three modules:

| Event | Listener | Logical State | Meaning |
|---|---|---|---|
| `OrderPlaced(A)` | `inventory` | Completed | Stock hold or defined task finished |
| `OrderPlaced(A)` | `notifications` | Incomplete | DB/email error; still needs investigation/recovery |
| `OrderPlaced(A)` | `analytics` | Completed | Analytics consumer finished per contract |

The table illustrates **logical states**, not official table names, enums, columns, or statuses across all Modulith versions.

If notifications fails while inventory succeeded, do not replay the entire place-order command just to "retry the email." The registry helps identify incomplete publications; an appropriate resubmission mechanism targets the consumer that still needs processing.

### 4.1. The Registry Does Not Replace Module Boundaries

The `orders` module still only emits `OrderPlaced` and never needs to import `NotificationService` or `InventoryRepository`. Modulith protects module boundaries via APIs/dependency checks; the registry protects **publication observability and recovery**. These two responsibilities complement each other but are not identical.

Architecture tests can use:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void respectsModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` catches forbidden module dependencies per configured rules; it **does not verify registry transactions** or guarantee listeners execute successfully.

## 5. Publisher: Establish Fact and Publish Inside the Source Transaction

Build a public event without internal JPA entities:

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
            throw new IllegalArgumentException("Required event fields are missing");
        }
    }
}
```

Publisher inside the `orders` module:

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
        Order saved = orders.save(Order.place(command));

        // Publish while TX_A is active, after a valid fact is established.
        publisher.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                saved.id(),
                clock.instant()
        ));

        return saved.id();
    }
}
```

`Order`, `OrderRepository`, and `PlaceOrderCommand` are project-defined domain/application types. The example only illustrates where to place the publisher call; a `Clock` bean, datasource, and Spring transaction manager are needed to run.

**Two principles:**

- **Publish after the domain establishes the fact:** Never emit `OrderPlaced` before validation if the command can be rejected with no order created.
- **Publish before the transaction ends:** Allows infrastructure to track transactional listeners and write corresponding publications inside TX_A when registry persistence is properly configured.

Do not confuse `orders.save(...)` or `saveAndFlush(...)` with commit: flushing may send SQL to the database while the transaction can still roll back.

### 5.1. Meaning of Transaction Rollback

If `orders.save(...)` succeeds in the persistence context yet an operation after `publishEvent(...)` throws an exception causing rollback, the event was created in memory but does not represent a **committed fact**.

With `AFTER_COMMIT` listeners, listeners must not process a rolled-back transaction. With a registry writing inside TX_A, corresponding publication records must also not remain as committed tasks.

This very property differentiates an application event emitted **inside a transaction** from a message sent immediately to an external system prior to commit.

## 6. Configuring Publication Registry Persistence

Spring Modulith offers ways to store publications, such as JDBC- or JPA-based implementations, depending on the Spring Modulith version and persistence stack. Choose **one solution aligned** with your datasource, transaction manager, migrations, and operational needs.

Maven example when choosing JDBC:

```xml
<!-- Version should be managed via the Spring Modulith BOM matching Spring Boot. -->
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-jdbc</artifactId>
</dependency>
```

Or choose the matching JPA starter **if your version provides and supports it under that configuration**. Do not add both starters by default to the same app without intentionally designing backend selection.

### 6.1. Configuration Items to Confirm on the Real System

| Item | What to Verify |
|---|---|
| Dependency | Compatible Spring Boot/Modulith release and exact persistence starter |
| Schema | Registry tables/DDL/migrations created per the release's mechanism |
| DataSource | Publications and business writes target a resource providing desired transaction guarantees |
| Transaction manager | Registry actually joins publisher transaction rather than using an unrelated transaction |
| Serializer | Events write and read back cleanly, including `UUID`, `Instant`, and class name/type |
| Listener eligibility | Tracked listeners are declared with supported annotations/types |
| Recovery | Mechanism exists to find incomplete publications and resubmit when needed |
| Retention | Rules for keeping/purging completed, incomplete, and backups |
| Access permissions | DBAs, dashboards, logs, and ops jobs access only authorized data |

**Do not use a property or schema guessed from another version** to conclude the registry is running. Table names, query APIs, resubmission parameters, and schema initialization can vary across releases.

### 6.2. Do Not Confuse "Registry Enabled" with "Retries Configured"

Persistence lets the system **remember that a publication is unfinished**. Reprocessing after failures still requires a release-appropriate recovery mechanism:

- Some releases support resubmission on schedule, on startup, or via management APIs.
- Ways exist to select or bound which publications to retry.
- Policies exist for attempt counts, backoff, timeouts, and observability during prolonged failures.
- Separate handling exists for old undeserializable or expired events.

Never assume Spring Modulith automatically provides infinite retries or safe backoff in every setup. Test a real failure and a real resubmission flow.

## 7. Listener: Processing Post-Commit in a Separate Transaction

Spring Modulith's `@ApplicationModuleListener` targets the **transactional after-commit, asynchronous, separate-transaction** processing pattern under your release's semantics.

Thin listener example:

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
        confirmations.schedule(new ScheduleConfirmation(
                event.orderId(),
                event.eventId()
        ));
    }
}
```

Use-case input owned by the notifications module:

```java
// notifications/internal/ScheduleConfirmation.java
package com.example.shop.notifications.internal;

import java.util.UUID;

record ScheduleConfirmation(UUID orderId, UUID sourceEventId) {
    ScheduleConfirmation {
        if (orderId == null || sourceEventId == null) {
            throw new IllegalArgumentException("IDs are required");
        }
    }
}
```

Service executing work owned by the notifications module:

```java
// notifications/internal/ConfirmationService.java
package com.example.shop.notifications.internal;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class ConfirmationService {

    private final NotificationJobRepository jobs;

    ConfirmationService(NotificationJobRepository jobs) {
        this.jobs = jobs;
    }

    @Transactional
    public void schedule(ScheduleConfirmation command) {
        jobs.insertIfAbsent(
                command.orderId(),
                "ORDER_RECEIVED",
                command.sourceEventId()
        );
    }
}
```

`NotificationJobRepository.insertIfAbsent(...)` is an **application-implemented contract** using an atomic query / unique constraint; it is not a standard Spring Data API. This service must run in a transaction and persist jobs durably.

### 7.1. Why Must TX_B Be Independent of TX_A?

TX_A already committed before the listener was triggered. When the notifications service writes a job:

- If writing succeeds and TX_B commits, the publication can be considered complete under the "job scheduled" contract.
- If TX_B rolls back due to a database error, **the order from TX_A still exists**.
- The consumer error must be preserved so the incomplete publication has a chance to recover.
- You should not re-run the entire order-creation command just to re-schedule the notification job.

An application event connecting modules does not turn their database transactions into a **distributed transaction**. Post-processing steps may require business-state policies and compensation if they fail.

### 7.2. Plain `@TransactionalEventListener(AFTER_COMMIT)` and the Stale-Resource Trap

If using the Spring Framework listener:

```java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class OrderNotificationListener {

    private final NotificationJobService jobs;

    OrderNotificationListener(NotificationJobService jobs) {
        this.jobs = jobs;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPlaced event) {
        jobs.scheduleOnce(event.orderId(), event.eventId());
    }
}
```

The `AFTER_COMMIT` callback runs after commit, yet transaction resources can remain bound to the thread until cleanup. A persistence method with `REQUIRED` propagation may appear to join the old transaction resource while **no subsequent commit occurs** for the new write.

To write to the database from a **plain after-commit callback**, call a service that opens a new transaction:

```java
package com.example.shop.notifications.internal;

import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
class NotificationJobService {

    private final NotificationJobRepository jobs;

    NotificationJobService(NotificationJobRepository jobs) {
        this.jobs = jobs;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void scheduleOnce(UUID orderId, UUID eventId) {
        jobs.insertIfAbsent(orderId, "ORDER_RECEIVED", eventId);
    }
}
```

**Do not blindly apply `REQUIRES_NEW` at every layer.** With `@ApplicationModuleListener` already opening its own processing transaction, a service with `@Transactional` (`REQUIRED` propagation) can join the listener's active transaction. Adding unnecessary `REQUIRES_NEW` introduces extra commit points and complicates state.

### 7.3. Async Configuration Must Be Verified

For async listeners, confirm:

- The application configured appropriate async infrastructure, such as `@EnableAsync` when needed.
- The executor has sensible queue/concurrency bounds and handles rejected tasks.
- The transaction manager/propagation works as expected on the listener thread.
- Listener exceptions are surfaced to infrastructure/registry rather than swallowed.
- The registry can locate incomplete publications if the process stops abruptly.

Never assume async threads automatically inherit transaction context or MDC/tracing from HTTP requests; they are distinct contexts requiring explicit propagation.

## 8. Transaction Propagation Can Break Guarantees If Misused

### 8.1. `REQUIRED` in the Publisher

A `@Transactional` method defaults to `REQUIRED` propagation, joining an active transaction or creating a new one. When `publishEvent(...)` runs, it binds to **the actual active transaction**.

If an inner layer marks rollback-only, the publication must be treated as belonging to **a rolled-back transaction**, even if the publishing method already returned earlier.

### 8.2. `REQUIRES_NEW` in the Publisher: Risk of "Premature" Committed Facts

Suppose an outer workflow invokes a child service using `REQUIRES_NEW` and publishes an event inside the child transaction:

```java
@Transactional
public void checkout() {
    orderCreationService.createInRequiresNew(...);
    // Later code may fail and roll back outer TX.
    finalizeCheckoutOrThrow();
}
```

If the child transaction commits, `OrderPlaced` can become a durable fact before the outer transaction finishes. This may be valid **if the two steps are independent business facts**, yet wrong if the event means "entire checkout succeeded."

The registry binds publications to the transaction **emitting the event**; it does not wait for outer transactions or coordinate multiple transactions into one atomic workflow. Place transaction boundaries by **domain rules**, not by habit of sprinkling annotations.

### 8.3. `REQUIRES_NEW` in the Consumer

With a plain `@TransactionalEventListener(AFTER_COMMIT)`, a new transaction is needed for persistence writes as analyzed above. With `@ApplicationModuleListener`, however, consider the transaction already opened by the listener that the service can join.

If a service opens multiple separate `REQUIRES_NEW` transactions, this can occur:

1. Job commits in TX_B1.
2. Subsequent work fails in TX_B2.
3. Publication is considered incomplete.
4. Replay runs again and encounters the already-existing job.

Therefore each operation needs idempotency and clear contracts. Prefer one **consistent transaction per use-case step** when the domain permits.

### 8.4. Publishing Outside a Transaction

`@TransactionalEventListener` by default does not handle events without an active transaction unless `fallbackExecution=true` is configured. In that case, you lose the "wait for commit" guarantee of the transactional path.

Consequently, **losing the transaction in the publisher** (e.g., self-invocation bypassing Spring proxies, or calling a method on an object created via `new`) can make listeners silently fail to run. Do not enable fallback just to paper over missing transactions, as it alters event semantics.

For critical business events, tests must verify that real invocations have an active transaction and that registry/persistence actually records publications in the intended TX.

## 9. Transaction Rollback: What Must and Must Not Happen

A test or log may observe `publishEvent(...)` being called even though the transaction ultimately rolls back. That is **not** a committed business event.

| Scenario | TX_A | Durable Publication in Same TX_A | After-Commit Listener |
|---|---|---|---|
| Valid command and commit | Commit | Recorded for matching listeners | Allowed to process |
| Validation fails before publish | No committed changes | No publication for uncommitted fact | Does not run |
| Error after publish causes rollback | Rollback | No committed publication left for TX_A | Does not run |
| Database commit fails | Did not commit | No valid publication committed with TX_A | Does not run as succeeded fact |
| Publisher has no transaction | No TX_A | Cannot assume atomicity/eligibility | Depends on listener and fallback |
| Registry uses different TX/resource | Business may commit alone | Cannot guarantee shared commit/rollback | Must evaluate and test architecture |

This table reflects **the target guarantees of a proper transactional setup**. With multiple transaction managers, a persistence starter targeting a different datasource, or wrong-phase callbacks, actual behavior may diverge.

### 9.1. Avoid Guessing Based on `saveAndFlush()`

`saveAndFlush()` typically tells the ORM to send SQL within the transaction, yet it can still roll back. Never trigger side effects based merely on "flushed." Registry/publisher must align with **commit**, not merely SQL emission time.

### 9.2. What If Recording the Publication Fails?

When the registry participates in the publisher transaction, a publication-write failure (e.g., DB write error, serialization failure, or schema constraint issue) can prevent the transaction from completing normally. This is usually sensible behavior if the application insists on "never create an order without registering post-processing work."

Still, exact exception propagation and rollback depend on the implementation. Test publication-write errors on your real setup; never catch and ignore the error and then claim both business data and publication committed atomically.

## 10. Completion Is Another Durable Write

Even when TX_A and the publication commit together, a gap still exists between **consumer execution** and **the registry marking completed**.

```mermaid
sequenceDiagram
    participant R as Registry
    participant L as Inventory listener
    participant DB as Consumer database
    R-->>L: Deliver OrderPlaced(A)
    L->>DB: COMMIT reservation (TX_B)
    DB-->>L: Success
    Note over L,R: JVM dies before mark completed
    R-->>L: Resubmit incomplete publication
    L->>DB: Repeat same request
    Note over L,DB: Idempotency required
```

Analyzing the failure windows:

| Failure Point | Business TX_A | Consumer TX_B / Side Effect | Registry | Risk |
|---|---|---|---|---|
| Before TX_A commits | Not committed | Not processed as committed fact | Rolls back with TX_A if properly configured | No work to deliver |
| After TX_A commits, before listener | Committed | Not yet run | Incomplete still stored | Recoverable |
| Inside listener before TX_B commits | Committed | TX_B rolls back | Incomplete | Retry after fixing cause |
| After TX_B commits, before completion | Committed | Succeeded | May still appear incomplete | **Duplicate on resubmit** |
| After completion | Committed | Completed per listener contract | Completed | No automatic resubmit needed for this step |

**The publication registry does not turn two transactions into one exactly-once transaction.** Reliable design generally relies on allowing retries **and** making consumers idempotent.

### 10.1. Defining "Listener Completed" by Consumer Contract

Suppose the notifications listener only **schedules an email job**:

- The publication completes when the job is durably persisted in notifications' transaction.
- The email-sending worker is a separate process with its own `PENDING/SENT/FAILED` states.
- The registry reporting completed **does not** mean the email has been sent.

If the listener calls the mail provider directly, completion moves closer to the provider's result, yet timeouts or crashes after the provider acted before completion was written remain possible. Pick a **business-meaningful completion point**, not merely where a method returns.

## 11. Idempotency: Mandatory When Integrating the Registry with Transactions

Because resubmission can replay the same publication, every consumer should define a deduplication key matching its side effect.

| Action | Suggested Business Key | Explanation |
|---|---|---|
| One consumer handles one fact | `(consumerName, eventId)` | Distinguishes multiple listeners for the same event |
| One confirmation email per order | `(orderId, notificationType)` | Two distinct events could request the same send |
| One specific stock hold | `reservationRequestId` | One order may have multiple valid holds |
| Charge at payment provider | Provider-contract idempotency key | Prevents duplicate charges externally |

Never use `orderId` alone for every event; `OrderPlaced`, `OrderCancelled`, and `PaymentCaptured` can all be distinct facts for one order.

### 11.1. Atomic Constraints for Consumer Persistence

Example schema using PostgreSQL syntax:

```sql
CREATE TABLE notification_jobs (
    id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    notification_type VARCHAR(40) NOT NULL,
    source_event_id UUID NOT NULL,
    status VARCHAR(20) NOT NULL,
    CONSTRAINT uq_notification_order_type UNIQUE (order_id, notification_type)
);
```

For the service to create one job by business key, use an atomic operation:

```sql
INSERT INTO notification_jobs (
    id, order_id, notification_type, source_event_id, status
) VALUES (
    :jobId, :orderId, 'ORDER_RECEIVED', :eventId, 'PENDING'
)
ON CONFLICT (order_id, notification_type) DO NOTHING;
```

This is a **PostgreSQL** example, not portable syntax across every DB. The unique constraint is only valid if business rules dictate one `ORDER_RECEIVED` job per order; if legitimate repeat notifications exist, use a different key.

**Anti-pattern:**

```java
// Unsafe if threads/transactions run concurrently.
if (!jobs.existsByOrderIdAndType(orderId, type)) {
    jobs.save(new NotificationJob(orderId, type));
}
```

Two transactions can both see "does not exist" and both insert. Pre-checking cannot replace a unique constraint or atomic operation. If the DB raises a unique conflict, handle it according to database transaction state rather than catching the exception and continuing writes on a broken transaction.

### 11.2. Consumer Transaction and Registry Completion Are Two Separate Proofs

Tests must verify both:

1. The notification job/reservation genuinely commits in TX_B.
2. The registry recognized listener completion under the release's mechanism.
3. If simulating a crash between the two steps, replay still creates no invalid extra job.

A test mocking the service and calling `verify(schedule)` only proves method invocation; **it tests neither DB constraints nor transactions**.

### 11.3. External Systems Need Reconciliation

An idempotent database insert does not guarantee the email provider or payment provider is also idempotent. If the network times out after the provider may have accepted the request, the consumer must:

- Send a **stable idempotency key** if supported by the provider.
- Save the provider request/receipt ID for reconciliation.
- Check the outcome before retrying when state is unclear.
- Distinguish "provider accepted" from "customer received/read."
- Bound retries; never replay unconditionally.

The registry manages publications to listeners; it does not manage transactions of external services.

## 12. Recovery/Resubmission: When the Registry Holds Unfinished Work

When a listener throws or the app dies before completion, a publication can sit in the **incomplete** set. A recovery workflow should include:

1. **Detection:** identify publications missing completion, target listener, and publication age.
2. **Classification:** transient error, bad business data, schema/serialization failure, config/permissions issue, or crash.
3. **Prior-effect inspection:** check whether the consumer database and external systems already applied the side effect.
4. **Ensure idempotency:** business keys, unique constraints, provider keys, or reconciliation active.
5. **Fix root cause:** fix bugs, restore resources, apply migrations/upcasters, or fix configuration.
6. **Controlled resubmission:** use the official mechanism of the running release.
7. **Confirm completion:** publication leaves recovery state per contract and business outcome is accurate.
8. **Audit trail:** record reason, attempts, correlation, and failure handling.

### 12.1. No Default "Infinite Automatic Retries"

Some releases/configurations offer resubmission at startup, on a schedule, or on demand. Yet **having persistence does not mean a scheduler is running**. Clarify:

- Who triggers recovery, and on what schedule?
- How are attempts bounded?
- What are backoff/jitter and timeouts?
- How is executor overload handled?
- How are poison events quarantined?
- After schema/class upgrades, can old events still deserialize?

Example **application-chosen policy**, not a Modulith default:

| Retry | Reference Delay | When to Continue? |
|---|---|---|
| 1 | 10 seconds | Timeout or transient error |
| 2 | 1 minute | Consumer and provider remain reachable |
| 3 | 5 minutes | Still within SLA |
| 4 | 30 minutes | Error still retryable and within limit |
| Past limit | Alert/quarantine/manual handling | No blind retries |

Use backoff with jitter when many publications fail together to avoid request storms. If a service is rate-limited, honor retry-after signals from the provider when appropriate.

### 12.2. Poison Events Must Not Be "Cleaned" by Deleting Records

If a publication holds an old event unreadable after a package/class rename, calling the same code again will fail forever. Upgrade serializers/mappings, add upcasters, or migrate data, then test controlled recovery. Never delete pending publications just to drive dashboard counts to 0 while business work remains undone.

### 12.3. Data Changes During Retries

An event may be processed hours or days after the fact. If a consumer reads current state via a public API:

- The order may have been canceled.
- Contact email may have changed.
- Notification consent may have been revoked.
- Data may have been purged under retention.

Contracts must specify whether to use **historical snapshots** or **current state**, and whether the task remains valid. Idempotency cannot substitute for business validity checks.

## 13. Comparing Event Publication Registry vs. Transactional Outbox

Both mechanisms share a similar goal: durably storing event work tied to a business transaction. However, they typically serve different boundaries.

| Criterion | Spring Modulith Event Publication Registry | Traditional Transactional Outbox |
|---|---|---|
| Typical goal | Track publications to transactional listeners inside the app/modules | Persist outbound records destined for a broker/external system |
| Input | Spring application event | Outbox record or integration event |
| Recipient | In-app listeners per config; combinable with adapters | Broker dispatcher and out-of-process consumers |
| Desired transaction | Publication written in publisher's exact TX | Outbox insert in same TX as business write |
| Recovery | Find incomplete publications and resubmit to matching listener | Poll/CDC reads outbox records and redelivers to broker |
| Deduplication | Consumer must still be idempotent | External consumers must also be idempotent |
| Network delivery | Does not automatically send every event to Kafka/RabbitMQ | Requires dispatcher, ack/retry, and broker semantics |
| Operations | Monitor publications and listener completion | Monitor outbox, dispatcher, broker lag/DLQ |

If the goal is communication **between modules of the same Spring Boot application**, the Modulith registry fits well. When sending to other systems, add a dedicated integration adapter/outbox with external contracts. Never assume an internal Java domain event is automatically an immutable integration event for every partner.

### 13.1. When Must Transaction Boundaries Be Redesigned?

If business writes target DB_A, publications target DB_B, and consumers receive via broker C, a simple Spring transaction manager setup does not create an atomic transaction across all resources. Consider:

- Moving publications/outbox into the same DB_A and business transaction.
- Using a post-commit dispatcher to publish to the broker.
- Embracing at-least-once delivery and idempotent consumers.
- Modeling workflow states, compensation, and appropriate timeouts.
- Testing crashes at every boundary, not just the happy path.

**Never use the Event Publication Registry to claim impossible distributed exactly-once guarantees.**

## 14. Event Contracts and Serialization Directly Impact Transaction Recovery

For the registry to recover publications after restart, stored data must remain **readable**.

Current contract example:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {
}
```

If code renames package `com.example.shop.orders` to a new package, or changes `orderId` from `UUID` to an incompatible type, old publications may fail to deserialize depending on the serializer/type mapping used.

Rules:

1. Treat public events as **potentially long-lived durable contracts**.
2. Test serialize/deserialize with a serializer configured **just like the real registry**.
3. Keep old payload fixtures when upgrade/recovery guarantees are needed.
4. When changing classes, versions, or structure, design controlled migrations/upcasters/mappings.
5. Do not drop support for reading old events until recoverable publications have been drained per policy.
6. Evaluate semantic business changes, not just JSON parseability.

A round-trip test `serialize(new OrderPlaced(...))` then deserialize with **the same new code** can PASS even when payloads from the previous release are unreadable. Compatibility tests must test **old payload → new reader**; during rolling deployments with skewed versions, also test new → old.

### 14.1. Minimize Sensitive Data in Events

The registry may persist serialized payloads, so sensitive fields included in events can end up in databases, backups, dumps, and logs. Do not stuff emails, addresses, tokens, or entire JPA entities into `OrderPlaced` just because one listener needs them.

Pass `orderId` and query via controlled public APIs when business rules allow; if a point-in-time snapshot is needed, store only required fields with appropriate retention, authorization, and encryption. Even an ID can link to an individual, so assess data and access permissions realistically.

## 15. Integration Testing Registry with Transactions: What Needs Testing?

An ordinary publisher test can prove an event was emitted, yet cannot prove publications are durably saved or rollbacks are respected. Design a **multi-layer test matrix**.

| Test | What to Verify | Test Type |
|---|---|---|
| Publisher emits right event on valid business flow | `OrderPlaced` has right IDs and is published | Module test |
| Publisher does not emit fact on rejected command | No false fact recorded | Unit/module test |
| TX_A commits | Business data + publications saved at exact boundary | Integration with registry persistence |
| TX_A rolls back after publish | Neither business data nor publications commit | Integration with real transactions |
| Listener succeeds | Consumer side effect commits, publication completes | Integration |
| Listener throws error | Consumer TX_B rolls back; publication stays incomplete | Integration |
| Process crashes before listener | Unfinished publication detectable after restart | Recovery/restart test |
| Crash after consumer side effect | Resubmit creates no duplicate side effects | Integration + idempotency |
| Multiple listeners with different outcomes | Only failed publication remains incomplete | Registry integration |
| Old event | Reads old payload or runs controlled migration | Compatibility test |
| Publish outside transaction | Does not silently assume durable delivery guarantee | Negative integration test |

### 15.1. Testing Publishers with `@ApplicationModuleTest`

Spring Modulith provides `@ApplicationModuleTest` and `PublishedEvents` to observe module-emitted events. Example:

```java
// src/test/java/com/example/shop/orders/internal/OrderPublisherTests.java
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
    void publishesOrderPlacedWhenOrderIsCreated() {
        // Project fixture; not a Spring Modulith API.
        PlaceOrderCommand command = OrderFixtures.validCommand();
        var id = orders.placeOrder(command);

        assertThat(events.ofType(OrderPlaced.class))
                .anySatisfy(event -> {
                    assertThat(event.orderId()).isEqualTo(id);
                    assertThat(event.eventId()).isNotNull();
                });
    }
}
```

`OrderFixtures` is an illustrative helper; domain models/repositories and datasource must be implemented by the project. This test **only** proves the publish call within test-context semantics. Do not treat `PublishedEvents` output as proof that publications are in the DB or that listeners finished.

### 15.2. Testing Transaction Commit/Rollback Phases

To test `AFTER_COMMIT` semantics directly, use a synchronous test probe instead of relying immediately on async listeners. Illustrative self-contained test fixture:

```java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.orders.OrderPlaced;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CopyOnWriteArrayList;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
@Import(TransactionPhaseTests.ProbeConfiguration.class)
class TransactionPhaseTests {

    @Autowired TransactionTemplate transactions;
    @Autowired ApplicationEventPublisher publisher;
    @Autowired Probe probe;

    @Test
    void invokesAfterCommitOnlyForCommittedTransaction() {
        probe.clear();
        var committed = new OrderPlaced(
                UUID.randomUUID(), UUID.randomUUID(), Instant.now()
        );

        transactions.executeWithoutResult(status ->
                publisher.publishEvent(committed));

        assertThat(probe.received()).contains(committed);

        probe.clear();
        var rolledBack = new OrderPlaced(
                UUID.randomUUID(), UUID.randomUUID(), Instant.now()
        );

        transactions.executeWithoutResult(status -> {
            publisher.publishEvent(rolledBack);
            status.setRollbackOnly();
        });

        assertThat(probe.received()).doesNotContain(rolledBack);
    }

    @TestConfiguration
    static class ProbeConfiguration {

        @Bean Probe probe() {
            return new Probe();
        }
    }

    static class Probe {
        private final List<OrderPlaced> events = new CopyOnWriteArrayList<>();

        @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
        public void on(OrderPlaced event) {
            events.add(event);
        }

        void clear() {
            events.clear();
        }

        List<OrderPlaced> received() {
            return List.copyOf(events);
        }
    }
}
```

This test uses a **synchronous transactional listener** to demonstrate Spring Framework phases. It does **not** test registry persistence, prove async executors ran, or guarantee consumer jobs committed. Configure the test app so the probe bean loads while preventing production listeners from causing unintended side effects in the test context.

### 15.3. Testing Atomic Publication Recording Separately

This is the core test of this lesson. Against a real datasource/registry schema:

1. Open a transaction through the application service and save an order.
2. Publish `OrderPlaced` inside TX_A.
3. **Commit for real.**
4. Use the release-appropriate registry API/query to confirm publications for transactional listeners are recorded.
5. In another case, publish and **roll back TX_A**.
6. Verify the order DB has no row from the rolled-back transaction **and** no committed publication for that event.
7. Repeat with genuinely registered listeners; without matching subscribers, a "no publication" assertion can PASS for the wrong reason.

**Important note:** Event Publication Registry APIs and schemas can differ by version/persistence starter. Thus this is a **behaviorally exact test scenario**, without inventing registry query method names when the project's release is unknown.

### 15.4. Avoiding Test Pitfalls from `@Transactional` on Test Methods

Spring Test typically rolls back transactions on `@Transactional` test methods automatically. Therefore a test expecting post-commit listeners to run can fail simply because **no real commit occurred**.

Use `TransactionTemplate` for explicit commit/rollback control, or `TestTransaction` where suitable. For async listeners, await **a conditional state with a timeout**, rather than calling `Thread.sleep(1000)` and asserting.

### 15.5. Testing Listener Failures and Resubmission

Once registry persistence is configured:

1. Make `ConfirmationService.schedule(...)` throw a controlled error.
2. Commit the publisher transaction for real.
3. Confirm the listener attempted processing and the notifications publication remains incomplete.
4. Remove the error trigger.
5. Trigger resubmission via your running release's API/policy.
6. Wait for the consumer job to commit; the publication completes.
7. Replay the same event to confirm the unique business key prevents creating another job.

When simulating a crash after TX_B commits yet before completion, reproducing the exact crash point automatically can be tricky. Use a suitable test hook or execute a controlled replay after the job already exists to verify **idempotent outcomes**. Never claim a mocked unit test suffices to prove recovery across restarts.

### 15.6. Do Not Forget Errors When **Writing Publications**

Beyond listener failures, test registry write failures: unserializable payloads, missing schemas, or database insert rejections. Under a setup requiring atomic business + publication writes, the right expectation is usually that the source transaction does not commit as though the publication succeeded. Verify how transaction rollback/error propagation works on your active implementation.

## 16. Observability and Operating the Registry Around Transactions

Having persistence without monitoring backlogged publications still lets business work stall silently. Track separate stages:

| Signal | Meaning | Alerting Situation |
|---|---|---|
| Incomplete publication count | Listeners still have unfinished work | Backlog exceeds threshold |
| Age of oldest incomplete | Tasks breaching SLA | One consumer stuck too long |
| Publications by listener | Pinpoints backlogged module | notifications failing, inventory normal |
| Attempt/resubmission count | Are retries making progress? | One poison event looping endlessly |
| Serialize/deserialize errors | Old schema unreadable | After deploying a new version |
| Publisher transaction rollbacks | Facts canceled before commit | Publications must not run as valid facts |
| Listener duration, error type | Transient vs. logic error | Spiking timeouts / DB 503s |
| Executor queue / rejected tasks | Is async post-processing congested? | Thread pool saturated |
| `PENDING` notification jobs | Workflow still awaiting delivery | Registry completed yet email still unsent |

Which metrics come built-in vs. custom-built depends on the version/Actuator/instrumentation used. Never assume Spring Modulith exports all metrics above by default.

### 16.1. Logging by Event Type and Allowed IDs

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    log.info(
            "event-start type={} eventId={} listener={}",
            "OrderPlaced", event.eventId(), "OrderPlacedListener"
    );

    try {
        confirmations.schedule(new ScheduleConfirmation(
                event.orderId(), event.eventId()
        ));
        log.info("event-completed eventId={}", event.eventId());
    } catch (RuntimeException ex) {
        log.error(
                "event-failed eventId={} listener={}",
                event.eventId(), "OrderPlacedListener", ex
        );
        throw ex;
    }
}
```

This is an illustrative fragment inside a listener declaring a logger and dependencies. Log only allowlisted fields: never log entire events or exceptions carrying tokens/emails/addresses if data leaks could result. Even an ID can correlate to individuals, so enforce log-access policies.

**Swallowing an exception and returning** after a job-write failure can make the registry mark completion even though business work failed. Return normally only after truly fulfilling the use-case contract or recording a valid "skip" decision.

### 16.2. Procedure for Investigating Incomplete Publications

When an alert fires, a practical order is:

1. Find the event ID, listener, and creation time; restrict access to sensitive payloads.
2. Verify business TX_A committed via business state.
3. Check traces of TX_B and consumer side effects; see whether partial execution occurred.
4. Identify the root error: DB, schema, dependency, provider, executor, or expired data.
5. Check idempotency keys/reconciliation before replaying.
6. Fix the error, bound concurrent resubmissions, and evaluate SLAs.
7. Resubmit via the official mechanism of the running version.
8. Verify **both** publication completion and business outcome.
9. Add regression tests/alerts/runbooks to prevent recurrence.

Never delete backlogged publications just to silence alerts; that can leave an order missing a required step with no recovery trail.

## 17. Common Mistakes When Integrating with Transactions

| Mistake | Why Dangerous | Fix |
|---|---|---|
| Using only `publishEvent` and thinking you have a persistent queue | Events may live only in memory | Configure registry persistence and test real DB |
| Manually publishing after service transaction returns | Crash between commit and publish loses work | Publish inside TX + durable registry/outbox |
| Treating `saveAndFlush` as commit | Can still roll back | Design around true commit boundaries |
| Business and registry write to uncoordinated resources/TXs | No atomicity guarantee | Share TX/DB or use outbox; test explicitly |
| Using `REQUIRES_NEW` for independent publication without understanding semantics | Publication record can commit when business rolls back | Set proper publisher transaction boundaries |
| Publishing outside a transaction while expecting `@TransactionalEventListener` to run | No synchronization for `AFTER_COMMIT` by default | Fix transaction proxy/boundary; avoid reckless fallback |
| Plain after-commit listener writing DB with `REQUIRED` | May reuse stale TX resource with no new commit | Call a `REQUIRES_NEW` service when needed |
| Scattering `REQUIRES_NEW` throughout consumers | Multiple commit points, partial replays | One clear use case/transaction; test propagation |
| Swallowing exceptions in listeners | Publication can be falsely marked completed | Let recoverable errors propagate; separate valid skips |
| Treating registry completed as email sent | Listener may only create a notification job | Track delivery state independently |
| Retrying without idempotency | Duplicate side effects when completion fails | Unique business keys, provider keys, reconciliation |
| Using registry without a recovery policy | Incomplete publications linger forever | Resubmission, limits, backoff, alerts |
| Renaming events without checking old data | Backlogged publications fail deserialization | Fixtures, migrations/upcasters, versioning |
| Logging full registry/event payloads | Sensitive data leaks into observability | Minimization, redaction, RBAC, retention |

## 18. Practice Exercises

### Exercise 1 – Atomicity Between Order and Publication

Suppose `orders` has transaction TX_A and a JDBC registry on the same datasource. Build a two-branch test plan:

- **Commit:** both the order and listener publications exist after commit.
- **Rollback after publish:** neither the order nor publications commit.

Explain why you must confirm a listener is registered in the test: without a subscriber, seeing zero publications in both branches could falsely read as PASS.

### Exercise 2 – Wrong Transaction Manager

An app uses database A for orders and database B for the registry. `OrderService` commits A first, then registry B fails. Describe the inconsistent states that can occur and propose a transactional outbox architecture or proper coordination mechanism. Why do two separate `@Transactional` beans not create an atomic commit across A and B?

### Exercise 3 – After-Commit Database Write

A consumer uses:

```java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void on(OrderPlaced event) {
    jobs.save(new NotificationJob(event.orderId()));
}
```

Analyze how transaction resources may remain bound after commit. Design an appropriate `REQUIRES_NEW` application service, then write an integration test proving the job commits and rolls back if the service throws. Compare with `@ApplicationModuleListener`, which has its own processing transaction.

### Exercise 4 – Crash Between TX_B and Completion

`notifications` committed the job for `OrderPlaced(eventId=A, orderId=O)` yet the JVM died before the registry marked completed. After restart, publication A is resubmitted. Choose a unique key, describe how to check existing state, and design a test preventing two jobs. Why is the registry still showing incomplete an expected state at crash time?

### Exercise 5 – Migrating Old Events

Publications stored from an old release have `orderId` in a different structure. The new release changes the class/package and the listener cannot deserialize. Formulate a strategy covering old payload verification, migrations/upcasters, retry caps, pre-replay testing, and handling unrecoverable publications.

## 19. Pre-Production Checklist

- [ ] Events represent business facts with clear owners and minimal public contracts.
- [ ] `publishEvent(...)` runs inside the appropriate source transaction.
- [ ] Business writes and publication persistence genuinely join the intended transaction.
- [ ] Commit and rollback tests run against a production-like datasource/transaction manager.
- [ ] Registry starter/schema/serializer match the current release.
- [ ] Not assuming atomic commits across multiple datasources.
- [ ] Registry-tracked listeners use supported types/annotations.
- [ ] Consumers run post-commit with appropriate separate transactions.
- [ ] No overuse of `REQUIRES_NEW` or `fallbackExecution`.
- [ ] "Listener completed" is defined for every use case.
- [ ] Retries/resubmission are configured and tested after errors and restarts.
- [ ] Consumers enforce business idempotency and atomic unique constraints.
- [ ] External side effects have idempotency keys or reconciliation mechanisms.
- [ ] Old events in the registry remain deserializable or have migrations.
- [ ] Metrics exist for incomplete count, backlog age, listener errors, and per-module SLAs.
- [ ] Poison-event handling and controlled cleanup/retention procedures exist.
- [ ] Payloads, logs, database backups, and operational tools are protected per data classification.

## 20. Summary

**Integrating the Publication Registry with transactions** solves a core requirement: when a publisher module commits a business fact, the system must preserve a durable trail of work to deliver to transactional listeners; when the publisher rolls back, that work must not be treated as a committed fact. The standard design is **publish inside TX_A**, record publications using persistence participating in that transaction, and **process after commit inside the consumer's TX_B**.

That guarantee **does not eliminate the failure window** between consumer side effects and recording publication completion. Reliable event delivery in Spring Modulith therefore requires **registry persistence, accurate transaction boundaries, retry/resubmission, idempotency, compatibility, testing, and observability** together. When each module shares only public event contracts and owns its own processing state, the system reduces architectural coupling while preserving a clear recovery path whenever an event is not processed cleanly.
