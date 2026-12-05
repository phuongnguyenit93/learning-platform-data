# BEFORE_COMMIT Phase

## 1. What is BEFORE_COMMIT and why does understanding it correctly matter?

In a **Spring Modulith** application, one module can publish an application event to notify other modules about a business change. For example, `orders` confirms an order and publishes `OrderConfirmed`; `notifications` sends an email, `reporting` updates reports, and `audit` persists an audit trail.

However, **when an event is processed** determines data correctness. An event published **inside** a transaction does not mean that transaction has committed. Spring Framework provides `@TransactionalEventListener` to bind a listener to a **transaction lifecycle phase**. Among them, `TransactionPhase.BEFORE_COMMIT` specifies: **execute the callback right before the source transaction is committed, while the commit process is underway**.

This is an important distinction compared to post-commit processing:

- In `BEFORE_COMMIT`, the source transaction **has not completed yet**. If the listener writes data using the same transaction manager and the same transactional resource, that write can be committed or rolled back **together with** the publisher's changes.
- In `AFTER_COMMIT`, the source transaction **has already committed**. A listener failure cannot roll back the source result that just committed.
- `BEFORE_COMMIT` is not asynchronous by default. The listener can prolong commit wait time, hold locks, and increase response latency.

In the **SPRING_MODULITH_APPLICATION_EVENTS** learning module, understanding the `BEFORE_COMMIT` phase helps you choose properly between actions requiring atomicity, secondary work that should run after commit, the Event Publication Registry, retries, and module boundary design. This guide focuses on the **BEFORE_COMMIT phase** and does not conflate it with `@ApplicationModuleListener`, which is designed for post-commit reactions.

## 2. Execution order: publish first, BEFORE_COMMIT callback later

Suppose the `orders` application service runs in transaction `T1`:

~~~mermaid
sequenceDiagram
    participant API as Client
    participant O as orders service
    participant S as Spring Events
    participant A as audit listener
    participant DB as Database
    API->>O: confirmOrder()
    Note over O,DB: Transaction T1 starts
    O->>DB: Update order status in T1
    O->>S: publishEvent(OrderConfirmed)
    S-->>O: Register BEFORE_COMMIT callback
    Note over O,S: Audit listener does not run at publish time
    O-->>S: Business method completes
    S->>A: BEFORE_COMMIT in T1
    A->>DB: Write audit using same T1
    A-->>S: Succeeds
    S->>DB: Commit T1
    DB-->>API: Order and audit committed
~~~

The diagram illustrates the **happy path** with an imperative transaction managed by Spring; the actual SQL flush point depends on JPA/JDBC and the transaction manager. Do not think that calling `publishEvent(...)` itself starts the commit. Spring registers phase-bound handling, and the transaction manager triggers the callback when **commit actually begins**.

A concise breakdown:

1. The `@Transactional` method starts a transaction, modifies data, and publishes the event.
2. Spring receives the event and identifies listeners registered for the `BEFORE_COMMIT` phase.
3. When the transaction manager enters the commit sequence, the listener is invoked **before** the final commit operation.
4. Listener success **does not guarantee** the transaction will definitely commit: flushing, database constraints, or the commit itself can still fail afterward.
5. If the source transaction rolls back **before entering the commit phase**, the `BEFORE_COMMIT` callback will not run.

**Common misconception:** `BEFORE_COMMIT` means *before commit*, not *immediately at publish*. Nor does it mean "all SQL statements have already flushed to the database." Even within the same transaction, flush timing and change visibility still depend on the persistence provider and isolation level.

## 3. Comparing the four TransactionPhase values

Spring Framework defines these standard phases for `@TransactionalEventListener`:

| Phase | When is the callback executed? | Recommended use cases |
| --- | --- | --- |
| `BEFORE_COMMIT` | When the transaction starts the commit process, **before** the final commit | Writes/checks that must share the source transaction and may abort the commit |
| `AFTER_COMMIT` | After the source transaction commits successfully; **default** if `phase` is omitted | Side effects that only make sense once the business action has completed |
| `AFTER_ROLLBACK` | After the transaction rolls back | Observation/cleanup that does not require writing into the rolled-back transaction |
| `AFTER_COMPLETION` | When the transaction ends, whether committed or rolled back | Lifecycle tracking, context cleanup |

Declaration example:

~~~java
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@TransactionalEventListener(phase = TransactionPhase.BEFORE_COMMIT)
void beforeCommit(OrderConfirmed event) {
    // Invoked during the commit process, before the final commit.
}
~~~

Do not confuse the phase with **thread execution semantics**:

- A plain `@EventListener` is invoked immediately at `publishEvent(...)` (synchronously by default), **without waiting for a transaction phase**.
- `@TransactionalEventListener(BEFORE_COMMIT)` is bound to the transaction and **does not automatically become asynchronous**.
- `@TransactionalEventListener(AFTER_COMMIT)` also **does not automatically become asynchronous**; the callback may still run on the thread completing the transaction.
- Spring Modulith's `@ApplicationModuleListener` combines **post-commit**, **asynchronous** execution, and a separate transaction (`REQUIRES_NEW`). It is not equivalent to `BEFORE_COMMIT`.

Choosing a phase should be based on **business consistency requirements**, not simply wanting to use a particular annotation.

## 4. Example: mandatory audit logging in the same transaction as order confirmation

Suppose an internal rule requires: **a confirmed order must not be committed unless a corresponding audit record is persisted in the same database transaction**. Audit persistence belongs to the `audit` module, while `orders` owns only orders.

A Spring Modulith package-convention structure:

~~~text
com.example.shop/
├── ShopApplication.java
├── orders/
│   ├── OrderConfirmed.java               # Public event API
│   └── internal/
│       ├── OrderService.java
│       ├── OrderEntity.java
│       └── OrderRepository.java
├── audit/
│   └── internal/
│       ├── OrderConfirmationAuditListener.java
│       └── AuditWriter.java              # Owns audit data exclusively
└── notifications/
    └── internal/
        └── ConfirmationNotificationListener.java
~~~

### 4.1. Public event of orders

~~~java
// com/example/shop/orders/OrderConfirmed.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID correlationId,
        UUID orderId,
        Instant occurredAt
) {
    public OrderConfirmed {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(correlationId, "correlationId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
~~~

`eventId` identifies the logical event; `correlationId` helps trace the entire workflow; `orderId` is the business key. Do not pass an `OrderEntity` that may still be attached to a persistence context to a receiving module. Each `public` type in the example belongs in its own Java file.

### 4.2. Publisher updates data and publishes event inside a transaction

~~~java
// com/example/shop/orders/internal/OrderService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderConfirmed;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderService(OrderRepository orders,
                        ApplicationEventPublisher publisher,
                        Clock clock) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId, UUID correlationId) {
        OrderEntity order = orders.findById(orderId).orElseThrow();

        if (order.isConfirmed()) {
            return; // Do not emit an event when state has not changed.
        }

        order.confirm(); // Apply orders business rules.

        publisher.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                correlationId,
                order.getId(),
                Instant.now(clock)));
    }
}
~~~

`OrderEntity`, `OrderRepository`, and the `Clock` bean are illustrative components that must be implemented/configured in the application. For two concurrent confirmation requests, checking `isConfirmed()` alone is insufficient: versioning/optimistic locking or an equivalent mechanism is needed.

**The event is published before commit**, so during the `BEFORE_COMMIT` phase it represents information about a change **about to commit**, not a durably confirmed fact. Consumers that require guaranteed persisted data should wait for `AFTER_COMMIT`.

### 4.3. BEFORE_COMMIT listener writes to data owned by audit

~~~java
// com/example/shop/audit/internal/OrderConfirmationAuditListener.java
package com.example.shop.audit.internal;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class OrderConfirmationAuditListener {
    private final AuditWriter audit;

    OrderConfirmationAuditListener(AuditWriter audit) {
        this.audit = audit;
    }

    @TransactionalEventListener(phase = TransactionPhase.BEFORE_COMMIT)
    void on(OrderConfirmed event) {
        audit.insertConfirmation(
                event.eventId(), event.orderId(),
                event.correlationId(), event.occurredAt());
    }
}
~~~

In this example, `AuditWriter` and `OrderService` use **the same transaction manager and database connection participating in the source transaction**. `AuditWriter` must not run in a separate transaction if the requirement is for audit logging and order confirmation to be **atomic**.

Illustrative JDBC implementation assuming **PostgreSQL**, using `JdbcTemplate` configured with the same `DataSource` managed by the transaction manager:

~~~java
// com/example/shop/audit/internal/AuditWriter.java
package com.example.shop.audit.internal;

import java.time.Instant;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class AuditWriter {
    private final JdbcTemplate jdbc;

    AuditWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void insertConfirmation(UUID eventId, UUID orderId,
                            UUID correlationId, Instant occurredAt) {
        jdbc.update("""
                INSERT INTO audit.order_confirmation_log
                    (event_id, order_id, correlation_id, occurred_at)
                VALUES (?, ?, ?, ?)
                """, eventId, orderId, correlationId, occurredAt);
    }
}
~~~

An example audit table with a unique key:

~~~sql
-- PostgreSQL; assumes audit schema already exists.
CREATE TABLE audit.order_confirmation_log (
    event_id       UUID PRIMARY KEY,
    order_id       UUID NOT NULL,
    correlation_id UUID NOT NULL,
    occurred_at    TIMESTAMPTZ NOT NULL
);
~~~

In the normal case, when the listener succeeds, the audit record and the order status change are committed **in the same T1**. If the audit SQL statement throws an unhandled exception, the transaction manager can roll back both. If the database rejects the commit after the listener has written the audit record within the transaction, all changes in T1 also roll back.

**The condition for atomicity is sharing the transactional resource and an appropriate transaction manager**, not merely two beans running inside one JVM. If `audit` writes to a different database, uses a different transaction manager, or calls an HTTP service, `BEFORE_COMMIT` **does not provide distributed atomicity**.

## 5. Three scenarios: successful commit, rollback before commit, error in BEFORE_COMMIT

### 5.1. Happy path

~~~text
T1 BEGIN
  orders: update status to CONFIRMED
  orders: publish OrderConfirmed(E1)
  Spring: register BEFORE_COMMIT(E1) listener
T1 BEFORE_COMMIT
  audit: INSERT audit_log(E1) in T1
T1 COMMIT
  orders and audit committed together
~~~

`@TransactionalEventListener(BEFORE_COMMIT)` does not run immediately at publish time; it waits for the transaction to enter the commit process. If multiple events are published in the same transaction, each matching publication can register a corresponding callback; **the listener is not automatically invoked only once for the entire transaction**.

### 5.2. Rollback before reaching the BEFORE_COMMIT phase

~~~text
T1 BEGIN
  orders: update status
  orders: publish OrderConfirmed(E1)
  service: throw exception causing T1 rollback
T1 ROLLBACK
  BEFORE_COMMIT is not executed
~~~

This differs from a synchronous `@EventListener`: a regular listener would already have run at `publishEvent(...)`, before the source rolled back. That is why you must not send emails or call a payment gateway inside a synchronous listener based on uncommitted facts.

### 5.3. BEFORE_COMMIT listener throws an exception

~~~mermaid
flowchart TB
    P["publish OrderConfirmed"] --> BC["BEFORE_COMMIT callback"]
    BC --> A{"Audit write succeeds?"}
    A -->|"No; exception propagates"| RB["Transaction manager rolls back T1"]
    A -->|"Yes"| COM["Continue T1 commit process"]
    COM --> OK{"DB commit succeeds?"}
    OK -->|"Yes"| DONE["Orders + audit committed"]
    OK -->|"No"| FAIL["Cannot treat event as committed"]
~~~

With Spring's standard transaction managers, a runtime exception from a `beforeCommit` callback propagates into the commit process, which can cause the transaction to roll back. **Do not swallow the exception and return normally** if auditing is mandatory. For commit failures occurring after the callback, handle error reporting and reconcile according to the actual transaction outcome.

Do not place work in `BEFORE_COMMIT` if its failure does not warrant rolling back the entire order. For example, if an email service is temporarily down while the order should still be accepted, the email is not a commit condition and should be moved to a **post-commit** listener.

## 6. Important limitation: BEFORE_COMMIT does not guarantee data is flushed

In JPA/Hibernate, `repository.save(...)` or mutating a managed entity may only be recorded in the persistence context; the actual SQL may be flushed on query, on commit, or according to configuration.

Therefore:

- A `BEFORE_COMMIT` listener can see entity changes within **the same persistence context**, but should not assume SQL queries on another connection path will see those changes.
- SQL executed within **the same transaction** is still subject to the persistence provider's isolation and flush rules.
- If the listener requires flushed data to execute dependent read SQL, design the flush point explicitly; **do not treat the phase name `BEFORE_COMMIT` as meaning "after flush."**
- Forcing an early flush just to serve a listener increases persistence coupling. It may be cleaner to pass the required data in the event or use an explicit synchronous API.

Another risk is that database constraint errors may only surface at **flush/commit**, after the listener appears to have finished. Therefore, **a "before commit listener success" log is not proof of a successful commit**.

## 7. Should BEFORE_COMMIT be used to validate business invariants?

Technically, a `BEFORE_COMMIT` listener can throw an error and prevent the transaction from completing. This makes it tempting for **validation**. However, for a core invariant, using an event listener can introduce **hidden orchestration**:

~~~java
// Anti-pattern when this is a mandatory condition to create an order.
@TransactionalEventListener(phase = TransactionPhase.BEFORE_COMMIT)
void validateStock(OrderConfirmed event) {
    if (!inventoryApi.hasEnoughStock(event.orderId())) {
        throw new IllegalStateException("Not enough stock");
    }
}
~~~

In this case, `orders` only knows `publishEvent`, yet the **order confirmation** result secretly depends on a listener. Anyone reading `OrderService.confirm(...)` cannot see the inventory check and struggles to understand why the transaction sometimes rolls back. Moreover, reading stock availability and then committing the order does not necessarily prevent race conditions or guarantee cross-module consistency.

If `inventory` must confirm stock reservation **before** the order is accepted, use a synchronous API with an explicit result or a stateful workflow (`PENDING_STOCK`, `STOCK_RESERVED`, `CONFIRMED`). Do not hide critical business decisions behind `BEFORE_COMMIT` merely to avoid an explicit API call.

Conversely, when the rule genuinely is **"must write the audit record along with the orders commit,"** a same-transaction listener can be an intentional choice. This is **transactional coupling** that the team must accept and test; you cannot simultaneously demand atomicity across two modules and promise they are completely independent in failure modes.

**Rule of thumb:** business decisions requiring an explicit response should live in an application service, domain service, or process manager. `BEFORE_COMMIT` is only appropriate for responsibilities that must participate in the commit and are explicitly documented in the architecture.

## 8. Using the same event for BEFORE_COMMIT audit and AFTER_COMMIT notification

A single event can have multiple listeners, each registering for the phase suited to its role.

~~~mermaid
flowchart TB
    O["orders confirms order, publishes OrderConfirmed"]
    O --> BC["audit listener BEFORE_COMMIT"]
    BC -->|"audit succeeds"| C{"Source transaction commits?"}
    BC -->|"audit fails"| R["Roll back source"]
    C -->|"Yes"| AC["notifications listener AFTER_COMMIT"]
    C -->|"No"| R
    AC --> E["Send idempotent email"]
~~~

The `notifications` listener should process **after the source has committed**:

~~~java
// com/example/shop/notifications/internal/ConfirmationNotificationListener.java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ConfirmationNotificationListener {
    private final NotificationService notifications;

    ConfirmationNotificationListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        notifications.sendConfirmationOnce(
                event.orderId(), event.eventId());
    }
}
~~~

Spring Modulith's `@ApplicationModuleListener` uses the **AFTER_COMMIT**, **async**, and new-transaction (`REQUIRES_NEW`) listener model. Transactions, the async executor, and required dependencies must be configured accordingly. `NotificationService` is an illustrative abstraction; the application must implement deduplication and error handling.

If the `BEFORE_COMMIT` audit fails and causes T1 to roll back, the `AFTER_COMMIT` listener **must not be invoked** as though the order had been confirmed. If T1 commits but the email fails, the order **cannot be rolled back**; the email failure must be handled independently.

Such a design embodies two different policies:

| Side effect | Business nature | Appropriate phase |
| --- | --- | --- |
| Mandatory audit record committed together | Without audit, order cannot be confirmed | `BEFORE_COMMIT`, same T1 |
| Confirmation email | Sent only when order truly committed; can be delayed | `AFTER_COMMIT` / `@ApplicationModuleListener` |
| Reporting projection | Read data can be eventually consistent | `AFTER_COMMIT` with retry/idempotency |
| Pre-confirmation stock check | Mandatory condition needing explicit outcome | Explicit synchronous API/orchestration, not hidden in a listener |

## 9. How does BEFORE_COMMIT affect latency and locking?

A `BEFORE_COMMIT` listener sits on **the commit path of the source transaction**. Therefore, its execution time can increase:

- How long the HTTP request waits for `@Transactional` to finish.
- How long the transaction holds database connections and locks.
- Database contention under concurrent transactions.
- Request timeouts or failure rates if the audit listener calls slow services.

A **hypothetical quantitative** example:

| Step | Duration |
| --- | ---: |
| Validate and update order | 35 ms |
| BEFORE_COMMIT listener writes audit | 20 ms |
| Commit and other overhead | 15 ms |
| **Approximate response** | **70 ms** |

If the audit listener switches to an external HTTP call taking 800 ms, response latency grows substantially and the transaction holds resources much longer. That is why `BEFORE_COMMIT` should not be used for emails, webhooks, or external network APIs without an exceptional consistency justification and failure-handling mechanism.

Switching to post-commit `@ApplicationModuleListener` can shorten the request critical path, but it also **changes business atomicity**: if the audit no longer commits with the source, it can temporarily fail even after the order is confirmed. This is a **business trade-off**, not merely a performance optimization.

## 10. Does the Event Publication Registry replace BEFORE_COMMIT?

**No.** Spring Modulith's Event Publication Registry tracks application event publications to transactional listeners, detects incomplete publications, and supports recovery depending on implementation/configuration. When backed by a suitable durable store (such as JDBC or JPA), the registry can coordinate with the source transaction to persist publications.

However:

1. The registry **does not turn a BEFORE_COMMIT side effect into a committed one**; the final outcome is still decided by the transaction manager.
2. The registry does not replace a same-transaction audit rule. If atomic auditing is required, you must verify the audit shares the transaction/resource and that an audit failure rolls back the transaction.
3. The registry does not automatically make a `BEFORE_COMMIT` listener run asynchronously or in a separate transaction.
4. How registration/completion marking works for different listener types must be verified against your Spring Modulith version and backend; **do not assume every BEFORE_COMMIT listener has the same recovery policy as an AFTER_COMMIT listener**.
5. Resubmitting a publication after commit no longer has the original source transaction context. **Do not use it to "re-run BEFORE_COMMIT" expecting changes to belong to the already-ended T1.**

Distinguish two questions:

- **BEFORE_COMMIT:** should the source transaction be allowed to commit when mandatory work has not completed?
- **Registry + AFTER_COMMIT:** has a post-commit side effect succeeded; if not, how can event delivery be recovered?

For side effects that can run after commit, the typical choice is `@ApplicationModuleListener` plus a durable registry, controlled retries, and idempotent listeners. Do not use `BEFORE_COMMIT` as a substitute for a reliable messaging system.

## 11. Transaction pitfalls easy to miss

### 11.1. Publishing outside a transaction

~~~java
// Without @Transactional, and assuming no outer transaction.
void confirmWithoutTransaction(OrderConfirmed event) {
    publisher.publishEvent(event);
}
~~~

By default, `@TransactionalEventListener` **is not executed** when no transaction is active. You can set `fallbackExecution = true` to invoke the listener even outside a transaction, but for logic **that must run before commit**, that option defeats the purpose: there is no commit to wait for.

**Recommendation:** keep `fallbackExecution = false` (the default) for `BEFORE_COMMIT` listeners requiring atomicity, ensure the publisher is called inside a Spring-managed transaction, and test it.

### 11.2. Self-invocation bypassing the transaction proxy

In the default proxy model, a method in the same bean calling another `@Transactional` method directly can **bypass the proxy**, so the expected transaction never starts. The event is then published outside a transaction and the listener does not run.

Call through a proper Spring bean/proxy or establish clear transaction boundaries at the application service layer. Do not fix this by enabling `fallbackExecution` just to make the listener "seem to run."

### 11.3. `REQUIRES_NEW` creates an independent transaction

If the publisher emits an event inside a `@Transactional(propagation = REQUIRES_NEW)` method, the `BEFORE_COMMIT` callback binds to **that inner transaction**, not automatically to the suspended outer transaction.

As a result, the `REQUIRES_NEW` transaction might commit, and then the outer transaction rolls back. Never assume nested transactions share the same fate. Event design must clearly identify **which transaction is the source of business truth**.

### 11.4. Async and transaction context

With imperative transaction management, the transaction context is typically thread-bound. Offloading `BEFORE_COMMIT` work to a new executor/thread can cause that work **not to participate in T1**.

Do not put `@Async` on a pre-commit listener expecting both a fast response and same-transaction writes; those two goals conflict in timing and context. With reactive transactions, context propagation requires a different mechanism (such as Spring Framework's `TransactionalEventPublisher` in supported versions) and must not be inferred from thread-bound behavior.

### 11.5. Listener starts its own transaction via another annotation

If a `BEFORE_COMMIT` listener calls a service using `REQUIRES_NEW`, that service's write can commit **independently before T1**. If T1 then rolls back, orphaned "audit" data remains without a matching order. To commit audit and orders atomically, do not accidentally switch to a separate transaction.

## 12. Testing the BEFORE_COMMIT phase

You must verify **callback timing** and **rollback semantics**, not merely confirm that a listener received an event.

| Scenario | Expected outcome |
| --- | --- |
| Source transaction commits, audit succeeds | Order status and audit both exist after commit |
| Publish in transaction then explicitly roll back | No audit from BEFORE_COMMIT listener and no order changes |
| Audit listener throws exception in BEFORE_COMMIT | Method/transaction fails; order is not committed |
| Audit listener succeeds but DB commit fails | Must not conclude order completed from audit listener log alone |
| Publish outside transaction | Listener does not run by default |
| Email AFTER_COMMIT listener registered for same event | Runs only when source transaction commits successfully |
| Retrying same command or publishing two events | Must define idempotency policy and avoid duplicate audit/side effects |
| Listener attempts to use a separate transaction manager | Verify atomicity with an integration test, do not rely on annotation names |

### 12.1. Unit testing publication

A unit test of `OrderService` can mock `ApplicationEventPublisher` to verify `OrderConfirmed` is only published when order state changes. However, a mocked publisher **does not trigger transaction synchronization**, so it does not prove the `BEFORE_COMMIT` listener runs in the right phase.

### 12.2. Integration testing with TransactionTemplate

The following example illustrates callback timing using JUnit 5 and AssertJ. Assume the test has a Spring context, a real `ApplicationEventPublisher`, `PlatformTransactionManager`, and `AuditProbe` (an abstraction checking committed audit records):

~~~java
// Pseudocode integration test: AuditProbe is a test helper.
@Autowired TransactionTemplate transactionTemplate;
@Autowired ApplicationEventPublisher publisher;
@Autowired AuditProbe auditProbe;

@Test
void beforeCommitListenerRunsAtCommitBoundary() {
    UUID eventId = UUID.randomUUID();
    UUID correlationId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();

    transactionTemplate.executeWithoutResult(status -> {
        publisher.publishEvent(new OrderConfirmed(
                eventId, correlationId, orderId, Instant.now()));

        // Has not entered BEFORE_COMMIT yet at this point.
        assertThat(auditProbe.exists(eventId)).isFalse();
    });

    // TransactionTemplate has committed, BEFORE_COMMIT callback was invoked.
    assertThat(auditProbe.exists(eventId)).isTrue();
}

@Test
void rollbackSkipsBeforeCommitListener() {
    UUID eventId = UUID.randomUUID();

    assertThatThrownBy(() ->
        transactionTemplate.executeWithoutResult(status -> {
            publisher.publishEvent(new OrderConfirmed(
                    eventId, UUID.randomUUID(),
                    UUID.randomUUID(), Instant.now()));
            throw new IllegalStateException("Force rollback");
        })
    ).isInstanceOf(IllegalStateException.class);

    assertThat(auditProbe.exists(eventId)).isFalse();
}
~~~

The test code is **illustrative**: it must be placed in a test class with proper imports, declare a `TransactionTemplate` bean or construct one from `PlatformTransactionManager`, and provide `AuditProbe` and a schema/test database. What needs to be proven is that **the callback does not run immediately upon publish**, runs at the commit boundary, and does not run if a rollback occurs beforehand.

To test **a BEFORE_COMMIT listener throwing an error causing rollback**, use an `AuditWriter` test double that throws an exception for a chosen event or configure the database to reject the audit record. Call the publisher inside a real transaction, expect an exception from the commit, and assert **neither the order record nor the audit record is committed**.

### 12.3. Testing Spring Modulith and post-commit consumers

In a full test with `OrderService`, audit, and notifications:

1. Order confirmation succeeds; audit exists after commit; post-commit notification listener is invoked.
2. Audit fails in `BEFORE_COMMIT`; order rolls back; `AFTER_COMMIT` notification does not run.
3. Notification fails after commit; order and audit remain committed; the notification publication is tracked per registry configuration.
4. When notification receives the same event on retry, no duplicate side effect is sent.
5. Run `ApplicationModules.of(ShopApplication.class).verify()` to ensure listeners only import the public event contract and do not reference another module's internal repositories/entities.

`@ApplicationModuleListener` listeners run asynchronously; tests must **wait on conditions with a timeout**, not assert immediately after `publishEvent(...)` returns. A `@Transactional` test method rolls back at the end by default, which can prevent both commit and after-commit callbacks from ever running; structure tests so the source transaction **actually commits**.

## 13. Observability and operations: distinguishing "about to commit" from "committed"

Because `BEFORE_COMMIT` executes before the final outcome, logs must express **the exact lifecycle milestone**.

Do not log:

~~~java
// Semantically wrong when placed in a BEFORE_COMMIT callback:
log.info("Order CONFIRMED and committed, orderId={}", event.orderId());
~~~

Instead:

~~~java
log.debug("BEFORE_COMMIT audit attempt eventId={} orderId={} correlationId={}",
        event.eventId(), event.orderId(), event.correlationId());
~~~

To know that the order and audit **have committed**, rely on committed data or telemetry emitted at the proper post-commit milestone. Do not treat pre-commit logs as the final source of truth in operations.

Useful observability signals:

- Count of transactions rolled back by `BEFORE_COMMIT` callbacks by error type.
- `BEFORE_COMMIT` p95/p99 latency and lock/connection wait levels.
- Count of committed transactions versus confirmation requests.
- Count of incomplete `AFTER_COMMIT` publications per listener when the registry is configured.
- `eventId`, `correlationId`, `orderId` in logs to correlate publisher, callback, and post-commit consumers.

Avoid using UUID `eventId`/`correlationId` values as metric tags due to very high cardinality; store IDs in structured logs/traces while keeping metrics tagged by event name, listener name, status, and error type.

## 14. When should you choose BEFORE_COMMIT?

| Need | Should you use BEFORE_COMMIT? | Reason |
| --- | --- | --- |
| Write audit in **the same database transaction**, audit failure must roll back order | Possibly, if this choice is explicitly designed and tested | Shares transaction and failure point |
| Send order confirmation email | **No** | Emails cannot roll back, may send even if commit later fails |
| Update reporting projection tolerating delay | Usually **no** | Post-commit listener decouples latency and failures |
| Mandatory stock check before confirming order | Prefer explicit API/orchestration | Avoid hidden orchestration via listeners |
| Call payment gateway or external HTTP | **Not recommended** | No atomicity with T1 and holds locks too long |
| Perform cleanup after rollback | No | Use `AFTER_ROLLBACK` or explicit error handling |
| Record "committed" marker | No | At BEFORE_COMMIT, commit is not yet guaranteed to succeed |

Practical rule: **if an effect can fail while the source should still commit successfully, do not put that effect in BEFORE_COMMIT**. If the effect truly must share the transaction, verify that the data/transaction manager genuinely supports atomicity, and that a listener failure rolling back the whole transaction matches the business contract.

## 15. Hands-on exercise

Design a Spring Modulith application with three modules: `orders`, `audit`, `notifications`. Rule: **order confirmation and audit logging must commit together; sending email must occur only after the order commits**.

Requirements:

1. Create a public record `OrderConfirmed(eventId, correlationId, orderId, occurredAt)` in `orders`.
2. Implement `OrderService.confirm(...)` with `@Transactional`, valid state transitions, and publishing the event exactly once.
3. Implement `OrderConfirmationAuditListener` with `@TransactionalEventListener(phase = BEFORE_COMMIT)`, using `JdbcTemplate` to write to the table owned by `audit` via the same transaction manager.
4. Implement `ConfirmationNotificationListener` with `@ApplicationModuleListener`, sending an idempotent email after commit; never send from `BEFORE_COMMIT`.
5. Test three cases: normal commit, rollback before callback, and audit throwing an exception causing rollback.
6. Force the post-commit email listener to fail, observe the publication when a durable registry is configured; verify `orders`/`audit` remain persisted and retries do not send duplicates.
7. Measure pre-commit latency when the audit write is artificially slowed, and explain the impact on transaction duration and HTTP p95.
8. Run module boundary verification with `ApplicationModules.of(ShopApplication.class).verify()` and verify `audit` does not import internal repositories of `orders`.

**Self-assessment questions:**

- Does `BEFORE_COMMIT` run at `publishEvent(...)` or when the transaction prepares to commit?
- If the `BEFORE_COMMIT` callback completes, is the database guaranteed to have committed?
- Why can sending an email in `BEFORE_COMMIT` produce false notifications?
- If the publisher has no transaction, does the listener run by default?
- Why can adding `@Async` or `REQUIRES_NEW` to work that must be atomic with T1 break assumptions?
- Can the registry recovering post-commit listeners replace a same-transaction audit requirement?

## 16. Summary

**`TransactionPhase.BEFORE_COMMIT` is the event-handling phase right before the source transaction commits**, not when the event is published and not after data has been committed. With a compatible transaction manager and transactional resource, the listener can participate in the same transaction, and a listener exception can cause the entire transaction to roll back. In exchange, all work in this phase sits on the commit path, increasing coupling, latency, and lock-holding risk.

In Spring Modulith, use `BEFORE_COMMIT` only for work that **truly must participate in the commit** with well-designed responsibilities. For emails, projections, and side effects that can finish later, use **AFTER_COMMIT** handling such as `@ApplicationModuleListener` paired with a durable Event Publication Registry, controlled retries, and idempotency. When a business invariant must be verified before commit, prefer an explicit API or orchestration flow over hiding decisions in a listener.

**Official references:**

- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework — TransactionPhase API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/event/TransactionPhase.html)
- [Spring Framework — TransactionSynchronization.beforeCommit](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/support/TransactionSynchronization.html#beforeCommit(boolean))
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
