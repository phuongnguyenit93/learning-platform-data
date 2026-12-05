# @TransactionalEventListener in Spring Modulith

## 1. Why do we need listeners bound to the transaction lifecycle?

In a Spring Boot application designed with **Spring Modulith**, multiple application modules exchange information via application events. For example, `ordering` records that an order has been paid, `notification` schedules sending a receipt, and `analytics` updates reports. If the receiving module handles the event before the order-creation transaction commits, the system could generate a notification for an order that ultimately gets rolled back.

A domain event such as `OrderPaid` represents a **business fact**. However, the `ApplicationEventPublisher.publishEvent(...)` call can occur **while the publisher's transaction is still open**. Therefore, we must distinguish:

1. **Event publication time**: the publisher method publishes an event object.
2. **Transaction completion time**: the publisher's data commits or rolls back.
3. **Listener execution time**: can be within the source transaction, after commit, after rollback, or after transaction completion.

Spring Framework's **`@TransactionalEventListener`** annotation lets you declare an event listener that is triggered according to a **transaction phase**, rather than always running immediately when the event is published. This is the foundation for choosing the right timing for listeners in Spring Modulith, especially when inter-module communication must adhere to the principle "react only after the source data has been committed."

Within the **SPRING_MODULITH_APPLICATION_EVENTS** learning scope, understanding this annotation helps you design publishers/listeners, handle post-commit work, protect module boundaries, and integrate with the Event Publication Registry, retries, idempotency, testing, and reliable event observability.

> **Key takeaway:** `@TransactionalEventListener` determines **when** a listener is invoked in the transaction lifecycle. It does **not by default** make the listener asynchronous, does not automatically open a new transaction for post-commit side effects, and does not itself provide durable event delivery guarantees.

## 2. Basic mechanism

The publisher is typically placed inside an application service annotated with `@Transactional`:

```java
@Transactional
public UUID pay(UUID orderId) {
    orders.markPaid(orderId);
    events.publishEvent(new OrderPaid(orderId));
    return orderId;
}
```

When the method publishes the event, Spring forwards the event to the listener-registration infrastructure. For `@TransactionalEventListener`, execution of the listener method is **bound to transaction synchronization** and the configured phase. For example:

```java
import org.springframework.transaction.event.TransactionalEventListener;

@TransactionalEventListener
public void on(OrderPaid event) {
    // By default, runs only after the publisher commits.
}
```

The default phase is **`TransactionPhase.AFTER_COMMIT`**. If the publisher rolls back, the post-commit listener **does not execute**. If the publisher publishes an event when **no transaction is active**, the transactional listener is also **not invoked** by default (unless `fallbackExecution = true` is configured).

```mermaid
flowchart TD
    A["@Transactional service modifies data"] --> B["publishEvent(OrderPaid)"]
    B --> C{"How does the transaction end?"}
    C -->|Commit| D["@TransactionalEventListener AFTER_COMMIT"]
    C -->|Rollback| E["Do not invoke AFTER_COMMIT listener"]
    D --> F["Listener handles post-commit work"]
```

**Note:** events are dispatched via the **in-JVM** application event mechanism, not written to Kafka/RabbitMQ by default. Using a message broker or guaranteeing delivery across multiple processes requires a separate integration adapter/contract.

## 3. Four TransactionPhase values to know

The annotation supports the `phase` attribute with four values:

| Phase | When it executes | Common purpose | Caveat |
| --- | --- | --- | --- |
| `BEFORE_COMMIT` | Before the source transaction commits | Additional validation, internal audit logging needing the same transaction | An exception can prevent the transaction from committing |
| `AFTER_COMMIT` | After the source transaction commits successfully | Triggering post-processing effects from committed data | Does not have a new write transaction by default |
| `AFTER_ROLLBACK` | After the source transaction rolls back | Logging, metrics, or observing failures | Must not be interpreted as having committed business state |
| `AFTER_COMPLETION` | After the transaction finishes, whether committed or rolled back | Cleanup/observation at the end of the transaction lifecycle | Distinguishing the outcome requires additional event/context |

Explicit configuration values:

```java
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@TransactionalEventListener(phase = TransactionPhase.BEFORE_COMMIT)
void beforeCommit(OrderPaid event) { /* ... */ }

@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void afterCommit(OrderPaid event) { /* ... */ }

@TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
void afterRollback(OrderPaid event) { /* ... */ }

@TransactionalEventListener(phase = TransactionPhase.AFTER_COMPLETION)
void afterCompletion(OrderPaid event) { /* ... */ }
```

The methods above only illustrate the API. You should not create four listeners for **the same business logic** just because four phases exist: each listener must have a clear purpose, and in a real application, the methods must be registered on a Spring bean.

### 3.1. Illustrative sequence

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant TX as Transaction manager
    participant L as Transactional listener
    P->>TX: Start TX-A
    P->>P: Modify data and publishEvent
    P->>TX: Request commit
    TX-->>L: BEFORE_COMMIT
    alt Commit succeeds
        TX->>TX: Commit data
        TX-->>L: AFTER_COMMIT
        TX-->>L: AFTER_COMPLETION
    else Rollback
        TX->>TX: Rollback data
        TX-->>L: AFTER_ROLLBACK
        TX-->>L: AFTER_COMPLETION
    end
```

The diagram shows the logical lifecycle; it does not claim all four methods execute in a single transaction. `BEFORE_COMMIT` may not be called if the transaction is already marked for rollback before the commit step begins. `AFTER_COMMIT` and `AFTER_ROLLBACK` are mutually exclusive depending on the transaction outcome.

## 4. BEFORE_COMMIT: work that truly belongs in the same transaction

The `BEFORE_COMMIT` phase suits an operation that **must succeed before commit is allowed** and can share the source transaction. For example, a module needs to write a mandatory audit record in the **same database** and same transaction boundary.

```java
// Example within the same data responsibility boundary.
@Component
class AuditTrailListener {

    private final AuditRecordRepository audit;

    AuditTrailListener(AuditRecordRepository audit) {
        this.audit = audit;
    }

    @TransactionalEventListener(phase = TransactionPhase.BEFORE_COMMIT)
    public void on(OrderPaid event) {
        audit.appendPaidOrderAudit(event.orderId(), event.eventId());
    }
}
```

In this example, `AuditRecordRepository` must use the **same transaction manager/resource** as the committing transaction. If the audit operation fails and the exception propagates, the commit can be blocked / the transaction rolled back according to Spring's mechanism.

However, **do not use a `BEFORE_COMMIT` listener to hide core invariants** that belong in the owning module's domain/application service. If a condition decides whether payment is valid, check it explicitly before recording `PAID`. A pre-commit listener can be useful for transaction-dependent policies, but an unpredictable chain of listeners is not the best place to keep critical business rules.

Do not call an email provider or external system in `BEFORE_COMMIT` hoping a SQL rollback will recall the sent email. A database transaction does not cover side effects in external services.

## 5. AFTER_COMMIT: the common choice for cross-module reactions

When a module needs to **rely on committed data**, `AFTER_COMMIT` is the appropriate phase. For example, `notification` should only schedule a receipt once `ordering` has successfully committed the paid status.

```java
// notification/internal/PaidReceiptListener.java
package com.example.shop.notification.internal;

import com.example.shop.ordering.OrderPaid;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class PaidReceiptListener {

    private final ReceiptScheduler receiptScheduler;

    PaidReceiptListener(ReceiptScheduler receiptScheduler) {
        this.receiptScheduler = receiptScheduler;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderPaid event) {
        receiptScheduler.scheduleOnce(event);
    }
}
```

Worth noting: simply declaring `@TransactionalEventListener` **does not make the `on(...)` method asynchronous**. Unless you add `@Async` or a separate mechanism, the listener typically executes synchronously on the thread completing the transaction, meaning the caller may still incur the listener's latency. Running after commit does not mean "return the HTTP response before the listener finishes."

### 5.1. An important pitfall: after commit does not mean a new transaction

Under Spring's transaction synchronization mechanism, in the `AFTER_COMMIT` phase (and similarly `AFTER_ROLLBACK`/`AFTER_COMPLETION`), the source transaction **has already completed**, yet resources such as the JDBC connection or persistence context **may not be cleaned up immediately**. A data access operation in the listener may appear to still participate in the old transaction's resource, **but there will be no new commit for that change**.

Therefore, this code is not enough to guarantee new data will be durably persisted:

```java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void on(OrderPaid event) {
    receiptRepository.save(new ReceiptRequest(event.orderId()));
    // Risk: there is no transaction to commit new data as intended.
}
```

To properly write to the database after commit, invoke **another Spring bean that explicitly opens a new transaction**:

```java
// notification/internal/ReceiptScheduler.java
package com.example.shop.notification.internal;

import com.example.shop.ordering.OrderPaid;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
class ReceiptScheduler {

    private final ReceiptRequestRepository requests;

    ReceiptScheduler(ReceiptRequestRepository requests) {
        this.requests = requests;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void scheduleOnce(OrderPaid event) {
        requests.insertPendingOnce(event.orderId(), event.eventId());
    }
}
```

`ReceiptRequestRepository.insertPendingOnce(...)` is an internal API that must be implemented with a unique constraint per order/receipt type. The method is invoked through a Spring-managed bean so that `REQUIRES_NEW` propagation takes effect. **Do not place `@Transactional(REQUIRES_NEW)` on a private method and call it within the same bean**, because self-invocation can bypass the proxy.

In scenarios that only read data or write logs, a new transaction may not be needed. However, for **durable database writes** after commit, you must intentionally define a transaction boundary.

## 6. AFTER_ROLLBACK and AFTER_COMPLETION: knowing the transaction has ended

`AFTER_ROLLBACK` is appropriate when you need to know a transaction **has failed**, such as recording metrics or logging an unsuccessful processing attempt:

```java
@Component
class PaymentAttemptObserver {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
    public void onRollback(PaymentAttempted event) {
        // Record metrics/logs about the rolled-back transaction.
        // Do not assume payment was successfully recorded.
    }
}
```

The `PaymentAttempted` event must be published **within the monitored transaction**. Naturally, if rollback occurs due to an error before the event is published, the listener above will have no event to receive.

`AFTER_COMPLETION` is used when the action applies after either outcome:

```java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMPLETION)
public void onTransactionFinished(PaymentAttempted event) {
    // For example, clean up a separately managed resource.
}
```

Do not infer a "paid" state just because `AFTER_COMPLETION` ran, because this phase **runs after either commit or rollback**.

If you want to **durably save a failure record** to the database from `AFTER_ROLLBACK`, you must persist it in a new transaction (for example, delegating the call to a `REQUIRES_NEW` service). A rolled-back transaction cannot be used to commit a new audit record.

For external alerts sent during the post-rollback phase, consider duplicate events, sensitive information, and cases where another transaction rolls back for technical reasons; do not treat every rollback as a business outcome such as "payment declined."

## 7. Distinguishing @EventListener, @TransactionalEventListener, and @ApplicationModuleListener

| Characteristic | `@EventListener` | `@TransactionalEventListener` | `@ApplicationModuleListener` |
| --- | --- | --- | --- |
| Transaction dependency | Not required | Yes, requires a transaction by default | Yes, uses the transactional listener model |
| Typical timing | When event is published | Default `AFTER_COMMIT` | After commit |
| Asynchronous by default | No (with the default multicaster) | No | Yes, by Spring Modulith design |
| New transaction for listener | Not automatic | Not automatic | Yes, by separate-transaction convention |
| Can choose another phase | Not the primary mechanism | Has `BEFORE_COMMIT`, `AFTER_ROLLBACK`, ... | Intended for post-commit listeners |
| Best suited for | Simple reactions on the same execution thread | Controlling timing relative to the transaction | Cross-module communication needing async after commit |

Spring Modulith's `@ApplicationModuleListener` combines the semantics of `@Async`, `@TransactionalEventListener`, and `@Transactional(propagation = Propagation.REQUIRES_NEW)`. For consumers in another module that need to process asynchronously after commit in an independent transaction, this annotation is usually more concise and suitable than manually combining individual annotations.

However, **there is no single "one-size-fits-all" choice**. If a handler must validate before commit or react after rollback, use `@TransactionalEventListener` with the appropriate `phase`. If the result of another step is needed to decide whether to commit, you may need a **synchronous public API** instead of a post-commit listener.

## 8. Complete example: ordering publishes OrderPaid, notification processes after commit

### 8.1. Module structure and event contract

```text
com.example.shop
├── ShopApplication.java
├── ordering/
│   ├── OrderPaid.java                 # Public event contract
│   └── internal/
│       ├── OrderPaymentService.java
│       └── OrderRepository.java
└── notification/
    └── internal/
        ├── PaidReceiptListener.java
        ├── ReceiptScheduler.java
        └── ReceiptRequestRepository.java
```

The event type belongs to the **publishing module's public API** so listeners can import it without depending on internal repositories:

```java
// ordering/OrderPaid.java
package com.example.shop.ordering;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPaid(
        UUID eventId,
        UUID orderId,
        Instant occurredAt) {

    public OrderPaid {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
```

`eventId` identifies a single occurrence, `orderId` identifies the order, and `occurredAt` is when the event was created, **not** when it committed. Consumers only import `ordering.OrderPaid`, not `ordering.internal.*`.

### 8.2. Publisher creates and publishes the event within a transaction

```java
// ordering/internal/OrderPaymentService.java
package com.example.shop.ordering.internal;

import com.example.shop.ordering.OrderPaid;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderPaymentService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    OrderPaymentService(OrderRepository orders,
                        ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void recordPaid(UUID orderId) {
        PaymentUpdate result = orders.markPaidIfEligible(orderId);

        if (result == PaymentUpdate.ALREADY_PAID) {
            return; // Retries do not emit another business event.
        }
        if (result != PaymentUpdate.CHANGED_TO_PAID) {
            throw new IllegalStateException("Order cannot be paid");
        }

        events.publishEvent(new OrderPaid(
                UUID.randomUUID(), orderId, Instant.now()));
    }
}
```

`OrderRepository` and `PaymentUpdate` here are illustrative internal types that must be implemented in a real project. `markPaidIfEligible(...)` must perform a **conditional, race-safe** update. Actual payment recording must be based on verified payment gateway results, rather than treating an arbitrary request as proof of successful payment.

Only when the transaction commits does the `AFTER_COMMIT` listener process the event. If the transaction rolls back, the listener does not run. If the same request is retried after transitioning to `PAID` successfully, the method does not emit a new `OrderPaid` for the same transition.

### 8.3. Consumer writes work using a new transaction

`PaidReceiptListener` invokes `ReceiptScheduler` as shown in section 5. With a database such as PostgreSQL, the internal repository can enforce a unique constraint for the task:

```sql
CREATE TABLE receipt_request (
    request_id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    request_type VARCHAR(40) NOT NULL,
    source_event_id UUID NOT NULL,
    status VARCHAR(20) NOT NULL,
    UNIQUE (order_id, request_type)
);
```

```sql
INSERT INTO receipt_request (
    request_id, order_id, request_type, source_event_id, status
) VALUES (
    :request_id, :order_id, 'PAID_RECEIPT', :event_id, 'PENDING'
)
ON CONFLICT (order_id, request_type) DO NOTHING;
```

When the same `OrderPaid` is processed again, the database does not create another receipt request. Actual email delivery can be handled by a separate worker reading `receipt_request`, paired with provider idempotency policies or separate reconciliation. **Persisting a single request** does not by itself guarantee the external email is sent exactly once.

## 9. fallbackExecution: what if the publisher has no transaction?

By default:

```java
@TransactionalEventListener // fallbackExecution = false
void on(OrderPaid event) {
    // Not invoked if the event is published outside a transaction.
}
```

It can be enabled:

```java
@TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT,
        fallbackExecution = true)
void on(OrderPaid event) {
    // If there is a TX: bound to AFTER_COMMIT.
    // If there is no TX: falls back to executing immediately upon event delivery.
}
```

Key point: when **there is no transaction**, there is no "commit" to wait for. `fallbackExecution = true` only allows the listener to **execute as a fallback**; it does not magically turn a non-transactional publish into a post-commit message. Therefore, do not use this option as a "quick fix" for a misconfigured publisher transaction if the business logic truly requires processing only committed data.

A sound design choice must explicitly state which events are valid without a transaction and whether immediate processing is safe. For business events emitted after database changes, keeping the default and fixing the publisher's transaction boundary is usually better.

## 10. Using @Async intentionally

`@TransactionalEventListener` is not asynchronous by default. If the consumer does not need to finish before the caller completes the main path, consider adding `@Async` with an appropriate executor infrastructure:

```java
import org.springframework.scheduling.annotation.Async;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Async
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void on(OrderPaid event) {
    // Runs on the executor when async is enabled.
}
```

When using async, keep in mind:

1. **Enable and configure async execution** with `@EnableAsync` or corresponding configuration/autoconfiguration; choose a bounded thread pool executor, queue capacity, and overload rejection policy.
2. **Transaction context is not automatically carried over to the new thread.** The listener must open its own transaction if it needs to write to the database, such as calling a `@Transactional(REQUIRES_NEW)` bean or using `@ApplicationModuleListener`.
3. **Exceptions no longer propagate straight back to the request thread**; you need error handling/logging, registry checks, and monitoring for incomplete executions.
4. **Processing order is not guaranteed by default** across asynchronous listeners, even if events are published in order.
5. **ThreadLocals are not preserved by default**, such as MDC, security context, or the publisher's persistence context; pass business/tracing IDs using an appropriate mechanism.

When an application already uses Spring Modulith for cross-module events, `@ApplicationModuleListener` is usually a more concise choice than manually combining async and a new transaction. However, that annotation also does not create a durable message queue automatically unless the corresponding infrastructure is configured.

## 11. Transactional listeners in reactive programming

From **Spring Framework 6.1 onward**, transactional event listeners also support transactions managed under the **reactive** model. The difference is that imperative transactions are typically bound to **thread-local**, whereas reactive transactions are bound to the **Reactor context**.

Consequently, an event published in a reactive pipeline cannot always rely on thread-local for a listener to find the active transaction. Spring provides `TransactionalEventPublisher` to help attach the appropriate transaction context to the event source in reactive scenarios; event listeners must follow that context convention.

Do not copy imperative `@Transactional` and `ApplicationEventPublisher.publishEvent(...)` code directly into a reactive pipeline and assume identical transaction behavior. Check the Spring Framework API version in use, how events carry transaction context, and test both commit and rollback in the reactive flow.

Most examples in this article use Spring Boot/Spring Data/JDBC/JPA imperative transactions. With WebFlux and R2DBC, choose the event-publishing approach that supports reactive transactions for your specific version.

## 12. What @TransactionalEventListener does not guarantee

Post-commit behavior solves **execution timing**, but does not turn event delivery into a system reliable across all failures:

| Desired guarantee | Why the annotation alone is not enough | What else is needed |
| --- | --- | --- |
| No processing before commit | `AFTER_COMMIT` satisfies this if the event is within an appropriate TX | Test publisher commit/rollback |
| Consumer can write new database state | The source transaction has already finished | New transaction with appropriate propagation |
| Listener automatically retries after process crash | An in-JVM event is not by itself a durable message | Event Publication Registry with configured storage/republication or outbox |
| No duplicate processing | Incomplete publications may be replayed | Idempotency by event and business key |
| All consumers finish before response | Consumers can be independent, async, or fail | Workflow with explicit state and SLAs |
| Global ordering preserved | Async/concurrency/retries alter ordering | Aggregate version or an appropriate ordering mechanism |
| Exactly-once delivery over email/HTTP | External side effects do not participate in SQL transactions | Idempotency key, outbox, and reconciliation |

This is why **reliable event delivery** requires multiple layers: accurate business contracts, appropriate transactions, a registry, policy-driven retries, idempotency, and operability.

## 13. Event Publication Registry combined with transactional listeners

Spring Modulith includes an **Event Publication Registry** to track publications of events targeting transactional event listeners. A single event like `OrderPaid` can be listened to by both `notification` and `analytics`; each listener is tracked via its own publication.

```text
OrderPaid(eventId = E-100)
    |
    +--> notification.on(...)  --> publication P-1: incomplete
    |
    +--> analytics.on(...)     --> publication P-2: completed
```

**`eventId` is the business identifier in the payload**, while **publication ID** is the infrastructure identifier used to track event delivery to a listener. One event can have multiple publications.

With a durable storage adapter choice and proper configuration, the registry can track incomplete publications after a listener fails or a process stops. However, the following points **must be verified for the version in use**:

- Is the registry enabled and which storage does it use (e.g., JDBC, JPA, or another adapter)?
- At what points in the transaction lifecycle are publications recorded and completed?
- Is there a resubmission mechanism on startup, on a schedule, or via operational tooling?
- Which errors keep a publication in an incomplete state, and which are swallowed by the listener?
- How should retry limits, alerts, and manual procedures for long-stuck records be handled?

You should not claim that merely using `@TransactionalEventListener` or `@ApplicationModuleListener` guarantees **exactly-once delivery/processing**. The publication infrastructure can recover incomplete runs, but each consumer remains responsible for guarding against duplicate side effects.

### 13.1. Why does a post-commit error not roll back the publisher?

```mermaid
flowchart TD
    A["TX-A: ordering saves PAID"] --> B["publish OrderPaid"]
    B --> C{"Does TX-A commit?"}
    C -->|No| D["Do not invoke AFTER_COMMIT listener"]
    C -->|Yes| E["TX-A is already complete"]
    E --> F["Listener notification / TX-B"]
    F --> G{Processing succeeds?}
    G -->|Yes| H["Mark publication completed"]
    G -->|Error| I["Publication incomplete if tracked"]
    I --> J["Retry/resubmit per policy"]
    J --> F
```

If `notification` fails after commit, the `PAID` state in `ordering` remains committed. Handling errors requires separate retries, exposing pending job status, or applying **business-level** compensating actions, rather than assuming a SQL rollback in TX-B can undo TX-A.

## 14. Idempotency when a listener reprocesses

Suppose the consumer wrote the receipt request to the database, but the process stopped before the publication was marked completed. The registry may identify the incomplete publication and allow `OrderPaid` to be reprocessed. Without idempotency, the consumer would create a second receipt request.

Distinguish between:

| Deduplication level | Key example | Meaning |
| --- | --- | --- |
| Per event | `(consumerName, eventId)` | Same source event reprocessed at the same consumer |
| Per business effect | `(orderId, receiptType)` | Two events with different IDs still do not create two receipt requests of the same type |

Inbox example:

```sql
CREATE TABLE consumed_event (
    consumer_name VARCHAR(120) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

Marking the event as processed and updating local business data should be inside **the consumer's same new transaction**. If the processed marker is saved in a separate transaction and the main step then fails, retries may misbehave because the system thinks the event is already done.

Even with an inbox, you must protect the **business key** if multiple events with different IDs could request the same effect. For outbound email operations, a SQL transaction cannot roll back a sent message; you need an outbox, provider-side idempotency, or a way to verify outcomes.

## 15. Errors, exceptions, and recovery strategies

In a post-commit listener, distinguish three failure categories:

**Transient technical errors:** database connection timeout, HTTP 503, DNS failure. Exceptions can be surfaced to the listener/registry infrastructure and retried with backoff, attempt limits, and alerting.

**Valid business outcomes:** order is ineligible for a rewards program, not authorized to issue a document, or insufficient inventory. Represent these with domain outcomes, new states, or corresponding result events rather than throwing exceptions to endlessly retry an impossible condition.

**Contract errors:** event missing `orderId`, serializer unable to read an old payload, unsupported schema version. Observe and fix/migrate in a controlled manner; do not substitute dangerous default values.

Anti-pattern:

```java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void on(OrderPaid event) {
    try {
        receiptScheduler.scheduleOnce(event);
    } catch (Exception ex) {
        log.warn("Receipt scheduling failed", ex);
        // Without another error-persistence mechanism, the listener returns normally:
        // the infrastructure may consider the publication processed.
    }
}
```

**Do not swallow unrecovered technical exceptions.** If the listener has a mechanism to durably persist failed work and retry separately, it may consider the "work acceptance" step successful; however, clearly distinguish the success of **scheduling** from the success of **actually sending the email**.

With a synchronous post-commit listener, errors can surface at the end of the transactional call; however, the source transaction has already committed and cannot roll back due to that exception. With an async listener, errors usually do not return to the caller as synchronous exceptions. Hence logs, publication status, metrics, and operational support workflows are needed.

## 16. Processing order and module dependencies

`@TransactionalEventListener` guarantees timing by **transaction phase**, not event or listener ordering at a workflow scale. `@Order` can be used to specify relative ordering for compatible synchronizations/listeners within the same phase, but it should not be used to design a dependent business workflow across asynchronous handlers.

Example:

```text
T1: OrderStatusChanged(orderId=A, newStatus=PENDING_STOCK, version=2)
T2: OrderStatusChanged(orderId=A, newStatus=CONFIRMED, version=3)
T3: Consumer processes version=3 first
T4: Consumer processes version=2 afterward
```

For a consumer building a latest-state projection, `aggregateVersion` from the aggregate-owning module can be used to ignore stale versions instead of regressing from `CONFIRMED` back to `PENDING_STOCK`. An audit-history consumer, by contrast, needs to store every event per its own policy rather than automatically discarding older events.

**Module boundaries:** `notification` is allowed to import `ordering.OrderPaid` from the public API; it must not import `ordering.internal.OrderRepository`. Architecture verification:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void verifiesDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This check helps detect illegal internal dependencies or cyclic dependencies. If modules A and B need bidirectional event exchange, review API ownership, use a coordinator pattern, or introduce an appropriate intermediary module rather than assuming events automatically eliminate Java import cycles.

## 17. Testing @TransactionalEventListener properly across commit and rollback

Some tests only verify that `publishEvent()` was called, without actually testing when the listener runs. You must verify **transaction commit/rollback** and the consumer outcome.

| Test case | Expectation |
| --- | --- |
| Publish event in TX-A, commit succeeds | `AFTER_COMMIT` listener processes |
| Publish event in TX-A, rollback | `AFTER_COMMIT` listener does not run |
| `BEFORE_COMMIT` listener throws exception | Transaction is blocked/rolled back per transaction rules |
| `AFTER_ROLLBACK` listener | Executes only when transaction rolls back |
| `AFTER_COMPLETION` listener | Executes after transaction finishes |
| Publish event outside transaction, default | Transactional listener does not run |
| Publish event outside transaction, fallback enabled | Listener runs as fallback immediately upon event delivery |
| Write DB in `AFTER_COMMIT` via `REQUIRES_NEW` service | Request commits independently |
| Listener retries same event | Does not produce duplicate effects |
| Registry tracks failed publication | Publication stays incomplete and is recovered per policy |

### 17.1. Test real transactions, not just direct listener method calls

Spring provides `TransactionTemplate` to control commit/rollback in integration tests:

```java
// Illustrative skeleton in @SpringBootTest (fixtures and assertions must be added).
@Autowired TransactionTemplate transactions;
@Autowired ApplicationEventPublisher events;

@Test
void eventAfterCommit() {
    UUID orderId = UUID.randomUUID();

    transactions.executeWithoutResult(status ->
        events.publishEvent(new OrderPaid(
            UUID.randomUUID(), orderId, Instant.now())));

    // After executeWithoutResult finishes, TX has committed.
    // Assert AFTER_COMMIT listener processed or await condition if async.
}

@Test
void rollbackDoesNotInvokeAfterCommit() {
    UUID orderId = UUID.randomUUID();

    transactions.executeWithoutResult(status -> {
        events.publishEvent(new OrderPaid(
            UUID.randomUUID(), orderId, Instant.now()));
        status.setRollbackOnly();
    });

    // Assert AFTER_COMMIT listener was not invoked.
}
```

In real tests, you need a transaction manager bean, JUnit/Spring imports, and test doubles or repositories to verify results; the snippet above only illustrates the **transaction-control skeleton**.

### 17.2. Be careful with @Transactional on test methods

In Spring Test, a test annotated with `@Transactional` is usually rolled back at the end. If an event is published inside that test transaction, `AFTER_COMMIT` listeners **do not run** because no successful commit happens. This is a common reason for "listener doesn't work in tests" while production works fine.

You can explicitly commit the test transaction using `TestTransaction.flagForCommit()` and `TestTransaction.end()`, or write an integration test **not wrapped in an outer transaction** that calls the service, which opens and commits its own transaction. The key is simulating production transaction boundaries.

### 17.3. Testing events in Spring Modulith

Spring Modulith provides `@ApplicationModuleTest` to test individual application modules and supports verifying events via APIs such as `PublishedEvents` or `Scenario` in applicable versions.

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderingModuleTests {

    @Test
    void onlyPublishesOrderPaidForCommittedTransition() {
        // Arrange: order in an eligible state.
        // Act: service records payment via public API.
        // Assert: exactly one OrderPaid with the correct orderId.
        // Rollback: AFTER_COMMIT listener has no side effect.
    }
}
```

For async listeners, use a condition/event await utility with a timeout or appropriate scenario support rather than just a fixed `Thread.sleep(500)`. Separately test publication retry and replay when the application has a durable registry adapter.

## 18. Observability and troubleshooting

When a `@TransactionalEventListener` does not run, check in order:

1. **Was the event published?** Did `ApplicationEventPublisher.publishEvent(...)` actually execute, and does the event type match the listener signature?
2. **Was there a transaction at publish time?** Is `@Transactional` active via proxy? Was there self-invocation? Is the right transaction manager used?
3. **Did the transaction commit or roll back?** `AFTER_COMMIT` listeners do not run on rollback or outside a transaction (by default).
4. **Is the listener bean registered?** Are package/component scanning, annotations, visibility, and application context configuration correct?
5. **Is the listener configured for a different phase?** `BEFORE_COMMIT`, `AFTER_ROLLBACK`, and `AFTER_COMPLETION` behave differently.
6. **Does the listener need its own transaction to write to the DB?** Post-commit code may access old resources without committing new changes as expected.
7. **Is there an async executor/registry?** For async listeners, inspect executor logs, queues, exceptions, and incomplete publications.
8. **Is idempotency or already-processed data involved?** A correct listener may skip duplicate events without creating a new record.

Useful information in logs/metrics:

| Field or metric | Purpose |
| --- | --- |
| `eventId`, `eventType`, `orderId` | Correlate the event and business entity |
| `publisherModule`, `listenerModule` | Identify boundaries and target listener |
| Transaction phase | Know whether callback ran before or after commit/rollback |
| Listener duration, outcome | Identify slow tasks or failures |
| Incomplete publications | Find work requiring retry/recovery |
| Idempotency skip count | Identify re-delivered events |
| Final business status | Reconcile event delivery against business outcome |

Structured log example:

```json
{
  "eventType": "OrderPaid",
  "eventId": "ea8be155-85c6-4d5f-b8ab-24e47bb8a784",
  "orderId": "9ecda41a-ecba-4d19-93dc-71cc617a4ab5",
  "listener": "PaidReceiptListener",
  "phase": "AFTER_COMMIT",
  "result": "RECEIPT_SCHEDULED"
}
```

Micrometer/Tracing, Spring Boot Actuator, and dashboards can aid observability when integrated; Spring Modulith **does not by default** export all these fields/metrics automatically. Avoid logging payment data, tokens, or personal information without a business reason.

## 19. Common mistakes

| Mistake | Impact | Fix |
| --- | --- | --- |
| Assuming `publishEvent()` means committed | Synchronous listener may act on unsaved state | Choose the appropriate transactional phase |
| Thinking `@TransactionalEventListener` is async by default | Caller may still wait for processing | Use `@Async` appropriately or `@ApplicationModuleListener` |
| Writing DB in `AFTER_COMMIT` without opening a new TX | Changes may not commit as intended | Call a `REQUIRES_NEW` bean |
| Using `fallbackExecution = true` to patch missing transactions | Non-TX events run immediately with no commit to wait for | Fix publisher transaction and use fallback only intentionally |
| Using `AFTER_ROLLBACK` for actions requiring committed data | Source data does not exist as expected | React strictly based on rollback outcome |
| Believing a post-commit listener exception rolls back publisher | Publisher has already committed | Retry/compensate at business level if needed |
| Swallowing listener exceptions while expecting registry retry | Publication may be considered completed | Propagate unhandled errors or durably persist work |
| Assuming registry guarantees exactly once | Replays can duplicate side effects | Idempotency by event and business key |
| Using a mutable JPA entity as payload | Leaks internals, lazy loading or serialization errors | Use an immutable public event |
| Treating in-JVM Spring events as a message broker | No durable cross-process communication by default | Separate integration events/adapters |
| Testing rollback while expecting `AFTER_COMMIT` listener to run | Test does not reflect a successful commit | Test real commit or control `TestTransaction` |
| Relying on async listener ordering | Consumer data can become inconsistent | Aggregate version, idempotency, or explicit workflow |

## 20. Hands-on exercise

**Scenario:** An application has `ordering` managing order state and `notification` managing receipt requests. When an order transitions to `PAID`, `ordering` publishes `OrderPaid`. A receipt request must only be created **after commit**, and retries must not create duplicate records.

**Requirements:**

1. Create a public record `OrderPaid(eventId, orderId, occurredAt)`. Distinguish the event ID from the order ID.
2. Implement `OrderPaymentService.recordPaid(...)` with `@Transactional`, conditional update, and `publishEvent(...)` only when the state transition succeeds.
3. Write a `@TransactionalEventListener(phase = AFTER_COMMIT)` listener and explain why it must call another `@Transactional(propagation = REQUIRES_NEW)` service to write data after commit.
4. Write an experimental `BEFORE_COMMIT` listener and observe the effect when throwing an exception; do not use it for external I/O.
5. Write an `AFTER_ROLLBACK` listener that logs an attempt-describing event, and prove it is not triggered on commit.
6. Publish an event from outside a transaction: verify the default listener does not run; then try `fallbackExecution` in a separate example and explain the risk.
7. Compare the same business flow using `@ApplicationModuleListener` (after commit, async, new transaction) versus manually composing Spring annotations.
8. Add a unique constraint on `(orderId, receiptType)`. Resend both the same event ID and a different event ID with the same `orderId`; the business result must not duplicate.
9. With a durable Event Publication Registry, simulate a listener failure and try resubmitting the publication per your project's version; verify the publisher's data remains committed.
10. Write integration tests for commit, rollback, and async execution with a timeout; verify the architecture using `ApplicationModules.of(ShopApplication.class).verify()`.

**Self-assessment questions:** Why does `@TransactionalEventListener` not run when the publisher emits an event outside a transaction? What is the difference between `BEFORE_COMMIT` and `AFTER_COMMIT` regarding rollback capability? Why does writing to the database in `AFTER_COMMIT` require a new transaction? When a listener sends an email successfully before the publication is marked complete, which operation must idempotency protect?

**Completion criteria:** Learners can describe the four phases, explain the `AFTER_COMMIT` default and `fallbackExecution`, write properly bounded publishers and listeners, understand the difference between synchronous and asynchronous listeners, use a new transaction for post-commit writes, combine registry/idempotency, and test commit/rollback behavior.

## 21. Takeaways

**`@TransactionalEventListener`** allows Spring to bind listener execution to the **transaction lifecycle**: `BEFORE_COMMIT`, `AFTER_COMMIT` (default), `AFTER_ROLLBACK`, or `AFTER_COMPLETION`. This annotation does not automatically make listeners asynchronous and does not create a new write transaction after commit; for post-commit database persistence, open a separate transaction explicitly. In Spring Modulith, `@ApplicationModuleListener` offers a convenient model for cross-module communication that is post-commit, asynchronous, and uses an independent transaction. Combining clear business boundaries, a properly configured Event Publication Registry, retries/idempotency, real transaction testing, and observability is what builds a reliable application event flow.
