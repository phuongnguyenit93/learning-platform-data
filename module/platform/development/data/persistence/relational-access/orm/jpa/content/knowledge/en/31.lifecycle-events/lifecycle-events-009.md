# Avoiding Hidden Business Dependencies in JPA Callbacks

JPA provides **entity lifecycle callbacks** to handle `persist`, `update`, `remove`, and `load` milestones. They look convenient: simply place `@PrePersist`, `@PostUpdate`, or `@EntityListeners` on an entity, and an action executes automatically whenever the persistence provider processes the data.

That convenience is also the root cause of a subtle architectural bug: **critical business logic gets hidden inside callbacks**, leaving readers of an application service unable to see the consequences of saving an entity. Sending emails, reserving inventory, checking credit limits, publishing domain events, manipulating other entities, or writing off-transaction audits can execute when nobody explicitly invoked them—even before the transaction ultimately rolls back.

For example:

```java
@Transactional
public void createOrder(CreateOrderCommand command) {
    PurchaseOrder order = PurchaseOrder.from(command);
    entityManager.persist(order);
}
```

Looking at the service, a reader sees only order creation. Yet if the entity has:

```java
@PostPersist
private void notifyAndReserveStock() {
    // Send email, deduct inventory, call shipping API...
}
```

then that single `persist(order)` line drags in multiple business rules invisible at the orchestration site. Those consequences are hard to control with respect to ordering, transactions, authorization, concurrency, and retries.

**Core thesis of this lesson:**

> Callbacks suit **small, local tasks close to the persistence mechanism**. Important business rules and side effects should be invoked **explicitly from domain/application services**, under a clear transaction boundary and delivery policy.

The lesson **"Avoiding Hidden Business Dependencies in JPA Callbacks"** belongs to the **Lifecycle Events** chapter of the **Data Persistence Relational Access ORM JPA** module. Examples use Jakarta Persistence, Java, some Spring transaction/Spring Data JPA snippets, and illustrative SQL. The focus is on **observability, correctness, and maintainability**, not merely memorizing annotation names.

---

## 1. What does "hidden dependency" mean?

A rule becomes hard to observe when:

- Important behavior occurs **indirectly** from a JPA call without a business-meaningful name.
- Readers of `save()` or `persist()` cannot tell what side effects happen.
- Errors surface only during `flush()` or `commit()`, far from the line that modified the data.
- Callbacks use data from requests, security contexts, or other entities without declaring dependencies.
- Another write path such as bulk JPQL, SQL batches, or migrations **skips the callback**.
- Events/emails are dispatched before the transaction completes.
- Ordering among callbacks, cascades, and multiple entities affects business outcomes.
- Unit tests mocking repositories never trigger callbacks and miss the logic.

**"Hidden" does not mean "always wrong".** Callbacks were designed by JPA as part of its lifecycle. The mistake is assigning them responsibilities that code readers need to see, coordinate, or control as explicit business operations.

### Contrasting example

Easy to observe:

```java
@Transactional
public void confirmOrder(Long id) {
    PurchaseOrder order = loadForUpdate(id);
    order.confirm();
    reserveInventoryFor(order);
    outbox.record(OrderConfirmed.from(order));
}
```

Hard to observe:

```java
@Transactional
public void confirmOrder(Long id) {
    PurchaseOrder order = repository.findById(id)
        .orElseThrow();
    order.setStatus(CONFIRMED);
    // No inventory, email, or event visible here.
}
```

while a `@PostUpdate` in a superclass calls the inventory service and Kafka.

In the first design, reviewers see **all business responsibilities** in one place. In the second, reviewers must trace annotations, superclasses, entity listeners, the persistence provider, and transaction events just to discover what happens.

## 2. Start from responsibility boundaries

We can divide responsibilities into four layers:

| Layer | Primary responsibility | Example |
|---|---|---|
| **Domain entity / aggregate** | Business state rules | `order.confirm()`, cannot confirm a cancelled order |
| **Application service** | Use-case orchestration, authorization, transactions, side effects via adapters | `confirmOrder(id, actor)` |
| **Persistence mapping and callbacks** | Mapping/lifecycle, simple defaults/audit metadata | `@PrePersist` assigns `createdAt` |
| **Integration / delivery** | Broker, email, webhooks, payments, outbox, retries | Send `OrderConfirmed` after commit via outbox |

A callback must not become a "second application service" running stealthily inside the ORM.

Recommended flow diagram:

```mermaid
flowchart TD
    A[HTTP/API command] --> B[Application Service]
    B --> C[Authorization + domain preconditions]
    C --> D[Domain operation on aggregate]
    D --> E[Persist managed state]
    D --> F[Persist outbox event in same transaction]
    E --> G[Flush + local JPA callbacks]
    F --> G
    G --> H{Commit succeeded?}
    H -->|Yes| I[Outbox publisher dispatches to broker]
    H -->|No| J[Rollback: no committed event]
```

## 3. JPA callbacks to recognize

| Annotation | Lifecycle milestone | Reasonable to use for | Avoid using by default for |
|---|---|---|---|
| `@PrePersist` | Before database INSERT | Default scalar values, timestamps | Deducting stock, checking permissions, DB calls |
| `@PostPersist` | After INSERT | Generated ID tracing, intra-transaction use | "Committed" emails/events |
| `@PreUpdate` | Before database UPDATE | `updatedAt`, normalizing scalar fields | Cross-entity validation, network I/O |
| `@PostUpdate` | After UPDATE | Technical tracing | Domain events for every state change |
| `@PreRemove` | Before remove/delete lifecycle | Simple tracing, local checks | Authorization/complex business cascades |
| `@PostRemove` | After DELETE | Technical tracing | Webhooks claiming permanent deletion |
| `@PostLoad` | After entity load/refresh | Computing transient derived values | DB writes, "viewed" events, HTTP calls |

**Post** milestones are not "after-commit" callbacks. That is the single most common cause of inconsistent side effects.

## 4. Why can the same callback run unpredictably?

JPA manages entities via a persistence context. Inside a transaction, multiple Java calls can be batched and **flushed** later.

```java
@Transactional
public void update(Long id) {
    PurchaseOrder order = em.find(PurchaseOrder.class, id);
    order.changeNote("Deliver after 15:00");

    // Does not necessarily UPDATE right here.
    runOtherBusinessLogic();

    // SQL UPDATE and Pre/PostUpdate may happen only at flush/commit.
}
```

Factors affecting timing:

- `FlushModeType.AUTO` or `COMMIT`.
- Whether `em.flush()` is called explicitly.
- Whether the provider auto-flushes before a query.
- ID generation strategy, especially IDENTITY.
- Cascades and traversal of managed associations.
- Dirty checking, versioning, and enhanced dirty tracking.
- Transaction commit performed by the Spring interceptor outside the method body.

Therefore, **callbacks usually do not run on the setter line**. Business rules depending on "right after calling `setStatus`" become confusing when placed in `@PostUpdate`.

## 5. Persist, flush, callback, and commit are distinct

A timeline illustrating deferred INSERT:

```mermaid
sequenceDiagram
    participant S as Application Service
    participant J as JPA Provider
    participant D as Database
    S->>J: persist(order)
    J->>J: @PrePersist
    Note over J: Entity is managed
    S->>J: flush()
    J->>D: INSERT
    D-->>J: Insert succeeds in transaction
    J->>J: @PostPersist
    S->>D: COMMIT
    D-->>S: Committed
```

With certain IDENTITY implementations, INSERT and PostPersist can happen **immediately during `persist()`**, without waiting for a manual `flush()`.

Common facts:

- PrePersist before INSERT.
- PostPersist after INSERT.
- SQL may have already executed **before the transaction completes**.
- The transaction can still roll back after PostPersist.

**Never infer "`@PostPersist` ⇒ data is durable/visible to all transactions".**

## 6. Risk 1: pre-commit side effects

Design to avoid:

```java
@Entity
public class PurchaseOrder {

    // Other fields and mappings...

    @PostPersist
    void afterPersist() {
        EmailGateway.sendOrderCreated(...);
    }
}
```

The issue is not just the static method—it is **putting external side effects inside a callback**.

Suppose:

```text
Transaction A:
    INSERT Order#100
    @PostPersist sends email "Order created"
    INSERT Payment fails due to constraint
    ROLLBACK

Result:
    Email was sent
    Order was not committed
```

An email or webhook cannot roll back automatically with the database transaction. Even if the callback only publishes a message to a broker, a pre-commit publish can still produce a **ghost event**.

**Move event emission to a transaction-aware mechanism**, such as an outbox, rather than calling it inside a callback.

## 7. Risk 2: ambiguous domain events

`@PostUpdate` means the entity had a database UPDATE. It **does not mean** a specific business event occurred.

For example, Order may be UPDATEd because of:

- Editing a note.
- Changing `shippingAddress`.
- Transitioning NEW → PAID.
- Reassigning a user.
- Updating an audit field.
- Provider forcing a version increment.

If the callback always emits `OrderPaidEvent`, even editing a note can emit a bogus payment event.

Wrong:

```java
@PostUpdate
private void onUpdated() {
    kafka.publish(new OrderPaidEvent(id));
}
```

Expressive of intent:

```java
public void markPaid() {
    if (status != OrderStatus.NEW) {
        throw new InvalidOrderStateException();
    }
    status = OrderStatus.PAID;
}
```

And service:

```java
@Transactional
public void payOrder(Long id) {
    PurchaseOrder order = findAuthorizedOrder(id);
    order.markPaid();
    outbox.record("OrderPaid", order.getId());
}
```

`outbox.record` is a hypothetical application component that **persists an outbox row inside the same transaction**, rather than dispatching to the broker immediately. A domain method named `markPaid` makes the intent of the change unmistakable.

## 8. Risk 3: reading or modifying another entity from a callback

A listener trying to check inventory:

```java
@PrePersist
public void validateStock(PurchaseOrder order) {
    Product product = entityManager.find(
        Product.class,
        order.getProductId()
    );
    if (product.getStock() < order.getQuantity()) {
        throw new IllegalStateException("Out of stock");
    }
}
```

This is not a portable lifecycle callback design:

- Reading other entities with `EntityManager` inside callbacks is restricted by the specification.
- The callback may be executing in the middle of a flush.
- Queries can trigger reentrant flushes or unpredictable state.
- Reading stock and writing Order does not prevent overselling.
- Correctness must rely on locks, atomic updates, and DB constraints, not a read inside a listener.
- Hard to test because the business method hides its dependency on Product.

Put stock checks and reservations in the **application service** with appropriate transaction and concurrency policies.

## 9. Risk 4: callbacks run differently across write paths

Compare:

**Managed entity update:**

```java
@Transactional
public void rename(Long id, String note) {
    PurchaseOrder order = em.find(PurchaseOrder.class, id);
    order.changeNote(note);
}
```

**Bulk JPQL update:**

```java
@Transactional
public int renameAll(String note) {
    return em.createQuery(
        """
        update PurchaseOrder o
        set o.note = :note
        where o.status = :status
        """
    )
    .setParameter("note", note)
    .setParameter("status", OrderStatus.NEW)
    .executeUpdate();
}
```

Bulk JPQL UPDATE does not pass through the lifecycle of **each managed entity**, so it does not trigger `@PreUpdate`/`@PostUpdate` per row like dirty checking does.

If "every note change must incur a fee" is hidden inside `@PostUpdate`, two write paths produce different business outcomes despite modifying the same table.

**Business invariants must never live exclusively in callbacks that bulk/native SQL can bypass.**

## 10. Risk 5: a setter does not mean UPDATE

A managed entity has:

```java
order.changeNote(order.getNote());
```

If the value did not change, the provider may issue no SQL UPDATE, in which case update callbacks may not run.

A callback like:

```java
@PreUpdate
void auditCommand() {
    requestAudit.incrementCommandCount();
}
```

does not count **commands**; it counts a subset of UPDATE events detected by the provider.

If the goal is "count every accepted update command", measure it in the **application service**, not in `@PreUpdate`.

## 11. Risk 6: entity operations can be cascaded

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST
)
private List<OrderLine> lines;
```

Calling:

```java
em.persist(order);
```

can trigger `@PrePersist`/`@PostPersist` across many cascaded OrderLines.

If each OrderLine listener sends an event or deducts stock, a single service call produces N side effects invisible in the service.

Furthermore, never build business rules relying on a specific callback ordering across cascaded entities unless the specification guarantees that order.

## 12. Risk 7: confusing JPA cascade with database cascade

Suppose:

```sql
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
ON DELETE CASCADE
```

When the database automatically deletes OrderLine rows because Order is deleted, **that does not mean JPA invoked `@PostRemove` on each OrderLine entity**.

Conversely, if the application calls `em.remove(order)` and JPA cascades REMOVE to managed child entities per mapping, callbacks on children may apply.

If child callbacks are the sole source of per-line deletion audits, whether JPA cascade or DB cascade is active changes the audit history.

That is a clear sign that business auditing must be designed at a broader boundary than callbacks.

## 13. Risk 8: soft delete does not pass through Remove callbacks

In a soft-delete system:

```java
public void archive(Instant now) {
    archivedAt = now;
}
```

JPA executes an UPDATE on column `archived_at` instead of a DELETE.

Therefore:

- `@PreUpdate`/`@PostUpdate` may run if an UPDATE occurs.
- `@PreRemove`/`@PostRemove` are not the relevant milestones.
- If using provider-specific SQL delete customization, callback behavior also depends on implementation.
- If soft delete runs via bulk SQL, per-entity callbacks do not run.

If the business needs to emit `OrderArchived`, emit it explicitly from the archive use case—**do not infer the event from `@PostRemove`**.

## 14. Risk 9: callbacks reading security context implicitly

Example:

```java
@PrePersist
void setCreatedBy() {
    createdBy = SecurityContextHolder
        .getContext()
        .getAuthentication()
        .getName();
}
```

This pattern can work in controlled auditing integrations, yet treating it as business authorization is dangerous:

- Batch jobs have no HTTP user.
- Async threads have a different context or lack propagation.
- Migrations, CLI tools, and tests lack Spring Security.
- Message consumers have service accounts.
- Thread-locals may hold the wrong actor.
- Tenant access may require checks beyond just username.

For business operations, **actor and tenant must be explicit dependencies** of the command, validated in the service. Auditing frameworks can provide an `AuditorAware`, yet never rely on callback-assigned audit fields to replace authorization.

## 15. Risk 10: callbacks are not commit points

A `@PostRemove` can run and then the transaction rolls back.

```text
DELETE Order#100
@PostRemove logs "deleted"
UPDATE on another table fails
ROLLBACK
Order#100 still exists
```

If the callback called an external system to "remove Order from search index", the search index loses data while the database still retains the Order.

A safe integration design must respect **commit boundaries** and crash recovery/retry capabilities.

---

## 16. Reasonable scope of responsibility for callbacks

Callbacks fit well when the logic:

1. **Works strictly with the entity's own state**, especially basic/non-relationship attributes.
2. **Does not depend on other entities** or request data outside the context.
3. **Produces no irreversible external side effects**.
4. **Does not need to know whether the transaction committed**.
5. **Does not alter critical business semantics** when bypassed by bulk SQL.
6. **Can run at flush** without needing strict ordering relative to service operations.
7. **Is easy to test** as a small persistence rule.
8. **Does not violate** JPA callback limits.

Reasonable example:

```java
@PrePersist
private void initializeTimestamps() {
    Instant now = Instant.now();
    createdAt = now;
    updatedAt = now;
}

@PreUpdate
private void updateTimestamp() {
    updatedAt = Instant.now();
}
```

Even in this case, verify whether **bulk write paths** update timestamps themselves; otherwise audit timestamps can diverge across writers.

## 17. Callbacks are not the primary business validation layer

`@PrePersist` can check a scalar condition:

```java
@PrePersist
void validateCode() {
    if (code == null || code.isBlank()) {
        throw new IllegalStateException(
            "Code must not be blank"
        );
    }
}
```

However:

- Errors may surface late at flush/commit.
- API callers struggle to tell which field failed if exceptions are wrapped.
- The rule is unprotected when bulk/native SQL bypasses callbacks.
- It may not run when objects are only read or clean.
- Duplicate business rules across DTOs, callbacks, and the DB easily drift.

For validation with clear business significance:

- Validate inputs at the API boundary.
- Use domain methods/constructors to guard object invariants.
- Use DB constraints for conditions that must hold unconditionally at storage.
- Use callbacks only as a small supplemental layer when justified.

## 18. Never let callbacks open transactions themselves

Inappropriate example:

```java
@PostPersist
void afterPersist() {
    transactionManager.begin();
    // update something else
    transactionManager.commit();
}
```

A JPA callback may execute while the provider is flushing the active transaction. Controlling transactions manually inside it creates nested transaction assumptions and non-portable reentrant database access.

In portable JPA callbacks, avoid `EntityManager`/`Query` operations or mutating other relationships/entities. The service/application layer owns opening transactions, coordinating repositories, and deciding rollbacks.

## 19. Listener classes do not make hidden actions transparent

Extracting logic into a listener:

```java
@Entity
@EntityListeners(OrderLifecycleListener.class)
public class PurchaseOrder {
    // ...
}
```

can keep the entity cleaner, yet **does not fix coupling**.

If:

```java
public class OrderLifecycleListener {

    @PostUpdate
    public void updated(PurchaseOrder order) {
        paymentGateway.charge(order.getId());
    }
}
```

the logic is still invoked indirectly, and is even harder to spot because it lives in a different class.

**Entity listeners are a way to organize callback code, not a place to dump entire business services into the ORM.**

## 20. Default listeners make dependencies even harder to find

JPA allows configuring default entity listeners via XML mapping metadata.

Consequences:

- An entity without `@EntityListeners` still has callbacks.
- Mapped superclasses add callbacks.
- A listener in a library can apply to many entities.
- `@ExcludeDefaultListeners` or `@ExcludeSuperclassListeners` may alter invocation.
- Mapping XML can supplement or alter annotation configuration.

Thus when business logic lives in callbacks, reviewers must trace **multiple configuration layers** to see what a use case actually does.

Business operations belong in service/domain code traceable straight from the entry point.

## 21. Callback order is not a workflow engine

All of these may coexist:

- Default listeners.
- Superclass listeners.
- Entity listeners.
- Callback methods on mapped superclasses.
- Callback methods on concrete entities.
- Cascaded lifecycles of related entities.

JPA defines invocation ordering rules per group, yet never turn that chain into a pipeline:

```text
Listener A: check credit
Listener B: reserve stock
Listener C: capture payment
Listener D: send email
```

Changes to mappings, inheritance, or providers can affect timing and ordering, while exceptions mid-chain leave state hard to reason about.

An application service with business-named methods is the proper place to express pipelines and error handling.

## 22. Relying on `@PostLoad` is even less observable

Example:

```java
@PostLoad
void onLoaded() {
    viewCount++;
}
```

If `viewCount` is a mapped field, **merely reading data** can dirty the entity and generate an UPDATE. A reporting SELECT accidentally becomes a write.

Problems:

- First-level cache can keep a second `find()` from reloading.
- DTO/scalar queries do not necessarily instantiate managed entities.
- Caching, projections, refresh, and lazy fetching affect callbacks.
- "One HTTP view" does not match one PostLoad callback.
- Updating counters can cause optimistic lock conflicts.

To count views, use an **explicit command/event pipeline**, never mutate persistent state inside `@PostLoad`.

## 23. `@PostLoad` is reasonable for transient derived values

Example:

```java
@Transient
private String displayLabel;

@PostLoad
private void buildDisplayLabel() {
    displayLabel = code + " — " + name;
}
```

This is a local operation with no DB access and no external side effects, though consider:

- Can it be computed in a getter instead of a callback?
- If `code`/`name` changes after load, does `displayLabel` become stale?
- Would a DTO projection fit better?
- Do not treat transient output as a business source of truth.

Callbacks fit best when logic genuinely belongs to **local representation state** and nothing else depends on it for correctness.

---

## 24. Complete bad example: business logic hidden in `@PostPersist`

Sample entity:

```java
@Entity
@EntityListeners(DangerousOrderListener.class)
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Enumerated(EnumType.STRING)
    private OrderStatus status = OrderStatus.NEW;

    private Long productId;
    private int quantity;

    // Getters, mapping, constructors...
}
```

Hypothetical listener:

```java
public class DangerousOrderListener {

    @PostPersist
    public void afterInsert(PurchaseOrder order) {
        inventoryService.reserve(
            order.getProductId(),
            order.getQuantity()
        );
        kafkaTemplate.send(
            "orders",
            new OrderCreatedEvent(order.getId())
        );
    }
}
```

**This illustrates an anti-pattern, not portable JPA code to copy and run**: the listener couples domain services, I/O, and data mutations at a sensitive persistence milestone.

Flaws:

1. `persist()` becomes a hidden business transaction.
2. Inventory and broker may not share the same transaction.
3. Callback may run before commit.
4. If Inventory fails, Order may roll back while an earlier reservation succeeded in another service.
5. If broker succeeds and DB rolls back, the event is false.
6. Bulk imports may skip the listener.
7. Unit tests mocking repositories never see the callback.
8. Retries risk reserving or publishing to Kafka twice.
9. Authorization and tenant context are absent from the use case.
10. Readers of `createOrder()` cannot see the dependencies.

## 25. Refactor: domain entity protects only its own state

Order definition:

```java
import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private Long version;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(nullable = false)
    private Long productId;

    @Column(nullable = false)
    private int quantity;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected PurchaseOrder() {}

    public static PurchaseOrder newOrder(
            Long productId, int quantity) {

        if (productId == null || quantity <= 0) {
            throw new IllegalArgumentException(
                "Invalid product or quantity"
            );
        }

        PurchaseOrder o = new PurchaseOrder();
        o.productId = productId;
        o.quantity = quantity;
        o.status = OrderStatus.NEW;
        return o;
    }

    public void confirm() {
        if (status != OrderStatus.NEW) {
            throw new IllegalStateException(
                "Only NEW orders can be confirmed"
            );
        }
        status = OrderStatus.CONFIRMED;
    }

    @PrePersist
    private void setCreatedAt() {
        if (createdAt == null) {
            createdAt = Instant.now();
        }
    }

    public Long getId() { return id; }
    public Long getProductId() { return productId; }
    public int getQuantity() { return quantity; }
    public OrderStatus getStatus() { return status; }
}
```

Enum:

```java
public enum OrderStatus {
    NEW, CONFIRMED, CANCELLED
}
```

Separation of duties:

- `newOrder()` validates data right at the domain boundary.
- `confirm()` performs an explicit state transition.
- `@PrePersist` only sets one internal scalar field.
- No network/Inventory/Payment calls inside the entity.
- `@Version` is managed by the provider.

## 26. Refactor: service orchestrates the use case explicitly

Suppose `InventoryService` provides an **atomic reserve** operation in the same database transaction, and `OutboxRepository` persists an event row in the same transaction:

```java
@Service
public class OrderApplicationService {

    private final EntityManager em;
    private final InventoryService inventory;
    private final OutboxRepository outbox;

    public OrderApplicationService(
            EntityManager em,
            InventoryService inventory,
            OutboxRepository outbox) {
        this.em = em;
        this.inventory = inventory;
        this.outbox = outbox;
    }

    @Transactional
    public Long createAndConfirm(
            Long productId,
            int quantity,
            AuthenticatedActor actor) {

        authorize(actor, productId);

        PurchaseOrder order =
            PurchaseOrder.newOrder(productId, quantity);

        inventory.reserve(productId, quantity);

        order.confirm();
        em.persist(order);
        em.flush(); // If generated IDENTITY id is needed.

        outbox.insert(
            OutboxMessage.orderConfirmed(order.getId())
        );

        return order.getId();
    }
}
```

`AuthenticatedActor`, `authorize`, `InventoryService`, `OutboxRepository`, and `OutboxMessage` are **hypothetical application abstractions** to be implemented and wired to the proper transaction manager.

Here the service states explicitly:

1. Authorization.
2. Creating the aggregate.
3. Reserving inventory.
4. Confirming state.
5. Persisting Order.
6. Writing the outbox event.

No `@PostPersist` "magic" hides dependencies.

### Transaction condition

This snippet assumes Inventory and Outbox share the **same transactional database resource**. If Inventory is an external microservice, calling a reserve API does not automatically join Order's DB transaction: a saga, reservation workflow, and idempotency are needed.

Do not copy this example believing `@Transactional` automatically turns an HTTP call to an inventory service into a distributed atomic transaction.

## 27. Better model for an external inventory service

If inventory is a remote service, instead of calling it in a JPA callback:

```text
Transaction 1:
    Order NEW -> PENDING_RESERVATION
    write Outbox ReservationRequested
    COMMIT

Outbox worker:
    publish ReservationRequested
    Inventory service reserves with idempotency key

Transaction 2:
    receive ReservationSucceeded/Failed
    Order -> CONFIRMED/REJECTED
    COMMIT
```

This is a **saga-style workflow** with explicit states. It is far more observable because:

- Every step has a name and state.
- Correlation/event IDs exist.
- Explicit timeout/retry policies exist.
- Duplicate messages can be handled.
- No DB transaction is held open waiting on the network.
- Orders stuck in `PENDING_RESERVATION` can be monitored.

Callbacks do not replace a distributed consistency protocol.

## 28. Why is a transactional outbox needed?

A pattern:

```text
Database transaction:
    UPDATE purchase_orders
    INSERT outbox_messages
    COMMIT

Separate worker:
    SELECT committed outbox_messages
    publish message
    mark delivered
```

If the transaction rolls back, both the UPDATE and the outbox INSERT roll back. No false committed event exists.

If the process crashes after commit, the outbox record remains for the worker to retry. However, the publisher may deliver twice if it crashes between publishing and marking delivered; consumers need **idempotency/deduplication**.

An outbox bridges the commit-versus-publish gap far better than `@PostUpdate`, yet **does not by itself guarantee exactly-once delivery on the broker**.

## 29. An outbox record is an ordinary entity

Example structure:

```java
@Entity
@Table(name = "outbox_messages")
public class OutboxMessage {

    @Id
    private UUID id;

    @Column(nullable = false)
    private String eventType;

    @Column(nullable = false)
    private String aggregateId;

    @Column(nullable = false)
    private Instant createdAt;

    protected OutboxMessage() {}

    public static OutboxMessage orderConfirmed(Long orderId) {
        OutboxMessage m = new OutboxMessage();
        m.id = UUID.randomUUID();
        m.eventType = "OrderConfirmed";
        m.aggregateId = orderId.toString();
        m.createdAt = Instant.now();
        return m;
    }
}
```

The application service writes the outbox row via:

```java
em.persist(
    OutboxMessage.orderConfirmed(order.getId())
);
```

In production, you also need payload, schema version, delivery state, retry count, indexes, ordering strategy, and protection of sensitive data. This code illustrates only **storing transaction events in the same transaction**, not a complete message delivery platform.

## 30. Does Spring `@TransactionalEventListener` replace an outbox?

Spring provides:

```java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT
)
public void handle(OrderConfirmedEvent event) {
    // ...
}
```

Unlike `@PostPersist`:

- It is bound to the **post-commit** phase of a Spring transaction.
- It is not a standard JPA annotation.
- It fits cache eviction or local best-effort notifications.
- It does not automatically guarantee durable delivery across process crashes.
- If the handler must write to the DB after commit, it must manage an appropriate new transaction; never assume the old transaction can commit additional data.

When zero event loss and durable retries are required, an outbox or equivalent remains necessary.

## 31. Name events after business meaning

Do not emit:

```text
EntityUpdated
EntityPersisted
PostUpdateTriggered
```

when consumers need to know "order paid" or "license approved".

Better:

```text
OrderConfirmed
PaymentCaptured
InventoryReserved
ShipmentDispatched
```

Event names communicate:

- What happened.
- Which aggregate owns the transition.
- Which meaning consumers care about.
- Whether idempotency, keys, ordering, or correlation are needed.

**Lifecycle events serve infrastructure; domain events serve business logic.** Do not bridge the two concepts by mapping every PostUpdate unconditionally to a business event.

---

## 32. `@PrePersist` for timestamps: when is it acceptable?

A small pattern:

```java
@PrePersist
private void beforeInsert() {
    Instant now = Instant.now();
    if (createdAt == null) createdAt = now;
    if (updatedAt == null) updatedAt = now;
}
```

Usually acceptable if:

- Only JPA-managed writes create the entity, or other writers follow the same timestamp policy.
- Application clock is acceptable as the time source.
- The field does not require exact "commit timestamp" semantics.
- Timestamps are not used in place of concurrency versions.
- Tested via persist/flush on the target provider.
- No other listener also writes the same field.

If the project uses Spring Data Auditing, consider `@CreatedDate`/`@LastModifiedDate` with appropriate auditing configuration instead of adding a duplicate callback system.

## 33. Timestamps are not business events

Fields:

```java
private Instant createdAt;
private Instant updatedAt;
```

are metadata. They do not tell you:

- Who approved it?
- Why did the state transition happen?
- Did the transaction commit?
- Did the order send a notification?
- Was it updated via bulk SQL that skipped callbacks?
- How many times did it roll back?

If domain-meaningful auditing is required, store **actor, action, outcome, correlation ID, and committed transition** under a consistent policy. Avoid trying to deduce everything from `updatedAt`.

## 34. Use `@Version` instead of callbacks incrementing version manually

Wrong:

```java
@PreUpdate
void incrementRevision() {
    revision++;
}
```

when `revision` is used as an optimistic concurrency token.

JPA has:

```java
@Version
private Long version;
```

The provider manages version and verifies concurrent updates per standard.

If a callback modifies version manually:

- It can break optimistic comparisons.
- It creates provider-dependent behavior.
- It does not cover bulk/native writers.
- It can produce diverging versions when callbacks do not run.

Business code must not mutate `@Version` on a managed entity; let the provider manage it and align all write paths.

## 35. Callbacks and optimistic locking conflicts

A transaction:

```text
T1 reads Order version 7
T2 updates Order -> version 8, commits
T1 modifies Note
@PreUpdate runs at flush
UPDATE ... WHERE version=7 fails
transaction rolls back
```

If PreUpdate made a network call or emitted an event, that action cannot roll back automatically.

Yet another reason to keep callbacks local: **the persistence operation itself following the callback can still be rejected by an optimistic lock conflict**.

## 36. Domain validation in services does not replace concurrency checks

A service:

```java
if (product.getStock() >= quantity) {
    product.setStock(product.getStock() - quantity);
}
```

still has a race condition if two transactions read the same stock concurrently.

Solutions may be:

- Lock Product with `PESSIMISTIC_WRITE`.
- Optimistic `@Version` with retry/conflict handling.
- Atomic conditional UPDATE `WHERE stock >= :quantity` checking affected rows.
- Supporting database constraints.

Moving validation out of callbacks makes the concurrency policy visible, yet **merely moving code does not solve race conditions by itself**.

## 37. Bulk DML and business rules

A repository method:

```java
@Modifying
@Query("""
    update PurchaseOrder o
       set o.status = :newStatus
     where o.status = :oldStatus
    """)
int changeStatuses(
    @Param("oldStatus") OrderStatus oldStatus,
    @Param("newStatus") OrderStatus newStatus
);
```

is executed by Spring Data as a bulk JPQL UPDATE.

Things that **do not happen automatically**:

- Domain method `order.confirm()` is not called for each Order.
- `@PreUpdate`/`@PostUpdate` are not called for each Order.
- Business validators in listeners do not run automatically.
- `@Version` does not increment automatically per entity lifecycle.
- Managed instances cached in the persistence context are not synchronized automatically.

If this is a critical business transition, design a **bulk-safe workflow**: complete WHERE clauses, version policies, batch audit/outbox entries, and partial outcome handling.

Never assume "before, we changed statuses with `repository.save()` so listeners took care of everything".

## 38. Direct SQL and stored procedures

Other writers may include:

```sql
UPDATE purchase_orders
SET status = 'CONFIRMED'
WHERE id = 100;
```

or:

- JDBC.
- Migration scripts.
- Database triggers.
- Stored procedures.
- ETL/batch imports.
- Another service sharing the database.
- Administrative consoles.

JPA callbacks do not run for rows modified outside the JPA lifecycle.

**If an invariant must hold regardless of writer**, enforce it at the right boundary:

- Database constraints.
- Stored procedure contracts.
- Funneling writes through a single service.
- DB/application authorization.
- CDC/auditing covering external writers.
- Restricting database access to compliant paths.

Never leave a Java class listener as the sole guardian of a database-wide invariant.

## 39. Do not use `@PreRemove` to replace deletion policies

Architecturally flawed:

```java
@PreRemove
void beforeRemove() {
    if (hasUnsettledPayment()) {
        throw new IllegalStateException(
            "Cannot delete paid order"
        );
    }
}
```

If `hasUnsettledPayment()` must query the DB or call a payment service, the callback holds an inappropriate dependency.

Better:

```java
@Transactional
public void deleteOrder(Long id, Actor actor) {
    PurchaseOrder order = findAuthorizedOrder(id, actor);

    paymentPolicy.requireDeletionAllowed(order);

    order.ensureCanBeDeleted();
    em.remove(order);
}
```

`paymentPolicy` is an application/domain service abstraction needing proper transaction/concurrency design. If it calls a remote service, do not assume the check and delete are atomic across both systems.

Constraints that must always hold should have DB enforcement wherever possible.

## 40. Orphan removal and hard-to-spot callbacks

Example:

```java
@OneToMany(
    mappedBy = "order",
    orphanRemoval = true
)
private List<OrderLine> lines;
```

Code:

```java
order.getLines().remove(line);
```

can trigger the remove lifecycle for the orphaned entity during flush, along with callbacks per JPA semantics.

If OrderLine's `@PostRemove` invokes a payment adjustment, then **merely removing an item from a Java collection silently triggered financial side effects**.

If removing a Line involves refunding or adjusting stock, create an explicit domain operation:

```java
public RemovedLine removeLine(Long lineId) {
    // Check status and locate line.
    // Update collection.
    // Return business details for service to handle.
}
```

The application service decides inventory/payment effects after the domain transition. Never use orphan-removal callbacks as a financial "event bus".

## 41. Merge and surprising callbacks

With a detached entity:

```java
PurchaseOrder managed = em.merge(detached);
```

JPA finds or creates a managed instance and copies state per merge semantics; the original `detached` object does not necessarily become managed.

Which callbacks run depends on:

- Whether the entity already exists.
- Whether managed state changed enough to warrant an UPDATE.
- Whether MERGE cascades.
- Whether a new insert happens.
- Flush timing.
- The persistence provider.

If a listener drives business flow assuming "merge always fires PostUpdate" or "the detached entity always becomes managed", bugs follow easily.

For HTTP updates, it is usually safer to **load the managed entity, verify `expectedVersion`, and invoke domain methods** rather than deserializing JSON into an entity and merging wholesale.

## 42. Do not pass JPA entities directly over HTTP

Anti-pattern:

```java
@PutMapping("/{id}")
public PurchaseOrder update(
        @PathVariable Long id,
        @RequestBody PurchaseOrder payload) {
    return em.merge(payload);
}
```

Issues:

- Mass assignment of fields like ID, tenant, and version.
- Missing/null fields clash with PATCH semantics.
- Hidden cascades and callbacks.
- Hard to enforce authorization cleanly.
- Stale user forms can overwrite recent changes.
- Business transitions bypass domain methods.

Use a command DTO instead:

```java
public record ChangeOrderNoteRequest(
    String note,
    Long expectedVersion
) {}
```

The service loads the managed entity, authorizes, compares versions, calls `order.changeNote()`, and lets the provider handle dirty checking.

## 43. No-op commands and callback events differ

A command:

```java
order.rename(order.getName());
```

may produce no SQL UPDATE. A `@PostUpdate` callback is therefore not the place to count "every time the user clicked Save".

Conversely, a business operation can succeed logically without needing a SQL change (an idempotent command), such as "confirm" on an already-confirmed order when the contract treats it as a no-op.

Hence:

- **Command accepted**.
- **Domain transition occurred**.
- **Entity SQL UPDATE occurred**.
- **Transaction committed**.

are four distinct events. Attach analytics and auditing to the exact event you intend to measure.

---

## 44. Designing auditing: three levels

| Goal | Appropriate solution | Limits to know |
|---|---|---|
| `createdAt`/`updatedAt` on entities | Callbacks or Spring Data auditing | Bulk/native bypass; timestamp is not commit |
| Track domain transitions, actors, and reasons | Application/domain service + audit entity/outbox | Needs transaction/authorization/consistency |
| Audit all SQL writers in the database | DB triggers, CDC, database audit logs | DB-dependent; needs business context if required |

No single callback annotation replaces all three levels.

### Business audit example

```java
@Transactional
public void cancelOrder(
        Long orderId, Actor actor, String reason) {

    PurchaseOrder order = findAuthorized(orderId, actor);

    order.cancel(reason);

    auditRepository.record(
        OrderAudit.cancelled(
            orderId, actor.id(), reason
        )
    );
}
```

If `auditRepository` and `Order` share the same DB transaction, the audit row rolls back together if the command fails. That property is essential when audits must reflect **committed domain transitions**.

## 45. Domain events should be created only when a real transition occurs

Entity example:

```java
public boolean confirm() {
    if (status == OrderStatus.CONFIRMED) {
        return false;
    }
    if (status != OrderStatus.NEW) {
        throw new IllegalStateException(
            "Order cannot be confirmed"
        );
    }
    status = OrderStatus.CONFIRMED;
    return true;
}
```

Service:

```java
@Transactional
public void confirm(Long id) {
    PurchaseOrder order = findAuthorizedOrder(id);

    if (order.confirm()) {
        outbox.insert(
            OutboxMessage.orderConfirmed(order.getId())
        );
    }
}
```

Here the application service decides whether to emit an event based on **whether the transition occurred**, not whether the provider happened to issue a SQL UPDATE.

Note: if the API treats duplicate confirmation as an error rather than a no-op, the domain method should throw an exception; keep contracts consistent.

## 46. When domain logic spans multiple entities

Suppose confirming an Order must guarantee:

- Order is NEW.
- Inventory is sufficient.
- Coupon quota is not exhausted.
- Payment has not been double-captured.
- Tenant is authorized.
- Amount matches pricing policy.

This is not a problem for a callback on Order:

```java
@PostUpdate
private void validateEverything() { ... }
```

An application service is required to coordinate repositories, concurrency, DB constraints, and any distributed workflow.

A callback running mid-flush is a poor place to control lock ordering or transaction retries.

## 47. Controlling lock order in services

If reserving stock and confirming an Order require locking two entities:

```text
Transaction A: lock Order -> lock Product
Transaction B: lock Product -> lock Order
```

deadlocks can occur. With an explicit service, you can enforce a lock ordering rule such as:

```text
All workflows: lock Order first, lock Products in ascending ID order
```

or another consistently applied protocol.

If locks arise implicitly across callbacks, developers lose control of lock order and deadlocks become hard to trace.

## 48. Do not hide external calls in `PreUpdate`

Suppose a `@PreUpdate` checks a credit score from an external API. The callback can execute during flush while the transaction already holds database locks.

Result:

- The transaction waits on the network.
- Database connections and locks are held longer.
- Lock waits and timeouts increase.
- The provider may be synchronizing multiple entities.
- Network failures fail the transaction at an awkward stage.
- Retries can repeat side effects.

Well-structured workflows separate pre-checks, claims, and commits under explicit transaction policies. If external data must stay consistent with DB state, design distributed consistency rather than making network calls right before UPDATE.

## 49. `@EntityListeners` and dependency injection

Many applications want to inject Spring beans into JPA listeners. Integration support depends on the container, provider, and framework; do not assume every standard JPA listener is constructed by Spring with dependency injection like a `@Service`.

Even when injection works:

```java
public class AuditListener {
    // Inject service ...
}
```

**being able to inject** does not mean **business flows belong in callbacks**.

Dependency injection does not remove these limits:

- Pre-commit timing.
- Running inside flush.
- Bulk/native bypass.
- Transaction/rollback ambiguity.
- Hidden behavior.
- Poor test observability.

If a callback needs multiple services, that is a clear signal to consider moving the logic up to an application service.

## 50. Listeners must not hold per-request mutable state

Anti-pattern:

```java
public class OrderListener {

    private String currentActor;
    private Long lastOrderId;

    @PostPersist
    public void onPersist(PurchaseOrder order) {
        lastOrderId = order.getId();
    }
}
```

Providers/containers can reuse listener instances across operations and transactions. Shared mutable fields easily corrupt data across concurrent requests.

If actor or correlation data is needed:

- Pass it explicitly on application commands.
- Use request-scoped/application context with consistent lifecycles when justified.
- Do not assume thread-locals cross async boundaries.
- Never store request state in listener instance fields.
- For audit actors, consider Spring Data `AuditorAware` or another explicit mechanism.

## 51. Callback tracing should name the real event

If tracing is genuinely needed for debugging:

```java
public class OrderTraceListener {

    private static final Logger LOG =
        Logger.getLogger(OrderTraceListener.class.getName());

    @PrePersist
    public void prePersist(PurchaseOrder order) {
        LOG.fine("JpaPrePersist");
    }

    @PostPersist
    public void postPersist(PurchaseOrder order) {
        LOG.fine("JpaPostPersist");
    }

    @PreUpdate
    public void preUpdate(PurchaseOrder order) {
        LOG.fine("JpaPreUpdate");
    }

    @PostUpdate
    public void postUpdate(PurchaseOrder order) {
        LOG.fine("JpaPostUpdate");
    }
}
```

Log names should distinguish:

- `JpaPostUpdate`: persistence lifecycle event.
- `OrderConfirmed`: business transition.
- `OrderConfirmedCommitted`: event/outbox state secured by transaction.

Do not log "Payment succeeded" from PostUpdate without verifying payment capture and commit completion.

**Avoid logging sensitive data**, especially entire entity payloads or credentials.

## 52. Observability should start at the use-case boundary

A request with a correlation ID:

```text
requestId=abc123
command=ConfirmOrder
orderId=100
actorId=...
transactionOutcome=COMMITTED
outboxEventId=...
```

Application services or request middleware can emit structured logs/traces for:

- Command received.
- Authorization outcome.
- Domain transition.
- Transaction result.
- Outbox event ID.
- Failure category (validation, optimistic conflict, database, remote service).

Callbacks can provide supplementary tracing, yet **are not the observability center** of a business operation.

## 53. Metrics and callbacks: attach the right meaning

A metric incremented in `@PostPersist` measures PostPersist occurrences, **not necessarily committed Orders**. Transactions can roll back.

If you want a metric `orders_confirmed_total`:

- Define when a confirmation counts as committed.
- Avoid double counting on retries.
- Emit from committed business events or an outbox consumer with deduplication.
- Do not read `@PostUpdate` and treat every UPDATE as an order confirmation.

Conversely, a technical metric like `jpa_entity_update_callbacks_total` can help observe ORM behavior, provided it is named accurately.

## 54. Can auditing live in the database?

If requirements must cover **every write source**, you can use:

- Database triggers writing audit rows.
- Change Data Capture (CDC).
- Native DB auditing.
- A single write service maintaining a domain audit ledger.

Triggers/CDC also carry trade-offs:

- Do not automatically know full application actor/business reasons.
- SQL varies by DBMS.
- Require schema evolution and permission policies.
- CDC introduces lag, duplicates, or replay considerations.
- Need correlation with domain events.

The key is **enforcing at the layer dictated by requirements**, rather than assuming JPA callbacks always know every data change.

## 55. Outbox payloads and committed data

An outbox event:

```json
{
  "id": "3bf7...",
  "type": "OrderConfirmed",
  "aggregateId": "100",
  "payload": {
    "status": "CONFIRMED",
    "quantity": 3
  }
}
```

should reflect the domain transition decided by the service. On transaction rollback, the outbox record rolls back.

Keep in mind:

- Unique event IDs.
- Idempotent consumers.
- Never put secrets inside payloads.
- Payload schema versioning.
- Per-aggregate ordering if needed.
- Never emit events from entity callbacks while the business transition is incomplete.

An event named `OrderConfirmed` should be written only when domain rules confirmed the order underwent a permitted transition.

---

## 56. Testing strategy: verify business logic without the provider

When logic resides in domain methods:

```java
@Test
void cannotConfirmCancelledOrder() {
    PurchaseOrder order = cancelledOrder();

    assertThrows(
        IllegalStateException.class,
        order::confirm
    );
}
```

We can test invariants fast without an EntityManager or database.

If all rules live inside `@PreUpdate`, calling methods on entities in an ordinary unit test will not fire lifecycle callbacks. Testing the rule requires spinning up a persistence environment or invoking callback methods manually—and the latter **does not test real JPA invocation**.

**Separating domain rules from callbacks improves both test speed and reliability.**

## 57. Testing application services with explicit dependencies

Service example:

```java
public void confirm(Long id, Actor actor) {
    PurchaseOrder order = repository.getAuthorized(id, actor);
    order.confirm();
    outbox.insert(
        OutboxMessage.orderConfirmed(order.getId())
    );
}
```

Tests can verify:

- Repository was called with `actor`.
- Domain transition was valid.
- Outbox was written on success.
- Outbox was not written if domain validation failed.
- Idempotent cases behave deterministically.
- Remote inventory adapter was not called unexpectedly.

Because dependencies are injected explicitly, tests do not have to uncover hidden listeners in persistence configuration.

## 58. Integration tests for callbacks are still needed, with narrow scope

If `@PrePersist` sets timestamps, test:

1. Persist entity.
2. Flush/commit against a real database.
3. Reload in a fresh persistence context.
4. Verify `createdAt` is populated.
5. Verify type/precision matches the database.
6. Verify bulk paths have their own strategy if needed.
7. If using listeners, confirm annotations/mappings apply.

Do not turn callback tests into tests for the entire payment, email, or inventory workflow.

## 59. Testing rollback to see the difference

An integration test:

```java
EntityManager em = emf.createEntityManager();

try {
    em.getTransaction().begin();

    PurchaseOrder order =
        PurchaseOrder.newOrder(20L, 2);

    em.persist(order);
    em.flush(); // PostPersist may have already run.

    Long generatedId = order.getId();

    em.getTransaction().rollback();
    em.clear();

    // Uncommitted data will not exist as a successful insert.
} finally {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    em.close();
}
```

With a `RESOURCE_LOCAL` EntityManager, this is an illustrative skeleton needing fixtures/assertions when implemented. Tests must use proper DB/transaction setup and not assume callbacks only occur at `flush()` (IDENTITY can insert early).

The takeaway: **a callback that has already run can still roll back**.

## 60. Testing bulk paths to catch "callback gaps"

Tests should compare:

**Path A:** load managed entity, modify field, flush.

**Path B:** JPQL bulk UPDATE or JDBC UPDATE.

Verify:

- JPA callback milestones apply only under the managed lifecycle.
- Final DB rows match requirements across both paths.
- Version/`updatedAt`/audits are properly handled on both paths.
- Persistence context is refreshed/cleared when needed.
- Business invariants are not bypassed.

If a critical feature only works on Path A, either **prohibit Path B** or add enforcement in services/DB; never silently accept diverging behavior.

## 61. Testing concurrency, not just single-threaded callbacks

If business logic deducts inventory or limits quotas, write concurrency tests with two independent transactions:

```text
T1 reads stock=1
T2 reads stock=1
T1 reserves 1
T2 reserves 1
```

A PreUpdate callback checking `stock >= 0` does not prevent race conditions. Integration tests must verify:

- One reservation succeeds and the other is rejected or handled properly.
- The lock/CAS/version strategy works on the target DB.
- Failed transactions produce no bogus committed orders or events.
- Retries do not double-reserve or double-publish.

Use `CountDownLatch` or barriers to coordinate; avoid fixed `Thread.sleep()` delays.

## 62. Testing event delivery after a crash

If the requirement is "OrderConfirmed events are never lost when the JVM dies", callback unit tests cannot prove it.

You must test:

- Outbox row and Order change commit together.
- Crash after commit before publish: the row remains.
- Publisher retries on broker failure.
- Duplicate publishes can occur and the consumer deduplicates.
- No event exists from a rolled-back transaction.
- Delivery status updates safely.

These are integration/distributed-workflow tests, not unit tests of `@PostUpdate`.

---

## 63. Process for refactoring an existing business callback

If a legacy system hid business logic inside listeners, do not delete it blindly overnight. Follow a structured sequence:

1. **Inventory all callbacks with business impact** across entities, superclasses, listeners, and default XML.
2. **Document trigger paths**: persist, merge, dirty update, remove, cascade, bulk/native.
3. **List all side effects**: other DB writes, network, caches, events, logs, authorization.
4. **Classify**: local metadata, domain invariant, application orchestration, external delivery.
5. **Define explicitly named API/domain methods** for business transitions.
6. **Move orchestration into services** with clear transaction boundaries.
7. **Add tests** for business behavior, rollback, concurrent writes, and bulk bypass.
8. **Guard the transition period** so old callbacks and new services do not double-charge or double-emit when coexisting.
9. **Migrate write paths use case by use case**, monitoring metrics and errors.
10. **Remove old business callbacks** once all write paths are migrated and verified.
11. **Retain small callbacks** such as metadata or tracing if truly warranted.
12. **Document** ownership of auditing/events and versioning strategies.

Crucially, during migration, **never let both the old callback and new service perform the same side effect**. Feature flags, idempotency keys, or controlled cutovers may be required.

## 64. Warning signs demanding immediate refactoring

A callback showing these signs typically warrants re-evaluation:

- Injects multiple repositories or services.
- Calls brokers, email, payments, or HTTP APIs.
- Calls `EntityManager.find()` or runs queries inside the callback.
- Mutates associations or creates other entities.
- Relies on ThreadLocal/current user for authorization decisions.
- Reads/writes mutable singleton state.
- Implements custom retry and backoff logic.
- Executes multi-step business transitions.
- Throws domain exceptions only at commit time.
- Relies on execution order across multiple listeners.
- Triggers irreversible side effects.
- Manually increments `@Version`.
- Relies on listeners to guard bulk/native write paths.

Seeing one of these signs does not automatically prove the whole system is broken, yet it is a **symptom of hidden coupling and poor observability** needing explicit architectural justification.

## 65. When should callbacks be kept?

Cases worth considering keeping:

- Setting `createdAt` and `updatedAt` under a consistent JPA-managed policy.
- Populating simple default values on scalar fields of the entity.
- Normalizing a local field before insert/update.
- Computing `@Transient` derived view state in PostLoad when truly appropriate.
- Diagnostic lifecycle tracing without mistaking it for committed business events.

Even when kept, documentation should state clearly:

- Which callbacks are attached to entities, superclasses, or listeners.
- Which fields they mutate.
- Whether they run on bulk/native paths.
- What the clock/actor sources are.
- Whether they assume anything about rollback/commit.
- Which tests protect the behavior.

**A small, narrowly scoped, well-documented callback is not a dangerous "hidden" trick.**

## 66. Decision table for placing logic

| Kind of logic | Usually suitable place | Why |
|---|---|---|
| Default `createdAt` for JPA insert | PrePersist or auditing framework | Local, no domain decision needed |
| `updatedAt` on managed entity | PreUpdate/Spring Data auditing | Simple metadata; remember bulk bypass |
| Verify Order is NEW before confirm | Domain method | Clear invariant, testable without DB |
| Tenant/role authorization | Application service/security layer | Explicit actor/context available |
| Validate stock and reserve | Service + atomic DB update/lock | Multiple rows, needs concurrency control |
| Decrement promotion quota | Service + counter constraint/lock | Shared resource |
| Reliably publish `OrderConfirmed` | Transactional outbox | Post-commit, durable retries |
| Best-effort email | After-commit event/worker | Never before commit |
| Audit committed domain transitions | Service + audit entity/outbox | Matches business semantics |
| Audit all native/bulk writers | DB triggers/CDC/audit infrastructure | JPA callbacks do not cover them |
| Count HTTP commands | API/service metrics | Does not match SQL update count |
| Build transient display string on load | Getter/DTO or simple PostLoad | Side-effect free |
| Generate entity IDs | JPA `@GeneratedValue` or ID strategy | Do not hack inside PrePersist |
| Optimistic concurrency | `@Version` + DB/provider | Never increment version in callbacks |

## 67. "Can do" and "should do" are two different questions

A provider or framework might let you:

- Inject Spring services into listeners.
- Invoke an adapter from a callback.
- Persist extra metadata.
- Register non-standard Hibernate events.
- Execute callbacks from custom event hooks.

Yet technical capability does not replace design criteria:

- Is it testable?
- Is it rollback-safe?
- Is it idempotent?
- Does it run for every writer?
- Is domain intent visible at the use case?
- Are transactions and lock order controlled?
- Is production observability clear?
- Is it portable across providers and versions?

If the answer to core requirements is "no", moving the business operation out of the callback is usually the right choice.

---

## 68. Real-world scenario: payments

**Requirement:** charge once for a verified order.

Wrong if `@PostUpdate` charges automatically whenever `status == PAID`:

- The callback may run on another update while `status` stays PAID.
- The payment service is an external system.
- The DB can roll back after charging.
- Retries can double-charge.
- Bulk updates bypass the callback.

Explicit design:

```text
Receive PayOrderCommand(orderId, idempotencyKey)
  ↓
Authorize actor
  ↓
Validate Order state
  ↓
Create payment intent / outbox event
  ↓
Commit state transition
  ↓
Payment worker processes idempotently
  ↓
Handle success/failure event and update Order
```

Payment capture and order confirmation policies must be modeled explicitly in the domain and integration layer; never treat a single DB transaction as atomic with an external gateway.

## 69. Real-world scenario: auditing staff changing shipping addresses

**Requirement:** record who changed `shippingAddress`, from which value to which value, and why.

A `@PostUpdate` callback normally lacks:

- The actor from the command.
- The reason for the update.
- Which fields were permitted to change.
- Business approvals.
- Verified previous state.

An application service can do:

```java
@Transactional
public void changeShippingAddress(
        Long orderId,
        String newAddress,
        String reason,
        Actor actor) {

    PurchaseOrder order = findAuthorized(orderId, actor);

    String oldAddress = order.getShippingAddress();

    order.changeShippingAddress(newAddress);

    auditRepository.save(
        AddressChangedAudit.of(
            orderId,
            oldAddress,
            newAddress,
            actor.id(),
            reason
        )
    );
}
```

`AddressChangedAudit` and helper methods are illustrative domain abstractions. Audit data shares the same transaction and rolls back if the Order update rolls back.

For audits requiring immutability even against out-of-app UPDATEs, add matching DB/CDC protection.

## 70. Real-world scenario: cache invalidation

A listener:

```java
@PostUpdate
void invalidateCache() {
    redis.delete("order:" + id);
}
```

can evict the cache before the transaction commits. The next concurrent request repopulates the cache from stale DB state; then commit leaves the cache stale.

Post-commit invalidation improves timing yet still needs to consider:

- Process crash between commit and cache eviction.
- Lost event delivery.
- Multiple nodes/replicas.
- Cache key versioning.
- Eventual consistency policies.

Versioned cache keys, transactional outbox/CDC, or retryable invalidation policies can be used. Never treat PostUpdate as "cache now holds fresh data".

## 71. Real-world scenario: sending welcome emails

If welcome emails must be sent only for **committed** new users, do not put them in User's `@PostPersist`.

The application should:

1. Create the User via the registration use case.
2. Write `WelcomeEmailRequested` to the outbox in the same transaction.
3. Commit.
4. Worker sends the email with an idempotency key.
5. Record delivery status/retries if needed.

If user creation rolls back on a unique email constraint, the outbox row also rolls back; no erroneous welcome email is sent.

## 72. Real-world scenario: updating a search index

If the Order search index must reflect committed state:

- Do not use `@PostUpdate` as a commit signal.
- Bulk/native SQL can bypass callbacks.
- Synchronize via outbox/CDC with retries.
- Consumers must handle out-of-order and duplicate events.
- Search indexes are eventually consistent projections; define SLAs and repair flows.

Separating it from callbacks makes "not yet indexed" measurable and recoverable instead of hiding failures inside transaction flush.

---

## 73. Exercise 1: email in `@PostPersist`

A callback sends an "Order created" email on INSERT.

**Question:** Why is this wrong even though the callback runs after INSERT?

**Answer:** The transaction can roll back after INSERT. Emails do not roll back with the database. Use an outbox or after-commit process matching delivery requirements.

## 74. Exercise 2: PostUpdate and domain events

A listener emits `PaymentCaptured` on every `@PostUpdate` of the Payment entity.

**Question:** What is the problem?

**Answer:** PostUpdate does not guarantee the capture business transition occurred; metadata updates can also trigger it. The capture domain operation should emit the event deliberately with transaction-safe delivery.

## 75. Exercise 3: no-op setter

Service calls a setter with the exact same existing value. `@PreUpdate` does not run.

**Question:** Is this a provider bug?

**Answer:** Not necessarily. Without a database UPDATE because the entity is clean, update callbacks do not have to run simply because a setter ran.

## 76. Exercise 4: JPQL bulk update

A scheduled job executes:

```jpql
UPDATE PurchaseOrder o
SET o.status = 'CANCELLED'
WHERE o.status = 'NEW'
```

**Question:** Does each entity's `@PostUpdate` run?

**Answer:** Not under the per-entity lifecycle. If the business requires events, audits, or timestamps, design a dedicated bulk-safe policy or update managed entities individually when appropriate.

## 77. Exercise 5: soft delete

An application soft-deletes by setting `deletedAt` and flushing.

**Question:** Should business cleanup live in PostRemove?

**Answer:** No. This is an UPDATE, not a remove lifecycle. Invoke cleanup/domain transitions explicitly or create an outbox event.

## 78. Exercise 6: listener holding `EntityManager`

A `@PreUpdate` listener calls `EntityManager.find()` to inspect Product stock and deduct it.

**Question:** Why should this be avoided?

**Answer:** Querying/mutating other entities from lifecycle callbacks is non-portable, prone to reentrant flushes, and does not protect concurrency. Services with locking/CAS fit better.

## 79. Exercise 7: `@PostLoad` incrementing `viewCount`

Whenever an Order is loaded, a callback increments mapped `viewCount`.

**Question:** What are the consequences?

**Answer:** Read queries turn into writes; callbacks do not fire exactly once per HTTP view; persistence context, projections, and caches affect frequency. Use an explicit view-event/counter strategy.

## 80. Exercise 8: rollback after PostRemove

An Order is deleted, `@PostRemove` sends a "deleted" webhook, and then the transaction rolls back.

**Question:** What is the issue?

**Answer:** The webhook reports false state; PostRemove is not after commit. Use outbox/CDC/after-commit with appropriate delivery guarantees.

## 81. Exercise 9: callback in mapped superclass

A `@MappedSuperclass` contains `@PreUpdate` writing audits while the entity subclass has no annotations at all.

**Question:** Why do code reviewers easily miss it?

**Answer:** Callbacks can be inherited or configured via listeners/default metadata. Business dependencies should appear explicitly in the service/domain layer.

## 82. Exercise 10: safe refactoring

An older app had PostPersist both reserving inventory and publishing events; a new version moves these to the service, yet the old callback remains enabled.

**Question:** What is the risk?

**Answer:** Side effects execute twice. Refactoring requires controlled cutovers, idempotency, tests, and removing the old path before considering the new workflow stable.

## 83. Exercise 11: Spring `@TransactionalEventListener`

An `AFTER_COMMIT` listener sends a Kafka event.

**Question:** Is zero event loss guaranteed if the process crashes?

**Answer:** No. After-commit reduces the risk of pre-commit emission, yet creates no persisted delivery record. If durable delivery is required, consider a transactional outbox.

## 84. Exercise 12: auditing all write paths

The business requires every change, including JDBC/native SQL, to have history.

**Question:** Can you rely solely on JPA `@PostUpdate`?

**Answer:** No. JPA callbacks do not run on rows modified outside the managed entity lifecycle. Use DB auditing/CDC/triggers or funnel all writers through an enforced transactional audit protocol.

---

## 85. Callback review checklist

Before accepting a new callback, ask yourself:

**Purpose:**

- Does the callback serve persistence metadata or a business use case?
- If the callback were removed, would service code lose a critical business invariant?
- Does the callback emit domain-named events?
- Could the task be expressed more clearly as a domain method or application service?

**Impact:**

- Does it invoke `EntityManager`/Query, relationship traversal, network, or brokers?
- Does it modify other entities or `@Version`?
- Does it depend on actor, tenant, security context, or request data?
- Is there shared mutable state on a listener instance?
- Does it log sensitive information?

**Timing:**

- Does the logic require a successful commit?
- Will it behave properly if the callback runs at a late flush or early insert?
- Is rollback after a Post callback handled?
- Can it execute repeatedly due to cascades or retries?
- Does it assume every setter triggers an UPDATE?

**Write paths:**

- What about bulk JPQL/Criteria DML?
- What about native SQL, JDBC, migrations, and DB triggers?
- What about soft deletes and orphan removal?
- What about merging/detached entities?
- Are there other default or superclass listeners?

**Testing and operations:**

- Do domain rules have unit tests independent of the ORM?
- Are there integration tests for flush, commit, and rollback?
- Are there concurrency and idempotency tests?
- Is there visibility into which events committed and delivered?
- Are traces/metrics captured at the use-case boundary?
- Is there a recovery strategy if a listener or outbox worker fails?

## 86. Decision diagram for placing logic

```mermaid
flowchart TD
    A[Need to handle work when an entity changes] --> B{Is this local scalar metadata?}
    B -->|Yes| C[PrePersist / PreUpdate or auditing framework]
    B -->|No| D{Is this a domain invariant or transition?}
    D -->|Yes| E[Domain method + Application Service]
    D -->|No| F{Requires external side effect?}
    F -->|Yes| G{Must deliver reliably after commit?}
    G -->|Yes| H[Transactional outbox / CDC]
    G -->|No| I[Controlled best-effort after-commit]
    F -->|No| J[Choose service/DB audit/observability per requirement]
    C --> K[Test flush + rollback + bulk bypass]
    E --> L[Test domain + transaction + concurrency]
    H --> M[Test crash + retry + duplicate delivery]
    I --> M
    J --> L
```

## 87. Summary

Lifecycle callbacks are useful tools:

```java
@PrePersist
@PostPersist
@PreUpdate
@PostUpdate
@PreRemove
@PostRemove
@PostLoad
```

Yet **each callback provides only a persistence lifecycle milestone**, never the name of a business operation and never a transaction commit signal.

A reasonable callback:

```java
@PrePersist
private void initializeCreatedAt() {
    if (createdAt == null) {
        createdAt = Instant.now();
    }
}
```

A business flow should be invoked explicitly:

```java
@Transactional
public void confirmOrder(Long id, Actor actor) {
    PurchaseOrder order = findAuthorizedOrder(id, actor);
    order.confirm();
    outbox.insert(
        OutboxMessage.orderConfirmed(order.getId())
    );
}
```

**Principles to remember:**

1. **Keep callbacks small, local, and close to persistence concerns.** Timestamps/default scalar fields fit far better than payments, inventory, and event publishing.
2. **Do not confuse `PostPersist`/`PostUpdate`/`PostRemove` with after commit.** Any DB operation can roll back after the callback.
3. **Do not use callbacks as a domain workflow engine.** Important transitions must be visible in domain/application services.
4. **Do not rely on `EntityManager`/query/association mutations inside callbacks** for portable JPA behavior.
5. **Managed entity callbacks do not cover bulk JPQL, `CriteriaUpdate`/`Delete`, native SQL, or non-JPA database changes.**
6. **Dirty checking, flush, cascades, ID generation, and merge determine timing**, not setter lines or `save()`.
7. **Do not hide authorization, tenant, actor, or retry policies in listeners** when they belong at request/use-case boundaries.
8. **Do not manually increment `@Version` inside callbacks**; concurrency policies must be enforced consistently by provider/DB/services.
9. **Do not use `PostLoad` to trigger business side effects**, as loading is not equivalent to a user command.
10. **Use application services for orchestration and domain methods for invariants** for easier testing, reviewing, and ownership clarity.
11. **Use transactional outbox/CDC or appropriate delivery mechanisms** for side effects that must reflect committed data; after-commit hooks alone do not guarantee durable delivery.
12. **Observe business activity at use-case boundaries** with command names, outcomes, transaction results, event IDs, and correlation IDs; callback traces are merely supplementary technical telemetry.
13. **Refactor carefully to prevent duplicate side effects** when migrating logic out of legacy listeners into services.
14. **Test rollback, bulk bypass, concurrency, and crash/retry** against a real database and infrastructure, not just unit-testing callback methods.

Avoiding hidden business dependencies in callbacks **does not mean abandoning JPA callbacks altogether**. It means **putting the right responsibility in the right layer**: letting lifecycle callbacks handle small metadata, letting the domain model guard state rules, letting application services orchestrate transactions, and letting an outbox/integration layer handle external effects in a traceable, recoverable way.
