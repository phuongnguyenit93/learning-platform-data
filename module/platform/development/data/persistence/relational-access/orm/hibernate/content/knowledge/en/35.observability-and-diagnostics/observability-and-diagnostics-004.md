# Statement Counts, Row Counts, Query Time, and Connection Wait Time in Hibernate

An endpoint reading 20 orders can take 1.2 seconds. From that fact alone, a development team cannot conclude "Hibernate is slow." Any of several scenarios could be happening:

- Hibernate is issuing **201 SELECT statements** due to N+1 queries.
- There is only one SELECT, yet the JOIN produces **150,000 JDBC rows** to assemble 20 root entities.
- The SQL runs in 15 ms inside the database, yet the application spends 700 ms reading the `ResultSet`, hydrating entities, and serializing JSON.
- The SQL runs fast, yet the request has to **wait 800 ms to acquire a connection** from HikariCP.
- Hibernate groups 500 UPDATEs into JDBC batches, making execution calls, affected row counts, and round-trips diverge.
- The database scans millions of rows to return 20 rows due to a missing index, stale statistics, or an unsuitable execution plan.

To diagnose accurately, you must measure at **the right unit and the right time boundary**. This lesson focuses on four observation groups:

1. **SQL/JDBC statement count**: how many statements does the ORM prepare and execute, and is batching active?
2. **Row count**: how many elements are in the Java result, how many rows does JDBC receive, and how many rows does the database scan/process?
3. **Query duration**: from where to where is it measured—does it include execute, fetch, hydrate, and mapping?
4. **Connection wait time**: did the request have to queue at the connection pool before SQL could run?

This is a key part of the **Observability and Diagnostics** topic when developing Java applications with Hibernate, JPA, Spring Boot, a JDBC driver, and a relational database management system.

---

## 1. Do Not Call Every Number "Query Count"

First, distinguish quantities that are easily conflated.

| Quantity | Primary meaning | Example |
|---|---|---|
| Service method invocation | How many times Java calls a method | `findRecentOrders()` called once |
| HQL/JPQL execution | How many times an ORM query executes | 1 HQL can trigger many SQLs |
| Prepared statement creation | How many times Hibernate/JDBC prepares a statement | One SQL template reused multiple times |
| JDBC statement execution | How many execute/executeQuery/executeUpdate calls | 21 separate SELECTs |
| JDBC batch execution | How many `executeBatch()` calls | 1 batch holding 50 updates |
| SQL rows returned | How many rows SQL returns in the result set | JOIN returns 200 rows |
| ORM result elements | How many elements are in the Java result | `List<PurchaseOrder>` has 20 items |
| Entity load | Entity instance state loaded by Hibernate | 20 Orders + 20 Customers |
| Entity fetch | Fetch triggered to satisfy association access | May indicate N+1 |
| Connection acquisition wait | Time waiting for a connection from the pool | 480 ms |
| JDBC execute duration | Time taken by one JDBC execute call | 35 ms |
| ResultSet consumption | Time reading and processing returned data | 240 ms |
| Transaction duration | Business unit of work holding a transaction | 700 ms |
| HTTP request duration | Entire request and response | 1,200 ms |

A request with **1 HQL, 21 SQL statements, 200 DB rows, and 20 Java root objects** is entirely plausible.

### 1.1. Visualizing a Request's Path

```mermaid
flowchart TD
    A["HTTP / Service"] --> B["Hibernate HQL/Criteria"]
    B --> C["SQL generation / flush plan"]
    C --> D["JDBC Connection acquisition"]
    D --> E["Connection pool / Driver"]
    E --> F["SQL execution on database"]
    F --> G["JDBC ResultSet: fetch rows"]
    G --> H["Hibernate hydrate entities/DTO"]
    H --> I["Service mapping"]
    I --> J["JSON serialization / response"]
```

Measurements sit at different points along this path. Using a metric at H to draw conclusions about E, or taking HTTP time at J as database time at F, easily leads to misdiagnosis.

### 1.2. Three Questions to Answer Before Optimizing

- **Are there too many SQL statements?** If yes, check lazy loading, N+1, overly frequent flushes, and batching.
- **Is each SQL statement too heavy?** If yes, inspect query plans, rows scanned/returned, indexes, and join cardinality.
- **Is SQL light yet the request is still slow?** If yes, inspect connection-pool wait, hydration/mapping, JSON, remote I/O, thread contention, and queueing.

Do not start by enlarging the connection pool or turning on caching before knowing where the request spends its time.

## 2. Consistent Example: The Order Screen

Suppose the model:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    private String code;
    private Instant createdAt;
    private BigDecimal totalAmount;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();
}

@Entity
public class Customer {
    @Id
    private Long id;
    private String displayName;
}

@Entity
public class OrderLine {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private PurchaseOrder order;

    private String sku;
    private int quantity;
}
```

A query:

```java
List<PurchaseOrder> orders =
    entityManager.createQuery(
        """
        select o
        from PurchaseOrder o
        where o.status = :status
        order by o.createdAt desc, o.id desc
        """,
        PurchaseOrder.class
    )
    .setParameter("status", OrderStatus.CONFIRMED)
    .setMaxResults(20)
    .getResultList();
```

When the query returns, `orders.size()` equals 20. Yet if subsequent code runs:

```java
for (PurchaseOrder order : orders) {
    System.out.println(
        order.getCustomer().getDisplayName()
    );
}
```

Hibernate may load up to 20 distinct Customers with separate SELECTs if they are not already fetched/cached.

If it continues:

```java
for (PurchaseOrder order : orders) {
    for (OrderLine line : order.getLines()) {
        System.out.println(line.getSku());
    }
}
```

up to 20 more collection SELECTs may appear.

**One `getResultList()` call does not mean the entire service emits only one SQL statement.**

## 3. Observation Tools: Each Layer Answers a Different Question

| Layer | Tool | Sees best | Limitations |
|---|---|---|---|
| Hibernate ORM | `Statistics`/query statistics | ORM operations, entity loads/fetches, HQL executions | Does not replace JDBC wire counts or DB execution plans |
| Hibernate SQL logger | `org.hibernate.SQL` | SQL templates emitted by ORM | Does not prove actual rows/latency |
| Hibernate bind logger | `org.hibernate.orm.jdbc.bind` | Bound parameters | Data exposure risk; very large log volume |
| `StatementInspector` | Hibernate SPI | SQL text prior to preparation | No direct execution duration or row count |
| JDBC instrumentation | datasource-proxy, P6Spy, or tracing wrapper | Execute/`executeBatch`, bound params, and JDBC timings | Has overhead; ResultSet/fetch may need separate instrumentation |
| HikariCP metrics | Micrometer/JMX | Active/idle/pending connections, acquire, usage, timeout | Does not identify which SQL query is slow |
| HTTP/application tracing | Micrometer Observation, OpenTelemetry | Request/service/JDBC spans, correlation | Requires propagation and sampling |
| Database | `EXPLAIN`, query statistics, slow-query tools | Rows scanned, plan, index/lock/CPU/IO | DB-specific, server-scoped metrics |
| OS/network/pool | Thread dumps, pool diagnostics | Waiting threads, socket/queue pressure | Must be correlated with traces/timestamps |

A useful dashboard links **request → service → JDBC span → DB query fingerprint** instead of displaying disconnected numbers.

## 4. Enabling Hibernate Statistics

Hibernate provides `SessionFactory`-scoped `org.hibernate.stat.Statistics`. To enable:

```properties
hibernate.generate_statistics=true
```

In Spring Boot:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
```

Reading statistics:

```java
import jakarta.persistence.EntityManagerFactory;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics statistics =
    sessionFactory.getStatistics();

long prepared = statistics.getPrepareStatementCount();
long hqlExecutions = statistics.getQueryExecutionCount();
long entityLoads = statistics.getEntityLoadCount();
long entityFetches = statistics.getEntityFetchCount();
long collectionFetches = statistics.getCollectionFetchCount();
long connections = statistics.getConnectCount();
```

### 4.1. Statistics Are Not Enabled by Default in All Configurations

Collecting statistics incurs additional overhead and can accumulate per-query/region metadata. It is typically enabled in development, integration tests, or in production under clear monitoring/overhead policies.

Never assume all metrics are accurate when `generate_statistics=false` or when the provider disables certain counters.

### 4.2. Statistics Are Scoped to SessionFactory, Not One HTTP Request

`getPrepareStatementCount()` is a counter of Hibernate activity across the `SessionFactory` since reset/startup, **not** the SQL count of the currently executing request alone.

With 100 concurrent requests, reading counters before/after one request can include SQL from other requests.

Therefore:

- In isolated unit/integration tests: use before/after deltas to reason.
- In production: use request-tagged metrics/tracing or context-aware JDBC spans.
- Never call `statistics.clear()` from a production request, as it resets counters for the entire application.
- Be careful when multiple persistence units create multiple `SessionFactory` instances.

### 4.3. A Simple Delta Measurement in Tests

```java
Statistics stats = entityManagerFactory
    .unwrap(SessionFactory.class)
    .getStatistics();

long beforePrepared =
    stats.getPrepareStatementCount();

long beforeLoads =
    stats.getEntityLoadCount();

List<OrderSummary> result =
    queryService.findRecentSummaries();

long preparedDelta =
    stats.getPrepareStatementCount() - beforePrepared;

long loadDelta =
    stats.getEntityLoadCount() - beforeLoads;

System.out.println("Prepared delta = " + preparedDelta);
System.out.println("Entity load delta = " + loadDelta);
```

This is a technical observation technique in an **isolated test environment**. Do not use it as a precise request profiler when multiple threads share the `SessionFactory`.

## 5. Interpreting Each Hibernate Statistics Counter Accurately

### 5.1. `getPrepareStatementCount()`

```java
long count = stats.getPrepareStatementCount();
```

Reports how many times Hibernate **prepared JDBC statements** per its instrumentation. It **does not always equal how many times the driver sent SQL over the wire**, nor is it the number of written rows.

With JDBC batching, one prepared SQL template can receive multiple bind sets followed by one or more `executeBatch()` calls.

With query plan reuse, one HQL text can be compiled/cached yet executed multiple times. Statement preparation and HQL parsing are two different steps.

### 5.2. `getQueryExecutionCount()`

```java
long count = stats.getQueryExecutionCount();
```

Counts query executions per Hibernate statistics rules. Do not equate it with **all emitted SQL SELECT/UPDATE statements**: lazy entity fetches, internal loader queries, and secondary selects are not necessarily counted the same way as explicit HQL queries.

To count SQL executions accurately at the JDBC layer, use JDBC-layer instrumentation or tracing.

### 5.3. `getEntityLoadCount()`

```java
long loads = stats.getEntityLoadCount();
```

This is the count of entity loads per Hibernate statistics definitions. It is not synonymous with **SQL row count**. A JOIN can return 200 rows while initializing only 20 distinct root orders and 20 customers. Repeatedly accessing an entity already in first-level cache also does not reload it from the DB.

### 5.4. `getEntityFetchCount()`

```java
long fetches = stats.getEntityFetchCount();
```

Often helpful for spotting fetches triggered by associations. Still verify against JDBC logs: a fetch may be optimized with batching, and not every entity load is a separate fetch.

### 5.5. `getCollectionFetchCount()`

```java
long count = stats.getCollectionFetchCount();
```

Helps detect repeated collection-loading patterns. If a service returns 50 orders and lazily accesses each `order.lines`, this counter can rise substantially.

However, `@BatchSize`, subselect fetching, collection caching, and the persistence context can make SQL execution count differ from initialized collection count. Use metrics together rather than concluding "collection fetch count = SQL SELECT count" in every case.

### 5.6. `getConnectCount()`

```java
long count = stats.getConnectCount();
```

This is the count of connection acquisition events recorded by Hibernate statistics per the Hibernate release's semantics—**not connection pool size and not the number of new TCP sockets opened to the database**.

With HikariCP, the application can borrow the same physical connection repeatedly. `getConnectCount()` does not reveal **how many milliseconds were spent waiting** before obtaining the connection.

### 5.7. Entity Insert/Update/Delete Counters

```java
long inserts = stats.getEntityInsertCount();
long updates = stats.getEntityUpdateCount();
long deletes = stats.getEntityDeleteCount();
```

These counters measure ORM entity operations per Hibernate semantics. One entity update can generate multiple SQL statements with secondary tables or joined inheritance. An HQL bulk update can affect many rows without dirty-checking individual managed entities or incrementing these counters like entity-by-entity updates.

## 6. `QueryStatistics`: Duration and Result Count for an HQL Query

Hibernate provides `org.hibernate.stat.QueryStatistics` to observe a query text/key as recorded by Hibernate.

Example:

```java
String hql = """
    select o
    from PurchaseOrder o
    where o.status = :status
    order by o.createdAt desc
    """;

QueryStatistics qs = stats.getQueryStatistics(hql);

long executions = qs.getExecutionCount();
long resultRows = qs.getExecutionRowCount();
long maxMillis = qs.getExecutionMaxTime();
long avgMillis = qs.getExecutionAvgTime();
```

General meaning:

- `getExecutionCount()`: number of query executions per statistics.
- `getExecutionRowCount()`: result row count computed per **Hibernate's query statistics mechanism**.
- `getExecutionMaxTime()` / `getExecutionAvgTime()`: query execution timing per Hibernate, typically expressed in milliseconds on these APIs.

**Do not infer that `getExecutionRowCount()` is the number of physical DB rows scanned or bytes returned over the network.** With fetch joins, deduplication, projections, batching, and fetch/result processing, Hibernate-level figures can differ from JDBC rows or DB scanned rows.

### 6.1. Query Keys Must Match

`stats.getQueryStatistics(hql)` requires the exact key/query text stored by Hibernate statistics. The same query with different whitespace/naming can appear under a distinct entry depending on version. Native queries, named queries, and Criteria can also key statistics differently.

Never build dashboards with a metric tag holding **full SQL text containing literals**, as cardinality grows unboundedly and risks leaking sensitive information.

### 6.2. Common Reasoning Errors

Example:

```text
getQueryExecutionCount() = 1
getEntityFetchCount()     = 50
getPrepareStatementCount() = 51
```

This suggests **one root query and many lazy fetches**, not that Hibernate ran only one SQL statement.

Conversely:

```text
getQueryExecutionCount() = 1
getPrepareStatementCount() = 1
```

still does not prove the database scanned only one row or that the query is fast.

### 6.3. Query Plan Cache Differs from Query Result Cache

Hibernate can cache HQL parsing/query plans. That does not mean query results were cached or no JDBC SQL ran.

- **Query plan cache hit**: reuses query compilation/structure.
- **Query result cache hit**: can avoid re-executing a query result per cache policy.
- **First-level/L2 cache hits**: can avoid loading entities by ID.

When explaining counters, separate all three caches; a query result cache hit can lower DB statement counts while still requiring materialization or association fetches.

## 7. SQL Logging: Seeing the SQL Without Knowing Real Cost

In Hibernate 6:

```properties
logging.level.org.hibernate.SQL=DEBUG
```

When bind values must be observed:

```properties
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

A log may show:

```sql
select o.id, o.code, o.customer_id
from purchase_orders o
where o.status = ?
order by o.created_at desc
fetch first ? rows only
```

The `?` markers are bind placeholders; values may appear in the bind TRACE logger if enabled.

### 7.1. SQL Logs Lack Complete Performance Data

SQL logs fire when Hibernate generates/prepares a statement. Do not use log line counts as an exact metric for:

- JDBC execution counts.
- Batch parameter set counts.
- DB rows scanned.
- Hikari pool wait time.
- Time spent reading the entire `ResultSet`.
- Network round-trips.

One prepared SQL template can be executed multiple times with different bindings; one log line does not necessarily equal one database execution on the wire.

### 7.2. `format_sql` and `show_sql`

Hibernate provides settings such as:

```properties
hibernate.format_sql=true
hibernate.show_sql=true
```

`show_sql` can print directly to console instead of using the primary logging framework. Real applications usually prefer the `org.hibernate.SQL` logger with explicit level configuration; never enable everything indiscriminately in production.

`format_sql` improves SQL readability but does not increase performance-metric accuracy.

### 7.3. Beware of Sensitive Data

Bind TRACE and SQL logging can expose:

- Emails, phone numbers.
- Tokens and session IDs.
- Payment details.
- Tenant identifiers.
- Search terms or internal data.

Apply sampling, redaction, retention, and log access controls. Do not turn on TRACE across all of production just to investigate one slow endpoint when safer tracing tools exist.

## 8. `StatementInspector`: Useful for SQL Text, Not a JDBC Stopwatch

Hibernate provides the SPI:

```java
import org.hibernate.resource.jdbc.spi.StatementInspector;

public class SqlTaggingInspector implements StatementInspector {

    @Override
    public String inspect(String sql) {
        // Can inspect/transform SQL text prior to preparation.
        return sql;
    }
}
```

Configurable in Hibernate:

```properties
hibernate.session_factory.statement_inspector=com.example.SqlTaggingInspector
```

Depending on the framework, an inspector instance can also be registered via Hibernate properties.

### 8.1. What the Inspector Does Well

- Observing/recording **SQL shape**.
- Attaching controlled SQL comments when truly needed.
- Classifying SQL statements in tests.
- Detecting patterns as Hibernate prepares statements.

### 8.2. What the Inspector Cannot Do Alone

The `inspect(sql)` callback runs **before SQL is executed**. It does not directly know:

- How long `executeQuery()` took.
- Whether the statement failed.
- How many JDBC rows were consumed.
- Whether pool wait preceded connection acquisition.
- How many wire operations the driver batched.

Therefore, do not use `StatementInspector` as complete evidence of **JDBC executions and latency**.

### 8.3. Thread Safety

A `StatementInspector` can be shared at the `SessionFactory` level. Storing unsynchronized mutable state in the inspector can cause race conditions across requests. Use thread-safe structures for metric aggregation; never store request-specific state in shared instance fields.

## 9. JDBC Instrumentation: Where to Count Statement Executions

To measure close to actual JDBC behavior, you can use:

- A datasource proxy (e.g., `datasource-proxy`).
- P6Spy.
- JDBC/OpenTelemetry instrumentation.
- A custom `DataSource`/`Connection`/`PreparedStatement` decorator.
- Driver-specific metrics/tracing.

These tools wrap measurement around JDBC calls.

### 9.1. Illustrative JDBC Event Trace

```text
Request req-91bc
  connection acquire: 12 ms

  prepareStatement SELECT purchase_orders ...: 1
  executeQuery: 18 ms
  consume ResultSet: 20 rows, 5 ms

  prepareStatement SELECT customers WHERE id = ?: 1
  executeQuery: 3 ms
  consume ResultSet: 1 row, 1 ms

  prepareStatement SELECT order_lines WHERE order_id = ?: 1
  executeQuery: 9 ms
  consume ResultSet: 120 rows, 14 ms
```

Numbers are illustrative only and not a fixed output format of any specific library.

With an appropriate JDBC proxy, you can count:

- `executeQuery()`.
- `executeUpdate()`.
- `execute()`.
- `addBatch()`.
- `executeBatch()`.
- Bound parameter sets.
- Statement execution duration.
- Error/timeout counts.

### 9.2. Prepared SQL Template vs Execute Calls

A `PreparedStatement`:

```java
PreparedStatement ps = connection.prepareStatement(
    "update inventory set quantity = ? where id = ?"
);

ps.setInt(1, 7);
ps.setLong(2, 101L);
ps.executeUpdate();

ps.setInt(1, 8);
ps.setLong(2, 102L);
ps.executeUpdate();
```

You can prepare a statement once yet execute it twice. A "SQL templates prepared" counter does not replace "SQL executions."

### 9.3. JDBC Batching

```java
for (InventoryChange change : changes) {
    ps.setInt(1, change.quantity());
    ps.setLong(2, change.id());
    ps.addBatch();
}
ps.executeBatch();
```

Suppose `changes.size()=50`:

- 1 prepared statement object.
- 50 parameter sets.
- 1 `executeBatch()` call.
- Possibly 50 logical UPDATE operations.
- The driver may optimize protocol frames; actual network round-trips depend on the driver.

This is why a separate **batch size histogram** is needed rather than just an "SQL count."

### 9.4. Proxy Overhead

A JDBC proxy can add allocation and latency overhead, especially when intercepting every bind/ResultSet call. In production, prefer low-cardinality metrics, sampled logs/traces, and evaluate overhead before enabling broadly.

## 10. Counting Rows: At Least Four Distinct Concepts

A query can:

1. **Scan** many rows/pages inside the DB.
2. **Return** a number of rows over SQL/JDBC `ResultSet`.
3. **Materialize** entity/DTO objects in Hibernate.
4. **Return** a Java element count differing from raw rows due to deduplication/aggregation.

Example:

```sql
SELECT o.id, o.code, l.id, l.sku
FROM purchase_orders o
LEFT JOIN order_lines l ON l.order_id = o.id
WHERE o.id IN (10, 20, 30);
```

Suppose:

```text
Order 10: 2 lines
Order 20: 4 lines
Order 30: 1 line
```

The JDBC `ResultSet` can have **7 rows**. Hibernate returns a `List<PurchaseOrder>` with **3 root entities** when using an appropriate collection fetch join. In addition, 7 `OrderLine` entities are materialized.

```text
DB scanned rows: depends on query plan
JDBC returned rows: 7
Java root list size: 3
Entity instances: 3 Orders + 7 Lines
```

**Never treat `list.size()` as the number of rows the database read or scanned.**

### 10.1. Rows Examined/Scanned

The database optimizer may traverse many index/heap/partition rows before filtering down to a small result set. "Rows examined" is usually observed accurately only via database execution plans, runtime metrics, or engine-specific monitoring.

A `LIMIT 20` query **does not guarantee the DB examined only 20 rows**.

### 10.2. Rows Returned Over JDBC

A JDBC `ResultSet` can be consumed incrementally, and the driver can fetch rows from the server in blocks. A proxy counting successful `ResultSet.next()` calls measures **rows consumed by the application**, not necessarily total rows prepared by the server if the application stops reading early.

When Hibernate uses streaming/scrolling, some rows may not yet be fetched to the JVM when the method returns the cursor.

### 10.3. ORM Result Count

`getResultList().size()` reports Java list length. `distinct`/root deduplication in Hibernate can make it differ from SQL row count. DTO projections with JOINs can also produce duplicate tuples unless cardinality is handled.

### 10.4. Rows Affected by UPDATE/DELETE

JDBC `executeUpdate()` typically returns an update count per driver semantics. Bulk HQL:

```java
int affected = entityManager.createQuery(
    """
    update PurchaseOrder o
    set o.status = :newStatus
    where o.status = :oldStatus
    """
)
.setParameter("newStatus", OrderStatus.ARCHIVED)
.setParameter("oldStatus", OrderStatus.DONE)
.executeUpdate();
```

The `affected` value must be interpreted per HQL/JPA provider semantics. With multi-table entity inheritance, one bulk operation may emit multiple SQL statements; Hibernate may report **entity instances affected** rather than total physical table rows updated.

Do not use the `executeUpdate()` count to infer "the database ran exactly one SQL statement" or "every listener/auditing hook ran per row."

## 11. `JOIN FETCH`: Fewer SQL Statements, More Rows

Suppose 20 orders, each with 30 lines.

### 11.1. Without Fetch Join

```text
Query orders: 1 SELECT, 20 rows
Lazy lines: 20 SELECTs, each SELECT 30 rows
Total SQL SELECTs: 21
Total raw returned rows: ~620
```

Illustrative numbers ignore caching/batching and other metadata.

### 11.2. One Collection Fetch Join

```java
select o
from PurchaseOrder o
left join fetch o.lines
where o.id in :ids
```

There may be only **1 SELECT**, yet SQL returns around **600 joined rows** repeating Order columns on every row.

The Java result contains 20 root objects; Hibernate 6 automatically deduplicates root duplicates from collection fetch joins in the Java result list.

### 11.3. Two Collection Fetch Joins

Suppose each order has 30 lines and 15 payments. Joining both collections can produce:

```text
20 orders × 30 lines × 15 payments
= 9,000 joined rows
```

Hibernate may even throw `MultipleBagFetchException` when fetching multiple bag associations simultaneously.

**Reducing SQL count from 21 to 1 does not automatically prove the query is faster.** Measure row volume, payload bytes, DB plan, and Hibernate hydration cost.

## 12. N+1 Queries: Observing via SQL Count and Fetch Counters

An endpoint:

```java
List<PurchaseOrder> orders = repository.findTop100ByOrderById();

for (PurchaseOrder order : orders) {
    System.out.println(
        order.getCustomer().getDisplayName()
    );
}
```

When 100 orders point to 100 unloaded customers:

```text
SELECT orders                     × 1
SELECT customer WHERE id = ?      × 100
----------------------------------------
Total                           101
```

Signals:

- JDBC SELECT count scales with result size.
- Hibernate `entityFetchCount` may rise.
- Request latency climbs as each SELECT adds a network round-trip.
- Each individual SQL statement may run fast enough to stay absent from slow-query logs.

### 12.1. Why Can Slow-Query Thresholds Miss N+1?

Suppose 101 queries, each taking 3 ms:

```text
101 × 3 ms = 303 ms
```

If the threshold is 100 ms per statement, not a single query is flagged "slow." Yet total DB round-trip time is already significant.

Measure **SQL count per request** and **total JDBC time**, not only statements exceeding a threshold.

### 12.2. Solutions by Use Case

- `JOIN FETCH` for to-one associations always needed on the screen.
- `@EntityGraph` to express fetch requirements.
- DTO projection to load only needed fields.
- `@BatchSize`/`hibernate.default_batch_fetch_size` for suitable lazy collections/entities.
- `FetchMode.SUBSELECT` when appropriate and measured.
- Aggregate `COUNT` if only child row counts are needed.
- Paginate root IDs first, then fetch associations in a controlled query.

After any change, **measure both SQL count and row count** to avoid trading N+1 for a row-exploding JOIN.

## 13. Optimizing Fetching Without Sacrificing Correctness

A query can look fast on tiny test datasets yet crawl for customers with millions of rows.

### 13.1. Measurements to Track

| Metric | Before | After | Target |
|---|---:|---:|---|
| SQL executions/request | 101 | 2–4 | Significant drop |
| JDBC rows consumed | 120 | 120–300 | No explosion |
| JDBC execute total | 320 ms | 60 ms | Decrease |
| Connection acquire wait | 4 ms | 3 ms | No regression |
| Hibernate entity loads | 200 | 120 | Matches fetch needs |
| Response payload | 80 KB | 80 KB | Contract unchanged |
| p95 HTTP latency | 850 ms | 230 ms | Real improvement |

Values are illustrative. Do not impose a rigid threshold like "max 3 SQL per endpoint" if the domain genuinely requires more queries.

### 13.2. Service Transactions and Serialization

If a controller returns Hibernate entities directly to Jackson with Open Session in View enabled, lazy SQL can run **after the service has returned**.

To measure the full request, instrumentation must cover serialization, not only the service method. If you want clear service SQL boundaries, map entities to DTOs before the service transaction closes and consider disabling OSIV per your architecture.

## 14. Which Interval Is "Query Time"?

An SQL statement can pass through:

```mermaid
flowchart LR
    A["Acquire connection"] --> B["Prepare/bind"]
    B --> C["JDBC execute"]
    C --> D["ResultSet fetch/next"]
    D --> E["Hibernate hydrate"]
    E --> F["DTO mapping / JSON"]
```

You can place stopwatches on:

- `T_acquire`: waiting on the pool to grant a connection.
- `T_prepare`: JDBC prepare/bind overhead.
- `T_execute`: from before to after `executeQuery()/executeUpdate()`.
- `T_fetch`: reading ResultSet/batches from the driver.
- `T_hydrate`: Hibernate instantiating objects, handling identity map and associations.
- `T_map`: service converting to DTOs.
- `T_serialize`: producing JSON/HTTP response.

A JDBC proxy timing `executeQuery()` may **omit the full ResultSet reading time**. A database execution plan measuring server-side execution **excludes client network transfer and hydration**.

### 14.1. A Conceptual Formula

```text
HTTP request wall time
  ≈ web queue + filters/security
    + connection acquire wait
    + JDBC execution & row fetching
    + Hibernate processing
    + service logic + remote I/O
    + JSON serialization + response
    + other scheduling overhead
```

Components can overlap, so naively summing individual spans is not always accurate. With async/concurrency, rely on actual trace timelines.

### 14.2. Using the Right Clock

For Java application elapsed duration, use `System.nanoTime()`:

```java
long startNanos = System.nanoTime();

List<OrderSummary> result =
    orderQueryService.findRecentOrders();

long elapsedNanos = System.nanoTime() - startNanos;

double elapsedMs =
    elapsedNanos / 1_000_000.0;

System.out.println("Service elapsed ms = " + elapsedMs);
```

`nanoTime()` is designed for measuring elapsed intervals. `System.currentTimeMillis()` is wall-clock time subject to clock adjustments, not ideal for latency duration.

The snippet above measures **the entire service invocation**, not just SQL. To isolate JDBC, use separate tracing/instrumentation.

## 15. Hibernate Slow-Query Logging

Hibernate provides a slow-query threshold setting in many recent releases:

```properties
hibernate.log_slow_query=200
```

With Spring Boot:

```properties
spring.jpa.properties.hibernate.log_slow_query=200
```

The threshold is typically in milliseconds in Hibernate versions supporting this property. Check your exact release for logger name, log format, and which JDBC timing slice is measured.

### 15.1. Good Uses

- Catching SQL statement executions exceeding a threshold.
- Obtaining SQL text to inspect query plans/DB logs.
- Spotting regressions when a previously fast query turns slow.

### 15.2. What You Cannot Conclude

- A query under the threshold is not necessarily "free."
- Slow logs do not necessarily include pool wait.
- They may not include full `ResultSet` fetch/hydration.
- They do not reflect total HTTP request duration.
- They do not directly reveal how many rows the DB scanned.
- They do not replace N+1 counting or query plan analysis.

Combine SQL count per request, JDBC time totals, Hikari acquire wait, and DB slow-query statistics.

## 16. Database-Side Timing: EXPLAIN and Execution Plans

When an SQL statement is slow, inspecting from the **database server** is essential.

PostgreSQL example:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, order_code, created_at
FROM purchase_orders
WHERE customer_id = 42
ORDER BY created_at DESC
LIMIT 20;
```

The plan can reveal:

- Seq Scan, Index Scan, Bitmap Index Scan.
- Estimated rows vs actual rows.
- Filtered rows.
- Sort, Hash Join, Nested Loop.
- Shared/local/temp buffer hits/reads.
- Timing per plan node.
- Planning time and execution time.

### 16.1. Actual Rows Does Not Always Equal Total Client Rows per Node

A plan has multiple nodes, each reporting `rows` and `loops`. Read them together:

```text
actual rows = 20, loops = 1
```

differs from:

```text
actual rows = 20, loops = 100
```

In the latter case, a node returned 20 rows per execution and ran 100 times. Never read a single number on one node and conclude the whole query processed 20 rows.

### 16.2. `EXPLAIN ANALYZE` Actually Executes the Query

In PostgreSQL, `EXPLAIN ANALYZE` **executes the statement**. Applied to `UPDATE`/`DELETE` or data-modifying statements, it can mutate real data inside the transaction; roll back or run in a safe environment.

Never run `EXPLAIN ANALYZE DELETE FROM ...` casually in production. Syntax and execution behavior differ on other DBMSs; check vendor documentation.

### 16.3. An Index Is a Hypothesis to Measure

Suppose the query:

```sql
SELECT *
FROM purchase_orders
WHERE customer_id = ?
ORDER BY created_at DESC
LIMIT 20;
```

A candidate index:

```sql
CREATE INDEX ix_orders_customer_created
ON purchase_orders(customer_id, created_at DESC);
```

Whether it helps depends on data distribution, selectivity, index coverage, statistics, and DB version. Never add indexes to every column based on SQL counts alone; use plans and production-like data.

### 16.4. Database-Specific Metrics

Depending on the DBMS, you can use:

- PostgreSQL `pg_stat_statements` (when installed/enabled), `pg_stat_activity`, and `auto_explain` per policy.
- MySQL Performance Schema and slow query log.
- SQL Server Query Store and dynamic management views.
- Oracle SQL monitoring/AWR/ASH per licensing and environment.

Database metrics answer server-side questions Hibernate statistics cannot answer alone.

## 17. High Row Counts and N+1 Are Two Different Classes of Problems

### 17.1. Too Many Queries, Each Small

```text
100 SQL statements
~1 row returned per statement
3 ms each
```

Diagnosis typically starts with lazy loading/N+1, pool round-trips, batch fetching, and DTO projections.

### 17.2. Few Queries, Massive Rows

```text
1 SQL statement
800,000 rows returned
DB CPU 150 ms
JDBC fetch + hydration 1,900 ms
```

Diagnosis typically starts with pagination, over-fetching, collection joins, DTO/scalar selection, and streaming.

### 17.3. Few Rows Returned, Massive DB Scan

```text
1 SQL statement
20 rows returned
DB scans 10 million rows
Execution 2.5 sec
```

Diagnosis typically starts with execution plan, indexes, filters, statistics, query rewrite, or partition pruning.

### 17.4. Fast SQL, Slow Request

```text
Connection acquire wait: 800 ms
SQL execute: 10 ms
Fetch/hydrate: 20 ms
Response: 50 ms
```

Diagnosis should not start by rewriting HQL; investigate pool saturation, connection leaks, long transactions, DB lock waits, or upstream concurrency.

## 18. HikariCP: Where to Measure Connection Wait Time?

In many Spring Boot applications, HikariCP is the connection pool.

When Hibernate needs a JDBC connection, the pool:

1. Checks if an idle connection is available.
2. If yes, hands it to the caller.
3. If not, the request waits for one to be returned or for the pool to create one if below max.
4. If waiting exceeds `connectionTimeout`, throws a connection acquisition timeout error.

**Acquisition wait** is the latency to obtain a connection from the pool; it differs from JDBC SQL execution time.

### 18.1. Metrics to Monitor

| Metric | Meaning |
|---|---|
| Active connections | Connections currently borrowed by the application |
| Idle connections | Connections available in the pool |
| Pending threads | Threads waiting for a connection |
| Maximum pool size | Upper bound of connections managed by the pool |
| Acquisition time | How long from requesting a connection until granted |
| Usage/hold time | How long a connection is held before returning |
| Connection creation time | Cost of opening a new physical connection |
| Connection timeouts | Number of failures to acquire a connection in time |

**High pending and high acquisition p95** usually indicate pool contention/saturation. Yet the root cause may be slow queries, long transactions, leaked JDBC connections, or an undersized pool for the workload.

### 18.2. Do Not Confuse Acquisition with Connection Establishment

The pool can hand out a long-opened connection. Pool acquisition time **is not equivalent** to TCP handshake, TLS, or DB authentication time.

Physical connection creation metrics matter primarily when the pool must open additional connections or reconnect.

### 18.3. Do Not Confuse Acquisition with Hibernate `getConnectCount()`

`getConnectCount()` counts ORM-level acquisition events. It does not measure how long a thread waited in Hikari's queue. To measure pool latency, use Hikari metrics/JMX/observability integrations.

## 19. Configuring HikariCP in Spring Boot

Example:

```properties
spring.datasource.hikari.maximum-pool-size=20
spring.datasource.hikari.connection-timeout=3000
```

Here:

- `maximum-pool-size=20` caps the maximum connections managed by the pool per Hikari semantics.
- `connection-timeout=3000` sets maximum wait time to acquire a connection from the pool, in milliseconds.

These are **illustrative** values, not universal recommendations. Pool sizing must account for DB `max_connections`, app instance count, query latency, transaction concurrency, and actual capacity.

### 19.1. Pool Saturation Example

Suppose:

```text
Active HTTP requests: 100
Pool maximum: 20 connections
Connections active: 20
Connections idle: 0
Threads pending: 70
Acquisition p95: 650 ms
```

Even if one SQL statement takes 5 ms, requests slow down if connections are held long by transactions/other queries. Identify **who is holding connections** and why.

### 19.2. When the Pool Is Exhausted

An exception might resemble:

```text
SQLTransientConnectionException:
HikariPool - Connection is not available,
request timed out after 3000ms
```

Exact messages vary by Hikari version and stack. Never jump straight to "the database is dead"; the DB may be alive while the pool has no free connections due to active transactions or connection leaks.

### 19.3. Increasing Pool Size Can Make Things Worse

If the DB is CPU/IO saturated, increasing concurrent queries can:

- Increase lock contention.
- Increase context switching.
- Increase disk pressure.
- Worsen p95/p99.
- Push the DB toward its connection limit.
- Increase deadlock risk.

Raising pool size helps only when the DB still has headroom for concurrency and the pool itself is the genuine bottleneck.

## 20. Micrometer/Actuator Metrics for HikariCP

Spring Boot can publish HikariCP metrics via Micrometer when the corresponding dependencies and auto-configuration are active.

Common meter names:

| Meter | Type | Meaning |
|---|---|---|
| `hikaricp.connections.active` | Gauge | Connections currently borrowed |
| `hikaricp.connections.idle` | Gauge | Idle connections |
| `hikaricp.connections.pending` | Gauge | Threads waiting for a connection |
| `hikaricp.connections.max` | Gauge | Configured max pool size |
| `hikaricp.connections.acquire` | Timer | Connection acquisition time |
| `hikaricp.connections.usage` | Timer | Connection hold time |
| `hikaricp.connections.creation` | Timer | Physical connection creation time |
| `hikaricp.connections.timeout` | Counter | Acquisition timeouts |

Exact meter names, units/tags, and exported names depend on Micrometer/Hikari/Spring Boot versions and registry (Prometheus converts dots to underscores or different names).

### 20.1. Actuator Dependency

Gradle example:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
}
```

With an appropriate Micrometer registry, metrics endpoints become accessible once exposure/security is configured:

```text
GET /actuator/metrics/hikaricp.connections.acquire
GET /actuator/metrics/hikaricp.connections.pending
GET /actuator/metrics/hikaricp.connections.usage
```

Never expose Actuator endpoints publicly without authentication/authorization. In real deployments, Prometheus scraping/metrics access requires proper network policies and security configs.

### 20.2. Histograms and Percentiles

An average acquisition of 5 ms does not rule out a p99 of 1,500 ms. Measure distributions:

- Acquisition p50/p95/p99.
- Usage p50/p95/p99.
- Pending gauge peak.
- Timeout count/rate.
- Active/idle saturation trends.

For reliable percentiles across multiple pods, use histogram buckets/appropriate registry aggregation per Micrometer configuration; never sum or average per-instance p95 values directly.

### 20.3. Pool Tags and Cardinality

Multiple Hikari pools may carry a `pool` tag. Never attach request IDs or raw SQL text as metric labels; cardinality will grow uncontrollably. In database-per-tenant systems, thousands of tenant-named pools can create huge label cardinality; design aggregation by shard/tier/region and use traces for specific cases.

## 21. Measuring Connection Hold Time (Usage Time)

**Connection usage** is the interval from borrowing a connection until returning it to the pool, not just SQL execution time.

It can include:

- Multiple SQL queries in the same transaction.
- Hibernate dirty checking/flush.
- Business logic between statements.
- Lock waits or DB transaction commit.
- Remote HTTP I/O if the transaction holds the connection during external calls.
- Object mapping/serialization if the connection stays held during that phase.

### 21.1. Overly Broad Transactions

Example:

```java
@Transactional
public void processPayment(Long orderId) {
    PurchaseOrder order = repository.findById(orderId)
        .orElseThrow();

    paymentGateway.charge(order.getTotalAmount()); // Network I/O.

    order.markPaid();
}
```

Remote calls can take seconds. If the JDBC connection was already acquired and held across the transaction, a connection stays occupied while waiting on the network.

Design approaches to consider:

- Separate external I/O from long DB transactions.
- Use outbox/state machines and idempotency.
- Avoid holding DB locks across network calls unnecessarily.
- Handle consistency per payment domain rules.

Do not simply "remove `@Transactional`" and sacrifice data integrity; design proper transaction boundaries.

### 21.2. OSIV and Connection Holding

Open Session in View keeps the persistence context open across the request, allowing lazy SQL during serialization. However, **keeping a Session open does not always hold a JDBC connection continuously** across all Hibernate versions/connection release modes.

To see whether OSIV contributes to long connection holding, compare Hikari usage metrics, JDBC spans, and request timelines in your actual configuration.

### 21.3. High Pool Usage + Fast SQL

If Hikari usage p95 is 2 seconds yet total JDBC execution is only 50 ms, find the non-SQL time spent inside transactions:

- Long-running business code.
- Thread scheduling pauses.
- Uninstrumented locking or commit timing.
- Remote requests.
- Data processing/hydration.
- Connection release behavior.

Do not assume DB execution is the culprit by default.

## 22. Timeout Types Not to Confuse

| Timeout | Scope | Example |
|---|---|---|
| Hikari `connectionTimeout` | Waiting for a connection from the pool | Pool exhausted |
| JDBC driver connect timeout | Opening network connection to DB | DB host unreachable |
| JDBC query timeout / JPA query hint | Statement execution duration | SQL runs too long |
| JDBC socket/read timeout | Waiting for response on socket | Network/DB unresponsive |
| Spring transaction timeout | Transaction policy deadline | Unit of work runs too long |
| HTTP server/client timeout | Processing/sending response | Client aborts request |
| Database statement/lock timeout | DBMS policy | Statement or lock wait exceeds threshold |

Timeouts do not cleanly subsume or cancel one another. A low `connectionTimeout` does not prove SQL is slow; a `queryTimeout` does not guarantee the entire endpoint finishes within that threshold.

### 22.1. Signals in Error Logs

- `Connection is not available`: inspect pool acquisition.
- `Lock wait timeout exceeded`: inspect locks/transactions.
- `QueryTimeoutException`/statement timeout: inspect the statement.
- Socket timeout: inspect DB/network/driver.
- HTTP 504: inspect the end-to-end chain, do not blame Hibernate automatically.

Correlation IDs and tracing tie errors to the exact failing stage.

## 23. JDBC Batching and Counting During Bulk Writes

Example:

```properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
```

An application persists 1,000 entities using sequence identifiers (with compatible SQL shapes).

Conceptually:

```text
Entity inserts:             1,000
JDBC batch size:               50
JDBC executeBatch calls:      ~20
Logical INSERT operations:  1,000
DB wire round-trips:        driver-dependent
```

If entities use `IDENTITY`, Hibernate usually cannot leverage normal JDBC INSERT batching because it needs immediate inserts to receive generated IDs.

### 23.1. Statement Count Drops While Affected Rows Stay Unchanged

A batch of 50 updates still affects up to 50 logical target rows if each updates by ID. Calling `executeBatch` once does not mean the database updated only one row.

### 23.2. Driver Rewrites

PostgreSQL JDBC and MySQL Connector/J have options to rewrite certain batches into multi-values INSERTs or optimized protocol messages. Do not infer network packet counts from Hibernate statistics. Measure wire-level activity via driver/network/DB instrumentation; impact depends on version and query shape.

### 23.3. When a Batch Fails

`BatchUpdateException` may report update counts for a subset of operations, and the transaction usually needs to roll back or follow error policy. Never treat batch counts as committed business rows if the transaction rolled back.

### 23.4. HQL Bulk UPDATE Is a Different Mechanism

```java
int count = entityManager.createQuery(
    """
    update PurchaseOrder o
    set o.status = :newStatus
    where o.status = :oldStatus
    """
)
.setParameter("newStatus", OrderStatus.ARCHIVED)
.setParameter("oldStatus", OrderStatus.DONE)
.executeUpdate();
```

This is set-based DML, not 1,000 managed entity updates batched via JDBC. HQL bulk operations bypass most entity lifecycle callbacks/dirty checking and carry persistence-context consistency caveats. Never lump these two performance counters together.

## 24. Query Cache and Its Impact on SQL Counters

When Hibernate's query cache hits, a query may skip re-running its root SQL. However:

- Cached results may still need entity materialization.
- Shallow query cache layouts can trigger SELECT-by-ID if L2 misses.
- Lazy associations still load when un-fetched.
- Cache invalidation can force re-execution.
- Hibernate version determines `FULL`/`SHALLOW`/`AUTO` behavior.

Example:

```text
Query cache hit:      1
Root SQL SELECT:      0
Secondary SELECT:    20
```

This is valid behavior when the query result cache stores only IDs while entities/associations hit the database.

Measure query cache hit/miss/put, L2 hit/miss, and JDBC SQL counts together; never assume "cache hit = zero database load."

### 24.1. Warm Cache in Tests Can Mask N+1

A test running the same query repeatedly in one `EntityManager` hits L1 cache, keeping SQL counts tiny. Production requests typically use separate persistence contexts. Test cold and warm conditions with separate Sessions and representative fixtures.

## 25. Micrometer Observation and Per-Request Tracing

In production diagnostics, the question is rarely "what is average JDBC time?" but rather:

> Why was request `req-91bc` slow, which query caused it, did it wait on the pool, and why?

Distributed tracing with Micrometer Observation/OpenTelemetry links spans:

```text
HTTP GET /api/orders          1,200 ms
  Security/filter                8 ms
  Service listOrders()         970 ms
    Hikari acquire             720 ms
    JDBC select orders          35 ms
    JDBC select customer        10 ms
    JDBC select customer        11 ms
    ...
  JSON serialize              110 ms
```

Numbers are illustrative. Ensure JDBC instrumentation emits spans at the right layer without double-counting from overlapping agents.

### 25.1. Why Distinguish Metrics and Traces?

- **Metrics**: aggregated across requests with histograms/counters; suited for alerting.
- **Traces**: single-request execution path, timing relationships, and cross-service correlation.
- **Logs**: detailed events/errors, SQL text when needed.
- **DB plans**: how the server executes SQL.

The four signals do not replace one another.

### 25.2. Safe SQL Tracing

Do not attach full SQL bind values containing sensitive data as default span attributes. Prefer normalized SQL/query names, DB operations, non-sensitive table/schema info, sampling, and access controls.

### 25.3. Cardinality

Never use raw HQL/SQL literals, `requestId`, `userId`, or `orderId` as Micrometer metric labels. They create unbounded time series. Use low-cardinality labels like `endpoint="/api/orders/{id}"`, `db.system="postgresql"`, `operation="SELECT"`, `pool="primary"`.

Request IDs belong in traces and logs, not per-series metric labels.

## 26. Measuring Latency with a `Timer` in Services

Observing an **entire service method** with Micrometer:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

@Service
public class OrderQueryService {

    private final MeterRegistry meterRegistry;
    private final PurchaseOrderRepository repository;

    public OrderQueryService(
            MeterRegistry meterRegistry,
            PurchaseOrderRepository repository) {
        this.meterRegistry = meterRegistry;
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public List<OrderSummary> recent() {
        Timer.Sample sample = Timer.start(meterRegistry);

        try {
            return repository.findRecentSummaries(
                PageRequest.of(0, 20)
            );
        } finally {
            sample.stop(
                Timer.builder("app.order.query.duration")
                    .tag("operation", "recent")
                    .register(meterRegistry)
            );
        }
    }
}
```

This clock measures the **method body** (including the repository call and code inside `try`); it does not isolate connection wait or capture transaction commit if transaction advice wraps outside the method and commit runs after return.

To measure transactions end-to-end, instrument at the **transaction boundary**, not merely inside the method body.

### 26.1. Repository-Layer Metrics Are Not DB Metrics

A `Timer` wrapping a repository method can include:

- Transaction interceptor/proxy overhead.
- ORM query building.
- JDBC connection acquisition.
- SQL execution.
- `ResultSet` processing and entity hydration.

Never name a metric `db.execution.time` if it actually measures far more than DB execution.

### 26.2. Do Not Tag Entity IDs

Wrong:

```java
.tag("orderId", orderId.toString())
```

This creates a metric series per order ID. Use low-cardinality operation names/tags. To locate a specific order, use trace/log correlation under appropriate security policies.

## 27. Time Breakdown: Example of a 1,000 ms Request

Suppose request latency is 1,000 ms:

| Stage | Time |
|---|---:|
| HTTP filter/security | 20 ms |
| Hikari acquire wait | 650 ms |
| SQL execute + fetch | 90 ms |
| Hibernate processing/DTO mapping | 65 ms |
| JSON serialization | 45 ms |
| Other network/scheduling | 130 ms |
| **Illustrative total** | **1,000 ms** |

If a developer inspects only SQL logs and sees every query under 20 ms, it is unclear why the request took 1 second. Hikari acquisition dominates.

### 27.1. Appropriate Actions

- Check `active=max` and `pending`.
- Inspect usage/hold time distributions.
- Check for slow queries on other requests holding connections.
- Look for long transactions and remote I/O inside transactions.
- Watch for connection leaks and errors.
- Verify DB capacity before enlarging the pool.

### 27.2. Low Query Count, Yet Slow DB Query

Another case:

```text
Connection acquire: 2 ms
SQL execute:       700 ms
Rows returned:      20
HTTP total:        850 ms
```

Here, inspect DB plan/indexes/locks/stats before changing pool size.

### 27.3. Huge Rows Returned

```text
Connection acquire:    1 ms
SQL execute:          40 ms
ResultSet fetch:     500 ms
Hibernate hydrate:   350 ms
HTTP total:        1,050 ms
```

Server execution is fast, yet data transfer and hydration dominate. Use projections, pagination, or eliminate collection fetch joins.

## 28. Diagnostic Decision Tree

```mermaid
flowchart TD
    A["Slow Request / Job"] --> B{"High Hikari acquire wait?"}
    B -- "Yes" --> C["Check pool active/pending, hold time, long tx"]
    B -- "No" --> D{"High JDBC execute / DB time?"}
    D -- "Yes" --> E{"Many SQL executions?"}
    E -- "Yes" --> F["N+1, flush loops, batching"]
    E -- "No" --> G["EXPLAIN / locks / indexes / stats"]
    D -- "No" --> H{"High rows consumed / hydration?"}
    H -- "Yes" --> I["JOIN multiplication, pagination, DTO"]
    H -- "No" --> J["JSON, CPU, remote I/O, queues"]
    C --> K["Re-measure end-to-end"]
    F --> K
    G --> K
    I --> K
    J --> K
```

Use this diagram as an investigative guide, not an automated diagnosis. N+1 and pool saturation can occur simultaneously: many small queries hold connections longer, forcing other requests to wait.

## 29. Workflow for Investigating N+1 on an Endpoint

Suppose endpoint `GET /orders/recent` shows p95 rising with page size.

**Step 1 — Pick representative data.** Create 100 orders, each with a distinct Customer and multiple lines.

**Step 2 — Record SQL execution count.** Not just Hibernate HQL count; measure at the JDBC layer for accuracy.

**Step 3 — Group SQL shapes.** Look for repeated templates:

```sql
SELECT ... FROM customers WHERE id = ?;
```

**Step 4 — Cross-check ORM fetch metrics.** `entityFetchCount`/`collectionFetchCount` rise while iterating associations.

**Step 5 — Fix the fetch plan.** Use to-one `JOIN FETCH` or DTO projection, and batch/subselect when loading collections.

**Step 6 — Measure raw rows.** Avoid replacing 100 small SELECTs with a JOIN returning hundreds of thousands of rows.

**Step 7 — Measure latency.** Compare connection wait, JDBC time, hydration, and HTTP p95.

**Step 8 — Protect with an integration test.** Test query budgets in isolation—never test with only a single entity.

## 30. Workflow for Investigating Pool Saturation

Signals:

```text
hikaricp.connections.active  = max
hikaricp.connections.idle    = 0
hikaricp.connections.pending > 0
hikaricp.connections.acquire p95 rising
```

Steps:

1. Identify which pool is congested and how many application pods/instances exist.
2. Compare active/idle/pending in the same time window against HTTP request rate.
3. Check `usage`/hold duration; are connections held for a long time?
4. Check DB active queries/locks, slow queries, and connection limits.
5. Look for remote I/O or CPU work inside `@Transactional`.
6. Check connection leak detection logs if properly enabled.
7. Check for retry storms after DB/timeout errors.
8. Evaluate pool size relative to DB capacity; do not raise it blindly.
9. Run load tests matching concurrency and transaction patterns.
10. Monitor acquisition p95/p99 and timeout rates after fixes.

### 30.1. Hikari `leakDetectionThreshold`

Hikari has `leakDetectionThreshold` to warn when a connection is held beyond a threshold. It helps investigations, yet warnings **do not prove an actual connection leak**: valid long-running transactions can also trigger it.

Do not set the threshold too low and treat every 1-second query as a leak. Examine stack traces and usage time alongside transaction behavior.

### 30.2. Waiting for a DB Lock vs Waiting for a Pool Connection

A query holding a connection while waiting on a row lock keeps the connection active and raises usage time. Another request waiting on Hikari has no connection yet. These two waits require different tools:

- DB lock wait: server-side lock views / slow SQL tracing.
- Pool wait: Hikari acquisition timer / pending gauge.

A causal chain often exists: **long lock waits → connections held → pool pending climbs**, yet they are not the same metric.

## 31. Rules for Measuring Row Counts in Paginated APIs

An endpoint:

```java
Page<PurchaseOrder> page =
    repository.findByStatus(status, pageable);
```

May run:

- Content query for the page.
- `COUNT` query for total elements.
- Secondary selects for associations.
- Optimizations skipping count queries in eligible cases.

Never assume `Page<T>` always emits exactly **two SQL statements** across all Spring Data JPA versions and query shapes.

### 31.1. The COUNT Query Can Also Be Slow

```sql
SELECT COUNT(*)
FROM purchase_orders
WHERE status = ?;
```

On large tables, `COUNT` can be expensive depending on selectivity, indexes, and isolation. If the UI does not need exact totals, consider `Slice<T>` or keyset pagination per use case to eliminate certain count workloads.

### 31.2. Deep OFFSET Pagination

```sql
SELECT ...
FROM purchase_orders
ORDER BY created_at DESC, id DESC
OFFSET 100000 ROWS FETCH NEXT 20 ROWS ONLY;
```

The DB may inspect many rows before discarding the offset. A query returning 20 rows does not mean the database scanned only 20 rows. Keyset/cursor pagination fits large feeds well when stable ordering and query design allow.

### 31.3. Do Not Paginate Simple Collection Fetch Joins

```java
select o
from PurchaseOrder o
left join fetch o.lines
order by o.createdAt desc
```

combined with root limits can force Hibernate to paginate in memory, emit warnings, or fail depending on settings because the JOIN multiplies rows. Query page IDs first, then fetch associations in batches or via a separate DTO query.

## 32. Testing Performance with Integration Tests

In an isolated test:

```java
@Test
void listOrdersDoesNotProduceNPlusOne() {
    Statistics stats = entityManagerFactory
        .unwrap(SessionFactory.class)
        .getStatistics();

    long before =
        stats.getPrepareStatementCount();

    List<OrderSummary> rows =
        orderQueryService.recentSummaries();

    long delta =
        stats.getPrepareStatementCount() - before;

    assertEquals(20, rows.size());

    // Choose budget after observing actual SQL shape.
    assertTrue(delta <= 3);
}
```

`delta <= 3` is merely **an example of a query budget defined for one endpoint**, not a universal standard. The test is valid only if statistics are enabled, transaction/data fixtures are properly isolated, no concurrent tests run, and warm caches do not hide real behavior.

### 32.1. Avoid Test Transactions Hiding Lazy Loading

If a test method has an outer `@Transactional`, entities may stay managed in the same persistence context, altering SQL behavior compared to production requests. For HTTP integration tests, seed and commit data, then invoke the endpoint in a separate transaction/request scope.

### 32.2. Cold and Warm Caches

Test variants:

- Fresh Session, empty L1.
- Cold L2 cache.
- Warm L2 cache.
- Query cache hit/miss.
- Association cache misses.
- Both a small dataset and a sufficiently large dataset.

Measuring only the second run in the same Session can look fast without being representative.

### 32.3. Do Not Run EXPLAIN Only on Empty DBs

Execution plans rely on statistics and data distribution. Use production-like row counts, tenant/status skew, and index selectivity. Compare average/p95 across multiple runs rather than concluding from one isolated measurement.

## 33. Benchmarking Under Concurrency

A query running in 10 ms locally in isolation does not mean the endpoint runs in 10 ms under 1,000 concurrent requests.

### 33.1. Variables to Hold Constant

- Dataset and indexes.
- JVM warm-up, GC behavior.
- Pool size.
- DB server capacity.
- Network latency.
- Transaction isolation.
- Cache state.
- Concurrency/arrival rate.
- Driver/Hibernate versions.
- Query/result shape.
- HTTP payload size.

### 33.2. Throughput and Latency

Measure requests/second alongside p50/p95/p99. As concurrency rises, queueing in Hikari/DB can spike abruptly even when service CPU barely moves.

A benchmark reporting only average latency misses long-tail requests causing timeouts.

### 33.3. Do Not Put `System.nanoTime()` in Every Entity Callback

Injecting timing into every getter/callback distorts the workload and bloats logs. Prefer instrumentation at service/JDBC/pool boundaries with proper aggregation/sampling.

## 34. Alerting: Which Signals Warrant Alerts?

| Signal | Appropriate alert | Next investigation |
|---|---|---|
| JDBC executions/request rises abnormally | N+1 regression | SQL shape breakdown |
| SQL p95 rises | DB slow query trend | Plan, IO, locks |
| Rows returned/response rises | Overfetch/payload regression | JOINs, pagination |
| Hikari acquire p95 rises | Pool contention | Active, pending, usage |
| Hikari timeouts > 0 | Connection starvation | DB capacity, leaks, long transactions |
| High connection usage p95 | Transaction hold time | Remote calls, locks, long writes |
| High HTTP p99 yet low DB time | Non-DB bottleneck | JSON, CPU, queues |
| High DB rows scanned, tiny result | Index/query inefficiency | EXPLAIN ANALYZE |
| Prepared statement count rises while query count stays flat | Fetch/load shape changed | Lazy loaders, SQL generation |
| Query cache hits rise yet DB time stays flat | Cache materialization overhead | L2 misses, secondary SELECTs |

Alert thresholds must fit baselines/SLOs, business hours, and traffic. A fixed SQL-count alert can trigger false positives on export/report endpoints.

### 34.1. Practical KPIs

- `db.jdbc.executions_per_request` distribution by endpoint (custom instrumentation).
- `db.jdbc.total_time_per_request`.
- `db.rows_consumed_per_request` when JDBC proxy support exists.
- `hikaricp.connections.acquire` p95/p99.
- `hikaricp.connections.pending` peak.
- `hikaricp.connections.timeout` rate.
- `http.server.requests` p95/p99.
- DB slow-query rate / top fingerprints.

These are **conceptual metric names** for application-designed metrics, aside from Hikari/HTTP meters provided by standard integrations. Never assume every metric set exists out of the box without enabling instrumentation.

## 35. Common Misconceptions

### 35.1. "One HQL Query Equals One SQL Statement"

No. A root HQL query can trigger lazy secondary SELECTs, cascades/flushes, inheritance loaders, or other statements.

### 35.2. "`getPrepareStatementCount()` Is Network Round-Trips"

No. Prepare count is an ORM/JDBC preparation metric; batching, reuse, and driver transport make wire round-trips differ.

### 35.3. "`getQueryExecutionCount()` Is Total JDBC SELECT Count"

Do not treat it that way. Lazy entity loaders and internal SQL may not be counted as HQL query executions.

### 35.4. "`List.size()` Is Database Row Count"

No. JOINs can multiply rows, Hibernate deduplicates root objects, and aggregates/projections have different semantics.

### 35.5. "`LIMIT 20` Means DB Scans Only 20 Rows"

No. The DB may scan and sort many rows to pick the final 20.

### 35.6. "One SQL JOIN Is Always Faster Than 20 SELECTs"

No. Joining multiple collections can explode row counts and payload size.

### 35.7. "Slow-Query Logger Is Silent, So DB Is Fast"

No. Many small queries can add up to high latency; pool waits also fall outside statement-level slow thresholds in many setups.

### 35.8. "Hibernate `getConnectCount()` Measures Hikari Wait Time"

No. You need Hikari acquisition timers or direct instrumentation.

### 35.9. "Connection Pool Active=Max Means Raising Pool Size Helps"

Not necessarily. If the DB is saturated or transactions hold locks long, raising pool size can worsen things.

### 35.10. "Hikari Usage Time Equals SQL Execution Time"

No. It covers the entire borrowed interval, including multiple SQL statements and business logic.

### 35.11. "Transaction Duration Equals JDBC Statement Duration"

No. A transaction spans multiple statements, locks, flush/commit, and application code.

### 35.12. "OSIV Always Holds a Connection for the Entire HTTP Request"

Not across all Hibernate connection acquisition/release modes. Measure actual behavior.

### 35.13. "Hibernate Statistics Can Serve as a Per-Request Metric"

Inaccurate under concurrency because Statistics are `SessionFactory`-scoped. Use request/span-scoped instrumentation.

### 35.14. "`EXPLAIN ANALYZE` Is Completely Safe for All SQL"

False. For DML, the statement executes. Never run it in production without strict controls.

### 35.15. "Batch 50 Means Only One Row Was Written"

False. One `executeBatch()` can carry 50 logical operations updating many rows.

### 35.16. "Per-Instance p95 Can Be Summed or Averaged for Cluster p95"

No. Aggregate histogram observations properly in the registry/backend rather than averaging percentiles.

### 35.17. "Bind TRACE Is Harmless Because It Is Just a Technical Log"

False. Bind values can contain PII/secrets, and logs often have broader access and longer retention than databases.

### 35.18. "A Query Cache Hit Guarantees Zero SQL"

No. Shallow caching, L2 misses, and lazy associations can still emit additional SQL.

## 36. Synthesis Scenario: Why Is the Endpoint Slow?

Suppose `GET /api/orders?page=0&size=20` has p95 = 1,450 ms.

After instrumentation:

```text
HTTP total p95                  1,450 ms
Hikari acquire p95               620 ms
JDBC SELECT executions/request    41
JDBC total execute time          280 ms
Hibernate DTO/serialization      120 ms
Result rows consumed             440
Connection usage p95             560 ms
Pool active                      20 / 20
Pool pending                     35
```

From these numbers, you can form hypotheses:

1. 41 SELECTs for 20 orders likely indicate 1 root + 20 Customer + 20 Lines.
2. Many small queries inflate connection usage and DB load.
3. Pool `active=max` forces other requests to wait on acquire.
4. N+1 likely needs fixing before raising pool size.

### 36.1. Experimental Changes

- Use a projection for order summaries so lines are not loaded.
- JOIN to-one Customer or project `Customer.displayName`.
- Split lines into a detail/paginated endpoint.
- Re-measure SQL/JDBC row counts, pool metrics, and HTTP p95.

Hypothetical post-fix numbers:

```text
HTTP total p95                    310 ms
Hikari acquire p95                 12 ms
JDBC SELECT executions/request      1
JDBC total execute time            28 ms
Result rows consumed               20
Pool active                      8 / 20
Pool pending                        0
```

**This is a hypothetical example**, not guaranteed gains. The lesson is that a single fetch-plan change can simultaneously lower SQL count, connection hold time, and pool wait, so measure cause and effect instead of tuning pool size first.

### 36.2. What If Post-Fix Metrics Look Different?

If SQL count drops from 41 to 1 yet rows consumed jump from 440 to 40,000, investigate JOIN multiplication. If Hikari wait stays at 600 ms, other transactions may still be saturating the pool; do not stop at fixing one endpoint while ignoring total workload.

## 37. Standard Observability Workflow for a Hibernate Project

### Phase A — Define the Question

1. Which endpoint/job is slow?
2. What are current p95/p99 and throughput?
3. Are there pool timeouts, query timeouts, or lock waits?
4. Does slowness happen with large data size or high concurrency?
5. Were there recent code, mapping, index, or driver changes?

### Phase B — Measure at the Right Layer

1. Hibernate Statistics for entity loads/fetches and ORM query counters.
2. Controlled SQL logging to inspect statement shapes.
3. JDBC instrumentation for execute counts, batch counts, and timings.
4. Hikari metrics for acquire/usage/pending/timeouts.
5. Distributed tracing for the request timeline.
6. DB metrics/EXPLAIN for query plans and actual rows.

### Phase C — Diagnose

1. **Many small SQLs:** fix lazy access/N+1 and fetch plans.
2. **Few SQLs, many rows:** projections, pagination, join cardinality.
3. **Few rows returned, high DB time:** plan, indexes, locks.
4. **High pool wait:** inspect connection hold time, transaction design, DB capacity.
5. **Fast SQL, slow HTTP:** mapping, JSON, network, CPU.
6. **Poor batching:** check SQL shapes, `IDENTITY`, JDBC settings, flush boundaries.

### Phase D — Verify

1. Use representative data and concurrency.
2. Change **one causal factor** per iteration.
3. Measure before/after under identical environment/cache states.
4. Add regression tests for SQL counts/query plans where critical.
5. Monitor p95/p99 and pool saturation post-deploy.
6. Never sacrifice correctness, transaction isolation, or security to shrink a metric.

```mermaid
flowchart TD
    A["Detect latency / throughput regression"] --> B["Separate pool wait / JDBC / rows / mapping"]
    B --> C{"Primary cause?"}
    C --> D["N+1 -> fetch plan / projection"]
    C --> E["DB plan -> index / SQL / locks"]
    C --> F["Pool wait -> hold time / tx / concurrency"]
    C --> G["Overfetch -> page / DTO / JOIN shape"]
    D --> H["Integration + load tests"]
    E --> H
    F --> H
    G --> H
    H --> I["Re-measure metrics and p95/p99"]
```

## 38. Conclusion

**Statement counts, row counts, query durations, and connection wait times are four distinct measurements that belong at distinct system layers.**

- **Hibernate Statistics** shows how the ORM loads/fetches entities and prepares statements. Yet `SessionFactory`-scoped counters are not per-request metrics and do not replace JDBC/DB observability.
- **JDBC instrumentation** counts SQL/batch executions and times JDBC calls. You must still distinguish execution from `ResultSet` consumption and driver network behavior.
- **Rows** have multiple meanings: DB scanned rows, JDBC returned/consumed rows, ORM materialized entities, and Java result list elements. `JOIN FETCH` and pagination can make them diverge widely.
- **Query time** must separate DB server execution, JDBC execution, row fetching, Hibernate hydration, and full HTTP request time.
- **HikariCP metrics** such as acquire, usage, pending, active, and timeout reveal connection waiting. Never use slow SQL logs to judge pool wait.
- **N+1** produces many small SQLs; **over-fetching** produces few SQLs with huge rows/payloads; **pool starvation** causes high latency even when SQL is fast.
- **EXPLAIN/DB monitoring** is needed when an SQL statement itself is slow; **tracing** is needed to see the sequence of stages a request passes through.

The critical question when looking at a dashboard is not "how many queries is Hibernate running?" but:

> **"Are we counting ORM calls, JDBC statements, SQL rows, or Java elements—and at which boundaries do the timers start and stop?"**

Only by answering that question can a team know whether to fix **the fetch plan, indexes, transaction boundaries, connection pool, or non-database processing**, instead of optimizing a misleading number.

### References

- [Hibernate ORM User Guide — Statistics](https://docs.hibernate.org/orm/6.6/userguide/html_single/#statistics) — Hibernate statistics, query/cache metrics, and monitoring.
- [Hibernate ORM Javadocs — Statistics](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/stat/Statistics.html) — API for counting query/entity loads, fetches, and prepared statements.
- [Hibernate ORM Javadocs — QueryStatistics](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/stat/QueryStatistics.html) — query-level execution counts, rows, and timing.
- [Hibernate ORM Javadocs — StatementInspector](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/resource/jdbc/spi/StatementInspector.html) — SQL inspection before preparation.
- [Hibernate ORM User Guide — Fetching](https://docs.hibernate.org/orm/6.6/userguide/html_single/#fetching) — lazy loads, N+1, join fetch, and batch fetching.
- [HikariCP README and configuration](https://github.com/brettwooldridge/HikariCP) — pool sizing, connection timeout, metrics, and leak detection.
- [Micrometer Reference](https://docs.micrometer.io/micrometer/reference/) — timers, counters, gauges, histograms, and cardinality.
- [Spring Boot Actuator — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — datasource/HikariCP metrics and observability.
- [Spring Framework Reference — Transactions](https://docs.spring.io/spring-framework/reference/data-access/transaction.html) — transaction boundaries and resource handling.
- [OpenTelemetry Java Instrumentation](https://opentelemetry.io/docs/languages/java/) — tracing JDBC, HTTP, and service spans.
- [PostgreSQL EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html) — reading execution plans, actual rows, and costs.
- [PostgreSQL pg_stat_statements](https://www.postgresql.org/docs/current/pgstatstatements.html) — normalized query-level server statistics.

Counter APIs, logger names, meter names, and connection handling behavior can vary across **Hibernate ORM, Spring Boot, Micrometer, HikariCP, JDBC driver, and DBMS versions**. Verify against your exact releases and measure against realistic databases and workloads before drawing performance conclusions.
