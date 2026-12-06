# Logged SQL Differs from When a Transaction Completes

When working with JPA/Hibernate, developers often enable SQL logging to see which statements the application sends to the database:

```text
Hibernate:
    insert into purchase_orders
        (customer_id, status, total, id)
    values
        (?, ?, ?, ?)
```

This log line **does not prove the order was committed successfully**. It is only a signal from the Hibernate/JDBC layer that an SQL statement is being prepared, bound, or queued for execution. The transaction can still continue running, encounter a constraint violation, roll back due to an exception, or fail during the commit step itself.

The same applies to UPDATE/DELETE statements:

```text
Hibernate:
    update purchase_orders
    set status=?, version=?
    where id=? and version=?
```

If the transaction subsequently rolls back, the change does not exist in the committed database state even though the SQL appeared in the log.

**Core message:** You must separate **SQL logging**, **Persistence Context synchronization (`flush`)**, **JDBC execution**, **transaction completion (`commit`/`rollback`)**, and **another transaction's visibility of the data**. These are distinct milestones belonging to different layers of the system.

This lesson establishes how to observe each milestone, explains Hibernate SQL logging and parameter binding, the impact of ID generators and flush modes, JDBC batching, transaction management in Spring/JPA, exceptions at flush or commit, transaction isolation, event callbacks, transactional outbox, and how to test so you never mistake a logged SQL line for a genuinely durable change.

---

## 1. Five Different Questions About the Same Write Operation

Suppose the application runs:

```java
em.persist(order);
```

Five distinct questions can be asked:

1. **Did the application call `persist()`?** Yes — the entity enters the lifecycle managed by the Persistence Context.
2. **Has Hibernate generated or logged an INSERT statement yet?** Possibly not, because the INSERT may be deferred until flush.
3. **Has JDBC sent the INSERT to the database?** It may occur at flush or earlier depending on the ID generator; the SQL logger alone does not prove it.
4. **Has the database executed the INSERT inside the transaction?** Possibly yes, yet the transaction can still roll back.
5. **Has the database committed successfully so another transaction sees the row according to its isolation policy?** This can only be confirmed via transaction outcome and proper verification; it cannot be inferred from an SQL line.

High-level diagram:

```text
Application calls persist() / mutates entity
            |
            v
Persistence Context holds state
            |
            v
Hibernate decides to flush
            |
            v
Hibernate generates / logs SQL
            |
            v
JDBC prepare + bind + execute/batch
            |
            v
Database processes SQL in transaction
            |
            v
COMMIT or ROLLBACK
            |
            v
Committed state / visibility from other transactions
```

**Every arrow is a boundary that must be distinguished during diagnostics.** In some cases, Hibernate must INSERT early to obtain a generated identifier; in others, native/bulk SQL follows a different path from entity dirty checking. This diagram is a mental model, not a guarantee of ordering for every operation.

## 2. Key Terminology Table

| Term | Meaning | What it does NOT mean |
| --- | --- | --- |
| `persist()` | Transitions a new entity to managed and schedules appropriate write work | INSERT has committed |
| Dirty checking | Hibernate detects changes on managed entities | SQL UPDATE runs immediately on setter call |
| Flush | Synchronizes pending changes to DB via SQL inside the transaction | Commit |
| SQL logging | Records SQL/parameters/JDBC activity at a specific layer | JDBC and DB have committed |
| JDBC execution | Driver executes SQL/batch on a connection | Transaction completed successfully |
| Transaction commit | Asks DB to confirm the transaction's changes | External systems are all updated |
| Transaction rollback | Discards uncommitted changes in the transaction | Clears logs/counters/messages outside the DB |
| Visibility | Which data version a transaction reads per isolation/cache | All connections see the same state immediately |
| `@PostPersist` | JPA callback after the appropriate persist/insert phase | After-commit callback |
| After-commit callback | Logic invoked after the framework confirms commit succeeded | Durable event delivery across process crashes |

Remember especially:

> **An `INSERT` line in the logs is not proof that the database committed the row.**

## 3. Example Entity: PurchaseOrder

Assume a PostgreSQL schema:

```sql
CREATE SEQUENCE purchase_order_seq
    START WITH 1 INCREMENT BY 50;

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    total NUMERIC(18, 2) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);
```

Entity:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "purchaseOrderSeq"
    )
    @SequenceGenerator(
        name = "purchaseOrderSeq",
        sequenceName = "purchase_order_seq",
        allocationSize = 50
    )
    private Long id;

    @Column(name = "customer_id", nullable = false)
    private Long customerId;

    @Column(nullable = false, length = 20)
    private String status;

    @Column(nullable = false, precision = 18, scale = 2)
    private BigDecimal total;

    @Version
    private long version;

    protected PurchaseOrder() {}

    public PurchaseOrder(Long customerId, BigDecimal total) {
        this.customerId = customerId;
        this.total = total;
        this.status = "DRAFT";
    }

    public Long getId() { return id; }
    public String getStatus() { return status; }

    public void markPaid() {
        if (!"DRAFT".equals(status)) {
            throw new IllegalStateException("Not in DRAFT status");
        }
        status = "PAID";
    }
}
```

`purchase_order_seq` has an increment compatible with `allocationSize=50` per the Hibernate sequence optimizer/configuration in this example. A real application requires migrations, connection/transaction configuration, and tests against the target DBMS/dialect.

## 4. Enabling SQL Logging in Spring Boot

To view SQL generated by Hibernate:

```properties
logging.level.org.hibernate.SQL=DEBUG
```

To view JDBC bind parameter values in Hibernate 6/7:

```properties
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

To observe result extraction (enable only during diagnostics):

```properties
logging.level.org.hibernate.orm.jdbc.extract=TRACE
```

To view JDBC batching details in Hibernate versions supporting this category:

```properties
logging.level.org.hibernate.orm.jdbc.batch=TRACE
```

And you can enable formatting:

```properties
spring.jpa.properties.hibernate.format_sql=true
```

Or use:

```properties
spring.jpa.show-sql=true
```

however, `show-sql` typically prints SQL directly to console, unlike configuring logging categories in SLF4J/Logback/Log4j. When using a logging framework, `org.hibernate.SQL=DEBUG` and the required categories are usually sufficient; enabling both can produce duplicate logs.

### 4.1. Do Not Enable `TRACE` Bind Parameters Indiscriminately in Production

Bind logs can contain:
- Emails, phone numbers, and identifying data.
- Access tokens, session identifiers.
- Financial details.
- JSON payloads or document contents.
- Other sensitive data values.

Enable tracing only with time bounds, narrow scope, access control, and redaction policies. **Do not treat SQL logs as a secure audit log.**

### 4.2. Pay Attention to Category Names by Hibernate Version

Hibernate 5 is commonly illustrated with logger `org.hibernate.type.descriptor.sql.BasicBinder`. Hibernate 6/7 uses modern categories like `org.hibernate.orm.jdbc.bind`.

Verify the running version; if you enable the legacy category and see no bind logs, do not conclude Hibernate is not binding parameters.

## 5. What Does an SQL Log Line Prove?

Consider:

```text
2026-11-15 09:30:00.101 DEBUG org.hibernate.SQL -
    insert into purchase_orders (customer_id, status, total, version, id)
    values (?, ?, ?, ?, ?)
```

This signal indicates Hibernate reached a code point **generating/logging SQL**. It does NOT confirm:

- That the SQL executed successfully.
- That an `affected row count` was verified.
- That the entire JDBC batch was sent.
- That the transaction committed.
- That a replica replayed the change.
- That downstream caches were invalidated.
- That an event message was published.
- That another user sees the row.

Depending on Hibernate's implementation, logging occurs before or during JDBC statement preparation. If the driver throws an error on execution or the DB rejects a constraint, the SQL line may still have appeared.

### 5.1. SQL Text Usually Contains Only Placeholders

```sql
INSERT INTO purchase_orders (customer_id, total) VALUES (?, ?)
```

The `?` markers are JDBC bind placeholders. Use the bind logger to see corresponding values rather than manually interpolating SQL strings from logs and assuming that is what the DB received in all cases.

Databases may use prepared statement/server-side protocols that differ from the representation shown in Hibernate logs.

## 6. `persist()` May Not Emit INSERT Yet

JPA `RESOURCE_LOCAL` example:

```java
EntityTransaction tx = em.getTransaction();
tx.begin();

PurchaseOrder order =
    new PurchaseOrder(42L, new BigDecimal("250.00"));

em.persist(order);

System.out.println("Persist returned");

tx.commit();
```

With `SEQUENCE`, Hibernate may fetch the ID first, keep the entity in the Persistence Context, and defer the INSERT until flush before commit.

A possible log order is:

```text
Hibernate SQL: select nextval('purchase_order_seq')
Application: Persist returned
Hibernate SQL: insert into purchase_orders ...
Transaction: commit
```

`select nextval` is only a PostgreSQL example, not the SQL every dialect uses; with sequence pooling, not even every `persist()` emits `nextval`.

If you see `Persist returned` **before** the INSERT, that is valid behavior. Hibernate does not need to execute the INSERT immediately when `persist()` returns.

### 6.1. `persist()` Can Still Emit SQL Early

Never infer the reverse—that "every persist only writes to RAM." Some ID generators, flush modes, queries, or cascades can require SQL earlier.

Observe SQL/transactions according to the **actual ID strategy and execution path**.

## 7. `IDENTITY` May INSERT Immediately to Obtain the ID

Example:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

With identity-based generated keys, Hibernate typically must execute the INSERT to retrieve the database-generated identifier, so the SQL INSERT may appear right inside the `persist()` call or at an early point appropriate to the provider/configuration.

```text
BEGIN
  persist(entity)
    -> INSERT to obtain generated ID
  business logic continues
  ...
ROLLBACK
```

Even when the INSERT has executed and the ID has been generated, **a rollback still discards the row**. On many DBMSs, consumed sequence/identity values are not rolled back; an ID gap does not mean the entity was committed.

### 7.1. An Assigned ID Does Not Prove Commit

```java
em.persist(order);
Long id = order.getId();
```

`id != null` only states that an identifier was allocated/assigned per generator semantics. It does not prove the transaction will commit successfully or that the row survives a rollback.

## 8. Dirty Checking: Calling a Setter Does Not Mean Immediate UPDATE

Example:

```java
tx.begin();

PurchaseOrder order =
    em.find(PurchaseOrder.class, 100L);

order.markPaid();

System.out.println("Status changed in memory");

tx.commit();
```

Hibernate tracks managed entities and emits UPDATE when it decides to flush, not necessarily at `order.markPaid()`.

You might observe:

```text
SELECT ... FROM purchase_orders WHERE id=?
Application: Status changed in memory
UPDATE purchase_orders SET status=?, version=? WHERE id=? AND version=?
JDBC commit
```

If an entity is not genuinely dirty, Hibernate may emit no UPDATE even if code invokes a setter with the same value.

### 8.1. `@Version` and Error Timing

With optimistic locking, Hibernate may emit:

```sql
UPDATE purchase_orders
SET status=?, version=?
WHERE id=? AND version=?;
```

If the affected count is not as expected because another transaction modified the row, the optimistic locking error may only surface at flush/`executeBatch`. The SQL log may still appear before the exception.

## 9. `flush()` Is Synchronization, Not Commit

Example:

```java
tx.begin();

em.persist(order);
em.flush();

System.out.println("Flush completed");

tx.rollback();
```

When `flush()` succeeds, Hibernate has attempted to execute the SQL needed to synchronize pending work to the database **within the current transaction**.

That means:
- The DB may have processed INSERT/UPDATE/DELETE statements.
- Non-deferred constraints may have been checked.
- Hibernate may have updated internal snapshots/action queues.
- The transaction **remains open** and can still roll back.
- There is no guarantee another transaction sees the data.

**A successful flush is helpful for catching many write errors early, but it is not proof of a durable commit.**

### 9.1. Do Not Call `clear()` Before Flush

```java
em.persist(order);
em.clear();
em.flush();
```

can cause pending changes to be dropped when entities become detached. In batch imports, the standard order when freeing the Persistence Context is:

```java
em.flush();
em.clear();
```

And afterward the transaction still needs to commit if the DB is to retain the changes.

### 9.2. Multiple Flushes Are Still One Transaction

```text
BEGIN
  persist 100
  FLUSH
  clear
  persist 100
  FLUSH
  clear
  persist 50
  FLUSH
COMMIT
```

Three flushes do not create three commits. If the transaction ultimately rolls back, the SQL executed across all flushes is not committed either.

## 10. Hibernate Flush Modes and When SQL Is Logged

JPA provides:

```java
em.setFlushMode(FlushModeType.AUTO);
em.setFlushMode(FlushModeType.COMMIT);
```

Hibernate adds flush modes such as `ALWAYS`, `AUTO`, `COMMIT`, and `MANUAL` depending on API/version.

| Flush mode | Typical behavior | Observational consequence |
| --- | --- | --- |
| `AUTO` | Flushes before commit, and before queries when needed to preserve relevant semantics | SQL may appear mid-service method |
| `COMMIT` | Attempts to defer flush until commit, subject to exceptions/provider details | SQL logged later; JPQL query visibility has caveats |
| `ALWAYS` (Hibernate) | Flushes before every applicable query and commit | More SQL/flushes may be observed |
| `MANUAL` (Hibernate) | Application is responsible for calling flush | No DML may appear at commit if flush is omitted |

**Do not set `MANUAL` just to reduce logs or optimize performance.** You may fail to synchronize pending state as intended if an explicit flush is missed. With JPA `FlushModeType.COMMIT`, query visibility rules carry provider/spec-dependent caveats.

### 10.1. Mode Affects When SQL Appears, Not Commit Semantics

Whether Hibernate sends the INSERT on auto-flush, manual flush, or pre-commit flush, the database only recognizes the transaction as completed when commit succeeds.

## 11. Auto-Flush Before JPQL/HQL Queries

Consider:

```java
em.persist(order);

long count = em.createQuery("""
    select count(o)
    from PurchaseOrder o
    """, Long.class).getSingleResult();
```

In `AUTO` mode, if Hibernate determines the query overlaps with pending changes, it can flush the INSERT **before the SELECT** so the query sees consistent data.

A sequence:

```text
persist()
  |
  v
JPQL SELECT COUNT on PurchaseOrder
  |
  v
AUTO FLUSH
  |
  +-- Hibernate SQL: INSERT purchase_orders
  |
  +-- Hibernate SQL: SELECT COUNT
```

At this point you might wonder "why do I see an INSERT before commit?" — because the query triggered a flush, **not because the transaction ended**.

### 11.1. Not Every Query Auto-Flushes the Same Way

A query against a table unrelated to pending changes may not need to flush. Native SQL via JPA `EntityManager` and Hibernate-native `Session` have rules depending on synchronization/query spaces and bootstrap settings.

Do not generalize from a single example that every query flushes or never flushes. The Hibernate User Guide documents the relevant `AUTO` flush cases.

## 12. Native Queries and Synchronized Query Spaces

A native SQL query can influence how Hibernate decides to flush.

Hibernate-specific API:

```java
import org.hibernate.Session;
import org.hibernate.query.NativeQuery;

Session session = em.unwrap(Session.class);

NativeQuery<?> query = session.createNativeQuery("""
    select count(*)
    from purchase_orders
    """);

query.addSynchronizedEntityClass(PurchaseOrder.class);

Object result = query.getSingleResult();
```

Declaring synchronized entity/query spaces informs Hibernate which tables/entity spaces relate to the query, guiding flush timing and certain cache synchronization decisions depending on version.

But do not confuse things:
- `addSynchronizedEntityClass()` does not commit the transaction.
- A native SELECT does not prove pending changes committed.
- A JDBC query outside Hibernate does not automatically trigger a Hibernate Persistence Context flush.

## 13. `save()` and `saveAndFlush()` in Spring Data JPA

A Spring Data JPA repository call:

```java
repository.save(order);
```

is not a promise that "it was immediately INSERTed and committed." Depending on new/detached entity state, the implementation may call `EntityManager.persist()` or `merge()`, and the transaction boundary is managed by the service/repository.

```java
repository.saveAndFlush(order);
```

requests a flush after saving per the repository contract, but **does not itself guarantee an outer transaction has committed**.

Example:

```java
@Transactional
public void createThenFail(PurchaseOrder order) {
    repository.saveAndFlush(order);
    throw new IllegalStateException("Fail after flush");
}
```

If the exception causes Spring to roll back the transaction, the database does not retain the flushed row, even though the Hibernate SQL logger printed the INSERT.

### 13.1. Whether an Outer Transaction Exists Makes the Difference

If a repository method is called **without an enclosing service transaction**, the repository may open and commit its own transaction per Spring Data JPA's `@Transactional` configuration. If an active transaction exists with `REQUIRED` propagation, it typically participates in that transaction.

Do not infer transaction boundaries from the method name `save` or SQL log line count; examine **the call stack, proxies, and transaction manager**.

## 14. Timeline of a Spring `@Transactional` Service

Example:

```java
@Service
public class OrderService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public Long createOrder() {
        PurchaseOrder order = new PurchaseOrder(
            42L, new BigDecimal("250.00")
        );

        em.persist(order);

        System.out.println("Inside method, ID=" + order.getId());

        return order.getId();
    }
}
```

Controller calls:

```java
Long id = orderService.createOrder();

System.out.println("Service proxy returned, ID=" + id);
```

With Spring proxy-based declarative transactions:

```text
Controller
    |
    v
Spring transaction proxy
    |
    +-- BEGIN transaction
    |
    +-- invoke OrderService.createOrder()
    |       |
    |       +-- em.persist()
    |       +-- log "Inside method"
    |       +-- return result to proxy
    |
    +-- beforeCommit / flush if needed
    +-- JDBC transaction commit
    +-- afterCommit / afterCompletion callbacks
    |
    v
Return result to Controller
    |
    +-- log "Service proxy returned"
```

This is the common model when the method is **invoked through the Spring transactional proxy** with a synchronous transaction manager. Internal/self-invocation bypassing the proxy can prevent the annotation from starting a new transaction as expected.

### 14.1. Method Body Ending Differs from Caller Receiving Return

Inside the service method, you might print `"returning"` before commit. However, the caller typically receives the result only after the transactional interceptor completes commit successfully.

If commit fails, the caller can receive an exception **even though the method body returned an ID to the proxy**. Therefore, do not treat a log at the end of a service method as proof the transaction committed.

### 14.2. Commit Sometimes Triggers Hibernate SQL Emission

If not flushed earlier, the transaction manager/JPA provider typically auto-flushes pending changes during commit per flush mode. Hence, you may see SQL **after the last log inside the service method but before the first log in the caller**.

## 15. `RESOURCE_LOCAL` JPA and Spring/JTA Manage Transactions Differently

Resource-local JPA:

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();
    em.persist(order);
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

Here, the code manually calls begin/commit/rollback.

In Spring:

```java
@Transactional
public void createOrder() {
    em.persist(order);
}
```

the transaction manager controls the boundary; you do not normally call `em.getTransaction().begin()` manually inside the same Spring-managed JPA transaction.

In JTA/XA transactions, commit can involve a transaction coordinator and multiple resources; a direct JDBC `Connection.commit()` call is no longer the full story. Use instrumentation from the corresponding transaction manager.

### 15.1. Do Not Infer COMMIT from Session Closure

Closing an `EntityManager`/`Session` does not mean changes were committed. If the transaction did not commit, rollback/cleanup behavior depends on transaction/connection management. Always design the transaction lifecycle explicitly.

## 16. Executed SQL Can Still Roll Back

Transaction T1:

```sql
BEGIN;

INSERT INTO purchase_orders
    (id, customer_id, status, total, version)
VALUES
    (101, 42, 'DRAFT', 100.00, 0);

ROLLBACK;
```

The INSERT executed on the database; the SQL may have been recorded in the database statement log or Hibernate log.

However:

```sql
SELECT *
FROM purchase_orders
WHERE id = 101;
```

in a new transaction will normally find no row.

This is not a Hibernate bug—it is **transaction atomicity**.

### 16.1. An SQL Log Line Signals an Attempt, Not the Final Outcome

A diagnostic system should distinguish:

```text
sql.attempted
sql.executed
tx.committed
tx.rolled_back
business_operation.completed
```

Do not build an `orders_created_total` metric simply by counting `org.hibernate.SQL` lines containing `INSERT`, because retries and rollbacks will skew the metric.

## 17. `flush()` Succeeds, Yet `commit()` Can Still Fail

Many errors are detected at flush:

- NOT NULL violations.
- UNIQUE violations (if constraints are checked immediately).
- FK violations.
- Optimistic locking conflicts.
- JDBC connection issues.
- Deadlocks/lock timeouts.

Yet other errors are detected later, **at commit**:

- Deferred constraints.
- Serialization failures under certain isolation/DBMS conditions.
- Late-detected deadlocks or transaction aborts.
- Transaction manager/resource failures.
- Network connection failures while confirming commit.

### 17.1. PostgreSQL Deferred Constraint Example

PostgreSQL supports deferrable foreign keys:

```sql
CREATE TABLE parents (
    id BIGINT PRIMARY KEY
);

CREATE TABLE children (
    id BIGINT PRIMARY KEY,
    parent_id BIGINT NOT NULL,
    CONSTRAINT fk_children_parent
        FOREIGN KEY (parent_id)
        REFERENCES parents(id)
        DEFERRABLE INITIALLY DEFERRED
);
```

A transaction:

```sql
BEGIN;

INSERT INTO children (id, parent_id)
VALUES (1, 999);

-- The statement may succeed here,
-- because FK checking is deferred until COMMIT.

COMMIT; -- Can fail because parent#999 does not exist.
```

This example applies to PostgreSQL, not to every DBMS/constraint. `em.flush()` can succeed because the SQL ran, while commit fails when the deferred constraint is validated.

### 17.2. Conclusion

**You cannot substitute a `flush()` for `commit()` and claim the transaction succeeded.**

## 18. SQL Logging and JDBC Batching

Hibernate configuration:

```properties
spring.jpa.properties.hibernate.jdbc.batch_size=25
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.order_updates=true
```

An application loop:

```java
for (PurchaseOrder order : orders) {
    em.persist(order);
}

em.flush();
```

The SQL logger may record multiple commands with the same SQL shape:

```text
insert into purchase_orders (...) values (...)
insert into purchase_orders (...) values (...)
insert into purchase_orders (...) values (...)
...
```

Yet the driver/Hibernate may group them into JDBC batches to reduce round-trips.

### 18.1. SQL Log Lines Are Not Equivalent to Network Round-Trips

Counting 100 INSERT lines **does not prove**:
- That the driver called `executeUpdate()` 100 times.
- That the driver sent exactly 100 round-trips.
- That the database committed 100 rows.
- That an entire JDBC batch succeeded.

Conversely, if SQL logging is emitted from a single prepared statement shape and the driver executes multiple parameter sets, the logged line count may not directly reflect the row count.

To measure batching, you need:
- Relevant Hibernate JDBC batch logger/metrics.
- Datasource proxy/JDBC instrumentation supporting batch operations.
- Driver/database statement and round-trip metrics.
- Transaction commit/rollback outcome.

### 18.2. `IDENTITY` Affects Batching

For Hibernate entity INSERTs using `IDENTITY`, the ORM usually needs to INSERT early to obtain the ID and may not use JDBC insert batching as it does with pooled `SEQUENCE`. Do not just set `hibernate.jdbc.batch_size` and assume every INSERT is batched.

### 18.3. Errors in a Batch Can Surface Late

Hibernate may have already logged many INSERTs, and only on `executeBatch()` does the driver throw `BatchUpdateException`. Earlier statements may have been processed **inside the transaction**, yet the transaction must be rolled back/evaluated per error state rather than proceeding as if partially committed safely.

## 19. Prepared Statements and Bind Logging

Simplified JDBC lifecycle:

```text
SQL generated
   |
   v
prepareStatement(sql)
   |
   v
setLong / setString / setBigDecimal parameters
   |
   v
executeUpdate / addBatch + executeBatch
   |
   v
DB response / JDBC result
```

SQL logging at a point in this process can happen **before** the DB returns a response.

`org.hibernate.orm.jdbc.bind=TRACE` indicates value binding at the JDBC layer, still not a commit marker.

### 19.1. `StatementInspector` Only Sees the SQL String

Hibernate provides:

```java
import org.hibernate.resource.jdbc.spi.StatementInspector;

public final class SqlTraceInspector
        implements StatementInspector {

    @Override
    public String inspect(String sql) {
        // Attach correlation metadata or record SQL text
        // in a controlled diagnostic environment.
        return sql;
    }
}
```

`inspect(sql)` is invoked when Hibernate prepares the SQL statement for JDBC. It is **not a post-SQL-execution callback** and not an after-commit callback.

If you need to know how long `execute` actually took, whether an exception occurred, and the transaction outcome, use separate JDBC/datasource/transaction instrumentation.

## 20. L1 Cache: `find()` May Emit No SQL

```java
PurchaseOrder first = em.find(PurchaseOrder.class, 101L);
PurchaseOrder second = em.find(PurchaseOrder.class, 101L);
```

Within the same Persistence Context:

```java
first == second // usually true
```

The second call may emit no SELECT because the entity is already managed in the first-level cache.

This means:
- **Seeing no SQL** does not prove an operation was not handled.
- **Seeing an SQL SELECT** does not prove a write transaction committed.
- Loading an entity from L2 cache may also need no SQL SELECT.
- An SQL logger alone cannot reconstruct all application-level reads.

### 20.1. Lazy Loading Also Makes SQL Appear Late

An association:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
```

may not load `Customer` when querying `Order`, issuing SELECT only when the application accesses the proxy/association.

If a SELECT appears **after a business log**, it does not necessarily mean the earlier query committed late; it may simply be lazy initialization.

## 21. Bulk HQL/JPQL and Native SQL Have Different Timing from Entity Dirty Checking

A bulk HQL mutation:

```java
int affected = em.createQuery("""
    update PurchaseOrder o
    set o.status = :next
    where o.status = :current
    """)
    .setParameter("next", "PAID")
    .setParameter("current", "DRAFT")
    .executeUpdate();
```

goes through query execution without necessarily loading each managed `PurchaseOrder` and dirty-checking like a setter loop.

**`affected` is the row count reported per bulk operation semantics, not the number of committed rows.** If the transaction rolls back, the update is not durable.

A native SQL statement:

```java
em.createNativeQuery("""
    update purchase_orders
    set status = :status
    where id = :id
    """)
    .setParameter("status", "PAID")
    .setParameter("id", 101L)
    .executeUpdate();
```

also executes directly via query execution. A Persistence Context that loaded the order earlier may still hold stale state; ORM callbacks/Envers do not automatically apply per row as with managed updates.

### 21.1. Native DML Has No "Implicit Commit" While a Transaction Is Open

`executeUpdate()` completing does not automatically trigger `COMMIT` just because the SQL UPDATE ran. It still resides within the transaction managed by JPA/Spring/JTA.

## 22. Transaction Isolation: Same SQL, Two Different Read Results

Two connections:

```text
Connection A:
  BEGIN
  INSERT Order#101
  FLUSH

Connection B:
  BEGIN
  SELECT Order#101
     -> usually NOT VISIBLE YET

Connection A:
  COMMIT

Connection B:
  SELECT Order#101
     -> may become visible depending on isolation/snapshot
```

Under `READ COMMITTED` isolation and a fresh SELECT after A commits, B can normally see the row (assuming the same primary DB, with no other filters/caches).

Under `REPEATABLE READ` or snapshot isolation, however, B may continue seeing the pre-A-commit snapshot within the same transaction B.

### 22.1. Flush Does Not Change Isolation Rules

Within transaction A, a JDBC SELECT over **the same transaction/connection** can see A's own uncommitted writes.

A normal transaction B **cannot** see that row simply because Hibernate in A flushed. That is the purpose of transaction isolation.

### 22.2. Caches and Replicas Complicate Verification

If B reads from:
- A managed entity in L1.
- L2 cache.
- Query result cache.
- A read replica with replication lag.

then the result depends on more than primary SQL commit. When investigating visibility, use a fresh context, verify the exact datasource/replica, disable/bypass relevant caches, and note the isolation level.

## 23. JDBC Auto-Commit Can Alter How Logs Are Interpreted

If a JDBC connection has `autoCommit=true`, each SQL statement may commit automatically per JDBC/DB semantics instead of joining a larger explicit application transaction.

In a typical Spring/JPA `@Transactional` method, the transaction manager configures the connection appropriately to manage commit/rollback. Do not assume this is true solely because HikariCP is present; verify the actual datasource and transaction manager.

### 23.1. Distinguishing Raw JDBC That Does Not Join the Transaction

A dangerous example:

```java
@Transactional
public void createOrder() {
    em.persist(order);

    Connection con = anotherDataSource.getConnection();
    // UPDATE ... via another connection with autoCommit=true.
}
```

The two operations may not share the same transaction if the datasource/connection is not coordinated.

Hibernate logs and JDBC logs on the same thread do not prove **the same physical transaction**. With Spring, prefer transaction-aware `JdbcTemplate`/DataSource integration when ORM and JDBC must participate in the same transaction.

## 24. Spring Propagation Creates Multiple Commit Boundaries

An outer service:

```java
@Transactional
public void outer() {
    orderService.saveOrder();
    auditService.saveAuditRequiresNew();
    throw new RuntimeException("Outer fails");
}
```

And an inner service in another bean:

```java
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void saveAuditRequiresNew() {
    auditRepository.save(...);
}
```

If proxy wiring and the transaction manager are configured properly:

```text
Outer transaction T1 BEGIN
  Save Order pending
  Suspend T1
  Inner transaction T2 BEGIN
    INSERT audit
  T2 COMMIT
  Resume T1
  Exception
T1 ROLLBACK
```

Result:
- T2's audit row may have committed.
- T1's order rolled back.
- SQL logs interleave, yet **do not share the same commit**.

This may be reasonable for audit *attempt* logs, but inappropriate if T2's audit row asserts the Order was created successfully.

### 24.1. Self-Invocation Does Not Guarantee `REQUIRES_NEW`

```java
public void outer() {
    this.innerRequiresNew(); // May bypass the Spring proxy.
}
```

In Spring proxy-based mode, calling via `this` does not run transaction advice the way a call from another bean through the proxy does. Do not conclude "there were 2 transactions" solely from seeing two annotations in source code.

### 24.2. `NESTED` and Savepoints Differ from `REQUIRES_NEW`

`NESTED` propagation typically relies on JDBC savepoints when supported by the transaction manager. Rolling back to a savepoint does not mean an independent physical transaction committed.

Reading SQL logs alone makes determining transaction propagation even harder; inspect transaction-manager traces and connection/tx IDs.

## 25. `@Transactional(readOnly = true)` Is Not an SQL COMMIT Indicator

Spring:

```java
@Transactional(readOnly = true)
public PurchaseOrder findOrder(Long id) {
    return em.find(PurchaseOrder.class, id);
}
```

`readOnly=true` is primarily a hint/optimization depending on the transaction manager, provider, and database; it is not an absolute guarantee that writes are impossible in every configuration.

With Hibernate, certain read-only transaction settings can affect flush/dirty checking. Do not place a write method inside a read-only transaction and assume `save()` definitely committed just because SQL logs show an INSERT.

### 25.1. Read-Only Queries Still Have a Transaction Lifecycle

A `SELECT` often executes within a transaction, yet an SQL SELECT appearing says nothing about the successful completion of another write transaction.

## 26. `@PostPersist` and Hibernate `POST_INSERT` Are Not After-Commit

Entity callback:

```java
@PostPersist
public void afterPersist() {
    // Appropriate point in the entity lifecycle.
}
```

Hibernate event listener:

```java
public void onPostInsert(PostInsertEvent event) {
    // Point after SQL INSERT per event semantics.
}
```

Neither callback has a contract stating "the DB transaction has committed successfully."

Timeline:

```text
BEGIN
  Hibernate INSERT
  @PostPersist / POST_INSERT events may run
  Send external message (DANGEROUS)
  Another UPDATE fails
ROLLBACK
```

The externally sent message is not automatically rolled back.

### 26.1. An Envers Revision Is Also Not a Commit Marker Before Transaction Completion

Envers records audited changes within the applicable ORM transaction. Audit SQL may be emitted/logged before commit; if the transaction rolls back, audit rows from that transaction do not exist in committed state.

Do not count audit INSERT logs and conclude a durable revision exists.

## 27. Spring `TransactionSynchronization`: Observing Transaction Completion

Spring provides transaction lifecycle callbacks:

```java
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

@Transactional
public void processOrder() {
    // Mutate managed entities...

    TransactionSynchronizationManager.registerSynchronization(
        new TransactionSynchronization() {

            @Override
            public void afterCommit() {
                // Runs only after Spring confirms commit succeeded.
                // Not an ideal place for critical network calls.
            }

            @Override
            public void afterCompletion(int status) {
                if (status == STATUS_COMMITTED) {
                    // Mark commit observed.
                } else if (status == STATUS_ROLLED_BACK) {
                    // Mark rollback observed.
                } else {
                    // STATUS_UNKNOWN.
                }
            }
        }
    );
}
```

This is an illustrative snippet assuming Spring transaction synchronization is active; if invoked outside an applicable transaction, registration can fail.

### 27.1. After-Commit Does Not Automatically Become Durable Event Delivery

A Java callback can:
- Throw an exception after DB commit.
- Fail to run because the process crashes right after DB commit.
- Hit a network timeout calling a broker.
- Re-execute if application retry logic is non-idempotent.

Therefore, never send critical business messages relying solely on `afterCommit()` and treat it as exactly-once.

### 27.2. `afterCompletion(STATUS_UNKNOWN)` Is Meaningful

Certain failure paths leave the transaction manager unable to confirm the exact outcome to the application. Do not treat every exception at commit as "guaranteed rollback succeeded"; some cases have an unknown outcome requiring reconciliation.

## 28. `@TransactionalEventListener(AFTER_COMMIT)` Also Has Limits

Spring provides:

```java
@Component
public class OrderCreatedListener {

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void onOrderCreated(OrderCreated event) {
        // Runs after commit in this process.
    }
}
```

`OrderCreated` is an application-defined event, not Hibernate's `PostInsertEvent`.

Suitable for:
- Low-risk in-process notifications.
- Cache invalidation with retry/fallback.
- Post-commit metrics.

Insufficient when:
- Broker messages must not be lost.
- Downstream systems must stay consistent even if the JVM crashes.
- A durable queue is needed.
- The system must replay events after an outage.

When guarantees are required, use a **transactional outbox** or CDC with a delivery/idempotency strategy.

## 29. Transactional Outbox: Separating Logged SQL from Published Events

Example within the same transaction:

```java
@Transactional
public Long createOrder(CreateOrderCommand cmd) {
    PurchaseOrder order = new PurchaseOrder(
        cmd.customerId(), cmd.total()
    );

    em.persist(order);

    OutboxEvent event = OutboxEvent.orderCreated(
        UUID.randomUUID(),
        order.getId()
    );

    em.persist(event);

    return order.getId();
}
```

`CreateOrderCommand` and `OutboxEvent` are application-defined types; the example assumes the order ID is assigned by the time the event is created, or the logic obtains the identifier appropriately.

A single transaction:

```text
BEGIN
  INSERT purchase_orders
  INSERT outbox_events
COMMIT
   |
   v
Publisher reads committed outbox
   |
   v
Publish to broker with retry/idempotency
```

Benefits:
- If the transaction rolls back, both the order and the outbox event roll back.
- If the DB commits and the JVM crashes before publishing, the outbox row remains.
- The publisher can retry after restart.
- Consumers use the event ID to deduplicate.

However, an outbox does not itself guarantee exactly-once broker delivery; an event can be published multiple times if the publisher crashes before marking it sent.

### 29.1. Why Do SQL Logs Not Replace an Outbox?

A text line:

```text
Hibernate: insert into outbox_events ...
```

is not a durable queue. If the transaction rolls back, the row does not exist; if logs rotate, the log line can disappear; if logs contain PII, they introduce security risks.

An outbox relies on **committed database state**, not SQL debug messages.

## 30. Commit Errors Can Leave Transaction State "Unknown"

Suppose:
1. The application sends a COMMIT request.
2. The database actually commits.
3. The network drops before the application receives the acknowledgement.
4. The client observes an exception/timeout.

At this moment, the application **cannot infer from the exception alone that the DB rolled back**. Depending on DB/driver/transaction manager, the outcome may be ambiguous.

```text
Application              Database
     |                      |
     |---- COMMIT --------->|
     |                      | Commit succeeds
     |<--- X network ------|
     |
     +-- Exception/timeout, outcome uncertain
```

### 30.1. Retries Must Be Idempotent

If the application automatically retries `createOrder()` without an idempotency key, two orders can be created.

A strategy:
- Each command has a unique `requestId`.
- The database has a UNIQUE constraint on the key.
- On retry, query committed state by `requestId`.
- Distinguish failed/uncommitted/committed/unknown.
- Apply optimistic/concurrency controls per business rules.

**Never treat "SQL INSERT was logged" as proof of either success or failure.** You need authoritative state and idempotent retry design.

## 31. Spring Exception Rules and Rollback-Only

Example:

```java
@Transactional
public void process() {
    repository.saveAndFlush(order);
    throw new RuntimeException("Failed later");
}
```

With Spring declarative transaction defaults, an unchecked exception normally rolls back the transaction.

Checked exceptions, however, have different rollback rules depending on configuration:

```java
@Transactional(rollbackFor = MyCheckedException.class)
public void process() throws MyCheckedException {
    ...
}
```

Do not assume every exception triggers a rollback if the transaction manager or annotation has custom rules.

### 31.1. Catching an Exception Does Not Mean the Transaction Can Commit Safely

Example:

```java
@Transactional
public void process() {
    try {
        repository.saveAndFlush(order);
    } catch (PersistenceException ex) {
        // Log and ignore?
    }
}
```

After an exception from flush/JDBC, the transaction may be marked rollback-only or the Session may no longer be safe to use. Even if the method body continues and returns normally, the transaction manager can throw `UnexpectedRollbackException` or another exception at commit.

The usual handling is to roll back, discard the failed context, and run a fresh transaction when a valid retry policy applies.

## 32. SQL Logs and Database Statement Logs Are Two Observation Systems

Hibernate SQL logs are emitted at the JVM/ORM layer.

Database logs or query monitoring on the DB server can report:
- Which statements the DB received/executed.
- Connection/session ID.
- Duration/lock waits.
- SQLSTATE/errors.
- Transaction IDs/commit markers depending on DBMS/extension/log format.
- Deadlocks and slow queries.

Yet **a database statement log of an INSERT also does not prove COMMIT by itself** if you only inspect the statement line.

To confirm commit:
- Observe the transaction manager outcome.
- Use DB transaction/audit/commit logs with appropriate configuration.
- Or check committed state in another transaction per consistency requirements.

### 32.1. A Connection Pool Creates Many Physical Connections

An application may use HikariCP, with many sessions/transactions borrowing connections in rotation. Two consecutive SQL statements in the same log file do not necessarily belong to the same transaction.

When diagnosing, rely on correlation IDs or connection/transaction context from instrumentation, rather than grouping lines arbitrarily by nearby timestamps.

## 33. Correlation IDs Help Pair Requests and Transactions Accurately

A useful application log should include:

```text
timestamp
traceId / requestId
thread
service / operation
transaction phase
connection or session identifier (if safe)
SQL category
exception / SQLSTATE
```

Illustrative example:

```text
09:00:00.100 trace=abc operation=createOrder tx=begin
09:00:00.105 trace=abc operation=createOrder entity=persist
09:00:00.130 trace=abc category=org.hibernate.SQL INSERT purchase_orders ...
09:00:00.134 trace=abc tx=flush-complete
09:00:00.140 trace=abc tx=commit-start
09:00:00.155 trace=abc tx=commit-complete
09:00:00.158 trace=abc operation=createOrder outcome=SUCCESS
```

If commit fails:

```text
09:00:00.155 trace=abc tx=commit-error SQLSTATE=...
09:00:00.158 trace=abc operation=createOrder outcome=FAILED_OR_UNKNOWN
```

`tx=commit-complete` is a log **explicitly emitted by transaction instrumentation after successful commit**, not a line that Hibernate's SQL logger generates on its own.

### 33.1. Do Not Use Thread ID as a Unique Transaction ID

Thread pools reuse threads; reactive/asynchronous execution switches threads; `REQUIRES_NEW` propagation creates another transaction on the same thread.

Combine trace/request IDs with transaction boundary/connection metadata rather than `%thread` alone.

### 33.2. Security When Using SQL Comments

Hibernate has `hibernate.use_sql_comments` and `StatementInspector` can attach comments to SQL. Do not embed secrets, tokens, PII, or highly sensitive data in comments, as they can enter DB logs and query statistics.

## 34. Hibernate Statistics Help Measure, Not Prove Business Commits

You can enable:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
```

And read:

```java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sessionFactory =
    emf.unwrap(SessionFactory.class);

Statistics stats = sessionFactory.getStatistics();

System.out.println(
    "Entity inserts=" + stats.getEntityInsertCount()
);

System.out.println(
    "Flushes=" + stats.getFlushCount()
);

System.out.println(
    "Prepared statements=" +
        stats.getPrepareStatementCount()
);
```

Explanation:
- Entity insert count measures ORM activity per metrics semantics, not committed business rows.
- Flush count does not equal commit count.
- Prepared statement count does not equal JDBC network round-trips.
- SessionFactory statistics are shared/global; parallel tests can cause interference.

A rolled-back transaction can still contribute to several counts because the ORM executed actions prior to rollback. Counter names must be understood per Hibernate version/implementation.

### 34.1. Measure Business Success at the Right Boundary

If you want an `orders_committed_total` metric, update it after **successful transaction completion** or derive it from committed outbox/business state, depending on required reliability.

Do not take `getEntityInsertCount()` and call it "orders created successfully."

## 35. Enabling Transaction Traces in Spring When Needed

In a diagnostic environment:

```properties
logging.level.org.springframework.transaction=TRACE
logging.level.org.springframework.orm.jpa.JpaTransactionManager=DEBUG
logging.level.org.springframework.transaction.interceptor=TRACE
```

Categories and log detail depend on Spring version/transaction manager. Messages may report:
- Creating transaction.
- Joining existing transaction.
- Suspending/resuming transaction.
- Committing.
- Rolling back.
- Marked rollback-only.

If using `DataSourceTransactionManager`, a JTA manager, or a custom transaction manager, inspect the logger of that specific implementation. **Do not infer from a log saying "Initiating transaction commit" that commit succeeded**; observe completion/outcome.

### 35.1. Watch Out for Log Ordering in Async Environments

Log appenders can be asynchronous. Lines appearing at a sink may be delayed or reordered relative to actual event timestamps, especially when multiple threads/nodes ship logs centrally.

Use sufficiently precise timestamps, trace IDs, and log sources for interpretation rather than relying solely on line display order.

## 36. Test 1 — `flush()` Then Rollback: SQL Present, Row Absent

An illustrative resource-local JPA test:

```java
@Test
void flushedInsertIsNotCommittedAfterRollback() {
    Long id;

    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        PurchaseOrder order = new PurchaseOrder(
            42L, new BigDecimal("100.00")
        );

        em.persist(order);
        em.flush();

        id = order.getId();

        assertNotNull(id);

        tx.rollback();
    } finally {
        if (tx.isActive()) {
            tx.rollback();
        }
        em.close();
    }

    EntityManager verify = emf.createEntityManager();

    try {
        assertNull(
            verify.find(PurchaseOrder.class, id)
        );
    } finally {
        verify.close();
    }
}
```

This is an illustrative test body; it requires JUnit imports, an `emf` fixture, migrations, and a seeded schema.

Verification conclusions:
- SQL INSERT may be logged at flush.
- Hibernate already obtained an ID.
- The transaction rolled back.
- A fresh `EntityManager` finds no committed row.

### 36.1. Why Use a Fresh EntityManager?

If you check within the same Persistence Context, the identity map may return a managed/detached object that does not reflect committed DB state. Always use a new context/transaction for verification.

## 37. Test 2 — Only After Successful Commit Does Another Transaction See the Row

Flow:
1. Begin transaction T1.
2. Persist Order#101.
3. Flush inside T1.
4. Use transaction/connection T2 to read Order#101 under READ COMMITTED before T1 commits.
5. Assert the row is not yet visible.
6. Commit T1.
7. Use a new READ COMMITTED transaction to read.
8. Assert the row is now visible.

Diagram:

```text
T1: BEGIN -> persist -> flush -----------------> COMMIT
T2:                     SELECT -> no row
T3:                                              SELECT -> row
```

Execute with **two physical connections** if needed to demonstrate isolation. Do not accidentally reuse the same thread-bound connection for T2 via Spring transaction participation.

### 37.1. Use Appropriate Testcontainers

For PostgreSQL in production, test against a PostgreSQL container:
- DB isolation.
- Deferred FK constraints.
- JDBC batching.
- ID generation.
- Transaction errors.

Do not use an H2 in-memory test to assert PostgreSQL-specific deferred FK/identity/locking behavior.

## 38. Test 3 — SQL Logged, Yet Commit Fails

Using the `children` table with deferred FK from section 17:

```java
EntityTransaction tx = em.getTransaction();
tx.begin();

try {
    em.createNativeQuery("""
        insert into children(id, parent_id)
        values (1, 999)
        """).executeUpdate();

    // With an INITIALLY DEFERRED constraint,
    // the SQL INSERT may succeed here.

    tx.commit(); // May throw an FK exception at commit.
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    // Do not continue using EntityManager as if no error occurred.
    throw ex;
}
```

After the error, open a new connection/transaction to verify the row was not committed per DB outcome. Tests must distinguish "commit deterministically rejected by DB" from "application lost network after commit, outcome uncertain."

### 38.1. Do Not Test Commit by Waiting for a Log Line

Tests should assert database state or transaction outcome. An SQL logger message is a debugging aid, not a business correctness assertion.

## 39. Test 4 — `REQUIRES_NEW` Commits Before Outer Rollback

You can create two Spring beans:

```java
@Service
class AuditWriter {

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void logAttempt(String requestId) {
        auditRepository.save(new AuditAttempt(requestId));
    }
}
```

```java
@Service
class OrderWriter {

    private final AuditWriter auditWriter;

    @Transactional
    public void createAndFail() {
        orderRepository.save(new PurchaseOrder(...));

        auditWriter.logAttempt("req-123");

        throw new IllegalStateException("outer rollback");
    }
}
```

`AuditAttempt`, constructors, and repositories are application fixtures to implement.

When testing:
- Assert the outer order does not exist after rollback.
- Assert the inner audit attempt exists if `REQUIRES_NEW` committed successfully.
- Inspect transaction traces to verify T2 was a separate transaction.
- Do not run assertions inside the same rolled-back test transaction or a stale cache context.

**This result reinforces that "SQL logs within the same request" does not mean the SQL belongs to the same transaction.**

## 40. Test 5 — Spring `@Transactional` Tests Normally Roll Back by Default

With Spring Test:

```java
@SpringBootTest
@Transactional
class OrderServiceTest {
    @Test
    void createOrder() {
        orderService.createOrder();
    }
}
```

A test-managed transaction is normally rolled back after the test per Spring TestContext rules. When the test finishes, logged SQL may still leave no rows in the DB.

If you want to verify an **actual commit**, use:
- An integration test without an outer `@Transactional` test wrapper.
- Or controlled Spring Test `TestTransaction`/`@Commit`/`@Rollback(false)` APIs.
- Or explicit `RESOURCE_LOCAL`/JDBC transaction boundaries in an appropriate test fixture.

Do not apply `@Rollback(false)` indiscriminately across the entire suite, as tests can pollute one another.

## 41. Common Misdiagnoses

| Observation | Wrong conclusion | Accurate interpretation |
| --- | --- | --- |
| `Hibernate: INSERT ...` appears | Row committed | Only SQL logged; need transaction outcome |
| `em.persist()` returns | DB durably has row | ORM managed state; INSERT may be pending |
| `saveAndFlush()` returns | Committed | Flush differs from commit |
| `@PostPersist` executes | Transaction completed | Rollback can still happen after callback |
| `order.getId()` is non-null | Order created successfully | Allocated ID does not mean commit |
| `getEntityInsertCount()` increases | One committed order | ORM counter is not a business commit metric |
| No SQL SELECT appears | Entity was never read | May have been served from L1/L2 |
| SQL INSERT appears before SELECT | Everyone must see the row | Other transactions follow isolation rules |
| `executeUpdate()` returns 10 | 10 rows committed | Affected rows in transaction; rollback still possible |
| 100 SQL lines | 100 JDBC round-trips | Batching/driver behavior differs |
| `commit()` starts | Commit succeeded | Must observe completion/outcome |
| Method body logs "done" | `@Transactional` committed | Proxy still has to commit after method return |
| Inner `@Transactional` method is annotated | Starts its own tx | Self-invocation may bypass proxy |
| `REQUIRES_NEW` SQL shares trace ID | Same outer transaction | Inner physical transaction is separate |
| Query sees row after flush in same tx | Row is globally visible | Own writes visible in-tx ≠ external visibility |
| DB statement log shows INSERT | Cannot roll back | Statement log is not a commit log |
| SQL fails at commit after flush succeeded | Hibernate flush is broken | Deferred constraint/tx outcome can fail late |
| Commit method throws network timeout | Definitely rolled back | Outcome may be unknown; needs reconciliation |
| `TRACE` bind log missing | SQL has no params | Logger category/version mismatch or level/filter |
| SQL is in JVM logs | DB definitely received SQL | Logging may occur before JDBC execute or error |
| App manually logs "Transaction committed" before commit | DB committed | Wrong log placement |
| Outbox INSERT logged | Event ready to publish | Must wait until outbox row commits |
| SQL log lost after restart | DB changes lost | Logging and DB durability are unrelated |

## 42. Diagnostic Workflow: "SQL Is Logged, Yet Data Is Missing"

**Step 1 — Identify transaction boundaries.** Inspect `@Transactional`, JTA/resource-local, propagation, test-managed transactions, and the connection manager.

**Step 2 — Confirm which request emitted the SQL log.** Use trace/request IDs and time windows, not just thread names or SQL text.

**Step 3 — Separate persist/flush/execute.** Is there an explicit flush? `IDENTITY` generation? Query auto-flush?

**Step 4 — Check for exceptions after SQL.** Constraint errors, optimistic locking, JDBC batch errors, deadlocks, or commit errors.

**Step 5 — Check rollback-only.** An inner method may mark the transaction rollback-only while the outer method still returns normally before commit throws an exception.

**Step 6 — Check propagation.** `REQUIRES_NEW`/`NESTED`/suspended transactions can interleave SQL logs.

**Step 7 — Check connection and datasource.** Is the app writing to primary while the verification query reads a replica, staging DB, different schema, or different tenant?

**Step 8 — Check isolation.** Another transaction may hold an older snapshot, or a read replica has not replayed the commit yet.

**Step 9 — Rule out L1/L2/query caches.** Use a fresh `EntityManager`; if needed, query the DB directly with an appropriately authorized connection.

**Step 10 — Reconcile SQL/JDBC metrics.** Compare SQL logs against actual JDBC execution/batching and DB errors.

**Step 11 — Inspect event side effects.** `@PostPersist`, after-commit callbacks, outbox, and broker publishing belong to different milestones.

**Step 12 — Draw safe conclusions.** If commit outcome is uncertain due to a network timeout, do not blindly retry non-idempotent commands.

**Step 13 — Add integration tests.** Test rollback-after-flush, deferred constraints, propagation, and committed visibility on the real DBMS.

## 43. Practice Questions

### Exercise 1 — Calling persist Without INSERT

```java
tx.begin();
em.persist(new PurchaseOrder(...));
System.out.println("after persist");
tx.commit();
```

Log `after persist` appears before INSERT. Is this abnormal?

**Answer:** No. With `SEQUENCE`/flush-on-commit, Hibernate can defer the INSERT until flush at commit.

### Exercise 2 — IDENTITY

With `GenerationType.IDENTITY`, INSERT appears immediately inside `persist`. Is the row definitely committed?

**Answer:** No. An early INSERT to obtain a generated ID still resides inside the transaction and can roll back.

### Exercise 3 — `saveAndFlush`

A `@Transactional` service calls `saveAndFlush` and then throws an unchecked exception. SQL was printed. Does the row remain after the request?

**Answer:** Normally no, provided the transaction rolls back successfully.

### Exercise 4 — `@PostPersist`

`@PostPersist` sends an email, and the transaction subsequently rolls back. Is the email automatically recalled?

**Answer:** No. An email is an external side effect; use an outbox if reliable post-commit notification is required.

### Exercise 5 — Auto-Flush

Why does an SQL INSERT appear before a `SELECT count` even though `flush()` was never called?

**Answer:** Hibernate `AUTO` mode can flush pending changes before a related JPQL/HQL query.

### Exercise 6 — JDBC Batch

There are 250 INSERT log lines with `hibernate.jdbc.batch_size=25`. Can you conclude 250 JDBC round-trips occurred?

**Answer:** No. The driver can group statements into batches; inspect JDBC/driver/DB metrics.

### Exercise 7 — Deferred FK

An INSERT for a child missing its parent logs and flushes without error, yet commit throws an FK violation. Is that contradictory?

**Answer:** No. A foreign key declared deferred may only be validated at commit.

### Exercise 8 — Isolation

T1 flushes Order#101. T2 executing a READ COMMITTED SELECT before T1 commits does not see Order#101. Why?

**Answer:** Under normal isolation, T2 cannot read T1's uncommitted data.

### Exercise 9 — Spring Service

The line `"service returned"` at the end of a `@Transactional` method appears before the COMMIT log. Does that mean the client already received success?

**Answer:** No. The target method returns to the Spring proxy; the proxy still commits before returning to the caller.

### Exercise 10 — `REQUIRES_NEW`

An inner audit transaction commits, and the outer transaction rolls back. Why does the audit row remain in the DB?

**Answer:** The inner method used a separate physical transaction and committed earlier, unaffected by the outer rollback.

### Exercise 11 — Query Not Logging SQL

Two `em.find()` calls for the same ID inside the same Persistence Context produce no SELECT on the second call. Could the entity still be returned?

**Answer:** Yes. The L1 identity map can return the managed entity directly.

### Exercise 12 — Timeout at Commit

The application sends COMMIT, loses connectivity, and throws an exception. Should it immediately recreate the order?

**Answer:** Not without idempotency. The outcome may be uncertain; check committed state by request ID and retry safely.

### Exercise 13 — SQL Log vs Bind Log

The SQL logger shows only `values (?, ?)`. Which category should be enabled in Hibernate 6/7 to inspect bind values?

**Answer:** `org.hibernate.orm.jdbc.bind=TRACE` in a controlled diagnostic environment, because it can expose PII.

### Exercise 14 — Spring Test

A `@Transactional` test finishes and logs INSERT, yet the DB is empty. Why?

**Answer:** Spring test transactions normally roll back automatically after the test.

### Exercise 15 — Envers

Audit INSERT SQL appears, yet the transaction rolls back. Does a durable revision exist?

**Answer:** No, if the audit records shared the rolled-back transaction; SQL logs do not prove the audit committed.

### Exercise 16 — Metric

`getEntityInsertCount()` increases by 5. Can you increment `orders_committed_total` by 5?

**Answer:** No. An ORM counter does not guarantee 5 business orders committed successfully.

### Exercise 17 — Native SQL

`executeUpdate()` returns 1. `tx.rollback()` is called afterward. Is the UPDATE retained?

**Answer:** No, if the transaction rolls back successfully and the SQL executed within that transaction.

### Exercise 18 — After-Commit Callback

`@TransactionalEventListener(AFTER_COMMIT)` runs after DB commit. Does that guarantee the message broker receives the event even if the JVM crashes?

**Answer:** No. You need a durable outbox/CDC with retry/idempotency.

### Exercise 19 — Two Databases

Hibernate SQL logs report an INSERT, but a DBA queries another database. Will it be visible?

**Answer:** No. Verify datasource URL, schema, tenant, primary/replica, and credentials.

### Exercise 20 — Logging Order

Async logs show `"commit complete"` before an older SQL line. Does that prove the SQL ran after commit?

**Answer:** No. Appenders/collectors can reorder or delay messages. Rely on correlation IDs and instrumentation tied to real events.

## 44. Official References

- [Hibernate ORM User Guide — Flushing](https://docs.hibernate.org/orm/7.2/userguide/html_single/#flushing): flush modes, AUTO/COMMIT/MANUAL, entity state synchronization, and query-triggered flush.
- [Hibernate ORM User Guide — Persistence Context](https://docs.hibernate.org/orm/7.2/userguide/html_single/#pc): managed state, dirty checking, first-level cache.
- [Hibernate ORM User Guide — Batch processing](https://docs.hibernate.org/orm/7.2/userguide/html_single/#batch): JDBC batching and batch processing.
- [Hibernate ORM 7.1 — A Short Guide, Logging SQL](https://docs.hibernate.org/orm/7.1/introduction/html_single/#logging-generated-sql): `hibernate.show_sql`, `org.hibernate.SQL`, JDBC bind/extract/batch loggers.
- [Hibernate ORM 7.1 — Logging categories](https://docs.hibernate.org/orm/7.1/logging/logging.html): Hibernate logging categories.
- [Hibernate ORM Javadocs — `Session.flush()`](https://docs.hibernate.org/orm/current/javadocs/org/hibernate/Session.html): state synchronization and transaction flush behavior.
- [Hibernate ORM User Guide — Transactions](https://docs.hibernate.org/orm/7.2/userguide/html_single/#transactions): JDBC/JTA transaction management.
- [Hibernate ORM User Guide — Identifiers](https://docs.hibernate.org/orm/7.2/userguide/html_single/#identifiers): SEQUENCE, IDENTITY, and generated key timing.
- [Hibernate ORM User Guide — Statistics](https://docs.hibernate.org/orm/7.2/userguide/html_single/#statistics): ORM metrics and session statistics.
- [Jakarta Persistence 3.2 Specification](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html): persist, flush, transaction lifecycle, and bulk DML.
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): `@Transactional`, rollback rules, proxy mode, and propagation.
- [Spring Framework — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html): `REQUIRED`, `REQUIRES_NEW`, `NESTED`.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener` and `AFTER_COMMIT`.
- [Spring Framework Javadoc — `TransactionSynchronization`](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/support/TransactionSynchronization.html): `afterCommit`, `afterCompletion`, and outcome statuses.
- [Spring Data JPA — Persisting Entities](https://docs.spring.io/spring-data/jpa/reference/jpa/entity-persistence.html): `save`, `persist`, and `merge`.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): visibility, snapshots, and isolation semantics.
- [PostgreSQL — SET CONSTRAINTS](https://www.postgresql.org/docs/current/sql-set-constraints.html): deferred constraint checks.
- [PostgreSQL — Foreign Keys](https://www.postgresql.org/docs/current/ddl-constraints.html): FK constraints, deferred checks, and referential integrity.
- [Transactional Outbox Pattern](https://microservices.io/patterns/data/transactional-outbox.html): durable messaging after commit via outbox, retry, and idempotency.

**Version limitations:** SQL logger categories, generated ID behavior, query flush rules, JDBC batch implementation, and transaction instrumentation depend on Hibernate/Spring/driver/DBMS versions. Deferred FK, sequence syntax, and isolation examples use PostgreSQL as context. Never infer from an SQL statement in JVM logs that the database executed or committed successfully; verify with outcome instrumentation and integration tests on the exact stack.

## Conclusion

**Logged SQL is an observational signal emitted while Hibernate interacts with JDBC, not a marker of transaction completion.** `persist()` may only register an entity in the Persistence Context; `flush()` synchronizes pending changes to the database; JDBC may execute statements or batches; yet **only a successful commit confirms that changes in the transaction were accepted**, and another transaction's ability to see that data also depends on isolation, caches, and replication.

SQL can appear early because of `IDENTITY` or auto-flush before a query, late during flush-on-commit, or multiple times due to JDBC batching/rollbacks/retries. A logged `INSERT` can still roll back; a successful `flush()` can still hit a deferred constraint error at commit; a commit timeout can sometimes leave an unknown outcome.

When diagnosing, correlate **request/trace IDs, flush events, JDBC execution metrics, transaction-manager commit/rollback outcomes, and database state** instead of merely counting SQL lines. And when publishing business events after data is truly durable, never rely on `@PostPersist` or SQL logs as commit callbacks: prefer transaction-aware completion for non-critical notifications, or a transactional outbox with idempotency for cross-system flows requiring high reliability.
