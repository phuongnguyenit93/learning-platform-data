# Distinguishing Internal ORM Events from Business Events Published After Commit

In Hibernate, the word **event** can refer to very different things: a row just `INSERT`ed during `flush`, an entity loaded into the persistence context, an order transitioning to **Paid**, or a message to send to a shipping system. If all of these are lumped together as "events" and messages are sent straight inside a JPA callback, an application can send notifications for **a transaction that subsequently rolls back**, lose events on process crashes, or produce duplicate messages on retries.

Three layers must be distinguished:

1. **Internal ORM events (persistence/lifecycle events):** Reflect Hibernate's technical activity with entities and SQL, such as `@PrePersist`, `@PostUpdate`, `PreInsertEvent`, `PostInsertEvent`. They bind to the *persistence lifecycle*, **not meaning the transaction committed**.
2. **Business events (domain events):** Reflect a fact in business language, such as `OrderPaid`, `SubscriptionCancelled`, `InventoryReserved`. Events are created when business rules execute; they do not depend on whether Hibernate runs a specific `INSERT` or `UPDATE`.
3. **Post-commit event publishing (post-commit notification/integration events):** Allow external systems to observe changes only once the data-writing transaction commits successfully. You can use `@TransactionalEventListener(phase = AFTER_COMMIT)` for *best-effort in-process* notifications or a **transactional outbox** when reliable delivery via broker/webhook is required.

Brief example:

~~~java
@Transactional
public void payOrder(UUID orderId) {
    Order order = orders.findById(orderId).orElseThrow();

    order.markPaid();  // Business logic: order transitions to PAID.

    publisher.publishEvent(new OrderPaid(
        order.getId(),
        order.getCustomerId(),
        Instant.now()
    ));
}
~~~

The `publishEvent()` call on **Spring `ApplicationEventPublisher`** can occur while the transaction is still open. If the listener is `@EventListener`, it may run *immediately*. If the listener uses `@TransactionalEventListener(phase = AFTER_COMMIT)`, Spring schedules processing after the transaction commits. Yet **even `AFTER_COMMIT` is not a durable messaging system**, because the process can die after commit before the listener completes.

> **Scope:** Examples use Java 17+, Jakarta Persistence, Hibernate ORM 6.x, Spring Framework 6.x, and Spring Data JPA. APIs in `org.hibernate.event.spi.*` are Hibernate-specific; `jakarta.persistence.*` callbacks belong to JPA. Code snippets illustrate self-contained business logic; package names/imports and broker configurations can be adapted per application. Retry behavior, transaction synchronization, event multicasters, and provider versions must be verified on your actual stack.

## 1. Objectives of This Lesson

After this lesson, you will be able to:

- Explain why `@PostPersist`/`@PostUpdate` **are not equivalent** to "the database committed."
- Distinguish Hibernate event listeners, JPA lifecycle callbacks, Spring application events, and domain/integration events.
- Choose the right place to create domain events and the right timing for external side effects.
- Understand Spring `@EventListener`, `@TransactionalEventListener`, and the `BEFORE_COMMIT`, `AFTER_COMMIT`, `AFTER_ROLLBACK`, and `AFTER_COMPLETION` phases.
- Explain limits of post-commit listeners, including event loss on crash and errors occurring after data has committed.
- Design a transactional outbox to write business data and events within the same transaction.
- Handle retries, duplicate deliveries, ordering, idempotency, metrics, and integration tests.

## 2. Placing Events on the Right Timeline

Suppose an order payment transaction:

~~~text
BEGIN TRANSACTION
    |
    | Load Order
    | Validate payment conditions
    | Set Order.status = PAID
    | Create domain event OrderPaid
    |
    | Hibernate flush
    |   -> SQL UPDATE orders ...
    |   -> ORM PreUpdate/PostUpdate events
    |
COMMIT
    |
    | Database commit succeeds
    |
    | Post-commit listener / outbox dispatcher
    |   -> Email, Kafka, webhook, search indexing ...
~~~

**The decisive milestone is COMMIT**, not when a Java field changes, not at `save()`, not when SQL `UPDATE` is sent, and not when `flush()` completes.

A transaction can roll back at any point before commit succeeds: constraint violations, optimistic lock conflicts, deadlocks, service exceptions, timeouts, or failed business rules.

## 3. One Business Operation, Multiple Persistence Changes

One `OrderPaid` action can cause:

- `UPDATE orders SET status='PAID'`.
- `INSERT payments`.
- `INSERT accounting_entries`.
- `UPDATE coupons`.
- `INSERT outbox_messages`.

These are **multiple data changes** yet may represent **one business event**: "Order X has been confirmed paid."

Conversely, a JPA `@PostUpdate` can run when:

- Staff edits an order note.
- A job updates `updated_at`.
- A data sync modifies a technical field.
- Business logic actually transitions to `PAID`.

Therefore, **never infer a domain event merely from an ORM UPDATE** without knowing which transition and business invariants occurred.

## 4. Comparing the Three Event Types

| Feature | ORM Lifecycle Event | Domain Event | Post-Commit Integration Event |
|---|---|---|---|
| Examples | `PostUpdateEvent`, `@PostPersist` | `OrderPaid`, `StockReserved` | `OrderPaidV1` sent to broker |
| Language | Entity/SQL/mapping | Business language | Contract between systems |
| When created | Per ORM lifecycle/flush | When aggregate performs transition | After or alongside outbox row creation in transaction |
| Means commit succeeded? | **No** | Not guaranteed, if created in an open transaction | Should only be published externally after data commits |
| Can fire due to technical edits? | Yes | Should not | Follows selected domain event |
| Scope | Persistence provider | Domain/application | Across services/processes |
| Default durability | None | Depends on storage | Depends on transport/outbox |
| Default retry/idempotency | Not guaranteed | Not guaranteed | Must be explicitly designed |
| Coupling | Mapping and Hibernate SPI | Aggregate/business language | Event schema and consumer contract |

**A domain event is what happened in the business**; **an integration event is how a committed fact is communicated externally**. Many systems use similar names for both, yet transaction boundaries and delivery responsibilities remain distinct.

## 5. What Are JPA Lifecycle Callbacks?

JPA supports callbacks such as:

- `@PrePersist`, `@PostPersist`.
- `@PreUpdate`, `@PostUpdate`.
- `@PreRemove`, `@PostRemove`.
- `@PostLoad`.

Example:

~~~java
@Entity
@Table(name = "orders")
@EntityListeners(OrderAuditListener.class)
public class Order {

    @Id
    private UUID id;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    // Attributes, constructors, accessors...
}
~~~

Listener:

~~~java
public class OrderAuditListener {

    @PreUpdate
    public void beforeUpdate(Order order) {
        // Lightweight work, synchronized with persistence lifecycle.
        // Do not send HTTP/Kafka here.
    }

    @PostUpdate
    public void afterUpdate(Order order) {
        // SQL UPDATE may just have executed,
        // yet transaction is not guaranteed COMMITTED.
    }
}
~~~

`@EntityListeners` is a standard JPA mechanism, whereas specific Hibernate SPI hooks are vendor-specific.

### What Should Callbacks Do?

They usually fit **lightweight, local, repeatable** technical tasks better, such as populating metadata on the entity when mapping allows.

Never use JPA callbacks as points for calling external services or executing arbitrary queries/`EntityManager` operations: lifecycle callbacks carry restrictions on persistence operations and depend on provider and flush timing.

## 6. How Does `@PrePersist` Differ from `@PostPersist`?

~~~java
@PrePersist
void beforeInsert() {
    createdAt = Instant.now();
}
~~~

`@PrePersist` triggers in the appropriate persist/insert lifecycle; typically used to prepare metadata before data is written.

~~~java
@PostPersist
void afterInsert() {
    // Passed insert stage per lifecycle callback.
}
~~~

`@PostPersist` can run **after INSERT execution** yet **before transaction commit**. INSERT timing depends on identifier generation and flush scheduling:

- `IDENTITY` can cause INSERT to happen early to obtain the generated ID.
- `SEQUENCE` can allocate IDs beforehand and defer INSERT to flush.
- Callback timing per JPA provider does not necessarily match the moment code calls `save()`.

Never use `@PostPersist` as a milestone meaning "data is definitely durable and readable by everyone else."

## 7. `@PreUpdate` and `@PostUpdate` Are Not Post-Commit

~~~java
@PostUpdate
void afterUpdate() {
    notificationGateway.send(...); // Contraindicated for external side effects.
}
~~~

Suppose:

~~~text
Transaction A:
  UPDATE orders.status = PAID
  @PostUpdate sends email "Paid"
  Then INSERT accounting_entry fails
  ROLLBACK

Outcome:
  Email was sent
  Order is not committed as PAID
~~~

This is a **pre-commit external side effect**: the database transaction can roll back, yet emails/webhooks/Kafka messages normally do not roll back with it.

`@PostUpdate` suits persistence-related interception, not as a default point for reliably publishing business events.

## 8. What Does `@PostLoad` Mean?

`@PostLoad` happens when the provider finishes loading an entity per lifecycle; it does not mean a business event "Order viewed" occurred.

An entity may be loaded due to:

- A REST endpoint reading.
- A batch job inspecting data.
- Lazy association initialization.
- Cache miss.
- Dirty-check preconditions.
- Another service inside the transaction.

If `@PostLoad` triggers notifications or sends to Kafka, message volume can explode unexpectedly without reflecting domain actions.

**Reading data is a persistence event; it does not automatically equal a successful business command.**

## 9. Hibernate Event SPI Is Finer-Grained Than JPA Callbacks

Hibernate also has an internal listener system, e.g.:

- `PreInsertEventListener` and `PostInsertEventListener`.
- `PreUpdateEventListener` and `PostUpdateEventListener`.
- `PreDeleteEventListener` and `PostDeleteEventListener`.
- `PostLoadEventListener`.
- Event listeners for flush, dirty check, collections, and other operations.

Technical listener example:

~~~java
import org.hibernate.event.spi.PreInsertEvent;
import org.hibernate.event.spi.PreInsertEventListener;

public final class ProductPreInsertListener
        implements PreInsertEventListener {

    @Override
    public boolean onPreInsert(PreInsertEvent event) {
        // Can inspect metadata/entity state.
        // Returning true in this API can veto INSERT.
        return false;
    }
}
~~~

SPI listeners are registered through Hibernate's event listener registry/`Integrator` depending on bootstrap. It helps with deep extensions, though coupling to Hibernate versions/mappings is higher than with JPA callbacks.

**Even though named `PostInsertEvent`, the event itself does not prove commit.**

## 10. Do Not Confuse Hibernate Post-Commit Listeners with a Durable Event Bus

Hibernate has SPI listeners supporting post-commit handling, such as interfaces in the `PostCommit...EventListener` group on supported versions. This mechanism can invoke callbacks when a transaction completes instead of at SQL execution time.

Even so:

- It is **Hibernate-specific**, not a portable domain event contract.
- Depends on session/transaction/event integration.
- Does not store a durable message by itself.
- A process crash after commit can still prevent the callback from running.
- External brokers can be unavailable.
- Provides no built-in idempotency, ordering, retry, or observability.

Therefore, **Hibernate post-commit event hooks do not replace a transactional outbox** when business data and integration events must stay reliably synchronized.

## 11. Bulk HQL/SQL Can Bypass Entity Callbacks

An important point when relying on lifecycle callbacks for business logic:

~~~java
entityManager.createQuery(
    """
    update Order o
    set o.status = :newStatus
    where o.id in :ids
    """
)
.setParameter("newStatus", OrderStatus.PAID)
.setParameter("ids", ids)
.executeUpdate();
~~~

This is **bulk DML**, not iterating `order.markPaid()` over each managed entity. Bulk HQL/JPQL/SQL does not emit JPA entity lifecycle callbacks per entity like normal ORM entity updates.

Other write paths can also skip expected callbacks:

- Native SQL/direct JDBC.
- Database triggers.
- Certain `StatelessSession` operations per Hibernate lifecycle semantics.
- External ETL processes.

Thus **never rely on ORM callbacks as the sole source for a critical business event**. Domain events must be created on the application/domain command path or derived from a change source with a clear transaction contract.

## 12. Domain Events Speak Business Language

A domain event should state **what just happened**, not **what Hibernate did**.

Meaningful names:

- `OrderPaid`.
- `InvoiceIssued`.
- `InventoryReserved`.
- `CustomerEmailChanged`.
- `ShipmentHandedToCarrier`.

Overly technical names:

- `OrderRowUpdated`.
- `HibernatePostFlush`.
- `EntityDirty`.
- `TableRecordInserted`.

Example:

~~~java
public record OrderPaid(
    UUID orderId,
    UUID customerId,
    long orderVersion,
    Instant occurredAt
) {}
~~~

These fields do more than log; they tell consumers which aggregate changed, when in domain time it occurred, and which version the event corresponds to.

**Do not use managed JPA entities as event payloads** unless genuinely necessary: they can carry `LAZY` proxies, huge object graphs, circular references, and sensitive data outside the event contract.

## 13. Aggregates Create Domain Events on Valid Transitions

Example aggregate:

~~~java
@Entity
@Table(name = "orders")
public class Order {

    @Id
    private UUID id;

    private UUID customerId;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    @Version
    private long version;

    protected Order() {}

    public UUID getId() { return id; }
    public UUID getCustomerId() { return customerId; }
    public long getVersion() { return version; }

    public void markPaid() {
        if (status == OrderStatus.PAID) {
            throw new IllegalStateException("Order already paid");
        }
        if (status != OrderStatus.PENDING_PAYMENT) {
            throw new IllegalStateException(
                "Only pending orders can become paid"
            );
        }

        status = OrderStatus.PAID;
    }
}
~~~

In this model, `markPaid()` represents the business transition. The service decides to create `OrderPaid` **when the domain method completes**, rather than waiting to see if Hibernate emits an UPDATE.

If the aggregate's version uses `@Version`, the post-flush value can differ from the value read right after mutation. When building event payloads using business versions, clarify when to capture the version or use a separate business event sequence; never assume `getVersion()` before flush is already the new version.

## 14. A Domain Event Created in a Transaction Does Not Mean Committed

~~~java
@Transactional
public void markPaid(UUID id) {
    Order order = orders.findById(id).orElseThrow();
    order.markPaid();

    OrderPaid event = new OrderPaid(
        order.getId(),
        order.getCustomerId(),
        order.getVersion(),
        Instant.now()
    );

    publisher.publishEvent(event);
}
~~~

At `publishEvent(event)`, the transaction has usually **not committed yet**. `publishEvent()` publishes into **Spring's application event mechanism**, without automatically sending a message to an external broker or waiting for DB commit.

If the method throws afterward, the Spring transaction can roll back per rollback rules, yet the event was already published into application event infrastructure.

Thus **listener type** and **transaction boundaries** govern external effects.

## 15. `@EventListener` Does Not Wait for Commit by Default

~~~java
@Component
public class OrderNotificationListener {

    @EventListener
    public void handle(OrderPaid event) {
        emailClient.sendReceipt(event.orderId());
    }
}
~~~

With the default synchronous event multicaster, `@EventListener` usually runs **inline inside `publishEvent()`**. While the transaction is still open, the email can go out before commit.

Spring can configure asynchronous event multicasting, and `@Async` changes execution timing, yet **async does not mean after-commit**: it only changes threads/scheduling and increases the risk of losing transaction context.

Never use a plain `@EventListener` to trigger irreversible external actions requiring the database transaction to commit first.

## 16. `@TransactionalEventListener` Binds Processing to Transaction Phases

Spring provides:

~~~java
@Component
public class OrderPaidListener {

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void onOrderPaid(OrderPaid event) {
        emailClient.sendReceipt(event.orderId());
    }
}
~~~

This listener runs once the corresponding transaction **has committed**, provided the event was published inside a transaction managed by Spring transaction synchronization.

Benefits:

- Does not send emails when the business transaction rolls back.
- Simple for in-process side effects without requiring a broker.
- Cleanly separates business state changes from notification actions.

Yet this remains **best-effort**: the listener lives inside the application process with no durable queue by default.

## 17. Phases of `@TransactionalEventListener`

| Phase | Timing | Key Notes |
|---|---|---|
| `BEFORE_COMMIT` | Before commit | Can still roll back; do not use for irreversible side effects. |
| `AFTER_COMMIT` | After successful commit | Fits best-effort notifications; no delivery guarantee on crash. |
| `AFTER_ROLLBACK` | After rollback | Useful for cleanup/logging failed business ops; never treat as committed. |
| `AFTER_COMPLETION` | After commit or rollback completes | Must distinguish outcome if logic cares about result. |

In modern Spring, `AFTER_COMMIT`, `AFTER_ROLLBACK`, and `AFTER_COMPLETION` execute as transaction completion callbacks. While the listener runs, some transaction resources may **still be bound/accessible**, yet the transaction is already complete and no further commit occurs for new operations accidentally joining the old resource.

**Do not equate "listener ran after commit" with "every `repository.save()` inside the listener will commit."**

## 18. Example After-Commit Notification with Clear Limits

~~~java
@Service
public class CheckoutService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public CheckoutService(
            OrderRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void markPaid(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.markPaid();

        events.publishEvent(new OrderPaid(
            order.getId(),
            order.getCustomerId(),
            order.getVersion(),
            Instant.now()
        ));
    }
}
~~~

~~~java
@Component
public class ReceiptNotification {

    private final EmailClient emailClient;

    public ReceiptNotification(EmailClient emailClient) {
        this.emailClient = emailClient;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void notifyCustomer(OrderPaid event) {
        emailClient.sendReceipt(event.orderId());
    }
}
~~~

`EmailClient` is an illustrative service interface. Expected behavior:

- Transaction **commits**: listener can run and send email.
- Transaction **rolls back**: `AFTER_COMMIT` listener is not invoked.
- Process **crashes after commit**: listener may not run; email is missed.
- Email gateway **times out after commit**: order data is already committed; listener cannot roll back the order.

This is a reasonable choice if **a missed email can be recovered by another job** or the flow does not require durable delivery. If the email/message is a mandatory integration requirement, use an outbox.

## 19. Publishing Outside a Transaction: Skipped by Default

An easily overlooked nuance:

~~~java
events.publishEvent(new OrderPaid(...));
~~~

If at call time there is no transaction managed by Spring synchronization, `@TransactionalEventListener` **does not run by default** for that event.

You can configure:

~~~java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT,
    fallbackExecution = true
)
public void handle(OrderPaid event) {
    // ...
}
~~~

`fallbackExecution = true` lets the listener run when **no transaction exists**, though then there is no commit to wait for; it no longer holds the same post-commit guarantee as inside a transaction.

Enable fallback only when executing without a transaction is an accepted business case. Never use it to hide a missing `@Transactional` on a service.

## 20. Why Does `@Transactional` Fail to Take Effect as Expected?

Common causes:

- Self-invocation (`this.method()` bypasses the Spring proxy in standard AOP proxy mode).
- Method called on an object not managed by Spring.
- Method runs on another thread.
- Different transaction manager from the one used by the repository/database.
- `Propagation.SUPPORTS` when no transaction is active.
- Event published outside the service boundary.
- Exception does not trigger rollback per rollback rules, causing the transaction to commit anyway.

If an `AFTER_COMMIT` listener is not firing, do not rush to blame Spring: inspect **actual transactions**, proxies/interceptors, and phases first.

## 21. `REQUIRED` and `REQUIRES_NEW` Affect Commit Timing

With `Propagation.REQUIRED` (default), child methods normally join the existing transaction:

~~~java
@Transactional
public void checkout(UUID id) {
    paymentService.capturePayment(id);
    // Shared transaction commits after checkout() finishes.
}
~~~

If `capturePayment()` publishes an event inside this transaction, the `AFTER_COMMIT` listener binds to the **outer transaction**, not the end of the child method.

With `REQUIRES_NEW`, Spring can open a separate transaction and events published inside it bind to the new transaction's commit.

This is especially important when business flows span multiple aggregate transactions; never assume an emitted event means the main transaction already committed.

## 22. Nested/Savepoint Rollback Is an Edge Case to Test

A `PROPAGATION_NESTED` transaction using savepoints can roll back to a savepoint while the **outer transaction continues and commits**. Transaction synchronizations bound to the outer transaction have Spring-version-specific behavior.

If an event is published inside a nested scope that later rolls back to a savepoint, do not assume an `AFTER_COMMIT` listener automatically knows to cancel that event across every configuration.

When using nested/savepoints:

- Test commits/rollbacks of both inner and outer scopes.
- Do not use an after-commit listener alone as proof that a nested business operation stayed valid.
- Consider storing domain/integration events in **the same transaction** as the real change using an outbox; if the savepoint rolls back, the outbox row in that scope rolls back too.
- Distinguish `NESTED` from `REQUIRES_NEW`: one typically uses savepoints, the other uses an independent transaction.

## 23. Critical Pitfall: Writing to the DB Inside an `AFTER_COMMIT` Listener

Suppose:

~~~java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT
)
public void handle(OrderPaid event) {
    auditRepository.save(
        new AuditEntry("ORDER_PAID", event.orderId())
    );
}
~~~

Here is a trap: in the after-commit phase, the primary transaction has finished. Spring transaction resources may still be accessible; data access operations may look like they "join" the old resource yet **no further commit occurs** to persist this write.

If a new DB write is needed **after commit**, use an **independent transaction**, such as another service with `REQUIRES_NEW` propagation:

~~~java
@Service
public class AuditWriter {

    private final AuditRepository audits;

    public AuditWriter(AuditRepository audits) {
        this.audits = audits;
    }

    @Transactional(
        propagation = Propagation.REQUIRES_NEW
    )
    public void recordOrderPaid(UUID orderId) {
        audits.save(new AuditEntry("ORDER_PAID", orderId));
    }
}
~~~

~~~java
@Component
public class OrderPaidAuditListener {

    private final AuditWriter writer;

    public OrderPaidAuditListener(AuditWriter writer) {
        this.writer = writer;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void handle(OrderPaid event) {
        writer.recordOrderPaid(event.orderId());
    }
}
~~~

`AuditWriter` is a separate bean so the call goes through the Spring transaction proxy. This is still **two commits**: the order transaction first and the audit transaction second; the audit can fail, so avoid this if the audit row must be atomic with the Order update. In that case, write the audit/outbox row directly **inside the business transaction**.

## 24. Exceptions in `AFTER_COMMIT` Do Not Roll Back Committed Data

If a listener throws an exception after commit:

~~~java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT
)
public void send(OrderPaid event) {
    broker.publish(event); // May time out or throw.
}
~~~

The database transaction is already finished. There is no magic "undo commit" because a callback failed.

Depending on implementation and call path, the exception may be logged, propagated, or handled differently, yet **it cannot reverse the successful commit**. Worse, the API caller might see an error while the DB committed, prompting retries that cause duplicate payments/events.

Solutions:

- Define idempotency for commands.
- Do not make notification send results the sole condition for returning the primary transaction outcome.
- Use a durable outbox when messages must be re-sent after failures.
- Have observability, retries, and dead-letter policies.

## 25. `@Async` and `AFTER_COMMIT` Do Not Equal Durable Delivery

A listener may combine:

~~~java
@Async
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT
)
public void process(OrderPaid event) {
    externalClient.call(event);
}
~~~

This separates external calls from the request thread after transaction completion, yet:

- Scheduled async tasks still live in memory/process.
- Process crash before the worker runs loses the event.
- Thread pool can fill up and reject tasks.
- Exceptions in async methods may never reach the caller.
- No transaction context automatically propagates to the new thread.
- Task ordering can change.

**Async = execution model, not durability.** Use queues/outboxes when reliability is required.

## 26. Spring Data `@DomainEvents` Is a Different Mechanism

Spring Data lets aggregates publish domain events from repository operations, e.g.:

~~~java
public class OrderAggregate {

    private final List<Object> domainEvents = new ArrayList<>();

    public void markPaid() {
        // Execute business rules, mutate state.
        domainEvents.add(new OrderPaid(...));
    }

    @DomainEvents
    Collection<Object> events() {
        return Collections.unmodifiableList(domainEvents);
    }

    @AfterDomainEventPublication
    void clearDomainEvents() {
        domainEvents.clear();
    }
}
~~~

This is a conceptual example of `org.springframework.data.domain.DomainEvents` and `AfterDomainEventPublication`. `AbstractAggregateRoot` can be used to register/clear domain events.

Important:

- Spring Data repositories emit events when supported intercepted repository methods are called, such as `save()` or `delete()` per contracts.
- **Do not assume every Hibernate dirty check/flush calls repository `save` and automatically emits `@DomainEvents`.**
- Domain events can be published **before transaction commit**; the listener type determines processing time.
- `@AfterDomainEventPublication` clears the in-memory event list per Spring Data's mechanism; **it does not mean events reached an external broker**.
- When durable integration delivery is needed, an outbox or another reliable mechanism must still be designed.

## 27. Where Are Domain Events Created?

A clear design typically follows:

~~~text
API request
   |
Application service @Transactional
   |
Aggregate.validateAndChangeState()
   |
Domain event OrderPaid created
   |
Application service writes data + outbox
   |
Commit
   |
Dispatcher publishes integration event
~~~

Domain events are generated at **business transitions**, not tied to `@PostUpdate`. You can:

1. Have the aggregate return a domain event or buffer a list of pending events.
2. Have the application service create the event after the domain method succeeds.
3. Have a domain service create the event when multiple aggregates coordinate.

Pick the mechanism fitting your architecture; avoid duplicating event creation across both entity callbacks and services.

## 28. When Should Events Be Handled Within the Same Transaction?

Not every domain reaction belongs after commit.

For example: when payment succeeds, business rules require recording an `accounting_entry` **atomically** with the `Order` update. Then the changes belong in **the same DB transaction**:

~~~java
@Transactional
public void confirmPayment(UUID orderId) {
    Order order = orders.findById(orderId).orElseThrow();
    order.markPaid();

    accountingEntries.save(
        AccountingEntry.forPaidOrder(order)
    );

    // Both Order and accounting entry commit/roll back together.
}
~~~

This can be structured via domain services or local synchronous handlers, yet the transaction boundary must stay transparent. Never push a mandatory invariant into an `AFTER_COMMIT` listener expecting data to stay atomic.

Distinguish:

- **Internal side effects needing atomicity:** same transaction.
- **External notifications needing durable data:** after commit or outbox.
- **Mandatory audits:** usually a DB row in the same transaction, not a risky post-commit callback.

## 29. Risk of Sending Messages Before Commit

An anti-pattern:

~~~java
@Transactional
public void markPaid(UUID id) {
    Order order = orders.findById(id).orElseThrow();
    order.markPaid();

    kafkaTemplate.send(
        "order-events",
        id.toString(),
        "ORDER_PAID"
    );

    accountingEntries.save(...); // Might throw.
}
~~~

Timeline:

~~~text
T0: BEGIN
T1: Order.status = PAID
T2: Kafka receives ORDER_PAID
T3: INSERT accounting_entry fails
T4: Database ROLLBACK
T5: Consumer already processed "Paid" event
~~~

Brokers and relational DBs do not share an atomic transaction by default. You cannot use Java try/catch to roll back a message a consumer already processed.

This is the **dual-write problem**: one business operation writing to two independent durable systems.

## 30. `AFTER_COMMIT` Eliminates One Bug Yet Keeps the Crash Window

If you replace direct broker sends with:

~~~java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT
)
public void publish(OrderPaid event) {
    broker.send(event);
}
~~~

then database **rollbacks** no longer emit events through this listener. That is an important improvement.

Still, a window remains:

~~~text
DB COMMIT succeeds
       |
       | Process crashes / container killed
       | Broker unavailable
       | JVM out-of-memory
       |
AFTER_COMMIT listener has not sent yet
~~~

Business data is durable, yet no durable record remembers the event still needs sending. After restart, the app cannot know which events to retry from vanished listener memory.

**When integration events must reliably be published**, use a transactional outbox rather than an in-process after-commit listener alone.

## 31. What Is a Transactional Outbox?

A **transactional outbox** writes **business state** and **the event record to publish** inside **the same database transaction**.

~~~mermaid
flowchart TD
    A["Command: Mark Order Paid"] --> B["BEGIN TRANSACTION"]
    B --> C["UPDATE orders SET status=PAID"]
    C --> D["INSERT outbox_event OrderPaidV1"]
    D --> E{"COMMIT succeeds?"}
    E -- "No" --> F["Roll back both order and outbox"]
    E -- "Yes" --> G["Order and outbox durable together"]
    G --> H["Outbox dispatcher / CDC"]
    H --> I["Broker/Webhook"]
    I --> J["Idempotent consumer processing"]
~~~

If the transaction rolls back, **both the Order update and outbox insert roll back**. If the transaction commits, the outbox row persists even if the application crashes, allowing another worker to deliver it after restart.

An outbox solves **atomicity between the business write and the intent to emit an event** via one DB transaction; it does not by itself make broker publishing exactly-once.

## 32. Suggested Outbox Table

PostgreSQL example:

~~~sql
CREATE TABLE outbox_event (
    event_id UUID PRIMARY KEY,
    aggregate_type VARCHAR(80) NOT NULL,
    aggregate_id VARCHAR(100) NOT NULL,
    aggregate_version BIGINT,
    event_type VARCHAR(120) NOT NULL,
    schema_version INTEGER NOT NULL,
    payload JSONB NOT NULL,
    status VARCHAR(20) NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    available_at TIMESTAMPTZ NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    published_at TIMESTAMPTZ
);

CREATE INDEX ix_outbox_ready
    ON outbox_event (status, available_at, occurred_at);

CREATE INDEX ix_outbox_aggregate
    ON outbox_event (aggregate_type, aggregate_id, aggregate_version);
~~~

Role of each column:

| Column | Purpose |
|---|---|
| `event_id` | Unique identifier for deduplication. |
| `aggregate_type`, `aggregate_id` | Source lookup and partition key. |
| `aggregate_version` | Helps enforce per-aggregate update ordering. |
| `event_type`, `schema_version` | Clear contract when evolving message schemas. |
| `payload` | Minimal data snapshot needed by consumers. |
| `status` | `PENDING`, `IN_PROGRESS`, `PUBLISHED`, or policy-defined statuses. |
| `available_at`, `attempts` | Retry/backoff tracking. |
| `occurred_at`, `published_at` | Observing timestamps and delivery lag. |

This is an **illustrative schema**, not a mandatory standard. If using a DBMS without `JSONB`, pick the corresponding representation.

## 33. JPA Outbox Entity

~~~java
@Entity
@Table(name = "outbox_event")
public class OutboxEvent {

    @Id
    @Column(name = "event_id", nullable = false)
    private UUID eventId;

    @Column(name = "aggregate_type", nullable = false)
    private String aggregateType;

    @Column(name = "aggregate_id", nullable = false)
    private String aggregateId;

    @Column(name = "event_type", nullable = false)
    private String eventType;

    @Column(name = "schema_version", nullable = false)
    private int schemaVersion;

    @Column(name = "payload", nullable = false)
    private String payload;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OutboxStatus status;

    @Column(name = "occurred_at", nullable = false)
    private Instant occurredAt;

    @Column(name = "available_at", nullable = false)
    private Instant availableAt;

    @Column(nullable = false)
    private int attempts;

    protected OutboxEvent() {}

    // Factory methods/getters omitted.
}
~~~

In the example, `payload` is a `String` for clarity. **With PostgreSQL `JSONB`, default `String` mapping may require a JDBC JSON type/cast or Hibernate `@JdbcTypeCode(SqlTypes.JSON)`**, depending on Hibernate version. Without JSON mapping configured, you can use a `TEXT` column and serialize JSON in the application. Do not assume `String` binds directly to `JSONB` across every dialect.

Generate `event_id` before saving the outbox row and reuse that same ID when sending to the broker so consumers can deduplicate.

## 34. Writing Aggregate and Outbox in the Same `@Transactional`

Example keeping payload creation inside the application service using repositories:

~~~java
@Service
public class OrderPaymentService {

    private final OrderRepository orders;
    private final OutboxRepository outbox;
    private final ObjectMapper objectMapper;

    public OrderPaymentService(
            OrderRepository orders,
            OutboxRepository outbox,
            ObjectMapper objectMapper) {
        this.orders = orders;
        this.outbox = outbox;
        this.objectMapper = objectMapper;
    }

    @Transactional
    public void markPaid(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();

        order.markPaid();

        OrderPaidV1 message = new OrderPaidV1(
            UUID.randomUUID(),
            order.getId(),
            order.getCustomerId(),
            Instant.now()
        );

        String payload;
        try {
            payload = objectMapper.writeValueAsString(message);
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException(
                "Cannot serialize OrderPaidV1", ex
            );
        }

        outbox.save(OutboxEvent.pending(
            message.eventId(),
            "Order",
            message.orderId().toString(),
            "OrderPaidV1",
            1,
            payload,
            message.occurredAt()
        ));

        // Transaction commits atomically:
        // Order dirty update + outbox INSERT.
    }
}
~~~

`OrderPaidV1`, `OutboxEvent.pending(...)`, repositories, and mappings must be defined in the application; the code demonstrates business and transaction boundaries. `ObjectMapper`/`JsonProcessingException` come from Jackson if used.

What matters **is not** calling `orders.save(order)` at all costs: when `order` is a managed entity, Hibernate dirty checking saves changes at flush. What matters is **that the outbox insert and `Order` update share the same transaction/DB resource and commit boundary**.

Do not call the external broker inside this transaction; leave delivery to the dispatcher.

## 35. What Does Outbox Atomicity Prove?

Suppose the same database transaction:

~~~text
BEGIN
  UPDATE orders SET status = 'PAID'
  INSERT outbox_event (event_id, type, payload, status)
COMMIT
~~~

If COMMIT fails, neither transactional change is published. If COMMIT succeeds, both state and event intent are durable in the database.

Notes:

- If the outbox is written to **another database** or a `REQUIRES_NEW` transaction, atomicity is lost.
- If code saves the outbox row and the transaction rolls back afterward, the outbox row must also roll back.
- If event payload serialization fails before outbox insert, the transaction normally rolls back per exception policy.
- If using a routing datasource, ensure the aggregate and outbox share the same writer transaction.
- If the database has separate trigger/outbox side effects, understand their transaction semantics.

An outbox guarantees **not forgetting the intent to publish when the business write commits**, provided they share the transaction and the dispatcher keeps running; it does not guarantee consumers process exactly once.

## 36. How Does a Dispatcher Process the Outbox?

A periodic worker can:

1. Fetch due `PENDING` rows.
2. **Claim** them so multiple workers do not process the same batch concurrently.
3. Publish messages to the broker/webhook.
4. Upon broker acknowledgement, mark `PUBLISHED`.
5. On failure, increment `attempts` and set `available_at` per backoff.
6. After exceeding retry limits, move to dead-letter/quarantine and alert.

Pseudocode:

~~~java
for (OutboxEvent event : outboxStore.claimNextBatch(100)) {
    try {
        broker.publish(
            event.aggregateId(),
            event.payload(),
            event.eventId().toString()
        );

        outboxStore.markPublished(event.eventId());
    } catch (Exception ex) {
        outboxStore.scheduleRetry(event.eventId(), ex);
    }
}
~~~

`claimNextBatch`, `markPublished`, `scheduleRetry` are illustrative outbox service interfaces. **Never wrap the entire loop in one long DB transaction holding row locks while waiting on the network.** In production, claim/lease, send, acknowledge, and retry should have distinct boundaries.

## 37. Claiming Outbox Rows Safely with Multiple Workers

A PostgreSQL strategy can use `FOR UPDATE SKIP LOCKED` to partition rows across workers:

~~~sql
SELECT event_id
FROM outbox_event
WHERE status = 'PENDING'
  AND available_at <= now()
ORDER BY occurred_at, event_id
FOR UPDATE SKIP LOCKED
LIMIT 100;
~~~

This query must run inside an appropriate transaction. A typical design will:

- Claim rows in a short transaction.
- Write `IN_PROGRESS`, `lease_owner`, `lease_until`, or an equivalent token.
- Commit the claim.
- Send to the broker outside the claim transaction so locks are not held long.
- Acknowledge separately with a conditional update.
- Reclaim rows when leases expire, so crashes never leave events stuck forever.

Holding transactions/row locks while a broker call stalls causes high DB lock contention. Without leases/recovery, a worker crashing after claiming can strand events forever.

Other DBMSs have different row-locking syntax; do not copy PostgreSQL SQL blindly across dialects.

## 38. Why Is Outbox Usually At-Least-Once?

One crash window cannot be eliminated by the outbox alone:

~~~text
Worker sends message to broker
  |
  | Broker persisted message and ACKed
  |
Worker crashes before markPublished in DB
  |
Another worker retries outbox row
  |
Consumer receives the same event again
~~~

This leads to **at-least-once delivery** in typical designs: an event can be delivered more than once.

**The solution is not pretending duplicates will never happen**, but rather:

- Every event carries a stable unique `eventId`.
- Producer retries preserve the same `eventId`.
- Consumers process idempotently/deduplicate.
- Brokers/consumers define retry and dead-letter policies.
- If business rules require end-to-end exactly-once, design transactions and deduplication at the destination effect too, not just the source broker.

## 39. Consumer Idempotency via Inbox/Deduplication

Suppose a consumer must create a fulfillment record when receiving `OrderPaidV1`.

Table:

~~~sql
CREATE TABLE processed_message (
    consumer_name VARCHAR(120) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Within **the same transaction** applying the business effect:

~~~text
BEGIN
  INSERT processed_message(consumer_name, event_id, processed_at)
  if already exists -> skip duplicate
  if insert succeeds -> create fulfillment record
COMMIT
~~~

If the system receives a duplicate message, the unique constraint on `(consumer_name, event_id)` detects it was already processed.

**Atomicity between the inbox marker and the business effect is mandatory**—never check `if (!exists)` first and insert later, because two consumers can race. Use `INSERT ... ON CONFLICT DO NOTHING` (PostgreSQL) and check row count inside the transaction, or an equivalent mechanism.

If the consumer sends external emails/APIs outside the DB, it needs a separate idempotency strategy with the target system.

## 40. Event Ordering per Aggregate

Suppose `Order#42` goes through transitions:

~~~text
OrderCreated -> OrderPaid -> OrderShipped
~~~

If the dispatcher runs multiple workers, `OrderShipped` can arrive at a consumer before `OrderPaid` unless an ordering strategy exists.

Options:

- Partition message broker topics by `aggregateId`.
- Assign a monotonically increasing `aggregateVersion` or sequence per aggregate.
- Sort/claim per aggregate during dispatch.
- Have consumers check expected version or buffer/retry when out of order.
- Design event consumers to tolerate reordering when domain rules allow.

Database `occurred_at` does not guarantee a strict total order across concurrent transactions or clock drift. If strict per-aggregate ordering is required, use business sequences/versions and proper concurrency control.

For Hibernate `@Version`, consider version increment/flush timing and ORM-bypassing updates; never substitute timestamps for version without verification.

## 41. Designing Payloads by Contract

An integration event should contain at minimum:

~~~json
{
  "eventId": "2fd96b8f-7427-47f2-9130-746bf9aac19d",
  "eventType": "OrderPaid",
  "schemaVersion": 1,
  "aggregateType": "Order",
  "aggregateId": "0bc6cf4a-3643-4fe1-85cc-579c8b9c1d90",
  "occurredAt": "2026-11-15T09:00:00Z",
  "payload": {
    "orderId": "0bc6cf4a-3643-4fe1-85cc-579c8b9c1d90",
    "customerId": "d35d7c10-2a40-4de8-8dbe-ea1f1a427c5a"
  }
}
~~~

This JSON illustrates an event contract, not automatic JPA serialization.

Recommendations:

- Pick clear business names decoupled from table schemas.
- Stable event IDs across retries.
- Version schemas and establish backward/forward compatibility policies.
- Include only fields consumers need; avoid PII/secrets.
- Never serialize raw managed entities or Hibernate lazy proxies.
- Standardize timestamps/timezones, e.g., UTC.
- Include correlation/causation IDs when multi-step workflows need tracing.
- Make semantics unmistakable to consumers: "paid" differs from "payment requested."

## 42. Domain Events and Integration Events Can Differ

An internal domain event can carry Java types suited to aggregates/local handlers:

~~~java
record OrderPaid(UUID orderId, Money amount) {}
~~~

An integration event published outside the service needs a more stable schema:

~~~java
record OrderPaidV1(
    UUID eventId,
    UUID orderId,
    String currency,
    String amount,
    Instant occurredAt
) {}
~~~

Do not couple consumers to Java classes, entity mappings, ORM annotations, or Hibernate proxies. Translating domain events → integration events can happen in the application service when building the outbox row.

One domain event may produce multiple integration messages, or multiple internal events may map into one integration event per API contract.

## 43. Retries, Backoff, and Poison Messages

Never retry failures indefinitely with a fixed delay and zero visibility.

A solid policy includes:

- Retrying transient errors like broker timeouts, 503s, and rate limiting.
- Exponential backoff with jitter.
- Max attempt limits and dead-letter/quarantine states.
- Classifying non-recoverable errors: invalid schema, unauthorized, malformed payload.
- Alerting on oldest unsent event age, not just retry counts.
- Manual replay after fixing root causes.

Example state flow:

~~~text
PENDING -> IN_PROGRESS -> PUBLISHED
               |
               +-> PENDING (next available_at)
               |
               +-> DEAD_LETTER (requires intervention)
~~~

If a worker crashes in `IN_PROGRESS`, lease expiry enables recovery; if the broker accepted the message before the DB was marked, duplicates are normal and consumers must be idempotent.

## 44. Outbox Polling vs. CDC

There are two ways to move committed outbox rows to a broker:

**Polling publisher:** An application/worker queries the outbox table, claims rows, publishes to the broker, and marks them sent. Easy to implement, yet requires polling, concurrency control, retries, and cleanup.

**Change Data Capture (CDC):** Tooling reads the transaction log (WAL/binlog/redo, depending on DB) and converts outbox inserts into messages. For instance, ecosystems can use the Debezium outbox event router when supported by the environment.

CDC reduces polling/query overhead and follows the transaction log closely, yet still requires:

- Managing connectors/offsets/replication lag.
- Designing event schemas.
- Handling duplicates and replays.
- Monitoring, access control, and retention.
- Testing ordering and contracts.

**CDC does not eliminate the idempotency requirement.** Consumers must still handle duplicates caused by offset resets or replays.

## 45. Preserving Transaction Boundaries When Using Outbox

An anti-pattern:

~~~java
@Transactional
public void markPaid(UUID id) {
    Order order = orders.findById(id).orElseThrow();
    order.markPaid();

    outboxService.saveWithRequiresNew(...); // Separate transaction!
}
~~~

If the outbox insert commits in `REQUIRES_NEW` and the outer transaction later rolls back, the outbox emits `OrderPaid` while the `Order` never changed state in the DB.

Conversely, if the `Order` commits first while the outbox runs in another transaction that rolls back, the event is lost.

**Design constraint:** Business mutations and outbox messages must share **one atomic database transaction**, avoiding `REQUIRES_NEW`/remote databases unless using distributed transactions or another consistency protocol.

## 46. ORM Callback Publishing Messages: Complete Illustration of the Mistake

Wrong:

~~~java
@Entity
class Order {
    @PostUpdate
    void afterUpdate() {
        kafkaProducer.send(
            "order-events",
            "ORDER_PAID"
        );
    }
}
~~~

At least five issues:

1. `@PostUpdate` does not mean the `PENDING_PAYMENT -> PAID` transition occurred.
2. The callback can run before COMMIT.
3. The transaction can roll back after the callback.
4. The callback can be bypassed by bulk SQL/native DML.
5. Calling the network inside a callback violates separation of concerns and risks timeouts/reentrancy.

Right direction:

~~~text
Order.markPaid() enforces business invariants
    |
Application service creates OrderPaid
    |
Outbox row INSERTed in same transaction
    |
DB COMMIT
    |
Dispatcher sends OrderPaidV1
    |
Idempotent consumer
~~~

Not every system needs an outbox; yet whenever a message carries cross-service business responsibility, solve the delivery contract explicitly instead of putting network calls inside entity callbacks.

## 47. When Is Using `@TransactionalEventListener(AFTER_COMMIT)` Directly Acceptable?

Relatively suitable for:

- **Best-effort** cache invalidation backed by TTL/fallbacks.
- Sending a notification reproducible via scheduled reconciliation.
- Triggering a local workflow where losing the callback on process crash is tolerable.
- Non-critical logging/metrics alongside independent observability.
- Starting an internal task that has another recovery path.

Outbox or durable mechanisms are needed when:

- Kafka messages drive critical fulfillment/accounting.
- The event is the sole way another service learns of the state change.
- Webhooks must retry until acknowledged.
- Provable audit/integration delivery is required.
- Process restarts must not drop notifications.

A practical litmus test: **If the app crashes one second after DB commit, is there a way to find and resend that event?** If no, a plain `AFTER_COMMIT` listener does not meet durable delivery needs.

## 48. Is Auditing a Persistence Concern or a Business Event?

There are at least three types of auditing:

1. **ORM change auditing:** Which entity changed which columns, when, and by whom. Can use Hibernate Envers, technical listeners, or database CDC/triggers depending on needs.
2. **Business auditing:** "Order 42 was approved by manager M under rule R." This captures business meaning, not just field diffs.
3. **External compliance logs:** Another system must receive/record the event with separate delivery/audit requirements.

Envers and entity-revision tools do not automatically form a post-commit broker integration contract. Domain events also do not automatically record field-level history.

If an audit must be atomic with the business mutation, typically store the audit row in the same transaction or use an outbox. Never place mandatory compliance audits inside volatile after-commit callbacks.

## 49. Observability for the Event Pipeline

Measure both **before and after commit**:

- Successful state-transitioning domain commands.
- Committed outbox rows.
- Events in `PENDING`/`IN_PROGRESS`/`DEAD_LETTER`.
- Event age/lag from `occurred_at` to `published_at`.
- Broker publish attempts and acknowledgements.
- Retry counts, error classes, lease expirations.
- Consumer processing failures and duplicate skips.
- Ordering/version mismatches.
- Backlog growth after deployments/outages.

Correlation IDs and `eventId` enable tracing:

~~~text
HTTP request / commandId
    -> Order aggregateId
    -> outbox eventId
    -> broker messageId/key
    -> consumer processing log
~~~

Never log full payloads containing sensitive data; log IDs, event types, and metrics sufficient for tracing.

## 50. Technical Experiments on Lifecycle Milestones

A useful integration test opens a transaction and forces a flush:

~~~java
@Transactional
public void changeAndFlush(UUID id) {
    Order order = orders.findById(id).orElseThrow();
    order.markPaid();

    entityManager.flush();

    // ORM @PostUpdate may already have run.
    // Transaction can still roll back below.
    throw new IllegalStateException("Force rollback");
}
~~~

Expected outcomes:

- SQL UPDATE may have been sent to the DB at flush.
- JPA `@PostUpdate` may have run.
- The transaction rolls back so `Order` does not commit as `PAID`.
- `@TransactionalEventListener(AFTER_COMMIT)` does not run if the event was published in this rolling-back transaction.
- An `AFTER_ROLLBACK` listener, if registered, can run.

This distinguishes **flush lifecycle** from **transaction commit**. Tests must use real DB transactions and not confuse Spring Test's automatic rollback with the scenario's own rollback.

## 51. Testing `@TransactionalEventListener` with Real Transactions

A test invoking the service:

~~~java
@Test
void afterCommitRunsOnlyWhenCommandCommits() {
    paymentService.markPaid(orderId);

    // paymentService must be invoked via Spring proxy,
    // transaction commits when method returns.
    // Can assert spy/mock AFTER_COMMIT listener
    // or verify observable side effect.
}
~~~

Note: With `@SpringBootTest` and `@Transactional` **on the test method**, Spring Test normally opens an outer transaction and rolls it back after the test. In that case, a `REQUIRED` service joins the test transaction and never actually commits, so `AFTER_COMMIT` listeners **do not run**.

You can:

- Omit `@Transactional` on tests when observing real service commits.
- Use `TransactionTemplate`/test transaction controls with explicit commits.
- Use `@Commit` or intentional rollback configs purposefully.
- Verify callbacks using spies/latches matching actual sync/async dispatch.

Do not conclude a listener is broken when the test always rolls back.

## 52. Testing Crash Windows and Outbox Reliability

An integration test suite for an outbox should prove:

1. Command succeeds → `Order` `PAID` and outbox row appear together.
2. Command throws → both `Order` update and outbox `INSERT` roll back.
3. Dispatcher hits broker timeout → outbox row is not lost and retries.
4. Broker ACKs and worker crashes before `markPublished` → event can be re-sent.
5. Consumer receives duplicate `eventId` → business effect executes only once.
6. Workers A and B claim concurrently → do not improperly process the same lease.
7. Lease expires → row is reclaimed and published.
8. Per-aggregate event ordering is enforced per contract.
9. Dead-letter and replay have appropriate logging/authorization.

These scenarios matter far more than merely unit-testing that `@TransactionalEventListener` is called once in the happy path.

## 53. Testing Internal Hibernate Events vs. Domain Events

A matrix to prevent confusion:

| Action | ORM Callback? | Domain Event? | External Publish? |
|---|---|---|---|
| `entityManager.persist(order)` and flush | Possible Pre/PostPersist | Does not auto-emit `OrderPaid` | Should not auto-send |
| Edit `Order.description` then flush | Possible PostUpdate | Not `OrderPaid` | Should not send `OrderPaid` |
| `order.markPaid()` in business service | Callback waits for flush | Emits `OrderPaid` if transition valid | Wait for commit or outbox |
| Bulk HQL status update | No per-entity lifecycle | Must create explicitly if contract demands | Design explicitly |
| Transaction rollback after flush | ORM callback may have run | Event object may have been created | Not sent via `AFTER_COMMIT` |
| Transaction commit, process crash | ORM lifecycle happened | Domain fact durable in DB | Lost if in-memory listener only |
| Committed outbox + dispatcher retry | No ORM callback needed | Event intent persisted | At-least-once; consumer dedupes |

These cases help teams decide where rules belong, rather than guessing from the word "post" in ORM callbacks.

## 54. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Sending Kafka in `@PostPersist` | Message can arrive before commit | Create domain event in service, use after-commit or outbox |
| Treating `flush()` as `commit()` | Sends notifications for rolled-back data | Distinguish SQL execution from transaction commit |
| Using default `@EventListener` for irreversible side effects | Listener runs mid-transaction | Use `@TransactionalEventListener(AFTER_COMMIT)` if best-effort |
| Treating `AFTER_COMMIT` as a durable queue | Loses events on crash | Transactional outbox/CDC |
| Writing DB inside `AFTER_COMMIT` without a new transaction | Write may not commit as expected | Explicit `REQUIRES_NEW` when post-commit write is truly needed |
| Using `REQUIRES_NEW` for outbox | Outbox and business state are not atomic | Save outbox in same transaction |
| Forgetting listener has no active transaction | Events silently skipped by default | Ensure transaction or intentional fallback |
| Using `@Async` to "guarantee after commit" | Scheduling is not a commit contract | Combine with transaction phase; use outbox for reliability |
| Expecting `@DomainEvents` on every dirty flush | Missed events | Understand repository interceptor semantics |
| Serializing managed JPA entity into message | `LAZY` proxies, bloated/sensitive data | Versioned DTO payloads |
| Omitting `eventId` | Cannot handle duplicates | Stable unique event ID |
| Marking `PUBLISHED` before broker ACK | Loses messages on send failure | ACK then mark; accept duplicates with idempotency |
| No lease recovery | Outbox stuck when worker crashes | Lease expiry/reclaim |
| Relying on timestamps for strict ordering | Consumers process out of order | Aggregate version/key/ordering policy |
| Relying on callbacks for business logic with bulk SQL | Missing events | Put business intent on command path |

## 55. Choosing a Solution by Requirement

| Requirement | Option to Consider |
|---|---|
| Populate `createdAt`/technical metadata | JPA callback or Spring Data auditing per mapping |
| Hook deeply into persistence engine | Hibernate `EventListener` SPI |
| Express "Order paid" in domain | Domain event at aggregate/application layer |
| Local handler needing no commit wait, atomic with data | Handle in same transaction (watch side effects) |
| Post-commit best-effort cache invalidation | `@TransactionalEventListener(AFTER_COMMIT)` |
| Post-commit email recoverable via reconciliation | `AFTER_COMMIT` + recovery mechanism if needed |
| Mandatory delivery of every committed event to Kafka/Webhook | Transactional outbox + dispatcher/CDC |
| Consumers may receive duplicate messages | Idempotent consumer/inbox |
| Strict per-aggregate ordering needed | Partition key + version/sequence + concurrency control |
| Mandatory compliance audit | Audit/outbox row in same transaction or suitable DB mechanism |

## 56. Pre-Deployment Checklist

**Domain and Lifecycle**

- [ ] Events named after business concepts, not ORM SQL operations?
- [ ] Events created on valid business transitions?
- [ ] Not relying on `@PostUpdate` as a commit marker?
- [ ] Bulk/native/stateless mutation paths accounted for?
- [ ] Invariants requiring atomicity handled in the same DB transaction?
- [ ] Not serializing JPA entities/proxies to brokers?

**Spring/Transactions**

- [ ] `@Transactional` actually intercepted by proxy?
- [ ] Events published within the right transaction?
- [ ] Listeners configured with the right phase?
- [ ] `fallbackExecution` not enabled accidentally?
- [ ] Post-commit DB writes open a new transaction when needed?
- [ ] Nested/savepoint vs. `REQUIRES_NEW` understood?
- [ ] Listener exceptions not assumed to roll back business commit?

**Integration Durability**

- [ ] If process crashes after commit, does a durable event remain for retry?
- [ ] Outbox shares DB transaction with aggregate?
- [ ] Worker claim/lease/recovery safe?
- [ ] Broker ACK precedes `markPublished`?
- [ ] Stable `eventId` and consumer idempotency in place?
- [ ] Ordering/version policy defined?
- [ ] Retry/backoff/dead-letter and metrics implemented?
- [ ] Schema versioning/PII/correlation policy defined?

**Testing**

- [ ] Tested flush followed by rollback?
- [ ] Tested `AFTER_COMMIT`/`AFTER_ROLLBACK`?
- [ ] Tested execution without a transaction?
- [ ] Accounted for Spring Test outer rollback?
- [ ] Tested dispatcher crashes/duplicates/retries?
- [ ] Tested multi-worker claims and tenant boundaries?

## 57. Hands-On Exercises

1. Write an entity with `@PrePersist`, `@PostPersist`, `@PreUpdate` and log callback order when calling `persist`, `flush`, `commit`.
2. Add `throw new RuntimeException()` after `flush()`. Observe that callbacks ran yet the DB transaction rolls back.
3. Implement `Order.markPaid()` and record domain event `OrderPaid`; create it only on valid transitions.
4. Write an `@EventListener` sending a mock notification, then switch to `@TransactionalEventListener(AFTER_COMMIT)`; compare rollback behavior.
5. Publish an event without an active transaction and observe default vs. `fallbackExecution` behavior.
6. Test nested `REQUIRED` and `REQUIRES_NEW` calls to see which transaction an event binds to.
7. Write an `AFTER_COMMIT` listener writing a DB audit, then extract it to a `REQUIRES_NEW` service; explain why atomicity differs.
8. Design an outbox schema for `OrderPaidV1` with `eventId`, `aggregateId`, `schemaVersion`, `payload`, and retry fields.
9. In a `@Transactional` service, write `Order` `PAID` and an outbox row; deliberately roll back to confirm both vanish.
10. Build a dispatcher simulating a broker timeout after receiving the event. Let a worker retry and observe the duplicate.
11. Add a consumer inbox with unique `(consumer_name, event_id)` to prevent creating fulfillment twice.
12. Have two workers claim the same outbox batch, add lease/timeout recovery, and verify nothing stalls after a crash.
13. Describe how to handle `OrderPaid`/`OrderShipped` event ordering via `aggregateVersion`.
14. Write a Spring integration test without `@Transactional` on the test method to observe a real commit and `AFTER_COMMIT` callback.
15. Identify one domain invariant that must be written **in the same transaction** and one external notification sent only after commit.

## 58. Final Decision Flowchart

~~~mermaid
flowchart TD
    A["A change/event occurred"] --> B{"Technical ORM activity?"}
    B -- "Yes" --> C["JPA callback / Hibernate event SPI"]
    C --> D["Never use callbacks as COMMIT markers"]
    B -- "No" --> E{"Meaningful business transition?"}
    E -- "Yes" --> F["Domain event at aggregate/application service"]
    E -- "No" --> G["Re-evaluate event name/scope"]
    F --> H{"Reaction must be atomic with DB write?"}
    H -- "Yes" --> I["Execute in same transaction"]
    H -- "No" --> J{"Durable external delivery needed?"}
    J -- "No, best-effort" --> K["@TransactionalEventListener AFTER_COMMIT"]
    J -- "Yes" --> L["Outbox row in same transaction"]
    L --> M["Commit"]
    M --> N["Dispatcher/CDC + retries"]
    N --> O["Broker/idempotent consumer"]
~~~

## 59. Summary

**Internal ORM events** like `@PostUpdate` and Hibernate `PostInsertEvent` inform the application that a **persistence lifecycle** step happened. They do not say the transaction definitely committed, do not inherently represent a **business transition**, and may not appear on bulk/native SQL paths.

**Domain events** like `OrderPaid` are created by business logic when an aggregate performs a valid state transition. They can be created and held in memory while a transaction is open; **they must not be treated as durable external facts** until the business transaction commits successfully.

**Post-commit event publishing** has two levels to distinguish:

- `@TransactionalEventListener(AFTER_COMMIT)` executes an **in-process best-effort callback** after commit, avoiding sends on transaction rollbacks; yet a crash window remains and broker delivery is not guaranteed.
- **Transactional outbox** records business state and event intent **in the same commit**, after which a dispatcher/CDC forwards events to a broker; **at-least-once delivery, retries, idempotency, and ordering** are required for reliable implementation.

Quick rule of thumb: **ORM event != domain event; flush != commit; AFTER_COMMIT != durable delivery; outbox != exactly-once consumer effect.** Pick the right mechanism based on transaction boundaries and the guarantee level required by the business.
