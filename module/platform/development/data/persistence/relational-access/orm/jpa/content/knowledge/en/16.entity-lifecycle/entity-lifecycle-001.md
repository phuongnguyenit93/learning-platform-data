# Distinguishing New, Managed, Detached, and Removed Entities

In Java, an object created with `new` is always a Java object. However, in JPA/Jakarta Persistence, knowing that an object exists in memory is not enough to predict whether it will be written to the database. JPA also manages the **entity lifecycle** through a **persistence context**—the context that tracks the identity and state of persistent objects.

An instance of the same `Book` class can be in four key states:

1. **New** (*new/transient*): just created, not yet managed by a persistence context.
2. **Managed** (*managed/persistent*): has an entity identity and is being tracked by a persistence context.
3. **Detached**: represents an entity that was already persistent but is no longer managed by the current context.
4. **Removed**: an entity marked for deletion in the context; the delete change will be synchronized to the database according to transaction rules.

The most common point of confusion: **an entity's state in memory does not directly equate to a SQL statement having run or a transaction having committed**. For example, calling `persist()` transitions a new entity to managed, but the `INSERT` statement may wait until `flush()`; calling `remove()` marks the entity for deletion, but the database row may still be present until the `DELETE` statement is executed and the transaction is committed.

This lesson explains each state, the `EntityManager` methods that trigger state transitions, scenarios involving `merge()`, `detach()`, `clear()`, cascade, transactions, and common mistakes. This is the foundation of the **Entity Lifecycle** chapter in the **Data Persistence Relational Access ORM JPA** topic.

## 1. Two Conceptual Layers: Java Object and Persistence State

Suppose we have a relational table:

```sql
CREATE TABLE books (
    id BIGINT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    version BIGINT NOT NULL
);
```

A Java entity:

```java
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

    protected Book() {}

    public Book(String title) {
        rename(title);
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

    public void rename(String newTitle) {
        if (newTitle == null || newTitle.isBlank()) {
            throw new IllegalArgumentException("title");
        }
        this.title = newTitle.trim();
    }
}
```

Here:

- `@Entity` marks the class as mapped.
- `@Id` identifies the primary key, helping the provider recognize persistent identity.
- `@GeneratedValue` lets the database/provider generate the ID according to the chosen strategy.
- `@Version` supports optimistic locking; it is not mandatory to understand the lifecycle, but useful when considering concurrent updates.
- `@Column` describes the mapping for the `title` attribute.
- The `protected` no-argument constructor supports JPA's entity instantiation capability.
- The `rename()` method demonstrates how to change the business state of the object.

The same `Book` class can produce two very different outcomes:

```java
Book a = new Book("JPA Basics");   // new/transient
Book b = em.find(Book.class, 42L); // managed if found
```

Both are objects of type `Book`. However, JPA only automatically tracks persistent changes on `b` if `b` is managed within an appropriate persistence context.

## 2. Comparison Table of the Four States

| State | Concept | Associated with a persistence context? | Automatically synchronizes attribute changes? | Is the DB row guaranteed to exist? |
| --- | --- | --- | --- | --- |
| **New / transient** | New object, not yet brought under JPA management | No | No | Cannot be inferred from the object; normally no corresponding row exists yet |
| **Managed / persistent** | Instance managed by a context by entity identity | Yes | Yes, with an appropriate transaction/flush | Possibly not yet: a newly `persist()`ed entity may be waiting for `INSERT` |
| **Detached** | Instance that was previously persistent but is no longer managed | No | No | Uncertain: the row may have been deleted or modified elsewhere |
| **Removed** | Entity marked for deletion according to JPA semantics | Tracked by the context to process deletion, but no longer in normal managed state | Should not continue to be modified like a normal managed entity | The row may still exist before SQL `DELETE`/commit |

Do not use the `id` value alone or the result of a single database query to classify these four states. A new object with a manually assigned ID can still be new. A detached object with an ID is still not tracked. A removed object can still exist in the JVM even when the database row has been deleted.

### Common State Names in Documentation

| Common Term | Equivalent Name | What to Understand |
| --- | --- | --- |
| New | Transient | Not attached to a persistence context |
| Managed | Persistent | Currently managed by a persistence context |
| Detached | Disconnected | Has persistent identity but is no longer managed by the context |
| Removed | Scheduled for deletion | Marked for deletion according to the lifecycle; does not mean the Java object disappears |

In this lesson, the English names are used alongside standard explanations for easy cross-referencing with JavaDoc and ORM provider errors.

## 3. Overview State Transition Diagram

```text
                   new Book(...)
                         │
                         ▼
                    [ NEW ]
                         │
                    persist()
                         │
                         ▼
                   [ MANAGED ] ◄──────────── find() / query / getReference()
                    │    │  ▲                         (when loading an entity)
                    │    │  │
        detach()    │    │  │ merge() returns
        clear()     │    │  │ managed instance
        close()     │    │  │
                    ▼    │  │
                [ DETACHED ]
                         ▲
                         │
              context ends,
              entity is no longer managed

          [ MANAGED ] ─── remove() ───► [ REMOVED ]
                                           │
                                    flush / commit
                                           │
                                  SQL DELETE processed
                                           │
                                 row deleted on commit
```

This is a **conceptual** diagram, not a complete state machine for every JPA scenario. There are special branches:

- `persist()` on a **removed** entity in the same context can bring it back to managed according to JPA rules.
- `remove()` on a **new** entity does not necessarily issue a `DELETE`; the remove operation on a new entity is ignored for that entity itself (though related cascades still need to be considered).
- `merge()` on a **removed** entity is an invalid operation.
- `merge()` on a **new** entity creates or finds an appropriate managed copy; the source object does not itself become managed.
- `rollback()` changes the transaction outcome and has its own consequences for in-memory state; it should not be drawn as a simple arrow that always returns every entity to the new state.
- A persistence context can have a transaction-scoped or extended lifecycle, so **commit does not mean immediate detachment in all cases**.

To analyze accurately, always check the **API call**, **prior state**, **persistence context**, **transaction**, and **cascade mapping**.

## 4. The New State — New / transient

When calling the constructor:

```java
Book book = new Book("JPA in Action");
```

the `book` object exists in the JVM, but JPA does not yet know it needs to manage or store it.

Typical signs:

- No context manages the instance yet.
- Changing `book.title` does not update the database.
- If the primary key is database-generated, `book.getId()` usually has no value before persist.
- The object can be placed into a plain Java collection without ever becoming persistent.

Example:

```java
Book book = new Book("Old Title");
book.rename("New Title");

// Memory-only operation. No SQL UPDATE,
// because book has never been persisted.
```

### New Does Not Mean ID Must Be Null

For an entity using an application-assigned ID:

```java
@Entity
public class CatalogItem {
    @Id
    private String code;

    protected CatalogItem() {}

    public CatalogItem(String code) {
        this.code = code;
    }
}
```

```java
CatalogItem item = new CatalogItem("SKU-101");
```

`item` is still **new/transient** even though `code` is non-null, because the object is not yet managed by JPA. Therefore, the check:

```java
if (entity.getId() == null) {
    // new?
}
```

is not a general-purpose JPA lifecycle classifier. Conversely, a detached entity with an ID might point to a row that has been deleted from the DB; an ID is not proof that a row always exists.

### A New Object Can Have Matching Data with an Existing Row

```java
Book newBook = new Book("JPA in Action");
```

Even if the `books` table already has a row with that title, `newBook` does not automatically become a managed entity for the old row. JPA identity is based on the `@Id` mapping, not matching names or display attributes.

If a book title must be unique by business rule, that is a separate constraint that needs to be checked and protected by an appropriate database constraint.

## 5. From New to Managed with `persist()`

`EntityManager.persist(entity)` is used to bring a new entity into the persistent/managed state according to JPA rules.

Example:

```java
EntityManager em = emf.createEntityManager();

try {
    em.getTransaction().begin();

    Book book = new Book("JPA Basics");

    em.persist(book); // New -> Managed.
    System.out.println(em.contains(book)); // true.

    em.getTransaction().commit();
} catch (RuntimeException e) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw e;
} finally {
    em.close();
}
```

After `persist(book)`, the `book` object is managed by the context. The provider knows it needs to synchronize a corresponding row, depending on the transaction and key generation strategy.

### `persist()` Does Not Necessarily Issue an `INSERT` Immediately

One way to visualize it:

```text
new Book("JPA Basics")
          │
          ▼
em.persist(book)
          │
          ▼
Book becomes managed
          │
          ▼
provider schedules INSERT
          │
          ▼
em.flush() or commit
          │
          ▼
SQL sent according to provider strategy
          │
          ▼
commit succeeds → data is confirmed
```

With `GenerationType.IDENTITY`, the provider may need to execute `INSERT` early to obtain the primary key. With `SEQUENCE` or other strategies, the ID may be allocated before the actual row is inserted. Therefore:

**Do not treat "already has an ID", "already called persist", and "INSERT committed" as three identical concepts.**

### What If the Transaction Rolls Back?

If `persist()` is called and then the transaction rolls back, the database does not retain the new row as a successfully committed transaction. However, the Java object still exists; it may retain an ID value allocated before rollback or retain modified fields.

You should not assume that a rolled-back object returns to a pristine `new Book(...)` state. The safe approach after an error is to close/discard the context appropriately, re-establish the state, and perform a new business operation in a controlled manner.

### Persist Must Happen Within an Appropriate Transaction

The resource-local example above uses `getTransaction()`. In Spring or Jakarta EE, transactions may be managed by the framework/container, and business methods typically have the corresponding transaction annotation instead of manually calling `getTransaction()`.

Operational details differ, but **you should not rely on persist side effects outside a transaction** when expecting data to be reliably written. Clear transaction boundaries are required.

## 6. The Managed State

An entity is **managed** when a persistence context is currently managing that instance by entity identity. There are several ways to obtain a managed entity:

- Calling `persist()` on a new entity.
- Calling `find()` or a query that returns an existing entity.
- Calling `getReference()` to obtain a managed reference by identity.
- Receiving an entity via an association loaded in the context.
- Receiving the **return value** from `merge()` when the operation is valid.

Example of finding an entity:

```java
Book book = em.find(Book.class, 42L);

if (book != null) {
    System.out.println(em.contains(book)); // true
}
```

`find()` usually returns null if the entity is not found, whereas `getReference()` may return a reference and discover that the ID does not exist at a later point. Both relate to the persistence context, though they do not mean the SQL count is always the same.

### Identity Map: One Managed Instance per Identity

Suppose:

```java
Book a = em.find(Book.class, 42L);
Book b = em.find(Book.class, 42L);

if (a != null) {
    System.out.println(a == b); // true
}
```

Within the same persistence context, JPA maintains one managed instance corresponding to one persistent entity identity. That is why calling `find()` repeatedly for the same identity does not necessarily load a new object.

The value `42` in class `Book` does not share identity with `42` in class `Author`. Entity identity must be tied to the mapped entity type, not just a number.

### Managed Does Not Mean Data Is Always the Latest

If a context has already loaded `Book #42` and another transaction updates the title in the database, calling `find()` again in the old context may return the same existing managed instance with the old state.

When you need to reload state from the database, consider `refresh()`, a new transaction/context, cache policies, or appropriate locking. The identity map guarantees object identity **within the context**, not automatic observation of all external changes.

## 7. Dirty Checking: Modifying a Managed Entity Without Calling `update()`

JPA does not have a standard `EntityManager.update()` method in the way many people imagine. For a managed entity, the provider tracks persistent state to synchronize changes upon flush.

Example:

```java
em.getTransaction().begin();

Book book = em.find(Book.class, 42L);

if (book == null) {
    throw new IllegalArgumentException("Book not found");
}

book.rename("Advanced JPA");

// No need to call em.persist(book) again.
em.getTransaction().commit();
```

When the transaction completes successfully, the provider may emit SQL equivalent to:

```sql
UPDATE books
SET title = ?, version = ?
WHERE id = ? AND version = ?;
```

This is illustrative SQL; the actual statement depends on the provider, dialect, mapping, and optimistic locking.

**Key point:** `book` is managed. If the object were detached, merely calling `rename()` would not automatically be synchronized by the persistence context.

### Do Not Use `persist(managed)` as a "Re-save" Operation

With a managed entity, calling `persist()` is unnecessary to save state changes. JPA already manages the object. If an application calls persist on an already-managed instance, it is not a command to create another new record. Best practice is to use domain methods and let dirty checking/flush handle updates.

### Modifying a Collection Is Also a Persistent State Change

If an entity has an association such as:

```java
@OneToMany(mappedBy = "book", cascade = CascadeType.PERSIST)
private List<Review> reviews = new ArrayList<>();
```

operations on the managed association can affect data that needs to be synchronized. However, in a bidirectional relationship, the **owning side** still determines foreign key updates; modifying only the inverse collection is not the standard way to change the FK.

Entity lifecycle rules and association owning-side rules must be understood together.

## 8. How Do `flush()` and `commit()` Differ?

`flush()` asks the provider to synchronize pending changes in the persistence context with the database, when appropriate transaction conditions are met.

```java
em.getTransaction().begin();

Book book = new Book("JPA");
em.persist(book);

em.flush(); // May execute INSERT into the database.

em.getTransaction().commit();
```

If flush succeeds, SQL may have been executed, but **the transaction has not yet committed**. The ongoing transaction can still roll back, causing flushed changes not to be durably confirmed.

Distinction:

| Operation | Role |
| --- | --- |
| `persist()` | Brings a new entity into managed state and requests persistence |
| Dirty checking | Tracks state changes of a managed entity |
| `flush()` | Synchronizes pending changes to the database according to transaction rules |
| `commit()` | Completes the transaction successfully, confirming changes |
| `rollback()` | Cancels transaction changes according to DB semantics |

You cannot deduce from the SQL count what state an entity will belong to in all cases; you need to know whether the context and transaction are still active.

### Flush Mode

JPA provides `FlushModeType.AUTO` and `FlushModeType.COMMIT`. With `AUTO`, the provider is responsible for ensuring query results reflect pending changes that could affect the query; depending on implementation, it may flush before the query. With `COMMIT`, the effect of pending changes on queries before commit does not have the same guarantee as AUTO.

Changing the flush mode does not turn a managed entity into detached, does not alter the meaning of `remove()`, and does not replace a transaction.

## 9. The Detached State — Detached Entities

A **detached** entity is an instance that once had a persistent identity but is **no longer managed by the current persistence context**.

Common causes:

- Calling `em.detach(entity)`.
- Calling `em.clear()`, turning all managed entities in the context into detached.
- Closing an application-managed `EntityManager` or letting a persistence context end according to its lifecycle.
- Leaving a transaction-scoped persistence context when that context ends.

Example:

```java
Book book = em.find(Book.class, 42L);

System.out.println(em.contains(book)); // true if found

em.detach(book);

System.out.println(em.contains(book)); // false
```

After detaching, the `book` object still exists, keeping its `id` and loaded fields. However, JPA **no longer automatically tracks changes to that instance** in that context.

### Modifying a Detached Object Does Not Automatically Generate an UPDATE

```java
Book book = em.find(Book.class, 42L);

em.detach(book);
book.rename("Title edited while detached");

// Modifies only the Java object. Not automatically written to DB by dirty checking.
```

This is crucial in web applications: an entity loaded in a previous request, then kept in an HTTP session or passed through an external layer, may already be detached when the next request/transaction processes it.

### Detached Does Not Mean Data Has Been Deleted

This is a terminology confusion:

- **Detached:** the object is no longer attached to a context.
- **Removed:** the entity is marked to delete the persistent record.

After `detach()`, the row `books.id = 42` can still exist normally. Detaching an entity is not a `DELETE` command.

### Detached Can Still Hold Stale Data

If the database is updated after the object is detached, the field values of that object may no longer be the latest. Therefore, you should not send a detached entity from the client back to the server and mechanically overwrite every attribute without a concurrency control policy.

## 10. How `detach()`, `clear()`, and `close()` Differ

All three operations can lead to entities no longer being managed, but their scopes differ.

| Method/Event | Scope | Consequence |
| --- | --- | --- |
| `em.detach(book)` | One specific entity, may propagate via cascade DETACH | The selected object is no longer managed |
| `em.clear()` | The entire persistence context | All managed entities become detached |
| `em.close()` | Closes an application-managed EntityManager | Ends the ability to continue using the EntityManager and its associated context |
| Transaction-scoped context ends | According to container/framework-managed lifecycle | Previously managed entities may become detached outside the scope |

Example of `clear()`:

```java
Book a = em.find(Book.class, 42L);
Book b = em.find(Book.class, 73L);

em.clear();

System.out.println(em.contains(a)); // false
System.out.println(em.contains(b)); // false
```

### Warning: clear Can Lose Pending Changes

```java
em.getTransaction().begin();

Book book = em.find(Book.class, 42L);
book.rename("Unflushed change");

em.clear(); // Book is detached; pending state may not be saved.

em.getTransaction().commit();
```

Do not use `clear()` casually as an "entity refresh" method. If you truly want to synchronize changes before detaching, use `flush()` within an appropriate transaction:

```java
em.flush();
em.clear();
```

However, `flush()` does not mean commit. If the transaction continues and then rolls back, flushed changes are still not confirmed.

### When Is clear Useful?

In batch processing, a persistence context holding many entities and snapshots can consume memory. One technique is:

```java
for (int i = 0; i < books.size(); i++) {
    em.persist(books.get(i));

    if ((i + 1) % 100 == 0) {
        em.flush();
        em.clear();
    }
}
```

Note that after `clear()`, the persisted objects become detached, so you cannot continue using them as if they were still managed. The snippet assumes the loop operates within an appropriate transaction and the input data consists of genuinely new entities.

## 11. Returning from Detached to Managed Using `merge()`

`EntityManager.merge()` has a misleading name. It **does not simply reattach the detached instance itself to the context**. It copies state to a corresponding managed instance and **returns the managed instance**.

Example:

```java
Book detachedBook = ...; // Previously loaded and detached.
detachedBook.rename("New JPA");

em.getTransaction().begin();

Book managedBook = em.merge(detachedBook);

System.out.println(em.contains(managedBook)); // true

em.getTransaction().commit();
```

With a typical detached entity:

```java
System.out.println(managedBook == detachedBook);
// Do not expect true.
```

The `detachedBook` argument remains detached. To continue modifying state tracked by JPA, you must use `managedBook` (or load a managed entity and edit it directly).

### Common Mistake After merge

```java
Book managed = em.merge(detached);

detached.rename("Name A"); // Modifies the detached object.
managed.rename("Name B");  // Modifies the managed object.
```

In a normal detached scenario, only edits on `managed` are directly tracked by the context after the merge call. Never assume edits on the detached object after merge will be flushed.

### What If the Context Already Manages a Book with the Same ID?

```java
Book current = em.find(Book.class, 42L);

Book merged = em.merge(detachedBookWithId42);

System.out.println(current == merged); // true if same identity.
```

The provider maintains **one managed instance per entity identity in a context**. The state of the detached object may be copied into the existing managed representative.

### Merging a New Entity

`merge(newBook)` is a valid operation under normal circumstances: the provider creates a managed copy with the corresponding state and saves it according to the managed copy's lifecycle. However, the source `newBook` object itself does not become managed.

Therefore, for newly created entities where merging a detached graph is not needed, `persist()` usually expresses the intent more simply. Choose between persist and merge based on **state and use case**, not out of a desire for a "save everything" method.

### Merge Does Not Guarantee Against Overwriting Newer Data

A detached entity may contain stale state. If you merge a stale object, data changed by another transaction may be overwritten unless an appropriate concurrency control mechanism is in place.

`@Version` helps detect certain optimistic locking conflicts; the provider may throw `OptimisticLockException` when the version no longer matches. Conflict handling must be designed explicitly, rather than assuming merge is a "fetch the latest version and smartly merge every field" operation.

## 12. The Removed State — Entities Scheduled for Deletion

`EntityManager.remove(entity)` is used to request deletion of a managed entity.

Example:

```java
em.getTransaction().begin();

Book book = em.find(Book.class, 42L);

if (book != null) {
    em.remove(book);
}

em.getTransaction().commit();
```

After `remove(book)`, the entity transitions to the **removed** state. The provider will process the deletion when synchronizing the persistence context with the database, subject to transaction and constraints.

Diagram:

```text
[MANAGED Book #42]
        │
        │ em.remove(book)
        ▼
[REMOVED Book #42]
        │
        │ flush
        ▼
DELETE FROM books WHERE id = 42 ...
        │
        │ commit succeeds
        ▼
Record deleted from database
```

### Removed Does Not Necessarily Mean Physically Deleted Immediately

Calling `remove()` does not guarantee that the SQL `DELETE` statement ran immediately. The provider may wait until `flush()` or commit to process it.

Conversely, after `flush()`, SQL `DELETE` may have run while the transaction has not committed. If the transaction rolls back, the deletion may be undone according to database semantics.

Therefore:

- **Marked removed:** lifecycle state.
- **SQL DELETE executed:** change sent to the DB.
- **DELETE committed:** transaction confirmed the deletion.

These three milestones are related but not synonymous.

### The Java Object Does Not Disappear After remove

```java
Book book = em.find(Book.class, 42L);
em.remove(book);

System.out.println(book.getTitle());
```

The `book` variable still references a Java object. However, it is no longer a normal managed entity to continue editing as before. Do not assume that calling `remove()` sets the Java variable to `null` or frees the object from the heap.

### Deleting by ID Requires Obtaining a Managed Entity

```java
Book book = em.find(Book.class, id);
if (book != null) {
    em.remove(book);
}
```

In some situations using a reference is appropriate:

```java
Book ref = em.getReference(Book.class, id);
em.remove(ref);
```

However, `getReference()` may not immediately verify row existence; you must consider existence, runtime errors, foreign keys, and business notification requirements.

## 13. Do Not Call `remove()` Directly on a Detached Entity

A common scenario:

```java
Book book = em1.find(Book.class, 42L);
em1.close();  // book becomes detached when the context ends.

// In another EntityManager:
em2.getTransaction().begin();
em2.remove(book); // Invalid: book is detached.
```

Under JPA rules, `remove()` on a detached entity can throw `IllegalArgumentException` (at call time or flush time, depending on the case). It is not a "delete row by ID" command that accepts any object with a primary key.

A clear way to do it:

```java
em2.getTransaction().begin();

Book managed = em2.find(Book.class, book.getId());
if (managed != null) {
    em2.remove(managed);
}

em2.getTransaction().commit();
```

Another approach is to use `merge()` and then `remove()` on the managed result if merge semantics and versioning are appropriate, but if the goal is simply deleting by ID, `find()` followed by `remove()` is usually less prone to misunderstanding.

### What If an Entity Is Still New When Removed?

`em.remove(new Book(...))` does not mean generating a `DELETE` for a record that was never persisted. Under JPA lifecycle rules, remove on a new entity is ignored for the new entity itself, though **cascade REMOVE** to related associations can still occur depending on the mapping.

In business code, you normally do not need to call remove on an object that was never saved. Simply do not persist it.

### What If an Entity Is Already Removed and Remove Is Called Again?

JPA treats a remove operation on a removed entity as requiring no further deletion state change; cascades may still apply to associations according to the rules. You should not design workflows around calling remove multiple times to "make sure it is deleted".

## 14. Can You `persist()` a Removed Entity?

A rare case present in the JPA lifecycle is calling `persist()` on a **removed** entity within the same persistence context: it can return the entity to the managed state, canceling the deletion intent according to lifecycle rules.

Conceptual example:

```java
Book book = em.find(Book.class, id);

em.remove(book);

// While still in an appropriate context and transaction:
em.persist(book);
```

This should not be treated as a normal business pattern to "restore a deleted entity". If the `DELETE` has already been flushed, the transaction has committed, or the object is detached, the situation is different and re-inserting the row may require a separate operation.

For restoring deleted data in real systems, design **soft delete**, an archive status, or an explicit restore workflow instead of relying on a fragile `remove()/persist()` sequence that is sensitive to flush timing.

## 15. Table of EntityManager Method Effects by State

The behaviors below describe standard semantics in typical situations, potentially accompanied by cascades, transactions, and exceptions depending on object state.

| API | New | Managed | Detached | Removed |
| --- | --- | --- | --- | --- |
| `persist(x)` | Becomes managed, scheduled for insert | No need to persist again; entity stays managed | Invalid for detached expecting creation; may error | Can return to managed per rules |
| `merge(x)` | Creates managed copy, returns copy | Returns managed instance with cascade merge rules | Copies state into managed instance, returns managed | Invalid; may throw `IllegalArgumentException` |
| `remove(x)` | Ignored for x itself; considers cascade | Transitions x to removed | Invalid; may throw `IllegalArgumentException` | No further state change; considers cascade |
| `detach(x)` | No managed state to detach | Detaches x from context | No further detachment needed | Handling depends on state/cascade; not used as an "undo delete" |
| `refresh(x)` | Invalid if x is not managed | Reloads state from database per rules | Invalid if x is not managed | Not used to restore a removed entity |
| `contains(x)` | Not managed (`false`) | `true` if x belongs to current context | `false` | Not a check for DB row existence; do not use to classify removed via a single boolean |

Note: some invalid operations may throw an exception at the call site or when the provider synchronizes; the underlying/wrapped exception type can depend on the provider and transaction. This table helps choose the right API intent and **does not replace the JavaDoc or specification of the JPA version in use**.

## 16. What `contains()` Helps With and What It Does Not

`EntityManager.contains(entity)` checks whether a **specific instance** is a managed entity belonging to the current persistence context.

```java
Book book = em.find(Book.class, 42L);

if (book != null) {
    System.out.println(em.contains(book)); // true

    em.detach(book);

    System.out.println(em.contains(book)); // false
}
```

Importantly, a `false` result does not tell you which of the other states the object is in:

- It could be new.
- It could be detached.
- It could be removed.
- It could belong to another persistence context.

Therefore, the following snippet reflects flawed reasoning:

```java
if (!em.contains(entity)) {
    em.persist(entity);
}
```

`!contains(entity)` does not mean the entity is new and never saved. If the entity is detached, `persist()` is not the appropriate operation.

Similarly, `contains()` does not check whether the database table has a row with that ID. It checks the relationship between **the Java object and the current persistence context**.

## 17. Does Transaction Commit Always Detach Entities?

You should not state an absolute rule such as "after `commit()`, entities are always detached" or "after `commit()`, entities are always managed" without knowing the **persistence context lifecycle**.

There are multiple management models:

- **Transaction-scoped persistence context:** typically bound to a transaction; when the context ends, entities are no longer managed in that context.
- **Application-managed EntityManager:** the context has a lifecycle tied to the `EntityManager` created and closed by the application; in typical resource-local configurations, the context can stay alive across multiple transactions while the `EntityManager` remains open.
- **Extended persistence context:** can span multiple transactions according to appropriate rules and environments.

Therefore, ask: **"Does the persistence context managing this object still exist and remain linked to the instance?"**

In resource-local code:

```java
EntityManager em = emf.createEntityManager();

em.getTransaction().begin();
Book book = em.find(Book.class, 42L);
em.getTransaction().commit();

// Do not automatically assume book is detached just because of commit,
// if the application EntityManager/context is still open.

em.close();

// After the corresponding context ends, book is no longer
// managed by the closed EntityManager.
```

In container-managed applications, do not manually extend an `EntityManager` beyond the transaction or use returned objects as managed if the context has actually ended.

## 18. Rollback Does Not Revert Java Objects to Their Initial Snapshot

Suppose:

```java
em.getTransaction().begin();

Book book = em.find(Book.class, 42L);
String oldTitle = book.getTitle();

book.rename("New Title");

em.getTransaction().rollback();
```

In the database, the transaction's changes are not committed. However, in Java, `book.getTitle()` may still be `"New Title"`, because **DB rollback is not an automatic reversal of all setters executed in the JVM**.

After a transaction failure, context and entity states can also vary by scope/provider. A safe approach is typically:

1. Mark the transaction failed and roll back.
2. Do not continue using a persistence context in an untrusted state.
3. Close/discard the context or create a new context per framework conventions.
4. Reload the entity from the database when further processing is needed.
5. Do not treat an ID generated during a failed transaction as proof that the row was saved.

### Why Should You Not Unconditionally "Retry the Same Old Entity"?

A newly `persist()`ed entity might have been assigned an ID before rollback, even though the row was never committed. Retrying with the old object/graph and that ID value can cause conflicts or invalid state depending on the key generation strategy.

If a business retry is needed, re-evaluate the input, create a new context/transaction, and implement the retry intentionally, especially when optimistic locking or external side effects are involved.

## 19. Two EntityManagers and the Same Entity Identity

Suppose:

```java
EntityManager em1 = emf.createEntityManager();
EntityManager em2 = emf.createEntityManager();

try {
    Book fromFirst = em1.find(Book.class, 42L);
    Book fromSecond = em2.find(Book.class, 42L);

    // Usually two distinct Java objects.
    System.out.println(fromFirst == fromSecond);

    System.out.println(em1.contains(fromFirst)); // true
    System.out.println(em2.contains(fromSecond)); // true
} finally {
    em1.close();
    em2.close();
}
```

Two objects can represent the same `books.id = 42` row while belonging to two separate contexts. An object managed in `em1` is **not automatically managed in `em2`**.

Distinguish between:

- **Java reference identity:** `a == b`.
- **JPA persistent identity:** same entity type and same primary key in the mapping.
- **Managed status:** does the object belong to a specific context?
- **Business equality:** how the class implements `equals()/hashCode()`.

You should not pass an entity from one context to another and assume it automatically becomes managed. In a service handling a new transaction, it is usually safer to pass an **ID or DTO**, then load a managed entity by ID.

## 20. How Does Cascading Affect the Lifecycle?

An entity's lifecycle is not affected only by direct calls. Associations can declare cascades:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST
)
private List<OrderLine> lines = new ArrayList<>();
```

If `Order` is persisted and the mapping declares `CascadeType.PERSIST` appropriately, the persist operation can propagate to related new `OrderLine` instances.

Common cascades:

| Cascade | Primary Semantics |
| --- | --- |
| `PERSIST` | Propagates persist requests |
| `MERGE` | Propagates merge state to associations |
| `REMOVE` | Propagates deletion of related entities |
| `REFRESH` | Propagates state refresh |
| `DETACH` | Propagates detach |
| `ALL` | Combines all standard cascade operations above |

### Without Cascade, Related New Objects Are Not Automatically Persisted

Example:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Author author;
```

and:

```java
Book book = new Book("JPA");
book.setAuthor(new Author("An"));
em.persist(book);
```

If `Author` is a new object and the mapping has no cascade persist, JPA is not instructed to save Author automatically. On flush, the association can cause an error regarding an unsaved transient instance or a foreign key.

Appropriate approaches:

- Explicitly persist the new Author beforehand or in the same transaction, **or**
- Design cascade PERSIST if the lifecycle permits.

`CascadeType.PERSIST` affects the state transition of the target. It does **not** make `optional = true` auto-persist or replace SQL constraints.

### Be Careful with Cascade REMOVE on Shared Entities

Suppose a `Book` references an `Author` shared by many other Books. If cascade REMOVE is placed from Book to Author, deleting one Book could attempt to delete an Author still referenced by other Books.

Choose cascade based on true lifecycle ownership; do not choose `CascadeType.ALL` just to "add it so persist stops throwing errors".

## 21. How Orphan Removal Differs from Direct Remove

`orphanRemoval = true` is typically used when a child entity belongs to the lifecycle of a parent entity, such as `OrderLine` belonging to `Order`.

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

If a persistent order line is removed from the association under orphan removal rules, the provider may schedule it for deletion upon synchronization because the line no longer belongs to the owner.

Example:

```java
order.removeLine(line);
```

The business method must synchronize both the collection and the owning side if the relationship is bidirectional, according to the entity design.

Distinction:

- `em.remove(line)`: explicitly requests deletion of the entity.
- `order.removeLine(line)` with `orphanRemoval = true`: may lead to deletion of the entity because it was removed from the owning relationship.
- `order.removeLine(line)` **without** orphan removal: may only break the association, depending on the mapping and whether the foreign key allows `NULL`.

Do not use orphan removal with child entities that might be moved to another owner without wanting them deleted. Rules for orphan reassignment need explicit design rather than relying on removing and re-adding within the same flush.

## 22. Lifecycle Callbacks and Execution Timing

JPA supports callbacks such as:

- `@PrePersist`, `@PostPersist`.
- `@PreUpdate`, `@PostUpdate`.
- `@PreRemove`, `@PostRemove`.
- `@PostLoad`.

Example:

```java
@Entity
public class AuditRecord {

    @Id
    @GeneratedValue
    private Long id;

    @Column(nullable = false)
    private String content;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected AuditRecord() {}

    @PrePersist
    void beforeInsert() {
        if (createdAt == null) {
            createdAt = Instant.now();
        }
    }
}
```

Callbacks participate in the persistence lifecycle, but **you should not assume a callback runs at the exact moment a transaction commits successfully**. For example, a callback may run before or during flush, and afterward the transaction can still roll back.

Therefore:

- Do not use `@PostPersist` as proof that a row has been durably committed.
- Do not send emails or emit non-rollbackable events arbitrarily inside callbacks.
- Do not let callback logic cause complex modifications to other entities in the context without understanding provider/specification limits.

For events that must fire after commit, consider transaction synchronization, the outbox pattern, or framework-appropriate event mechanisms.

### Callbacks Do Not Define State

An entity does not become "managed" just because it has `@PostLoad`, and does not become "detached" due to a particular callback. State is determined by persistence context semantics and `EntityManager` operations; callbacks are merely extension points when lifecycle events occur.

## 23. Bulk JPQL Update/Delete Bypasses Many Aspects of Normal Tracking

Suppose a Book is already managed:

```java
Book book = em.find(Book.class, 42L);
```

Then a bulk update is executed:

```java
em.getTransaction().begin();

em.createQuery(
    "UPDATE Book b SET b.title = :title WHERE b.id = :id"
)
.setParameter("title", "Title from bulk update")
.setParameter("id", 42L)
.executeUpdate();

em.getTransaction().commit();
```

A bulk JPQL update operates on the database under its own semantics and **does not automatically update the state of managed instances currently in the context**. `book.getTitle()` may still hold the old value.

Similarly, a bulk JPQL DELETE is not the same as calling `em.remove()` on each managed entity:

- Does not automatically apply all callbacks/cascades the way per-entity removal does.
- Can leave the object graph in the context out of sync with the database.
- Requires handling foreign key constraints and dependent relationships appropriately.
- May require `clear()` or `refresh()` at a reasonable boundary when using the same context.

Therefore, you should not assume that because "the table no longer has the row", every Java object representing that row automatically transitions to the removed state.

## 24. New, Detached, and Removed Entities Cannot Be Classified by ID Alone

Consider these cases:

```java
Book a = new Book("A");              // new, id may be null
Book b = em.find(Book.class, 42L);   // managed if exists
Book c = ...;                        // detached, id may be 42
```

If the entity uses an assigned identifier:

```java
@Id
private String code;
```

then a new entity can have `code != null`. Conversely, a detached entity that already has an ID might reference a row deleted externally. A removed entity can still hold an ID in the Java object.

Therefore:

| Check | Sufficient to determine lifecycle? | Why |
| --- | --- | --- |
| `entity.getId() == null` | No | Assigned ID/new or other ID strategies |
| `entity.getId() != null` | No | Could be managed, detached, removed, or new with assigned ID |
| `em.contains(entity)` | Only determines managed in context | False does not distinguish among the remaining states |
| DB row exists for ID | No | Row existence does not determine whether an object is managed |
| `entity instanceof Book` | No | Java type does not indicate state |
| `entity == other` | No | Only tells whether two variables point to the same Java object |

Keep lifecycle boundaries clear in service design. Instead of trying to guess state from an ID, each use case should know whether its input is an **identifier**, a **new object**, or a **detached object from an outer layer**.

## 25. Complete Operation Examples by Use Case

The snippets below are separate examples. Each operation creates an appropriate context/transaction; do not combine them to share a closed `EntityManager`.

### 25.1. Creating a New Entity

```java
public Long createBook(EntityManagerFactory emf, String title) {
    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        Book book = new Book(title); // NEW.
        em.persist(book);           // MANAGED.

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

`book` is persisted within the transaction. When the `EntityManager` is closed, the object is no longer managed by that context. The returned ID is the identifier of the created row after a successful commit, according to the supported ID strategy.

### 25.2. Updating an Existing Entity

```java
public void renameBook(
        EntityManagerFactory emf, Long id, String title) {

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        Book book = em.find(Book.class, id); // MANAGED if found.
        if (book == null) {
            throw new IllegalArgumentException("Book not found");
        }

        book.rename(title); // Dirty checking.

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

Do not call `persist(book)` or `merge(book)` when `book` is already managed in this transaction. The business method simply modifies the state and the provider synchronizes it.

### 25.3. Deleting an Entity by ID

```java
public void deleteBook(EntityManagerFactory emf, Long id) {
    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        Book book = em.find(Book.class, id);
        if (book != null) {
            em.remove(book); // REMOVED.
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
}
```

If `Book` has relationships with other entities, deletion also depends on cascades, foreign keys, orphan removal, and business rules. Do not assume deletion succeeds solely because calling `em.remove()` did not immediately throw an exception.

### 25.4. Receiving a DTO Instead of Merging a Detached Entity

For a request:

```java
public record RenameBookCommand(Long id, String title) {}
```

the service can do:

```java
Book managed = em.find(Book.class, cmd.id());
if (managed == null) {
    throw new IllegalArgumentException("Book not found");
}
managed.rename(cmd.title());
```

This usually expresses intent more clearly than receiving a detached `Book` from the HTTP layer and merging the whole graph. The service decides which fields are allowed to change and applies validation, authorization, and optimistic locking accordingly.

## 26. When Should You Use Merge Instead of Find and Modify?

`merge()` is useful if the application genuinely has a **detached graph** to synchronize and has clarified:

- Which entity identity is being updated?
- Which associations does cascade MERGE propagate across?
- Which fields from the detached object are allowed to overwrite?
- Can the detached data be stale, and how is version checked?
- Do collections represent the complete subset or only a partial load?
- Which object is the managed result and which object remains detached?

If the input is just a request updating a few attributes, `find()` followed by calling a business method is usually easier to control.

Comparison examples:

| Scenario | Typically Simpler Approach |
| --- | --- |
| Create a brand-new entity | `persist(newEntity)` |
| Update a Book by ID | `find()` then modify managed entity |
| Synchronize a well-designed detached graph | `merge(detached)` and use the managed result |
| Delete a Book by ID | `find()` then `remove()` |
| Reload state after changes outside the context | `refresh(managed)` or a new context |
| Batch-process many entities | Controlled chunked `flush()/clear()` |

There is no single standard JPA `save()` method for all states that automatically decides without knowing new/detached/managed. Frameworks may provide their own abstractions, but understanding the underlying lifecycle helps predict whether they choose persist or merge.

## 27. Identifying Errors by State

### Error: Persisting a Detached Entity

An object previously loaded in another context is passed to `persist()` as if it were a new entity.

```java
Book detached = loadBookEarlier();
em.persist(detached);
```

The provider may throw an exception related to a detached entity or duplicate identity. Resolution: load a managed entity and edit it, or use merge according to the appropriate use case.

### Error: Removing a Detached Entity

```java
em.remove(detachedBook);
```

`remove()` is for managed entities. Resolution: find the managed instance by ID in the current context and then remove it.

### Error: Modifying a Detached Entity Without the Database Changing

```java
em.detach(book);
book.rename("Another Title");
```

This only modifies a Java object. Resolution: use an appropriate managed instance or merge intentionally.

### Error: Thinking Flush Equals Commit

```java
em.flush();
em.getTransaction().rollback();
```

SQL may have executed, but transaction rollback cancels the changes. Flush does not guarantee data durability.

### Error: Continuing to Edit the Old Instance After Merge

```java
Book managed = em.merge(detached);
detached.rename("New Title");
```

The detached argument is not converted into managed. Resolution: edit `managed` or apply state before merge.

### Error: Clearing While Pending Changes Exist

```java
book.rename("New Title");
em.clear();
```

This can lose unflushed dirty state. Resolution: manage transaction/flush before clear; do not clear casually as a refresh command.

### Error: Removing an Entity When Foreign Keys Block It

```java
em.remove(author);
```

If `Author` is still referenced by `Book`, the DB may reject the delete. Resolution: define relationships, cascade/unlink/reassign policies, and constraints; do not disable foreign keys to hide business errors.

### Error: Two Contexts Editing the Same Entity Leading to Lost Updates

Two managed instances in two different contexts are valid; they can hold different states. Resolution: `@Version`, locking/transaction isolation, and conflict resolution strategies.

## 28. Practice Exercises

### Exercise 1: Classifying a New Object

```java
Book book = new Book("ORM");
book.rename("JPA ORM");
```

**Question:** What is the state of `book`? Is there a SQL UPDATE?

**Answer:** `book` is new/transient. Only an in-memory change occurred; there is no JPA dirty checking on it.

### Exercise 2: After Persist

```java
em.getTransaction().begin();
Book book = new Book("ORM");
em.persist(book);
```

**Question:** What state is the entity in? Has the INSERT definitely committed?

**Answer:** The entity is managed. INSERT and commit are two separate milestones; the transaction has not committed yet, so you cannot conclude the data is confirmed.

### Exercise 3: Reloading the Same ID

```java
Book a = em.find(Book.class, 42L);
Book b = em.find(Book.class, 42L);
```

**Question:** Within the same context when the entity exists, what does `a == b` mean?

**Answer:** JPA manages a single instance per entity identity within the same context; both variables point to the same managed instance.

### Exercise 4: After Detach

```java
Book book = em.find(Book.class, 42L);
em.detach(book);
book.rename("Another Title");
```

**Question:** Is the final change automatically written to the DB?

**Answer:** No. The object is detached and no longer tracked by dirty checking in that context.

### Exercise 5: Merge

```java
Book detached = ...;
Book result = em.merge(detached);
```

**Question:** Which object should continue to be modified within the transaction?

**Answer:** `result`, the returned managed instance. The `detached` object does not itself become managed.

### Exercise 6: Remove

```java
Book book = em.find(Book.class, 42L);
em.remove(book);
```

**Question:** Is the DB row guaranteed to be permanently deleted yet?

**Answer:** No. The entity is marked removed; SQL DELETE may happen on flush and is only confirmed when the transaction commits successfully.

### Exercise 7: Rollback

```java
em.getTransaction().begin();
Book book = new Book("New");
em.persist(book);
em.getTransaction().rollback();
```

**Question:** Why can't `book.getId() != null` be treated as proof that the row was saved?

**Answer:** An ID may be allocated before rollback while the transaction does not commit the row. The value on the object does not by itself reflect durable DB state.

### Exercise 8: Contains False

```java
if (!em.contains(book)) {
    em.persist(book);
}
```

**Question:** Why is this condition unsafe?

**Answer:** `contains` returning false can happen because the object is new, detached, removed, or belongs to another context. Choosing `persist` must be based on lifecycle/use case, not just a boolean.

### Exercise 9: Clear While Editing Multiple Entities

```java
Book a = em.find(Book.class, 1L);
Book b = em.find(Book.class, 2L);

a.rename("New A");
b.rename("New B");
em.clear();
```

**Question:** What is the risk?

**Answer:** Both objects become detached; unflushed changes may not be saved. If you need to keep the changes, you must manage flush/transaction appropriately before clearing.

### Exercise 10: Removing a Child from a Collection

```java
order.removeLine(line);
```

**Question:** What determines whether `line` is deleted from the database?

**Answer:** Mapping and business rules: `orphanRemoval`, owning side of the association, cascade, nullability, and deletion rules. You cannot conclude solely from a Java collection removal call.

## 29. Quick Reasoning Process When Handling a JPA Entity

When encountering an entity in code, first determine:

1. **Where was the object created?** `new` or `find()/query/getReference()`?
2. **Has `persist()` been called?** If so, is it in an appropriate context/transaction?
3. **Does the object belong to the current persistence context?** `contains()` can help identify a managed instance.
4. **Did `detach()/clear()/close()` occur, or did the context lifecycle end?**
5. **Was `merge()` called?** Are you using the detached argument or the managed result?
6. **Has `remove()` been called?** Is the entity pending deletion, and has the transaction flushed/committed?
7. **When was the primary key assigned?** Do not equate having an ID with a committed DB row.
8. **Does the association have cascade or orphan removal?** The lifecycle can propagate to other entities.
9. **Are there bulk SQL/JPQL statements or updates from another context?** Managed state may be stale.
10. **Are there concurrent transactions?** Identity within a context does not replace optimistic/pessimistic locking.
11. **Was there a rollback?** Java objects do not automatically revert all setter changes.
12. **Should operations work from an ID/DTO instead of a detached entity?** Many use cases are easier to control when reloading a managed entity.

This process helps distinguish issues of **state lifecycle**, **identity map**, **transactions**, **entity relationships**, and **database constraints** before editing source code.

## Conclusion

A JPA entity has four key lifecycle states: **new, managed, detached, and removed**. A new entity is an unmanaged Java object; a managed entity is tracked by a persistence context and can synchronize changes via dirty checking; a detached entity still exists in memory but no longer has updates saved automatically; a removed entity is marked for deletion according to the transaction.

The methods `persist()`, `find()`, `merge()`, `remove()`, `detach()`, `clear()`, and `refresh()` serve different purposes. In particular, `merge()` returns a managed instance rather than turning the detached argument into managed itself, and `remove()` only initiates the deletion process rather than equaling a committed `DELETE`.

When analyzing the lifecycle, look simultaneously at **what state the Java object is in**, **whether the persistence context still manages it**, **whether SQL has been flushed**, and **whether the transaction has committed or rolled back**. Only by separating those four questions can you accurately predict how JPA will save, update, ignore, or delete data.
