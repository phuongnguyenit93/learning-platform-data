# Avoiding Queries, Network Calls, or Recursive Mutations in Hibernate ORM Callbacks

## 1. A Small Callback Can Cause a Huge Bug

Suppose a sales application uses Spring Data JPA and Hibernate ORM. A developer wants to send a notification when an order is created and writes:

~~~java
@Entity
public class PurchaseOrder {
    @Id
    @GeneratedValue
    private Long id;

    @PostPersist
    void notifyCustomer() {
        emailGateway.sendOrderCreated(id);
    }
}
~~~

The idea sounds reasonable: once INSERT succeeds, send an email. However, **`@PostPersist` does not mean the transaction has committed**. Callbacks normally execute while Hibernate is synchronizing entities with the database; an error occurring after INSERT can still roll back the entire transaction.

Scenario:

~~~text
T1  Transaction begins
T2  Hibernate INSERTs order
T3  @PostPersist runs -> sends email "Order #101 created"
T4  Another INSERT violates a UNIQUE constraint
T5  Transaction rolls back
T6  User receives an email about non-existent Order #101
~~~

Three other categories of operations are also especially dangerous inside callbacks:

- **Querying the database via `EntityManager`/Repository**: can cause Hibernate to auto-flush while it is already flushing, leading to recursion, state errors, or queries reflecting an unexpected business point in time.
- **Making network calls or performing slow I/O**: forces the transaction to hold connections/locks longer and risk timeouts; side effects outside the DB do not roll back with the transaction.
- **Mutating entities/collections or calling `persist`, `save`, `remove` repeatedly**: can trigger recursive changes while Hibernate is processing its action queue and lifecycle callbacks.

This lesson belongs to the **Events and Extensions** chapter, focusing on the principle:

> JPA/Hibernate callbacks should perform only local, short, deterministic work without generating a chain of hard-to-control side effects. Business queries, transaction orchestration, and external system communication belong in another appropriate layer.

### Learning Objectives

After this lesson, you will be able to:

1. Identify lifecycle callbacks and their timing relative to INSERT/UPDATE/DELETE, flush, and commit.
2. Explain why `@PostPersist`, `@PostUpdate`, and `@PostRemove` do not mean after-commit.
3. Analyze risks when callbacks invoke Repositories, `EntityManager`, lazy associations, or queries.
4. Avoid recursion when callbacks execute `save`, `persist`, `remove`, `flush`, or self-triggering updates.
5. Distinguish safe local scalar state changes from relationship/collection mutations and external systems.
6. Choose among application services, domain events, `@TransactionalEventListener`, and transactional outboxes.
7. Understand consistency under rollbacks, optimistic locking, retries, and multi-node deployments.
8. Use callbacks for simple auditing when appropriate while recognizing their limits.
9. Test rollbacks, event emission, callback recursion, and SQL statement counts.
10. Design a system that never sends false notifications or writes corrupt auxiliary data just because a callback ran before commit.

Example context: Java 17+, Jakarta Persistence, Hibernate ORM 6.x, Spring Boot 3.x, Spring Data JPA, and PostgreSQL. Exact lifecycle timing or Hibernate event SPI details can vary by version/provider; examples rely on general JPA/Hibernate behavior and should be verified on your target runtime.

## 2. Distinguishing Entity Callbacks from Domain Events and Transaction Events

Three concepts with similar names yet distinct roles:

| Mechanism | Timing | Purpose | Guarantees Transaction Commit? |
|---|---|---|---|
| JPA entity lifecycle callback | When provider handles state transition/load/flush | Local manipulation of entity state, lightweight observability | No |
| Hibernate event listener/interceptor | Inside Hibernate's internal pipeline per event type | Deep ORM extension | Not by default |
| Domain/application event | When business code explicitly emits it | Expresses what occurred at the domain/application layer | Does not guarantee by itself |
| Spring `@TransactionalEventListener(AFTER_COMMIT)` | After the transaction bound to the event commits, if listener is registered and dispatched successfully | Post-commit work not requiring absolute durability | In-memory events are not durable |
| Transactional outbox | Writes event to DB within the same business transaction, delivers externally later | Reliable integration with queues/email/webhooks | Tolerates retries and preserves committed events by design |

**A lifecycle callback is not an event bus.** Callbacks are invoked by Hibernate/JPA while performing ORM work; they have no authority to decide when an order is truly finalized in business terms.

For example, an `Order` may be INSERTed inside a transaction, and then the entire transaction rolls back. Both `@PostPersist` and equivalent ORM listeners may have fired, yet the business fact "order successfully created" ultimately **never happened in a committed state**.

## 3. Key JPA Lifecycle Callbacks

Jakarta Persistence defines commonly used events:

| Annotation | Typical Meaning | Notes |
|---|---|---|
| `@PrePersist` | Before a new entity is persisted to the database | Can be called at persist or flush per provider; do not assume SQL ran |
| `@PostPersist` | After the INSERT operation for the entity | Transaction may not be committed yet |
| `@PreUpdate` | Before a generated UPDATE operation for the entity | Usually tied to dirty checking/flush; does not run for every entity just via `save` |
| `@PostUpdate` | After the entity UPDATE operation | Not after-commit |
| `@PreRemove` | Before removing the entity via ORM lifecycle | SQL may still be pending |
| `@PostRemove` | After the entity DELETE operation | Rollback can still occur |
| `@PostLoad` | After entity is loaded from persistence store or refreshed per lifecycle | Not necessarily re-invoked on every `find` |

Entity listeners can also be declared outside the entity class:

~~~java
@Entity
@EntityListeners(OrderLifecycleListener.class)
public class PurchaseOrder {
    @Id
    private Long id;

    @Column(name = "created_at")
    private Instant createdAt;

    @Column(name = "updated_at")
    private Instant updatedAt;
}
~~~

~~~java
public class OrderLifecycleListener {
    @PrePersist
    public void beforeInsert(PurchaseOrder order) {
        // Only perform appropriate local work.
    }

    @PostLoad
    public void afterLoad(PurchaseOrder order) {
        // Do not default to querying the whole graph.
    }
}
~~~

Entity callback methods inside the entity itself normally take no parameters; listener methods normally accept the appropriately typed entity object. Every lifecycle annotation follows JPA signature/accessibility rules; do not invent arbitrary overloads expecting the provider to call them.

### 3.1. Callbacks Are Not Proactive CRUD APIs

Normally the application service calls:

~~~java
entityManager.persist(order);
order.markPaid();
entityManager.remove(order);
~~~

Hibernate decides which callbacks match the lifecycle and when they execute while processing operations. Applications should not manually call methods annotated `@PreUpdate` to "force an update."

### 3.2. Not Every Java Change Produces `@PreUpdate`

If an entity is not dirty, Hibernate may emit no UPDATE and therefore not invoke `@PreUpdate`/`@PostUpdate`. Simply calling `repository.save(order)` does not guarantee an UPDATE occurs.

Similarly, an HQL bulk UPDATE or native SQL UPDATE does not pass through each managed entity's update lifecycle in the same way as dirty checking. This directly affects auditing designs that depend on callbacks.

### 3.3. `@PostLoad` Can Occur Across Multiple Read Paths

`@PostLoad` can run after the provider loads an entity from the database, second-level cache, or refresh per lifecycle. It does not necessarily run every time the entity is accessed: the persistence context identity map can return an already managed instance immediately.

Therefore, never use `@PostLoad` for an action assumed to "run once per request" or as an authorization hook for every read.

## 4. Callbacks Happen Inside the ORM Lifecycle, Not at the Commit Boundary

A simple transaction:

~~~mermaid
sequenceDiagram
    participant A as Application service
    participant H as Hibernate/EntityManager
    participant DB as Database
    participant X as External system
    A->>H: persist(order)
    H->>H: @PrePersist per lifecycle
    A->>H: flush / auto-flush / commit flow
    H->>DB: INSERT order
    DB-->>H: INSERT succeeds
    H->>H: @PostPersist
    Note over H,X: Callback is not commit boundary
    A->>H: Second operation
    H->>DB: Another UPDATE/INSERT
    DB-->>H: Constraint error
    A->>DB: ROLLBACK
    Note over X: If email already sent in callback, cannot roll back email
~~~

The actual sequence of `@PrePersist` and INSERT can vary by generator and flush timing. What stays constant is: **callbacks execute within the persistence cycle, not as certification that the entire transaction succeeded**.

### 4.1. Flush Differs from Commit

~~~java
@Transactional
public void placeOrder() {
    repository.saveAndFlush(order);
    // @PostPersist may already have run.

    throw new IllegalStateException("Business cancellation");
}
~~~

Under standard Spring `@Transactional` configuration, an unchecked exception rolls back the transaction. Calling `flush` via `saveAndFlush` only pushes pending SQL to the database inside the transaction; it does not commit the outer transaction.

### 4.2. `@PostUpdate` Is Also Not After-Commit

Suppose `@PostUpdate` triggers an external payment capture:

~~~java
@PostUpdate
void notifyPaid() {
    paymentClient.capturePayment(id);
}
~~~

A successful UPDATE at flush does not guarantee the transaction will commit. Moreover, `@PostUpdate` can fire for updates unrelated to payment status, such as editing notes. When a callback lacks awareness of the specific **business transition**, it can send unwanted duplicate payment requests.

### 4.3. `@PostRemove` Does Not Mean Permanent Deletion

A `@PostRemove` sending HTTP DELETE to another service can succeed, followed by a database transaction rollback leaving the entity alive in the DB. Creating distributed side effects before commit like this causes state divergence across systems.

## 5. Portability Rules for JPA Lifecycle Callbacks

Under the JPA model, callbacks serve lightweight operations on the entity itself. For applications needing portability, **do not invoke `EntityManager` or `Query` operations, access other entities, or modify relationships in the same persistence context from a lifecycle callback**. Callbacks may modify **non-relationship state** of the entity itself when appropriate.

This is not merely performance advice. The provider may be in a flush or materialization phase not designed to be re-entered by nested ORM operations.

### 5.1. Quick Decision Table

| Action Desired in Callback | Suitability | Reason |
|---|---|---|
| Assign `createdAt` if unset | Usually suitable in `@PrePersist` | Local scalar mutation |
| Normalize a string code via pure function | Can be suitable | No access to other persistence state |
| Assign `updatedAt` before UPDATE | Usually suitable if tested on provider | Scalar state on the entity itself |
| Check local invariant without DB | Can be suitable | No I/O issued |
| Compute transient display label from scalar fields | Can be suitable in `@PostLoad` | Local and touches no associations |
| Call `repository.findById()`/`existsBy...` | Avoid | Query/`EntityManager` inside lifecycle callback |
| Call `entityManager.flush()` | Strictly avoid | Flush reentrancy/recursive flush |
| Call `repository.save(otherEntity)` | Avoid | Mutates persistence context mid-lifecycle |
| Add/remove `@OneToMany` elements | Avoid | Cascades, orphans, action queue may shift unexpectedly |
| Touch lazy collection to compute sum | Avoid | Can emit SQL during load/flush |
| Send HTTP/email/Kafka inside callback | Avoid | Network outside transaction, non-rollbackable |
| Write files, run shell commands, sleep/retry | Avoid | Latency, locks, non-transactional side effects |
| Read `SecurityContext`/`RequestContext` deep inside entity | Avoid | Coupling to thread/request, unstable under async |

"Can be suitable" still requires checking business semantics, callback timing, and field types. For example, updating timestamps in `@PreUpdate` is a common pattern, yet never use callbacks to restructure an association graph while Hibernate is flushing.

## 6. How Dangerous Is Querying Inside a Callback?

An incorrect example:

~~~java
public class OrderLifecycleListener {
    @PersistenceContext
    private EntityManager em;

    @PreUpdate
    public void beforeUpdate(PurchaseOrder order) {
        Long count = em.createQuery("""
            select count(o)
            from PurchaseOrder o
            where o.customer.id = :customerId
            """, Long.class)
            .setParameter("customerId", order.getCustomerId())
            .getSingleResult();

        order.setCustomerOrderCount(count);
    }
}
~~~

The getters/setters and `EntityManager` injection above only illustrate the anti-pattern; default JPA listeners also have dependency injection constraints depending on the integration environment. Never apply this code to production.

### 6.1. The Reentrant Flush Problem

A scenario:

~~~text
Service modifies Order
  -> Hibernate begins flush
     -> Invokes @PreUpdate(Order)
        -> Callback runs SELECT via EntityManager
           -> AUTO flush inspects pending changes
              -> Risk of triggering nested flush/processing
                 -> Exception, unspecified behavior, or recursion
~~~

Providers may block reentrant flushes or defer work differently; no single exception is guaranteed across every Hibernate version. What to avoid is **running queries during a phase where the ORM is processing incomplete changes**.

### 6.2. Queries Can Observe Unexpected State

An entity being flushed may have been dirty-checked while SQL has not yet finished executing. Having a callback query order counts/aggregates and assume "the database already sees every change" is a dangerous assumption. Action queue order, cascades, and transaction isolation affect results.

### 6.3. Callbacks Run Very Frequently

If a batch updates 10,000 `Order`s, `@PreUpdate` can run for many entities. One SELECT per callback turns an expected handful of statements into thousands of SELECTs:

~~~text
10,000 Order updates
  + 10,000 callbacks
  + 10,000 SELECT count(...)
~~~

Even without recursion, this is an N+1 pattern overloading the database and prolonging transactions.

### 6.4. Uniqueness Queries in Callbacks Do Not Prevent Races

Wrong:

~~~java
@PrePersist
void checkEmail() {
    if (customerRepository.existsByEmail(email)) {
        throw new IllegalArgumentException("Email already exists");
    }
}
~~~

Two transactions can simultaneously see the email does not exist and both INSERT. Only a database `UNIQUE` constraint guarantees uniqueness across all writers. Business validation can run in the service for early user messages, while the DB constraint remains mandatory.

### 6.5. Queries in Callbacks Also Cause Architectural Coupling

Entity lifecycles run when Hibernate loads/flushes across many paths: REST, batch jobs, imports, tests, scheduled jobs. If a callback assumes an HTTP request/user context or repository bean is always available, a headless batch job still gets dragged into that logic.

**Move business queries to application services or repository methods called at explicit moments.**

## 7. Lazy Loading in `@PostLoad` Can Also Trigger Hidden Queries

A seemingly harmless listener:

~~~java
@PostLoad
void afterLoad() {
    this.itemCount = items.size();
}
~~~

If `items` is a `LAZY` collection not eagerly fetched, calling `size()` can make Hibernate query the collection or perform special work depending on mapping/extra-lazy. If a page loads 100 `Order`s, `@PostLoad` can trigger hundreds of queries.

### 7.1. Why Is `@PostLoad` Especially Sensitive?

`@PostLoad` executes while the ORM hydrates the entity. When a callback accesses an uninitialized association, it triggers extra loading mid-load. If the related entity also has a `@PostLoad` reading back across the association, callbacks can chain unexpectedly.

Example:

~~~text
Load Order #101
  -> @PostLoad(Order) reads customer.getOrders()
     -> Load Customer / Orders
        -> @PostLoad(Customer) reads Orders partially
           -> More queries/callbacks...
~~~

Providers have identity maps/proxies to avoid some reference cycles, yet **callbacks must never be designed as graph traversal mechanisms**.

### 7.2. Derived Transient Fields from Local Scalars

A lightweight, relatively safe case:

~~~java
@Transient
private String displayReference;

@PostLoad
void computeReference() {
    displayReference = orderCode == null
        ? "(no code)"
        : orderCode.strip();
}
~~~

This uses only the local scalar `orderCode` already on the entity, issuing no queries and touching no lazy associations. Still, consider whether `displayReference` should simply be a computed getter instead of caching into a transient field; if `orderCode` changes after load, the transient field can go stale.

### 7.3. Never Use `@PostLoad` for Access Control Checks

Checking authorization in `@PostLoad` has several flaws:

- May not run when the entity is already in L1.
- Can run outside HTTP requests when batch jobs load entities.
- Does not cover bulk native SQL or DTO projections.
- Risks loading data before permissions are verified.

Access permissions should be enforced in service/repository queries or appropriate database policies, not left to an entity callback.

## 8. Mutating Entities in Callbacks: Which Cases Are Safe?

JPA allows callbacks to modify **non-relationship state of the entity itself** within appropriate limits. A common example is creation/update timestamps:

~~~java
@MappedSuperclass
public abstract class AuditedEntity {
    @Column(name = "created_at", nullable = false,
            updatable = false)
    private Instant createdAt;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    @PrePersist
    protected void beforeInsert() {
        Instant now = Instant.now();
        if (createdAt == null) {
            createdAt = now;
        }
        updatedAt = now;
    }

    @PreUpdate
    protected void beforeUpdate() {
        updatedAt = Instant.now();
    }
}
~~~

This is a **local** callback: no repository, no `EntityManager`, no network, no collection mutation. Similar functionality can be backed by Spring Data auditing or Hibernate timestamp annotations; pick one mechanism to avoid conflicts.

### 8.1. `@PreUpdate` Only Runs on Real Updates

Do not assume `@PreUpdate` runs every time a POST/PATCH endpoint passes through a service. If Hibernate issues no UPDATE because the entity is not dirty, `@PreUpdate` may not run. To record a business event like "user viewed order" even when the entity did not change, do not rely on `@PreUpdate`.

### 8.2. Changes in `@PreUpdate` Depend on Flush Processing

In many cases Hibernate captures state for UPDATE after the callback and includes scalar changes in the SQL. Yet behavior with actions like changing IDs, changing relationships, mutating collections, or editing fields after dirty checking has started is complex. Use callbacks only for simple scalars and write integration tests verifying actual values in the DB.

### 8.3. Never Mutate `id` or `version` Fields Arbitrarily

~~~java
@PreUpdate
void beforeUpdate() {
    this.id = generateAnotherId(); // Wrong: identity must not change arbitrarily.
    this.version++;                 // Wrong: provider manages @Version.
}
~~~

ID is the persistent object identity; version serves optimistic locking. Altering them inside a callback can break the identity map, SQL `WHERE version`, and the concurrency protocol.

### 8.4. Do Not Turn Callbacks into Places Enforcing DB-Dependent Invariants

If total amount must equal the sum of `OrderItem`s, a `@PreUpdate` callback reading all items to recalculate can trigger collection loading and state mutation during flush. A clearer way is a domain method inside the transaction:

~~~java
@Transactional
public void changeQuantity(Long orderId, Long itemId, int quantity) {
    PurchaseOrder order = repository.findById(orderId)
        .orElseThrow();
    order.changeItemQuantity(itemId, quantity);
    order.recalculateTotal();
}
~~~

If the collection is large, computation can use appropriate queries/projections **before** flush or DB mechanisms. Either way, invariants should be verified at the application/DB level, not hidden inside callbacks.

## 9. Recursion When Callbacks Call `save`, `flush`, or `persist`

An anti-pattern:

~~~java
@PostUpdate
void updateAudit() {
    auditRepository.save(
        new AuditLog("ORDER_UPDATED", id));
}
~~~

If the listener runs during flush, `auditRepository.save()` can mutate the action queue while Hibernate is iterating the action queue. Depending on transactions/cascades/generators, it can generate unexpected SQL or cause reentrancy.

Worse:

~~~java
@PostUpdate
void afterUpdate() {
    this.lastProcessedAt = Instant.now();
    orderRepository.saveAndFlush(this);
}
~~~

The consequence can be:

~~~text
Flush
  -> UPDATE Order
     -> @PostUpdate
        -> modifies Order
        -> saveAndFlush
           -> Flush
              -> UPDATE Order
                 -> @PostUpdate
                    -> ...
~~~

There is no guarantee Hibernate will let the loop run until stack overflow; it may throw an internal flush/session state exception sooner. Still, the code created a **recursive dependency between the callback and the mechanism invoking the callback**.

### 9.1. Never Call `EntityManager.flush` Inside a Callback

~~~java
@PreUpdate
void beforeUpdate() {
    entityManager.flush(); // Do not do this.
}
~~~

Calling `flush` while Hibernate is already flushing can cause internal state errors. Nor does it solve "wanting the latest data," because the callback is in the wrong phase to control flush boundaries.

### 9.2. Persisting Another Entity Is Also Dangerous

~~~java
@PostPersist
void afterInsert() {
    entityManager.persist(new Notification(...));
}
~~~

Even if one Hibernate version happens to allow scheduling certain changes into the context, the application becomes tied to non-portable behavior and unpredictable action-queue/cascade ordering. When business rules require a `Notification` row, **create both `Order` and `Notification` in the application service before commit**, not inside a callback.

### 9.3. Adding a Boolean `recursionGuard` Does Not Fix the Root Cause

~~~java
private boolean inCallback;

@PostUpdate
void afterUpdate() {
    if (inCallback) return;
    inCallback = true;
    repository.saveAndFlush(this);
}
~~~

A temporary flag merely masks a specific loop; flush reentrancy, transaction boundaries, and detached/object lifecycles remain broken. Moreover, entities can be hydrated/serialized across contexts, leaving the guard with unreliable semantics. **Fix where the side effect runs**, rather than adding a guard flag.

## 10. Mutating Relationships and Collections Inside Callbacks

Suppose `Order` has:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderItem> items = new ArrayList<>();
~~~

A callback:

~~~java
@PreUpdate
void normalizeItems() {
    items.removeIf(item -> item.getQuantity() <= 0);
}
~~~

modifies the collection at a time when Hibernate may already have prepared snapshots, dirty collection actions, cascades, and orphan deletions. It is no longer merely adjusting a scalar on the entity itself.

### 10.1. Cascade Risks

Adding a new `OrderItem` inside a callback can require cascade PERSIST, generated ID assignment, owning-side FK maintenance, INSERT ordering, and re-running dirty checking. Do not rely on Hibernate fully detecting a newly modified association once the flush pipeline is already underway.

### 10.2. `orphanRemoval` Risks

Removing an element from a collection inside a callback can cause Hibernate to schedule unexpected DELETEs. If the callback was only meant to "normalize state before saving," a small bug can delete real rows.

### 10.3. Right Approach: Domain Method Before Flush

~~~java
@Transactional
public void removeInvalidItems(Long orderId) {
    PurchaseOrder order = orderRepository.findById(orderId)
        .orElseThrow();

    order.removeInvalidItems();
    order.recalculateTotal();
    // Hibernate handles collection changes at flush after service mutation.
}
~~~

`removeInvalidItems` must maintain the owning side of the relationship and invariants properly. Calling it in the service before flush makes mutation timing explicit and directly testable.

### 10.4. Watch Out for Callbacks on Both Parent and Child

If both `PurchaseOrder` and `OrderItem` have `@PrePersist`/`@PreUpdate` and each callback modifies the other entity, cascade-saving the graph can produce unpredictable side-effect ordering. Design the aggregate root to coordinate changes, avoiding bidirectional callback dependencies.

## 11. Why Is Sending HTTP, Email, or Broker Messages Inside Callbacks Unsafe?

Consider:

~~~java
@PostPersist
void sendWelcomeEmail() {
    emailClient.send(...);
}
~~~

There are at least five independent risk categories.

### 11.1. Side Effects Do Not Roll Back with the Database

A database rollback cannot recall a sent email, undo an HTTP request that already arrived, or retract a message from a broker. Especially for payments/fulfillment, the outcome can cause business disputes.

### 11.2. Network Calls Hold Transactions Open

While waiting 2 seconds on HTTP, the DB transaction may be holding a connection, row locks, or a snapshot. When an external service slows down:

- The DB connection pool stays occupied longer.
- Other transactions may block waiting on locks.
- Response latency climbs.
- Deadlocks/timeouts and retries become hard to analyze.

Because callbacks sit deep inside ORM internals, readers of the service do not directly see the network call, making performance hard to diagnose.

### 11.3. Retries Cause Duplicate Sends

If a transaction hits a deadlock/optimistic conflict and the application retries, the callback can run multiple times. A payment capture webhook without an idempotency key could execute twice.

### 11.4. Network Exceptions Can Unintentionally Roll Back Transactions

An HTTP timeout inside `@PreUpdate` or `@PostPersist` throwing an unchecked exception can roll back the transaction. When business only wanted a notification, network glitches should not always abort the primary transaction.

Conversely, catching and swallowing exceptions commits the order while silently dropping the notification with no retry mechanism. Neither direction operates cleanly without an explicit contract.

### 11.5. Callbacks Also Run During Batches/Imports

An import job of 100,000 `Order`s can accidentally fire 100,000 HTTP calls inside the same batch transaction. This slows the job, strains the network, and triggers side effects before the full import even commits.

## 12. Tasks Suitable for Callbacks

Callbacks remain valuable within the right boundaries.

### 12.1. Assigning `createdAt` and `updatedAt`

~~~java
@PrePersist
void onCreate() {
    Instant now = Instant.now();
    if (createdAt == null) createdAt = now;
    updatedAt = now;
}

@PreUpdate
void onUpdate() {
    updatedAt = Instant.now();
}
~~~

No I/O, no queries, and no association mutations. If time must be testable via `Clock`, consider assigning in the service or using provider-aware auditing instead of calling the system clock directly inside the entity.

### 12.2. Local Scalar Normalization

~~~java
@PrePersist
@PreUpdate
void normalizeCode() {
    if (externalCode != null) {
        externalCode = externalCode.strip().toUpperCase(Locale.ROOT);
    }
}
~~~

Normalization should be deterministic and independent of external services. Still, if normalization affects unique keys or comparison semantics, DB constraints and input validation must stay consistent.

### 12.3. Local Invariant Checks

~~~java
@PrePersist
@PreUpdate
void assertValidLocalState() {
    if (totalAmount == null || totalAmount.signum() < 0) {
        throw new IllegalStateException(
            "totalAmount must be non-negative");
    }
}
~~~

This is DB-free validation; callbacks can act as an extra guard layer. However, final error reporting depends on transaction/exception translation. Express invariants in domain methods/services, plus DB `CHECK` constraints if all writers must comply.

### 12.4. Derived Transient Scalars After Load

~~~java
@PostLoad
void buildDisplayCode() {
    displayCode = code == null ? "" : code.strip();
}
~~~

Relying only on already loaded scalars has tiny cost. If `displayCode` depends on collections/associations, compute it in DTO projections or services instead of triggering lazy queries.

## 13. What Not to Put in Callbacks: Transactions and Access Control

### 13.1. Do Not Open a New Transaction from an Entity Callback

~~~java
@PostUpdate
void afterUpdate() {
    auditService.saveInNewTransaction(...);
}
~~~

Even if a Spring bean were injected and the method used `REQUIRES_NEW`, the new transaction could commit the audit row **before the main transaction finishes**. If the main transaction rolls back, the audit has committed for a change that never existed.

`REQUIRES_NEW` does not turn a callback into after-commit; it merely splits transactions while the event still fires too early.

### 13.2. Do Not Rely on `SecurityContext` Inside Entity Listeners

A callback reading:

~~~java
SecurityContextHolder.getContext()
    .getAuthentication().getName();
~~~

may find no principal when batch jobs, schedulers, async workers, or migrations perform writes. Entities also become coupled to Spring Security infrastructure.

If `createdBy`/`updatedBy` are needed, consider Spring Data auditing with an `AuditorAware` having clear system-actor policies, or pass the actor from the application service. Never assume every persistence operation has an HTTP user.

### 13.3. Do Not Catch Network Exceptions and Call Flush Again

If a callback caused a Hibernate/JDBC transaction failure, attempting recovery via `repository.saveAndFlush` or `EntityManager.clear` inside the callback is not a safe rollback strategy. Let exceptions propagate to the transaction boundary; retries must start in a new transaction when appropriate.

## 14. Solution 1: Orchestrate Completely in the Application Service

For a use case creating an `Order` and a `Notification` row in **the same DB transaction**, no callback is needed:

~~~java
@Service
public class OrderService {
    private final PurchaseOrderRepository orders;
    private final NotificationRepository notifications;

    public OrderService(
            PurchaseOrderRepository orders,
            NotificationRepository notifications) {
        this.orders = orders;
        this.notifications = notifications;
    }

    @Transactional
    public Long placeOrder(CreateOrderCommand cmd) {
        PurchaseOrder order = PurchaseOrder.create(cmd);
        PurchaseOrder saved = orders.save(order);

        Notification notice = Notification.pendingOrderCreated(
            saved.getId(),
            cmd.customerId()
        );
        notifications.save(notice);

        return saved.getId();
    }
}
~~~

The command/entity/helper classes are illustrative domain skeletons, not built-in Spring APIs.

Advantages:

- Both repositories participate in the same transaction by default.
- The reason for creating `Notification` is explicit at the use case.
- No nested `EntityManager`/queries inside callbacks.
- If the transaction rolls back, both `Order` and `Notification` DB rows roll back.
- Easy to test permissions and business state.

### 14.1. A Notification Row Differs from Sending an Actual Email

The code above inserts a database record, **without sending an email yet**. A separate worker can read `Notification` after commit and contact the email provider. That separation is essential for reliable side effects.

### 14.2. Cases Where Callbacks Are a Poor Choice

A `PurchaseOrder` entity might be persisted by many different use cases: manual ordering, historical import, migration, data recovery, or draft creation. Not every case should send an email. The application service knows the business context and chooses when to create a notification; `@PostPersist` cannot distinguish all intents.

## 15. Solution 2: Domain Events + Spring Transaction Events After Commit

For lightweight tasks, events can be emitted in the application service and handled after commit via Spring:

~~~java
public record OrderPlacedEvent(
    Long orderId,
    Long tenantId,
    String eventId
) {}
~~~

~~~java
@Service
public class PlaceOrderService {
    private final PurchaseOrderRepository orders;
    private final ApplicationEventPublisher events;

    public PlaceOrderService(
            PurchaseOrderRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public Long place(CreateOrderCommand command, Long tenantId) {
        PurchaseOrder order = PurchaseOrder.create(command, tenantId);
        PurchaseOrder saved = orders.save(order);

        events.publishEvent(new OrderPlacedEvent(
            saved.getId(),
            tenantId,
            UUID.randomUUID().toString()
        ));
        return saved.getId();
    }
}
~~~

Listener:

~~~java
@Component
public class OrderPlacedListener {
    private final EmailGateway emailGateway;

    public OrderPlacedListener(EmailGateway emailGateway) {
        this.emailGateway = emailGateway;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void afterCommit(OrderPlacedEvent event) {
        emailGateway.sendOrderConfirmation(
            event.orderId(),
            event.eventId()
        );
    }
}
~~~

Other classes/interfaces must be imported/implemented per your project. The code illustrates separating **when domain state changes** from **when out-of-DB tasks execute**.

### 15.1. What Does `AFTER_COMMIT` Solve?

If the transaction rolls back, listeners registered for `AFTER_COMMIT` do not execute as if commit succeeded. When the transaction commits, the listener can be invoked afterward.

This solves emails being sent from `@PostPersist` **before knowing whether the transaction succeeded**.

### 15.2. Yet `AFTER_COMMIT` Is Not Durable

A risk:

~~~text
T1  Order COMMIT succeeds
T2  JVM process crashes right before listener sends email
T3  Order exists in DB
T4  No in-memory event remains to retry
~~~

In-memory Spring application events are not themselves a durable message queue. Events can be lost if the process crashes, the listener never runs, or network errors occur without retry/dedup.

Therefore, `@TransactionalEventListener(AFTER_COMMIT)` suits post-commit work where occasional loss is acceptable or recoverable via reconciliation from the data source. For mandatory payment/fulfillment notifications, a transactional outbox is a stronger option.

### 15.3. Events Only Dispatch When an Appropriate Transaction Exists

By default, `@TransactionalEventListener` typically does not execute when no transaction is active, unless `fallbackExecution` is enabled. If a service accidentally bypasses the Spring `@Transactional` proxy (self-invocation), event behavior can differ.

Test event dispatch under your project's exact transaction configuration. Never enable `fallbackExecution` just to force events to "always run" if doing so breaks `AFTER_COMMIT` semantics.

### 15.4. `AFTER_COMMIT` and DB Writes Need a New Transaction

In Spring's `AFTER_COMMIT` callback phase, transaction resources may still be bound during transaction completion. If a listener needs to write a new DB row, **never assume that write will commit inside the old completed transaction**.

You can call a separate service with `@Transactional(propagation = REQUIRES_NEW)` when a new transaction is genuinely needed. Yet if the goal is ensuring a DB task is never lost between commit and handler, write an outbox record **inside the initial business transaction**, instead of deferring an important write to `AFTER_COMMIT`.

### 15.5. Synchronous or Asynchronous Listeners?

`@TransactionalEventListener` does not automatically mean a background thread executes it. Dispatch depends on the Spring event multicaster, `@Async`, and executor configuration. If a handler makes a synchronous HTTP call after commit, the response can still stall or handler exceptions can surface to the service caller depending on dispatch/error handling, even though the DB already committed.

If using `@Async`, understand the new thread lacks the old thread's `EntityManager`/transaction/request context. Events should carry minimal immutable data (ID, tenant, `eventId`), never managed entities or lazy proxies.

## 16. Solution 3: Transactional Outbox for Reliable Integration

When sending Kafka messages, webhooks, emails, or calling another service **must not be lost after transaction commit**, the outbox is an essential pattern.

Idea:

1. Within the same DB transaction, write the business mutation and an **outbox event row**.
2. Commit both atomically.
3. A separate worker reads committed outbox rows.
4. The worker sends the message/network call outside the business transaction.
5. On failure, retry; consumers/gateways must support idempotency.

~~~mermaid
flowchart TD
    A[Application service @Transactional] --> B[UPDATE/INSERT Order]
    B --> C[INSERT outbox_event]
    C --> D{Commit transaction?}
    D -->|Rollback| E[Neither Order nor outbox event committed]
    D -->|Success| F[(Database: Order + Outbox)]
    F --> G[Outbox publisher worker]
    G --> H[Email / Kafka / HTTP]
    H --> I{Destination outcome?}
    I -->|Success| J[Mark SENT in new transaction]
    I -->|Failure| K[Retry with backoff]
    K --> G
~~~

An outbox does not turn a database transaction and a message broker into an atomic distributed transaction. It turns the problem into more reliable **at-least-once delivery** with retries and deduplication.

### 16.1. Illustrative PostgreSQL Schema

~~~sql
CREATE TABLE outbox_events (
    id UUID PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    aggregate_type VARCHAR(80) NOT NULL,
    aggregate_id BIGINT NOT NULL,
    event_type VARCHAR(120) NOT NULL,
    payload_json TEXT NOT NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'READY',
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    claimed_by VARCHAR(80),
    claimed_until TIMESTAMPTZ,
    CONSTRAINT ck_outbox_status
      CHECK (status IN ('READY', 'CLAIMED', 'SENT', 'DEAD'))
);

CREATE INDEX idx_outbox_ready
ON outbox_events(status, next_attempt_at, occurred_at);
~~~

In production, the schema may add partitioning, retry metadata, retention, and unique business event constraints. `payload_json` uses `TEXT` to illustrate portable mapping; PostgreSQL `JSONB` can be used with appropriate Hibernate/JDBC mapping.

### 16.2. Outbox Entity

~~~java
@Entity
@Table(name = "outbox_events")
public class OutboxEvent {
    @Id
    private UUID id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "aggregate_type", nullable = false)
    private String aggregateType;

    @Column(name = "aggregate_id", nullable = false)
    private Long aggregateId;

    @Column(name = "event_type", nullable = false)
    private String eventType;

    @Column(name = "payload_json", nullable = false)
    private String payloadJson;

    @Column(nullable = false)
    private String status;

    @Column(name = "occurred_at", nullable = false)
    private Instant occurredAt;

    protected OutboxEvent() {}

    public static OutboxEvent orderPlaced(
            UUID eventId, Long tenantId, Long orderId,
            String payloadJson) {
        OutboxEvent out = new OutboxEvent();
        out.id = eventId;
        out.tenantId = tenantId;
        out.aggregateType = "PurchaseOrder";
        out.aggregateId = orderId;
        out.eventType = "OrderPlaced";
        out.payloadJson = payloadJson;
        out.status = "READY";
        out.occurredAt = Instant.now();
        return out;
    }
}
~~~

`repository.save(outbox)` in the shared transaction is not a callback. DB-defaulted fields like `attempt_count`/`next_attempt_at` can be omitted on insert if mapping writes only declared fields; when needing to read them via the entity, add explicit mapping/generated-value handling.

### 16.3. Service Writing Business State and Event in One Transaction

~~~java
@Service
public class PlaceOrderService {
    private final PurchaseOrderRepository orders;
    private final OutboxRepository outbox;
    private final ObjectMapper json;

    public PlaceOrderService(
            PurchaseOrderRepository orders,
            OutboxRepository outbox,
            ObjectMapper json) {
        this.orders = orders;
        this.outbox = outbox;
        this.json = json;
    }

    @Transactional
    public Long place(CreateOrderCommand command, Long tenantId) {
        PurchaseOrder order = PurchaseOrder.create(command, tenantId);
        PurchaseOrder saved = orders.save(order);

        UUID eventId = UUID.randomUUID();
        String payload = serializePayload(
            json, saved.getId(), tenantId, eventId);

        outbox.save(OutboxEvent.orderPlaced(
            eventId, tenantId, saved.getId(), payload
        ));

        return saved.getId();
    }
}
~~~

`serializePayload` is an application helper to implement; JSON should carry schema/version info and only minimal data required by consumers. Never embed whole entity graphs or unnecessary sensitive data.

### 16.4. Why Is Outbox Better Than Sending Network Requests Inside a Transaction?

In the same DB transaction:

~~~text
Order INSERT succeeds + Outbox INSERT succeeds
    -> Commit both
    or roll back both
~~~

Workers see only committed outbox rows, so they never send notifications for a rolled-back `Order` (assuming appropriate transaction isolation/read policy).

If the JVM crashes after commit, the outbox row survives for a worker to process upon restart.

## 17. Outbox Publisher: Claim, Send, Mark, Retry

Workers should never hold transactions and row locks across an HTTP call that can stall for seconds.

A production-oriented flow:

1. **Short Transaction A:** claim a batch of due outbox rows, setting `claimed_by`, `claimed_until`, and `attempt_count`; commit.
2. **Outside Transaction A:** send to Kafka/email/webhook using `eventId` as idempotency key.
3. **Short Transaction B:** mark `SENT` if the claim token is still valid; or record retry/backoff status on failure.
4. If a worker dies, lease expiration lets another worker reclaim the row.

### 17.1. Concurrent Claiming with `SKIP LOCKED`

Illustrative PostgreSQL SQL:

~~~sql
WITH picked AS (
    SELECT id
    FROM outbox_events
    WHERE (
        status = 'READY'
        OR (
            status = 'CLAIMED'
            AND claimed_until < CURRENT_TIMESTAMP
        )
    )
      AND next_attempt_at <= CURRENT_TIMESTAMP
    ORDER BY occurred_at, id
    FOR UPDATE SKIP LOCKED
    LIMIT :batch_size
)
UPDATE outbox_events e
SET status = 'CLAIMED',
    claimed_by = :worker_token,
    claimed_until = CURRENT_TIMESTAMP + INTERVAL '2 minutes',
    attempt_count = e.attempt_count + 1
FROM picked
WHERE e.id = picked.id
RETURNING
    e.id, e.tenant_id, e.event_type, e.payload_json;
~~~

This is illustrative design SQL; it may need adjustment for JDBC/native query APIs and PostgreSQL versions. Lease duration must align with processing times, retries, and SLAs; two minutes is not a universal default.

### 17.2. Never Hold Locks During Network Calls

~~~text
BEGIN
claim 20 rows + commit

call external gateway (with timeout, idempotency key)

BEGIN
mark rows SENT/retry + commit
~~~

Avoid:

~~~text
BEGIN
SELECT ... FOR UPDATE
HTTP request waiting 30 seconds
UPDATE status
COMMIT
~~~

The latter holds DB locks/connections during slow network I/O, creating contention risks similar to sending network requests inside a JPA callback.

### 17.3. Exactly-Once Does Not Happen Automatically

A worker may deliver the event and crash before marking `SENT`. When the lease expires, the event gets sent again. This yields **at-least-once**, not end-to-end exactly-once.

Solutions:

- Every event has a stable `eventId`.
- Consumers store processed `eventId` markers or use idempotent APIs.
- For payments, use gateway-supported idempotency keys.
- Marking `SENT` verifies `claimed_by`/token so an old worker cannot overwrite state after another worker took over the lease.
- Retries use exponential backoff, max attempt limits, and dead-letter/`DEAD` states.

### 17.4. Event Ordering

If an aggregate emits `OrderCreated` then `OrderPaid`, parallel workers may deliver events out of strict order. If consumers require ordering, design per-aggregate sequences/versions, partition keys, or publisher serialization. Do not assume `ORDER BY occurred_at` in one batch guarantees global delivery order.

### 17.5. Outboxes Need Monitoring Too

Track:

- Count of `READY`/`CLAIMED`/`DEAD` events.
- Age of the oldest unsent event.
- Publish success/failure rates.
- Retry counts, gateway latency.
- Worker crashes and lease expirations.
- Outbox table size and retention cleanup after `SENT`.

Do not let millions of `SENT` rows accumulate indefinitely, as that slows indexes, vacuum/maintenance, and claim queries.

## 18. Domain Events Should Reflect Business Transitions, Not Mere CRUD Lifecycles

A `PurchaseOrder` may go through:

~~~text
DRAFT -> CONFIRMED -> PAID -> SHIPPED
             \-> CANCELLED
~~~

`@PostUpdate` only says the entity updated. It does not distinguish:

- Changing the shipping address.
- Updating notes.
- Payment succeeding.
- Canceling the order.

If every `@PostUpdate` emits `OrderPaid`, the system breaks.

### 18.1. Domain Mutation Inside a Meaningful Method

~~~java
public class PurchaseOrder {
    public void markPaid(PaymentReference payment) {
        if (status != OrderStatus.CONFIRMED) {
            throw new IllegalStateException(
                "Status does not permit payment");
        }
        status = OrderStatus.PAID;
        paymentReference = payment.value();
    }
}
~~~

The application service knows when `markPaid` succeeded and can create the `OrderPaid` outbox event in the same transaction. It is also the right place to verify `@Version`, permissions, and idempotency.

### 18.2. Do Not Publish Events from Every Setter

An entity hydrated by Hibernate, merged from detached state, or modified in batches can invoke multiple setters/field accesses. If setters trigger network/event side effects, mapping activity rather than approved domain actions can emit events.

Place event creation inside meaningful domain operations or application service orchestration. Do not turn field setters into integration gateways.

### 18.3. Domain Events Can Be Buffered Temporarily on the Entity, Never Sent Directly

An aggregate can record a transient list of domain events as business methods execute; the application service collects them and writes outbox rows before commit. Define when events are cleared, retried, and deduplicated. Never use `@PostPersist` to invoke a network publisher directly just because the entity holds an event list.

## 19. Auditing: Pick the Right Tool Instead of Inserting Audits Inside Callbacks

Auditing spans multiple levels:

| Need | Typically Suitable Solution |
|---|---|
| `createdAt`/`updatedAt` | Scalar callbacks, Spring Data auditing, Hibernate timestamps, or DB defaults/triggers |
| `createdBy`/`updatedBy` | Spring Data auditing + `AuditorAware`/service actor |
| Entity version history | Hibernate Envers or a dedicated audit model |
| All changes by multiple writers including native SQL/ETL | Database triggers or shared-source auditing |
| Business events to publish externally | Domain events + transactional outbox |
| Operational logs not requiring durability | Logging/telemetry at service boundaries |

### 19.1. Spring Data JPA Auditing

Spring Data provides `AuditingEntityListener` and annotations:

~~~java
@Entity
@EntityListeners(AuditingEntityListener.class)
public class Customer {
    @Id
    private Long id;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant updatedAt;

    @CreatedBy
    private String createdBy;

    @LastModifiedBy
    private String updatedBy;
}
~~~

Requires auditing setup, e.g., `@EnableJpaAuditing` and an appropriate `AuditorAware`. These annotations do not guarantee audit records when modified via native SQL or external systems; the auditing listener remains subject to lifecycle semantics.

### 19.2. Hibernate `@CreationTimestamp`/`@UpdateTimestamp`

~~~java
@CreationTimestamp
private Instant createdAt;

@UpdateTimestamp
private Instant updatedAt;
~~~

Hibernate supplies timestamp annotations with version-specific mechanisms/time sources. They can suit better than a manual callback calling `Instant.now` in some cases. Never stack multiple mechanisms updating the same column (callbacks, auditing listeners, DB-generated triggers) without defining clear ownership.

### 19.3. Hibernate Envers

Envers stores revisions of audited entities via Hibernate ORM. It serves **state history**, not an event bus for notifications. It also scopes to ORM operations; do not assume native SQL/ETL bypassing the ORM creates revisions.

### 19.4. Database Triggers

If auditing must cover multiple writers, database triggers are an option:

~~~sql
CREATE TRIGGER trg_orders_audit
AFTER INSERT OR UPDATE OR DELETE
ON purchase_orders
FOR EACH ROW
EXECUTE FUNCTION audit_order_row();
~~~

Requires migrations defining `audit_order_row()`, the audit schema, and permissions. Triggers run inside the DB transaction (per database semantics), roll back with the transaction, yet also affect latency/locking. Never let triggers make network calls to avoid the same side-effect issues as callbacks.

### 19.5. Technical Audits Differ from Business Events

A revision shows `status` went from `CONFIRMED` to `PAID`; an `OrderPaid` event may require payment reference, tenant ID, correlation ID, and a consumer contract. Do not treat an audit table casually as a queue unless delivery, idempotency, and ordering are explicitly designed.

## 20. Hibernate Event Listeners/Interceptors Are Not Immune to These Risks

Beyond JPA callbacks, Hibernate offers extension points like `EventListenerRegistry`, `EventType.PRE_INSERT`, `POST_INSERT`, `PRE_UPDATE`, `POST_UPDATE`, and interceptor/event mechanisms per version.

Illustrative sketch:

~~~java
public class OrderPostInsertListener
        implements PostInsertEventListener {

    @Override
    public void onPostInsert(PostInsertEvent event) {
        Object entity = event.getEntity();
        if (entity instanceof PurchaseOrder order) {
            // Do not send emails, query, or flush recursively here.
            metrics.incrementOrderInsertObserved();
        }
    }

    @Override
    public boolean requiresPostCommitHandling(
            EntityPersister persister) {
        return false;
    }
}
~~~

Exact imports, registration, and callback APIs must match your Hibernate version. This is not a copy-paste-ready class; rely on the SPI version tested by your project.

### 20.1. Low-Level Listeners Can Intervene Deeper

Hibernate SPI allows working with state arrays/event data unavailable directly to JPA callbacks. Deeper access carries higher risks:

- Flush/action ordering depends on Hibernate internals.
- SPIs can change between major/minor versions.
- Event listeners can fire across all persistence code paths.
- Nested queries or flushes do not become safe just because SPI is used.

### 20.2. Post-Commit Hibernate Events Are Still Not Durable Queues

Some Hibernate event interfaces provide post-commit handling. Even so, an in-process post-commit callback **is not a durable outbox**; the process can still crash before the handler completes. When transactional external integration is needed, use a reliable outbox/event log.

### 20.3. Do Not Abuse Interceptors for Business Workflows

Interceptors fit instrumentation, technical extensions, or tightly controlled transformations. Logic like "when Order becomes PAID, book shipping and charge funds" is a cross-system workflow belonging in a service/workflow with explicit transactions, retries, and idempotency.

## 21. Callbacks, Errors, and Transaction Rollbacks

A callback can throw a runtime exception:

~~~java
@PrePersist
void ensureValid() {
    if (amount == null || amount.signum() < 0) {
        throw new IllegalStateException("Invalid amount");
    }
}
~~~

When a callback fails, the persistence operation/transaction is normally treated as failed and must roll back per JPA/Spring semantics. Never catch the exception and keep using the `EntityManager` as if nothing broke.

### 21.1. Never Use Callbacks to Swallow Critical Business Errors

~~~java
@PostPersist
void afterInsert() {
    try {
        emailGateway.send(...);
    } catch (Exception ignored) {
        // Wrong: no retry, no failure record.
    }
}
~~~

If email fails, the business state commits with no trace to retry. If it throws, the DB may roll back even though the network error has nothing to do with database state. An outbox or explicit failure-handling workflow is cleaner than either option.

### 21.2. Checked vs. Unchecked Exceptions Should Not Control Commits in Callbacks

Callback signatures and exception handling are constrained by JPA/providers; Spring `@Transactional` rollback rules apply at transaction boundaries. Never misuse exception types hoping "the DB will still commit" on callback failure. More importantly, **never put non-transactional side effects inside callbacks**.

### 21.3. DB Constraints Remain a Safeguard

Callbacks can check `totalAmount >= 0`, yet native SQL/JDBC from another system bypasses callbacks. If an invariant must hold across all writers:

~~~sql
ALTER TABLE purchase_orders
ADD CONSTRAINT ck_orders_amount
CHECK (total_amount >= 0);
~~~

Constraints preserve integrity when callbacks are skipped; migrations/schemas belong to the DB lifecycle.

## 22. Avoiding Recursive Callbacks Across Multi-Layer Auditing

Suppose:

~~~text
Order @PostUpdate -> write AuditLog
AuditLog @PostPersist -> update Statistics
Statistics @PostUpdate -> adjust Order
Order @PostUpdate -> ...
~~~

This is a dependency cycle across entities/listeners. Even if Hibernate blocks nested flushes, the system becomes hard to test and risks inconsistent state.

### 22.1. Draw the Dependency Graph

~~~mermaid
flowchart LR
    O[Order callback] --> A[AuditLog persist]
    A --> S[Statistics update]
    S --> O
~~~

If one callback writes another entity whose callback leads back, a cycle exists. Prevent it by design: let the application service orchestrate operation order within the transaction.

### 22.2. Separate Derived Data from Entity Callbacks

If `Statistics` is an aggregate summary table for `Order`, you can:

- Compute via aggregate queries at read time.
- Update in an application service with an explicit transaction.
- Use database triggers if every writer must stay synchronized and semantics are clear.
- Use domain events/outbox and eventual consistency if permitted.

Never use self-updating callback cycles to maintain a materialized aggregate without analyzing concurrency and consistency.

### 22.3. Derived Display Values Should Not Trigger Writes

If only displaying `itemCount`, run `SELECT COUNT(OrderItem)` or a DTO projection. Never update `Order.itemCount` in `@PostLoad` and save just to cache a count; that turns reads into unexpected writes.

## 23. Limits and Risks with `@PreRemove`/`@PostRemove`

Deleting an entity can propagate via cascade `REMOVE` or `orphanRemoval`. A `@PreRemove` invoking a repository to delete additional entities can cause:

- Mutating the action queue mid-flush.
- Unpredictable DELETE/FK execution order.
- Cascade loops and recursive callbacks.
- Errors if an entity already marked for deletion is deleted or persisted again.

### 23.1. Clean Up Related Data Within Transactions via Mappings/SQL

If `OrderItem` must be deleted with `Order`, consider:

- Cascade remove/`orphanRemoval` matching aggregate semantics.
- Database FK `ON DELETE CASCADE` if architecturally appropriate.
- Explicit application service operations before `remove`.

Do not write `@PreRemove` looping through queries and removing rows one by one when mappings/database can handle it cleanly.

### 23.2. Deleting Files on Object Storage

Suppose `OrderDocument` stores an S3 object key. If `@PostRemove` deletes the S3 file and the transaction rolls back, the database still points to a vanished file.

A better workflow:

1. Within the transaction, mark the `Document` deleted and write an outbox event.
2. Commit the DB.
3. An idempotent worker deletes from object storage.
4. Record results/retention, retrying on failure.

File deletion has no native rollback; choose eventual cleanup or an appropriate saga rather than a callback.

## 24. Avoid Network Calls in Validation Listeners

A validation layer might try calling an external service to check a coupon code:

~~~java
@PrePersist
void validateCoupon() {
    couponApi.check(couponCode); // Avoid.
}
~~~

Beyond transaction risks, the external API can be unavailable, slow, or rate-limited. For coupons needing verification:

- Call the API before opening the write transaction if possible.
- Cache reference data with clear policies when suitable.
- Use conditional DB writes/locks if usage counts require atomicity.
- Write events/outbox if confirming with another system after commit.
- Use sagas/compensation when two systems cannot commit atomically.

**Validation needing external data sources** is an application workflow step, not a pure lifecycle callback.

## 25. Callbacks and Batch Imports: Multiplicative Impact

When processing 100,000 entities:

~~~java
for (ImportRow row : rows) {
    entityManager.persist(toEntity(row));
}
entityManager.flush();
~~~

If each `@PrePersist` makes a 200 ms HTTP call, network latency alone consumes enormous time and hammers external services. If a callback queries `COUNT` per row, the batch turns into an N+1 query storm.

### 25.1. Lightweight Callbacks and Batch Size

A `@PrePersist` only setting `createdAt` is O(1) local and usually fine. Batch services can flush/clear periodically to bound the persistence context:

~~~java
int batchSize = 100;
for (int i = 0; i < rows.size(); i++) {
    entityManager.persist(toEntity(rows.get(i)));
    if ((i + 1) % batchSize == 0) {
        entityManager.flush();
        entityManager.clear();
    }
}
entityManager.flush();
entityManager.clear();
~~~

`flush`/`clear` belong in the **service**, not in callbacks. `clear` detaches all managed entities in the context; within a single large transaction, it does not commit per batch. If per-batch transactions are needed, design service methods invoked through proxies with separate transaction boundaries.

### 25.2. Hibernate `StatelessSession`

`StatelessSession` does not maintain a persistence context/dirty checking like a regular `Session` and generally bypasses many lifecycle features (including events/cascades expected on stateful `Session`). Therefore, an import using `StatelessSession` may not trigger callback auditing like ordinary repository operations.

Do not rely on callbacks as a mandatory data-normalization step across all write paths. Put invariants in domain/data-normalization pipelines and DB constraints; test import/`StatelessSession` paths specifically for your Hibernate version.

## 26. Bulk HQL/Native SQL Can Bypass Entity Callbacks

Example:

~~~java
entityManager.createQuery("""
    update PurchaseOrder o
    set o.status = 'CANCELLED'
    where o.createdAt < :cutoff
    """)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
~~~

Bulk HQL updates perform DML in the database without hydrating and updating each managed entity, so `@PreUpdate`/`@PostUpdate` on individual `Order`s **cannot be relied upon to run for auditing**.

Likewise:

~~~sql
UPDATE purchase_orders
SET status = 'CANCELLED'
WHERE created_at < :cutoff;
~~~

executed via JDBC/native SQL or external systems bypasses lifecycle listeners.

### 26.1. Impact on `updatedAt`

If `updatedAt` is set only in `@PreUpdate`, a bulk UPDATE leaves `updated_at` unchanged. If business requires every writer to update the timestamp, bulk DML must explicitly `SET updated_at` or a DB trigger must manage it.

### 26.2. Impact on Outbox

If the application cancels 50,000 `Order`s via bulk UPDATE, you cannot rely on `@PostUpdate` to emit `OrderCancelled` events. The workflow must explicitly generate corresponding outbox events or a batch-level event with a clear contract, under proper transaction/data semantics.

### 26.3. Persistence Context Can Be Stale After Bulk DML

An already managed `Order` can retain its old status after a bulk UPDATE. Choose `refresh`, `clear`, a separate context, or transaction boundaries before reading again. Never call `saveAndFlush` in a callback to resolve stale state; flushing might overwrite the database with stale values.

## 27. Spring Data Repository Callbacks vs. Entity Callbacks

In Spring Data JPA, calling `repository.save(order)` does not mean a repository-level event executes separately from `@PrePersist`. The repository delegates to `EntityManager`, and lifecycle callbacks run based on entity state/flush.

In addition, some Spring Data features offer aggregate-root domain events, repository events, or transaction events. Those mechanisms have their own lifecycle/dispatch rules. Do not lump them all under "callbacks" and assume they all run after commit.

### 27.1. Separating Domain Intent from the JPA Lifecycle

Prefer:

~~~text
Controller
  -> ApplicationService @Transactional
      -> Load/check/modify Order
      -> Persist Order and Outbox
  -> Commit
  -> Outbox worker
      -> Send message/network
~~~

Avoid:

~~~text
Controller
  -> repository.save()
      -> @PostPersist
          -> repository query
          -> save other entity
          -> send HTTP
          -> flush...
~~~

The second flow hides all side effects deep inside ORM internals, obscuring transactions, tracing, and rollbacks.

## 28. Observing Callback Issues in SQL Logs and Tracing

Enable SQL logging in test environments:

~~~yaml
spring:
  jpa:
    properties:
      hibernate:
        format_sql: true
        generate_statistics: true

logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
~~~

Bind-parameter logging can expose emails, phone numbers, tokens, or payment data; never enable `TRACE` broadly in production.

### 28.1. Signs Callbacks Are Doing Too Much

- A single INSERT triggers multiple unexpected SELECTs not called in the service.
- A list-page SELECT emits extra SQL from `@PostLoad`.
- Flush/commit throws stack recursion or illegal `Session`/flush state errors.
- Long-running SQL stalls with connection pool exhaustion.
- Network spans sit **inside** database transaction spans.
- An email provider failure rolls back the database transaction.
- During imports, HTTP call counts scale linearly with entity counts.
- Updating one entity triggers unexpected cascades/DELETEs.

### 28.2. Hibernate Statistics

~~~java
SessionFactory sf =
    entityManagerFactory.unwrap(SessionFactory.class);
Statistics stats = sf.getStatistics();

long before = stats.getPrepareStatementCount();
// Execute an isolated use case.
long after = stats.getPrepareStatementCount();

long statementDelta = after - before;
~~~

Statistics are `SessionFactory`-wide counters; tests must be isolated from other threads. Statement deltas do not identify which callback ran a query; combine SQL capture, application tracing, and code inspection.

### 28.3. Timeouts and Transaction Duration

Monitor:

- Transaction durations, p95/p99 latency.
- DB connection pool active/queued connections.
- SQL execution time and lock waits.
- Network calls inside transaction spans.
- Oldest outbox event age.
- Retry/duplicate rates.

If callbacks prolong transactions, simply increasing HikariCP pool size masks symptoms without fixing the root cause.

## 29. Testing Lifecycle Callbacks and Rollbacks

Do not only test that a callback method "was invoked." Verify semantics under transaction rollbacks, multiple writers, and concurrency.

### 29.1. Testing Safe Scalar Callbacks

Entity:

~~~java
@PrePersist
void initializeTimestamps() {
    if (createdAt == null) createdAt = Instant.now();
}
~~~

Test:

1. Start transaction.
2. Persist entity.
3. Flush and commit.
4. Load entity with a fresh `EntityManager`.
5. Assert `createdAt` was saved in the database.

Do not merely assert the Java field is non-null after `persist` while ignoring whether the column mapping actually inserts it.

### 29.2. Testing That `@PreUpdate` Does Not Run Just via `save()`

1. Persist entity, commit.
2. Load managed entity, **modify no fields**.
3. Call `repository.save(entity)` if reproducing that pattern.
4. Flush and inspect callbacks/SQL.
5. Then mutate a real scalar, flush again, and observe the difference.

Exact outcomes depend on provider/version; the key lesson is never building business logic assuming `save` always triggers `@PreUpdate`.

### 29.3. Testing That After-Commit Listeners Do Not Run on Rollback

~~~java
@Test
void doesNotSendEventWhenTransactionRollsBack() {
    assertThrows(IllegalStateException.class, () ->
        placeOrderService.placeThenFail(testCommand));

    verify(emailGateway, never())
        .sendOrderConfirmation(any(), any());
}
~~~

Test methods/fixtures must be implemented. Ensure the service method is genuinely wrapped by a Spring transaction proxy and the listener uses `AFTER_COMMIT`. If the test method itself is `@Transactional` and rolls back at test end, phase behavior may differ from production; use `TransactionTemplate` or real service boundaries.

### 29.4. Testing That After-Commit Listeners Run on Commit

1. Call the `@Transactional` service from a test holding no outer transaction.
2. Commit succeeds.
3. Confirm the listener ran per dispatch config.
4. If the listener is async, use bounded synchronization/awaiting utilities rather than arbitrary sleeps.
5. Verify the listener receives immutable IDs/`eventId`, not lazy entities.

### 29.5. Testing Outbox Atomicity

Rollback:

~~~text
Order service begins transaction
Order INSERT + Outbox INSERT
Throw unchecked exception
ROLLBACK
Assert: no Order, no Outbox
~~~

Commit:

~~~text
Order service commits
Assert: Order exists, Outbox READY exists
Worker claims and sends
Assert: Outbox SENT or appropriate retry state
~~~

If the transaction succeeds yet the outbox row is missing, there is a critical transaction-boundary/implementation bug.

### 29.6. Testing Duplicate Delivery

Simulate:

1. Worker sends event successfully.
2. Crash before updating status to `SENT`.
3. Lease expires.
4. Another worker re-sends the same `eventId`.
5. Consumer handles idempotently and executes business logic only once.

This is the core test of an outbox, not merely testing "one happy-path send."

### 29.7. Testing Multi-Node and Concurrency

With two workers:

- Both claim outbox rows via `SKIP LOCKED`/leases.
- Neither claims the same row concurrently while the lease is valid.
- When a worker dies, events can be reclaimed.
- The old worker cannot mark `SENT` after losing ownership.
- Retries after timeouts cause no duplicate side effects when consumers are idempotent.

### 29.8. Testing Bulk Update Bypass

1. Update an `Order` via managed entity and observe `@PreUpdate`.
2. Update the same field via bulk HQL/native UPDATE.
3. Confirm callbacks are not invoked per row for the bulk update.
4. Add explicit audit/outbox logic in the bulk workflow if needed.

## 30. A Composite Anti-Pattern and Refactoring

### 30.1. Dangerous Initial Design

~~~java
@Entity
@EntityListeners(OrderListener.class)
public class PurchaseOrder {
    @Id
    private Long id;

    private String status;
}

@Component
public class OrderListener {
    @Autowired OrderRepository orders;
    @Autowired AuditRepository audits;
    @Autowired EmailGateway emails;

    @PostUpdate
    public void changed(PurchaseOrder order) {
        long paidCount = orders.countByStatus("PAID");
        audits.save(new AuditLog(order.getId(), paidCount));
        emails.sendOrderPaid(order.getId());
    }
}
~~~

Issues:

1. `@PostUpdate` is not exclusive to `PAID` transitions.
2. Queries inside callbacks can trigger flush/reentrancy issues.
3. Saving `AuditLog` generates writes inside a callback.
4. Email sends before transaction commit.
5. Updating an `Order` multiple times sends duplicate emails.
6. Callbacks run across unintended use cases, including imports.
7. Listener injection depends on integration details and should not be assumed portable.
8. Audit rows can diverge from committed domain state.

### 30.2. Refactoring to the Application Service

~~~java
@Service
public class PayOrderService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public PayOrderService(
            OrderRepository orders,
            OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public void pay(Long orderId, Long trustedTenantId,
                    String paymentReference) {
        PurchaseOrder order = orders
            .findVisibleById(orderId, trustedTenantId)
            .orElseThrow();

        order.markPaid(paymentReference);

        outbox.save(OutboxEvent.orderPaid(
            UUID.randomUUID(),
            trustedTenantId,
            order.getId(),
            paymentReference
        ));
    }
}
~~~

`findVisibleById`, `markPaid`, and the `orderPaid` factory must be implemented per your domain; the code shows structure only. Calling `orders.save(order)` is unnecessary when `order` is managed in the transaction and dirty checking applies.

Advantages:

- The `PAID` transition is explicit and can be made idempotent.
- Queries and validation run **before flush**, not inside callbacks.
- Outbox is written in the same transaction as `Order`.
- Network calls run in a worker after commit.
- Easy to test concurrency, rollbacks, and tenant permissions.
- `paidCount` statistics, if needed, can live in a separate reporting read model/workflow rather than a `@PostUpdate` side effect.

### 30.3. Keep Callbacks Minimal

If the entity still needs `createdAt`/`updatedAt`:

~~~java
@PrePersist
void beforePersist() {
    Instant now = Instant.now();
    if (createdAt == null) createdAt = now;
    updatedAt = now;
}

@PreUpdate
void beforeUpdate() {
    updatedAt = Instant.now();
}
~~~

Only local scalar state remains—no repository or network calls.

## 31. Special Scenarios to Evaluate

### 31.1. Creating Events When IDs Only Exist After INSERT

With `GenerationType.IDENTITY`, the ID is typically generated when INSERT runs. Some apps want `orderId` to build the outbox payload.

Options to consider:

- Use application-generated IDs (UUID/ULID) so the ID exists before persist.
- With `IDENTITY`, save/persist and let Hibernate fetch the generated key in the transaction; check when the ID becomes available.
- If needed, call `flush` **in the application service**, never inside a callback, and then create the outbox row in the same transaction.

Flushing in the service still does not commit, yet ensures IDs/SQL are generated when mappings require it. Only do this when genuinely dependent on the ID, not by flushing every entity by default.

### 31.2. Creating Events After Merging a Detached Entity

`merge` can copy old state onto a managed entity; comparing info in `@PostUpdate` cannot reliably tell whether a domain transition actually occurred. A service should load the managed entity, check current status, call the domain method, and write the outbox when the transition genuinely happens.

### 31.3. Multiple Updates to the Same Entity in One Transaction

Code may mutate `Order` multiple times before a single flush. Hibernate can coalesce them into one UPDATE, so callback counts do not match business operation counts. Conversely, multiple flushes can trigger multiple `@PostUpdate`s in one transaction. Never use callback counts as a "user action counter."

### 31.4. Transaction Retries

If Spring Retry or an orchestration layer retries the whole use case after a deadlock, generating a fresh `eventId` per attempt can emit duplicate business events if an earlier attempt actually committed and only the response was lost. Use business idempotency keys and transaction result reconciliation where possible.

### 31.5. Multi-Tenancy

Outbox events must carry a trusted tenant ID from auth/domain context. Workers may run without an HTTP principal, so never infer tenant from a `ThreadLocal` inside a callback. Payloads and consumer routing must preserve isolation; never route events to the wrong tenant.

### 31.6. Do Not Conflate Process Events with Network Sends

One domain event can drive multiple actions: email, SMS, inventory reservation, analytics. Define separate consumers, idempotency, and retry policies per action; never cram all of them into one `@PostPersist` method.

## 32. Symptom and Resolution Table

| Symptom | Common Cause | Fix |
|---|---|---|
| Stack overflow or flush reentrancy error | Callback calls `saveAndFlush`/`flush` again | Remove ORM mutations from callbacks; orchestrate in service |
| INSERT triggers bursts of SELECTs | Queries in `@PrePersist`/`@PostPersist` | Move queries out of lifecycle; batch beforehand |
| List page suffers N+1 despite simple repo query | `@PostLoad` accesses lazy association | Keep only local scalars; use DTOs/proper fetch plans |
| Email sent despite non-existent Order | `@PostPersist` before rollback | `AFTER_COMMIT` or transactional outbox |
| Arbitrary status edit sends `OrderPaid` | `@PostUpdate` used instead of domain transition | Write event in `markPaid` use case |
| Callback deletes `OrderItem`s | Mutating collection + `orphanRemoval` in callback | Mutate aggregate in service before flush |
| Long transactions or pool exhaustion | Blocking HTTP/network calls inside callback/transaction | Worker/outbox outside write transaction |
| Mail provider error rolls back DB | Side effect throws inside lifecycle | Separate DB transaction from delivery workflow |
| Failed emails lost with no retries | Swallowing exceptions inside callback | Outbox retries/dead-letter/metrics |
| Spring event lost on JVM crash after commit | In-memory `AFTER_COMMIT` | Transactional outbox |
| `AFTER_COMMIT` listener writes DB, yet data never commits | Using already-completed transaction resources | Explicit `REQUIRES_NEW` or write outbox in original transaction |
| Callback `@Autowired` field is null | Entity/listener not Spring-managed as assumed | Use supported integration or service orchestration |
| Bulk UPDATE skips `@PreUpdate` per row | Bypasses entity lifecycle | Explicit bulk audit/DB trigger/outbox |
| `updatedAt` unchanged after native UPDATE | Timestamp set only in callback | `SET` column in SQL or DB trigger |
| Callback count mismatches user operations | Flush lifecycle differs from domain operations | Count business events in service |
| Outbox sends duplicates | Crash after send before marking `SENT` | Idempotency keys and consumer dedup |
| Outbox rows stuck `CLAIMED` | Worker crashed with no lease | Lease expiry/claim retry |
| Order from another tenant leaks into event | Tenant read from wrong context | Trusted service tenant input and auth checks |
| Uniqueness failures despite `exists` query in callback | Race condition | `UNIQUE` DB constraint and conflict handling |

## 33. Hands-On Exercises

### Exercise A — Observing Callbacks Before Commit

1. Create an `Order` entity with `@PrePersist` and `@PostPersist` recording only an internal trace.
2. Create a `@Transactional` service calling `persist`/`flush`.
3. After flush, throw an unchecked exception to roll back.
4. Observe that callbacks ran yet the row does not exist after rollback.
5. Explain why `@PostPersist` cannot be used as `AFTER_COMMIT`.

### Exercise B — Queries in `@PostLoad` Causing N+1

1. Create 100 `Order`s with a lazy `items` collection.
2. Write `@PostLoad` reading `items.size()`, only in a test environment.
3. Enable SQL logging and count statements.
4. Remove lazy access from the callback.
5. Replace with a DTO projection for `itemCount` or batch fetching per use case.
6. Compare SQL count and execution time.

### Exercise C — Update Recursion

1. Create a test-only `@PostUpdate` calling `saveAndFlush` on the same entity.
2. Observe exceptions or unstable behavior in an isolated transaction.
3. Never run this experiment against a production DB.
4. Move the mutation to a service method before flush.
5. Verify updates only occur per business operation.

### Exercise D — Safe Callbacks

1. Add `@PrePersist` setting `createdAt`.
2. Add `@PreUpdate` setting `updatedAt`.
3. Persist and reload with a fresh `EntityManager`.
4. Modify a single scalar to trigger a real update.
5. Assert timestamps persisted; make no repository calls from callbacks.

### Exercise E — Spring Transaction Events

1. Create `OrderPlacedEvent` with `orderId` and `eventId`.
2. Publish in a `@Transactional` service.
3. Create a `@TransactionalEventListener(AFTER_COMMIT)` listener.
4. Test that commit invokes the listener while rollback does not.
5. Simulate JVM crash between commit and handler (via design/splitting into worker test) to explain in-memory delivery limits.

### Exercise F — Transactional Outbox

1. Create `outbox_events` table via migration.
2. In the same transaction, persist `Order` and `Outbox` event.
3. Test rollback: both rows disappear.
4. Test commit: both rows exist.
5. Write a worker claiming batches in short transactions.
6. Send `eventId` as idempotency key.
7. Simulate crash after send before `SENT` and demonstrate consumer dedup.
8. Add backoff, lease expiry, and dead-letter monitoring.

### Exercise G — Auditing and Bulk Updates

1. Attach `@PreUpdate` assigning `updatedAt` to an entity.
2. Update a managed entity and verify `updatedAt`.
3. Run a bulk HQL UPDATE across multiple rows.
4. Confirm callbacks do not cover bulk operation auditing.
5. Write SQL `SET updated_at` or a DB trigger if all writers need timestamps.
6. Consider Envers when revision history is the goal.

### Exercise H — Designing Business Events

1. Build `markPaid` with state invariants.
2. Create `OrderPaid` event in the service instead of `@PostUpdate`.
3. Do not emit events when the user only edits notes.
4. Write a test with two concurrent `markPaid` requests using `@Version`.
5. Design idempotency when requests are retried.
6. Verify multi-tenant isolation in event payloads/consumers.

## 34. Checklist Before Adding a New Callback

1. Is the chosen callback `@PrePersist`/`@PreUpdate`/`@PostLoad` or another event?
2. Is the task genuinely tied to the **ORM lifecycle** or is it a **business transition**?
3. Does it invoke `EntityManager`, Repositories, or database queries? If yes, move it out.
4. Can it trigger lazy associations inside the callback? If yes, move it out.
5. Does it modify relationships, collections, IDs, versions, or other entities? If yes, move it out.
6. Does it call `save`, `persist`, `remove`, `merge`, or `flush` recursively? If yes, that is a design defect.
7. Does it send HTTP/email/Kafka, write files, or call external services? If yes, use after-commit/outbox.
8. If the transaction rolls back after the callback, are side effects reversed?
9. If the callback runs 100,000 times in a batch, is the cost acceptable?
10. If the callback runs from a scheduler/import lacking HTTP context, does the code still work?
11. Could the callback run multiple times for one business operation, or be skipped in bulk DML?
12. Is modified scalar state flushed properly per mapping?
13. Are critical data constraints enforced in the database?
14. Have you avoided using `@PostUpdate` as a generic `OrderPaid`/`OrderCancelled` event?
15. If post-commit side effects are needed, is `AFTER_COMMIT` reliable enough?
16. If durable delivery is needed, does the outbox have retry/idempotency/lease/monitoring?
17. Are rollbacks, concurrency, bulk updates, and multi-node behavior tested?
18. Is there observability for SQL counts, transaction duration, external-call latency, and event backlog?

## 35. Summary: Shorter Callbacks, Clearer Business Boundaries

~~~mermaid
flowchart TD
    A[Want to perform work when entity changes] --> B{Only mutating local scalars, no I/O?}
    B -->|Yes| C[Lightweight JPA callback or auditing support]
    B -->|No| D{Need to query/mutate DB graph?}
    D -->|Yes| E[Application service @Transactional before flush]
    D -->|No| F{Need to send externally after commit?}
    F -->|No| G[Design domain service/read model]
    F -->|Yes| H{Must never lose the event?}
    H -->|No, best effort| I[TransactionalEventListener AFTER_COMMIT]
    H -->|Yes| J[Transactional outbox + worker + idempotency]
~~~

Principles to remember:

1. **Lifecycle callbacks are not after-commit hooks.** `@PostPersist`, `@PostUpdate`, and `@PostRemove` can run before a transaction succeeds.
2. **Never invoke ORM queries, `EntityManager`, or Repositories inside callbacks** to avoid reentrant flushes, unexpected SQL, and violating JPA portability limits.
3. **Never call `flush`, `persist`, `save`, or `remove` nestedly** inside a callback being processed by Hibernate.
4. **Never mutate associations/collections from callbacks.** Place aggregate graph mutations in service/domain methods before flush.
5. **Never perform network calls or external side effects before commit.** Slow networks prolong DB transactions, and sent emails/webhooks cannot roll back.
6. **Callbacks fit lightweight, local tasks best:** `createdAt`/`updatedAt`, simple scalar normalization, local invariants.
7. **Domain events represent business facts**, not arbitrary UPDATEs; `@PostUpdate` does not mean `OrderPaid`.
8. **`@TransactionalEventListener(AFTER_COMMIT)` prevents pre-commit actions, yet is not durable across process crashes.**
9. **Transactional outboxes** write events alongside business rows, communicate outside transactions, and use retries/idempotency to prevent loss or duplicate processing.
10. **Bulk HQL, native SQL, and external writers can bypass JPA entity callbacks**, so critical auditing/invariants need dedicated designs.
11. **Test with real transactions**, including rollback after flush, duplicate events, lazy loading, concurrency, bulk updates, and multiple nodes.

Whenever an action must query other data, send notifications, modify relationships, or coordinate multiple systems, it belongs outside a simple callback's responsibility. Placing that work in **application services, transaction events, or outbox workers** lets Hibernate focus on managing the persistence context, while business logic gains clear transaction boundaries, retryability, observability, and testability.
