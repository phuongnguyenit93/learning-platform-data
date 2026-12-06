# FlushMode and Supported Modes by Hibernate or Jakarta Persistence API

In Hibernate, **dirty checking** detects changes to managed entities, while **flush** is the process of synchronizing writable changes from the persistence context to the database via SQL. An important question immediately follows: **when should Hibernate flush?**

The answer is governed by the **flush mode**. Jakarta Persistence (JPA) defines two standard modes: `AUTO` and `COMMIT`. Hibernate provides finer-grained modes, including `ALWAYS`, `AUTO`, `COMMIT`, and `MANUAL`. The choice does not just affect performance; it also affects when queries observe recently modified data, when SQL constraints are checked, and the application's responsibility to call `flush()`.

A key point to remember from the start:

> **Flush is not commit.** A flush can send `INSERT`, `UPDATE`, or `DELETE` statements to the database within the current transaction; only when the transaction commits successfully do those changes become confirmed results under transaction rules. A rollback can still undo SQL that has already been flushed.

This article explains the modes according to the exact API in use, compares their effects on queries and transactions, and provides examples to help identify when to rely on the default flush behavior and when explicit control is needed.

## 1. Context: persistence context, dirty checking, and flush

Suppose we have a simple entity:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer")
public class Customer {

    @Id
    private Long id;

    @Column(name = "full_name", nullable = false)
    private String fullName;

    protected Customer() {}

    public Customer(Long id, String fullName) {
        this.id = id;
        this.fullName = fullName;
    }

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public void rename(String newName) {
        this.fullName = newName;
    }
}
```

Within a transaction:

```java
Customer customer = entityManager.find(Customer.class, 42L);
customer.rename("Nguyen An");
```

Because `customer` is a **managed entity**, Hibernate can detect that `fullName` has changed compared to its tracked state. However, right after `rename`, an SQL `UPDATE` is not necessarily sent to the database.

You can visualize the process as follows:

```mermaid
flowchart TD
    A["Managed entity loaded into persistence context"] --> B["Application modifies field / adds / removes entity"]
    B --> C["Changed state and actions awaiting synchronization"]
    C --> D{"When is a flush needed?"}
    D -->|"Automatically per FlushMode"| E["Dirty checking + SQL INSERT/UPDATE/DELETE"]
    D -->|"Explicit flush() call"| E
    E --> F["Database executes SQL within the transaction"]
    F --> G{"End of transaction"}
    G -->|"commit"| H["Changes are persisted"]
    G -->|"rollback"| I["Transaction changes are discarded"]
```

Hibernate does not only perform dirty checking on basic fields. Operations such as `persist`, `remove`, relationship changes, and managed collections can also produce actions that need to be synchronized on flush. The SQL details depend on the ID generation strategy, cascades, mappings, and how Hibernate processes its action queue.

### 1.1. Three moments not to conflate

| Moment | What happens | What has not necessarily happened |
|---|---|---|
| Modifying a Java field | The managed object holds the new value | No SQL `UPDATE` has necessarily been sent |
| Flush | Hibernate synchronizes eligible changes to the database within the transaction | No commit has happened yet |
| Commit | The transaction is confirmed if it succeeds | Does not mean every query before commit saw the same result if a restrictive flush mode was used |

Example:

```java
customer.rename("Nguyen An");  // Changes Java state.
entityManager.flush();         // May execute UPDATE immediately.
transaction.commit();          // Confirms the transaction.
```

Calling `flush()` can also surface constraint violations earlier than commit time. However, after a flush, the transaction can still fail and roll back; you should never report "permanently saved successfully" merely because `flush()` did not throw an exception.

## 2. What does FlushMode control and what does it not control?

**Flush mode** controls the policy for **automatically synchronizing the persistence context** at points Hibernate deems appropriate, especially before query execution and at transaction boundaries.

Flush mode does **not** decide:

- Whether an entity is managed or detached.
- Whether a query uses a `JOIN` or a separate `SELECT` for an association.
- Whether a transaction is committed or rolled back.
- Whether the JDBC connection has `autoCommit = true`.
- How many rows in the database match a query.
- Whether a collection is lazy-loaded.
- Data modification permissions or business constraints.
- Whether an explicit `flush()` call is replaced by a commit.

A "less frequent" flush mode is also **not a business-level read-only mode**. It only changes synchronization timing; write permissions still must be protected through application architecture, transactions, validation, and database privileges.

## 3. Two API layers: Jakarta Persistence and Hibernate

Hibernate applications typically interact through one of two APIs:

**Jakarta Persistence:**

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.FlushModeType;
```

**Hibernate native:**

```java
import org.hibernate.Session;
import org.hibernate.FlushMode;
```

They have similar names, but they are **not the same enum**.

| API | Enum type | Main modes |
|---|---|---|
| Jakarta Persistence | `jakarta.persistence.FlushModeType` | `AUTO`, `COMMIT` |
| Hibernate | `org.hibernate.FlushMode` | `ALWAYS`, `AUTO`, `COMMIT`, `MANUAL` |

Both `AUTO` and `COMMIT` can be configured through either JPA or Hibernate; `ALWAYS` and `MANUAL` are extended options belonging to the Hibernate API and are not part of standard `FlushModeType`.

A project might use `EntityManager` for most business logic and call `unwrap(Session.class)` in specific places to use Hibernate options. Doing so couples the application to a specific implementation and should be documented as an architectural decision.

### 3.1. Do not import the wrong enum

Notice the difference between these two snippets:

```java
entityManager.setFlushMode(FlushModeType.COMMIT);
```

```java
session.setHibernateFlushMode(FlushMode.MANUAL);
```

Do not write `entityManager.setFlushMode(FlushMode.MANUAL)`: the JPA method accepts `FlushModeType`, not `org.hibernate.FlushMode`. Likewise, Hibernate-specific APIs use Hibernate's enum type.

## 4. `FlushModeType.AUTO` in Jakarta Persistence

`AUTO` is the default flush mode in the standard JPA model unless configured otherwise.

```java
entityManager.setFlushMode(FlushModeType.AUTO);
```

In JPA semantics, when a query executes within a transaction, the provider must ensure that the query results reflect any updates in the persistence context **that could affect those query results**. The provider may achieve this via a flush or another mechanism; the specification does not require every query to emit SQL immediately.

Hibernate typically implements **auto-flush when needed**. In particular, for JPQL/HQL, it can check whether the tables involved in the query overlap with the tables that currently have pending changes awaiting synchronization.

### 4.1. Example of a query seeing pending changes

```java
Customer customer = entityManager.find(Customer.class, 42L);
customer.rename("Nguyen An");

// A query on Customer may require an auto-flush.
List<Customer> result = entityManager.createQuery(
    "select c from Customer c " +
    "where c.fullName = :name",
    Customer.class
)
.setParameter("name", "Nguyen An")
.getResultList();
```

From a business perspective, a query executed in a transaction under flush mode `AUTO` needs semantics that reflect relevant managed changes. Hibernate can flush `UPDATE customer` before the query rather than letting the database filter against the old name.

Do not turn this example into an assumption that every `SELECT` query triggers an `UPDATE` beforehand. The condition **affecting the query result** is what matters.

### 4.2. Unrelated queries may not trigger a flush

Suppose we add another entity:

```java
@Entity
@Table(name = "audit_event")
public class AuditEvent {

    @Id
    private Long id;

    @Column(name = "message")
    private String message;

    protected AuditEvent() {}
}
```

Within a transaction, if the application modifies only `Customer` and then queries `AuditEvent`:

```java
Customer customer = entityManager.find(Customer.class, 42L);
customer.rename("Nguyen An");

List<AuditEvent> events = entityManager.createQuery(
    "select a from AuditEvent a",
    AuditEvent.class
).getResultList();
```

The `customer` and `audit_event` tables have no overlap under this simple mapping. Hibernate in `AUTO` mode can often skip flushing before the event query and synchronize the customer change later, such as before commit.

This is a Hibernate behavioral optimization, not a contract that any JPQL query not joining customer will **never** flush under every complex mapping.

## 5. `FlushModeType.COMMIT` in Jakarta Persistence

`COMMIT` leans toward deferring synchronization until the transaction commits, rather than enforcing handling before every query as in `AUTO`.

```java
entityManager.setFlushMode(FlushModeType.COMMIT);
```

A crucial detail to memorize: **the Jakarta Persistence specification leaves the effect of pending uncommitted changes on query results undefined in `COMMIT` mode**. In other words, you must not write logic that relies on a query definitely seeing or definitely not seeing unflushed changes.

Example:

```java
Customer customer = entityManager.find(Customer.class, 42L);
customer.rename("Nguyen An");

List<Customer> matches = entityManager.createQuery(
    "select c from Customer c where c.fullName = :name",
    Customer.class
)
.setParameter("name", "Nguyen An")
.getResultList();
```

With `FlushModeType.COMMIT`, the result of a query related to unflushed changes is **not guaranteed by the specification to behave like `AUTO`**. Different providers or specific situations can produce different results.

You should also distinguish between two access patterns:

- `entityManager.find(Customer.class, 42L)` can return the managed instance itself, which already has the new name in the persistence context.
- A JPQL filter by name executed against the database might not see the new value yet if the SQL `UPDATE` has not been flushed.

Therefore, do not extrapolate from a single `find` call that every `WHERE` query will observe the same updated state.

### 5.1. When a query needs guaranteed synchronized results

If a workflow uses `COMMIT` mode, yet after modifying an entity a subsequent query must see the transaction's changes under database semantics, call flush explicitly when appropriate:

```java
customer.rename("Nguyen An");
entityManager.flush();

List<Customer> result = entityManager.createQuery(
    "select c from Customer c where c.fullName = :name",
    Customer.class
)
.setParameter("name", "Nguyen An")
.getResultList();
```

After a successful `flush()`, the relevant SQL has been sent within the transaction, so subsequent queries in the same transaction normally see the effects of those writes subject to DB isolation and constraints. However, this **does not mean the transaction has committed** or that other transactions can see the data.

## 6. `org.hibernate.FlushMode` modes

Hibernate provides four commonly used modes:

| Hibernate `FlushMode` | General behavior | Purpose |
|---|---|---|
| `ALWAYS` | Flushes before every query per Hibernate's policy, in addition to other flush points | When synchronization before every query is desired and higher cost is acceptable |
| `AUTO` | Flushes on commit and when needed before queries to ensure appropriate consistency | Default choice balancing correctness and performance |
| `COMMIT` | Mainly flushes before commit; limits auto-flush before queries | Reduces pre-query flushes when semantics allow |
| `MANUAL` | Flushes only on explicit application request under normal circumstances | Specialized control, often used in certain read flows or intentional batching |

This summary is a design guide. Exact flush behavior still depends on the query API, transaction, mappings, generated IDs, bulk operations, and Hibernate version.

### 6.1. `FlushMode.ALWAYS`

`ALWAYS` instructs Hibernate to proactively flush before queries according to this mode's policy, even when the query does not directly touch a table with pending changes.

```java
Session session = entityManager.unwrap(Session.class);
session.setHibernateFlushMode(FlushMode.ALWAYS);
```

Example:

```java
Customer customer = session.find(Customer.class, 42L);
customer.rename("Nguyen An");

// Query on AuditEvent even though it is unrelated to Customer.
List<AuditEvent> events = session.createQuery(
    "from AuditEvent", AuditEvent.class
).getResultList();
```

With `ALWAYS`, Hibernate may proceed to flush right before the `AuditEvent` query, causing pending changes on `Customer` to be synchronized earlier than under `AUTO`.

**Trade-off:** every query introduces another opportunity for dirty checking/flushing, increasing CPU usage, SQL traffic, and advancing when constraints are evaluated. `ALWAYS` is rarely a good default for a typical CRUD application.

### 6.2. `FlushMode.AUTO`

This is the most common Hibernate choice, corresponding to JPA's default intent. Hibernate flushes automatically before commit and before queries that are likely to need synchronization, depending on query spaces and the query type.

```java
session.setHibernateFlushMode(FlushMode.AUTO);
```

The advantage is that the application does not need to call `flush()` after every `persist` or setter, while avoiding unnecessary flushes in many unrelated read scenarios.

### 6.3. `FlushMode.COMMIT`

```java
session.setHibernateFlushMode(FlushMode.COMMIT);
```

Hibernate mainly synchronizes when the transaction is about to commit. Consequently, queries executed before commit might not reflect pending changes when evaluated by the database. Certain special cases can still issue SQL early or flush according to specific rules; do not interpret this mode as a promise that "Hibernate will never emit SQL before commit."

### 6.4. `FlushMode.MANUAL`

```java
session.setHibernateFlushMode(FlushMode.MANUAL);
```

In `MANUAL` mode, Hibernate does not flush automatically at standard points; the application must **explicitly call `flush()`** when synchronization is desired. In particular, do not assume `Transaction.commit()` will automatically flush all changes as it does under `AUTO`.

Example:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    session.setHibernateFlushMode(FlushMode.MANUAL);

    Customer customer = session.find(Customer.class, 42L);
    customer.rename("Nguyen An");

    session.flush(); // Essential if you want the changes written.
    tx.commit();
}
```

If you omit `session.flush()` when using `MANUAL`, changes to managed fields may **fail to synchronize to the database** before the transaction ends. Do not use `MANUAL` as a general optimization trick for write flows unless the code tightly controls flush timing.

### 6.5. `MANUAL` does not mean an absolute read-only transaction

Some operations may require immediate SQL due to ID generation, bulk/query operations, or direct JDBC calls; setting `MANUAL` is not a firewall that blocks all SQL writes. System-level read-only enforcement requires proper transaction policies, database privileges, and application architecture.

## 7. Comparing `AUTO`, `COMMIT`, `ALWAYS`, and `MANUAL` on the same scenario

Suppose a transaction performs these steps:

1. Read `Customer #42`.
2. Modify `fullName`.
3. Query `AuditEvent` (an unrelated table).
4. Query `Customer` filtering by `fullName`.
5. End the transaction.

The table below describes typical Hibernate behavior when there is no explicit flush and no special configuration:

| Point in time | `ALWAYS` | `AUTO` | `COMMIT` | `MANUAL` |
|---|---|---|---|---|
| Right after setter | Usually not flushed yet | Usually not flushed yet | Usually not flushed yet | Usually not flushed yet |
| Before `AuditEvent` query | Flushes | Usually no flush needed | Usually no auto-flush | No auto-flush |
| Before `Customer` query related to change | Flushes | May flush due to query overlap | Auto-flush not guaranteed | No auto-flush |
| At commit | Remaining pending actions processed per lifecycle | Usually flushes | Usually flushes | Does not auto-flush by default |
| To force a flush at a specific point | Call `flush()` | Call `flush()` | Call `flush()` | **Must call `flush()`** |

This table does not mean Hibernate **always** emits a SQL `UPDATE` at every point labeled "Flushes". If there are no actual changes or the actions to synchronize have already been processed, a flush may generate no write SQL.

## 8. How to set the flush mode on `EntityManager`

JPA API:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.FlushModeType;

entityManager.setFlushMode(FlushModeType.AUTO);
// or
entityManager.setFlushMode(FlushModeType.COMMIT);

FlushModeType configured = entityManager.getFlushMode();
```

The flush mode set on `EntityManager` acts as the baseline policy for query and flush operations within that context, unless overridden on a specific query or configured otherwise by the provider/framework.

With a container-managed or transaction-scoped `EntityManager` in a framework, you must understand who creates it, who closes it, and who applies configuration. Do not manually open or close an `EntityManager` inside a dependency-injected service if the framework owns its lifecycle.

### 8.1. Setting the flush mode on a JPA query

```java
TypedQuery<Customer> query = entityManager.createQuery(
    "select c from Customer c where c.fullName = :name",
    Customer.class
);

query.setFlushMode(FlushModeType.AUTO);
query.setParameter("name", "Nguyen An");

List<Customer> customers = query.getResultList();
```

Query-level flush mode lets you specify the policy applied when **that query executes**, without altering the default setting of the entire persistence context.

A query with `FlushModeType.COMMIT` can limit auto-flushing before that particular query; however, the transaction still needs to flush/commit properly, and other operations may use a different mode. Do not assume a query-level override permanently changes the flush mode of the whole `EntityManager`.

### 8.2. Keep the scope small and clear

If only one special query needs `AUTO` semantics or wants to restrict auto-flushing, prefer a query-level setting instead of changing the entire `EntityManager`'s flush mode and forgetting to restore it.

Example of a general workflow:

```java
// Context-wide policy remains AUTO.
entityManager.setFlushMode(FlushModeType.AUTO);

TypedQuery<AuditEvent> query = entityManager.createQuery(
    "select a from AuditEvent a order by a.id",
    AuditEvent.class
);

query.setFlushMode(FlushModeType.COMMIT);
List<AuditEvent> events = query.getResultList();
```

Evaluate what pending data the query can actually observe. If a query depends on unflushed changes, `COMMIT` may be inappropriate.

## 9. How to set the flush mode via Hibernate `Session`

When using the native API:

```java
import org.hibernate.FlushMode;
import org.hibernate.Session;

Session session = entityManager.unwrap(Session.class);

session.setHibernateFlushMode(FlushMode.MANUAL);

FlushMode current = session.getHibernateFlushMode();
```

`setHibernateFlushMode` explicitly communicates the Hibernate enum type being configured. Some versions also provide `setFlushMode` or alternative method names for compatibility; when writing new code, follow the current API of the exact Hibernate version in use.

### 9.1. Flush mode on a Hibernate query

Some Hibernate Query APIs provide their own flush mode option:

```java
import org.hibernate.query.Query;

Query<Customer> query = session.createQuery(
    "from Customer c where c.fullName = :name",
    Customer.class
);

query.setHibernateFlushMode(FlushMode.ALWAYS);
query.setParameter("name", "Nguyen An");

List<Customer> result = query.getResultList();
```

`setHibernateFlushMode` on a query is a Hibernate extension: it allows using `ALWAYS` or `MANUAL` at the query level when supported by the API/version. Method names and query types can change across Hibernate major versions; rely on your actual dependency rather than mixing Hibernate 5 and Hibernate 6 APIs.

### 9.2. Be careful when changing the mode temporarily

A service may share the same persistence context across multiple tasks. If you switch a `Session` from `AUTO` to `MANUAL` and forget to restore it, subsequent writes may fail to flush as expected.

Management pattern example:

```java
Session session = entityManager.unwrap(Session.class);

FlushMode previous = session.getHibernateFlushMode();
try {
    session.setHibernateFlushMode(FlushMode.MANUAL);

    // Read data or perform controlled operations.
    // If any writes must be saved, flush explicitly.
} finally {
    session.setHibernateFlushMode(previous);
}
```

Restoring the mode in `finally` prevents accidentally keeping the configuration change after the code block finishes. Even so, **restoring the mode does not automatically flush pending changes**; the application still has to decide when to flush or roll back.

Do not arbitrarily modify the flush mode on an `EntityManager`/`Session` managed by other framework components unless you clearly understand the transaction boundaries.

## 10. Auto-flush with JPQL/HQL and query spaces

A distinctive feature of Hibernate is its ability to identify **query spaces** — the tables that may be affected by a query or participate in its result — to decide whether an auto-flush is needed before an HQL/JPQL query in `AUTO` mode.

Example with two separate entities:

```text
Customer      -> customer table
AuditEvent    -> audit_event table
```

A transaction modifies a customer:

```java
Customer customer = session.find(Customer.class, 42L);
customer.rename("Nguyen An");
```

Query on an unrelated table:

```java
session.createQuery(
    "from AuditEvent", AuditEvent.class
).getResultList();
```

Hibernate may skip flushing because the query does not depend on the `customer` table.

Query on a related table:

```java
session.createQuery(
    "from Customer c where c.fullName = :name",
    Customer.class
)
.setParameter("name", "Nguyen An")
.getResultList();
```

Hibernate may flush before the query because the pending `UPDATE customer` intersects with the query spaces containing `customer`.

### 10.1. Do not equate a query space with a single table

An entity can map to multiple tables due to inheritance, secondary tables, or collections. An HQL query with joins, fetches, or subqueries can also touch multiple tables. Thus, the actual auto-flush decision mechanism can be more complex than the simple two-table example.

Do not build business logic that relies on "query A will definitely not flush" just by glancing at the entity name in the HQL string. When correctness requires synchronization at a specific point, call `flush()` deliberately.

### 10.2. A query returning a managed instance does not mean SQL has flushed

If a query returns `Customer #42`, which is already managed, Hibernate may return the object from the identity map with its new in-memory state. However, `WHERE` conditions and `COUNT`/`SUM` aggregates may be evaluated in the database.

Therefore:

- "What field value does the returned object have?" is one question.
- "Which rows match the SQL condition when the query executes?" is another question.

Flush mode is especially critical for the second question.

## 11. Native SQL: common differences between `EntityManager` and `Session`

Native queries require special attention because Hibernate cannot always infer which tables a query affects from a raw SQL string alone.

With Jakarta Persistence `EntityManager` in `AUTO` mode, native queries are typically handled so that required state is synchronized beforehand, following JPA semantics.

```java
Customer customer = entityManager.find(Customer.class, 42L);
customer.rename("Nguyen An");

Object count = entityManager.createNativeQuery(
    "select count(*) from customer"
).getSingleResult();
```

Depending on the provider, a native query through `EntityManager` may trigger a flush even when the framework does not parse every table in the SQL string.

With Hibernate native `Session`, auto-flush before native SQL can behave differently. If Hibernate does not know the query space touches the `customer` table, some configurations or versions may not flush pending changes before a native query even in `AUTO` mode.

### 11.1. Registering tables/entities used by a native query

Hibernate native queries provide an API to declare synchronization regions:

```java
import org.hibernate.query.NativeQuery;

NativeQuery<?> query = session.createNativeQuery(
    "select count(*) from customer"
);

query.addSynchronizedEntityClass(Customer.class);

Object count = query.getSingleResult();
```

`addSynchronizedEntityClass(Customer.class)` gives Hibernate metadata about the entity/table the native query touches, allowing auto-flush and invalidation to behave appropriately.

There are also APIs to synchronize by query space or entity name depending on the version. The core idea is to **declare the SQL's dependency on ORM state**, rather than leaving Hibernate to guess from an arbitrary SQL string.

### 11.2. When certainty is required, flush explicitly

```java
customer.rename("Nguyen An");
session.flush();

Object count = session.createNativeQuery(
    "select count(*) from customer"
).getSingleResult();
```

At this point, pending state has been synchronized within the transaction prior to the query. Consider query type, dialect, isolation level, and performance; do not mechanically call `flush()` after every setter.

### 11.3. Do not generalize one behavior across all APIs

Statements like "native SQL always flushes before running" or "native SQL never auto-flushes" are both overly absolute. Behavior depends on **EntityManager vs. Session, flush mode, query synchronization, and Hibernate version**.

For critical use cases, verify the actual mode and API in use. Do not run a test with JPA `EntityManager` and assume it behaves identically with a Hibernate `Session` native query.

## 12. Flush with transaction commit, rollback, and SQL errors

Example of a resource-local JPA transaction:

```java
EntityTransaction tx = entityManager.getTransaction();

try {
    tx.begin();

    Customer customer = entityManager.find(Customer.class, 42L);
    customer.rename("Nguyen An");

    // With flush mode AUTO, the provider typically flushes on commit.
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

This example applies to a resource-local `EntityManager`; with JTA or Spring-managed transactions, do not call `begin`/`commit` manually—let the transaction manager coordinate them.

### 12.1. Flushed SQL can still be rolled back

```java
tx.begin();

Customer customer = entityManager.find(Customer.class, 42L);
customer.rename("Nguyen An");

entityManager.flush(); // UPDATE may have already executed.

tx.rollback(); // The transaction discards the flushed changes.
```

If another connection under a typical isolation level queries before the transaction commits, it will not necessarily see uncommitted changes. Data visibility rules depend on the isolation level and DBMS.

**Flush is synchronization within the transaction, not the commit point.**

### 12.2. Flush can detect constraint exceptions early

```java
Customer customer = entityManager.find(Customer.class, 42L);
customer.rename(null);

entityManager.flush(); // May throw an exception due to NOT NULL.
```

If the `full_name` column is `NOT NULL`, the SQL `UPDATE` can be rejected by the database during flush. Without an explicit flush, the error might only surface right before or during commit.

Note that constraints can be configured as **deferred** in the database, so some violations still only appear at commit even if `flush()` was called. Likewise, deadlocks or commit failures can arise later.

### 12.3. After an exception during flush, do not continue using the Session as normal

When a flush fails due to a persistence/JDBC error, the transaction may already be in a state where it cannot validly continue. The safe handling pattern is typically:

1. Stop performing operations in that unit of work.
2. Roll back the transaction if still needed and possible.
3. Close or release the `Session`/`EntityManager` according to the framework lifecycle.
4. Start a new unit of work if business logic needs to retry after addressing the root cause.

Do not switch flush mode from `AUTO` to `MANUAL` and keep writing to "dodge" an exception. That only delays or hides the error; the persistence context state after an error may no longer be trustworthy.

## 13. `MANUAL` in batch jobs: benefits and responsibilities

Some large data-processing flows need control over when SQL is sent and when entities are released from the first-level cache.

Example using Hibernate `Session` and transaction:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    session.setHibernateFlushMode(FlushMode.MANUAL);

    try {
        int batchSize = 100;

        for (int i = 0; i < customers.size(); i++) {
            session.persist(customers.get(i));

            if ((i + 1) % batchSize == 0) {
                session.flush();
                session.clear();
            }
        }

        session.flush(); // Remaining elements in the final partial batch.
        session.clear();

        tx.commit();
    } catch (RuntimeException ex) {
        tx.rollback();
        throw ex;
    }
}
```

This example illustrates explicit control:

- `flush()` sends the required changes to the database within the transaction.
- `clear()` detaches managed entities from the context to reduce tracking memory.
- `commit()` confirms the transaction.
- `MANUAL` requires calling `flush()`, including for the final incomplete batch.

**`flush()` and `clear()` are not an interchangeable pair.** If you call `clear()` before flushing, unsynchronized changes risk being dropped from managed state.

### 13.1. JDBC batching and flush mode are two different mechanisms

A setting such as:

```properties
hibernate.jdbc.batch_size=50
```

relates to JDBC statement batching. It does not determine when the persistence context flushes. Conversely, calling `flush()` after every single entity can defeat batch grouping and increase round-trips.

When tuning batch processing, consider:

- Hibernate flush mode.
- JDBC batch size.
- ID generation strategy (`IDENTITY` can restrict insert batching).
- `flush/clear` timing.
- Transaction size, locks, and retries.
- Managed collections and cascades in the same context.

Do not switch to `MANUAL` simply because it seems to produce "fewer SQL queries"; SQL statement count and flush timing are two separate concerns.

## 14. `MANUAL` mode in Spring read flows

In some Spring + Hibernate setups, `@Transactional(readOnly = true)` can cause the framework to adjust flush behavior—for example, using Hibernate `MANUAL` to avoid unnecessary dirty checking and auto-flushing in a read-only transaction.

```java
@Service
public class CustomerQueryService {

    private final CustomerRepository customers;

    public CustomerQueryService(CustomerRepository customers) {
        this.customers = customers;
    }

    @Transactional(readOnly = true)
    public CustomerSummary findSummary(Long id) {
        Customer customer = customers.findById(id).orElseThrow();
        return new CustomerSummary(
            customer.getId(),
            customer.getFullName()
        );
    }
}
```

`CustomerSummary` in this example is an application-defined DTO/record.

However:

- `readOnly = true` is a **transaction hint/configuration** interpreted contextually by the transaction manager and provider.
- You must not assume every Spring version, transaction manager, and JPA provider switches the Hibernate `Session` to the exact same flush mode.
- It is **not an authorization mechanism that prevents `UPDATE` at the database**.
- You should not sneakily modify entities inside a read-only transaction expecting the changes to definitely be saved or definitely be blocked.

If a service needs to write data, design an explicit write transaction and use an appropriate flush mode. If a service only reads data, projections/DTOs and read-only transactions can help, but they do not replace properly scoped queries.

### 14.1. Do not interfere with flush mode on a framework-managed context without understanding the transaction

A `Session` bound to a Spring transaction may have its flush mode configured by the framework and restored when the transaction finishes. Changing the mode mid-transaction and leaving it altered can cause other repositories or services in the same transaction to behave unexpectedly.

If you need a Hibernate-specific mode, isolate it to an intentional service/repository, document the rationale, and avoid modifying a session shared with unrelated operations.

## 15. FlushMode and `@GeneratedValue`: can SQL occur before flush?

Yes. Flush mode does not mean that **all** write SQL waits until flush.

For example:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

With `IDENTITY`, the database typically has to execute an `INSERT` to generate the primary key value. Hibernate may need to issue SQL early upon `persist` or at a specific point, rather than waiting for a general flush.

Consequently:

```java
entityManager.persist(newCustomer);
```

can trigger early SQL depending on the generator, transaction, and provider. Do not conclude that `COMMIT` or `MANUAL` mode prevents all `INSERT`s before commit.

Likewise, a direct JDBC operation or a bulk query using a separate API can execute SQL at call time. Flush mode primarily controls **automatic synchronization of pending ORM state**, not the execution schedule of every SQL command in the application.

### 15.1. `flush()` does not assign IDs by a single rule

Some generators allocate IDs before the SQL `INSERT` is actually sent. Others require the database to generate the ID. Therefore, seeing `entity.getId() != null` does not prove the transaction has committed, and not having called `flush()` does not prove no SQL has run.

If the application needs to verify that data is durably stored, rely on transaction commit outcomes and constraints, not merely the state of the ID field.

## 16. FlushMode and bulk JPQL/HQL, native DML

Suppose an application modifies a managed `Customer` and then runs a bulk update:

```java
Customer customer = entityManager.find(Customer.class, 42L);
customer.rename("Nguyen An");

int count = entityManager.createQuery(
    "update Customer c " +
    "set c.fullName = :newName " +
    "where c.id = :id"
)
.setParameter("newName", "Nguyen Binh")
.setParameter("id", 42L)
.executeUpdate();
```

Bulk JPQL/HQL typically **executes SQL directly** and does not synchronize back every managed instance with the bulk update's result. As a result, a discrepancy can arise between `customer.fullName` in memory and the database value after the bulk operation.

This is not solely a FlushMode issue; it is the difference between:

- Modifying managed entities via dirty checking.
- Bulk operations that directly affect multiple SQL rows.

If you mix both mechanisms in the same transaction, determine the flush ordering and manage the persistence context so stale in-memory state does not overwrite bulk results.

A common pattern is:

```java
entityManager.flush();  // Synchronize pending ORM state.
entityManager.clear();  // Use only when appropriate: detaches managed entities.

entityManager.createQuery(
    "update Customer c set c.fullName = :name " +
    "where c.id = :id"
)
.setParameter("name", "Nguyen Binh")
.setParameter("id", 42L)
.executeUpdate();
```

After `clear`, the old `customer` reference is detached; to inspect the new state, look up the entity again in the new/current context. Do not call `clear()` mechanically if the context still holds valid unsynchronized changes or entities that subsequent code relies on.

## 17. Query-level `COMMIT` is not how to optimize every query

A common question: "If `AUTO` can flush before a query, should we set every query to `COMMIT` to make things faster?"

No, because:

1. If a query needs to see pending changes, `COMMIT` may return results that violate business expectations.
2. SQL is deferred until commit, causing constraint errors to surface later.
3. A transaction may accumulate changes that an immediate subsequent query needs to aggregate over the updated state.
4. Performance is not just flush count; SQL count, execution plans, network latency, and locks also matter.
5. Hibernate's `AUTO` mode typically avoids flushing before unrelated queries, so it does not blindly flush on every `SELECT`.

Instead of changing modes broadly, first identify which query causes a flush, why the flush happens, and whether business logic requires synchronization.

### 17.1. Cases where `COMMIT` can be useful

A unit of work performs many modifications, then runs only queries that are guaranteed not to need visibility into pending changes, and commits at the end. If those queries trigger unnecessary flushes, `COMMIT` may be worth considering.

The conditions are that the code does not rely on queries returning updated state before commit, writes and constraints are properly handled, and the performance impact is measured in a realistic environment.

### 17.2. Cases where `ALWAYS` can be useful

Certain specialized workflows with native queries or constraint checks require every query to follow synchronized ORM state. `ALWAYS` can simplify behavior, at higher cost than `AUTO`. Usually, calling `flush()` at a clear business boundary is easier to control than setting the entire `Session` to `ALWAYS`.

## 18. Timeline example with two queries and one transaction

Suppose the `customer` table currently holds:

```text
id = 42, full_name = "Lan"
```

Within a transaction:

```java
Customer customer = entityManager.find(Customer.class, 42L);
customer.rename("Lan Nguyen");

Long numberOfLanNguyen = entityManager.createQuery(
    "select count(c) from Customer c " +
    "where c.fullName = :name",
    Long.class
)
.setParameter("name", "Lan Nguyen")
.getSingleResult();
```

The `COUNT` query is evaluated by the database, so its behavior relates directly to the flush mode.

```mermaid
sequenceDiagram
    participant App as Application
    participant PC as Persistence Context
    participant DB as Database
    App->>PC: find(Customer, 42)
    PC->>DB: SELECT customer
    DB-->>PC: full_name = "Lan"
    App->>PC: rename("Lan Nguyen")
    Note over PC: Dirty state; SQL UPDATE may not have run yet
    App->>PC: JPQL COUNT for name "Lan Nguyen"
    alt AUTO and query relates to change
        PC->>DB: UPDATE customer
        PC->>DB: SELECT COUNT(...)
        DB-->>PC: count reflects update in transaction
    else COMMIT or MANUAL, not yet flushed
        PC->>DB: SELECT COUNT(...)
        DB-->>PC: Result may not reflect pending update
    end
    App->>PC: commit / flush per mode
```

With `AUTO`, Hibernate typically needs to flush before the `COUNT` query touching the `customer` table. With `COMMIT`, query results regarding pending updates have no consistency guarantee under JPA. With `MANUAL`, do not expect an auto-flush for the query to see the new state; call `flush()` explicitly if business logic requires it.

This leads to a practical rule: **when a query's result determines the next business step and depends on changes just made, design the flush boundary explicitly instead of relying on guesswork.**

## 19. Common misconceptions when using FlushMode

| Misconception | Why it is wrong | Recommended approach |
|---|---|---|
| "`flush()` is a commit" | SQL executed in a transaction can still be rolled back | Distinguish synchronization from transaction confirmation |
| "`AUTO` flushes before every query" | Hibernate can inspect query spaces and overlap | Observe actual SQL; keep the default when suitable |
| "`COMMIT` guarantees queries do not see pending changes" | JPA leaves query impact undefined in this mode | Do not rely on unflushed query results; call flush if needed |
| "`MANUAL` still auto-saves on commit" | Hibernate `MANUAL` does not auto-flush by default | Call `flush()` where persistence is required |
| "`MANUAL` is a safe read-only mode" | It does not block all SQL or write permissions | Use transaction policies and DB privileges |
| "`setFlushMode` and `setHibernateFlushMode` take the same enum" | JPA and Hibernate define two different enum types | Import and use the matching API |
| "Native queries always behave like JPQL" | Query spaces and API paths can differ | Synchronize native queries or flush explicitly |
| "Call `flush` after every setter to be safe" | Adds overhead, breaks batching, and surfaces errors prematurely without need | Flush at unit-of-work boundaries or query requirements |
| "`clear` after flush means commit" | `clear` detaches state; it does not confirm the transaction | Still need to commit the transaction |
| "Having an ID means data is durably saved" | IDs can be allocated before commit | Rely on transaction outcome |
| "Changing flush mode fixes constraint errors" | Constraints still apply when SQL executes | Fix data/mappings and roll back on error |
| "Spring read-only always equals Hibernate MANUAL" | Depends on framework, provider, and version | Check actual transaction configuration |

## 20. Diagnosing when SQL runs earlier or later than expected

If Hibernate logs SQL before a query unexpectedly, distinguish among:

- SQL generated by **auto-flush**.
- SQL required for **`IDENTITY` key generation**.
- SQL from the query itself, bulk update/delete, or native DML.
- SQL from lazy-loading an association, which is not necessarily a flush.
- SQL triggered by an explicit `flush()` call in another framework component or service.

Useful details to inspect during investigation:

1. Current flush mode on `EntityManager` or `Session`.
2. Whether a query-level flush mode override exists.
3. Whether the query is JPQL/HQL, Criteria, or native SQL.
4. Which tables have pending actions and which tables the query depends on.
5. Transaction manager configuration, `@Transactional`, and `readOnly`.
6. Any calls to `flush`, `saveAndFlush`, or context manipulation in repositories.
7. Whether ID generators, cascades, and batch settings force early SQL.
8. Whether the SQL error occurred during flush, commit, or query execution.
9. Whether the transaction has rolled back or the persistence context still holds invalid state.
10. Actual query count, written row count, and execution time.

If enabling Hibernate SQL logging and bind-parameter logging for debugging, protect sensitive data and avoid turning on verbose logging indiscriminately in production.

### 20.1. APIs that help inspect state

```java
FlushModeType jpaMode = entityManager.getFlushMode();

Session session = entityManager.unwrap(Session.class);
FlushMode hibernateMode = session.getHibernateFlushMode();
```

You can enable Hibernate statistics if needed:

```properties
hibernate.generate_statistics=true
```

However, statistics are a measurement tool, not an automatic explanation of every SQL cause. One flush does not necessarily equal one write statement, and flush count alone does not tell the whole story about data volume transferred.

## 21. Practice A: the difference between `AUTO` and `COMMIT`

Scenario: within a transaction, a service renames a customer from `"Lan"` to `"Lan Nguyen"` and immediately runs a JPQL `COUNT` filtering by the new name.

```java
entityManager.setFlushMode(FlushModeType.AUTO);

Customer c = entityManager.find(Customer.class, 42L);
c.rename("Lan Nguyen");

Long count = entityManager.createQuery(
    "select count(x) from Customer x " +
    "where x.fullName = :name",
    Long.class
)
.setParameter("name", "Lan Nguyen")
.getSingleResult();
```

**Questions:**

1. Why might Hibernate flush before the `COUNT` query?
2. If you switch the mode to `FlushModeType.COMMIT`, can you assume `count` will match `AUTO`?
3. If the application needs the query to definitely reflect the updated data in the DB, which action expresses that intent clearly?

**Answers:**

1. The `COUNT` query depends on the `customer` table, which currently has pending changes.
2. No. Under `COMMIT` mode, JPA leaves the impact of pending state on query results undefined.
3. Call `entityManager.flush()` in the transaction before the query, then run the query under appropriate DB isolation/semantics, or keep `AUTO` when that is the appropriate contract.

## 22. Practice B: losing changes when using `MANUAL`

Given the Hibernate snippet:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    session.setHibernateFlushMode(FlushMode.MANUAL);

    Customer c = session.find(Customer.class, 42L);
    c.rename("New Name");

    tx.commit();
}
```

**Question:** Can you guarantee the DB has the new name after commit? If not, how do you fix it?

**Answer:** No. `MANUAL` does not auto-flush before commit by default. Unless other write SQL ran earlier, changes tracked by dirty checking may not be synchronized.

Fix with an explicit flush:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    session.setHibernateFlushMode(FlushMode.MANUAL);

    try {
        Customer c = session.find(Customer.class, 42L);
        c.rename("New Name");

        session.flush();
        tx.commit();
    } catch (RuntimeException ex) {
        tx.rollback();
        throw ex;
    }
}
```

In many ordinary write use cases, the simpler option is to **keep `AUTO`** and let Hibernate flush per unit of work, instead of using `MANUAL` and having to remember to call flush everywhere.

## 23. Practice C: JPQL and native SQL

Suppose there is a pending update for `Customer`, and the service executes:

```java
Object count = entityManager.createNativeQuery(
    "select count(*) from customer"
).getSingleResult();
```

Next, another module runs similar SQL through Hibernate `Session`:

```java
Session session = entityManager.unwrap(Session.class);

Object count2 = session.createNativeQuery(
    "select count(*) from customer"
).getSingleResult();
```

**Questions:**

1. Should you assume both APIs always have the exact same auto-flush behavior?
2. For a Hibernate native query, what metadata helps the framework know the query depends on `Customer`?
3. When a business rule requires the result to always reflect synchronized pending changes, what is the least ambiguous approach?

**Answers:**

1. No. Hibernate differentiates native query execution paths depending on JPA `EntityManager` vs. native `Session`, flush mode, and version.
2. Use `addSynchronizedEntityClass(Customer.class)` or appropriate query-space synchronization.
3. Call `flush()` explicitly before the query within the appropriate transaction, if needed and the cost is acceptable.

## 24. Practice D: flushing early to detect errors, without committing

Suppose the customer name cannot be null according to the schema:

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL
);
```

Within a transaction:

```java
Customer c = entityManager.find(Customer.class, 42L);
c.rename(null);
entityManager.flush();
```

**Questions:**

1. Can the error occur at `flush()`, or only at commit?
2. If flush throws an exception, can you change the flush mode, fix the field, and continue using the same persistence context normally?
3. If flush succeeds but the transaction later rolls back, is the data saved permanently?

**Answers:**

1. Standard `NOT NULL` constraints can be checked as soon as the SQL `UPDATE` is flushed; some deferred constraints may fail later.
2. You should not. Roll back, release the failed `Session`/`EntityManager` per lifecycle rules, and start a new unit of work if needed.
3. No. Rollback discards changes from the uncommitted transaction.

## 25. Guidelines for choosing a mode in real applications

| Context | Suitable mode or approach | Reason |
|---|---|---|
| Standard JPA/Hibernate CRUD | `AUTO` | Balances synchronization and automatic overhead |
| Query must reflect related pending changes | `AUTO` or explicit `flush()` | Ensures clear semantics |
| Many unrelated queries interleaved with changes, committing at the end | Consider `COMMIT` after verifying semantics | Can reduce unnecessary flushes |
| Very large write batches flushed in chunks | `MANUAL` with controlled `flush/clear` can be used | Controls synchronization timing and bounds context size |
| Spring-managed read-only flow | `@Transactional(readOnly = true)` and suitable projections | Let the framework manage it; do not assume mode internals |
| Native query depending on pending state | Query-space synchronization or `flush()` | Avoids differences between JPA and Session |
| Wanting to flush before every query even if unrelated | Consider `ALWAYS` only with special justification | Increases overhead; rarely an optimal default |
| Query only needs old data, independent of pending state | Can keep `AUTO`; optimize when proven necessary | Hibernate can skip unrelated flushes |
| Flush/constraint error occurred | Roll back and start a new unit of work | Do not use flush mode to hide errors |

These are design guidelines, not a rigid "formula". The right choice ultimately depends on transaction isolation, the data being updated, query types, and the behavior of your Hibernate version.

## 26. Key takeaways

1. **Dirty checking detects changes; flush synchronizes changes; commit confirms the transaction.** The three are related but not equivalent.
2. **Jakarta Persistence defines `FlushModeType.AUTO` and `FlushModeType.COMMIT`.** Hibernate extends this with `FlushMode.ALWAYS` and `FlushMode.MANUAL`.
3. **`AUTO` is a reliable default for most CRUD work.** For HQL/JPQL, Hibernate typically flushes when query spaces intersect with pending changes.
4. **`COMMIT` does not guarantee queries see unflushed state.** The JPA specification leaves that effect undefined.
5. **`ALWAYS` increases the chance of flushing before unrelated queries**, at the trade-off of higher resource cost.
6. **`MANUAL` requires deliberate `flush()` calls.** Do not treat `commit()` as an automatic-flush substitute when using this mode.
7. **Flush mode does not prevent all early SQL.** Generated identifiers, bulk statements, and direct JDBC can have their own execution behavior.
8. **Native queries require attention to the API in use.** `EntityManager` and Hibernate `Session` can have different auto-flush policies; synchronize query spaces or flush explicitly when needed.
9. **Query-level flush mode only controls that specific query**; it does not replace transaction policies or write permissions.
10. **After a serious flush error, roll back and discard the broken unit of work.** Do not use `MANUAL` to mask exceptions.
11. **`flush/clear` in batching must happen in the right order**, within bounded transactions and careful control of data still needing persistence.
12. **Choose a mode based on correctness first, performance second.** Observe SQL, transactions, and flush counts in a realistic environment.

In Hibernate, flush mode is a tool for deciding **when persistence-context-managed state needs to be synchronized with the database**, not a switch for "whether data gets saved." Understanding the boundaries between JPA and Hibernate APIs, between pending state and query results, and between flush and commit will help you write predictable transactions, avoid lost updates or inconsistent reads, and flush only when there is a real reason to do so.
