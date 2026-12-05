# Transaction Propagation and Spring Modulith Application Events

## 1. What Problem Does Propagation Solve?

In Spring Framework, **transaction propagation** specifies whether an invoked method **joins an existing transaction, opens an independent transaction, creates a savepoint, or runs without a transaction**. With Spring Modulith, choosing propagation is especially critical because a business operation can emit an event inside the source transaction while listeners execute after commit in a separate transaction.

For example, the `orders` module confirms an order and emits `OrderConfirmed`; the `loyalty` module receives the event to award points. We must clarify:

- If `orders` rolls back, does the listener run?
- If awarding points fails, does the confirmed order roll back retroactively?
- When a post-commit listener writes to the DB, is `REQUIRED` sufficient or is `REQUIRES_NEW` needed?
- What happens if a child service opens `REQUIRES_NEW` and emits an event, yet the outer parent transaction rolls back?
- Does `NESTED` create an independent transaction like `REQUIRES_NEW`?

**Central principle:** propagation attaches to **method calls with transactional advice**, whereas when listeners receive events is governed by the event dispatch mechanism and transaction phases. Calling `ApplicationEventPublisher.publishEvent(...)` **does not open a transaction on its own**.

This lesson aims to help you choose appropriate propagation across the publisher → listener flow, avoid events for uncommitted data, and design reliable post-commit processing.

## 2. Distinguishing Transaction Scope, Event Publication, and Listeners

In Spring using thread-bound transactions (such as typical JDBC/JPA), `@Transactional` uses proxies to establish a method call's transaction. When `publishEvent(...)` occurs, three distinct mechanisms operate:

1. **Publisher:** core business logic runs in a transaction managed by `@Transactional` or `TransactionTemplate`.
2. **Event dispatch:** `ApplicationEventPublisher` publishes the event. With the default synchronous `@EventListener`, listeners run immediately during dispatch.
3. **Transactional listener:** `@TransactionalEventListener` binds reactions to a transaction phase such as `AFTER_COMMIT`. Spring Modulith's `@ApplicationModuleListener` adds asynchronous processing and its own transaction.

An illustrative diagram:

```mermaid
sequenceDiagram
    autonumber
    actor Client
    participant O as orders service
    participant DB as Order DB
    participant E as Spring Events
    participant L as loyalty listener
    Client->>O: confirmOrder()
    Note over O,DB: Transaction T1 (REQUIRED)
    O->>DB: Save Order CONFIRMED
    O->>E: publishEvent(OrderConfirmed)
    E-->>O: Register AFTER_COMMIT callback
    O->>DB: Commit T1
    DB-->>E: T1 commits successfully
    E-->>L: Trigger async listener
    Note over L: Transaction T2 (REQUIRES_NEW)
    L->>L: Award points and commit T2
```

T1 and T2 are **two separate physical transactions**. If T2 fails, T1 has already completed and cannot roll back retroactively. If T1 rolls back, `AFTER_COMMIT` listeners for events emitted in T1 are not triggered.

This diagram shows only the commit → trigger relationship; because the listener is asynchronous, do not infer an exact ordering between the HTTP response and when T2 finishes.

## 3. Common Propagation Types

Spring provides seven values in `org.springframework.transaction.annotation.Propagation`:

| Propagation | When a transaction already exists | When no transaction exists | Meaning in event flows |
|---|---|---|---|
| `REQUIRED` | Joins the current transaction | Opens a new transaction | Commonly used on publishers to persist data and emit events in the same unit of work |
| `REQUIRES_NEW` | Suspends current transaction, opens an independent physical transaction | Opens a new transaction | Suitable for DB writes in post-commit listeners |
| `NESTED` | Creates a savepoint inside the current physical transaction, if supported by transaction manager | Usually behaves like `REQUIRED` | Local rollback to savepoint; **no independent commit** |
| `SUPPORTS` | Joins the current transaction | Runs without a transaction | Use caution when publishing events awaited by `AFTER_COMMIT` |
| `MANDATORY` | Requires joining the current transaction | Throws an exception | Helps ensure the method is called inside an active transaction |
| `NOT_SUPPORTED` | Suspends current transaction, runs outside a transaction | Runs outside a transaction | Events emitted here are ignored by default transactional listeners |
| `NEVER` | Throws an exception | Runs outside a transaction | Used to forbid executing inside a transaction |

**The default for `@Transactional` is `REQUIRED`.** With `REQUIRES_NEW`, the inner transaction is independent for both commit and rollback. With `NESTED`, scopes share one physical transaction and use savepoints; support varies by transaction manager and resource.

Also distinguish **propagation from isolation**: `READ_COMMITTED`, `REPEATABLE_READ`, etc., control how a transaction sees concurrent changes, whereas `REQUIRED` / `REQUIRES_NEW` control joining or separating transactions. Propagation does not establish event ordering or guarantee exactly-once delivery.

## 4. `REQUIRED`: Business Logic and Event Publishing Share the Same Unit of Work

For most use cases, publishers should use the default `@Transactional`:

```java
package com.example.shop.orders;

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

    public OrderService(OrderRepository orders,
                        ApplicationEventPublisher events,
                        Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional // Default Propagation.REQUIRED
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        if (order.isConfirmed()) {
            return;
        }

        order.confirm();
        orders.save(order);
        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(), orderId, clock.instant()));
    }
}
```

Here `OrderRepository` and `Order` are illustrative components inside the `orders` module; assume the application provides a `Clock` bean and transaction manager. The public event can be:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

Main sequence:

1. When `confirm(...)` is called **through a Spring proxy** with no active transaction, `REQUIRED` creates T1.
2. Entities are modified and saved inside T1.
3. `publishEvent(...)` is called inside T1; the event **is published before T1 commits**.
4. `AFTER_COMMIT` listeners trigger only if T1 commits successfully.
5. If `order.confirm()` throws causing T1 to roll back, no post-commit listener side effects occur.

If another service with `@Transactional(REQUIRED)` is invoked inside T1, it **joins the same physical transaction**. An error in the inner scope marking rollback-only can prevent T1 from committing, even if the outer method catches the exception.

## 5. `REQUIRED` and `UnexpectedRollbackException`

A common trap: service A opens T1 and calls service B with `REQUIRED`; B throws a `RuntimeException` causing the transaction to be marked rollback-only, yet A catches the exception, keeps going to publish an event, and returns normally.

```java
@Service
class CheckoutService {
    private final PaymentService payments;
    private final ApplicationEventPublisher events;

    CheckoutService(PaymentService payments,
                    ApplicationEventPublisher events) {
        this.payments = payments;
        this.events = events;
    }

    @Transactional
    public void checkout(UUID orderId) {
        try {
            payments.reservePayment(orderId);
        } catch (PaymentUnavailableException ex) {
            // Catching the exception does not clear rollback-only on T1.
        }
        events.publishEvent(new CheckoutSucceeded(orderId));
    }
}

@Service
class PaymentService {
    @Transactional(propagation = Propagation.REQUIRED)
    public void reservePayment(UUID orderId) {
        throw new PaymentUnavailableException();
    }
}
```

Imports and exception definitions are omitted to focus on propagation; assume `PaymentUnavailableException` is an unchecked exception. When B's transactional interceptor catches the exception, it marks the shared transaction rollback-only. Even though A catches the error, T1's commit still fails and may throw **`UnexpectedRollbackException`**. `AFTER_COMMIT` listeners do not run.

**Business modeling error:** emitting `CheckoutSucceeded` in a failed branch. Determine the business outcome before publishing. If a payment failure needs persisted state and notifications, design a valid failure flow rather than catching exceptions to force a transaction onward.

## 6. `REQUIRES_NEW`: Independent Transaction in a Service Call

Suppose a flow is running T1 and calls service B with `REQUIRES_NEW`:

```mermaid
flowchart TD
    T1["T1: orders (REQUIRED)"] --> S["Suspend T1"]
    S --> T2["T2: audit (REQUIRES_NEW)"]
    T2 --> C2["T2 commits or rolls back independently"]
    C2 --> R["Resume T1"]
    R --> C1["T1 commits or rolls back"]
```

`REQUIRES_NEW` always uses a physical transaction **independent** of the current transaction. T2 can commit even if T1 later rolls back; rolling back T2 does not automatically mark T1 rollback-only unless the exception propagates and the caller decides to roll back.

Example recording a separate audit log:

```java
package com.example.shop.audit;

import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AuditService {

    private final AuditRepository repository;

    public AuditService(AuditRepository repository) {
        this.repository = repository;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordAttempt(UUID orderId) {
        repository.save(new AuditEntry(orderId, "CHECKOUT_ATTEMPT"));
    }
}
```

If `recordAttempt(...)` is called via a proxy while T1 is active, the audit entry can persist even when the order rolls back. That **can be right** for "a checkout attempt occurred," yet **wrong** if it logs "checkout completed" when T1 actually fails.

**Connection pool warning:** in a synchronous `REQUIRES_NEW` call, T1 may hold one connection while T2 acquires a second connection. When many threads do this concurrently, a small pool can exhaust and deadlock on resources. Use `REQUIRES_NEW` only when business requirements genuinely demand an independent transaction, and size pools accordingly.

## 7. When `REQUIRES_NEW` Publishes an Event Inside an Outer Transaction

This is a major pitfall in event-driven modules.

Suppose T1 opens in `orders.checkout()`; `payments.capture()` uses `REQUIRES_NEW` to open T2, records payment, and publishes `PaymentCaptured` inside T2. T2 commits; afterward another step causes T1 to roll back.

```mermaid
sequenceDiagram
    autonumber
    participant O as orders T1
    participant P as payments T2
    participant E as Spring Events
    participant N as listener
    O->>P: capture() REQUIRES_NEW
    Note over O: T1 is suspended
    P->>P: Persist payment
    P->>E: publishEvent(PaymentCaptured)
    P->>P: Commit T2
    E-->>N: T2's AFTER_COMMIT
    P-->>O: Return control
    O->>O: Another error → rollback T1
    Note over N: Listener may have already processed the event
```

**Conclusion:** `AFTER_COMMIT` binds to **the active transaction when the event was published**—here T2. It **does not wait for the suspended outer transaction T1**. Listeners can run even if T1 later rolls back.

This is not necessarily a bug: if `PaymentCaptured` represents funds actually captured in T2, the event can be valid. Yet if the event means "order completed" while order data in T1 never committed, the design is contradictory.

Depending on business rules, keep synchronized state in a single T1 with `REQUIRED`; otherwise, model independent milestones and use workflow/saga state, compensation, or events emitted only once dependent steps truly finish.

## 8. `NESTED`: Savepoints Are Not Independent Transactions

`Propagation.NESTED` creates a **nested scope** inside the same physical transaction using a **savepoint** when supported by the transaction manager. It differs from `REQUIRES_NEW` in two respects:

- Rolling back the inner scope reverts to the savepoint while the outer transaction can continue.
- The inner scope **does not commit independently**; changes commit only when the outer transaction commits.

Illustrative example:

```text
T1 begins
  update Order
  create savepoint S1
    update Inventory
  roll back to S1 if Inventory fails
  continue T1 business logic
T1 commits or rolls back everything
```

Spring Framework typically supports `NESTED` via JDBC savepoints, notably with `DataSourceTransactionManager`. Do not assume JPA transaction managers, every driver, or every resource combination supports it fully.

**Caution when publishing events inside a nested scope:** savepoint rollback undoes resource data; having called `publishEvent(...)` or registered transaction synchronization is not automatically "undone" like a SQL statement. A `@TransactionalEventListener(AFTER_COMMIT)` might still fire on **the outer transaction's commit**, even though the data producing the event rolled back to a savepoint, depending on how registration occurred.

Therefore, if a nested scope can roll back locally, **publish events only after knowing the business decision was accepted** in the outer transaction, or deliberately defer event creation. Do not rely on `NESTED` to automatically cancel publications recorded inside the inner scope.

## 9. `SUPPORTS`, `NOT_SUPPORTED`, `MANDATORY`, and `NEVER` When Publishing Events

A `publishEvent(...)` call is "transaction-bound" only if an active transaction exists at publish time and the infrastructure supports transaction synchronization.

| Propagation of event-publishing method | When caller has a transaction | Impact on default `@TransactionalEventListener` |
|---|---|---|
| `SUPPORTS` | Joins caller's transaction | `AFTER_COMMIT` can bind to caller's commit |
| `SUPPORTS` | No transaction | Event is emitted yet transactional listeners **do not run** by default |
| `NOT_SUPPORTED` | Suspends caller's transaction | Event published outside TX; default transactional listeners do not run |
| `MANDATORY` | Requires caller's transaction | Suitable when a method must emit events inside a transaction |
| `MANDATORY` | No transaction | Throws exception when called via proxy |
| `NEVER` | Has a transaction | Throws exception |
| `NEVER` | No transaction | Runs outside TX; default listeners ignore it |

Example enforcing an active transaction:

```java
@Service
class OrderEventPublisher {

    private final ApplicationEventPublisher events;

    OrderEventPublisher(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional(propagation = Propagation.MANDATORY)
    public void publishConfirmed(OrderConfirmed event) {
        events.publishEvent(event);
    }
}
```

`MANDATORY` acts as a **contract guardrail**: calling it from a non-transactional service fails immediately, preventing an event from being "published" while `@TransactionalEventListener` silently skips it.

Conversely, `@TransactionalEventListener(fallbackExecution = true)` allows listeners to run when events are published without a transaction; depending on configuration, that listener may execute **immediately** without awaiting commit. Enable it only if you accept both paths and have tested the difference.

## 10. Three Listener Types and Their Relationship with Propagation

| Registration | Typical timing | Transaction where listener executes | When publisher rolls back |
|---|---|---|---|
| Default `@EventListener` | Synchronously inside `publishEvent(...)` | Joins T1 for DB calls on the same thread/transaction; method opens no TX on its own | Listener may **have already run** before rollback |
| `@TransactionalEventListener(AFTER_COMMIT)` | After source transaction commits | Does not open a new TX automatically; stale resources may remain bound in callback | Does not run (on rollback) |
| `@ApplicationModuleListener` | After commit and asynchronous | Has a **new** transaction with default `REQUIRES_NEW` | Post-commit work does not run |

With Spring Modulith, `@ApplicationModuleListener` corresponds to a combined configuration:

```java
@Async
@Transactional(propagation = Propagation.REQUIRES_NEW)
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void on(OrderConfirmed event) {
    // Business reaction runs in an independent transaction.
}
```

The annotations above illustrate the underlying composition; in real classes, imports come from `org.springframework.scheduling.annotation.Async`, `org.springframework.transaction.annotation.Transactional`, `org.springframework.transaction.event.TransactionalEventListener`, and `TransactionPhase`. Spring Modulith shortcut:

```java
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class LoyaltyListener {
    private final LoyaltyService loyalty;

    LoyaltyListener(LoyaltyService loyalty) {
        this.loyalty = loyalty;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        loyalty.creditPointsOnce(event.eventId(), event.orderId());
    }
}
```

With this annotation, publisher transaction T1 must commit successfully before the listener is triggered; the listener opens its own transaction T2 and executes on an asynchronous thread. `LoyaltyService` in this example belongs to the receiving module and is responsible for deduplicating processing.

**Important:** never assume a plain `AFTER_COMMIT` callback using `@Transactional(REQUIRED)` will always open an independent transaction. During a post-commit callback, old transaction resources may still be bound to the thread with no new commit cycle remaining. When writing to the DB from a **synchronous** post-commit callback, use `REQUIRES_NEW` explicitly.

## 11. Example: Writing to the DB Safely from a Post-Commit Listener

One option when not using `@ApplicationModuleListener` is extracting DB writes into a service with `REQUIRES_NEW`:

```java
package com.example.shop.notifications;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.event.TransactionPhase;

@Component
class NotificationHandler {

    private final NotificationInboxService inbox;

    NotificationHandler(NotificationInboxService inbox) {
        this.inbox = inbox;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderConfirmed event) {
        inbox.recordReceived(event.eventId(), event.orderId());
    }
}
```

```java
package com.example.shop.notifications;

import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class NotificationInboxService {

    private final NotificationInboxRepository repository;

    public NotificationInboxService(
            NotificationInboxRepository repository) {
        this.repository = repository;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordReceived(UUID eventId, UUID orderId) {
        repository.insertIfAbsent(eventId, orderId);
    }
}
```

Benefit of extracting a separate service: calling `inbox.recordReceived(...)` passes **through the Spring bean proxy**, so transactional advice activates properly and the inbox insert commits independently. `insertIfAbsent(...)` is an illustrative API that must be backed by a unique constraint or equivalent mechanism.

If you want the listener to execute asynchronously under the module pattern, `@ApplicationModuleListener` is more concise. Either way, Spring Modulith's Event Publication Registry (with a durable backend) tracks event delivery to each listener and supports recovery upon failure.

## 12. Propagation Does Not Automatically Follow Asynchronous Threads

Standard Spring imperative transactions bind to the current thread. With `@Async`, listener invocations execute on a different thread and **do not carry over the publisher's T1 transaction**.

Example:

```text
Thread-A:
  @Transactional(REQUIRED) → T1
  publishEvent(OrderConfirmed)
  commit T1

Thread-B:
  @ApplicationModuleListener triggered after commit
  @Transactional(REQUIRES_NEW) → T2
  listener runs, commits/rolls back T2
```

Do not assume you can access lazy JPA entities from T1 on Thread-B. Event payloads should use IDs or immutable snapshots. Likewise, do not rely on publisher request-bound `ThreadLocal` values or HTTP sessions inside listeners.

**Note on reactive transactions:** Spring may use Reactor context instead of `ThreadLocal`. `@TransactionalEventListener` in reactive applications must conform to the corresponding event/source and reactive transaction context contracts; do not mechanically apply thread-bound JDBC/JPA examples to reactive flows.

An `@Async @EventListener` callback also does not inherit T1, even when the publisher emits inside a transaction. To guarantee running only after commit in a separate transaction, pick the appropriate listener annotation.

## 13. Transaction Proxies and Self-Invocation Pitfalls

`@Transactional(propagation = ...)` is typically applied by a **Spring AOP proxy**. If a method on an object calls `this.otherMethod()` on the same object, the call can **bypass the proxy**, causing the propagation declared on the target method to have no effect.

Wrong example:

```java
@Service
class RiskyOrderService {

    @Transactional
    public void confirm(UUID orderId) {
        // Same-bean self-invocation: can bypass transactional advice.
        this.saveAuditSeparately(orderId);
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void saveAuditSeparately(UUID orderId) {
        // May actually still run inside the current transaction.
    }
}
```

The fix is to move the `REQUIRES_NEW` method to a separate Spring bean such as `AuditService` in section 6 and inject that bean into the caller. You can also use `TransactionTemplate` when explicit transaction boundaries suit existing code.

Do not confuse this with the event publisher: if a listener is managed by Spring with appropriate bean/advice setup, the event infrastructure has its own invocation mechanism. Yet internal `this.methodWithTransactional(...)` calls in business code still require review.

Beyond self-invocation, `@Transactional` placed on an object manually instantiated with `new` outside Spring's management also has no effect. Tests must verify that a transaction **genuinely exists**, rather than just reading annotations.

## 14. Rollback Rules and Event Semantics

By default, Spring marks rollback when a `RuntimeException` or `Error` escapes a transactional method; **checked exceptions** do not trigger rollback by default unless configured otherwise. You can declare `rollbackFor` when business rules demand it.

```java
@Transactional(rollbackFor = PaymentDeclinedException.class)
public void capture(UUID orderId)
        throws PaymentDeclinedException {
    // Business operation and publish event only if truly successful.
}
```

If `PaymentDeclinedException` is a checked exception, `rollbackFor` triggers rollback under the declared rule. Thus `AFTER_COMMIT` listeners do not run for this transaction. Without declaring it, if the exception escapes, the transaction may **still commit**; an event published earlier could run after commit even though the caller received an exception.

An exception that is **caught and swallowed** can also allow the transaction to commit if rollback-only was not set. Always establish accurate business state before publishing events and configure matching rollback rules.

In an `@ApplicationModuleListener`, an unchecked exception usually rolls back T2 and prevents the publication from being marked complete; T1 already committed and cannot roll back retroactively. For external side effects like emails, rolling back T2 does not unsend an already dispatched email: idempotency and reconciliation are required.

## 15. Event Publication Registry and Propagation

Spring Modulith supports the **Event Publication Registry** to track publications dispatched to transactional listeners. When configured with an appropriate persistence integration, publications are persisted **inside the source transaction alongside business changes**. This enables recovery if a listener fails or the application stops after commit.

```mermaid
flowchart TD
    T1["T1: orders.confirm() REQUIRED"] --> A["Save Order and publication"]
    A --> DEC{"T1 commits?"}
    DEC -->|"No"| RB["Roll back Order and publication"]
    DEC -->|"Yes"| C["Order + publication saved"]
    C --> T2["T2: loyalty listener REQUIRES_NEW"]
    T2 --> OK{"T2 succeeds?"}
    OK -->|"Yes"| DONE["Mark publication completed"]
    OK -->|"No"| RETRY["Publication incomplete / FAILED<br/>needs recovery policy"]
```

Three points to understand accurately:

1. The registry **does not replace listener transactions** and does not combine T1/T2 into a distributed transaction.
2. Publications for an event are tracked **per listener**; listener A succeeding does not prove listener B finished.
3. Retries/resubmission can redeliver the same event; consumers must guarantee **idempotency** using `eventId`/business keys and appropriate uniqueness constraints. An email already sent before completion was marked may be sent again.

Publication statuses, resubmission APIs, and staleness policies vary by Spring Modulith version; inspect your exact version and configuration before calling management APIs. Never conclude that merely adding `@ApplicationModuleListener` sets up registry persistence.

## 16. Matrix of Commonly Misunderstood Scenarios

| Scenario | Expected outcome | Action to take |
|---|---|---|
| T1 `REQUIRED` rolls back | `AFTER_COMMIT` does not run | Test rollback |
| T1 commits; listener T2 fails | T1 stays committed; T2 rolls back | Retries and idempotency |
| `REQUIRED` service marks rollback-only | May raise `UnexpectedRollbackException` | Fix root cause; avoid swallowing errors |
| T2 `REQUIRES_NEW` commits; T1 rolls back | Events belonging to T2 may still run | Verify event semantics |
| `NOT_SUPPORTED` emits event | No source transaction | Default transactional listeners ignore it |
| `NESTED` savepoint rollback | Already registered events may still fire callbacks | Publish only after valid decisions |
| `AFTER_COMMIT` synchronous DB write | Stale resources may remain bound | Use `REQUIRES_NEW` |
| Self-invocation or `@Async` | Advice/context does not automatically propagate | Go through proxy, isolate T2, use immutable events |

## 17. Testing Propagation in Spring Modulith

Tests should observe **committed data and listener effects**, rather than checking only `publishEvent(...)` calls:

| Scenario | What to verify |
|---|---|
| T1 commits | Order persisted, T2 processes after commit; publication completes if registry is configured |
| T1 rolls back | Order not persisted, no post-commit side effects or durable publications from T1 |
| T2 fails after T1 commits | Order remains persisted; failed/incomplete publication tracked, idempotent retry works |
| T2 `REQUIRES_NEW` commits then T1 rolls back | T2's data and events can still exist independently |

Do not annotate a test with `@Transactional` and expect `AFTER_COMMIT` listeners to run automatically: test transactions normally roll back by default. Use tests without automatic transaction wrapping or explicitly commit via `TestTransaction`/`TransactionTemplate`. For async listeners, await observable state with a timeout instead of fixed `Thread.sleep`.

## 18. Pre-Production Propagation Checklist

- Are publishers invoked via proxies/`TransactionTemplate` and emitting events only after valid business decisions?
- Have transaction phases been chosen properly, and do DB-writing post-commit listeners use a new transaction?
- Could `REQUIRES_NEW` in a child service or `NESTED` savepoint rollbacks cause misleading events?
- Have rollback rules, self-invocation, `@Async`, and thread boundaries been verified?
- Are registry persistence, retries, idempotency, connection pool limits, and metrics ready?
- Do tests cover commits/rollbacks, listener failures, recovery, and duplicate deliveries?

**Summary:** Propagation governs whether methods share or separate transactions; transaction phases govern **when listeners may process events**. In Spring Modulith, the standard pattern is a `REQUIRED` publisher emitting events in T1 and `@ApplicationModuleListener` processing **after commit** in T2 with `REQUIRES_NEW`. Exercise special care with `NESTED`, `REQUIRES_NEW` inside child services, DB writes in `AFTER_COMMIT`, and asynchronous execution. Designing these boundaries well reduces direct module coupling while safeguarding consistency and recoverability.

### References

- [Spring Framework – Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html): semantics of `REQUIRED`, `REQUIRES_NEW`, `NESTED`, and rollback-only.
- [Spring Framework – Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `TransactionalEventListener`, transaction phases, and fallback execution.
- [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `ApplicationModuleListener` and the Event Publication Registry.
- [Spring Framework – TransactionSynchronization](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/support/TransactionSynchronization.html): note that resources can remain bound during `AFTER_COMMIT`.
