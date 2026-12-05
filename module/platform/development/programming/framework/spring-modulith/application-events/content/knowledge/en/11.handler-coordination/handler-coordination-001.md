# Handler Processing Order in Spring Modulith

## 1. What is the handler processing order problem?

In an application using **Spring Modulith application events**, a single event can have multiple handlers (listeners) reacting to it. For example, when the `orders` module confirms an order and publishes `OrderConfirmed`, the `notifications`, `reporting`, and `loyalty` modules may all register handlers for it. A natural question arises: **which handler runs first, which runs after, and what guarantees that order?**

This is the **Handler Processing Order** topic in the **Handler Coordination** chapter of the `SPRING_MODULITH_APPLICATION_EVENTS` learning module. Designing inter-module communication with events helps reduce coupling and protect boundaries, but it also requires understanding publishers, listeners, post-commit transactions, the event publication registry, retries, testing, and observability.

You should not treat "handlers declared in a certain order in code" as an ordering contract. Execution order can be affected by the Spring event multicaster, the `@Order` annotation, listener type, transaction phase, asynchronous executors, errors, retries, and publication recovery timing.

### 1.1. Four types of order that are often conflated

| Order type | Core question | Example |
| --- | --- | --- |
| **Event publication order** | In what sequence does the publisher call `publishEvent(A)` and `publishEvent(B)`? | `OrderCreated` before `OrderConfirmed` |
| **Handler invocation order** | For a single event, which listener does Spring start calling first? | `AuditListener` before `MetricsListener` |
| **Completion/commit order** | Which handler actually persists data and finishes first? | Listener B returns before listener A because A runs async and takes longer |
| **Business order** | Which step must complete before the next step is allowed to occur? | Only ship when the order reaches `READY_FOR_SHIPMENT` |

These types of order are **not equivalent**. For example, Spring may sequentially **dispatch** an event to two handlers, yet those two handlers run on different threads, causing the one dispatched second to finish first.

~~~mermaid
flowchart TD
    P[orders publishes OrderConfirmed] --> D[Spring dispatches event]
    D --> A[notifications handler]
    D --> B[reporting handler]
    D --> C[loyalty handler]
    A --> AR[Send notification]
    B --> BR[Update projection]
    C --> CR[Record loyalty points]
    Note[No direct business dependency between A, B, and C]
~~~

If the three reactions are **independent**, the order in which they finish usually does not matter. If step B **depends on data** produced by A, the real issue is not "adjusting `@Order` numbers" but **designing the coordination flow** and success conditions between steps.

## 2. Default Spring event dispatch model

Spring Framework provides `ApplicationEventPublisher` to publish events and `@EventListener` to receive them. Under the commonly used default configuration, Spring uses a synchronous event multicaster; listener invocations happen on the call path of publishing the event.

Example:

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

Service that publishes the event:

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

Types such as `OrderRepository` and the `Order` aggregate are defined by the application itself; the example illustrates publishing an event inside a transaction, not a standalone runnable project. For persistence with managed entities, saving state must follow the actual repository/JPA mechanism.

When using the default **synchronous** multicaster:

1. The publisher calls `publishEvent(...)`.
2. Spring finds listeners matching the event type.
3. Listeners are invoked according to the multicaster's ordering mechanism.
4. Once synchronous listeners complete, the publish call finishes.
5. If a listener throws an exception and there is no appropriate error handler, the exception may propagate back to the publisher.

This **no longer holds in full** if the application replaces the multicaster with an asynchronous executor or if listeners use `@Async`. Likewise, `@TransactionalEventListener` has semantics for registering callbacks by transaction phase, rather than "doing everything immediately at publish time."

### 2.1. Without ordering configuration, what can you rely on?

You should not rely on:

- The order in which Java classes appear in source code.
- The order in which Spring scans packages or creates beans.
- Class names, method names, or import order.
- The fact that a listener "usually runs first" during manual debugging sessions.

If order is **truly required** for synchronous listeners, Spring provides `@Order` or an appropriate ordering interface. However, you should first ask whether that order expresses a **mandatory business rule** or merely serves a particular implementation detail.

## 3. Using @Order with synchronous handlers

The `@Order` annotation lets you specify **relative priority** among listeners that Spring sorts within the same dispatch process.

Smaller values have **higher priority**; for example, `@Order(10)` takes precedence over `@Order(20)` in the same ordering context. This is the sorting order of **listener invocations** when running synchronously, not a business-dependency workflow system.

### 3.1. Example of two handlers receiving the same OrderConfirmed

~~~java
package com.example.shop.orders.internal;

import com.example.shop.orders.events.OrderConfirmed;
import org.springframework.context.event.EventListener;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;

@Component
class OrderAuditListener {
    private final AuditWriter audit;

    OrderAuditListener(AuditWriter audit) {
        this.audit = audit;
    }

    @Order(10)
    @EventListener
    void on(OrderConfirmed event) {
        audit.appendConfirmation(event.orderId());
    }
}
~~~

~~~java
package com.example.shop.orders.internal;

import com.example.shop.orders.events.OrderConfirmed;
import org.springframework.context.event.EventListener;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;

@Component
class OrderMetricsListener {
    private final OrderMetrics metrics;

    OrderMetricsListener(OrderMetrics metrics) {
        this.metrics = metrics;
    }

    @Order(20)
    @EventListener
    void on(OrderConfirmed event) {
        metrics.incrementConfirmedOrders();
    }
}
~~~

With the default synchronous multicaster and when both are actually invoked for the event, `OrderAuditListener` is ordered before `OrderMetricsListener`. The names `AuditWriter` and `OrderMetrics` are illustrative dependencies.

**Do not apply this example mechanically** to every business case:

- If auditing is a mandatory condition for the transaction to commit, consider **calling the audit method directly** inside the use case to express the invariant explicitly.
- If metrics must reflect only **committed orders**, a synchronous pre-commit `@EventListener` risks counting transactions that later roll back; consider instrumentation or a post-commit listener.
- If the first listener throws an exception, the second listener may **not be invoked** in the default flow, depending on the error handler/multicaster and configuration.

### 3.2. In what scope does @Order order execution?

| Scenario | Should you rely on `@Order` as a guarantee? |
| --- | --- |
| Two synchronous `@EventListener`s in a multicaster with default configuration | Can be used to control invocation order |
| Two listeners with the same `@Order` value | Do not rely on relative order between them |
| One synchronous handler and one `@Async` handler | Does not guarantee **completion** order |
| Two async `@ApplicationModuleListener`s | Does not guarantee **completion/commit** order |
| Two handlers in different transaction phases | The phase governs timing; `@Order` cannot invert transaction milestones |
| Two different events processed through an executor | Do not infer system-wide completion order from publish order |
| Two external systems receiving messages via a broker | Requires transport and consumer ordering mechanisms; Spring's `@Order` does not apply across the network |

Within the same transaction phase, `@Order` can participate in sorting transactional listener callbacks according to Spring's mechanism. However, you should not rely on it to guarantee the success of an earlier step when async execution, retries, or external side effects are involved.

### 3.3. Do not use order numbers to hide a hard dependency

For example: one handler creates an invoice, and another handler emails the invoice. If you simply write:

~~~java
@EventListener
@Order(10)
void createInvoice(OrderConfirmed event) { /* ... */ }

@EventListener
@Order(20)
void emailInvoice(OrderConfirmed event) { /* ... */ }
~~~

then when switching to asynchronous listeners or when invoice creation fails, the email handler has no **data contract** guaranteeing that the invoice exists. `@Order` only controls the call schedule in a specific configuration; it does not define a business outcome.

A clearer option is:

~~~text
OrderConfirmed
    -> invoice module handles creating Invoice
    -> when Invoice is validly persisted: publish InvoiceIssued
    -> email module reacts to InvoiceIssued
~~~

This turns "invoice has been created" into a named business milestone, instead of assuming a method has already run because its order number is smaller.

## 4. Transaction phases determine processing milestones

`@TransactionalEventListener` supports registering listeners against transaction phases. Phases carry much greater significance than simply changing the order between two methods.

| Phase | Processing milestone | Key point to understand |
| --- | --- | --- |
| `BEFORE_COMMIT` | Before the transaction finishes committing | Errors can affect the commit; only suitable for work that must run at this point |
| `AFTER_COMMIT` | After a successful commit | Used for tasks that should occur only if source data has committed |
| `AFTER_ROLLBACK` | After the transaction rolls back | Used for cleanup/observability on a failed outcome |
| `AFTER_COMPLETION` | When the transaction finishes, whether committed or rolled back | Does not inherently distinguish a successful outcome without checking |

Suppose the system has:

~~~java
@TransactionalEventListener(phase = TransactionPhase.BEFORE_COMMIT)
void validateAuditReady(OrderConfirmed event) { /* ... */ }

@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void rebuildReadModel(OrderConfirmed event) { /* ... */ }
~~~

When an event is published inside a valid transaction, the `BEFORE_COMMIT` callback belongs to the pre-commit milestone, while `AFTER_COMMIT` belongs only to the **committed** transaction branch. Even if you put a smaller `@Order` on the `AFTER_COMMIT` listener, it **cannot be used to force it to run before a `BEFORE_COMMIT` task** in terms of business semantics.

### 4.1. Within the same phase, @Order can be useful

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
@Order(10)
void updateCache(OrderConfirmed event) { /* ... */ }

@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
@Order(20)
void writeMetric(OrderConfirmed event) { /* ... */ }
~~~

Spring has an ordering mechanism when triggering callbacks in the same transaction phase. Nevertheless, if handlers perform work that requires a **new write transaction**, you must design a separate transaction for the result, and if async is involved, callback order **does not equate to commit order**.

### 4.2. When there is no source transaction

By default, `@TransactionalEventListener` only processes events when there is a corresponding transaction; publishing an event **without a transaction** normally causes the callback to be skipped unless `fallbackExecution = true` is configured.

If fallback is enabled, the handler may be invoked outside the expected commit/rollback model. Therefore, this annotation should not be treated as a general-purpose ordering mechanism for all events everywhere regardless of transaction context.

### 4.3. AFTER_COMMIT and a transaction that writes new data

An `AFTER_COMMIT` callback may run while the original transaction's resources are still bound to the thread. If a handler needs to **write to the DB and commit a new change**, it can delegate to a separate bean using `REQUIRES_NEW`:

~~~java
@Service
class SalesProjectionWriter {
    private final SalesProjectionRepository repository;

    SalesProjectionWriter(SalesProjectionRepository repository) {
        this.repository = repository;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void apply(OrderConfirmed event) {
        repository.applyIdempotently(event.eventId(), event.orderId());
    }
}
~~~

`SalesProjectionRepository.applyIdempotently(...)` is an application-defined method, not a method automatically provided by Spring Data. The listener should call the method on **a different Spring bean** so the transaction interceptor works when the project uses standard proxies; self-invocation such as `this.apply(...)` can bypass the proxy.

## 5. @ApplicationModuleListener and asynchrony: dispatch differs from completion

Spring Modulith provides the `@ApplicationModuleListener` annotation to organize listeners with transactionality, asynchrony, and a separate processing transaction. This is a useful mechanism for receiving modules to process events post-commit without making the publishing module wait for results on the main business path.

Example:

~~~java
package com.example.shop.reporting.internal;

import com.example.shop.orders.events.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ReportingHandler {
    private final SalesProjectionService projections;

    ReportingHandler(SalesProjectionService projections) {
        this.projections = projections;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        projections.recordConfirmedOrder(event.eventId(), event.orderId());
    }
}
~~~

~~~java
package com.example.shop.notifications.internal;

import com.example.shop.orders.events.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class NotificationHandler {
    private final NotificationService notifications;

    NotificationHandler(NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        notifications.sendConfirmation(event.eventId(), event.orderId());
    }
}
~~~

`SalesProjectionService` and `NotificationService` belong to the receiving modules and must be defined by the application. Listeners require the appropriate Spring infrastructure, async executor, transaction setup, and registry.

Suppose `ReportingHandler` and then `NotificationHandler` are dispatched in order, but the executor has multiple threads:

~~~mermaid
sequenceDiagram
    participant TX as Source transaction
    participant Events as Event infrastructure
    participant R as ReportingHandler
    participant N as NotificationHandler

    TX-->>Events: Commit OrderConfirmed
    Events-->>R: Submit to executor (task R)
    Events-->>N: Submit to executor (task N)
    N->>N: Send fast notification
    N-->>Events: N completes
    R->>R: Query and write slow projection
    R-->>Events: R completes later
~~~

**Implication:** the order of **submission** to an executor does not guarantee the order of start, execution, or completion. Even with a single-threaded executor, retries after errors or application restarts can still change the order observed at the business level.

### 5.1. Should you put @Order on two @ApplicationModuleListener methods?

There may be reasons to declare relative dispatch/callback order, but **never use an `@Order` value as a guarantee** that "handler A has finished committing before B starts." If B needs A's result, express the dependency with an **event reflecting milestone A's completion**, or coordinate using a stateful service/workflow.

### 5.2. Do not add @Async and expect the transaction context to be inherited

`@Async` changes where the handler executes. The transaction on the source thread **is not automatically propagated intact** to the worker thread. For post-commit processing, use proper transactional event semantics; to update the target DB, ensure an independent transaction and observable error handling.

### 5.3. What if the multicaster is configured asynchronously?

Spring allows configuring the event multicaster and executor; changing those affects how dispatch works and which listeners can run asynchronously. Transactional listeners have their own constraints tied to transaction synchronization, so you must not assume every kind of listener will uniformly run on a custom executor.

When **exact ordering** is required, always test under the project's actual Spring version and multicaster/executor configuration, rather than relying on general statements about threads.

## 6. Independent handlers vs. dependent handlers

This is the most important step in coordination: you must determine whether listeners are **independent fan-out** or steps of **a process with dependencies**.

### 6.1. Independent fan-out: no ordering needed

~~~mermaid
flowchart TD
    E[OrderConfirmed] --> N[notifications: send email]
    E --> R[reporting: update metrics]
    E --> L[loyalty: calculate points]
    N --> NA[Independent]
    R --> RA[Independent]
    L --> LA[Independent]
~~~

If email sending is slow, reporting can still complete. If `loyalty` fails, `orders` still holds the validly confirmed order state. Listeners only need a **clear event contract**, retries/idempotency, and dedicated monitoring.

In this case, adding `@Order(1)`, `@Order(2)`, `@Order(3)` usually brings no business value; it can even create a false impression that one task depends on the preceding one.

### 6.2. Tight dependency, required to succeed before returning

For example: a business rule requires checking and reserving sufficient stock **before** confirming the order. In that case, the synchronous flow must express the decision:

~~~java
@Transactional
public void confirm(UUID orderId) {
    var order = orders.findById(orderId).orElseThrow();
    order.requireCanConfirm();

    ReservationResult reservation =
        inventoryOperations.reserve(orderId, order.items());
    if (!reservation.success()) {
        throw new InsufficientStockException();
    }

    order.confirm();
    publisher.publishEvent(new OrderConfirmed(
        UUID.randomUUID(), orderId, clock.instant()
    ));
}
~~~

`InventoryOperations` is the public API of the `inventory` module, while `ReservationResult`, `InsufficientStockException`, and the domain methods are illustrative application types. Participating in a shared transaction is only feasible if persistence, transaction manager, and data boundaries permit it; for out-of-process resources, a different coordination model is required.

Key point: **do not delegate a mandatory stock-reservation requirement to a post-commit listener and consider the order already confirmed**. If reservation fails, the exception/result must be used to reject or transition to a pending state according to the business contract.

### 6.3. Dependency across multiple transactions: orchestration or state machine

When a process involves third-party payment, asynchronous callbacks, shipment creation, and sending email, you cannot hold one DB transaction across all steps. You can use a **process manager**, workflow, or state machine:

~~~mermaid
stateDiagram-v2
    [*] --> AwaitingPayment: OrderPlaced
    AwaitingPayment --> Paid: PaymentCaptured
    AwaitingPayment --> Cancelled: PaymentFailed / timeout policy
    Paid --> ReadyForShipment: InventoryAndPackingReady
    ReadyForShipment --> Shipped: ShipmentAccepted
    Cancelled --> [*]
    Shipped --> [*]
~~~

In this architecture, events supply **facts about completion milestones**, while the state machine decides whether the next step is allowed to proceed. You must clearly define which module **owns the process state**, as well as timeout/compensation handling, duplicates, late-arriving events, and state transition conditions.

You should not use handler A with `@Order(10)` and handler B with `@Order(20)` to simulate a durable workflow spanning multiple transactions.

## 7. Event chaining when real business ordering exists

**Event chaining** is a pattern in which one successful business step emits a new event that serves as the precondition for the next step.

Invoice issuance example:

~~~text
OrderConfirmed
    |
    v
Billing module: create invoice
    |
    v
InvoiceIssued(invoiceId, orderId)
    |
    v
Notification module: send invoice email
~~~

How this differs from `@Order`:

- `InvoiceIssued` is emitted only when the `billing` module establishes a valid invoice.
- The email listener does not need to know what order number the invoice-creation method had before it.
- The `notifications` module receives a contract **stating that the invoice has been issued**, rather than receiving a vague "order confirmed" signal and guessing whether the invoice is ready.
- Each step can have its own publication, recovery state, and idempotency.

### 7.1. Limitations of event chaining

Chaining alone does not automatically guarantee a complete workflow:

- If invoice creation fails, you need to know who monitors and retries it.
- If `InvoiceIssued` is published and the process crashes before the publication is durably recorded, a reliable event delivery mechanism is needed.
- If there are multiple events or multiple consumers, you need to correlate the chain via `correlationId`/`orderId` and manage versioning.
- If the process requires compensating rollback, you must define **compensation** and termination conditions.
- Avoid event loops: A emitting B and B emitting A endlessly due to missing state checks.

When a multi-step process is critical, placing coordination state in a process manager can be easier to observe than a web of event chaining with no clear owner.

## 8. Ordering between two different events

Suppose a service publishes consecutively:

~~~java
publisher.publishEvent(new OrderConfirmed(event1, orderId, now));
publisher.publishEvent(new OrderCancelled(event2, orderId, later));
~~~

Calling `publishEvent(...)` sequentially on the same thread **is not enough** to guarantee that every listener processes the two events in the same order, especially when:

- Listeners use `@Async` or `@ApplicationModuleListener`.
- The executor has multiple worker threads.
- There is a retry/resubmit of an earlier publication.
- The receiving side processes a message broker across multiple partitions/consumers.
- A transaction rolled back or a business milestone has not actually occurred.

If two events reflect the state of the same aggregate, you should have a strategy for **business ordering**.

### 8.1. Aggregate version

An event can carry:

~~~java
public record OrderStatusChanged(
    UUID eventId,
    UUID orderId,
    long aggregateVersion,
    String newStatus,
    Instant occurredAt
) {}
~~~

If the aggregate generates a monotonically increasing `aggregateVersion` across state transitions, a consumer can compare it against the last applied version. However:

- `aggregateVersion` must be a value **guaranteed accurate** by the source, not an arbitrary timestamp.
- For some processes, receiving version `5` before version `4` does not mean `4` can be skipped; you must decide whether to **buffer/wait/re-query** or only retain the latest state.
- If events belong to multiple aggregates, there is no single global version to order them all.
- Optimistic locking or atomic compare-and-update is needed so two concurrent consumers do not overwrite each other incorrectly.

### 8.2. Simplification: projection from source state

If a listener only maintains a rebuildable read model, it is sometimes safer for it to query the **current state of the aggregate via an appropriate read API**, then update the projection idempotently. This approach reduces dependence on the order of every intermediate event, though it is unsuitable when the consumer must compute from the **entire history of occurrences**.

## 9. Failures, retries, and the publication registry break ordering assumptions

Spring Modulith supports an **event publication registry** to record publications for transactional listeners when an appropriate storage backend is present. One event with multiple listeners can result in multiple independent publications. A successful listener can be marked completed; a failing listener can leave an incomplete publication requiring resubmission.

~~~mermaid
sequenceDiagram
    participant O as orders
    participant Reg as Publication Registry
    participant N as notifications
    participant R as reporting

    O->>Reg: OrderConfirmed / publications
    O-->>N: Post-commit event
    O-->>R: Post-commit event
    N-->>Reg: Marked completed
    R-->>Reg: Error / incomplete
    Note over O,R: New events may continue arriving
    O->>Reg: OrderCancelled / publications
    Reg-->>R: Resubmit old OrderConfirmed after recovery
~~~

If reporting receives the newer `OrderCancelled` before the older `OrderConfirmed` is resubmitted, it must handle **events arriving out of expected order**. The registry tracks completion and recovery; **it does not by default turn all handlers into a per-aggregate FIFO queue**.

### 9.1. Do not infer order from publication timestamps

Timestamps help observe when a publication was created, but they are not enough to guarantee:

- Task A committed its data before task B.
- A will always be retried before B.
- Two replicas have only one worker processing the same event type.
- External consumers receive messages in strict order.

If order is a business invariant, you must use a sequence/state machine strategy, a coordination mechanism, or keyed sequential dispatch with verified guarantees.

### 9.2. Marking completed only reflects the listener's responsibility

A completed publication in `notifications` does not prove `reporting` has finished. With externalization, completion on the producer side may only mean the broker accepted the message, **not that external consumers have finished processing it**.

Coordinating steps based on "the event was sent" is a design flaw if the next step actually requires the **business outcome** of the previous step. When that outcome is needed, there must be a dedicated contract reporting the real status or a query/command with an explicit response.

### 9.3. Retries and idempotency

A listener may have updated data successfully, yet the process crashed before the registry recorded completion. Upon resubmission, the same event can be processed again.

For a listener that increments loyalty points, double updates must be prevented:

~~~sql
CREATE TABLE loyalty_processed_events (
    event_id VARCHAR(36) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
~~~

~~~text
on OrderConfirmed(event):
    begin transaction
        insert eventId into processed_events table (unique)
        if eventId already exists:
            do not add points again
        if new:
            add points according to loyalty rules
    commit
~~~

Marking the event and updating points must be coordinated atomically within the receiving module's transaction, and the unique constraint protects against concurrent executions. For external providers, a partner-side idempotency key or reconciliation mechanism may be needed because non-DB side effects do not automatically roll back.

## 10. Common mistakes when trying to coordinate via handler order

### Mistake 1 — Using @Order to enforce cross-module business guarantees

~~~java
@Order(10)
@ApplicationModuleListener
void reserveStock(OrderConfirmed e) { /* ... */ }

@Order(20)
@ApplicationModuleListener
void shipOrder(OrderConfirmed e) { /* ... */ }
~~~

Two asynchronous listeners provide no guarantee that **reserveStock has completed** when `shipOrder` begins. Annotation order does not replace the condition "ship only after stock reservation succeeds."

### Mistake 2 — Using a smaller @Order to override a transaction phase

`@Order(0)` on an `AFTER_COMMIT` listener does not make it run before a `BEFORE_COMMIT` listener of the same transaction under phase semantics. You must distinguish between transaction milestones and callback ordering within each phase.

### Mistake 3 — Swallowing exceptions and still treating the previous step as completed

~~~java
@ApplicationModuleListener
void createInvoice(OrderConfirmed event) {
    try {
        invoiceService.issue(event.orderId());
    } catch (RuntimeException ex) {
        log.error("Issuing invoice failed", ex);
        // Normal return: the publication may be marked as completed.
    }
}
~~~

If a failed step needs retrying, catching and swallowing the exception can cause **false completion**. Log the error with context and let the tracking mechanism see the real outcome, or route unrecoverable failures into a workflow with explicit state handling.

### Mistake 4 — Spawning another task and returning immediately

~~~java
@ApplicationModuleListener
void on(OrderConfirmed event) {
    CompletableFuture.runAsync(() ->
        invoiceService.issue(event.orderId())
    );
}
~~~

The listener method returns before the actual work runs. If the task fails, the publisher/registry may treat the listener as successful while no invoice exists. If you need to decouple further work, either **persist a durable job** and define completion at enqueue time, or wait for the work to finish under a contract observable by the framework.

### Mistake 5 — A listener writing directly to another module's internal data

If `notifications` updates `orders.internal.OrderRepository` directly to "report that the email was sent," ownership boundaries are violated. Notifications should hold its own delivery state; if `orders` genuinely needs to know the outcome, `notifications` should publish a status event with an appropriate contract.

### Mistake 6 — Too many listeners with implicit ordering dependencies

An event with dozens of handlers numbered `@Order(1)..@Order(50)` is usually a sign that the business flow is fragmented. Re-examine where core logic belongs, introduce events representing clear business milestones, or move to a workflow/orchestrator for better control.

## 11. Appropriate coordination strategies for each requirement

| Requirement | Appropriate approach | Why |
| --- | --- | --- |
| Two independent tasks after an order commits | Independent transactional listeners | No need to depend on ordering |
| Two synchronous `@EventListener`s needing only deterministic call order | Explicit `@Order`, tested under default configuration | Spring provides an invocation sorting mechanism |
| Step B must use A's result within the same use case/transaction | Service orchestration or direct method call | Result/error/rollback are expressed explicitly |
| B runs only after A commits in another transaction | A emits a completion event; B listens to that event | The contract captures the real business condition |
| Multi-step process spanning hours | State machine/process manager | Provides state, timeouts, retries, and compensation |
| Consumers must receive changes in aggregate order | Version/sequence, keyed routing, state machine | Tolerates reordering, retries, and concurrency |
| Multiple listeners must retry independently | Registry, idempotency, and observability | Tracks completion per listener |
| Publishing via a broker to external systems | Externalization, partition key, and consumer policy | Spring's `@Order` does not control delivery across the network |

### 11.1. The cost of forcing serialization

Serializing all listeners can reduce throughput, increase latency, and create bottlenecks if one listener is slow. Therefore, enforce ordering only when **the business requires it**. Independent tasks can evolve and recover separately, delivering the intended decoupling benefits of application events.

## 12. Testing handler order: what should you test?

Ordering should be tested according to the **commitment level** of the design. Do not write tests expecting every listener to "run sequentially" when they are actually asynchronous.

### 12.1. Testing synchronous call order with @Order

A Spring Test example limiting the context to two listeners and a `CallTrace`. This is a **synchronous configuration** test; `@Async` is not enabled for the listeners.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.event.EventListener;
import org.springframework.core.annotation.Order;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(HandlerOrderingTest.Config.class)
class HandlerOrderingTest {

    record TestEvent() {}

    static class CallTrace {
        private final List<String> calls = new ArrayList<>();
        void add(String value) { calls.add(value); }
        List<String> snapshot() { return List.copyOf(calls); }
    }

    static class OrderedHandlers {
        private final CallTrace trace;
        OrderedHandlers(CallTrace trace) { this.trace = trace; }

        @EventListener
        @Order(10)
        void first(TestEvent event) { trace.add("first"); }

        @EventListener
        @Order(20)
        void second(TestEvent event) { trace.add("second"); }
    }

    @Configuration
    static class Config {
        @Bean CallTrace trace() { return new CallTrace(); }
        @Bean OrderedHandlers handlers(CallTrace trace) {
            return new OrderedHandlers(trace);
        }
    }

    @Autowired ApplicationEventPublisher publisher;
    @Autowired CallTrace trace;

    @Test
    void followsSynchronousListenerOrder() {
        publisher.publishEvent(new TestEvent());
        assertThat(trace.snapshot()).containsExactly("first", "second");
    }
}
~~~

This test verifies a narrow property: two synchronous listeners receiving the same event in one Spring context have explicit ordering. It **does not prove** that async listeners will commit in order, or that brokers/consumers will receive events in the same way.

### 12.2. Testing post-commit listeners

For `@TransactionalEventListener` or `@ApplicationModuleListener`:

1. Create valid business data in a source transaction.
2. Publish the event and **commit for real**.
3. Verify that the post-commit listener handles the event according to contract.
4. For listeners that write to the DB, verify that the separate transaction commits.
5. For async listeners, wait using a timeout-bounded condition (e.g., Awaitility), not fixed sleeps.
6. Create a rollback scenario and verify that post-commit listeners do not execute side effects for an outcome that never occurred.

**Testing pitfall:** Spring tests annotated with `@Transactional` typically roll back at the end, so `AFTER_COMMIT` may not run. Use controlled transaction completion/commits in tests rather than concluding the annotation is broken.

### 12.3. Test business dependencies, not accidental order

If the requirement is "only send an email once the invoice is issued," the test must assert:

- `InvoiceIssued` appears only when the invoice has validly committed.
- The email listener is triggered by `InvoiceIssued`, not guessed from `OrderConfirmed`.
- When invoice issuance fails, no "invoice issued" email is sent.
- When a publication is retried, no duplicate email causes incorrect side effects.

A test that merely counts that `InvoiceHandler` was called before `EmailHandler` is **insufficient**, because the business outcome could fail or commit at a different time.

### 12.4. Testing reordering, retries, and concurrency

| Scenario | What to assert |
| --- | --- |
| Listener A is slow, B is fast | No assumption that B must wait for A if independent |
| Listener A fails while B succeeds | B is not needlessly reprocessed; A's publication can recover |
| An older-version event arrives after a newer event | The projection/state machine does not revert to an invalid state |
| The same event is resubmitted twice | Idempotency prevents duplicate side effects |
| Two workers process the same aggregate concurrently | Locks/versions/unique constraints protect the data |
| Application restarts with incomplete publications | Pending work can be observed and recovered under the defined policy |
| Broker has multiple partitions | Infer ordering only within the guarantees of the transport and routing |

To check Spring Modulith architectural dependencies, use `ApplicationModules.of(...).verify()`. That checks **module structure**, not transactions, ordering, retries, or side effects.

## 13. Observing actual ordering and anomaly signals

When an incident is described as "handlers ran out of order," you should observe at least:

- `eventId`, `eventType`, `aggregateId`, and `aggregateVersion` if present.
- When the event was published and when the source transaction committed.
- Which listener was invoked and on which thread/executor.
- Start time, processing duration, and end time.
- Receiving module transaction outcome, exceptions, and retry count.
- Which publications completed and which remain incomplete.
- For brokers, routing key, partition, offset, and consumer group if applicable.

Example of application-designed structured logging:

~~~json
{
  "eventId": "d101fbea-5f7b-4dbb-a71c-878eb189caf0",
  "eventType": "OrderConfirmed",
  "aggregateId": "4ca03563-3144-4e8e-904e-79d3b39e7681",
  "listener": "ReportingHandler",
  "phase": "AFTER_COMMIT",
  "attempt": 2,
  "status": "processing",
  "aggregateVersion": 7
}
~~~

Field names and `status` are an **illustrative log schema**, not Spring Modulith's default log format. You should not infer ordering from log timestamps across different clocks, threads, batching, or transactions; rely on sequences/offsets/correlation and trustworthy business data when correctness is required.

## 14. Practice exercise: three handlers that need coordination

**Context:** A modular monolith application has the modules `orders`, `billing`, `notifications`, and `reporting`. After `OrderConfirmed`, the system needs to:

1. Update sales reporting.
2. Issue an invoice.
3. Send an email with the invoice details attached.

The developer initially uses three handlers all listening to `OrderConfirmed`:

~~~java
@ApplicationModuleListener
@Order(1)
void reporting(OrderConfirmed event) { /* update report */ }

@ApplicationModuleListener
@Order(2)
void billing(OrderConfirmed event) { /* issue invoice */ }

@ApplicationModuleListener
@Order(3)
void email(OrderConfirmed event) { /* attach invoice */ }
~~~

### 14.1. Analysis

- **Reporting:** independent of invoice creation and email sending, if business rules permit.
- **Invoice creation:** can be handled post-commit in its own transaction and needs its success recorded.
- **Sending the invoice email:** depends on the fact "invoice has been issued," **and must not be inferred from `@Order`**.
- All three listeners can fail/be retried. The async call path provides no sequential completion guarantee.

### 14.2. Restructured approach

~~~mermaid
flowchart TD
    E[OrderConfirmed] --> R[reporting: update projection]
    E --> I[billing: issue Invoice]
    I -->|Commit succeeds| II[InvoiceIssued]
    II --> M[notifications: send invoice email]
    I -->|Fails| Err[Publication needs retry / investigation]
~~~

This approach expresses an **explicit business dependency** between billing and email, while allowing reporting to run independently. If issuing the invoice must be a synchronous step to complete the order, revisit when `OrderConfirmed` is emitted and the transaction/use-case design rather than keeping the diagram just because an event listener seems convenient.

### 14.3. Additional design for reliable execution

1. Define `OrderConfirmed` and `InvoiceIssued` as event contracts owned by the publishing modules.
2. Ensure `InvoiceIssued` is created only when billing actually establishes a valid invoice.
3. Use post-commit listeners and separate transactions when the step is not required synchronously before source commit.
4. Configure a persistent registry or publication management mechanism matching recovery requirements.
5. Use `eventId` and business keys to avoid creating duplicate invoices or sending duplicate emails on retry.
6. Test billing failures, email provider errors, duplicate event deliveries, and late-arriving events.
7. Monitor latency from `OrderConfirmed` to `InvoiceIssued` and publication status in each module.

### 14.4. Extended scenario

An external shipping system wants to receive only orders that already have an invoice. Externalize an event matching that semantics—such as `InvoiceIssued` or an `OrderReadyForShipment` event once shipping prerequisites are satisfied—rather than relying on `@Order` across Spring handlers in the source application. The broker has its own ordering and retry guarantees; consumers still need state machines/idempotency.

## 15. Checklist before setting handler order

- [ ] Identified whether the required order is **invocation**, **completion**, **transaction commit**, or **business dependency**.
- [ ] Left independent listeners free of unnecessary sequential constraints.
- [ ] For synchronous `@EventListener`, used `@Order` only with clear justification and appropriate tests.
- [ ] Avoided using `@Order` to promise completion order for `@Async` or `@ApplicationModuleListener`.
- [ ] Explicitly modeled transaction phases and commit timing rather than substituting `@Order` for a phase.
- [ ] Structured tasks that must succeed before returning via methods/APIs or workflows with clear outcomes.
- [ ] Added event contracts/milestones for steps that depend on an earlier step's outcome.
- [ ] Equipped long-running workflows with state machines/process managers, timeouts, and recovery plans.
- [ ] Ensured post-commit listeners write data in an appropriate separate transaction.
- [ ] Treated the registry as per-listener publication tracking, not a FIFO workflow engine.
- [ ] Implemented an idempotency strategy for duplicates from retries/resubmissions.
- [ ] Added versioning or ordering controls for events belonging to the same aggregate where needed.
- [ ] Added tests covering commit/rollback, async completion, failure/retry, and event reordering.
- [ ] Added logs/metrics sufficient to observe each handler and publication without recording sensitive data.

## 16. Self-check questions

1. What do `@Order(10)` and `@Order(20)` guarantee between two synchronous `@EventListener` methods?
2. Why can two `@ApplicationModuleListener` methods not use `@Order` to guarantee commit order?
3. What is the difference between the `BEFORE_COMMIT` and `AFTER_COMMIT` transaction phases?
4. If a service needs the stock reservation result before confirming an order, why is a post-commit event unsuitable?
5. When should you use `InvoiceIssued` instead of two handlers listening to `OrderConfirmed` and relying on `@Order`?
6. Why does the publication registry not automatically guarantee FIFO order across all events?
7. What consequences can arise if an older event is resubmitted after a consumer has already received a newer event?
8. How do the roles of `eventId` and `aggregateVersion` differ?
9. When a handler catches an exception and returns normally, does the ordering of other handlers help recover the failed step?
10. What test proves the requirement "the invoice email is sent only after the invoice commits" better than asserting method call order?

**Remember:** Handler processing order is a question of **semantics and responsibility boundaries**, not merely `@Order` values. Spring can sort synchronous invocations; Spring Modulith helps organize post-commit listeners and track publications. But when one step **depends on another step actually succeeding**, express that dependency through a synchronous API, a business milestone event, or a stateful workflow—and design retries, idempotency, ordering, and tests to match.
