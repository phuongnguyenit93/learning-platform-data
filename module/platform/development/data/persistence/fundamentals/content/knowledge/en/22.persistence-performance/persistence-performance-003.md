# Detecting Database Access Exceeding Business Requirements

In the **Performance** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, a Java application can run slowly even when each individual SQL statement takes very little time. A common cause is that **one business operation triggers more database round trips than necessary**: fetching a list of orders and then querying each order's details, checking the same condition repeatedly across layers, or executing hundreds of single-row `INSERT` statements instead of processing in batches.

Detecting this requires looking from **a use case with a specific business outcome** down into persistence calls, rather than hunting only for "the slowest SQL query." A query taking 2 ms yet called 500 times within a single request can cost far more than one well-designed query taking 30 ms. Conversely, forcing everything into one gigantic SQL query can also cause excessive data loading, long locks, or violated business conditions.

The goal is to find **accesses that are redundant relative to the data and guarantees a use case genuinely needs**, then reduce them while preserving transactions, isolation, authorization, write outcomes, retries, and operability. This lesson illustrates concepts with JDBC, Spring JDBC, JPA/Hibernate, PostgreSQL, and practical observability techniques.

## 1. What Does Access "Exceeding Requirements" Mean?

There is no fixed threshold such as "each HTTP request may execute at most three SQL queries." A simple authentication check may need only one read, whereas a multi-table write transaction may need several SQL statements to ensure atomicity and record history.

**Database access exceeding business requirements** is the portion of read/write/coordination work against the database that can be reduced or consolidated **without sacrificing**:

- Data genuinely needed to return the result.
- Business invariants and access permissions.
- Atomicity of changes.
- Concurrency control, isolation, and conflict detection.
- Idempotency, auditing, and reconciliation mechanisms for ambiguous commits.
- Consistency/freshness contracts expected by API consumers.

Example of an API returning 20 orders, each with customer name and total amount:

| Approach | Approx. SQL count | Notes |
| --- | ---: | --- |
| 1 SQL for list + 20 SQL for customers + 20 SQL for lines | 41 | Suspected **N+1 across two associations**. |
| 1 SQL for list + 1 SQL loading customers + 1 SQL for totals per order | 3 | Can satisfy the same data if designed properly. |
| 1 SQL joining all tables returning thousands of duplicate rows | 1 | Fewer round trips, yet may **over-fetch** heavily. |
| 2–4 SQL queries with proper pagination and projection | 2–4 | Often better than one huge join query. |

**Fewer SQL statements do not automatically mean better performance.** Evaluation must consider total latency, bytes transferred, server work, concurrency, and correctness.

## 2. Measure the Right Unit: Queries, Round Trips, Rows, and Business Operations

Saying "the application hits the database 100 times" is ambiguous. Agree on what is being counted.

| Unit | Meaning | Example |
| --- | --- | --- |
| **Use-case invocation** | One business operation execution. | `GET /orders?customerId=...`. |
| **SQL execution** | One statement execution. | `SELECT ... WHERE order_id=?`. |
| **Network round-trip** | One exchange waiting on the network. | One or more statements depending on driver/protocol/batching. |
| **Prepared-statement execution** | Execution of a prepared statement. | A query repeated inside a `for` loop. |
| **Rows returned** | Rows sent from database to application. | A join returning 20,000 rows to build 20 DTOs. |
| **Rows examined/visited** | Scanning work inside the execution plan. | Scanning millions of rows to return 20 rows. |
| **Logical block accesses** | Data/index pages processed by the engine. | Buffer pool cache hits. |
| **Physical I/O** | Actual reads/writes hitting storage devices. | Misses from both DB buffers and OS cache. |
| **Connection acquisitions** | Borrows of a JDBC connection from the pool. | One transaction holding one connection across many SQL calls. |

These units **are not interchangeable**. One transaction using one connection can run 100 SQL queries; one SQL query can read huge numbers of pages; a batch API may cut round trips while the server still processes each row. Measure query count, query latency, data volume, and server cost separately.

### Tracing Along a Request Path

```text
Client calls GET /customers/42/orders
                 |
                 v
            Controller
                 |
                 v
        OrderApplicationService
                 |
        +--------+---------+
        |                  |
   OrderRepository    CustomerRepository
        |                  |
        v                  v
      SQL A          SQL B, C, D ...
        |
        v
      ORM maps Order
        |
        +-- foreach Order: lazy-load lines
        |       SQL E, F, G ... (N+1)
        |
        v
      JSON response
```

Looking only at a method name like `findAllByCustomerId(...)`, a developer might assume one repository call equals one query. Lazy loading during DTO mapping or JSON serialization can run additional SQL **afterward**, even after the business service has finished if session configuration permits.

## 3. Set an "Access Budget" per Use Case, Not by Guesswork

A pragmatic practice is defining a **query budget** for critical use cases. It serves as a **regression detection criterion**, not a universal requirement-independent ceiling.

Hypothetical system example:

| Use case | Required data | Query pattern to inspect | Abnormal signal |
| --- | --- | --- | --- |
| View product details | SKU, name, display price, status | Single projection or justified reads. | Every attribute triggers another query. |
| List of 25 orders | 25 items, total amount, customer name | Page query + batched related data; count only if contract requires. | Increasing page size 25→50 adds ~25 SQL queries. |
| Reserve inventory | Condition check and atomic write | Conditional update, storing result/idempotency inside transaction. | Repeated reads/re-checks followed by unguarded update. |
| Import 2,000 rows | Validation, persistence, error report | Batch/chunk tuned for resources and correctness. | 2,000 separate network trips for batchable SQL. |
| Summary report | Grouped dimensions, sums/counts | SQL aggregate/projection or purpose-built pipeline. | Loading all entities into JVM just to sum one column. |

Explicitly decide **the purpose of each access**: display reading, authorization check, concurrency locking, audit logging, outbox, or reconciliation. Reads protecting invariants **are not automatically redundant**, even when touching the same table.

Verify budgets against **input size**. For paginated endpoints of 20/50/100 items, the query-count curve reveals whether cost scales per entity.

## 4. N+1 Queries: Classic Sign of Data-Scaled Access

**N+1** occurs when one query fetches a set of N parent objects, and then one extra query runs for each individual object.

```text
1 SQL loads 100 orders
  + 1 SQL loads lines for order #1
  + 1 SQL loads lines for order #2
  ...
  + 1 SQL loads lines for order #100
  = 101 SQL executions
```

Illustrative example with JPA/Hibernate:

```java
import java.util.List;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderReadService {
    private final OrderRepository orders;

    public OrderReadService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    public List<OrderSummary> findSummaries(long customerId) {
        return orders.findByCustomerId(customerId).stream()
                .map(order -> new OrderSummary(
                        order.getId(),
                        order.getLines().size()
                ))
                .toList();
    }
}
```

Assuming `OrderRepository.findByCustomerId(...)` returns `Order` entities, `Order.lines` is lazy-loaded, and no suitable batch fetching or second-level cache is active, each `getLines().size()` call **may** trigger a separate SQL query. Exact behavior depends on mapping, caching, ORM version, and fetch strategy.

Never conclude solely from reading code that 101 SQL statements definitely execute. Always **measure actual executed SQL** with the active mappings, data, and config. If the collection is already fetched via an entity graph or batch fetching, actual query count will differ.

### Why Does N+1 Become Severe Under Load?

Suppose a request displays 50 orders and the ORM issues 51 SQL statements. At **200 requests/second**, this use case alone can generate roughly:

```text
51 SQL/request × 200 requests/second = 10,200 SQL executions/second
```

If redesigned down to 3 SQL/request for the same hypothetical workload:

```text
3 SQL/request × 200 requests/second = 600 SQL executions/second
```

This is an illustrative multiplication, **not a measured benchmark**. Actual total cost also depends on row counts, execution plans, and transferred bytes. Still, it shows why even 1–2 ms SQL queries create heavy pressure when called repeatedly.

## 5. Detecting N+1 by Correlating SQL Count with Item Count

Test the same endpoint with N = 1, 5, 20, 50 orders having similar related data. Record SQL counts and latency:

| N orders | Hypothetical SQL count | Approximate formula | Likelihood |
| ---: | ---: | --- | --- |
| 1 | 2 | 1 + N | List query then per-order query. |
| 5 | 6 | 1 + N | Possible N+1. |
| 20 | 21 | 1 + N | Inspect call sites inside loop. |
| 50 | 51 | 1 + N | Quantitative evidence of N+1. |

If a `customer` association is also read separately per order, query count can reach `1 + 2N`, or fewer if multiple orders share a customer served from the identity map/cache.

Common N+1 hotspots:

- `for` loops calling a repository per ID.
- ORM lazy collections accessed while constructing DTOs.
- Serializing entities directly to JSON so serializers invoke lazy getters.
- Default-eager JPA `@ManyToOne` mappings lacking an intentional fetch plan.
- Per-row validation calling `existsBy...` or `findBy...`.
- GraphQL resolvers querying per field/record instead of batch loading.
- Calling SQL functions or stored procedures item by item from the application.

The **strongest observational signal** is SQL count scaling proportionally with processed items when business logic actually needs a batch-readable dataset.

## 6. Reducing N+1: Choosing the Right Data Loading Strategy

No single fix fits every relationship. Common options:

| Strategy | How it works | Considerations |
| --- | --- | --- |
| **Fetch join** | Loads entities with associations via join in one query. | Multiplies rows on collections; pagination may break or perform poorly. |
| **Entity graph** | Declares associations to load for a use case. | Measure actual SQL and control graph size. |
| **Batch fetching** | ORM loads multiple lazy associations in fewer batched queries. | Still uses multiple queries and may over-fetch; provider-dependent. |
| **DTO projection** | Queries exact fields needed for the response. | Mapping and grouping/aggregation must be exact. |
| **Bulk fetch by IDs** | Queries parent IDs then loads child data for the ID set. | Handle chunking, ordering/empty results, parameter counts, and DB limits. |
| **Aggregate SQL** | Computes counts/sums/groups inside the database. | Verify filters and business rules; never aggregate across tenant scopes. |

### Two-Phase Solution When Paginating Collections

For an endpoint returning **one page of orders and the line count per order**, you can:

1. Select 25 order IDs matching filters with deterministic ordering and pagination on the **orders table**.
2. Query line counts or related data for **exactly those selected IDs**.
3. Merge by order ID in Java while preserving the initial page order.

PostgreSQL SQL example:

```sql
-- Step 1: paginate orders with filters and deterministic ordering.
SELECT id, created_at, status
FROM orders
WHERE customer_id = :customer_id
ORDER BY created_at DESC, id DESC
LIMIT :page_size OFFSET :offset;

-- Step 2: fetch line counts for IDs actually on the page.
SELECT order_id, COUNT(*) AS line_count
FROM order_lines
WHERE order_id IN (:order_ids)
GROUP BY order_id;
```

`:order_ids` represents a parameter list safely expanded/bound by the query library; raw JDBC does not automatically understand `IN (:order_ids)`. Skip step 2 if the ID set is empty; for large lists, use array binding or chunk according to driver/DB limits.

Never `LEFT JOIN FETCH order.lines` on a collection and apply pagination without checking how the ORM handles it. Joining multiplies rows, and some ORM configs paginate in memory or warn/fail when collection fetch is combined with limits. **Paginating parent IDs first and loading children by IDs** is usually easier to control.

### DTO Projection When Only Totals Are Needed

If the response needs only `lineCount`, there is no need to load every `OrderLine` object into the heap. An aggregate SQL query can be used:

```sql
SELECT o.id,
       o.created_at,
       COUNT(ol.id) AS line_count
FROM orders AS o
LEFT JOIN order_lines AS ol ON ol.order_id = o.id
WHERE o.customer_id = :customer_id
GROUP BY o.id, o.created_at
ORDER BY o.created_at DESC, o.id DESC
LIMIT :page_size;
```

This works if filter/group/order semantics fit and the query plan is acceptable. Joining multiple 1-to-N relationships can **duplicate child rows and skew `COUNT`/`SUM` results** if unhandled. A single aggregate query is not always superior to two clear queries.

## 7. Repeated Queries That Are Not N+1: Reading the Same Data Multiple Times

A use case can read the same record repeatedly because layers do not share already-fetched data:

```text
Controller:  existsById(orderId)       → SQL 1
Service:     findById(orderId)         → SQL 2
Policy:      loadOrderStatus(orderId)  → SQL 3
Repository:  SELECT status ...         → SQL 4
             UPDATE orders ...         → SQL 5
```

Some reads may be warranted depending on isolation, security, and transaction boundaries. Often, however, extra reads exist merely to check existence before reading the same row again, or because data was prematurely collapsed into a `boolean`.

Remediation approaches:

- Have the application service load **one data snapshot sufficient for domain policies**, instead of every policy opening the repository independently.
- Push invariants that must hold **at write time** into an atomic `UPDATE ... WHERE ...`.
- Clearly distinguish `not found`, `forbidden`, `condition failed`, and `concurrent modification` outcomes.
- Never mask redundant reads behind an in-memory cache lacking a consistency policy.

For example, to check "does any record satisfy a condition," consider `EXISTS` rather than loading all rows or counting exact rows:

```sql
-- When only checking whether at least one row exists:
SELECT EXISTS (
    SELECT 1
    FROM active_sessions
    WHERE user_id = :user_id
      AND expires_at > CURRENT_TIMESTAMP
);

-- COUNT(*) fits when the exact count is genuinely needed.
SELECT COUNT(*)
FROM active_sessions
WHERE user_id = :user_id
  AND expires_at > CURRENT_TIMESTAMP;
```

Do not assume `EXISTS` is always faster in every execution plan; it expresses the intent that **only one matching row is needed**, allowing the planner to short-circuit where appropriate.

## 8. Read-Before-Write: Redundant Access or Business Protection?

A pattern prone to both extra queries **and race conditions**:

```text
SELECT available FROM inventory WHERE sku = :sku
if available >= quantity:
    UPDATE inventory
    SET available = available - :quantity
    WHERE sku = :sku
```

Two requests can both read `available = 5` and both subtract `4`. Cutting from two queries to one not only improves performance, it can **strengthen the invariant** when rewritten as a conditional update:

```sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE sku = :sku
  AND status = 'ACTIVE'
  AND available >= :quantity;
```

The application must verify **affected row count = 1**. A result of 0 only means the combined predicate failed at write time; it does not alone distinguish out-of-stock from discontinued SKU.

If the request must also insert `reservations` and record an idempotency key, these steps belong in one transaction:

```text
BEGIN
  prevent duplicates via UNIQUE(request_id) or equivalent protocol
  conditional inventory UPDATE
  INSERT reservation / business result / outbox if needed
COMMIT
```

**Never drop genuinely needed reads** for complex policy checks, authorization, or cross-checking if a single `UPDATE` cannot capture full semantics. For multi-row invariants, address isolation, shared locks, or `SERIALIZABLE` transactions with retries; a locally optimized single update does not automatically prevent *write skew*.

The goal is **minimizing unnecessary accesses while preserving business decisions**, not skipping checks to get a low query count.

## 9. Batching: Avoiding One Network Round Trip per Row

Importing 2,000 records via JDBC might run 2,000 individual `INSERT` statements. Each submission incurs driver, parse/bind, network, and database overhead depending on driver execution.

JDBC supports batching:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.List;
import javax.sql.DataSource;

public final class ProductBatchWriter {
    private final DataSource dataSource;

    public record Item(String sku, String name) {}

    public ProductBatchWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void insertItems(List<Item> items) throws SQLException {
        if (items.isEmpty()) {
            return;
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try (PreparedStatement statement = connection.prepareStatement(
                    "INSERT INTO products(sku, name) VALUES (?, ?)")) {

                int queued = 0;
                for (Item item : items) {
                    statement.setString(1, item.sku());
                    statement.setString(2, item.name());
                    statement.addBatch();

                    if (++queued == 200) {
                        statement.executeBatch();
                        statement.clearBatch();
                        queued = 0;
                    }
                }
                if (queued > 0) {
                    statement.executeBatch();
                }

                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }
}
```

The example uses a **batch size of 200 within a single transaction** for the whole list; 200 is illustrative only. Drivers/databases transmit batches differently, so **200 `addBatch` calls do not automatically equal one network packet or one SQL statement**. Always measure actual round trips and throughput.

Trade-offs:

- Overly large transactions hold locks longer and increase WAL/redo, memory, commit latency, and rollback cost.
- Splitting into multiple transaction chunks limits blast radius, yet changes atomicity: the import is no longer "all or nothing."
- On `BatchUpdateException`, inspect results per driver contract and transaction state; never assume all or no rows were written.
- Retrying after an ambiguous commit requires **idempotency keys**; re-running the batch with fresh IDs can duplicate data.
- In JPA/Hibernate, ID generation strategy, insert/update ordering, flush timing, and persistence context affect batching; inspect generated SQL and memory usage.

Batching optimizes **delivering valid operations to the database**, not replacing validation, unique constraints, or transactions.

## 10. Converting Query Loops into Set-Based Operations

Suppose a service must check the status of 300 SKUs. The expensive approach:

```java
for (String sku : skus) {
    ProductStatus status = repository.findStatusBySku(sku);
    // ...
}
```

If each `findStatusBySku` emits one SQL query, 300 SKUs generate roughly 300 SQL calls. A set-based read:

```sql
SELECT sku, status, available
FROM inventory
WHERE sku IN (:sku_list);
```

The application maps results to `Map<String, ProductStatus>` and matches each SKU. For long lists, chunk or use array binding/temporary tables supported by the DBMS and driver.

Handle edge cases accurately:

- Missing SKUs: set queries return only **found** rows; do not assume missing keys receive default rows.
- Duplicate SKUs in input: the query may return one row; if business logic tracks multiple input positions, preserve the mapping.
- Ordering: `IN` queries do not guarantee preserving input order without `ORDER BY`/application mapping.
- Tenant/authorization: apply tenant and permission predicates properly; never let a batch read across unauthorized records.
- Concurrent mutations: one set query usually sees a more consistent view than many time-spread queries, though snapshot semantics still depend on isolation and DBMS.

In GraphQL where many resolvers request records by ID, patterns like *DataLoader/batch loading* coalesce requests within the execution batch. Still, caches/batch loaders must be scoped per request or authorization context; never serve one user's data to another.

## 11. Over-Fetching: Fewer Queries Yet Reading Too Much Data

Optimizing query counts while ignoring data volume can trade one problem for another.

Suppose an API needs only `id, title, price`, yet the repository runs:

```sql
SELECT *
FROM products
WHERE category_id = :category_id;
```

If the table has long descriptions, large JSON metadata, or tens of thousands of products, the app reads and deserializes large unused payloads. A bounded projection:

```sql
SELECT id, title, price
FROM products
WHERE category_id = :category_id
  AND status = 'ACTIVE'
ORDER BY updated_at DESC, id DESC
LIMIT :page_size;
```

Costs to measure: row count, response bytes, driver fetch time, heap allocation, GC, and database blocks touched. The SQL query might still scan extra internal data depending on indexes/plans, yet shrinking payload yields verifiable savings.

### Joining Multiple 1-to-N Relationships

Suppose 100 orders each have 10 lines and 5 notes. Joining both collections in one query can yield:

```text
100 orders × 10 lines × 5 notes = 5,000 joined rows
```

These rows repeat order and line data, causing **Cartesian product amplification**. Two or three set queries can transfer far less data than one massive join.

When joining to aggregate, remember `COUNT` or `SUM` can also be multiplied across unrelated 1-to-N joins, producing **incorrect business numbers**, not just slow queries. Never trade accurate counts for a lower query count.

## 12. Caching Reduces Accesses, Yet Must Respect Consistency

JVM/Redis caches or ORM second-level caches can reduce SQL calls. However, **eliminating redundant queries** and **serving potentially stale copies** are two distinct decisions.

Public catalog data can often be cached with sensible keys and TTLs; however, inventory checked before confirming an order or balances checked before spending **must not trust a display cache** when the database is the authoritative source for that decision.

| Access type | Can cache help? | Must preserve |
| --- | --- | --- |
| Infrequently changing, read-heavy catalog | Often yes. | TTL, invalidation, and fallback on cache failure. |
| Projection re-read by many requests | Possibly. | Keys including all parameters, tenant, and needed data version. |
| Inventory check before decrement | Display/advisory only. | Final decision guarded in transaction/conditional write. |
| Reconciling ambiguous commit outcome | Must read authoritative source. | Never infer "uncommitted" from a cache miss or lagging replica. |
| Sensitive permission checks | Weigh carefully. | Permission revocation and tenant isolation; cache hits must not bypass authz. |

Caching introduces **stampedes**: when a hot key expires, concurrent requests miss simultaneously and flood the DB. Beyond counting SQL under steady load, test cold caches, eviction, Redis timeouts, multi-pod misses, and stale-write races after invalidation.

### DB Buffer Pool Does Not Replace Application Caching

A query reading pages already in PostgreSQL `shared_buffers` is still **one SQL execution**. DB buffer hits avoid disk I/O; they do not turn the query into "no DB access." High `blks_hit` therefore never proves N+1 is gone.

Conversely, cutting redundant SQL in the application reduces DB CPU, round trips, and active connections even when the buffer hit ratio is already very high.

## 13. Observing in Java: Counting Accesses per Request/Use Case

To catch excessive access, instrument at the **persistence boundary** and correlate to each use case:

```text
HTTP / message / batch span
      |
      +-- useCase = listCustomerOrders
      +-- requestId / traceId / tenant (sanitized)
      |
      +-- JDBC call #1  SELECT orders
      +-- JDBC call #2  SELECT order_lines...
      +-- JDBC call #3  SELECT order_lines...
      ...
      +-- JDBC call #51 SELECT order_lines...
      |
      +-- metrics:
             sql.executions = 51
             sql.duration.total = ...
             sql.rows.fetched = ...
             app.response.p95 = ...
```

Suitable instrumentation options:

- **SQL logging** from Hibernate, drivers, or proxies to spot repeated SQL templates; enable under controlled environments or sampling since full logging is costly.
- **Hibernate Statistics** to count prepared statements and entity/collection fetches in appropriate scopes.
- **DataSource instrumentation/proxies** to count executions, batches, and JDBC SQL durations with trace correlation.
- **Micrometer/OpenTelemetry** to link request/use-case metrics with DB spans; check instrumentation versions and tracing backends.
- **Application-level counters** on semantically clear read paths, e.g., `orders.loaded`, `orderLines.batchFetch`.

**Never log sensitive bind values** such as passwords, tokens, card numbers, or personal data. Record normalized SQL patterns and parameter/row counts instead. Keep metric cardinality bounded: never use `requestId` or raw SQL strings as long-lived metric labels, which explode time-series counts.

### Three Metric Layers to View Side-by-Side

| Layer | What to inspect | Why |
| --- | --- | --- |
| Application/JDBC | SQL executions per use case, round trips, duration, rows, transaction boundaries. | Detect N+1, repeated reads, and input-proportional query counts. |
| Connection pool | Active, idle, pending, acquisition latency, hold time. | Distinguish pool queuing from many/slow SQL statements. |
| DBMS/storage | Calls per SQL pattern, rows, CPU, I/O, lock waits, buffer reads, WAL. | Identify server-side impact and bottleneck category. |

A single HTTP request may execute SQL across multiple threads or services. Counting only on the current thread misses async callbacks; counting only globally on the DB makes attribution to specific use cases hard. Tracing and span context bridge them when context propagation is configured properly.

## 14. Hibernate Statistics: A Regression Detection Tool in Tests

Hibernate provides statistics APIs on `SessionFactory` when enabled. In Spring Boot with Hibernate, collection can be enabled in test configuration:

```yaml
spring:
  jpa:
    properties:
      hibernate.generate_statistics: true
```

In sequential tests with a single `SessionFactory`, you can assert:

```java
import jakarta.persistence.EntityManagerFactory;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertTrue;

class OrderQueryBudgetTest {
    // Fields initialized/injected by test configuration.
    private EntityManagerFactory entityManagerFactory;
    private OrderReadService orderReadService;

    @Test
    void listOrdersShouldNotGrowLinearlyWithOrderCount() {
        SessionFactory sessionFactory =
                entityManagerFactory.unwrap(SessionFactory.class);
        Statistics stats = sessionFactory.getStatistics();
        stats.clear();

        orderReadService.findSummaries(42L);

        long statements = stats.getPrepareStatementCount();
        assertTrue(statements <= 4,
                "Unexpected SQL executions: " + statements);
    }
}
```

This is an **illustrative skeleton**, not a standalone runnable test: it requires a Spring test context, fixture data, dependency injection, transaction boundaries, and `SessionFactory` setup. `getPrepareStatementCount()` reflects prepared statements recorded per provider/config, not exact network round trips.

**Important:** Hibernate Statistics are generally scoped to the **`SessionFactory`, not an isolated request**. Calling `clear()` and measuring during parallel tests or concurrent DB traffic yields noisy numbers. Restrict this technique to isolated/sequential tests, or use per-request/span datasource instrumentation for cleaner counts.

A stronger test runs the same use case with **5, 20, and 50 orders**, asserting that SQL counts **do not scale linearly with N** beyond accepted bounds. The threshold 4 above is specific to one example use case, not a universal JPA rule.

### Notes on Lazy Loading in Tests

In test suites, warmed caches or an open persistence context already holding entities can hide N+1 queries. Seed representative data, clear/close contexts appropriately, test cold and warm paths, and inspect actual SQL. In Spring web apps, Open Session in View can delay SQL execution until **response serialization**, outside the service method; measure the full request rather than only the service layer.

## 15. PostgreSQL: Finding Over-Called Query Patterns

On the database side, **`pg_stat_statements`** (when properly installed and enabled) aggregates execution counts, durations, and counters per normalized SQL pattern. Illustrative query:

```sql
SELECT
    queryid,
    calls,
    total_exec_time,
    mean_exec_time,
    rows,
    shared_blks_hit,
    shared_blks_read,
    LEFT(query, 160) AS sample_query
FROM pg_stat_statements
ORDER BY calls DESC
LIMIT 20;
```

Interpretation points:

- High `calls` + low `mean_exec_time` can indicate a **very frequent** query; if it is a per-row query caused by N+1, total cost is significant.
- `total_exec_time` ranks DB execution work, yet does not fully reflect **Java-side network latency or connection pool wait time**.
- `rows` shows total returned/affected rows per statement stats; interpret units by SQL statement type.
- `shared_blks_hit/read` reveals PostgreSQL buffer activity; `read` does not necessarily equal physical disk I/O due to OS page cache.
- Normalized SQL samples group queries differing only by parameters; filter by matching DB/user and time window.

These counters are **cumulative** since the last stats reset/initialization. To compare before and after optimization, take deltas over identical load intervals. PostgreSQL version, extension config, permissions, and collection policies affect available columns and access. Never enable extensions or escalate production privileges outside operational procedures.

**Limitation:** seeing high `calls` in the database does not prove the query is redundant. It may simply be a valid query serving heavy legitimate traffic. **Correlate with traces/use cases and input size N** to verify root cause.

### `EXPLAIN` on Suspect SQL

Once a SQL statement is confirmed to be both frequent and costly:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, status, created_at
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC, id DESC
LIMIT 25;
```

Inspect execution plans, estimated vs. actual rows, timings, buffer usage, and index usage. `ANALYZE` **actually runs the SQL statement**; for `UPDATE/DELETE/INSERT`, use controlled test environments or transactions to avoid unintended side effects.

Reducing query count and optimizing **each remaining query** complement one another. Fixing N+1 still leaves a slow endpoint if the batched set query lacks an index.

## 16. Distinguishing Excessive Queries from an Undersized Connection Pool

Two symptoms are easily confused:

**Case A — N+1:** each request runs 100 sequential SQL statements over one connection. Connection hold time stretches, queries/second spike, and the pool can exhaust slots under load.

**Case B — saturated database:** each request runs only one heavy query, yet many concurrent requests arrive; the pool still builds pending waits because DB CPU, I/O, or locks are slow.

Simply raising `maximumPoolSize` in Case A may briefly cut acquire waits while flooding the DB with **more 100-SQL chains**; in Case B it can worsen contention.

Diagnostic clues:

| Observation | Hypothesis to check | Priority |
| --- | --- | --- |
| SQL/request grows nearly equal to item count | N+1 or queries inside loops. | Trace by use case, batch/fetch at proper scope. |
| Low SQL/request yet high DB CPU | Heavy query, bad plan/index, or huge rows. | EXPLAIN, indexing, projection, resource profiling. |
| High pool pending, long hold time, high SQL count | Excessive round trips or overly long transactions. | Eliminate redundant accesses, shorten transactions. |
| High pool pending, low SQL count, heavy lock waits | Contention or transactions holding locks. | Review locks/transaction design; don't just grow pool. |
| High Redis hits yet DB spiked at TTL expiry | Cache stampede or synchronized misses. | Coalescing, jitter, bounded fallbacks. |
| High DB buffer hits yet slow requests | SQL still burns CPU/round trips/mapping. | Measure query count, rows, CPU, and network. |

**An active pool connection does not mean SQL is currently running on the DB.** A connection may sit held while Java processes results or waits on another external API. Measure connection hold time and executed SQL counts separately.

## 17. A Repeatable Investigation Process

When an endpoint is slow and excessive database access is suspected, follow this sequence:

1. **Define the use case and required output.** E.g., "page of 25 orders, ID, status, line count"; do not start with "rip out the ORM."
2. **Measure baseline on representative data.** SQL count/request, round trips, p50/p95/p99 latency, rows, DB CPU/I/O, pool waits, and hold times.
3. **Classify SQL calls.** Necessary reads, business writes, concurrency checks, audit/outbox, duplicate reads, lazy loads, or unused fields.
4. **Vary N.** Across pages of 5/25/50 items, does SQL count grow with N?
5. **Locate call sites.** Match normalized SQL to traces/spans and repository, DTO mapper, or serializer call sites.
6. **Pick the smallest safe transformation.** Projection, fetch plan, batch fetch, bulk-by-ID, SQL aggregate, or conditional update.
7. **Verify correctness.** Check JSON/semantics, permissions, pagination, counts, behavior under concurrent edits, retries/idempotency.
8. **Re-measure under the same workload and topology.** Compare query count, rows/bytes, throughput, latency, and CPU/heap.
9. **Add regression tests and metrics.** Per-use-case query budgets, alerts on SQL/record ratio or p95 spikes.

During experimentation, hold indexes/schema/data/pod counts/connection budgets constant to reduce noise. Changing cache, indexes, code, and infra all at once makes it impossible to tell which change helped or broke something.

### Hypothetical Experiment Results Table

| Option | SQL/request | Rows returned from DB | Request p95 | Notes |
| --- | ---: | ---: | ---: | --- |
| ORM lazy per order | 51 | 170 | 340 ms | Clear N+1 across 50 orders. |
| Join all orders + lines | 1 | 1,900 | 290 ms | Minimal SQL, bloated payload. |
| Parent page + bulk aggregate | 3 | 100 | 95 ms | Low SQL count and lean payload. |

These are **illustrative figures, not real benchmark measurements**. Replace them with measurements from your project's environment before declaring a winner.

## 18. Correctness Testing After Consolidating Queries

Performance tuning is never purely a syntactic rewrite. Potential bugs introduced:

- **Dropped authorization:** bulk queries missing `tenant_id` predicates or returning records a per-row repository previously filtered out.
- **Broken pagination:** collection joins duplicating parents or applying `LIMIT` to joined rows instead of root entities.
- **Wrong aggregation:** joining multiple 1-to-N tables multiplying rows inside `COUNT/SUM`.
- **Missing result rows:** `IN (...)` queries omitting non-existent IDs while callers assume input order and matching count.
- **Altered freshness:** separate queries in `READ COMMITTED` see distinct snapshots; merging them into one changes observation semantics.
- **Lost concurrency safety:** dropping necessary reads/locks without equivalent guards or isolation.
- **Overly long transactions:** a massive SQL statement or batch holding locks and connections longer.
- **Skipped version updates:** bulk JPQL/native SQL bypassing `@Version` increments automatically applied on normal entity updates.
- **Lost commit awareness:** blindly retrying after timeouts without idempotency keys or reconciliation.

Write **integration tests against a real database** for changes involving concurrency, isolation, unique constraints, and transactions. Mocked repository unit tests cannot faithfully reproduce locks, snapshots, or ambiguous commit failures.

### Input-Scaled N+1 Test Template

```text
Fixture:
  seed 5, 25, 50 orders, each with lines/customer

For each N:
  reset test context/cache per policy
  start counting SQL executions within use-case scope
  call API/service to fetch N orders
  verify DTO correctness and pagination
  record number_of_queries(N), rows(N), duration(N)

Bulk design expectation:
  number_of_queries(50) does not scale nearly linearly vs (5)

Business expectations:
  no missing/duplicated orders or lines,
  no cross-tenant data leakage,
  statuses and totals computed accurately.
```

Set test assertions thoughtfully per fetch plan. `@DataJpaTest` or an in-memory database does not guarantee identical behavior to production PostgreSQL/MySQL; when verifying SQL dialects, locking, plans, or JDBC batching, run integration tests against the actual target DBMS.

## 19. Case Study: From 101 SQL Queries to a Stable Order List Model

A team receives complaints that the "50 recent orders" page slows down for customers with many orders. Initially:

```text
1 SQL:  SELECT 50 orders
50 SQL: SELECT customer info for each order
50 SQL: SELECT line count for each order
---------------------------------------------
101 SQL executions / page of 50 orders
```

**Step 1 — identify needed data:** the response requires only order ID, created time, status, customer name, and total line count. Neither full `Customer` graphs nor individual `OrderLine` rows are needed.

**Step 2 — measure across scale:** a 10-order page runs ~21 SQL queries, a 50-order page runs ~101 SQL queries. This confirms input-proportional queries rather than a single slow SQL statement.

**Step 3 — separate consolidatable queries:** fetch 50 order IDs via a paged query; pull customer names via an appropriate join/projection; compute `COUNT(*) GROUP BY order_id` for the selected ID set.

**Step 4 — preserve invariants:** every query filters by customer/tenant, keeps deterministic ordering, and maps by ID; orders with zero lines show `0` rather than disappearing from the response.

**Step 5 — verify:** add integration tests for 10/50-item pages, orders with zero lines, multiple orders sharing a customer, distinct tenants, and concurrent updates per the documented read contract.

The query count can drop to roughly **2–3 SQL/page**, depending on implementation and whether total page count is required. Still, accept the change only once p95, bytes, DB load, and business output are verified without regressions.

Sample semantic port and service:

```java
public record OrderRow(long id, long customerId, String status) {}
public record OrderPageLineCount(long orderId, long lineCount) {}

public interface OrderPageReader {
    java.util.List<OrderRow> loadOrderPage(long customerId, int limit);

    // A set-based operation, never invoked per orderId.
    java.util.Map<Long, Long> countLinesForOrders(
            java.util.List<Long> orderIds);
}

public final class OrderPageUseCase {
    private final OrderPageReader reader;

    public OrderPageUseCase(OrderPageReader reader) {
        this.reader = reader;
    }

    public java.util.Map<Long, Long> loadCounts(long customerId) {
        var orders = reader.loadOrderPage(customerId, 50);
        if (orders.isEmpty()) {
            return java.util.Map.of();
        }

        var ids = orders.stream().map(OrderRow::id).toList();
        var counts = reader.countLinesForOrders(ids);

        var result = new java.util.LinkedHashMap<Long, Long>();
        for (OrderRow order : orders) {
            result.put(order.id(), counts.getOrDefault(order.id(), 0L));
        }
        return result;
    }
}
```

This is a **port/use-case design pattern**, not a complete application. The repository must implement `countLinesForOrders(...)` as one grouped query over the ID list; if that method secretly loops per ID internally, N+1 persists behind a "bulk-looking" interface. Always test the real adapter layer.

## 20. Quick Checklist Before Declaring a Query Redundant

| Question | Why ask it? |
| --- | --- |
| Which response field or invariant does this query serve? | Avoid deleting a necessary safety check. |
| Does it execute inside a loop over entity count? | Catch N+1 or linear access growth. |
| Is it called repeatedly with the same key in one use case? | Spot duplicate reads across controller/service/repository. |
| Can projection, aggregation, or bulk fetch apply? | Shrink payloads or round trips. |
| Would a join query multiply rows or skew `COUNT/SUM`? | Avoid over-fetching and wrong totals. |
| Does the write path need conditional updates, versioning, or locks? | Protect concurrency before optimizing. |
| Does the DataSource/proxy/ORM actually emit SQL at runtime? | Do not guess from method calls alone. |
| Are cache hits being confused with DB buffer hits? | Know which layer's work was reduced. |
| Were p95/p99, rows/bytes, pool wait, and server resources measured? | Avoid improving one number while slowing the system. |
| Were tenancy, pagination, retries, ambiguous commits, and concurrency tested? | Guarantee business correctness post-change. |

## 21. Self-Check Questions

**Question 1.** An API fetches 100 orders in one query, then runs one query per order for details. What pattern is this?

**N+1 queries**: roughly 101 SQL executions. Measure runtime SQL and evaluate bulk loading, projections, or an appropriate fetch strategy.

**Question 2.** After optimizing, SQL count drops from 101 to 1, yet returned rows jump from 300 to 30,000. Is it definitely better?

**No.** Joining can cause row multiplication, inflating network transfer, mapping CPU, and heap memory. Measure total cost and verify result accuracy.

**Question 3.** PostgreSQL's buffer hit ratio is 99%. Does that prove the application has no N+1?

**No.** Buffer hits measure block accesses inside the database, while N+1 is excessive SQL calls coming from the application. A hundred queries hitting memory buffers are still a hundred queries.

**Question 4.** Why do unit tests mocking repositories usually fail to prove N+1 is fixed?

Because mocks do not execute real SQL, ORM lazy loading, fetch plans, pagination, or mapping. You need integration tests with a real database.

**Question 5.** Should `SELECT` before `UPDATE` always be removed to save one query?

**No.** Sometimes data is needed to evaluate policies or acquire locks. When merely enforcing a single-row condition, a conditional update saves a round trip and prevents races; still verify affected row counts and maintain proper transactions.

**Question 6.** Why does batching 2,000 rows not mean 2,000 rows are committed right after `executeBatch()`?

Because commit state depends on transactions and when `commit()` finishes; batches can fail, roll back, or end in an uncertain commit state. Round-trip reduction also depends on driver/database behavior.

**Question 7.** If a query is called 1 million times/hour in `pg_stat_statements`, is it definitely redundant access?

**Not necessarily.** It could be a valid query driven by high legitimate traffic. Correlate with use cases, SQL/request, input size, and the query's purpose.

**Question 8.** How can optimizing query counts introduce security vulnerabilities?

For example, a bulk query omitting a `tenant_id` filter or a shared cache serving cross-tenant records. Every new query path must preserve authorization predicates and be tested.

## Conclusion

**Detecting database access exceeding business requirements** means comparing **the data and guarantees a use case requires** against **the SQL calls, round trips, rows, and resources actually consumed**. Patterns such as N+1, duplicate checks, in-loop queries, and row-by-row writes typically become clear only when combining request/use-case boundary metrics with database observations.

In Java, use SQL instrumentation, Hibernate Statistics, tracing, and DBMS statistics to pinpoint causes; then apply projections, bulk fetches, aggregates, batching, and conditional updates as appropriate. Never chase "fewest queries at all costs" if it breaks pagination, authorization, concurrency, transactions, or write integrity. **Good persistence optimization eliminates unnecessary work while proving both correctness and performance gains through repeatable measurement.**
