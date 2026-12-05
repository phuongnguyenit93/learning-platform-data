# Post-Commit Errors in Spring Modulith Transactional Event Listeners

## 1. Real-world scenario: order saved, post-processing fails

In a Spring Boot system split into **application modules** with Spring Modulith, the `orders` module records an order and publishes `OrderPlaced`, while `notifications` sends notifications and `inventory` handles stock reservations. Using events instead of direct service calls reduces coupling between modules and protects business ownership.

However, a confusing situation arises when:

1. `OrderService.placeOrder()` saves the order inside a transaction.
2. The `orders` module calls `ApplicationEventPublisher.publishEvent(...)`.
3. `orders`'s transaction **commits successfully**.
4. An `AFTER_COMMIT` listener begins executing.
5. The listener fails while writing a notification job or calling the email provider.

At that point, **the order has already committed**; throwing an exception in step 5 cannot retroactively cancel the order. If the application does not record the failure and lacks recovery capabilities, part of the workflow may remain abandoned indefinitely.

This lesson, **"Post-Commit Errors,"** belongs to the **"Transactional listener"** chapter of **SPRING_MODULITH_APPLICATION_EVENTS**. The lesson focuses on organizing event-driven communication with clear transaction boundaries, handling post-commit exceptions, the event publication registry, retries, idempotency, testing, and observability so modules communicate with loose coupling and high reliability.

### Objectives

After this lesson, you can:

- Pinpoint when an `AFTER_COMMIT` listener runs and the impact of its errors on the source transaction.
- Distinguish synchronous `@TransactionalEventListener` from asynchronous `@ApplicationModuleListener`.
- Understand why writing data inside a post-commit callback requires an appropriate **new** transaction.
- Classify retryable errors, permanent errors, and unknown-outcome side effects.
- Design registries, resubmission, idempotency, and reconciliation for incomplete event publications.
- Test across failure windows: source rollback, post-commit errors, process crash, retries, and duplicate side effects.
- Build an operational runbook without deleting evidence or unfinished work.

> **Core principle:** Errors occurring *after* commit cannot undo the source commit. Turn post-processing failures into **observable, recoverable, and safely replayable** states.

## 2. Timeline: source commit and listener execution are two stages

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as orders: OrderService
    participant DB as Database
    participant E as Spring event infrastructure
    participant N as notifications: listener
    participant S as Mail provider
    C->>O: PlaceOrder (command)
    O->>DB: BEGIN TX_A + save Order
    O->>E: publishEvent(OrderPlaced)
    Note over O,E: Transaction TX_A has not committed yet
    O->>DB: COMMIT TX_A
    DB-->>E: AFTER_COMMIT callback
    E-->>N: Deliver OrderPlaced
    N->>S: Send confirmation
    S--xN: Timeout / error
    Note over N,DB: TX_A already committed and cannot roll back
    N-->>E: Report processing failure
    E-->>E: Publication may remain incomplete
```

The table below separates milestones to prevent misinterpretation:

| Milestone | Action | What is guaranteed | What is **not yet** guaranteed |
|---|---|---|---|
| T1 | Domain creates valid order state | Order creation rules enforced in TX_A | Database committed |
| T2 | `publishEvent(OrderPlaced)` | Event published in Spring application context | Transaction committed; post-commit listener ran |
| T3 | TX_A commits successfully | Order durably persisted per DB guarantees | Email / reservation completed |
| T4 | `AFTER_COMMIT` callback triggered | Post-processing is allowed to begin | Post-processing will definitely succeed |
| T5 | Listener finishes or throws error | Outcome of one consumer is known | Other consumers also succeeded |
| T6 | Registry marks publication complete or incomplete | Infrastructure knows delivery status when properly configured | External side effects executed exactly once |

**Very important:** `publishEvent(...)` usually runs **inside the transaction**, whereas `AFTER_COMMIT` is a **listener execution phase**. Do not mistake putting publish after a `save(...)` call for publishing after commit: `save(...)` and `flush()` do not themselves guarantee the transaction has committed.

### 2.1. Three distinct questions when investigating failures

When seeing logs "OrderPlaced published" followed by "Email failed," do not jump to concluding the order-placement request failed. Ask in order:

1. **Business transaction:** Did the order commit?
2. **Publication:** Was the event recorded for delivery to the target listener?
3. **Consumption:** Which listeners succeeded, which failed, and which side effects actually occurred?

Each question requires different evidence: database/business state, the publication registry, and the consumer's or external system's own state.

## 3. Listener types when errors occur

Not every event-listening annotation shares the same timing or exception semantics.

| Listener | When it runs | How can errors affect things? |
|---|---|---|
| Default synchronous `@EventListener` | While `publishEvent(...)` is called, absent special config | Exception may propagate to publisher, causing TX_A to roll back per rollback rules |
| Default `@TransactionalEventListener` (`AFTER_COMMIT`) | After source transaction commits successfully | Callback errors cannot undo TX_A; exception may propagate up the commit-completion call stack |
| `@TransactionalEventListener(phase = AFTER_ROLLBACK)` | After transaction rolls back | Not for reporting "order placed"; used for rollback cleanup/observation |
| `@TransactionalEventListener(phase = AFTER_COMPLETION)` | After commit **or** rollback | Must be careful with outcome; never assume success |
| `@ApplicationModuleListener` | By Modulith semantics: transactional after-commit, async, own processing transaction | Errors usually do not propagate to HTTP thread; needs registry, logging, error handling, and recovery |

`@TransactionalEventListener` defaults to `AFTER_COMMIT` with `fallbackExecution=false`. If an event is published **without an active transaction**, default transactional listeners are not executed. This can be why "no error appears yet the listener didn't run."

In some applications, `@EventListener` is configured asynchronously via an executor or multicaster, so inspect configuration rather than always assuming synchronous execution. For `@ApplicationModuleListener`, verify exact behavior against your Spring Modulith version and `@EnableAsync`, executor, and transaction manager configuration.

### 3.1. Difference when exceptions are thrown

An exception from a **synchronous `AFTER_COMMIT` listener** can surface on the transaction-completion call stack. The caller receiving an exception or HTTP 500 **does not mean the order wasn't created**: the error can happen **after a successful commit**.

Conversely, errors from an **asynchronous listener** occur on an executor thread. The publisher's HTTP response usually has no knowledge of this outcome. Without observability/registry support, errors easily stay buried in async exception handler logs.

This is a common source of "false negatives": the caller thinks the command failed because it received an error, yet the order already exists. Retrying the command can create a second order unless the command is idempotent. Alongside listener idempotency, provide an **idempotency key for the place-order command** or a lookup API by business request ID.

## 4. Setup example: event and publisher

To focus on post-commit errors, use a public event from the `orders` module:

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
            throw new IllegalArgumentException("Event fields must be present");
        }
    }
}
```

`eventId` identifies **a single fact**; when the same publication is replayed, the logical event ID must stay intact. `orderId` is the order's business ID, and `occurredAt` is when the fact was created per the publisher's convention (not the exact commit timestamp).

Publisher:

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
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock
    ) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public UUID placeOrder(PlaceOrderCommand command) {
        // Hypothetical domain and repository in the orders module.
        Order order = orders.save(Order.place(command));

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                order.id(),
                clock.instant()
        ));

        return order.id();
    }
}
```

`Order`, `OrderRepository`, and `PlaceOrderCommand` are illustrative types; implement them in a real application along with a datasource, transaction manager, and `Clock` bean. The `@Transactional` method must be invoked through a Spring transaction proxy or an active transaction mechanism; self-invocation can keep the annotation from working as expected.

**Event contract:** `OrderPlaced` only confirms `orders` recorded a valid order. It does not assert payment was captured, stock reserved, or email sent. Consumers in other modules must not rely on guarantees the event has not promised.

## 5. `@TransactionalEventListener(AFTER_COMMIT)`: post-commit errors cannot cancel the order

A listener can schedule a notification job after the order transaction completes:

```java
// notifications/internal/OrderNotificationListener.java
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

The source transaction committed before `on(...)` was called. If `scheduleOnce(...)` throws an exception, the fact "the order was successfully saved" **remains true**. The application must decide to:

- Log/alert and let errors propagate when tracking incomplete work is needed.
- Persist publications for resubmission if supporting infrastructure is used.
- Avoid re-invoking the entire `placeOrder()` just to recover notification delivery.

### 5.1. Subtle pitfall: old transaction resources may still be bound to the thread

Under Spring's transaction synchronization mechanism, post-commit callbacks may be invoked while resources such as the original transaction's connection/entity manager **have not been fully released yet**. A repository call inside the callback can appear to "join an existing transaction," yet that transaction already committed and **there is no subsequent commit** for new write operations.

Therefore, with plain `@TransactionalEventListener(AFTER_COMMIT)`, when writing data inside the listener, call a service that opens a **`REQUIRES_NEW`** transaction.

```java
// notifications/internal/NotificationJobService.java
package com.example.shop.notifications.internal;

import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class NotificationJobService {

    private final NotificationJobRepository jobs;

    public NotificationJobService(NotificationJobRepository jobs) {
        this.jobs = jobs;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void scheduleOnce(UUID orderId, UUID sourceEventId) {
        // Custom API: atomic insert / unique business key.
        jobs.insertIfAbsent(orderId, "ORDER_RECEIVED", sourceEventId);
    }
}
```

`NotificationJobRepository.insertIfAbsent(...)` is an illustrative API, not a built-in Spring Data method. The service is Spring-managed and called by the listener **through a bean proxy**, making `REQUIRES_NEW` effective. Calling `this.scheduleOnce(...)` within the same bean can bypass the standard transaction proxy.

### 5.2. Do not confuse the consumer's `REQUIRES_NEW` with the source transaction

Orders' TX_A has already committed. When notifications' service opens TX_B, only notifications' work sits inside TX_B. If TX_B rolls back:

- The order in TX_A **still exists**.
- The notification job of TX_B may **not be written**.
- The listener must report the error so the publication is recognized as incomplete when tracking is configured.
- Recovery must retry the notifications task, not recreate the order.

A `@Transactional(propagation = REQUIRED)` method inside a plain `AFTER_COMMIT` callback might not create a new transaction as expected; do not swap `REQUIRES_NEW` for `REQUIRED` without verifying via persistence tests.

### 5.3. What about non-DB side effects only?

Sending HTTP requests/emails from an `AFTER_COMMIT` callback prevents sending when an order rolls back, yet risks remain:

- Callback fails calling the provider.
- Provider processed the request yet the response was lost.
- JVM dies after commit before the callback executes.
- Provider succeeds yet the application dies before recording completion.

"Running after commit" solves **when to start**, not **reliable delivery** or **exactly-once side effects**. For tasks requiring durability, add a publication registry or transactional outbox and idempotency.

## 6. `@ApplicationModuleListener`: running in a separate transaction from the source

Spring Modulith provides `@ApplicationModuleListener` for writing cross-module listeners with post-commit transactional, asynchronous, and separate-transaction semantics per supported version.

```java
// notifications/internal/OrderPlacedSubscriber.java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedSubscriber {

    private final ConfirmationService confirmations;

    OrderPlacedSubscriber(ConfirmationService confirmations) {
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

`ConfirmationService` and `ScheduleConfirmation` are application-defined. The listener should stay thin: translate the public event contract into a use case in `notifications`, without importing internal repositories from `orders`.

Service example:

```java
// notifications/internal/ScheduleConfirmation.java
package com.example.shop.notifications.internal;

import java.util.UUID;

record ScheduleConfirmation(UUID orderId, UUID eventId) {
    ScheduleConfirmation {
        if (orderId == null || eventId == null) {
            throw new IllegalArgumentException("IDs must be present");
        }
    }
}
```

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
                command.eventId()
        );
    }
}
```

In a Modulith setup where the listener opens its own transaction, `@Transactional` with default `REQUIRED` propagation on the service can join that transaction. **Do not blindly add `REQUIRES_NEW` at every layer** just because an event is being handled. Verify the exact semantics of the annotations and your application's transaction manager.

### 6.1. If the service fails, which transaction rolls back?

```mermaid
sequenceDiagram
    participant O as orders/TX_A
    participant E as Event infrastructure
    participant L as Module listener
    participant S as ConfirmationService/TX_B
    participant D as Database
    O->>D: COMMIT TX_A
    E-->>L: AFTER_COMMIT (async)
    L->>S: schedule(command)
    S->>D: insert notification job
    D--xS: DB timeout / constraint error
    S--xL: Exception, TX_B rolls back
    L--xE: Listener failure
    Note over O,E: TX_A already committed and cannot roll back
```

Depending on configuration/version, transaction TX_B may be opened by the listener annotation and joined by the service, or need to be declared explicitly on the service. The crucial point is that **TX_B's failure never cancels TX_A**, and the infrastructure must receive the failure signal when recovery is needed.

### 6.2. Do not expect HTTP responses to reflect async outcomes

If `POST /orders` returns `201 Created` right after TX_A commits, an async listener may fail one second later. The `201` response must confirm **the order was created** per the API contract, not that the email was delivered.

If business rules require sending the email before returning a response, an async post-commit listener will not meet response timing requirements. Redefine the workflow or response contract rather than assuming the executor will finish fast enough.

## 7. Impact of exceptions across callback types

### 7.1. Synchronous `AFTER_COMMIT`: caller may see an error even though data committed

When a synchronous post-commit callback throws a runtime exception, the error can propagate along the call stack completing the transaction. An API caller may see an exception even though database changes committed successfully. Exact observable behavior depends on the transaction manager and event infrastructure, so test in a real environment.

**Consequence for client retries:** if a client treats every HTTP 500 as "order not created" and resends without an idempotency key, the system may create two orders. The fix is distinguishing post-processing errors from command outcomes and supporting command idempotency keys or status-lookup endpoints.

### 7.2. Async `AFTER_COMMIT`: errors need a dedicated reporting path

Asynchronous listener errors typically cannot be thrown back to the request thread. You must:

- Ensure exceptions are not swallowed inside the listener.
- Inspect async error handling and executor rejections.
- Use registry/persistence to track incomplete publications if the workflow requires reliability.
- Configure alerts, controlled retries, and post-restart replay capabilities.
- Track side-effect status within the consuming module.

### 7.3. `AFTER_COMPLETION` is not `AFTER_COMMIT`

`@TransactionalEventListener(phase = AFTER_COMPLETION)` runs after **either commit or rollback**. Do not send order-confirmation emails from this phase if the message is valid only when the transaction committed.

### 7.4. No transaction: `fallbackExecution` changes the risk profile

With `@TransactionalEventListener(fallbackExecution = true)`, the listener can run when there is no matching transaction. While useful in select cases, there is **no "wait for commit"** on the fallback branch. Enable it only with an explicit contract and test coverage; never enable it merely to paper over a publisher method missing `@Transactional`.

## 8. Classifying post-commit errors before choosing retries

Do not treat all exceptions alike.

| Error group | Examples | Strategy |
|---|---|---|
| **Transient** | DB connection drop, HTTP 503, brief timeout | Bounded retries with backoff when side effects are idempotent |
| **Rate limiting** | HTTP 429 or temporary quota exhaustion | Honor retry-after delays, limit concurrency, and retry |
| **Unknown outcome** | Timeout after provider received request | Query provider status or use idempotency key before retrying |
| **Bad data/contract** | Old event fails deserialization, missing required field | Fix code, add migration/upcaster; do not retry blindly |
| **Deterministic business error** | Invalid state, task expired | Record defined business cancel/skip outcome; do not hide unexpected errors |
| **Auth or configuration** | Bad credentials, missing schema registry | Alert/fix configuration before resubmitting |
| **Process crash** | JVM dies between two steps | Durable registry/outbox, replay, and idempotency |
| **Concurrency race** | Two listeners create job simultaneously | Unique constraint/UPSERT and deduplication on business key |

### 8.1. Why are timeouts especially dangerous?

Suppose a listener calls a payment provider. If the response times out, the provider may already have captured payment while the response was lost. Retrying with a non-idempotent request can charge **twice**.

When external APIs support idempotency keys, pass a stable key and understand its validity window. Without support, reconcile via provider transaction ID or status-query APIs. **Never equate "no response received" with "the provider did nothing."**

### 8.2. A "valid skip" differs from swallowing exceptions

If business logic decides not to send an email because the user opted out of that notification type, the service can record a valid `SKIPPED` outcome and complete normally. Yet if the query checking user preferences fails with a database timeout, returning normally may cause the system to mark it processed without knowing the true answer.

Explicitly model outcomes:

- `COMPLETED`: use case completed per contract.
- `SKIPPED`: business rules allow skipping and the reason is recorded appropriately.
- `FAILED_RETRYABLE`: incomplete, recoverable later.
- `FAILED_PERMANENT`: cannot recover automatically; requires an explicit decision.

The status names above are **application-defined examples**, not built-in Spring Modulith enums.

## 9. Do not catch and swallow recoverable errors

Anti-pattern:

```java
// Do not do this if errors must be retried or investigated.
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        confirmations.schedule(new ScheduleConfirmation(
                event.orderId(), event.eventId()
        ));
    } catch (RuntimeException ex) {
        log.warn("Could not schedule: {}", ex.getMessage());
        // Returns normally => publication may be marked complete.
    }
}
```

When publication completion relies on the listener finishing without throwing, swallowing exceptions lets the infrastructure treat the event as processed **even though the job failed**. A task that should have been retried disappears silently.

Better approach:

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        confirmations.schedule(new ScheduleConfirmation(
                event.orderId(), event.eventId()
        ));
    } catch (TransientSchedulingException ex) {
        log.warn(
                "schedule-failed eventId={} cause=TRANSIENT",
                event.eventId()
        );
        throw ex;
    }
}
```

`TransientSchedulingException` is an illustrative application-defined exception type. Often it is cleaner **not to catch in the listener at all unless adding useful context**: let errors from the application service propagate to the infrastructure.

Do not log raw events or sensitive payload/response data. If exception messages contain tokens, emails, or addresses, apply redaction rules at emission and in the logging pipeline.

### 9.1. Should permanent exceptions propagate to the registry?

If an error stems from an incompatible event contract, letting the exception propagate keeps the publication incomplete so operators spot it. However, continuous automated retries are futile until code/schema is fixed.

Separate the **incomplete signal** from the **retry policy**. Store/quarantine the publication and require intervention rather than faking completion or looping forever.

## 10. Event publication registry: knowing which listener is incomplete

Spring Modulith provides an **event publication registry** tracking event delivery to transactional listeners. When choosing an appropriate durable persistence starter (such as JDBC or JPA depending on the release), publications can be persisted to observe and recover incomplete executions.

Suppose one `OrderPlaced(eventId=A)` has three consumers:

| Fact | Listener | Logical status | Action |
|---|---|---|---|
| `OrderPlaced(A)` | `notifications` | Incomplete due to timeout | Inspect outcome, fix fault, resubmit appropriately |
| `OrderPlaced(A)` | `inventory` | Completed | Do not re-run needlessly |
| `OrderPlaced(A)` | `analytics` | Completed | Keep existing result |

This illustrates **per-listener** status, not an official table/enum layout for every Spring Modulith version.

```mermaid
flowchart TD
    A["orders: business transition in TX_A"] --> B["publishEvent(OrderPlaced)"]
    B --> C["Record publication when persistence is configured"]
    C --> D{"Does TX_A commit?"}
    D -->|"Rollback"| E["Do not treat as committed fact"]
    D -->|"Commit"| F["AFTER_COMMIT listener"]
    F --> G{"Listener completes?"}
    G -->|"Yes"| H["Publication completed"]
    G -->|"Error"| I["Publication incomplete"]
    I --> J["Investigate + retry / resubmission"]
    J --> F
```

### 10.1. The registry does not guarantee everything automatically

The following claims are **unsafe** without checking version and configuration:

- "Simply calling `publishEvent` gives durable persistence."
- "Every `@EventListener` is tracked by the registry."
- "Events automatically retry indefinitely with ideal backoff."
- "Recording a publication guarantees side effects happen once."
- "Any post-commit error can roll back the business transaction."
- "The registry automatically handles data retention, privacy, and schema compatibility."

The registry is part of **reliable publication**, not a message broker with every built-in guarantee. Choose the starter, database, transaction manager, serializer, schema/migrations, and resubmission mechanism for your release.

### 10.2. Durable and atomic configuration

When business work and publications are written in **the same database transaction** under a supported configuration, if TX_A rolls back, publications are not treated as facts to process. When TX_A commits, a pending delivery record survives even if the process dies before the listener runs.

If business data lives in DB_A while the registry lives in DB_B or events go to broker C, **do not assume cross-system atomic commits**. Review transaction boundaries and adopt a transactional outbox or reliable coordination strategy.

### 10.3. Recovery is an active workflow, not just "having a registry"

Define explicitly:

1. **Detection:** find incomplete publications and backlog age.
2. **Diagnosis:** classify exceptions and check whether side effects already happened.
3. **Recovery:** trigger resubmission/replay via the configured release mechanism.
4. **Safety:** idempotency, concurrency control, and policies for expired data.
5. **Completion:** mark complete once the consumer fulfills its contract.
6. **Retention:** purge completed publications and manage backlogs per policy.

Querying/marking/resubmission APIs vary across Modulith versions. Never copy registry method names from examples for a different release without verifying your actual dependencies.

## 11. Post-commit failure windows: crash before dispatch and after side effect

Two failure windows are critical.

### 11.1. TX_A committed, process dies before listener starts

Using only in-memory callbacks without durable publication persistence risks losing work. When "never drop notification/reservation steps" is required, use a durable publication registry/outbox with post-restart recovery.

Manually calling `publishEvent(...)` after the transactional method returns **does not solve** this case either, because the process can still die between **commit** and **publish**.

### 11.2. Side effect succeeded, completion not marked yet

```mermaid
sequenceDiagram
    participant R as Publication registry
    participant L as Listener
    participant P as External provider
    R-->>L: Deliver OrderPlaced(A)
    L->>P: Send with stable idempotency key
    P-->>L: Accepted / executed
    Note over L,R: Crash before recording completion
    R-->>L: Resubmit incomplete publication
    L->>P: Retry same request
    Note over L,P: Must deduplicate or reconcile
```

From the infrastructure's perspective, the publication is still incomplete. Yet **the email/payment may already have occurred**. Without idempotency or reconciliation on replay, one fact can produce multiple side effects.

Therefore:

- **At-least-once attempts** is the realistic model when designing consumers with retries.
- **Exactly-once effects across databases and providers** do not emerge automatically from the registry.
- Every consumer needs an appropriate business key or event-processing key.
- Account for the gap between "provider did it" and "application recorded success."

## 12. Idempotency in transactional listeners

### 12.1. Choose keys by business semantics

| Goal | Candidate key | Reason |
|---|---|---|
| Process one fact once per consumer | `(consumerName, eventId)` | Re-delivering the same event does not create new processing |
| One confirmation email per order | `(orderId, notificationType)` | Two distinct facts might request the same email |
| One specific stock reservation request | `reservationRequestId` | An order may validly have multiple reservation batches |
| One payment call at provider | Stable provider-supported idempotency key | Prevents duplicates across external system boundary |

Do not use bare `orderId` to block **all** events for an order, since `OrderPlaced` and `OrderCancelled` are two distinct valid facts.

### 12.2. A notification job pattern safer than "check then insert"

Illustrative PostgreSQL schema:

```sql
CREATE TABLE notification_jobs (
    id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    notification_type VARCHAR(50) NOT NULL,
    source_event_id UUID NOT NULL,
    status VARCHAR(24) NOT NULL,
    CONSTRAINT uq_notification_business UNIQUE (order_id, notification_type)
);
```

At persistence level, use an atomic statement, e.g. in PostgreSQL:

```sql
INSERT INTO notification_jobs(
    id, order_id, notification_type, source_event_id, status
) VALUES (
    :jobId, :orderId, 'ORDER_RECEIVED', :eventId, 'PENDING'
)
ON CONFLICT (order_id, notification_type) DO NOTHING;
```

This is **PostgreSQL** syntax, not portable SQL for every database. It assumes a domain rule "at most one `ORDER_RECEIVED` job per order." For notification types that may validly repeat, design the unique key differently.

**Anti-pattern**:

```java
// Two consumers can simultaneously observe no existing row.
if (!jobs.exists(orderId, "ORDER_RECEIVED")) {
    jobs.save(new NotificationJob(orderId, "ORDER_RECEIVED"));
}
```

Check-then-insert without an atomic constraint is unsafe under concurrent retries. Even with a unique constraint, handle conflicts per your database and avoid issuing further writes inside a transaction already marked failed.

### 12.3. A durable job still differs from a delivered email

A listener can finish once it creates a job row in the database. `OrderPlaced` publication for notifications is then considered complete **under the "schedule job" contract**. Yet another worker still has to send the email:

```text
OrderPlaced committed
      |
      v
Notification listener
      |
      v
Notification job PENDING (committed)
      |
      v
Delivery worker -> Email provider -> update SENT/FAILED
```

Two sets of metrics are needed:

- **Publication backlog:** listener has not created the job yet.
- **Delivery backlog:** job exists yet has not finished sending.

Monitoring only the registry can falsely suggest "email delivery is healthy" while the delivery worker is failing.

## 13. Retries, backoff, and errors not to auto-retry

Retries help when errors are **transient** and operations are **safe to repeat**. A reference policy:

| Resubmission after failure | Illustrative wait | Condition |
|---|---|---|
| 1 | 10 seconds | Timeout/503, side effect is idempotent |
| 2 | 1 minute | Service still down |
| 3 | 5 minutes | Still within SLA and attempt limits |
| 4 | 30 minutes | Only if still business-relevant |
| Beyond limit | Quarantine/alert/investigate | No blind retries, no fake completion |

**This is an application-chosen policy**, not a Spring Modulith default. In practice, consider exponential backoff, jitter, max attempts, circuit breakers, timeouts, rate limits, and worker concurrency.

### 13.1. Distinguish in-listener retry from durable resubmission

- **In-process retry inside the same listener run:** multiple calls before the method exits; helps smooth brief network blips yet cannot survive a process crash without persistence.
- **Resubmission of incomplete publications:** an independent recovery process backed by registry/outbox, running after restart or on a configured schedule.

If in-listener retries exhaust their limit, the listener should propagate the error so the infrastructure records incomplete status for recovery. Catching and returning risks falsely marking the publication complete.

### 13.2. Poison events

An old event failing deserialization after package/class renames or missing a required field is a **poison event**. Retrying the exact same failure thousands of times fixes nothing. You should:

1. Identify the affected record/schema/serializer.
2. Stop futile retry loops or throttle processing.
3. Fix compatibility via upcasters or migrations.
4. Test recovery in a controlled environment.
5. Mark completed/abandoned only with business justification and recorded rationale.

Never delete publications just to "keep the dashboard clean" while business steps remain unfinished.

## 14. Data, access rights, and replays days later

An `OrderPlaced` event might carry only `orderId`. A post-commit listener may query additional fields via the owning module's public API, yet that data can change **after the fact occurred**.

For instance, a customer changes their email between order placement and retry. Consumers must decide:

- Send to **the email at order time** or **the current email**?
- If the customer revoked notification consent, is sending days later still valid?
- If the order was cancelled, should an old event create a new job?
- If data was deleted, could replay accidentally "resurrect" state?

Include minimal snapshots when the domain demands historical values; otherwise, use controlled public read APIs and check current state. Never put JPA entities, access tokens, addresses, or card numbers into payloads merely for consumer "convenience."

A persistent registry means payloads and metadata appear in databases, backups, and logs. Enforce read permissions, encryption/retention, and serializer compatibility per data policy.

## 15. Observability: measure post-commit failures, not just published counts

A system logging only at `publishEvent(...)` cannot conclude listeners succeeded. Monitor the **full lifecycle**:

| Signal | Question answered | How to interpret |
|---|---|---|
| `eventId`, event type, source module | Which fact is being delivered? | For tracing; does not prove completion |
| Business transaction commit result | Did the order persist successfully? | Distinguishes order creation errors from post-processing errors |
| Incomplete publication count | Which listeners are pending/failed? | Requires backlog analysis |
| Oldest incomplete age | Has any event breached SLA? | Detects stuck backlogs |
| Listener attempts/error class | What kind of error and how many tries? | Guides retry vs. investigation |
| Executor queue/rejected tasks | Thread congestion or task rejections? | Tune concurrency and recovery |
| Job `PENDING`/`FAILED` | Listener created job, yet delivery is pending? | Do not conflate with registry |
| External provider receipt/idempotency key | Did provider accept the side effect? | Reconcile on timeouts |
| Deserialization failures | Old publications unreadable? | Check schema/version compatibility |

### 15.1. Selective logging

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    log.info(
            "handle-start type={} eventId={} consumer={}",
            "OrderPlaced", event.eventId(), "OrderPlacedSubscriber"
    );

    try {
        confirmations.schedule(new ScheduleConfirmation(
                event.orderId(), event.eventId()
        ));
        log.info("handle-completed eventId={}", event.eventId());
    } catch (RuntimeException ex) {
        log.error("handle-failed eventId={} consumer={}",
                event.eventId(), "OrderPlacedSubscriber", ex);
        throw ex;
    }
}
```

The snippet above is an illustrative fragment inside a class with existing dependencies/logger. **Never log whole events** or unsanitized exceptions containing sensitive provider data. Even IDs can correlate to individuals; classify and protect logs.

In async execution, trace context/MDC may not automatically propagate across executors; configure propagation per your observability stack. Do not assume Spring Boot Actuator exposes all publication metrics automatically without checking starter/version/config.

### 15.2. Distinguish technical alerts from business impact

An analytics publication delayed by five minutes may be far less severe than a five-minute stock-reservation delay in a flow that expires unpaid orders. Base alerts on **consumer SLAs and business state**, not raw backlog counts alone.

## 16. Testing post-commit errors: split into clear layers

Tests must answer **distinct questions**:

1. Did the publisher emit the right event for a valid order?
2. Did the `AFTER_COMMIT` listener skip the event if TX_A rolled back?
3. Did a post-commit listener error leave TX_A's data intact?
4. When the listener writes to DB, did TX_B roll back on error?
5. Did the registry recognize the failure as an incomplete publication?
6. On replay, did the consumer avoid duplicate side effects?

Do not treat a passing `PublishedEvents` test as proof for all six requirements.

### 16.1. Testing the publisher with Spring Modulith

```java
// Place test in a package matching OrderService visibility.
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
    void publishesOrderPlacedAfterValidTransition() {
        // Fixture implemented by the project.
        PlaceOrderCommand command = OrderFixtures.validCommand();
        var orderId = orders.placeOrder(command);

        assertThat(events.ofType(OrderPlaced.class))
                .anySatisfy(event ->
                        assertThat(event.orderId()).isEqualTo(orderId));
    }
}
```

`OrderFixtures` and domain types must be defined by the application. This test only verifies the event was published; it **does not prove** commit, delivery, or listener completion.

### 16.2. Testing post-commit and rollback callbacks with `TransactionTemplate`

To verify **phase**, create a synchronous `@TransactionalEventListener(AFTER_COMMIT)` probe and drive real transactions. The example below assumes a datasource, transaction manager, Spring test support, and `OrderPlaced`.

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
@Import(AfterCommitPhaseTests.ProbeConfig.class)
class AfterCommitPhaseTests {

    @Autowired TransactionTemplate tx;
    @Autowired ApplicationEventPublisher publisher;
    @Autowired Probe probe;

    @Test
    void runsForCommitButNotForRollback() {
        probe.clear();

        var committed = new OrderPlaced(
                UUID.randomUUID(), UUID.randomUUID(), Instant.now()
        );

        tx.executeWithoutResult(status -> publisher.publishEvent(committed));
        assertThat(probe.received()).contains(committed);

        probe.clear();

        var rolledBack = new OrderPlaced(
                UUID.randomUUID(), UUID.randomUUID(), Instant.now()
        );

        tx.executeWithoutResult(status -> {
            publisher.publishEvent(rolledBack);
            status.setRollbackOnly();
        });

        assertThat(probe.received()).doesNotContain(rolledBack);
    }

    @TestConfiguration
    static class ProbeConfig {
        @Bean Probe probe() {
            return new Probe();
        }
    }

    static class Probe {
        private final List<OrderPlaced> events =
                new CopyOnWriteArrayList<>();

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

The test uses a **synchronous phase probe**; therefore it **does not assert** that asynchronous `@ApplicationModuleListener` callbacks finished. When testing inside a full application, ensure test events do not trigger unintended production listeners (via appropriate test module/fixture setup).

### 16.3. Testing that post-commit exceptions leave data intact

An essential integration test:

1. Create a test order table/entity inside transaction TX_A.
2. Register a **synchronous** `@TransactionalEventListener(AFTER_COMMIT)` listener configured to throw a controlled test exception.
3. Perform a real transaction commit, catching the exception (if the framework propagates it to the caller).
4. Query the data in a **new transaction** and verify the order still exists.
5. Verify the error was recorded on the expected observability channel.

**Never conclude a rollback happened merely because the test caught an exception**: re-read the database. Nor should you use an async listener expecting exceptions to always throw back onto the test thread; async tests must assert publication/side-effect states with bounded waits.

Pseudocode illustrating expected assertions:

```text
arrange: synchronous AFTER_COMMIT listener will throw
act:     create order + publish OrderPlaced + commit TX_A
assert:  a post-commit callback failure is observed
assert:  a new transaction still reads the committed order
assert:  no claim that notification work has completed
```

### 16.4. Testing consumer's `REQUIRES_NEW`

Database integration tests must confirm:

- When TX_A commits, `NotificationJobService.scheduleOnce(...)` actually commits TX_B.
- When the service throws inside TX_B, no job is persisted while the order in TX_A remains intact.
- The listener does not swallow exceptions causing the publication to look completed.
- When retrying the same event, the business unique key prevents duplicate jobs.

If a test mocks the repository, it only checks service invocations, **not transaction propagation** or database constraints.

### 16.5. Testing registry and recovery

With event publication persistence configured per your release, the verification flow:

| Step | Action | Expectation |
|---|---|---|
| 1 | Commit `OrderPlaced` via real publisher | Business state and publication match transaction |
| 2 | Make listener throw an exception | Publication is detected as incomplete |
| 3 | Restore service then invoke resubmission | Listener retries per policy |
| 4 | Verify consumer fulfills use-case contract | Publication transitions to completed |
| 5 | Replay same fact / simulate crash after side effect | No duplicate business outcome created |
| 6 | Test old event with different schema | Deserializes cleanly or hits controlled migration/error |

Registry/resubmission API names depend on Modulith versions, so use the exact APIs and starters of your running application—**do not invent a generic method name across releases**.

### 16.6. Async listener tests must await conditions

A test can await the notification job appearing or the publication transitioning to completed **within a bounded timeout**. Never use `Thread.sleep(1000)` as reliable proof: slow CI or executors will make tests flaky. If using Awaitility, add the dependency and configure it; that is an option, not a default feature of every project.

**Note:** `@Transactional` test methods in Spring Test usually roll back automatically afterward. To prove an `AFTER_COMMIT` listener ran, commit real transactions via `TransactionTemplate` or appropriate test transaction tooling.

## 17. Production incident investigation workflow

When an alert "`OrderPlaced` publication to notifications incomplete" fires:

1. **Identify fact and consumer:** event type, event ID, which listener, publication age; do not dump sensitive payloads indiscriminately.
2. **Verify TX_A:** Did the order genuinely commit? Is its current status still eligible for notification?
3. **Verify TX_B:** Does a notification job or partial consumer evidence exist?
4. **Check provider:** Is there a receipt or request ID proving the side effect already happened?
5. **Classify error:** timeout, rate limit, bug, data, schema, permissions, executor, or process crash?
6. **Verify idempotency:** Will resubmitting duplicate actions? Are keys and constraints active?
7. **Fix root cause:** restore service, fix config, run migration, or repair state.
8. **Bounded resubmission:** use your version's official recovery mechanism; avoid concurrent uncontrolled replays.
9. **Re-verify outcome:** publication completes, job/delivery is accurate, no duplicate side effects.
10. **Record follow-ups:** add tests, alerts, retry limits, runbooks, or contract refinements.

**Do not:** delete incomplete publications just to silence alerts; replay the entire order-creation command when only post-processing failed; bulk-replay events before verifying idempotency.

## 18. Anti-patterns and fixes

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Assuming post-commit exception rolls back TX_A | API errors yet order was created | Check business state; decouple command result from post-processing |
| `@EventListener` sends email at publish time | Sends before commit/rollback | Process after commit if business rules allow |
| Writing repository in plain `AFTER_COMMIT` with `REQUIRED` untested | May lack a new commit | Call an appropriate `REQUIRES_NEW` service |
| Putting `REQUIRES_NEW` on every layer when `@ApplicationModuleListener` already opens a TX | Confusing nested transactions | Choose propagation per use case, test realistically |
| Catching exception and returning normally | Publication falsely marked complete | Propagate recoverable errors or record explicit business outcome |
| Treating HTTP 500 as "order not committed" | Client retries create duplicate orders | Command idempotency + result lookup |
| In-memory post-commit callbacks only | Crashes lose pending work | Durable registry/outbox when required |
| Unconditionally retrying external timeouts | Can send duplicate emails/charges | Idempotency keys + reconciliation |
| Check-then-insert job without unique constraint | Races on redelivery | Atomic insert and business unique constraint |
| Treating registry as a complete retry engine | Stuck publications go unhandled | Configure resubmission, backoff, alerts |
| Replaying old events without checking schema/consent | Deserialization errors or expired-consent sends | Compatibility, retention, and current-policy checks |
| Logging only "publish success" | Blind to listener failures | Monitor incomplete publications and delivery state |

## 19. Hands-on exercises

### Exercise 1 — "HTTP 500 yet the order was created"

An order is saved and TX_A commits, yet a synchronous `@TransactionalEventListener(AFTER_COMMIT)` throws an exception. The client sees an error and resends the request.

Answer: why does the first order still exist? Design an idempotency key for the place-order command and a way for the client to query the outcome. Explain why throwing inside a listener cannot roll back an already-committed transaction.

### Exercise 2 — Writing to the database from a post-commit callback

A plain listener reads:

```java
@TransactionalEventListener
void on(OrderPlaced event) {
    notificationRepository.save(new Notification(event.orderId()));
}
```

Analyze the risk of transaction resources still bound after commit and fix it with a separate service using `@Transactional(propagation = REQUIRES_NEW)`. Then propose an integration test proving the notification actually commits and rolls back when the service fails.

### Exercise 3 — Incomplete registry and replay

An `OrderPlaced(A)` publication to `inventory` succeeded, while `notifications` failed. Design tests and a resubmission workflow **only for the incomplete part**, without re-running `inventory`'s side effect. Explain the role of idempotency even when the registry tracks per-listener status.

### Exercise 4 — Unsure whether email was sent

A listener calls an email provider, the request times out, and the application restarts. Define:

- Idempotency keys for the provider and business job.
- Where to inspect side-effect status.
- Retry/backoff, attempt limits, and reconciliation conditions.
- Which metrics/alerts detect the incident.
- When retries must stop and an operator must step in.

### Exercise 5 — Build a post-commit test matrix

Create a two-dimensional table: **TX_A commit/rollback** vs. **listener success/fail/crash**. For each cell, determine business state, notification job, publication status, and recovery action. Mark outcomes **that cannot be inferred** without knowing whether registry persistence or idempotency is configured.

## 20. Project adoption checklist

- [ ] Events describe facts owned by the publishing module.
- [ ] Publishers call `publishEvent(...)` inside the right business transaction, without confusing publish with commit.
- [ ] Listeners requiring durable facts use `AFTER_COMMIT`/`@ApplicationModuleListener` with proper semantics.
- [ ] `AFTER_COMPLETION` is never treated as if it ran only after successful commit.
- [ ] Tests cover non-transactional publishing and `fallbackExecution` behavior.
- [ ] DB writes inside plain `AFTER_COMMIT` open an appropriate **new** transaction.
- [ ] Synchronous post-commit exceptions are distinguished from asynchronous exceptions.
- [ ] API clients have a way to check command outcomes/idempotency when responses are ambiguous.
- [ ] Listeners do not swallow recoverable errors.
- [ ] A durable registry or outbox is present when losing publications on crash is unacceptable.
- [ ] Resubmission/retry policies, timeouts, backoff, attempt caps, and poison-event procedures exist.
- [ ] Consumers are idempotent on the right business key; database unique constraints are tested.
- [ ] Non-DB side effects use idempotency keys or reconciliation.
- [ ] Tests cover commit/rollback, post-commit exceptions, TX_B rollback, replays, and duplicates.
- [ ] Incomplete publications, oldest backlog age, and delivery statuses are monitored.
- [ ] Rules protect payloads across registry tables, logs, traces, and backups.

## 21. Summary

**Post-commit errors** represent a pivotal design boundary for transactional event listeners. Once Spring commits TX_A, a failing `AFTER_COMMIT` callback **cannot reverse the business change**. With synchronous listeners, callers may still see exceptions; with asynchronous listeners, dedicated observability channels are required. When writing data from a plain `@TransactionalEventListener(AFTER_COMMIT)`, ensure an appropriate new transaction, typically via a `REQUIRES_NEW` service. With `@ApplicationModuleListener`, understand and verify the separate transaction managed by the framework.

To keep Spring Modulith cross-module communication both loosely coupled and reliable, combine **well-defined event contracts, post-commit boundaries, event publication persistence, controlled retries/resubmission, idempotency, reconciliation, and integration tests**. Never conflate "order committed," "event published," "listener completed," and "external side effect succeeded": each milestone has its own failure modes, states, and ways to prove correctness.
