# Tracking Moments Before and After Persist, Update, and Remove in JPA

In JPA, an entity is not just a Java object saved to a database. It participates in an **entity lifecycle** managed by the persistence context: it is created, becomes persistent/managed, may be modified, removed, and eventually leave the persistence context.

Jakarta Persistence provides **lifecycle callbacks** that let an application run logic before or after key operations:

- `@PrePersist` and `@PostPersist`: before/after inserting a new entity into the database.
- `@PreUpdate` and `@PostUpdate`: before/after a database update operation on an existing entity.
- `@PreRemove` and `@PostRemove`: before/after deleting an entity.
- `@PostLoad`: a related callback invoked after entity data is loaded or refreshed.

These callbacks are very useful for **assigning timestamps, checking local data, tracing lifecycle transitions, and diagnostic logging**, but they are not "transaction committed" events. Nor do they replace durable audit logs, domain events, or a transactional outbox.

> **Most important takeaway:** "`@PostPersist` ran" only tells you the entity passed the corresponding lifecycle milestone; **it does not mean the INSERT was successfully committed**. The same applies to `@PostUpdate` and `@PostRemove`.

The lesson **"Tracking Moments Before and After Persist, Update, and Remove"** belongs to the **Lifecycle Events** chapter in the **Data Persistence Relational Access ORM JPA** module. It connects annotations with Java code, SQL, `EntityManager`, `flush()`, `@Transactional`, Hibernate/Spring Data, rollbacks, cascades, and testing scenarios.

---

## 1. Why do you need to know callback timing?

Suppose an e-commerce application has `PurchaseOrder`. We want to:

1. Assign `createdAt` when creating an order.
2. Update `updatedAt` when modifying an order.
3. Track when JPA prepares an INSERT, UPDATE, or DELETE.
4. Know when the database generates an ID and it becomes readable.
5. Avoid sending an "order created" email when the transaction ultimately fails.
6. Avoid assuming a `bulk UPDATE` triggered entity callbacks.
7. Avoid confusing "called `persist()`" with "SQL sent" or "committed".

Without distinguishing these moments, developers easily write:

```java
@PostPersist
void sendCreatedEmail() {
    emailService.sendOrderCreatedEmail(...);
}
```

The email may already be sent to an external system, after which the transaction rolls back and the Order **does not exist as a successful commit**. The email becomes false information.

A sound design treats **callbacks as lifecycle milestones within persistence processing**, not as the default place for irreversible side effects.

## 2. Map of entity states

JPA typically describes four states:

| State | Description |
|---|---|
| **New / transient** | Object newly created with `new`, not yet managed by a persistence context |
| **Managed / persistent** | Entity managed by a persistence context; changes can be synchronized to the DB |
| **Removed** | Entity marked for removal in the persistence context |
| **Detached** | Entity no longer managed by the current persistence context |

An overview diagram:

```mermaid
stateDiagram-v2
    [*] --> New: new Entity()
    New --> Managed: persist()
    Managed --> Removed: remove()
    Managed --> Detached: detach() / clear() / close()
    Detached --> Managed: merge() returns managed copy
    Removed --> [*]: flush / commit delete
    Managed --> Managed: modify fields + dirty checking
```

The diagram depicts only the primary state transitions. `merge()` has specific rules around state and managed copies; the detached object itself does not always become managed.

**Callbacks do not map one-to-one with every state in the diagram.** For instance, an entity can remain managed for a long time without triggering `@PreUpdate` if there is no database UPDATE.

## 3. Six events to remember

| Callback | Before/after what event? | Related SQL milestone | Notes |
|---|---|---|---|
| `@PrePersist` | Before lifecycle persist/INSERT operation | Before entity INSERT | Usually sets default scalar fields |
| `@PostPersist` | After entity INSERT | After INSERT has executed | Auto-generated ID may be available; **not necessarily committed** |
| `@PreUpdate` | Before database UPDATE | Before UPDATE | Depends on dirty checking and flush |
| `@PostUpdate` | After database UPDATE | After UPDATE | **Not necessarily committed** |
| `@PreRemove` | Before lifecycle remove/delete | Before lifecycle DELETE | Not a replacement for service validation |
| `@PostRemove` | After database DELETE | After DELETE | **Not necessarily committed** |

**This is a semantic table**, not a promise that a SQL statement is emitted on the exact API call line. JPA is allowed to defer database writes until `flush()` or another appropriate time.

## 4. Four moments in time to distinguish

Four moments commonly appear:

1. **JPA API call** — e.g., `em.persist(order)`, `em.remove(order)`.
2. **Lifecycle callback** — e.g., `@PrePersist` or `@PostUpdate`.
3. **Flush / SQL execution** — the provider synchronizes persistence context changes to the database.
4. **Transaction commit** — the transaction is confirmed successful or rolled back.

They are related, but not identical.

```mermaid
sequenceDiagram
    participant App as Application
    participant JPA as Persistence Context
    participant DB as Database
    App->>JPA: em.persist(order)
    JPA->>JPA: @PrePersist
    Note over JPA: Entity is managed, INSERT may be deferred
    App->>JPA: em.flush()
    JPA->>DB: INSERT purchase_orders
    DB-->>JPA: INSERT completes within transaction
    JPA->>JPA: @PostPersist
    App->>DB: COMMIT
    DB-->>App: Transaction succeeds
```

The diagram shows the **case where INSERT is deferred until flush**. With another provider or generation strategy, INSERT might occur immediately inside `persist()`; thus the exact position of `@PostPersist` relative to a manual `flush()` call depends on execution behavior. Regardless, **`@PostPersist` is not an after-commit callback**.

## 5. Running sample entity

We will use an entity with an auto-generated ID, timestamps, and a version field.

```java
package com.example.orders;

import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private OrderStatus status = OrderStatus.NEW;

    @Column(name = "note", length = 500)
    private String note;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    protected PurchaseOrder() {}

    public static PurchaseOrder create(String note) {
        PurchaseOrder order = new PurchaseOrder();
        order.note = note;
        return order;
    }

    public Long getId() { return id; }
    public Long getVersion() { return version; }
    public OrderStatus getStatus() { return status; }
    public String getNote() { return note; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getUpdatedAt() { return updatedAt; }

    public void changeNote(String newNote) {
        this.note = newNote;
    }
}
```

Enum:

```java
package com.example.orders;

public enum OrderStatus {
    NEW, PAID, CANCELLED
}
```

Example schema:

```sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    version BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL,
    note VARCHAR(500),
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
```

The DDL illustrates a dialect family supporting identity columns; real schemas must match the target database. In this lesson, `@Version` is managed by the provider; callbacks do not increment version manually.

## 6. How to declare a callback directly in an entity

JPA allows declaring lifecycle callback methods inside an entity:

```java
@PrePersist
private void beforePersist() {
    Instant now = Instant.now();
    createdAt = now;
    updatedAt = now;
}
```

For a method declared **directly on an entity**, the callback:

- Has a `void` return type.
- Takes no parameters.
- Is annotated with one or more appropriate lifecycle annotations.
- Is not a method that business code explicitly invokes.
- Is invoked by the JPA provider at the corresponding lifecycle milestone.

The snippet above can be placed in `PurchaseOrder`; the provider will invoke it when the entity is persisted according to JPA semantics.

## 7. @PrePersist: initializing defaults before INSERT

Example:

```java
@PrePersist
private void beforeInsert() {
    Instant now = Instant.now();

    if (createdAt == null) {
        createdAt = now;
    }
    if (updatedAt == null) {
        updatedAt = now;
    }
    if (status == null) {
        status = OrderStatus.NEW;
    }
}
```

Suitable for:

- Setting `createdAt` or unset basic fields.
- Establishing default values belonging to entity state.
- Normalizing **local** data without accessing other entities.
- Checking simple invariants using only scalar attributes.

Not suitable by default for:

- Querying another table via `EntityManager`.
- Making network calls.
- Sending emails.
- Reading/writing another entity.
- Manually assigning a provider-managed ID without a custom ID design.
- Committing the transaction itself.

**Callbacks live inside the persistence provider's lifecycle**, not as an independent application service.

## 8. When is @PrePersist called?

In a new entity's lifecycle, `@PrePersist` is invoked before the corresponding database INSERT. It typically runs when `persist()` is called and may also run along cascade persist paths.

Example:

```java
PurchaseOrder order =
    PurchaseOrder.create("Deliver during business hours");

em.persist(order);

// beforeInsert() has been invoked per lifecycle.
```

Do not infer from `@PrePersist` that the SQL INSERT has been sent or committed. With many key strategies, inserts can be deferred.

If persisting a parent cascades to children, JPA can invoke `@PrePersist` on the cascaded child entities, but **the ordering across entities must not be relied on as a business contract**.

## 9. @PrePersist and generated IDs

With:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

the ID may only become available after the INSERT takes place.

Therefore:

```java
@PrePersist
private void beforeInsert() {
    // Do not assume id != null.
}
```

Do not write:

```java
@PrePersist
private void beforeInsert() {
    auditCode = "ORDER-" + id;
}
```

and assume `id` is guaranteed to be populated across all generation strategies.

Sequence or preallocated ID strategies can determine keys earlier; IDENTITY is normally tied to the INSERT result. **Whether an ID is available in PrePersist should not be assumed portably across all generators.**

## 10. @PostPersist: after database INSERT

Callback:

```java
@PostPersist
private void afterInsert() {
    // Entity has passed the post-persist milestone.
}
```

Unlike PrePersist, PostPersist is called **after the entity's database INSERT**. Generated primary key values will be available according to JPA's relevant semantics.

Example:

```java
@PostPersist
private void afterInsert() {
    Logger.getLogger(PurchaseOrder.class.getName())
          .fine("Inserted order id=" + id);
}
```

This is an illustrative internal trace; do not send notifications, push messages directly to a queue, or call external REST APIs inside the callback.

**"After INSERT" does not mean "after COMMIT".** The database INSERT may have executed while the transaction can still roll back.

## 11. Two different timings of PostPersist

Case where the provider defers SQL:

```text
em.persist(entity)
  @PrePersist

em.flush()
  INSERT
  @PostPersist

commit()
```

Case where the provider needs an early INSERT (e.g., certain IDENTITY strategies):

```text
em.persist(entity)
  @PrePersist
  INSERT
  @PostPersist

em.flush()          // May not need an INSERT for that entity
commit()
```

These are **two conceptually valid scenarios**; not all providers behave identically.

Do not write tests requiring `@PostPersist` to be called **only after `em.flush()` is invoked manually**. If the INSERT occurs earlier, the callback may already have run.

## 12. @PostPersist is not a sign of transaction success

Example:

```java
@Transactional
public void createOrder() {
    PurchaseOrder order =
        PurchaseOrder.create("Afternoon delivery");

    em.persist(order);
    em.flush();

    // @PostPersist may have already run.
    throw new IllegalStateException("Business rule failed");
}
```

When the transaction rolls back, the Order INSERT that ran **does not exist as a committed change**.

Hence operations such as:

- Sending emails.
- Publishing Kafka events.
- Invalidating distributed caches.
- Charging payments.
- Sending webhooks.
- Writing data to another database.

must not be treated as "safe" simply because they occur inside `@PostPersist`.

If durable events are required, use a transaction-bound design such as a **transactional outbox**.

---

## 13. @PreUpdate: before database UPDATE

When a managed entity is modified:

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, 100L);

order.changeNote("Deliver after 15:00");
```

JPA detects state changes via **dirty checking** and may generate a SQL UPDATE at flush.

Callback:

```java
@PreUpdate
private void beforeUpdate() {
    updatedAt = Instant.now();
}
```

is invoked before the entity's database UPDATE. This is a common pattern for setting a basic `updatedAt` field.

### Things to remember

- `@PreUpdate` is **not** a callback invoked every time a Java setter runs.
- It is tied to the database UPDATE in the entity's lifecycle.
- When no change triggers an UPDATE, there may be no PreUpdate.
- If an update only changes a relationship/collection, whether or when a callback fires on the root entity cannot be assumed portably across all mappings/providers.
- Do not assume calling `save()` always issues an UPDATE.

## 14. Dirty checking and update callbacks

Example:

```java
@Transactional
public void changeNote(long id) {
    PurchaseOrder order =
        em.find(PurchaseOrder.class, id);

    order.changeNote("Deliver after 15:00");

    // SQL is not necessarily emitted on this line.
    // At flush/commit, the provider checks dirty state.
}
```

If `note` was already "Deliver after 15:00", the provider may determine **there is no change** and skip the SQL UPDATE.

Without an UPDATE, do not expect `@PreUpdate` and `@PostUpdate` to run merely because a setter was called.

Different providers/mappings use enhanced dirty tracking or different update strategies; **do not use setter call counts as the basis for counting callbacks**.

## 15. @PreUpdate and `updatedAt`

A pattern:

```java
@PrePersist
private void initializeTimestamps() {
    Instant now = Instant.now();
    createdAt = now;
    updatedAt = now;
}

@PreUpdate
private void touchTimestamp() {
    updatedAt = Instant.now();
}
```

Idea:

- Initial INSERT: sets `createdAt` and `updatedAt`.
- Subsequent UPDATE of basic fields: updates `updatedAt`.
- No need to adjust `updatedAt` in every business method.

However, this is a **callback-based entity auditing** choice; it does not mean `updatedAt` reflects the transaction commit timestamp. If commit-timestamp precision is required, a different mechanism must be used.

One trade-off: `Instant.now()` inside a callback depends on the system clock, making deterministic time control in unit tests harder; an application service using an injected `Clock` is more testable.

## 16. Can @PreUpdate be used to normalize data?

You can modify **non-relationship state of the entity itself**, for example:

```java
@PreUpdate
private void normalizeNote() {
    if (note != null) {
        note = note.trim();
    }
}
```

However, consider:

- The same rule must be applied on persist if consistent data is desired.
- Which logic is a domain invariant that belongs in a domain method/service rather than hidden in a callback?
- Do you need to return clear validation errors to the user before flush?
- Does the provider persist the callback-modified field as expected on the target DB?
- Callbacks run at flush/commit, sometimes far away from the line of business mutation.

Important invariants spanning multiple entities or tables should not be crammed into `@PreUpdate`.

## 17. @PostUpdate: after database UPDATE

Callback:

```java
@PostUpdate
private void afterUpdate() {
    Logger.getLogger(PurchaseOrder.class.getName())
          .fine("Updated order id=" + id);
}
```

is called after the database UPDATE in the entity's lifecycle. It can serve as a diagnostic logging point within the transaction.

However:

- The transaction is not guaranteed to have committed.
- An exception after the callback can roll back the entire update.
- It may not be safe to publish messages to external systems.
- If the UPDATE comes from bulk JPQL DML, the callback will not run under the managed entity lifecycle.
- Not every collection-related change produces a root entity UPDATE.

**PostUpdate describes a database operation milestone, not a domain event like "OrderUpdatedCommitted".**

## 18. PostUpdate does not mean data is visible to other transactions

In DBMSs supporting transaction isolation:

```text
Transaction A:
    UPDATE Order
    @PostUpdate
    not yet COMMITted

Transaction B:
    SELECT Order
    may still see the old committed state
```

Data just updated by A may not be visible to B until commit, depending on isolation and the DBMS.

If PostUpdate calls another REST service and asks it to immediately GET the Order, that service may see stale state, block, or behave differently depending on topology and transactions.

Avoid designing distributed workflows around the assumption that "once PostUpdate has run, everyone can read the new value".

## 19. @Version and Update callbacks

An entity has:

```java
@Version
private Long version;
```

When updating a managed entity, the provider manages version checking and incrementing.

Do not modify version manually inside a callback:

```java
@PreUpdate
private void beforeUpdate() {
    version = version + 1; // Do not do this.
}
```

Problems:

- The provider owns the version lifecycle.
- It can cause an incorrect expected version in the WHERE clause.
- When the new value becomes visible inside callbacks varies across implementations.
- It can trigger optimistic lock failures or inconsistent state.

Use the version getter only for timing-aware observation; **do not rely on the version value inside Pre/PostUpdate to build an external protocol without verifying the provider**.

---

## 20. @PreRemove: before the delete operation

With a managed entity:

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, 100L);

em.remove(order);
```

Callback:

```java
@PreRemove
private void beforeRemove() {
    Logger.getLogger(PurchaseOrder.class.getName())
          .fine("Removing order id=" + id);
}
```

JPA may call PreRemove when the remove operation is executed. The actual SQL DELETE may be deferred until flush.

Do not assume `@PreRemove` runs solely at one fixed moment "immediately before the SQL DELETE statement", like a SQL trigger.

### What should be done before remove

- Verify deletion permissions in the application service.
- Check business state (e.g., whether a paid Order is allowed to be deleted).
- Handle or reject if child references still exist.
- Control cascade/orphan removal.
- Ensure proper transactions and DB constraints.

**PreRemove should not replace full domain validation and authorization**, because by the time the callback runs, execution may already be deep inside flush/cascade and errors are harder to explain to the caller.

## 21. @PostRemove: after database DELETE

Callback:

```java
@PostRemove
private void afterRemove() {
    Logger.getLogger(PurchaseOrder.class.getName())
          .fine("Delete issued for order id=" + id);
}
```

It is tied to the milestone after the corresponding database DELETE. However:

- The delete can still roll back.
- The Java entity may still exist as an object reference even though the row was deleted within the transaction.
- You should not keep using managed state as if the entity still existed in the database.
- JPA cascading remove may trigger callbacks on deleted child entities.
- Callback order across entities in a cascade is not a guaranteed business sequence.
- Bulk JPQL DELETE does not trigger per-entity callbacks.

### An easy-to-confuse situation

If SQL DELETE has executed and PostRemove ran, and then the transaction fails:

```text
DELETE Order#100 in transaction A
@PostRemove runs
Error occurs
ROLLBACK transaction A
Order#100 still exists in the database
```

This is why **you do not send an "OrderDeleted" webhook directly from PostRemove**.

## 22. Soft delete is not the @Remove lifecycle

Many systems merely mark:

```java
private Instant deletedAt;
```

and:

```java
public void softDelete(Instant now) {
    this.deletedAt = now;
}
```

Then JPA executes an **UPDATE**, not a DELETE.

Therefore:

- `@PreUpdate`/`@PostUpdate` may run.
- Do not expect the entity's `@PreRemove`/`@PostRemove` to run.
- The entity still has a row in the database.
- Read filters and uniqueness constraints must account for soft-delete status.

Do not put soft-delete business logic inside `@PreRemove` if the service never actually calls `em.remove()`.

## 23. `remove()` with NEW, MANAGED, or DETACHED entities

Lifecycle rules differ:

| State when `remove` is called | General behavior |
|---|---|
| Managed | Entity transitions to removed; delete callbacks follow rules |
| New | Row deletion for the new entity itself is typically ignored; cascade rules may still apply |
| Detached | Cannot be removed directly like a managed entity; may throw `IllegalArgumentException` |
| Removed | Repeated calls have specific semantics; do not treat as an automatic new DELETE |

Example:

```java
PurchaseOrder detached = ...;

em.remove(detached); // Not a valid pattern.
```

A common pattern:

```java
PurchaseOrder managed =
    em.find(PurchaseOrder.class, detached.getId());

if (managed != null) {
    em.remove(managed);
}
```

Or call `em.merge()` when justified, then remove the **managed copy**, while understanding merge and stale version implications.

## 24. Cascade REMOVE and callbacks on child entities

Example:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REMOVE
)
private List<OrderLine> lines;
```

When removing PurchaseOrder, the provider may cascade remove to OrderLine entities. Child entities with their own `@PreRemove`/`@PostRemove` callbacks may also be invoked.

However:

- Do not expect "every child PreRemove always runs before parent PreRemove" if the spec does not guarantee that order for your use case.
- Do not use child callbacks to make network calls to a secondary system.
- Database FK `ON DELETE CASCADE` is not equivalent to JPA cascade; rows deleted directly by the DB do not necessarily fire JPA entity callbacks.
- Bulk DELETE does not run per-entity remove callbacks/cascades under the JPA lifecycle.
- With lazy collections, the SQL count for cascading can be substantial.

If the business requires auditing every child deletion, design an event/outbox-based audit system or a database-level solution covering all write paths.

---

## 25. @PostLoad: the supporting callback

Beyond the three main pairs, JPA has:

```java
@PostLoad
private void afterLoad() {
    // After entity state is loaded / refreshed.
}
```

It can be useful to:

- Compute a `@Transient` value from freshly loaded scalar fields.
- Write diagnostic traces.
- Initialize an **object-private** cache without interfering with persistence semantics.

Do not use PostLoad to:

- Arbitrarily mutate associations.
- Send notifications on every SELECT query.
- Run another EntityManager query causing recursion.
- Assume the entity is always loaded from SQL on every `find()` (first-level cache may return the same managed instance without performing a new load).

**PostLoad differs from Pre/PostPersist, Update, and Remove**; it is included here to complete the lifecycle picture.

## 26. Flush-related timing

Operations:

```java
em.persist(order);
order.changeNote("New note");
em.remove(order);
```

do not necessarily issue SQL on each line. The persistence context can batch changes and flush when:

- The application explicitly calls `em.flush()`.
- The provider performs an auto-flush before a query per flush mode/semantics.
- The transaction proceeds to commit.
- An operation needs SQL early, such as obtaining a generated ID.
- Certain other lifecycle/locking operations require synchronization.

Thus you must distinguish **entity operations** from **database INSERT/UPDATE/DELETE**. Post callbacks track database operation milestones, while when a database operation happens is governed by flush and generation strategies.

## 27. FlushModeType.AUTO and COMMIT

JPA has key flush modes:

```java
FlushModeType.AUTO
FlushModeType.COMMIT
```

Overview:

- `AUTO` allows/requires the provider to preserve query consistency per flush mode semantics, often flushing before a query.
- `COMMIT` allows deferring synchronization until commit per semantics; the visibility of pending changes to query results before commit may not match what a caller expects.
- Calling `em.flush()` manually forces the provider to attempt synchronization right there.
- Queries, native SQL, and provider extensions have nuances that must be checked on the real stack.

Do not write tests shaped like:

```text
persist()
query()
assert @PostPersist always happened
```

without verifying the flush mode and whether the database operation actually took place.

## 28. Flush is not commit

```java
em.persist(order);
em.flush(); // SQL is synchronized into the DB transaction.
```

`@PostPersist` may already have run, yet:

```java
em.getTransaction().rollback();
```

can still undo the INSERT.

Thus these two statements differ:

- **The database operation was executed within the transaction**.
- **The transaction committed successfully and the data became durable**.

Every decision involving external side effects must distinguish these two milestones.

## 29. A typical update timeline

```mermaid
sequenceDiagram
    participant App as Application
    participant JPA as Provider
    participant DB as Database
    App->>JPA: find(Order#100)
    DB-->>JPA: Order state / version
    App->>JPA: order.changeNote(...)
    Note over JPA: Managed entity becomes dirty
    App->>JPA: flush()
    JPA->>JPA: @PreUpdate
    JPA->>DB: UPDATE ... WHERE version=old
    DB-->>JPA: Row updated
    JPA->>JPA: @PostUpdate
    App->>DB: COMMIT
    DB-->>App: Transaction succeeds
```

If an optimistic locking check fails, `@PostUpdate` must not be viewed as a "committed update" event. Exceptions and rollback semantics must be handled at the transaction boundary.

## 30. A typical remove timeline

```mermaid
sequenceDiagram
    participant App as Application
    participant JPA as Provider
    participant DB as Database
    App->>JPA: find(Order#100)
    App->>JPA: remove(order)
    JPA->>JPA: @PreRemove
    Note over JPA: Entity transitions to removed state
    App->>JPA: flush()
    JPA->>DB: DELETE Order#100
    DB-->>JPA: DELETE within transaction
    JPA->>JPA: @PostRemove
    App->>DB: COMMIT or ROLLBACK
```

If REMOVE cascades, the actual flow may involve multiple callbacks and DELETEs for related entities. Ordering and SQL count depend on the mapping and provider.

---

## 31. Place callbacks in the Entity or an Entity Listener?

There are two main forms:

**Inside the entity class:**

```java
@Entity
public class PurchaseOrder {

    // Fields and mappings...

    @PrePersist
    private void beforeInsert() {
        // ...
    }
}
```

**Inside a separate listener class:**

```java
public class OrderLifecycleListener {

    @PrePersist
    public void beforeInsert(PurchaseOrder entity) {
        // ...
    }
}
```

and attach the listener:

```java
@Entity
@EntityListeners(OrderLifecycleListener.class)
public class PurchaseOrder {

    // Fields, mappings...
}
```

The listener pattern avoids stuffing every diagnostic/auditing concern into the entity. However, callbacks still execute within the JPA lifecycle with the same restrictions; moving dangerous logic into a listener **does not make it any safer**.

## 32. Callback signature on an entity

Example:

```java
@PrePersist
private void assignDefaults() {
    // No parameters, void return.
}

@PreUpdate
private void touchUpdatedAt() {
    // No parameters, void return.
}
```

For callbacks declared in an entity or mapped superclass, the signature must follow JPA rules: a `void` method taking no parameters. Do not use:

```java
@PrePersist
public boolean beforePersist(PurchaseOrder order) {
    return true;
}
```

as an entity callback — invalid signature (return type and argument).

If you need to invoke parameterized behavior, the callback can call an ordinary helper method with available data, without turning that helper into an invalid lifecycle entry point.

## 33. Callback signature in a listener

In a listener class, a callback takes one argument representing the entity being processed (or `Object` per contract):

```java
public class OrderLifecycleListener {

    @PostPersist
    public void afterInsert(PurchaseOrder order) {
        // ...
    }

    @PostUpdate
    public void afterUpdate(PurchaseOrder order) {
        // ...
    }

    @PostRemove
    public void afterDelete(PurchaseOrder order) {
        // ...
    }
}
```

Here the method does not use the same signature as an entity callback. Putting `@PostPersist` on a no-argument method in a listener does not conform to the listener callback signature.

A listener class can be shared across multiple entities if its argument is designed appropriately, though unsafe casts should be avoided.

## 34. Complete listener for all six milestones

Example using Java Util Logging to demonstrate tracing **with no external side effects**:

```java
package com.example.orders;

import jakarta.persistence.*;
import java.util.logging.Logger;

public class OrderLifecycleListener {

    private static final Logger LOG =
        Logger.getLogger(OrderLifecycleListener.class.getName());

    @PrePersist
    public void prePersist(PurchaseOrder order) {
        LOG.fine(() -> "PrePersist id=" + order.getId());
    }

    @PostPersist
    public void postPersist(PurchaseOrder order) {
        LOG.fine(() -> "PostPersist id=" + order.getId());
    }

    @PreUpdate
    public void preUpdate(PurchaseOrder order) {
        LOG.fine(() -> "PreUpdate id=" + order.getId());
    }

    @PostUpdate
    public void postUpdate(PurchaseOrder order) {
        LOG.fine(() -> "PostUpdate id=" + order.getId());
    }

    @PreRemove
    public void preRemove(PurchaseOrder order) {
        LOG.fine(() -> "PreRemove id=" + order.getId());
    }

    @PostRemove
    public void postRemove(PurchaseOrder order) {
        LOG.fine(() -> "PostRemove id=" + order.getId());
    }
}
```

Attach to the entity:

```java
@Entity
@EntityListeners(OrderLifecycleListener.class)
public class PurchaseOrder {
    // Mapping as shown earlier.
}
```

In a real file, do not declare two duplicate `PurchaseOrder` classes; the snippet above simply shows the annotation to add to the entity from Section 5.

**Warning:** this listener logs traces when callbacks occur; it does not indicate that the transaction committed. Loggers can be enabled or disabled by configuration; do not use logs as an exactly-once audit ledger.

## 35. Listeners and entity callbacks can coexist

An entity has:

```java
@Entity
@EntityListeners(OrderLifecycleListener.class)
public class PurchaseOrder {

    // ...

    @PrePersist
    private void initializeTimestamps() {
        // ...
    }
}
```

and `OrderLifecycleListener` has its own `@PrePersist`. Both belong to the entity's lifecycle.

Notes:

- Callback invocation ordering rules exist across default listeners, superclass listeners, entity listeners, and entity callbacks.
- Do not build business invariants relying on unpredictable side effects across multiple callbacks.
- Within the same class, do not declare multiple methods for the **same callback event** in violation of specification rules.
- Keep the number of listeners reasonable and responsibilities well separated.

## 36. Mapped superclass and inherited callbacks

Example:

```java
@MappedSuperclass
public abstract class AuditedEntity {

    @Column(name = "created_at")
    protected Instant createdAt;

    @Column(name = "updated_at")
    protected Instant updatedAt;

    @PrePersist
    protected void onCreate() {
        Instant now = Instant.now();
        createdAt = now;
        updatedAt = now;
    }

    @PreUpdate
    protected void onModify() {
        updatedAt = Instant.now();
    }
}
```

Subclass entity:

```java
@Entity
public class PurchaseOrder extends AuditedEntity {

    @Id
    private Long id;

    private String note;

    protected PurchaseOrder() {}
}
```

Callbacks on a mapped superclass can apply to child entities under inheritance rules. This is a common way to reuse timestamp logic.

If an entity subclass declares a callback for the same event, you must understand callback inheritance/overriding rules in the spec to avoid unwanted duplication or suppression. In real designs, keep callback layers clear and run integration tests.

## 37. Default entity listeners

JPA also lets you configure **default entity listeners** via XML mapping metadata to apply to many entities in a persistence unit.

This can serve shared concerns, but also creates "hidden logic" when reading a Java class:

- An entity without `@EntityListeners` can still receive a default listener.
- Default listeners can run before entity-specific listeners per callback ordering rules.
- XML metadata can supplement or override annotation configuration depending on mapping settings.
- When debugging, inspect the persistence unit configuration if listeners run without being declared directly on the entity.

Here we only illustrate the concept; you do not need to read a specific project's configuration to understand the semantics.

## 38. @ExcludeDefaultListeners and @ExcludeSuperclassListeners

JPA supports:

```java
@ExcludeDefaultListeners
```

and:

```java
@ExcludeSuperclassListeners
```

allowing exclusion of default listeners or superclass listeners per specification rules.

Example:

```java
@Entity
@ExcludeDefaultListeners
public class InternalAuditLog {
    @Id
    private Long id;
}
```

And:

```java
@Entity
@ExcludeSuperclassListeners
public class SpecialDocument extends BaseDocument {
    // Excludes superclass-level entity listeners per semantics.
}
```

Do not confuse these annotations with "disable all callbacks":

- Callback methods declared in the entity have their own rules.
- Inherited callback methods and entity listener inheritance must be distinguished.
- Do not apply exclusions casually without understanding which audit behavior may be lost.

## 39. Listener ordering: avoid over-reliance

At a high level, JPA defines the groups:

1. Default listeners, if configured.
2. Listeners belonging to superclasses/hierarchy.
3. Entity-specific listeners.
4. Callback methods declared on the entity/mapped superclass per inheritance rules.

The specification defines invocation order across groups; however, **do not design a multi-step workflow relying on listener A mutating state and listener B reading it when a transparent method can be used instead**.

An important workflow should be orchestrated in an application service, with an explicit transaction and targeted tests.

---

## 40. What is allowed inside a callback?

For applications requiring portability, a lifecycle callback may modify **non-relationship state of the entity itself**.

Appropriate example:

```java
@PrePersist
private void setInitialTimestamp() {
    createdAt = Instant.now();
}
```

Or:

```java
@PreUpdate
private void normalizeCode() {
    if (note != null) {
        note = note.trim();
    }
}
```

Operations you **should avoid** inside a portable JPA callback:

- Creating/closing an EntityManager.
- Calling Query/EntityManager operations.
- Changing relationships to other entities.
- Traversing deep lazy graphs that trigger queries.
- Modifying other entities in the persistence context.
- Calling external services with side effects.
- Committing/rolling back transactions.
- Depending on flush ordering across multiple entities.

These restrictions exist because callbacks can be invoked by the provider during sensitive phases of the persistence lifecycle.

## 41. Why should you not query the DB in @PreUpdate?

Bad example:

```java
@PreUpdate
private void beforeUpdate() {
    long count = entityManager.createQuery(
        "select count(o) from PurchaseOrder o",
        Long.class
    ).getSingleResult();
}
```

Problems:

- An entity should not hold an EntityManager directly.
- The callback may be running inside flush; another query can trigger reentrancy/auto-flush.
- Some providers reject it or behave non-portably.
- The query may observe unpredictable snapshots/state.
- Performance can multiply N-fold when flushing many entities.

Put multi-table validation logic in services or database constraints and keep callbacks simple.

## 42. Why should you not modify associations in a callback?

Risky example:

```java
@PrePersist
private void beforePersist() {
    this.customer = entityManager.find(
        Customer.class, customerId
    );
}
```

The callback sits right on the flush/persist boundary; modifying relationships, querying other entities, or triggering cascades here can be provider-dependent.

Better approach:

```java
@Transactional
public PurchaseOrder createOrder(
        Long customerId, String note) {

    Customer customer = em.getReference(
        Customer.class, customerId
    );

    PurchaseOrder order =
        PurchaseOrder.create(note);

    order.assignCustomer(customer);
    em.persist(order);

    return order;
}
```

`assignCustomer()` is a hypothetical domain method to be implemented. Validation/authorization for the customer must happen in the service. Callbacks can still set `createdAt`/`updatedAt` scalar fields.

## 43. Do not invoke callback methods manually to replace JPA

A callback:

```java
@PrePersist
void setDefaults() {
    // ...
}
```

is invoked by the provider per lifecycle.

If the application calls it directly:

```java
order.setDefaults();
```

that is just a normal Java method call; it does not persist the entity. The annotation name does not create a transaction, SQL, or an entity state transition.

If the domain needs defaults assigned before persist as well, extract the logic into an explicit method and call it from the callback or factory:

```java
private void initializeDefaults() {
    // ...
}

@PrePersist
void beforeInsert() {
    initializeDefaults();
}
```

Still, avoid duplicate logic that diverges between factory, service, and callback.

## 44. Is calling setters inside a callback safe?

In PrePersist/PreUpdate, modifying basic fields is typically a valid use case.

However:

- Do not call domain methods with side effects outside the entity.
- Do not update `@Version` manually.
- Do not modify association collections arbitrarily.
- Do not create callback loops via EntityManager operations.
- If a setter performs validation, ensure validation relies only on data already available on the entity.
- Verify that field changes made in callbacks are recorded by the provider on the target DB.

A callback incrementing a counter in PreUpdate:

```java
@PreUpdate
void incrementCounter() {
    updateCount++;
}
```

can make the callback part of dirty state. If the business treats `updateCount` as a revision number, use `@Version` instead of building a duplicate custom "version".

## 45. What if a callback method throws an exception?

Example:

```java
@PrePersist
private void validateLocalState() {
    if (note != null && note.length() > 500) {
        throw new IllegalStateException(
            "Note is too long"
        );
    }
}
```

An unchecked exception thrown from a callback while a transaction is active can cause the persistence operation to fail and the transaction to be marked rollback/rollback-only according to JPA semantics.

Distinguish between:

- **Domain validation:** should be handled in service/DTO validation for early, understandable errors.
- **Database constraint:** the final line of defense for data.
- **Callback failure:** may arise late at flush/commit and be harder to map into user-facing messages.

Do not catch exceptions inside a callback and try to keep writing invalid state.

## 46. Callbacks can run during commit

If the application does not call `flush()` manually, database writes may occur at transaction commit, triggering Pre/PostUpdate/Remove callbacks at that point.

This explains why:

- A business method has already returned, yet an exception emerges from the transaction interceptor.
- Callback logs have timestamps close to commit time.
- Log ordering between the service and callbacks can differ from expectations.
- Tests that only call setters without flushing or committing do not see update callbacks.
- You must not trigger external side effects before the transaction completes.

**Callback timing is tied to JPA persistence synchronization, not to the line of source code that created the state change.**

## 47. Callbacks and rollback

Suppose:

```java
@PostUpdate
void afterUpdate() {
    LOG.info("Updated Order");
}
```

If a constraint violation occurs on another entity after the callback and the transaction rolls back, the log entry above still remains because logging does not participate in the DB transaction.

It may still be useful if the message explicitly says "UPDATE SQL issued"; however, it is **wrong** if the log is treated as business proof that the Order was updated successfully.

To record durable auditing only for committed operations, consider an audit entity/outbox in the **same transaction** or CDC/DB auditing mechanisms.

---

## 48. Callbacks are not domain events

A domain event such as `OrderPaid` describes **business meaning**. A `@PostUpdate` callback only says **an entity went through a database UPDATE**.

The two events differ:

| Question | JPA callback | Domain event |
|---|---|---|
| Was an entity just INSERTed? | `@PostPersist` | May have no corresponding domain event |
| Did Order change from NEW → PAID? | Knows only UPDATE, does not understand transition | `OrderPaid` expresses it clearly |
| Has the transaction committed? | Not proven | Needs outbox/after-commit mechanism |
| Is the update a no-op? | Callback may not run | Business command may still have its own event |
| Bulk SQL affects 1,000 rows? | No per-entity callbacks | Can publish a business batch event |
| Domain invariants across multiple entities? | Not suitable | Orchestrated in service/domain layer |

Do not use `@PostUpdate` to emit "OrderPaid" on every UPDATE, because `note`, `address`, or `status` could all have changed.

## 49. Transactional outbox for reliable events

A pattern:

```text
Transaction:
    update Order
    INSERT OutboxMessage(OrderPaid)
    COMMIT both

Background publisher:
    read committed OutboxMessage
    publish event to broker
    mark delivered / retry
```

The key is that **the Order change and OutboxMessage are stored in the same DB transaction**. On rollback, both disappear.

A conceptual service example:

```java
@Transactional
public void payOrder(long orderId) {
    PurchaseOrder order =
        em.find(PurchaseOrder.class, orderId);

    order.markPaid();

    OutboxMessage event = OutboxMessage.of(
        "OrderPaid",
        order.getId().toString()
    );

    em.persist(event);
}
```

`OutboxMessage` is a hypothetical entity/domain helper to be implemented. In a real system, you need a payload, unique event ID, idempotency, retries, and proper transaction boundaries.

**You do not necessarily need a callback to create an outbox event.** The application service knows exactly which business command occurred, making it a clearer place.

## 50. Spring @TransactionalEventListener differs from JPA lifecycle callbacks

Spring provides:

```java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT
)
public void onOrderPaid(OrderPaidEvent event) {
    // ...
}
```

This is a **Spring** mechanism, not a Jakarta Persistence lifecycle annotation.

Advantage: it can process an application event after the transaction commits successfully per the chosen phase.

However, limits remain:

- If the process crashes right after commit before handling/publishing, the event can be lost.
- An `AFTER_COMMIT` callback does not itself guarantee durable delivery to a broker.
- If reliable delivery across restarts is required, a **transactional outbox** is usually more appropriate.
- Operations requiring a new DB transaction after commit must manage a separate transaction boundary.

Do not treat `@PostPersist` as equivalent to `@TransactionalEventListener(AFTER_COMMIT)`.

## 51. Hibernate events and JPA callbacks

Hibernate provides mechanisms such as event listeners, interceptors, and ORM-specific annotations. They can expose richer metadata or deeper visibility into SQL and dirty state.

However:

- `@PrePersist`/`@PostPersist`, etc. are standard Jakarta Persistence APIs.
- Hibernate event APIs are **provider-specific**.
- Spring Data auditing annotations are not JPA lifecycle annotations either.
- Database triggers run at the database layer, not inside the JPA provider.

When documentation says "listener", specify whether it refers to a **JPA entity listener, Hibernate event listener, Spring transaction event listener, or database trigger**.

## 52. Spring Data auditing and JPA callbacks

Spring Data JPA supports:

```java
@CreatedDate
private Instant createdAt;

@LastModifiedDate
private Instant lastModifiedDate;
```

commonly combined with `AuditingEntityListener` and `@EnableJpaAuditing` configuration in Spring Data JPA.

That is **a Spring Data auditing solution**, not a built-in feature enabled merely by `@Column` or `@Version`.

If a project uses Spring Data auditing, do not add another custom callback also writing `createdAt`/`updatedAt` without deciding who owns those fields.

A single audit pipeline is easier to test and maintain than two listeners writing timestamps concurrently.

---

## 53. Bulk JPQL UPDATE skips per-entity callbacks

Example:

```java
int changed = em.createQuery(
    """
    update PurchaseOrder o
       set o.note = :note
     where o.status = :status
    """
)
.setParameter("note", "Batch changed")
.setParameter("status", OrderStatus.NEW)
.executeUpdate();
```

This is a **bulk JPQL UPDATE**.

It does not traverse each managed entity to invoke `@PreUpdate`/`@PostUpdate` like dirty checking does.

Consequences:

- Callback-managed `updatedAt` may remain unchanged.
- `@Version` does not increment automatically via managed entity lifecycle.
- Previously loaded managed instances may become stale.
- Per-row entity listeners cannot serve as the audit source of truth for bulk operations.
- Domain methods and per-entity validation are not called.

If timestamps or versions are needed for a bulk update, put that logic in the SQL/JPQL statement or choose another strategy.

## 54. Bulk JPQL DELETE also skips callbacks

Example:

```java
int deleted = em.createQuery(
    """
    delete from PurchaseOrder o
    where o.status = :status
    """
)
.setParameter("status", OrderStatus.CANCELLED)
.executeUpdate();
```

This is a direct bulk DELETE.

Do not assume:

- Every Order is loaded into the EntityManager.
- `@PreRemove`/`@PostRemove` runs per row.
- JPA cascade REMOVE runs for every child.
- `@PreRemove` can block deletion based on domain state.
- The persistence context is automatically synchronized with the bulk delete result.

Database foreign keys or triggers still apply under DB semantics, but that is a separate path from JPA callbacks.

## 55. CriteriaUpdate and CriteriaDelete are also bulk DML

Example:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaUpdate<PurchaseOrder> update =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> o = update.from(PurchaseOrder.class);

update.set(o.get("note"), "Batch");
update.where(
    cb.equal(o.get("status"), OrderStatus.NEW)
);

em.createQuery(update).executeUpdate();
```

This **does not become a per-entity lifecycle update** merely because the Criteria API is used instead of a JPQL string.

Similarly, `CriteriaDelete` does not automatically trigger per-entity remove callbacks.

When updating many rows directly, you need a dedicated audit mechanism for bulk operations, or database triggers/CDC if coverage across all write paths is required.

## 56. Native SQL and JDBC outside JPA

If a batch job runs:

```sql
UPDATE purchase_orders
SET note = 'changed'
WHERE status = 'NEW';
```

directly via JDBC or a stored procedure:

- The JPA provider does not see per-entity lifecycle transitions.
- There is no `@PreUpdate`/`@PostUpdate` per row.
- Previously loaded managed entities may be stale.
- `@Version` may not be updated per policy if the SQL omits the version column.

If you need to audit **every change from every writer**, an approach relying solely on JPA listeners is insufficient.

## 57. Database triggers vs. JPA callbacks

A trigger:

```sql
CREATE TRIGGER ...
AFTER UPDATE ON purchase_orders
...
```

runs when the database executes an update under DB semantics, including updates not created by JPA.

Advantages:

- Can cover JDBC, native SQL, and bulk DML.
- Lives close to the data.
- Can write audit rows within the DB transaction.

Limitations:

- SQL/trigger syntax is DBMS-dependent.
- Does not automatically know application user/business context unless passed explicitly.
- Difficult to express multi-entity domain events without careful design.
- Trigger errors or locking can affect transactions.
- Not equivalent to an after-commit event publisher.

JPA callbacks and triggers serve different scopes of responsibility.

## 58. A mapped entity update may not even issue SQL UPDATE

Some entity operations:

```java
em.persist(entity);
em.remove(entity);
```

within the same transaction before flush may cause the provider to optimize away creating the row altogether or apply a different operation sequence per lifecycle semantics.

Do not use a rigid formula like "every `persist()` always produces 1 INSERT, and every `remove()` always produces 1 DELETE" to infer callback/SQL counts in all cases.

Testing special lifecycles requires identifying entity state, flush mode, cascades, and generation strategy.

---

## 59. Callbacks can distort audit counts

A dashboard incrementing a variable:

```java
@PostPersist
void increaseCounter() {
    counter.incrementAndGet();
}
```

and treating it as "number of Orders successfully created" will be wrong when transactions roll back.

Even without rollbacks, an in-JVM counter:

- Does not cover other nodes.
- Does not survive restarts.
- Counts events differently from bulk write paths.
- Does not carry exact commit business semantics.

If metrics are needed, callbacks can observe events representing **lifecycle attempts/SQL operations**, provided the metric is named accurately and not used as a financial ledger.

## 60. Callbacks and exception handling

Example:

```java
@Transactional
public void changeOrder(long id) {
    PurchaseOrder order =
        em.find(PurchaseOrder.class, id);

    order.changeNote("New");
    // SQL may run at commit outside the method body.
}
```

If `@PreUpdate` throws an exception at flush/commit, a transaction interceptor may raise the error **after the method body has returned**, at commit time.

Therefore, exception handling belongs at the appropriate transaction boundary/caller, not merely wrapped around `order.changeNote(...)`.

After a persistence/flush failure, do not continue using the same transaction as if no error occurred. Roll back and start a fresh unit of work when safe retry is needed.

## 61. Callbacks and thread safety

An entity listener may be instantiated/retained by the provider under its own management rules and invoked across multiple concurrent transactions.

Do not store mutable per-request state in instance fields of a listener:

```java
public class BadListener {
    private Long lastOrderId; // Easily becomes shared mutable state.

    @PostPersist
    public void afterPersist(PurchaseOrder o) {
        lastOrderId = o.getId();
    }
}
```

Do not use `lastOrderId` as state for the current request; another transaction may invoke the listener on a reused instance.

Safer approach:

- Use only local variables inside callbacks.
- Read scalar fields from the entity passed in.
- Use thread-safe logging/tracing infrastructure.
- If request identity is needed, pass it via a clearly designed application context; avoid silently relying on thread-locals in async environments without propagation.

---

## 62. A complete example of all entity callbacks

The example below illustrates **timestamps + tracing**, with no external side effects.

```java
package com.example.orders;

import jakarta.persistence.*;
import java.time.Instant;
import java.util.logging.Logger;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    private static final Logger LOG =
        Logger.getLogger(PurchaseOrder.class.getName());

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private Long version;

    @Column(nullable = false)
    private String status = "NEW";

    private String note;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    protected PurchaseOrder() {}

    public static PurchaseOrder create(String note) {
        PurchaseOrder o = new PurchaseOrder();
        o.note = note;
        return o;
    }

    public Long getId() { return id; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getUpdatedAt() { return updatedAt; }

    public void changeNote(String newNote) {
        note = newNote;
    }

    @PrePersist
    private void prePersist() {
        Instant now = Instant.now();
        createdAt = now;
        updatedAt = now;
        LOG.fine("PrePersist: id may be absent");
    }

    @PostPersist
    private void postPersist() {
        LOG.fine("PostPersist: id=" + id);
    }

    @PreUpdate
    private void preUpdate() {
        updatedAt = Instant.now();
        LOG.fine("PreUpdate: id=" + id);
    }

    @PostUpdate
    private void postUpdate() {
        LOG.fine("PostUpdate: id=" + id);
    }

    @PreRemove
    private void preRemove() {
        LOG.fine("PreRemove: id=" + id);
    }

    @PostRemove
    private void postRemove() {
        LOG.fine("PostRemove: id=" + id);
    }

    @PostLoad
    private void postLoad() {
        LOG.fine("PostLoad: id=" + id);
    }
}
```

In a real application:

- Attach only the callbacks actually needed.
- Audit timestamps can be managed in services or Spring auditing.
- All external side effects use transaction-safe patterns.
- Avoid excessive logging on hot paths.
- Do not mix `System.out.println` into financial auditing.
- Do not use callbacks for authorization checks.

## 63. Sample usage flow

In a service:

```java
@Transactional
public Long create(String note) {
    PurchaseOrder order =
        PurchaseOrder.create(note);

    em.persist(order);
    em.flush();

    return order.getId();
}
```

On creation, PrePersist/PostPersist may appear around the INSERT milestone.

Update:

```java
@Transactional
public void update(long id, String note) {
    PurchaseOrder order =
        em.find(PurchaseOrder.class, id);

    order.changeNote(note);
    em.flush();
}
```

If the entity is dirty and an UPDATE occurs, PreUpdate/PostUpdate may be invoked.

Delete:

```java
@Transactional
public void delete(long id) {
    PurchaseOrder order =
        em.find(PurchaseOrder.class, id);

    if (order != null) {
        em.remove(order);
        em.flush();
    }
}
```

PreRemove/PostRemove belong to the remove/delete path.

**Do not combine these three operations into a single transaction and assume each callback always appears exactly once in that exact order**; the simple examples assume each service call runs in its own transaction, the entity already exists for update/delete, and no other logic interferes.

---

## 64. Testing @PrePersist and @PostPersist

An integration test should verify:

1. Create a transient PurchaseOrder.
2. Call `em.persist()`.
3. `createdAt` is populated by the callback.
4. Call `em.flush()` to force SQL INSERT when needed.
5. `id` is assigned after the insert milestone, especially with IDENTITY.
6. `@PostPersist` callback may have run.
7. Roll back or commit depending on the test goal.

An important point: if the test rolls back **after PostPersist**, do not expect the Order to remain in the database.

This kind of test verifies storage/lifecycle behavior, not business audit delivery.

## 65. Testing @PreUpdate and @PostUpdate

Scenario:

1. Seed Order and commit.
2. Open a fresh persistence context/transaction.
3. `em.find()` the Order.
4. Modify a basic field to a genuinely different value.
5. `em.flush()`.
6. Observe the new `updatedAt` and corresponding update callbacks.
7. Commit and reload in a fresh persistence context to compare final state.

Also test a **no-op update**:

```java
order.changeNote(order.getNote());
em.flush();
```

Do not write an assertion like "PostUpdate always increments once because the setter was called". Verify **whether SQL UPDATE was actually emitted** on the real provider.

## 66. Testing @PreRemove and @PostRemove

Scenario:

1. Seed a committed Order.
2. Load the managed entity in a new transaction.
3. Call `em.remove()`.
4. Flush to synchronize DELETE.
5. Observe callbacks before/after delete.
6. Roll back once to prove PostRemove does not mean a committed deletion.
7. In another test, commit, open a fresh persistence context, and verify the row is gone.

With cascade remove, create child entities and check whether they receive their own lifecycle callbacks, while avoiding assertions on ordering across multiple entity callbacks unless a required contract guarantees it.

## 67. One way to observe callbacks in integration tests

To test without network side effects, you can use a *test-only trace collector* using local state injected via test infrastructure or a `@Transient` trace recorded on the entity.

Illustrative snippet in a test entity:

```java
@Transient
private List<String> callbackTrace = new ArrayList<>();

@PrePersist
private void onPrePersist() {
    callbackTrace.add("prePersist");
}

@PostPersist
private void onPostPersist() {
    callbackTrace.add("postPersist");
}
```

After `persist/flush`, you can check:

```java
assertTrue(
    entity.getCallbackTrace().contains("prePersist")
);
assertTrue(
    entity.getCallbackTrace().contains("postPersist")
);
```

This is test scaffolding:

- Requires getters, imports, and a complete test entity.
- The `@Transient` trace list is not saved to the database.
- After detach/reload, the list may be re-initialized and will not reflect past transaction history.
- Do not use this list as a production auditing system.
- Do not declare multiple callback methods for the same event in **one class** that conflict with other example callbacks.

## 68. Testing callback timing with flush

A test may record traces:

```text
call persist
check current trace
call flush
check current trace
commit
```

However, **not all DBs/providers emit SQL at the same moment**. With IDENTITY, PostPersist may have already run at persist. With sequence/preallocation, INSERT may be deferred until flush.

Tests should assert **what the standard guarantees**:

- PrePersist before INSERT.
- PostPersist after INSERT.
- ID is assigned per semantics when insert completes.
- PostPersist does not prove commit.
- Pre/PostUpdate are tied to database UPDATE.
- Pre/PostRemove are tied to delete lifecycle/database DELETE.

Do not hardcode "PostPersist must appear strictly after the flush call in every environment".

## 69. Testing transaction rollback

An important test:

```java
EntityTransaction tx = em.getTransaction();

tx.begin();

PurchaseOrder order =
    PurchaseOrder.create("Rollback example");

em.persist(order);
em.flush(); // PostPersist may have already run.

Long id = order.getId();

tx.rollback();

em.clear();

PurchaseOrder afterRollback =
    em.find(PurchaseOrder.class, id);

// Expect no corresponding committed Order.
```

The snippet assumes a RESOURCE_LOCAL EntityManager and no pre-existing committed row with the same ID. In real integration tests, manage fixtures and EntityManager state properly.

Message: callbacks may already have executed even when the transaction rolls back; that is not a JPA bug.

## 70. Testing that bulk UPDATE does not invoke callbacks

1. Seed Order and commit.
2. Execute a JPQL bulk UPDATE on Order in another transaction.
3. Verify SQL/rows updated.
4. Do not expect per-entity `@PreUpdate`/`@PostUpdate` to be called.
5. Clear the persistence context before reloading because bulk DML can leave managed state stale.

If the system relies on `updatedAt` from a callback, this test will reveal that the bulk path needs separate timestamp handling.

---

## 71. Common pitfalls

| Symptom | Possible cause | Resolution |
|---|---|---|
| `@PostPersist` ran but row does not exist | Transaction rolled back after INSERT | Do not treat PostPersist as after-commit |
| Email sent while Order was not committed | Side effect inside callback | Outbox/after-commit strategy |
| `@PrePersist` sees null id | IDENTITY or generator has not assigned ID yet | Do not require ID in PrePersist; read after insert |
| `@PreUpdate` did not run after setter | No dirty SQL UPDATE | Check state and flush |
| `@PostUpdate` did not run on bulk JPQL | Bulk skips per-entity callbacks | Use managed lifecycle or dedicated bulk audit |
| `@PreRemove` did not run on soft delete | Soft delete is an UPDATE | Use domain command/update semantics |
| `@PostRemove` did not run after native DELETE | Deletion outside JPA lifecycle | Triggers/CDC/auditing on that write path |
| Callback exists but logs do not appear | Logging level/filter disabled | Check logger configuration |
| Callback called at commit, not at setter | Dirty checking/flush timing | Do not tie callback timing to setters |
| Callback throws after service method returns | Exception during flush/commit | Handle at transaction boundary |
| Listener queries DB causing recursion | Query/EntityManager inside callback | Move logic to service |
| Callback modifies collection causing odd behavior | Non-portable relationship mutation | Modify only scalar local state |
| Two listeners set different timestamps | Overlapping ownership | Keep only one audit mechanism |
| @Version corrupted after callback | App incremented version manually | Let provider manage @Version |
| IDENTITY triggers PostPersist earlier than expected | Early INSERT executed | Test SQL milestones, not just flush calls |
| Test does not see update callbacks | Not flushed/committed yet | Call flush inside transaction to observe |
| Listener retains previous request's state | Shared mutable listener field | Avoid instance mutable state |
| Child callbacks do not follow expected order | Cascade/flush ordering | Do not rely on cross-entity ordering |
| DB FK cascade does not invoke child callbacks | DB deletes directly; JPA does not manage each child | Distinguish DB cascade from JPA cascade |
| Calling remove on detached entity errors | `remove` requires managed entity | Load/merge per proper lifecycle |
| PostLoad does not run on second find | First-level cache returns managed instance | Understand load/refresh semantics |
| Rollback occurs yet metric incremented | Non-transactional counter | Name metric accurately or use durable audit |
| @TransactionalEventListener confused with JPA | Different framework layer | Distinguish callbacks vs. after-commit |
| Outbox event emitted before commit | Publisher does not read committed outbox | Publisher reads committed records |
| Native SQL skips version | Bypasses @Version management | Consistent policy across all write paths |
| Bulk DELETE does not JPA-cascade | Bulk DML does not invoke entity lifecycle | Use `em.remove` or appropriate DB constraints |
| Callbacks break when switching providers | Relied on out-of-spec extensions/timing | Keep semantics portable and test |

## 72. Exercise 1: PrePersist and IDENTITY

Entity has:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;

@PrePersist
void callback() {
    System.out.println(id);
}
```

**Question:** Can you guarantee printing a non-null ID?

**Answer:** No. With IDENTITY, the ID is normally assigned only after INSERT. Do not build logic relying on a generated ID in PrePersist.

## 73. Exercise 2: PostPersist and rollback

Transaction:

```java
em.persist(order);
em.flush(); // PostPersist has run.
throw new RuntimeException();
```

**Question:** Does the callback prove the Order exists durably?

**Answer:** No. The transaction will roll back; PostPersist is not equivalent to after-commit.

## 74. Exercise 3: PreUpdate not invoked

A managed Order:

```java
order.changeNote(order.getNote());
em.flush();
```

**Question:** Can you expect PreUpdate to definitely run?

**Answer:** No. If the provider determines the entity is not dirty and emits no database UPDATE, there is no reason to invoke update callbacks.

## 75. Exercise 4: Soft delete

Service:

```java
order.softDelete(Instant.now());
```

and JPA executes an UPDATE on column `deleted_at`.

**Question:** Which callbacks apply?

**Answer:** Because the persistence operation is UPDATE, PreUpdate/PostUpdate may apply. Not PreRemove/PostRemove unless the remove lifecycle is actually used.

## 76. Exercise 5: Bulk update

```jpql
UPDATE PurchaseOrder o
SET o.status = 'CANCELLED'
WHERE o.status = 'NEW'
```

**Question:** Does PostUpdate automatically run for 10,000 rows?

**Answer:** No. JPQL bulk DML bypasses per-entity callbacks.

## 77. Exercise 6: Listener and entity method

An entity has `@EntityListeners(TraceListener.class)` and a `@PrePersist` method directly on the entity.

**Question:** Can both callback layers apply?

**Answer:** Yes, according to JPA listener/callback ordering rules. Avoid multiple methods for the same event in the same class and avoid business dependencies on side effects between listeners.

## 78. Exercise 7: Audit event

Requirement: after OrderPaid commits, send a Kafka message, without losing the event on process crash.

**Question:** Should it be sent inside `@PostUpdate`?

**Answer:** No. Callbacks do not guarantee commit; a transactional outbox or equivalent durable delivery mechanism is needed. An after-commit hook alone does not guarantee durability across crashes.

## 79. Exercise 8: Relation mutations

Inside `@PrePersist`, a developer calls `em.find(Customer.class, id)` and assigns the association.

**Question:** Is this a good portable design?

**Answer:** No. Portable lifecycle callbacks should avoid EntityManager/Query operations and relationship mutations; attach associations in the application service before persist.

## 80. Exercise 9: Callback updating version

An entity has `@Version Long` and `@PreUpdate` manually increments version.

**Question:** Is this valid?

**Answer:** No. Version must be managed by the provider; the application must not manually adjust a persistent entity's version.

## 81. Exercise 10: JPA cascade vs. DB cascade

Database `ON DELETE CASCADE` deletes OrderLines when Order is deleted, yet OrderLine has `@PostRemove`.

**Question:** Is each OrderLine's listener guaranteed to run?

**Answer:** No, if child rows are deleted directly by the database cascade and JPA does not execute the remove lifecycle on each OrderLine. Distinguish DB cascade from JPA cascading.

---

## 82. Code review checklist

**Entity callbacks**

- Are `@PrePersist`/`PostPersist`/`PreUpdate`/`PostUpdate`/`PreRemove`/`PostRemove` used properly?
- Are method signatures valid for an entity or listener?
- Are there duplicate callbacks for the same event in one class?
- Does PrePersist accidentally depend on a generated IDENTITY ID?
- Does the callback mutate only scalar state of the entity itself when needed?
- Is another callback/default listener writing the same field?

**Timing**

- Does the logic distinguish `persist`, `flush`, database DML, and `commit`?
- Are Post callbacks mistakenly called "after commit"?
- Do updates occur only when the entity is dirty and an UPDATE runs?
- Are flush mode, cascades, and provider/generator timing accounted for?
- Do tests explicitly flush/commit at the milestones being observed?

**Transaction safety**

- Are there email/Kafka/webhook/HTTP calls inside callbacks?
- Is there awareness that callbacks can run and then roll back?
- Are exceptions in callbacks handled at the transaction boundary?
- Is `@Version` wrongly incremented inside a callback?
- Does bulk/native SQL bypass callbacks?
- Do important events have an outbox/CDC strategy?

**Operations**

- Do callbacks query EntityManager, mutate associations, or pull large lazy graphs?
- Does any listener hold shared mutable state?
- Are logs mistaken for an audit ledger?
- Are there tests against a real database/provider?
- Are Spring auditing, Hibernate events, and JPA callbacks clearly distinguished?

## 83. Solution selection diagram

```mermaid
flowchart TD
    A[Need processing when an entity changes] --> B{What is the goal?}
    B -->|Set scalar defaults/timestamps| C[PrePersist / PreUpdate]
    B -->|Trace lifecycle SQL| D[Pre/Post callbacks + logger]
    B -->|Multi-entity business validation| E[Application service + DB constraints]
    B -->|Post-commit event needing durability| F[Transactional outbox / CDC]
    B -->|Cover bulk/native/JDBC writers| G[DB auditing / triggers / CDC]
    C --> H[Verify flush/rollback semantics]
    D --> H
    E --> H
    F --> H
    G --> H
    H --> I[Integration test with real DB]
```

## 84. Summary

The three pairs of JPA callbacks are:

```java
@PrePersist  / @PostPersist
@PreUpdate   / @PostUpdate
@PreRemove   / @PostRemove
```

Simple usage:

```java
@PrePersist
private void beforeInsert() {
    Instant now = Instant.now();
    createdAt = now;
    updatedAt = now;
}

@PreUpdate
private void beforeUpdate() {
    updatedAt = Instant.now();
}
```

Callbacks can be moved to an entity listener:

```java
@EntityListeners(OrderLifecycleListener.class)
@Entity
public class PurchaseOrder {
    // ...
}
```

Key takeaways:

1. **Pre/Post are JPA lifecycle milestones**, not promises that the transaction has committed successfully.
2. **PrePersist runs before INSERT, PostPersist after INSERT**; with generated IDs, do not rely on `id` in PrePersist.
3. **Pre/PostUpdate are tied to database UPDATE**, not every Java setter; dirty checking and flush decide.
4. **PreRemove runs before remove/delete, PostRemove after DELETE**, yet rollback can still occur.
5. **Flush is not commit**; Post callbacks may run and then the entire transaction rolls back.
6. **In-entity callbacks and entity listeners have different signatures**; listeners follow JPA ordering and inheritance rules.
7. **Portable callbacks should be limited to non-relationship state of the entity itself**; avoid EntityManager queries, relationship mutations, and external side effects.
8. **Bulk JPQL/Criteria/native DML do not go through per-entity lifecycle callbacks**, so callbacks cannot serve as the sole audit mechanism across all write paths.
9. **Soft delete is typically an UPDATE**, while JPA remove and database `ON DELETE CASCADE` have distinct semantics.
10. **Domain events, Kafka/email, and durable auditing require transaction-safe architecture**, usually a transactional outbox when delivery guarantees are needed.
11. **Spring Data auditing, Spring transaction event listeners, and Hibernate event APIs are not the same as JPA lifecycle callbacks.**
12. **Test with a real EntityManager and database**, observing flush milestones, rollback, generated IDs, dirty checking, and cascades instead of guessing from source lines.

Understanding **the moments before and after persist, update, and remove** lets you use lifecycle callbacks in their proper role: concise for metadata and internal tracing, without turning a persistence milestone into a declaration of transaction success or a business event. That distinction keeps JPA systems maintainable, reduces concurrency bugs, and prevents erroneous side effects on rollback.
