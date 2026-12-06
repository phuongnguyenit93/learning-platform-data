# Checking Query Count, Row Count, and Result Size Instead of Only Reading Annotations in Hibernate

When optimizing Hibernate, reading mappings and seeing `FetchType.LAZY`, `FetchType.EAGER`, `@BatchSize`, or `JOIN FETCH` is not enough to conclude a use case runs efficiently. Annotations describe part of how the ORM manages and loads data; real-world performance also depends on the executed queries, how many rows the database returns, how many entities/collections are materialized, how much data travels over JDBC, and how much data the application actually uses.

An endpoint might run only **one SQL statement** yet return hundreds of thousands of rows by joining multiple collections. Another endpoint might run several SQL statements, each returning a small paginated slice with lower total cost. Conversely, a list of 50 entities might fire 51 `SELECT` statements due to N+1, even though every individual query is fast.

Therefore, when evaluating a fetch plan, observe at least three metric groups:

1. **Query / statement count**: how many SQL statements does the application send and how many times are they executed?
2. **Row count**: how many rows does the database return, how many rows does the query read/scan, and how many entities or collection elements does Hibernate materialize?
3. **Result size**: how much data is transferred, held in memory, and returned from the API?

These metrics answer different questions. No single number can replace the others. This lesson covers how to measure from Hibernate, JDBC, and the database, how to interpret numbers during N+1 or join multiplication, and a repeatable benchmarking workflow.

## 1. Why aren't annotations enough to predict performance?

Example:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer;

@OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
private List<PurchaseOrder> orders = new ArrayList<>();
```

The mapping indicates these associations can be lazy-loaded. It does not tell you:

- Does a request access `customer` or `orders`?
- Are collections loaded per customer or batched?
- Are entities already in the first-level or second-level cache?
- Does the query add a fetch join or entity graph?
- Does auto-flush run before the query?
- Does each customer have 2 orders or 20,000 orders?
- Do joins multiply rows because multiple collections participate?
- Does the application read all results or only the first page?

Likewise, `FetchType.EAGER` requires an association to be ready per the fetch plan, yet does not guarantee a single SQL statement. Hibernate may use joins or additional selects depending on the query path. An `EAGER` mapping can produce N+1 if a root list is queried without an appropriate join.

**Annotations are inputs to the loading plan; actual SQL and data reveal that plan's real cost.**

## 2. Three metric groups and what they actually measure

Before enabling tools, align on definitions. If two people say "query count" while one counts JPQL queries and the other counts JDBC statements, their numbers are incomparable.

| Metric group | Examples | Question answered |
|---|---|---|
| Query / statement count | 1 HQL execution, 8 JDBC `SELECT`s, 2 `UPDATE`s | How many times does the app query/write? |
| Database rows | 5,000 rows returned, 80,000 rows scanned | How many rows does SQL return or the database process? |
| ORM object count | 100 entities loaded, 20 collections initialized | How many objects does Hibernate materialize/manage? |
| Result size | 4 MB JDBC data, 120 KB JSON response | How much data is transferred or retained? |
| Latency | p50 40 ms, p95 300 ms | How long must the user wait? |
| Resource cost | CPU, heap, GC, connection wait | What load does the query put on app and database? |

Not every tool supplies every metric. Hibernate Statistics helps count entity/collection loads and statement preparations, yet it does not measure wire bytes. SQL execution plans show rows scanned/returned per the DBMS, yet cannot tell you how big the final JSON response is.

### 2.1. Distinguishing logical queries from SQL statements

One repository call or JPQL query does not always map 1-to-1 to one SQL statement:

- One HQL query can emit a main `SELECT` plus multiple `SELECT`s for `EAGER` associations.
- Lazy loading can emit SQL after a repository method has returned.
- Flushing can emit `INSERT`/`UPDATE`/`DELETE` before a query runs.
- A persist call using `IDENTITY` generation can emit `INSERT` early.
- Native SQL and stored procedures can execute multiple operations inside the database.
- A single query execution may be invoked inside a loop.

Thus, record **ORM-level query calls** separately from **executed JDBC statements**.

### 2.2. Distinguishing rows returned from rows scanned

A query:

```sql
SELECT id, full_name
FROM customer
WHERE id = 42;
```

can return one row while reading very little data via an index.

An aggregate query:

```sql
SELECT COUNT(*)
FROM purchase_order
WHERE customer_id = 42;
```

also returns one row, yet the database may have to read many index entries or rows to compute the count.

Therefore, "one result row" does not mean the database processed one row. Separate:

- **Rows returned**: rows in the result set.
- **Rows scanned/visited**: rows or index entries read by the database during execution.
- **Rows affected**: rows inserted/updated/deleted by DML.
- **Entities loaded**: entity instances Hibernate loads into the persistence context.

These are distinct quantities.

### 2.3. Result size also has multiple layers

A query might return 10,000 rows of 20 columns each. JDBC data size is not the same as:

- Heap size of materialized Java objects.
- Size of collections and the persistence context.
- Size of mapped DTOs.
- Compressed or uncompressed JSON size returned to clients.
- Actual bytes transmitted in network packets.

Do not take JSON character count as proof that the JDBC result had the same size. Each layer uses different types, encodings, and overheads.

## 3. Example: one query whose result rows multiply

Suppose a customer has:

- 10 orders.
- 5 shipping addresses.

If a query fetch-joins both collections simultaneously:

```java
Customer customer = entityManager.createQuery(
    "select distinct c from Customer c " +
    "left join fetch c.orders " +
    "left join fetch c.addresses " +
    "where c.id = :id",
    Customer.class
)
.setParameter("id", 42L)
.getSingleResult();
```

The SQL join can generate:

```text
1 Customer × 10 Orders × 5 Addresses
= 50 rows in the result set
```

Hibernate can merge those repeated rows into one root entity and its collections. Yet the database and JDBC still have to process and transfer those joined rows.

If counts grow to 500 orders and 20 addresses:

```text
1 × 500 × 20 = 10,000 rows
```

A single statement can still be very expensive. That is why **counting statements without measuring rows and result size can lead to wrong optimizations**.

### 3.1. Join multiplication vs. N+1

| Situation | Statement count | Rows / results |
|---|---:|---:|
| N+1 | Usually high | Each query may be small; total rows depend on data |
| Joining multiple collections | Might be just 1 | Can multiply hugely |
| Batch fetching | Fewer than N+1 | Still loads all children of multiple owners |
| Aggregate DTO | Usually low | Returns few values, though DB still processes many rows |
| Child pagination | Multiple pages if needed | Bounds rows per load |

N+1 is a round-trip count problem; join multiplication is a row count and duplicate-data problem. An application can suffer from both on different endpoints.

## 4. Hibernate Statistics: starting point for ORM observability

Hibernate provides the Statistics API to observe `SessionFactory` activity. Enable it via property:

```properties
hibernate.generate_statistics=true
```

In Spring Boot, configure:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
```

Retrieve statistics:

```java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics statistics = sessionFactory.getStatistics();
```

Before a test scenario, counters can be reset:

```java
statistics.clear();

// Execute exactly one use case to measure.

long preparedStatements =
    statistics.getPrepareStatementCount();

long queryExecutions =
    statistics.getQueryExecutionCount();

long entityLoads =
    statistics.getEntityLoadCount();

long entityFetches =
    statistics.getEntityFetchCount();

long collectionLoads =
    statistics.getCollectionLoadCount();

long collectionFetches =
    statistics.getCollectionFetchCount();

System.out.println("Prepared statements: " + preparedStatements);
System.out.println("Query executions: " + queryExecutions);
System.out.println("Entity loads: " + entityLoads);
System.out.println("Entity fetches: " + entityFetches);
System.out.println("Collection loads: " + collectionLoads);
System.out.println("Collection fetches: " + collectionFetches);
```

Metric/API names may change across Hibernate major versions; verify against your project dependencies.

### 4.1. Meaning of key counters

| Statistics API | Practical meaning | Do not interpret as |
|---|---|---|
| `getPrepareStatementCount()` | Prepared statements prepared by Hibernate per stats | Rows or bytes returned |
| `getQueryExecutionCount()` | Query executions tracked by Hibernate | Total SQL statements in every case |
| `getEntityLoadCount()` | Entities loaded from datasource per Hibernate stats | Root count in response |
| `getEntityFetchCount()` | Entities fetched via associations per stats | Total entities currently in context |
| `getCollectionLoadCount()` | Collections loaded | Total collection elements |
| `getCollectionFetchCount()` | Collections fetched via association fetching | Rows inside collections |
| `getSecondLevelCacheHitCount()` | Successful second-level cache reads | Zero load on database elsewhere |
| `getSecondLevelCacheMissCount()` | Cache lookups without a matching entry | Guaranteed strictly one subsequent SQL |

Statistics are great for spotting an endpoint suddenly loading many entities or collections, yet **they do not directly report exact result set row counts or byte sizes**.

### 4.2. Prepared statement count is not query execution count

A prepared statement can be prepared and executed depending on driver, pooling, and Hibernate behavior. One logical query can spawn multiple secondary SQL statements; some statements can be reused or re-prepared.

When you need exact JDBC execution counts per request, use instrumentation at the DataSource/JDBC layer. Treat Hibernate Statistics as a high-level ORM signal, not a packet-level trace.

### 4.3. Statistics are SessionFactory-scoped, not per-request by default

`SessionFactory` is typically shared across many requests. If one request calls `statistics.clear()` while another is running, counters get wiped mid-flight and corrupt both measurements.

Never use global resets in production to measure individual requests under concurrent traffic. Better options:

- Run isolated integration tests.
- Measure on an instance/test profile with no competing requests.
- Use JDBC/DataSource instrumentation carrying a correlation ID or thread/request context.
- Use tracing/APM attaching SQL spans to HTTP requests.
- Collect counters over time intervals and analyze by workload rather than resetting per request.

### 4.4. Enabling Statistics has overhead

Statistics incur measurable overhead and can shift benchmark numbers. Use them for observation in appropriate environments; to measure production latency, combine APM/metrics with sampling and controlled logging.

## 5. Counting SQL statements at the JDBC/DataSource layer

To know precisely how many JDBC statements an endpoint sent, observe where Hibernate calls JDBC. Common tools include:

- DataSource proxy or JDBC instrumentation.
- P6Spy.
- datasource-proxy.
- APM agents with JDBC tracking.
- Custom instrumentation wrapping `DataSource`/`Connection`/`PreparedStatement`.

Tools at this layer can capture:

- SQL text generated by Hibernate.
- Operation type (`SELECT`/`INSERT`/`UPDATE`/`DELETE`).
- Execution counts.
- Execution durations.
- Batch sizes and `executeBatch` counts.
- Parameters if configured.
- Update counts.
- `ResultSet` open/read/close activity if supported.

Not every tool measures rows or bytes; verify specific tool capabilities.

### 5.1. Example endpoint log

An illustrative log may look like:

```text
requestId=abc-123
endpoint=GET /customers
jdbc.statements=4
  1. SELECT customer ...                 1.8 ms
  2. SELECT purchase_order WHERE ...     2.1 ms
  3. SELECT purchase_order WHERE ...     1.4 ms
  4. SELECT purchase_order WHERE ...     1.6 ms
response.rows=20
response.bytes=8450
```

From this log alone, you can immediately ask:

- Why are there three separate order queries?
- Is this N+1 or queries with distinct purposes?
- How many total rows were returned from the database?
- The 8,450-byte response looks small, yet was the JDBC result much larger?
- Could batching or a projection be used?

### 5.2. Be careful logging parameters

Parameters can contain emails, tokens, personal information, or sensitive data. In production, avoid logging full bind values unless proper protection, masking, retention, and access-control policies are in place.

SQL text and statement counts are usually enough to find most N+1 bugs. Enable bind logging only when necessary and in controlled environments.

## 6. Counting ResultSet rows: measure at the right layer

Rows returned from the database are not always available in a simple Hibernate counter.

One JDBC-level measurement approach instruments `ResultSet.next()` and counts each `true` return. When the cursor is exhausted, the success count equals the consumed row count.

However, distinguish:

- **Rows returned/available**: rows produced by the database for the result set.
- **Rows consumed**: rows actually read by the application/ORM via the cursor.
- **Rows materialized**: objects/tuples instantiated.
- **Rows affected**: rows updated/deleted by DML.

If the application streams and stops early, consumed rows will be lower than total rows the query could return. A proxy counting only `ResultSet.next()` measures cursor-read rows, without necessarily knowing remaining unread rows.

### 6.1. Do not rely on `ResultSet.getRow()` across all drivers

`ResultSet.getRow()` is not a portable way to count all rows in every result set, especially with forward-only cursors. It returns the current row position where supported by the driver, not the total row count of the query.

To count consumed rows, instrument `next()`. To know how many rows the database actually processed or produced, use execution plans / DBMS telemetry or suitable tracing tools.

### 6.2. Hibernate Statistics entity count is not JDBC row count

A join query might return 100 SQL rows while Hibernate creates just one root entity and a handful of unique child entities. Conversely, a projection returning 100 tuples causes 0 entity loads.

Hence:

```text
JDBC rows != Hibernate entity loads != collection elements != API response rows
```

When analyzing join multiplication, combine SQL/ResultSet observations with ORM entity/collection counters.

## 7. Measuring rows scanned by the database via execution plans

To understand how much work the database performs, inspect the SQL execution plan.

Example:

```sql
SELECT id, order_code, status
FROM purchase_order
WHERE customer_id = 42
ORDER BY id DESC;
```

An execution plan can reveal:

- Table scan vs. index scan.
- Which index was used.
- Estimated rows vs. actual rows.
- Loop iterations in a nested loop join.
- How many rows filters discarded.
- Whether sorts or hash aggregates consume high memory.
- Whether anything spills to disk.

Exact commands depend on the DBMS:

| DBMS | Common tools |
|---|---|
| PostgreSQL | `EXPLAIN`, `EXPLAIN (ANALYZE, BUFFERS)` |
| MySQL | `EXPLAIN`, `EXPLAIN ANALYZE` depending on version |
| SQL Server | Actual Execution Plan, Query Store, logical reads |
| Oracle | Explain Plan, SQL Monitor, execution statistics |

`EXPLAIN ANALYZE` in several DBMSs **actually executes the real query**. With `SELECT` there is less data-mutation risk than DML, yet it still consumes resources and can hold locks / generate load. With `UPDATE`/`DELETE`, understand exact semantics and use safe environments or transaction rollbacks per DBMS support.

### 7.1. Estimated rows vs. actual rows

The optimizer estimates row counts to pick a plan. If estimates diverge far from actual rows, there may be stale statistics, data skew, or hard-to-estimate predicates.

Example:

```text
Plan estimate: 10 rows
Actual rows:   50,000 rows
```

The query can be very slow because the optimizer picked a join order or access path based on bad estimates. Increasing Hibernate's batch fetch size will not fix database cardinality estimation errors.

### 7.2. Rows scanned does not equal rows returned

An index scan might read many index entries and filter down to a few rows. An aggregate might scan millions of records yet return one count row. Measuring rows returned reveals result set size; execution plans reveal DBMS processing cost.

## 8. Measuring result size instead of just counting rows

Two result sets both having 1,000 rows can differ vastly in size:

| Result | Rows | Columns | Example content |
|---|---:|---:|---|
| A | 1,000 | 3 | ID, status, timestamp |
| B | 1,000 | 25 | rich text, JSON, metadata |
| C | 1,000 | 5 | large LOB columns |
| D | 1,000 | 4 | long Unicode strings |

Counting rows alone fails to reflect network, heap, or serialization cost.

### 8.1. Size at the JDBC layer

The standard JDBC API provides no portable method returning total bytes transferred for a `ResultSet`. Options:

- Driver/database network-byte metrics if supported by the DBMS.
- APM or network instrumentation at the connection layer.
- Estimates based on column types, data lengths, and row counts.
- Measuring fetch time and consumed rows for relative comparison.
- Avoiding `SELECT`ing unneeded large columns.

When using LOB streaming, do not materialize the whole content just to measure it. You can count bytes read from the stream at the application consumption point, noting that measures bytes read by the app, not necessarily total bytes sent by the database.

### 8.2. Object size on the heap

A Java entity carries object headers, field references, collection wrappers, dirty-check snapshots, and related objects. Hence, 1 MB of SQL data can turn into many MBs of heap after materialization.

To observe:

- Heap profiling and allocation profiling.
- Java Flight Recorder (JFR).
- GC logs and heap usage.
- APM runtime metrics.
- Collection/object graph sizes in an isolated test.

Do not multiply column counts by average lengths claiming that is exact heap size. JVM object layout depends on version, compressed oops, alignment, and data types.

### 8.3. HTTP response size is another metric

If an endpoint returns DTO/JSON, measure payloads at the HTTP boundary:

- Uncompressed bytes.
- Compressed bytes if measuring network payload.
- Element count in response.
- Field count per element.
- Latency and throughput.

An endpoint with a huge JDBC result yet a heavily filtered DTO can still produce a small HTTP response; however, it already paid the query/materialization cost before filtering. Measure both the DB/JDBC layer and the HTTP layer.

## 9. Example comparing three ways to list customers

Suppose there are 50 customers, averaging 10 orders each. The endpoint displays only customer names and order codes.

### Approach A — Lazy collection in a loop

```java
List<Customer> customers = entityManager.createQuery(
    "select c from Customer c order by c.id",
    Customer.class
)
.setMaxResults(50)
.getResultList();

for (Customer customer : customers) {
    for (PurchaseOrder order : customer.getOrders()) {
        render(customer.getFullName(), order.getOrderCode());
    }
}
```

Without batching/caching, results may be:

- 1 `SELECT` fetching customers.
- 50 `SELECT`s fetching orders.
- 51 total statements.
- Roughly 500 order rows loaded.

### Approach B — Collection join fetch

```java
List<Customer> customers = entityManager.createQuery(
    "select distinct c from Customer c " +
    "left join fetch c.orders " +
    "order by c.id",
    Customer.class
)
.setMaxResults(50)
.getResultList();
```

In a simple unpaginated single-collection case:

- Potentially just 1 statement.
- Roughly 500 joined rows.
- Customer columns repeated alongside order rows.
- Hibernate merges entities/collections by identity.
- If collection fetch pagination is used, check correctness and how Hibernate handles it.

### Approach C — DTO projection

```java
public record CustomerOrderRow(
    Long customerId,
    String customerName,
    Long orderId,
    String orderCode
) {}
```

JPQL:

```java
List<CustomerOrderRow> rows = entityManager.createQuery(
    "select new com.example.CustomerOrderRow(" +
    " c.id, c.fullName, o.id, o.orderCode) " +
    "from Customer c " +
    "left join c.orders o " +
    "order by c.id, o.id",
    CustomerOrderRow.class
)
.setMaxResults(500)
.getResultList();
```

This can run one SQL query selecting only columns needed for display, without materializing a full entity graph. Still, the result contains one row per customer/order pair, and pagination requires care so groups are not sliced mid-customer if the UI paginates by customer.

### 9.1. Comparison cannot rely solely on statement count

| Metric | A: Lazy N+1 | B: Join fetch | C: DTO projection |
|---|---|---|---|
| Statements | Potentially 51 | Potentially 1 | Potentially 1 |
| SQL rows | Root + child queries | Joined rows | Root-child rows |
| Repeated columns | Fewer per query | Root columns repeated | Only selected columns, yet root values repeat per child |
| Entity materialization | `Customer` + `Order` | `Customer` + `Order` | DTO rows |
| Collections initialized | Yes | Yes | No persistent collections needed |
| Returned data | Entity graph | Entity graph | Projection |
| Risk | N+1 round-trips | Join multiplication / pagination | DTO mapping and paginating by the right unit |

On many list endpoints, DTO projections are a strong choice because they retrieve only needed data. Yet no single approach always wins: measure with real data and requirements.

## 10. A fast query does not mean a fast endpoint

Endpoints also incur non-SQL costs:

- Waiting for a connection pool connection.
- Transaction begin/commit and flush.
- Entity hydration and dirty-check snapshots.
- Lazy loading inside mappers/serializers.
- Business logic processing collections.
- JSON serialization.
- GC triggered by large object graphs.
- Network response transmission.
- Lock waits and contention.

For instance, SQL may run in 5 ms while loading 20,000 entities, DTO mapping takes 80 ms, and serialization takes 100 ms. Checking only query latency misses most of the cost.

Conversely, SQL taking 50 ms yet returning a small aggregate DTO can be cheaper than running 100 2-ms queries and materializing thousands of objects.

Measure latency per request and break down spans:

```text
HTTP request
  ├── connection acquisition
  ├── transaction / service
  │    ├── SQL statement 1
  │    ├── SQL statement 2
  │    └── entity hydration / mapping
  ├── DTO transformation
  └── JSON serialization / response
```

## 11. Separating SQL execution time from ResultSet fetch time

A JDBC statement can involve two distinct time windows worth watching:

1. Time spent calling execute until the database starts returning results.
2. Time spent as the application continues reading the `ResultSet` and transferring data.

Drivers may fetch data in batches/cursors. A query returning massive rows may execute quickly yet take long to consume completely.

If instrumentation measures only from `executeQuery()` until the method returns the `ResultSet`, it misses the time spent iterating the full cursor. Check whether your tool measures `ResultSet` iteration/fetch time.

With Hibernate streaming/scrolling, remember to close streams and resources properly:

```java
try (var stream = entityManager.createQuery(
        "select o from PurchaseOrder o order by o.id",
        PurchaseOrder.class
    ).getResultStream()) {

    stream.forEach(order -> process(order));
}
```

Exact streaming APIs and behavior depend on provider/version; streaming does not automatically guarantee server-side cursors or bounded heap if the driver/provider materializes differently.

## 12. Pagination as a way to control rows and result size

If the UI shows only 25 orders per page, let the database limit rows instead of loading everything and slicing in Java.

```java
List<PurchaseOrder> page = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "where o.status = :status " +
    "order by o.createdAt desc, o.id desc",
    PurchaseOrder.class
)
.setParameter("status", "PAID")
.setFirstResult(0)
.setMaxResults(25)
.getResultList();
```

This limits root results for a simple query. If the query fetches a to-many collection, pagination may not apply directly to roots as expected; Hibernate may have to paginate in memory or warn/error per configuration.

### 12.1. Measure both per-page rows and total count cost

A page query may return 25 rows, yet if the UI needs total record count, the framework may run an extra count query. Hence a paginated request often executes:

- Query fetching the page.
- Query counting total matching results.
- Secondary queries from association fetching if caused by mapping/query.

Count queries can be expensive even though they return one row. Inspect the count query's execution plan separately; do not judge it by result row count.

### 12.2. Keyset pagination for large datasets

Large offsets can force the DBMS to skip many rows before returning a page. Keyset pagination uses a cursor:

```java
List<PurchaseOrder> nextPage = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "where o.status = :status " +
    "and (o.createdAt < :lastTime " +
    "  or (o.createdAt = :lastTime and o.id < :lastId)) " +
    "order by o.createdAt desc, o.id desc",
    PurchaseOrder.class
)
.setParameter("status", "PAID")
.setParameter("lastTime", lastCreatedAt)
.setParameter("lastId", lastId)
.setMaxResults(25)
.getResultList();
```

Keyset pagination resumes directly from the last position, usually suiting feeds or large tables with stable sort order. It still requires matching indexes and a policy for rows inserted/deleted between page fetches.

## 13. Batch fetching: measure statement count and total rows together

Hibernate can batch lazy associations:

```java
import org.hibernate.annotations.BatchSize;

@OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
@BatchSize(size = 16)
private List<PurchaseOrder> orders = new ArrayList<>();
```

Or:

```properties
hibernate.default_batch_fetch_size=16
```

When a collection is accessed, Hibernate can load collections for a batch of customer IDs via SQL `IN`. This cuts statement counts compared to N+1.

However, batch size 16 does not mean loading only 16 orders. If 16 customers have 5,000 orders total, the query still returns 5,000 rows. Record all of:

- Statement count before/after.
- Rows returned.
- Collections initialized.
- Total entity load count.
- Duration and heap.

An optimization that reduces statements while spiking row counts excessively may fail to improve the endpoint.

## 14. EntityGraph and fetch joins must be measured on real queries

`@EntityGraph` describes associations to fetch:

```java
@EntityGraph(attributePaths = {"customer"})
Optional<PurchaseOrder> findWithCustomerById(Long id);
```

`JOIN FETCH` expresses it explicitly in JPQL:

```java
select o
from PurchaseOrder o
join fetch o.customer
where o.id = :id
```

Both can alter query count or entity fetches, yet neither guarantees identical SQL. Providers may choose joins, selects, or other strategies.

When testing a new fetch plan, compare:

- Statement count.
- `ResultSet` rows.
- Entity/collection loads.
- Size of selected columns.
- Query latency and fetch time.
- Heap and response size.
- Correctness of pagination and ordering.

Do not evaluate an `EntityGraph` merely by having fewer annotations or seeing one SQL line in logs.

## 15. SQL logging: helpful, yet no substitute for metrics

Hibernate can print SQL:

```properties
hibernate.show_sql=true
hibernate.format_sql=true
```

In Spring Boot applications, Hibernate's logging categories are normally used instead of relying on stdout. Exact configuration depends on Hibernate major version and logging framework.

SQL logs help spot:

- Repeated queries per ID.
- Unnecessary joins.
- Unneeded columns.
- Extra count queries.
- DML flushes running before `SELECT`s.
- `IN` batches or secondary queries.

However, text logs alone do not show:

- How many `ResultSet` rows were read.
- How many bytes crossed the network.
- How many rows the database scanned.
- Full fetch duration.
- Exact materialized entity counts.

Combine logs with JDBC instrumentation, Hibernate Statistics, and execution plans.

### 15.1. `StatementInspector` to observe SQL before execution

Hibernate provides the interface:

```java
import org.hibernate.resource.jdbc.spi.StatementInspector;

public class SqlInspector implements StatementInspector {

    @Override
    public String inspect(String sql) {
        // Record or classify SQL.
        // Return SQL unchanged if no modification is needed.
        return sql;
    }
}
```

You can register the inspector via Hibernate properties or bootstrap configuration. `StatementInspector` sees the SQL text prior to execution; it does not receive the `ResultSet` and does not count rows/bytes.

To correlate SQL with requests, use an appropriate correlation context. Inspectors are normally shared instances; avoid storing "current request" in a global mutable field since concurrent requests run simultaneously.

### 15.2. P6Spy and datasource-proxy

JDBC proxy libraries can log statements, execution times, and sometimes support `ResultSet` listeners. They are convenient for observing at the JDBC tier without editing individual repositories.

Before choosing one, verify support for your driver/JDK/framework versions, parameter masking, overhead, and metric export options. Never assume every library with "query logging" counts rows or bytes.

## 16. Measuring queries per request rather than globally

Global counters help track trends yet fail to tell which specific endpoint causes N+1.

A strong observability model:

```text
requestId=R-2026
route=GET /customers?page=0
duration_ms=148
jdbc_statement_count=3
jdbc_select_count=3
jdbc_write_count=0
resultset_rows_consumed=75
hibernate_entity_loads=50
hibernate_collection_fetches=0
response_items=25
response_bytes=6200
```

These fields are illustrative metric schema names, not standard Hibernate metric names. You can attach them to tracing spans or log events.

### 16.1. Correlation IDs

Each request carries a correlation ID. SQL spans attach to the request trace to reveal:

- Which queries ran during the request.
- Which queries took the most time.
- Whether many queries share an identical SQL pattern with differing bound IDs.
- Whether SQL occurred inside the repository, service, or serializer.
- Whether lazy queries fired after the service method completed.

With async processing, thread context does not automatically propagate across all executors; configure framework context propagation instrumentation.

### 16.2. Do not use full query text as a metric label

SQL containing literals or differing parameters creates extreme cardinality in metrics systems. Normalize query fingerprints / statement shapes and use sampled traces/logs for details. Metric labels should have bounded dimensionality.

## 17. Designing repeatable benchmarks

A useful benchmark controls data and runtime state. Suggested workflow:

### Step 1 — Pick a concrete use case

For example, a customer list endpoint, order detail, or summary report. Clearly define which response fields must appear and how many items are capped.

### Step 2 — Seed representative data

Do not create just 10 tiny rows. Data must reflect real distributions:

- Customers with average and worst-case order counts.
- Orders with varying line counts.
- Some customers with no associations.
- Realistic text/LOB lengths.
- Data skew, e.g., one tenant much larger than others.

### Step 3 — Fix the measurement environment

Record:

- Hibernate/JPA version.
- DBMS/version/dialect.
- JDBC driver.
- Isolation level.
- Connection pool.
- Cache settings.
- Batch sizes.
- Heap/JVM options.
- Thread count and concurrency.
- Dataset size.

### Step 4 — Measure cold and warm separately

Cold runs and warm runs differ due to:

- Fresh first-level cache vs. populated entities.
- Second-level cache hits/misses.
- Query cache.
- OS/database buffer caches.
- JVM JIT warm-up.
- Connection pool and prepared statement caches.

Never merge both states into one figure without noting them separately.

### Step 5 — Repeat multiple times and inspect percentiles

Run multiple iterations, discard warm-up properly, and report p50/p95/p99 rather than a single average. Keep workload and concurrency identical when comparing.

### Step 6 — Record DB, ORM, and response metrics together

A minimal benchmark table:

| Scenario | Statements | Rows consumed | Entity loads | Result / response size | p95 |
|---|---:|---:|---:|---:|---:|
| Lazy N+1 | 51 | 550 | 550 | 180 KB | 420 ms |
| Batch fetch | 5 | 550 | 550 | 180 KB | 170 ms |
| DTO projection | 1 | 500 | 0 entity graph | 70 KB | 95 ms |

These figures only illustrate presentation format. Never treat them as general performance expectations; real numbers depend on DBMS, data, indexes, drivers, and code.

## 18. Testing small and large datasets

A fetch plan may run fine on a 5-customer fixture yet collapse with 50,000 customers. Benchmarks should include at least three scales:

- **Small**: fast for functional tests and checking SQL shapes.
- **Typical**: near production distribution.
- **Worst-case**: largest valid root/collection to catch exploding graphs.

Specifically test outliers. One customer with 200,000 orders can stall an endpoint even when 99% of customers have 2 orders.

Never rely solely on average cardinality; test percentiles and business maximums.

## 19. Indexes and execution plans: low query counts can still be slow

For example, an endpoint filtering orders by customer and status:

```sql
SELECT id, order_code, status, created_at
FROM purchase_order
WHERE customer_id = ?
  AND status = ?
ORDER BY created_at DESC, id DESC
LIMIT 25;
```

Without a matching index, the database may scan many rows and sort before returning 25. A single SQL query is still slow.

A candidate index might be:

```sql
CREATE INDEX idx_order_customer_status_created
ON purchase_order(customer_id, status, created_at, id);
```

Optimal column ordering depends on DBMS, predicates, sort direction, selectivity, and workload. Inspect execution plans and logical reads before finalizing.

Also measure:

- Index scan/seek vs. table scan.
- Actual rows and loops.
- Buffer/cache reads.
- Sort/hash memory and spills.
- Lock waits.
- Plan changes across parameter values.

## 20. Cases where query counts are misinterpreted

### 20.1. One repository call followed by lazy queries later

The repository returns an entity. The mapper/serializer calls association getters and triggers SQL after the repository method finishes. Counting SQL only inside the repository span misses those queries.

Measure across the entire request or transaction boundary.

### 20.2. One JPQL query yet Hibernate emits secondary EAGER SELECTs

The root query lacks a fetch join for an `EAGER` association. Hibernate emits extra selects to fulfill fetch requirements. Reading the JPQL string is insufficient; inspect actual JDBC statements.

### 20.3. Auto-flush adds UPDATE before SELECT

If an entity is dirty and a query could be affected, Hibernate may auto-flush per flush mode. Query logs may show an `UPDATE` before `SELECT` even though repository code never called save on that line.

Do not misclassify every statement preceding a query as lazy loading.

### 20.4. IDENTITY emits INSERT early

Some generators require the database to assign identifiers, so `persist` may emit SQL before a general flush. When counting queries, separate DML from `SELECT`s.

### 20.5. Caching lowers SQL counts while data processing remains

Cache hits cut DB round-trips, yet Hibernate still must materialize or return objects, mappers still run, and responses still serialize. Measure latency/heap too, not only SQL.

### 20.6. Batch statements are not single SQL statements

JDBC batching can send many commands in a single batch execution. Distinguish `executeBatch` calls, statements inside the batch, and rows affected. A metric counting method invocations may not equal logical DML command counts.

## 21. Choosing metrics by investigation question

| Question | Metrics / tools to inspect |
|---|---|
| Is there N+1? | JDBC `SELECT` count, repeated SQL fingerprints, query traces |
| Does a join multiply rows? | `ResultSet` row count, execution plan actual rows, entity load counters |
| Is the database scanning too many rows? | `EXPLAIN ANALYZE` / actual plan, logical reads, buffers |
| Is the entity graph too big? | Hibernate entity/collection load counters, heap profiling |
| Is the `ResultSet` heavy? | Rows consumed, selected columns, driver/network metrics |
| Is the API response too big? | Response item count and bytes at HTTP boundary |
| Query is fast yet endpoint is slow? | Distributed trace, mapping/serialization time, GC/heap |
| Query count increased after deploy? | Per-request SQL metrics and fingerprint comparison |
| Is caching helping? | Cache hits/misses, cold/warm benchmarks, DB load |
| Is pagination inefficient? | Actual plan, offset cost, rows read vs. rows returned |

No single dashboard answers every question. Pick the right tool for the layer showing the bottleneck.

## 22. Example: investigating an endpoint with N+1

Suppose logs show:

```text
GET /customers
  SELECT customer ...                  1 time
  SELECT purchase_order ...            30 times
  response items                       30
```

Steps:

1. Confirm all 30 order queries share the same SQL shape differing only in the bound customer ID parameter.
2. Confirm the `orders` collection is initialized inside the mapper/controller.
3. Measure rows per query and total rows.
4. Verify whether the endpoint genuinely needs order details or only counts.
5. If all orders for the customer page are needed with moderate cardinality, consider batch fetching or fetching by ID set.
6. If only counts are needed, use a projection/`COUNT`.
7. If only a few recent orders are needed, run a sorted and limited child query.
8. Re-run cold/warm benchmarks on the same dataset and compare statements, rows, bytes, and p95.

Do not just switch `LAZY` to `EAGER`. That can convert N+1 into secondary `EAGER` selects or massive joins without matching actual data needs.

## 23. Example: investigating a massive JOIN query

Logs show:

```text
GET /customer/42
  SELECT customer
    LEFT JOIN purchase_order
    LEFT JOIN address
    LEFT JOIN customer_tag
  statement count = 1
  result rows = 24,000
  response items = 1 customer
```

This endpoint is not optimal just because statement count equals 1.

Investigation steps:

- Calculate cardinality for each collection.
- Determine row multiplication from the joins.
- See which columns repeat across every row.
- Check how many entities/collection elements Hibernate materializes.
- Determine whether the screen truly needs all collections simultaneously.
- Split queries per branch or use DTOs/projections.
- Paginate large collections independently.
- Compare total bytes and heap before/after.

A fetch plan with 3 small queries, each pulling just the needed branch, can be faster and steadier than a single join returning 24,000 rows.

## 24. Avoiding noisy measurements

When measuring, prevent debugging tools from altering the behavior under observation:

- Entity `toString()` can touch lazy associations.
- IDE debuggers can evaluate getters.
- Bind parameter logging adds overhead and leaks sensitive data.
- Parallel tests skew global Hibernate Statistics.
- Unclosed transactions hold connections/locks and persistence contexts.
- Warm second-level caches between runs lower query counts.
- JIT warm-up makes early runs slower.
- Tiny datasets hide N+1 and severe join multiplication.
- Connection pools hide connection-open latency yet cause waits under high load.

Define benchmark conditions upfront and record key configuration parameters.

## 25. Measurement checklist for a fetch plan change

For every endpoint being optimized, capture a baseline before modifying anything:

| Item | What to record |
|---|---|
| Use case | Route/service and required output data |
| Dataset | Root count, average and outlier collection cardinalities |
| Mapping | `LAZY`/`EAGER`, association types, batch/entity graphs |
| Query plan | JPQL/HQL/native SQL and actual generated SQL |
| Statement count | `SELECT`, `INSERT`, `UPDATE`, `DELETE` tracked separately |
| Rows | `ResultSet` rows, rows consumed, rows scanned if available |
| ORM loads | Entity load/fetch, collection load/fetch |
| Payload | JDBC/result bytes if available, DTO/HTTP response bytes |
| Timing | SQL execute/fetch, service, serialization, p50/p95/p99 |
| Runtime | Heap, GC, CPU, connection pool waits |
| Cache | First-level, second-level, query cache; cold/warm |
| Correctness | Pagination, ordering, duplicate roots, transaction semantics |

After changing the fetch plan, re-run the same scenario and compare. A good improvement reduces target costs while preserving data accuracy, pagination, and business semantics.

## 26. Practice A — Comparing N+1, batch fetch, and projection

Suppose there are 40 customers, each with 8 orders. The endpoint displays customer code and order count.

### Approach 1

```java
List<Customer> customers = entityManager.createQuery(
    "select c from Customer c order by c.id",
    Customer.class
).getResultList();

for (Customer c : customers) {
    System.out.println(c.getOrders().size());
}
```

If lazy collections initialize individually with no optimization, this can emit 1 root query + 40 collection queries. Total order rows read may be 320.

### Approach 2

Set an appropriate batch fetch size on `orders`. Collection statement counts can drop to a few batches, yet total order rows read can remain 320 if all collections load.

### Approach 3

```java
public record CustomerOrderCount(
    Long id,
    String code,
    long orderCount
) {}
```

Query:

```java
List<CustomerOrderCount> rows = entityManager.createQuery(
    "select new com.example.CustomerOrderCount(" +
    " c.id, c.customerCode, count(o.id)) " +
    "from Customer c left join c.orders o " +
    "group by c.id, c.customerCode",
    CustomerOrderCount.class
).getResultList();
```

The aggregate query can return 40 DTO rows without initializing collection entities. The database still computes the aggregate across matching orders.

### Questions

1. Why does Approach 2 cut statement counts without necessarily cutting rows?
2. Why can Approach 3 reduce entity materialization and response size?
3. Looking only at query count, can you conclude Approach 3 is always faster?
4. What additional metrics should be measured to understand the DB cost of `COUNT`/`GROUP BY`?

**Suggested answers:** Measure actual rows/plan, index reads, aggregate duration, statement count, entity loads, heap, and payload. Projections cut ORM materialization yet the database still processes source data.

## 27. Practice B — One statement yet massive result set

A fetch join query:

```java
select distinct c
from Customer c
left join fetch c.orders
left join fetch c.addresses
where c.id = :id
```

Suppose the customer has 120 orders and 15 addresses.

**Questions:**

1. Estimate how many joined rows can appear.
2. How many root `Customer`s might Hibernate return?
3. Why does root entity count not reflect JDBC row count?
4. How could the query be split?

**Suggested answers:** The join can create up to 1,800 row combinations before accounting for nulls/special cases; Hibernate can merge them into one root `Customer`. You can query the customer first and query orders and addresses separately, or paginate each collection as needed.

## 28. Practice C — Reading an execution plan

Query:

```sql
SELECT id, order_code, status
FROM purchase_order
WHERE customer_id = ?
  AND status = ?
ORDER BY id DESC
LIMIT 25;
```

The plan shows 20 estimated rows yet 80,000 actual rows examined before limiting.

**Questions:**

1. Why is the query slow even though it returns only 25 rows?
2. Which index should be inspected?
3. Does Hibernate fetch mode fix optimizer estimation errors?
4. After adding an index, what should be benchmarked?

**Suggested answers:** The database may scan/filter/sort many rows prior to the limit. Check indexes matching predicates and ordering, table statistics, and actual plans. Fetch annotations do not fix optimizer estimates. Measure logical reads, actual rows, latency, statement count, result bytes, and p95.

## 29. Project application principles

- **Never infer performance from annotations.** Inspect actual SQL executed for the exact use case.
- **Count logical queries and JDBC statements separately.** One JPQL query can trigger multiple secondary SQL statements.
- **Measure rows returned, rows scanned, and rows consumed separately.** They are not synonymous.
- **Count materialized entities/collections.** A join can return many rows while creating few root entities.
- **Measure data size at the right layer.** JDBC bytes, heap size, and HTTP payloads are distinct metrics.
- **Use Hibernate Statistics for ORM visibility**, JDBC/DataSource instrumentation for statement counts, and execution plans to understand the database.
- **Attach metrics to requests/traces**, avoiding global resets under concurrent traffic.
- **Fix dataset, caches, transactions, and concurrency when benchmarking.**
- **Test outlier cardinality**, not only average datasets.
- **Weigh N+1 against join multiplication.** Cutting statements can spike rows and bytes.
- **Use projections, `COUNT`, `EXISTS`, and pagination** when the use case does not need the entire entity graph.
- **Watch latency, heap, GC, and response size**, because SQL is not the whole request duration.
- **Re-run the same benchmark after changes**, confirming performance improves without breaking correctness.

When evaluating a fetch plan, ask three questions first: **how many statements are sent, how many rows must the database and JDBC process, and how much data does the application actually receive and retain?** Annotations only hint at how Hibernate may load data; measurements from the ORM, JDBC, and database reveal the true cost of the use case.
