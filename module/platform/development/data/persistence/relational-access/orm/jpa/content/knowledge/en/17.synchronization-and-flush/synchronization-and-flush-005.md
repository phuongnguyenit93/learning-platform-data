# Impact of Queries on Synchronization Timing

In JPA, when we modify a *managed entity*, the corresponding `INSERT`, `UPDATE`, or `DELETE` statement is not necessarily sent to the database immediately. The provider can hold changes in the **persistence context** and synchronize them when appropriate via a **flush** operation.

What often surprises developers is this: **a read query can also cause flush timing to occur earlier than expected**.

For example, within the same transaction:

```java
Book book = em.find(Book.class, 42L);
book.rename("Advanced JPA");

long total = em.createQuery(
    "SELECT COUNT(b) FROM Book b WHERE b.title = :title",
    Long.class
).setParameter("title", "Advanced JPA")
 .getSingleResult();
```

Calling `book.rename(...)` only modifies the Java object. Yet when the book-counting query executes, JPA must consider whether the pending title change affects the result. With the default `AUTO` flush mode and a persistence context joined to a transaction, the provider must ensure relevant changes are reflected in query processing. A common approach is to **flush before running the SELECT**.

Thus, "reading data" is not necessarily an operation with zero impact on the SQL stream. A `SELECT` statement may follow `UPDATE` statements triggered by earlier modifications in the same transaction.

The lesson **"Impact of Queries on Synchronization Timing"** belongs to the **Synchronization and Flush** chapter of **Data Persistence Relational Access ORM JPA**. We will distinguish flush from commit, explore when queries can trigger flushes, examine `AUTO`/`COMMIT` modes, look at the effects of JPQL/Criteria/native SQL, data consistency, common mistakes, and how to inspect actual SQL.

The examples use `jakarta.persistence`. Projects on older JPA versions can use the corresponding `javax.persistence` package.

## 1. Why doesn't JPA send SQL immediately after every setter?

With plain JDBC, an application usually calls `PreparedStatement.executeUpdate()` whenever it wants to update the database. With JPA, the application interacts primarily with **managed entities**:

```java
Book book = em.find(Book.class, 42L);
book.rename("New book title");
```

There is no `em.update(book)` method in the standard `EntityManager` API. The provider tracks persistent state changes of managed entities (commonly called **dirty checking**), and at a synchronization point, it decides which SQL statements need to be sent to the database.

Diagram:

```text
Entity is loaded and managed
           │
           ▼
book.rename("New title")
           │
           ▼
State in persistence context changes
           │
           │ Not necessarily SQL yet
           ▼
Synchronization requested (flush)
           │
           ▼
Provider generates/executes corresponding SQL
           │
           ▼
Database receives changes inside transaction
           │
           ▼
Successful commit confirms transaction
```

Deferral has clear benefits: the provider can coalesce multiple changes, order operations to satisfy foreign keys, batch SQL, and avoid firing statements after every setter. In return, developers must understand **when the system is forced to synchronize**.

One of those key moments is **when executing a query**.

## 2. Distinguishing in-memory changes, flush, and commit

Before examining queries, separate three concepts that are often treated as one.

### 2.1. Java object modification

```java
book.rename("Deep Dive ORM");
```

If `book` is managed, this change is recorded in the persistence context's state. From the method call alone, you cannot conclude an `UPDATE` statement has executed.

### 2.2. Flush

```java
em.flush();
```

`flush()` synchronizes necessary persistence context changes to the database per JPA semantics within an appropriate transaction scope. This can lead to `INSERT`, `UPDATE`, `DELETE`, or collection-related operations.

A successful flush **does not mean the transaction has committed**.

### 2.3. Commit

```java
em.getTransaction().commit();
```

Commit completes the transaction successfully and confirms its changes in the database. At commit, the provider generally must synchronize remaining pending changes per persistence rules.

Comparison table:

| Event | State in persistence context | Could SQL have run? | Database committed? |
| --- | --- | --- | --- |
| Calling setter on managed entity | Changed | Not necessarily | Not yet |
| Calling `persist(newEntity)` | Entity becomes managed | Possibly, depending on ID strategy | Not yet |
| Running query in `AUTO` mode | Provider guarantees results per AUTO rules | May emit SQL before query | Not yet, if transaction is still open |
| Calling `flush()` successfully | Necessary changes synchronized | Yes | Not yet if not committed |
| Calling `commit()` successfully | Transaction completed | Required SQL processed | Yes |
| Calling `rollback()` | Java object may still hold edited values | SQL may have run earlier | Transaction changes not confirmed |

**Flush is not commit. A query-triggered flush is not commit either.**

This explains why an SQL constraint error can surface while running a query, even though execution has not reached `commit()`.

## 3. Running entity and schema example

We use a simple `Book` entity:

```java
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

    @Column(name = "title", nullable = false, length = 200)
    private String title;

    @Column(name = "category", nullable = false, length = 50)
    private String category;

    @Version
    private long version;

    protected Book() {}

    public Book(String title, String category) {
        rename(title);
        changeCategory(category);
    }

    public Long getId() { return id; }
    public String getTitle() { return title; }
    public String getCategory() { return category; }
    public long getVersion() { return version; }

    public void rename(String newTitle) {
        if (newTitle == null || newTitle.isBlank()) {
            throw new IllegalArgumentException("title");
        }
        this.title = newTitle.trim();
    }

    public void changeCategory(String newCategory) {
        if (newCategory == null || newCategory.isBlank()) {
            throw new IllegalArgumentException("category");
        }
        this.category = newCategory.trim();
    }
}
```

Illustrative schema:

```sql
CREATE TABLE books (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    category VARCHAR(50) NOT NULL,
    version BIGINT NOT NULL
);
```

Actual key-generation syntax and constraint definitions depend on the database management system. Here `@Version` illustrates an additional consequence: when the provider flushes an entity update, the SQL may include a version check condition to detect concurrent updates.

All transaction examples below assume a resource-local `EntityManager` in an illustrative environment:

```java
EntityManager em = entityManagerFactory.createEntityManager();

try {
    em.getTransaction().begin();

    // JPA operations.

    em.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

In Spring or Jakarta EE, transactions may be managed by the framework/container. Do not blindly copy `getTransaction()` into a container-managed `EntityManager`; simply replace transaction management with the appropriate mechanism.

## 4. Flush mode: the key control when queries run

JPA defines two values in `FlushModeType`:

```java
FlushModeType.AUTO
FlushModeType.COMMIT
```

You can check the current flush mode:

```java
FlushModeType current = em.getFlushMode();
```

And change it using:

```java
em.setFlushMode(FlushModeType.AUTO);
```

The default mode of a persistence context is normally `AUTO` per JPA rules, unless configured otherwise by the application/framework.

### `AUTO`: queries must see relevant changes

With `AUTO`, when a persistence context has joined a transaction, the provider is responsible for ensuring **entity changes in the context that could affect the query result are reflected during query processing**.

The provider can fulfill this by flushing changes to the database, or by another mechanism ensuring accurate results. The specification does not require every query in AUTO to unconditionally issue a full SQL flush.

Distinction:

- **Result guarantee:** the query is processed accurately with respect to relevant pending changes.
- **Execution strategy:** the provider may flush or use another method.
- **SQL count:** not fixed by the specification.

### `COMMIT`: no guarantee queries see all pending changes

With `COMMIT`, pending changes are synchronized when the transaction commits per persistence rules. **The impact of persistence context changes on queries executed before commit is not guaranteed by the specification the way AUTO is.**

For instance, the application creates a new Book without flushing, then runs a `COUNT` query. In COMMIT mode, you should not write business logic assuming the count result definitely includes that new row.

Crucial point:

> `COMMIT` is not a promise that "the provider will absolutely never flush before commit". It mainly changes the guarantee about whether pending changes affect query results.

A provider might still have to execute SQL early due to key generation strategy, prior operations, constraints, or other implementation reasons. Therefore, COMMIT must not be treated as a promise that all write SQL is deferred until the `commit()` line.

### Comparison table

| Criterion | `AUTO` | `COMMIT` |
| --- | --- | --- |
| Primary intent | Ensure query processing sees relevant pending changes | Defer synchronization toward transaction commit, without AUTO's pending-change visibility guarantee |
| Can a query trigger a flush? | Yes | Do not assume an absolute yes/no |
| Guaranteed query sees unflushed new entity? | Must satisfy AUTO semantics if change affects result and context joined transaction | No equivalent guarantee |
| Does commit synchronize required changes? | Yes | Yes |
| Does explicit `em.flush()` work? | Yes | Yes |
| Is it a way to forbid all write SQL before commit? | No | No |
| Does it change DB isolation level? | No | No |

Choosing a flush mode is a decision about **query semantics and synchronization timing**, not a master switch for all transaction behavior.

## 5. How does a query automatically create the need to flush?

Suppose the database contains `Book #42`:

```text
id=42, title="Basic JPA", category="JAVA"
```

Inside a transaction:

```java
em.setFlushMode(FlushModeType.AUTO);

Book book = em.find(Book.class, 42L);
book.rename("Advanced JPA");

List<Book> found = em.createQuery(
    "SELECT b FROM Book b WHERE b.title = :name",
    Book.class
).setParameter("name", "Advanced JPA")
 .getResultList();
```

At the time the query runs, state exists in two layers:

```text
Persistence context:
Book #42.title = "Advanced JPA"

Database before synchronization:
books.id=42, title = "Basic JPA"
```

If the provider executed SQL `SELECT ... WHERE title = 'Advanced JPA'` directly on the unflushed database, record #42 would not appear. That would violate the result required by AUTO semantics when a relevant change exists.

Therefore, the provider can flush:

```sql
UPDATE books
SET title = ?, version = ?
WHERE id = ? AND version = ?;
```

before executing:

```sql
SELECT ...
FROM books
WHERE title = ?;
```

This SQL sequence is just **one common implementation**, not the only order guaranteed across every provider/version. JPA mandates correctness of query processing under AUTO rather than standardizing every internal SQL step.

### Timeline diagram

```text
Application                        Persistence context             Database
    │                                      │                         │
    │ find(Book, 42)                       │                         │
    ├─────────────────────────────────────►│──── SELECT ────────────►│
    │◄─────────────────────────────────────│◄─── row ────────────────│
    │                                      │                         │
    │ book.rename("Advanced JPA")          │                         │
    ├─────────────────────────────────────►│ state changed           │
    │                                      │ (UPDATE not guaranteed) │
    │                                      │                         │
    │ execute JPQL query                   │                         │
    ├─────────────────────────────────────►│                         │
    │                                      ├── UPDATE if needed ────►│
    │                                      ├── SELECT ──────────────►│
    │◄────────────────── results ──────────│◄── rows ────────────────│
    │                                      │                         │
    │ commit                               │                         │
    ├──────────────────────────────────────────────────────────────►│
```

The notable point is that the query moved synchronization timing **earlier than commit**.

## 6. Which operations actually "execute a query"?

The following code only creates a query object:

```java
TypedQuery<Book> query = em.createQuery(
    "SELECT b FROM Book b WHERE b.category = :category",
    Book.class
);
```

Merely calling `createQuery(...)` does not mean an SQL `SELECT` has been sent. A query is typically processed when an appropriate terminal operation is invoked, such as:

```java
query.setParameter("category", "JAVA");
List<Book> results = query.getResultList();
```

Or:

```java
Book book = em.createQuery(
    "SELECT b FROM Book b WHERE b.id = :id",
    Book.class
).setParameter("id", 42L)
 .getSingleResult();
```

Common query execution operations:

| API | Role | Can flush be involved? |
| --- | --- | --- |
| `createQuery(...)` | Creates/parses query object | Should not treat this call alone as executing SELECT |
| `setParameter(...)` | Binds parameters | Does not itself indicate the query ran |
| `getResultList()` | Fetches list of results | Yes, per flush mode and context |
| `getSingleResult()` | Fetches a single result | Yes, per flush mode and context |
| `getResultStream()` | Fetches results as a stream | Yes; query/consumption timing depends on implementation |
| `executeUpdate()` | Executes bulk UPDATE/DELETE | Has direct SQL impact and requires context synchronization awareness |
| `em.flush()` | Explicit flush request, not a query | Yes, per API |

Do not place logic right before `getResultList()` assuming "not committed yet, so the DB can't have run UPDATE yet". Under AUTO, executing the query may be the exact point where the provider does that.

## 7. Querying the same entity vs. filtering by attributes

Consider two ways of reading:

```java
Book book = em.find(Book.class, 42L);
book.rename("New title");

// Approach 1: look up the entity again by primary key.
Book same = em.find(Book.class, 42L);
```

`find()` can return the managed instance already in the persistence context, so it does not necessarily need new SQL or a flush to "see" the new title. Both `book` and `same` represent the same managed entity instance in the context.

Meanwhile:

```java
List<Book> list = em.createQuery(
    "SELECT b FROM Book b WHERE b.title = :title",
    Book.class
).setParameter("title", "New title")
 .getResultList();
```

This query relies on a filter condition in the database. If the DB does not have the new title yet, it would miss the record. Thus, answering the query properly under AUTO may require synchronization before evaluating the filter condition.

Points to distinguish:

- **Reading directly from a managed instance**: sees Java state in the context.
- **Finding by an already-managed primary key**: may return the same instance already in the context.
- **Executing a query with predicates/ordering/aggregates**: the database and provider must ensure results conform to the flush mode.
- **Returning entities from a query**: JPA still uses the identity map; if the entity is already managed, the query does not create a second managed instance for the same persistent identity.

Do not take the behavior of `find()` and deduce that every `SELECT` sees dirty state without any synchronization mechanism.

## 8. Counting and aggregate queries can also trigger flush

Fetching entity lists is not the only kind of query related to flushing. Aggregate queries can be directly affected by pending changes.

Example:

```java
em.setFlushMode(FlushModeType.AUTO);

Book book = new Book("Hibernate", "JAVA");
em.persist(book);

Long numberOfJavaBooks = em.createQuery(
    "SELECT COUNT(b) FROM Book b WHERE b.category = 'JAVA'",
    Long.class
).getSingleResult();
```

If inserting `book` has no `INSERT` in the database yet and the count query only reads the DB, the result will be missing the new row. Under AUTO in a joined transaction, the provider must ensure relevant changes are reflected in query processing.

Therefore, the query:

```sql
SELECT COUNT(*)
FROM books
WHERE category = 'JAVA';
```

may execute after the provider flushes the necessary changes.

Similarly, these queries must also account for pending changes:

```java
SELECT SUM(p.amount) FROM Payment p
SELECT MAX(o.createdAt) FROM PurchaseOrder o
SELECT COUNT(DISTINCT s.id) FROM Student s JOIN s.courses c
SELECT b.category, COUNT(b) FROM Book b GROUP BY b.category
```

If a new entity, a changed status, or a new link can affect `COUNT`, `SUM`, `JOIN`, or `GROUP BY`, the provider must handle it compatibly with the flush mode.

**Do not treat `COUNT` as "read-only, guaranteed not to flush".** It is still a query that can depend on data waiting to be synchronized.

## 9. Must flush occur before every query in AUTO?

No. `AUTO` is a **guarantee about result consistency**, not a rule that before every query the provider must flush the entire context.

Suppose the persistence context has a modified `Book`, while a query reads a completely independent `Warehouse` table:

```java
Book book = em.find(Book.class, 42L);
book.rename("New title");

List<Warehouse> warehouses = em.createQuery(
    "SELECT w FROM Warehouse w",
    Warehouse.class
).getResultList();
```

If the `Book` change does not affect the `Warehouse` query result, a provider may decide not to flush the pending `Book` update before `SELECT Warehouse`.

Some ORMs analyze the **query spaces/tables** accessed by the query and compare them with tables having pending changes. If they do not overlap, it can skip flushing at that time. However, this is a **provider optimization strategy**, not a portable contract that queries on non-overlapping tables will never flush.

Reasons a provider might flush even when the developer thinks it unnecessary:

- Complex queries with subqueries or joins that are difficult to analyze.
- Native SQL where affected tables are not clearly known to the provider.
- Inheritance mappings, secondary tables, collection tables, or join tables.
- Differences in internal strategies across providers/versions.
- Prior operations requiring synchronization.
- Other entity lifecycle or SQL emission requirements.

Conversely, under an appropriate mode, the provider may guarantee the result without executing the exact SQL sequence we predicted.

**Do not build business logic assuming "this SELECT doesn't touch the dirty table so it definitely hasn't flushed".** When precise control is needed, use appropriate APIs/transactions/constraints and verify on your specific provider.

## 10. Association changes also affect queries

Scalar fields like `title` are not the only things that become dirty. Associations can add or delete rows in join tables or alter foreign keys.

Suppose we have a relationship:

```java
@Entity
public class Student {
    @Id
    private Long id;

    @ManyToMany
    @JoinTable(
        name = "student_courses",
        joinColumns = @JoinColumn(name = "student_id"),
        inverseJoinColumns = @JoinColumn(name = "course_id")
    )
    private Set<Course> courses = new HashSet<>();

    // Appropriate constructors, getters, and domain methods.
}
```

Inside a transaction:

```java
Student student = em.find(Student.class, studentId);
Course course = em.find(Course.class, courseId);

student.enroll(course);

Long registered = em.createQuery(
    "SELECT COUNT(s) FROM Student s JOIN s.courses c " +
    "WHERE s.id = :sid AND c.id = :cid",
    Long.class
).setParameter("sid", studentId)
 .setParameter("cid", courseId)
 .getSingleResult();
```

If `enroll()` updates the **owning side** of the association, the query checking the link may depend on a new row in `student_courses` not yet written to the DB.

When running under AUTO in a joined transaction, the provider must ensure query results reflect relevant changes per guaranteed semantics.

Note: If `enroll()` only modifies the inverse side of a bidirectional relationship while the owning side remains unchanged, JPA has no obligation to treat it as a link update needing to be written to the join table. **Flush cannot fix an association ownership mistake.**

Similarly:

- Changing a `@ManyToOne` foreign key can affect `JOIN` or `WHERE` queries over that relationship.
- Adding/removing child entities in `@OneToMany` can affect `COUNT` or `EXISTS`.
- `@ElementCollection` can write to a collection table.
- `@ManyToMany` typically involves a join table.

This means evaluating "do pending changes affect the query?" must consider the entire mapping, not just the entity's main table.

## 11. Query-level flush mode: tuning for a single query

You do not have to change the flush mode of the entire `EntityManager`. JPA lets you set flush mode on `Query`/`TypedQuery` itself:

```java
TypedQuery<Book> query = em.createQuery(
    "SELECT b FROM Book b WHERE b.category = :category",
    Book.class
);

query.setParameter("category", "JAVA");
query.setFlushMode(FlushModeType.COMMIT);

List<Book> books = query.getResultList();
```

A single query can have a different flush mode from the context's default.

Example:

```java
em.setFlushMode(FlushModeType.AUTO);

TypedQuery<Long> countQuery = em.createQuery(
    "SELECT COUNT(b) FROM Book b",
    Long.class
);
countQuery.setFlushMode(FlushModeType.COMMIT);
Long count = countQuery.getSingleResult();
```

In this situation, the query uses `COMMIT` per the query setting. Do not expect the count query to reliably reflect all unflushed changes in the context.

### When should you change flush mode for a single query?

It can be useful in certain reporting cases, auxiliary queries that do not need pending state, or when optimizing ORM synchronization. Ask:

- Does the query need to see entities/associations just modified in the transaction?
- Is the query result used for critical business decisions or just informational display?
- Does it depend on invariants not yet checked at the DB?
- Are there operations emitting early SQL due to ID generation?
- Must the result be portable across multiple providers?

If the query is part of confirming "does the newly created data exist yet?", using `COMMIT` can make results unpredictable. When clear read-your-writes semantics are needed, `AUTO` within a transaction or a deliberate `flush()` is easier to understand.

## 12. Side-by-side example: `AUTO` vs. `COMMIT`

Suppose there are currently 5 Books in category `JAVA`.

### AUTO case

```java
em.getTransaction().begin();
em.setFlushMode(FlushModeType.AUTO);

Book newBook = new Book("JPA", "JAVA");
em.persist(newBook);

Long total = em.createQuery(
    "SELECT COUNT(b) FROM Book b WHERE b.category = :category",
    Long.class
).setParameter("category", "JAVA")
 .getSingleResult();

em.getTransaction().commit();
```

With a joined transaction and no other changes, the count query must properly account for the new Book potentially affecting the result. In this basic example, we expect the result to include the new Book, changing the count from 5 to 6.

The provider may have executed `INSERT` early due to `IDENTITY` or flushed before the query. Do not use predicted SQL statement counts to prove exactly where flush occurred; what matters is the result guarantee under AUTO.

### COMMIT case

```java
em.getTransaction().begin();
em.setFlushMode(FlushModeType.COMMIT);

Book newBook = new Book("JPA", "JAVA");
em.persist(newBook);

Long total = em.createQuery(
    "SELECT COUNT(b) FROM Book b WHERE b.category = :category",
    Long.class
).setParameter("category", "JAVA")
 .getSingleResult();

em.getTransaction().commit();
```

Under COMMIT, the impact of context changes on pre-commit queries is not specified the way AUTO is. On one provider/ID strategy, `INSERT` may already have happened, so the count may include the Book. With another configuration, the pending insert might not be processed the same way.

**Do not write a portable assertion that COMMIT must return 5, nor write an assertion that it always returns 6.**

If business logic requires certainty that data has been pushed to the DB before the query, use an explicit flush inside an appropriate transaction:

```java
em.persist(newBook);
em.flush();

Long total = em.createQuery(
    "SELECT COUNT(b) FROM Book b WHERE b.category = :category",
    Long.class
).setParameter("category", "JAVA")
 .getSingleResult();
```

At this point, the change has been flushed before the query. Yet the result is still subject to transaction isolation, concurrent data, and other query conditions.

## 13. How does explicit `flush()` help before a query?

There are cases where the application needs to control synchronization timing, such as:

- Detecting constraint violations before running the next step.
- Ensuring a query/SQL can rely on just-written changes.
- Synchronizing to obtain database-generated effects before a subsequent step uses them.
- Bounding where SQL failures can occur in a long business workflow.
- Coordinating with native queries or database logic not fully analyzed by the ORM.

Example:

```java
em.getTransaction().begin();

Book book = new Book("Advanced JPA", "JAVA");
em.persist(book);

em.flush(); // Intentional synchronization boundary.

Long count = em.createQuery(
    "SELECT COUNT(b) FROM Book b WHERE b.category = :category",
    Long.class
).setParameter("category", "JAVA")
 .getSingleResult();

em.getTransaction().commit();
```

Here, the code clearly expresses that before running the query, the application wants pending changes flushed.

### Benefits and costs

Explicit flush clarifies SQL timing, yet it can:

- Reduce the provider's ability to batch multiple writes.
- Surface constraint/optimistic locking errors earlier.
- Create extra work if called too often.
- In long transactions, expose more uncommitted changes to the DB, bringing locking/transaction log overhead.
- Not make data committed.
- Not make other transactions automatically see uncommitted data.

Do not call `em.flush()` after every setter out of habit. Only call it when there is a clear semantic or operational requirement.

## 14. Native SQL queries: be extra cautious with flush expectations

JPA allows:

```java
Query query = em.createNativeQuery(
    "SELECT COUNT(*) FROM books WHERE category = ?"
);
query.setParameter(1, "JAVA");

Number count = (Number) query.getSingleResult();
```

With a native query, the provider may not be able to fully analyze all tables, views, functions, stored procedures, or logical effects of the SQL statement the way it analyzes JPQL over the entity model.

Exact flush behavior for native queries depends on:

- ORM provider (e.g., Hibernate, EclipseLink).
- API used (standard `EntityManager` or provider-specific API).
- Current flush mode and transaction.
- Synchronization/query-space metadata known to the provider.
- Provider version and configuration.

Some providers may flush more conservatively before native queries. Some extension APIs allow explicitly declaring the tables/entities a query depends on to avoid unnecessary flushes. Those are **provider-specific features**, not a common contract you can copy across every JPA implementation.

### Do not assume native SQL always sees pending object state

If a native query directly reads a column modified on a managed entity whose change has not been flushed, the database may not have the new value yet. Inside a transaction under AUTO, the provider has obligations per the query specification; how that guarantee is achieved and native SQL specifics depend on query type and implementation. When a native operation serves critical business logic, **control flushing explicitly and test on your exact provider** if read-after-write guarantees are needed.

Illustrative example:

```java
Book book = em.find(Book.class, 42L);
book.changeCategory("DATABASE");

em.flush();

Number count = (Number) em.createNativeQuery(
    "SELECT COUNT(*) FROM books WHERE category = ?"
).setParameter(1, "DATABASE")
 .getSingleResult();
```

Here, flush expresses a clear intent before the SQL query uses the change within the same transaction.

### Native queries are not necessarily read-only

A `createNativeQuery(...)` can execute arbitrary SQL or DML depending on the API and database. Do not consider it "read-only" based on the method name. Distinguish `SELECT` queries from native `UPDATE`/`DELETE`s, and consider persistence context synchronization after bulk SQL modifies rows.

## 15. Bulk UPDATE/DELETE complicates things further

A bulk JPQL query can modify data directly at the database level:

```java
int updated = em.createQuery(
    "UPDATE Book b SET b.category = :newCategory " +
    "WHERE b.category = :oldCategory"
).setParameter("newCategory", "PROGRAMMING")
 .setParameter("oldCategory", "JAVA")
 .executeUpdate();
```

This is a **bulk operation**, not equivalent to loading each Book and calling `changeCategory()`.

Two separate issues must be handled:

1. **Before the bulk query runs**, are there pending changes in the context affecting the bulk operation's predicate/result? Consider flush mode, provider, and synchronization needs.
2. **After the bulk query runs**, already-loaded managed Book instances may still hold stale state, because bulk DML does not automatically update every object in the persistence context.

Example:

```java
em.getTransaction().begin();

Book book = em.find(Book.class, 42L);
// book.category = "JAVA" when loaded.

em.createQuery(
    "UPDATE Book b SET b.category = :category WHERE b.id = :id"
).setParameter("category", "DATABASE")
 .setParameter("id", 42L)
 .executeUpdate();

// book may still have category "JAVA" in memory.

em.getTransaction().commit();
```

A subsequent `em.find(Book.class, 42L)` in the same context can return the old managed instance, rather than automatically updating its state after the bulk operation.

### Why are overwrite bugs easy to hit?

If after a bulk update the application modifies another property on the stale managed Book and the provider later flushes, depending on mapping/update strategy there is a risk of overwriting DB state unexpectedly. Furthermore, bulk updates have specific rules regarding versioning and callbacks; do not assume all guarantees of single-entity managed updates apply automatically to bulk queries.

Handling depends on the case:

- Flush pending changes that the database needs to see **before** the bulk query.
- After the bulk operation, refresh specific entities if needed.
- Or clear the persistence context at an appropriate boundary.
- Or run the bulk operation in a separate context/transaction.
- Clearly design versioning, locking, and second-level cache effects.

Note:

```java
em.clear();
```

detaches **all** managed entities and can discard unflushed changes. Do not use `clear` as an "absolute safety net" if the transaction holds other important pending changes.

## 16. A confusing order-of-operations example

Suppose the code is:

```java
em.getTransaction().begin();

Book book = em.find(Book.class, 42L);
book.rename("New title");

Long matches = em.createQuery(
    "SELECT COUNT(b) FROM Book b WHERE b.title = :title",
    Long.class
).setParameter("title", "New title")
 .getSingleResult();

book.changeCategory("DATABASE");

em.getTransaction().commit();
```

Under AUTO, when the count query executes, the provider may flush the `title` change before the query. After the query, the application modifies `category`, so **two synchronization phases** may occur within the same transaction:

```text
T0  Book loaded
T1  Modify title (pending)
T2  Count query
    └── May flush UPDATE title for query accuracy
T3  Modify category (pending)
T4  Commit
    └── Flushes remaining category change
T5  Transaction commits successfully
```

On a given provider, you may observe two `UPDATE`s instead of the single `UPDATE` that would occur without a query in between. This is a **real performance reason** why where you place a query in a workflow can affect round-trips and batching.

However, do not assert that two `UPDATE`s will definitely always happen. SQL depends on provider, snapshot/dirty checking, dynamic updates, ID strategy, transaction, and flush optimizations.

### Design lesson

If a query is not needed between two edits, complete related changes first and then run the query or commit. This can reduce intermediate flushes.

If the query **needs** to check state after changing `title` but before changing `category`, the early flush may match business requirements. Correctness must take precedence over an SQL optimization incompatible with the workflow.

## 17. Queries can surface constraint errors early

Suppose `title` must be unique within a `category`:

```sql
ALTER TABLE books
ADD CONSTRAINT uq_books_category_title
UNIQUE (category, title);
```

Code:

```java
em.getTransaction().begin();

Book book = em.find(Book.class, 42L);
book.rename("Duplicate title");

List<Book> candidates = em.createQuery(
    "SELECT b FROM Book b WHERE b.category = :category",
    Book.class
).setParameter("category", book.getCategory())
 .getResultList();

em.getTransaction().commit();
```

If the provider flushes the pending UPDATE before the query, the database can detect the unique violation **right at `getResultList()`** instead of waiting until `commit()`.

Therefore, an exception thrown from a query line does not necessarily mean the `SELECT` is wrong. The cause may be an **INSERT/UPDATE/DELETE flushed before the SELECT**.

Errors that can appear during a query-triggered flush:

- `NOT NULL` violation.
- `UNIQUE` violation.
- Foreign key violation.
- Optimistic locking conflict.
- Data truncation or conversion error.
- Constraints from DB triggers/checks.
- Deadlock or lock timeout while writing pending changes.

### How to debug

When seeing a stack trace pointing to `getResultList()` while the error is `ConstraintViolationException` or `OptimisticLockException`:

1. Inspect which managed entities/associations were modified **before the query**.
2. Check the flush mode of the query and context.
3. Enable SQL logging and safe bind-parameter logging.
4. Identify which `INSERT`/`UPDATE`/`DELETE` ran before the SELECT.
5. Check actual constraints and data.
6. Roll back the transaction if the error renders it unable to continue.
7. Fix the root cause in data/mapping/transaction, rather than simply removing the query that triggered the flush.

**Moving the query further down will not fix a business error**; in many cases it merely postpones the error to `commit()`.

## 18. Transaction boundaries determine flush guarantees

The query flush rules above must be placed in the context of **whether the persistence context has joined a transaction**.

In JPA, when **there is no active transaction or the persistence context has not joined a transaction**, the provider must not flush pending modifications to the database just because flush mode is set to AUTO. Hence, you cannot simply say "every AUTO query always sends SQL UPDATE before SELECT".

Context:

```text
Persistence context joined to active transaction
    └── AUTO: provider must ensure relevant changes
        are reflected during query processing.

No joined active transaction
    └── Must not flush pending modifications to DB
        just to run a query in transactional style.
```

In transaction-scoped environments, the container typically manages the context and transaction. In application-managed resource-local `EntityManager`, begin/commit/rollback appropriately.

### Can queries run outside a transaction?

Many read queries can execute outside a transaction depending on API and provider, though **you must not assume such a query will automatically commit changes in the context**. Bulk modifying queries usually require an appropriate transaction and can throw `TransactionRequiredException` if a transaction is missing when needed.

### Unsynchronized persistence contexts

Jakarta Persistence provides an **unsynchronized** context mechanism in supporting environments, which can later join a transaction via `joinTransaction()`. Merely having a system-level transaction does not automatically mean every unsynchronized context has joined. When relying on flush/query guarantees, verify the **joined** state of the context.

This is why simple rules like "AUTO always flushes" or "a query always sees all prior setters" break down when transactions/contexts are ignored.

## 19. Query read-your-writes differs from what other transactions see

An important misconception:

> If a query in my transaction sees newly changed data, do other transactions also see that data right away?

Not necessarily.

Suppose transaction A:

```text
A1: modifies Book #42
A2: AUTO query causes provider to flush UPDATE
A3: query in A sees the change
A4: not yet committed
```

Transaction B running concurrently is governed by database isolation levels and locks. Under common isolation levels like READ COMMITTED, B generally **does not see** A's uncommitted changes.

`flush()` only sends SQL inside the transaction; it is not an announcement that all other clients will read the new value. When A rolls back, flushed changes are not confirmed either.

### Distinguishing three levels

| Level | Contents |
| --- | --- |
| Persistence context | Managed objects and pending changes in memory |
| Database transaction | SQL that has run, though possibly uncommitted |
| Observation by another transaction | Depends on isolation/locking and commit |

Query-triggered flush affects **when changes sync from context to DB**, without altering isolation levels.

If another system needs to see changes, verify **commit** and use an appropriate consistency/integration mechanism; calling `flush()` alone is not enough.

## 20. Performance impact: query placement and batching

JPA can defer and coalesce SQL updates/inserts, yet a query can introduce an intermediate flush boundary.

Illustrative example:

```java
em.getTransaction().begin();

for (Book book : booksToRename) {
    book.rename("Prefix: " + book.getTitle());

    // Query inside the loop:
    Long count = em.createQuery(
        "SELECT COUNT(b) FROM Book b WHERE b.category = :cat",
        Long.class
    ).setParameter("cat", book.getCategory())
     .getSingleResult();
}

em.getTransaction().commit();
```

With AUTO, querying on every iteration can force the provider to inspect pending changes and flush repeatedly. Consequences can include:

- Multiple SQL passes/round-trips.
- Smaller batches of coalesced changes.
- Earlier transaction log or lock pressure.
- Repeated aggregate queries.
- Harder-to-predict error locations.

A potentially better organization:

```java
em.getTransaction().begin();

for (Book book : booksToRename) {
    book.rename("Prefix: " + book.getTitle());
}

// Query only when the result is actually needed.
Long count = em.createQuery(
    "SELECT COUNT(b) FROM Book b WHERE b.category = :cat",
    Long.class
).setParameter("cat", "JAVA")
 .getSingleResult();

em.getTransaction().commit();
```

However, do not reorder operations if business logic requires the query after each item to decide the next step. Prioritize semantics over optimization.

### There is no guarantee that "AUTO = full flush every time"

A provider may detect that a query does not involve dirty tables and skip flushing. It may also apply other optimizations. So to measure performance:

- Inspect actual SQL and flush counts.
- Measure transaction latency.
- Check batching and batch sizes.
- Inspect the number of dirty/managed entities.
- Analyze indexes and query plans.
- Avoid inferring from annotations alone.

## 21. Inspecting SQL and flushes in development

To understand the real application, observe **SQL order** rather than just reading code.

You can use:

- Provider SQL logging (e.g., Hibernate SQL logging configuration).
- Bind parameter logging in safe environments.
- ORM-supported statistics/metrics, if enabled.
- Database statement logs/profilers.
- Integration tests on the project's target database.

An easily recognizable hypothetical order:

```text
SELECT ... FROM books WHERE id = 42
UPDATE books SET title = ?, version = ? WHERE id = ? AND version = ?
SELECT COUNT(*) FROM books WHERE title = ?
COMMIT
```

If `UPDATE` appears before `SELECT COUNT`, that indicates the provider synchronized pending state before the query. If `UPDATE` does not appear, check whether there really was a dirty change, whether the entity is managed, whether the transaction is joined, whether the query is relevant, and which strategy the provider uses.

### Details that easily affect observation

**GenerationType.IDENTITY:** `INSERT` may run early to obtain the ID, not necessarily due to a query-triggered flush.

**Query cache:** providers may use caches under suitable conditions; do not assume every query call emits an SQL SELECT.

**Dynamic update:** SQL `UPDATE` may include only modified columns, depending on provider/config.

**Bytecode enhancement:** dirty-state detection mechanics may differ, though managed entity semantics must still hold.

**Native queries:** providers may flush more conservatively because table dependencies are unclear.

**Query-specific flush mode:** `Query.setFlushMode(...)` can override the general setting.

**Transaction infrastructure:** Spring/Java EE may manage contexts, read-only hints, and lifecycles per custom configuration; do not treat framework hints as portable JPA laws.

The goal is identifying **the true cause** of a flush, not just counting SQL statements.

## 22. Testing query effects on results

An integration test is valuable for verifying real `AUTO` behavior with uncommitted changes. Example assuming JUnit and an `EntityManager` with a proper transaction.

### Testing that an AUTO query sees relevant changes

```java
@Test
void autoQuerySeesChangedTitle() {
    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        Book book = em.find(Book.class, existingBookId);
        book.rename("Unique Title For Test");

        List<Book> matches = em.createQuery(
            "SELECT b FROM Book b WHERE b.title = :title",
            Book.class
        ).setParameter("title", "Unique Title For Test")
         .getResultList();

        assertTrue(matches.contains(book));

        em.getTransaction().rollback();
    } finally {
        em.close();
    }
}
```

The illustrative example assumes the test title does not collide with another book and flush mode is AUTO. What should be tested is **the query processing relevant changes**, not asserting an exact single UPDATE statement. When using `contains`, verify `Book`'s `equals()`/`hashCode()`; for the same managed instance, checking reference equality or ID may be cleaner for identity-focused tests.

### Do not use COMMIT tests as fixed assertions

Do not write a portable test like:

```java
// Wrong if treated as a general guarantee of COMMIT:
assertEquals(oldCount, countBeforeCommit);
```

Under COMMIT, observability of pending changes before commit is not standardized like AUTO; ID strategies, prior flushes, and providers can yield different results.

Instead, COMMIT tests can be used to **document behavior of a specific provider/version** or verify that after an explicit `flush()`, a query in the same transaction receives matching data.

### Testing query-triggered flush and constraint errors

Design an integration test with a unique constraint:

1. Create two Books in the same category with initially different titles.
2. Begin a transaction.
3. Rename one Book to the title currently used by the other Book.
4. Execute a relevant query under AUTO.
5. Observe the error and the provider's SQL sequence.
6. Roll back the transaction and close the context.

Do not assume exception placement is completely portable; the goal is seeing that the provider **can** surface the error during a query-triggered flush rather than only at commit.

## 23. Cases where queries do not need to flush because the object is already managed

Some read operations do not generate a database query, such as reading an attribute directly:

```java
Book book = em.find(Book.class, 42L);
book.rename("Advanced JPA");

String title = book.getTitle();
```

`title` is read from the Java object. No flush is needed just for the getter to see the modified field.

Similarly:

```java
Book same = em.find(Book.class, 42L);
```

within the same persistence context can return the exact same already-managed instance.

However, if code must aggregate across multiple entities from the DB:

```java
Long total = em.createQuery(
    "SELECT COUNT(b) FROM Book b WHERE b.title = :title",
    Long.class
).setParameter("title", "Advanced JPA")
 .getSingleResult();
```

then this is a query with different semantics. AUTO's guarantee may require synchronization so the result reflects the change.

**Reading a field on a managed entity and querying a set via SQL are not completely equivalent.**

## 24. Avoid using flush mode to hide mapping or constraint errors

Suppose a ManyToOne relationship is required:

```java
@ManyToOne(optional = false)
@JoinColumn(name = "author_id", nullable = false)
private Author author;
```

Code sets `author = null` and then queries under AUTO. The provider may flush and receive a `NOT NULL`/foreign key error.

Switching the query to COMMIT just because you want "the query not to error" merely postpones the error until commit; it does not fix the invalid association.

Similarly:

- Duplicate unique keys.
- New entity referencing an unpersisted transient entity.
- Two sides of a bidirectional relationship out of sync.
- Invalid enum/converter data.
- Stale optimistic locking version.

Flush mode cannot fix invalid data. The proper fix is correcting business logic, mappings, cascades, or transactions/constraints.

## 25. Quick decision table: which queries deserve attention?

| Situation | What to watch out for? |
| --- | --- |
| Modify managed entity then `find` same ID again | May return same managed object, not necessarily SQL query |
| Modify managed entity then JPQL filter on that field | AUTO ensures relevant pending change is reflected in query |
| `persist` new entity then query `COUNT` | AUTO may trigger synchronization SQL before count |
| Modify association then query `JOIN`/`EXISTS` | Must account for FK/join table and owning side |
| Query reading another unrelated table | Provider may optimize away flush, though never strictly guaranteed |
| `Query.setFlushMode(COMMIT)` | Pending changes affecting pre-commit query are not guaranteed like AUTO |
| Native SQL | Consider provider and query-space behavior; flush explicitly if required |
| Bulk JPQL UPDATE/DELETE | May need flush beforehand and stale-context handling afterward |
| Query inside an entity-mutating loop | Risk of repeated intermediate flushes and poor batching |
| Query throws constraint error | May be caused by write SQL flushed before SELECT |
| No active/joined transaction | Provider must not flush pending state to DB for an AUTO query |
| Explicit `flush()` before query | Pending SQL is synchronized in transaction, yet uncommitted |

A table like this helps classify issues before concluding "JPA flushed too early" or "JPA hasn't updated yet".

## 26. Common mistakes

### Mistake 1: "A SELECT query is read-only so it cannot trigger an UPDATE"

Under AUTO, the provider can flush pending changes before executing SELECT to guarantee query accuracy. That is why an UPDATE exception can appear on the `getResultList()` line.

### Mistake 2: "Default AUTO always flushes before every query"

Not required by the standard. AUTO requires results consistent with relevant changes; the provider may optimize or use another mechanism.

### Mistake 3: "COMMIT definitely issues no write SQL before commit"

Inaccurate. A provider can emit SQL early due to generated IDs or explicit flushes, and COMMIT does not define an absolute ban on all SQL before commit.

### Mistake 4: "Once flushed, other transactions must see it"

False. Flush synchronizes within the current transaction; visibility from other transactions depends on isolation/locking/commit.

### Mistake 5: "Calling `createQuery()` immediately runs SELECT on the DB"

Usually queries are processed when a terminal operation such as `getResultList()` or `getSingleResult()` is invoked.

### Mistake 6: "JPQL COUNT doesn't need to flush because it only returns one number"

Count still depends on rows and attributes waiting to be modified, so it can trigger a flush under AUTO.

### Mistake 7: "Only queries on the exact same table cause a flush"

Providers can analyze table dependencies, yet native queries, joins, collection tables, and implementation strategies make guessing from a single table name unreliable.

### Mistake 8: "Bulk update updates every managed entity in memory"

No. Bulk JPQL DML can change the DB while already-loaded instances remain stale. Use proper refresh/clear/transaction boundaries.

### Mistake 9: "Switching to COMMIT fixes constraint violations"

If data is invalid, the error is simply postponed until flush/commit. Fix the root cause.

### Mistake 10: "Just flush after every setter to keep things clear"

This can increase round-trips, hurt batching, and does not solve commit requirements. Flush explicitly only when needed.

### Mistake 11: "Without a transaction, AUTO still flushes writes to the DB"

The provider must not flush pending modifications when the persistence context has not joined an active transaction. Distinguish out-of-transaction queries from joined-transaction queries.

### Mistake 12: "Once an entity is loaded, queries always see the latest DB data"

The persistence context has an identity map; a managed entity can hold stale state after bulk SQL or external transactions. Query flushing and refreshing are distinct mechanisms.

## 27. Reasoning exercises

### Exercise 1: Modify title then query by title

```java
em.setFlushMode(FlushModeType.AUTO);

Book book = em.find(Book.class, 42L);
book.rename("New title");

List<Book> found = em.createQuery(
    "SELECT b FROM Book b WHERE b.title = :title",
    Book.class
).setParameter("title", "New title")
 .getResultList();
```

**Question:** Why might the provider emit UPDATE before SELECT?

**Hint:** The predicate relies on the pending `title` update. Under AUTO in a joined transaction, the query must reflect relevant changes; flushing before the query is a common way to ensure that.

### Exercise 2: Count query after persist

```java
Book book = new Book("JPA", "JAVA");
em.persist(book);

Long count = em.createQuery(
    "SELECT COUNT(b) FROM Book b WHERE b.category = 'JAVA'",
    Long.class
).getSingleResult();
```

**Question:** Can `COUNT` affect INSERT timing?

**Answer:** Yes. If the new Book affects the count result, under AUTO the provider must ensure the result reflects it; it may flush before the query. IDENTITY can also cause INSERT to happen early independently of the query.

### Exercise 3: COMMIT mode

```java
em.setFlushMode(FlushModeType.COMMIT);
em.persist(new Book("JPA", "JAVA"));

Long count = em.createQuery(
    "SELECT COUNT(b) FROM Book b",
    Long.class
).getSingleResult();
```

**Question:** Can we assert `count` definitely excludes the new Book?

**Answer:** No. Under COMMIT, the effect of pending changes on pre-commit queries is not guaranteed by the specification like AUTO. The provider may already have sent SQL due to ID generation or another flush.

### Exercise 4: Constraint error surfaced at query

`book.rename("Duplicate title")` followed by `getResultList()`; an exception reports a unique constraint violation.

**Question:** Is the SELECT written incorrectly?

**Answer:** Not necessarily. The query may have triggered a flush before SELECT, and it is the pending UPDATE that the database rejected.

### Exercise 5: Flush and another transaction

A modifies Book, calls `em.flush()`, and has not committed yet; B queries the data in a separate transaction.

**Question:** Is B guaranteed to see the new title?

**Answer:** No. It depends on DB isolation/locking; at common isolation levels, uncommitted data is invisible to B. Flush is not commit.

### Exercise 6: Unrelated query

Modify Book and then query Warehouse, which has no relationship with Book.

**Question:** Does JPA AUTO always flush the Book update?

**Answer:** There is no such absolute rule. The provider may skip flushing if the change does not affect the query; or it may flush due to its own strategy. Do not write code relying on a non-portable optimization.

### Exercise 7: Bulk UPDATE

A managed Book has `category = "JAVA"`. Run a JPQL bulk update setting category to `"DATABASE"`.

**Question:** Does `book.getCategory()` automatically update immediately?

**Answer:** Not guaranteed. Bulk DML can change the database while the persistence context keeps stale state. Use refresh/clear or appropriate context boundaries.

### Exercise 8: Querying repeatedly inside a loop

On every loop iteration, modify a managed Book and then run a statistical query.

**Question:** What is the performance risk?

**Answer:** Queries under AUTO can create repeated intermediate flush points, reducing batching and increasing round-trips. Consider grouping operations and queries when business semantics allow.

### Exercise 9: No joined transaction

A persistence context that has not joined an active transaction has object modifications, then executes an AUTO query.

**Question:** May the provider flush changes to the database as it would in a joined transaction?

**Answer:** No. The specification does not allow flushing pending modifications to the database without an active/joined transaction; manage context lifecycles properly.

### Exercise 10: A query with its own flush mode

`em` is in AUTO, but one query calls `setFlushMode(COMMIT)`.

**Question:** Which semantics apply to that query?

**Answer:** The query uses its explicit flush mode, so pending changes cannot be expected to affect the result under AUTO guarantees.

## 28. Procedure for analyzing a query causing an unexpected flush

When write SQL appears before a query, analyze step by step:

1. **Identify managed entities:** Were any instances modified since the last flush?
2. **Identify pending changes:** `persist`, `remove`, dirty scalar fields, FKs, join tables, collection tables?
3. **Check the transaction:** Has the context joined an active transaction?
4. **Check flush mode:** Is `EntityManager` on AUTO or COMMIT? Does the query have its own mode?
5. **Check query type:** JPQL, Criteria, native SQL, bulk UPDATE/DELETE?
6. **Check what data the query needs:** Do predicates, JOIN, COUNT, SUM, GROUP BY, or ORDER BY depend on pending changes?
7. **Check provider/version:** Are there query-space strategies, flush optimizations, caches, or early IDENTITY inserts?
8. **Inspect SQL sequence:** Are there INSERT/UPDATE/DELETE statements before SELECT?
9. **Check errors:** Is a constraint/optimistic locking failure coming from flush rather than SELECT?
10. **Check transaction after error:** Does it need rollback and a fresh context?
11. **Check performance:** Is the query inside a loop creating many flush/batch boundaries?
12. **Fix at the right layer:** Move query position, use explicit flush, query-level flush mode, transaction management, or fix mapping/data—depending on the goal.

If differences remain across databases/providers after investigation, document them as **implementation-dependent behavior** requiring integration tests against your exact deployed stack.

## Conclusion

In JPA, **synchronization timing is not governed solely by explicit `flush()` or `commit()`; query execution can also strongly influence it**. With `FlushModeType.AUTO` in a persistence context joined to a transaction, the provider must ensure pending changes that can affect query results are reflected during query processing. One common implementation is flushing necessary write SQL before executing `SELECT`.

With `FlushModeType.COMMIT`, the effect of pending changes on pre-commit queries does not carry the same guarantee. Do not interpret COMMIT as "forbidding all SQL before commit", and do not interpret AUTO as "always flushing before every SELECT". JPQL, Criteria, native SQL, bulk DML, associations, generated IDs, query caches, and provider strategies can all influence execution details.

Most importantly, **flush is not commit**: queries can trigger write SQL and surface errors earlier, yet the transaction can still roll back; other transactions do not automatically see uncommitted data.

When you need to predict behavior accurately, ask four questions: **"Which managed changes are pending? Does the query depend on them? Which flush mode and transaction is the context using? When does the provider actually synchronize?"** Answering these enables designing semantically sound queries, explaining exceptions thrown at `getResultList()`, and avoiding unnecessary flushes that degrade performance.
