# The Role of Callbacks and Entity Listeners

In JPA, an entity does not merely hold data mapped to columns. An entity also goes through a **lifecycle**: being created, placed into a persistence context, loaded from the database, modified, synchronized via flush, and removed. JPA provides **lifecycle callbacks** and **entity listeners** so that applications can execute controlled amounts of processing at specific milestones in that lifecycle.

For example, before saving a new Book, the application wants to normalize the title and record the creation timestamp:

```java
@PrePersist
void beforeInsert() {
    title = title.trim();
    createdAt = Instant.now();
}
```

Or if we want to reuse the same timestamp-recording rule across multiple entities, we extract the logic into a listener:

```java
@EntityListeners(AuditListener.class)
@Entity
public class Book {
    // ...
}
```

The two mechanisms are related, yet their roles differ:

- **Lifecycle callback inside an entity**: a method of the entity itself, typically used when the rule is tightly coupled to the state and local invariants of that entity type.
- **Entity listener**: a separate class invoked by JPA when an entity passes through a lifecycle event, suitable for logic repeated across multiple entity types such as field normalization, timestamps, or simple audit metadata.

Crucially, **a callback is neither a method that runs after commit nor a general-purpose business event handler**. It may run before SQL, after SQL but **before the transaction commits**, or at the time the entity is loaded into the context. If the transaction rolls back, JPA does not automatically "undo" side effects outside the database that the callback performed.

The lesson **"The Role of Callbacks and Entity Listeners"**, in the **Lifecycle Events** chapter of the **Data Persistence Relational Access ORM JPA** topic, explains all seven standard callback events, how to write callbacks in entities and separate listeners, invocation/inheritance ordering, boundaries of callback code, relationships with flush, cascade, merge, bulk DML, native SQL, auditing, Spring Data JPA, and integration testing.

The examples use Java 17+ and Jakarta Persistence (`jakarta.persistence`). JPA 2.x projects use the corresponding `javax.persistence` namespace. The exact timing of SQL emission, bytecode enhancement, and certain optimizations are **provider-specific** details, so logic that depends on SQL ordering must be measured and tested against the exact implementation.

---

## 1. Where do callbacks sit in the entity lifecycle?

Imagine a Book:

```text
new Book(...)
      │
      ▼
Transient/new: not yet managed
      │
      │ em.persist(book)
      ▼
@PrePersist
      │
      ▼
Managed in the persistence context
      │
      │ SQL INSERT (may occur at persist/flush)
      ▼
@PostPersist
      │
      │ SQL SELECT/refresh when loading the entity
      ▼
@PostLoad
      │
      │ Modify persistent attributes on managed Book
      ▼
Dirty managed state
      │
      │ flush / auto-flush / commit
      ▼
@PreUpdate
      │
      ▼
SQL UPDATE
      │
      ▼
@PostUpdate
      │
      │ em.remove(book)
      ▼
@PreRemove
      │
      │ SQL DELETE (may occur at flush)
      ▼
@PostRemove
      │
      ▼
Transaction may COMMIT or ROLLBACK
```

This is a **diagram illustrating the branches**; not every entity passes through all events in a straight line. For example:

- An entity created and then removed before an INSERT occurs may not have the same SQL/callback pair as an already-existing entity.
- `@PostLoad` occurs when an entity is loaded or refreshed; a newly persisted entity does not need to go through `@PostLoad` before insert.
- `@PreUpdate`/`@PostUpdate` are tied to the entity update operation and do not run simply because a setter was called if there is no actual persistent update.
- `@PostPersist`/`@PostUpdate`/`@PostRemove` refer to the result of the corresponding persistence operation; **they do not guarantee that the transaction has committed**.
- With cascading, callbacks of related entities may be triggered separately; you must not assume a fixed SQL/callback ordering between every parent and child.

Read each annotation as a **hook point for inserting local processing**, not as an independent lifecycle engine managing transactions in place of JPA.

## 2. The seven standard lifecycle callbacks

The basic annotations:

```java
import jakarta.persistence.PrePersist;
import jakarta.persistence.PostPersist;
import jakarta.persistence.PreUpdate;
import jakarta.persistence.PostUpdate;
import jakarta.persistence.PreRemove;
import jakarta.persistence.PostRemove;
import jakarta.persistence.PostLoad;
```

| Callback | When it is meaningful | Appropriate role |
| --- | --- | --- |
| `@PrePersist` | Before the entity is persisted/cascaded persist | Initialize default values, normalize attributes, creation timestamp |
| `@PostPersist` | After the entity's insert operation | Observe post-insert state, including generated IDs per specification semantics |
| `@PreUpdate` | Before updating a persistent entity | Normalize fields, set modification timestamp, check local state |
| `@PostUpdate` | After updating a persistent entity | Local post-update handling, **do not treat as after commit** |
| `@PreRemove` | Before removing an entity | Check local state prior to deletion |
| `@PostRemove` | After deleting an entity | Local post-delete handling, **do not treat as after commit** |
| `@PostLoad` | After the entity is loaded/refreshed in context | Recompute `@Transient` data or prepare read-only state |

The table expresses **event semantics**, not a guarantee that each annotation maps to an exact Java call site or a fixed number of SQL statements. For example, a provider may execute the insert immediately during `persist()` when it needs to obtain an ID from `GenerationType.IDENTITY`, or defer it until flush.

Standard JPA **does not have `@PostCommit` or `@PostRollback` lifecycle annotations** among these seven entity callbacks. If you need post-commit actions, use an appropriate transaction synchronization, application event, or outbox mechanism.

## 3. How does an in-entity callback differ from a separate listener?

An in-entity callback:

```java
@Entity
@Table(name = "books")
public class Book {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String title;

    @PrePersist
    private void normalizeOnInsert() {
        title = title.trim();
    }
}
```

The callback method has direct knowledge of the Book's own state and can modify non-relationship persistent fields of Book within JPA's portability limits.

A separate listener:

```java
public class BookListener {

    @PrePersist
    public void normalize(Book book) {
        book.normalizeTitle();
    }
}
```

Registration:

```java
@Entity
@EntityListeners(BookListener.class)
public class Book {
    // ...
    public void normalizeTitle() {
        title = title.trim();
    }
}
```

**In-entity callbacks** are suitable when:

- The logic applies only to Book.
- The rule belongs to Book's state invariants.
- Reuse across multiple entity types is not needed.
- You want to avoid external classes depending on private fields.

**Entity listeners** are suitable when:

- Multiple entities share similar audit/timestamp rules.
- You want to separate cross-cutting concerns from the domain entity.
- You want to swap configuration via annotations/XML.
- You want to declare callback listener ordering explicitly.

Neither mechanism **is portably permitted to call the database or arbitrary external services**.

## 4. A complete sample entity

Let us use Book, with an ID, version, title, price, and audit fields:

```java
package com.example.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;

@Entity
@Table(name = "books")
public class Book {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private Long version;

    @Column(nullable = false, length = 200)
    private String title;

    @Column(nullable = false, precision = 14, scale = 2)
    private BigDecimal price;

    @Column(nullable = false, updatable = false)
    private Instant createdAt;

    @Column(nullable = false)
    private Instant updatedAt;

    protected Book() {}

    public Book(String title, BigDecimal price) {
        rename(title);
        changePrice(price);
    }

    public Long getId() { return id; }
    public Long getVersion() { return version; }
    public String getTitle() { return title; }
    public BigDecimal getPrice() { return price; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getUpdatedAt() { return updatedAt; }

    public void rename(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Title is required");
        }
        title = value.trim();
    }

    public void changePrice(BigDecimal value) {
        Objects.requireNonNull(value, "price");
        if (value.signum() < 0) {
            throw new IllegalArgumentException("Negative price");
        }
        price = value;
    }

    @PrePersist
    private void onCreate() {
        Instant now = Instant.now();
        createdAt = now;
        updatedAt = now;
    }

    @PreUpdate
    private void onUpdate() {
        updatedAt = Instant.now();
    }
}
```

Reference schema:

```sql
CREATE TABLE books (
    id BIGINT PRIMARY KEY,
    version BIGINT NOT NULL,
    title VARCHAR(200) NOT NULL,
    price DECIMAL(14,2) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
```

Key generation syntax, `TIMESTAMP` types, and `Instant` mapping depend on the RDBMS/dialect. The DDL above describes the logical structure, not a complete ID-generation script for every database.

### Why put timestamps in callbacks?

- `@PrePersist` runs before insert, making it suitable for setting `createdAt` and `updatedAt` on a new entity.
- `@PreUpdate` runs when the provider processes an entity update, making it suitable for updating `updatedAt`.
- Not every setter call on a managed Book is guaranteed to result in a SQL UPDATE.
- Native/bulk SQL going straight to the database will not invoke these two callbacks.
- If the transaction rolls back, the timestamp values on the Java Book object may have changed, but the DB does not commit them.

When an application needs timezone/clock consistency or auditing with a specific user, additional structure is needed; `Instant.now()` merely illustrates the mechanism and does not guarantee a unified clock across the entire system.

## 5. Signature rules for callbacks placed in an entity

A lifecycle callback method on an **entity** or **mapped superclass** takes no parameters and returns `void`:

```java
@PrePersist
void beforePersist() {
    // ...
}
```

JPA allows callback methods with standard access modifiers and does not require `public`; using `private` inside an entity class is valid under the callback mechanism. You must comply with specification/provider constraints regarding non-static/non-final methods and the number of callbacks for the same event in the hierarchy.

An invalid signature:

```java
@PrePersist
String beforePersist() {
    return "created";
}
```

Another invalid signature:

```java
@PrePersist
void beforePersist(Book other) {
    // An entity callback does not accept this parameter.
}
```

An in-entity callback should not depend on a context/framework passing hidden parameters. It uses `this` directly.

### Per event on the same class

Do not declare two callback methods for the same event in the same entity class and assume they will always run in the order you expect:

```java
@PrePersist void a() {}
@PrePersist void b() {} // Does not follow valid callback rules for the same event.
```

When multiple steps are needed:

```java
@PrePersist
private void beforePersist() {
    normalizeTitle();
    initializeAuditFields();
}
```

Or split concerns into listener classes, with listener ordering defined appropriately.

## 6. Callback signatures in an entity listener

A **listener class** is a separate Java class whose lifecycle callback method takes **one entity instance parameter** and returns `void`:

```java
public class BookAuditListener {

    @PrePersist
    public void prePersist(Book book) {
        book.initializeAuditTime();
    }

    @PreUpdate
    public void preUpdate(Book book) {
        book.updateAuditTime();
    }
}
```

A more reusable approach is accepting an interface/base type:

```java
public interface Timestamped {
    void markCreated(Instant now);
    void markUpdated(Instant now);
}
```

```java
public class TimestampListener {

    @PrePersist
    public void beforeInsert(Object entity) {
        if (entity instanceof Timestamped value) {
            value.markCreated(Instant.now());
        }
    }

    @PreUpdate
    public void beforeUpdate(Object entity) {
        if (entity instanceof Timestamped value) {
            value.markUpdated(Instant.now());
        }
    }
}
```

This shows using an `Object` listener parameter for multiple types; the logic checks the interface to decide what to do. A project can alternatively use a mapped superclass/base class callback to reduce type checks.

**Note:** For a callback in a listener, the parameter is the entity; for a callback in an entity, the method takes no parameters. The two signatures are not interchangeable.

## 7. Registering with `@EntityListeners`

```java
import jakarta.persistence.Entity;
import jakarta.persistence.EntityListeners;

@Entity
@EntityListeners(TimestampListener.class)
public class Book implements Timestamped {
    // ...
}
```

Multiple listeners can be declared:

```java
@Entity
@EntityListeners({
    NormalizeListener.class,
    TimestampListener.class
})
public class Book {
    // ...
}
```

Listeners in the array are processed in declaration order within the scope of JPA's callback listener ordering rules. However, when inheritance, default listeners, or XML are involved, you must consider the full **callback order** rather than looking solely at the array on the entity.

A listener class must satisfy the provider's instantiation requirements, typically having a suitable no-argument constructor. A listener managed via CDI in a supported environment also has its own lifecycle/injection rules; you should not write listeners that rely on a Spring service being automatically injected when running in plain Java SE.

### Listeners are not the same as Spring application event listeners

`@EntityListeners` is a JPA annotation attached to the entity lifecycle. Spring's `@EventListener` or `@TransactionalEventListener` are application event mechanisms and do not share the same contract scope.

A JPA listener must not be treated as a receiver of a "committed business event".

## 8. The role of `@PrePersist`

`@PrePersist` is tied to an entity being persisted, including applicable cascade persist operations.

```java
@Entity
public class Customer {

    @Id
    @GeneratedValue
    private Long id;

    private String displayName;

    @PrePersist
    void normalizeName() {
        displayName = displayName.trim();
    }
}
```

When calling:

```java
Customer customer = new Customer(...);

em.getTransaction().begin();
em.persist(customer);
em.getTransaction().commit();
```

the callback may execute during `persist` processing, before the SQL INSERT.

### What is it good for?

- Trimming/canonicalizing scalar attributes.
- Setting default values for unset fields.
- Initializing timestamps.
- Checking a final local invariant before insert.
- Generating a simple derived persistent value from the entity's own current state.

### What should you avoid?

- Calling `em.persist(...)` on another entity.
- Running a query to ask the database whether an ID/username already exists.
- Sending emails or HTTP requests.
- Modifying the relationship graph inside the callback.
- Opening a new transaction.
- Mutating global static state to indicate a commit occurred.

These actions are either non-portable or make timing and transactions hard to control.

## 9. `@PrePersist` and auto-generated IDs

A common mistake:

```java
@PrePersist
void beforePersist() {
    auditLog("Creating book " + id);
}
```

If the ID is database-generated, such as `GenerationType.IDENTITY`, **the ID may not exist yet at `@PrePersist`**. Other ID generation strategies (sequence, table, assigned ID, UUID/provider-specific) have different assignment timings.

By contrast, `@PostPersist` is typically the right milestone for observing a primary key assigned after the insert operation.

For example:

```java
@PostPersist
void afterInsert() {
    // Can read the id assigned by the provider after INSERT.
}
```

However, `@PostPersist` should not be used to send a "Book has been permanently saved" notification, because the transaction **can still roll back**.

### Why don't timestamps need an ID?

`@PrePersist` is suitable for assigning timestamps or data that does not depend on a DB-generated ID. If an independent external ID is needed, the application can generate a UUID in a constructor/domain factory or a controlled callback, rather than relying on a database ID in `@PrePersist`.

## 10. The role of `@PostPersist`

`@PostPersist` is invoked after JPA executes the insert for the corresponding entity. This may happen during `persist` when an early INSERT is required, during `flush`, or during commit.

```java
@PostPersist
void afterInsert() {
    // Observe state after the persistence INSERT.
}
```

Applications sometimes use this callback to update a `@Transient` field computed from the ID. However, modifying persistent fields again after INSERT can trigger an extra UPDATE or provider-specific interactions, so it should not be treated as a general technique.

**`@PostPersist` is not after transaction commit.**

Consider:

```java
em.getTransaction().begin();

em.persist(book);
em.flush(); // SQL INSERT may run, @PostPersist may already have been called.

em.getTransaction().rollback();
```

Even though `@PostPersist` has occurred, the Book is not durably committed. If the callback sent an email at that point, the email will not automatically roll back.

### Milestones to remember

```text
@PrePersist
    ↓
SQL INSERT
    ↓
@PostPersist
    ↓
Transaction may COMMIT or ROLLBACK
```

Do not place external integration logic outside the transaction based solely on an annotation containing the word `Post`.

## 11. The role of `@PreUpdate`

`@PreUpdate` runs before a database update operation for an entity in the managed persistence lifecycle.

```java
@PreUpdate
void beforeUpdate() {
    updatedAt = Instant.now();
}
```

Suppose:

```java
Book book = em.find(Book.class, id);
book.rename("New title");

em.flush();
```

A provider may detect that Book is dirty and invoke `@PreUpdate` during flush, right before the SQL UPDATE.

### Does it run immediately when a setter is called?

No.

```java
book.rename("New title");
```

is a domain operation on a Java object; a setter does not automatically fire a lifecycle callback.

### Does it run if there is no persistent update?

Do not assume `@PreUpdate` runs merely because an entity was loaded or because you called a method that did not change state.

```java
Book book = em.find(Book.class, id);
book.getTitle();

em.flush();
```

If the entity has no dirty state requiring an update, there is normally no UPDATE and no `@PreUpdate`.

### Be careful when persisting and updating in the same transaction

If a newly persisted entity is modified immediately before flush, a provider may fold the changes into the INSERT rather than issuing a separate UPDATE. Whether `@PreUpdate` appears or in what order during newly-persisted/removed/transitional state scenarios is a detail that must be verified against the specification and provider.

Do not write a business rule requiring `@PreUpdate` to run once per setter or per `save()` call.

## 12. Does `@PreUpdate` guarantee `updatedAt` changes on every write?

No. It is only invoked along the **entity update lifecycle** path handled by JPA.

Situations where it may not be invoked:

- Bulk JPQL UPDATE.
- CriteriaUpdate.
- Native SQL UPDATE.
- Triggers or jobs outside the ORM.
- Modifying an association/join table without updating the persistent row of the entity holding `updatedAt`.
- A managed entity that is not actually dirty.
- A transaction that rolls back before flushing to an UPDATE.

If the business requirement is that **every data change in the DB must update the timestamp**, a callback alone may not suffice. Consider:

- Centralized write paths.
- Application service updates.
- Database triggers/defaults if appropriate.
- A versioning/audit policy designed across all write paths.
- Integration tests for each kind of DML.

A direct native SQL statement does not automatically run JPA's `@PreUpdate`.

## 13. The role of `@PostUpdate`

`@PostUpdate` runs after the corresponding entity update is executed.

```java
@PostUpdate
void afterUpdate() {
    // Can observe post-update state.
}
```

However, between `@PostUpdate` and commit there may still be:

- SQL UPDATEs for other entities.
- Transaction-level constraint checks.
- An optimistic lock conflict on another entity.
- Deadlock errors or transaction timeouts.
- An explicit rollback by the application.

For example:

```text
Book A UPDATE → @PostUpdate A
Book B UPDATE → DB constraint violation
ROLLBACK transaction
```

If `@PostUpdate A` sent a webhook saying "Book A updated successfully", the webhook may notify about an event that **was never committed**.

Therefore, treat `@PostUpdate` as a lifecycle hook **after a database update within the unit of transaction**, not as a post-commit delivery confirmation.

## 14. The role of `@PreRemove`

`@PreRemove` is the callback before an entity remove operation:

```java
@PreRemove
void beforeDelete() {
    if (lockedByBusinessRule) {
        throw new IllegalStateException("Book cannot be deleted");
    }
}
```

It can serve as a checkpoint for a condition **on the entity itself** prior to removal.

However, there are limitations:

- If deletion must check multiple entities or external state, that logic belongs in the service/domain layer coordinating the transaction.
- Bulk JPQL/Criteria/native DELETE statements do not go through entity callbacks.
- Referential constraints/cascades at the DB level still need to be designed.
- A listener does not replace authorization, tenant checking, or rule enforcement across API paths.
- If a business lock is stored only in Java state while concurrent modifications are possible, proper concurrency/locking/versioning is required.

For example:

```java
em.getTransaction().begin();

Book book = em.find(Book.class, id);
em.remove(book);

em.getTransaction().commit();
```

`@PreRemove` may be called during `remove` processing before the SQL DELETE is sent at flush.

## 15. The role of `@PostRemove`

`@PostRemove` is the milestone after an entity delete operation in the JPA lifecycle:

```java
@PostRemove
void afterDelete() {
    // Do not send emails or delete physical files here.
}
```

If the SQL DELETE succeeds within the transaction, but the transaction rolls back afterward, the database row can be restored by the rollback. An external side effect that already occurred in `@PostRemove` cannot be rolled back automatically.

A dangerous example:

```java
@PostRemove
void deleteFile() {
    fileStorage.delete(filePath); // Non-transaction-aware side effect.
}
```

If the DB rolls back, the Book remains, but the file is permanently deleted.

The solution is usually to design **business events recorded within the same transaction** or a suitably reliable after-commit mechanism, rather than using entity callbacks as handlers for irreversible side effects.

## 16. The role of `@PostLoad`

`@PostLoad` runs when an entity is loaded into the persistence context or refreshed according to JPA semantics.

For example, Book has `price` and `discountPercent`, and we want a non-persistent field for display:

```java
@Entity
public class Book {

    @Id
    private Long id;

    private BigDecimal price;
    private int discountPercent;

    @Transient
    private BigDecimal discountedPrice;

    @PostLoad
    private void calculateDisplayPrice() {
        discountedPrice = price.multiply(
            BigDecimal.valueOf(100 - discountPercent)
        ).divide(
            BigDecimal.valueOf(100)
        );
    }

    public BigDecimal getDiscountedPrice() {
        return discountedPrice;
    }
}
```

Here `discountedPrice` is marked `@Transient`, so it is not written to the database automatically. The callback recomputes the value after the entity is loaded from the DB.

### When should `@PostLoad` not be used?

If the display price depends on data modified after load—for example `book.changePrice(...)`—the transient value computed at `@PostLoad` may become stale unless recalculated when the setter runs.

Sometimes it is simpler to write:

```java
public BigDecimal getDiscountedPrice() {
    return price.multiply(...);
}
```

or switch to a DTO projection to compute it at the presentation layer.

`@PostLoad` is suitable for derived state with a clear lifecycle, and should not be overused as a loader for the entire object graph.

## 17. `@PostLoad` does not necessarily re-run on every `find()`

Suppose:

```java
Book first = em.find(Book.class, 42L);
Book second = em.find(Book.class, 42L);
```

Within the same persistence context, `first` and `second` are normally the same managed instance. If the Book was already loaded earlier, the second `find` may simply return the object from the identity map without issuing SQL again and without triggering a new `@PostLoad`.

If you want to start a fresh load cycle:

- Create a new EntityManager.
- Or targeted detach/clear and re-read.
- Or call `em.refresh(book)` to intentionally reload state.

However, calling refresh can overwrite unflushed local changes. **Do not use refresh merely to "force PostLoad to run again" if important dirty state remains.**

### Lazy proxies

`getReference` may return a reference/proxy whose state has not yet been fully loaded. `@PostLoad` is tied to the provider actually loading entity state, and does not necessarily run every time a proxy is returned. Lazy state initialization timing is a provider detail that should be tested.

## 18. Events tied to `flush` versus commit differ

A transaction:

```java
em.getTransaction().begin();

Book book = em.find(Book.class, id);
book.rename("New title");

em.flush();

em.getTransaction().commit();
```

The timeline can be:

```text
find()              → SELECT, @PostLoad
rename()            → Java managed state only
flush()             → @PreUpdate, UPDATE, @PostUpdate
commit()            → Transaction confirmed
```

If explicit flush is omitted, the provider typically flushes pending changes during commit.

If a JPQL query runs between rename and commit:

```java
List<Book> result = em.createQuery(
    "SELECT b FROM Book b WHERE b.title = :title",
    Book.class
).setParameter("title", "New title")
 .getResultList();
```

with `FlushModeType.AUTO` in a joined transaction, the query may trigger an auto-flush. Then `@PreUpdate`/`@PostUpdate` may occur **inside the `getResultList()` call**, before commit.

**The position of a callback in a stack trace is not necessarily where the application called a setter.**

## 19. How do `FlushModeType.AUTO` and `COMMIT` relate?

JPA provides:

```java
em.setFlushMode(FlushModeType.AUTO);
em.setFlushMode(FlushModeType.COMMIT);
```

### AUTO

The provider must ensure that pending changes affecting queries in a transaction-joined persistence context are handled according to flush mode semantics. A query can trigger a flush, so callbacks for dirty entities may run before the SELECT.

### COMMIT

Pending changes affecting queries before commit do not carry the same guarantee as AUTO, so an update callback may be deferred until flush/commit. However, COMMIT does not mean "never any early SQL": explicit `flush()` and situations like ID generation can still issue SQL.

For example:

```java
book.rename("New title");

em.setFlushMode(FlushModeType.COMMIT);

em.createQuery("SELECT b FROM Book b", Book.class)
  .getResultList();

em.getTransaction().commit();
```

Do not treat `@PreUpdate` as a clock guaranteed to run before or after a SELECT without considering the provider and transaction.

**Callback lifecycle depends on when persistence operations occur; flush mode can affect that timing.**

## 20. Callbacks are not transaction completion callbacks

This is the most important distinction:

| Event | Has DB operation occurred? | Has transaction committed? |
| --- | --- | --- |
| `@PrePersist` | INSERT not yet completed | No |
| `@PostPersist` | Corresponding INSERT has occurred | **Not guaranteed** |
| `@PreUpdate` | Corresponding UPDATE not yet completed | No |
| `@PostUpdate` | Corresponding UPDATE has occurred | **Not guaranteed** |
| `@PreRemove` | Corresponding DELETE not yet completed | No |
| `@PostRemove` | Corresponding DELETE has occurred | **Not guaranteed** |
| `@PostLoad` | Entity state has been loaded/refreshed | Unrelated to write commit |
| Framework transaction after-commit hook | Runs after successful commit | Yes, per hook/contract |
| Transactional outbox event published by worker after commit | Outbox row committed before publishing | Designed to ensure no pre-commit publishing |

`@Post*` only means "after the corresponding lifecycle operation", **not after the transaction is durably committed**.

If you need to update another system after commit, use controlled framework transaction synchronization or a transactional outbox; do not treat an entity listener as an after-commit bus.

## 21. Callbacks and rollback

Suppose:

```java
em.getTransaction().begin();

Book book = new Book("JPA", new BigDecimal("100000"));

em.persist(book);
em.flush(); // @PrePersist, @PostPersist may have already run.

em.getTransaction().rollback();
```

After rollback:

- The SQL INSERT belonging to the transaction is not committed.
- The Java object `book` still exists on the heap.
- Fields set by callbacks may still hold their values.
- JPA does not automatically invoke a standard `@PostRollback` event to revert fields.
- If the callback called an external service, that side effect may still persist.
- Do not continue treating an entity from a failed transaction as proof that data was saved.

When you need to read committed state, open a new EntityManager/transaction and re-query.

### Transaction failure due to an exception in a callback

If a callback throws a runtime exception during lifecycle/flush processing, the associated transaction may be marked rollback-only, and persistence processing halts with the corresponding exception. Do not try to "fix state and flush again" on a failed transaction without checking transaction status.

## 22. Should validation be placed in callbacks?

There are local invariants suitable for checking in a callback:

```java
@PrePersist
@PreUpdate
void validateState() {
    if (title == null || title.isBlank()) {
        throw new IllegalStateException("Book title is required");
    }
}
```

However, there are limitations:

1. Callbacks are not invoked on bulk/native DML.
2. Validation may happen late, at flush/commit.
3. A single annotation does not replace Bean Validation.
4. If a rule depends on the database, tenant, or permissions, a callback is not a portable place to query.
5. An exception in a callback can cause the transaction to roll back.
6. Simple validation should be placed in domain methods/constructors to fail fast.
7. DB constraints remain necessary for essential invariants.

A typical design combines:

- Domain methods: enforce invariants immediately when the application mutates state.
- Jakarta Bean Validation: check constraints under integrated lifecycle validation when configured.
- JPA callbacks: normalization/auditing/last-line local checks.
- Database constraints: protect fundamental invariants across all write paths.

**Do not entrust data correctness entirely to callbacks.**

## 23. Bean Validation and lifecycle callbacks are not the same mechanism

For example:

```java
@Entity
public class Book {

    @NotBlank
    private String title;

    @PrePersist
    void normalize() {
        title = title.trim();
    }
}
```

`@NotBlank` belongs to Jakarta Bean Validation, not JPA lifecycle callback annotations. In an environment with Bean Validation integration, constraint validations can be triggered automatically on appropriate lifecycle operations.

What to know:

- The provider/framework determines Bean Validation integration, validation groups, and event configuration per the specification.
- Callback normalization and Bean Validation have an execution order defined by lifecycle rules; do not rely on unverified extension-specific ordering.
- Validation does not replace DB constraints.
- Bulk SQL typically bypasses entity-level callbacks and per-entity Bean Validation.

If a rule must apply on every input, the domain/API layer can validate early, while the DB protects data at the storage layer.

## 24. Portability limits when writing callbacks

Jakarta Persistence imposes constraints to keep lifecycle callbacks stable and portable. A callback method **should avoid**:

- Calling `EntityManager` or `Query`.
- Accessing or modifying other entity instances in the same persistence context.
- Modifying relationships/associations of the entity itself.
- Performing new lifecycle operations (`persist`, `remove`, `merge`) from inside the callback.
- Opening/closing transactions or calling commit/rollback.
- Calling slow, network, or filesystem services.
- Relying on SQL ordering between entities not guaranteed by the specification.
- Mutating global static state as a business audit source.

A callback may **modify non-relationship state of the target entity itself**, such as `title = title.trim()` or `updatedAt = Instant.now()`.

### Why do these limits exist?

A lifecycle callback is invoked by JPA **while it is in the middle of managing a persistence operation**. Issuing another query or modifying the graph can cause nested flushes, unexpected dirty state changes, or indeterminate cascade ordering. Providers are not required to support arbitrary reentrant persistence operations inside callbacks.

If logic needs to coordinate multiple entities, do it in an application/domain service before flush; if you need post-commit publishing, use an after-commit/outbox mechanism.

## 25. Do not mutate the association graph inside a listener

A dangerous example:

```java
@PrePersist
void autoAddReview() {
    reviews.add(new Review(this, 5));
}
```

This mutates a relationship collection while JPA is processing persistence operations/cascades. Portability and cascade ordering can become unpredictable.

Better:

```java
Book book = new Book("JPA", price);

book.addReview(new Review(book, 5));

em.persist(book);
```

If `Book.reviews` has appropriate PERSIST cascade and the helper keeps both sides synchronized, the provider can persist the graph according to the mapping.

**An entity lifecycle callback is not the place to construct a new object graph.** Domain constructors/factories/helpers/services express intent much more clearly.

## 26. Does cascading trigger callbacks on child entities?

Suppose Order cascades PERSIST to OrderLine:

```java
@Entity
public class PurchaseOrder {

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.PERSIST
    )
    private List<OrderLine> lines = new ArrayList<>();
}
```

When:

```java
em.persist(order);
```

JPA can cascade persist to the OrderLine instances and apply the corresponding lifecycle callbacks on **each** persisted entity.

For example:

```java
@Entity
public class OrderLine {

    @PrePersist
    void beforeInsert() {
        // Process scalar state of OrderLine itself.
    }
}
```

Distinguish between:

- Parent callback of PurchaseOrder.
- Child callback of OrderLine.
- SQL INSERT ordering between parent and child based on FK, ID generation, and provider.
- Callback ordering across entity graph nodes, which should not be inferred from Java list ordering.

Do not design logic where OrderLine `@PrePersist` requires Parent `@PostPersist` to have guaranteedly run beforehand in a global order unless the mapping/specification contract guarantees it.

## 27. Orphan removal and callbacks

With the mapping:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

When removing a child from a managed association under proper ownership:

```java
order.removeLine(line);
```

the provider may schedule deletion of OrderLine on flush; corresponding delete lifecycle callbacks may participate when entity removal is processed.

However, do not assume `order.removeLine` immediately invokes `@PreRemove`/`@PostRemove` on that Java line. With orphanRemoval, the timing of the remove operation and SQL depends on lifecycle and flush semantics.

In addition:

- Database `ON DELETE CASCADE` does not go through JPA remove callbacks on children.
- Native `DELETE FROM order_lines` does not go through callbacks.
- Bulk JPQL/Criteria delete does not go through per-child callbacks.
- If SQL deletes children directly outside the ORM, the Java graph and L1/L2 caches may become stale.

If deletion auditing must cover **every deletion path**, relying solely on callbacks is not enough.

## 28. Merging a detached entity and listeners

A detached entity:

```java
Book detached = loadBookAndCloseContext(id);

detached.rename("Name outside transaction");
```

When:

```java
Book managedCopy = em.merge(detached);
```

JPA applies merge semantics: copying state from the detached instance into a managed representative or creating an appropriate managed copy. Lifecycle callbacks may be invoked on the **managed target** when it is loaded/persisted/updated during execution, rather than a rule that "runs callbacks on the original detached object" immediately upon `merge`.

For example:

- If merge makes the managed Book dirty, `@PreUpdate` may run at flush.
- If merge creates a new managed representation requiring an INSERT, `@PrePersist` may be involved.
- When the provider loads the managed target from the DB, `@PostLoad` may run.
- `merge()` returning does not prove the transaction has flushed or committed.

**Do not use entity listeners to decide how to merge stale objects or enforce permissions**; those responsibilities belong to the service layer and optimistic versioning.

### Do not pass a DTO to `merge`

A DTO does not become an entity just because it has an ID. If an API receives `BookUpdateRequest`, the service should load the managed Book, validate, and invoke domain methods instead of calling `em.merge(dto)`.

## 29. Does `@PreUpdate` run when modifying a collection?

Suppose Book has `@OneToMany reviews`. In a transaction, the application only adds a new Review:

```java
book.addReview(review);
```

Modifying an association collection may result in a SQL `INSERT` into `reviews` or a join table, **but does not necessarily emit an UPDATE on the `books` row**.

Therefore, Book's `@PreUpdate` must not be treated as a callback that "must run whenever any child or collection changes".

If the business requires the aggregate root's `updatedAt`/version to change when a child changes:

- Explicitly invoke a domain method on the root updating a suitable scalar field.
- Use version forcing such as `OPTIMISTIC_FORCE_INCREMENT` when semantics warrant it.
- Design application events/auditing in the service layer.
- Inspect both association row SQL and optimistic locking.
- Do not rely on unpromised side effects in the parent's `@PreUpdate`.

This is a common reason a root audit timestamp fails to update even though an OrderLine was updated.

## 30. Bulk JPQL UPDATE/DELETE bypass entity callbacks

For example:

```java
int changed = em.createQuery(
    "UPDATE Book b " +
    "SET b.price = :price " +
    "WHERE b.id = :id"
).setParameter("price", new BigDecimal("150000"))
 .setParameter("id", id)
 .executeUpdate();
```

Bulk JPQL DML operates directly on database rows, without turning each matching Book into a managed entity and invoking setters/callbacks.

Consequences:

- Do not expect `Book.@PreUpdate` or `@PostUpdate` to run for each row.
- Callback-driven `updatedAt` may not be updated.
- Managed entity state already in the persistence context may become stale.
- `@Version` does not automatically apply full per-entity version handling for bulk DML.
- Entity listeners do not replace bulk SQL auditing or validation.

Similarly:

```java
em.createQuery(
    "DELETE FROM Book b WHERE b.price < :min"
).setParameter("min", minimumPrice)
 .executeUpdate();
```

does not automatically invoke `@PreRemove`/`@PostRemove` on each deleted Book.

**Entity lifecycle events and bulk DML operations are two distinct mechanisms.**

## 31. CriteriaUpdate and CriteriaDelete also bypass

The Criteria API includes bulk forms:

```java
CriteriaUpdate<Book> update =
    cb.createCriteriaUpdate(Book.class);

Root<Book> root = update.from(Book.class);

update.set(root.get("price"), newPrice);
update.where(cb.equal(root.get("id"), id));

em.createQuery(update).executeUpdate();
```

Even though written with the JPA Criteria API rather than a JPQL string, this is still a **bulk update**, not a per-entity dirty-checking lifecycle operation. Do not expect callbacks to run on each affected Book.

A `CriteriaDelete` shares the same characteristics regarding entity lifecycle callbacks.

Distinguish between:

- `CriteriaQuery<Book>`, which returns entities that can then be modified as managed objects.
- `CriteriaUpdate<Book>`, which executes a bulk SQL UPDATE directly.

Both carry the name Criteria, yet they have very different callback semantics.

## 32. Native SQL is completely outside the entity lifecycle

For example:

```java
em.createNativeQuery(
    "UPDATE books SET title = ? WHERE id = ?"
).setParameter(1, "Native update")
 .setParameter(2, 42L)
 .executeUpdate();
```

Application-written SQL does not invoke Book's `@PreUpdate` or `@PostUpdate`.

For DELETE:

```java
em.createNativeQuery(
    "DELETE FROM books WHERE id = ?"
).setParameter(1, 42L)
 .executeUpdate();
```

it does not run `@PreRemove` or `@PostRemove` for Book.

If you want to audit every DB change regardless of source, consider:

- Database triggers or CDC for information that must be captured at the database level.
- Consistent application service write policies.
- Transactional outbox when events must be published after commit.
- SQL updates that explicitly set audit columns.
- Governance over batch jobs and external writers.

No standard JPA listener annotation turns native SQL into a managed entity operation.

## 33. Database triggers vs. JPA lifecycle listeners

Both systems can execute logic around INSERT/UPDATE/DELETE, but their execution locations and scopes differ.

| Characteristic | JPA entity callback/listener | Database trigger |
| --- | --- | --- |
| Where does it run? | Inside the JPA provider/application process | Inside the database engine |
| Triggered by managed entity operations? | Yes, per JPA lifecycle | Yes, if corresponding SQL runs and trigger is defined |
| Triggered by native/bulk SQL? | Not per-entity lifecycle | Yes, when SQL touches the table/operation |
| Has Java entity object? | Yes | No |
| Easy to use domain methods? | Yes, within callback limits | Not directly |
| Can be bypassed by writers outside the ORM? | Yes | No, if the trigger is enforced in the DB and not disabled |
| Transaction/rollback | Tied to JPA operation and surrounding transaction | Depends on DB transaction/trigger semantics |
| Best suited for | Local normalization/audit metadata | DB-wide invariants/DB-policy auditing |

An application can use both, but must avoid overlapping logic that sets timestamps twice or duplicates audit events.

### Do triggers automatically update the Java entity?

If a trigger modifies a column after INSERT/UPDATE, the managed entity in Java **is not automatically updated just because the trigger ran**, unless a matching mapping/provider readback/generated-column strategy is configured. A `refresh()` or new query may be needed.

## 34. Can services be injected into an entity listener?

In a Jakarta Persistence environment integrated with CDI, entity listener instances can be managed by CDI and use injection as specified.

Conceptual example:

```java
public class AuditListener {

    @Inject
    private AuditClock auditClock;

    @PrePersist
    public void created(Object entity) {
        // ...
    }
}
```

However:

- Not every Java SE `Persistence.createEntityManagerFactory(...)` bootstrap includes a CDI container.
- Spring dependency injection into entity listeners is not automatically equivalent to JPA's CDI support.
- Classes instantiated directly by the provider may not go through the Spring bean lifecycle.
- If injection is not configured, the field may be null.
- You should not rely on listeners to call repositories/queries from callbacks, even when service injection works.

**Injection support does not lift portable restrictions on database access and relationship manipulation inside callbacks.**

If a callback requires multiple dependencies and business coordination, that is a sign to consider moving the logic into an application service or domain event processor instead of an entity listener.

## 35. Should a listener be stateless?

Usually yes: design listeners so they do not store mutable per-entity or per-transaction state in fields of the listener instance.

Error-prone example:

```java
public class BadListener {

    private Long lastBookId;

    @PostPersist
    public void after(Book book) {
        lastBookId = book.getId();
    }
}
```

If a listener instance is reused across callbacks or threads according to provider/container lifecycle, state such as `lastBookId` can cause race conditions or mix data across entities.

Better:

```java
public class BookListener {

    @PrePersist
    public void before(Book book) {
        book.normalizeTitle();
    }
}
```

No mutable internal state. The input is the entity, and the effect is strictly on appropriate state of that entity itself.

If audit context is needed (user ID, tenant, correlation ID), choose explicit service/context propagation and ensure thread safety; do not put "current request" values into a shared mutable listener field.

## 36. Callback ordering with multiple listeners

Suppose:

```java
@Entity
@EntityListeners({
    NormalizeListener.class,
    AuditListener.class
})
public class Book {
    @PrePersist
    void localBeforeInsert() {
        // ...
    }
}
```

When `@PrePersist` is processed, listener methods are evaluated according to JPA ordering rules. Within directly declared listeners, left-to-right order is significant.

Conceptual model:

```text
Default listeners (if present and not excluded)
        ↓
Listeners declared on applicable superclasses
        ↓
Listeners declared on the current entity
        ↓
Callback methods in mapped superclass/entity hierarchy
        ↓
Corresponding lifecycle operation completes
```

When an entity hierarchy has callbacks at multiple levels, JPA defines ordering from superclass to subclass, subject to override and exclusion rules. XML mapping can supplement or adjust configuration.

**Do not write logic requiring another entity's callback to run first**, because callback ordering within one entity does not imply global ordering across multiple entities during cascade/flush.

### When listener A depends on listener B's result

If NormalizeListener modifies `title` and AuditListener needs a hash of `title`, you must make the ordering explicit and test it on the actual entity hierarchy. A more robust approach is combining both steps into a single callback or domain method with explicit sequencing if the two form a tight invariant.

## 37. Callbacks in a mapped superclass

For shared audit fields, `@MappedSuperclass` is often a natural place:

```java
@MappedSuperclass
public abstract class AuditedEntity {

    @Column(nullable = false, updatable = false)
    protected Instant createdAt;

    @Column(nullable = false)
    protected Instant updatedAt;

    @PrePersist
    protected void beforeInsert() {
        Instant now = Instant.now();
        createdAt = now;
        updatedAt = now;
    }

    @PreUpdate
    protected void beforeUpdate() {
        updatedAt = Instant.now();
    }
}
```

Entity:

```java
@Entity
public class Book extends AuditedEntity {

    @Id
    @GeneratedValue
    private Long id;

    private String title;
}
```

Meaning:

- Audit fields are mapped into the corresponding entity tables.
- Callback methods on the superclass can apply to entity subclasses under lifecycle rules.
- AuditedEntity is not an entity with its own table.
- You avoid repeating `@PrePersist` and `@PreUpdate` on every entity.

However, if a subclass also declares a callback for the same event, you must understand hierarchy and override rules. Do not write two methods with the same name/signature across levels expecting both to always run. Test the inheritance scenario whenever timing or order matters.

## 38. `@EntityListeners` on a superclass

In addition to callback methods, an entity or mapped superclass can declare listeners:

```java
@MappedSuperclass
@EntityListeners(AuditListener.class)
public abstract class BaseEntity {
    // ...
}
```

```java
@Entity
public class Book extends BaseEntity {
    // ...
}
```

A listener on a superclass can apply to a subclass entity under listener inheritance rules, unless excluded by the corresponding annotation or XML configuration.

Therefore, when an entity unexpectedly receives **duplicate audit callbacks**, check:

- Listeners declared directly on the entity.
- Listeners inherited from an entity superclass.
- Listeners inherited from a mapped superclass.
- Default listeners in XML.
- Callback methods in the entity and superclasses.
- Any Spring/Hibernate-specific auditing also configured.

An entity may receive callbacks from multiple sources even if the current class has only one annotation.

## 39. `@ExcludeDefaultListeners`

JPA provides the annotation:

```java
import jakarta.persistence.ExcludeDefaultListeners;
```

Example:

```java
@Entity
@ExcludeDefaultListeners
public class InternalJobLog {
    @Id
    private Long id;
}
```

It allows excluding **default lifecycle listeners** configured on the persistence unit (e.g., via ORM XML) for the relevant entity/hierarchy according to JPA rules.

Use when:

- An entity type should not be subject to a global audit/normalization listener.
- A default listener does not fit a specialized data model.
- You need to avoid side effects of a cross-cutting listener on a dedicated entity.

However, do not assume this annotation **automatically disables every callback defined in the entity itself**. It targets default listeners, not a general "disable JPA lifecycle" switch.

## 40. `@ExcludeSuperclassListeners`

JPA provides:

```java
import jakarta.persistence.ExcludeSuperclassListeners;
```

Example:

```java
@Entity
@ExcludeSuperclassListeners
public class IndependentAuditEntity extends BaseEntity {
    // ...
}
```

Its purpose is to exclude **entity listeners declared on superclasses** according to listener inheritance rules.

Distinguish:

- `@ExcludeDefaultListeners`: excludes default listeners.
- `@ExcludeSuperclassListeners`: excludes superclass listeners.
- Neither is a mechanism to skip all callback methods directly defined in entities.
- Callback methods in a superclass and listener classes declared on a superclass have different semantics; do not confuse the two concepts.

If you want to change all behavior across a hierarchy, redesign the callback declarations and verify the exact semantics of the active mapping rather than adding an exclude annotation and guessing.

## 41. Default entity listeners via ORM XML

Beyond annotations on individual entities, JPA supports declaring default listeners for a persistence unit via ORM mapping XML.

Conceptual structure:

```xml
<entity-mappings
    xmlns="https://jakarta.ee/xml/ns/persistence/orm"
    version="3.1">

    <persistence-unit-metadata>
        <persistence-unit-defaults>
            <entity-listeners>
                <entity-listener
                    class="com.example.audit.AuditListener"/>
            </entity-listeners>
        </persistence-unit-defaults>
    </persistence-unit-metadata>

</entity-mappings>
```

This XML illustrates where **default entity listeners** are placed. A working configuration must declare the ORM mapping file in `persistence.xml`/bootstrap and match the Jakarta Persistence XML schema/version in use; callback methods in XML may need explicit declarations if annotations are not used on the listener methods.

A default listener can apply broadly to entity types in the persistence unit, except for entities/hierarchies excluded per the rules.

### Why inspect XML?

In some projects, an entity class has no `@EntityListeners`, yet callbacks still run because of default listeners from `orm.xml`. Searching only for annotations in Java code makes it easy to miss this configuration source.

Conversely, an entity with `@ExcludeDefaultListeners` may not receive the global callback even when the listener class exists in the project.

## 42. Entity callbacks and listeners can share the same event

Example:

```java
@Entity
@EntityListeners(AuditListener.class)
public class Book {

    @PrePersist
    void normalize() {
        title = title.trim();
    }
}
```

```java
public class AuditListener {

    @PrePersist
    public void created(Book book) {
        book.markCreated();
    }
}
```

Two callbacks from two different sources do not conflict: JPA has callback ordering rules to handle them.

However, if both modify `createdAt` using different clocks, the value may be assigned twice. Separate responsibilities clearly:

- Entity method: normalize title/domain-local invariants.
- Listener: shared audit timestamps.
- Service: authorization/transaction/multi-entity checks.
- Database: constraints.

Do not keep two audit systems performing the same task merely because both are invoked.

## 43. Audit timestamps: entity callback or listener?

Both designs are reasonable, with different trade-offs.

### Approach A: callback in a mapped superclass

```java
@MappedSuperclass
public abstract class AuditedEntity {

    @Column(nullable = false, updatable = false)
    protected Instant createdAt;

    @Column(nullable = false)
    protected Instant updatedAt;

    @PrePersist
    void created() {
        Instant now = Instant.now();
        createdAt = now;
        updatedAt = now;
    }

    @PreUpdate
    void modified() {
        updatedAt = Instant.now();
    }
}
```

Advantages: simple, data and callbacks live in the same class, rules are easy to spot.

### Approach B: separate listener

```java
public interface Auditable {
    void setCreatedAt(Instant value);
    void setUpdatedAt(Instant value);
}
```

```java
public class TimestampListener {

    @PrePersist
    public void onCreate(Object entity) {
        if (entity instanceof Auditable a) {
            Instant now = Instant.now();
            a.setCreatedAt(now);
            a.setUpdatedAt(now);
        }
    }

    @PreUpdate
    public void onUpdate(Object entity) {
        if (entity instanceof Auditable a) {
            a.setUpdatedAt(Instant.now());
        }
    }
}
```

Advantages: logic is decoupled and can be used across multiple entity classes that do not share a superclass.

Disadvantages: requires ensuring entities expose suitable setters and timestamps follow the right domain/clock policy. If the project uses an auditing framework, you must account for the listener's potential DI environment dependency.

## 44. Are `CreatedBy` and `UpdatedBy` harder than timestamps?

Yes. Timestamps can be created from a local clock; **actor identity** usually depends on request, session, or security context.

Example audit field:

```java
@Column(name = "updated_by")
private String updatedBy;
```

An entity listener might try calling:

```java
SecurityContextHolder.getContext()...
```

This couples entity persistence code to Spring Security/thread context; in batch jobs or asynchronous workers, the context may be absent, different, or propagated incorrectly.

A cleaner design:

- The service resolves the actor ID from the authenticated principal.
- The command/use case applies the actor ID to the entity via a domain method.
- The listener only records timestamps or handles local scalar state.
- If using Spring Data auditing, configure `AuditorAware`/listeners per framework docs and test both HTTP and batch contexts.
- Do not use a global mutable static "currentUser" field in a listener.

**Auditing "who modified" is an application identity concern; callbacks do not portably know the current user.**

## 45. Comparison with Spring Data JPA auditing

Spring Data JPA has its own annotations and listener, for example:

```java
@CreatedDate
private Instant createdAt;

@LastModifiedDate
private Instant updatedAt;
```

Combined with a framework listener such as:

```java
@EntityListeners(AuditingEntityListener.class)
```

and the corresponding auditing configuration.

However:

- `@CreatedDate` and `@LastModifiedDate` **are not standard Jakarta Persistence lifecycle annotations**.
- `AuditingEntityListener` here belongs to Spring Data.
- It depends on Spring/Data JPA configuration and can use `AuditorAware` to resolve the actor.
- It still runs within the corresponding update/persist lifecycle; bulk JPQL/native SQL can bypass per-entity callbacks.
- It does not turn `@PostPersist` into after commit.

When writing a portable JPA library, use standard JPA annotations or separate an auditing service. When an application already uses Spring Data JPA, you can reuse its auditing feature, provided you test it against the real integration stack.

## 46. Comparison with Hibernate-specific listeners

Hibernate also has its own event listener/interceptor system and extension annotations such as `@CreationTimestamp`/`@UpdateTimestamp`.

These capabilities can be useful for:

- SQL event instrumentation.
- Timestamp generation.
- Entity change tracking.
- Specialized caching/audit integration.
- Observability when SQL-level events are needed.

However, they do not share the same portability contract as the seven Jakarta Persistence lifecycle callback annotations.

Do not rely on a Hibernate-specific event hook and claim every JPA provider shares the same ordering or bulk-operation handling.

### Choosing the right mechanism

| Need | Typically appropriate tool |
| --- | --- |
| Trim title when persisting/updating a managed entity | JPA entity callback/domain method |
| Share timestamps across entities | Mapped superclass or JPA entity listener |
| Auditing with Spring Security principal | Spring Data auditing + `AuditorAware` or service |
| Track every SQL update regardless of write path | Database trigger/CDC and audit policy |
| Reliably publish domain event after commit | Transactional outbox |
| Observe Hibernate-specific SQL events | Hibernate event SPI |
| Application-boundary validation | DTO + Bean Validation/domain service |
| Mandatory DB enforcement | Database constraints |

## 47. Can a callback throw an exception?

A callback can detect invalid local state and throw an unchecked exception:

```java
@PrePersist
@PreUpdate
void rejectNegativePrice() {
    if (price.signum() < 0) {
        throw new IllegalStateException(
            "Price must not be negative"
        );
    }
}
```

During the persistence lifecycle, this exception may be propagated/wrapped by the provider and the associated transaction marked rollback-only.

Therefore:

- Do not catch it and continue flushing as if nothing happened.
- Roll back the transaction via the transaction manager.
- Do not continue using the same context after a serious persistence error.
- If user-friendly error messages are needed, validate early in the domain/application/API layer and classify exceptions at the boundary.
- Place database constraints such as `CHECK(price >= 0)` to protect all write paths.

**A callback exception does not replace a clear business Result/Validation API.**

## 48. Performance: callbacks can slow down an entire batch

If each entity has `@PreUpdate`:

```java
@PreUpdate
void onUpdate() {
    // Very small local computation is fine.
}
```

and a batch processes 100,000 entities, the callback may be invoked many times. Even a tiny CPU operation accumulates into noticeable overhead.

Worse, a callback issuing an external API/DB query per entity can turn a batch into hundreds of thousands of I/O round trips, causing:

- N+1 queries.
- Deadlocks or non-portable flush reentrancy.
- Prolonged transactions holding database connections.
- Timeouts.
- Side effects occurring prior to commit.
- Difficult retry control.

Design callbacks to be **small, deterministic, and I/O-free**. Logic requiring data across many entities should be batched in a service/repository with a clear transaction and fetch plan.

## 49. Can a listener cause N+1 queries?

Yes, if it violates the rule against accessing relationships:

```java
@PostLoad
void afterLoad() {
    for (OrderLine line : order.getLines()) {
        // May lazy-load the collection.
    }
}
```

When a query loads 100 Orders and each `@PostLoad` accesses `lines`, the provider may issue many additional SELECTs (or run into reentrancy/lazy lifecycle problems).

This is why `@PostLoad` should handle local scalar/transient derived fields rather than fetching the graph itself.

If the UI needs Order + Lines:

- Use fetch join/entity graph for that use case.
- Query a DTO projection.
- Use batch fetching if supported by the provider.
- Map DTOs in the application service.
- Measure query counts and SQL rows.

Do not put fetch plans inside entity callbacks, because it makes loading an Order depend on hidden behavior that is very hard to optimize.

## 50. Callbacks and caching

A Book may be returned from the second-level (L2) shared cache and become a managed entity in a new context.

Details about `@PostLoad` and state rehydration when loading from cache can depend on the provider and how it constructs/initializes instances. Callback counters should not be treated as standard cache-miss measurements.

Conversely:

- `@Cacheable` on an entity does not change callback lifecycle rules.
- `em.clear()` is not a transaction commit.
- L2 eviction does not automatically invoke `@PreRemove`/`@PostRemove`.
- `em.refresh(book)` may invoke `@PostLoad` per refresh semantics.
- When bulk/native SQL makes cached state stale, listeners do not automatically run to invalidate the cache.

If the goal is measuring cache behavior, use the JPA Cache API and provider statistics. If the goal is observing callbacks, test lifecycle operations with explicit context states.

## 51. Callbacks and `@Version`

Book:

```java
@Version
private Long version;
```

and:

```java
@PreUpdate
void modified() {
    updatedAt = Instant.now();
}
```

When Book is dirty and updated, the JPA provider handles optimistic locking checks and increments the version. However, a `@PreUpdate` callback **must not replace versioning by setting the version manually**.

Avoid:

```java
@PreUpdate
void badVersionManagement() {
    version = version + 1; // Do not manage @Version manually here.
}
```

The provider manages the version field to enforce optimistic update semantics. Mutating it manually causes conflicts, desynchronization, or portability failures.

A stale transaction may throw `OptimisticLockException` during flush before the update completes. Do not assume `@PostUpdate` always runs if the optimistic version check failed.

**`@Version` protects concurrency at the persistence layer; listeners mainly handle local lifecycle state.**

## 52. Callbacks do not replace event sourcing

Some projects try to write every change into an audit log using `@PostUpdate`:

```java
@PostUpdate
void logChange() {
    auditService.log(this);
}
```

Beyond callback limitations, this approach **does not reliably provide a full "old value vs. new value" diff** under portable JPA contracts. An entity callback typically sees current state, not a structured change set provided by the ORM. If full history is needed:

- Domain events recording business intent.
- Transactional audit/outbox records.
- Database CDC (change data capture).
- Provider-specific dirty-state introspection when justified.
- Properly configured JPA auditing libraries (e.g., Hibernate Envers, provider-specific).

A simple callback can set `updatedAt`, but **it does not turn itself into an event sourcing platform**.

## 53. Callbacks and REST/controller callers

A controller receives a request:

```java
@PutMapping("/books/{id}")
public BookDto rename(
        @PathVariable Long id,
        @RequestBody RenameBookCommand command) {
    return service.rename(id, command);
}
```

Service:

```java
@Transactional
public BookDto rename(
        Long id, RenameBookCommand command) {

    Book book = repository.findById(id)
        .orElseThrow();

    book.rename(command.title());

    return toDto(book);
}
```

If the transaction is managed by Spring, `@PreUpdate` may run at flush/commit after the method body returns. A DTO built before flush may contain the old `updatedAt` if that field is updated only in the callback.

You must decide the contract:

- If the response needs the exact update timestamp, explicitly update the timestamp in the service/domain method, or flush before DTO mapping when appropriate (still not commit), or re-query after commit per design.
- Do not assume callbacks ran right after the setter.
- Do not emit success side effects before transaction completion.
- Catch commit failures at the transaction/API boundary because errors can arise after the service method body finishes.

This is why logic that depends on the new timestamp sometimes should not be hidden solely in `@PreUpdate`.

## 54. Pre/post-load callbacks and data mapping

An entity has a field:

```java
@Column(name = "birth_date")
private LocalDate birthDate;

@Transient
private Integer ageAtLoad;
```

`@PostLoad` can compute:

```java
@PostLoad
void computeAge() {
    ageAtLoad = birthDate == null
        ? null
        : Period.between(
            birthDate,
            LocalDate.now()
        ).getYears();
}
```

However:

- Age changes over time; if the entity is held in a long-lived extended context, `ageAtLoad` can become stale.
- If `birthDate` changes after load, `ageAtLoad` does not update automatically.
- Timezone/clock rules must be defined explicitly.
- A DTO can compute age during mapping using the API's clock.

When a result changes over time even without DB changes, a computed getter or service projection is usually clearer than caching a transient value only at `@PostLoad`.

## 55. Practical timelines

### Timeline A: insert and commit

```text
new Book(...)
  → em.persist(book)
  → @PrePersist
  → SQL INSERT (at persist/flush depending on strategy)
  → @PostPersist
  → commit succeeds
```

### Timeline B: update on query auto-flush

```text
em.find(Book)
  → @PostLoad (when loading entity state)
  → book.rename()
  → JPQL query executed
  → @PreUpdate
  → SQL UPDATE
  → @PostUpdate
  → SQL/query result
  → commit or rollback
```

### Timeline C: remove followed by rollback

```text
em.find(Book)
  → @PostLoad
  → em.remove(Book)
  → @PreRemove
  → SQL DELETE (flush)
  → @PostRemove
  → rollback
```

After rollback, the DB may still retain the Book; Java objects may still hold state from the failed transaction.

### Timeline D: bulk update

```text
JPQL UPDATE Book SET title=...
  → SQL UPDATE multiple rows
  → DOES NOT invoke @PreUpdate/@PostUpdate per Book
  → managed Book instances may be stale
```

These timelines show common possibilities; not every JPA provider is required to emit the same SQL sequence at each Java line.

## 56. A simple integration testing approach

Test callbacks through **actual persistence outcomes** rather than calling callback methods directly as unit tests.

Suppose Book in Section 4 uses timestamps, and an integration test has an `EntityManagerFactory emf` configured with Book and a suitable database.

Helper:

```java
public final class JpaTransactions {

    private final EntityManagerFactory emf;

    public JpaTransactions(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public <T> T run(Function<EntityManager, T> work) {
        EntityManager em = emf.createEntityManager();

        try {
            em.getTransaction().begin();

            T result = work.apply(em);

            em.getTransaction().commit();

            return result;
        } catch (RuntimeException failure) {
            if (em.getTransaction().isActive()) {
                try {
                    em.getTransaction().rollback();
                } catch (RuntimeException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
            }
            throw failure;
        } finally {
            em.close();
        }
    }
}
```

The helper uses `java.util.function.Function` and resource-local transactions. For a Spring/JTA-managed EntityManager, use the corresponding transaction manager instead of calling `getTransaction()` directly.

### Why use a fresh context after commit?

If you only re-read the same managed Book inside the context that persisted it, the test may reflect Java state set by the callback without proving the DB committed those values. To test data persistence, commit and use a fresh EntityManager.

## 57. Testing `@PrePersist` saving timestamps

```java
@Test
void prePersistSetsCreatedAndUpdatedAt() {
    JpaTransactions tx = new JpaTransactions(emf);

    Long bookId = tx.run(em -> {
        Book book = new Book(
            "JPA",
            new BigDecimal("150000.00")
        );

        em.persist(book);

        // With IDENTITY, ID is usually available after INSERT;
        // flush to ensure the key is ready in the test.
        em.flush();

        return book.getId();
    });

    Book persisted = tx.run(
        em -> em.find(Book.class, bookId)
    );

    assertNotNull(persisted);
    assertNotNull(persisted.getCreatedAt());
    assertNotNull(persisted.getUpdatedAt());
}
```

The test verifies that **committed data** has audit timestamps. Do not treat a test that merely asserts `book.getCreatedAt() != null` right after `persist()` as sole proof that the DB saved the field.

If another transaction could delete the test Book, fixtures must be isolated or use distinct IDs.

## 58. Testing `@PreUpdate` and flush timing

```java
@Test
void preUpdateChangesUpdatedAtWhenBookIsDirty() {
    Long id = seedBookAndCommit();

    Instant initialUpdatedAt = inFreshContext(em ->
        em.find(Book.class, id).getUpdatedAt()
    );

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        Book book = em.find(Book.class, id);
        book.rename("Title changed");

        em.flush();

        assertNotNull(book.getUpdatedAt());

        em.getTransaction().commit();
    } finally {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
        em.close();
    }

    Instant committedUpdatedAt = inFreshContext(em ->
        em.find(Book.class, id).getUpdatedAt()
    );

    assertNotNull(committedUpdatedAt);
    // Do not assert nano-precision using system clock if
    // DB TIMESTAMP rounds or two operations occur very close together.
}
```

`seedBookAndCommit` and `inFreshContext` are test helpers you need to implement. If you want to verify that the timestamp changed, use a deterministic clock/test fixture or a sufficient interval rather than over-relying on clock precision.

Another important test: load a Book without modifying any persistent field, flush/commit, and verify that the listener **does not trigger endless updates**. Details depend on the provider and mapping.

## 59. Testing a separate listener via observable state

Suppose the listener is:

```java
public class NormalizeListener {

    @PrePersist
    public void beforeInsert(Book book) {
        book.normalizeTitle();
    }
}
```

Book:

```java
@Entity
@EntityListeners(NormalizeListener.class)
public class Book {

    private String title;

    public void normalizeTitle() {
        title = title.trim();
    }
}
```

Test:

```java
@Test
void listenerNormalizesTitleBeforeInsert() {
    Long id = transactions.run(em -> {
        Book book = new Book("  JPA  ", price);
        em.persist(book);
        em.flush();
        return book.getId();
    });

    String title = transactions.run(em ->
        em.find(Book.class, id).getTitle()
    );

    assertEquals("JPA", title);
}
```

This pattern is illustrative: the Book example in Section 4 already trims `title` inside the domain method; in this listener test, the constructor would need to preserve raw input to prove the listener performs the normalization, or a different unnormalized field should be chosen. What matters is testing an observable post-commit behavior.

You do not need a static counter to count every callback if the business goal is simply field normalization.

## 60. Testing `@PostLoad` for `@Transient`

Suppose Book has a transient derived field:

```java
@Transient
private BigDecimal discountedPrice;

@PostLoad
void calculateDiscountedPrice() {
    discountedPrice = calculateFromPersistentFields();
}
```

Test:

```java
@Test
void postLoadInitializesTransientValue() {
    Long id = seedBookWithDiscountAndCommit();

    EntityManager em = emf.createEntityManager();

    try {
        Book book = em.find(Book.class, id);

        assertNotNull(book.getDiscountedPrice());
        assertEquals(
            expectedDiscountPrice,
            book.getDiscountedPrice()
        );
    } finally {
        em.close();
    }
}
```

To ensure `@PostLoad` ran because of a DB load rather than an instance already managed from seeding, seed in a separate transaction and close that context before the test.

Do not use a callback counter as proof of a cache miss; a provider can load state from L2 and still invoke lifecycle callbacks depending on the implementation.

## 61. Testing that callbacks do not run for bulk JPQL DML

A test should prepare:

1. A Book entity with `@PreUpdate` setting `updatedAt`.
2. Seed Book and commit.
3. Execute a bulk JPQL `UPDATE Book ...` without **directly updating `updatedAt`**.
4. Commit.
5. Open a new EntityManager and verify that `title` changed while callback-generated `updatedAt` was not updated automatically by bulk DML.
6. Control for DB triggers or column defaults that might update the timestamp automatically, otherwise the test will be noisy.

Example:

```java
@Test
void bulkUpdateBypassesEntityPreUpdate() {
    Long id = seedBookAndCommit();

    Instant before = loadCommittedUpdatedAt(id);

    transactions.run(em -> {
        int changed = em.createQuery(
            "UPDATE Book b " +
            "SET b.title = :title WHERE b.id = :id"
        ).setParameter("title", "Bulk title")
         .setParameter("id", id)
         .executeUpdate();

        assertEquals(1, changed);
        return null;
    });

    Instant after = loadCommittedUpdatedAt(id);

    assertEquals(before, after);
}
```

This test assumes the DB has no trigger automatically updating the timestamp. It demonstrates the difference between bulk DML and the entity lifecycle update; it does not mean every database must leave `updatedAt` unchanged when other triggers exist.

## 62. Testing rollback: Post* is not after commit

Do not test by actually sending an email inside a callback. Use an isolated test-only event recorder to verify that a callback can fire before rollback.

Conceptual example:

```text
Begin transaction
Persist Book, flush
Record that @PostPersist was triggered (test probe)
Rollback
Use new EntityManager:
    Book does not exist in the database
Yet the test probe may have recorded @PostPersist
```

If using a static counter to observe callbacks:

- Reset it before the test.
- Do not run tests in parallel sharing the counter.
- Do not use static probes in production.
- Ensure the event recorder does not affect transactions or JPA operations.
- Note that callback counts/orders may differ in complex lifecycle graphs.

The goal is to **prove that callback invocation does not equal durable commit**, not to use listeners as integration event publishers.

## 63. Testing callback ordering across a hierarchy

Suppose a project has:

```text
DefaultListener (XML)
    ↓
BaseEntityListener (@MappedSuperclass)
    ↓
BookListener (@Entity)
    ↓
BaseEntity callback
    ↓
Book callback
```

The test can use a test-only recorder logging markers:

```java
events.add("default-pre-persist");
events.add("base-listener-pre-persist");
events.add("book-listener-pre-persist");
events.add("base-entity-pre-persist");
events.add("book-entity-pre-persist");
```

After persisting, assert the order **against the JPA callback ordering rules actually present in the mapping**. Properly set up XML/default listener inheritance and avoid a global shared recorder if tests run in parallel.

Another test can use `@ExcludeDefaultListeners` to verify default callbacks are excluded properly; test `@ExcludeSuperclassListeners` to verify superclass listeners are not applied per policy.

Do not attempt to assert callback ordering across **multiple entity instances in a cascaded graph** if that ordering is not guaranteed by contract.

## 64. Checklist for choosing where to place logic

Before placing code into a callback or listener, ask:

1. Is the logic tied to the **local state** of the entity itself?
2. Does it need to run when the entity is persisted, updated, removed, or loaded?
3. Does it touch only scalar fields, or does it need to access associations?
4. Does it require `EntityManager`, queries, or repositories?
5. Does it need data from multiple entities within the same transaction?
6. Is there I/O, external APIs, email, a message broker, or filesystem access?
7. Must it run **after successful commit**?
8. Must it apply to bulk JPQL/native SQL or external writers?
9. Should it be protected by database constraints/triggers?
10. Is there an existing domain method to validate earlier?
11. Could the callback run at flush/auto-flush rather than on the setter line?
12. Does `@PrePersist` depend on an unavailable database-generated ID?
13. Is `@PostPersist` being mistaken for a committed transaction?
14. Might `@PreUpdate` not run if there is no persistent change?
15. Might `@PostLoad` compute a derived value that becomes stale after a setter?
16. Does the entity extend a mapped superclass containing callbacks?
17. Are there default listeners in ORM XML?
18. Are there duplicate listeners from superclasses and entities?
19. Are `@ExcludeDefaultListeners` or `@ExcludeSuperclassListeners` needed?
20. Does the listener have mutable internal state or thread-safety issues?
21. Is there a non-portable injection/provider/CDI dependency?
22. Does audit logic require an explicit actor context and timezone policy?
23. Is there an N+1 risk from lazy associations in callbacks?
24. Are `@Version`, entity state, and rollback involved?
25. Are there post-commit integration tests using a fresh EntityManager?
26. Are native/bulk paths that bypass callbacks tested?
27. Is rollback tested not to emit false-success external side effects?
28. Are SQL and flush timing observed during debugging?
29. Are service transaction and error boundaries clearly defined?
30. Is there an after-commit/outbox solution if reliable business events are needed?

If several answers show the logic depends on the database, relationships, or external services, an **application service or transactional outbox** is generally more suitable than an entity lifecycle callback.

## 65. Common misconceptions

### Misconception 1: Callbacks are a special kind of Java setter

No. Callbacks are invoked by the JPA provider during lifecycle operations; ordinary setters do not automatically trigger `@PreUpdate`.

### Misconception 2: `@PreUpdate` is always called on every `save()`

No. You must consider entity state, dirty checking, flush, merge, and the provider. Not every `save` produces a SQL UPDATE.

### Misconception 3: `@PostPersist` means the insert has committed

False. The SQL INSERT may have executed, yet the transaction can still roll back.

### Misconception 4: `@PostRemove` is a safe place to delete files or send emails

No. Side effects outside the DB do not roll back with the transaction.

### Misconception 5: `@PrePersist` is guaranteed to have an IDENTITY ID

No. A DB-generated ID may not be assigned yet at PrePersist.

### Misconception 6: In-entity callbacks and listeners share the same method signature

No. Entity callbacks take no parameters; listeners receive the entity.

### Misconception 7: Entity listeners get Spring DI automatically in every JPA runtime

No. You must distinguish between CDI/Jakarta Persistence support, Spring integration, and plain Java SE bootstrap.

### Misconception 8: A listener is invoked once for the whole transaction

No. Lifecycle callbacks are tied to entities and events, not a single transaction-level listener.

### Misconception 9: `@PostLoad` runs on every `find()` call

Not necessarily. The identity map may return an already managed instance.

### Misconception 10: `@PostLoad` is a good place to lazy-load all associations

No. It can cause N+1 queries and callback reentrancy.

### Misconception 11: Bulk JPQL UPDATE runs `@PreUpdate` for each row

No. Bulk DML bypasses entity lifecycle callbacks.

### Misconception 12: Native SQL DELETE runs `@PreRemove`

No. It acts directly on the database.

### Misconception 13: Database triggers fire JPA listeners

No. Triggers and listeners operate at two different layers.

### Misconception 14: Order's `@PreUpdate` runs whenever any OrderLine changes

Not guaranteed. The parent row must undergo a corresponding update lifecycle, or the application must use a dedicated root version/timestamp mechanism.

### Misconception 15: Callbacks are allowed to open transactions or run arbitrary queries

Non-portable and prone to reentrancy/flush issues. Move coordination to a service.

### Misconception 16: Exceptions from listeners can be ignored and committed anyway

Should not be done. The transaction may be rollback-only and persistence state has already failed.

### Misconception 17: Mapped superclass callbacks are the same as default listeners

No. They have different sources and exclusion rules.

### Misconception 18: `@ExcludeDefaultListeners` disables all callbacks

No. It targets only default listeners.

### Misconception 19: `@ExcludeSuperclassListeners` removes all superclass behavior

No. Its scope is specifically superclass listeners, not a command to strip entity inheritance.

### Misconception 20: Callbacks can manually increment `@Version` to handle concurrency

Do not do this. The version field is managed by JPA/the provider.

### Misconception 21: Spring Data's `@CreatedDate` is a JPA lifecycle annotation

No. It is a Spring Data auditing feature.

### Misconception 22: Listeners can replace all business service validation

No. Authorization, transaction coordination, and multi-entity rules still belong to services and DB constraints.

### Misconception 23: `@PostUpdate` always runs after all other SQL

No. It runs according to the corresponding update lifecycle, possibly before other operations in the transaction.

### Misconception 24: A test event recorder proves data was committed

No. It only proves the listener was invoked.

### Misconception 25: Callback order between parent and child follows Java collection order

Not portable. Rely only on ordering rules guaranteed by the specification.

## 66. Practice exercises

### Exercise 1: Choose a callback for `createdAt`

**Requirement:** When inserting a new Book via JPA managed persistence, automatically set `createdAt` if unset.

**Hint:** `@PrePersist` on the entity/mapped superclass or a listener; assign `Instant.now()` per clock policy. Do not rely on an IDENTITY ID.

### Exercise 2: Choose a callback for `updatedAt`

**Requirement:** When a managed Book is updated, update `updatedAt`.

**Hint:** `@PreUpdate`. Remember bulk/native SQL will not run it and a setter alone does not necessarily produce an UPDATE.

### Exercise 3: Sending email after INSERT

**Question:** Should `@PostPersist` be used to send a Book creation confirmation email?

**Answer:** No. The callback may run before commit; if rollback occurs, the email was sent erroneously. Use an appropriate after-commit/outbox mechanism.

### Exercise 4: No field modified

A transaction runs `find(Book)`, calls getters, then commits.

**Question:** Is `@PreUpdate` guaranteed to run?

**Answer:** No. If Book is not dirty and there is no update, you cannot rely on PreUpdate running.

### Exercise 5: In-entity callback with parameter

```java
@PrePersist
void before(Book other) {}
```

**Question:** Is this a valid standard signature for an in-entity callback?

**Answer:** No. Callback methods inside an entity take no parameters.

### Exercise 6: Listener accepting an entity

```java
@PrePersist
void before(Book book) {}
```

**Question:** Can this be used in a listener class?

**Answer:** Yes, if the listener is properly declared and satisfies JPA callback method requirements.

### Exercise 7: Trimming every created Book

**Question:** Should title trimming be placed in a domain method or PrePersist?

**Hint:** A domain method validates/normalizes early. PrePersist can act as an extra safeguard for managed inserts. If bulk/native writes also exist, appropriate constraints/SQL rules are needed.

### Exercise 8: `@PostLoad` and derived fields

Book has `@Transient totalWithTax` calculated in PostLoad. Afterward, code modifies `price`.

**Question:** Does `totalWithTax` update automatically?

**Answer:** No. Recompute it in the setter or use a computed getter/DTO.

### Exercise 9: `@PostLoad` and the identity map

Two `em.find(Book.class, id)` calls in the same EntityManager.

**Question:** Are two PostLoad invocations guaranteed?

**Answer:** No. The second call may return the already-loaded managed instance.

### Exercise 10: OrderLine orphan removal

Order removes a line, and the provider deletes the child on flush.

**Question:** Is the parent's `@PreUpdate` guaranteed to run?

**Answer:** No. Deleting a child does not necessarily update the parent row. The child's remove lifecycle is the relevant milestone for that operation.

### Exercise 11: Native SQL UPDATE

```sql
UPDATE books SET title = ? WHERE id = ?;
```

**Question:** Does `@PreUpdate` run?

**Answer:** Not via the managed entity lifecycle.

### Exercise 12: Bulk CriteriaUpdate

A batch uses `CriteriaUpdate<Book>`.

**Question:** Do entity listeners apply to each row?

**Answer:** No; that is bulk DML, not a per-entity lifecycle update.

### Exercise 13: Rollback

`@PostPersist` was recorded by a test probe, followed by rollback.

**Question:** Must the database still contain the Book?

**Answer:** No. Callback invocation does not mean commit.

### Exercise 14: Listener needing a repository

AuditListener wants to query the Users table to get the modifier's name.

**Question:** Is this portable?

**Answer:** No. Callbacks are not the place to invoke `EntityManager`/queries or access other graphs; obtain the actor from a properly designed service/auditing context.

### Exercise 15: Default listener

Book does not declare `@EntityListeners`, yet a default listener from ORM XML still runs.

**Question:** Is this an error?

**Answer:** No. Default listeners are configured outside the Java entity class.

### Exercise 16: Exclude default

Book has `@ExcludeDefaultListeners`.

**Question:** Is an entity-local `@PrePersist` automatically disabled?

**Answer:** No. The annotation excludes default listeners per the rules; it does not disable all entity callbacks.

### Exercise 17: Exclude superclass

A mapped superclass declares AuditListener; a subclass has `@ExcludeSuperclassListeners`.

**Question:** What gets excluded?

**Answer:** Superclass listeners according to inheritance rules, not every method/field of the superclass.

### Exercise 18: Listener counting POST updates

A test runs with Hibernate batching, calls `save` on 30 Books, and commits.

**Question:** Can you assert the callback count equals the number of `save` calls?

**Answer:** No. You must consider how many entities were actually updated and the provider lifecycle; `save` does not guarantee an UPDATE per call.

### Exercise 19: Version

A `@PreUpdate` listener manually increments the `@Version` field.

**Question:** Should you do this?

**Answer:** No. Version is a mechanism managed by JPA for optimistic locking.

### Exercise 20: User identity

A batch job has no HTTP principal, yet a listener tries reading the user from Spring SecurityContext.

**Question:** What is the risk?

**Answer:** The context may be empty or wrong, causing null audits or incorrect actor attribution. An explicit actor policy is needed for batch jobs.

### Exercise 21: Domain events

After every Book update, a message must be sent to the search system.

**Question:** Is `@PostUpdate` sufficient to guarantee one message per committed update?

**Answer:** No. The callback may run before rollback, retries may occur, and it offers no delivery guarantee. Look at transactional outbox and consumer idempotency.

### Exercise 22: Query auto-flush

The application changes `Book.title`, then executes a JPQL SELECT under AUTO flush mode.

**Question:** Why might `@PreUpdate` appear in the stack trace during SELECT?

**Answer:** Query-triggered auto-flush synchronizes the pending Book update before returning results.

### Exercise 23: Listener inheritance

`BaseEntity` has a listener and `Book` has its own listener.

**Question:** What needs to be checked?

**Answer:** The order of default/superclass/entity listeners and callback methods, along with exclusion and override rules.

### Exercise 24: Accessing a lazy relation in PostLoad

`@PostLoad` reads `book.getReviews().size()` for 100 Books.

**Question:** What is the danger?

**Answer:** N+1 queries or reentrant loading, plus transaction/SQL overhead. Move fetch plans and aggregations to queries/services.

### Exercise 25: Choosing the right tool

A system uses JPA, JDBC batch jobs, and stored procedures; every price change must be audited.

**Hint:** Do not rely solely on `@PreUpdate`; establish a policy covering all write paths, appropriate database auditing/CDC, or application transaction auditing, and test end-to-end.

## Conclusion

**JPA lifecycle callbacks and entity listeners help handle local logic at specific milestones in the managed entity lifecycle**, not as replacements for transactions, application services, or database constraints.

The seven standard events—`@PrePersist`, `@PostPersist`, `@PreUpdate`, `@PostUpdate`, `@PreRemove`, `@PostRemove`, and `@PostLoad`—correspond to hook points before/after persistence operations or after loading an entity. In-entity callbacks generally suit rules tightly coupled to the entity itself; separate listeners suit cross-cutting behavior such as timestamps, normalization, and certain kinds of audit metadata. When superclass or default listeners are present, you must understand invocation order, `@EntityListeners`, and exclusion annotations.

The key takeaway is that **callbacks run according to the JPA lifecycle, not when a transaction is durably committed**. `@PostPersist`/`@PostUpdate`/`@PostRemove` can run before commit and do not automatically roll back external side effects. `@PreUpdate` does not run simply because a setter was called and **does not apply to bulk JPQL/Criteria/native SQL**; `@PostLoad` is not guaranteed to run on every `find` if the entity is already managed in the context.

A good callback should be **small, deterministic, operate mainly on non-relationship state of the current entity, and avoid calling the database or external services**. For multi-entity logic, validation/authorization, post-commit domain events, or auditing across all write paths, choose appropriate services, transaction synchronization, outboxes, DB constraints, or auditing infrastructure.

When designing, ask: **"Is this an entity event or a transaction event? Does the logic only need local state, or must it access the database/relationships? Must it run for bulk/native updates? If the transaction rolls back after the callback, will the system still remain consistent?"**. Answering these four questions clearly is the foundation for using callbacks and entity listeners in their proper roles—testable and free of unintended side effects.
