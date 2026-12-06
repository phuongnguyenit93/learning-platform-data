# Determining When Optimistic Locking Errors Can Occur

In JPA, **optimistic locking** detects situations where two transactions work on the same entity and one modifies the data before the other writes its stale version to the database. This mechanism is typically implemented via a `@Version` attribute on the entity.

The important question is not only **“when does the conflict happen?”** but also **“on which line of code can JPA detect and throw the error?”**. Those two moments can differ.

Example:

```java
Book book = em.find(Book.class, 42L);

book.rename("New name");

// Up to here, there may be no SQL UPDATE yet.

em.flush(); // May throw OptimisticLockException.
```

Without an explicit `flush()`:

```java
book.rename("New name");

em.getTransaction().commit(); // The error may surface here.
```

In other scenarios, the error can occur right when calling `merge()` on a stale detached entity, when requesting `lock()` with an optimistic lock mode, or on a JPQL/Criteria/native query causing the persistence context to **auto-flush** before executing the query.

**There is no single fixed line in Java code where every provider is forced to throw `OptimisticLockException`.** The JPA specification permits certain version checks to occur immediately at the operation, at flush, or deferred until transaction commit. Differences also depend on provider strategy, entity state, DB access method, and transaction manager.

This lesson, **“Determining When Optimistic Locking Errors Can Occur,”** belongs to the **Optimistic Locking** chapter in **Data Persistence Relational Access ORM JPA**. It covers execution timelines, conflict signals, potential exception points, testing with two independent transactions, handling strategies, and cases not protected by `@Version`.

Examples use Java 17+ and Jakarta Persistence (`jakarta.persistence`). Older JPA projects use the `javax.persistence` package; the corresponding exception classes share similar names, though imports must match the version consistently. Spring examples are explicitly noted as framework-specific, not standard JPA APIs.

---

## 1. The conflict occurs before the application knows there is a conflict

Suppose table `books` contains:

| id | title | price | version |
| ---: | --- | ---: | ---: |
| 42 | JPA Basics | 120000.00 | 5 |

Two transactions load Book #42:

```text
                  Transaction A                     Transaction B
                       │                                  │
T1            Read Book #42, version=5                    │
                       │                          Read Book #42, version=5
                       │                                  │
T2             Set title="JPA A"                  Set price=150000
                       │                                  │
T3             Flush: UPDATE succeeds                     │
               version 5 → 6                              │
                       │                                  │
T4                    COMMIT                              │
                       │                                  │
T5                                                        Flush/commit:
                                             UPDATE ... WHERE version=5
                                                          │
                                                0 rows updated
                                                          │
                                               OptimisticLockException
```

At T4, the DB row already moved to version 6. Yet transaction B still holds an entity loaded from version 5. **Staleness already existed prior to T5**, while the exception surfaces only when the provider checks the version.

If B only reads getters:

```java
bookB.getPrice();
bookB.getTitle();
```

that normally reads only the Java state of the managed object. There is no rule forcing every getter to query SQL for a newer version. B can continue operating on stale data without seeing an error yet.

What JPA protects are operations following optimistic-locking semantics—principally updating/deleting versioned entities or explicit optimistic locks—**not guaranteeing every object getter sees concurrent commits from other transactions**.

## 2. Entity with `@Version`

Illustrative entity:

```java
package com.example.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;

@Entity
@Table(name = "books")
public class Book {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    @Column(nullable = false)
    private Long version;

    @Column(nullable = false, length = 200)
    private String title;

    @Column(nullable = false, precision = 14, scale = 2)
    private BigDecimal price;

    protected Book() {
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
            throw new IllegalArgumentException("Invalid title");
        }
        title = newTitle.trim();
    }

    public void changePrice(BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid price");
        }
        price = newPrice;
    }
}
```

Illustrative DDL:

```sql
CREATE TABLE books (
    id BIGINT PRIMARY KEY,
    version BIGINT NOT NULL,
    title VARCHAR(200) NOT NULL,
    price DECIMAL(14, 2) NOT NULL
);
```

Key generation and DDL syntax vary across databases. The `version` column is managed via JPA mapping; **the application must not manually increment or set the version of a managed entity** to simulate optimistic locking.

In a versioned entity, typically declare one `@Version` attribute of a Jakarta Persistence-supported type. This example uses `Long` to make monotonic revisions easy to observe. Not all databases/providers share identical version type choices or timestamp strategies; verify against your target spec version if using another type.

### Invariant to keep in mind

When two transactions holding an old snapshot/version update the same row, the provider uses version to prevent silently accepting a write from stale state. Yet **version checking happens only at a checkpoint**, not automatically inside every Java setter or getter.

## 3. SQL illustrating conflict detection

A managed versioned update conceptually takes the form:

```sql
UPDATE books
SET title = ?, version = ?
WHERE id = ? AND version = ?;
```

Transaction A example:

```sql
UPDATE books
SET title = 'JPA A', version = 6
WHERE id = 42 AND version = 5;
```

If the record still holds version 5, the update succeeds.

After A commits, transaction B still uses version 5:

```sql
UPDATE books
SET price = 150000, version = 6
WHERE id = 42 AND version = 5;
```

Because the row now carries version 6, `version = 5` no longer matches. The provider observes fewer updated rows than expected and reports an optimistic locking failure.

**The SQL above illustrates the concept**, not mandatory syntax JPA emits for every entity/provider. Actual SQL may:

- Include only dirty columns or update multiple columns.
- Use an appropriate version/timestamp type.
- Leverage batching.
- Use another statement for lock verification.
- Execute at flush or commit depending on workflow.

When analyzing exception timing, look at **when version-checked SQL is actually sent to the database**.

## 4. Three easily confused milestones

We can separate them into:

| Milestone | Meaning | Must it throw immediately? |
| --- | --- | --- |
| Entity becomes stale | Another transaction commits a version change | No; Java object may not know yet |
| Application mutates managed entity | Setter/domain method dirties state | No; may emit no SQL yet |
| JPA checks version | Flush, commit, or operation requesting lock/version check | **May throw `OptimisticLockException` here** |

Example:

```java
Book book = em.find(Book.class, id);

book.rename("New name"); // Mutates managed state only.

validateBusinessRules(book); // May run purely in Java.

em.flush(); // Common point emitting SQL UPDATE and checking version.
```

Do not put all optimistic-conflict handling inside a `catch` around `rename` thinking the save is protected. When flush/commit runs later, that `catch` misses it.

Likewise, never declare commit successful merely because `em.flush()` threw nothing; commit can still hit a deferred optimistic lock failure or another transaction error.

---

## 5. Common error site: `EntityManager.flush()`

`flush()` instructs JPA to synchronize pending persistence-context changes to the database.

```java
em.getTransaction().begin();

Book book = em.find(Book.class, id);
book.rename("Updated name");

em.flush(); // May emit UPDATE and throw OptimisticLockException.

em.getTransaction().commit();
```

If Book's version is already stale, the provider can detect it right at `flush()`.

This is a useful spot to **place an intentional checkpoint** when the application wants early confirmation whether writes pass optimistic locking.

Example:

```java
try {
    book.rename(command.newTitle());

    em.flush();

    // Reached only when flush operations succeeded.
    performNextStep();
} catch (OptimisticLockException conflict) {
    // Do not reuse the failed transaction.
    throw conflict;
}
```

However:

- `flush()` is not `commit`.
- Database exceptions may be constraint violations, deadlocks, or other errors, not just `OptimisticLockException`.
- Providers may defer certain checks until commit per spec/implementation.
- Flush can synchronize **multiple dirty entities**, not necessarily just the `Book` on the nearest line.

Therefore error messages should reflect the identified cause rather than assuming every flush failure means “someone else edited this Book.”

## 6. Common error site: transaction `commit()`

When the application does not call `flush()` explicitly, the provider normally performs required synchronization during commit.

```java
EntityManager em = emf.createEntityManager();

try {
    em.getTransaction().begin();

    Book book = em.find(Book.class, id);
    book.rename("Updated name");

    em.getTransaction().commit(); // Can fail here.
} finally {
    em.close();
}
```

The conflict may have existed seconds earlier, yet only when commit attempts to sync/check versions does the error appear.

### Commit-time exceptions may be wrapped

With JPA resource-local transactions, commit errors may surface via a transaction-level exception, such as `RollbackException` containing `OptimisticLockException` or a provider exception in its cause chain.

Do not write only:

```java
try {
    em.getTransaction().commit();
} catch (OptimisticLockException e) {
    // Can miss errors wrapped by another exception.
}
```

For reliable error classification, inspect the **exception chain**, transaction status, and the JPA provider/transaction manager contract. Never parse arbitrary error-message text, which varies across drivers and locales.

### Commit can throw other errors

Under concurrency, you can also hit:

- `PersistenceException`.
- `RollbackException`.
- Database deadlocks / serialization failures.
- Unique / foreign-key constraint errors.
- Lock timeouts.

Not every commit failure is an optimistic locking conflict, even when the use case updates an `@Version` entity.

## 7. Surprising site: a query causing an auto-flush

A JPQL SELECT can be the **surface point** for an error on a dirty entity.

Example:

```java
em.getTransaction().begin();

Book book = em.find(Book.class, bookId);
book.rename("New name");

List<Book> matches = em.createQuery(
    "SELECT b FROM Book b WHERE b.title = :title",
    Book.class
).setParameter("title", "New name")
 .getResultList(); // Can trigger auto-flush.

em.getTransaction().commit();
```

With `FlushModeType.AUTO` in a transaction-joined persistence context, the provider must ensure pending changes that could affect query results are reflected per JPA semantics. A common way is flushing before the query.

If `Book` is already stale, the exception can appear right at:

```java
getResultList();
```

not at:

```java
book.rename(...);
```

### Similar query operations

Conflicts can surface across multiple query execution methods:

- `getResultList()`.
- `getSingleResult()`.
- `getResultStream()` or during stream consumption, depending on provider and execution timing.
- Other JPQL/Criteria queries that trigger flushing.
- Native queries with corresponding auto-flush strategies.

The SELECT did not “modify Book” in business terms. **It merely caused the provider to synchronize Book before returning results.**

### Example SQL log

```text
begin transaction
SELECT ... FROM books WHERE id = ?
-- application renames Book on heap
UPDATE books SET title=?, version=? WHERE id=? AND version=?
-- UPDATE matches 0 rows
OptimisticLockException
-- the JPQL SELECT the app intended to run may not even have been sent yet
```

Thus when a stack trace points to `getResultList()`, inspect SQL emitted prior to the SELECT and which entities were dirty in the context.

## 8. How do `AUTO` and `COMMIT` differ on error detection timing?

You can set flush mode:

```java
em.setFlushMode(FlushModeType.AUTO);
```

or:

```java
query.setFlushMode(FlushModeType.COMMIT);
```

### `FlushModeType.AUTO`

The provider must account for pending changes' impact on queries when the context joins a transaction. Consequently, a query can create an **early conflict-detection point** via auto-flush.

This does not mean:

- Every SELECT emits an SQL UPDATE.
- Every dirty entity flushes before every query.
- Auto-flush timing is identical across all JPA providers.
- Queries always re-read every managed object from the DB.

### `FlushModeType.COMMIT`

Visibility of pending changes to queries before commit lacks the same guarantee as `AUTO`. The provider may defer flushing until commit, causing an optimistic conflict to surface later.

Still, **`COMMIT` is not a “strictly forbid flushing before commit” mode**. Explicit `em.flush()`, ID generation, or other situations can still emit SQL early; providers also make implementation-specific choices.

### Comparison table

| Situation | `AUTO` | `COMMIT` |
| --- | --- | --- |
| Query can trigger flushing pending updates | Yes | No `AUTO`-like guarantee; depends on context |
| Conflict can be detected at query | Yes | Possible, not a general guarantee |
| Conflict can be detected at explicit `flush()` | Yes | Yes |
| Conflict can be detected at commit | Yes | Yes |
| Setter reports conflict immediately | No | No |
| Flush mode determines whether tx committed? | No | No |

**Flush mode affects synchronization timing; it does not replace optimistic locking, transaction isolation, or error-handling strategies.**

## 9. Another site: `merge()` on a stale detached entity

A common web application scenario:

1. Transaction A reads `Book` version 5.
2. `Book` detaches when the request/context ends.
3. Transaction B updates `Book` to version 6.
4. Application tries to merge detached `Book` version 5.

```java
Book detached = loadBookInAnotherContext(bookId);
// detached carries an old version.

EntityManager em = emf.createEntityManager();

try {
    em.getTransaction().begin();

    Book managedCopy = em.merge(detached);

    em.getTransaction().commit();
} finally {
    em.close();
}
```

If the detached entity carries a stale version, the JPA provider can check the version **right inside `merge()`** or **defer until flush/commit**.

This matters because:

```java
Book managedCopy = em.merge(detached);
```

**does not guarantee `merge` cleared all optimistic locking checks** just because the call returned an object.

### `merge()` does not convert the detached object into managed

```java
Book managedCopy = em.merge(detached);
```

Normally:

- `detached` stays a detached instance.
- `managedCopy` is the managed representative in the context.
- JPA copies appropriate state from detached to the managed instance.
- Version checking may occur immediately or later.

Do not continue mutating `detached` thinking those edits will be dirty-checked in the new context.

### Why can `merge` easily cause unintended lost updates?

A detached graph can hold many stale fields. On merge, stale fields can overwrite the managed graph and cause unintended overwrites, particularly if versioning is incomplete or data is unversioned.

For update APIs, it is generally safer and clearer to accept a **command DTO**, load the latest managed entity inside the transaction, and update only allowed fields rather than merging an entire client-supplied detached entity.

## 10. Does `persist()` throw `OptimisticLockException`?

For a new entity:

```java
Book book = new Book(
    "JPA Basics",
    new BigDecimal("120000")
);

em.persist(book);
```

This inserts a new entity; there is no prior DB version of the same managed instance to check for an optimistic update under standard mechanics.

However, `persist` can still trigger:

- Constraint violations on INSERT.
- Duplicate key errors.
- `EntityExistsException` or other entity-identity exceptions.
- Transaction/DB errors at flush or commit.

**Do not attribute every concurrent write error to `OptimisticLockException`.** With duplicate-key INSERTs or unique constraints, the root error is a data constraint, not a stale versioned update.

Certain specialized mappings/providers interact with versions on insert, yet in ordinary business code `@Version` detects conflicts on update/delete or explicit optimistic locks on existing entities.

## 11. `remove()` can detect conflicts late

Example:

```java
Book book = em.find(Book.class, bookId);

em.remove(book);

// There may be no DELETE SQL yet right at remove.

em.flush(); // May throw OptimisticLockException.
```

If another transaction updated/deleted the row or the version no longer matches, the provider can detect it when executing the version-checked DELETE.

Illustrative SQL:

```sql
DELETE FROM books
WHERE id = ? AND version = ?;
```

If the row no longer exists or has a different version, the affected row count fails expectations.

Notes:

- `em.remove(book)` requires the object to be in an appropriate state (typically managed).
- `remove` can trigger cascades and graph lifecycle handling.
- Conflicts can appear immediately or at flush/commit depending on provider.
- Deleting via **bulk JPQL DELETE** or native SQL DELETE is a different mechanism without automatic per-entity `@Version` checks.

### Flawed expectation example

```java
try {
    em.remove(book);
    System.out.println("Delete succeeded");
} catch (OptimisticLockException ex) {
    ...
}
```

The log line “Delete succeeded” only means `remove` returned; it does not prove the transaction deleted the row and committed.

## 12. When can `lock(entity, OPTIMISTIC)` detect errors?

Besides the natural optimistic locking of updating/deleting versioned entities, JPA provides explicit optimistic lock modes:

```java
LockModeType.OPTIMISTIC
LockModeType.OPTIMISTIC_FORCE_INCREMENT
```

Example:

```java
Book book = em.find(Book.class, bookId);

em.lock(book, LockModeType.OPTIMISTIC);
```

With `OPTIMISTIC`, the provider verifies the version per optimistic locking semantics. **Verification may occur when calling `lock()` or be deferred until flush/commit**, depending on the provider.

Hence:

```java
em.lock(book, LockModeType.OPTIMISTIC);
// Did not throw here ≠ cannot throw at commit.
```

Do not confuse `OPTIMISTIC` with `PESSIMISTIC_READ`/`PESSIMISTIC_WRITE`:

- Optimistic locks rely primarily on version checks; they do not hold DB row locks for the entire transaction.
- Pessimistic locks use database locking and have their own timeout/lock-conflict errors.
- Choosing a lock mode is a decision about concurrency semantics, not a switch for “errors definitely appear early.”

### Unversioned entities

JPA defines rules on optimistic locking support for versioned vs. non-versioned entities per spec and provider. For portable, predictable behavior in this chapter, use valid `@Version` attributes; do not assume optimistic lock modes work identically on unversioned entities.

## 13. `OPTIMISTIC_FORCE_INCREMENT`: also performs a version increment

A use case protecting an aggregate even without directly editing its fields:

```java
Book book = em.find(Book.class, bookId);

em.lock(book, LockModeType.OPTIMISTIC_FORCE_INCREMENT);
```

This mode requests appropriate version checking and incrementing. When the increment SQL runs can be deferred—commonly until flush or commit—per provider/spec semantics.

Thus:

```java
em.lock(book, LockModeType.OPTIMISTIC_FORCE_INCREMENT);

// Java/DB version may not yet reflect the increment immediately.
// Do not rely on a specific version value right after lock() as a general contract.

em.flush(); // May trigger version check/increment and detect conflicts.
```

Domain aggregate example: an Order has child lines, and you want a transaction changing a child to conflict with another transaction editing Order. `OPTIMISTIC_FORCE_INCREMENT` on the Order root can advance the root version appropriately.

Still, tie this strategy to real aggregate design and transactions rather than picking it automatically for every read, as it increases contention and write SQL.

## 14. `find()` with `LockModeType` can detect conflicts

`EntityManager.find` has an overload accepting a lock mode:

```java
Book book = em.find(
    Book.class,
    bookId,
    LockModeType.OPTIMISTIC
);
```

When fetching the entity and requesting an optimistic lock, the provider must perform version verification under matching semantics. Errors can surface during fetch/lock or be deferred until flush/commit per contract.

Points to remember:

- `find(Book.class, id)` **without a lock mode** is an ordinary read; it is not an ongoing version check against concurrent transactions.
- `find(..., OPTIMISTIC)` expresses an optimistic lock requirement.
- Exception timing does not align with calling getters on `Book`.
- If `Book` is already managed, the provider can reuse the identity map yet must still honor the API's lock mode requirement.

When safeguarding a read-only workflow whose logic relies on consistency, an explicit lock mode is far more appropriate than expecting plain `find` to “know someone else modified it.”

## 15. Queries with `setLockMode(OPTIMISTIC)`

A typed query can specify:

```java
TypedQuery<Book> query = em.createQuery(
    "SELECT b FROM Book b WHERE b.id = :id",
    Book.class
);

query.setParameter("id", bookId);
query.setLockMode(LockModeType.OPTIMISTIC);

Book book = query.getSingleResult();
```

Depending on the provider, optimistic verification can occur during the query or later in the transaction.

Distinguish:

- `getSingleResult()` can throw `NoResultException` if no row exists.
- It can throw `NonUniqueResultException` if the query returns multiple rows.
- It can throw `OptimisticLockException` if version checking fails under lock-mode semantics.
- Other SQL/transaction errors can occur.

If `getSingleResult()` throws an exception, never infer it is an optimistic locking conflict solely from the method name. Inspect the exception type/cause.

### Do not put lock modes arbitrarily on scalar queries

Queries returning only aggregates/scalar values do not match entity locking semantics. `Query.setLockMode` has restrictions and can throw `IllegalStateException` or other exceptions when a query does not support lock modes or lacks a transaction.

Use optimistic locking when queries return versioned entities and the transaction context meets requirements.

## 16. `refresh()` and optimistic lock modes

Ordinary `refresh()`:

```java
em.refresh(book);
```

reloads managed entity state from the database. Yet calling `refresh` is normally not the primary recovery for a transaction that already hit an optimistic conflict, because the transaction may already be marked rollback-only.

JPA also has an overload accepting a lock mode:

```java
em.refresh(book, LockModeType.OPTIMISTIC);
```

When using an optimistic lock mode, the provider must enforce version-check semantics; exceptions can surface at verification time.

### Do not handle conflicts by “refresh then keep committing” in a failed transaction

Dangerous example:

```java
try {
    em.flush();
} catch (OptimisticLockException conflict) {
    em.refresh(book);
    em.getTransaction().commit(); // Not a safe pattern.
}
```

A transaction-scoped `OptimisticLockException` normally marks the transaction **rollback-only**. Never try to keep using the same transaction after a conflict was detected.

The lifecycle-safe approach is rolling back, ending the unit of work, and deciding whether to retry in a **new transaction/persistence context** or ask the user to resolve the conflict.

## 17. `getReference()` and lazy proxies do not guarantee immediate stale detection

`EntityManager.getReference(Book.class, id)` can return a reference/proxy without forcing the provider to read the full row immediately.

```java
Book ref = em.getReference(Book.class, bookId);

// May not have executed a full SELECT yet here.

String title = ref.getTitle();
```

Initializing the proxy can emit SQL or throw `EntityNotFoundException` if the row is missing, depending on provider and context.

Do not treat `getReference` as an optimistic version verification. If the app needs locking/checking, use an appropriate lock mode API or guard updates/deletes via `@Version`.

A “row missing when proxy initialized” error **does not equal** `OptimisticLockException`.

---

## 18. From setter to commit: error location table

| Operation | Can trigger version check? | Notes |
| --- | --- | --- |
| `book.rename(...)` | Usually **not at the setter** | Only dirties the managed object |
| `em.persist(newBook)` | Not a normal existing-row optimistic update | INSERT/constraint errors instead |
| `em.flush()` | **Yes** | Synchronizes updates/deletes and can check version |
| `em.getTransaction().commit()` | **Yes** | May run remaining flush/checks; exception may be wrapped |
| JPQL `getResultList()` | **Possibly** | Query may auto-flush pending changes |
| JPQL `getSingleResult()` | **Possibly** | Same; can also throw NoResult/NonUniqueResult |
| `getResultStream()`/traversal | **Possibly** | Provider decides execution/read/flush timing |
| Native `SELECT` execution | **Possibly** | Depends on flush mode and provider/native semantics |
| `em.merge(detached)` | **Immediately or later** | Stale detached version check may be deferred |
| `em.remove(managed)` | **Immediately or later** | Versioned DELETE normally checked when SQL runs |
| `em.lock(book, OPTIMISTIC)` | **Immediately or later** | Explicit optimistic verification |
| `em.lock(book, OPTIMISTIC_FORCE_INCREMENT)` | **Immediately or later** | Also increments version |
| `em.find(..., OPTIMISTIC)` | **Immediately or later** | Fetch with optimistic lock requirement |
| Query `setLockMode(OPTIMISTIC)` | **Immediately or later** | Follows query/entity semantics |
| Getters on managed `Book` | Usually no | Reads Java state; does not continuously refresh |
| Bulk JPQL/native UPDATE without version predicate | **Not automatically protected like managed updates** | Must design version checks manually if needed |
| `em.clear()` | Not a lock check | Detaches entire persistence context |
| `em.detach(book)` | Not a lock check | Detaches one entity; does not auto-flush |

This table lists points that **can** surface conflicts; it does not bind every Java call to one mandatory SQL statement across all providers.

## 19. Why did the earlier SELECT not necessarily detect the conflict?

A transaction can do:

```java
Book book = em.find(Book.class, 42L);

display(book.getTitle());

// Another transaction updates Book #42 and commits.

display(book.getTitle());
```

`Book` remains managed in a persistence context with an identity map. Getters are not queries and are not forced to check the DB version on every read. Calling `find(Book.class, 42L)` again in the same context can also return the same object without sending a new SELECT.

Only when this transaction modifies `Book` and flushes does the version check catch the conflict.

### So does optimistic locking block stale reads?

Not in the sense of “every read is always the latest.” Optimistic locking guards operations under versioned entity / explicit optimistic lock semantics. It does not replace:

- Database isolation levels.
- Refreshing when fresh data is needed.
- Snapshot consistency.
- Cache invalidation.
- Business rules computing from concurrent data.

If a business decision demands consistency verification on read-only access, an `OPTIMISTIC` lock mode or another suitable concurrency mechanism may be needed—not plain entity getters.

## 20. Complete timeline example with two `EntityManager`s

We create two independent `EntityManager`s representing two transactions.

```java
EntityManager emA = emf.createEntityManager();
EntityManager emB = emf.createEntityManager();

try {
    emA.getTransaction().begin();
    emB.getTransaction().begin();

    Book bookA = emA.find(Book.class, bookId);
    Book bookB = emB.find(Book.class, bookId);

    Long versionAtStart = bookB.getVersion();

    bookA.rename("Author A edit");

    emA.flush();
    emA.getTransaction().commit();

    bookB.rename("Author B edit");

    // Here B can still hold versionAtStart.
    // B will hit a conflict when version verification occurs:
    emB.flush();

    emB.getTransaction().commit();
} catch (RuntimeException ex) {
    if (emA.getTransaction().isActive()) {
        emA.getTransaction().rollback();
    }
    if (emB.getTransaction().isActive()) {
        emB.getTransaction().rollback();
    }
    throw ex;
} finally {
    emA.close();
    emB.close();
}
```

This snippet illustrates the conflict path: both A and B load the same version, A commits, and B attempts to write the old version.

**Do not treat this example as a portable test running cleanly on every database in every isolation mode while keeping transaction B open across A's commit**. In some databases/isolation levels, snapshots/locks or transaction serialization can alter wait behavior, causing lock timeouts/deadlocks/serialization errors instead of pure optimistic conflicts.

For a more deterministic test, create a `Book` **detached snapshot at an old version**, let a new transaction update/commit first, and then merge/update from the old version in another transaction; or coordinate two transactions using a test harness against the real database.

## 21. Database isolation differences: not every concurrency error is `OptimisticLockException`

Some databases use MVCC; some apply row-level locks or snapshot isolation. When two transactions update the same row concurrently:

- The second transaction may wait for the first transaction.
- The database may return a deadlock or serialization failure.
- The provider may detect version mismatch after the lock releases.
- A transaction may be rolled back by the DB engine before `WHERE version = ?` even evaluates.
- Drivers may wrap exceptions with SQLState/vendor codes.

Therefore an integration test asserting only:

```java
assertThrows(OptimisticLockException.class, () -> emB.flush());
```

can be too brittle without controlling transaction schedules and DB isolation. Clarify the test goal:

- Testing JPA optimistic locking on a specific provider.
- Testing end-to-end concurrency under production isolation.
- Testing retry / HTTP conflict translation.

All three are related, yet distinct.

## 22. An easily reproducible test pattern using an old detached version

Instead of holding two concurrent transactions open for long, model three stages:

1. Read `Book` in a transaction and close context, keeping detached `Book` version `V`.
2. Another transaction updates the same `Book` and commits version `V+1`.
3. A new transaction attempts to `merge()` detached `Book V`.

```java
private Book loadDetached(EntityManagerFactory emf, Long bookId) {
    EntityManager em = emf.createEntityManager();
    try {
        return em.find(Book.class, bookId);
    } finally {
        em.close();
    }
}
```

Setup:

```java
Book stale = loadDetached(emf, bookId);
stale.rename("Name from old copy");

EntityManager writer = emf.createEntityManager();
try {
    writer.getTransaction().begin();

    Book current = writer.find(Book.class, bookId);
    current.rename("New committed name");

    writer.getTransaction().commit();
} finally {
    writer.close();
}
```

Attempting to merge the old version:

```java
EntityManager retry = emf.createEntityManager();
try {
    retry.getTransaction().begin();

    Book managedCopy = retry.merge(stale);

    // Failure may occur right at merge, at flush,
    // or at commit depending on provider.
    retry.flush();

    retry.getTransaction().commit();
} catch (RuntimeException ex) {
    if (retry.getTransaction().isActive()) {
        retry.getTransaction().rollback();
    }
    throw ex;
} finally {
    retry.close();
}
```

Tests should catch failures across **the entire unit of work** rather than only around `merge()`, because JPA permits varying timing.

### An important limitation

When testing detached entities, ensure the instance is still a versioned entity with valid identity/version. If an object was manually built from JSON missing a version, behavior may be an invalid insert/merge or another issue rather than purely a stale-version conflict.

## 23. Testing conflicts regardless of whether they occur at `merge`, `flush`, or `commit`

One way to write the test:

```java
@Test
void staleDetachedBookIsRejectedWhenWriting() {
    Long bookId = seedBookAndCommit();

    Book stale = loadDetached(emf, bookId);
    stale.rename("Proposal from old version");

    updateTitleAndCommit(emf, bookId, "Someone else saved");

    EntityManager em = emf.createEntityManager();

    RuntimeException failure = assertThrows(
        RuntimeException.class,
        () -> {
            try {
                em.getTransaction().begin();

                em.merge(stale);
                em.flush();
                em.getTransaction().commit();
            } finally {
                if (em.getTransaction().isActive()) {
                    em.getTransaction().rollback();
                }
            }
        }
    );

    assertTrue(
        containsOptimisticFailure(failure),
        "Expected an optimistic-locking failure"
    );

    em.close();
}
```

`seedBookAndCommit`, `updateTitleAndCommit`, and `containsOptimisticFailure` are **test helpers to implement** in the project. The `containsOptimisticFailure` helper must inspect the exception chain/provider translation deliberately, not merely search for a substring in messages.

In this example, the error is caught across `merge`/`flush`/`commit`, though `em.close()` should sit in an outer `finally` in real tests to guarantee cleanup even if an assertion fails. A stricter lifecycle template opens `EntityManager` inside a full `try`/`finally`.

### Do not turn `assertThrows(RuntimeException.class)` into an overly broad test

A `NullPointerException` in a test is also a `RuntimeException`, yet proves nothing about optimistic locking. You must always **verify the cause/type** after catching, or catch the exact exception class when your provider/framework contract guarantees it.

## 24. Separate test: forcing early checking via `flush`

If you need to verify a conflict is detected before calling an external service or subsequent task, place `flush()` at a specific boundary.

Resource-local example:

```java
public void updateTitleAndValidateEarly(
        EntityManager em,
        Long id,
        String title) {

    Book book = em.find(Book.class, id);
    if (book == null) {
        throw new IllegalArgumentException("Book not found");
    }

    book.rename(title);

    em.flush(); // Intentionally trigger early sync and verification.
}
```

When `em` participates in a transaction, `flush` can detect a version mismatch before code invokes downstream work.

However:

- Flush is not the final commit.
- Commit can still fail due to deferred optimistic checks or other errors.
- If a change from another transaction happens **after flush yet before commit**, concurrency can still require handling at commit/serialization level.
- Avoid invoking irreversible external actions inside a transaction just because flush succeeded.

For side effects such as emails, payments, or message publishing, consider a **transactional outbox** or coordination model emitting side effects only after commit succeeds, rather than treating flush success as license to perform un-rollbackable actions.

## 25. Separate test: error surfacing at a query

Illustrative test:

```java
em.getTransaction().begin();

Book book = em.find(Book.class, bookId);

// Assume another transaction committed changes
// after this Book was loaded.

book.rename("Renamed via stale copy");

List<Book> results = em.createQuery(
    "SELECT b FROM Book b WHERE b.title = :title",
    Book.class
).setParameter("title", "Renamed via stale copy")
 .getResultList(); // Can auto-flush and detect conflict.
```

**Do not rigidly assert that `getResultList` must throw `OptimisticLockException` on every provider**. To verify query-triggered flushes:

1. Use `AUTO`.
2. Ensure the context joins an active transaction.
3. Prepare a stale entity with a pending change affecting the query.
4. Enable SQL logging.
5. Observe UPDATE/SELECT ordering and exceptions.
6. Check provider-specific behavior/version.

When testing portable business behavior, catch conflicts at the **overall transaction boundary**, without depending on whether the query or commit throws.

---

## 26. Flush happens across multiple entities

Suppose a transaction updates three entities:

```java
Book bookA = em.find(Book.class, idA);
Book bookB = em.find(Book.class, idB);
Book bookC = em.find(Book.class, idC);

bookA.rename("Name A");
bookB.rename("Name B");
bookC.rename("Name C");

em.flush();
```

If `Book B` is stale, the exception is thrown at `flush()`. Yet the stack trace may point only to `flush`, not telling you which exact setter caused the version mismatch.

SQL logs can show:

```text
UPDATE books ... WHERE id=A AND version=...
UPDATE books ... WHERE id=B AND version=...
-- B affects 0 rows
OptimisticLockException
```

Here the transaction already sent SQL for A before failing on B. Those SQL statements still belong to the transaction and must be rolled back when the unit of work fails.

**Never assume an exception at flush relates only to the most recently modified entity in code.** Inspect all pending state in the persistence context.

## 27. JDBC batching can shift when the error surfaces

With Hibernate/JDBC batch updates, the provider can group multiple SQL statements. Version-check/row-count failures may be detected only when the batch is sent and processed:

```text
Book A dirty
Book B dirty
Book C dirty
     │
     ▼
flush → batch UPDATE statements
     │
     ▼
executeBatch()
     │
     ▼
detect one Book's UPDATE mismatched version
     │
     ▼
OptimisticLockException or wrapper
```

Consequences:

- The failing Java line can be `flush()` or `commit()`.
- Driver/provider error chains may mention batch execution.
- SQL logs for a batch do not always separate individual statements as clearly as unbatched execution.
- Batch execution errors can also be constraint or driver errors, not always optimistic lock conflicts.

If debugging is hard, use provider-appropriate SQL/batch diagnostics in tests. Do not permanently disable batching just to “fix” a genuine optimistic conflict.

## 28. Concurrency between parent and child entities

Suppose `PurchaseOrder` has multiple `OrderLine`s. If two transactions edit **different lines**, does optimistic locking on the Order root catch a conflict?

Not necessarily.

`@Version` on Order typically protects updates/deletes of the **Order row** per semantics and explicit force increments. Modifying an `OrderLine` row may not increment Order's version unless mapping/provider/application design enforces it.

Example:

```java
OrderLine line = em.find(OrderLine.class, lineId);
line.changeQuantity(5);
```

If `OrderLine` has its own `@Version`, conflicts on that line itself can be caught on flush/commit of the line.

However, if a business invariant spans the whole aggregate (such as total quantity not exceeding a limit), define the lock/version boundary at the aggregate root or apply another control mechanism.

### When to force-increment the root?

A service can do:

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId
);

em.lock(order, LockModeType.OPTIMISTIC_FORCE_INCREMENT);

// Then edit related lines in the same transaction.
```

The goal is forcing Order's version to change whenever a workflow edits the aggregate; still, increment/check timing can defer until flush/commit. Test on your exact mapping/provider and avoid assuming every child edit auto-increments root version.

## 29. Bulk JPQL UPDATE/DELETE does not track version like managed updates

This is a critical exception to “the entity has `@Version`, so every update is protected.”

```java
int count = em.createQuery(
    "UPDATE Book b " +
    "SET b.price = :price " +
    "WHERE b.id = :id"
).setParameter("price", new BigDecimal("200000"))
 .setParameter("id", bookId)
 .executeUpdate();
```

Bulk JPQL DML generally bypasses automatic optimistic locking/version increments unlike dirty-checking individual managed entities. Without a version check/increment in the statement, the caller can accidentally overwrite a row from stale state without ever seeing `OptimisticLockException`.

Likewise:

```java
em.createQuery(
    "DELETE FROM Book b WHERE b.id = :id"
).setParameter("id", bookId)
 .executeUpdate();
```

is not equivalent to `em.remove(bookManaged)` in lifecycle or optimistic locking.

### When version checks are needed in bulk DML

You can build a condition:

```java
int updated = em.createQuery(
    "UPDATE Book b " +
    "SET b.price = :price, b.version = b.version + 1 " +
    "WHERE b.id = :id AND b.version = :expected"
).setParameter("price", newPrice)
 .setParameter("id", bookId)
 .setParameter("expected", expectedVersion)
 .executeUpdate();

if (updated != 1) {
    throw new OptimisticLockException(
        "Book was changed or deleted"
    );
}
```

This is an example of **application-managed versioning via bulk query**. Verify version type, provider support for arithmetic in updates, and transaction/row-count semantics. It does not make the provider synchronize managed `Book` instances already sitting in the persistence context.

Importantly: the exception inside `if (updated != 1)` is **thrown explicitly by the application**; it is not the provider automatically detecting optimistic locking via `@Version` on that bulk DML statement.

## 30. Native SQL UPDATE can also bypass `@Version`

Example:

```java
em.createNativeQuery(
    "UPDATE books SET title = ? WHERE id = ?"
).setParameter(1, "New name")
 .setParameter(2, bookId)
 .executeUpdate();
```

This SQL neither checks `version` nor increments it. Therefore:

- It can overwrite data committed by another transaction.
- Managed `Book` instances in the persistence context can become stale.
- Subsequent versioned managed updates may fail to notice the change if native SQL did not bump version.
- There is no automatic `OptimisticLockException` from this native UPDATE.

For optimistic locking in SQL:

```sql
UPDATE books
SET title = ?, version = version + 1
WHERE id = ? AND version = ?;
```

and inspect the affected row count. After native updates, consider `refresh`/`clear`/a new context per business rules to avoid stale state. Never mix native DML and managed entity dirty checking on the same row without a clear strategy.

## 31. Is an optimistic locking error always “someone else edited it”?

Usually another transaction or out-of-context operation modified/deleted the row so the version no longer matched. Yet other causes can also manifest as stale-state/version mismatches:

- A DB trigger modifying the `version` column.
- A JDBC job or another application modifying version inconsistently.
- `@Version` mapped to the wrong column/type.
- Application code manually setting the entity's version.
- The row being deleted while the transaction was working.
- Bulk SQL updating version without refreshing the persistence context.
- Provider receiving an unexpected affected-row count due to mapping/DB behavior.
- Unisolated test fixtures where another transaction mutated shared data.

Hence do not always display “User X just edited this record” unless auditing proves it. A more accurate message is:

> “The data changed or is no longer valid for the version you were editing. Please reload and retry on the latest data.”

Technical failures should be logged controllably to trace root causes without exposing SQL exceptions or stack traces to end users.

## 32. Optimistic locking vs. pessimistic locking: different error types too

Pessimistic locking:

```java
Book book = em.find(
    Book.class,
    bookId,
    LockModeType.PESSIMISTIC_WRITE
);
```

can request a DB row lock and cause:

- `PessimisticLockException`.
- `LockTimeoutException`.
- Driver lock timeout / deadlock exceptions.
- Transaction-related `PersistenceException`.

Optimistic locking:

```java
Book book = em.find(
    Book.class,
    bookId,
    LockModeType.OPTIMISTIC
);
```

relies primarily on version verification and can throw `OptimisticLockException` when version checking fails.

A DB-isolation serialization failure **does not automatically equal** JPA `OptimisticLockException`, even though both stem from concurrency. To handle retries/user feedback properly, classify by the provider/transaction manager cause.

## 33. Once `OptimisticLockException` occurs, the transaction usually cannot continue

This is a foundational handling rule.

Incorrect example:

```java
try {
    em.flush();
} catch (OptimisticLockException ex) {
    book.rename("Pick another name");
    em.flush(); // Trying to salvage the same transaction.
}
```

In JPA, `OptimisticLockException` normally marks the current transaction rollback-only. Editing the entity and flushing again in that transaction is not a safe recovery strategy.

What to do instead:

1. Stop the current unit of work.
2. Let the transaction manager roll back or explicitly roll back as appropriate.
3. Close/end the failed attempt's persistence context.
4. Treat the conflict as a business outcome to handle.
5. If retrying is valid, start a **new transaction and `EntityManager`/persistence context**.
6. Reload the fresh version and re-apply business intent after verifying invariants.
7. Never auto-merge the stale graph during retry.

### Resource-local template

```java
EntityManager em = emf.createEntityManager();

try {
    em.getTransaction().begin();

    Book book = em.find(Book.class, id);
    book.rename(newTitle);

    em.getTransaction().commit();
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
```

A broad `catch` ensures rollback/cleanup for the failed transaction. Classifying optimistic conflicts can occur at the service boundary or exception translator after inspecting the cause chain.

## 34. Do not blindly retry every optimistic conflict

Some tasks can be retried safely, such as incrementing a counter independently of its absolute value if the calculation re-runs from fresh state and business rules allow it.

However, an update intending:

> “Change price from 100,000 to 110,000 because I just saw 100,000”

should not automatically write 110,000 after someone else changed the price to 200,000. Blind retries can overwrite another person's newer decision.

Classification:

| Use case | Post-conflict strategy |
| --- | --- |
| User editing a form | Return conflict, load new version, allow deliberate compare/merge |
| Incrementing counter per business rule | Can retry command in a new transaction, bounded attempts |
| Idempotent job | Can retry after backoff if invariants still hold |
| Payment / external side effect | Must address idempotency and transaction/outbox; do not blind-retry |
| Conditional state transition | Reload state and re-verify valid transition |
| Bulk update without version check | No automatic `OptimisticLockException`; design conditional update separately |

**Retries must re-run logic on fresh data**, not merely repeat `em.flush()` on a stale entity.

## 35. Bounded retry template with a new transaction

Idea for a self-contained, policy-idempotent command:

```java
public void renameWithRetry(
        EntityManagerFactory emf,
        Long bookId,
        String desiredTitle,
        int maxAttempts) {

    if (maxAttempts < 1) {
        throw new IllegalArgumentException("maxAttempts must be positive");
    }

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        EntityManager em = emf.createEntityManager();

        try {
            em.getTransaction().begin();

            Book current = em.find(Book.class, bookId);
            if (current == null) {
                throw new IllegalArgumentException("Book not found");
            }

            // Business rules must allow re-applying desiredTitle
            // onto the new version. Otherwise, return conflict to client.
            current.rename(desiredTitle);

            em.getTransaction().commit();
            return;
        } catch (RuntimeException failure) {
            if (em.getTransaction().isActive()) {
                em.getTransaction().rollback();
            }

            if (!isOptimisticFailure(failure) ||
                attempt == maxAttempts) {
                throw failure;
            }
        } finally {
            em.close();
        }
    }
}
```

`isOptimisticFailure` is an application helper recognizing exceptions/causes for your provider; it is not a standard JPA method.

This snippet illustrates the key point: **each retry uses a new `EntityManager` and transaction**. Production code needs appropriate backoff/jitter, logging, idempotency, authorization, and explicit business decisions. Never use retries for commands where re-applying onto fresh state could cause data loss.

## 36. Spring `@Transactional` and exception timing

In Spring:

```java
@Service
public class BookService {

    private final BookRepository repository;

    public BookService(BookRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void renameBook(Long id, String title) {
        Book book = repository.findById(id)
            .orElseThrow();

        book.rename(title);

        // No explicit flush called.
        // Commit is normally executed by the transaction interceptor
        // after the method body finishes.
    }
}
```

With `@Transactional` applied via a Spring proxy, commit normally runs **after the method body returns** inside the transaction interceptor.

Therefore catching inside the method:

```java
@Transactional
public void renameBook(Long id, String title) {
    try {
        Book book = repository.findById(id).orElseThrow();
        book.rename(title);
    } catch (OptimisticLockException ex) {
        handleConflict(ex);
    }
}
```

can **miss conflicts occurring when the transaction interceptor commits outside the method body**.

### Where to handle in Spring

- At the service caller layer (outside the transaction boundary).
- In a web exception handler such as `@ControllerAdvice`.
- Via Spring exception translation / transaction manager exception chains.
- Or calling `EntityManager.flush()` inside the method for early detection, while still handling commit failures at the boundary.

Besides JPA's `OptimisticLockException`, Spring can translate errors into `ObjectOptimisticLockingFailureException` or another `OptimisticLockingFailureException` subclass. Do not assume all errors arrive at controllers as a single raw JPA exception class.

### Spring Data JPA `save()`

`repository.save(book)` does not guarantee all write SQL/version checks have completed. When the entity is managed, calling `save` may be unnecessary for dirty checking; for detached entities, Spring Data may call `merge` per entity state strategy.

`saveAndFlush` requests an earlier flush in some use cases, yet **does not commit the transaction in place of the transaction manager**.

## 37. Why misplaced `try`/`catch` blocks easily miss errors

Consider:

```java
@Transactional
public void update(Long id, String title) {
    try {
        Book book = em.find(Book.class, id);
        book.rename(title);
        log.info("Update succeeded");
    } catch (OptimisticLockException e) {
        log.warn("Conflict");
    }
}
```

Two design flaws:

1. **Logging success before commit**, when dirty updates may not even have been sent to the DB yet.
2. Catching inside the body can miss optimistic conflicts raised only when Spring commits.

Better:

- Log “update requested” while inside the transaction.
- Log “committed successfully” at a post-transaction-completion layer if needed.
- Place error mapping at the transaction/API boundary.
- For side effects, use after-commit events or an appropriate transactional outbox.
- Never swallow exceptions inside a transaction marked rollback-only.

An exception handler can return HTTP `409 Conflict` once a genuine concurrency conflict is confirmed, yet **must not map every `PersistenceException` blindly to `409`**.

## 38. Distinguishing version conflicts from missing-record errors

Suppose `Book #42` was deleted.

```java
Book book = em.find(Book.class, 42L);
```

If no row is found, `find` normally returns `null`. This is a “not found” case, not automatically an optimistic conflict.

However, if:

1. A transaction loads `Book #42` version 5.
2. Another transaction deletes `Book #42` and commits.
3. The first transaction tries to update/remove managed `Book #42`.

then the version-checked UPDATE/DELETE affects 0 rows and the provider throws `OptimisticLockException` or a matching stale-state failure.

The distinction is that **the unit of work held a prior version and tried to apply changes based on it**.

For HTTP APIs:

- GET on a nonexistent ID → usually `404` per design.
- PUT/DELETE with an old expected version → possibly `409`/`412` per contract.
- Record deleted between read and write → possibly a conflict, not necessarily just `404`.

Applications need consistent error rules that never leak out-of-scope details.

## 39. Not all concurrent updates conflict

Suppose Transaction A renames `Book #42` while Transaction B renames `Book #43`. Two different rows do not necessarily cause an optimistic conflict.

If A and B both update `Book #42`, yet B begins **after A already committed and loads the new version**, B can update successfully.

If `Book` lacks `@Version`, the provider can execute UPDATE without detecting lost updates through standard version-column mechanics. Some DB isolations or provider strategies may block differently, yet do not call that `@Version` protection.

If both transactions only read `Book #42` without requesting a special optimistic lock mode, no exception is guaranteed even if data changes while they read.

Therefore, verify **same persistent identity? same old version? any version-checked operation?** before predicting a conflict.

## 40. Can a conflict happen even when the app only reads?

Yes, if the application **requests an optimistic lock check** on a versioned entity even without modifying fields.

Example:

```java
em.getTransaction().begin();

Book book = em.find(Book.class, id);
em.lock(book, LockModeType.OPTIMISTIC);

// Application does not mutate Book.
// Another transaction may modify Book and commit.

em.getTransaction().commit(); // Version verification can detect conflict.
```

This is the purpose of an `OPTIMISTIC` lock for workflows needing assurance that an object was not modified during a critical window under spec/transaction semantics.

However:

- Ordinary SELECTs do not request such checks automatically.
- Database isolation and snapshot/lock scheduling can affect conflict visibility.
- The provider may perform version verification at a different point.
- An active transaction and valid entity/version mapping are required.

With `OPTIMISTIC_FORCE_INCREMENT`, even without editing fields, the provider also requires incrementing the version, which can trigger an UPDATE and conflict.

---

## 41. Why an exception does not mean earlier changes committed

Suppose a transaction is flushing three Books:

```text
UPDATE Book A → SQL succeeds
UPDATE Book B → SQL succeeds
UPDATE Book C → version mismatch → exception
```

The UPDATEs for A and B may have executed in the DB within the **same transaction**, yet when the optimistic conflict forces transaction rollback, those changes are undone once rollback succeeds.

Never read an SQL log showing “UPDATE A” as meaning A was committed.

Distinguish:

- **Statement executed:** DB ran the SQL within the transaction.
- **Flush succeeded:** provider synced some or all pending changes during that flush pass.
- **Commit succeeded:** transaction was durably confirmed.
- **Rollback succeeded:** transaction changes are undone in the DB; Java object setters are not automatically undone.

After rollback, managed/detached objects may still hold heap state that the DB rejected. Never reuse the old graph as “saved” results.

## 42. Should you use `em.refresh()` after `OptimisticLockException`?

If the goal is showing the user fresh data, business logic must re-read from the DB. Still, never call `refresh()` and try to edit/commit inside the failed transaction.

A suitable workflow:

```text
Transaction A update fails
          │
          ▼
Roll back A
          │
          ▼
Close/end persistence context A
          │
          ▼
New transaction/context B
          │
          ▼
Load new Book version
          │
          ▼
Compare with user command
          │
          ├─ Safe to re-apply → controlled retry
          └─ Needs user decision → return conflict + current data
```

If another transaction is still modifying the row, context B might see another version during retry; always rely on versioning/transaction semantics for the fresh write.

Never treat the exception as “just `refresh` is enough.” It signals the original workflow is no longer valid under the concurrency policy.

## 43. Preparing deterministic integration tests

To verify conflict-detection timing, prepare:

- A test `EntityManagerFactory`.
- A `Book` inserted and **committed**.
- Two independent persistence contexts.
- A stale copy or a transaction reading an old version.
- Another transaction updating and committing.
- An update/merge/lock operation on the stale copy.
- Verification of rollback and post-conflict DB state.
- SQL logging when pinpointing exact emission timing.

### Never use one `EntityManager` for both “users”

Incorrect:

```java
Book a = em.find(Book.class, id);
Book b = em.find(Book.class, id);
```

Within one context, `a` and `b` normally refer to the exact same managed instance. There are no two competing snapshots; this test fails to simulate two transactions as intended.

### Do not reuse a fixture managed since seeding

If you `persist` Book in the same `EntityManager` and reuse it for A/B, the identity map or pending inserts can skew the test. Seed and commit, close the context, and then run the concurrency scenario.

## 44. Resource-local transaction helper

A helper to start a new transaction/context per unit:

```java
public final class Transactions {

    private final EntityManagerFactory emf;

    public Transactions(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public <T> T call(Function<EntityManager, T> work) {
        EntityManager em = emf.createEntityManager();

        try {
            em.getTransaction().begin();

            T result = work.apply(em);

            em.getTransaction().commit();
            return result;
        } catch (RuntimeException ex) {
            if (em.getTransaction().isActive()) {
                try {
                    em.getTransaction().rollback();
                } catch (RuntimeException rollbackFailure) {
                    ex.addSuppressed(rollbackFailure);
                }
            }
            throw ex;
        } finally {
            em.close();
        }
    }
}
```

The helper uses `java.util.function.Function` and resource-local transactions. With JTA/Spring `@Transactional`, the transaction manager handles commit/rollback rather than manual `em.getTransaction()`.

The JUnit examples below assume a helper seeding `Book` and returning an existing ID. Production projects should use isolated unique fixtures per test to avoid shared database state when running in parallel.

## 45. Integration test: single uncontended update succeeds

Before testing conflicts, prove the `@Version` mapping works when uncontended.

```java
@Test
void singleUpdateIncrementsVersion() {
    Long id = seedBookAndCommit();

    Long before = transactions.call(em -> {
        Book book = em.find(Book.class, id);
        return book.getVersion();
    });

    transactions.call(em -> {
        Book book = em.find(Book.class, id);
        book.rename("New name");
        return null;
    });

    Long after = transactions.call(em -> {
        Book book = em.find(Book.class, id);
        return book.getVersion();
    });

    assertNotNull(before);
    assertNotNull(after);
    assertTrue(after > before);
}
```

Illustrative test with numeric `Long` versions. Not all providers/version strategies require incrementing by exactly one unit in every mapping. For timestamp versions, adjust assertions accordingly.

Goal: avoid confusing **a broken `@Version` mapping** with exception-timing behavior.

## 46. Integration test: stale detached merge must be rejected

A test can wrap the entire potentially throwing operation:

```java
@Test
void staleDetachedMergeFailsBeforeOrAtCommit() {
    Long id = seedBookAndCommit();

    Book stale = loadDetachedBook(id);
    Long oldVersion = stale.getVersion();

    transactions.call(em -> {
        Book current = em.find(Book.class, id);
        current.rename("Someone else saved");
        return null;
    });

    assertEquals(oldVersion, stale.getVersion());

    RuntimeException conflict = assertThrows(
        RuntimeException.class,
        () -> transactions.call(em -> {
            em.merge(stale);
            em.flush();
            return null;
        })
    );

    assertTrue(isOptimisticFailure(conflict));
}
```

This test accepts failures at `merge`, `flush`, or the helper's `commit`, provided an optimistic failure is identified in the exception chain.

### Should you assert the exact exception class?

If a project is bound to one fixed provider and transaction manager, asserting that stack's exact contract is possible. Yet in portable JPA documentation, errors wrapped at commit must be anticipated.

Do not rely on exact failure timing **merely because** one H2/Hibernate test happened to throw at `merge`. Version and transaction semantics must survive switching providers.

## 47. Integration test: final committed data is not overwritten

After Transaction B fails, verify `Book` still retains Transaction A's change:

```java
Book latest = loadDetachedBook(id);

assertEquals("Someone else saved", latest.getTitle());
```

If using a shared second-level cache, account for caching or verify the DB via JDBC/fresh `EntityManager` per test goals. Never inspect the stale `Book` left in the failed transaction's `EntityManager` to verify DB state after rollback.

A thorough test asserts:

- Winner commits successfully.
- Loser receives the proper optimistic conflict type.
- Loser transaction rolls back.
- DB `Book` was not altered by the stale update.
- Version changed from the winner's update.
- No side effects were treated as committed before loser's commit.

## 48. Integration test: conflict at explicit flush

To check throwing at `flush()` for a specific provider:

```java
@Test
void staleManagedUpdateMayFailAtFlush() {
    Long id = seedBookAndCommit();

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        Book stale = em.find(Book.class, id);
        Long expected = stale.getVersion();

        // Another helper updates and commits Book in an
        // independent EntityManager/transaction.
        updateWithOtherTransaction(id);

        stale.rename("Stale update");

        // With a matching provider/DB, version mismatch
        // may be detected right here.
        assertThrows(
            OptimisticLockException.class,
            () -> em.flush()
        );
    } finally {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
        em.close();
    }
}
```

This is a **provider-specific timing test**. Under different DB isolations or transaction schedules, you may receive a lock/serialization exception or see verification deferred to commit. Do not treat this test as a mandatory contract for every JPA implementation.

For more portable tests, wrap the whole unit of work and check for optimistic conflict, like the stale detached merge test above.

## 49. Integration test: explicit optimistic lock

If the application uses:

```java
em.lock(book, LockModeType.OPTIMISTIC);
```

the test should verify:

1. Transaction A loads `Book` version `V`.
2. Transaction B edits and commits version `V+1` under permissive transaction isolation.
3. A requests/requested an optimistic lock.
4. Any verification failure at `lock`, `flush`, or `commit` is caught at the transaction boundary.
5. A rolls back without emitting success side effects.

Do not assert that the provider **always** throws immediately inside `lock`. In JPA, optimistic verification can be deferred.

A separate test for `OPTIMISTIC_FORCE_INCREMENT` should assert that version changed after the lock-holding transaction commits successfully, without relying on reading version right after `lock` before flush.

## 50. Executing `getResultStream()` does not make optimistic conflicts vanish

When using:

```java
try (Stream<Book> books = em.createQuery(
        "SELECT b FROM Book b WHERE b.price > :minPrice",
        Book.class
    ).setParameter("minPrice", new BigDecimal("100000"))
     .getResultStream()) {

    books.forEach(this::process);
}
```

the query still obeys flush mode and transaction semantics. A provider may need to flush pending changes before executing or traversing the stream. If another dirty entity in the context is stale, a conflict can surface:

- When calling `getResultStream()`.
- When starting the terminal operation.
- While the provider reads data.
- When closing the stream or completing the transaction, depending on implementation.

Still, **`Stream` does not guarantee true JDBC cursor streaming**, and execution timing can vary. Never guard optimistic conflict handling solely around `getResultStream` assuming traversal cannot fail.

Always close streams potentially holding JDBC resources with `try-with-resources`, and manage transaction/context lifetime across consumption.

## 51. Diagnostic table: does where the error is thrown pinpoint the root cause?

| Where exception appears | Likely cause to check | Verification approach |
| --- | --- | --- |
| `em.merge(detached)` | Stale detached version, early provider check | Compare detached version vs. DB/managed |
| `em.flush()` | Version-checked update/delete failed | SQL UPDATE/DELETE with version predicate |
| `commit()` | Deferred flush/check or transaction failure | Exception chain, transaction status |
| JPQL SELECT `getResultList()` | Auto-flush of pending dirty entity | SQL UPDATE before SELECT, flush mode |
| Native SELECT | Provider-native auto-flush strategy | `EntityManager`/Session API, hints, SQL logs |
| `em.lock(OPTIMISTIC)` | Explicit verification | Lock mode, transaction, version |
| `find(..., OPTIMISTIC)` | Load with optimistic requirement | Query/lock semantics and timing |
| `remove()` or flush after remove | Versioned DELETE failed | DELETE row count / version |
| Spring Data `saveAndFlush` | Proactive flush in repository | Spring exception translation |
| Spring service caller | Commit occurred after method body | Transaction interceptor exception |
| JDBC batch execution | One statement in batch is stale | Batch diagnostics, version columns |
| Row-count mismatch in native/bulk DML | Possible manual application check | SQL `WHERE version`, affected rows |
| Getter after another transaction updated | Usually not a checkpoint | First-level cache and managed state |

**Stack traces only show where the provider detected or propagated the error**, not necessarily the first line of code that made state stale.

## 52. A typical production event sequence

REST API updating `Book`:

```text
GET /books/42
    ↓
Client receives version=5
    ↓
Client edits form for several minutes
    ↓
Another client updates Book → version=6
    ↓
PUT /books/42 sends expectedVersion=5
    ↓
Service begins transaction
    ↓
Service finds current Book (version=6)
    ↓
Detects version mismatch early via business check
    or tries merging detached entity version 5
    ↓
JPA version verification at merge/flush/commit
    ↓
Optimistic conflict
    ↓
Rollback + close persistence context
    ↓
HTTP response: conflict per API contract
```

There are **two verification layers**:

1. Application-level expected-version checks from command/DTO can proactively report conflicts early before setters run.
2. JPA `@Version` checks at flush/commit prevent races between the business check and the DB write.

If the server already loaded version 6 and simply updates title **without checking `expectedVersion` 5 from the client**, the request can legitimately overwrite someone else's choice from the perspective of the freshly loaded version 6. Thus `@Version` does not solve **stale client intent** unless client version/tokens are part of the concurrency policy.

## 53. DTO version is a token, not management authorization

Response DTO:

```java
public record BookDetail(
    Long id,
    String title,
    BigDecimal price,
    Long version
) {}
```

Command:

```java
public record RenameBookCommand(
    String newTitle,
    Long expectedVersion
) {}
```

Inside the transaction:

```java
Book current = em.find(Book.class, bookId);

if (current == null) {
    throw new NotFoundException("Book not found");
}

if (!Objects.equals(
        current.getVersion(),
        command.expectedVersion())) {
    throw new OptimisticLockException(
        "Client was based on an old version"
    );
}

current.rename(command.newTitle());
```

Here the application proactively throws `OptimisticLockException` early when spotting an old token. That is a **business-level precondition check**, distinct from the JPA provider throwing when an SQL version check fails.

Keep in mind:

- JPA `@Version` must still protect the DB update to stop races after comparison.
- Authorization/tenant validation must execute in the proper scope.
- Never allow clients to set a managed entity's version directly.
- DTOs are not entities; `em.merge(dto)` does not apply.
- HTTP `ETag`/`If-Match` or `409`/`412` can be used per API contract.

If the use case returns HTTP `412 Precondition Failed` on `If-Match` mismatch, distinguish it from `409 Conflict` for transaction-level collisions per API design.

## 54. Handling with Spring and exception translation

In a Spring Data JPA/Hibernate application:

```java
@Transactional
public void rename(Long id, RenameBookCommand command) {
    Book book = repository.findById(id).orElseThrow();

    checkExpectedVersion(book, command.expectedVersion());

    book.rename(command.newTitle());
}
```

Failures can surface:

- Right inside `checkExpectedVersion` if detected early by the application.
- Inside repository flush if calling `saveAndFlush` or `EntityManager.flush()`.
- When Spring's transaction interceptor commits after the method body.
- In an earlier query triggering auto-flush.
- Inside the Hibernate provider stack and then translated by Spring into `OptimisticLockingFailureException`/subtypes.

Hence place an **error boundary** outside the transaction to standardize API errors.

Conceptual example:

```java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(OptimisticLockingFailureException.class)
    ResponseEntity<ApiError> onOptimisticConflict(
            OptimisticLockingFailureException ex) {

        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ApiError(
                "CONFLICT",
                "Data has changed. Please reload."
            ));
    }
}
```

Spring classes and `ApiError` require project-specific imports/definitions; these are not standard JPA APIs. A production handler may also need to cover untranslated JPA `OptimisticLockException` and wrapped causes per transaction manager.

**Never include provider exception names, SQL statements, or stack traces in HTTP responses**, as that can leak internal system details.

## 55. Checklist before concluding when an error occurs

1. Does the entity have a valid `@Version` attribute?
2. Which field holds the version and what type is it?
3. Did another transaction commit an update or delete?
4. Do both operations share the same persistent identity?
5. Is the entity in the current transaction managed or detached?
6. If detached, was the version preserved accurately from the initial read?
7. Is `merge()` being called, and at which step does the provider verify version?
8. Was persistent state mutated so the entity became dirty?
9. Was `flush()` called explicitly?
10. Without flush, where does the transaction manager commit?
11. Does any intermediate JPQL/Criteria/native query trigger auto-flush?
12. Is the context/query flush mode `AUTO` or `COMMIT`?
13. Is explicit `OPTIMISTIC` or `OPTIMISTIC_FORCE_INCREMENT` used?
14. Are `Query.setLockMode(...)` or `find(..., lockMode)` used?
15. Is there truly an SQL `UPDATE/DELETE ... WHERE version = ?`?
16. Does bulk JPQL or native SQL bypass versioning?
17. Is JDBC batching masking the failing statement location?
18. Is the exception thrown directly or wrapped in `RollbackException`/Spring exceptions?
19. Is it a genuine optimistic failure or a serialization/deadlock/constraint failure?
20. When the error occurs, is the transaction rollback-only?
21. Does code accidentally catch and continue flushing/committing?
22. Do retries run in a **new transaction/context**?
23. Do retries re-apply business rules onto the fresh state?
24. Do HTTP requests carry expected versions/ETags to prevent stale client intent?
25. Are “success” logs or side effects emitted prior to commit?
26. Do tests use two truly independent persistence contexts?
27. Was the fixture seeded and committed before starting the concurrency scenario?
28. Do tests verify final DB state using a fresh context?
29. Are tests running on production-equivalent database/isolation/provider?
30. Are you distinguishing **where the error is detected** from **when data became stale**?

This checklist is valuable when debugging failures that appear only under high load, when adding a query to a service, when changing providers, or when converting an entity update to bulk SQL.

## 56. Practice exercises

### Exercise 1: Is a setter the throw site?

```java
Book book = em.find(Book.class, id);
book.rename("New name");
```

**Question:** If `Book` was already modified by another transaction, must `rename` throw `OptimisticLockException`?

**Answer:** No. Setters normally only mutate Java state; errors usually surface when the provider checks version at flush/commit or related lock/merge operations.

### Exercise 2: Failure at SELECT

```java
book.rename("New name");

List<Book> books = em.createQuery(
    "SELECT b FROM Book b WHERE b.title = :title",
    Book.class
).setParameter("title", "New name")
 .getResultList();
```

**Question:** Why can the exception appear at `getResultList()`?

**Answer:** `AUTO` queries can trigger flushing pending updates before SELECT; version checking fails on UPDATE and the exception surfaces at query execution.

### Exercise 3: Not calling `flush`

```java
book.rename("New name");
em.getTransaction().commit();
```

**Question:** Where can the exception appear?

**Answer:** During commit, when the provider synchronizes/checks versions. It may be wrapped inside `RollbackException` or a transaction manager wrapper.

### Exercise 4: Merging detached

Detached `Book` is version 3; database `Book` is version 4.

**Question:** Is `em.merge(detached)` guaranteed to throw immediately?

**Answer:** No. JPA providers may check version at merge, flush, or commit. Catch errors at the unit-of-work boundary.

### Exercise 5: Explicit lock

```java
em.lock(book, LockModeType.OPTIMISTIC);
```

**Question:** If it does not throw right away, does that mean version cannot conflict at commit?

**Answer:** No. Optimistic verification can be deferred.

### Exercise 6: Force increment

Call `em.lock(book, OPTIMISTIC_FORCE_INCREMENT)` then read `book.getVersion()` immediately.

**Question:** Is the version guaranteed to have incremented in the object/DB already?

**Answer:** Do not rely on exact increment timing right after `lock`. Check after flush/commit per provider/transaction semantics.

### Exercise 7: Bulk JPQL UPDATE

```java
UPDATE Book b SET b.price = :price WHERE b.id = :id
```

**Question:** Does `@Version` on `Book` automatically protect this bulk UPDATE?

**Answer:** Not like dirty-checked managed entity updates. Add an intentional version predicate/increment and check row count if optimistic semantics are desired.

### Exercise 8: Native SQL

```sql
UPDATE books SET title = ? WHERE id = ?;
```

**Question:** Does it have version checking?

**Answer:** Not unless the query adds `AND version = ?` or a dedicated DB mechanism. Native DML does not automatically inherit JPA version handling.

### Exercise 9: Spring transactional method

A `@Transactional` method updates title and returns without calling `flush`.

**Question:** Does a `try`/`catch` inside the method body reliably catch commit conflicts?

**Answer:** No. Spring's transaction interceptor can commit after the method body returns. Handle at a boundary outside the transaction.

### Exercise 10: Rollback

`flush` throws `OptimisticLockException`; code catches it, calls `refresh`, and continues committing.

**Question:** Is this valid?

**Answer:** No. The transaction is typically rollback-only; roll back and use a new context/transaction.

### Exercise 11: Two `EntityManager`s

Calling `find` twice in the same `EntityManager` is labeled two competing transactions.

**Question:** Why is that wrong?

**Answer:** A single persistence context shares an identity map; looking up the same persistent identity normally returns the same managed instance. Independent contexts/transactions are required.

### Exercise 12: Data race after flush

Flush succeeds, then the app sends an email, then commit fails.

**Question:** What is the design flaw?

**Answer:** Flush is not commit. Un-rollbackable side effects must be coordinated after commit or via transactional outbox/idempotent workflows.

### Exercise 13: GET and optimistic locking

GET `Book` once, another transaction updates `Book`, GET again in the same context.

**Question:** Must it throw `OptimisticLockException`?

**Answer:** Not if merely calling ordinary `find`/getters without requesting optimistic locks/checks or updates. The identity map may hold stale state.

### Exercise 14: Updating different fields

Transaction A edits `title`, B edits `price` on the same `Book` version 5.

**Question:** Can B hit a conflict even though they edited different fields?

**Answer:** Yes. Entity-level versions normally represent the persistent row/entity, not individual fields. B still holds version 5 while A already bumped the version.

### Exercise 15: Concurrent deletion of `Book`

A deletes `Book` and commits; B holds the old `Book` and tries to update.

**Question:** Which error can B encounter?

**Answer:** Version-checked UPDATE affects 0 rows and can cause `OptimisticLockException`/stale state errors; SQL/DB providers may also raise other errors depending on workflow.

### Exercise 16: Exception wrapper

`commit()` throws `RollbackException` containing `OptimisticLockException`.

**Question:** If catching only `OptimisticLockException` directly, can you miss it?

**Answer:** Yes. Inspect the cause chain and transaction manager contract.

### Exercise 17: Retry

A request updates price based on the viewed price; it conflicts because someone else changed the price to a new value.

**Question:** Should you auto-retry by writing the old price onto the new version?

**Answer:** Not by default. Inspect business intent; usually return conflict and let the user decide.

### Exercise 18: Measuring exact timing

An integration test asserts exceptions always occur at `em.flush()`, yet switching providers moves the exception to `commit()`.

**Question:** Which test is more portable?

**Answer:** Testing the full transaction boundary expecting an optimistic failure to be recognized, rather than forcing one specific method; timing tests should belong to specific provider/version/DB suites.

## 57. Decision-making summary

When handling an `@Version` write operation, use this model:

```text
Application loads entity at version V
          │
          ▼
Another transaction may update to V+1
          │
          ▼
Application mutates managed entity / merges detached
          │
          ▼
Checkpoints can occur at:
   ├─ merge()
   ├─ lock()/find(..., OPTIMISTIC)
   ├─ query-triggered auto-flush
   ├─ explicit flush()
   └─ transaction commit()
          │
          ├─ Version matches → operation can proceed to commit
          │
          └─ Version mismatches
                    │
                    ▼
            OptimisticLockException
            or wrapper / DB concurrency failure
                    │
                    ▼
            Roll back transaction
                    │
                    ▼
            Reload, report conflict, or controlled retry
```

The central takeaway in the diagram is that **there are multiple possible checkpoints**, yet only one consistent handling principle: never treat a successful setter, merge, or flush as proof that the transaction committed.

## Conclusion

**Optimistic locking errors in JPA can surface at multiple points**, not solely when calling `commit()`. On managed `@Version` entities, mutating via setters normally only dirties the object; optimistic version checking may occur at `flush()` or commit. A query under `AUTO` mode can trigger auto-flush, making `getResultList()`, `getSingleResult()`, or another query execution the spot where the exception appears.

With detached entities, stale versions may be checked **immediately at `merge()` or deferred**. `lock(..., OPTIMISTIC)`, `OPTIMISTIC_FORCE_INCREMENT`, `find`, or queries with optimistic lock modes can likewise detect conflicts at a different point than where the lock was initially requested. Exact timing depends on provider, flush mode, transaction, and database isolation.

Equally critical is knowing **when there is no automatic protection**: bulk JPQL DML or native SQL do not automatically enforce per-entity managed-update version checks. Do not count on `@Version` to guard `UPDATE ... WHERE id = ?` unless the SQL includes matching version predicates.

When an exception occurs, the transaction usually must roll back. Handle conflicts at **the transaction boundary**, recognize exception wrappers, avoid mutating the same failed persistence context, and retry in a new transaction only when business rules permit. Integration tests should use committed fixtures, multiple independent persistence contexts, verify DB state post-rollback, and avoid forcing all providers to throw at the exact same Java method.

The right debugging question is not only **“Which line threw?”** but **“Which version did the entity hold, which version had the database reached, which operation triggered the version check, in which transaction did that check run, and what was the final commit outcome?”**. Answering those five questions clearly identifies conflict timing, failure sites, and safe optimistic locking handling.
