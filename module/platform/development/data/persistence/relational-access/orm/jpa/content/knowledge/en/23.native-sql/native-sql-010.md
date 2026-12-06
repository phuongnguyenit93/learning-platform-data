# Testing Interactions Between Native Queries, Flush, and In-Context Data

In JPA, the **persistence context** holds *managed* entities, tracks their changes, and coordinates with the database within a transaction. When using JPQL/Criteria, the JPA provider has full entity-mapping metadata to execute queries. However, applications can also execute **native SQL** via `EntityManager.createNativeQuery(...)`, running SQL directly against database tables, columns, and dialect syntax.

This introduces two easily confused issues:

1. **An entity changed in memory, but SQL has not been flushed yet:** what value does a native `SELECT` observe? Does executing a native query cause the provider to flush pending changes?
2. **Native SQL modified or deleted database rows, while the persistence context still holds old entities:** will a subsequent `find()` or getter call see the new value? Is there a risk of dirty checking overwriting changes just made by native SQL?

These two directions of interaction are asymmetric. **Flushing pushes persistence context state down to the database; it does not automatically pull changes made by native SQL back into managed Java objects.**

A simple illustration:

```java
Book book = em.find(Book.class, 42L);
book.rename("Deep Dive JPA");

Object result = em.createNativeQuery(
    "SELECT title FROM books WHERE id = ?"
).setParameter(1, 42L)
 .getSingleResult();
```

If `book` remains managed, `rename()` mutates Java state. The value observed by the native `SELECT` depends on whether changes were synchronized prior to the query, the flush mode, the transaction, and the provider.

In the opposite direction:

```java
Book book = em.find(Book.class, 42L);

em.createNativeQuery(
    "UPDATE books SET title = ? WHERE id = ?"
).setParameter(1, "Title modified by SQL")
 .setParameter(2, 42L)
 .executeUpdate();

String title = book.getTitle();
```

The native `UPDATE` may have modified the database row within the transaction, **yet getters on `book` can still return the old title**. JPA does not automatically refresh every managed instance whenever an arbitrary SQL statement mutates data.

The lesson **“Testing Interactions Between Native Queries, Flush, and In-Context Data”**, in the **Native SQL** chapter of **Data Persistence Relational Access ORM JPA**, shows how to build a sound mental model, inspect actual SQL, structure transactions, and write integration tests to avoid stale reads, lost updates, constraint failures, and stale persistence contexts.

Code snippets use `jakarta.persistence`; older JPA projects use `javax.persistence`. Certain native-query optimizations are *provider-specific*, so whenever drawing conclusions about SQL count or statement ordering, test against your exact JPA provider, JDBC driver version, and database.

---

## 1. Three State Layers to Distinguish

A JPA operation can simultaneously involve three layers:

| Layer | Example state | Key point |
| --- | --- | --- |
| Java object | `book.title = "New"` | Setter modified the object; does not prove the database holds the new value |
| Persistence context | Managed Book #42 marked dirty | Tracks state/identity for flushing, not a live mirror of every DB change |
| Database transaction | Row `books.id = 42` with SQL-written value | SQL may have executed while the transaction remains uncommitted |

Timeline:

```text
                 JAVA / PERSISTENCE CONTEXT                 DATABASE
                        │                                     │
T0: em.find(42)         ├──────── SELECT ───────────────────►│
                        │◄─────── Book(title="A") ──────────┤
                        │                                     │
T1: book.rename("B")    │ managed Book(title="B")             │ title="A"
                        │                                     │
T2: em.flush()          ├──────── UPDATE title="B" ─────────►│ title="B"
                        │                                     │ (uncommitted)
T3: native SQL UPDATE   ├──────── UPDATE title="C" ─────────►│ title="C"
                        │                                     │ (uncommitted)
T4: book.getTitle()     │ may still return "B"                │ title="C"
                        │                                     │
T5: commit              ├──────── COMMIT ───────────────────►│
                        │                                     │
```

At T2, the provider **pushes** context state down to the DB via flush. At T3, native SQL mutates the DB **outside per-entity dirty checking**. Thus, at T4, a mismatch can exist between the Java object and the database row inside the same transaction.

No general JPA rule dictates that a native `UPDATE` invokes setters on `book` or updates all internal dirty-checking snapshots held by the provider.

## 2. Concepts That Must Not Be Conflated

### 2.1. Dirty Checking

With a managed entity:

```java
Book book = em.find(Book.class, 42L);
book.rename("New title");
```

The JPA provider can detect modifications on persistent attributes and emit an `UPDATE` at an appropriate flush point. Standard JPA has no `EntityManager.update(book)` method.

### 2.2. Flush

```java
em.flush();
```

`flush()` asks the provider to synchronize necessary persistence context changes to the database within an active transaction. It may emit `INSERT`, `UPDATE`, `DELETE`, or SQL touching collections and join tables.

**Flush is not commit.**

### 2.3. Commit

```java
em.getTransaction().commit();
```

When a resource-local transaction commits successfully, SQL changes executed inside that transaction become durable. In JTA/Spring, the transaction manager handles commits rather than the application calling `getTransaction()` directly.

### 2.4. Refresh

```java
em.refresh(book);
```

`refresh()` reloads the state of a **managed entity** from the database under JPA semantics, overwriting in-memory state with fetched values. It works in the opposite direction of flush: **refresh pulls data from the database into the entity; flush pushes entity state down to the database**.

### 2.5. Clear

```java
em.clear();
```

`clear()` detaches all managed entities from the persistence context. It is not `rollback()`, nor does it revert fields on mutated Java objects; unflushed pending changes can be lost.

### Synchronization Direction Table

| Operation | Primary direction of effect | What must NOT be inferred |
| --- | --- | --- |
| Setter on managed entity | Java object mutated; context tracks | SQL has already executed |
| `em.flush()` | Context → database | Committed, or pulled external SQL changes back |
| `em.refresh(book)` | Database → managed Book | Entire context refreshed |
| `em.clear()` | Drops managed state from context | Database rolled back |
| Native `SELECT` | Database/query → scalar, array, or mapped entity | Two-way sync of all managed state |
| Native `UPDATE`/`DELETE` | Direct SQL → database | Managed objects/snapshots updated |
| Successful `commit()` | Finalizes transaction | Stale objects automatically repaired |

---

## 3. Entity and Schema Used Throughout

Suppose a book management application defines:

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

    @Column(nullable = false)
    private boolean published;

    protected Book() {}

    public Book(String title, BigDecimal price) {
        rename(title);
        changePrice(price);
        this.published = false;
    }

    public Long getId() { return id; }

    public Long getVersion() { return version; }

    public String getTitle() { return title; }

    public BigDecimal getPrice() { return price; }

    public boolean isPublished() { return published; }

    public void rename(String newTitle) {
        if (newTitle == null || newTitle.isBlank()) {
            throw new IllegalArgumentException("Invalid title");
        }
        title = newTitle.trim();
    }

    public void changePrice(BigDecimal newPrice) {
        Objects.requireNonNull(newPrice, "price");
        if (newPrice.signum() < 0) {
            throw new IllegalArgumentException("Negative price");
        }
        price = newPrice;
    }

    public void publish() {
        published = true;
    }
}
```

Illustrative schema:

```sql
CREATE TABLE books (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    version BIGINT NOT NULL,
    title VARCHAR(200) NOT NULL,
    price DECIMAL(14, 2) NOT NULL,
    published BOOLEAN NOT NULL
);
```

ID generation and boolean syntax vary by RDBMS. Initial sample data:

| id | version | title | price | published |
| ---: | ---: | --- | ---: | --- |
| 42 | 3 | Basic JPA | 150000.00 | false |
| 43 | 1 | Advanced SQL | 210000.00 | true |

Note that `@Version` provides optimistic locking only when the provider executes entity operations under matching ORM semantics. **Hand-written bulk native UPDATEs do not automatically increment or check version.**

## 4. Two Asymmetric Divergence Directions Must Be Tested Separately

### Direction A: Dirty Context → Native SELECT

```text
book.rename("B")
      │
      ▼
Persistence context: "B"
Database:            "A"
      │
      ▼
native SELECT title
      │
      ├── If flushed before SELECT: DB has "B" → query sees "B"
      └── If not yet flushed:       DB has "A" → query may see "A"
```

Testing question: **does the native query reflect pending managed changes according to the current flush mode and transaction?**

### Direction B: Native UPDATE → Stale Managed Entity

```text
em.find(Book, 42) → managed Book.title="A"
      │
      ▼
native UPDATE books SET title="C"
      │
      ▼
Database:            "C"
Persistence context: "A" (may remain unchanged)
      │
      ▼
book.getTitle()       → may return "A"
em.find(Book, 42)    → may return same Book "A"
      │
      ▼
refresh / fresh context → reads "C" per transaction/cache policy
```

Testing question: **does native SQL updating the database automatically update managed objects already sitting in the persistence context?**

These two scenarios require different control operations. **You cannot use `flush()` to fix stale managed entities caused by native SQL.** Conversely, `refresh()` does not replace syncing pending changes before a native SELECT that needs read-your-writes.

---

## 5. What Can a Native SELECT Read Before Flush?

Suppose a transaction is active and the entity is managed:

```java
em.getTransaction().begin();

Book book = em.find(Book.class, 42L);
book.rename("Advanced JPA");

Object titleFromSql = em.createNativeQuery(
    "SELECT title FROM books WHERE id = ?"
).setParameter(1, 42L)
 .getSingleResult();

em.getTransaction().commit();
```

In Java:

```java
book.getTitle() // "Advanced JPA"
```

However, the native query runs SQL against the database, where the renamed value may not yet be synchronized.

Under `FlushModeType.AUTO`, when the persistence context is joined to a transaction, the provider must ensure pending changes that could affect query results are accounted for during query execution under JPA semantics. A common mechanism is **flushing before executing the native SELECT**. Nonetheless, provider implementation, query API used, mappings, and execution strategies can influence when and what SQL is emitted.

Therefore, **do not design applications assuming “native SELECT always auto-flushes every dirty entity”** or “native SELECT never flushes”. Understand standard flush-mode guarantees, any extensions in use, and verify behavior on your specific provider.

### What If Business Logic Requires Native SQL to See Recent Changes?

Use an active transaction and flush explicitly at a clear boundary:

```java
em.getTransaction().begin();

Book book = em.find(Book.class, 42L);
book.rename("Advanced JPA");

em.flush(); // Synchronize pending changes within the transaction.

String titleFromSql = (String) em.createNativeQuery(
    "SELECT title FROM books WHERE id = ?"
).setParameter(1, 42L)
 .getSingleResult();

em.getTransaction().commit();
```

Within a transaction running over the same database connection/transaction manager, the native SELECT observes flushed changes from its own transaction per DB rules. Yet **flush does not alter transaction isolation**, and whether another transaction sees new values still depends on commit and isolation levels.

### Beware of Mechanisms Not Sharing the Same Transaction

If native SQL executes over a **different** JDBC connection outside the JPA transaction, flushing JPA earlier does not allow that separate connection to observe uncommitted data. Integration tests must exercise the exact execution path used by the application and verify transaction boundaries and connection participation.

## 6. `FlushModeType.AUTO` and `COMMIT`

JPA defines:

```java
FlushModeType.AUTO
FlushModeType.COMMIT
```

Configurable on `EntityManager`:

```java
em.setFlushMode(FlushModeType.AUTO);
```

Or per individual query:

```java
Query query = em.createNativeQuery(
    "SELECT title FROM books WHERE id = ?"
);

query.setFlushMode(FlushModeType.COMMIT);
query.setParameter(1, 42L);
Object value = query.getSingleResult();
```

### `AUTO`

When the persistence context is joined to a transaction, `AUTO` requires relevant pending changes that could affect query results to be taken into account during query processing. The provider may:

- Flush necessary changes down to the database.
- Use another mechanism to uphold query semantics if supported by the implementation.

JPA does not require emitting every `UPDATE`/`INSERT`/`DELETE` before **every** `SELECT` if the query is unrelated. With native SQL, determining table dependencies is harder than with JPQL/Criteria, so providers often take a more conservative approach.

### `COMMIT`

Under `COMMIT`, the effect of pending persistence context changes on queries **before commit** does not carry the same guarantee as `AUTO`. Do not rely on native SELECT results under `COMMIT` to conclude with certainty whether unflushed values are reflected.

At the same time:

> `COMMIT` is not a promise that the provider will never execute SQL writes before `commit()` is called.

For example, with `GenerationType.IDENTITY`, the provider may execute an `INSERT` early to obtain the generated ID. An explicit `em.flush()` also still pushes changes when called inside a transaction, and providers may follow their own execution strategies.

### Comparison Matrix

| Question | `AUTO` | `COMMIT` |
| --- | --- | --- |
| Must query account for relevant pending changes under JPA guarantees? | Yes, in a joined transaction | No equivalent `AUTO` guarantee |
| Can a native SELECT trigger a flush? | Yes | Depends on provider and context; never assume absolutely |
| Does explicit `em.flush()` take effect? | Yes | Yes |
| Does every query emit all UPDATEs? | No | No |
| Guaranteed zero SQL writes before commit? | No | No |
| Does it refresh stale managed entities altered by native SQL? | No | No |
| Does it change DB isolation level? | No | No |

The final point is often overlooked: **flush mode governs when pending JPA state affects queries; it is not an invalidation mechanism for the entire context after native DML**.

## 7. Why Providers Handle Native Queries Differently from JPQL

In JPQL:

```java
em.createQuery(
    "SELECT b FROM Book b WHERE b.title = :title",
    Book.class
);
```

The provider knows the `Book` entity model and mappings, allowing it to analyze which tables and query spaces the query touches.

In native SQL:

```java
em.createNativeQuery(
    "SELECT b.title FROM books b WHERE b.id = ?"
);
```

the provider receives a raw SQL string. The query might contain:

- CTEs (`WITH`).
- Views or materialized views.
- Subqueries and window functions.
- Stored procedures.
- Database functions with side effects.
- Tables, join tables, and secondary tables not visible in query metadata.
- Dynamic SQL or dialect-specific syntax.

Hence, **how accurately a provider knows which tables a query depends on can vary**. Some providers flush conservatively before native queries; some offer extension APIs to declare query spaces or synchronized entities.

### Differences Between Standard `EntityManager` and Provider-Specific APIs

With Hibernate, for instance, native-query synchronization through **JPA `EntityManager`** can differ from using **Hibernate `Session`** directly; versions and options like `addSynchronizedEntityClass`/`addSynchronizedQuerySpace` affect auto-flush behavior.

Two consequences follow:

1. Do not take an example using `Session.createNativeQuery(...)` and assume every `EntityManager.createNativeQuery(...)` behaves identically.
2. When using provider extensions to optimize flushing, document the API, provider/version, and declared query spaces, and re-run integration tests on upgrades.

**No blanket statement like “native queries always flush” or “native queries never flush” holds across all APIs, modes, transactions, and providers.**

## 8. Must an Unrelated Query Flush?

Suppose the application modifies `Book` while reading the `Category` table:

```java
Book book = em.find(Book.class, 42L);
book.rename("New title");

List<?> categories = em.createNativeQuery(
    "SELECT category_code FROM categories"
).getResultList();
```

Changing `books.title` might not affect `categories` results. An optimizing provider might skip flushing if it is certain the query does not depend on dirty tables.

Still, native SQL complicates dependency detection. Providers may flush conservatively because:

- Not all referenced tables or views are known.
- Triggers or functions may contain hidden logic.
- Pending changes may affect join, secondary, or collection tables.
- The provider does not perform native query-space analysis.
- Configuration favors broader flushing.

Do not rely on “two different tables definitely will not flush” as a business contract.

Conversely, if a query **can depend on pending edits**, prioritize correctness before optimizing flush counts. Query-space optimization is provider-specific and should be measured via SQL logs.

## 9. Native `COUNT` Can Also Be Affected by Pending `INSERT`s

Suppose 10 `Book` rows already exist in category `JAVA`:

```java
em.getTransaction().begin();

Book newBook = new Book(
    "Advanced JPA",
    new BigDecimal("250000")
);

em.persist(newBook);

Number rawCount = (Number) em.createNativeQuery(
    "SELECT COUNT(*) FROM books"
).getSingleResult();

em.getTransaction().commit();
```

If the `INSERT` remains pending when native `COUNT` executes, the database might not contain the new row yet. Under `AUTO` in a joined transaction, pending changes affecting the query must be handled properly; the provider may flush before running the query.

However, because the example entity uses `IDENTITY`, the `INSERT` can also execute immediately to retrieve the ID, even before the query runs. Therefore, **merely observing that `COUNT` includes the new book does not prove the query triggered a flush**.

To observe the actual SQL behavior:

- Enable SQL logging or provider statistics.
- Know the ID generation strategy.
- Distinguish an `INSERT` triggered by `persist()` from a flush triggered by a query.
- Keep transaction boundaries explicit.
- Test query-triggered flushing using dirty `UPDATE`/`DELETE` operations on pre-existing entities rather than `IDENTITY` inserts.

### Targeted Testing

To verify that `AUTO` accounts for pending updates, load an existing persisted `Book`, modify a field, and run a native `SELECT` filtering on **that exact field**. This avoids noise from `IDENTITY` inserts.

## 10. A Native Query Can Surface Write Failures at the `SELECT` Line

Suppose the database enforces a unique constraint:

```sql
ALTER TABLE books
ADD CONSTRAINT uq_books_title UNIQUE (title);
```

Code:

```java
em.getTransaction().begin();

Book book = em.find(Book.class, 42L);
book.rename("Title already used by another book");

Object count = em.createNativeQuery(
    "SELECT COUNT(*) FROM books"
).getSingleResult();

em.getTransaction().commit();
```

If query-triggered flushing emits an `UPDATE` prior to the `SELECT`, the database can throw a constraint violation **on `getSingleResult()`**, even though the `SELECT` SQL itself has no syntax errors.

Similarly, a native query can become the point where errors surface from:

- `NOT NULL` violations from pending `INSERT`/`UPDATE`.
- `UNIQUE` constraint violations.
- Foreign key violations.
- Optimistic lock conflicts on managed entities.
- Lock timeouts or deadlocks when pending SQL flushes.
- Database conversion or check-constraint failures.

When debugging, inspect the **write SQL emitted immediately before the query**, rather than blaming the `COUNT` SELECT for corrupting data.

### Do Not Mask Errors by Arbitrarily Switching `AUTO` to `COMMIT`

Calling `setFlushMode(COMMIT)` may defer when the failure appears. However, if the state is invalid, the error will still trigger at commit or on a later flush. **Flush mode cannot fix invalid data, broken mappings, or flawed transaction logic.**

---

## 11. How Native `UPDATE` Creates Stale Managed Entities

This is the second major interaction direction.

```java
em.getTransaction().begin();

Book book = em.find(Book.class, 42L);
String before = book.getTitle();  // e.g., "Basic JPA".

int affected = em.createNativeQuery(
    "UPDATE books SET title = ? WHERE id = ?"
).setParameter(1, "Updated by SQL")
 .setParameter(2, 42L)
 .executeUpdate();

String after = book.getTitle();

em.getTransaction().commit();
```

Assuming `affected` is 1, native SQL wrote the change to the DB inside the transaction, yet `book` may still hold:

```text
book.getTitle() = "Basic JPA"
```

because the JPA provider does not automatically infer which managed fields were altered by the SQL, unless a specific provider synchronization/invalidation mechanism handles it.

Key points:

- `executeUpdate()` runs bulk/native DML, not `book.rename(...)`.
- Do not rely on `book.getTitle()` to confirm the effect of native SQL.
- Do not assume `em.find(Book.class, 42L)` will re-read the DB if that `Book` is already managed.
- Continuing to update a stale entity risks conflicts or overwrites.

### Why Can `find()` Return Stale Data?

The persistence context maintains an identity map: within one context, a persistent identity typically maps to a single managed representative.

```java
Book sameBook = em.find(Book.class, 42L);

System.out.println(book == sameBook); // Usually true for the same managed identity.
```

The provider can return the already-managed object without emitting a new SQL SELECT. Thus `sameBook.getTitle()` may still reflect old state despite the native UPDATE.

**`find()` is not a “bypass cache and reload from database” command under all circumstances.**

## 12. Native SELECT Returns a Fresh Scalar While Getters Stay Stale

Within the same transaction:

```java
Book book = em.find(Book.class, 42L);

em.createNativeQuery(
    "UPDATE books SET title = ? WHERE id = ?"
).setParameter(1, "Changed by SQL")
 .setParameter(2, 42L)
 .executeUpdate();

String dbTitle = (String) em.createNativeQuery(
    "SELECT title FROM books WHERE id = ?"
).setParameter(1, 42L)
 .getSingleResult();

String objectTitle = book.getTitle();
```

One possible outcome:

```text
dbTitle     = "Changed by SQL"
objectTitle = "Basic JPA"
```

This is **not necessarily a database read bug**. The native scalar query reads a value via SQL, whereas `book.getTitle()` returns the Java state of the managed entity. The two channels have not been synchronized back from the DB to the Java object.

This diagnostic pattern is useful: if a native scalar SELECT sees the new value while the managed getter returns the old one, check for **first-level cache / stale persistence context**.

### Not Every Native SELECT Returns a Scalar

```java
em.createNativeQuery("SELECT id, title FROM books")
```

normally returns each row as `Object[]` without a dedicated result mapping, whereas `createNativeQuery(sql, Book.class)` can return managed `Book` entities. When comparing two read channels, know the **result shape**.

To verify the exact DB value in this scenario, a scalar `SELECT title` is usually clearer than an entity result because entity results may reuse the existing managed representative in the context.

## 13. Entity-Mapped Native Queries Do Not Automatically Refresh Existing Entities

JPA allows:

```java
Query query = em.createNativeQuery(
    "SELECT id, version, title, price, published " +
    "FROM books WHERE id = ?",
    Book.class
);

Book nativeBook = (Book) query
    .setParameter(1, 42L)
    .getSingleResult();
```

Suppose `Book #42` is already in the context. The provider must honor identity semantics for managed entities. When native SQL result mapping returns `Book`, it **neither instantiates a second managed `Book` for the same ID** nor guarantees refreshing all in-memory state from DB data modified by a native UPDATE.

Therefore, to **re-read** a managed entity's state, do not treat `createNativeQuery(sql, Book.class)` as a substitute for refresh.

Instead, you can:

- Call `em.refresh(book)` when `book` is managed and the context allows it.
- End the old context and open a fresh `EntityManager`/transaction.
- Intentionally call `em.clear()` after handling pending changes, then reload the entity.
- Use a projection/scalar when the goal is observing DB values rather than synchronizing entity state.

Each option carries trade-offs analyzed in the sections below.

## 14. `refresh()` After a Native `UPDATE`

If an entity is managed, has no local edits you need to preserve, and must reflect DB state in memory:

```java
em.getTransaction().begin();

Book book = em.find(Book.class, 42L);

em.createNativeQuery(
    "UPDATE books SET title = ? WHERE id = ?"
).setParameter(1, "New title")
 .setParameter(2, 42L)
 .executeUpdate();

em.refresh(book);

String freshTitle = book.getTitle();

em.getTransaction().commit();
```

Inside a transaction with matching DB state, `refresh(book)` instructs the provider to reload `Book` and update the managed instance, making the native SQL edit visible via the getter.

### Risks of `refresh()`

- **`refresh()` can overwrite unflushed local changes** on the entity.
- The entity must be managed per contract; a detached entity may throw `IllegalArgumentException`.
- If the row was removed by a native DELETE, `refresh` fails because the entity no longer exists.
- Lazy associations, collections, or `CascadeType.REFRESH` can widen the refresh scope.
- Caching and isolation affect what data is observed.
- If the transaction is marked rollback-only or broken, do not expect `refresh` to “revive” it.

Example of losing changes:

```java
Book book = em.find(Book.class, 42L);
book.changePrice(new BigDecimal("199000")); // pending local edit

em.createNativeQuery(
    "UPDATE books SET title = ? WHERE id = ?"
).setParameter(1, "SQL title")
 .setParameter(2, 42L)
 .executeUpdate();

em.refresh(book); // May discard the pending price change!
```

If the price edit must be saved, establish a clear `flush` and `refresh` order, or split operations across separate transactions/contexts.

**`refresh()` is a deliberate decision to discard/reload state, not a harmless sync button.**

## 15. `clear()` After Native SQL: Benefits and Risks

`em.clear()` detaches **all** managed entities from the persistence context:

```java
em.createNativeQuery(
    "UPDATE books SET title = ? WHERE id = ?"
).setParameter(1, "SQL title")
 .setParameter(2, 42L)
 .executeUpdate();

em.clear();

Book reloaded = em.find(Book.class, 42L);
```

Because the context no longer holds the old representative, `find()` can reload state from the DB under current cache and transaction semantics. This pattern is useful in certain bulk-operation workflows.

However:

```java
Book book42 = em.find(Book.class, 42L);
Book book43 = em.find(Book.class, 43L);

book43.changePrice(new BigDecimal("350000")); // pending

em.clear(); // book43 becomes detached; unflushed changes may be lost!
```

`clear()` does not synchronize pending changes before detaching. To preserve pending edits, handle them prior to clearing — typically via `flush()` inside an active transaction — keeping in mind that `flush()` writes **all pending changes**, not only those related to the native SQL.

### Conditional Usage Pattern

```java
em.getTransaction().begin();

applyManagedChanges(em);
em.flush(); // Changes to keep are synchronized first.

int updated = em.createNativeQuery(
    "UPDATE books SET published = true WHERE price > ?"
).setParameter(1, new BigDecimal("200000"))
 .executeUpdate();

em.clear(); // No intention of reusing old managed instances.

List<Book> reloaded = em.createQuery(
    "SELECT b FROM Book b WHERE b.published = true",
    Book.class
).getResultList();

em.getTransaction().commit();
```

This illustrates one strategy, not a mandatory rule after every native query. If the context contains pending changes that must not be flushed at that point, split transactions/contexts or redesign the flow.

## 16. `detach()` Detaches One Entity Without Refreshing

Instead of calling `clear()` on everything, you can detach a specific entity:

```java
Book old = em.find(Book.class, 42L);

// ... native SQL UPDATE books id=42 ...

em.detach(old);

Book reloaded = em.find(Book.class, 42L);
```

After `detach(old)`, `old` remains a Java object holding old state. It does not magically gain the new state, nor does it participate in dirty checking from the detached context.

Points to note:

- `detach()` is not `refresh()`.
- It does not automatically detach associated entities unless `CascadeType.DETACH` applies.
- If references remain from other entities, the in-memory object graph can end up mixing detached and managed instances.
- If code later calls `merge(old)`, it can copy stale state back into the context.

In complex data-processing units of work, a **fresh context after native bulk DML** is usually easier to reason about than selectively detaching scattered objects.

## 17. Why `flush()` Does Not Update Stale Managed Entities

A common misconception:

```java
Book book = em.find(Book.class, 42L);

em.createNativeQuery(
    "UPDATE books SET title = ? WHERE id = ?"
).setParameter(1, "SQL title")
 .setParameter(2, 42L)
 .executeUpdate();

em.flush();

String title = book.getTitle();
```

`flush()` synchronizes **persistence context changes down to the database**. It does not re-query columns modified by a native `UPDATE` and push them back into `book`.

Thus, `book.getTitle()` can still return stale state after `em.flush()`.

Flushing can even introduce a hazard: if another field on `book` was modified, the provider might emit an `UPDATE` using stale managed fields, inadvertently overwriting columns updated by the native SQL.

Rule of thumb:

> When the issue is **the DB has new data while the managed object is stale**, look to `refresh()`, `clear()`, or a fresh context — not just `flush()`.

Conversely, when the issue is **the managed object has new edits that SQL cannot see yet**, look to flush mode and `flush()` before running the native SELECT.

## 18. Risk of Lost Updates When Mixing Native SQL and Dirty Checking

Suppose `Book #42` starts with:

```text
title="A", price=100000, version=3
```

Transaction:

```java
Book book = em.find(Book.class, 42L);

em.createNativeQuery(
    "UPDATE books SET title = ? WHERE id = ?"
).setParameter(1, "B")
 .setParameter(2, 42L)
 .executeUpdate();

book.changePrice(new BigDecimal("120000"));

em.flush();
```

If the provider emits an SQL `UPDATE` containing both `title` and `price` from the managed entity (not only dirty columns), it may execute:

```sql
UPDATE books
SET title = 'A', price = 120000, version = 4
WHERE id = 42 AND version = 3;
```

The title `"B"` written by native SQL risks being overwritten back to `"A"`.

If the provider uses dynamic updates touching only dirty columns, the SQL might update only `price` and `version`. Yet **you must not rely on a provider-specific dynamic-update strategy as your data protection mechanism**.

### Why `@Version` Might Not Catch This

A native UPDATE:

```sql
UPDATE books SET title = 'B' WHERE id = 42;
```

normally does not increment `@Version`, because you wrote the SQL manually. The managed `Book` still holds version 3, so the provider assumes the version is unchanged and its UPDATE succeeds.

To prevent lost updates:

1. Avoid mixing native DML and managed entity edits on the same row within the same context unnecessarily.
2. When mixing is unavoidable, enforce order: `flush()` pending state to keep **before** native DML.
3. After native DML, `refresh()` affected managed entities or close the context and reload.
4. Where concurrency matters, ensure native SQL applies proper version checks or locking.
5. Prefer regular entity updates when business logic depends on optimistic locking, callbacks, converters, or JPA lifecycle cascades.

## 19. Native `UPDATE` and Explicit Versioning

A native update can apply optimistic locking manually:

```sql
UPDATE books
SET title = ?, version = version + 1
WHERE id = ? AND version = ?;
```

In Java:

```java
int affected = em.createNativeQuery(
    "UPDATE books " +
    "SET title = ?, version = version + 1 " +
    "WHERE id = ? AND version = ?"
).setParameter(1, newTitle)
 .setParameter(2, bookId)
 .setParameter(3, expectedVersion)
 .executeUpdate();

if (affected != 1) {
    throw new OptimisticLockException(
        "Book was modified or does not exist"
    );
}
```

This example checks the version in SQL and increments it on a successful UPDATE. Still, it does not solve all business concerns on its own. You need:

- An active transaction.
- Checking `affected` under DB/JDBC/provider semantics.
- Schema- and type-compatible version incrementing.
- Avoiding continued use of stale managed `Book` instances in the old context.
- Integration tests on the target database verifying optimistic locking and version updates.

If native DML bumped the version in the DB, a managed instance holding the old version may fail on a later flush. That is a **valid protective failure**, not an automatic state refresh.

### Does Native Bulk Update Bypass Callbacks?

Native SQL DML bypasses the managed entity update lifecycle used when the provider dirty-checks a `Book` and generates an `UPDATE`. Therefore, do not assume:

- `@PreUpdate`/`@PostUpdate` execute as on managed entity updates.
- Cascades or `orphanRemoval` run.
- Versions increment automatically.
- Java domain validation ran.
- Java object state was updated.

If business rules rely on those behaviors, use managed operations or enforce equivalent logic explicitly in SQL/services.

## 20. Native `DELETE` While an Entity Remains in the Persistence Context

Example:

```java
em.getTransaction().begin();

Book book = em.find(Book.class, 42L);

int deleted = em.createNativeQuery(
    "DELETE FROM books WHERE id = ?"
).setParameter(1, 42L)
 .executeUpdate();

String oldTitle = book.getTitle(); // Java object still exists.

em.getTransaction().commit();
```

After the native `DELETE`, `Book #42` may no longer have a row in the database, yet the `book` object remains on the heap and may still appear managed to the persistence context. Calling its getters does not test whether the DB row still exists.

Even `em.find(Book.class, 42L)` in the same context can still return the managed instance rather than `null`. If the application continues modifying that entity and flushes, the provider may encounter:

- Entity not found / stale state.
- Optimistic lock conflict.
- An `UPDATE` affecting 0 rows.
- Provider-specific exceptions.

### Reading Back After Delete

To verify data after a native `DELETE`:

```java
em.flush(); // Only if other valid pending changes need saving.
em.clear();

Book afterDelete = em.find(Book.class, 42L);
```

Or, even clearer for verifying **committed** results, close the working transaction/context and use a fresh `EntityManager`:

```java
EntityManager verifyEm = emf.createEntityManager();

try {
    Book afterDelete = verifyEm.find(Book.class, 42L);
} finally {
    verifyEm.close();
}
```

Note: do not call `em.flush()` reflexively after `DELETE` if stale managed entities are lingering and should not be flushed. Flush only when you understand all pending state. For native `DELETE` affecting related rows, database foreign-key constraints/cascades govern whether SQL succeeds or fails; JPA cascades from `em.remove(entity)` are not triggered automatically by arbitrary SQL `DELETE` statements.

## 21. Native Queries and Managed Associations/Collections

Suppose `Order` has an `OrderLine` collection:

```java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
```

The application loads:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
int before = order.getLines().size();
```

Then executes:

```java
em.createNativeQuery(
    "DELETE FROM order_lines WHERE order_id = ?"
).setParameter(1, orderId)
 .executeUpdate();
```

The database deletes the matching `OrderLine` rows, yet the already-loaded `order.lines` collection **is not automatically emptied**. If it remains in the persistence context and the application continues reading it, the object graph will be stale.

Keep in mind:

- Neither owning nor inverse association mappings automatically repair Java relationships when native DML runs.
- Native `DELETE` does not trigger `orphanRemoval` like removing a child from a managed collection.
- Database `ON DELETE CASCADE` likewise does not remove Java objects from an already-loaded collection.
- With second-level or collection caches enabled, review provider cache invalidation policies.

### Mitigation

When an entire graph is affected, it is usually safer to:

1. Flush pending managed edits you intend to save before running native SQL.
2. Execute the native SQL.
3. End the transaction/context and read the graph in a fresh context, or clear/refresh purposefully.
4. Avoid merging stale detached graphs into a new context.

If an operation relies on entity cascade or `orphanRemoval` semantics, consider performing it via managed associations/services instead of native DML.

## 22. First-Level and Second-Level Caches

### First-Level Cache

The first-level cache / identity map is bound to the persistence context. That is why `em.find()` can return the old managed `Book` after a native `UPDATE`.

`em.clear()` drops managed state from the context; `em.refresh(book)` updates a managed entity from the DB.

### Second-Level Cache

The second-level cache is a shared cache depending on provider and configuration. Native SQL DML or SQL executed outside the ORM can leave cache entries out of sync with the DB unless invalidation is configured properly.

Behavior depends on:

- Provider and cache strategy.
- Query/cache regions.
- Whether the JPA provider knows which tables the native query affects.
- External data updates (JDBC, batch jobs, triggers, other applications).
- Transaction completion and invalidation rules.

Calling `clear()` on `EntityManager` does not guarantee clearing the **entire** second-level cache across providers; it primarily targets the current persistence context.

To manage the shared cache directly, JPA exposes `EntityManagerFactory.getCache()` with standard operations like `evict(...)` and `evictAll()`, alongside provider-specific cache APIs. Evict only what is necessary; indiscriminate `evictAll()` calls can severely degrade performance.

### Do Native Scalar SELECTs Use Managed Entity Caching?

When a query returns scalars directly from SQL, it does not return managed entities from the identity map. Still, JDBC/provider query caching, transaction caches, or provider quirks can intervene. When using scalar queries to inspect the DB, be clear about what you are testing and whether query caching is active.

For tests asserting committed database state, use a fresh `EntityManager`/context, control caching explicitly, and inspect via independent JDBC if deeper analysis is needed.

## 23. Flushing Before Native DML: A Safer Operation Order

A workflow with pending state:

```java
Book bookA = em.find(Book.class, 42L);
bookA.rename("Business title");

// Later, native bulk SQL updates other Books:
em.createNativeQuery(
    "UPDATE books SET published = true WHERE price > ?"
).setParameter(1, new BigDecimal("200000"))
 .executeUpdate();
```

Risks:

- Pending edits on `Book A` might affect the native `UPDATE` predicate if the condition inspects the edited field.
- The provider may or may not auto-flush depending on mode and implementation.
- Bulk SQL may affect `Book A` or other managed `Book` instances.
- Managed entities do not automatically reflect post-DML state.
- A subsequent flush could overwrite bulk SQL changes.

A more intentional sequence:

```java
em.getTransaction().begin();

applyManagedChanges(em);

em.flush(); // Ensure pending changes to keep reach the DB first.

int updated = em.createNativeQuery(
    "UPDATE books SET published = true WHERE price > ?"
).setParameter(1, new BigDecimal("200000"))
 .executeUpdate();

// After bulk DML, do not keep using previously loaded managed Books
// as if they automatically reflect the new published flag.

em.clear();

List<Book> publishedBooks = em.createQuery(
    "SELECT b FROM Book b WHERE b.published = true",
    Book.class
).getResultList();

em.getTransaction().commit();
```

Even so, this is **not a mechanical recipe**. If the native SQL targets an entity that is currently dirty or alters its version, flushing beforehand only solves the first step; you still must reconcile context state after the native DML.

### When Should Transactions Be Split Completely?

If a workflow combines:

1. Multiple entity operations relying on cascades and callbacks.
2. Large native bulk DML.
3. Subsequent domain logic on the same aggregates.

splitting into separate units of work can be safer. However, splitting transactions also changes atomicity and consistency boundaries, so do it only when business requirements allow. Never split a transaction solely to dodge a stale-state bug at the cost of breaking required atomicity.

## 24. Why Native SQL May Miss Pending Changes Outside a Joined Transaction

JPA's flush guarantees apply when the **persistence context is joined to an active transaction**. Without a joined active transaction, the provider does not flush pending writes down to the DB merely because an `AUTO`-mode query runs.

Distinguish three cases:

```text
A. Active transaction + joined persistence context
   → AUTO enforces synchronizing relevant pending changes.

B. No active / joined transaction
   → Do not assume an AUTO query will flush writes.

C. Transaction active, but unsynchronized context not joined
   → Check joinTransaction() and lifecycle rules.
```

With an application-managed `RESOURCE_LOCAL` `EntityManager`:

```java
em.getTransaction().begin();
try {
    // ... managed changes + query ...
    em.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
}
```

In JTA or Spring, transactions are coordinated by the container or framework under their contract. Never call `em.getTransaction()` on a container-managed JTA `EntityManager`.

A native `SELECT` may execute outside a transaction where permitted, yet that does not cause it to commit or flush managed edits from an unjoined context.

## 25. Rollback After Native Queries and Java Object State

Suppose a transaction executes:

```java
em.getTransaction().begin();

Book book = em.find(Book.class, 42L);
book.rename("Local title");

em.flush();

em.createNativeQuery(
    "UPDATE books SET price = ? WHERE id = ?"
).setParameter(1, new BigDecimal("999999"))
 .setParameter(2, 42L)
 .executeUpdate();

em.getTransaction().rollback();
```

When the rollback completes, SQL `UPDATE`s within that transaction are undone in the DB. However, the Java `book` object may still retain title `"Local title"` and diverge in version or state from the database.

Therefore:

- **Database rollback does not undo Java setters.**
- After a rollback or persistence exception, do not keep using the old entity graph as committed data.
- Discard the failed unit-of-work persistence context; open a new context and reload if needed.
- Never blindly `merge` objects from a rolled-back context, as they may carry rejected changes.
- To retry, replay the command/DTO inside a new transaction rather than reusing a stale graph.

A native `SELECT` executed earlier in the transaction prior to rollback may have observed uncommitted writes from that transaction; those reads do not prove durability after rollback.

## 26. Two Different Verifications: In-Transaction vs. Post-Commit

When designing integration tests, decide explicitly what you want to verify:

1. **Read-your-writes within a transaction:** after flushing, does a native `SELECT` inside the same transaction observe the edit?
2. **Database state after commit:** after the transaction finishes, does a fresh `EntityManager` see the committed data?
3. **Stale managed object after native DML:** within the same context, do getters still return old state?
4. **Effectiveness of `refresh`/`clear`:** after proper refresh actions, does the reloaded entity reflect DB updates?
5. **Rollback:** native SQL executed, yet the DB did not retain changes from the rolled-back transaction.

These goals cannot all be collapsed into a single assertion on `book.getTitle()`.

A test doing only:

```java
Book book = em.find(Book.class, 42L);
book.rename("New");
assertEquals("New", book.getTitle());
```

**tests neither flush nor native SQL** — it only proves the Java setter and getter work.

Similarly:

```java
em.createNativeQuery("UPDATE ...").executeUpdate();
assertEquals("Old", book.getTitle());
```

can illustrate a stale context, yet proves neither DB commit nor proper refresh mapping.

Tests need clean fixtures, explicit transaction boundaries, and observations from both sides.

## 27. Setting Up Integration Tests with `EntityManagerFactory`

Assume the project configures a test persistence unit named `integration-test` with the `Book` entity registered and a compatible database/schema.

A `RESOURCE_LOCAL` test helper:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import java.util.function.Function;

public final class JpaTestTransactions {

    private final EntityManagerFactory emf;

    public JpaTestTransactions(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public <T> T inTransaction(
            Function<EntityManager, T> operation) {

        EntityManager em = emf.createEntityManager();
        try {
            em.getTransaction().begin();

            T result = operation.apply(em);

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

    public <T> T inFreshContext(
            Function<EntityManager, T> operation) {

        EntityManager em = emf.createEntityManager();
        try {
            return operation.apply(em);
        } finally {
            em.close();
        }
    }
}
```

The tests below assume a committed fixture `Book` (e.g., via a seeding helper that creates a new `Book` and returns its ID). Avoid hardcoding ID 42 in tests sharing a database; create a dedicated `Book` with isolated IDs/values per test.

### Why Use a Different Context at the Assertion Step?

A test using the exact same `EntityManager` to seed, run native edits, and assert can accidentally read the **old managed object** instead of committed DB data. To verify actual persisted outcomes, **close the working context and open a fresh verification context**.

When using Spring `@DataJpaTest`, remember tests roll back by default. When testing post-commit state, configure explicit transaction boundaries (such as `TestTransaction`, `TransactionTemplate`, or non-transactional test methods) instead of asserting inside a transaction destined to roll back.

---

## 28. Test A: Explicit Flush Makes Managed Edits Visible to Native `SELECT`

Goal: verify a portable, intentional guarantee — flushing before a native `SELECT` inside the same transaction.

```java
@Test
void nativeSelectReadsManagedChangeAfterExplicitFlush() {
    Long id = seededBookId;

    EntityManager em = emf.createEntityManager();
    try {
        em.getTransaction().begin();

        Book book = em.find(Book.class, id);
        assertNotNull(book);

        book.rename("Book title changed in test");

        em.flush();

        Object raw = em.createNativeQuery(
            "SELECT title FROM books WHERE id = ?"
        ).setParameter(1, id)
         .getSingleResult();

        assertEquals("Book title changed in test", raw);

        em.getTransaction().rollback();
    } finally {
        em.close();
    }
}
```

What this test proves:

- The JPA managed change flushed prior to the native query.
- The scalar SQL `SELECT` in the same transaction observed the synchronized value.
- Commit is not required for a transaction to read its own flushed writes.

What this test does **not** prove:

- That the provider always auto-flushes before every native query.
- That another transaction can see uncommitted data.
- That the change survives rollback.
- That native `UPDATE` refreshes managed entities.

If this test fails, inspect transaction participation, column mappings, database connection, SQL syntax, fixtures, and flush errors before drawing conclusions about JPA semantics.

## 29. Test B: Observing `AUTO` Native `SELECT` with Dirty Entities

Goal: observe your provider's behavior and confirm expected results under `AUTO`:

```java
@Test
void autoNativeQueryAccountsForRelevantPendingChange() {
    Long id = seededBookId;

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();
        em.setFlushMode(FlushModeType.AUTO);

        Book book = em.find(Book.class, id);
        book.rename("Title for native AUTO test");

        Object title = em.createNativeQuery(
            "SELECT title FROM books WHERE id = ?"
        ).setParameter(1, id)
         .getSingleResult();

        assertEquals("Title for native AUTO test", title);

        em.getTransaction().rollback();
    } finally {
        em.close();
    }
}
```

This test focuses on **query results**. It should not assert a rigid count of SQL `UPDATE` statements, because providers flush differently, ID strategies have distinct effects, and optimizations vary across versions.

To distinguish query-triggered flushes from other causes, enable SQL logging and mutate an existing persisted entity rather than relying solely on `persist()` with `IDENTITY`.

### How Should `COMMIT` Mode Be Tested?

Under `FlushModeType.COMMIT`, do not write a portable assertion claiming native `SELECT` **must** return either the old or new value before commit. When deterministic behavior is required, call `flush()` explicitly before asserting. If documenting provider-specific behavior under `COMMIT`, scope that test clearly to the provider and version.

## 30. Test C: Native `UPDATE` and Stale Getters

Goal: guard against mistakenly assuming managed objects refresh automatically.

```java
@Test
void nativeUpdateDoesNotRequireManagedEntityToRefreshItself() {
    Long id = seededBookId;

    EntityManager em = emf.createEntityManager();
    try {
        em.getTransaction().begin();

        Book book = em.find(Book.class, id);
        assertNotNull(book);

        String oldTitle = book.getTitle();
        String sqlTitle = "Updated by native SQL";

        int affected = em.createNativeQuery(
            "UPDATE books SET title = ? WHERE id = ?"
        ).setParameter(1, sqlTitle)
         .setParameter(2, id)
         .executeUpdate();

        assertEquals(1, affected);

        String titleFromDb = (String) em.createNativeQuery(
            "SELECT title FROM books WHERE id = ?"
        ).setParameter(1, id)
         .getSingleResult();

        assertEquals(sqlTitle, titleFromDb);

        // May still reflect old state on the managed object.
        // Do not rely on the getter to confirm native SQL was synchronized.
        System.out.println("Before: " + oldTitle);
        System.out.println("Managed: " + book.getTitle());

        em.refresh(book);

        assertEquals(sqlTitle, book.getTitle());

        em.getTransaction().rollback();
    } finally {
        em.close();
    }
}
```

This test separates:

- `titleFromDb`: native scalar query inspecting the DB inside the transaction.
- `book.getTitle()` before refresh: managed object can be stale.
- `book.getTitle()` after refresh: matches DB state per `refresh` semantics.

**Do not assert rigidly that every provider must keep `oldTitle` before `refresh` if the test is meant to be portable**, since an implementation might apply custom synchronization extensions. Focus instead on verifying that native SQL carries no universal guarantee to update Java objects automatically and validating `refresh()` when needed.

## 31. Test D: Commit and Read Back from a Fresh Context

Goal: confirm the final committed DB state after a native `UPDATE`.

```java
@Test
void nativeUpdateIsVisibleInFreshContextAfterCommit() {
    Long id = seededBookId;
    String expected = "Native committed title";

    JpaTestTransactions tx = new JpaTestTransactions(emf);

    tx.inTransaction(em -> {
        int affected = em.createNativeQuery(
            "UPDATE books SET title = ? WHERE id = ?"
        ).setParameter(1, expected)
         .setParameter(2, id)
         .executeUpdate();

        assertEquals(1, affected);
        return null;
    });

    String title = tx.inFreshContext(em -> {
        Book book = em.find(Book.class, id);
        assertNotNull(book);
        return book.getTitle();
    });

    assertEquals(expected, title);
}
```

Difference from Test C: here the write transaction commits, the working context closes, and a fresh read context opens, so assertions no longer rely on an old managed instance.

If a second-level cache is active or updates happen outside the ORM, verify provider cache invalidation rules. For strict DB verification, cross-check via independent JDBC and review cache policies.

## 32. Test E: Rollback After a Native `UPDATE`

```java
@Test
void rollbackUndoesNativeUpdateInDatabase() {
    Long id = seededBookId;
    String original = readCommittedTitle(id);

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        em.createNativeQuery(
            "UPDATE books SET title = ? WHERE id = ?"
        ).setParameter(1, "Uncommitted title")
         .setParameter(2, id)
         .executeUpdate();

        Object insideTx = em.createNativeQuery(
            "SELECT title FROM books WHERE id = ?"
        ).setParameter(1, id)
         .getSingleResult();

        assertEquals("Uncommitted title", insideTx);

        em.getTransaction().rollback();
    } finally {
        em.close();
    }

    assertEquals(original, readCommittedTitle(id));
}
```

Here `readCommittedTitle` is a helper that opens a **fresh `EntityManager`/context** and reads the title via native SQL or controlled verification after the transaction has ended.

Takeaways:

- The same transaction can read its own uncommitted writes.
- Rolling back reverts changes made in the transaction.
- Use a fresh context after rollback to confirm DB state.
- Getters on a stale entity from a failed transaction do not prove rollback restored Java objects.

Never test rollback merely by asserting a field on a heap object mutated inside the transaction.

## 33. Test F: Native `DELETE` and the Identity Map

A dedicated test should:

1. Seed a `Book` and commit.
2. Open an `EntityManager` and load the `Book` into context.
3. Run a native `DELETE` on that `Book` inside a transaction.
4. Run a native `SELECT COUNT(*)` to confirm the row is deleted inside the transaction.
5. Do not rely on getters or same-context `find` as an accurate DB check.
6. Commit and close the context.
7. Open a fresh context and assert `find(Book.class, id) == null`.

Example:

```java
@Test
void nativeDeleteRemovesRowAfterCommit() {
    Long id = seedDedicatedBook();

    JpaTestTransactions tx = new JpaTestTransactions(emf);

    tx.inTransaction(em -> {
        Book managedBeforeDelete = em.find(Book.class, id);
        assertNotNull(managedBeforeDelete);

        int deleted = em.createNativeQuery(
            "DELETE FROM books WHERE id = ?"
        ).setParameter(1, id)
         .executeUpdate();

        assertEquals(1, deleted);

        Number rawCount = (Number) em.createNativeQuery(
            "SELECT COUNT(*) FROM books WHERE id = ?"
        ).setParameter(1, id)
         .getSingleResult();

        assertEquals(0L, rawCount.longValue());

        return null;
    });

    boolean gone = tx.inFreshContext(
        em -> em.find(Book.class, id) == null
    );

    assertTrue(gone);
}
```

`seedDedicatedBook()` is a test fixture helper ensuring each test owns its own `Book` row without interfering with other tests.

Avoid subsequently mutating a managed entity after a native `DELETE` has removed its row, as flush/optimistic-lock handling at commit can raise errors outside the test's intent.

---

## 34. Same-Context vs. Fresh-Context Checks Answer Different Questions

Two assertion styles are commonly confused.

**Same-context assertion:**

```java
Book book = em.find(Book.class, id);
// Native UPDATE...
String inMemory = book.getTitle();
```

Shows the state of the **Java managed instance** at that moment; does not prove DB commit.

**Same-transaction native scalar assertion:**

```java
String fromSql = (String) em.createNativeQuery(
    "SELECT title FROM books WHERE id = ?"
).setParameter(1, id)
 .getSingleResult();
```

Shows the SQL result inside the **current transaction**; may include uncommitted writes.

**Post-commit fresh-context assertion:**

```java
EntityManager verificationEm = emf.createEntityManager();
try {
    Book saved = verificationEm.find(Book.class, id);
} finally {
    verificationEm.close();
}
```

Shows the state visible to a fresh context after the previous transaction closed, subject to current isolation and cache policies.

To verify physical DB rows independently of ORM caches, inspect via JDBC/SQL on a separate connection/transaction per the required contract.

### Verification Selection Matrix

| What you want to prove | Appropriate check |
| --- | --- |
| Managed entity was mutated on the heap | Getter on the managed entity |
| Native `SELECT` sees flushed pending edit | Native scalar `SELECT` in same transaction after `flush()` |
| `AUTO` native query handles relevant pending edit | Result integration test + provider SQL logging |
| Native `UPDATE` changed the DB inside transaction | `executeUpdate()` + matching native `SELECT`/`COUNT` |
| Managed entity received fresh DB state | `refresh()` then getter, if entity/context are valid |
| DB committed the new value | Fresh context/transaction after commit |
| Rollback reverted DB changes | Fresh context after successful rollback |
| Native `DELETE` left zero rows | Native `COUNT` + post-commit check in a fresh context |
| Whether the provider flushed before a query | SQL logging/statistics, not just getters |
| Whether shared cache is stale | Cache/provider-controlled test + fresh context/JDBC |

## 35. Observing SQL to Understand Flush Timing

A statement sequence typical of an `AUTO` flush:

```text
BEGIN
SELECT ... FROM books WHERE id = 42
UPDATE books SET title = ?, version = ? WHERE id = ? AND version = ?
SELECT title FROM books WHERE id = ?
COMMIT
```

Seeing the SQL `UPDATE` run before the `SELECT` can indicate auto-flushing of pending entity state. Still, rule out an earlier explicit `em.flush()`, ID generation write, or another mechanism beforehand.

Interaction in the reverse direction:

```text
BEGIN
SELECT ... FROM books WHERE id = 42
UPDATE books SET title = ? WHERE id = ?      -- native
SELECT title FROM books WHERE id = ?         -- scalar sees new title
COMMIT
```

In this trace, calling `book.getTitle()` and seeing the old title reflects the Java object state, **without necessarily issuing another SELECT**. SQL logging therefore distinguishes:

- Java getters returning old in-memory state.
- JPA `find` hitting the first-level cache.
- Native `SELECT` issuing SQL and returning the new DB value.
- `refresh` issuing SQL to update managed state.

### Signals to Monitor

- Statement ordering.
- Bound parameter values in safe non-production environments.
- Number of flush operations / statistics if exposed by the provider.
- Active connection behavior.
- Query count and latency.
- Transaction `begin`/`commit`/`rollback` boundaries.
- Optimistic locking / version increments.
- Cache hits/misses when second-level or query caches are active.

Never log personal details, access tokens, or sensitive SQL bind parameters in production merely to debug flushing.

## 36. Native `SELECT`, Native Bulk DML, and Stored Procedures

These calls share the same entry point yet carry distinct semantics:

```java
em.createNativeQuery("SELECT ...").getResultList();

em.createNativeQuery("UPDATE ...").executeUpdate();

em.createNativeQuery("DELETE ...").executeUpdate();
```

Native SQL can also invoke stored procedures or database functions. For routines with side effects, the JPA provider may not know all affected tables or modified row counts.

If a stored procedure:

1. Updates multiple tables.
2. Advances sequences.
3. Writes audit logs.
4. Fires triggers.
5. Returns a result set.

the persistence context may become stale across several entity types, not only the entity referenced near the call. Listing affected tables/aggregates and deciding when to `refresh`, `clear`, or open a fresh context becomes critical.

### Is a `SELECT` Query Truly Read-Only?

Some DB functions or stored procedures cause side effects even when invoked through `SELECT` syntax. Never rely on the method name `createNativeQuery` to assume a query is side-effect free; verify semantics from the actual SQL and DB functions invoked.

For such operations, **integration testing against the real DB** is a far stronger safeguard than inferring from Java APIs.

## 37. A Service Structure That Avoids Mixing Stale State

Suppose a workflow needs to:

1. Modify `Book #42` through a domain method.
2. Bulk-update other `Book` rows using native SQL.
3. Return the latest list of updated `Book` records.

A `RESOURCE_LOCAL` service can structure explicit phases:

```java
public List<BookSummary> updateAndRead(
        EntityManagerFactory emf,
        Long bookId,
        String newTitle) {

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        Book managed = em.find(Book.class, bookId);

        if (managed == null) {
            throw new IllegalArgumentException("Book not found");
        }

        managed.rename(newTitle);

        // Phase 1: push pending state to DB.
        em.flush();

        // Phase 2: native DML.
        em.createNativeQuery(
            "UPDATE books SET published = true WHERE price > ?"
        ).setParameter(1, new BigDecimal("200000"))
         .executeUpdate();

        // Phase 3: drop potentially stale managed state.
        em.clear();

        // Phase 4: read projection of fresh results.
        List<?> rawRows = em.createNativeQuery(
            "SELECT id, title FROM books " +
            "WHERE published = true ORDER BY id"
        ).getResultList();

        List<BookSummary> result = rawRows.stream()
            .map(raw -> {
                Object[] columns = (Object[]) raw;
                return new BookSummary(
                    ((Number) columns[0]).longValue(),
                    (String) columns[1]
                );
            })
            .toList();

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

public record BookSummary(long id, String title) {}
```

This is **one example of structuring responsibilities**, not a mandatory template. Each phase has a clear purpose:

- Domain edits on managed entities.
- Flushing before native SQL when logical consistency requires it.
- Direct DB manipulation via native SQL.
- Clearing when discarding the old managed graph is safe.
- Reading a fresh DTO/scalar projection so callers never rely on stale entities.

For applications with complex entity graphs, strict optimistic locking, or broad side effects, design versioning, callbacks, and transaction isolation accordingly.

### Pattern to Avoid

```java
Book book = em.find(Book.class, id);

book.rename(newTitle);

em.createNativeQuery(
    "UPDATE books SET price = ? WHERE id = ?"
).setParameter(1, newPrice)
 .setParameter(2, id)
 .executeUpdate();

book.publish();

em.getTransaction().commit();
```

This mixes **a native `UPDATE` and dirty managed edits on the same `Book`** with no version or state coordination. Depending on the provider and SQL update strategy, it can cause silent overwrites or confusing conflicts.

## 38. Common Mistakes

### Mistake 1: “Native `SELECT` only reads, so it cannot trigger a flush”

False. Under `AUTO` in a joined transaction, the provider must account for relevant pending changes, and a flush may execute before the query. Providers apply their own strategies for native SQL.

### Mistake 2: “`AUTO` guarantees flushing every dirty entity before every `SELECT`”

Not a portable contract. `AUTO` guarantees query result semantics, not a fixed sequence of SQL statements.

### Mistake 3: “`COMMIT` guarantees no SQL writes execute before commit”

False. Explicit `flush()`, ID generation strategies, and other requirements can emit SQL early; under `COMMIT`, queries before commit simply lack `AUTO` synchronization guarantees.

### Mistake 4: “Once native `UPDATE` completes, managed entities have the new value”

There is no general guarantee. Getters can be stale.

### Mistake 5: “Calling `find()` again always runs a `SELECT` against the DB”

False for the identity map inside the same persistence context. `find()` can return the existing managed instance.

### Mistake 6: “Calling `flush()` after native `UPDATE` pulls fresh DB data up to Java”

Wrong direction. `flush()` pushes managed state down to the DB; `refresh()` pulls DB state back into a managed entity.

### Mistake 7: “`refresh()` leaves local setter edits untouched”

`refresh()` can overwrite unflushed local changes. Plan operation order and scope carefully.

### Mistake 8: “`clear()` only clears cache without losing unflushed changes”

`clear()` detaches the whole context; unflushed pending changes can be discarded. Never call it casually.

### Mistake 9: “Native bulk `UPDATE` automatically increments `@Version`”

False. Hand-written SQL must handle versioning per business rules; `@Version` does not automatically apply to arbitrary bulk native DML.

### Mistake 10: “Native `DELETE` triggers callbacks and `orphanRemoval` like `em.remove()`”

False. Native SQL acts directly on the database and bypasses entity lifecycle mechanisms.

### Mistake 11: “Changing a Java object means other transactions see the new data”

False. Distinguish setters, flush, and commit; visibility depends on isolation levels.

### Mistake 12: “Rollback restores Java object fields after native DML and flush”

False. Rollback reverts database transaction work, not Java setters or object graphs.

### Mistake 13: “The second-level cache automatically invalidates properly for all external native SQL”

Depends on provider, cache strategy, and execution path. Verify cache invalidation, especially with external JDBC jobs or other applications.

### Mistake 14: “Testing within the same `EntityManager` suffices to prove data committed”

False. The context may return stale managed state. Always verify post-commit state in a fresh context.

### Mistake 15: “A constraint error on a native `SELECT` means the `SELECT` itself is broken”

It may be an auto-flush of a pending `UPDATE`/`INSERT` beforehand. Check SQL logs and transaction state.

### Mistake 16: “Adding native query synchronization hints is portable across Hibernate and all JPA providers”

False. Query-space hints and APIs are provider-specific and can differ across versions.

### Mistake 17: “A native `UPDATE` touching one column cannot affect other managed entities”

Database triggers, secondary tables, DB callbacks, and stored procedures can modify additional rows and tables. Understand your transaction and DB behavior.

### Mistake 18: “A native scalar `SELECT` in the same transaction proves data is committed”

False. It can observe uncommitted writes from that same transaction. Verify committed persistence from a fresh context.

## 39. Quick Diagnostic Table

| Symptom | Common cause | Check / Fix |
| --- | --- | --- |
| Getter shows “New”, native `SELECT` returns “Old” | Pending state unflushed or different query/transaction | Check joined transaction, flush mode; flush explicitly if needed |
| Getter shows “Old”, native `SELECT` returns “New” | Native DML updated DB; managed instance is stale | `refresh()` valid managed entity or use a fresh context |
| Native `SELECT` throws unique constraint error | Auto-flush of pending `UPDATE`/`INSERT` | Check SQL prior to `SELECT`, fix data/mapping, roll back |
| `find()` returns a `Book` deleted by native SQL | First-level cache identity map | Use a fresh context or intentional `clear()` |
| Native SQL write overwritten at commit | Dirty checking from stale managed entity | Avoid mixing DML and managed graph edits; flush then refresh/new context |
| Optimistic lock fails to detect native update | Native SQL omitted version check/increment | Add explicit version predicate and increment |
| `clear()` drops recent edits | Unflushed pending changes | Call `clear()` only after handling pending state |
| `AUTO` test differs between Hibernate APIs | JPA `EntityManager` vs `Session` / provider config | Verify API/version, SQL logs, synchronized query spaces |
| Native `COUNT` sees new row before commit | Query-triggered flush or early `INSERT` | Separate `IDENTITY`/flush behavior from transaction commit |
| Wrong results only when caching is enabled | Shared cache stale or missing invalidation | Check cache policy and cross-check DB |
| Test passes green yet production goes stale | Test uses one context or a different DB | Test with a fresh context and production-matching DB/driver/provider |
| Updates outside ORM do not appear promptly | Persistence context/cache unaware of change | `refresh`/`clear`/new context and apply invalidation strategy |

This table is a starting point for diagnosis, not an automated decision tree. Evaluate each case against exact transaction and SQL details.

## 40. Reasoning Exercises

### Exercise 1: Dirty Entity and Native `SELECT`

```java
Book book = em.find(Book.class, 42L);
book.rename("B");

Object title = em.createNativeQuery(
    "SELECT title FROM books WHERE id = 42"
).getSingleResult();
```

**Question:** Can you rely on the getter to conclude `title` is guaranteed to equal `"B"`?

**Answer:** No. The getter reflects Java state. The native `SELECT` reads the database under flush mode, provider, and transaction semantics. If business logic must observe pending changes, an explicit `flush()` inside a joined transaction establishes a clear boundary.

### Exercise 2: `AUTO` and `COMMIT`

**Question:** Does `AUTO` mean “flush all changes before every native query”, and does `COMMIT` mean “zero SQL writes ever run before commit”?

**Answer:** No. `AUTO` ensures relevant pending changes are accounted for when processing queries inside a joined context; `COMMIT` simply lacks that pre-commit query synchronization guarantee. Exact SQL execution depends on the provider and scenario.

### Exercise 3: Native `UPDATE` Followed by `find`

```java
Book b = em.find(Book.class, id);
em.createNativeQuery(
    "UPDATE books SET title = 'C' WHERE id = ?"
).setParameter(1, id)
 .executeUpdate();

Book b2 = em.find(Book.class, id);
```

**Question:** Is `b2.getTitle()` guaranteed to be `"C"`?

**Answer:** No. `find` can return the existing managed instance from the identity map; `b2 == b` may be true. Use `refresh()` or a fresh context if you want fresh DB state.

### Exercise 4: `refresh` While Dirty

A `Book` had its price updated via setter without flushing; native SQL then updated its title, and `refresh(book)` was called.

**Question:** What can happen to the local price change?

**Answer:** `refresh` can overwrite unflushed local edits. Decide beforehand whether to flush the price change first, or redesign the operation sequence.

### Exercise 5: `clear` While Managed Changes Remain

A context holds 50 dirty `Book` instances; native SQL updates one `Book`, and `em.clear()` is called.

**Question:** What is the risk?

**Answer:** `clear` detaches all managed entities; unflushed dirty changes can be lost. Handle pending state beforehand or separate transactions/contexts.

### Exercise 6: Native Bulk SQL and Version

```sql
UPDATE books SET title = 'B' WHERE id = 42;
```

The `Book` entity has `@Version`.

**Question:** Does the SQL above increment version per `@Version` automatically?

**Answer:** No. It is hand-written SQL; for controlled optimistic locking, add a version predicate and increment to the SQL and check affected rows, or perform a managed update.

### Exercise 7: Native `DELETE` and Java Objects

Native SQL deletes `Book #42`; the `book` variable loaded earlier still holds its title and fields.

**Question:** Does that prove the `DELETE` failed?

**Answer:** No. The Java object remains on the heap independently of the DB. Verify using a native `COUNT` and a fresh post-commit context.

### Exercise 8: `COUNT` After `persist`

An application calls `persist(new Book(...))`, and a subsequent native `COUNT` returns one higher.

**Question:** Does that prove `COUNT` triggered an auto-flush?

**Answer:** Not necessarily. With `IDENTITY`, `INSERT` may execute immediately to generate the primary key. Check SQL logs and use a targeted update test if isolating query-triggered flushes.

### Exercise 9: Constraint Failure During a Query

A native `SELECT` throws a unique constraint violation right after editing a managed entity's title.

**Question:** Where is the likely root cause?

**Answer:** A pending `UPDATE` auto-flushed prior to the `SELECT` and violated the unique constraint. Inspect SQL logs, fix the data, and roll back the failed transaction.

### Exercise 10: Commit vs. Isolation

Transaction A flushes `Book` with `title = B`; Transaction B reads the row before A commits.

**Question:** Is B guaranteed to see `B`?

**Answer:** No. Visibility depends on DB isolation, locking, and transaction completion. Flush is not commit.

### Exercise 11: Testing Read-Back

A test simply calls `book.getTitle()` after a native `UPDATE` and asserts it equals the new title.

**Question:** If the test passes, does it guarantee the DB committed?

**Answer:** No. Asserting on a getter does not prove transaction commit. Verify committed DB state from a fresh context after commit.

### Exercise 12: SQL Executed Outside `EntityManager`

A separate JDBC job updates a `Book`; the current `EntityManager` had loaded that `Book` before the job committed.

**Question:** How do you obtain the fresh state?

**Answer:** Once the external job commits, refresh the valid entity or open a fresh context, while accounting for second-level caching and transaction isolation. Never assume a managed instance auto-syncs with external jobs.

### Exercise 13: Session-Specific Native Queries

An example using Hibernate `Session.createNativeQuery` does not flush before a query, whereas a JPA `EntityManager` example does flush.

**Question:** Is there a contradiction?

**Answer:** Not necessarily. APIs, provider versions, query synchronization hints, and flush modes can differ. Check your provider's contract and verify with SQL logging.

### Exercise 14: Bulk `DELETE` and `orphanRemoval`

Native SQL:

```sql
DELETE FROM purchase_orders WHERE id = ?;
```

**Question:** Does JPA's `orphanRemoval = true` on `Order.lines` run automatically as in `em.remove(order)`?

**Answer:** No. Native `DELETE` is not entity-lifecycle removal. Without DB FK cascades, it may throw a constraint error; even with DB cascades, loaded Java collections are not updated automatically.

### Exercise 15: Choosing a Safe Strategy

You need to update a `Book` via a domain method, run a native bulk `UPDATE`, and return the freshest data to the client.

**Suggested answer:** Define the transaction boundary; flush managed edits you want preserved before bulk DML; run the native SQL; discard/refresh potentially stale managed state (or use a fresh context); read a suitable DTO/scalar projection; commit and verify post-commit state if required. Avoid merging or flushing old stale graphs carelessly.

## 41. Checklist Before Combining Native SQL with JPA Managed Entities

1. **Are there dirty managed entities?** Which fields/associations are pending?
2. **Is the native SQL a `SELECT`, `UPDATE`, `DELETE`, or side-effecting procedure?**
3. **Which pending edits could the query depend on?**
4. **Is the persistence context joined to an active transaction?**
5. **Is flush mode `AUTO` or `COMMIT`?** Does the query set its own flush mode?
6. **Is the code using standard JPA `EntityManager` or provider-specific `Session`/APIs?**
7. **Is an explicit `flush()` needed before native `SELECT`/DML for semantic correctness?**
8. **Does the native query touch views, functions, or triggers that obscure query spaces?**
9. **Could early `INSERT`s happen due to `GenerationType.IDENTITY`?**
10. **Does native DML modify any entity currently managed in the context?**
11. **Could pending edits overwrite native DML, or vice versa?**
12. **Does native DML check/increment `@Version` per policy?**
13. **Will native SQL bypass callbacks, cascades, or `orphanRemoval`?**
14. **Could association collections become stale after native DML?**
15. **Should you `refresh()` specific entities, `detach()`, `clear()`, or open a new context?**
16. **If calling `clear()`, are there critical unflushed pending edits?**
17. **If calling `refresh()`, will local edits be overwritten?**
18. **Does the native query return scalars/`Object[]` or mapped entities?**
19. **If returning mapped entities, could it reuse a stale managed instance?**
20. **Are second-level or query caches configured that need provider-level invalidation?**
21. **Can concurrent transactions or external JDBC jobs edit the same rows?**
22. **Does transaction isolation affect visibility of recent edits?**
23. **Are exceptions from auto-flush caught and transactions rolled back properly?**
24. **Have SQL ordering and bind values been inspected in a safe environment?**
25. **Do integration tests verify both in-transaction behavior and fresh-context post-commit results?**
26. **Do tests check rollback behavior to avoid confusing flush with commit?**
27. **Are native `UPDATE`/`DELETE` tested with the entity already loaded in the identity map?**
28. **Are optimistic locking and lost updates tested under concurrency?**
29. **Are tests run against production-matching database, JDBC driver, and JPA provider versions?**
30. **Does the business service clearly own transaction and phase boundaries?**

This checklist does not mandate calling `flush()`, `refresh()`, or `clear()` after every query. Its purpose is helping you pick synchronization boundaries based on **context state and actual operational semantics**.

## Conclusion

Native SQL grants direct access to database capabilities, yet running it alongside JPA managed entities creates **two synchronization directions that must be managed intentionally**.

**First direction:** entities modified in the persistence context have not been flushed yet. A native `SELECT` reads data according to flush mode, transaction, and provider behavior; under `AUTO` inside a joined transaction, pending changes affecting results must be accounted for properly. Whenever business logic explicitly requires a native query to observe recent edits, `em.flush()` beforehand sets a clear boundary — remembering always that **flush is not commit**.

**Second direction:** native `UPDATE`/`DELETE` writes directly to the database, while managed entities inside the persistence context can retain stale values. Calling `flush()` does not resolve this direction; instead, use `refresh()`, `clear()`, selective `detach()`, or a fresh persistence context to read fresh state, taking care not to discard unflushed local edits or merge stale graphs.

For critical data — especially with `@Version`, associations/cascades, second-level caches, or concurrent transactions — never mix native DML and dirty checking on the same entity without an explicit strategy. Hand-written native SQL does not automatically inherit lifecycle callbacks or optimistic-locking behavior from standard JPA entity updates.

Reliable verification **separates observations**: getters reflect Java objects, native scalar `SELECT`s reflect SQL state within the transaction, and fresh `EntityManager`/context reads after commit reflect persisted state under transaction and cache policies. Combining these checks with SQL logging and integration tests against real databases and providers catches stale data, unexpected flushes, lost updates, and rollback bugs early.

Whenever facing a native query, ask: **“Which pending changes are waiting to go down to the DB? Which DB rows did native SQL modify? Which managed entities might hold stale state? And did I verify the outcome in the right transaction and context?”** Answering those four questions is the foundation for using native SQL safely alongside a JPA persistence context.
