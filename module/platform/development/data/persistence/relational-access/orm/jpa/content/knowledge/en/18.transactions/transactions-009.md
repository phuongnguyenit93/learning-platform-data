# Handling In-Memory Entities After Rollback

When a transaction fails in JPA, developers often call `rollback()` and expect everything to revert to its original state. **The database can undo write operations belonging to the transaction, yet Java objects do not automatically revert setters, business methods, or in-memory collection edits.**

This is the core takeaway of **"Handling In-Memory Entities After Rollback"**, part of the **Transactions** chapter under the **Data Persistence Relational Access ORM JPA** topic.

Suppose a transaction changes a book's title:

```java
Book book = entityManager.find(Book.class, 42L);
book.rename("Advanced JPA");
entityManager.getTransaction().rollback();
```

After rollback, the database row still keeps the old title, yet the Java variable `book` may still return `"Advanced JPA"`. The object can even still hold a newly generated ID, a changed version, or an appended collection element, even though the corresponding changes never committed.

Therefore, handling rollback properly requires separating **four layers of state**:

1. **Java object state**: fields, references, collections, flags, and data sitting in the heap.
2. **Persistence context**: which entities remain managed, and which changes were tracked or queued for flush.
3. **Database transaction**: which SQL statements executed and whether they committed or rolled back.
4. **Effects outside the database**: emails, messages, HTTP calls, files, caches, and side effects not necessarily governed by the same transaction.

This article progresses from basic examples to transaction structuring, handling new/modified/scheduled-for-removal entities, ID and version issues, retries, Spring/Jakarta EE, and exercises to spot common pitfalls.

## 1. What Does Rollback Actually Undo?

A relational transaction might consist of:

```sql
BEGIN;

UPDATE books
SET title = 'Advanced JPA'
WHERE id = 42;

INSERT INTO audit_logs(entity_id, action)
VALUES (42, 'RENAME_BOOK');

ROLLBACK;
```

When rollback succeeds, SQL changes **belonging to that transaction** are undone per DBMS semantics. However, rollback is not equivalent to the application automatically calling:

```java
book.rename(oldTitle);
auditLogs.remove(newAuditLog);
```

JPA and the database cannot arbitrarily reverse every Java operation that executed:

- Setters may have altered fields.
- Collections may have had elements added or removed.
- New objects may have been instantiated and referenced by other variables.
- An ID or sequence value may have been allocated.
- In-memory events may have been published.
- Emails or HTTP requests sent externally may have already completed.

Visualize it:

```text
                    Transaction before failure
                               │
          ┌────────────────────┼───────────────────┐
          ▼                    ▼                   ▼
      Java heap       Persistence context       Database
 book.title="New"      Book dirty             title="Old"
          │                    │                   │
          │                    └── flush ─────────►│ title="New"
          │                                        │ (uncommitted)
          └─────────────────────── rollback ──────►│
          │                                        │ title="Old"
          ▼                                        ▼
  Java object may still                        DB undid the
  have title="New"                             transaction
```

**Database rollback is not an "undo object graph" feature inside the JVM.**

### Do Not Equate Milestones

| Event | What You Should Reliably Know |
| --- | --- |
| Calling setter on managed entity | Java state changed; SQL may not have run yet |
| Calling `persist()` | Entity enters persistence lifecycle; INSERT may be deferred or run early |
| Calling `flush()` | Provider syncs changes to DB in appropriate transaction; not committed yet |
| Query triggering auto-flush | Some write SQL may have run prior to SELECT; not committed yet |
| Calling `commit()` successfully | Database transaction confirmed per DB rules |
| Calling `rollback()` successfully | Transaction's SQL undone; Java objects do not auto-revert |
| Error during commit | Do not assume transaction committed; rely on contract and handle uncertain outcome |

Verify **the transaction actually rolled back cleanly** before trusting database state reverted. With network incidents or connection loss at commit, the application sometimes cannot immediately know the final outcome; in such cases use verification mechanisms or idempotency instead of jumping to certainty.

## 2. Illustrative Entity

We use a `Book` entity with title, price, and version fields:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;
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

    protected Book() {
        // JPA requires a no-arg constructor.
    }

    public Book(String title, BigDecimal price) {
        rename(title);
        changePrice(price);
    }

    public Long getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getTitle() {
        return title;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void rename(String newTitle) {
        if (newTitle == null || newTitle.isBlank()) {
            throw new IllegalArgumentException("title");
        }
        title = newTitle.trim();
    }

    public void changePrice(BigDecimal newPrice) {
        Objects.requireNonNull(newPrice, "price");
        if (newPrice.signum() < 0) {
            throw new IllegalArgumentException("price must be non-negative");
        }
        price = newPrice;
    }
}
```

Illustrative database structure:

```sql
CREATE TABLE books (
    id BIGINT PRIMARY KEY,
    version BIGINT NOT NULL,
    title VARCHAR(200) NOT NULL,
    price DECIMAL(14, 2) NOT NULL
);
```

Assume an existing row:

| id | version | title | price |
| ---: | ---: | --- | ---: |
| 42 | 3 | Basic JPA | 180000.00 |

A transaction may load `Book #42`, change title/price, and then roll back for any reason: unique constraint error, foreign key error, optimistic locking, business exception, or failure at commit.

## 3. Managed Entities After Rollback: Objects Do Not Self-Restore

Consider this resource-local JPA code:

```java
EntityManager em = emf.createEntityManager();
Book book;

try {
    em.getTransaction().begin();

    book = em.find(Book.class, 42L);
    book.rename("Advanced JPA");
    book.changePrice(new BigDecimal("250000.00"));

    em.flush(); // SQL may have executed inside transaction.

    em.getTransaction().rollback();
} finally {
    em.close();
}
```

The database does not save the rolled-back changes. Yet the Java object `book` has no general mechanism making:

```java
book.getTitle()
```

automatically return the old value `"Basic JPA"`. Normally, the field changed by the setter remains `"Advanced JPA"`.

Distinguish:

```text
After successful rollback:

Database:
  books.id = 42
  title = "Basic JPA"
  price = 180000.00

Java variable book:
  id = 42
  title = "Advanced JPA"        <- previously assigned value
  price = 250000.00             <- previously assigned value
```

**Java objects are not proof of database state after rollback.**

### Why Is There No Automatic Setter Reversal?

Providers may hold snapshots for dirty checking or optimistic locking, yet those snapshots are not a contract promising that after rollback the provider will restore every field, every collection, transient reference, domain event, or value computed by business methods.

A setter can have side effects:

```java
public void rename(String newName) {
    this.title = newName;
    this.slug = createSlug(newName);
    this.history.add("Renamed to " + newName);
}
```

Even when the database rolls back, JPA has no obligation to run an algorithm reversing all mutations across the Java object graph. The safe approach is **never continuing to treat that object as a synchronized source of truth**.

## 4. Can the Persistence Context Still Be Used After Rollback?

After a transaction rolls back, distinguish **entity instances**, **persistence context**, and **EntityManager handle**.

With transaction-scoped persistence contexts, when the transaction ends in rollback, the corresponding context also ends; entities it previously managed become detached. With extended or application-managed contexts, rollback rules have specific lifecycle details; generally, do not assume the context keeps a consistent managed state from the failed transaction.

A practical rule:

> **After a rollback or persistence error causing transaction failure, stop using the modified object graph as if it remained managed and consistent with the database.**

With a resource-local `EntityManager`, the handle may still report open after rollback in some cases. However, `em.isOpen() == true` **is not proof that the persistence context holds safe state to resume the old transaction**.

Especially after a DB/ORM error, the clear and safe choice is usually:

1. Roll back if the transaction is active and rollback can still execute.
2. Close the `EntityManager` of the failed unit of work.
3. Discard entities holding state from that transaction.
4. Open a fresh `EntityManager`/transaction.
5. Re-read entities from the DB and reapply the **valid business intent**, never blindly copying old objects.

Diagram:

```text
Transaction fails
        │
        ▼
rollback()
        │
        ▼
End unit of work and close/discard context
        │
        ├── Do not keep using old entities as managed
        │
        └── When needing retry / re-read:
                    │
                    ▼
             New EntityManager
                    │
                    ▼
             find(id) from DB
                    │
                    ▼
             Reapply command
                    │
                    ▼
             New transaction
```

Do not use `clear()` or `refresh()` as a way to "revive" a failed transaction and skip rollback. They have their own meanings and require valid contexts/states.

## 5. Does `em.contains(entity)` After Rollback Tell Whether the Row Still Exists?

No. `EntityManager.contains(entity)` checks **whether the instance is managed in the current persistence context**, not whether the database has a row.

Before rollback:

```java
Book book = em.find(Book.class, 42L);
System.out.println(em.contains(book)); // true if found and managed
```

After rollback, `contains` depends on context/EntityManager lifecycle. Even if it returns `false`, that **does not mean row Book #42 was deleted**. The object can be detached while the database row still exists.

Similarly:

```java
book.getId() != null
```

proves neither that the object is managed nor that the corresponding row exists in the database.

| Indicator | What It Indicates | What Cannot Be Inferred |
| --- | --- | --- |
| `book.getId() != null` | Java object holds an ID value | Row committed / exists / is managed |
| `em.contains(book) == false` | Object is not managed in that context | Row was deleted or never existed |
| `em.isOpen() == true` | EntityManager handle is not closed | Context post-error is reliable and safe for retry |
| `book.getTitle()` | Current Java object state | Committed value in database |
| `rollback()` succeeded | DB transaction undid its changes | Java fields/collections reverted |
| `em.find(Book.class, id)` in new context | Managed instance matching DB state seen by query | All concurrency issues are solved |

**Never use a Java variable's state after rollback to predict transaction outcome.**

## 6. Safe Example: Roll Back Then Re-Read with a New EntityManager

A simple implementation for an update operation:

```java
public void renameBook(
        EntityManagerFactory emf, Long id, String newTitle) {

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        Book book = em.find(Book.class, id);
        if (book == null) {
            throw new IllegalArgumentException("Book not found");
        }

        book.rename(newTitle);

        em.getTransaction().commit();
    } catch (RuntimeException ex) {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
        throw ex;
    } finally {
        em.close();
    }
}
```

In the method above, `book` is not returned after an error. If the caller needs current state after a failed transaction, query in another unit of work:

```java
public BookSnapshot loadBookSnapshot(
        EntityManagerFactory emf, Long id) {

    EntityManager em = emf.createEntityManager();
    try {
        Book book = em.find(Book.class, id);
        if (book == null) {
            return null;
        }

        return new BookSnapshot(
            book.getId(),
            book.getTitle(),
            book.getPrice(),
            book.getVersion()
        );
    } finally {
        em.close();
    }
}

public record BookSnapshot(
    Long id,
    String title,
    BigDecimal price,
    Long version
) {}
```

The DTO `BookSnapshot` represents data read at query time; it does not expose a managed entity outliving its context.

### Why Use a Fresh Context?

If reusing an old object, you cannot be sure whether current fields reflect committed state or leftovers from a failed transaction. With a fresh context, the application has a clean scope to reload database rows under current isolation/locking.

Also understand that if another transaction committed after ours rolled back, the newly read state **does not necessarily equal the exact snapshot before we started**. It is data visible under the transaction isolation of the new read.

## 7. New Entity `persist()` Then Rollback: ID Does Not Prove Data Saved

This is a common source of bugs.

```java
Book book = new Book(
    "Java Persistence",
    new BigDecimal("150000.00")
);

em.getTransaction().begin();
em.persist(book);

// ID may already be allocated here or after flush.
em.flush();

Long generatedId = book.getId();

em.getTransaction().rollback();
```

After rollback:

- The new Book row is not committed in the rolled-back transaction.
- The Java object `book` still exists.
- `book.getId()` **may still hold the allocated value**.
- The consumed sequence/identity value is not necessarily reclaimed.
- `generatedId != null` cannot be used as proof a Book record exists.

Diagram:

```text
New Book:
  id = null
  title = "Java Persistence"

persist/flush:
  id = 123              <- value may be allocated
  INSERT id=123         <- belongs to uncommitted transaction

rollback:
  DB no longer has the row created by transaction
  Java Book may still have id=123
```

Do not "retry" by calling `persist(book)` on the exact same old object inside a new context without considering state/ID strategy. With auto-generated keys, an object with an ID may be classified differently from a new entity by the provider, leading to detached-entity, identity, or duplicate-key errors depending on mapping.

### More Controllable Retry Approach

Instead of reusing an entity from a failed transaction, keep a **pure data command/DTO**:

```java
public record CreateBookCommand(
    String title,
    BigDecimal price
) {}
```

Each attempt creates a new entity and a new transaction:

```java
public Long createBookOnce(
        EntityManagerFactory emf,
        CreateBookCommand command) {

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        Book book = new Book(
            command.title(),
            command.price()
        );
        em.persist(book);

        em.getTransaction().commit();
        return book.getId();
    } catch (RuntimeException ex) {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
        throw ex;
    } finally {
        em.close();
    }
}
```

With a retry policy, each attempt can invoke the method with the **same immutable command** while constructing a fresh `Book`. Combine with an idempotency key/natural key if repeated requests risk creating duplicate records or when a prior commit outcome is uncertain.

### Why Can Sequences "Skip Numbers"?

Many sequence/identity generators do not roll back their counters alongside transaction DML. After rollback, ID 123 may not be reused and the next creation receives 124 or another number.

**ID gaps by themselves are not proof of data loss.** Never design business logic relying on IDs being contiguous.

## 8. Entity Modified Then Rolled Back: Avoid Merging Stale Objects

Suppose a transaction loads `Book #42`, edits its price, and rolls back:

```java
Book detachedAfterFailure = ...;
detachedAfterFailure.changePrice(
    new BigDecimal("999999.00")
);
```

If code later opens a new transaction and calls:

```java
Book managed = newEm.merge(detachedAfterFailure);
```

then `merge()` can **copy the old object's state into the managed entity**, including price `999999.00`—which was a rolled-back change that should never have been applied.

This is a severe logic bug: the application accidentally **persists changes from a failed transaction**.

### `merge()` Does Not Mean "Recover from DB"

`EntityManager.merge(detached)` merges state from a detached entity into the corresponding managed instance. It **is not** a command to discard local changes and read latest data from the database.

| Goal | Usually Suitable Approach |
| --- | --- |
| Discard changes from failed transaction | Discard old object/graph, reload entity in new context |
| Update a few valid fields from request | Load fresh managed entity then call domain methods for permitted fields |
| Intentionally sync detached graph | Use `merge()`, manage version/cascade and returned result |
| Refresh DB state for a valid managed entity | Use `refresh()` when contract/state permits |
| Retry a business operation | Rerun command in new transaction, never reuse broken graph |

If business logic needs some valid changes retained after rollback, **extract the intent** into a validated command rather than silently merging the entire stale object.

## 9. Entity Marked for Removal `remove()` Then Rolled Back

For an existing entity:

```java
em.getTransaction().begin();

Book book = em.find(Book.class, 42L);
em.remove(book);

em.flush(); // DELETE may have run, yet uncommitted.

em.getTransaction().rollback();
```

After successful rollback:

- Row Book #42 can still exist in the database, because DELETE belonged to the undone transaction.
- Java object `book` still exists on the heap.
- Never treat that object as having "returned to normal managed state" to continue editing/committing in some context.
- To proceed, read Book #42 into a fresh transaction/context.

Diagram:

```text
Before:
  DB: Book #42 exists
  Context: Book #42 managed

remove():
  Context: Book #42 marked for removal

flush():
  DB transaction: DELETE #42 executed
  Uncommitted

rollback():
  DB: undoes DELETE, Book #42 still exists
  Java object: does not auto-become managed in new context
```

### What If the Deleted Object Was Linked to Other Entities?

`Book` might belong to `Author.books` or `Order.items`. After application code calls a helper removing the link and `remove(book)`, Java collections may have been modified:

```java
author.getBooks().remove(book);
em.remove(book);
em.getTransaction().rollback();
```

The database rolls back the DML, yet the `author.getBooks()` collection in the old object graph **does not automatically re-add `book`**. Continuing to use that collection could trick business logic into thinking the association was removed.

Therefore, when rolling back a graph with associations, **discard the entire related graph**, not just the object passed to `remove()`.

## 10. Collections and Bidirectional Relationships Do Not Auto-Sync Back

A JPA graph might contain:

```java
@OneToMany(mappedBy = "order", cascade = CascadeType.ALL)
private List<OrderLine> lines = new ArrayList<>();
```

And on the `OrderLine` side:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "order_id", nullable = false)
private PurchaseOrder order;
```

Suppose a transaction adds a new order line:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
OrderLine line = new OrderLine(...);

order.addLine(line);  // Updates order.lines and line.order.
em.flush();

em.getTransaction().rollback();
```

After rollback:

- The new `OrderLine` row is not committed.
- `order.lines` in the old object graph may still contain `line`.
- `line.order` may still point to `order`.
- `line.id` may already have been allocated.
- Collection wrappers/proxies from the failed context should not be reused arbitrarily to start a new transaction.

A very dangerous operation is:

```java
newEm.merge(orderFromRolledBackTransaction);
```

If mappings cascade MERGE/ALL and the graph contains `line` which no longer exists in the database, the provider may try merging rolled-back state into fresh data. Results depend on mapping and versioning, potentially failing or pushing unwanted changes back into the database.

**For rollbacks on aggregates, discarding the old graph and reloading the aggregate in a fresh context** is a far safer rule than trying to "patch collections piece by piece."

## 11. Rollback After Flush or Query Must Still Be Handled Normally

`flush()` can happen at many points:

- When the application calls `em.flush()`.
- During commit.
- Before a JPQL/Criteria query when `FlushModeType.AUTO` requires results to reflect pending changes.
- Because the provider must generate an ID or satisfy specific constraints/mappings.

Example:

```java
em.getTransaction().begin();

Book book = em.find(Book.class, 42L);
book.rename("Edited Title");

Long count = em.createQuery(
    "SELECT COUNT(b) FROM Book b WHERE b.title = :title",
    Long.class
).setParameter("title", "Edited Title")
 .getSingleResult();

// Query in AUTO mode may have triggered flush.
em.getTransaction().rollback();
```

Even if SQL `UPDATE` executed before SELECT, rollback still undoes the transaction's UPDATE. Still, the Java object may retain the edited title.

### An Exception at getResultList Does Not Mean a SELECT Error

Suppose a pending change violates a unique constraint. If an AUTO-mode query triggers flush, the exception may be thrown at:

```java
query.getResultList();
```

instead of at:

```java
em.getTransaction().commit();
```

After such an error, do not try to use the old persistence context to tweak a few fields and "re-run the query" if the transaction was marked rollback-only or the provider reports invalid state. Handle the failed transaction and create a new unit of work.

This is why **both query operations and commit** must be covered by proper transaction error handling, rather than wrapping only `commit()`.

## 12. `@Version` and Optimistic Locking After Rollback

An entity having:

```java
@Version
private Long version;
```

helps detect conflicts when two transactions update the same entity under optimistic locking.

Suppose `Book #42` in the DB has version 3. In transaction A:

```java
Book book = em.find(Book.class, 42L);
book.rename("Title changed by A");
em.flush();
```

The provider may emit SQL like:

```sql
UPDATE books
SET title = ?, version = 4
WHERE id = 42 AND version = 3;
```

Yet if A rolls back afterwards, the version in the database remains 3 if no other transaction committed on it. The Java object `book` might hold version 4 or another internal state determined by the provider.

**Never conclude the Java object's version after rollback is the committed version in the DB.**

### When an Optimistic Lock Conflict Occurs

Suppose transaction B committed version 4 while transaction A still held version 3. At flush or commit, A can receive `OptimisticLockException`.

When hitting that exception:

1. Roll back transaction A per contract.
2. Discard the old context and entity state.
3. Open a new transaction.
4. Read the fresh entity/version from the DB.
5. Make a business decision: notify conflict, ask user to resubmit, or conditionally retry.
6. If retrying, use a command and re-check invariants on fresh data.

Never manually overwrite `book.version = 4` on a stale object and merge to bypass optimistic locking checks. Doing so can silently lose updates.

### When Can Version Be Updated?

The provider may update version at flush or another time according to its rules and strategies. On rollback, the Java-side version state must not be trusted. The right approach is **reading the existing row's version in a fresh context/transaction**.

## 13. First-Level and Second-Level Caches After Rollback

JPA typically has two data-management levels:

- **First-level cache / identity map**: tied to the persistence context, managing individual entity instances and dirty state.
- **Second-level cache / shared cache**: provider- and configuration-dependent; may store state shared across contexts.

Rollback can detach previously managed entities or render the context unsuitable for continued use. That is distinct from evicting/updating shared cache data.

### Never Reuse First-Level State of a Failed Transaction

An old managed entity may hold uncommitted values. It is best to end that context and use a new context for new business work.

### Does the Second-Level Cache Always Reflect the Database Accurately?

A compliant provider has mechanisms to coordinate caching and transactions. Still, if a system uses native SQL outside the ORM, multiple processes, custom caches, or provider-specific settings, understand cache invalidation policies when transactions roll back or update.

Never assume calling rollback updates every custom application-created Java cache. If the application maintains its own cache, publish/cache results only after transaction commit succeeds, or implement corresponding rollback/invalidation flows.

### Do Not "Fix" Rollback by Evicting the Entire Cache

Evicting cache entries can help when stale cache state is identified, yet it **does not restore Java objects held outside the cache**. Moreover, evicting the entire cache can degrade system performance. Identify the source of stale state and the scope of operations first.

## 14. Effects Outside the Database: Emails and Events Do Not Auto-Rollback

Suppose a registration service runs:

```java
em.getTransaction().begin();

Enrollment enrollment = new Enrollment(student, course);
em.persist(enrollment);

emailService.sendWelcomeMessage(student); // Side effect outside DB.

em.getTransaction().rollback();
```

The database does not keep the new enrollment, yet the email may already have been sent. Rollback cannot call "unsend email."

Same for:

- HTTP requests to payment systems.
- Publishing Kafka/RabbitMQ messages outside an appropriate transaction.
- Writing files or uploading to object storage.
- Updating Redis or caches not participating in the same transaction.
- Sending push notifications or WebSocket messages.
- Calling third-party APIs.

Thus, handling in-memory entities after rollback is only **one part** of system-wide consistency.

### Emitting Events After Commit

One option is registering a callback/hook **after the transaction commits successfully** to send notifications. In Spring, transaction-phase event mechanisms exist; in Jakarta EE, corresponding synchronization/event mechanisms exist.

However, if high reliability is required, sending events right after commit still has a failure window (DB committed yet process crashes before sending). **Transactional outbox** usually solves this better by writing an outbox record inside the same DB transaction, then having an independent worker send messages idempotently.

### Transactional Outbox Illustration

```text
Transaction:
  INSERT enrollment
  INSERT outbox_event
  COMMIT
       │
       ▼
Worker reads committed outbox
       │
       ▼
Sends notification / message
       │
       ▼
Marks event processed
```

If the transaction rolls back, neither the enrollment nor the outbox record commits. The worker sees no new event to send.

The key is **only placing side effects that truly belong to the transaction under the promise "rollback will undo it."**

## 15. Safe Exception-Handling Flow with a Resource-Local EntityManager

A standard implementation pattern:

```java
public void updatePrice(
        EntityManagerFactory emf,
        Long bookId,
        BigDecimal newPrice) {

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        Book book = em.find(Book.class, bookId);
        if (book == null) {
            throw new IllegalArgumentException("Book not found");
        }

        book.changePrice(newPrice);

        // Query or flush may detect errors before commit.
        em.getTransaction().commit();
    } catch (RuntimeException originalFailure) {
        if (em.getTransaction().isActive()) {
            try {
                em.getTransaction().rollback();
            } catch (RuntimeException rollbackFailure) {
                originalFailure.addSuppressed(rollbackFailure);
            }
        }

        throw originalFailure;
    } finally {
        em.close();
    }
}
```

Benefits:

- One EntityManager serves one unit of work.
- Clear transaction boundary.
- Exceptions from entity operations, queries, flush, or commit are all handled.
- Rollback is attempted while the transaction remains active.
- Entities are not reused after the unit of work fails.
- Context closes in `finally`.
- If rollback also fails, the rollback exception is attached without masking the root cause.

This is a **resource-local** pattern. In container-managed JTA or Spring, manually calling begin/rollback via `em.getTransaction()` is not necessarily valid; use your environment's transaction management approach.

### Note When commit Throws an Exception

Not every `commit()` error has a completely clear outcome. For instance, a network failure losing client connectivity after the DB already committed can leave an "indeterminate outcome" at the application layer. In that case, **unconditional retry** can cause a create operation to execute twice.

Distinguish:

- **Confirmed rollback:** transaction changes were undone.
- **Transaction marked rollback-only and ended in rollback:** no successful commit occurred.
- **Indeterminate commit outcome due to communication failure:** must check using a business key/idempotency mechanism or reconciliation workflow.

Do not simply treat every commit exception as proof nothing was written.

## 16. Handling Rollback in Spring `@Transactional`

In Spring, transactions are typically managed via `@Transactional`:

```java
@Service
public class BookService {

    private final BookRepository bookRepository;

    public BookService(BookRepository bookRepository) {
        this.bookRepository = bookRepository;
    }

    @Transactional
    public void rename(Long id, String newTitle) {
        Book book = bookRepository.findById(id)
            .orElseThrow(() ->
                new IllegalArgumentException("Book not found")
            );

        book.rename(newTitle);

        // Spring/JPA syncs appropriately inside transaction.
    }
}
```

If the method throws an exception triggering rollback per configuration, transaction database changes do not commit. Still, **modified Java objects are not automatically reset to their initial state**.

### Be Careful When Catching and Swallowing Exceptions Inside a Transaction

Example:

```java
@Transactional
public void dangerousOperation(Long id) {
    Book book = bookRepository.findById(id).orElseThrow();
    book.rename("New Title");

    try {
        bookRepository.flush(); // May detect constraint failure.
    } catch (RuntimeException ex) {
        log.warn("Flush failed", ex);
        // Swallow exception, then keep processing.
    }

    // Transaction may already be marked rollback-only.
}
```

If the transaction was marked rollback-only, swallowing the exception does not restore it to normal. When the method finishes, Spring may throw `UnexpectedRollbackException` or another exception because the transaction cannot commit as expected.

After a serious persistence error, do not continue running queries/writes on the same persistence context assuming "fixing a field and committing again" suffices.

### Spring Rollback Rules Are Not Universal JPA Rules

Under common Spring `@Transactional` defaults, runtime exceptions and errors trigger rollback; checked exceptions require extra configuration if rollback is wanted for them. You can use `rollbackFor` or other transaction rules depending on the project.

This is a **Spring policy**, not a universal rule that every checked exception automatically rolls back JPA transactions.

If a method catches an exception and does not rethrow it, Spring may not know rollback is needed unless the transaction was already marked rollback-only or code marks rollback via Spring's API.

### Retries Require a New Transaction

Do not retry in a loop inside a `@Transactional` that is already rollback-only:

```java
@Transactional
public void problematicRetry() {
    for (int i = 0; i < 3; i++) {
        try {
            doDatabaseWork();
            return;
        } catch (RuntimeException ex) {
            // Same transaction may already be broken.
        }
    }
}
```

Proper retry must sit **outside** the failed transaction so each attempt runs with a fresh transaction/persistence context. Use a separate service, framework retry mechanism, or an appropriate transaction template.

One Spring reminder: calling a `@Transactional` method via `this.someMethod()` inside the same class may bypass the transaction proxy under default proxy mode, thus not creating a new transaction just because the method is annotated. Understand proxying/weaving and real transaction boundaries.

## 17. Jakarta EE / JTA Context

In Jakarta EE, `EntityManager` may be container-managed and transactions coordinated by JTA. When errors occur, a service may need to mark the transaction rollback-only via the appropriate mechanism instead of calling `em.getTransaction().rollback()` as in resource-local.

Conceptual example:

```java
@Stateless
public class BookService {

    @PersistenceContext
    private EntityManager em;

    public void rename(Long id, String title) {
        Book book = em.find(Book.class, id);
        if (book == null) {
            throw new IllegalArgumentException("Book not found");
        }

        book.rename(title);
        // Container decides transaction commit/rollback.
    }
}
```

In a container environment:

- Do not close a container-managed `EntityManager` yourself.
- Do not use `getTransaction()` on a JTA EntityManager in resource-local fashion.
- Managed/detached scope depends on transaction-scoped vs extended persistence context.
- After transaction rollback, do not hold references to old entities assuming they will remain managed in a new transaction.

The business goal is identical in both Spring and Jakarta EE: **each unit of work has a clear transaction boundary; upon failure, discard unreliable state and reprocess in a suitable context**.

## 18. Why Is `refresh()` Not a Cure-All?

`EntityManager.refresh(entity)` requests reloading a **managed entity's** state from the database per JPA semantics.

Before a transaction fails, if you need to discard local changes in a still-valid situation, refresh can be helpful. Yet after rollback:

- The old entity may already be detached.
- The old persistence context may have ended or become unfit for continued use.
- The transaction may be rollback-only or the `EntityManager` closed.
- Calling refresh on a non-managed entity can throw `IllegalArgumentException`.

Code you should not write:

```java
try {
    em.getTransaction().commit();
} catch (RuntimeException ex) {
    em.getTransaction().rollback();

    em.refresh(book); // Not a general safe way to handle rollback.
}
```

A clearer approach after rollback is creating a new context and finding again:

```java
EntityManager freshEm = emf.createEntityManager();

try {
    Book fresh = freshEm.find(Book.class, bookId);
    // Use fresh to build a DTO / return read data.
} finally {
    freshEm.close();
}
```

If refresh is needed inside a fresh context, call it on a **managed instance of the fresh context**, not on a detached object from the old transaction.

## 19. Why Is `clear()` Also Not a Rollback?

`em.clear()` detaches managed entities from the persistence context. It **does not roll back the database transaction** and does not guarantee restoring fields of modified Java objects.

Example:

```java
em.getTransaction().begin();

Book book = em.find(Book.class, 42L);
book.rename("New Title");

em.clear(); // Book becomes detached; pending changes may be dropped.
em.getTransaction().commit();
```

`clear()` does not send SQL to undo already flushed changes, nor does it force-reset `book.title` to the old title. If the transaction needs rolling back, invoke rollback through the proper transaction mechanism.

Distinguish:

| API | Main Effect | Does Not Mean |
| --- | --- | --- |
| `em.flush()` | Syncs pending changes to DB inside transaction | Commit |
| `em.clear()` | Detaches all managed instances from context | Rollback or reset Java fields |
| `em.detach(entity)` | Detaches one instance from context | Delete DB row |
| `em.refresh(managed)` | Reloads state of managed entity per rules | Recover failed transaction |
| `em.merge(detached)` | Copies detached state into managed representative | Undo rolled-back changes |
| `rollback()` | Undoes DB transaction when successful | Undo all Java objects and side effects |
| `em.close()` | Ends application-managed EntityManager | Reverse all setters |

Do not pick the wrong operation simply because its effect looks "like cleaning up" in memory.

## 20. How to Retry Without Reapplying Failed State?

Retrying looks simple:

```java
try {
    save(entity);
} catch (RuntimeException ex) {
    save(entity); // Retry immediately with the exact same old entity?
}
```

Yet that same `entity` object may have already:

- Received a DB/provider-allocated ID.
- Incremented its version or modified timestamp/audit fields.
- Had child entities added to collections.
- Held references to removed entities.
- Contained values computed by the failed transaction.
- Become a detached object with stale state.
- Triggered external side effects.

Thus, retrying an object graph after rollback can be completely different from retrying the original **business intent**.

### Command-Based Retry Pattern

```java
public record ChangeBookPriceCommand(
    Long bookId,
    BigDecimal newPrice
) {}
```

Each attempt receives the command and loads fresh managed entities itself:

```java
public void changePriceOnce(ChangeBookPriceCommand command) {
    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        Book book = em.find(Book.class, command.bookId());
        if (book == null) {
            throw new IllegalArgumentException("Book not found");
        }

        book.changePrice(command.newPrice());

        em.getTransaction().commit();
    } catch (RuntimeException ex) {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
        throw ex;
    } finally {
        em.close();
    }
}
```

Outer retry coordinator:

```java
public void changePriceWithRetry(ChangeBookPriceCommand command) {
    RuntimeException last = null;

    for (int attempt = 1; attempt <= 3; attempt++) {
        try {
            changePriceOnce(command);
            return;
        } catch (TransientConcurrencyException ex) {
            last = ex;
            // Can apply backoff per system policy.
        }
    }

    throw last;
}
```

`TransientConcurrencyException` here is an **application-defined or translated classification exception**, not a standard Jakarta Persistence class. Retry only errors classified as transient and safe; never blindly retry every `RuntimeException`.

### Conditions for Safe Retries

1. **Each attempt gets a new transaction/context.**
2. **Input is a command/DTO independent of the old managed graph.**
3. **Reload committed data in the new attempt.**
4. **Re-check business invariants** because data may have changed.
5. **Handle optimistic locking/concurrency** per policy.
6. **Ensure idempotency** for creation or external side effects.
7. **Cap retry attempts and use bounded backoff.**
8. **Do not retry fixed validation/business-uniqueness errors** as though they will resolve themselves.

Never ignore indeterminate commit outcomes. Retrying a creation operation without an idempotency key can create two records if the previous attempt committed yet the client missed the response.

## 21. Keeping Business Intent Without Keeping Stale Entities

On rollback, there are two kinds of data:

- **Intent:** the user wanted to change book price to 250000, add course X, or cancel order Y.
- **Derived/persistent state:** loaded entity state, changes made by helpers, generated IDs, versions, association collections, and auxiliary fields.

We usually want to retain **valid intent**, while discarding **uncertain persistent state** from the failed transaction.

Example:

```java
public record AddCourseCommand(
    Long studentId,
    Long courseId
) {}
```

In the fresh attempt:

```java
Student student = em.find(Student.class, command.studentId());
Course course = em.find(Course.class, command.courseId());

if (student == null || course == null) {
    throw new IllegalArgumentException("Invalid references");
}

student.enroll(course);
```

Each attempt builds a fresh managed object graph from the DB and reapplies the enrollment intent. If the previous transaction rolled back, the student's collection in the fresh attempt will not carry transient elements added during the failed attempt.

For deletions, the command only needs the entity ID and deletion reason rather than passing a removed entity instance from a failed transaction.

## 22. Soft Deletes and Business State After Rollback

Many applications use **soft deletes**:

```java
@Column(name = "deleted", nullable = false)
private boolean deleted;

public void markDeleted() {
    deleted = true;
}
```

If a transaction calls:

```java
book.markDeleted();
em.getTransaction().rollback();
```

the database keeps `deleted = false`, yet the Java object may have `deleted == true`.

The problem is identical to changing a title, even without calling `em.remove()`. This demonstrates that **rollback does not only affect JPA's removed state**; every persistent field, status enum, and business state machine can diverge between heap and DB.

For example, an order might have run:

```java
order.markPaid();
order.reserveInventory();
order.addPaymentAttempt(attempt);
```

If the transaction rolls back, do not continue using `order.getStatus() == PAID` from the old graph to decide shipping. Use the latest committed data and proper event/outbox designs.

## 23. Do In-Memory Domain Events Need Cleanup?

Some aggregates store domain events in a collection:

```java
private final List<DomainEvent> pendingEvents = new ArrayList<>();

public void approve() {
    status = Status.APPROVED;
    pendingEvents.add(new OrderApproved(id));
}
```

If the transaction rolls back, `pendingEvents` in the old object may still hold `OrderApproved`. If code reuses that same aggregate and publishes all events, the system might emit events for an uncommitted change.

Choose a clear mechanism:

- Aggregates live only inside the transaction and are discarded when the transaction fails.
- Events are published only after commit succeeds.
- Or use a transactional outbox to bind events to the DB transaction.
- If an event buffer lives outside transactions, enforce a reliable clear/abort rule.

Never assume entity lifecycle and event lifecycle are kept in sync by JPA. `@PostPersist` or `@PostUpdate` also does not mean the transaction committed successfully; callbacks can run prior to rollback.

## 24. Concurrent Transactions: Rollback Does Not Rewind Data "Back to the Beginning"

Suppose initially:

```text
Book #42.price = 180000
```

Two transactions run concurrently:

```text
Transaction A                   Transaction B
reads price=180000              reads price=180000
sets price=200000               sets price=220000
                                commits successfully
A fails and rolls back
```

Depending on isolation and locking, actual execution may involve lock waits or conflicts. What matters is: after A rolls back, **the database can hold B's 220000**, not necessarily the 180000 from when A began.

Therefore, never "restore" by manually assigning the old state back:

```java
book.changePrice(new BigDecimal("180000.00"));
newTransaction.merge(book);
```

That action could **overwrite B's valid update**.

To proceed properly:

1. Open a new transaction/context.
2. Read the current price and version in the DB.
3. Compare A's business intent against fresh data.
4. Decide whether to reapply, reject conflict, or prompt user confirmation.
5. Write using appropriate locking/versioning.

**Rollback protects A's atomicity; it does not freeze or undo B's valid transaction.**

## 25. Is a Pre-Transaction Snapshot Enough to Restore Java Objects?

One might consider saving:

```java
String oldTitle = book.getTitle();
BigDecimal oldPrice = book.getPrice();
```

and on error:

```java
book.rename(oldTitle);
book.changePrice(oldPrice);
```

This can occasionally be helpful for **pure Java UI models** or simple view state. Yet for JPA entity graphs, it is not a general solution:

- Modified fields can be missed.
- Embedded objects may have been mutated internally.
- Collections had items added/removed.
- Bidirectional associations hold references needing sync.
- Generated IDs/versions may have changed.
- Lifecycle callbacks may have updated timestamps.
- Child entities may have been persisted/removed.
- Another transaction may have committed a new value after the snapshot.
- The provider has its own internal snapshots and context lifecycles.

Therefore, even if restoring a couple of display fields on an object works for UI rendering, **never use reversing setters as a replacement for database rollback or to make an old entity safely managed again**.

If the UI needs to preserve user input after an error, keep it in a **form DTO/view model**, not in a JPA entity from a failed transaction.

## 26. When Is `refresh()` on a Managed Entity Appropriate?

Before a rollback, while a transaction is still valid and you intentionally want to discard local edits, `refresh(managedEntity)` can reload database state. Still consider:

- Transaction isolation and flushed SQL results.
- Is the entity managed?
- Is there cascade REFRESH?
- Are there pending changes on other entities you still want to keep?
- Did another transaction modify the DB state?

Example:

```java
em.getTransaction().begin();

Book book = em.find(Book.class, 42L);
book.rename("Draft edit");

// If appropriate for business logic/context:
em.refresh(book);

// book is re-read from DB per refresh rules.
em.getTransaction().commit();
```

This manages **one managed entity inside a still-valid transaction**, not advice to "call refresh on every object after rollback."

After rollback, the safest path is usually **opening a fresh context and finding again**.

## 27. Do Savepoints and "Nested Transactions" Make Objects Self-Restore?

Some DBMSs support SQL savepoints:

```sql
SAVEPOINT before_step;
UPDATE books SET price = 250000 WHERE id = 42;
ROLLBACK TO SAVEPOINT before_step;
```

However, rolling back to a database savepoint **does not automatically revert the state of Java entities modified by JPA**. Moreover, JPA provides no general standard API to resynchronize identity maps/snapshots with arbitrary application-managed JDBC savepoints.

If a framework uses "nested transactions" backed by savepoints, check:

- Is the persistence context shared with the outer transaction?
- Do modified entities stay managed with stale/dirty state?
- Is the provider aware the savepoint rolled back?
- Which flushes ran before/after the savepoint?
- Is clearing/refreshing or creating a new transaction needed instead of continuing the old graph?

**Savepoints are a database transaction tool, not automatically a Java object graph undo mechanism.** Do not rely on equivalence without an explicit contract and integration tests for your provider/framework.

## 28. Distinguishing Rollback-Only from Already Rolled-Back Transactions

A transaction can be marked **rollback-only** before actually terminating.

For example, in Spring, an inner operation fails and the framework marks the transaction rollback-only. The caller catches the exception and continues:

```java
@Transactional
public void process() {
    doFirstStep();

    try {
        doStepThatMarksRollbackOnly();
    } catch (RuntimeException ex) {
        // Tries to continue, yet transaction may already be rollback-only.
    }

    doFinalStep();
}
```

Later methods can keep modifying Java objects, yet ultimately the transaction cannot commit. Code must understand:

- **Rollback-only:** decision that the transaction must not commit; transaction has not necessarily ended yet.
- **Rollback completed:** transaction has been undone and finished.
- **Entity state:** Java fields can continue being edited during both phases.
- **Persistence context:** may survive until transaction end, yet should not continue being operated on like a healthy transaction once broken.

Once a transaction is known to be uncommittable, halt that business flow and let the transaction manager finish rolling back instead of making further hard-to-explain edits.

## 29. Testing Rollback Properly

A common mistake is writing tests like:

```java
Book book = em.find(Book.class, 42L);

book.changePrice(new BigDecimal("250000.00"));
em.getTransaction().rollback();

assertEquals(
    new BigDecimal("180000.00"),
    book.getPrice()
); // Wrong assumption that rollback restores the object.
```

This assertion places the wrong expectation on the Java object. What needs testing is that **the database undid the transaction**, by reading in a fresh context.

### Integration Test Pattern

```java
@Test
void rollbackDoesNotCommitBookPrice() {
    Long bookId = existingBookId;

    EntityManager workEm = emf.createEntityManager();

    try {
        workEm.getTransaction().begin();

        Book book = workEm.find(Book.class, bookId);
        book.changePrice(new BigDecimal("250000.00"));

        workEm.flush();
        workEm.getTransaction().rollback();
    } finally {
        workEm.close();
    }

    EntityManager verifyEm = emf.createEntityManager();

    try {
        Book persisted = verifyEm.find(Book.class, bookId);

        assertEquals(
            0,
            persisted.getPrice().compareTo(
                new BigDecimal("180000.00")
            )
        );
    } finally {
        verifyEm.close();
    }
}
```

The test assumes fixture `Book #existingBookId` initially has price `180000.00` with no interfering transaction. Using `compareTo` avoids issues with `BigDecimal.equals()` comparing scale.

Another test can verify that the old object **must not be trusted as DB state**, though avoid hardcoding rigid expectations about all internal lifecycle details across providers. What is portable to assert is the DB outcome and transaction contract.

### Test Scenarios to Include

| Scenario | What to Verify |
| --- | --- |
| Edit scalar field then rollback | Database keeps previously committed value |
| `persist` new entity then rollback | No new row committed |
| `remove` entity then rollback | Old row still exists if untouched by other tx |
| Add child entity/association then rollback | No new link or child row committed |
| Flush before rollback | SQL may run yet does not commit |
| AUTO query triggers flush then rollback | DB still undoes changes |
| Optimistic lock conflict | Error handled, stale graph never merged to overwrite |
| Retry | Each attempt uses fresh context and creates no duplicates |
| Events/emails | No side effects emitted reflecting uncommitted data |
| Exception at commit | Handle indeterminate outcome/idempotency if applicable |

You do not need to assert SQL never ran. The goal is verifying **transaction outcomes** and post-failure state handling.

## 30. Common Mistakes When Handling Rollback

### Mistake 1: Believing Fields Revert to Old Values

```java
book.rename("New Title");
rollback();
System.out.println(book.getTitle());
```

Java value may still be `"New Title"`. Re-read from a new context when committed data is needed.

### Mistake 2: Reusing a Rolled-Back New Entity Because Its ID Is Non-Null

An ID may have been allocated before rollback. Do not infer row existence from the ID. Retry via a command with a new entity in a new transaction.

### Mistake 3: Merging an Entire Detached Graph After Rollback

`merge` can write back state that should have been discarded. Reapply only valid business changes onto a fresh managed graph.

### Mistake 4: Calling `refresh()` Directly on a Detached Entity After Rollback

`refresh` requires a managed entity per rules; using a fresh context and `find()` is safer after a failed transaction.

### Mistake 5: Using `clear()` as a Rollback Command

`clear()` only detaches entities; it neither replaces DB rollback nor resets fields.

### Mistake 6: Keeping Modified Association Collections in the Old Object Graph

Rollback does not re-add removed items nor remove added child objects in Java collections. Discard the old graph when continuing business logic.

### Mistake 7: Swallowing Exceptions and Continuing the Same Rollback-Only Transaction

The transaction cannot commit. Let it finish rolling back and start a new transaction if needed.

### Mistake 8: Emitting Events Before Commit

Database rolls back yet email/message already went out. Use after-commit hooks or outbox depending on reliability requirements.

### Mistake 9: Trying to Write an Old Snapshot Back to the Database

Another transaction may have validly updated it. Reload fresh state and handle conflicts instead of overwriting with pre-failure values.

### Mistake 10: Thinking an Error in `getResultList()` Only Involves the Query

In AUTO mode, queries can trigger flushing pending changes and hit constraint violations. This is a write-transaction error requiring rollback/new context.

### Mistake 11: Retrying Every Exception

Validation errors, duplicate business keys, and permanent constraints do not vanish on retry. Retry only errors classified as transient, with attempt/backoff limits.

### Mistake 12: Treating `EntityManager.isOpen()` as a Sign of a Safe Transaction

An open handle does not guarantee a clean context post-error. Control units of work and avoid reusing failed graphs.

## 31. Applied Exercises

### Exercise 1: Field Value After Rollback

```java
Book book = em.find(Book.class, 42L);
book.rename("Advanced JPA");
em.getTransaction().rollback();
```

**Question:** Is `book.getTitle()` guaranteed to revert to the old title?

**Answer:** No. Rollback undoes the DB transaction; setters on Java objects are not automatically reversed. Reload Book in a new context to inspect DB state.

### Exercise 2: Already Allocated ID

```java
Book book = new Book("A", new BigDecimal("100.00"));
em.persist(book);
em.flush();
Long id = book.getId();
em.getTransaction().rollback();
```

**Question:** Can you conclude that row ID was saved because `id != null`?

**Answer:** No. The ID could be allocated before rollback; the uncommitted INSERT was undone. Do not reuse the old object as a new entity without accounting for lifecycle.

### Exercise 3: Delete Then Rollback

```java
Book book = em.find(Book.class, 42L);
em.remove(book);
em.flush();
em.getTransaction().rollback();
```

**Question:** Can the DB still contain row 42?

**Answer:** Yes. DELETE in the rolled-back transaction did not commit. To continue processing, reload the entity in a new context.

### Exercise 4: Undone Collection

```java
order.addLine(newLine);
em.flush();
em.getTransaction().rollback();
```

**Question:** Does `order.getLines()` automatically remove `newLine`?

**Answer:** No. The Java object graph may still contain the added line even though the DB did not commit the corresponding record. Never unconditionally merge that graph.

### Exercise 5: Merge After Rollback

A rolled-back `Book` object still has `price = 999999`. The application opens a new transaction and calls `merge(book)`.

**Question:** Why is this dangerous?

**Answer:** Merge can copy the rolled-back price into the managed Book and write it to the DB. Load a fresh Book and apply the permitted command instead.

### Exercise 6: Concurrent Update

A reads price 100, B commits price 120, A rolls back after trying to set price 110.

**Question:** Should A write price 100 itself to "restore"?

**Answer:** No. That would overwrite B's valid update. Re-read price/version in a new transaction and handle the conflict.

### Exercise 7: External Event

A service persists an enrollment, sends an email, and then rolls back.

**Question:** Does the email automatically recall itself?

**Answer:** No. Defer event publishing until after commit or use an appropriate outbox.

### Exercise 8: Spring Rollback-Only

A `@Transactional` method catches an exception from a repository call, logs it, and continues running.

**Question:** Can you be sure the transaction still commits?

**Answer:** No. The transaction may have been marked rollback-only; Spring may throw `UnexpectedRollbackException` upon completion. Never keep using the same context as a healthy transaction.

### Exercise 9: Testing DB Outcomes

After rollback, a test asserts on `book.getTitle()` on the old object.

**Question:** Why does this not prove rollback worked?

**Answer:** Because the old object can retain edited state. Reload data in a fresh context and assert on observed DB state.

### Exercise 10: Query Error

After editing Book, `getResultList()` throws a unique constraint error.

**Question:** Can a query cause a flush, and what should be done?

**Answer:** Yes, especially with AUTO. Treat the transaction as failed, roll back, discard the old context/graph, and fix the root cause of the invalid change.

## 32. Reaction Workflow After Rollback in Real Applications

When a JPA operation fails, follow this workflow:

1. **Identify the error:** validation, constraint, optimistic lock, deadlock, connection failure, or business error?
2. **Determine transaction outcome:** did rollback succeed or is the commit outcome indeterminate?
3. **Ensure the transaction ends:** roll back if active and contract permits, or let the container/framework handle it.
4. **End the failed unit of work's context:** stop treating old managed/detached objects as trusted state.
5. **Do not try reversing setters on JPA entities** as the sole recovery mechanism.
6. **Keep valid commands/inputs**, not the entire dirty graph.
7. **Open a fresh context/transaction when needed:** use `find()` and read current state.
8. **Re-check invariants and versions**, as another transaction may have committed.
9. **Conditional retry:** only for transient errors, with attempt limits and idempotency.
10. **Do not emit side effects before commit:** use after-commit/outbox per requirements.
11. **Check caches/event buffers:** never use rolled-back transaction results to update shared state.
12. **Test against a real database:** verify DB state after rollback using a fresh context.
13. **Log proper diagnostic info:** transaction ID/correlation ID, primary error, suppressed rollback errors; avoid logging sensitive data.
14. **Return accurate feedback to caller:** conflict, validation error, retryable failure, or indeterminate outcome.
15. **Never mix transaction management APIs:** resource-local, JTA, and Spring transaction managers have distinct contracts.

This workflow minimizes the risk of "writing failed data back after rollback"—a bug even harder to spot than the original exception.

## Conclusion

**Rollback undoes changes belonging to the database transaction; it does not automatically restore every Java object on the heap.** A managed entity whose fields were edited can retain the new values after rollback. A `persist()`ed then rolled-back entity can retain an ID even though no row committed. A `remove()`d then rolled-back entity can still exist in the DB while the object graph was altered. Collections, versions, events, and external side effects require even more deliberate handling.

The safest principle after a failed JPA transaction is to **end the unit of work, stop reusing the suspect entity graph, open a fresh persistence context to read committed state, and reapply the business intent via a new transaction if needed**. `merge()`, `refresh()`, and `clear()` are not substitutes for rollback or a universal "undo" for all Java state.

When retrying, retry **commands**, never unconditionally retry **managed/detached objects from a failed transaction**. When sending notifications, tie event publishing to actual commit outcomes. And when verifying rollbacks, inspect the database via a fresh persistence context instead of trusting getters on old entities.

The final question to always ask is: **"What did the database roll back, what do Java objects still hold, which context remains trustworthy, and which business actions are safe to re-execute?"** Answering those four questions accurately is the foundation for handling JPA rollbacks safely and consistently.
