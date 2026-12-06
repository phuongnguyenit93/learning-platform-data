# Bulk Deletion with JPQL DELETE

When a JPA application needs to delete a few individual entities, the natural approach is to load the entity into the persistence context and call `EntityManager.remove(entity)`. However, when thousands or millions of records must be deleted under a single condition, loading each entity just to delete it can consume significant memory, generate many SQL statements, and prolong transactions.

**JPQL bulk DELETE** allows describing a delete operation with a single statement over the **entity model**, for example:

```java
int deleted = em.createQuery(
    "DELETE FROM Book b " +
    "WHERE b.status = :status AND b.createdAt < :cutoff"
)
.setParameter("status", BookStatus.ARCHIVED)
.setParameter("cutoff", cutoff)
.executeUpdate();
```

This command can delete many matching entities without the application calling `find()` and then `remove()` for each `Book`. In return, however, bulk DELETE **does not go through the full deletion lifecycle of each managed entity**: it does not automatically apply cascade REMOVE, orphan removal, lifecycle callbacks, or optimistic locking the way `em.remove()` does. Entities already loaded into the persistence context also **do not automatically disappear from memory** when a bulk DELETE modifies the database directly.

Therefore, what needs to be learned is not just the `DELETE FROM` syntax, but **when to use it**, **when not to**, **how to delete dependent relationships**, **how to avoid stale data**, and **how to test the post-commit outcome**.

The lesson **"Bulk Deletion with JPQL DELETE"** belongs to the chapter **Bulk Queries**, under the topic **Data Persistence Relational Access ORM JPA**. The examples use Jakarta Persistence (`jakarta.persistence`), Java 17+, and JUnit 5; for JPA prior to the Jakarta namespace transition, the equivalent types reside in `javax.persistence`.

## 1. Three Deletion Approaches to Distinguish

In a JPA project, three techniques can share the name "delete" while having different semantics.

| Technique | Example | Characteristics |
| --- | --- | --- |
| Delete entity via persistence context | `em.remove(book)` | Works with managed entities; JPA lifecycle/cascade applies per mapping |
| JPQL bulk DELETE | `DELETE FROM Book b WHERE ...` | Conditional deletion at query level, no need to load individual entities |
| Native SQL DELETE | `DELETE FROM books WHERE ...` | Deletes using database schema/syntax, can use RDBMS-specific features |

Distinctions:

- **`em.remove()`** represents deleting a managed entity instance, potentially propagating deletion via `CascadeType.REMOVE` or `CascadeType.ALL` and related orphan removal rules.
- **JPQL DELETE** acts in bulk on the data of an entity type based on `WHERE`. It **skips synchronizing individual managed instances** and does not automatically invoke per-entity callbacks.
- **Native DELETE** runs SQL directly and is subject to DB constraints and dialect rules. It likewise does not imply automatically triggering the JPA entity lifecycle.

If the system requires `@PreRemove`, entity-sourced domain events, complex `orphanRemoval`/cascade handling, or per-entity optimistic locking, you cannot replace `em.remove()` with bulk DELETE merely for speed.

## 2. Example Model: Book, Author, and Review

Suppose the application has three entities:

```text
Author 1 ─────────── * Book 1 ─────────── * Review
  (independent)         (to delete)          (depends on Book)

Author A ── Book B1 ── Review R1
         └─ Book B2 ── Review R2

Author X ── Book B3
```

Business rules:

- A `Book` has an `Author`; deleting a Book **must not delete the Author**.
- Each `Review` belongs to a Book; if a Book is deleted via the entity lifecycle, the system may delete dependent Reviews via appropriate cascading.
- A Book has status `DRAFT`, `ACTIVE`, or `ARCHIVED`.
- A cleanup job may delete Books that have been archived for too long.
- Some Books remain managed in the persistence context when the job runs; this is a source of stale-state risk.

### Status Enum

```java
public enum BookStatus {
    DRAFT,
    ACTIVE,
    ARCHIVED
}
```

### Author Entity

```java
import jakarta.persistence.*;

@Entity
@Table(name = "authors")
public class Author {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 120)
    private String name;

    protected Author() {}

    public Author(String name) {
        this.name = name;
    }

    public Long getId() { return id; }

    public String getName() { return name; }
}
```

### Book Entity

```java
import jakarta.persistence.*;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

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

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private BookStatus status;

    @Column(nullable = false)
    private LocalDateTime createdAt;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "author_id", nullable = false)
    private Author author;

    @OneToMany(
        mappedBy = "book",
        cascade = {CascadeType.PERSIST, CascadeType.REMOVE},
        orphanRemoval = true
    )
    private List<Review> reviews = new ArrayList<>();

    protected Book() {}

    public Book(
            String title,
            BookStatus status,
            LocalDateTime createdAt,
            Author author) {

        this.title = title;
        this.status = status;
        this.createdAt = createdAt;
        this.author = author;
    }

    public Long getId() { return id; }

    public Long getVersion() { return version; }

    public String getTitle() { return title; }

    public BookStatus getStatus() { return status; }

    public LocalDateTime getCreatedAt() { return createdAt; }

    public Author getAuthor() { return author; }

    public List<Review> getReviews() {
        return List.copyOf(reviews);
    }

    public void archive() {
        status = BookStatus.ARCHIVED;
    }

    public void rename(String newTitle) {
        title = newTitle;
    }

    public void addReview(int rating) {
        reviews.add(new Review(this, rating));
    }
}
```

### Review Entity

```java
import jakarta.persistence.*;

@Entity
@Table(name = "reviews")
public class Review {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "book_id", nullable = false)
    private Book book;

    @Column(nullable = false)
    private int rating;

    protected Review() {}

    public Review(Book book, int rating) {
        this.book = book;
        this.rating = rating;
    }

    public Long getId() { return id; }

    public int getRating() { return rating; }
}
```

In this model, `Book.reviews` is configured with cascade REMOVE and orphanRemoval for **entity lifecycle deletion**. However, **JPQL bulk DELETE on Book does not automatically propagate these JPA mechanisms to Review**.

### Conceptual Schema

```sql
CREATE TABLE authors (
    id BIGINT PRIMARY KEY,
    name VARCHAR(120) NOT NULL
);

CREATE TABLE books (
    id BIGINT PRIMARY KEY,
    version BIGINT NOT NULL,
    title VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    author_id BIGINT NOT NULL,
    CONSTRAINT fk_book_author
        FOREIGN KEY (author_id) REFERENCES authors(id)
);

CREATE TABLE reviews (
    id BIGINT PRIMARY KEY,
    book_id BIGINT NOT NULL,
    rating INTEGER NOT NULL,
    CONSTRAINT fk_review_book
        FOREIGN KEY (book_id) REFERENCES books(id)
);
```

The DDL is illustrative only; generated identity mechanisms and syntax vary across RDBMSs. The foreign keys here **do not have `ON DELETE CASCADE`**, making it easier to observe the difference between JPA cascade and DB constraints.

---

## 3. Standard Syntax of JPQL Bulk DELETE

General form:

```sql
DELETE FROM EntityName alias
WHERE condition
```

Where:

- `EntityName` is the **JPA entity name**, not the physical table name.
- `alias` is the identification variable of the entity in the JPQL query.
- `WHERE` is optional; without `WHERE`, the statement targets the entire corresponding entity type.
- Fields in `WHERE` are **attributes of the entity model**.
- JPQL bulk DELETE has no standard equivalent to `DELETE ... JOIN ... LIMIT ... ORDER BY` found in certain SQL dialects.

Example:

```java
Query query = em.createQuery(
    "DELETE FROM Book b WHERE b.status = :status"
);

query.setParameter("status", BookStatus.ARCHIVED);

int affected = query.executeUpdate();
```

JPQL references `Book` and `b.status`, without needing to know the physical table name `books` or column name `status`.

### Distinguishing from SQL

JPQL:

```sql
DELETE FROM Book b WHERE b.status = :status
```

Database SQL might be:

```sql
DELETE FROM books WHERE status = ?
```

The provider is responsible for mapping entities and attributes to tables/columns, binding parameters, and choosing SQL suitable for the inheritance mapping and dialect.

**Do not write `DELETE FROM books` in JPQL** if `books` is only a table name, unless an entity happens to have that exact name. If you want table-level SQL, use `createNativeQuery(...)` and understand portability differences.

## 4. `executeUpdate()` Is the Execution Operation

Modifying queries are executed using:

```java
int count = em.createQuery(
    "DELETE FROM Book b WHERE b.status = :status"
)
.setParameter("status", BookStatus.ARCHIVED)
.executeUpdate();
```

Do not use:

```java
query.getResultList();   // Not how JPQL DELETE is executed.
query.getSingleResult(); // Does not return deleted entities.
```

`executeUpdate()` returns an `int` representing the **number of affected entities** per the JPA DML query contract. It is not a `List<Book>` and does not provide the deleted IDs.

### Interpreting the Count

Suppose there are 100 overdue archived Books, but 20 Books do not satisfy the condition:

```java
int deleted = em.createQuery(
    "DELETE FROM Book b " +
    "WHERE b.status = :status AND b.createdAt < :cutoff"
)
.setParameter("status", BookStatus.ARCHIVED)
.setParameter("cutoff", cutoff)
.executeUpdate();

System.out.println("Deleted entities: " + deleted);
```

If the returned value is 80, this is the number of `Book` entities the DELETE operation reports as affected. **Do not use this number to infer the number of Reviews, joined rows, SQL statements, or total physical rows deleted by DB triggers/`ON DELETE CASCADE`.**

Specifically with inheritance mapping, the provider may need multiple SQL statements to delete a set of entities. The implementation and physical rows affected may differ from the logical entity count reported.

### When 0 Is Returned

`executeUpdate()` returns `0` when no entity matches and no error occurs. This is not automatically an exception. The application must decide:

- Cleanup job: `0` may represent normal success.
- Delete-by-ID API requiring existence: `0` may map to not found or conflict.
- Optimistic deletion: `0` may indicate the version no longer matches.

## 5. Bulk DELETE Must Run Inside a Transaction

A bulk JPQL DELETE modifies the database and thus requires an appropriate transaction. With an application-managed resource-local `EntityManager`:

```java
public int deleteArchivedBooks(
        EntityManagerFactory emf,
        LocalDateTime cutoff) {

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        int deleted = em.createQuery(
            "DELETE FROM Book b " +
            "WHERE b.status = :status " +
            "AND b.createdAt < :cutoff"
        )
        .setParameter("status", BookStatus.ARCHIVED)
        .setParameter("cutoff", cutoff)
        .executeUpdate();

        em.getTransaction().commit();

        return deleted;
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
```

Here:

1. Create a dedicated `EntityManager` for a unit of work.
2. Begin the transaction.
3. Execute the JPQL DELETE.
4. Commit on success.
5. Roll back if the operation or commit fails and the transaction is still active.
6. Close the `EntityManager`.

If using JTA or Spring-managed transactions, do not blindly copy `em.getTransaction()`: the framework/container controls begin/commit/rollback.

### `TransactionRequiredException`

Executing bulk UPDATE/DELETE outside a valid transaction usually leads to `TransactionRequiredException` under the JPA contract. Do not rely on a database/driver in autocommit mode to assume `executeUpdate()` is allowed without a transaction.

### Flush, executeUpdate, and Commit

Three distinct milestones:

```text
begin transaction
    │
    ├── Managed changes may be pending
    │
    ├── flush() if synchronization is needed before bulk DELETE
    │
    ├── executeUpdate()  ← SQL DELETE is executed
    │
    ├── clear() if stale managed state must be discarded
    │
    └── commit()         ← confirms the transaction
```

`executeUpdate()` does not replace `commit()`. The SQL DELETE may have executed yet still be reverted if the transaction rolls back.

## 6. Bind Parameters Instead of Concatenating JPQL Strings

Do not construct queries by directly concatenating input:

```java
String jpql =
    "DELETE FROM Book b WHERE b.title = '" + userTitle + "'";
```

Correct approach:

```java
int deleted = em.createQuery(
    "DELETE FROM Book b WHERE b.title = :title"
)
.setParameter("title", userTitle)
.executeUpdate();
```

Benefits:

- Reduces query injection risk from input values.
- Avoids manual quote handling and escaping.
- Keeps JPQL readable.
- Allows the provider to bind values with the right type.

For enums:

```java
.setParameter("status", BookStatus.ARCHIVED)
```

For `LocalDateTime`:

```java
.setParameter("cutoff", LocalDateTime.of(2024, 1, 1, 0, 0))
```

Do not pass the string `"ARCHIVED"` instead of the enum when the entity attribute has type `BookStatus` and the query compares directly against the enum. Let JPA binding express the domain type.

### Avoid Ambiguous Time Types

For cleanup jobs, clarify which timezone and retention policy `cutoff` uses. `LocalDateTime` carries no timezone; if data is stored in UTC, apply a consistent time conversion rule before binding so boundary records are not deleted by mistake.

## 7. Why Is `WHERE` Even More Important Than the DELETE Syntax?

The statement:

```java
em.createQuery("DELETE FROM Book").executeUpdate();
```

can target **every Book** across the entity type and matching subtypes. This is a massive data-destroying operation, not "delete the records already loaded".

In cleanup jobs, express **at least the essential business predicates**:

```java
"DELETE FROM Book b " +
"WHERE b.status = :status " +
"AND b.createdAt < :cutoff"
```

Some systems also require:

- Tenant/account ID.
- Legal retention policy.
- Archived/soft-deleted state.
- No remaining active transactions or related documents.
- Not belonging to a regulatory retention group.
- Maximum record cap per execution.

**In a multi-tenant application, forgetting the tenant predicate is an authorization flaw and data-loss hazard**, even though the JPQL statement is completely valid.

### Tenant Control Example

Suppose `Book` has a `tenantId` attribute:

```java
int deleted = em.createQuery(
    "DELETE FROM Book b " +
    "WHERE b.tenantId = :tenantId " +
    "AND b.status = :status " +
    "AND b.createdAt < :cutoff"
)
.setParameter("tenantId", authenticatedTenantId)
.setParameter("status", BookStatus.ARCHIVED)
.setParameter("cutoff", cutoff)
.executeUpdate();
```

`authenticatedTenantId` must come from a trusted authorization context, **not arbitrarily taken from the request body and treated as authorized**.

Authorization conditions must be integration-tested: when running deletion for tenant A, all Books belonging to tenant B must remain intact, even with the same status and creation date.

## 8. How Does Deleting One Entity by Query Differ from `em.remove()`?

Consider entity deletion:

```java
Book book = em.find(Book.class, id);

if (book != null) {
    em.remove(book);
}
```

And bulk delete by ID:

```java
int deleted = em.createQuery(
    "DELETE FROM Book b WHERE b.id = :id"
).setParameter("id", id)
 .executeUpdate();
```

If there are no relationships, callbacks, or managed entities, both may result in the `Book` row no longer existing in the DB after commit. However, **the mechanisms and side effects differ**.

| Aspect | `em.remove(book)` | JPQL `DELETE FROM Book` |
| --- | --- | --- |
| Requires managed entity instance | Yes | No |
| Loads each Book into context | Usually loaded/managed beforehand | Not required |
| JPA Cascade REMOVE | Evaluated per mapping | Not automatically applied per entity |
| Orphan removal/relationship lifecycle | Per JPA semantics when applicable | Not automatically executed |
| `@PreRemove`/`@PostRemove` | Part of entity deletion lifecycle | Does not run per entity under bulk semantics |
| `@Version` optimistic check | Per provider/JPA lifecycle | Does not automatically check per-entity version |
| Loaded managed entities | Enter removed lifecycle | May remain stale in context |
| SQL count | Potentially many, depending on batching/graph | Usually aims at efficient bulk DML; provider/dialect determines SQL |
| Deleting very large record sets | Can consume high memory | Often better suited if conditions/relationships allow |
| Dependent data with FK | May cascade via JPA | Requires separate FK handling plan or DB cascade |

**This does not mean bulk DELETE is always better.** It optimizes one style of operation, but it does not replace aggregate lifecycle semantics.

## 9. Bypassing Cascade REMOVE and orphanRemoval

In the sample `Book` entity:

```java
@OneToMany(
    mappedBy = "book",
    cascade = {CascadeType.PERSIST, CascadeType.REMOVE},
    orphanRemoval = true
)
private List<Review> reviews;
```

Calling:

```java
em.remove(book);
```

allows JPA to delete Reviews via cascade REMOVE when the Book is removed, respecting constraints and mapping lifecycle.

However:

```java
em.createQuery(
    "DELETE FROM Book b WHERE b.id = :id"
).setParameter("id", id)
 .executeUpdate();
```

**does not automatically traverse `book.reviews` to invoke remove for each Review**, even with `cascade = REMOVE` or `orphanRemoval = true`.

### Foreign Key Failure Scenario

Database:

```text
books:
  id = 42

reviews:
  id = 100, book_id = 42
  id = 101, book_id = 42
```

Foreign key:

```sql
FOREIGN KEY (book_id) REFERENCES books(id)
```

If Book #42 is deleted with bulk JPQL while Reviews still exist, the DB typically rejects deleting the Book with a referential integrity error. This is not a JPQL bug: the DB is protecting child rows that still reference the parent.

### Why Doesn't `orphanRemoval` Help?

`orphanRemoval` expresses the lifecycle of child entities when the owning association is disconnected via appropriate JPA operations; it **is not a database trigger** firing whenever a `Book` row is deleted by any DELETE statement.

Similarly, `CascadeType.ALL` on `Book.reviews` does not turn a bulk DELETE into `em.remove(book)` for every Book.

## 10. Approach 1: Delete Child Entities First, Parent Second

If you want to use bulk DELETE and the database has an FK from `Review` to `Book`, one strategy is to **delete dependent rows first in the same transaction**, then delete `Book`.

Example deleting one Book:

```java
em.getTransaction().begin();

int removedReviews = em.createQuery(
    "DELETE FROM Review r WHERE r.book.id = :bookId"
)
.setParameter("bookId", bookId)
.executeUpdate();

int removedBooks = em.createQuery(
    "DELETE FROM Book b WHERE b.id = :bookId"
)
.setParameter("bookId", bookId)
.executeUpdate();

em.getTransaction().commit();
```

Sequence:

```text
DELETE Review WHERE book_id = 42
             │
             ▼
No Reviews point to Book #42
             │
             ▼
DELETE Book WHERE id = 42
             │
             ▼
COMMIT (same transaction)
```

If there are other dependent tables (`BookTag`, `Loan`, `Attachment`, etc.), you must inspect **every dependency path** and data retention rule. Never delete all dependents mechanically if some rows have an independent lifecycle or must preserve history.

### Use a Single Transaction

Deleting Reviews and committing, then deleting Books in another transaction, can leave the system in an intermediate state if the second step fails. If business logic requires atomicity, both steps must belong to the same transaction.

### Count Reviews and Books Separately

`removedReviews` and `removedBooks` are not in the same business unit. If 200 Reviews across 50 Books are deleted, `executeUpdate()` returns two different counts. Do not sum them into "number of Books deleted".

## 11. Deleting Dependents by Parent Condition

To delete all Reviews of overdue Books, you do not always have an existing list of IDs.

Example:

```java
int deletedReviews = em.createQuery(
    "DELETE FROM Review r " +
    "WHERE r.book IN (" +
    "   SELECT b FROM Book b " +
    "   WHERE b.status = :status " +
    "   AND b.createdAt < :cutoff" +
    ")"
)
.setParameter("status", BookStatus.ARCHIVED)
.setParameter("cutoff", cutoff)
.executeUpdate();
```

Then:

```java
int deletedBooks = em.createQuery(
    "DELETE FROM Book b " +
    "WHERE b.status = :status " +
    "AND b.createdAt < :cutoff"
)
.setParameter("status", BookStatus.ARCHIVED)
.setParameter("cutoff", cutoff)
.executeUpdate();
```

Both DELETE statements execute within the **same transaction**. The subquery in `WHERE` filters Reviews by matching Books; bulk DELETE does not need a direct join in the DELETE clause.

### Race Condition Note

If another transaction changes a Book's status between the two statements, the matching parent set may change depending on isolation/locking. For example, a Book could be transitioned from `ARCHIVED` to `ACTIVE` after its Reviews were deleted but before the Book itself is deleted. If the database/isolation allows this, the application may have deleted Reviews of a Book no longer eligible for deletion.

Therefore, for sensitive data:

- Consider appropriate transaction isolation and locking.
- Identify target IDs and re-verify conditions before each phase.
- Consider locking target Books within the transaction when business rules require it.
- Schedule cleanup off-peak or in bounded batches.
- Use an intermediate status such as `PURGE_PENDING` transitioned under business control when appropriate.
- Write concurrency integration tests if risk exists.

Two SQL statements in the same transaction guarantee atomicity of the outcome **if committed**, but do not automatically guarantee the predicate set stays invariant between statements at every isolation level.

## 12. Approach 2: Database `ON DELETE CASCADE`

If the database schema permits:

```sql
FOREIGN KEY (book_id)
REFERENCES books(id)
ON DELETE CASCADE
```

when a `Book` row is deleted, the database can automatically delete referencing `Review` rows per the FK constraint.

In that case, JPQL:

```java
em.createQuery(
    "DELETE FROM Book b WHERE b.id = :id"
)
.setParameter("id", bookId)
.executeUpdate();
```

can delete the Book and dependent rows without a prior JPQL DELETE on `Review`.

**This is a database cascade, not JPA `CascadeType.REMOVE`.**

| Characteristic | JPA Cascade REMOVE | DB ON DELETE CASCADE |
| --- | --- | --- |
| Definition source | Entity mapping | Schema/foreign key |
| Triggered on `em.remove` | Per JPA lifecycle | When SQL DELETE on parent runs |
| Triggered by bulk DELETE | Does not invoke JPA cascade | Possible, if SQL deletes parent and FK has ON DELETE CASCADE |
| Child entity callbacks | Can be invoked via JPA lifecycle | Does not run Java callbacks for DB-deleted rows |
| Persistence context refreshed | Per managed lifecycle | Does not automatically sync all managed children |
| Portable across DBs | JPA mapping has standard semantics | Requires matching DDL/dialect and migrations |

If `Review` requires audit callbacks or business events on each deletion, DB cascade cannot replace those Java mechanisms.

Furthermore, never add `ON DELETE CASCADE` solely to avoid an FK violation if business rules demand retaining Reviews, preserving history, or enforcing data protection rules.

## 13. Approach 3: Deleting Entity by Entity to Preserve Lifecycle Semantics

When the target volume is moderate or important domain invariants apply:

```java
List<Book> books = em.createQuery(
    "SELECT b FROM Book b " +
    "WHERE b.status = :status AND b.createdAt < :cutoff",
    Book.class
)
.setParameter("status", BookStatus.ARCHIVED)
.setParameter("cutoff", cutoff)
.getResultList();

for (Book book : books) {
    em.remove(book);
}
```

This approach lets JPA handle lifecycle, cascades, and optimistic locking per the mapping. In exchange, it can:

- Load many entities into the context.
- Initialize associations needed for cascading.
- Issue many SQL statements.
- Create long-held locks/transactions.
- Increase memory usage with hundreds of thousands of entities.

If per-entity semantics are needed on large datasets, consider **batching**, with each batch in an appropriate transaction/context, instead of loading all Books at once.

### Selection Rule of Thumb

- **Bulk DELETE:** entities are relatively independent or have a clear dependent-deletion and cache/context plan.
- **`em.remove()`:** business logic requires per-entity lifecycle, cascades, callbacks, or versioning.
- **DB cascade:** clear schema ownership, intentionally bypassing JPA callbacks, with controlled database behavior.

Do not choose based on speed alone before determining the data lifecycle.

---

## 14. Bulk DELETE Does Not Synchronize the Persistence Context

Suppose Book #42 has already been loaded:

```java
em.getTransaction().begin();

Book book = em.find(Book.class, 42L);

int removed = em.createQuery(
    "DELETE FROM Book b WHERE b.id = :id"
)
.setParameter("id", 42L)
.executeUpdate();

String title = book.getTitle();

em.getTransaction().commit();
```

The DB may have deleted row Book #42, yet the Java object `book` still exists on the heap, still holding its title, status, version, and loaded associations.

**Bulk DELETE does not automatically call `em.remove(book)` on managed instances.**

Observable symptoms:

- `book.getTitle()` still returns the old value.
- `em.find(Book.class, 42L)` in the same context may still return the already-managed instance.
- `em.contains(book)` may still report the object belongs to the context, even though the DB row is gone.
- If fields on the object are modified after bulk DELETE, a subsequent flush may attempt to UPDATE a nonexistent row and raise a stale/optimistic locking error.
- Loaded relationship collections may retain child Java objects whose DB rows were deleted.

This is a **stale persistence context**, not proof that the bulk DELETE failed.

### Why Doesn't `find()` Necessarily Re-Query the DB?

The persistence context uses an identity map/first-level cache: one persistent identity in a context corresponds to one managed representative. If the entity is already present, the provider may return that instance without querying again.

Crucially, **do not use `find()` in the same context as a database verification check after a bulk DELETE**.

## 15. Common Solution: Flush Before, Clear After

A deliberate sequence:

```java
em.getTransaction().begin();

// Other managed changes that must be preserved.
updateManagedEntities(em);

// Synchronize pending changes before the bulk operation.
em.flush();

int removed = em.createQuery(
    "DELETE FROM Book b " +
    "WHERE b.status = :status AND b.createdAt < :cutoff"
)
.setParameter("status", BookStatus.ARCHIVED)
.setParameter("cutoff", cutoff)
.executeUpdate();

// Discard managed state that may be stale after bulk DELETE.
em.clear();

em.getTransaction().commit();
```

**`flush()` and `clear()` solve two different problems.**

- `flush()`: pushes pending changes on managed entities to the database before bulk DML, so they are neither lost nor bypassed by DML running on unsynchronized state.
- `clear()`: detaches all managed entities after bulk DML, preventing subsequent code from treating them as managed state still consistent with the DB.

### Limitations

- `clear()` **is not a rollback** and does not erase fields on old Java object references.
- `clear()` can **discard unflushed pending changes** if called at the wrong time.
- `flush()` can push changes to the DB outside the bulk DELETE scope, potentially triggering constraint errors earlier.
- If references to detached entities are still held, do not blindly `merge()` them back after DELETE.
- Do not call `clear()` indiscriminately inside a service holding a managed graph needed for subsequent business steps.
- If the query runs in an isolated bulk DELETE context without stale entities, complex flush/clear may not be needed.

**There is no rule that "every bulk DELETE must always flush/clear"** regardless of situation; you must identify pending state, operation scope, and persistence context ownership.

## 16. `flush()` Before DELETE Does Not Mean DELETE Is Committed

Timeline:

```text
BEGIN TRANSACTION
      │
      ▼
Book #42 managed, title modified
      │
      ▼
em.flush()  → UPDATE books SET title = ...
      │
      ▼
JPQL DELETE → DELETE FROM books WHERE ...
      │
      ▼
Both UPDATE and DELETE are uncommitted
      │
      ├── COMMIT   → confirms transaction outcome
      │
      └── ROLLBACK → reverts SQL statements in transaction
```

If the transaction rolls back successfully, the database reverts the SQL changes, though Java objects may retain fields mutated by setters. Do not rely on getters of old entities after a rollback to determine database state.

### AUTO and COMMIT

`FlushModeType.AUTO` specifies that in a persistence context joined to a transaction, pending changes that might affect a query must be reflected during query processing. Bulk JPQL DML may cause the provider to flush before execution according to the contract/implementation.

`FlushModeType.COMMIT` does not guarantee queries prior to commit reflect pending changes the way AUTO does; however, it is not an absolute ban on SQL before commit.

If bulk DELETE logic depends on changes just applied to managed entities, an **explicit flush at an intentional boundary** is usually easier to reason about than relying on when the provider auto-flushes.

## 17. Does `refresh()` Replace `clear` After DELETE?

`EntityManager.refresh(entity)` reloads database state for a **managed entity**. If the entity was removed from the DB by bulk DELETE, `refresh` may fail because the row no longer exists; it is not a way to "mark removed" for all stale entities.

Example not to write:

```java
Book book = em.find(Book.class, id);

em.createQuery(
    "DELETE FROM Book b WHERE b.id = :id"
).setParameter("id", id)
 .executeUpdate();

em.refresh(book); // Row was deleted, may fail.
```

A clearer sequence after bulk DELETE is:

```java
em.clear();

Book stillThere = em.find(Book.class, id);
// null if row is gone and caches/transactions are handled properly.
```

An even better way to confirm **commit** is to open a new `EntityManager` after commit and check from there. If second-level cache is enabled, know the provider's cache invalidation policy; in tests requiring independent DB verification, direct JDBC/SQL can be used.

## 18. Do Not Merge a Stale Graph After Bulk DELETE

Suppose:

```java
Book old = em.find(Book.class, 42L);

em.createQuery(
    "DELETE FROM Book b WHERE b.id = :id"
).setParameter("id", 42L)
 .executeUpdate();

em.clear();
```

`old` becomes a detached Java object with its old ID, title, status, and reviews. If another service calls:

```java
Book managed = anotherEm.merge(old);
```

the provider may attempt to merge state for an entity whose row no longer exists in the DB, causing exceptions, version conflicts, or unintended persistence behavior depending on mapping/ID/version/provider. This is not a valid way to "restore data".

After bulk DELETE:

- Do not use old objects as managed entities.
- Do not return old graphs from an API as data guaranteed to still exist.
- Do not merge old objects unconditionally to retry.
- If the caller needs the outcome, return the deleted entity count or a verified report/DTO.
- If business logic must continue, open a new context and read current data by ID.

In particular, association collections on the old graph may be out of sync with the database after bulk DELETE or DB cascade.

## 19. `@Version` Does Not Automatically Protect Bulk DELETE

With `Book`:

```java
@Version
private Long version;
```

When using `em.remove(book)`, the provider can participate in optimistic locking and verify the version per JPA lifecycle. However, JPQL bulk DELETE:

```java
DELETE FROM Book b WHERE b.id = :id
```

does not automatically turn into:

```sql
DELETE FROM books WHERE id = ? AND version = ?;
```

for every previously read `Book`'s version. Because bulk DML does not process individual managed instances, automatic optimistic locking of per-entity operations is bypassed.

### Include Version Manually in Conditions When Needed

```java
int deleted = em.createQuery(
    "DELETE FROM Book b " +
    "WHERE b.id = :id AND b.version = :expectedVersion"
)
.setParameter("id", id)
.setParameter("expectedVersion", expectedVersion)
.executeUpdate();

if (deleted == 0) {
    throw new OptimisticLockException(
        "Book does not exist or version has changed"
    );
}
```

When the Book has a different version, the query deletes no row. This is one way to enforce an optimistic condition in a bulk DELETE for **one ID**.

However:

- If Reviews still reference the Book, FK constraints may still block deletion.
- The version condition only protects columns/states expressed in `WHERE`.
- If no row matches, `0` can mean not found or conflict; distinguishing them requires reading data according to policy.
- For deleting many Books, each entity having a different expected version is hard to express in a single simple predicate.
- Race conditions between deleting dependents and deleting the parent still require proper transactions and isolation.
- Bulk DELETE still does not invoke entity callbacks or JPA cascades.

**Putting version in `WHERE` does not turn bulk DELETE into `em.remove()`.**

## 20. Deleting by Relationship: No Direct JOIN in Outer DELETE

A vendor SQL statement might support:

```sql
DELETE b
FROM books b
JOIN authors a ON a.id = b.author_id
WHERE a.name = 'An';
```

However, **standard JPQL bulk DELETE syntax has no direct JOIN in the DELETE clause**.

Do not write:

```sql
DELETE FROM Book b JOIN b.author a
WHERE a.name = :name
```

as a portable JPQL DELETE.

### Solution: Filter via Association or Subquery

If you already have the `Author` entity:

```java
Author author = em.find(Author.class, authorId);

int deleted = em.createQuery(
    "DELETE FROM Book b WHERE b.author = :author"
)
.setParameter("author", author)
.executeUpdate();
```

If filtering by `Author` name is needed:

```java
int deleted = em.createQuery(
    "DELETE FROM Book b " +
    "WHERE b.author IN (" +
    "  SELECT a FROM Author a " +
    "  WHERE a.name = :name" +
    ")"
)
.setParameter("name", "An")
.executeUpdate();
```

A subquery in `WHERE` expresses conditions involving other entities without adding a direct `JOIN` in the outer DELETE clause.

If Books have Reviews and there is no DB cascade, dependent rows must still be handled before deleting Books; these queries only illustrate **filtering syntax**, not a complete aggregate deletion workflow.

### Practical Limits

Complex subqueries can hit dialect limitations, especially when a subquery reads the same target table the DB is deleting from or when the provider generates SQL for multi-table inheritance. Integration-test on the actual RDBMS. If SQL becomes overly complex, consider selecting IDs first and deleting in batches or using controlled native SQL.

## 21. Deleting with a List of IDs

A useful approach:

```java
List<Long> ids = List.of(42L, 43L, 44L);

int deleted = em.createQuery(
    "DELETE FROM Book b WHERE b.id IN :ids"
)
.setParameter("ids", ids)
.executeUpdate();
```

This pattern is straightforward when the application already has a valid set of Book IDs and no blocking dependent rows exist.

### Empty Lists

Do not assume every provider/database accepts `IN ()` when `ids` is empty. Handle it in Java:

```java
if (ids.isEmpty()) {
    return 0;
}
```

### Parameter Limits

Some RDBMSs/JDBC drivers limit the number of bind parameters or SQL statement length. With hundreds of thousands of IDs, do not cram all of them into one giant `IN` clause. Consider batching, temporary tables/native SQL, or another suitable strategy.

### Authorizing the Deletion

Checking only the IDs supplied by a caller is not enough. The query should enforce business predicates:

```java
int deleted = em.createQuery(
    "DELETE FROM Book b " +
    "WHERE b.id IN :ids " +
    "AND b.status = :status"
)
.setParameter("ids", ids)
.setParameter("status", BookStatus.ARCHIVED)
.executeUpdate();
```

If the application is multi-tenant, add a trusted tenant condition. Knowing a Book's ID does not automatically grant permission to delete that Book.

## 22. Why `setMaxResults` Is Not a Bulk DELETE LIMIT

For SELECT:

```java
em.createQuery(
    "SELECT b FROM Book b ORDER BY b.id",
    Book.class
)
.setMaxResults(100)
.getResultList();
```

However, JPQL bulk DELETE **has no standard syntax for**:

```sql
DELETE FROM Book b
WHERE b.status = :status
ORDER BY b.id
LIMIT 100
```

Do not expect `query.setMaxResults(100)` to portably limit the number of rows deleted. Pagination and `setMaxResults` are query result mechanisms, not a standard bulk DELETE `LIMIT` across providers.

### Batch Deletion Pattern: SELECT IDs Then DELETE

```java
List<Long> ids = em.createQuery(
    "SELECT b.id FROM Book b " +
    "WHERE b.status = :status " +
    "AND b.createdAt < :cutoff " +
    "ORDER BY b.id",
    Long.class
)
.setParameter("status", BookStatus.ARCHIVED)
.setParameter("cutoff", cutoff)
.setMaxResults(500)
.getResultList();

if (!ids.isEmpty()) {
    int deleted = em.createQuery(
        "DELETE FROM Book b WHERE b.id IN :ids"
    )
    .setParameter("ids", ids)
    .executeUpdate();
}
```

This snippet **only illustrates the case where Book can be deleted independently** (no blocking dependent FKs or appropriate DB cascade exists). If Reviews remain without `ON DELETE CASCADE`, delete Reviews first for the ID set within the same transaction.

### Concurrency Risks

Between selecting IDs and deleting, another transaction may update a Book. If this is a retention job where status can change from `ARCHIVED` to `ACTIVE`, a pure ID-based DELETE could delete a Book whose status changed.

One way to reduce risk is reapplying the predicates in DELETE:

```java
int deleted = em.createQuery(
    "DELETE FROM Book b " +
    "WHERE b.id IN :ids " +
    "AND b.status = :status " +
    "AND b.createdAt < :cutoff"
)
.setParameter("ids", ids)
.setParameter("status", BookStatus.ARCHIVED)
.setParameter("cutoff", cutoff)
.executeUpdate();
```

However, if dependent Reviews were already deleted **beforehand** for all IDs, re-checking the condition only in the parent DELETE is not enough: Reviews of a no-longer-eligible Book may already have been deleted. For graphs with dependents, you need isolation/locking or a stable target-marking workflow, not just adding `WHERE` at the final step.

## 23. Choosing Transaction Boundaries for Batch Cleanup

Two common options exist:

1. **One large transaction:** deletes all targets and dependents at once, preserving broad atomicity but potentially holding locks/consuming logs and making retries difficult.
2. **Multiple small transactions:** each batch deletes a subset of IDs, commits, and proceeds to the next; easier to control memory/locks, but not atomic across the entire job.

Strategy example:

```text
Find up to 500 eligible Books
             │
             ▼
BEGIN TRANSACTION
             │
             ├─ Delete dependent rows if needed
             ├─ Delete target Books
             └─ COMMIT
             │
             ▼
Find next batch using still-valid conditions
             │
             ▼
Repeat until no targets remain
```

If you use `OFFSET` on a continuously shrinking set, it is easy to skip rows:

```text
Batch 1: delete first 500 rows
Batch 2: OFFSET 500 on the shortened set
         → may skip the next 500 rows
```

Thus for cleanup, it is usually simpler to **always take the first page** of the remaining eligible set, or use a stable ID keyset cursor. Concurrent workers and newly arriving eligible data must also be accounted for.

### A Bounded Loop

```java
public int purgeInBatches(int batchSize) {
    int totalDeleted = 0;

    while (true) {
        int deletedThisBatch = purgeOneBatch(batchSize);

        if (deletedThisBatch == 0) {
            break;
        }

        totalDeleted += deletedThisBatch;
    }

    return totalDeleted;
}
```

`purgeOneBatch` must use its **own transaction**, select the ID set, handle dependent data/locking, delete Books, and commit. The loop needs a maximum batch count or runtime limit in production so it cannot run forever if eligible data keeps appearing.

Do not use an `int` total if the job may delete more than `Integer.MAX_VALUE` entities across batches; use `long` for the total and check for overflow at boundaries.

## 24. Bulk DELETE and Inheritance

Suppose:

```java
@Entity
@Inheritance(strategy = InheritanceType.JOINED)
public class Publication {
    @Id
    private Long id;
}

@Entity
public class Book extends Publication {
    // ...
}
```

When bulk-deleting an entity type with inheritance, the provider must honor the multi-table mapping and may have to issue multiple SQL DELETE statements to avoid orphan rows in parent/child tables.

Key points:

- `DELETE FROM Publication p WHERE ...` can affect matching subtype entities according to entity inheritance.
- How the provider deletes across `SINGLE_TABLE`, `JOINED`, or `TABLE_PER_CLASS` may differ.
- One JPQL bulk DELETE does not necessarily correspond to exactly one SQL statement across every mapping.
- The `executeUpdate()` count indicates affected entities per contract and should not be guessed by summing row counts from SQL logs.
- Foreign keys/constraints and optimistic locking must still be evaluated.

Do not optimize by directly deleting from base or subclass tables via native SQL without fully understanding inheritance discriminators and data relationships.

---

## 25. Bulk DELETE and Lifecycle Callbacks/Auditing

An entity may declare:

```java
@PreRemove
public void beforeRemove() {
    // Record or validate entity-lifecycle logic.
}
```

When JPA runs `em.remove(book)` within the appropriate lifecycle, the callback may be invoked. However, JPQL bulk DELETE **does not load individual Books to invoke callbacks**. Therefore, do not use bulk DELETE and expect:

- `@PreRemove`/`@PostRemove` to run automatically for every Book.
- `EntityListeners` to receive per-entity events.
- An audit mechanism relying on lifecycle callbacks to automatically capture complete deletion history.
- Java logic in domain methods to run before deletion.
- Aggregate events to be emitted automatically.

### When Per-Record Auditing Is Required

Several options exist:

- Delete via `em.remove()` in batches to preserve callbacks and domain logic.
- Write controlled audit entries inside the transaction before bulk DELETE, based on the identified IDs/snapshots.
- Use database triggers/auditing under an explicit DB policy, without assuming they behave identically to JPA callbacks.
- Perform a soft delete first, place into a retention queue, and physically purge later when eligible.

If the system requires proof of who deleted a record, when, and why, design auditing as an independent requirement **rather than relying on implicit side effects that bulk DELETE does not provide**.

## 26. Soft Delete vs. Physical Bulk DELETE

Many systems do not delete rows immediately. They use a flag:

```java
@Column(nullable = false)
private boolean deleted;
```

or an `ARCHIVED`/`DELETED` status.

Then:

```java
em.createQuery(
    "UPDATE Book b SET b.deleted = true WHERE ..."
).executeUpdate();
```

is a **bulk UPDATE**, not a DELETE. The physical row remains in the DB. After the retention period, a job uses bulk DELETE to purge it.

### Note on Provider-Specific Soft Delete

If you use extensions such as SQL overrides for `em.remove()` or provider soft-delete filters, JPQL bulk DELETE **does not necessarily pass through that mechanism**. A DELETE query may perform an actual physical deletion, or the provider may have version-specific rules.

Do not use "the entity is configured for soft delete" to assume every JPQL DELETE will automatically become a flag-update. Verify the provider contract and actual SQL.

### An Intentional Sequence

```text
Business delete request
        │
        ▼
Mark DELETED / ARCHIVED (business logic)
        │
        ▼
Data still exists, recoverable per policy
        │
        ▼
Retention period expired, no legal hold
        │
        ▼
Purge job: JPQL bulk DELETE / DB cascade / audit
        │
        ▼
Physical data deleted
```

For systems with retention/legal requirements, this is usually a cleaner design than immediate physical deletion via a broad JPQL statement.

## 27. Bulk DELETE and Database Constraints

JPQL does not bypass `FOREIGN KEY`, `UNIQUE`, `CHECK`, or DB triggers simply because the query is bulk.

For example, Book still having Reviews:

```java
em.createQuery(
    "DELETE FROM Book b WHERE b.status = :status"
).setParameter("status", BookStatus.ARCHIVED)
 .executeUpdate();
```

If Reviews reference Book through an FK without `ON DELETE CASCADE`, the DB may throw a referential integrity exception. The transaction may be marked rollback-only; depending on the provider, the exception surfaces at `executeUpdate()` or at the corresponding flush/commit.

Do not "fix" this by disabling FKs so bulk DELETE runs. FKs are a data protection line. Fix the **deletion order, ownership, DB cascade, or business requirements**.

### Deleting Shared Targets Still Referenced

If `Book` links to a shared `Author`, deleting a Book must not delete the Author. With JPQL DELETE on `Book`, the DB FK from `Book` to `Author` normally does not require deleting `Author`; this is the desired behavior.

Conversely, attempting to delete an Author still referenced by multiple Books may be blocked by the FK—and that may be right per business rules.

**An unreferenced record is not automatically eligible for deletion.** All cascades and cleanup must follow lifecycle ownership, not merely foreign key counts.

## 28. Impact on Second-Level Cache and Query Cache

The first-level cache is tied to the persistence context and easily becomes stale after bulk DML. However, a system may also have a **second-level cache/shared cache** or **query cache** enabled.

Native/bulk DML does not go through every per-entity update; providers may invalidate by query spaces or custom mechanisms. Do not assume all application/custom caches synchronize automatically.

Distinguish between:

- **Persistence context:** handled with `clear()`, `detach()`, or a fresh context.
- **Second-level cache:** managed via `EntityManagerFactory.getCache()` and provider mechanisms.
- **Query cache:** usually controlled by provider extensions; results may require invalidation.
- **External caches outside ORM** such as Redis: require dedicated invalidation/update strategies.

### Explicit Invalidation Example

```java
EntityManagerFactory emf = ...;

emf.getCache().evict(Book.class, bookId);
```

Or:

```java
emf.getCache().evict(Book.class);
```

These are JPA shared-cache APIs, though they are not always needed after every JPQL DELETE; some providers handle invalidation automatically, while custom caches sit outside their scope. Overly broad eviction can hurt performance.

**`em.clear()` does not mean evicting the entire second-level cache.** Do not use one call to infer that another cache layer has been cleared.

## 29. Bulk DELETE and Concurrency

Conditional bulk DELETE can run concurrently with other transactions:

```text
Transaction A                         Transaction B
read Book #42 (ACTIVE)                select ARCHIVED Books
archive Book #42                      delete matching Books
commit                                commit
```

Depending on execution order, isolation, and locks, the Book may be deleted after A archives it. That may be right or wrong depending on policy.

A more dangerous scenario:

```text
Transaction A                         Transaction B
read Book #42 ARCHIVED                Book #42 ARCHIVED
reactivate Book to ACTIVE             bulk DELETE ARCHIVED
commit                                commit / conflict
```

If B runs on stale data/conditions, it risks deleting a Book that was just restored. A condition directly inside DELETE is evaluated by the DB under transaction isolation/locking, yet you cannot infer that all races are resolved by a single JPQL statement alone.

### Mitigations

- Use explicit status transitions: `ARCHIVED → PURGE_PENDING → PURGED`.
- Restrict jobs to data that is finalized or cannot be restored during purge.
- Use optimistic conditions/versions when appropriate.
- Use pessimistic locks on the target set when needed, noting DB-specific lock/query behavior.
- Design retries for deadlocks/serialization failures, without retrying every exception blindly.
- Split into batches to reduce lock duration.
- Add idempotency and auditing to prevent duplicate job runs from causing side effects.
- Test concurrent transactions on an RDBMS equivalent to production.

**`@Version` on `Book` does not automatically provide optimistic locking for bulk JPQL DELETE**; if protection is needed, include version/concurrency conditions in the design.

## 30. Bulk DELETE Can Affect More Rows Than Expected

A query:

```java
int deleted = em.createQuery(
    "DELETE FROM Book b WHERE b.status = :status"
)
.setParameter("status", BookStatus.ARCHIVED)
.executeUpdate();
```

can delete millions of Books if `ARCHIVED` is common. This can lead to:

- Very large transaction logs/WAL.
- Lock contention and blocking.
- Replication lag.
- High DB CPU/IO.
- Many rows/tables deleted via DB cascades/triggers.
- Delayed DB vacuum/garbage collection.
- Inability to recover business data without a backup/retention plan.

### Job Guardrails

Consider applying:

1. Dry-run with `SELECT COUNT(b)` using the **same predicates**.
2. Record estimated count and enforce allowed thresholds.
3. Require tenant/status/cutoff conditions.
4. Delete only a bounded number of rows per batch.
5. Run in an appropriate maintenance window with monitoring.
6. Cap batch count/runtime.
7. Include a kill switch/feature flag for the job.
8. Record metrics on deleted entities, duration, and errors.
9. Ensure restore/backup policies for critical data.
10. Verify post-commit from an independent context.

### Counting Before DELETE Does Not Lock Data

```java
Long count = em.createQuery(
    "SELECT COUNT(b) FROM Book b WHERE ...",
    Long.class
).getSingleResult();
```

A count inside a transaction may differ from the actual DELETE count due to concurrency, isolation, or changing state. It is only an **estimate/safety check**, not an atomic guarantee that the exact same number of rows will be deleted afterward.

If a hard cap on deleted records per batch is required, select a stable set of IDs and apply an appropriate locking/transaction strategy rather than counting and then running an unbounded DELETE.

---

## 31. Spring Data JPA: `@Modifying` and `@Query`

In Spring Data JPA, a repository bulk delete can be defined as:

```java
public interface BookRepository
        extends JpaRepository<Book, Long> {

    @Modifying
    @Query(
        "DELETE FROM Book b " +
        "WHERE b.status = :status AND b.createdAt < :cutoff"
    )
    int bulkDeleteOldBooks(
        @Param("status") BookStatus status,
        @Param("cutoff") LocalDateTime cutoff
    );
}
```

A service coordinating the transaction:

```java
@Service
public class BookCleanupService {

    private final BookRepository repository;

    public BookCleanupService(BookRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public int purgeOldArchivedBooks(LocalDateTime cutoff) {
        return repository.bulkDeleteOldBooks(
            BookStatus.ARCHIVED,
            cutoff
        );
    }
}
```

In the code above:

- `@Query` defines the JPQL DELETE.
- `@Modifying` informs Spring Data that this is a modifying query.
- `@Transactional` establishes the transaction boundary per Spring configuration.
- Return type `int` is the number of deleted entities from the query result.

**`@Modifying` is a Spring Data JPA annotation, not a standard Jakarta Persistence annotation.**

### `flushAutomatically` and `clearAutomatically`

Spring Data JPA supports configuring:

```java
@Modifying(
    flushAutomatically = true,
    clearAutomatically = true
)
@Query("DELETE FROM Book b WHERE b.status = :status")
int deleteByStatus(@Param("status") BookStatus status);
```

Idea:

- `flushAutomatically` requests a flush before the modifying query.
- `clearAutomatically` requests a clear after the modifying query.

Be cautious: clearing can detach many entities actively used by the service, and if unflushed pending changes exist, they may be lost. Do not enable these automatically just to "fix" every issue without understanding the active transaction/persistence context.

### Derived Delete Methods Are Not Automatically Bulk DELETE

In Spring Data JPA, some derived delete methods find entities and then delete each entity individually to preserve callbacks/lifecycle. Do not assume every `deleteBy...` method issues a single JPQL bulk DELETE. Verify the method contract and inspect the SQL if it matters.

When explicit bulk deletion is needed, `@Modifying @Query("DELETE ...")` expresses intent more directly.

## 32. When Should You Avoid Bulk DELETE?

Avoid using bulk JPQL DELETE as the default choice if:

- `@PreRemove`/`@PostRemove` is needed per entity.
- Per-entity auditing or domain events derived from each `Book`'s state are required.
- Cascade/`orphanRemoval` is a mandatory part of business logic.
- The entity graph has unanalyzed shared/dependent associations.
- Per-entity `@Version` checks against loaded state are needed.
- Per-record deletion permissions/approvals are required.
- Soft delete is needed instead of physical deletion.
- Callbacks are required to delete files/object storage outside the DB.
- Data is under legal hold, retention policy, or transactional history rules.
- The transaction holds a large managed graph that must still be used after the query.
- Database constraints prevent direct deletion in the required order.

Consider batched `em.remove()` or moving the workflow to a two-phase state machine/archive/purge process.

### Callbacks Outside the DB Do Not Roll Back with the Transaction

If deleting a Book also deletes images from object storage or sends events, those side effects **do not automatically roll back** if the database transaction fails. Do not execute irreversible side effects between bulk DELETE and commit without a suitable design.

After-commit hooks or a transactional outbox can be used if reliable events must be published after deletion commits. For data recovery needs, external DB cleanup must be independent and idempotent.

## 33. Properly Testing Bulk DELETE

A good integration test should verify:

- Matching entities are deleted after commit.
- Non-matching entities still exist.
- Shared `Author` entities still exist.
- Dependent `Review` entities are handled per strategy without unintended loss/corruption.
- Query returns a count matching the fixture.
- Stale persistence context does not mislead test assertions.
- Rollback reverts database changes.
- Zero-result cases behave properly.
- Tenant boundaries are preserved in multi-tenant systems.

Assertions should read results **using a fresh `EntityManager` after commit**, not solely via getters on a `Book` loaded before deletion.

### A Transactional Test Helper

```java
import jakarta.persistence.*;
import java.util.function.Function;

final class JpaTestHelper {

    private final EntityManagerFactory emf;

    JpaTestHelper(EntityManagerFactory emf) {
        this.emf = emf;
    }

    <T> T inTransaction(Function<EntityManager, T> work) {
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

    <T> T freshRead(Function<EntityManager, T> work) {
        EntityManager em = emf.createEntityManager();
        try {
            return work.apply(em);
        } finally {
            em.close();
        }
    }
}
```

This is a resource-local helper; with Spring/JTA, use the environment's transaction manager. The fixture/test database must have the schema and persistence unit set up prior to use.

## 34. Test 1: Delete Only Eligible Books

Create fixture:

```java
record Fixture(Long archivedOldId, Long activeId, Long authorId) {}

Fixture fixture = tx.inTransaction(em -> {
    Author author = new Author("Test Author");
    em.persist(author);

    Book archivedOld = new Book(
        "Old archived book",
        BookStatus.ARCHIVED,
        LocalDateTime.of(2020, 1, 1, 0, 0),
        author
    );

    Book active = new Book(
        "Active book",
        BookStatus.ACTIVE,
        LocalDateTime.of(2020, 1, 1, 0, 0),
        author
    );

    em.persist(archivedOld);
    em.persist(active);

    em.flush();

    return new Fixture(
        archivedOld.getId(),
        active.getId(),
        author.getId()
    );
});
```

In this fixture **Reviews are not added yet**, avoiding FK interference with basic DELETE predicate testing.

Execute:

```java
int deleted = tx.inTransaction(em ->
    em.createQuery(
        "DELETE FROM Book b " +
        "WHERE b.status = :status AND b.createdAt < :cutoff"
    )
    .setParameter("status", BookStatus.ARCHIVED)
    .setParameter("cutoff", LocalDateTime.of(2022, 1, 1, 0, 0))
    .executeUpdate()
);

assertEquals(1, deleted);
```

Verify after commit:

```java
tx.freshRead(em -> {
    assertNull(
        em.find(Book.class, fixture.archivedOldId())
    );

    assertNotNull(
        em.find(Book.class, fixture.activeId())
    );

    assertNotNull(
        em.find(Author.class, fixture.authorId())
    );

    return null;
});
```

Testing both **must be deleted** and **must be preserved** is crucial for catching faulty `WHERE` clauses.

### Why Not Assert Only `deleted == 1`?

If a query accidentally deletes a different Book while still returning count `1`, `assertEquals(1, deleted)` passes. You must verify the expected ID is gone and protected IDs remain.

## 35. Test 2: Dependent Reviews Block Bulk Book DELETE

Fixture has Book #X and Reviews belonging to that Book, with FK `review.book_id` lacking `ON DELETE CASCADE`.

Attempt:

```java
int deleted = em.createQuery(
    "DELETE FROM Book b WHERE b.id = :id"
)
.setParameter("id", bookIdWithReviews)
.executeUpdate();
```

Depending on the database, the statement may throw an exception due to the FK. The test must prepare the transaction, catch the appropriate exception, and roll back; **avoid asserting only on a specific provider exception class name** if portability is required.

An even more useful test confirms the **valid deletion strategy**:

```java
record RemovalCounts(int reviews, int books) {}

RemovalCounts counts = tx.inTransaction(em -> {
    int reviews = em.createQuery(
        "DELETE FROM Review r WHERE r.book.id = :bookId"
    )
    .setParameter("bookId", bookIdWithReviews)
    .executeUpdate();

    int books = em.createQuery(
        "DELETE FROM Book b WHERE b.id = :bookId"
    )
    .setParameter("bookId", bookIdWithReviews)
    .executeUpdate();

    em.clear();

    return new RemovalCounts(reviews, books);
});

assertEquals(2, counts.reviews());
assertEquals(1, counts.books());
```

Then use a fresh context to verify both Book and Reviews are gone while Author remains.

### Why Not Make FK Violation the Sole Success Criterion?

Because the DB might have `ON DELETE CASCADE` in another environment, or migrations might differ from tests. If a test explicitly verifies FK protection of dependents, use the matching test schema. If the use case allows DB cascade, test that Reviews vanish properly without impacting independent data.

## 36. Test 3: Managed Entity Becomes Stale

A test illustrating the scenario:

```java
@Test
void bulkDeleteDoesNotUpdateOldJavaReference() {
    Long bookId = seedBookWithoutReviews();

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        Book book = em.find(Book.class, bookId);
        assertNotNull(book);

        String oldTitle = book.getTitle();

        int count = em.createQuery(
            "DELETE FROM Book b WHERE b.id = :id"
        )
        .setParameter("id", bookId)
        .executeUpdate();

        assertEquals(1, count);

        // The old Java object does not disappear from the heap automatically.
        assertEquals(oldTitle, book.getTitle());

        // Stop using the managed graph before re-reading the DB.
        em.clear();

        assertNull(em.find(Book.class, bookId));

        em.getTransaction().commit();
    } finally {
        em.close();
    }
}
```

The test proves the difference between a Java reference held in a variable and data in the DB. Never write code expecting `bulk DELETE` to turn `book` into `null` or automatically invoke `remove(book)` in the context.

If the test needs to be more portable across providers, focus assertions on the **deleted count and results from a fresh context after commit**, rather than internal context state immediately following bulk DML. The Java reference remains alive because no Java operation clears local variables/objects.

## 37. Test 4: Bulk DELETE Rollback

```java
@Test
void rollbackPreservesDatabaseRow() {
    Long bookId = seedBookWithoutReviews();

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        int deleted = em.createQuery(
            "DELETE FROM Book b WHERE b.id = :id"
        )
        .setParameter("id", bookId)
        .executeUpdate();

        assertEquals(1, deleted);

        em.getTransaction().rollback();
    } finally {
        em.close();
    }

    EntityManager verify = emf.createEntityManager();
    try {
        assertNotNull(verify.find(Book.class, bookId));
    } finally {
        verify.close();
    }
}
```

Inside the transaction, SQL DELETE may have executed. However, a successful rollback reverts transactional changes. Checking after rollback with a **fresh context** accurately reflects the test's intent.

If another database transaction concurrently modifies/deletes that Book, the test needs fixture isolation so causes are not confused.

## 38. Test 5: Bulk DELETE Does Not Run Entity Callbacks

Suppose `Book` has:

```java
@PreRemove
void beforeRemove() {
    // Call audit hook or increment test counter.
}
```

When a test needs to prove the difference, an `EntityListener` can be configured per the test mechanism to count callback invocations in two cases:

1. `em.remove(book)` then flush/commit.
2. `DELETE FROM Book b WHERE b.id = :id` then `executeUpdate`/commit.

Expectation under JPA semantics: bulk DELETE **does not trigger `@PreRemove` callbacks for each deleted Book**. However, verifying listener side effects must be isolated per test and transaction; global static counters can cause races when tests run in parallel.

If the application uses a dedicated audit framework or provider extension, inspect audit rows/DB triggers as well to verify which mechanism is actually responsible.

## 39. Test 6: Tenant Boundary and Filter Conditions

If `Book` has `tenantId`, create fixture:

```text
Tenant A: Book #1 ARCHIVED, createdAt=2020
Tenant A: Book #2 ACTIVE,   createdAt=2020
Tenant B: Book #3 ARCHIVED, createdAt=2020
```

JPQL:

```java
"DELETE FROM Book b " +
"WHERE b.tenantId = :tenantId " +
"AND b.status = :status " +
"AND b.createdAt < :cutoff"
```

Assert:

- Book #1 is deleted.
- Book #2 remains.
- Book #3 remains.
- `deleted == 1`.
- No dependent/shared data is improperly affected.

**This is an authorization boundary test**, not merely a SQL test. The `tenantId` field must be declared in the project's entity/migration when applying this example.

## 40. Inspecting Actual SQL and Performance

A JPA provider may emit:

```sql
DELETE FROM books
WHERE status = ?
  AND created_at < ?;
```

This is only illustrative. With inheritance, dialects, filters, and specific mappings, the SQL may differ or comprise multiple statements.

When analyzing:

- Enable appropriate SQL logging/statistics.
- Observe statement counts.
- Confirm bind parameters match status/cutoff/tenant.
- Check indexes on filter columns.
- Inspect the execution plan.
- Monitor transaction duration, locks, WAL/log volume, and replication lag.
- Verify FK/dependent handling.
- Measure across multiple batches rather than a single small deletion.

### What Do Indexes Mean Here?

Query:

```sql
DELETE FROM books
WHERE status = ?
  AND created_at < ?;
```

may benefit from an index supporting filtering by `status`/`created_at`, yet DELETE cost also includes updating indexes, foreign key checks, triggers, and DB maintenance. Not every index speeds up DELETE: too many indexes make each deletion more expensive to maintain.

Therefore, measure on production-like data and review the DB execution plan.

## 41. Deletion Strategy Decision Matrix

| Scenario | Typically Suitable Approach |
| --- | --- |
| Delete one managed Book needing callbacks | `em.remove(book)` |
| Bulk delete independent Books by condition | JPQL bulk DELETE |
| Delete Books with Reviews requiring Review callbacks | Delete via JPA lifecycle in batches |
| Delete Books with Reviews, no callbacks needed, DB has FK | Delete Reviews first in transaction or intentional DB cascade |
| Delete by ID and expected version | JPQL DELETE with version predicate + check affected count |
| Delete millions of records, must limit locks | Batch by IDs/transactions |
| Need DB-specific DELETE JOIN/LIMIT syntax | Controlled native SQL with dialect tests |
| Need soft delete/restore | Bulk flag UPDATE or domain workflow |
| Need audit and legal retention | Archive/purge workflow + audit/outbox |
| Context holds many managed Books | Separate context, deliberate flush/clear |
| Shared target still in use | Delete only owned entities/associations, keep shared target |
| Multi-tenant system | Trusted tenant predicate and tests preserving other tenants' data |

---

## 42. Common Mistakes

### Mistake 1: Writing SQL Table Names in JPQL

```java
em.createQuery("DELETE FROM books WHERE status = 'ARCHIVED'");
```

If `books` is a table name, JPQL finds no matching entity. Use `Book` and Java properties, or switch to `createNativeQuery` when SQL is desired.

### Mistake 2: Using `getResultList()` to Delete

JPQL DELETE must be executed via `executeUpdate()`, not `getResultList`/`getSingleResult`.

### Mistake 3: Forgetting the Transaction

Bulk DELETE requires an appropriate transaction. For resource-local, call begin/commit/rollback; for Spring/JTA, use the transaction manager.

### Mistake 4: Forgetting WHERE

`DELETE FROM Book` can delete all Books of the entity type. Guard tenant/status/cutoff and batch boundaries.

### Mistake 5: Thinking Cascade REMOVE Still Runs

JPQL bulk DELETE does not invoke `em.remove()` per Book, so it does not automatically cascade to Reviews via JPA.

### Mistake 6: Thinking `orphanRemoval` Is a DB Trigger

`orphanRemoval = true` does not automatically clean up child rows when a parent is deleted by bulk DML; FKs must be handled separately.

### Mistake 7: Using Bulk DELETE and Expecting `@PreRemove` to Run

Bulk DML does not trigger per-entity callbacks like regular `remove` operations.

### Mistake 8: Forgetting Stale First-Level Cache

Loading a Book before bulk DELETE means getters/`find` in the same context afterward may use stale state. Use `clear` or a new context.

### Mistake 9: Calling `clear()` While Pending Changes Exist

`clear` can discard unflushed changes. Decide what needs saving before detaching.

### Mistake 10: Thinking `@Version` Checks Automatically

Bulk DELETE does not automatically check each managed Book's version. Add a `WHERE` version condition intentionally when optimistic checking is needed.

### Mistake 11: Using `setMaxResults(100)` as a DELETE LIMIT

Not portable. Select IDs with an ordered limited `SELECT`, then `DELETE` in batches inside an appropriate transaction.

### Mistake 12: Deleting Dependents in a Separate Transaction

If the child DELETE commits and the parent DELETE fails, the graph is broken. Use the same transaction when atomicity is needed.

### Mistake 13: Selecting IDs and Deleting Without Considering Concurrent Changes

Status can change between selecting targets and deleting. Use appropriate conditions/locking/isolation.

### Mistake 14: Querying the Wrong Tenant

A syntactically valid DELETE can wipe another tenant's data. Tenant conditions must come from a trusted authorization context.

### Mistake 15: Asserting Only the Deleted Row Count

`deleted == 1` does not prove the right entity was deleted. Check that the target ID is gone and protected IDs remain.

### Mistake 16: Verifying in the Same Persistence Context

An old managed `Book` may be stale; post-commit checks must use a new `EntityManager`.

### Mistake 17: Thinking Rollback Reverts Setters

Database rollback reverts transactional DB changes; Java objects do not automatically revert to their initial state.

### Mistake 18: Automatically Calling `merge()` on a Bulk-Deleted Book

A stale graph can cause exceptions or unexpected persistence behavior. Do not reuse deleted entities as active data.

### Mistake 19: Using DB Cascade While Expecting Java Callbacks

`ON DELETE CASCADE` operates in the database; it does not automatically run JPA `@PreRemove` for dependent rows.

### Mistake 20: Using JPQL DELETE When Business Only Wants Archiving

`DELETE` removes rows physically; if recovery/retention is needed, use a soft-delete/retention workflow.

## 43. Practice Exercises

### Exercise 1: Basic Syntax

**Requirement:** Delete all Books with `status = ARCHIVED` and `createdAt` before `2023-01-01`.

**Suggested Answer:**

```java
int deleted = em.createQuery(
    "DELETE FROM Book b " +
    "WHERE b.status = :status " +
    "AND b.createdAt < :cutoff"
)
.setParameter("status", BookStatus.ARCHIVED)
.setParameter("cutoff", LocalDateTime.of(2023, 1, 1, 0, 0))
.executeUpdate();
```

Execute within a transaction with proper commit/rollback.

### Exercise 2: Return Type

**Question:** Does `executeUpdate()` return `List<Book>` or `int`?

**Answer:** It returns `int`, indicating the number of deleted entities per the query contract. It does not return deleted `Book` instances.

### Exercise 3: Callbacks

`@PreRemove` is on `Book`; a job uses JPQL DELETE.

**Question:** Does the callback run automatically for every Book?

**Answer:** No. Bulk DML bypasses per-entity lifecycle callbacks. If execution is mandatory, use `em.remove()` in batches or design independent auditing.

### Exercise 4: OrphanRemoval

`Book` has a list of `Review` with `orphanRemoval = true`. Bulk DELETE on `Book` fails due to foreign key.

**Question:** Why?

**Answer:** Bulk DELETE does not automatically trigger JPA orphan removal/cascading. Reviews still reference Book in the DB. Delete Reviews first in the same transaction or use DB cascade if policy allows.

### Exercise 5: Stale Managed Entity

Book #42 is loaded, then JPQL bulk DELETE removes Book #42.

**Question:** Does `book.getTitle()` still returning old data prove DELETE failed?

**Answer:** No. The Java object still exists. Verify from a fresh context after commit.

### Exercise 6: Flush and Clear

A service updates the price of Book #43, then bulk-deletes old Books and calls `em.clear()`.

**Question:** What is the risk if the price change was not flushed?

**Answer:** `clear()` can detach Book #43 and discard the pending change. Decide whether to flush before bulk/clear or split units of work.

### Exercise 7: Delete by Author

**Requirement:** Delete Books by Author named "An" using JPQL without a direct `JOIN` in the outer DELETE.

**Hint:**

```java
"DELETE FROM Book b " +
"WHERE b.author IN (" +
"  SELECT a FROM Author a WHERE a.name = :name" +
")"
```

If Books have Reviews and the FK does not cascade, dependents must still be handled.

### Exercise 8: Version

Book #42 has version 5; the client sends `expectedVersion` 4.

**Question:** Which query rejects deletion when the version mismatches?

**Answer:**

```java
"DELETE FROM Book b " +
"WHERE b.id = :id AND b.version = :expectedVersion"
```

Bind `expectedVersion=4` and check for count `0`. Handle not-found vs. unauthorized per policy.

### Exercise 9: Limiting to 100 Rows

**Question:** Can you rely on `setMaxResults(100)` on JPQL DELETE?

**Answer:** No. Select up to 100 IDs with an ordered `SELECT`, then `DELETE` via `IN :ids` in an appropriate transaction; account for concurrency and child rows.

### Exercise 10: Rollback

Bulk DELETE returns 12 and the transaction then rolls back.

**Question:** Can we claim 12 Books were durably deleted?

**Answer:** No. On a successful rollback, DB changes within the transaction are reverted. `executeUpdate()` is not a commit.

### Exercise 11: Tenant

Two tenants have `ARCHIVED` Books at the same timestamp. The cleanup job runs for tenant A.

**Question:** What must be tested?

**Answer:** Eligible Books of tenant A are deleted; all Books of tenant B remain. Do not assert only the deleted count.

### Exercise 12: SQL Statements and Entity Count

`JOINED` inheritance is used; the provider issues two SQL DELETE statements to delete one entity type.

**Question:** Must `executeUpdate()` equal the sum of SQL row counts from the two DELETE statements?

**Answer:** No. The contract specifies the number of affected entities; physical SQL rows/statements depend on mapping/provider.

### Exercise 13: Soft Delete

Business requires Books to remain restorable for 30 days.

**Question:** Is physical bulk DELETE suitable immediately when a user clicks Delete?

**Answer:** Usually not. Mark as deleted/archived and physically purge after retention per policy.

### Exercise 14: Batch Deletion Without Increasing OFFSET

A job deletes 500 eligible Books per batch. After the first batch, the next query uses `OFFSET 500`.

**Question:** Why can records be skipped?

**Answer:** The result set shrinks due to deletion; `OFFSET 500` skips records that shifted to the front of the remaining set. Take the first page each iteration or use an appropriate keyset strategy.

### Exercise 15: Auditing

The system needs to know the exact Book IDs just deleted. Bulk DELETE returns only a count.

**Question:** How should this be designed?

**Answer:** Select/record IDs or audit rows consistently with the transaction prior to deletion; do not infer IDs from `executeUpdate()`. Under concurrency, control the target set so audits match the actually deleted data.

---

## 44. Pre-Execution Checklist for JPQL Bulk DELETE

1. **Is it an entity name or a table name?** JPQL uses entity names.
2. **Is the WHERE clause tight enough?** Tenant, status, cutoff, retention predicates?
3. **If there is no WHERE clause, do you really intend to delete every entity of this type?**
4. **Is the query executed via `executeUpdate()`?**
5. **Is a transaction active and has the persistence context joined properly?**
6. **Are parameters bound with the right types, avoiding unvalidated string concatenation?**
7. **Are there dependent child rows with foreign keys?**
8. **Are you expecting JPA cascade/`orphanRemoval` that bulk DELETE will not run?**
9. **If children must be deleted first, are all steps in the same transaction?**
10. **Are there shared entities that must not be deleted (Author, Product, Category, etc.)?**
11. **Are there DB `ON DELETE CASCADE` rules or triggers to account for?**
12. **Are lifecycle callbacks, auditing, or domain events required?**
13. **Does `@Version`/optimistic locking need explicit checking?**
14. **Will loaded managed entities become stale after DELETE?**
15. **Are there pending managed changes to flush before `clear`?**
16. **Who owns the `EntityManager` and who is allowed to clear it?**
17. **Are there second-level/query/application caches needing invalidation?**
18. **Is `setMaxResults` being misused as a DELETE LIMIT?**
19. **Does the ID list exceed bind parameter limits?**
20. **Is the DELETE small enough not to hold locks/transactions too long?**
21. **Are there dry-run counts/guardrail thresholds and a kill switch for cleanup jobs?**
22. **Is concurrency controlled between selecting IDs and executing DELETE?**
23. **Is there a clear rollback/retry policy for constraint/deadlock errors?**
24. **Are soft delete/retention/legal holds honored before physical purge?**
25. **Are post-commit results tested in a fresh context?**
26. **Are rollback and not-found/zero-result cases tested?**
27. **Are non-matching records tested to confirm preservation?**
28. **Are tests verifying no accidental deletion of other tenants or shared targets?**
29. **Have SQL, DB locking, WAL, and replication lag been measured on realistic data?**
30. **Is there an appropriate recovery path or audit trail for critical data?**

This checklist does not require every job to be complex. It helps identify boundaries where a deceptively brief `DELETE` statement can break entity lifecycle guarantees and data integrity.

## Conclusion

**JPQL bulk DELETE** is an efficient tool for deleting many entities by condition:

```java
int affected = em.createQuery(
    "DELETE FROM Book b WHERE b.status = :status"
)
.setParameter("status", BookStatus.ARCHIVED)
.executeUpdate();
```

It uses **JPA entity names and properties**, executes via **`executeUpdate()`** inside a transaction, and returns the number of affected entities. Because it avoids loading individual entities, bulk DELETE is well-suited for cleanup jobs and high-volume deletions.

However, what determines correctness is what bulk DELETE **does not do**: it does not automatically apply per-entity cascade REMOVE/`orphanRemoval`, does not automatically invoke `@PreRemove`/`@PostRemove`, does not automatically enforce `@Version` optimistic locking like `em.remove()`, and does not synchronize managed objects already in the persistence context. Database foreign keys, DB cascades, and triggers still remain active per the schema.

For graphs with dependent entities, **delete children first in the same transaction**, use DB cascades intentionally, or choose `em.remove()` when lifecycle semantics matter. For contexts holding existing state, decide whether to **flush before and clear after** when appropriate, or use a fresh transaction/`EntityManager` to avoid stale state. For high-volume deletion jobs, ensure batching, concurrency control, tenant boundaries, retention, auditing, and rollback safety.

Keep four questions in mind before every bulk DELETE: **"Which entities do I actually intend to delete? Which entities/relationships must be preserved? Will the persistence context still reflect the DB afterward? Have I verified the post-commit outcome in a fresh context?"** Answering them clearly lets you leverage the performance of JPQL DELETE without sacrificing data integrity and safety.
