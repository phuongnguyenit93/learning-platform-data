# Choosing SQL or Data Processing Tools by Compute Locality

In the **Processing Tools** chapter of the **DATA_PROCESSING** module, a pipeline can normalize, filter, transform, group, join, and aggregate data using **SQL**, **Java Collections and the Stream API**, a batch tool such as **Spring Batch**, or a streaming/distributed platform. Choosing a tool is not merely picking a programming language: what matters is **where the computation should take place, where the data resides, and how much data must move**.

A useful starting rule is to **push suitable filtering, column projection, joins, and aggregations close to where data is stored**, then bring only the truly needed data into the Java application for business logic or external service integration. This rule is not absolute: databases also have resource limits, some steps are very hard to express in SQL, and pipelines sometimes process continuous events or data spread across multiple machines.

After this lesson, you will:

- Distinguish **compute locality** (where computation executes) from **data locality** (where data resides).
- Choose SQL, Java, a batch tool, or a distributed platform based on data transfer cost, resources, latency, correctness, and recoverability.
- Know when to perform **predicate pushdown**, **projection pushdown**, **aggregation pushdown**, or **join pushdown**.
- Compare filtering and aggregation in SQL against the Java Stream API on the same dataset.
- Design a hybrid pipeline across DB, Java, and external services with concurrency limits, transactions, and result verification.
- Identify differences in `NULL`, numeric types, time zones, ordering, snapshots, and error handling that can cause two implementations to return different results.

## 1. How Does Compute Locality Affect the Pipeline?

Suppose an `orders` table in PostgreSQL has 20 million transactions. A job only needs total revenue by region for one day. There are two implementation paths:

**Approach A — Transfer lots of data to Java and compute there:**

```mermaid
flowchart LR
    DB1[("Database: orders table")] -->|Many rows over network| APP1["Java application"]
    APP1 --> F1["Stream filter / map / groupBy"]
    F1 --> OUT1["Report by region"]
```

**Approach B — Let the database filter and aggregate:**

```mermaid
flowchart LR
    DB2[("Database: orders table")] --> SQL2["SQL WHERE + GROUP BY"]
    SQL2 -->|Few result rows| APP2["Java application"]
    APP2 --> OUT2["Validate / export report"]
```

Approach B usually cuts network row transfer and JVM memory usage dramatically. However, it consumes DB CPU, I/O, and memory. If the aggregation query is too heavy, running it during peak hours can impact online transactions. In that case, a read replica, analytical data warehouse, or batch engine reading from a copy may be more suitable.

**Core point:** Optimize the entire pipeline, including source, network, application, target system, and operational constraints — not just the runtime of one Java function or one SQL query.

## 2. Where Computation Can Execute

| Compute Location | Representative Tools | Strengths | Key Limitations |
| --- | --- | --- | --- |
| **In the database** | SQL, views, stored queries, analytic SQL | Filters, joins, aggregates near tables and indexes; shrinks returned data | Can load the DB; some business logic is awkward to express |
| **In the application JVM** | Java Collections, Stream API, JDBC | Custom transformations, library integration, business testing, flow control | Must transfer data over; app RAM and CPU are finite |
| **In a batch worker** | Spring Batch: Reader/Processor/Writer | Chunks, restarts, transactions, skip/retry, job management | Requires explicit read/write, checkpoint, and idempotency design |
| **In a distributed engine** | Spark, Flink, other distributed engines | Handles large datasets or distributed state beyond one machine | Shuffle, network, coordination, and checkpoint overhead |
| **In a streaming pipeline** | Kafka Streams, Flink, equivalent stream systems | Continuous events, incremental processing, time windows and state | Event time, late data, ordering, complex state recovery |

In practice, **one pipeline can combine multiple locations**: DB filters quickly by date; Java calls APIs to enrich; a batch worker normalizes and writes staging; SQL aggregates normalized data; another job exports reports.

### "Placing Compute Near Data" Does Not Mean "Write Everything in SQL"

Only push computation to the database when it fits the DB's execution strengths and resources. For example, fraud detection rules calling an internal ML model or HTTP API usually belong in a Java worker rather than invoking external services from a database stored procedure. Conversely, loading an entire table into the JVM just to filter `WHERE status = 'PAID'` ignores filtering right at the source.

## 3. Four Techniques to Push Computation Toward the Data Source

### 3.1. Predicate Pushdown: Filter as Early as Possible

Instead of running:

```sql
SELECT order_id, status, amount_vnd, region, created_at
FROM orders;
```

and using `stream().filter(...)` to pick a day and payment status, send the filter conditions down to the DB:

```sql
SELECT order_id, amount_vnd, region
FROM orders
WHERE status = 'PAID'
  AND created_at >= TIMESTAMPTZ '2026-11-28 00:00:00+00'
  AND created_at <  TIMESTAMPTZ '2026-11-29 00:00:00+00';
```

This example uses **PostgreSQL** syntax. The half-open interval **[start, end)** prevents duplicating records at day boundaries. A business day in Vietnam's time zone requires accurately converting both `Asia/Ho_Chi_Minh` boundaries to `Instant`/UTC before querying; never assume "a day in Vietnam" equals "a UTC day".

Not every condition is always evaluated early: the database optimizer chooses the actual plan. Verify using `EXPLAIN` and I/O metrics.

### 3.2. Projection Pushdown: Select Only Required Columns

If the pipeline only needs `order_id`, `amount_vnd`, and `region`, avoid `SELECT *`. Even with the same row count, selecting fewer columns reduces network bytes, JDBC decoding overhead, and JVM memory retention.

```sql
SELECT order_id, amount_vnd, region
FROM orders
WHERE status = 'PAID';
```

This also helps avoid accidentally shipping sensitive fields like addresses, phone numbers, or payment details unnecessary for processing into other applications.

### 3.3. Aggregation Pushdown: Aggregate Where Data Resides

When you need transaction counts and revenue by region, let the DB execute `GROUP BY`:

```sql
SELECT region,
       COUNT(*) AS order_count,
       SUM(amount_vnd) AS revenue_vnd
FROM orders
WHERE status = 'PAID'
GROUP BY region
ORDER BY region;
```

The DB can apply hash aggregation or sort aggregation, choosing access paths using statistics and indexes. Only the grouped rows return over the wire instead of all raw transactions. However, if group count nears row count (e.g., grouping by a unique ID), the data-reduction benefit shrinks.

### 3.4. Join Pushdown: Join Tables Where Both Sides Are Accessible

For example, the DB holds both `orders` and `customers`:

```sql
SELECT o.order_id, o.amount_vnd, c.segment
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
WHERE o.status = 'PAID';
```

When both tables live in the same DB with proper join keys, SQL lets the optimizer choose a join strategy and eliminates network round trips. Contrast this with Java running a `SELECT customer ...` query for **each order**, which creates the **N+1 queries** problem.

If the join partner lives behind another HTTP API, SQL cannot be assumed to have access. In that case, consider **bulk lookups**, time-bounded caching, syncing lookup tables to a data store, or a dedicated enrichment step in Java.

**Do not push down blindly:** If a join causes row explosion from a one-to-many relationship, or joining across separate DB clusters transfers massive distributed data, re-evaluate filter ordering, cardinality, and execution location.

## 4. Complete Example: Calculating Regional Revenue in SQL

Suppose the task is to summarize paid orders on **2026-11-28 UTC**. Sample data has five orders:

| order_id | region | status | amount_vnd | created_at (UTC) |
| ---: | --- | --- | ---: | --- |
| 1 | HN | PAID | 100000 | 2026-11-28 02:00 |
| 2 | HCM | PAID | 120000 | 2026-11-28 03:00 |
| 3 | HCM | PAID | 30000 | 2026-11-28 18:00 |
| 4 | HN | CANCELLED | 40000 | 2026-11-28 19:00 |
| 5 | HN | PAID | 60000 | 2026-11-29 00:00 |

### 4.1. Creating Sample Data in PostgreSQL

```sql
CREATE TABLE orders (
    order_id    BIGINT PRIMARY KEY,
    region      VARCHAR(12) NOT NULL,
    status      VARCHAR(16) NOT NULL,
    amount_vnd  NUMERIC(18, 0) NOT NULL CHECK (amount_vnd >= 0),
    created_at  TIMESTAMPTZ NOT NULL
);

INSERT INTO orders
    (order_id, region, status, amount_vnd, created_at)
VALUES
    (1, 'HN',  'PAID',      100000, '2026-11-28 02:00:00+00'),
    (2, 'HCM', 'PAID',      120000, '2026-11-28 03:00:00+00'),
    (3, 'HCM', 'PAID',       30000, '2026-11-28 18:00:00+00'),
    (4, 'HN',  'CANCELLED',  40000, '2026-11-28 19:00:00+00'),
    (5, 'HN',  'PAID',       60000, '2026-11-29 00:00:00+00');
```

This example assumes `orders` does not already exist in your practice environment. Against a production database, run read queries on existing data while following system schema governance.

### 4.2. Aggregation Query in the DB

```sql
SELECT
    region,
    COUNT(*) AS order_count,
    SUM(amount_vnd) AS revenue_vnd
FROM orders
WHERE status = 'PAID'
  AND created_at >= TIMESTAMPTZ '2026-11-28 00:00:00+00'
  AND created_at <  TIMESTAMPTZ '2026-11-29 00:00:00+00'
GROUP BY region
ORDER BY region;
```

Output:

```text
region | order_count | revenue_vnd
-------+-------------+------------
HCM    | 2           | 150000
HN     | 1           | 100000
```

Order 4 is excluded because status is `CANCELLED`; order 5 is excluded because it falls exactly at the start of the next day. The total must be **3 orders, 250,000 VND**.

**Strengths:** The application only receives two summary rows. The DB handles time filtering, grouping, and summing amounts using exact `NUMERIC` arithmetic for currency.

**Limitations:** If the DB is under heavy OLTP load, full scans/aggregations can consume significant CPU and I/O. Evaluate execution plans and choose appropriate run windows or read systems.

### 4.3. Parameterization When Executing via JDBC

Never concatenate `from`/`to` or user inputs directly into SQL. Use `PreparedStatement`:

```java
String sql = """
    SELECT region, COUNT(*) AS order_count,
           SUM(amount_vnd) AS revenue_vnd
    FROM orders
    WHERE status = ?
      AND created_at >= ?
      AND created_at < ?
    GROUP BY region
    ORDER BY region
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, "PAID");
    statement.setTimestamp(2, Timestamp.from(fromInstant));
    statement.setTimestamp(3, Timestamp.from(toInstant));

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            String region = rs.getString("region");
            long count = rs.getLong("order_count");
            BigDecimal revenue = rs.getBigDecimal("revenue_vnd");
            System.out.printf(
                "%s: %d orders, %s VND%n",
                region, count, revenue.toPlainString()
            );
        }
    }
}
```

This JDBC snippet belongs inside a method with `dataSource`, `fromInstant`, `toInstant`, `SQLException` handling, and imports for `java.sql.*`, `java.math.BigDecimal`, and `javax.sql.DataSource`. When binding `TIMESTAMPTZ`, verify how your JDBC driver maps `Timestamp` and time zones; for absolute instants, test boundary timestamps using `Instant` and driver-appropriate temporal binding. In production apps, never hold a DB connection open waiting on an HTTP API; read needed results and return the connection to the pool.

## 5. Same Problem with the Java Stream API

When all data is already in JVM memory, business rules are custom, or coordination with other Java objects is needed, you can filter and aggregate with the Stream API. Example **runnable with JDK 17**, using the same five orders as SQL:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class RevenueByRegionExample {
    record Order(
        long id,
        String region,
        String status,
        BigDecimal amountVnd,
        Instant createdAt
    ) {}

    record Revenue(long orderCount, BigDecimal revenueVnd) {}

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order(1, "HN", "PAID",
                new BigDecimal("100000"),
                Instant.parse("2026-11-28T02:00:00Z")),
            new Order(2, "HCM", "PAID",
                new BigDecimal("120000"),
                Instant.parse("2026-11-28T03:00:00Z")),
            new Order(3, "HCM", "PAID",
                new BigDecimal("30000"),
                Instant.parse("2026-11-28T18:00:00Z")),
            new Order(4, "HN", "CANCELLED",
                new BigDecimal("40000"),
                Instant.parse("2026-11-28T19:00:00Z")),
            new Order(5, "HN", "PAID",
                new BigDecimal("60000"),
                Instant.parse("2026-11-29T00:00:00Z"))
        );

        Instant from = Instant.parse("2026-11-28T00:00:00Z");
        Instant to = Instant.parse("2026-11-29T00:00:00Z");

        Map<String, Revenue> byRegion = orders.stream()
            .filter(o -> "PAID".equals(o.status()))
            .filter(o -> !o.createdAt().isBefore(from)
                && o.createdAt().isBefore(to))
            .collect(Collectors.groupingBy(
                Order::region,
                TreeMap::new,
                Collectors.teeing(
                    Collectors.counting(),
                    Collectors.mapping(
                        Order::amountVnd,
                        Collectors.reducing(
                            BigDecimal.ZERO, BigDecimal::add
                        )
                    ),
                    Revenue::new
                )
            ));

        byRegion.forEach((region, revenue) ->
            System.out.printf(
                "%s: %d orders, %s VND%n",
                region,
                revenue.orderCount(),
                revenue.revenueVnd().toPlainString()
            )
        );
    }
}
```

Output:

```text
HCM: 2 orders, 150000 VND
HN: 1 orders, 100000 VND
```

In the Java code:

- `filter` corresponds to SQL `WHERE`; `from` is inclusive, while `to` is exclusive.
- `groupingBy` corresponds to `GROUP BY`; `Collectors.counting()` counts elements per group.
- `Collectors.mapping` extracts the amount and `reducing` sums each `BigDecimal`; `teeing` combines count and sum into one `Revenue`.
- `TreeMap` merely prints region names in sorted order; SQL likewise needs `ORDER BY` for deterministic output ordering.
- Records and `List.of` present a pure transformation without mutating shared state.

**When to choose Java here?** When orders are already in RAM (e.g., received from a service or a small chunk), when expressing business logic awkward in SQL, or when combining sources across different DBs. If executing this aggregation would first require loading millions of rows from a DB into the JVM, compare data transfer and memory cost against running `GROUP BY` in the DB.

### Semantic Differences in Computation

Both approaches can return identical results on sample data yet diverge on production data:

| Aspect | SQL | Java Stream API |
| --- | --- | --- |
| `NULL` | `SUM` ignores `NULL`, `COUNT(*)` counts all rows; `WHERE` uses three-valued logic (true/false/unknown) | Real `null` references; unguarded access can throw `NullPointerException` |
| Monetary amounts | `NUMERIC/DECIMAL` suits exact arithmetic | Use `BigDecimal`; avoid `double` for money |
| Strings | Depends on collation, column type, and DB comparison rules | `String.equals` is case-sensitive unless normalized |
| Timestamps | Depends on `TIMESTAMP`/`TIMESTAMPTZ` type and session time zone | `Instant` is UTC; time zone must be specified when constructing boundaries |
| Ordering | Not guaranteed by default; requires `ORDER BY` | Stream preserves encounter order if source has it, but `groupingBy` does not guarantee group order by default |
| Errors / transactions | Query runs in a DB transaction per isolation level | Stream provides no built-in transactions or checkpoints |

For example, when zero rows match: a `GROUP BY region` query returns **zero rows**, whereas Java returns an **empty map**. However, `SELECT SUM(amount_vnd)` without `GROUP BY` may return **one row containing `NULL`** on an empty filtered set; if you want `0`, consider `COALESCE(SUM(amount_vnd), 0)`. Reconciliation must verify exact result structure and empty-set conventions.

## 6. Weighing Data Transfer, CPU, RAM, and I/O Costs

Suppose a table has **2 million rows**, averaging **600 bytes** per row over the wire. Loading everything into Java transfers roughly:

```text
2,000,000 rows × 600 bytes ≈ 1,200,000,000 bytes ≈ 1.2 GB
```

If a filter keeps only **10,000 rows** and only three columns averaging **120 bytes** are needed, filtering and projecting in the DB cuts transferred data down to:

```text
10,000 rows × 120 bytes ≈ 1,200,000 bytes ≈ 1.2 MB
```

These are **illustrative order-of-magnitude numbers**, omitting protocol framing, encoding, compression, JDBC object overhead, and disk scan costs. If you only need totals for a few dozen groups, data transfer shrinks even further.

A helpful cost breakdown:

```text
Total pipeline time ≈
  source read time
  + network transfer time
  + CPU/transformation time
  + sink write time
  + queue / resource wait time
```

Stages can overlap via streaming or asynchrony, so this formula is a mental model, **not an exact predictive equation**. Measure throughput, p95/p99 latency, bytes transferred, peak memory, CPU, query count, and connection wait time.

### When Pushdown Can Hurt

- The DB serves live online transactions, and heavy group/join queries starve critical requests of CPU/I/O.
- Queries use expressions or `JOIN`s preventing index usage, triggering full scans or huge intermediate results.
- Related data spans multiple databases/clusters; pulling across DB-to-DB links can cost more than a controlled staging step.
- Logic requires calling external HTTP APIs per item, parsing binary files, or using specialized Java libraries.
- Analytics workloads must be isolated from the transactional DB using read replicas, analytical warehouses, or scheduled workers.

**Practical criterion:** Push down what executes efficiently and safely in the DB; move to workers what fits business complexity or separate resource capacity.

## 7. Splitting a Hybrid Pipeline Across Compute Boundaries

A pipeline often spans multiple stages. Example: **enriching a transaction report with customer segments from an external API**:

```mermaid
flowchart TD
    A[("Transactional DB")] --> B["SQL: filter date + status, project columns"]
    B --> C["Java batch reader: read by chunk"]
    C --> D["Processor: normalize + validate"]
    D --> E["API lookup: rate/concurrency limit"]
    E --> F["Writer: staging / transactional upsert"]
    F --> G[("Result table")]
    G --> H["SQL: group/join/aggregate"]
    H --> I["Reconcile and export report"]
```

At every boundary, ask:

1. **Where is the data?** Primary DB, read replica, object storage, cache, event topic, or application.
2. **What computation is needed?** SQL filter/join, document parsing, Java algorithms, API calls, stateful windows.
3. **How many bytes must move?** Can we filter, project, aggregate, or compress before sending?
4. **Who holds state?** Cursor, offset, chunk checkpoint, watermark, staging table.
5. **What if it fails mid-way?** Can we retry/restart without duplicate writes or data loss?
6. **Which resources are bounded?** DB connections, API requests/sec, CPU, RAM, executor queues.

A clean allocation:

| Stage | Suggested Location | Reason |
| --- | --- | --- |
| Filter date, status, input columns | SQL in DB | Shrinks volume transferred to workers |
| Join two large tables in same DB | SQL if query plan is sound | Avoids N+1, leverages optimizer |
| Parse custom JSON, complex business rules | Java processor | Easy library use, unit testing, rule versioning |
| Look up customers via external API | Java worker with rate/concurrency limiter | Explicit timeouts, retries, backpressure, caching |
| Write chunk results | Batch writer into staging/DB | Supports transactions, restarts, idempotency |
| Aggregate from normalized staging data | SQL | Compact result, leverages `GROUP BY` |
| Join massive datasets across machines | Distributed engine | Partitions data, manages controlled shuffles |

### Avoiding N+1 Queries and Holding Open Transactions

Avoid having Java process 1 million items while querying the DB individually for the same lookup table when a direct join or batch prefetch works. If reference data is small and rarely changes, loading it into an immutable `Map<K,V>` for in-processor lookups eliminates network round trips. If the lookup table is huge, choose bulk queries, pagination, staging, or joining near the storage layer.

Never hold a DB transaction open while waiting on an external HTTP API: doing so holds locks and ties up pool connections. Separate DB reads/writes from external enrichment, then persist outputs with idempotency keys or suitable transaction patterns. A SQL transaction **cannot automatically roll back** an already-sent HTTP request.

## 8. SQL + JDBC: Pulling Data into Java with Bounded Memory

When custom Java transformations are needed over millions of rows, do not call `getResultList()` or `toList()` on the whole result set if it exceeds RAM. Stream the `ResultSet` row by row, process in chunks, and write results incrementally.

Conceptual example:

```java
String sql = """
    SELECT order_id, region, amount_vnd, created_at
    FROM orders
    WHERE status = ?
      AND created_at >= ?
      AND created_at < ?
    ORDER BY order_id
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    statement.setString(1, "PAID");
    statement.setTimestamp(2, Timestamp.from(fromInstant));
    statement.setTimestamp(3, Timestamp.from(toInstant));
    statement.setFetchSize(500);

    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            long id = rows.getLong("order_id");
            String region = rows.getString("region");
            BigDecimal amount = rows.getBigDecimal("amount_vnd");

            // Transform each item or append to a bounded chunk buffer.
            processOne(id, region, amount);
        }
    }
}
```

This snippet assumes `DataSource`, `processOne`, two `Instant` bounds, and JDBC imports; it illustrates **usage**, not a complete program. `setFetchSize(500)` is a driver hint and **does not guarantee** cursor streaming of 500 rows in all modes. With PostgreSQL JDBC, cursor-based fetching also depends on transaction/autocommit settings, forward-only result sets, and driver-specific requirements. Check your driver documentation, network bytes, and peak heap.

If restartability is needed, do not rely solely on row position inside an open SQL cursor. A more recoverable approach is **keyset pagination** along a stable key:

```sql
SELECT order_id, region, amount_vnd
FROM orders
WHERE order_id > :last_successful_order_id
  AND order_id <= :snapshot_max_order_id
ORDER BY order_id
LIMIT :page_size;
```

The `:name` placeholder syntax follows named-parameter libraries (such as Spring JDBC), not raw `java.sql.PreparedStatement` `?` placeholders. For safe restarts, persist `last_successful_order_id` **alongside the successful output commit boundary**, define the snapshot range, and account for rows with older IDs being inserted or updated mid-run. Keyset pagination by ID alone does not automatically guarantee a consistent snapshot.

## 9. SQL, Batch, Streaming, and Distributed: Choosing by Volume and Shape

### 9.1. Bounded Batch in One DB

If data already lives in a DB and the goal is a periodic report, SQL excels at filtering, joining, and aggregating. When multi-step custom Java logic is required, **Spring Batch** organizes `ItemReader`, `ItemProcessor`, and `ItemWriter` by chunk with restart support.

Example:

```text
JdbcPagingItemReader
    → ItemProcessor<RawRow, NormalizedRow>
    → JdbcBatchItemWriter
    → SQL GROUP BY on normalized table
```

Each successful chunk can commit independently; on failure, know which portion persisted so re-runs neither duplicate nor skip records. In DB-backed writers, match the transaction manager to the connection and schema.

### 9.2. Distributed Data Exceeding One Machine

When TB/PB of data sit in object storage or across partitions, a distributed engine makes sense. The compute-near-data principle still applies:

- **Partition pruning**: scan only required date/region partitions.
- **Column pruning / filter pushdown**: read only matching columns and row groups when format/engine support it.
- **Partial aggregation**: combine locally on workers before sending over the network.
- **Broadcast join**: ship small lookup tables to workers within thresholds instead of shuffling both sides.
- **Shuffle join / repartition**: used when large datasets must redistribute by key; watch skew and network load.

A SQL query running on a distributed engine (Spark SQL, Trino, etc.) **does not necessarily execute inside the source database**. Inspect the execution plan to see whether filters/joins push down to the connector or data is pulled into the cluster for compute. "Using SQL" and "computing in the source DB" are distinct concepts.

### 9.3. Streaming and Time-Based Computation

For continuously arriving events, reloading full history periodically may violate latency SLAs. A streaming engine incrementally updates counters per incoming event, managing **keyed state**, **windows**, **watermarks**, and late arrivals:

```text
Payment events
    → partition by customerId/region
    → validate/normalize
    → event-time window aggregation
    → update state + checkpoint
    → idempotent/upsert sink
```

For example, 5-minute revenue windows must specify **event time** vs. processing time, late-event handling, and whether published results can be revised. Traditional SQL handles snapshots; some streaming SQL engines handle continuous updates, though capabilities vary by platform.

In distributed processing, pick proper partition boundaries and state mechanisms. Never assume `parallelStream()` or `CompletableFuture` inside a single JVM delivers checkpoints, exactly-once, or multi-machine execution.

## 10. Choosing Based on Practical Requirements

| Problem | Initial Choice | When to Pivot? |
| --- | --- | --- |
| Count, filter, aggregate data inside one DB | SQL with `WHERE`/`GROUP BY` | DB overloaded, query awkward, or data is distributed |
| Join two tables in same DB | SQL join; inspect execution plan | Join explodes cardinality or sources span separate systems |
| Normalize strings, parse custom formats already in RAM | Java Collections / Stream API | Data exceeds RAM or checkpoints are needed |
| Read millions of rows, transform in Java, write with restart | Spring Batch + JDBC paging/cursor + chunk writer | Load exceeds one worker, requiring partitioning or distributed engine |
| Call external API per item | Java worker, bulk/cache, timeouts, rate limits | Need coordinated quotas and fault tolerance across instances |
| Continuous aggregation over time windows | Streaming engine with state/windows | Only periodic batch reports from snapshots are needed |
| Join/aggregate massive data across machines | Distributed/SQL engine with partitioning | Data is small and cluster overhead outweighs benefits |
| Heavy reporting while OLTP DB must hold steady latency | Read replica / data warehouse + SQL | Replica lags too far or warehouse cannot meet freshness needs |

The best choice also depends on SLAs: the same aggregation might run as DB SQL at midnight, yet require an analytics store or streaming engine for a 1-second dashboard.

### A Decision Checklist of Questions

1. **What is the output?** A few totals, thousands of detail rows, time-series events, or enriched records?
2. **Can the source compute directly?** Does the DB support the needed filters, joins, aggregations, and indexes?
3. **How many bytes move?** Compare bytes transferred after pushdown vs. reading everything.
4. **Does the computation have side effects?** Calling APIs, writing files, updating secondary DBs, or emitting events?
5. **Are checkpoints/restarts and reconciliation needed?** A read-only SQL query differs sharply from a multi-sink pipeline.
6. **What is the capacity budget?** API quotas, connection pools, DB/worker CPU/RAM, queues.
7. **What consistency level is required?** Snapshots, read replica lag, late events, concurrent mutations during execution.

## 11. Measure Before Optimizing

In PostgreSQL, inspect execution plans with:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT region,
       COUNT(*) AS order_count,
       SUM(amount_vnd) AS revenue_vnd
FROM orders
WHERE status = 'PAID'
  AND created_at >= TIMESTAMPTZ '2026-11-28 00:00:00+00'
  AND created_at <  TIMESTAMPTZ '2026-11-29 00:00:00+00'
GROUP BY region;
```

`EXPLAIN (ANALYZE)` **actually executes the SELECT query**, consuming resources; run it in an appropriate environment and window. Observe:

- Estimated vs. actual row counts and statistics accuracy.
- `Seq Scan`, `Index Scan`, `Index Only Scan`, filters, and rows removed by filter.
- `HashAggregate`/`GroupAggregate`, memory usage, and disk spill on large data.
- DB read duration, network round trips, bytes transferred, Java transform time, and sink write time.
- Database load during execution (CPU, I/O, cache hit ratio, connection waits), especially alongside online traffic.

Indexes are not an automatic silver bullet. In PostgreSQL, a partial index might be considered if most queries filter paid orders by time:

```sql
CREATE INDEX idx_orders_paid_time_region
ON orders (created_at, region)
INCLUDE (amount_vnd)
WHERE status = 'PAID';
```

This is an **illustrative option**, not a universally optimal default index. Indexes consume storage, slow down writes, and only help when the optimizer finds them beneficial given data distribution, selectivity, statistics, and specific queries. Measure before and after; on large tables, index creation also requires an operational rollout plan.

To compare SQL and Java fairly, measure **identical data, identical snapshot timing, identical filter logic, and identical data types**. Never compare in-RAM `stream().collect()` duration alone against SQL disk/network read time; loading data into RAM is part of the Java approach's cost.

## 12. Verifying Correctness Across Compute Boundaries

Moving logic from SQL to Java (or vice versa) can alter results if semantics diverge. Test these cases:

| Case | Risk | Verification Approach |
| --- | --- | --- |
| No matching records | SQL `SUM` may be `NULL` or `GROUP BY` returns zero rows | Define empty-set output contract and test both |
| Monetary decimals | `double` loses precision | Use SQL `NUMERIC` and Java `BigDecimal`; verify rounding |
| Records containing `NULL` | `SUM` skips `NULL`; Java may throw NPE | Define input checks or explicit defaults |
| Time zones / day boundaries | Day shift when converting local time to UTC | Use `[from, to)` intervals and test right at midnight |
| One-to-many joins | Multiplies rows and double-counts revenue | Check cardinality, unique keys, and post-join row counts |
| Concurrent mutations during run | Two reads observe different snapshots | Configure isolation, snapshots, or watermarks properly |
| Retry / restart | Duplicate writes or skipped items | Transactions, checkpoints, and batch-ID idempotency |
| Distributed data | Duplicate/late events, unstable order | Define keys, watermark/upsert policies, and reconciliation |

### Reconciling Sample Output

For the sample table in section 4, invariants to satisfy:

```text
Total input orders                         = 5
PAID orders in [2026-11-28, 2026-11-29)    = 3
Sum of order_count by region               = 2 + 1 = 3
Sum of revenue_vnd by region               = 150000 + 100000 = 250000
No CANCELLED or next-day orders in results.
```

A cross-check query:

```sql
SELECT
    COUNT(*) AS paid_count,
    COALESCE(SUM(amount_vnd), 0) AS paid_total
FROM orders
WHERE status = 'PAID'
  AND created_at >= TIMESTAMPTZ '2026-11-28 00:00:00+00'
  AND created_at <  TIMESTAMPTZ '2026-11-29 00:00:00+00';
```

When transferring SQL results to Java, count received rows, record the batch ID, and reconcile `succeeded + failed + pending`. For financial or critical reports, a chunk failure must never silently degrade into an incomplete report.

## 13. Common Mistakes

1. **`SELECT *` followed by filtering in Java:** Transfers unused columns and rows; push `WHERE` and projections to the DB.
2. **One query per item:** Causes N+1 queries and exhausts connection pools; prefer SQL joins, bulk lookups, or sized caches.
3. **Pushing all logic into the DB:** Overloads OLTP DBs with heavy UDFs/aggregations; measure load and consider analytics stores or workers.
4. **Loading everything into a `List` then calling `parallelStream()`:** Spikes peak heap and GC while providing no I/O bounds or checkpoints.
5. **Sharing one JDBC connection/ResultSet across workers:** Causes race conditions and read errors; align resource usage with pools, transactions, and thread safety.
6. **Using `LIMIT/OFFSET` on a mutating source:** Risks skipping or duplicating rows; use snapshots or checkpointed keyset pagination on stable keys.
7. **Comparing outputs while ignoring `NULL`/time zones/collation:** Two queries may look equivalent yet differ semantically.
8. **Retrying writers without idempotency:** Risks duplicate rows or repeated external API side effects.
9. **Adding threads when downstream is slow:** Floods queues and connections; enforce concurrency limits, rate limits, and backpressure.
10. **Measuring only application CPU:** Ignores network, DB scans, I/O, shuffles, GC, errors, and system-wide operational cost.

## 14. Practice Exercises

**Exercise 1 — Two aggregation approaches.** Create the table and sample data from section 4, then run both SQL and Java 17. Add an order at exact boundary `2026-11-29T00:00:00Z`, one `CANCELLED` order, and one large-amount order. Verify all groups match on count and sum.

**Exercise 2 — Measure pushdown.** With at least 100,000 simulated rows, compare (a) loading the whole table into Java and filtering, (b) `WHERE` selecting only three columns, and (c) `GROUP BY` in the DB. Record rows/bytes transferred, query time, JVM processing time, peak heap, and DB load.

**Exercise 3 — N+1 vs. bulk lookup.** Given transaction and customer tables, write three enrichment variants: one query per customer, SQL `JOIN`, and batched bulk lookup by ID lists. Compare outputs, query counts, and load resilience.

**Exercise 4 — Design a hybrid pipeline.** Given 500,000 orders/day and an external API capped at 20 requests/sec and 5 concurrent requests, specify which stages use SQL, Java workers, batch chunks, rate limiters, and staging. Calculate theoretical minimum runtime if **every order genuinely requires one separate request**: `500000 / 20 = 25000 seconds`, excluding errors and overhead. Propose caching or bulk APIs to reduce actual calls.

**Exercise 5 — Fault tolerance and restart.** After a batch commits two chunks, simulate an error in the third chunk. Design checkpoints, transactions, retries, and unique keys so re-running neither loses nor duplicates data. Explain why a DB rollback cannot undo external API calls already sent.

**Exercise 6 — Streaming.** Convert the daily revenue problem into a continuously updating 5-minute windowed dashboard. Specify event time, windows, watermarks, late events, keyed state, checkpoints, and result revision policies; compare with end-of-day batch SQL.

## Key Takeaways

Choosing SQL or a data processing tool is a decision about **compute locality and data boundaries**. SQL excels at filtering, projecting, joining, and aggregating where data already lives; Java Collections/Stream API fit custom business transformations on data in the JVM; batch tools structure reader–processor–writer, chunks, transactions, and restarts; distributed or streaming engines address larger volume, state, and complex time semantics.

For **DATA_PROCESSING**, design pipelines by assigning clear responsibilities to each layer, minimizing data movement, protecting DBs/APIs from overload, and reconciling correctness at every boundary. Base decisions on measured data, execution plans, and real metrics rather than mere familiarity with SQL or Java.
