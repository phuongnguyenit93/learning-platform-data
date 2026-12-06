# Distinguishing Post-Operation Callbacks from Post-Commit Events in JPA

In Jakarta Persistence (JPA), an annotation such as `@PostPersist` or `@PostUpdate` contains the word **Post**, which easily misleads developers into thinking *the data has been saved permanently and cannot roll back*. This is a dangerous misconception.

**An entity's post-operation callback is not synonymous with an event after a successful transaction commit.** An entity may already have been INSERTed or UPDATEd when `flush()` ran and the corresponding callback executed, yet the transaction can still roll back due to a business error, constraint violation, optimistic locking failure, timeout, or another component marking the transaction rollback-only.

Consider an order being confirmed:

~~~text
Transaction begin
       |
       v
Order.status = CONFIRMED
       |
       v
flush() -> SQL UPDATE
       |
       v
@PostUpdate runs
       |
       v
Business error in the next step
       |
       v
Transaction rollback
       |
       v
Database still has Order.status = DRAFT
~~~

If `@PostUpdate` already sent an "Order confirmed" email to the customer, that email **cannot roll back automatically alongside the database**. The user receives a notification for a change that **never successfully committed**.

This lesson belongs to the **Data Persistence Relational Access ORM JPA** topic, **Lifecycle Events** chapter, with the direct objective of **"Distinguishing Post-Operation Callbacks from Post-Commit Events"**.

It defines the exact boundaries of JPA lifecycle callbacks, Spring transaction events, JTA transaction synchronization, and transactional outboxes, while providing examples, commit/rollback tests, and selection rules for production systems.

**Rule to remember:**

> `@PostPersist`, `@PostUpdate`, and `@PostRemove` are entity lifecycle callbacks; **they are not confirmation that the transaction has committed**. To perform work *only after a successful commit*, use an appropriate transaction-aware mechanism. To ensure events are not lost if the process crashes, use a durable mechanism such as a **transactional outbox**, rather than just a post-commit callback.

---

## 1. Distinguishing two levels: JPA operations and database transactions

A JPA unit of work typically involves these steps:

1. Start transaction.
2. Load or create entity.
3. Mutate managed state.
4. Provider synchronizes changes into SQL at flush.
5. Database processes SQL inside an uncommitted transaction.
6. Transaction manager attempts to commit.
7. Database confirms commit, or rolls back if unable to complete.
8. Application performs follow-up work based on transaction outcome.

**`flush` and `commit` are not the same operation.**

| Concept | Meaning | Is data durable after the call? |
| --- | --- | --- |
| `entity.setStatus(...)` | Mutates Java managed state | Not yet |
| `em.persist(entity)` | Places a new entity into the persistence context | Not necessarily INSERTed; not committed |
| `em.remove(entity)` | Marks an entity for removal | Not committed |
| `em.flush()` | Synchronizes pending changes into SQL | Not yet; SQL still belongs to the transaction |
| `transaction.commit()` | Completes the transaction successfully | Yes, per database guarantees |
| `transaction.rollback()` | Discards transaction changes | Uncommitted DML is not retained |
| `@PostUpdate` | Lifecycle callback after update per JPA rules | **Does not guarantee commit** |
| `AFTER_COMMIT` listener | Handler triggered after a successful commit outcome | Commit occurred, yet handler is not guaranteed durable event delivery |

### 1.1. An UPDATE operation can complete while the transaction still fails

~~~text
T0 BEGIN
T1 UPDATE orders SET status='CONFIRMED' WHERE id=101
T2 @PostUpdate
T3 INSERT audit_row -> constraint error
T4 ROLLBACK

Final database:
  orders.id=101, status='DRAFT'
~~~

`@PostUpdate` can run at T2 while **having no way to know in advance** whether T3 will succeed.

### 1.2. After commit differs from after flush

~~~text
Entity callback:
  [flush/SQL] --> @PostUpdate --------> [commit or rollback]

Transaction callback:
  [flush/SQL] --> [COMMIT succeeds] --> AFTER_COMMIT
~~~

These two boundaries carry different contracts, so choose according to the **business meaning** of the work required.

## 2. Overview of JPA entity lifecycle callbacks

JPA defines the common callbacks:

- `@PrePersist`
- `@PostPersist`
- `@PreUpdate`
- `@PostUpdate`
- `@PreRemove`
- `@PostRemove`
- `@PostLoad`

They are placed in the entity class or an entity listener class registered via `@EntityListeners`. Each callback corresponds to an **entity lifecycle event**, not an event from the transaction manager signaling commit.

### 2.1. Table of meanings and limits

| Annotation | When is it meaningful? | Does it affirm transaction commit? |
| --- | --- | --- |
| `@PrePersist` | Before the entity is persisted/INSERTed per lifecycle | No |
| `@PostPersist` | After the entity INSERT per lifecycle; may be before commit | **No** |
| `@PreUpdate` | Before updates are synchronized per lifecycle | No |
| `@PostUpdate` | After update per lifecycle; timing may be at flush/transaction completion | **No** |
| `@PreRemove` | Before the entity is removed per lifecycle | No |
| `@PostRemove` | After entity DELETE per lifecycle; may be before commit | **No** |
| `@PostLoad` | After entity is loaded/refreshed per lifecycle | **No** |

Providers differ in exact callback placement around SQL and transaction boundaries in cases like ID generation, flush modes, batching, or lifecycle transitions. However, **none of the callbacks in this table is a portable JPA "after successful commit" hook**.

### 2.2. "Post" means after the entity milestone, not after the transaction milestone

`@PostPersist` may be called after the database executes an INSERT inside an **open transaction**.

`@PostUpdate` may be called after an UPDATE during flush.

`@PostRemove` may be called after a DELETE during flush.

`@PostLoad` can even run during a read operation, with **no write to commit**.

Do not write:

~~~java
@PostUpdate
void notifyCustomer() {
    // Wrong if treated as AFTER_COMMIT.
    emailGateway.send(...);
}
~~~

without accounting for rollbacks and side effects.

---

## 3. Sample model: order and confirmation event

Let us use a small order entity to observe the lifecycle. Examples use Java 17+ and `jakarta.persistence.*`.

### 3.1. Order status

~~~java
package com.example.order.domain;

public enum OrderStatus {
    DRAFT,
    CONFIRMED,
    CANCELLED
}
~~~

### 3.2. `SalesOrder` entity

~~~java
package com.example.order.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EntityListeners;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "sales_orders")
@EntityListeners(SalesOrderLifecycleLogger.class)
public class SalesOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_code", nullable = false, unique = true)
    private String orderCode;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private OrderStatus status;

    @Version
    private Long version;

    protected SalesOrder() {
    }

    public SalesOrder(String orderCode) {
        this.orderCode = orderCode;
        this.status = OrderStatus.DRAFT;
    }

    public Long getId() {
        return id;
    }

    public String getOrderCode() {
        return orderCode;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public Long getVersion() {
        return version;
    }

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only draft orders can be confirmed"
            );
        }
        status = OrderStatus.CONFIRMED;
    }
}
~~~

This entity has:

- A database-generated ID.
- A business state transition from `DRAFT` to `CONFIRMED`.
- `@Version` to detect concurrent updates.
- `@EntityListeners` to observe the lifecycle.

### 3.3. Listener used for technical logging

~~~java
package com.example.order.domain;

import jakarta.persistence.PostLoad;
import jakarta.persistence.PostPersist;
import jakarta.persistence.PostRemove;
import jakarta.persistence.PostUpdate;
import java.util.logging.Logger;

public class SalesOrderLifecycleLogger {

    private static final Logger LOG =
        Logger.getLogger(
            SalesOrderLifecycleLogger.class.getName()
        );

    @PostPersist
    public void afterInsert(SalesOrder order) {
        LOG.fine(
            "JPA PostPersist orderId=" + order.getId()
        );
    }

    @PostUpdate
    public void afterUpdate(SalesOrder order) {
        LOG.fine(
            "JPA PostUpdate orderId=" + order.getId()
        );
    }

    @PostRemove
    public void afterDelete(SalesOrder order) {
        LOG.fine(
            "JPA PostRemove orderId=" + order.getId()
        );
    }

    @PostLoad
    public void afterLoad(SalesOrder order) {
        LOG.fine(
            "JPA PostLoad orderId=" + order.getId()
        );
    }
}
~~~

Here the callback writes only **observational technical logs**; it does not send emails, capture payments, make HTTP calls, or assume the transaction succeeded. A "PostUpdate" log means the ORM reached the corresponding callback milestone, not that the order committed.

**This example listener is not a durable audit system.** Logs can be written even if the transaction later rolls back, and can be lost if the process crashes.

### 3.4. Simple schema

~~~sql
CREATE TABLE sales_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_code VARCHAR(255) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL,
    version BIGINT NOT NULL
);
~~~

The sample schema must be adapted to your project's dialect, migration tooling, and JPA provider.

---

## 4. Declaring callbacks in entities and entity listeners

There are two common ways.

**Directly on the entity:**

~~~java
@Entity
public class ExampleEntity {

    @PostLoad
    private void onLoaded() {
        // Handle only logic suitable for the entity lifecycle.
    }
}
~~~

**In a listener class:**

~~~java
public class ExampleListener {

    @PostPersist
    public void afterPersist(ExampleEntity entity) {
        // Receives the entity undergoing the lifecycle event.
    }
}
~~~

With a listener class, register it:

~~~java
@Entity
@EntityListeners(ExampleListener.class)
public class ExampleEntity {
    // ...
}
~~~

Short snippets illustrate syntax. Do not create a second `ExampleEntity` class in a project that already defines an entity with the same name.

### 4.1. Callbacks are not services with full transaction APIs

JPA lifecycle callbacks have portability constraints. From a callback, do not arbitrarily:

- Call `EntityManager.persist/remove/flush`.
- Open a JPQL query.
- Modify relationships between entities in the same persistence context.
- Invoke complex business logic that may cause the provider to re-enter flush.
- Send HTTP requests that can be slow or fail.
- Trigger side effects that transaction rollback cannot undo.

Portable JPA rules permit modifying non-relationship state of the entity itself where appropriate, yet **do not turn a callback into the orchestrator of another business transaction**.

If additional database work is needed in the same transaction, it is usually much clearer in the **application service**.

### 4.2. Injection into entity listeners depends on the environment

A listener instantiated by the JPA provider is not always a Spring bean or CDI bean with dependencies injected as the application expects. Jakarta EE/CDI and framework integrations may support injection in certain environments, yet do not assume:

~~~java
@Autowired
private EmailService emailService;
~~~

always works in every JPA listener or every Java SE bootstrap.

Even if injection works, **the commit boundary issue remains**. Do not send email inside `@PostUpdate` simply because a service can be injected.

### 4.3. No guarantee of a 1:1 callback per Java operation

A call:

~~~java
order.confirm();
~~~

does not necessarily issue SQL immediately. `@PostUpdate` may fire only when dirty checking/flush executes the UPDATE.

If a field is reassigned to the exact same value, the entity may not be dirty, resulting in **no UPDATE and no `@PostUpdate`**.

If an entity is modified and flushed multiple times within one transaction, callbacks tied to actual updates may run multiple times. Do not use callback counts as counts of "guaranteed committed business events".

---

## 5. Timeline: PostUpdate runs before rollback

A resource-local JPA service illustration:

~~~java
EntityManager em = emf.createEntityManager();

try {
    em.getTransaction().begin();

    SalesOrder order =
        em.find(SalesOrder.class, orderId);

    order.confirm();

    em.flush();
    // UPDATE may have run; @PostUpdate may have run.

    if (businessRuleFailed()) {
        throw new IllegalStateException(
            "Related business operation failed"
        );
    }

    em.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
} finally {
    em.close();
}
~~~

`businessRuleFailed()` is an illustrative business predicate; in real code, replace it with validation or an operation that can fail after flush.

Timeline:

~~~text
t0 BEGIN
t1 SELECT sales_orders WHERE id = ?
t2 Java: DRAFT -> CONFIRMED
t3 em.flush()
t4 SQL UPDATE sales_orders ...
t5 @PostUpdate invoked
t6 businessRuleFailed -> exception
t7 ROLLBACK

Durable state:
  status remains DRAFT
~~~

If an email was sent at t5, the database rollback at t7 cannot recall that email.

### 5.1. Risks go beyond explicit Java exceptions

Rollback can occur when:

- The database raises a foreign key or unique constraint error at flush or commit.
- Optimistic locking detects a stale version.
- Another service layer marks the transaction rollback-only.
- The transaction manager times out or the system aborts the transaction.
- Another operation in the same transaction fails.
- Commit fails due to an infrastructure error.

Therefore, thinking "if `@PostUpdate` ran, it's saved" is wrong even when the service method contains no explicit `throw`.

## 6. PostPersist and PostRemove can also run before commit

### 6.1. PostPersist after INSERT is not after commit

~~~java
em.getTransaction().begin();

SalesOrder order =
    new SalesOrder("ORD-001");

em.persist(order);
em.flush();

// @PostPersist may have already been called.
em.getTransaction().rollback();
~~~

After rollback, the order may **not exist in the database**, even though the callback logged "PostPersist".

With `GenerationType.IDENTITY`, the provider may have to send the INSERT early to obtain the ID; thus the callback can occur right along the `persist`/flush path before commit. With other generation strategies, insert timing may differ.

**A generated ID does not prove the transaction committed.**

### 6.2. PostRemove after DELETE is not after commit

~~~java
em.getTransaction().begin();

SalesOrder order =
    em.find(SalesOrder.class, orderId);

em.remove(order);
em.flush();

// @PostRemove may have already run.
em.getTransaction().rollback();
~~~

If the transaction rolls back, the database may still hold the order as before. Do not delete files from object storage or emit an "order permanently deleted" event inside `@PostRemove`.

### 6.3. PostLoad is even further from commit

`@PostLoad` runs per entity load or refresh lifecycle depending on provider and access pattern. It can occur during a pure read operation with no DML or transaction commit.

~~~java
SalesOrder order =
    em.find(SalesOrder.class, orderId);

// @PostLoad may be invoked during the load.
~~~

If the same context already holds the managed entity, a second `find` may return the existing instance without a fresh load and without calling `@PostLoad` again.

---

## 7. Flush can happen automatically before a query

Not all code calls `em.flush()` explicitly.

Under standard flush modes, the provider may synchronize pending changes before executing a relevant JPQL query.

~~~java
order.confirm();

// May cause the provider to flush pending changes
// before the query, depending on flush mode and provider.
List<SalesOrder> matches = em.createQuery(
    """
    SELECT o
    FROM SalesOrder o
    WHERE o.status = :status
    """,
    SalesOrder.class
)
.setParameter("status", OrderStatus.CONFIRMED)
.getResultList();
~~~

If flush executes before SELECT, `@PostUpdate` can run **right inside the query call** while the transaction is still open.

### 7.1. Do not rely on "callbacks only run at commit"

Flawed design assumption:

~~~text
@PostUpdate will run right at commit,
so side effects in the callback are definitely safe.
~~~

More accurate:

~~~text
@PostUpdate is tied to the JPA update lifecycle;
timing can be at flush or transaction completion
and is not a successful-commit signal.
~~~

### 7.2. `FlushModeType.COMMIT` is not an after-commit event either

`FlushModeType.COMMIT` affects SQL synchronization scheduling, yet it does not turn `@PostUpdate` into a contract meaning "only after successful commit". Errors can still occur while the commit itself is being processed after lifecycle callbacks have run.

To observe transaction outcomes, use an appropriate transaction manager integration.

---

## 8. Two independent event streams

A system should distinguish:

**Stream A — entity persistence lifecycle:**

~~~text
Entity persisted/dirtied/removed
             |
             v
Provider chooses flush point
             |
             v
INSERT / UPDATE / DELETE
             |
             v
@PostPersist / @PostUpdate / @PostRemove
             |
             v
Transaction can still commit or roll back
~~~

**Stream B — successful-commit notification:**

~~~text
Application service executes business action
             |
             v
Publish a domain/application event
  inside transaction, or write outbox row
             |
             v
Transaction manager attempts commit
             |
       +-----+------+
       |            |
       v            v
   COMMITTED     ROLLED BACK
       |            |
       v            v
 AFTER_COMMIT    Do not emit
 processing      success event
~~~

In Stream B, the event is bound to the **outcome of the transaction**, not merely to the entity passing a callback.

### 8.1. Domain events differ from entity lifecycle events

For example, `OrderConfirmedEvent` means:

> "The order confirmation business action occurred and the confirming transaction committed successfully."

Whereas `@PostUpdate` only says:

> "The provider updated an entity per lifecycle and invoked the corresponding callback."

An entity update can originate from other actions: changing an address, updating a note, correcting a status, or running a migration. `@PostUpdate` does not know **what the business intent was**.

Create domain events in the **application service**, where the business operation is explicitly known.

---

## 9. Spring: `@EventListener` vs. `@TransactionalEventListener`

When using Spring Framework/Spring Data JPA, two listener types are easily confused.

### 9.1. Plain event: `@EventListener`

~~~java
@Component
public class ImmediateOrderListener {

    @EventListener
    public void on(OrderConfirmedEvent event) {
        notificationGateway.send(event.orderId());
    }
}
~~~

With the default synchronous application event publisher, `@EventListener` normally executes **immediately at the moment of `publishEvent`**, possibly still inside an uncommitted transaction.

~~~text
@Transactional method begins
    |
    +-- order.confirm()
    +-- publisher.publishEvent(event)
            |
            v
        @EventListener runs IMMEDIATELY
            |
            v
        sends email
    |
    +-- commits or rolls back afterward
~~~

Do not use a plain event listener and assume Spring waits for commit automatically.

### 9.2. Transaction-bound event: `@TransactionalEventListener`

Spring provides:

~~~java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT
)
public void on(OrderConfirmedEvent event) {
    notificationGateway.send(event.orderId());
}
~~~

When the event is published inside a Spring-managed transaction and the listener uses `AFTER_COMMIT`, the handler is bound to the transaction outcome and runs after the transaction **commits successfully**.

This is a much better mechanism when you need **not to send notifications for a rolled-back transaction**.

**However, it is not durable event delivery across process crashes.** After the database commits, if the JVM dies before the listener processes it, the in-memory event can be lost.

---

## 10. Complete example: publishing `OrderConfirmedEvent` in the right place

### 10.1. Event containing self-contained data

~~~java
package com.example.order.event;

public record OrderConfirmedEvent(
    Long orderId,
    String orderCode
) {
}
~~~

The event does not hold the managed `SalesOrder` entity. This is important because after commit the persistence context may no longer be valid, and the listener must not depend on lazy loading an object passed outside the transaction.

### 10.2. Spring Data repository

~~~java
package com.example.order.repository;

import com.example.order.domain.SalesOrder;
import org.springframework.data.jpa.repository.JpaRepository;

public interface SalesOrderRepository
        extends JpaRepository<SalesOrder, Long> {
}
~~~

### 10.3. Application service performing the business operation

~~~java
package com.example.order.service;

import com.example.order.domain.SalesOrder;
import com.example.order.event.OrderConfirmedEvent;
import com.example.order.repository.SalesOrderRepository;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderCommandService {

    private final SalesOrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderCommandService(
            SalesOrderRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void confirm(Long orderId) {
        SalesOrder order = orders.findById(orderId)
            .orElseThrow(
                () -> new IllegalArgumentException(
                    "Order does not exist: " + orderId
                )
            );

        order.confirm();

        events.publishEvent(
            new OrderConfirmedEvent(
                order.getId(),
                order.getOrderCode()
            )
        );

        // Spring transaction interceptor will flush/commit
        // when the method finishes successfully.
    }
}
~~~

**Point to note:** `publishEvent` is called here **before commit**. Safety comes not from the `publishEvent` call itself, but from the listener being bound to `AFTER_COMMIT`.

### 10.4. Listener running only after commit

~~~java
package com.example.order.event;

import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class OrderConfirmationListener {

    private final NotificationGateway notifications;

    public OrderConfirmationListener(
            NotificationGateway notifications) {
        this.notifications = notifications;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void afterCommit(OrderConfirmedEvent event) {
        notifications.sendOrderConfirmed(
            event.orderId(),
            event.orderCode()
        );
    }
}
~~~

Gateway interface:

~~~java
package com.example.order.event;

public interface NotificationGateway {

    void sendOrderConfirmed(
        Long orderId,
        String orderCode
    );
}
~~~

In this example, the notification gateway is an abstraction for a notification delivery system. Implementations may call HTTP/email, yet require appropriate timeouts, idempotency, and retry policies.

### 10.5. Success sequence

~~~text
Controller -> OrderCommandService.confirm(101)
                 |
                 v
          Spring transaction begins
                 |
                 v
          Load SalesOrder#101
                 |
                 v
          DRAFT -> CONFIRMED
                 |
                 v
          publish OrderConfirmedEvent
                 |
                 v
          Listener registered for AFTER_COMMIT
                 |
                 v
          Flush UPDATE and commit succeeds
                 |
                 v
          AFTER_COMMIT listener runs
                 |
                 v
          Send notification
~~~

### 10.6. Rollback sequence

~~~text
Service confirm(101)
      |
      v
DRAFT -> CONFIRMED
      |
      v
Publish event into transaction scope
      |
      v
Exception / rollback-only / commit failure
      |
      v
ROLLBACK
      |
      v
AFTER_COMMIT listener does not run
~~~

This is the crucial difference compared to sending notifications directly inside `@PostUpdate` or a synchronous `@EventListener`.

---

## 11. Phases of `@TransactionalEventListener`

Spring supports several phases:

| Phase | Timing | Use case |
| --- | --- | --- |
| `BEFORE_COMMIT` | Before commit while the transaction is completing | Pre-commit logic, not external success notifications |
| `AFTER_COMMIT` | After the transaction commits successfully | Best-effort post-commit signals/notifications |
| `AFTER_ROLLBACK` | After the transaction rolls back | Metrics or appropriate cleanup/compensation logic |
| `AFTER_COMPLETION` | After transaction completion whether committed or rolled back | Cleanup/observability that does not assume success |

### 11.1. `BEFORE_COMMIT` does not guarantee subsequent commit

A `BEFORE_COMMIT` listener can run right before the commit step fails, so it is likewise unsuitable for emitting "completed" externally.

### 11.2. `AFTER_ROLLBACK` is not a signal to delete business data

`AFTER_ROLLBACK` is useful for recording metrics or releasing temporary resources. Do not attempt to delete database rows within the already rolled-back transaction.

### 11.3. `AFTER_COMPLETION` requires checking outcome if needed

`AFTER_COMPLETION` means the transaction ended, **not that it committed**. With JTA `Synchronization.afterCompletion(int status)`, `status` indicates committed, rolled back, or unknown.

If logic is valid only after commit, use `AFTER_COMMIT` or check status explicitly.

## 12. When an event is published outside a transaction

`@TransactionalEventListener` defaults to `fallbackExecution = false`. If an event is published **without an active suitable transaction**, the transaction-bound listener normally does not run.

For example:

~~~java
events.publishEvent(
    new OrderConfirmedEvent(orderId, code)
);
~~~

inside a method with no active transaction **is not a safe way to "send immediately"** when the listener waits on `AFTER_COMMIT`.

### 12.1. `fallbackExecution=true` is a business decision

~~~java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT,
    fallbackExecution = true
)
public void handle(OrderConfirmedEvent event) {
    // ...
}
~~~

When no transaction exists, fallback allows the listener to process the event immediately; at that point **there is no commit to wait for**. This can break "only after database commit" semantics.

Enable fallback only if the use case legitimately permits handling events outside a transaction; do not use it as a symptom fix when a listener "isn't running".

### 12.2. Events must be published in the right transaction scope

Spring transaction synchronization normally binds to the current thread/transaction context. If you publish an event from another thread lacking that transaction context, the listener may not register as intended.

Do not move publishing into `CompletableFuture.runAsync(...)` and assume it still belongs to the original transaction.

---

## 13. `AFTER_COMMIT` does not imply a new transaction

A subtle detail in Spring: when an `AFTER_COMMIT` callback runs, some transaction-bound resources may **still remain accessible during the completion phase**. If the listener attempts database writes through resources still bound to the just-committed transaction, those writes may **fail to commit as the application expects**.

Avoid:

~~~java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT
)
public void handle(OrderConfirmedEvent event) {
    auditRepository.save(
        new NotificationAudit(event.orderId())
    );
    // Do not assume a fresh committing transaction exists.
}
~~~

### 13.1. Use `REQUIRES_NEW` when writing to the database after commit

Extract a separate service:

~~~java
package com.example.order.service;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class NotificationAuditService {

    private final NotificationAuditRepository audits;

    public NotificationAuditService(
            NotificationAuditRepository audits) {
        this.audits = audits;
    }

    @Transactional(
        propagation = Propagation.REQUIRES_NEW
    )
    public void record(Long orderId) {
        audits.save(
            new NotificationAudit(orderId)
        );
    }
}
~~~

Listener:

~~~java
@Component
public class AuditingOrderListener {

    private final NotificationAuditService auditService;

    public AuditingOrderListener(
            NotificationAuditService auditService) {
        this.auditService = auditService;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void handle(OrderConfirmedEvent event) {
        auditService.record(event.orderId());
    }
}
~~~

`NotificationAudit` and `NotificationAuditRepository` are illustrative components to be mapped and implemented per the real schema.

**Why a separate bean?** Spring proxy-based `@Transactional` normally does not intercept self-invocations like `this.record(...)` within the same instance.

### 13.2. `REQUIRES_NEW` does not make two transactions atomic

Transaction A (order confirmation) has already committed. Transaction B (notification audit) starts afterward. If B fails:

~~~text
Transaction A: COMMITTED
Transaction B: ROLLED BACK
~~~

A **does not roll back automatically**. These are two independent transactions, not a single distributed atomic transaction.

If the business requires order confirmation and audit record to share the same commit/rollback fate, **write the audit record inside Transaction A** instead of waiting for `AFTER_COMMIT` to run Transaction B.

---

## 14. Failures in `AFTER_COMMIT` do not undo a completed commit

Suppose the database already committed the order as CONFIRMED. Next, the listener calls the email provider and the provider times out.

~~~text
DB transaction -> COMMITTED
         |
         v
AFTER_COMMIT listener
         |
         v
Email timeout / exception
~~~

**You cannot rely on an exception in the listener to roll back an already-committed transaction.** Depending on Spring event infrastructure/callback handling, the exception may affect the response or error logs, yet the database outcome remains COMMITTED.

Thus an API may face the situation:

- Database saved successfully.
- Email not sent.
- Client receives an error or is unsure whether `confirm` succeeded.
- Client retries the command and duplicate side effects must be avoided.

You must build **idempotency**, dedicated notification delivery status, or an outbox for production handling.

### 14.1. Synchronous HTTP calls in `AFTER_COMMIT` can extend response latency

If the listener is synchronous and calls a slow HTTP/email service:

~~~text
DB commit succeeds:        30 ms
External notification:   2000 ms
Total API response:      > 2030 ms
~~~

Numbers are illustrative. Even an after-commit listener sits on the HTTP request critical path when executed synchronously.

To keep notifications off the response latency path, use a queue/worker or asynchronous processing with an explicit reliability policy. Adding `@Async` alone does not create durable event delivery.

---

## 15. Standard JPA has no portable `@PostCommit`

JPA annotations such as `@PostPersist` and `@PostUpdate` are **entity lifecycle callbacks**. Jakarta Persistence provides no standard annotation equivalent to `@PostCommit` across all entities and providers.

Some ORMs offer proprietary APIs for listening to post-commit events, yet portability, semantics, and registration depend on the provider and version.

To avoid coupling to Hibernate-specific internals, you can choose:

- Spring `@TransactionalEventListener(AFTER_COMMIT)` when Spring is the transaction manager.
- Jakarta Transactions (JTA) `Synchronization.afterCompletion` when using JTA.
- Explicit post-commit handling in application-managed `RESOURCE_LOCAL` code.
- Transactional outbox when durability and retries are required.

Do not force `@PostUpdate` into a role the JPA specification does not promise.

## 16. JTA: `Synchronization.afterCompletion` checks commit status

In Jakarta EE/JTA environments, the transaction manager offers a **Synchronization** callback.

~~~java
package com.example.order.service;

import jakarta.annotation.Resource;
import jakarta.ejb.Stateless;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.transaction.Status;
import jakarta.transaction.Synchronization;
import jakarta.transaction.TransactionSynchronizationRegistry;

@Stateless
public class OrderJtaService {

    @PersistenceContext
    private EntityManager em;

    @Resource
    private TransactionSynchronizationRegistry txRegistry;

    public void confirm(Long orderId) {
        SalesOrder order =
            em.find(SalesOrder.class, orderId);

        if (order == null) {
            throw new IllegalArgumentException(
                "Order does not exist"
            );
        }

        order.confirm();

        Long idForEvent = order.getId();

        txRegistry.registerInterposedSynchronization(
            new Synchronization() {

                @Override
                public void beforeCompletion() {
                    // Not yet considered committed.
                }

                @Override
                public void afterCompletion(int status) {
                    if (status == Status.STATUS_COMMITTED) {
                        // Send signal to appropriate handler.
                        onCommitSignal(idForEvent);
                    }
                }
            }
        );
    }

    private void onCommitSignal(Long orderId) {
        // Example: notify internal component;
        // production needs durability/retry handling.
    }
}
~~~

`SalesOrder` in the example is the entity defined earlier. Compiling in a real project requires matching imports/package declarations for the entity.

### 16.1. Why use `TransactionSynchronizationRegistry`?

`TransactionSynchronizationRegistry` allows JTA components to register a callback for the current transaction via `registerInterposedSynchronization`. Registration requires an active transaction context; do not call it without a transaction expecting the callback to execute automatically.

The callback:

~~~java
afterCompletion(int status)
~~~

can receive:

- `Status.STATUS_COMMITTED`.
- `Status.STATUS_ROLLEDBACK`.
- `Status.STATUS_UNKNOWN` or another status depending on outcome and implementation.

Only the **COMMITTED** branch means successful commit.

### 16.2. Do not manipulate `EntityManager` arbitrarily in `afterCompletion`

Inside `afterCompletion`, the transaction has just finished and resource lifecycles are transitioning. Do not rely on managed entities/proxies or perform JPA writes as if the transaction were still active.

Capturing `idForEvent` prior to commit in the example is intentional. If database reads/writes are needed post-commit, open a **fresh transaction/context** from a properly coordinated component.

### 16.3. `beforeCompletion` is not before successful commit

`beforeCompletion()` runs prior to completion; the transaction can still roll back afterward.

Use it only for logic suited to transaction synchronization, never to emit "order placed successfully".

### 16.4. JTA callbacks also have a crash window

The database may commit while the process running `afterCompletion` crashes before sending the notification. JTA synchronization **does not turn an HTTP call into an atomic member of the database transaction**.

When durable event delivery is required, an outbox remains essential.

---

## 17. Resource-local: explicit post-commit handling in code

If an application uses `EntityManagerFactory.createEntityManager()` with `RESOURCE_LOCAL`, side effects can be placed **after the successful commit call**:

~~~java
public void confirmOrder(
        EntityManagerFactory emf,
        NotificationGateway notifier,
        Long orderId) {

    EntityManager em = emf.createEntityManager();

    String code;

    try {
        em.getTransaction().begin();

        SalesOrder order =
            em.find(SalesOrder.class, orderId);

        if (order == null) {
            throw new IllegalArgumentException(
                "Order not found"
            );
        }

        order.confirm();
        code = order.getOrderCode();

        em.getTransaction().commit();

    } catch (RuntimeException ex) {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
        throw ex;
    } finally {
        em.close();
    }

    // Reached only if commit() returns successfully.
    notifier.sendOrderConfirmed(orderId, code);
}
~~~

**Advantage:** the "commit, then notify" sequence is immediately visible.

**Major limitation:** after commit, the process may crash before calling `notifier`, or `notifier` may fail while the database has already committed. There is no atomicity between database commit and network side effects.

### 17.1. Do not call `notifier` inside `finally`

Wrong:

~~~java
try {
    transaction.commit();
} finally {
    notifier.sendOrderConfirmed(...);
}
~~~

`finally` runs even when `commit` throws an exception. Do not use `finally` as a successful-commit signaling mechanism.

### 17.2. Commit can return an ambiguous outcome on connection drop

If the connection drops right at commit time, the caller may not know whether the database committed or not. That is another reason to design idempotent commands and durable event tracking instead of relying on an in-memory Java flag.

---

## 18. Which kinds of side effects are acceptable in entity callbacks?

Not every callback is "forbidden". Classify the work carefully.

### 18.1. Generally appropriate for callbacks

- Normalizing fields before persist/update.
- Updating timestamps in `@PrePersist`/`@PreUpdate` when logic fits.
- Checking entity-local preconditions.
- Setting non-relationship derived values per portable rules.
- Technical logging for observing lifecycle events (explicitly noted as not proof of commit).

Example:

~~~java
@PrePersist
void beforeInsert() {
    createdAt = java.time.Instant.now();
}
~~~

Avoid calling queries/`EntityManager` and non-portable flush-reentrant operations inside callbacks.

### 18.2. Inappropriate when successful commit is required

- Sending "payment succeeded" emails.
- Calling a shipping API to create a shipment.
- Publishing events to a message broker that must not be emitted on rollback.
- Charging funds in an external system.
- Deleting files outside the database.
- Updating an external search index as a completed business state.
- Sending WebSocket notifications confirming committed data.

These tasks must be driven by the transaction outcome; if **reliable delivery** is needed, use an outbox/inbox or durable state-synchronization design.

### 18.3. Logs/audits come in two distinct kinds

**Technical logs:** may record "PostUpdate invoked" for debugging even if the transaction rolls back.

**Business audits:** recording "Order confirmed successfully" should normally exist only when the business change commits successfully. You can write an **audit row in the same DB transaction** so it rolls back together with the business operation, or emit durable events via an outbox.

Do not mix technical lifecycle logs with committed business audits.

---

## 19. Same-transaction auditing vs. post-commit auditing

If the business requires:

> Confirming an order and writing the audit log must **succeed together or fail together**.

The straightforward approach is writing both entities in the **same transaction**:

~~~java
@Transactional
public void confirm(Long orderId) {
    SalesOrder order = orders.findById(orderId)
        .orElseThrow();

    order.confirm();

    audits.save(
        OrderAudit.confirmed(
            order.getId(),
            "Order confirmed"
        )
    );
}
~~~

`OrderAudit`, `OrderAudit.confirmed`, and `audits` are illustrative components to be defined for the real model.

Inside the same transaction:

~~~text
UPDATE sales_orders
INSERT order_audit
       |
       v
COMMIT -> both succeed

or

ROLLBACK -> neither is saved
~~~

This is **transactional auditing**, requiring no wait for `AFTER_COMMIT` to create the audit row.

### 19.1. Why avoid `EntityManager` calls in `@PostUpdate`?

If `@PostUpdate` directly persists an Audit entity via EntityManager, code can violate portable lifecycle callback restrictions and trigger flush/re-entrancy loops. Putting the audit write in the service is much clearer.

### 19.2. Auditing failed attempts requires a separate policy

If the system must record "attempted but rolled back", that log/audit **cannot share the rolled-back transaction** if it needs to survive. It requires an independent recording mechanism, authorization, and clear distinction between attempted and committed status—never labeling an attempt as a successful order confirmation.

---

## 20. Transactional outbox: more durable than after-commit callbacks

`@TransactionalEventListener(AFTER_COMMIT)` prevents sending events on rollback, yet still leaves a **window for event loss**:

~~~text
Database COMMIT succeeds
           |
           | Process crash
           v
Never manages to send notification
~~~

A **transactional outbox** closes this gap by writing an **outbox record inside the same database transaction** as the business mutation.

~~~text
Transaction A:
    UPDATE sales_orders
    INSERT outbox_events
           |
           v
          COMMIT
           |
           v
   Database holds both business state and event intent
           |
           v
Worker reads committed outbox row
           |
           v
Send message/email to external system
           |
           v
Mark delivered / retry on failure
~~~

If Transaction A rolls back, both the UPDATE and the outbox record roll back. If Transaction A commits, a worker can pick up the outbox row after a process restart.

### 20.1. Illustrative outbox schema

~~~sql
CREATE TABLE outbox_events (
    id VARCHAR(36) PRIMARY KEY,
    aggregate_type VARCHAR(100) NOT NULL,
    aggregate_id BIGINT NOT NULL,
    event_type VARCHAR(120) NOT NULL,
    payload TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    delivered_at TIMESTAMP NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX idx_outbox_pending
    ON outbox_events (delivered_at, created_at);
~~~

This schema is illustrative and conceptually portable; production systems must consider DB dialect, indexing, retention, claiming/leasing, and concurrency.

### 20.2. `OutboxEvent` entity

~~~java
package com.example.order.outbox;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.Instant;

@Entity
@Table(name = "outbox_events")
public class OutboxEvent {

    @Id
    @Column(length = 36)
    private String id;

    @Column(name = "aggregate_type", nullable = false)
    private String aggregateType;

    @Column(name = "aggregate_id", nullable = false)
    private Long aggregateId;

    @Column(name = "event_type", nullable = false)
    private String eventType;

    @Column(name = "payload", nullable = false)
    private String payload;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected OutboxEvent() {
    }

    public OutboxEvent(
            String aggregateType,
            Long aggregateId,
            String eventType,
            String payload) {

        this.id = java.util.UUID.randomUUID().toString();
        this.aggregateType = aggregateType;
        this.aggregateId = aggregateId;
        this.eventType = eventType;
        this.payload = payload;
        this.createdAt = Instant.now();
    }

    public String getId() {
        return id;
    }

    public String getPayload() {
        return payload;
    }
}
~~~

Outbox events must carry a **stable event ID** so downstream consumers can deduplicate.

### 20.3. Writing business update and outbox in one transaction

~~~java
@Service
public class ReliableOrderCommandService {

    private final SalesOrderRepository orders;
    private final EntityManager em;

    public ReliableOrderCommandService(
            SalesOrderRepository orders,
            EntityManager em) {
        this.orders = orders;
        this.em = em;
    }

    @Transactional
    public void confirm(Long orderId) {
        SalesOrder order = orders.findById(orderId)
            .orElseThrow();

        order.confirm();

        String payload =
            "{\"orderId\":" + order.getId() +
            ",\"orderCode\":\"" +
            escapeJson(order.getOrderCode()) + "\"}";

        em.persist(new OutboxEvent(
            "SalesOrder",
            order.getId(),
            "OrderConfirmed",
            payload
        ));
    }

    private static String escapeJson(String value) {
        return value.replace("\\", "\\\\")
            .replace("\"", "\\\"");
    }
}
~~~

This is a minimal example illustrating an **atomic transaction**. Production code should use a **standard JSON serializer** instead of hand-concatenating JSON; the encoder above escapes only a subset of characters and is not a general serialization solution.

The key point is:

~~~text
UPDATE sales_orders
INSERT outbox_events
COMMIT in the same transaction
~~~

If commit fails, there is no committed outbox record for a worker to erroneously send.

### 20.4. Worker delivering outbox events

A worker/dispatcher can:

1. Fetch a batch of undelivered outbox records.
2. Claim/lock records so multiple workers do not process the same row simultaneously.
3. Dispatch to the message broker or email service.
4. Record delivery result.
5. Retry if delivery is not confirmed.
6. Preserve the event ID for idempotency.

In PostgreSQL, `FOR UPDATE SKIP LOCKED` is one way to claim rows; that is a database-specific SQL feature, not portable JPQL across all providers.

### 20.5. At-least-once and duplicate delivery

An important scenario:

~~~text
Worker sends event successfully
          |
          v
Process crashes before setting delivered_at
          |
          v
Worker restarts and sends event again
~~~

An outbox ensures **committed event intent is not lost**, yet can still produce **duplicate deliveries**. Subscribers must therefore be **idempotent** or use an inbox/deduplication keyed by event ID.

Do not claim "an outbox automatically guarantees end-to-end exactly-once delivery" merely because a database transaction is used.

---

## 21. When is `AFTER_COMMIT` enough, and when is an outbox needed?

| Need | Typically appropriate approach | Limitations |
| --- | --- | --- |
| Technical log when entity UPDATEs | `@PostUpdate` | Can run before rollback |
| Normalize fields before persist | `@PrePersist` | Unsuitable for external side effects |
| Best-effort in-process UI hint after commit | `@TransactionalEventListener(AFTER_COMMIT)` | Crash window |
| Signal after JTA commit | `Synchronization.afterCompletion(COMMITTED)` | Crash window; not inherently durable |
| Retryable email via periodic job | Outbox + worker | Can duplicate; requires idempotency |
| Publishing critical business messages | Transactional outbox + broker/CDC | Requires operating worker/CDC |
| Audit row must be atomic with DB change | Write in same transaction | Does not represent external side effects |
| Read DB and write DB after commit | New transaction, e.g., `REQUIRES_NEW` | Not atomic with prior transaction |
| Charging funds externally | Idempotent command + saga/outbox/compensation | Cannot roll back like local SQL |
| Emitting events after bulk UPDATE | Event in application service/outbox | Bulk skips per-entity lifecycle callbacks |

**No single annotation guarantees both after successful commit and durable exactly-once delivery across systems.**

## 22. JPA callbacks are not invoked for all database changes

An important limitation: **bulk JPQL/native updates** do not go through per-managed-instance dirty checking like ordinary `persist`/`remove`/managed updates.

Example:

~~~java
int changed = em.createQuery(
    """
    UPDATE SalesOrder o
    SET o.status = :confirmed
    WHERE o.status = :draft
    """
)
.setParameter("confirmed", OrderStatus.CONFIRMED)
.setParameter("draft", OrderStatus.DRAFT)
.executeUpdate();
~~~

Do not expect `@PostUpdate` to run once for **every row** affected by the bulk UPDATE.

Likewise, SQL executed by migrations, JDBC jobs, or services outside JPA does not automatically raise lifecycle callbacks in the application JVM.

### 22.1. Callbacks are not a reliable source of business events

If a business flow has multiple write paths:

- Managed entity updates.
- Bulk JPQL updates.
- Native SQL.
- Stored procedures.
- External integrations.

then emitting events solely from `@PostUpdate` can cause **missing events** on paths that bypass callbacks.

Emit domain events/outbox records from the **command/use case**, or design CDC/change capture at the data layer as needed.

### 22.2. `@PostLoad` does not correspond 1:1 to every SELECT either

When an entity is already managed in the first-level cache, repeated `em.find` calls may return the same object without triggering a new load lifecycle. Thus do not use `@PostLoad` to count SQL SELECTs or how many times a user viewed data.

---

## 23. Multiple flushes in one transaction do not equal multiple commits

Example:

~~~java
em.getTransaction().begin();

SalesOrder order =
    em.find(SalesOrder.class, orderId);

order.confirm();

em.flush(); // UPDATE and possibly PostUpdate

// Additional changes on another entity.
otherEntity.changeState();

em.flush(); // Extra SQL; other lifecycle callbacks may run

em.getTransaction().commit(); // Only one commit
~~~

Many persistence callbacks can run inside a single transaction, yet the transaction has **one outcome**: commit or rollback.

If every `@PostUpdate` sent a notification, the system could send extra or mismatched notifications.

### 23.1. One business event can involve multiple entity updates

For example, "Confirm order" may modify:

- `SalesOrder.status`.
- `OrderLine` reservations.
- `InventoryItem` quantities.
- `OrderAudit` entries.

Many entity callbacks may fire, yet only one meaningful `OrderConfirmedEvent` should exist once the entire transaction succeeds.

### 23.2. One entity can be updated multiple times

If subsequent logic modifies the entity again after a flush, the provider may emit another UPDATE on the next flush. Therefore, never treat `@PostUpdate` as "exactly once per transaction" or "exactly once per business command".

---

## 24. Spring `@Transactional` and self-invocation

Suppose a service:

~~~java
@Service
class OrderService {

    @Transactional
    public void confirm(Long id) {
        doConfirm(id);
    }

    @Transactional(
        propagation = Propagation.REQUIRES_NEW
    )
    public void doConfirm(Long id) {
        // ...
    }
}
~~~

In Spring proxy-based AOP, an internal call `this.doConfirm(...)` may **bypass the transaction proxy**, so `REQUIRES_NEW` does not take effect as expected.

Consequences:

- Events may be published into an unintended transaction.
- Commit/rollback boundaries are misunderstood.
- `AFTER_COMMIT` listeners may bind to a different transaction or no transaction.
- Tests pass spuriously due to identical context/proxy setup.

Call through a separate bean/proxy or use `TransactionTemplate` when coordinating multiple transactions is genuinely required.

## 25. Async event processing must preserve commit semantics

If a listener uses `@Async`, code runs on a separate thread pool. Check the following:

- The event is bound to the transaction in the correct thread/transaction context at **publish** time.
- The `AFTER_COMMIT` handler may be dispatched asynchronously depending on configuration.
- The worker thread does not by default share the publisher's transaction or persistence context.
- Do not traverse lazy entity graphs passed through the event.
- Exceptions in async listeners must be captured and handled with retries.
- Process crashes can still lose events held only in memory.

Example payload to pass:

~~~java
public record OrderConfirmedEvent(
    Long orderId,
    String orderCode
) {
}
~~~

Do not pass:

~~~java
public record OrderConfirmedEvent(
    SalesOrder managedOrder
) {
}
~~~

and expect the async listener to lazy-load associations from a closed transaction.

**Async improves scheduling and latency; it does not replace durability.**

---

## 26. Testing the difference with integration tests

Tests should distinguish at least three facts:

1. `@PostUpdate` callback may already have executed before rollback.
2. `AFTER_COMMIT` listener **does not execute on rollback**.
3. `AFTER_COMMIT` listener **executes after successful commit** in the proper configuration.

Pure Java mock tests can prove a method was called, **yet cannot prove the transaction manager committed or rolled back properly**.

### 26.1. Preparing fixtures

Example using JUnit 5, Spring Boot Test, and a real transaction manager against a test database.

Fixtures can be created in a separate transaction:

~~~java
@Transactional
public Long createDraftOrder(String code) {
    SalesOrder order = new SalesOrder(code);
    orders.save(order);
    return order.getId();
}
~~~

This method must be invoked **through a Spring bean/proxy** for `@Transactional` to take effect, not via self-invocation. With IDENTITY, the ID is normally assigned via INSERT; to be explicit in tests, use `saveAndFlush` per repository API.

Generate unique order codes in tests to avoid colliding on unique constraints.

### 26.2. Test-double notification gateway

A test-only implementation:

~~~java
package com.example.order.test;

import com.example.order.event.NotificationGateway;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

public class RecordingNotificationGateway
        implements NotificationGateway {

    private final List<Long> sentOrderIds =
        new CopyOnWriteArrayList<>();

    @Override
    public void sendOrderConfirmed(
            Long orderId,
            String orderCode) {
        sentOrderIds.add(orderId);
    }

    public List<Long> sentOrderIds() {
        return List.copyOf(sentOrderIds);
    }

    public void reset() {
        sentOrderIds.clear();
    }
}
~~~

You can register this test bean with `@TestConfiguration` and `@Primary`, or mock a bean depending on your Spring Boot version. Never let a test double become the default production notification gateway.

### 26.3. Success test: `AFTER_COMMIT` is invoked

~~~java
@Test
void confirmedOrderTriggersNotificationAfterCommit() {
    Long id = fixtures.createDraftOrder(
        "ORDER-" + java.util.UUID.randomUUID()
    );

    notifications.reset();

    service.confirm(id);

    // With default synchronous listener and completed service
    // transaction, the notification must be recorded.
    assertEquals(
        List.of(id),
        notifications.sentOrderIds()
    );

    OrderStatus persisted =
        queryService.readStatusInNewTransaction(id);

    assertEquals(
        OrderStatus.CONFIRMED,
        persisted
    );
}
~~~

Fields `fixtures`, `notifications`, `service`, and `queryService` represent Spring beans injected into the integration test. `readStatusInNewTransaction` must genuinely open a new transaction/context or read from a fresh scope, avoiding the test's first-level cache.

**This illustrates a synchronous listener configuration.** If the project uses `@Async`, assertions need a timeout-bounded await mechanism instead of assuming the handler finishes before the service returns.

### 26.4. Rollback test: `AFTER_COMMIT` is not invoked

Using `TransactionTemplate`:

~~~java
@Test
void rollbackDoesNotTriggerAfterCommitNotification() {
    Long id = fixtures.createDraftOrder(
        "ORDER-" + java.util.UUID.randomUUID()
    );

    notifications.reset();

    transactionTemplate.executeWithoutResult(status -> {
        service.confirm(id);

        // Service @Transactional REQUIRED participates in the
        // transaction managed by TransactionTemplate.
        status.setRollbackOnly();
    });

    assertTrue(
        notifications.sentOrderIds().isEmpty()
    );

    assertEquals(
        OrderStatus.DRAFT,
        queryService.readStatusInNewTransaction(id)
    );
}
~~~

Required conditions:

- `service.confirm` uses default `REQUIRED` propagation and genuinely joins the outer transaction.
- The event is published within that transaction.
- The test does not have a `REQUIRES_NEW` committing confirmation separately.
- `@TransactionalEventListener(AFTER_COMMIT)` does not have `fallbackExecution` outside transactions enabled.
- Final state is read using a fresh context.

**If the test method itself carries `@Transactional`, manage it carefully**; otherwise another outer transaction can alter commit/rollback timing unexpectedly.

---

## 27. Testing that `@PostUpdate` can execute before rollback

To observe callbacks, you can build a **test-only lifecycle probe** counting `@PostUpdate` in memory. This is purely a test tool, not business event delivery.

Illustrative listener in tests:

~~~java
public final class LifecycleProbe {

    public static final java.util.concurrent.atomic.AtomicInteger
        POST_UPDATES = new java.util.concurrent.atomic.AtomicInteger();

    private LifecycleProbe() {
    }

    @PostUpdate
    public static void afterUpdate(SalesOrder order) {
        POST_UPDATES.incrementAndGet();
    }
}
~~~

**Technical note:** the snippet above shows the probe idea; when registering a real JPA entity listener with a provider, use a listener class with a **valid instance method**, suitable constructor, and `@EntityListeners`/metadata registration. Do not copy static callback test helpers into production code without verifying lifecycle listener signatures.

A more standard version:

~~~java
public class ProbeEntityListener {

    public static final java.util.concurrent.atomic.AtomicInteger
        POST_UPDATES = new java.util.concurrent.atomic.AtomicInteger();

    @PostUpdate
    public void onUpdate(SalesOrder order) {
        POST_UPDATES.incrementAndGet();
    }
}
~~~

Register the probe on a dedicated test entity or test mapping rather than modifying production entities solely for an assertion. Tests must run sequentially/isolated because a static counter can suffer interference from other tests.

### 27.1. Scenario with flush followed by rollback

~~~java
@Test
void postUpdateCanRunEvenWhenTransactionRollsBack() {
    Long id = fixtures.createDraftOrder(
        "ORDER-" + java.util.UUID.randomUUID()
    );

    ProbeEntityListener.POST_UPDATES.set(0);
    notifications.reset();

    transactionTemplate.executeWithoutResult(status -> {
        SalesOrder order =
            entityManager.find(SalesOrder.class, id);

        order.confirm();

        entityManager.flush();

        assertTrue(
            ProbeEntityListener.POST_UPDATES.get() >= 1,
            "Expected lifecycle callback after flush"
        );

        // Conclude with rollback.
        status.setRollbackOnly();
    });

    assertEquals(
        OrderStatus.DRAFT,
        queryService.readStatusInNewTransaction(id)
    );

    assertTrue(
        notifications.sentOrderIds().isEmpty()
    );
}
~~~

**Meaning:** the JPA callback was observed, yet the transaction rolled back so the database stays DRAFT and the `AFTER_COMMIT` notification does not run.

**Conditions:** the probe must actually be registered in the integration test's entity mapping; listener setup, flush behavior, and test context must match the provider. This checks a specific Hibernate/JPA configuration, not a guarantee that every provider fires callbacks on the exact illustrated lines.

### 27.2. Avoid assertions relying on commit inside an auto-rollback test transaction

In Spring tests, `@Transactional` on a test method usually rolls back when the test finishes. With that setup, expecting an `AFTER_COMMIT` listener to run inside the test body will fail or mislead.

Options:

- Omit `@Transactional` on test methods verifying successful commit.
- Use `TransactionTemplate` to commit explicitly.
- Use `TestTransaction.flagForCommit()` and `TestTransaction.end()` in a suitable Spring Test environment.
- Separate fixture transactions from act transactions explicitly.

Do not simply slap `@Commit` on without understanding the real test transaction boundaries.

---

## 28. Testing JTA `afterCompletion`

In JTA, measurements should verify:

- `registerInterposedSynchronization` is called during an active transaction.
- When the transaction commits, `afterCompletion(STATUS_COMMITTED)` is received.
- On rollback, status is not COMMITTED.
- "Success-only" business handlers do not run on the rollback branch.
- Managed entities are not read inside callbacks after the transaction ends.

A test can use a test-only observer recording statuses:

~~~java
List<Integer> statuses =
    new java.util.concurrent.CopyOnWriteArrayList<>();

txRegistry.registerInterposedSynchronization(
    new Synchronization() {
        @Override
        public void beforeCompletion() {
        }

        @Override
        public void afterCompletion(int status) {
            statuses.add(status);
        }
    }
);
~~~

This is solely a callback observation illustration; it must execute inside a real JTA transaction created by the container/test framework. When tests run multiple transactions, use a correlation ID or per-transaction observer rather than a single global list.

**Do not equate a COMMITTED callback with "email delivered successfully".** It only confirms the transaction's outcome.

---

## 29. Easily confused failure scenarios

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `@PostUpdate` ran yet DB did not change | Transaction rolled back after flush | Do not use callbacks as committed events |
| Email sent despite order rollback | Email sent in callback or immediate listener | Move to `AFTER_COMMIT`/outbox |
| `AFTER_COMMIT` listener did not run | Event published outside transaction; fallback defaults false | Check transaction boundaries |
| `@Transactional` present yet no new transaction | Spring self-invocation/proxy bypass | Use another bean/`TransactionTemplate` |
| `AFTER_COMMIT` ran yet audit DB write didn't save | No new committing transaction | Use `REQUIRES_NEW` or write in main transaction |
| DB committed yet notification failed | External side effect after commit | Outbox, retries, idempotency |
| Process crash lost event | In-memory after-commit callback is not durable | Transactional outbox |
| Email sent twice | Retry/at-least-once delivery | Event ID + idempotent consumer |
| `@PostUpdate` did not run on bulk JPQL UPDATE | Bulk bypasses entity lifecycle | Emit event from command/outbox |
| `@PostUpdate` did not run on no-op setter | No dirty UPDATE | Do not use callback as business command counter |
| `@PostLoad` ran during read-only query | Load lifecycle | Unrelated to write commits |
| Listener failed reading LAZY entity | Context ended / async thread | Event carries only IDs/scalars; open fresh transaction to read |
| Query inside entity listener failed | Callback re-entrancy/portability constraint | Move persistence orchestration to service |
| Listener made slow external call | Synchronous callback | Queue/worker and latency budgets |
| `AFTER_COMMIT` test never triggers listener | Test auto-rolls back `@Transactional` | Commit explicitly across test boundaries |
| Callback and event tests repeat unexpectedly | Multiple flushes or duplicate listener registrations | Check transactions and registrations |
| JTA callback received `STATUS_UNKNOWN` | Transaction outcome unconfirmed | Do not assume success; reconcile |
| Test passes with mock publisher | Real transaction commit not tested | Run real integration test |
| Audit has record despite business rollback | Audit written in outer transaction or early side effect | Distinguish attempted vs. committed audit |
| Cache/state stays stale after event | Old EntityManager holds L1 | Read in fresh context / refresh per contract |

## 30. Misconceptions to avoid

### "PostUpdate means the update has committed"

False. `@PostUpdate` is an entity lifecycle callback that can happen during flush before commit.

### "Successful flush means the transaction succeeded"

False. SQL executed within a transaction can still roll back before becoming durable.

### "PostPersist having an ID means data exists durably"

False. A database-generated ID can be assigned before commit; rollback still discards the INSERT.

### "Spring's `@EventListener` automatically waits for commit"

False. Plain listeners typically process immediately when the publisher emits the event, usually before commit.

### "`@TransactionalEventListener` always runs even without a transaction"

False. With default `fallbackExecution=false`, without an active suitable transaction the event is not handled by the transactional listener.

### "`AFTER_COMMIT` can roll back business changes if email fails"

False. Commit is already done; listener failures cannot undo the database commit.

### "`AFTER_COMMIT` automatically opens a new database transaction"

False. If a new DB write must commit, design a fresh transaction such as `REQUIRES_NEW`.

### "`@Async` solves lost events"

False. Async moves work onto another thread, yet in-memory events can still vanish on process crash.

### "Outbox means automatic exactly-once"

False. Workers can redeliver an event if they crash after sending but before marking delivered. Consumers need idempotency.

### "Entity callbacks are enough to emit every database event"

False. Bulk/native SQL, stored procedures, and external app writes do not automatically fire per-entity JPA callbacks.

### "One PostUpdate corresponds to one business operation"

False. One update may cover multiple business operations, or one business operation may trigger multiple updates.

### "PostLoad signals a SELECT succeeded and committed"

False. PostLoad pertains to loading/refreshing an entity, not transaction completion.

---

## 31. Scenario exercises with solutions

### Exercise 1. Email inside `@PostUpdate`

After `em.flush()`, a listener sends email; the final step throws an exception and the transaction rolls back.

**Answer:** The email was sent while the DB rolled back. Do not use `@PostUpdate` for success notifications; use an after-commit event or outbox.

### Exercise 2. `@PostPersist` after IDENTITY insert

Provider inserts to get an ID, PostPersist runs, then the transaction rolls back.

**Answer:** Having an ID and having the callback run do not prove the row committed. Do not report "order created successfully" from PostPersist.

### Exercise 3. `@PostRemove` followed by rollback

**Answer:** The row may still exist after rollback. Never delete external files based solely on PostRemove.

### Exercise 4. `@PostLoad` on `find`

**Answer:** Relates to entity loading, not commit. L1 may keep subsequent `find` calls from triggering a new load.

### Exercise 5. Ordinary `@EventListener`

Service publishes an event mid-transaction; the listener sends notification immediately, then commit fails.

**Answer:** Plain EventListeners do not wait for transaction outcomes. Use `@TransactionalEventListener(AFTER_COMMIT)` when commit success is required.

### Exercise 6. Publishing an event outside a transaction

A `@TransactionalEventListener(AFTER_COMMIT)` listener does not run.

**Answer:** Default behavior has no fallback outside transactions. Fix the transaction boundary or explicitly define fallback semantics.

### Exercise 7. `AFTER_COMMIT` writing another audit row

Listener saves via a repository without a new transaction, and the audit is not committed.

**Answer:** Call a separate service with `REQUIRES_NEW` if the audit truly must be written post-commit, or write the audit inside the same transaction if atomicity is required.

### Exercise 8. Post-commit email provider timeout

**Answer:** The DB already committed; cannot roll back. Use retries/idempotency and an outbox if durable notification delivery is needed.

### Exercise 9. JVM crash between commit and notification

**Answer:** In-memory `AFTER_COMMIT` events can be lost. Write an outbox row in the same transaction and let a worker process it after restart.

### Exercise 10. Outbox duplicate send

Worker sends successfully then dies before marking delivered.

**Answer:** It may send again. Consumers/gateways must deduplicate by event ID or make the operation idempotent.

### Exercise 11. Bulk UPDATE modifying 1,000 orders

**Answer:** Do not expect `@PostUpdate` to run 1,000 times. Domain events/outbox must be generated by the application operation or a suitable data-capture mechanism.

### Exercise 12. Two flushes inside one transaction

**Answer:** Multiple lifecycle callbacks can occur, yet there is only one transaction outcome. Do not equate callback counts with event counts.

### Exercise 13. JTA `afterCompletion` status `ROLLEDBACK`

**Answer:** Do not emit committed success notifications. Only `STATUS_COMMITTED` confirms a successful commit.

### Exercise 14. JTA `afterCompletion` status `UNKNOWN`

**Answer:** Do not assume commit succeeded. Appropriate reconciliation and operational handling are needed.

### Exercise 15. Callback calling `EntityManager.persist(Audit)`

**Answer:** Non-portable and prone to flush re-entrancy. Move audit writes into the application service within the same transaction.

### Exercise 16. Event carrying managed `SalesOrder`

Async listener accesses `order.getLines()` post-commit and hits a lazy initialization error.

**Answer:** Events should carry only IDs/scalars. If committed state must be read, open a new transaction/context.

### Exercise 17. Spring self-invocation

`@Transactional(REQUIRES_NEW)` on an internal method fails to behave as expected.

**Answer:** Call through a separate bean/proxy or `TransactionTemplate`. Do not assume annotations apply through `this.method()`.

### Exercise 18. Auto-rolling-back `@Transactional` test

Test expects `AFTER_COMMIT` listener to run, yet the test rolls back at the end.

**Answer:** Commit explicitly in the integration test or omit the outer test transaction, using clear transaction boundaries.

### Exercise 19. Business audit must be atomic with order

**Answer:** Write the audit row in the same transaction; do not wait for `AFTER_COMMIT` if they must "succeed or fail together".

### Exercise 20. Technical log "PostUpdate invoked"

**Answer:** This log can be valid even if the transaction rolls back, provided it is named accurately and not presented as a committed business audit.

### Exercise 21. Should events bind to entity updates or commands?

**Answer:** A meaningful business event like `OrderConfirmedEvent` should be emitted by the command/service handling confirmation, not inferred from every `PostUpdate`.

### Exercise 22. Should you make synchronous HTTP calls in `AFTER_COMMIT`?

**Answer:** Possible if best-effort and latency/failure tolerance is acceptable, though delivery is not guaranteed. Critical events need an outbox/worker/retries.

### Exercise 23. What is `AFTER_ROLLBACK` used for?

**Answer:** Recording metrics or suitable cleanup; never treat it as a successful business event.

### Exercise 24. Two transactions concurrently updating a versioned order

One transaction commits; the other hits `OptimisticLockException` at flush.

**Answer:** The failed transaction must not trigger an `AFTER_COMMIT` event; entity lifecycle callbacks still do not replace transaction outcomes.

---

## 32. Checklist for designing lifecycle and commit events

Before adding a callback or event listener, ask:

1. Must the action happen after an **entity lifecycle** milestone or after **successful commit**?
2. Could flush execute before commit?
3. If the transaction rolls back, is the side effect allowed to remain?
4. Are `@PostPersist`, `@PostUpdate`, or `@PostRemove` being used merely to emit business events?
5. Is it clear that `@PostLoad` does not correspond to commit?
6. Do bulk/native SQL paths bypass entity callbacks?
7. Does the service have a genuine transaction boundary?
8. In Spring, is the event published within the right transaction?
9. Is the listener `@EventListener` or `@TransactionalEventListener`?
10. Which `TransactionPhase` matches the requirement?
11. Does `fallbackExecution` allow the event to run outside a transaction?
12. With JTA, is `STATUS_COMMITTED` explicitly checked?
13. Does the listener attempt to read entities/proxies after the context closes?
14. Does the event carry IDs/scalars instead of a managed entity graph?
15. Does the handler need to write to the database in a new transaction?
16. Is `REQUIRES_NEW` genuinely invoked through a Spring proxy?
17. If a post-commit handler fails, how does the business recover?
18. Is there a crash window where events can be lost?
19. Does the event require durability?
20. If using an outbox, are the business update and outbox INSERT in the same transaction?
21. Does the worker retry and claim rows safely?
22. Does the consumer implement idempotency/event IDs?
23. Are technical logs, attempted audits, and committed audits separated?
24. Do integration tests verify both commit and rollback?
25. Are tests inadvertently hiding `AFTER_COMMIT` via `@Transactional` auto-rollback?
26. Is flush-then-rollback tested to demonstrate the difference?
27. Are optimistic conflicts/commit failures tested?
28. Are callbacks observed without confusing them with business notifications?
29. Do event handlers have appropriate timeouts and monitoring?
30. Can outcomes be reconciled after a system outage?

## 33. Decision diagram

~~~text
                 An action needs to be performed
                              |
                              v
             Only mutates entity-local state?
                    /                 \
                  Yes                  No
                  |                    |
                  v                    v
        JPA lifecycle callback     Depends on commit?
        appropriate Pre/Post         /          \
                                   No           Yes
                                    |            |
                                    v            v
                             Application     Needs durable
                             service/event   delivery/retries?
                                             /           \
                                           No            Yes
                                            |             |
                                            v             v
                                AFTER_COMMIT / JTA       Transactional
                                afterCompletion           Outbox
                                            |             |
                                            v             v
                                     Best-effort      Worker + broker/
                                     follow-up        idempotent consumer
~~~

This is a solution-selection guide, not a rigid rule for every architecture. For auditing atomic with a business update, writing the audit **in the same transaction** is generally better than either post-commit side-effect branch.

## 34. Summary

The key to this lesson is **pinpointing the exact timing milestones**.

~~~text
Entity operation
    |
    v
Managed state changes
    |
    v
Flush / SQL INSERT, UPDATE, DELETE
    |
    +--> @PostPersist / @PostUpdate / @PostRemove
    |         |
    |         +-- Commit not yet guaranteed!
    |
    v
Transaction completion
    |
    +-----------------------------+
    |                             |
    v                             v
COMMITTED                      ROLLED BACK
    |                             |
    v                             v
AFTER_COMMIT                 Do not emit successful
listener / JTA status        commit event
COMMITTED
    |
    v
If durable delivery is needed:
  Outbox inside DB transaction
  + worker / retry / idempotency
~~~

Key takeaways:

- **`@PostPersist`, `@PostUpdate`, and `@PostRemove` are post-entity-milestone callbacks**, not post-successful-commit callbacks.
- **`flush()` is not `commit()`**; callbacks can run and then all SQL rolls back.
- `@PostLoad` relates to loading/refreshing, carrying no commit meaning.
- **Spring `@EventListener`** normally executes immediately at publish; **`@TransactionalEventListener(AFTER_COMMIT)`** binds to the commit outcome.
- **JTA `Synchronization.afterCompletion`** exposes the transaction outcome; only `STATUS_COMMITTED` represents committed success.
- Post-commit external side-effect errors **cannot roll back the already-completed transaction**.
- If a post-commit handler needs a new DB write, design a fresh transaction such as `REQUIRES_NEW`; it is no longer atomic with the prior transaction.
- **Transactional outbox** records event intent alongside the business update and lets a worker process it across restarts, though it typically requires **at-least-once + idempotency**.
- Emit **domain events from application services** that know business intent, rather than inferring every business event from entity update callbacks.
- Tests must cover both **flush then rollback** and **successful commit**, using real transaction boundaries instead of only mocking listeners.

**A callback signals that JPA passed an operation milestone; only the transaction outcome tells you the transaction committed successfully. When events must survive process crashes and retries, turn event intent into durable data inside the same transaction.**
