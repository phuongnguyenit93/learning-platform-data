# detach, clear, and Terminating State Management

## 1. Why You Must Understand When an Entity Stops Being Managed by Hibernate

When using Hibernate ORM, the same Java object can be newly created, managed by Hibernate inside a `Session`/`EntityManager`, and then become a **detached** object once it is no longer part of the persistence context. This is one of the most critical boundaries in the entity lifecycle: before that boundary, field changes can be detected by Hibernate to emit SQL; after that boundary, the exact same Java operation no longer automatically synchronizes to the database.

Imagine a book management application. A business operation might unfold like this:

```text
Database: books(id=42, title="Basic Hibernate", version=3)
                       │
                       │ em.find(Book.class, 42L)
                       ▼
             Persistence Context A
             ┌───────────────────────────────┐
             │ Book #42  [MANAGED]           │
             │ title = "Basic Hibernate"     │
             │ Hibernate tracks changes      │
             └───────────────────────────────┘
                       │
                       │ book.rename("Advanced Hibernate")
                       │ flush / commit
                       ▼
             SQL UPDATE when appropriate

On em.detach(book) or em.clear():
             Book #42 [DETACHED]
                       │
                       │ book.rename("Another new title")
                       ▼
             Changes only the current Java object
             No dirty checking by PC A for that object
```

In this lesson, the **persistence context** (abbreviated PC) is the set of currently managed entities and the information Hibernate needs to synchronize them with the database. The `detach()` and `clear()` APIs change PC membership; they are **not** operations that delete records from the database or shut down the entire connection infrastructure.

Three guiding questions throughout this lesson:

1. **Which entities are still managed?** Only those entities have their state changes tracked by Hibernate under normal mechanics.
2. **Which changes have already been flushed?** Leaving the PC before flush can cause unsynchronized changes to be lost.
3. **After detachment, what must you do if you want to write data?** Load a new managed instance and apply controlled changes, or use `merge()` with a full understanding of its semantics.

## 2. What Is a Persistence Context?

Hibernate typically manages entities through a `Session`. When using Jakarta Persistence, the application works through an `EntityManager`; Hibernate serves as the underlying provider supplying the `Session`. A persistence context tied to that management scope performs these duties:

- Maintains an **identity map**: within the same PC, the same entity type and identifier generally correspond to one representative managed instance.
- Knows the loaded entity state and current state to perform **dirty checking**.
- Manages scheduled `INSERT`, `UPDATE`, `DELETE` operations and relationship/collection changes prior to flush.
- Coordinates lazy loading, proxies, and persistent collections while still attached to the session.
- Supports lifecycle operations such as `persist`, `remove`, `refresh`, `detach`, and `merge`.

An example:

```java
Book first = em.find(Book.class, 42L);
Book second = em.find(Book.class, 42L);

System.out.println(first == second); // true within the same PC
System.out.println(em.contains(first)); // true if managed
```

Hibernate can use data from the PC to return an already-loaded object without re-reading the row, though not every HQL/JPQL query skips SQL. A query may still execute to determine the result set, and then map rows onto corresponding managed instances.

### 2.1. "Managed" Is Not Synonymous with "Transaction Is Committing"

An entity may remain in the persistence context after a transaction commits, depending on the EntityManager/session type and framework lifecycle scope. Conversely, an entity can be detached **while the transaction is still active**. Therefore:

- **Transaction** determines the atomic boundary of database changes.
- **Persistence context** determines which Java objects are currently managed by the ORM.
- **Session/EntityManager lifecycle** determines when the PC is created, cleared, and closed; scope depends on application-managed, container-managed, or transaction-scoped/extended persistence contexts.

Do not use "committed" as a synonym for "detached". In a typical transaction-scoped persistence context, the container may end the PC together with the transaction, but that is a runtime management choice rather than the general definition of `commit()`.

## 3. The Four Common Entity States

| State | Inside the Persistence Context? | Corresponding Row in DB? | Key Point to Remember |
|---|---|---|---|
| **Transient/New** | No | Not necessarily; newly created Java object typically has no row yet | `new Book(...)` is not yet managed; call `persist()` to request saving |
| **Managed/Persistent** | Yes | Yes, or scheduled for creation in transaction | Hibernate tracks it, supporting flush/dirty checking |
| **Detached** | No | Usually had a row before, though continued existence is not guaranteed | Has ID and old data; edits do not auto-flush |
| **Removed** | Marked for deletion in PC before completion | Row may not have been SQL DELETEd prior to flush | `remove()` is completely different from `detach()` |

State diagram:

```text
new Book(...)
      │
      ▼
   TRANSIENT ─────── persist() ─────────► MANAGED
                                          │
       ┌──────────────────────────────────┼───────────────────────┐
       │                                  │                       │
       │ em.detach(entity)                │ em.remove(entity)     │
       │ em.clear()                       │                       │
       │ close/end of PC                  │                       │
       ▼                                  ▼                       │
   DETACHED                            REMOVED                    │
       │                                                          │
       │ merge(detached) → returns managed instance               │
       └──────────────────────────────────────────────────────────┘
                                                                  │
                                          flush/commit syncs SQL
```

`merge()` **does not turn the original detached object into managed**. It copies appropriate state into a managed instance and returns that instance. If drawing a simplified arrow "DETACHED → MANAGED", remember there may be **two different Java references**.

## 4. Example Entity for Practicing Lifecycle Behavior

Suppose a PostgreSQL table:

```sql
CREATE TABLE books (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    isbn VARCHAR(32) NOT NULL UNIQUE,
    version BIGINT NOT NULL DEFAULT 0
);
```

Entity with Jakarta Persistence:

```java
package com.example.library.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "books")
public class Book {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 255)
    private String title;

    @Column(nullable = false, unique = true, length = 32)
    private String isbn;

    @Version
    private Long version;

    protected Book() {
        // Constructor for Hibernate/JPA.
    }

    public Book(String isbn, String title) {
        if (isbn == null || isbn.isBlank()
                || title == null || title.isBlank()) {
            throw new IllegalArgumentException(
                    "ISBN and title must have values");
        }
        this.isbn = isbn;
        this.title = title;
    }

    public Long getId() { return id; }
    public String getTitle() { return title; }
    public String getIsbn() { return isbn; }
    public Long getVersion() { return version; }

    public void rename(String newTitle) {
        if (newTitle == null || newTitle.isBlank()) {
            throw new IllegalArgumentException("Invalid title");
        }
        this.title = newTitle;
    }
}
```

The Hibernate ORM library, JDBC driver, `SessionFactory`, and database are assumed to be configured appropriately. When using Hibernate for schema verification, you can choose `hibernate.hbm2ddl.auto=validate` when migrations manage DDL. The following code snippets focus on PC operations, assuming an `EntityManager` within a transaction scope or an application `SessionFactory`.

## 5. detach(): Removing One Entity from the Persistence Context

Jakarta Persistence defines:

```java
entityManager.detach(entity);
```

After this call, the entity is no longer managed by that `EntityManager`. In native Hibernate `Session`, the `evict(entity)` API has a roughly equivalent meaning to remove an entity from the persistence context:

```java
session.evict(entity);
```

Keep in mind the difference between standard Jakarta Persistence APIs and Hibernate-specific APIs when writing code that needs to remain portable across JPA providers.

### 5.1. Exact Illustration with EntityManager

Example:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityTransaction;

EntityTransaction tx = em.getTransaction();
tx.begin();
try {
    Book book = em.find(Book.class, 42L);
    if (book == null) {
        throw new IllegalArgumentException("Book not found");
    }

    System.out.println(em.contains(book)); // true

    em.detach(book);
    System.out.println(em.contains(book)); // false

    book.rename("Title changed only in Java");

    tx.commit(); // Does not update the title field of the detached book
} catch (RuntimeException | Error failure) {
    if (tx.isActive()) {
        try {
            tx.rollback();
        } catch (RuntimeException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
    }
    throw failure;
}
```

This code illustrates an application-managed **resource-local EntityManager**; do not invoke `em.getTransaction()` directly when using JTA/container-managed transactions. In Spring, use `@Transactional` and avoid manual commits inside services.

`em.detach(book)` does not call SQL `DELETE`, does not automatically close the `EntityManager`, and does not end the transaction. It simply ends management of that object. Afterward, `rename()` still runs like a normal Java method, yet Hibernate no longer dirty-checks that object.

### 5.2. detach Does Not Make the Object Vanish

The Java object still exists as long as the application keeps a reference:

```java
Book book = em.find(Book.class, 42L);
Long id = book.getId();

em.detach(book);

System.out.println(book.getId().equals(id)); // true
System.out.println(book.getTitle());         // already-loaded fields remain readable
```

`detach()` does not set the ID to null, does not erase already-read data, and does not "reset" the object. If the application stores the detached `Book` in a cache or passes it to the UI layer, it remains a point-in-time snapshot of values; it can gradually become stale relative to the database.

### 5.3. Detaching One Entity, Not Clearing the Whole Session

```java
Book first = em.find(Book.class, 42L);
Book second = em.find(Book.class, 43L);

em.detach(first);

System.out.println(em.contains(first));  // false
System.out.println(em.contains(second)); // true
```

Here `second` remains normally managed. Thus `detach()` is useful when you only want to remove one specific object from the PC while keeping other entities managed.

## 6. clear(): Removing All Entities from the Persistence Context

Both Jakarta Persistence and Hibernate provide:

```java
entityManager.clear();
// Or:
session.clear();
```

This means **evicting all managed entities from the current persistence context**. Do not interpret "clear" here as deleting records in the database.

Example:

```java
Book a = em.find(Book.class, 42L);
Book b = em.find(Book.class, 43L);

System.out.println(em.contains(a)); // true
System.out.println(em.contains(b)); // true

em.clear();

System.out.println(em.contains(a)); // false
System.out.println(em.contains(b)); // false
```

`a` and `b` remain in memory if code retains references; already-loaded values can still be read. However, neither object is a managed entity of the old PC anymore.

### 6.1. Identity Map After clear

```java
Book oldReference = em.find(Book.class, 42L);

em.clear();

Book newReference = em.find(Book.class, 42L);

System.out.println(oldReference == newReference); // usually false
System.out.println(em.contains(oldReference));    // false
System.out.println(em.contains(newReference));    // true
```

In a normal scenario, the EntityManager creates a new managed instance after `clear()`. Even though both Java objects have `id=42`, they are not the same reference. Do not rely on `==` to compare entities living across different persistence contexts. When defining `equals()/hashCode()` on entities, ensure compatibility with generated IDs, detached instances, and proxies.

### 6.2. clear Does Not Close the EntityManager

After `em.clear()`, the same `EntityManager` (if still open) can continue querying and building a PC populated with fresh managed entities:

```java
em.clear();
Book book = em.find(Book.class, 42L);
// book is managed again, as a result of a fresh load.
```

`clear()` is **not** `close()`; it does not automatically sever all JDBC connections, stop the transaction, or close the shared pool.

## 7. Comparing detach, clear, flush, close, and remove

These APIs have short names yet vastly different effects:

| Operation | Scope | Entity Afterward | SQL/Transaction | Typical Use Case |
|---|---|---|---|---|
| `em.detach(entity)` | One entity and targets with appropriate cascade DETACH | No longer managed in that PC | Does not auto-commit/DELETE; unflushed changes can be lost | Stop tracking one object |
| `session.evict(entity)` | Similar in native Hibernate | No longer managed | Does not auto-commit | Hibernate Session API |
| `em.clear()`/`session.clear()` | Entire PC | All entities become detached | Unflushed changes are not later synchronized via this PC | Batching, discarding held state, preventing PC bloat |
| `em.flush()` | Pending changes in PC | Still managed | Executes needed SQL in transaction; **not yet committed** | Sync before query/clear, detect constraints |
| `em.close()` | Closes application-managed EntityManager | Managed entities of that PC are no longer managed | Ends resource lifecycle; does not substitute for commit | Finish using EntityManager |
| `session.close()` | Closes Hibernate Session | Entities no longer managed by session | Releases resources per connection handling | Close a self-managed session |
| `em.remove(entity)` | Marks managed entity for deletion | Removed in PC | Schedules SQL DELETE on flush | Delete row per ORM lifecycle |
| `tx.rollback()` | Transaction | JVM state must be treated as unsynchronized | Undoes uncommitted SQL in database | Error handling, abort transaction |
| `tx.commit()` | Transaction | Whether still managed depends on PC lifecycle | Confirms flushed changes | Complete unit of work successfully |

Calling `close()` is not a safe substitute for `commit()` or `rollback()`. Even when closing a session frees resources, code must end the transaction intentionally and handle errors accordingly.

### Do Not Confuse First-Level Cache with Second-Level Cache

The persistence context is the session's **first-level cache/identity map**. `detach()` and `clear()` operate on it. Hibernate also has an optional **second-level cache** configured at the SessionFactory scope.

`em.clear()` is not a command to "wipe all Hibernate caches" across the whole application. If you need to evict second-level cache regions, Hibernate has separate cache APIs, such as `sessionFactory.getCache().evictEntityData(Book.class)` with compatible providers/configs. Do not evict caches globally just because one request wants fresh data; establish a clear invalidation/freshness strategy.

## 8. When detach or clear Can Lose Changes

This is the most critical correctness point.

When a managed entity is modified, Hibernate typically detects changes at flush time. If the entity is detached before its changes are flushed, the PC no longer tracks the object to generate the corresponding UPDATE.

**Dangerous** example:

```java
Book book = em.find(Book.class, 42L);
book.rename("Recently edited title");

em.detach(book); // Stops managing while change is still unflushed.

// Without an automatic flush or corresponding SQL:
// a subsequent commit will not pick up the change on book.
```

Similarly:

```java
Book book = em.find(Book.class, 42L);
book.rename("Recently edited title");

em.clear(); // Drops all managed entities and unflushed changes.
```

Do not "modify then clear" when changes need saving. When you want to push SQL down to the database before clearing:

```java
Book book = em.find(Book.class, 42L);
book.rename("Title to save");

em.flush(); // Synchronize SQL in current transaction.
em.clear(); // Then drop managed instances.

// End of transaction: successful commit confirms changes.
```

**Warning:** a JPQL query, native query, or commit can trigger automatic flush depending on flush mode and provider. Thus you should not declare "I haven't called flush, so certainly no SQL has run." The safe rule is: **if you want to keep changes, flush intentionally inside the transaction before detach/clear**, then commit to confirm. If you want to cancel the entire transaction, use rollback rather than using clear as an undo mechanism.

### 8.1. flush Followed by clear Is Not commit

```text
begin transaction
  │
  ├── book.rename("A")
  ├── em.flush()      → SQL UPDATE has executed in transaction
  ├── em.clear()      → Book is no longer managed
  │
  ├── business error
  └── rollback()      → UPDATE is still undone by database
```

`clear()` does not "undo" flushed SQL. Conversely, `flush()` does not make changes irreversible. Both APIs must sit inside a complete transaction strategy.

### 8.2. Pending Operations Beyond Scalar Fields

Besides modifying `title`, the PC tracks new entities, removed entities, and persistent collections. `clear()` can prevent unflushed changes in those categories from executing as the developer expected.

Example:

```java
Order order = em.find(Order.class, orderId);
order.addLine(new OrderLine("JAVA", 2)); // Pending association/persist

em.clear(); // No guarantee new changes will be written.
```

With the `IDENTITY` generator, Hibernate sometimes must INSERT early to obtain an ID; with cascades, flush modes, and SQL ordering, part of the work might have already reached the DB before clear. Do not assume "clear definitely erases all newly added rows" or "clear definitely produces zero SQL." The required guarantee boundary is **transaction commit/rollback**. To keep all changes: flush then commit. To discard: roll back.

## 9. detach Does Not Guarantee the Whole Object Graph Is Detached

An entity may have associations to other entities:

```java
@Entity
public class Publisher {
    @Id
    private Long id;

    private String name;

    protected Publisher() {}
}

@Entity
public class Book {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Publisher publisher;
}
```

Suppose both `Book` and `Publisher` have been loaded into the same PC. Calling:

```java
em.detach(book);
```

**does not imply** `publisher` is also detached. A related entity reference can remain managed if there is no matching cascade DETACH. Jakarta Persistence provides `CascadeType.DETACH` or `CascadeType.ALL` for associations configured to propagate detach.

Example:

```java
@OneToMany(mappedBy = "order",
           cascade = {CascadeType.PERSIST, CascadeType.DETACH})
private List<OrderLine> lines = new ArrayList<>();
```

When detaching `Order`, cascade DETACH can propagate to related `OrderLine` instances per mapping/provider. However, do not enable `CascadeType.ALL` solely to get detach behavior; ALL also includes `REMOVE`, which can be dangerous for shared entities or relationships without lifecycle ownership.

### 9.1. clear vs. Cascade Detach

`em.clear()` evicts the entire PC from management without walking association paths from a root entity. Therefore:

```java
Book book = em.find(Book.class, 42L);
Publisher publisher = em.find(Publisher.class, 9L);

em.detach(book);
// publisher may remain managed if not cascaded DETACH.

em.clear();
// Neither book nor publisher is managed in the PC anymore.
```

If you want to stop managing the entire set of held entities, `clear()` is clearer than manually traversing a graph calling detach on each object. If you want to keep other entities untouched, choose detach on the specific object.

### 9.2. Bidirectional Associations Still Need Consistency

Detach does not alter Java links between parent and child. If a detached parent still references a managed child, modifying the managed child inside the transaction can still emit SQL. Never use detaching a parent as a guarantee that **the entire graph** has become read-only.

If the domain requires an independent, immutable query result, the clearer option is creating a DTO/projection holding the required scalar values.

## 10. Lazy Loading After Detachment

Hibernate can defer loading associations using lazy proxies or persistent collections:

```java
@OneToMany(mappedBy = "book", fetch = FetchType.LAZY)
private List<Review> reviews = new ArrayList<>();
```

If `reviews` has not been initialized:

```java
Book book = em.find(Book.class, 42L);
em.detach(book);

int count = book.getReviews().size();
// Can throw LazyInitializationException if collection is unloaded
// and no suitable session remains to initialize it.
```

Hibernate requires a valid session to perform normal lazy loading. Once an entity is detached, it no longer has a managing persistence context to load more data via the normal path. That is why endpoints returning entities directly from services whose transactions have closed frequently hit `LazyInitializationException` at the serialization layer.

### 10.1. Data Already Initialized Before Detach

If code genuinely needs to read a collection after detachment, it can load it while the PC is still open:

```java
import org.hibernate.Hibernate;

Book book = em.find(Book.class, 42L);
Hibernate.initialize(book.getReviews());

em.detach(book);

// Collection was initialized earlier; already-loaded data can be read.
int count = book.getReviews().size();
```

This is not a default solution for very large collections. `Hibernate.initialize()` can load the entire association and pull unnecessary data. Furthermore, a graph that loaded one collection can still contain **uninitialized deeply nested associations**. Initializing one level does not mean the object graph is completely detached and ready to serialize.

### 10.2. DTO/Projection Avoids Depending on the Session

A small read model:

```java
package com.example.library.readmodel;

public record BookSummary(
        Long id, String title, String publisherName) {}
```

JPQL constructor projection:

```java
List<BookSummary> rows = em.createQuery(
        "select new com.example.library.readmodel.BookSummary(" +
        "  b.id, b.title, p.name" +
        ") " +
        "from Book b join b.publisher p " +
        "order by b.id",
        BookSummary.class)
        .setMaxResults(50)
        .getResultList();
```

The query assumes `Book.publisher` is mapped properly and `BookSummary` has a canonical constructor matching the expressions. The resulting record is neither a managed entity nor does it need detaching. It holds selected values and does not trigger lazy loading on `Book` when code calls `row.publisherName()`.

For read-only APIs, projecting exact columns is usually clearer and less risky than loading an entity graph and detaching it for the UI.

## 11. detach vs. Read-Only

Several APIs change how Hibernate tracks updates without being the same as detach:

| Mechanism | Is Object Still Managed? | Dirty-Checking Updates? | Normal Lazy Loading Still Usable? |
|---|---|---|---|
| `em.detach(entity)` | No | Not via old PC | Unloaded associations can fail |
| `em.clear()` | No, for all previously managed entities | Not via old PC | Unloaded associations can fail |
| `session.setReadOnly(entity, true)` | Yes | Reduces/skips tracking scalar state updates per Hibernate semantics | Yes, if session remains open |
| `@Immutable` entity | Yes | Hibernate skips entity state updates per mapping | Yes, if session remains open |
| Spring `@Transactional(readOnly=true)` | Can still have managed entities | Mostly a flush/transaction hint/setting depending on integration | Depends on persistence context remaining open |
| DTO/record projection | Not a managed entity | No | No lazy entity proxies if DTO holds only scalar values |

If your goal is "read within a transaction and do not update this entity," marking read-only or querying a DTO can be better than detach. If your goal is "evict managed entities from the PC to reduce state tracking while iterating a large batch," detach/clear is more appropriate.

`@Immutable` is defined on the mapping and has a different scope from `setReadOnly()` on a specific session. `@Transactional(readOnly=true)` in Spring should not be relied upon to guarantee the database rejects every SQL UPDATE; DB permissions and transaction policies are needed to enforce read-only strictly.

## 12. merge(): Bringing Data from a Detached Object into a Managed Entity

After detachment, if code continues modifying an object and wants to save that state, there are two options:

1. **Load the managed entity and apply permitted changes.** This is transparent, especially for HTTP requests/DTOs.
2. **Use `merge(detached)`.** Hibernate copies the detached object's state into a managed instance; it may load an existing instance and perform cascade MERGE per mapping.

Example:

```java
Book detached = em.find(Book.class, 42L);
em.detach(detached);

detached.rename("Client-entered title");

Book managed = em.merge(detached);

System.out.println(em.contains(detached)); // false
System.out.println(em.contains(managed));  // true

// detached and managed may be two distinct objects.
// Only managed is dirty-checked in the current PC.
```

Key behaviors of `merge()`:

- Does not make the detached object managed at its existing reference.
- Returns a managed object (which may be an existing object in the PC).
- May need a SELECT to load state/canonical managed instance before copying data.
- Can cascade to associations having `CascadeType.MERGE` or ALL.
- Uses version/ID/mapping to determine state; not an unconditional "upsert" command.
- If detached data is stale relative to the DB, it can raise an optimistic lock exception or conflict at flush/commit.

### 12.1. Error When Ignoring the Return Value of merge

Bad pattern:

```java
em.merge(detached);
detached.rename("Name edited further after merge");
// Subsequent changes on detached are not automatically tracked.
```

Better pattern when merge is required:

```java
Book managed = em.merge(detached);
managed.rename("Name after merge");
```

Do not confuse `merge()` with `persist()`. `persist()` is suited for new entities; attempting `persist()` on a detached entity that already has an identifier can trigger lifecycle/duplicate-row errors depending on mapping/generator and provider.

### 12.2. Detached Data Is Not a Safe Patch

Suppose a client sends JSON:

```json
{
  "id": 42,
  "title": "New title"
}
```

If mapped directly into a detached `Book` with all other fields defaulting to `null` and then passed to `merge()`, the application can accidentally copy **omitted** or **unauthorized** fields onto the managed entity. This creates data loss or overposting risks.

Clearer approach:

```java
public record RenameBookCommand(Long bookId, String newTitle) {}
```

```java
@Transactional
public void renameBook(RenameBookCommand command) {
    Book managed = em.find(Book.class, command.bookId());
    if (managed == null) {
        throw new IllegalArgumentException("Book not found");
    }

    // Check authorization/version and business invariants.
    managed.rename(command.newTitle());
    // Hibernate writes UPDATE on flush inside the transaction.
}
```

For targeted updates, using commands/DTOs identifies the exact fields being changed and handles authorization. Detached entities fit certain controlled workflows, yet `merge()` should not become the universal entry point for every API payload.

## 13. Detached Entities, Optimistic Locking, and Stale Data

A detached object typically holds old values:

```text
T0: Session A loads Book #42, version=3
T1: Session A closes / detaches → Book A detached, version=3
T2: Session B edits Book #42, commits → version=4
T3: Client edits Book A in Java, still version=3
T4: Session C tries to merge Book A
            ↓
        Risk of optimistic locking conflict
```

With `@Version`, Hibernate can detect state updates based on an outdated version and throw an error at merge/flush/commit. Exact timing depends on Hibernate version, mapping, and database state.

Example:

```java
@Version
private Long version;
```

The ORM-generated SQL update typically includes a version predicate:

```sql
UPDATE books
SET title = :new_title,
    version = :new_version
WHERE id = :book_id
  AND version = :old_version;
```

If no matching row exists, Hibernate reports an optimistic locking conflict. Entity ID identifies the row; version expresses the expectation of the read version. `detach()` by itself does not create a safe snapshot against changes from other transactions.

### 13.1. Do Not Automatically Ignore Conflicts

Do not handle an optimistic lock exception by silently loading the latest entity and overwriting every field from the detached object; that creates **last writer wins** behavior that can lose someone else's updates. Depending on the domain, resolve conflicts by returning a conflict response for the client to reload, performing rule-based field merging, or re-running the command if the operation is idempotent.

If carrying version in a DTO, the client can send `expectedVersion` for the service to compare. Still, a pure Java check needs DB synchronization mechanisms (optimistic update, locks, or conditional SQL) to avoid a race between the check and commit.

## 14. detach and clear in Batch Processing

An application reading or writing hundreds of thousands of entities in a single session can let the persistence context grow huge:

```text
Session starts
   ↓
Read/write 1,000 entities → PC holds ~1,000 managed instances
   ↓
Read/write 10,000 entities → PC holds ~10,000 managed instances
   ↓
Read/write 100,000 entities → memory/dirty checking/GC climbs
```

With batches, `flush()` and `clear()` after each chunk help cap the number of managed entities in the PC:

```java
import org.hibernate.Session;
import org.hibernate.Transaction;

public void importBooks(SessionFactory factory, List<BookDraft> drafts) {
    final int batchSize = 50;

    try (Session session = factory.openSession()) {
        Transaction tx = session.beginTransaction();
        try {
            for (int i = 0; i < drafts.size(); i++) {
                BookDraft draft = drafts.get(i);
                Book book = new Book(draft.isbn(), draft.title());
                session.persist(book);

                if ((i + 1) % batchSize == 0) {
                    session.flush();
                    session.clear();
                }
            }

            session.flush(); // Remaining elements in the final chunk.
            session.clear();
            tx.commit();
        } catch (RuntimeException | Error error) {
            if (tx.isActive()) {
                try {
                    tx.rollback();
                } catch (RuntimeException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
            }
            throw error;
        }
    }
}

public record BookDraft(String isbn, String title) {}
```

In the snippet above, `SessionFactory`, `List`, and Hibernate/Jakarta imports are required in the project, and `BookDraft` is placed in its own Java file if public. With `GenerationType.IDENTITY`, Hibernate may INSERT early to obtain IDs and restrict JDBC insert batching; an appropriate sequence/generator strategy can improve throughput. `flush/clear` caps PC size, **not guaranteeing** database batching in exact batches of 50 statements.

### 14.1. One Big Transaction Is Still One Big Transaction

The `importBooks()` example commits **once at the end**, even after multiple flush/clear cycles. Therefore:

- All SQL before commit can still be rolled back.
- The database may have to hold locks, undo/redo logs, and transaction resources for a long time.
- Clear reduces state in Hibernate, yet does not release database transaction overhead.
- If independent chunk retries are needed, split into **multiple transactions** with explicit checkpoints/idempotency.

If the import tolerates partial success, one transaction per chunk is often feasible. If all items must be atomic together, evaluate batch size limits or design appropriate staging/import transactions.

### 14.2. Detaching Individual Entities in a Read Loop

When reading entities one by one to export data without tracking:

```java
for (Long id : ids) {
    Book book = session.get(Book.class, id);
    if (book != null) {
        writeSummary(book.getId(), book.getTitle());
        session.evict(book);
    }
}
```

This bounds the number of retained managed instances, yet still runs **N queries** if looping by ID, and keeping a huge `ids` list in memory also has cost. For exporting many rows, prefer paginated projections or streaming/scrolling with proper cursor/resource closing and clear transaction boundaries.

If you only need scalar values such as `id` and `title`, constructor projections usually avoid creating managed entities in the first place, eliminating the need to `detach()` every row.

### 14.3. clear Does Not Necessarily Shrink Heap Immediately

`em.clear()` makes Hibernate drop references/tracking inside the PC, but if code retains `List<Book> allBooks`, every `Book` still has a reference from the list. The garbage collector cannot reclaim them just because the PC was cleared. To control memory, avoid holding the entire batch in another structure, process chunk by chunk, and release references when no longer needed.

## 15. Relationship Between clear, First-Level Cache, and Query SQL

Suppose:

```java
Book b1 = em.find(Book.class, 42L);
Book b2 = em.find(Book.class, 42L);
// Within the same PC, b1 == b2.

em.clear();

Book b3 = em.find(Book.class, 42L);
// Old identity map entry is gone, so b3 is a new instance.
```

Calling `clear()` forces the PC to drop old identity entries, yet **does not guarantee** every subsequent `find()` goes over the network to the database: Hibernate still has a second-level cache if enabled with valid entries. Thus, do not treat `em.clear()` as a promise of "guaranteed direct read of the latest DB value".

### 15.1. How to See Fresh Data?

If an entity is managed and needs state updated from the database, Jakarta Persistence provides `em.refresh(entity)`. It requires the entity to be appropriately managed and is subject to transaction/isolation/locking. When an entity is detached, you must load a managed instance again or merge per corresponding semantics; do not assume calling `refresh(detached)` is valid.

```java
Book managed = em.find(Book.class, 42L);
em.refresh(managed); // Reload per provider/transaction context.
```

In transactions with snapshot isolation or repeatable-read, whether refresh sees commits from other transactions depends on the isolation mechanism. Do not use clear/refresh to bypass database consistency rules.

### 15.2. Clear After Native SQL or Bulk DML

JPQL bulk updates, bulk deletes, or native SQL can alter the database without synchronizing already-loaded entities in the PC:

```java
Book old = em.find(Book.class, 42L);

em.createQuery(
        "update Book b set b.title = :title where b.id = :id")
        .setParameter("title", "Bulk updated")
        .setParameter("id", 42L)
        .executeUpdate();

// old may still hold the old title in memory.
em.clear();

Book current = em.find(Book.class, 42L);
```

After bulk DML, clear then reload is one way to synchronize the PC when needed. However, before `clear()`, ensure **other valid managed changes have already been flushed**, or isolate bulk DML into a separate transaction/session to avoid losing unsaved work.

Bulk DML has additional implications: it does not invoke entity lifecycle callbacks/per-entity dirty checking as the normal path does, and `@Version` may not update as expected unless the query handles it appropriately. The boundary of `clear()` only addresses state inside the PC; it does not automatically solve second-level cache, version, and concurrency issues.

## 16. Is Transaction Rollback the Same as clear?

No. A transaction can roll back after changes have already been flushed:

```text
BEGIN
  ├── managed Book changes title from A to B
  ├── flush → DB row in transaction temporarily holds title B
  ├── ROLLBACK → DB reverts to A
  └── Java Book object may still retain title B in memory
```

`clear()` only stops tracking; it does not undo a database transaction. `rollback()` undoes uncommitted SQL; it does not automatically reset every Java field back to its pre-edit value. After an error in a Hibernate transaction, roll back, close/discard the failed session per lifecycle, and use a new session to load clean state.

A common pattern with native Hibernate:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        Book book = session.get(Book.class, bookId);
        if (book == null) {
            throw new IllegalArgumentException("Book not found");
        }

        book.rename("New name");
        tx.commit();
    } catch (RuntimeException | Error failure) {
        if (tx.isActive()) {
            try {
                tx.rollback();
            } catch (RuntimeException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
        }
        throw failure;
    }
}
```

Do not put `session.clear()` inside `catch` expecting it to replace rollback. With Spring/JTA, rollback and session closing are normally handled by the transaction manager/framework; business code should throw appropriate exceptions for the framework to handle.

## 17. close(): Ending Management by Ending the Session Lifecycle

`detach()` drops one entity; `clear()` drops all entities from the PC; `close()` ends the usability of the session/entity manager per its lifecycle.

Java SE example managing a Hibernate Session manually:

```java
Book detached;

try (Session session = sessionFactory.openSession()) {
    detached = session.get(Book.class, 42L);
    // Basic data has been loaded.
}

// Session closed. detached is no longer managed by the old Session.
String title = detached.getTitle();
```

Only fields initialized independently can be read. If code accesses an unloaded lazy association after the session closes, `LazyInitializationException` can occur.

### 17.1. Self-Created EntityManager

```java
EntityManager em = entityManagerFactory.createEntityManager();
try {
    // Operations within an appropriately managed transaction.
} finally {
    em.close();
}
```

An application that creates an `EntityManager` is usually responsible for closing it. If the application creates `EntityManagerFactory` itself, the factory has a longer lifecycle and needs to be closed separately at shutdown. Closing one `EntityManager` does not close the factory or pool.

### 17.2. Container- or Spring-Managed EntityManager

With:

```java
@PersistenceContext
private EntityManager em;
```

in a Spring service, the reference is usually a proxy to a framework-managed EntityManager. **Do not call `em.close()` inside a business method** to "detach" or "save resources". Doing so violates framework ownership/lifecycle and can break the running transaction.

If you only need an independent read model, query a DTO. If you need to free the persistence context during special batch processing, `clear()` still impacts the entire PC participating in the transaction, so perform it only at controlled boundaries, never inside a generic helper that could wipe state belonging to other components.

## 18. Why detach Is Not a Default API Response Design

An error-prone approach:

```java
@Transactional(readOnly = true)
public Book getBook(Long id) {
    Book book = em.find(Book.class, id);
    em.detach(book);
    return book;
}
```

After returning `Book`, the JSON serializer layer may access `book.getPublisher().getName()` or `book.getReviews()`. If lazy associations are unloaded, there is no longer a session to access them. Furthermore, returning entities directly can expose sensitive fields or couple the API to the ORM schema.

Replace with a read model:

```java
public record BookDetailsResponse(
        Long id, String title, String isbn) {}
```

```java
@Transactional(readOnly = true)
public BookDetailsResponse getBookDetails(Long id) {
    return em.createQuery(
            "select new com.example.api.BookDetailsResponse(" +
            "  b.id, b.title, b.isbn" +
            ") from Book b where b.id = :id",
            BookDetailsResponse.class)
            .setParameter("id", id)
            .getResultStream()
            .findFirst()
            .orElseThrow(() ->
                    new IllegalArgumentException("Book not found"));
}
```

Assumes `BookDetailsResponse` resides in package `com.example.api`; with `select new ...`, package and constructor must match. The projection contains scalar values rather than a managed entity; there is no need to call `detach()`. The API no longer depends on when the session closes or on uninitialized entity proxies.

## 19. When Should You Specifically Use detach?

`detach()` is useful when:

- The application wants to stop dirty checking **one specific entity** while keeping other managed entities in the same session.
- A specialized workflow reads and converts an initialized object into a snapshot that no longer needs management.
- Batch processing needs to gradually reduce managed instances while keeping the current PC for other entities.
- Code holds a Hibernate Session/EntityManager longer than a single unit of work (consider revisiting the design) and wants to proactively evict certain entities from the identity map.

However, if you only need to query read data for a screen or report, projections are usually better. If you want to prevent entity updates while keeping lazy loading inside the session, read-only hints may fit better. If you need to drop **all** state tracking between chunks, `clear()` is clearer and takes less code than detaching entities one by one.

## 20. When Should You Specifically Use clear?

`clear()` is commonly used when:

- A large batch import/update has called `flush()` on a chunk's changes and needs to bound PC size.
- After bulk DML/native SQL, the PC holds stale state and the application deliberately wants to drop all managed objects before querying again.
- You want to discard a large unit of read data to avoid keeping unnecessary snapshots/tracking while keeping the session open.
- A special processing boundary needs to ensure the next `find()` does not reuse an old managed instance from the PC.

Do not call `clear()` casually inside a small repository method used inside another service's transaction. For example:

```java
@Transactional
public void updateOrderAndBook() {
    Order order = em.find(Order.class, orderId);
    order.changeStatus("PAID"); // pending

    bookRepository.someUtilityCallingClear();

    // order is no longer managed: status change may not have been flushed yet.
}
```

That helper can accidentally terminate management for **all entities** the caller is working with. The decision to clear must belong to the layer owning the full transaction/persistence context boundary, not hidden as an implementation detail inside a utility function.

## 21. Common Errors and Resolutions

| Symptom | Common Cause | Resolution Approach |
|---|---|---|
| Changing title after detach does not update DB | Detached entity no longer has dirty checking | Load managed entity then edit, or merge properly |
| Modified then called clear and lost update | Unflushed changes dropped from PC | Flush before clear if keeping changes, then commit |
| Calling clear to cancel transaction | Clear does not roll back flushed SQL | Use transaction rollback |
| After detach, publisher still gets updated | Publisher may still be managed; no cascade detach | Understand scope and `CascadeType.DETACH` |
| `LazyInitializationException` after detach | Uninitialized proxy/collection | Query needed data before leaving PC; prefer DTOs |
| Used merge yet kept modifying old object | `merge()` returns a different managed instance | Continue using the returned object |
| Merge request with only title nulls out other fields | Detached graph misses fields while merge copies state | Use command DTO and update managed entity |
| `em.contains(entity)` is false despite valid ID | ID does not dictate PC membership | Understand detached vs. managed; reload in PC |
| Query after clear still returns cached data | Clear does not evict second-level cache | Cache policy/refresh/transaction isolation |
| Memory does not drop after clear | Application still holds large reference lists | Process by chunk, drop references elsewhere |
| Calling clear in helper loses caller's changes | Clears whole PC, not just one entity | Control boundaries in application service |
| Calling `em.remove(detached)` fails | Remove requires an appropriate managed entity | Load managed instance then remove |
| `persist(detached)` causes duplicate error | Persist is for new entities | Separate create vs. update logic, use managed entity |
| Lost update from stale data across requests | Stale detached state, no version check | `@Version`, `expectedVersion`, and conflict handling |
| SQL ran before clear even without commit | Hibernate flushed early when query/generator required | Distinguish flush from commit |
| Closing EntityManager in Spring service | Framework owns the resource | Let transaction manager/context close it |
| Clear in batch yet DB holds locks long | Still a single big transaction | Split chunks into multiple transactions if semantics allow |

## 22. Complete Example Flow: Read, Detach, Modify, and Update Again

Suppose a workflow spans two user interactions. First, read the book for display:

```java
public record BookEditView(
        Long id, String title, Long version) {}
```

```java
@Transactional(readOnly = true)
public BookEditView loadBookForEditing(Long id) {
    Book book = em.find(Book.class, id);
    if (book == null) {
        throw new IllegalArgumentException("Book not found");
    }
    return new BookEditView(
            book.getId(), book.getTitle(), book.getVersion());
}
```

The API returns a DTO already separated from the PC; there is no need to hold detached entities on the server between requests.

When the user submits a rename command:

```java
public record UpdateBookTitle(
        Long id, String title, Long expectedVersion) {}
```

```java
@Transactional
public void updateBookTitle(UpdateBookTitle command) {
    Book managed = em.find(Book.class, command.id());
    if (managed == null) {
        throw new IllegalArgumentException("Book not found");
    }

    if (!Objects.equals(
            managed.getVersion(), command.expectedVersion())) {
        throw new IllegalStateException(
                "Book was updated; please reload");
    }

    // Check update permissions and business invariants.
    managed.rename(command.title());
    // Hibernate flush/commit and @Version further protect
    // against conflicts arising after reading the version.
}
```

This snippet assumes `java.util.Objects` and Spring `@Transactional` imports. Checking `expectedVersion` in Java gives early feedback when a client is stale, while ORM/database optimistic locking guards against races between the check and commit. This is a cleaner way to handle cross-request updates than holding a long-lived detached entity and merging its entire state.

If the system genuinely must process a detached entity serialized across two transactions, validate data integrity, authorization, ID, version, and modifiable fields before merging. Merely having an ID and `@Entity` does not make client-supplied data trustworthy.

## 23. Safe Batch Pattern with Separate Transactions

Another way to bound both the PC and transactions is processing each chunk in its own session. This suits cases where business logic **accepts partial success** and has a retry mechanism.

```java
public void importInChunks(
        SessionFactory factory,
        List<BookDraft> drafts,
        int chunkSize) {
    if (chunkSize <= 0) {
        throw new IllegalArgumentException("chunkSize must be positive");
    }

    for (int from = 0; from < drafts.size(); from += chunkSize) {
        int to = Math.min(drafts.size(), from + chunkSize);

        try (Session session = factory.openSession()) {
            Transaction tx = session.beginTransaction();
            try {
                for (int i = from; i < to; i++) {
                    BookDraft draft = drafts.get(i);
                    session.persist(
                            new Book(draft.isbn(), draft.title()));
                }
                tx.commit();
            } catch (RuntimeException | Error ex) {
                if (tx.isActive()) {
                    try {
                        tx.rollback();
                    } catch (RuntimeException rollbackEx) {
                        ex.addSuppressed(rollbackEx);
                    }
                }
                throw ex;
            }
        }
    }
}
```

Each chunk gets its own PC and transaction; closing the Session ends the lifecycle of that chunk's managed objects without needing manual `clear()`. On the other hand, if chunk 10 fails, the first nine chunks have already committed. You must keep checkpoints, deduplication keys, auditing, and a retry plan. Choose between one large transaction using flush/clear and multiple small transactions based on the atomicity required by the domain, not speed alone.

## 24. Self-Check Questions When Using detach/clear

**Question 1:** Loaded `Book`, called `em.detach(book)`, then modified `book.title` in the same transaction. Will Hibernate auto-update it?

**Answer:** Not through dirty checking of the old PC; `Book` is detached. To save changes, you need a managed entity and an appropriate operation. Distinguish this from SQL already executed **prior to the detach point**.

**Question 2:** Called `em.clear()` while `Order`, `Book`, and `Publisher` are all managed. Which entities remain managed?

**Answer:** None of them remain managed in the cleared PC. Java references may still exist, yet all old objects have left the PC.

**Question 3:** Called `em.flush(); em.clear(); tx.rollback();`. Are the flushed SQL UPDATEs committed?

**Answer:** No. Flush executes SQL inside the transaction; rollback undoes them. Clear determines neither commit nor rollback.

**Question 4:** Does detaching an `Order` simultaneously detach every `OrderLine`?

**Answer:** Not necessarily. You must check cascade DETACH and the management state of target entities. With `clear()`, all managed entities in the PC leave management.

**Question 5:** After `em.clear()`, is the next `em.find(Book.class, id)` guaranteed to query the database?

**Answer:** Not guaranteed. The PC no longer holds the old entry, but Hibernate can use the second-level cache if enabled; database transaction isolation also governs data freshness.

**Question 6:** For an API needing only `id` and `title`, should you load `Book` then detach it, or use a DTO?

**Answer:** Usually use a DTO/constructor projection. There is no need to create a managed entity just to immediately evict it from the PC, and it avoids lazy association risks.

**Question 7:** After `Book managed = em.merge(detached)`, will further edits on `detached` be flushed?

**Answer:** No. The original detached object stays detached; edits must be made on the managed instance or within an explicitly designed transaction.

## 25. Concise Decision Diagram

```text
                 Working with an entity/collection in Hibernate
                                    │
                   Do we need to keep tracking changes?
                           ┌────────┴────────┐
                          YES               NO
                           │                 │
                           ▼                 ▼
                   Keep entity managed   Want to unmanage
                   in the PC             just one entity?
                                             │
                                     ┌───────┴───────┐
                                    YES             NO
                                     │               │
                                     ▼               ▼
                            detach()/evict()     Want to drop whole PC?
                                                     │
                                             ┌───────┴───────┐
                                            YES             NO
                                             │               │
                                             ▼               ▼
                                           clear()       DTO/read-only
                                             │           or keep PC
                                             ▼
                       Are there unflushed changes to save?
                                │
                            YES │
                                ▼
                     Flush before clear/detach
                     then commit per transaction

After detached:
  ├── need loaded fields → read Java object as snapshot
  ├── need unloaded lazy fields → query/fetch data while PC is open
  ├── need command-driven writes → load managed entity and apply changes
  └── need to merge detached state → merge(), use returned instance
```

**Conclusion:** `detach()` ends management for a single entity, `clear()` ends management for all entities in the persistence context, and `close()` ends the lifecycle of an application-owned Session/EntityManager. Those operations are not equivalent to `flush()`, `commit()`, `rollback()`, or `remove()`. By clearly understanding the boundary between **a Java object still existing** and **Hibernate still tracking the object**, you will avoid losing unflushed changes, properly handle detached graphs/lazy loading, control conflicts with `@Version`, and cap memory when processing large datasets.
