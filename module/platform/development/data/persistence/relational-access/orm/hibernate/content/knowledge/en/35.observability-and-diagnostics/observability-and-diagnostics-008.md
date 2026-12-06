# Detecting Unexpected Flushes, Queries in Loops, and Lazy Loading

## 1. Why Can a Read-Only Endpoint Execute So Much SQL?

An endpoint returning a list of orders often looks deceptively simple:

~~~java
@Transactional(readOnly = true)
public List<OrderSummary> listOrders() {
    List<PurchaseOrder> orders = entityManager.createQuery(
        "select o from PurchaseOrder o order by o.id",
        PurchaseOrder.class
    ).getResultList();

    return orders.stream()
        .map(o -> new OrderSummary(
            o.getId(),
            o.getCustomer().getName(),
            o.getItems().size()
        ))
        .toList();
}
~~~

A developer might expect `select o from PurchaseOrder` to perform a single read. Yet with lazily loaded associations, Hibernate may execute:

~~~sql
SELECT ... FROM purchase_orders ORDER BY id;

-- When the loop reads o.getCustomer().getName():
SELECT ... FROM customers WHERE id = ?;
SELECT ... FROM customers WHERE id = ?;
...

-- When the loop reads o.getItems().size():
SELECT ... FROM order_items WHERE order_id = ?;
SELECT ... FROM order_items WHERE order_id = ?;
...
~~~

Another endpoint can look even more puzzling: code mutates a managed entity and then runs a query counting orders; Hibernate automatically `flush`es pending changes before that query. An SQL UPDATE appears "in the middle of a read function," rather than at the end of the transaction as expected.

Three distinct symptoms must be separated:

1. **Unexpected flushes:** SQL INSERT/UPDATE/DELETE statements emitted at unexpected points due to dirty checking, auto-flush, explicit flush, or transaction boundaries.
2. **Queries in loops / N+1:** SELECT count scales with the number of iterated entities/rows rather than the number of designed queries.
3. **Lazy loading:** accessing a proxy or collection forces Hibernate to query the DB later, or throws `LazyInitializationException` once the context closes.

All three can co-occur, yet how you measure and fix them **differs**. This lesson belongs to the **Observability and Diagnostics** chapter in the *Data Persistence Relational Access ORM Hibernate* module and focuses on moving systematically from symptom to evidence.

### 1.1. Objectives

After this lesson, you will be able to:

- Distinguish flush from commit, dirty checking, and JDBC batching.
- Separate auto-flush before a query from end-of-transaction flush.
- Observe SQL, bound parameters, flushes, entity loads, collection fetches, query counts, and DB timings at the right scope.
- Locate call sites causing N+1 even when SQL logs do not print Java method names.
- Check whether an association/proxy is initialized without accidentally triggering SQL while debugging or serializing.
- Choose fetch joins, entity graphs, DTO projections, batch fetching, or explicit queries instead of "changing everything to EAGER."
- Handle transaction scope, OSIV, `@Transactional(readOnly = true)`, pagination, and performance.
- Write integration tests enforcing query budgets or checking flushes under controlled conditions.

## 2. Example Model: Orders, Customers, and Order Items

Suppose the database has three tables:

~~~sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    name VARCHAR(160) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(40) NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE TABLE order_items (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT fk_items_order
        FOREIGN KEY (order_id) REFERENCES purchase_orders(id)
);
~~~

### 2.1. Illustrative JPA Entities

~~~java
import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;

    @Column(nullable = false)
    private String name;

    protected Customer() {}
    public Long getId() { return id; }
    public String getName() { return name; }
}

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderItem> items = new ArrayList<>();

    @Column(nullable = false)
    private String status;

    @Version
    private long version;

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public Customer getCustomer() { return customer; }
    public List<OrderItem> getItems() { return items; }
    public String getStatus() { return status; }

    public void markProcessing() {
        status = "PROCESSING";
    }
}

@Entity
@Table(name = "order_items")
public class OrderItem {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    private String sku;
    private int quantity;

    protected OrderItem() {}

    public String getSku() { return sku; }
    public int getQuantity() { return quantity; }
}
~~~

These are abbreviated classes; real projects add constructors, validation, identifier generators, schema migrations, and domain methods. Key points in this example:

- Each `PurchaseOrder` has one `Customer`, explicitly mapped `LAZY`.
- Each `PurchaseOrder` has many `OrderItem`s; collections default to lazy and are also declared explicitly.
- `@Version` enables optimistic locking on entity-level UPDATEs.
- `status` is dirty-checked by Hibernate while the entity remains managed.

### 2.2. Data for Observation

Suppose we have:
- 30 `PurchaseOrder`s.
- 30 distinct `Customer`s (one customer per order).
- 4 `OrderItem`s per order.

If code loads 30 orders and reads both customer and items for each, a pattern lacking a fetch plan can generate:

~~~text
1 SELECT orders
30 SELECT customers
30 SELECT order_items
---------------------
61 SELECT statements
~~~

**61 is only an illustrative model**, not a fixed number Hibernate always emits. Identity maps, second-level cache, batch fetching, shared associations, fetch mappings, and query plans can reduce or alter the SELECT count. Actual observation determines conclusions.

### 2.3. Why Do Datasets Need Distinct Subjects?

If all 30 orders reference **one Customer**, the persistence context loads that Customer once and reuses it for the other 29 orders. Such a test easily misses to-one N+1.

To expose N+1:
- Use enough distinct customer IDs.
- Ensure every order has items that get accessed.
- Specify cold vs warm cache scenarios clearly.
- Separate fixture creation from query-count measurement.

## 3. Foundations: Persistence Context, SQL Timing, and Flush

### 3.1. A Setter Does Not Equal an Immediate UPDATE

~~~java
@Transactional
public void changeStatus(Long id) {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, id);

    order.markProcessing();

    // No repository.update(...) call.
    // Hibernate may wait until flush/commit to send SQL.
}
~~~

`order` is managed. Hibernate tracks snapshots/state and decides at flush whether an UPDATE is needed. Calling a setter does not necessarily generate SQL at the exact moment the setter runs.

### 3.2. Flush Pushes Pending SQL to the Transaction

~~~text
Java managed entity
     |
     | order.markProcessing()
     v
Persistence context (L1)
  - current field values
  - entity snapshots/dirty state
  - pending actions
     |
     | flush
     v
JDBC SQL INSERT / UPDATE / DELETE
     |
     v
Database transaction
     |
     +-- COMMIT: changes confirmed
     |
     +-- ROLLBACK: SQL changes undone
~~~

`flush()` **is not `commit()`**. When `flush` returns, SQL may have executed, yet other transactions still cannot see uncommitted data under normal isolation; a subsequent rollback still discards the changes.

### 3.3. Many Triggers Lead to Flush

| Situation | Can trigger flush? | Key caveat |
|---|---|---|
| `entityManager.flush()` | Yes, explicitly | Flushes **all** pending changes in context |
| `repository.saveAndFlush(entity)` | Yes, per Spring Data contract | Not equivalent to commit |
| Transaction commit | Usually yes when flush mode permits | JPA provider handles pending DML |
| HQL/JPQL SELECT with overlapping pending changes | Potentially, per `AUTO` flush semantics | Query and pending DML touch overlapping query spaces |
| Native SQL via `EntityManager` | Possibly, depending on API/provider version and synchronization | Do not extrapolate from HQL behavior |
| Query unrelated to modified tables | May skip flush under Hibernate `AUTO` | Depends on flush mode/query spaces |
| `entityManager.clear()` | **Does not flush automatically** | Unflushed pending changes may be lost |
| `entityManager.refresh(entity)` | Should not be used as a flush mechanism | Reloads state and may overwrite local changes |
| Calling `toString()` on an entity | Not a default flush trigger | Can trigger **lazy SELECTs** |

### 3.4. Auto-Flush Is Not a Bug

Example:

~~~java
@Transactional
public long countProcessingOrders(Long id) {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, id);

    order.markProcessing();

    Long count = entityManager.createQuery(
        """
        select count(o)
        from PurchaseOrder o
        where o.status = 'PROCESSING'
        """,
        Long.class
    ).getSingleResult();

    return count;
}
~~~

In `FlushModeType.AUTO`, Hibernate/JPA must ensure queries see pending changes per contract and may send UPDATE before executing `SELECT COUNT`.

Logs may show:

~~~text
SELECT ... FROM purchase_orders WHERE id=?
UPDATE purchase_orders SET status=?, version=? WHERE id=? AND version=?
SELECT COUNT(...) FROM purchase_orders WHERE status='PROCESSING'
~~~

A developer might think "the method just queries count and commits," yet the update fires before the count because **auto-flush intentionally keeps the query consistent**.

### 3.5. When Queries Are Unrelated, Hibernate Can Defer Flush

If a managed `PurchaseOrder` is modified and code immediately queries `customers` (which does not depend on `purchase_orders`), a Hibernate Session in `FlushMode.AUTO` may skip flushing before that query.

Exact details still depend on:
- Hibernate vs `EntityManager` query APIs.
- Query spaces and multi-table mappings.
- Transaction/flush mode.
- Native SQL and query synchronization.
- Hibernate version/dialect.

**Never establish an absolute rule that "every SELECT flushes" or "SELECT never flushes."** Observe actual SQL and query boundaries.

## 4. Flush Modes: When Is Auto-Flush Permitted?

### 4.1. JPA `FlushModeType.AUTO` and `COMMIT`

JPA defines:

~~~java
entityManager.setFlushMode(FlushModeType.AUTO);
entityManager.setFlushMode(FlushModeType.COMMIT);
~~~

- `AUTO`: provider must ensure pending entity changes potentially affecting a query are reflected in query results per contract, usually by flushing before the query.
- `COMMIT`: flush is deferred until commit per policy; visibility of pending changes in queries prior to commit is not guaranteed as in `AUTO`.

Never switch to `COMMIT` merely to "hide" auto-flush when queries need to see recent changes.

### 4.2. Hibernate Flush Modes

Hibernate has its own flush modes (exact API names vary by version), commonly:

| Hibernate flush mode | Concept | Warning |
|---|---|---|
| `AUTO` | Flushes when needed, especially before overlapping queries and transaction completion | Common default |
| `COMMIT` | Attempts to defer flush until transaction commit | Queries before commit may miss pending state |
| `ALWAYS` | Flushes before more queries | Easily causes overhead in query loops |
| `MANUAL` | Flushes only when explicitly requested per contract | Easy to lose pending updates if flush is forgotten |
| `PERSISTENCE_CONTEXT` or version-specific modes | Consult Javadoc for your Hibernate version | Do not guess enums across versions |

In Hibernate 6.x, `ALWAYS`, `AUTO`, `COMMIT`, and `MANUAL` are standard; check the Javadoc for your dependency.

Example only when well understood:

~~~java
Session session = entityManager.unwrap(Session.class);
FlushMode previous = session.getHibernateFlushMode();

try {
    session.setHibernateFlushMode(FlushMode.MANUAL);
    // Intentional queries/operations...
    session.flush(); // Only when needed and transaction-safe.
} finally {
    session.setHibernateFlushMode(previous);
}
~~~

**Changing the flush mode on the current Session can affect other code** sharing the persistence context in that transaction. Restoring in `finally` does not substitute for proper transaction design; an exception before flush can still leave pending writes unsent.

### 4.3. `@Transactional(readOnly = true)`

In Spring + Hibernate, `@Transactional(readOnly = true)` marks read use cases and can influence flush mode and read-only optimizations depending on Spring/Hibernate version:

~~~java
@Transactional(readOnly = true)
public List<OrderSummary> listOrders() {
    // Read operations, DTO projections...
}
~~~

Never assume this annotation is a database-level security rule forbidding all DML. It is a read-only transaction hint and integration optimization; DBs and providers behave differently. Conversely, if code mutates entities inside a read-only transaction, do not assume dirty checking/auto-flush will emit UPDATEs.

**Disabling auto-flush to clean up logs does not solve N+1.** N+1 is primarily about association loading frequency; flush is about synchronizing pending writes.

## 5. Detecting Unexpected Flushes: From Logs to Cause

### 5.1. Example Scenario

~~~java
@Transactional
public OrderSummary updateAndRead(Long id) {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, id);

    order.markProcessing();

    Long count = entityManager.createQuery(
        "select count(o) from PurchaseOrder o",
        Long.class
    ).getSingleResult();

    return new OrderSummary(
        order.getId(), order.getCustomer().getName(),
        Math.toIntExact(count)
    );
}
~~~

Three things to watch:

1. `find` may execute SELECT order.
2. Query `count` may trigger **auto-flush** UPDATE because it touches `purchase_orders` while pending changes exist.
3. `order.getCustomer().getName()` may trigger a **lazy SELECT** if Customer is uninitialized.

Seeing UPDATE before COUNT followed by SELECT Customer in logs is no reason to think "Hibernate emits random SQL." Attribute each statement to one of these three mechanisms.

### 5.2. Why Frequent Flushes Hurt

A loop:

~~~java
@Transactional
public void updateMany(List<Long> orderIds) {
    for (Long id : orderIds) {
        PurchaseOrder o = entityManager.find(PurchaseOrder.class, id);
        o.markProcessing();
        entityManager.flush();  // Flushes every iteration.
    }
}
~~~

Across 1,000 orders, this triggers 1,000 flush/dirty-checking cycles and breaks Hibernate's opportunity to batch UPDATEs into JDBC batches.

Compare with:

~~~java
@Transactional
public void updateManyBetter(List<Long> orderIds) {
    int i = 0;

    for (Long id : orderIds) {
        PurchaseOrder o = entityManager.find(PurchaseOrder.class, id);
        o.markProcessing();

        if (++i % 100 == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }

    entityManager.flush();
}
~~~

The second example flushes/clears in chunks to bound the persistence context, yet **does not guarantee optimal performance**: each `find` can still run a SELECT, `clear` detaches all context entities, and the transaction stays open. It merely contrasts flushing per row against intentional periodic flushing.

### 5.3. Auto-Flush Triggered by Queries in Loops

~~~java
@Transactional
public void processBad(List<Long> ids) {
    for (Long id : ids) {
        PurchaseOrder o = entityManager.find(PurchaseOrder.class, id);
        o.markProcessing();

        // Query touching purchase_orders:
        entityManager.createQuery(
            "select count(o) from PurchaseOrder o",
            Long.class
        ).getSingleResult();
    }
}
~~~

Beyond `N` `SELECT COUNT`s, flush can trigger repeatedly before each query. That compounds **two issues**:

- Query-in-loop: N `COUNT` calls.
- Auto-flush: far more pending-change synchronizations than intended.

The fix is not just `setHibernateFlushMode(MANUAL)`; ask **why counting inside every iteration is happening** and move to an aggregate query or compute outside the loop.

### 5.4. Queries and Dirty Checking Can Run Without Emitting UPDATEs

An auto-flush check can still spend dirty-checking overhead without emitting SQL if nothing changed. Conversely, an SQL UPDATE can fire even without an explicit `flush()` due to query or commit boundaries.

Measure separately:
- Flush count and flush duration.
- Entity update/insert/delete counts.
- SQL statement and JDBC batch counts.
- Wall-clock latency.
- Persistence context size and memory pressure.

Counting UPDATE log lines alone misses overall flush overhead.
+
## 6. Observing SQL via the Right Logging Layer

### 6.1. Enabling Hibernate SQL Loggers

In Spring Boot / Hibernate 6.x:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

- `org.hibernate.SQL` logs SQL statement templates (typically with `?` placeholders).
- `org.hibernate.orm.jdbc.bind` logs bind parameter details in Hibernate 6.x, depending on patch version and logging integration.

When debugging query shapes in local/staging environments, you can add:

~~~properties
spring.jpa.properties.hibernate.format_sql=true
~~~

In plain Hibernate config:

~~~properties
hibernate.show_sql=false
hibernate.format_sql=true
~~~

Prefer the **logger** over `show_sql=true` because loggers cleanly support levels, sinks, correlation, and do not bypass directly to stdout.

**Caution:** bind logging can expose emails, tokens, addresses, patient records, or secrets in WHERE/INSERTs. Do not enable bind TRACE in production without masking, access controls, and retention policies. Consider enabling only SQL shapes and slow-query metrics.

### 6.2. Reading SQL Logs as an Event Sequence

A request might log:

~~~text
[request=abc] select ... from purchase_orders where id=?
[request=abc] update purchase_orders set status=?, version=? where id=? and version=?
[request=abc] select count(*) from purchase_orders
[request=abc] select ... from customers where id=?
~~~

Initial deduction:
1. Entity was fetched.
2. An UPDATE occurred right before COUNT → likely auto-flush.
3. Customer was loaded after COUNT → likely lazy initialization.

Still, SQL loggers **do not print "this flushed because of method X" by default**. Combine with:
- Correlation/request IDs.
- Method tracing or instrumentation.
- Hibernate statistics / session metrics.
- JDBC-level statement counts.
- Application code paths.

Never draw conclusions from log order when concurrent threads/requests interleave without correlation.

### 6.3. Why Many SQL Lines Do Not Mean Many Network Round-Trips

When Hibernate batches INSERT/UPDATEs via JDBC, the SQL logger can still log multiple **logical SQL executions**. The driver may group them via `addBatch()/executeBatch()` or rewrite statements.

Separate:
- Entity action counts.
- JDBC prepared statement/execute counts.
- `executeBatch` counts.
- DB round-trips/protocol messages when exposed by driver/DB.
- End-to-end latency.

Conversely, a single SQL statement with a complex JOIN can return hundreds of thousands of rows and run slower than 10 well-indexed SELECTs. **Query count is one indicator, never the sole optimization goal.**

### 6.4. Hibernate Slow-Query Logging

Hibernate offers slow-query logging/metrics depending on version and logging integration. Common in Hibernate 6.x:

~~~properties
hibernate.log_slow_query=100
~~~

The value sets a time threshold per version contract (in Hibernate 6.x, typically milliseconds). Check project Javadocs/docs before production deployment.

Slow SQL logging catches heavy individual queries; however, **N+1 of 100 queries at 2 ms each** makes a request >200 ms without triggering any single slow-query threshold. Count statements too.

### 6.5. Grouping Query Logs vs DML Logs

When reviewing logs, categorize SQL into:
- Root entity SELECTs.
- Association SELECTs.
- Count/exists queries.
- Flush-driven INSERT/UPDATE/DELETEs.
- Bulk HQL/native DML.
- Schema/metadata/health checks.
- JDBC queries from other libraries.

An SQL SELECT repeating the same shape with varying bound IDs is a far stronger N+1 signal than the same SELECT appearing across separate requests.

## 7. Hibernate Statistics: Measuring Flushes, Fetches, Entity Loads, and Query Caches

### 7.1. Enabling Statistics Intentionally

~~~properties
spring.jpa.properties.hibernate.generate_statistics=true
~~~

Or in Hibernate config:

~~~properties
hibernate.generate_statistics=true
~~~

`SessionFactory.getStatistics()` exposes aggregate entity/query/collection/flush/cache counters. Example:

~~~java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics stats = sessionFactory.getStatistics();

long flushes = stats.getFlushCount();
long entityLoads = stats.getEntityLoadCount();
long entityFetches = stats.getEntityFetchCount();
long collectionFetches = stats.getCollectionFetchCount();
long queryExecutions = stats.getQueryExecutionCount();

System.out.println("flushes = " + flushes);
System.out.println("entityLoads = " + entityLoads);
System.out.println("entityFetches = " + entityFetches);
System.out.println("collectionFetches = " + collectionFetches);
System.out.println("queryExecutions = " + queryExecutions);
~~~

Meanings to distinguish:

| Metric | Intended interpretation | What it is NOT |
|---|---|---|
| `getFlushCount()` | Recorded flush events | SQL UPDATE count |
| `getEntityLoadCount()` | Loaded entity instances | Network SELECT calls |
| `getEntityFetchCount()` | Entity fetch events (typically secondary fetches beyond initial load) | Root result entity count |
| `getCollectionFetchCount()` | Collection fetch events | Rows inside collections |
| `getQueryExecutionCount()` | Query executions tracked by Hibernate statistics | All SQL across all JDBC clients |
| `getPrepareStatementCount()` | Prepared statement count per Hibernate statistics | Exact network round-trips |
| `getSecondLevelCacheHitCount()` | Shared cache hit events | Proof no other code queried DB |

Each counter follows Hibernate's `Statistics` contract and can vary slightly across versions. Avoid brittle test assertions equating `entityLoads == SELECT count` or `queryExecutions == total JDBC SELECTs`.

### 7.2. Statistics Normally Scope to SessionFactory, Not Requests

An unguarded measurement:

~~~java
long before =
    stats.getQueryExecutionCount();
callEndpoint();
long after =
    stats.getQueryExecutionCount();
System.out.println(after - before);
~~~

is trustworthy only when **no other traffic** touches the same `SessionFactory` between reads. In multi-threaded production, aggregate counters include concurrent requests.

In sequential integration tests, deltas work when:
- Counters are reset/captured per test isolation.
- Fixture setup is separated from the measured step.
- Tests do not run concurrently against the same `SessionFactory`.
- L2/query cache warm/cold state is explicit.
- Counters are not treated as exact statement counts when provider semantics differ.

For **per-request** measurement in concurrency, use a JDBC proxy / APM spans with request correlation, or scoped session metrics.

### 7.3. Session Metrics Logging

Hibernate supports per-Session statistics logging via event listeners/stats integration in supporting versions/configs. A session metrics log can report:
- Time acquiring/releasing JDBC connections.
- Prepared statement count.
- JDBC batch count.
- Flush count and entities/collections processed.
- JDBC execution time.

Class/logger names and units vary by Hibernate version. Never copy Hibernate 5 categories verbatim into Hibernate 6 and conclude "no flush happened" from empty logs.

If metrics log only upon Session close, under OSIV the Session closes **after** the service transaction; correlate logs with actual request/session scope.

### 7.4. Why Statistics Alone Cannot Pinpoint N+1 Call Sites

A request shows:
- 30 entities loaded from the root query.
- 30 entity fetches for 30 customers.
- 30 collection fetches.

That is a strong warning sign. Yet Hibernate statistics alone do not tell you:
- Which Java method called which getter.
- Which loop executed which query.
- Which bind IDs were used.
- SQL timing or network latency.
- Whether caches masked part of the N+1.

Combine statistics with SQL shapes and traces to isolate exact call sites.

## 8. JDBC Instrumentation and APM: Counting Statement Executions

### 8.1. Why Measure at the JDBC Layer?

Hibernate's SQL logger shows SQL templates, yet a single workload may combine:
- One JPA SELECT.
- N lazy association SELECTs.
- Direct JDBC via `Session.doWork()`.
- `JdbcTemplate` queries.
- JDBC batches.

When you need actual SQL execution counts **on the shared DataSource**, a datasource proxy/instrumentation counts `executeQuery`, `executeUpdate`, and `executeBatch`.

Common libraries include `datasource-proxy` and P6Spy; pick versions compatible with your Spring Boot/JDBC driver and configure data protection. They are an **instrumentation choice**, not a mandatory Hibernate built-in.

### 8.2. Per-Request Counting Model

~~~text
HTTP request (correlationId=abc)
                 |
                 v
   Spring service @Transactional
                 |
                 v
      Hibernate/JDBC statements
                 |
                 v
   DataSource proxy / APM JDBC spans
                 |
                 v
       Metrics/traces grouped by
         correlationId=abc
~~~

When tracing:
- Attach span/trace IDs at ingress.
- Propagate context across service calls.
- Record SQL **shapes or normalized operation names**, avoiding sensitive bind values.
- Collect duration, statement count, and transaction time.
- Link JDBC spans with endpoints/methods and DB server metrics.

### 8.3. Distinguishing Prepared Statements from Executions

One `PreparedStatement` can be prepared once and executed 100 times with 100 parameter sets. `prepareStatement` count differs from `execute` count.

A JDBC batch may invoke:
- `addBatch` 25 times.
- `executeBatch` once.

Metrics should distinguish:
- Statement preparations.
- Logical executions / batch elements.
- `executeBatch` calls.
- Driver/server protocol round-trips when measurable.

Counting only `prepareStatement` can miss a query-in-loop reusing the same statement.

### 8.4. Slow Request ≠ One Slow SQL

A request issuing 50 SELECTs of 4 ms each incurs heavy total DB latency even though no statement trips a slow-query threshold. Track per-request counts + cumulative DB time alongside p95/p99 latency.

Helpful telemetry template:

| Field | Illustrative example |
|---|---|
| Endpoint | `GET /orders` |
| Request trace ID | `abc123` |
| DB query count | 61 |
| Repeated SQL fingerprint | `select ... from order_items where order_id=?` |
| Times repeated | 30 |
| Total JDBC time | 215 ms |
| Flush events | 0 |
| Entity loads | 180 |
| Collection fetch events | 30 |
| Response elapsed | 270 ms |

This is an **observational template**, not measured experimental data. Collection fetch counts do not automatically equal statement counts when batch fetching is active.

## 9. Hibernate `StatementInspector`: Seeing SQL Without All Events

Hibernate provides SPI `org.hibernate.resource.jdbc.spi.StatementInspector` to inspect SQL strings Hibernate prepares. Example:

~~~java
import org.hibernate.resource.jdbc.spi.StatementInspector;

public class SqlLoggingInspector implements StatementInspector {

    @Override
    public String inspect(String sql) {
        // Use a logger/metrics in a real implementation.
        // Never print unmasked bind parameters or dynamic SQL.
        return sql;
    }
}
~~~

Configure via `hibernate.session_factory.statement_inspector` or programmatic integration matching your Hibernate version:

~~~properties
hibernate.session_factory.statement_inspector=com.example.SqlLoggingInspector
~~~

### 9.1. What Is the Inspector Good For?

- Observing SQL shapes emitted by Hibernate.
- Adding controlled comments/tags when supported.
- Collecting fingerprints or spotting repeated identical SQL.
- Asserting query generation in tests.

### 9.2. The Inspector Does Not Prove Round-Trip Counts

`inspect(String sql)` runs at SQL preparation/inspection time, not necessarily once per network execution, and lacks full bound values or returned row counts.

It does not see SQL from:
- Non-Hibernate JDBC clients.
- Other processes.
- Internal DB triggers/stored procedures.
- Direct JDBC inside `doWork` bypassing Hibernate SQL generation.

For exact SQL execution counts, use JDBC instrumentation or DB/tracing metrics.

### 9.3. Never Put Business SQL Parsing in an Inspector

Do not regex-parse SQL strings to enforce authorization, soft-delete, tenant isolation, or business audits. SQL contains aliases, CTEs, dialect-specific syntax, comments, quoted identifiers, schema prefixes, and prepared params.

`StatementInspector` is a limited SQL inspection/modification hook—not a database firewall or row-level audit engine.

## 10. Linking Flush Causes to Java Call Sites

### 10.1. Separating Symptom from Call Site

You see:

~~~sql
UPDATE purchase_orders SET status=?, version=? WHERE id=? AND version=?;
SELECT COUNT(*) FROM purchase_orders;
~~~

Answer:
1. Who mutated `status`?
2. Which query forced pending changes to synchronize?
3. Was there an explicit `flush()`?
4. Was there a `saveAndFlush()`/`saveAllAndFlush()`?
5. Is a `@Transactional` method using read-only or a custom flush mode?
6. Did lifecycle callbacks touch another entity prior to flush?
7. Was the SQL from Hibernate dirty checking or direct JDBC/native UPDATE?

### 10.2. Instrumenting Key Milestones

A practical technique is logging milestone markers (without sensitive data):

~~~java
@Transactional
public long countAfterChange(Long id) {
    log.debug("before find");
    PurchaseOrder o =
        entityManager.find(PurchaseOrder.class, id);

    log.debug("before mutate");
    o.markProcessing();

    log.debug("before count query");
    Long count = entityManager.createQuery(
        "select count(o) from PurchaseOrder o",
        Long.class
    ).getSingleResult();

    log.debug("after count query");
    return count;
}
~~~

When SQL UPDATE appears between `"before count query"` and `"after count query"`, that query boundary triggered auto-flush (assuming no other explicit SQL operation ran in between).

Do not turn debugging markers into permanent verbose logs; control them via environment-appropriate levels/traces.

### 10.3. Pending Dirty Entities Can Originate from Another Repository

Inside a transaction:

~~~java
@Transactional
public long useCase(Long id) {
    orderWriter.changeStatus(id);
    return orderReader.countAll();
}
~~~

`changeStatus` may only mutate a managed entity without flushing. `countAll` then runs a query overlapping `purchase_orders` and triggers flush. Seeing an SQL UPDATE during `orderReader`, a developer mistakenly thinks the reader wrote data.

**The root cause was earlier state mutation in the same persistence context**; the current query merely triggered when flush ran.

### 10.4. Avoid Changing Flush Modes Before Understanding Invariants

If `COUNT` must reflect the updated status, auto-flush is the right behavior. Switching to `COMMIT`/`MANUAL` without revising query/transaction semantics can return stale counts.

Typical optimizations:
- Avoid re-querying the DB if state is already available in memory.
- Move aggregate queries after an intentional explicit flush.
- Batch mutations before querying once.
- Separate read and write use cases with clear transaction boundaries.
- Use set-based SQL where domain semantics permit.
+
## 11. N+1 Queries: One Root Query Plus N Secondary Queries

### 11.1. Definition

N+1 typically arises when one SELECT fetches N root entities, and code iterates those N entities loading an unfetched association one by one:

~~~text
SELECT 1: PurchaseOrder #1 ... #30
             |
             +--> SELECT Customer of Order#1
             +--> SELECT Customer of Order#2
             +--> ...
             +--> SELECT Customer of Order#30

Total can approach 1 + N = 31 SELECTs.
~~~

If code also reads each order's `items`, N more collection SELECTs can fire, approaching `1 + N + N`. **This is only a conceptual model:** identity map, caches, batch fetching, shared customers, and fetch plans can change exact counts.

### 11.2. N+1 from Lazy To-One

~~~java
@Transactional(readOnly = true)
public List<String> customerNames() {
    List<PurchaseOrder> orders = entityManager.createQuery(
        "from PurchaseOrder o order by o.id",
        PurchaseOrder.class
    ).getResultList();

    List<String> names = new ArrayList<>();
    for (PurchaseOrder o : orders) {
        names.add(o.getCustomer().getName());
    }
    return names;
}
~~~

When `customer` is an uninitialized lazy proxy and each order points to a distinct customer, `getName()` can trigger N SELECTs.

Some mappings/proxies allow reading `order.getCustomer().getId()` without initializing the full Customer; this depends on proxy/enhancement/ID mapping details. **Never guess whether SQL runs solely from a getter name.**

### 11.3. N+1 from Lazy Collections

~~~java
@Transactional(readOnly = true)
public List<Integer> sizes() {
    List<PurchaseOrder> orders = entityManager.createQuery(
        "from PurchaseOrder o order by o.id",
        PurchaseOrder.class
    ).getResultList();

    return orders.stream()
        .map(o -> o.getItems().size())
        .toList();
}
~~~

`size()` usually initializes lazy collections. With extra-lazy mappings, Hibernate may emit `COUNT` instead of loading all elements, yet running `COUNT` once per order **is still N+1**.

### 11.4. Queries in Loops Without Lazy Associations

~~~java
for (PurchaseOrder o : orders) {
    long itemCount = itemRepository.countByOrderId(o.getId());
    boolean refunded = refundRepository.existsByOrderId(o.getId());
    // ...
}
~~~

These are two explicit queries **per root row**. Adding a fetch join to `PurchaseOrder.customer` will not fix `countByOrderId`/`existsByOrderId` inside the loop.

Instead, gather IDs and run set-based aggregate queries, or project needed values directly in the root query.

### 11.5. N+1 Despite `EAGER` Associations

Switching `@ManyToOne(fetch = FetchType.EAGER)` does not ensure JPQL root queries use a JOIN. Hibernate may issue secondary SELECTs to satisfy eager loading depending on query/fetch plan. `EAGER` also forces other use cases **not needing Customer** to load it anyway.

Practical rule: keep mappings `LAZY` intentionally, then tailor fetch plans **per use case** rather than flipping everything to `EAGER`.

### 11.6. Nested N+1

An endpoint might:
1. Load 50 orders.
2. Read each order's Customer → up to 50 SELECTs.
3. Read each order's Items → up to 50 SELECTs.
4. For each Item, read Product or TaxRule → many more SELECTs.

Query explosion multiplies rapidly when serializers or DTO mappers traverse deep graphs. Fixing only the top level of N+1 may leave the endpoint slow.

## 12. Finding N+1 via Fingerprints and Query Budgets

### 12.1. Signals in JDBC Traces

~~~text
SELECT ... FROM purchase_orders ORDER BY id

SELECT c.id, c.name FROM customers c WHERE c.id = ?
SELECT c.id, c.name FROM customers c WHERE c.id = ?
SELECT c.id, c.name FROM customers c WHERE c.id = ?
...
~~~

The same SQL shape repeating with different bound IDs indicates:
- Lazy to-one initialization.
- Repository lookup in a loop.
- Secondary SELECTs from eager fetching.

To attribute it to a Java method, combine SQL fingerprints with request traces/stack instrumentation rather than reading a mixed log file across concurrent requests.

### 12.2. Query Budgets Should Not Hardcode One Fragile Number

For an endpoint returning 30 orders, a clean design might use:
- One SELECT for root orders.
- One batched query for Customers.
- One batched query for Items.

The target might be 2–3 queries or some constant independent of N depending on fetch strategy. In integration tests, check that:
- Query count does not grow linearly from 10 → 50 orders.
- No SQL fingerprint repeats proportional to order count.
- Query count and cumulative JDBC time stay under an appropriate budget.
- Returned data is complete and accurate, with no duplicate or missing rows.

Never include fixture creation or migration queries in the endpoint query budget.

### 12.3. Query Count Differs from Latency

50 SELECTs taking 2 ms each can slow a request considerably even with zero slow individual queries. Conversely, one `JOIN FETCH` returning 100,000 rows can run slower than a handful of indexed SELECTs.

Optimization balances two axes: **round-trips** and **row/result volume**. Check execution plans, DB CPU/IO, network bytes, JVM heap, and p95/p99 latency before concluding.

## 13. Lazy Loading, Proxies, and Collections

### 13.1. Reading a Reference Does Not Always Load State

~~~java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, 42L);

Customer customer = order.getCustomer();
List<OrderItem> items = order.getItems();

// Subsequent accesses may trigger SQL:
String name = customer.getName();
int count = items.size();
~~~

Hibernate uses proxies, persistent collection wrappers, or bytecode enhancement. To-one `LAZY` behavior has limitations depending on mapping—especially inverse one-to-one and enhancement settings; never assume every `LAZY` association defers loading identically.

### 13.2. Checking Initialization State Without Loading Data

Hibernate:

~~~java
import org.hibernate.Hibernate;

boolean customerReady =
    Hibernate.isInitialized(order.getCustomer());

boolean itemsReady =
    Hibernate.isInitialized(order.getItems());
~~~

JPA:

~~~java
import jakarta.persistence.Persistence;
import jakarta.persistence.PersistenceUtil;

PersistenceUtil util = Persistence.getPersistenceUtil();

boolean itemsLoaded = util.isLoaded(order, "items");
~~~

Or:

~~~java
PersistenceUnitUtil util =
    entityManagerFactory.getPersistenceUnitUtil();

boolean customerLoaded =
    util.isLoaded(order, "customer");
~~~

`isInitialized` and `isLoaded` inspect load state per provider contract; they do not guarantee **nested relations** are also initialized. Check before calling deep getters, since loggers or debuggers may have already altered state.

### 13.3. Loggers or Debuggers Can Trigger Lazy SQL

A careless `toString()`:

~~~java
@Override
public String toString() {
    return "Order{id=" + id
        + ", customer=" + customer
        + ", items=" + items + "}";
}
~~~

When code logs:

~~~java
log.debug("order={}", order);
~~~

the logger invokes `toString()`, initializing lazy associations and triggering N+1 or infinite recursion across bidirectional graphs.

Better:

~~~java
log.debug("orderId={} status={}",
    order.getId(), order.getStatus());
~~~

Debugger watches evaluating `getCustomer().getName()` or `getItems().size()` also execute SQL, causing developers to see queries absent from normal request execution.

### 13.4. Serializers Also Consume Lazy Associations

Controller returning entities directly:

~~~java
@GetMapping("/orders")
public List<PurchaseOrder> orders() {
    return service.findAll();
}
~~~

Jackson calls getters while serializing, causing:
- N+1 after the service method returns.
- `LazyInitializationException` if the context closed.
- SQL running in the web layer if OSIV is active.
- Infinite recursion or unintended field leaks.

Return DTOs/records materialized inside the service transaction under an explicit fetch plan.

## 14. `LazyInitializationException` and Session Boundaries

### 14.1. Example

~~~java
@Transactional(readOnly = true)
public PurchaseOrder load(Long id) {
    return entityManager.find(PurchaseOrder.class, id);
}
~~~

After the transaction/context ends, the caller runs:

~~~java
PurchaseOrder order = service.load(42L);
String customerName =
    order.getCustomer().getName();
~~~

and hits `org.hibernate.LazyInitializationException` because `Customer` was unloaded and no Session remains to initialize it.

### 14.2. OSIV Makes Lazy Loading Surface in Uncontrolled Places

Spring's **Open EntityManager in View (OSIV)** keeps the `EntityManager` open throughout the HTTP request beyond the service transaction. With OSIV active, JSON serializers lazy-load associations, generating SQL outside clear service traces.

Illustrative Spring Boot setting:

~~~properties
spring.jpa.open-in-view=false
~~~

With OSIV off, fetch required data inside the transaction and return DTOs—do not "fix" errors by turning all associations `EAGER`. Even when OSIV is on, an open Session **does not** mean the same business transaction remains active during view rendering.

### 14.3. `Hibernate.initialize` Has Limited Scope

~~~java
Hibernate.initialize(order.getCustomer());
Hibernate.initialize(order.getItems());
~~~

Explicitly initializes proxies/collections inside an active Session, yet calling it in a loop still causes N+1 unless batching/fetch plans exist. It does not replace fetching required data cleanly when querying many orders.

### 14.4. Never Pass Sessions or Entity Proxies to Async Threads

`Session`/`EntityManager` are not thread-safe, and imperative Spring transactions are thread-bound. Never pass a managed `PurchaseOrder` with lazy fields to `@Async` or `parallelStream()`. Pass IDs/DTOs and open a transaction/context on the worker thread.
+
## 15. Solution 1: Fetch-Join Only Required Associations

### 15.1. To-One Fetch Join for Order Lists

If an endpoint returns order IDs and customer names, a fetch join eliminates secondary Customer SELECTs:

~~~java
@Transactional(readOnly = true)
public List<PurchaseOrder> loadWithCustomers() {
    return entityManager.createQuery(
        """
        select o
        from PurchaseOrder o
        join fetch o.customer
        order by o.id
        """,
        PurchaseOrder.class
    ).getResultList();
}
~~~

A single JOIN SQL query loads `PurchaseOrder` with `Customer`, replacing `1 root SELECT + N Customer SELECTs`. `join fetch` in HQL/JPQL requires the association mapping to exist and loads it eagerly for that query.

For optional relationships, use `left join fetch` so orders lacking a Customer are not dropped (when schema/constraints allow nulls):

~~~java
"select o from PurchaseOrder o left join fetch o.customer"
~~~

**Never make every query fetch-join all associations.** Fetch only what that unit of work needs.

### 15.2. To-Many Fetch Join: Fewer Round-Trips, Yet Row Multiplication

~~~java
@Transactional(readOnly = true)
public List<PurchaseOrder> loadWithItems() {
    return entityManager.createQuery(
        """
        select o
        from PurchaseOrder o
        left join fetch o.items
        order by o.id
        """,
        PurchaseOrder.class
    ).getResultList();
}
~~~

If an order has 100 items, the SQL result contains 100 rows for that single order, repeating order columns on every row. Hibernate builds the entity/collection graph and deduplicates root entities per Hibernate version (Hibernate 6 automatically deduplicates fetch-join root duplicates), yet **the database and network still process row multiplication**.

Thus fewer queries is not automatically optimal:
- Large child counts inflate result sizes.
- Multiple to-many fetch joins create Cartesian products.
- Fetching multiple bag collections concurrently can throw `MultipleBagFetchException` in Hibernate mappings.
- Paginating collection fetch joins can execute in memory or log warnings/throw exceptions depending on config/version.

### 15.3. To-One Pagination Differs from Collection Fetch Pagination

To-one fetch joins normally work cleanly with database-level pagination on root rows when query shapes align. Collection fetch joins are trickier because one order spans multiple joined rows, so SQL row limits do not match parent order counts.

Avoid doing this carelessly:

~~~java
entityManager.createQuery(
    "select o from PurchaseOrder o left join fetch o.items",
    PurchaseOrder.class
)
.setFirstResult(0)
.setMaxResults(20)
.getResultList();
~~~

Hibernate may warn and apply limits in memory instead of SQL—dangerous on large tables. In Hibernate you can enable a fail-fast guard to catch such pagination:

~~~properties
hibernate.query.fail_on_pagination_over_collection_fetch=true
~~~

Verify this option and Spring Boot property mapping on your version.

## 16. Solution 2: DTO Projections and Set-Based Aggregates

### 16.1. Need Only a DTO, Not an Entity Graph

If an endpoint needs only order ID, customer name, and item count, loading full `PurchaseOrder.items` is unnecessary.

Define a DTO:

~~~java
package com.example.order;

public record OrderSummary(
    Long orderId,
    String customerName,
    long itemCount
) {}
~~~

HQL/JPQL query:

~~~java
@Transactional(readOnly = true)
public List<OrderSummary> summaries() {
    return entityManager.createQuery(
        """
        select new com.example.order.OrderSummary(
            o.id,
            c.name,
            count(i.id)
        )
        from PurchaseOrder o
        join o.customer c
        left join o.items i
        group by o.id, c.name
        order by o.id
        """,
        OrderSummary.class
    ).getResultList();
}
~~~

The application receives DTOs holding the exact display fields. Hibernate never needs to initialize `Customer` proxies or `Items` collections for downstream getters.

Things to watch:
- `count(...)` in JPQL/HQL returns `Long` per spec; primitive `long` record components rely on constructor unboxing supported by the corresponding Hibernate version.
- Joining another collection later multiplies rows and inflates `COUNT`, requiring `count(distinct ...)` or a separate query.
- `GROUP BY`, `ORDER BY`, and aggregates consume DB resources; check the execution plan.
- DTOs are unmanaged, so mutating DTO fields does not trigger Hibernate dirty checking/updates.

### 16.2. Two Queries Instead of N Queries

Another design, especially with pagination:

1. Query a page of orders (or root DTOs).
2. Query item counts for **all page IDs** via `GROUP BY`.
3. Merge results into DTOs in memory.

~~~java
List<Long> orderIds = page.stream()
    .map(PurchaseOrder::getId)
    .toList();

List<Object[]> counts = entityManager.createQuery(
    """
    select i.order.id, count(i.id)
    from OrderItem i
    where i.order.id in :orderIds
    group by i.order.id
    """,
    Object[].class
)
.setParameter("orderIds", orderIds)
.getResultList();
~~~

Before running, guard `orderIds.isEmpty()` to avoid non-portable `IN ()`. Build a `Map<Long, Long>` and use `getOrDefault(id, 0L)` for orders without items.

One aggregate query for 20 IDs beats 20 `countByOrderId` calls when workload/DB plans match. Still, databases cap bind parameters and `IN`-list sizes; chunk very large pages or pick another strategy.

### 16.3. Root Page First, Children Second

When the endpoint actually needs full items:
1. Paginate parent IDs in deterministic order.
2. Fetch parents + to-one associations for those IDs.
3. Fetch child rows/collections for the selected parents.
4. Re-order output to match the original page IDs.

Step 1 (IDs):

~~~java
List<Long> ids = entityManager.createQuery(
    """
    select o.id from PurchaseOrder o
    where o.status = :status
    order by o.id
    """,
    Long.class
)
.setParameter("status", "PROCESSING")
.setFirstResult(offset)
.setMaxResults(pageSize)
.getResultList();
~~~

Step 2 (load):

~~~java
List<PurchaseOrder> orders = ids.isEmpty()
    ? List.of()
    : entityManager.createQuery(
        """
        select distinct o
        from PurchaseOrder o
        join fetch o.customer
        left join fetch o.items
        where o.id in :ids
        """,
        PurchaseOrder.class
    )
    .setParameter("ids", ids)
    .getResultList();
~~~

The second query may not preserve `ids` order; re-order in memory. Querying across two SELECTs within a transaction must also account for concurrent modifications/isolation (e.g., rows deleted or items inserted between SELECTs).

This is **two-step pagination**, not a blanket default for every API. When summaries suffice, DTO projections are usually simpler.

## 17. Solution 3: `EntityGraph` for Per-Use-Case Fetch Plans

### 17.1. Dynamic Entity Graph

JPA `EntityGraph` lets you request specific associations to fetch.

~~~java
import jakarta.persistence.EntityGraph;

EntityGraph<PurchaseOrder> graph =
    entityManager.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

List<PurchaseOrder> orders = entityManager.createQuery(
    "select o from PurchaseOrder o order by o.id",
    PurchaseOrder.class
)
.setHint("jakarta.persistence.fetchgraph", graph)
.getResultList();
~~~

Intent: when querying `PurchaseOrder`, `Customer` is part of the fetch graph for this use case.

However:
- The provider chooses the SQL execution strategy.
- `EntityGraph` does not guarantee every relation loads in a single JOIN.
- Large collections in the graph still cause row multiplication/pagination issues like fetch joins.
- Entities already in the persistence context keep their loaded state; do not treat graph hints as a `refresh`.

### 17.2. `@EntityGraph` in Spring Data JPA

Repository:

~~~java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @EntityGraph(attributePaths = {"customer"})
    List<PurchaseOrder> findByStatusOrderById(String status);
}
~~~

Spring Data JPA translates this into a JPA entity graph/fetch plan. Yet if the service subsequently iterates `order.getItems().size()`, collection N+1 **persists** because the graph covers only `Customer`.

### 17.3. `fetchgraph` vs `loadgraph`

JPA hints:
- `jakarta.persistence.fetchgraph`: specified attributes are treated as eager per graph semantics; omitted attributes follow lazy defaults per spec/provider behavior.
- `jakarta.persistence.loadgraph`: specified attributes are treated as eager, while omitted attributes keep their mapping fetch defaults.

Verify exact provider/version behavior. Never treat a graph as "disabling all eager/association fetching" without inspecting generated SQL.

### 17.4. Place Fetch Plans at the Boundary

For the same entity:
- Order list page needs Customer name and status.
- Order detail page needs Items.
- Reporting needs `SUM`/`COUNT`.
- Status update needs only the Order row and version.

No single global `EAGER` fetch plan fits all four. Choose `EntityGraph`/DTOs/fetch joins on the query/repository serving each use case.

## 18. Solution 4: Batch Fetching for Lazy Associations

### 18.1. Hibernate Default Batch Fetch Size

Hibernate can combine multiple lazy entity/collection initializations into one multi-ID query:

~~~properties
hibernate.default_batch_fetch_size=16
~~~

In Spring Boot:

~~~properties
spring.jpa.properties.hibernate.default_batch_fetch_size=16
~~~

Instead of:

~~~sql
SELECT ... FROM customers WHERE id = ?;
SELECT ... FROM customers WHERE id = ?;
SELECT ... FROM customers WHERE id = ?;
~~~

it can emit:

~~~sql
SELECT ... FROM customers WHERE id IN (?, ?, ?, ...);
~~~

Batch fetching **does not force** Hibernate to always send exactly 16 IDs; it depends on queued uninitialized proxies, caches, dialect/parameter padding, Hibernate version, and fetching context.

### 18.2. `@BatchSize` on an Entity or Collection

~~~java
@Entity
@BatchSize(size = 16)
public class Customer {
    // ...
}
~~~

Or:

~~~java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@BatchSize(size = 16)
private List<OrderItem> items = new ArrayList<>();
~~~

When one lazy association is accessed, Hibernate batches other uninitialized associations of the same type in the Session.

Do not confuse:
- `hibernate.jdbc.batch_size`: batches DML writes (`INSERT`/`UPDATE`/`DELETE`).
- `hibernate.default_batch_fetch_size` or `@BatchSize`: batches **lazy SELECT fetches**.

Both contain "batch," yet solve completely different problems.

### 18.3. SUBSELECT Fetching

Hibernate supports `@Fetch(FetchMode.SUBSELECT)` on collection mappings under suitable conditions:

~~~java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@Fetch(FetchMode.SUBSELECT)
private List<OrderItem> items = new ArrayList<>();
~~~

When initializing one collection across parents loaded by a query, Hibernate loads collections for all those parents via a subselect derived from the parent query rather than one SELECT per order.

Trade-offs:
- Can load **more collections than needed** if the parent query returned many rows.
- Interaction with pagination/filters/transactions must be tested.
- Can increase memory/DB row volume.
- Exact SQL strategy depends on Hibernate version and mappings.

Use batch fetch or subselect when matched to actual workload; do not assume they always beat query-specific fetch joins.

### 18.4. Comparing Options

| Technique | Strengths | Cautions |
|---|---|---|
| To-one fetch join | Eliminates to-one N+1 for a specific query | Avoid fetching unneeded graphs |
| To-many fetch join | Eliminates collection N+1 | Row multiplication, pagination, multiple bags |
| `EntityGraph` | Per-use-case fetch plan, JPA-standard | SQL strategy depends on provider |
| DTO constructor projection | Reads only needed fields; no managed entity bloat | Unsuitable when entity updates are required |
| `GROUP BY` aggregate | Computes counts/sums set-wise | Check query plan and join fanout |
| Batch fetching | Reduces round-trips for lazy SELECTs | Still lazy; multiple queries; memory use |
| `SUBSELECT` fetching | Single query for multiple collections | Can over-fetch |
| `Hibernate.initialize` in loop | Explicitly initializes one lazy proxy/collection | Easily leaves N+1 intact |
| Flipping all relations to `EAGER` | Tempting quick fix, rarely globally sound | Often inflates SQL/memory elsewhere |

## 19. Why "Just Add Caching" Does Not Cure N+1

L2 cache can skip SELECTs for already-cached Customers on subsequent runs. However:
- Cold cache / first request still hits N+1.
- Mutable data triggers frequent invalidation.
- Collection/query caches have separate scopes and coherence rules.
- Unseen IDs still query the DB.
- Does not solve repository `COUNT`/`EXISTS` calls in loops unless suitably cached.
- Does not improve SQL plans or row multiplication.

**Caching is a conditional optimization layer**, not a substitute for fetch-plan design.

When benchmarking:
1. Measure cold-cache scenarios.
2. Measure warm-cache scenarios.
3. Measure post-invalidation/TTL expiry.
4. Compare query counts + latency.
5. Check stale-data policies.

Benchmarking only after warming caches hides N+1 issues that still hurt production traffic.
+
## 20. Repeatable Diagnostic Workflow

An effective workflow does not start with "try adding EAGER," but with **scoping and gathering evidence**.

### 20.1. Step 1 — Identify the Endpoint/Use Case and Dataset

Record:
- Which endpoint or job is slow.
- Result size: 10, 100, or 10,000 entities?
- Read-only, write-only, or mixed?
- Which fields/associations are actually needed?
- Cold or warm cache?
- OSIV, `@Async`, schedulers, or custom transaction propagation?
- Hibernate/JPA/Spring/driver/DB versions.

If latency scales with list size, prioritize investigating N+1 and large JOINs. If UPDATEs appear right before SELECTs, investigate flushes. If errors occur after the service returns, investigate lazy loading/transaction scope.

### 20.2. Step 2 — Collect SQL Counts and SQL Fingerprints

Use Hibernate SQL loggers, JDBC instrumentation, or APM with request correlation.

Map observations:

| Observation | First hypothesis |
|---|---|
| 1 root SELECT + N by-ID SELECTs on same table | To-one N+1 or repository `find` in loop |
| 1 root SELECT + N by-parent-FK SELECTs | Collection N+1 |
| N `COUNT`/`EXISTS` queries with varying IDs | Repository call in loop |
| UPDATE appears right before HQL `COUNT` | Auto-flush from pending dirty state |
| Many flushes yet few UPDATEs | Flush/dirty-checking overhead |
| No SQL emitted yet stale object returned | L1/L2 cache or transaction visibility |
| SQL runs after service method during serialization | OSIV / web-layer lazy loading |
| `LazyInitializationException` | Proxy/collection accessed outside an active Session |
| Single JOIN SQL returns huge row count | Collection fetch row multiplication |
| Low query count yet high latency | Slow query, locks, I/O, network, or large result |

This is a starting point, never a definitive diagnosis from one signal alone.

### 20.3. Step 3 — Locate Java Call Sites

- Find loops calling repositories/`EntityManager`.
- Find DTO mappers calling `getCustomer().getName()` or `getItems().size()`.
- Inspect `toString`, logging, and serialization.
- Inspect explicit `flush()`, `saveAndFlush()`, `saveAllAndFlush()`.
- Check queries executed after entity setters within the same transaction.
- Check eager mappings and query-specific graphs.
- Check `@Transactional(readOnly = true)`, OSIV, and flush modes.
- Check listeners/callbacks mutating state before flush.

Identify **one concrete code path** before changing global settings.

### 20.4. Step 4 — Test a Hypothesis with a Small Change

For example:
- Replace N `countByOrderId` calls with one aggregate query.
- Add `join fetch o.customer` on the specific list query.
- Use DTO projection when only scalars are needed.
- Measure batch fetching size 16 on the same dataset.
- Move a `COUNT` query outside a loop.
- Remove per-row explicit flushes in favor of intentional transaction/chunk boundaries.
- Disable/evaluate OSIV and return DTOs instead of entities.

Never change five variables simultaneously and claim you know which one helped.

### 20.5. Step 5 — Verify Correctness and Performance

Check:
- All root rows returned, no duplicates/missing parents from JOINs.
- Pagination order and page sizes are exact.
- `COUNT`/`SUM` accuracy when joins have fanout.
- Zero `LazyInitializationException`s.
- UPDATE/INSERT/DELETE still commit/roll back properly.
- No pending dirty changes lost to `clear()` or `MANUAL` flush.
- Optimistic locking / `@Version` still works properly.
- Real improvements in query count, total JDBC time, and response latency.
- Cold/warm cache and production-sized datasets.

### 20.6. Decision Diagram

~~~text
Too much SQL or wrong SQL timing?
                   |
                   v
        Primary SQL type observed?
         /           |           \
      SELECT       UPDATE      No SQL, yet error
        |            |                |
        v            v                v
  Repeated by ID?  Before query?   LazyInitialization?
   /       \        /      \           /     \
 Yes        No    Yes      No        Yes     No
  |          |     |        |         |        |
  v          v     v        v         v        v
N+1 / loop DB plan AUTO    Explicit  Scope/  Cache/
fetch plan /results FLUSH  flush/    fetch   snapshot/
                   query   commit    plan    other
~~~

A single request can hit **both branches** simultaneously: a loop runs N `COUNT` queries, and each `COUNT` triggers auto-flush of pending state.

## 21. Spring Data JPA and Indirect Query Sources

### 21.1. Repository Methods in Loops

~~~java
@Transactional(readOnly = true)
public List<Long> countsBad() {
    List<PurchaseOrder> orders = orderRepository.findAll();

    return orders.stream()
        .map(o -> itemRepository.countByOrderId(o.getId()))
        .toList();
}
~~~

With 100 orders, this runs 1 root SELECT + 100 `COUNT` statements. `@Transactional(readOnly=true)` does not coalesce 100 repository calls into one SQL statement.

To optimize, add an aggregate query:

~~~java
public interface OrderItemRepository
        extends JpaRepository<OrderItem, Long> {

    @Query(
        """
        select i.order.id as orderId,
               count(i.id) as itemCount
        from OrderItem i
        where i.order.id in :ids
        group by i.order.id
        """
    )
    List<OrderCountProjection> countByOrderIds(
        @Param("ids") Collection<Long> ids
    );
}
~~~

Illustrative projection interface:

~~~java
public interface OrderCountProjection {
    Long getOrderId();
    Long getItemCount();
}
~~~

Spring Data projection alias/constructor resolution and type coercion depend on mapping/version; an explicit DTO constructor projection is an alternative. Guard empty `ids` in the service before invoking the query.

### 21.2. `@EntityGraph` in Repositories

~~~java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @EntityGraph(attributePaths = "customer")
    List<PurchaseOrder> findByStatus(String status);
}
~~~

This reduces lazy Customer SELECTs for that use case. It **does not** fix repository `COUNT` calls in loops nor fetch `Items`.

### 21.3. `@Transactional(readOnly=true)` Does Not Guarantee Full Lazy Graphs

~~~java
@Transactional(readOnly = true)
public List<PurchaseOrder> findAll() {
    return repository.findAll();
}
~~~

The read-only transaction keeps the persistence context alive inside the method, yet if callers invoke getters after the `EntityManager` closes, lazy loading still fails. Map entities to DTOs **inside the method** or return projections directly.

### 21.4. `saveAndFlush` in Loops

~~~java
@Transactional
public void processBad(List<PurchaseOrder> orders) {
    for (PurchaseOrder order : orders) {
        order.markProcessing();
        repository.saveAndFlush(order);
    }
}
~~~

When orders are already managed, calling `save` is unnecessary for dirty checking; `saveAndFlush` every iteration forces repeated flushes. Instead, mutate managed entities and flush only as needed or at commit.

With detached entities, `save` calls `merge`; understand entity state and use the returned managed instance. Do not delete `save` blindly when inputs are detached without redesigning attach/merge behavior.

### 21.5. `@Modifying` and Bulk SQL

~~~java
@Modifying(flushAutomatically = true, clearAutomatically = true)
@Query(
    "update PurchaseOrder o set o.status = :status where o.id in :ids"
)
int bulkUpdateStatus(
    @Param("status") String status,
    @Param("ids") Collection<Long> ids
);
~~~

Spring Data `@Modifying` flags:
- `flushAutomatically` flushes before the modifying query.
- `clearAutomatically` clears the persistence context afterward.

This can create an "unexpected" flush in the caller service, yet it fulfills configured semantics; never drop flags solely because SQL appears before the query without evaluating pending changes.

Bulk UPDATEs bypass automatic per-entity dirty checking/`@Version` and leave existing managed instances out of sync; manage business invariants, versions, caches, and callbacks explicitly.

## 22. Integration Tests to Lock Down Query Behavior

### 22.1. Tests Need a Real DB/Provider

N+1, auto-flush, and lazy loading belong to Hibernate runtime behavior. Unit tests mocking repositories **do not** emit SQL, create real Sessions, or exercise fetch plans.

An effective integration test uses:
- Real Spring context / `EntityManagerFactory` / target Hibernate version.
- PostgreSQL/MySQL/H2 per goal; to validate production dialects/SQL shapes, prefer the matching DB engine.
- Fixtures with N orders and distinct customers.
- Explicit cache state.
- Transaction boundaries matching production services.
- Query counters/instrumentation scoped to the measured block.
- Assertions on both data correctness and execution budget.

### 22.2. Measuring Hibernate Statistics in Isolated Tests

Example:

~~~java
@SpringBootTest
class OrderDiagnosticsIT {

    @Autowired
    private EntityManagerFactory emf;

    @Autowired
    private OrderQueryService service;

    @Test
    void recordsHibernateStatistics() {
        SessionFactory sf = emf.unwrap(SessionFactory.class);
        Statistics stats = sf.getStatistics();

        stats.setStatisticsEnabled(true);

        long beforeFlushes = stats.getFlushCount();
        long beforeFetches = stats.getEntityFetchCount();

        List<OrderSummary> result = service.listOrders();

        long flushDelta =
            stats.getFlushCount() - beforeFlushes;
        long fetchDelta =
            stats.getEntityFetchCount() - beforeFetches;

        assertFalse(result.isEmpty());

        System.out.println("flushDelta=" + flushDelta);
        System.out.println("entityFetchDelta=" + fetchDelta);
    }
}
~~~

Assumes `OrderQueryService`/fixtures/DTOs are implemented accordingly. Measuring deltas this way is reliable **only without concurrent traffic/parallel tests** sharing the `SessionFactory`. For strict per-test query-count assertions, a JDBC proxy reset per test/connection/request is often cleaner than global statistics.

### 22.3. Avoiding False Negatives

Common testing mistakes:
- Creating fixture entities in the same L1 without clearing before measurement, leaving root/associations managed.
- Warm L2 cache from a prior test hiding N+1.
- Sharing a single Customer across 50 orders.
- Wrapping the test method in `@Transactional` when the production endpoint runs differently.
- Counting schema validation or fixture INSERTs in the endpoint query budget.
- Asserting brittle exact Hibernate statistics numbers when a Hibernate upgrade shifts strategy.
- Never touching lazy fields in tests, so lazy SQL never fires.
- Running parallel tests against shared global `SessionFactory` counters.

Seed data in a separate setup transaction, commit, open a new `EntityManager` (and evict caches intentionally when measuring cold), then invoke the target method.

### 22.4. Testing Query Growth Comparison

Verifying non-linear growth:

~~~text
Dataset A: 10 orders / 10 distinct customers
Dataset B: 50 orders / 50 distinct customers

Bad plan:
  count(A) ~ 11
  count(B) ~ 51

Better plan:
  count(A) ~ 1..few
  count(B) ~ 1..few
~~~

Illustrative figures, not rigid quotas. The goal is proving query counts do not scale per parent via lazy loading along the same path.

### 22.5. Testing `LazyInitializationException`

A test can call a transactional service outside a test transaction, receive an entity, and touch lazy Customer after context closes; depending on OSIV/test config, `LazyInitializationException` triggers.

Better yet, test the **public contract**: the service returns DTOs populated with customer names and item counts requiring zero lazy SQL after the transaction finishes. Do not force production to return entities just to test an anti-pattern avoidable by design.

### 22.6. Testing Unexpected Flushes

Dedicated test:
1. Load a managed `PurchaseOrder`.
2. Mutate `status`.
3. Run a query overlapping `purchase_orders`.
4. Measure flush events / JDBC UPDATE timing.
5. Contrast with an unrelated query (in the same controlled setup).
6. Verify transaction rollback/commit semantics.

If using `Statistics.getFlushCount()`, remember it is global; isolate the test. To verify exact statement ordering, correlated JDBC traces/SQL logs work better than a single counter.

## 23. Case Study: From 61 SELECTs to On-Demand Queries

### 23.1. Initial Endpoint

~~~java
@Transactional(readOnly = true)
public List<OrderSummary> listBad() {
    List<PurchaseOrder> orders = entityManager.createQuery(
        "from PurchaseOrder o order by o.id",
        PurchaseOrder.class
    ).getResultList();

    return orders.stream()
        .map(o -> new OrderSummary(
            o.getId(),
            o.getCustomer().getName(),
            o.getItems().size()
        ))
        .toList();
}
~~~

With 30 orders, 30 distinct customers, and 4 items/order, without batching/caching this can issue ~61 SELECTs.

### 23.2. Optimized Version When Only Summaries Are Needed

~~~java
@Transactional(readOnly = true)
public List<OrderSummary> listBetter() {
    return entityManager.createQuery(
        """
        select new com.example.order.OrderSummary(
            o.id, c.name, count(i.id)
        )
        from PurchaseOrder o
        join o.customer c
        left join o.items i
        group by o.id, c.name
        order by o.id
        """,
        OrderSummary.class
    ).getResultList();
}
~~~

Under matching mappings/schema/DB, this retrieves all required information in one aggregate query without initializing individual Customer proxies or Items collections in Java.

**Do not count queries alone:** on massive `order_items` tables, `GROUP BY` can incur heavy sorting/hashing. Check `EXPLAIN ANALYZE`, indexes, row counts, and page sizes.

### 23.3. Optimized Version When Items Are Needed Too

If a list of Item DTOs per Order is required:
- Paginate root orders first.
- Fetch Customers to-one.
- Query Items by the page's order IDs.
- Group Items in memory by `orderId`.
- Return DTOs rather than entities with lazy graphs.

Model:

~~~text
Query 1: page 30 orders + customers
         |
         v
Query 2: all items for order IDs 1..30
         |
         v
Map<OrderId, List<ItemDTO>>
         |
         v
30 OrderDetails DTOs, no lazy SQL in serializer
~~~

### 23.4. Before/After Comparison Table

| Criterion | Old approach | New approach |
|---|---|---|
| Root SELECT | One query | One query/projection |
| Customer fetch | Up to N SELECTs | JOIN/projection per use case |
| Item count fetch | Up to N SELECTs | `GROUP BY` aggregate |
| Managed entities | N orders, up to N customers + items | Potentially DTOs only |
| SQL in serializer | Possible if returning entity/OSIV | None for materialized DTOs |
| Query count scales with N | Possible | Designed to avoid linear growth |
| DB result volume | Many round-trips | Potentially more join rows; must measure |
| Correctness | Depends on lazy scope | Depends on `GROUP BY`/DTO mapping |
| Performance validation | SQL traces | SQL traces + DB plan + latency |

Never claim "cut from 61 down to 1" without verifying empirically on your actual mappings and database. This table analyzes possibilities, not benchmark outcomes.
+
## 24. Additional Production Observations

### 24.1. Count Queries per Endpoint, Not Just Globally

A global dashboard of JDBC statements/second cannot answer "which endpoint causes N+1?" Correlate query counts with:
- Endpoint/route or scheduled job.
- Trace/request ID.
- Transaction/Session boundary.
- SQL fingerprint.
- Returned row count.
- Total JDBC time and p95/p99 latency.

If one request runs 100 queries while the whole app runs 10,000 queries/second, aggregate metrics hide it. Request-level traces expose "100 SELECTs to `customers` inside one call path."

### 24.2. Query Counts Must Accompany Database Metrics

Repeated SQL statements are not always the sole bottleneck. Also inspect:
- PostgreSQL `pg_stat_statements`/slow query telemetry where available.
- MySQL Performance Schema / slow query log where applicable.
- SQL Server Query Store or DMVs.
- DB CPU, I/O, cache hits, locks, and waits.
- Connection pool wait / hold times.
- Network latency and payload size.
- JVM heap/GC and managed entity counts.
- Query execution plans and index usage.

These tools have specific privileges, overhead, and version configs. Avoid enabling heavy per-statement tracing on high-volume production traffic without evaluating cost.

### 24.3. SQL Comments to Link Queries to Use Cases

Hibernate/JPA supports query comments depending on version—e.g., Hibernate's Query API attaches comments to generated SQL:

~~~java
Session session = entityManager.unwrap(Session.class);

List<PurchaseOrder> orders =
    session.createSelectionQuery(
        "from PurchaseOrder o order by o.id",
        PurchaseOrder.class
    )
    .setComment("catalog-order-list")
    .getResultList();
~~~

When SQL comments are enabled appropriately, the comment appears in generated SQL, aiding use-case attribution.

Never put full request IDs, emails, tokens, or unvalidated user input in SQL comments. Per-request varying comments can fragment SQL fingerprints, statement caches, and DB query digests depending on driver and DB.

### 24.4. Avoid Measuring Query Counts at the Wrong Scope

One request may use:
- Hibernate's JPA DataSource.
- `JdbcTemplate` on a second DataSource.
- REST/gRPC calls to another service running its own SQL.
- Read-replica vs primary routing.
- Post-commit background events.

`SessionFactory` Statistics cover only their own provider/factory and **cannot count SQL from every service or DB connection**.

For end-to-end profiles, combine distributed tracing + JDBC metrics + server metrics. In isolated Hibernate module tests, instrumenting the target DataSource alone may suffice.

### 24.5. Set Context-Aware Alert Thresholds

A dashboard can track:
- p95 SQL count per request per route.
- p95 cumulative JDBC time.
- Distribution of repeated SQL fingerprints.
- Flushes per session.
- Entity/collection fetch counts.
- `LazyInitializationException` occurrences.
- Connection pool waits.
- DB queries executed during JSON serialization.

Appropriate thresholds differ between a report exporting 10,000 rows and a single-order read API. Tie alerts to user impact and baselines rather than firing on minor query count bumps.

## 25. Common Errors and Misconceptions Table

| Symptom | Possible cause | Check / resolution |
|---|---|---|
| UPDATE appears before COUNT query | Hibernate `AUTO` flushes pending changes | Find prior managed mutations; check query spaces |
| UPDATE does not appear right after setter | Dirty checking waits for flush | Separate Java state, flush, and commit |
| `flush()` runs yet other tx doesn't see update | Uncommitted; isolation | Check transaction boundaries/snapshots |
| `saveAndFlush` in loop is slow | Flushes per entity, hurts JDBC batching | Batch operations; flush at intentional boundaries |
| Query in loop emits N `COUNT` statements | Repository count/exists in iteration | `GROUP BY`/`IN` aggregate query |
| 1 root SELECT + N Customer SELECTs | Lazy to-one or eager secondary selects | Fetch join, `EntityGraph`, DTO projection |
| 1 root SELECT + N Item SELECTs | Lazy collection | Batch fetch, subselect, query items by IDs |
| Switched to `EAGER`, SELECTs still high | JPQL fetch plan / secondary selects | Query-specific fetch plan, inspect SQL logs |
| One `JOIN FETCH` returns huge rows | To-many row multiplication | Projection / two-step page / batch fetching |
| Pagination over collection fetch warns | To-many `JOIN FETCH` with limit | Page IDs first, then load children |
| `MultipleBagFetchException` | Fetching multiple bag collections at once | Split queries/fetch strategies or fix mappings |
| Debugger inspecting entity fires SQL | Watch/`toString`/`equals` touches lazy fields | Inspect scalars; avoid deep getters |
| JSON serialization runs SQL | OSIV, entity returned directly | Map to DTO in service; fetch required data |
| `LazyInitializationException` | Unloaded proxy/collection outside Session | Fetch plan/DTO in tx; avoid global `EAGER` |
| `Hibernate.initialize` in loop didn't help | Still initializes one collection per iteration | Batch fetch or set-based load |
| Fast locally, N+1 in production | Small N, warm cache, low-latency DB | Test representative data, cold cache, realistic RTT |
| Hibernate statistics query count ≠ JDBC log | Counters measure different layers | Use JDBC instrumentation for statement counts |
| Statistics fluctuate due to other tests | `SessionFactory`-wide counters | Isolate tests / measure per request |
| SQL logger prints many UPDATEs despite JDBC batch | Logical SQL executions differ from driver batches | Measure `executeBatch()` |
| SQL log empty yet `JdbcTemplate` runs SQL | Logger only covers Hibernate | Instrument DataSource or Spring JDBC |
| Repeated query shape hides bound IDs | Prepared statements | Fingerprints + safe bind metadata in tests |
| Slow endpoint has zero slow SQL | N fast queries summing up | Count per request and sum JDBC time |
| `@Transactional(readOnly=true)` still repeats SELECTs | Read-only does not fix fetch plans | DTOs/joins/batch fetch |
| `MANUAL` "cleaned" SQL logs yet lost updates | Flush mode altered write behavior | Restore `AUTO` / fix use-case transactions |
| `clear()` dropped changes | Cleared before flush | Flush pending changes when needed; avoid careless clear |
| Cached entity already loaded hid N+1 in test | Warm L1/L2 | Separate fixture setup, fresh context / cold cache |
| 30 orders emitted only 1 Customer SELECT | Multiple orders share one Customer | Test with distinct customer IDs |
| Eager graph spikes heap | Over-fetching / large results | Narrow projections, paginate / two-step query |
| Right query result yet request is slow | Locks / DB execution / row volume | `EXPLAIN` / DB waits / cumulative timings |
| Lazy proxy passed into async job | Wrong Session/thread scope | Pass IDs/DTOs; open tx in worker |
| Auto-flush blamed on reader | Prior writer mutated managed entity in same context | Trace whole unit of work, not just query method |

## 26. Hands-On Exercises

### Exercise 1 — Flush or Commit?

~~~java
order.markProcessing();
entityManager.flush();
throw new IllegalStateException("rollback");
~~~

**Question:** Since `flush` sent the UPDATE, is the row definitely committed?

**Answer:** No. Flush sends pending SQL inside the transaction; the exception can roll the transaction back.

### Exercise 2 — Auto-Flush Before Query

Managed Order#42 changes status to `PROCESSING`, then JPQL `COUNT` over `PurchaseOrder` runs in `AUTO` mode.

**Question:** Why does an UPDATE appear before `COUNT`?

**Answer:** The query touches a table/entity with pending changes; the provider flushes so the query sees updated state per `AUTO` semantics.

### Exercise 3 — Unrelated Query

After mutating `PurchaseOrder`, the service queries `Customer` independently.

**Question:** Must Hibernate `AUTO` flush before every SELECT?

**Answer:** No. For unrelated query spaces, Hibernate may defer flush; exact behavior depends on API/path/version.

### Exercise 4 — Counting Flushes via SQL UPDATE Count

One request has 4 flush events yet only 1 UPDATE.

**Question:** Is this contradictory?

**Answer:** No. Flushes can inspect the context without finding dirty SQL to emit. `getFlushCount()` does not equal UPDATE count.

### Exercise 5 — Customer N+1

A query fetches 50 orders with 50 distinct Customers. A loop calls `getCustomer().getName()`.

**Question:** How many SELECTs can run without caching/batch fetching?

**Answer:** Up to roughly 1 root + 50 customer = 51 SELECTs, though actual counts depend on mappings and caching.

### Exercise 6 — Orders Sharing a Customer

All 50 orders reference the same Customer#1 inside one persistence context.

**Question:** Will 50 Customer SELECTs definitely run?

**Answer:** No. The identity map reuses the Customer, which is why such datasets miss N+1.

### Exercise 7 — COUNT in Loop

~~~java
for (PurchaseOrder o : orders) {
    itemRepository.countByOrderId(o.getId());
}
~~~

**Question:** Is this lazy loading?

**Answer:** Not necessarily. These are N explicit repository queries, even with no association traversed. Replace with an aggregate query over the ID list.

### Exercise 8 — Is EAGER Enough?

A developer switches `@ManyToOne` to `EAGER`.

**Question:** Will the root query definitely emit only one SQL statement?

**Answer:** No. `EAGER` can issue secondary selects and forces unrelated queries to load extra data. Use per-use-case fetch plans.

### Exercise 9 — To-One Fetch Join

**Question:** Which HQL loads Orders with Customers so looping avoids lazy-loading Customers?

**Answer:**

~~~java
"select o from PurchaseOrder o join fetch o.customer"
~~~

### Exercise 10 — Collection Fetch Join and Pagination

A query combines `left join fetch o.items` with `setMaxResults(20)`.

**Question:** What is the risk?

**Answer:** Row multiplication and in-memory pagination/warnings/exceptions depending on provider config. Page parent IDs first, then query items for the page.

### Exercise 11 — Multiple Bag Collections

An entity has two `List` bag collections, and a query fetch-joins both.

**Question:** Which error can occur?

**Answer:** `MultipleBagFetchException` in Hibernate when simultaneously fetch-joining unsupported bag mappings. Split queries or change fetch strategy/mappings to match true semantics.

### Exercise 12 — DTO Projection

An endpoint needs only `OrderId`, `CustomerName`, and `ItemCount`.

**Question:** Do you need to load `order.getItems()`?

**Answer:** No. Use a DTO constructor projection with JOIN/`GROUP BY` or a separate aggregate query.

### Exercise 13 — BatchSize

`hibernate.default_batch_fetch_size=16`.

**Question:** Does this control JDBC UPDATE batching or lazy SELECT fetching?

**Answer:** Lazy SELECT fetching. `hibernate.jdbc.batch_size` is the separate setting for JDBC DML batching.

### Exercise 14 — SUBSELECT

**Question:** `@Fetch(FetchMode.SUBSELECT)` can cut N collection SELECTs, yet what side effect can it have?

**Answer:** It can load more collections than the caller needs, inflating row counts and memory; test against real parent queries and pagination.

### Exercise 15 — isInitialized

~~~java
Hibernate.isInitialized(order.getItems());
~~~

**Question:** Does this intentionally initialize the collection?

**Answer:** No. It checks initialization state. `Hibernate.initialize(...)` performs active initialization.

### Exercise 16 — toString

An entity's `toString()` traverses `items` and `customer`.

**Question:** Can calling `log.debug` change SQL workload?

**Answer:** Yes. The logger may invoke `toString`, triggering lazy loading; log scalar IDs/statuses rather than whole graphs.

### Exercise 17 — OSIV

OSIV is enabled; a read-only service returns entities and Jackson lazy-loads items.

**Question:** Do serializer SELECTs always run inside the service transaction?

**Answer:** No. The Session/context stays open after the service transaction closes; SQL can run in the web layer.

### Exercise 18 — `LazyInitializationException`

**Question:** What fix should be preferred over global `EAGER`?

**Answer:** Query/fetch all needed data inside the transaction and map to DTOs; never rely on proxies after context closure.

### Exercise 19 — Stats Scope

Under production traffic, a developer computes a delta of `Statistics.getQueryExecutionCount()` around one request.

**Question:** Does that delta belong exclusively to that request?

**Answer:** No. Statistics are `SessionFactory`-scoped, so concurrent traffic pollutes the delta. Use request-scoped JDBC tracing/proxies.

### Exercise 20 — SQL Logging and Batching

Hibernate SQL logger prints 100 INSERT lines of the same shape.

**Question:** Did the driver definitely send 100 network round-trips?

**Answer:** No. JDBC batching/rewrites may group executions. Measure `addBatch`/`executeBatch` and DB metrics.

### Exercise 21 — Test Missing N+1

A test creates orders and queries them in the same `EntityManager`, where all Customers are already managed.

**Question:** What should be changed?

**Answer:** Separate fixture setup, flush/clear or use a fresh transaction/context, control cache state, and use distinct customer IDs.

### Exercise 22 — Read-Only and Writes

A `@Transactional(readOnly=true)` method mutates a managed status, yet no UPDATE appears.

**Question:** Should you conclude Hibernate lost data?

**Answer:** First inspect read-only/flush mode settings. Write use cases must use proper writable transactions; never rely on dirty checking under read-only optimizations.

### Exercise 23 — `@Modifying(clearAutomatically)`

A Spring Data repository runs a bulk UPDATE with `clearAutomatically=true`.

**Question:** How can this affect the caller?

**Answer:** Clearing detaches all managed entities in the context; if the caller holds pending changes or Java references, explicit flush/context rules are required.

### Exercise 24 — Fewer Queries Yet Still Slow

After cutting from 51 SELECTs to 1 `JOIN FETCH`, the endpoint remains slow because the JOIN returns 250,000 rows.

**Question:** What is the next step?

**Answer:** Inspect the execution plan, result volume, pagination, indexes, and memory. Consider projections, two-step pagination, or aggregates instead of minimizing SQL count alone.

### Exercise 25 — Loop Query Causing Both N+1 and Auto-Flush

A loop updates Order status and runs `COUNT` orders in every iteration.

**Question:** Which two issues occur?

**Answer:** N `COUNT` calls (query-in-loop) and repeated auto-flushes before overlapping queries; batch state changes and run the aggregate once per business semantics.

### Exercise 26 — Which Metric to Monitor?

**Question:** Does measuring `getEntityLoadCount()` alone distinguish root SELECTs from lazy loads?

**Answer:** No. Combine entity/collection fetch counters, SQL/JDBC statement counts, fingerprints, request traces, and timings.

### Exercise 27 — Transaction/Session and `@Async`

An async worker uses a Hibernate proxy from the original request transaction.

**Question:** Why is this dangerous?

**Answer:** Hibernate `Session` is not thread-safe and transaction context does not transfer automatically across threads; pass IDs/DTOs and open a fresh transaction in the worker.

### Exercise 28 — Designing Scale Tests

Growing orders from N=10 to N=100 increases SQL count nearly 10x.

**Question:** Is N+1 guaranteed?

**Answer:** It is a strong signal if the same SQL fingerprints repeat by ID, though you should still inspect root pagination, query design, caches, and repository calls to pinpoint the exact source.

## 27. Summary

### 27.1. Never Conflate These Three Causes

| Issue | Prominent signal | Diagnostic mindset |
|---|---|---|
| **Unexpected flush** | UPDATE/INSERT/DELETE appears before queries or many flushes | Identify dirty state, flush mode, query spaces, transaction boundaries |
| **Query in loop / N+1** | N SELECT/`COUNT`/`EXISTS` of same shape across N entities | Set-based queries, fetch plans, projections, batch fetching |
| **Lazy loading** | Getters/serializers trigger SELECTs or `LazyInitializationException` | Materialize needed data inside Session; return DTOs, control OSIV |

### 27.2. Essential Rules

1. Calling a setter on a managed entity does not necessarily emit an immediate UPDATE: Hibernate uses write-behind and dirty checking.
2. `flush` differs from `commit`. Auto-flush before an overlapping JPQL/HQL query may be completely right to preserve consistency.
3. Never change flush modes to hide SQL logs without understanding required consistency.
4. N+1 comes not only from `LAZY`: repository calls in loops and `EAGER` secondary SELECTs are common culprits.
5. Global `FetchType.EAGER` is not a cure for N+1.
6. Fetch joins, `EntityGraph`, batch fetching, and projections all carry trade-offs in row counts, memory, pagination, and portability.
7. Loggers, debuggers, `toString`, and JSON serializers can be where lazy loading actually occurs.
8. `LazyInitializationException` reports that required data was not initialized before the Session/context closed.
9. Hibernate Statistics, SQL loggers, `StatementInspector`, and JDBC proxies inspect **different layers**; never equate one layer's counters with another's.
10. Performance conclusions require query counts **plus** cumulative DB time, row volume, end-to-end latency, and integration tests on representative datasets.

### 27.3. Workflow to Remember

~~~text
1. Identify slow use case / wrong SQL timing
              |
              v
2. Correlate request -> SQL fingerprints / counts / timings
              |
              v
3. Classify: AUTO FLUSH / N+1 / LAZY / SLOW QUERY
              |
              v
4. Locate Java caller + transaction/fetch scope
              |
              v
5. Apply small, root-cause-aligned change
              |
              v
6. Integration tests + cold/warm + DB execution metrics
              |
              v
7. Enforce appropriate query budget / regression guard
~~~

A sharp diagnostic question to keep in mind:

> "When does this data actually need to be loaded and synchronized, via **which code path**, and do we have **SQL/transaction evidence** backing that hypothesis?"

## Official Documentation

- [Hibernate ORM Documentation](https://docs.hibernate.org/orm/) — select the User Guide/Javadocs matching your project version.
- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html) — flushing, batch fetching, fetching strategies, statistics, query plans.
- [Hibernate ORM 6.6 Introduction](https://docs.hibernate.org/orm/6.6/introduction/html_single/) — Sessions, fetching, and persistence context.
- [Hibernate ORM 6.6 FlushMode Javadoc](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/FlushMode.html) — `AUTO`, `COMMIT`, `ALWAYS`, `MANUAL`.
- [Hibernate ORM 6.6 Hibernate class Javadoc](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/Hibernate.html) — `isInitialized`/`initialize`.
- [Hibernate ORM 6.6 Statistics Javadoc](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/stat/Statistics.html) — counters and measurement semantics.
- [Hibernate ORM 6.6 StatementInspector Javadoc](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/resource/jdbc/spi/StatementInspector.html) — SQL inspection.
- [Hibernate ORM 6.6 @BatchSize Javadoc](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/BatchSize.html) — Hibernate batch fetching.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — `EntityManager`, fetch types, flush modes, entity graphs.
- [Spring Framework — Declarative Transactions](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html) — transaction boundaries and proxies.
- [Spring Data JPA Reference](https://docs.spring.io/spring-data/jpa/reference/) — repositories, projections, entity graphs, modifying queries.
- [Spring Boot Data SQL / JPA](https://docs.spring.io/spring-boot/reference/data/sql.html#data.sql.jpa-and-spring-data) — JPA integration and OSIV.
- [PostgreSQL EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html) — reading execution plans and row estimates.

> Examples and logs in this lesson serve as instructional models for Hibernate ORM 6.x, Jakarta Persistence, and Spring. Flush/fetch behavior, logger categories, statistics, and SQL generation depend on Hibernate version, caching, JDBC driver, database dialect, query shape, and transaction scope. Verify every performance hypothesis on your actual stack and dataset; fewer SQL statements does not automatically mean faster or more accurate queries.
