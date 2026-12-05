# Transaction Boundaries in Spring Modulith Application Events

## 1. What Is a Transaction Boundary and Why Does It Matter?

In Spring Modulith, application modules can communicate via application events to reduce direct coupling. For example, **Orders** confirms an order and emits `OrderConfirmed`. **Notifications** listens to the event to create a notification request; **Fulfillment** can listen to the same event to prepare shipment.

The critical question is: **when Orders emits the event, has the order data committed yet? If a listener fails, which transaction rolls back?** The answer changes depending on listener type, processing timing, and transaction policy.

A **transaction boundary** is the scope within which operations are governed by a specific transaction: committing together or rolling back together according to the capabilities of the transaction manager and participating resources. It is not synonymous with class, module, thread, or process boundaries.

In the **Transactions and Events** chapter of `SPRING_MODULITH_APPLICATION_EVENTS`, this lesson helps you design publishers, listeners, post-commit processing, the Event Publication Registry, and retries without confusing "event published" with "business transaction committed" or "consumer completed."

### Learning Objectives

After this lesson, you will be able to:

- Distinguish the publisher's transaction from each consumer's transaction.
- Explain when `@EventListener`, `@TransactionalEventListener`, and `@ApplicationModuleListener` execute.
- Know when callbacks share a transaction and when `REQUIRES_NEW` must be opened.
- Analyze rollback, exception, crash, and incomplete publication scenarios.
- Choose between synchronous calls and asynchronous events based on business invariants.
- Design idempotency, retries, and state observability across transaction boundaries.
- Test transactions with real commits and verify post-commit outcomes.

## 2. One Business Flow Can Span Multiple Transactions

Suppose an e-commerce system has three modules:

- **Orders** owns the `Order` aggregate and order confirmation status.
- **Notifications** owns the notification job table.
- **Fulfillment** owns shipment preparation requests.

Orders executes `confirmOrder(orderId)`. After confirming the order inside its transaction, Orders emits `OrderConfirmed`.

There are two core models.

### 2.1. Synchronous Model in the Same Transaction

~~~mermaid
flowchart LR
    subgraph TX["Transaction T1 (one compatible DB resource)"]
        A["Orders: confirm"] --> B["publish OrderConfirmed"]
        B --> C["@EventListener: Notifications"]
        C --> D["T1 commits or rolls back"]
    end
~~~

With the default synchronous multicaster and database operations using the same Spring transaction manager, an `@EventListener` can join the publisher's **open** transaction. Unhandled runtime exceptions can cause the source transaction to roll back.

This is **tight transactional coupling**: Orders and the listener's work are bound into the same transaction by implementation. That may be intentional, yet it is usually unsuitable if Notifications calls an email API or performs slow work.

### 2.2. Post-Commit Model with New Transactions

~~~mermaid
flowchart LR
    subgraph T1["Transaction T1: Orders"]
        A["Confirm Order"] --> B["publish OrderConfirmed"]
        B --> C["COMMIT Orders"]
    end
    C --> E["AFTER_COMMIT dispatch"]
    subgraph T2["Transaction T2: Notifications"]
        E --> N["Create notification job"]
        N --> NC["COMMIT / ROLLBACK T2"]
    end
    subgraph T3["Transaction T3: Fulfillment"]
        E --> F["Create fulfillment request"]
        F --> FC["COMMIT / ROLLBACK T3"]
    end
~~~

In this model, **Orders has already committed before listeners begin post-commit work**. Notifications and Fulfillment have their own transactions. A failing listener cannot automatically reverse the committed Orders transaction.

You must accept a window where data across modules is **temporarily inconsistent** (*eventual consistency*), alongside mechanisms to track and recover incomplete tasks.

## 3. Distinguishing Event Publication from Transaction Commit

Suppose code in Orders:

~~~java
@Transactional
public void confirm(UUID orderId) {
    Order order = orders.findById(orderId).orElseThrow();
    order.confirm();
    orders.save(order);
    events.publishEvent(new OrderConfirmed(
            UUID.randomUUID(), orderId, Instant.now(clock)
    ));
}
~~~

In this example, `publishEvent(...)` is called **before Spring commits the transaction** of the `confirm` method. Consequently:

1. The event object has been created and handed to the event infrastructure.
2. Synchronous listeners can run immediately while the transaction is still open.
3. The Orders transaction can **still roll back** after the publish call, such as from a flush/commit error or a subsequent exception.
4. Transactional listeners in the `AFTER_COMMIT` phase trigger only after a successful commit.
5. Even when post-commit callbacks execute, consumer side effects can still fail.

**Never interpret `publishEvent` as a guarantee that the event was consumed or state committed.** It is a publication operation within the Spring context; publication durability and delivery timing belong to additional configured mechanisms.

### Basic Timeline

~~~mermaid
sequenceDiagram
    autonumber
    actor Client
    participant O as Orders Service
    participant DB as Database
    participant P as Publisher
    participant L as AFTER_COMMIT Listener
    Client->>O: confirm(orderId)
    O->>DB: Begin TX T1
    O->>DB: Update Order=CONFIRMED
    O->>P: publish OrderConfirmed
    Note over P,L: AFTER_COMMIT listener has not run yet
    O->>DB: COMMIT T1
    P-->>L: Dispatch after commit
    L->>L: Process in own transaction if configured
~~~

If T1's commit fails, an `AFTER_COMMIT` listener will not be triggered as successful post-commit work.

## 4. Transaction Boundaries Differ from Module Boundaries

Spring Modulith encourages modules to protect their public APIs and never import each other's internal implementations. However, a module boundary **does not automatically create a separate database transaction**.

For instance, Orders and Inventory live in the same application, sharing a datasource and transaction manager. If Orders directly calls Inventory's public API from inside `@Transactional`, Inventory's `REQUIRED` operation can join the same transaction T1. This design can be appropriate when reserving stock is a mandatory invariant.

Conversely, when Orders emits `OrderConfirmed` for Inventory's `@ApplicationModuleListener`, the listener executes after commit in a new transaction; Inventory changes are no longer atomic with the Orders commit.

| Boundary | What does it protect? | What does it NOT automatically guarantee? |
| --- | --- | --- |
| Application module | Ownership of models, APIs, and dependencies | Having its own transaction |
| Spring transaction | Commit/rollback for participating resources | Atomicity with external APIs or brokers |
| Thread/executor | Where code executes | Carrying over the source thread's transaction |
| JVM/process | Scope of default Spring event infrastructure | Delivering events over the network |
| External broker | Message transport between processes | Atomic commit across publisher and consumer DBs |

**Design rule:** define business invariants first; choose transaction boundaries second; select event listeners and executors last.

## 5. When to Use Synchronous `@EventListener`?

A regular `@EventListener` is invoked when an event is published. With the default `SimpleApplicationEventMulticaster` without a custom executor, the listener call runs **synchronously** on the publisher's thread.

~~~java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.OrderConfirmed;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class AuditListener {

    private final OrderAuditRepository auditRepository;

    AuditListener(OrderAuditRepository auditRepository) {
        this.auditRepository = auditRepository;
    }

    @EventListener
    public void on(OrderConfirmed event) {
        auditRepository.save(
                OrderAudit.confirmed(event.eventId(), event.orderId())
        );
    }
}
~~~

If the publisher has an active transaction and the repository uses the same transaction manager with compatible propagation, the audit write can join T1. This is acceptable when the audit record genuinely must commit/roll back with the Order change and does not unduly prolong the transaction.

### Risks of Synchronous Listeners

- **Failure coupling:** an exception from the listener can fail the publisher's use case.
- **Extended transaction duration:** listeners performing I/O or heavy work hold locks and database connections longer.
- **Non-rollbackable side effects:** if a listener sends an email before commit and Orders later rolls back, the email was still sent.
- **Hidden transaction dependency:** the listener assumes an active transaction, yet the same event might be published elsewhere without one.

Do not use a synchronous listener just because "the code works." Explicitly decide whether the listener's outcome is part of the business transaction.

### When Is a Direct API Call Clearer Than a Synchronous Event?

If Orders must know whether Inventory reserved stock **before confirming the order**, calling a synchronous public API on Inventory expresses the command and failure path much more clearly:

~~~java
@Transactional
public void confirmOrder(UUID orderId) {
    inventory.reserveForOrder(orderId); // synchronous public API, if business requires it.
    orders.confirm(orderId);
}
~~~

This example satisfies atomic expectations only when both operations truly share a compatible transaction manager/resource. If Inventory is an out-of-process service or uses a different database, design a dedicated workflow and compensation; a local `@Transactional` does not span external systems.

## 6. `@TransactionalEventListener` and Transaction Phases

Spring Framework provides `@TransactionalEventListener` to handle events at points tied to the transaction lifecycle.

| Phase | When does the callback run? | When to use? | Warning |
| --- | --- | --- | --- |
| `BEFORE_COMMIT` | Before the transaction commits | Mandatory pre-commit checks/additions when explicitly designed | Exceptions can fail the commit; state is not durable yet |
| `AFTER_COMMIT` | After successful commit; **default** | Reacting to a committed fact | Cannot roll back publisher transaction; needs a new transaction when writing state |
| `AFTER_ROLLBACK` | After rollback | Policy-based cleanup/rollback recording | Does not turn the source operation into a success |
| `AFTER_COMPLETION` | After transaction ends, whether commit or rollback | Cleanup, metrics, or observation | Must distinguish commit vs. rollback if business logic cares |

Example:

~~~java
@Component
public class OrderLifecycleListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(OrderConfirmed event) {
        // Process after Orders commits.
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
    public void afterRollback(OrderConfirmed event) {
        // Illustrates cleanup/observability for a rolled-back publication.
    }
}
~~~

This snippet assumes imports for `@Component`, `@TransactionalEventListener`, and `TransactionPhase`. A single module need not register both callbacks for every event. Never emit events meaning "confirmed successfully" and then use `AFTER_ROLLBACK` to trigger confirmation business side effects.

### 6.1. Case with No Active Transaction

By default, `@TransactionalEventListener` processes events only when published inside an appropriate transaction context. Without a transaction, the callback normally **is not called**; `fallbackExecution = true` allows execution without a transaction yet alters the semantics:

~~~java
@TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT,
        fallbackExecution = true
)
public void on(OrderConfirmed event) {
    // If no transaction exists, may be invoked immediately via fallback.
}
~~~

**Do not casually enable fallback** when the event contract demands reacting only after state has committed. Without a transaction, there is no source commit milestone to await.

### 6.2. `BEFORE_COMMIT` Is Not the Default Place for Business Validation

Using `BEFORE_COMMIT` listeners for core business decisions makes flows obscure: Orders cannot easily see which listeners enforce mandatory preconditions. For critical business invariants, prefer domain/application services or synchronous public APIs. Pre-commit listeners fit when there is an explicit justification and tests proving expected exception/rollback behavior.

## 7. The `AFTER_COMMIT` Trap: Transaction Ended, Yet Resources May Still Be Bound

This is a classic pitfall in transactional Spring applications.

An `AFTER_COMMIT` callback runs after the source transaction has committed, yet some transaction resources may **remain bound to the thread** during callbacks and cleanup. If the callback performs data access with `REQUIRED` propagation in a way that reuses the finished transaction's resources, changes may **fail to commit in a new transaction** as the author intended.

Example to avoid:

~~~java
@Component
public class NotificationListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderConfirmed event) {
        notificationRepository.save(
                NotificationJob.forOrder(event.orderId())
        );
    }
}
~~~

Never assume `save(...)` here automatically opens a new transaction and commits durably. Actual behavior depends on the transaction manager, resources, and invocation context.

### Safe Approach: `REQUIRES_NEW` for Consumer Data

~~~java
@Service
public class NotificationService {

    private final NotificationJobRepository jobs;

    public NotificationService(NotificationJobRepository jobs) {
        this.jobs = jobs;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void scheduleIfAbsent(UUID eventId, UUID orderId) {
        if (jobs.existsBySourceEventId(eventId)) {
            return;
        }
        jobs.save(NotificationJob.forOrderConfirmed(eventId, orderId));
    }
}
~~~

The post-commit listener invokes this service through a Spring proxy. `REQUIRES_NEW` requests a new physical transaction, giving the consumer independent commits and rollbacks.

**Note:** `existsBySourceEventId` followed by `save` only expresses intent; the DB must enforce a unique constraint on `eventId` or a business key to handle race conditions. In some setups, state updates and processed-event markers should share the listener's transaction.

### Why Not Just Add `@Transactional` to a Method in the Same Class?

Spring transaction AOP typically relies on proxies. If a bean's method calls another method on the same bean via `this.method()`, the call can **bypass the proxy** and the target method's transaction annotation will not take effect as expected. Moving writes to an injected separate service clarifies transaction boundaries.

## 8. `@ApplicationModuleListener`: Recommended Boundary Between Modules

Spring Modulith provides `@ApplicationModuleListener` for event-based module communication. This annotation combines these traits:

- `@TransactionalEventListener`: post-commit handling by default;
- `@Async`: asynchronous execution via Spring's async infrastructure;
- `@Transactional(propagation = REQUIRES_NEW)`: each listener invocation gets an appropriate new transaction.

Example listener in Notifications:

~~~java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConfirmedListener {

    private final NotificationService notifications;

    public OrderConfirmedListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    public void on(OrderConfirmed event) {
        notifications.scheduleIfAbsent(
                event.eventId(),
                event.orderId()
        );
    }
}
~~~

Assumes Spring async support is enabled and an executor is configured appropriately. `@ApplicationModuleListener` does not automatically turn an in-JVM event bus into a message broker. It decouples the consumer's transaction from the publisher so the receiving module owns its own state and errors.

### Why Not Simply Combine `@Async` + `@EventListener`?

Combining `@Async` with a standard `@EventListener` can dispatch the task to an executor **before the publisher transaction commits**. The listener might:

- Miss new data because the transaction has not committed yet.
- Read an older state version.
- Cause side effects even though Orders rolls back later.
- Execute inside another transaction outside the publisher's control.

To react only after source state commits, use the `AFTER_COMMIT` phase (plus a new transaction if writing state) rather than `@Async` alone.

## 9. End-to-End Example: Orders Publisher and Notifications Listener

### 9.1. Public Contract

~~~java
package com.acme.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
~~~

`eventId` lets consumers recognize a specific occurrence when reprocessing. `orderId` identifies the source aggregate; `occurredAt` records when the publisher created the event. The payload is contractually immutable and carries no JPA entities, lazy associations, or transaction-managed objects.

### 9.2. Publisher Owning Transaction T1

~~~java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.OrderConfirmed;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher publisher,
            Clock clock
    ) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId)
                .orElseThrow(() -> new IllegalArgumentException("Order not found"));

        if (order.isConfirmed()) {
            return; // Do not emit a new event when no state transition occurred.
        }

        order.confirm(); // Domain enforces invariants.
        orders.save(order);

        publisher.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                order.getId(),
                Instant.now(clock)
        ));
    }
}
~~~

This code assumes `Order`, `OrderRepository`, and `Clock` are declared in the application. `@Transactional` wraps the confirmation use case. Spring commits when the method exits normally if the transaction manager encounters no errors.

Watch out for **concurrency**: two requests can both read `isConfirmed() == false` and both call `confirm`. Optimistic locking (`@Version`), locking mechanisms, or constraints must protect business invariants. Adding events does not replace database concurrency control.

### 9.3. Consumer Owning Transaction T2

~~~java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class OrderNotificationListener {

    private final NotificationService service;

    public OrderNotificationListener(NotificationService service) {
        this.service = service;
    }

    @ApplicationModuleListener
    public void handle(OrderConfirmed event) {
        service.enqueueConfirmationIfAbsent(
                event.eventId(),
                event.orderId()
        );
    }
}
~~~

`enqueueConfirmationIfAbsent` is a hypothetical method to implement in Notifications with business idempotency and transactions.

With `@ApplicationModuleListener`, processing triggers after T1 commits and executes asynchronously in its own transaction. If T2 rolls back, **T1 remains committed**. Therefore, Orders can be `CONFIRMED` while Notifications does not yet have an email job.

### 9.4. Distinguishing "Scheduling an Email" from "Email Sent"

Recording a notification job in T2 is a DB operation that can commit or roll back. Calling an email provider directly is an external non-DB side effect that cannot be rolled back by Spring's `@Transactional`.

A solid design typically looks like:

~~~text
Orders T1 commits -> OrderConfirmed
                       |
                       v
Notifications T2 commits -> notification_job(PENDING)
                       |
                       v
Email worker -> calls provider -> updates SENT/FAILED in own transaction
~~~

Here, receiving the event and sending the email are split into two steps. Send jobs can retry and use idempotency keys if supported by the provider. Define clearly when `SENT` is recorded and how to handle cases where the provider sent the email yet the response was lost.

## 10. When Transaction T1 Rolls Back, What Happens?

Suppose Orders emits an event and then an error rolls back the transaction:

~~~java
@Transactional
public void confirmThenFail(UUID orderId) {
    Order order = orders.findById(orderId).orElseThrow();
    order.confirm();
    orders.save(order);

    events.publishEvent(new OrderConfirmed(
            UUID.randomUUID(), orderId, Instant.now()
    ));

    throw new IllegalStateException("Simulated failure");
}
~~~

Under Spring's standard default rollback rules, an unhandled runtime exception marks the transaction for rollback. With `@TransactionalEventListener(AFTER_COMMIT)`, the callback **does not run for this failed commit**.

However, if the listener is a synchronous `@EventListener`, it may **have already executed before the exception occurred**. If it only wrote to the DB inside T1, the DB write rolls back with T1; if it sent an external email, the email cannot be "rolled back."

| Listener / side effect | After T1 rolls back |
| --- | --- |
| Synchronous `@EventListener`, writing to same DB in T1 | DB changes can roll back together with T1 |
| Synchronous `@EventListener`, calling HTTP/email | External non-DB side effect may have already happened |
| `@TransactionalEventListener(AFTER_COMMIT)` | Not invoked for the rolled-back transaction |
| `@ApplicationModuleListener` | Does not run as successful post-commit processing |
| `@TransactionalEventListener(AFTER_ROLLBACK)` | Can be invoked for cleanup/observation where appropriate |

**Do not assume every exception causes a rollback.** Spring applies rollback rules based on exception type, `rollbackFor`, `noRollbackFor`, and the transaction manager. When business rules require rolling back on checked exceptions, configure or structure accordingly and test it.

## 11. When Orders Committed Yet a Listener Fails

Suppose:

~~~text
12:00:00.000  Orders: Order CONFIRMED, T1 commits
12:00:00.050  Notifications: T2 begins
12:00:00.200  Notifications: database timeout, T2 rolls back
12:00:00.300  Fulfillment: T3 commits successfully
~~~

This is a normal state in an event-driven system. `OrderConfirmed` remains a committed fact in Orders. A failing T2 **does not automatically unwind** T1 or T3.

This yields three requirements:

1. **Each module owns its state and error handling.** Notifications must track or recover incomplete publications.
2. **Do not assume all listeners finished when the API responds.** If the order confirmation API returns success right after Orders commits, Notifications may not have sent the notification yet.
3. **Define eventual consistency and SLAs.** Show "Order confirmed, notification pending" rather than demanding instantaneous cross-module synchronicity.

If business rules genuinely demand "confirm an order only after Inventory reserves stock," making Inventory an asynchronous post-commit `@ApplicationModuleListener` **does not preserve that invariant**. Use a synchronous pre-commit call or an explicit workflow with states and compensation.

## 12. Transaction Propagation: `REQUIRED`, `REQUIRES_NEW`, and `NESTED`

Propagation controls how a `@Transactional` method interacts with an existing transaction.

| Propagation | Core meaning | Fit for this problem |
| --- | --- | --- |
| `REQUIRED` (default) | Joins current transaction if one exists; otherwise creates a new one | Internal services executing inside a standard business transaction |
| `REQUIRES_NEW` | Suspends current transaction and starts an independent physical transaction | Consumers needing independent commits/rollbacks after publisher commit |
| `NESTED` | Savepoint inside the current transaction when supported by transaction manager | Specific JDBC cases; must not be treated as an independent transaction |
| `MANDATORY` | Runs only if a transaction already exists | APIs requiring the caller to supply a transaction |
| `NOT_SUPPORTED` | Executes without a transaction | Operations that must not hold a transaction; manage consistency explicitly |

### 12.1. `REQUIRES_NEW` Has a Cost

Calling `REQUIRES_NEW` while an outer transaction still holds a database connection can require an **additional connection**. Under high load, an undersized connection pool can cause waiting or deadlocks as threads hold source connections while requesting new ones.

For asynchronous post-commit listeners, the source transaction has already completed before the consumer starts, so connection contention differs from calling `REQUIRES_NEW` synchronously while T1 is open. Even so, each consumer consumes its own database connection and requires properly sized executors and pools.

### 12.2. `NESTED` Is Not an Independent Transaction

`NESTED` may use savepoints if supported by the transaction manager and resources; rolling back to a savepoint does not mean the child committed independently of the outer transaction. When the outer transaction rolls back, changes in the nested scope roll back too. Do not use `NESTED` as a substitute for `REQUIRES_NEW` in listeners writing state after commit.

## 13. Async Listeners Change Thread and Transaction Boundaries

A standard Spring transaction is bound to the executing thread. When offloading work to an executor via `@Async`, the worker thread **does not automatically inherit the source thread's transaction**. Therefore:

- Do not pass an `EntityManager`, connection, or lazy JPA entity attached to the source transaction in the event.
- Do not assume `SecurityContext`, MDC, or HTTP request attributes propagate automatically.
- If the consumer writes to the DB, it must open its own transaction on the worker.
- If tracing/correlation is needed, use durable event metadata or explicit context propagation.

Explicit example instead of `@ApplicationModuleListener` when selecting a custom executor:

~~~java
@Component
public class ConfirmationListener {

    @Async("moduleEventsExecutor")
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void on(OrderConfirmed event) {
        // Write Notifications state in its own transaction.
    }
}
~~~

Requires `@EnableAsync`, declaring the executor, and ensuring proxy/AOP interception works. Use `@ApplicationModuleListener` for Spring Modulith's default composition; use the explicit combination when naming a specific executor.

Do not treat `@Async` as "free performance": too many concurrent listeners can overload the database, scramble event order, or amplify retry storms. Thread pools, queues, rejection policies, and shutdown behavior must be sized to real SLAs.

## 14. Transaction Boundaries and the Event Publication Registry

Default Spring application events operate **in-process**. When Orders commits successfully yet the JVM stops before listeners complete, there must be a mechanism to identify unprocessed publications.

Spring Modulith provides the **Event Publication Registry** for transactional event listeners when configured with a suitable storage backend. The registry tracks incomplete publications and supports recovery/republication according to the library version and operational policies.

### 14.1. Recording Publications with the Source Transaction

In a registry configuration with a compatible transaction manager and storage, publications destined for listeners are recorded within the publisher's transaction scope. The goal is to avoid committed business state with zero record of pending events to deliver.

~~~mermaid
sequenceDiagram
    autonumber
    participant O as Orders
    participant DB as DB
    participant R as Event Publication Registry
    participant N as Notifications Listener
    O->>DB: T1: update Order
    O->>R: T1: record publication for listener
    O->>DB: COMMIT T1
    R-->>N: AFTER_COMMIT: handle event
    alt T2 succeeds
        N-->>R: Mark publication completed
    else T2 fails or process crashes
        Note over R: Publication incomplete
        R-->>N: Recover/redeliver as configured
    end
~~~

This diagram illustrates the goal of preserving publications. Exact SQL, tables, status names, completion recording, `FAILED` tracking, and resubmission mechanics depend on the backend and Spring Modulith version.

### 14.2. The Registry Is Not a Distributed Transaction

The registry **does not create a single atomic transaction** spanning Orders and Notifications's database, nor does it encompass brokers or email providers. It tracks listener deliveries and supports failure recovery. A "publication completed" state only signifies that the listener work finished under the registration mechanism, not that every external side effect occurred strictly once.

### 14.3. Retries Must Be Explicitly Designed

Never assume "having a registry means infinite automatic retries." Depending on configuration, define:

- How incomplete/failed publications are found and reprocessed.
- When resubmission runs (startup, scheduled interval, or operational tooling).
- Backoff strategies, retry limits, and error classification.
- How poison events (unprocessable payloads) are handled.
- Monitoring publication age, failure counts, and per-listener latency.

If a listener fails permanently due to a business rule violation, infinite retries only build backlog without fixing data. Provide procedures for data repair, code fixes, or controlled manual resolution.

## 15. At-Least-Once Delivery and Idempotency Boundaries

A publication can be redelivered if the application stops at an unfortunate point:

~~~text
T1 Orders: COMMIT OrderConfirmed
T2 Notifications: create notification_job and COMMIT
Crash: before marking publication completed
Restart: registry redelivers OrderConfirmed
T3 Notifications: receives the same eventId again
~~~

If the listener creates another job in T3, the customer may receive two emails. Therefore, design **idempotency** at the **consumer's transaction boundary**, not only at the publisher.

### 15.1. Creating a Durable Deduplication Key

A straightforward design for Notifications:

~~~sql
CREATE TABLE notification_job (
    id                  UUID PRIMARY KEY,
    source_event_id     UUID NOT NULL UNIQUE,
    order_id            UUID NOT NULL,
    status              VARCHAR(32) NOT NULL
);
~~~

Each `OrderConfirmed` publication has a stable `eventId`. The consumer can use `source_event_id` as a unique key. If business rules dictate "at most one confirmation email per Order," add a unique constraint on `(order_id, notification_type)` as well; do not rely solely on event IDs.

### 15.2. Persisting Outcome and Processed Marker in the Same Transaction

~~~java
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void handle(OrderConfirmed event) {
    if (jobs.existsBySourceEventId(event.eventId())) {
        return;
    }

    jobs.save(NotificationJob.pending(
            event.eventId(), event.orderId()
    ));
}
~~~

This sketch must handle race conditions with a database unique constraint and proper exception/transaction mapping. Two concurrent invocations can both observe "does not exist yet"; the unique key is the final safeguard. If using a separate `processed_events` table, write the marker and state change in the same transaction—never mark first and execute the side effect later without recovery.

### 15.3. Exactly-Once Does Not Appear Automatically

The Event Publication Registry, `REQUIRES_NEW`, and unique constraints reduce errors, yet they do not guarantee **exactly-once execution for every side effect**. If the email provider sent the email and the application timed out before receiving the acknowledgement, a retry can send it again. Use provider-supported idempotency keys, durable jobs, reconciliation, or business acceptance/compensation rules.

**Critical boundary:** database transactions govern database state; they do not roll back emails already sent externally.

## 16. Failure Scenarios Across Transaction Boundaries

| Failure timing | Orders transaction | Notifications transaction | Outcome and handling |
| --- | --- | --- | --- |
| Before Order finishes confirming | Rolled back or uncommitted | None | Do not publish a confirmed-success fact |
| After publish but before commit | May roll back | For after-commit: not yet run | `AFTER_COMMIT` listener does not process if T1 rolls back |
| Inside synchronous `@EventListener` | May roll back depending on exception and propagation | Possibly shares T1 | Re-evaluate whether the listener genuinely needs atomicity with publisher |
| After T1 commits, before async submit | Committed | Not started | Durable registry/outbox required for crash recovery |
| After T1 commits, executor rejects task | Committed | Not started | Monitor rejections; locate incomplete publications and resubmit |
| T2 writes DB then rolls back | Committed | Rolled back | Retry listener via appropriate mechanism |
| T2 commits, completion not yet marked | Committed | Committed | Redelivery possible; consumer must be idempotent |
| Broker/email provider processed, ack lost | Committed | Depends on DB state | Needs external idempotency or reconciliation |
| One listener succeeds, another fails | Committed | One T succeeds, one T fails | Recover each consumer independently; do not roll back T1 |

This table assumes post-commit listeners are configured properly and publication storage is present when crash recovery is required. Do not treat it as a guarantee for plain application events without a registry.

## 17. Eventual Consistency, Ordering, and Late-Arriving Data

When listeners run in separate transactions, module states can diverge temporarily:

~~~text
T1: Orders = CONFIRMED           (committed)
T2: Fulfillment = PENDING        (request not yet created)
T3: Notifications = QUEUED       (just committed)
T4: Fulfillment = REQUESTED      (committed later)
~~~

That is a direct consequence of separating transaction boundaries. If the application displays an aggregated status, the UI/API must acknowledge "processing" rather than treating the publisher's state as proof all consumers have finished.

### 17.1. Out-of-Order Events

Example:

~~~text
Version 7: OrderConfirmed
Version 8: OrderCancelled

Consumer receives: OrderCancelled first, then OrderConfirmed due to retry.
~~~

If a consumer blindly applies events in arrival order, a cancelled order can be erroneously "re-confirmed." You can add:

- A monotonically increasing `aggregateVersion` in the source aggregate.
- State-machine guards preventing backward transitions from terminal states.
- Querying current state via a public API when business requirements permit.
- Key-partitioned queues per aggregate ID when scaling out to a broker.

`occurredAt` is only a timestamp, not a strict ordering guarantee. Independent transactions and async execution never guarantee listeners finish in publish order.

### 17.2. Events Are Historical Facts

`OrderConfirmed` remains true even if `OrderCancelled` happens afterward. However, a consumer receiving a replayed `OrderConfirmed` after cancellation must not infer that the Order is currently `CONFIRMED`. Clarify whether the consumer is replaying history, building a read model, or acting on the latest state.

## 18. Transaction Boundaries with Integration Events and Outboxes

Communication between application modules inside the same JVM is not equivalent to communicating with external services. When Orders sends events to CRM over Kafka, a new boundary enters:

~~~text
Orders TX commits -> externalization/outbox -> broker -> CRM consumer TX
~~~

Spring Modulith supports **event externalization** to forward selected events outside the application via messaging integrations. The Event Publication Registry can track publications to transactional listeners/externalization under appropriate configuration.

If you require persisting outbound records alongside independent relaying, you can use the **transactional outbox** pattern: business state changes and outbox records are written in the publisher's same transaction, then a worker or CDC forwards messages to the broker. Both mechanisms share related goals, yet **do not treat the registry and a dedicated outbox as completely identical**.

A standard Spring database transaction does not create an atomic distributed transaction across the Orders database, broker, CRM database, and email provider. Therefore, at each boundary define:

- Who owns state and which commit establishes business truth.
- When a message is considered accepted by the broker.
- How consumers implement idempotency and acknowledgements.
- How to recover from crashes between commit and acknowledgement.
- Whether versioning, replay, reconciliation, or compensation is needed.

## 19. Common Design Mistakes

| Anti-pattern | Why is it wrong? | Design fix |
| --- | --- | --- |
| Assuming `publishEvent` means committed | Publication occurs while transaction is open | Choose listener phase per consistency requirements |
| Sending emails in synchronous `@EventListener` then rolling back Order | Emails cannot roll back with DB | After commit + durable job/outbox |
| Writing to DB in `@TransactionalEventListener(AFTER_COMMIT)` without opening an appropriate new transaction | Stale resources from committed TX may still exist | Use `REQUIRES_NEW` when independent commit is needed |
| Using `@Async @EventListener` and assuming post-commit safety | Async can run before commit | Pair with transactional phase `AFTER_COMMIT` |
| Assuming a module boundary creates a new transaction | Two modules can still share T1 | Design transactions explicitly per use case |
| Moving mandatory business invariants to async listeners | Publisher may return success prematurely | Call synchronous public API or build a workflow |
| Catching and silencing exceptions in listeners | Registry may mark publication completed even though business work failed | Propagate errors properly or record consistent failure state |
| Retrying without idempotency | Creates duplicate data/side effects | Unique constraints and durable deduplication |
| Assuming the registry retries infinitely | Publications can pile up | Design resubmission, alerts, and runbooks |
| Believing a local transaction spans external brokers/APIs | No cross-system atomicity by default | Outbox/externalization and reconciliation |
| Testing `AFTER_COMMIT` inside a default rollback transaction | Listener is not invoked as in production | Test real commits and await conditions |
| Using JPA entities as event payloads | Lazy loading, mutable state, internal leakage | Immutable event payloads with only needed data |

## 20. Testing Transaction Boundaries

Tests must verify **what committed** and **what can run only after commit**—not merely that "the publisher called `publishEvent`."

### 20.1. Testing That the Publisher Emits the Right Event

With Spring Modulith, you can use `@ApplicationModuleTest` and `PublishedEvents` per your version's API to assert event types and payloads. Tests should check both changed state and that rejected commands emit no success events.

### 20.2. Testing `AFTER_COMMIT` Requires a Real Commit

Integration test example with `TransactionTemplate`:

~~~java
@SpringBootTest
class OrderEventTransactionTest {

    @Autowired TransactionTemplate transactions;
    @Autowired ApplicationEventPublisher events;
    @Autowired NotificationJobRepository jobs;

    @Test
    void listenerCreatesJobAfterCommit() {
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();

        transactions.executeWithoutResult(status ->
                events.publishEvent(new OrderConfirmed(
                        eventId, orderId, Instant.now()
                ))
        ); // Callback exits -> commits transaction.

        await().atMost(Duration.ofSeconds(5)).untilAsserted(() ->
                assertThat(jobs.existsBySourceEventId(eventId)).isTrue()
        );
    }
}
~~~

This intentional example uses Spring Boot test APIs, `TransactionTemplate`, and Awaitility; it assumes beans, event classes, and imports exist. Adapt to your application, datasource, and test policy. Do not wrap the entire test in an auto-rolling-back `@Transactional` while still expecting `AFTER_COMMIT` to fire.

### 20.3. Testing That Rollbacks Do Not Trigger Post-Commit Listeners

~~~java
@Test
void rollbackDoesNotTriggerAfterCommitListener() {
    UUID eventId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();

    assertThatThrownBy(() -> transactions.executeWithoutResult(tx -> {
        events.publishEvent(new OrderConfirmed(
                eventId, orderId, Instant.now()
        ));
        throw new IllegalStateException("force rollback");
    })).isInstanceOf(IllegalStateException.class);

    await().during(Duration.ofMillis(300))
            .atMost(Duration.ofSeconds(2))
            .untilAsserted(() ->
                    assertThat(jobs.existsBySourceEventId(eventId)).isFalse()
            );
}
~~~

Testing "absence of side effects" under async requires proper verification to avoid false positives (the listener might simply not have executed yet). Here an observation window is shown for illustration; more reliable tests can use test instrumentation or controlled executors. Do not treat 300 ms as a universal guarantee across environments.

### 20.4. Testing Post-Commit Failures and Retries

| Test | Expectation |
| --- | --- |
| Listener throws exception while writing notification job | Notifications transaction rolls back; Orders does not roll back |
| Registry persists publication when listener fails | Publication is visible in incomplete state per backend |
| Recovery/republication with same event ID | Exactly one notification job is created |
| Consumer commits, crashes before completion | Retry creates no duplicate side effects |
| Two concurrent events with same business key | DB constraint preserves invariant |
| Old event processed after newer event | State guard/version blocks invalid overwrite |
| Application restarts between commit and processing | Publication recovers when persistence and resubmission are configured |

### 20.5. Verifying Module Boundaries Independently of Transactions

Spring Modulith can verify dependencies:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTest {

    @Test
    void verifyDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

Architecture tests catch consumers importing internal publisher types, yet they do not verify transaction commits/rollbacks. You need both architecture tests and integration tests with a real database and real listeners.

## 21. Observing Transactions and Publications in Operations

A reliable event system must distinguish multiple success milestones:

1. **Publisher T1 committed:** business state was persisted.
2. **Publication recorded:** a delivery record for transactional listeners exists if the registry is configured properly.
3. **Listener invoked:** callback begins.
4. **Consumer T2 committed:** receiving module's data updated successfully.
5. **Publication completed:** registry marks processing complete per its mechanism.
6. **External side effect confirmed:** for external emails/APIs, outcomes are observed/reconciled separately.

| Metric / attribute | Purpose |
| --- | --- |
| `eventId`, `eventType`, `orderId` | Trace across publisher and consumers |
| `transaction phase`, `listener name` | Identify where and when callbacks ran |
| Publication pending/failed/completed | Track per-listener delivery |
| Age of oldest publication | Detect stuck backlogs |
| Retry count and exception category | Separate transient faults from permanent errors |
| Consumer commit/rollback count | Monitor DB failures and concurrency conflicts |
| End-to-end latency | Measure time from publisher commit to consumer completion |
| Duplicate event rate | Evaluate idempotency and recovery |

Do not log full payloads containing sensitive data. Log IDs, event type, correlation ID, and structured status sufficient to correlate records. An "event published" log does not replace monitoring consumer completion.

## 22. Hands-On Exercises

### Exercise 1 — Drawing Transaction Boundaries

Given the use case:

~~~text
Orders.confirm()
  -> update Order
  -> publish OrderConfirmed
     -> Notifications.on() creates email job
     -> Fulfillment.on() creates packing request
~~~

Draw two variants: synchronous `@EventListener` sharing the transaction, and post-commit `@ApplicationModuleListener` with separate transactions. Point out which exceptions can roll back Orders and which cannot.

### Exercise 2 — Fixing an `AFTER_COMMIT` Bug

A developer wrote:

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void on(OrderConfirmed event) {
    repository.save(NotificationJob.forOrder(event.orderId()));
}
~~~

Explain the risk of writing data inside a post-commit callback and fix it using a `REQUIRES_NEW` service or an appropriate `@ApplicationModuleListener`. Add a test with a real commit.

### Exercise 3 — Analyzing a Crash Scenario

T1 committed; T2 created a notification job and committed; the application crashed before the publication was marked completed. Explain why the registry may redeliver the event and design a unique constraint on `eventId` so two jobs are never created.

### Exercise 4 — Stock Reservation Decision

An order may be confirmed only if Inventory has reserved sufficient stock. Should Inventory receive `OrderConfirmed` asynchronously after commit? If not, describe a synchronous public API sharing the transaction (when sharing resources) or a saga/workflow when Inventory resides outside the application.

### Exercise 5 — Handling Events Outside a Transaction

A batch job emits `OrderConfirmed` after performing several non-transactional operations. A `@TransactionalEventListener` does not execute. Identify the cause, analyze `fallbackExecution`, and propose how to ensure the fact is durably persisted before publishing.

## 23. Transaction Boundary Design Checklist

- [ ] Clearly distinguish the publisher's business transaction from each listener's transaction.
- [ ] Identify which business invariants must stay atomic and never move them casually to after-commit.
- [ ] Choose `@EventListener` or `@TransactionalEventListener` based on exact processing timing needs.
- [ ] Listeners execute post-commit side effects only when business truth requires committed state.
- [ ] When writing to the DB inside a post-commit callback, open an appropriate new transaction.
- [ ] `@ApplicationModuleListener` async/executor and transaction settings match intent.
- [ ] Durable idempotency exists with unique constraints on event/business keys.
- [ ] In-memory caches are not used as processed markers across restarts or multiple instances.
- [ ] Event Publication Registry/outbox backend exists when crash recovery is required.
- [ ] Policies for retries, poison events, resubmission, logging, and alerting are defined.
- [ ] Payloads exclude mutable JPA entities, connections, or transaction contexts.
- [ ] Tests cover real commits, rollbacks, listener errors, duplicates, crashes, and ordering.
- [ ] UI/API reflect eventual consistency when consumers process after commit.

## 24. Summary

**A transaction boundary is the boundary of commit and rollback, not the boundary of a class or module.** An event emitted by Orders can be handled synchronously inside the same transaction or received by a transactional listener after Orders commits. These are two distinct models regarding failure coupling, consistency, and recoverability.

In Spring Modulith, `@ApplicationModuleListener` is a convenient choice for inter-module communication that is post-commit, asynchronous, and isolated in its own transaction. Once the publisher transaction commits, consumer errors cannot retroactively roll back the source transaction; the system must embrace eventual consistency, track publications, and reprocess when needed.

The Event Publication Registry persists and manages publications when configured properly, yet it does not create system-wide atomic transactions or guarantee exactly-once delivery for external emails/APIs. For reliable event delivery, combine **right-sized transaction boundaries + clear event contracts + idempotency + retries/recovery + testing and observability**.

### References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): inter-module listeners, Event Publication Registry, and recovery capabilities.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): phases, `fallbackExecution`, and post-commit caveats.
- [Spring Framework — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html): `REQUIRED`, `REQUIRES_NEW`, and `NESTED`.

> Java examples illustrate only core components; you must supply imports/dependencies, transaction managers, repositories, migrations/schemas, and asynchronous execution configuration suited to your Spring version. This is a STEP 4 authored lesson; in-depth technical review is performed in the subsequent QA step.
