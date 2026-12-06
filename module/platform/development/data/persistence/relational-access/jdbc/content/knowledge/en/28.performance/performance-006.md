# Evaluating Indexes and Database Execution Plans in JDBC

A JDBC query can be written with `PreparedStatement`, bind parameters properly, and close `ResultSet` cleanly, yet still be slow. Sometimes the root cause is not in Java at all, but inside the database: **scanning too many rows, failing to use an index, expensive sorting, stale statistics, or choosing an execution plan poorly suited to actual parameters**.

Developers must know how to inspect **how the database actually executed the SQL**, rather than assuming "an index exists, so the query must be fast." In PostgreSQL, we commonly use `EXPLAIN` and `EXPLAIN (ANALYZE, BUFFERS)`; other DBMSs offer equivalent tools with different syntax, cost units, and operator names.

This lesson belongs to the **Performance** chapter of the JDBC module. The goal is establishing a repeatable workflow: **measure from JDBC → capture the exact SQL and parameters → inspect the DB execution plan → hypothesize about indexes or query rewrites → apply one controlled change → re-measure end-to-end**.

## 1. Why Inspect Execution Plans?

Consider a multi-tenant sales system. The application runs:

```sql
SELECT id, customer_id, total_amount, created_at
FROM sales_orders
WHERE tenant_id = ?
  AND created_at >= ?
  AND created_at < ?
ORDER BY created_at DESC, id DESC
LIMIT ?;
```

With 50 million orders, returning the 20 latest orders for one tenant gives the DBMS several options:

- Read table rows sequentially and filter `tenant_id` and the time window.
- Use an index on `tenant_id` to narrow rows, then filter timestamps and sort.
- Use a composite index `(tenant_id, created_at DESC, id DESC)` to locate the range and traverse directly in output order.
- Combine indexes with heap reads, bitmap scans, or sorting depending on statistics and estimated costs.

The same SQL statement can have different optimal plans depending on **row count, tenant skew, selectivity, parameter values, cache state, and statistics freshness**.

```text
SQL + JDBC parameters
       |
       v
  PostgreSQL planner
       |
       +-- row-count / value-distribution statistics
       +-- available indexes
       +-- filter predicates / JOIN / ORDER BY / LIMIT
       +-- estimated I/O and CPU costs
       |
       v
  Execution plan
       |
       +-- Seq Scan / Index Scan / Bitmap Heap Scan
       +-- Sort / Hash Join / Nested Loop / Aggregate ...
       |
       v
  Actual rows + I/O + elapsed time + data returned to JDBC
```

**An unused index is not necessarily broken.** The DBMS may deliberately choose a table scan because the query reads most of the table, the table is tiny, or random index I/O costs more than sequential scanning. Evaluate plans against real data and workloads, not by looking solely for the words `Index Scan`.

## 2. Setting Up the Example: Table, Query, and Index

The following statements use **PostgreSQL** for a consistent illustration. Do not assume they run verbatim on every DBMS.

```sql
CREATE TABLE sales_orders (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    customer_id  BIGINT NOT NULL,
    status       VARCHAR(20) NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL
);

-- Hypothesized optimal index for the lesson's query:
CREATE INDEX idx_sales_orders_tenant_created_id
ON sales_orders (tenant_id, created_at DESC, id DESC);
```

This composite index aligns with the access pattern:

1. `tenant_id = ?` is an **equality** predicate on the leading column.
2. `created_at >= ? AND created_at < ?` is a **range** predicate on the second column.
3. `ORDER BY created_at DESC, id DESC` matches the index column ordering.
4. `LIMIT ?` allows early termination once enough matching rows are found, if plan and conditions permit.

This is a **technical hypothesis**, not a guarantee the index will appear in the plan. On a very small table or a query matching nearly all rows, PostgreSQL may pick `Seq Scan` plus `Sort` even when the index exists.

### Sample Data for Learning vs. Sufficient Volume for Benchmarking

You can insert a few rows to verify SQL correctness:

```sql
INSERT INTO sales_orders
    (tenant_id, customer_id, status, created_at, total_amount)
VALUES
    (7, 101, 'PAID', '2026-11-01T10:00:00Z', 120000.00),
    (7, 102, 'NEW',  '2026-11-02T09:00:00Z',  85000.00),
    (7, 103, 'PAID', '2026-11-03T08:00:00Z', 240000.00),
    (8, 201, 'NEW',  '2026-11-03T08:30:00Z', 170000.00);
```

**Never use four rows to judge whether an index is effective.** Plans on tiny tables rarely represent production. Performance tests need sufficiently large data, realistic tenant/status/date distributions, updated statistics, and comparable DB settings.

In a lab environment, after loading bulk data or creating an index, run:

```sql
ANALYZE sales_orders;
```

`ANALYZE` updates PostgreSQL statistics so the planner estimates row counts and selectivity more accurately. It **does not guarantee** the planner always chooses the index, and refreshing statistics can shift plans in either direction.

## 3. Distinguishing `EXPLAIN` and `EXPLAIN ANALYZE`

The two commands answer different questions:

| PostgreSQL Tool | Behavior | Question Answered |
|---|---|---|
| `EXPLAIN SELECT ...` | Plans the query, typically **without executing** the `SELECT` | "What does the planner intend to do?" |
| `EXPLAIN (FORMAT JSON) SELECT ...` | Outputs the plan in structured format | "Can tooling parse/store the plan automatically?" |
| `EXPLAIN (ANALYZE) SELECT ...` | **Executes** the `SELECT` and records actual rows/timings | "What did the query actually do?" |
| `EXPLAIN (ANALYZE, BUFFERS) SELECT ...` | Executes and adds buffer statistics | "Where did page reads/writes happen?" |

Examples:

```sql
EXPLAIN
SELECT id, customer_id, total_amount, created_at
FROM sales_orders
WHERE tenant_id = 7
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, customer_id, total_amount, created_at
FROM sales_orders
WHERE tenant_id = 7
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

**Important warning:** `EXPLAIN ANALYZE` **executes the statement**. Used on `INSERT`, `UPDATE`, `DELETE`, or statements with side effects, it can **actually modify data**, fire triggers, and acquire locks. Never run it casually against production just to inspect a plan.

Even on `SELECT`, `EXPLAIN ANALYZE` can run a heavy query for a long time, invoke functions with side effects, generate heavy I/O, or hold resources. Run it against a **test database** with appropriate permissions, settings, and timeouts. When you only want an estimated plan without executing SQL, prefer plain `EXPLAIN` without `ANALYZE`.

### 3.1. Estimated Cost Is Not Milliseconds

A PostgreSQL plan may show:

```text
Index Scan using idx_sales_orders_tenant_created_id on sales_orders
  (cost=0.43..120.00 rows=50 width=40)
```

Here:

- `cost=startup..total` uses the **planner's internal cost units**, not an exact millisecond prediction.
- `rows` is the **estimated row count** emitted by that node from statistical models.
- `width` is the estimated average row size in bytes at that node.
- The index name indicates which index the plan intends to scan.

Do not interpret `cost=20` as meaning 20 ms. The optimizer uses cost solely to compare candidate plans under configured assumptions; **actual measurement** requires `EXPLAIN ANALYZE` or application-side timing.

## 4. Reading Common Plan Operators

An execution plan is an **operator tree**. Child nodes feed rows upward to parent nodes. Identify where the DBMS reads data, filters, joins, sorts, and aggregates.

| PostgreSQL Operator | Meaning | What to Check |
|---|---|---|
| `Seq Scan` | Sequential table scan | Rows read/filtered, fraction of table needed, table size |
| `Index Scan` | Scans index then fetches needed table rows | `Index Cond`, rows returned, heap accesses |
| `Index Only Scan` | Attempts to satisfy query from index alone | `Heap Fetches`, whether columns are covered, visibility map |
| `Bitmap Index Scan` + `Bitmap Heap Scan` | Collects row locations from index, reads heap in page order | Heap pages touched, selectivity, `Recheck Cond` |
| `Sort` | Sorts rows | Memory usage, sort method, temp I/O, whether an index could avoid it |
| `Nested Loop` | Loops over outer rows and probes inner side | `loops` count, rows per iteration, inner index |
| `Hash Join` | Builds hash table and probes matches | Hash size, batches, memory, row counts |
| `Merge Join` | Merges pre-sorted inputs | Sort/index cost, row counts |
| `Aggregate` / `HashAggregate` | Computes aggregates like `COUNT`, `SUM` | Input row count, memory, group count |
| `Limit` | Stops once limit is reached | Whether child nodes can stop early or still scan/sort everything first |

### 4.1. `Seq Scan` Is Not Always a Bug

If a table holds only a few hundred rows, or a query returns 90% of rows, reading the table sequentially can be cheaper than traversing an index and jumping to individual heap locations. Adding an index solely to eliminate a `Seq Scan` can slow down writes without improving reads.

Ask: **how many rows does the query return compared to table size, and how many rows are scanned only to be discarded?**

### 4.2. `Index Scan` Is Not Always Fast

Even when an index is used, a query can still be slow if:

- The index predicate is not selective enough, reading huge numbers of rows.
- The query selects many non-indexed columns, triggering excessive random heap fetches.
- Later steps perform expensive sorting, aggregation, or joins.
- The index faces I/O contention, cold caches, or table/index bloat.
- The query executes repeatedly (N+1) even if each call is fast.

A "correct-looking" index scan never replaces actual measurement.

### 4.3. `Index Only Scan` Can Still Read the Heap

In PostgreSQL, `Index Only Scan` skips heap reads only when all needed columns reside in the index **and** row visibility can be verified appropriately. Therefore check `Heap Fetches` in the actual plan; the operator name "Index Only" does not guarantee zero heap access.

When adding `INCLUDE` columns to an index, weigh index size and `INSERT`/`UPDATE` overhead; covering indexes are not free.

## 5. Reading `EXPLAIN (ANALYZE, BUFFERS)` Methodically

When inspecting an actual plan, do not look solely at `Execution Time` at the bottom. Read top-down to establish scope, then follow the expensive branches:

```text
Limit (actual time=... rows=20 loops=1)
  -> Index Scan using idx_sales_orders_tenant_created_id ...
       (actual time=... rows=20 loops=1)
       Index Cond: (tenant_id = 7 ...)
Planning Time: ...
Execution Time: ...
```

*This is a structural illustration, not output from running on the four sample rows. Operators, timings, and row counts vary by environment.*

Key fields to read:

| Field | Meaning | Practical Question |
|---|---|---|
| `actual time=start..end` | Observed average per-loop time at this node as instrumented by EXPLAIN, in ms | Which node takes the most time? |
| `rows` under `actual` | Actual rows emitted **per execution loop of the node** | How far off is it from estimated `rows`? |
| `loops` | Number of times the node executed | Is an inner Nested Loop node executing thousands of times? |
| `Rows Removed by Filter` | Rows discarded by a filter predicate | Can that predicate be pushed into `Index Cond`? |
| `Index Cond` | Conditions evaluated during index access | Does the index match the primary predicates? |
| `Filter` | Conditions checked after node access | Are too many rows read only to be filtered out? |
| `Sort Method` / `Disk` | Sort strategy and disk spill indicators | Are `ORDER BY` or memory limits causing temp I/O? |
| `Buffers: shared hit` | Blocks found in PostgreSQL's shared buffer cache | Is the query touching many cached blocks? |
| `Buffers: shared read` | Blocks PostgreSQL read into shared buffers | Is there significant I/O to examine? |
| `temp read/written` | Temporary blocks read/written, often from sorts/hashes | Is it spilling to disk? |
| `Planning Time` | Planner duration | Is complex SQL spending noticeable time planning? |
| `Execution Time` | Execution time reported by EXPLAIN | How does it compare with end-to-end JDBC latency? |

**Watch out for rows in looped nodes:** `actual rows` is normally the average per iteration, so examine **`rows × loops`** to gauge total work. Never see `rows=1` and assume a node is cheap when `loops=100000`.

**Note on I/O:** `shared read` reports blocks PostgreSQL read into its shared buffer cache; those blocks may come from the OS page cache and **do not prove every block was a physical disk read**. `shared hit` counts hits in PostgreSQL shared buffers, not a Java application cache.

### Estimation Mismatches Are Important Signals

Example:

```text
Nested Loop (cost=... rows=10 ...)
            (actual time=... rows=500000 loops=1)
```

When the planner estimates 10 rows but encounters 500,000 rows, picking `Nested Loop` instead of a hash or merge join can become very expensive. Causes include:

- Outdated row-count/distribution statistics.
- Correlated columns that single-column statistics fail to model.
- Heavy data skew across tenants or values.
- Hard-to-estimate predicates, expressions, or functions hiding selectivity.
- Parameter plans differing across executions.

Verify the root cause before intervening. In PostgreSQL, extended statistics (`CREATE STATISTICS`) can help in some correlated-column cases, though you must measure real impact rather than adding statistics blindly to every query.

## 6. Composite Index Column Order Must Follow the Query

The index:

```sql
CREATE INDEX idx_sales_orders_tenant_created_id
ON sales_orders (tenant_id, created_at DESC, id DESC);
```

matches the pattern `tenant_id = ?` + `created_at` range + `ORDER BY created_at DESC, id DESC` in many PostgreSQL B-tree cases. However, it is not automatically optimal for queries filtering solely on `created_at` without `tenant_id`.

### 6.1. Equality Predicates First, Range Predicates Next

A useful heuristic for many B-tree-based DBMSs:

- **Equality** columns are strong candidates at the leading edge of the index.
- **Range** columns (`>=`, `<`, `BETWEEN`) generally follow next.
- Consider `ORDER BY` columns and sort direction to avoid explicit sorts.
- Columns needed only in output can be considered for `INCLUDE` if supported by the DBMS, after evaluating size and update frequency.

This is a heuristic, **not an immutable law**: optimizers may use skip scans, bitmaps, index intersection, or specialized features; optimal column order also depends on distinct value counts, joins, limits, and data distribution.

### 6.2. Example: Single-Column Index vs. Composite Index

For the query:

```sql
SELECT id, total_amount
FROM sales_orders
WHERE tenant_id = 7
  AND created_at >= TIMESTAMPTZ '2026-11-01T00:00:00Z'
  AND created_at <  TIMESTAMPTZ '2026-12-01T00:00:00Z'
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

A single-column index on `tenant_id` narrows down to tenant 7's orders, yet must still check the date range and sort. The composite index can substantially reduce that work.

Even so, if tenant 7 has only a few rows or the date window is huge, the planner may pick another plan. Inspect plans across **both large and small tenants** and across narrow/wide date ranges instead of testing only one convenient parameter set.

### 6.3. Indexes Carry Trade-Offs

Every new index has costs:

- Increased disk storage.
- Extra work on `INSERT`, `DELETE`, and any `UPDATE` touching indexed columns.
- Higher vacuum/maintenance, backup, or replication overhead depending on architecture.
- Potential plan changes across unrelated queries.
- Cache contention against table data.

An index speeding up a rarely called `SELECT` may not be worth slowing down a table receiving tens of thousands of writes per second. Evaluate both **read workload** and **write workload**.

## 7. Poorly Written Queries Can Also Prevent Indexes from Helping

A good index cannot rescue every predicate shape.

### 7.1. Applying Functions to Timestamp Columns

Less index-friendly example:

```sql
-- Tends to prevent direct range lookup on created_at:
SELECT id
FROM sales_orders
WHERE DATE(created_at) = DATE '2026-11-01';
```

Wrapping a column in a function often stops the DBMS from using a standard index on `created_at` for search bounds. An expression index in PostgreSQL can cover matching expressions, though writing an explicit range is usually clearer:

```sql
SELECT id
FROM sales_orders
WHERE created_at >= TIMESTAMPTZ '2026-11-01T00:00:00Z'
  AND created_at <  TIMESTAMPTZ '2026-11-02T00:00:00Z';
```

This defines a **UTC day range**. If business logic operates in `Asia/Ho_Chi_Minh` or a DST-observing zone, convert **start of local day** and **start of next local day** into corresponding instants rather than blindly adding 24 hours.

### 7.2. Mismatched Comparison Types and Implicit Casts

Passing a `String` for a numeric or date column can force the DBMS to cast values or pick suboptimal plans depending on driver and SQL. Bind matching types:

```java
ps.setLong(1, tenantId);
ps.setObject(2,
        java.time.OffsetDateTime.ofInstant(
                fromInstant, java.time.ZoneOffset.UTC));
ps.setObject(3,
        java.time.OffsetDateTime.ofInstant(
                toInstant, java.time.ZoneOffset.UTC));
```

Using `OffsetDateTime` with JDBC 4.2 and PostgreSQL `TIMESTAMPTZ` preserves instant semantics consistently; verify on your real driver. For other column types, choose the matching Java/SQL types.

### 7.3. Leading vs. Trailing Wildcards

Standard B-tree indexes can support prefix predicates like `LIKE 'ABC%'` under matching collation/operator classes, whereas leading wildcards like `LIKE '%ABC'` normally cannot leverage standard B-tree prefix lookups. In PostgreSQL, `pg_trgm` or specialized index types can serve substring patterns, subject to extension configuration and workload testing.

Never assume every `LIKE` uses an index or every `ILIKE` cannot be indexed; inspect the actual plan together with collation and index definitions.

### 7.4. `SELECT *` Forces Reading Extra Data

If the app only needs `id` and `status`, `SELECT *` forces the DB/driver to fetch more columns. It can also prevent an index from covering the query, increasing heap reads and network bytes.

Select only needed columns:

```sql
SELECT id, status
FROM sales_orders
WHERE tenant_id = ?
ORDER BY created_at DESC, id DESC
LIMIT ?;
```

Even if selecting fewer columns does not alter the plan, it can still lower buffer work and network transfer; measure both latency and bytes/rows returned.

## 8. Keep Query and JDBC Parameters Realistic When Running `EXPLAIN`

A common mistake when a production query is slow for `tenant_id=9000` is running:

```sql
EXPLAIN SELECT ... WHERE tenant_id = 1;
```

If tenant 1 has 10 rows while tenant 9000 has 10 million rows, that comparison is unrepresentative.

To evaluate properly:

1. Grab the **exact SQL** executed by the DAO/repository, never guessing from a business description.
2. Record **bind parameter data types** and a representative set of test-safe parameter values.
3. Cover multiple cases: small/large tenants, recent/old dates, populated/empty results.
4. Run against the same DB/driver/config or a matching environment, avoiding mismatched setups.
5. Inspect both **estimated and actual** plans in a controlled scope.
6. Compare full end-to-end JDBC elapsed time, since transfer/network/fetch also contribute.
7. Document DBMS version, `ANALYZE` timestamp, row counts, and current indexes.

### 8.1. Prepared Statements and Generic vs. Custom Plans

PostgreSQL can select a **custom plan** tailored to specific parameter values or a **generic plan** reused across executions of a prepared statement, depending on planner policies and thresholds. The JDBC driver also has client/server statement preparation behavior and thresholds.

Thus, a plan from literal SQL like `WHERE tenant_id=7` **does not necessarily** match the plan used when the application executes the query via `PreparedStatement` across many calls with varying inputs.

If you suspect a *parameter-sensitive plan*, reproduce the **exact JDBC execution path, driver version, bind values, and execution count**. Use PostgreSQL DBA tools in a lab to inspect generic/custom plans; never push plan-forcing settings into production without evaluating the entire workload.

## 9. Java Example: Inspecting the Plan from the `PreparedStatement` Itself

When tuning JDBC, you can run an **`EXPLAIN` sharing the exact `SELECT` structure and bind types** to inspect the plan. The PostgreSQL example below runs `EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT)`, which **executes the `SELECT`**. Use only in controlled diagnostic environments, never as an endpoint accepting arbitrary user SQL.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;

public final class OrderPlanInspector {
    private OrderPlanInspector() {
    }

    public static List<String> explainOrders(
            DataSource source,
            long tenantId,
            Instant fromInclusive,
            Instant toExclusive,
            int maxRows) throws SQLException {

        if (source == null || fromInclusive == null
                || toExclusive == null
                || !fromInclusive.isBefore(toExclusive)
                || maxRows <= 0 || maxRows > 1000) {
            throw new IllegalArgumentException("Invalid EXPLAIN parameters");
        }

        String sql =
                "EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT) " +
                "SELECT id, customer_id, total_amount, created_at " +
                "FROM sales_orders " +
                "WHERE tenant_id = ? " +
                "  AND created_at >= ? " +
                "  AND created_at < ? " +
                "ORDER BY created_at DESC, id DESC " +
                "LIMIT ?";

        List<String> plan = new ArrayList<>();

        try (Connection connection = source.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setLong(1, tenantId);
            ps.setObject(2, OffsetDateTime.ofInstant(
                    fromInclusive, ZoneOffset.UTC));
            ps.setObject(3, OffsetDateTime.ofInstant(
                    toExclusive, ZoneOffset.UTC));
            ps.setInt(4, maxRows);

            // JDBC timeout in seconds; not a hard deadline
            // across every driver, network, or SQL statement.
            ps.setQueryTimeout(10);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    plan.add(rs.getString(1));
                }
            }
        }

        return plan;
    }
}
```

Invoking in a test with a PostgreSQL `DataSource`:

```java
List<String> lines = OrderPlanInspector.explainOrders(
        dataSource,
        7L,
        Instant.parse("2026-11-01T00:00:00Z"),
        Instant.parse("2026-12-01T00:00:00Z"),
        20);

lines.forEach(System.out::println);
```

Points to verify:

- `PreparedStatement` still binds parameters rather than concatenating `tenantId` or dates into SQL.
- The `ResultSet` from `EXPLAIN ... FORMAT TEXT` returns **plan text lines**, not `sales_orders` rows.
- When `ANALYZE` is enabled, the DBMS executes the `SELECT` to collect metrics, so timings reflect real load and cache state.
- Never run this diagnostic code automatically on every production request; heavy queries or bad parameters can significantly add load.
- For structured automated analysis, PostgreSQL supports `FORMAT JSON`; use a proper JSON parser and account for output schema changes across versions.

**Warning about DML:** Never turn this helper into a generic `explain(String sql)` accepting arbitrary SQL. `EXPLAIN ANALYZE UPDATE/DELETE/INSERT` can modify data and trigger side effects; even a subsequent rollback cannot promise undoing external side effects.

### 9.1. Reading JSON Plans in Automation

PostgreSQL supports:

```sql
EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
SELECT id
FROM sales_orders
WHERE tenant_id = 7
LIMIT 10;
```

`FORMAT JSON` is convenient for saving plan trees in test tooling or performance profiles. Keep in mind field/operator names can evolve across PostgreSQL releases, and `ANALYZE` still executes the SQL. Avoid brittle assertions like "plan must contain Index Scan" across arbitrary data sizes; prefer asserting real metrics and performance behavior.

## 10. Measure End-to-End JDBC Latency, Not Only DB Time

`EXPLAIN ANALYZE` measures PostgreSQL server execution as instrumented internally, while user requests also incur:

```text
HTTP request
  -> wait for connection from pool
  -> prepare / bind / send SQL
  -> DB planning and execution
  -> driver fetches data / network
  -> Java iterates ResultSet and maps objects
  -> serialize payload / return HTTP response
```

If DB `Execution Time` is 2 ms while the endpoint takes 500 ms, the culprit may be pool wait, N+1 queries, network latency, Java work, serialization, or a downstream service. Measure **individual stages** instead of blindly adding indexes.

Example measuring from connection borrow through consuming all rows:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.concurrent.TimeUnit;

public final class JdbcLatencyProbe {
    private JdbcLatencyProbe() {
    }

    public static long countFetched(
            DataSource source,
            long tenantId,
            Instant from,
            Instant to) throws SQLException {

        String sql =
                "SELECT id, customer_id, total_amount, created_at " +
                "FROM sales_orders " +
                "WHERE tenant_id = ? " +
                "  AND created_at >= ? AND created_at < ? " +
                "ORDER BY created_at DESC, id DESC";

        long beforeBorrow = System.nanoTime();

        try (Connection connection = source.getConnection()) {
            long afterBorrow = System.nanoTime();

            long count = 0L;
            try (PreparedStatement ps = connection.prepareStatement(sql)) {
                ps.setLong(1, tenantId);
                ps.setObject(2, OffsetDateTime.ofInstant(from, ZoneOffset.UTC));
                ps.setObject(3, OffsetDateTime.ofInstant(to, ZoneOffset.UTC));

                try (ResultSet rs = ps.executeQuery()) {
                    while (rs.next()) {
                        // Read columns so measurement includes JDBC fetch.
                        rs.getLong("id");
                        rs.getLong("customer_id");
                        rs.getBigDecimal("total_amount");
                        rs.getObject("created_at", OffsetDateTime.class);
                        count++;
                    }
                }
            }

            long afterFetch = System.nanoTime();
            System.out.println("Pool borrow (ms): " +
                    TimeUnit.NANOSECONDS.toMillis(
                            afterBorrow - beforeBorrow));
            System.out.println("SQL + fetch + mapping (ms): " +
                    TimeUnit.NANOSECONDS.toMillis(
                            afterFetch - afterBorrow));
            System.out.println("Rows fetched: " + count);
            return count;
        }
    }
}
```

This is a **learning probe**, not a production-grade microbenchmark. Printing to stdout, GC, JIT, cached plans, network jitter, and DB cache warmth heavily affect single runs. In production use metrics/tracing, slow-query logs, and `p50/p95/p99` percentiles across many requests.

When comparing before/after index creation, keep data volume, date range, result size, and measurement methodology identical. Timing only `executeQuery()` without iterating `rs.next()` misses most **fetch** time depending on the driver.

## 11. Why Didn't the Optimizer Use the Index I Just Created?

Do not reflexively try to "force the index" when `EXPLAIN` omits `Index Scan`. Check in order:

1. **Small table or huge result:** `Seq Scan` may genuinely be cheaper.
2. **Stale statistics:** bulk data loaded without `ANALYZE`, or distribution shifted markedly.
3. **Low predicate selectivity:** `status='NEW'` might match 80% of the table.
4. **Wrong composite column order:** filtering only on the second column without the leading column.
5. **Column expressions:** `LOWER(email)`, `DATE(created_at)`, casts, or functions may require expression indexes or query rewrites.
6. **Bind type / implicit conversion:** SQL and Java are comparing mismatched types.
7. **ORDER BY / JOIN / aggregation:** an index might help filtering while making the overall plan costlier.
8. **Parameter-sensitive plans:** bound queries may use a generic plan differing from literal tests.
9. **Table/index bloat, caching, and I/O cost settings:** planner cost assumptions diverge from reality.
10. **Inapplicable index definition:** partial index predicates, operator classes, collations, or index types do not match SQL predicates.

### 11.1. Partial Indexes Must Match Query Predicates

In PostgreSQL, a partial index can target frequently queried statuses:

```sql
CREATE INDEX idx_sales_orders_paid_recent
ON sales_orders (tenant_id, created_at DESC)
WHERE status = 'PAID';
```

This index helps when queries **only request PAID orders** and the planner can prove the predicate holds. However:

- It **does not serve** arbitrary `status` values.
- With a prepared statement `WHERE status = ?` and a generic plan unaware of specific runtime values, the planner may not prove `status='PAID'` always holds.
- Hard-coding literals in SQL just to trigger an index is an architectural choice requiring assurance that business logic truly uses only that status.
- Partial indexes still incur write/maintenance cost for matching rows.

Verify plans along the **real query execution path**, not just by checking `pg_indexes`.

### 11.2. Covering Indexes (`INCLUDE`)

PostgreSQL supports:

```sql
CREATE INDEX idx_sales_orders_tenant_recent_cover
ON sales_orders (tenant_id, created_at DESC, id DESC)
INCLUDE (customer_id, total_amount);
```

When all selected columns exist in the index, the planner can consider `Index Only Scan`. Still, `INCLUDE` enlarges the index and can hurt write speed and cache hit ratios. Queries returning millions of rows may not benefit. Moreover, `Index Only Scan` may still need `Heap Fetches` to check visibility.

Avoid mechanically maintaining both a plain composite index and an overlapping covering index: they duplicate work and increase maintenance overhead.

## 12. Observing Existing Indexes and Their Usage

### 12.1. JDBC Metadata Shows Declared Indexes

`DatabaseMetaData.getIndexInfo(...)` inspects table indexes for schema discovery:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;

public static void showIndexes(Connection connection)
        throws SQLException {

    DatabaseMetaData meta = connection.getMetaData();

    // catalog, schema, table here are exact names,
    // not patterns containing % or _.
    try (ResultSet rs = meta.getIndexInfo(
            null, "public", "sales_orders", false, false)) {

        while (rs.next()) {
            short type = rs.getShort("TYPE");
            if (type == DatabaseMetaData.tableIndexStatistic) {
                continue;
            }

            String index = rs.getString("INDEX_NAME");
            String column = rs.getString("COLUMN_NAME");
            short ordinal = rs.getShort("ORDINAL_POSITION");

            System.out.println(index + " position " +
                    ordinal + " -> " + column);
        }
    }
}
```

This snippet is a Java helper; the caller owns and closes `Connection`. Setting `approximate=false` requests accurate metadata within driver capabilities, without forcing the DBMS to run expensive checks beyond its contract.

`getIndexInfo(...)` reveals **declared indexes**, not whether the planner **chose an index for your slow query**. Inspect `EXPLAIN` for the actual plan.

### 12.2. PostgreSQL Index Usage Statistics

With suitable permissions, you can query:

```sql
SELECT schemaname,
       relname,
       indexrelname,
       idx_scan,
       idx_tup_read,
       idx_tup_fetch
FROM pg_stat_user_indexes
WHERE relname = 'sales_orders'
ORDER BY idx_scan DESC;
```

These are cumulative PostgreSQL statistics, not a trace of any single query. Counters can be reset and reflect mixed workloads over an observation window. Seeing `idx_scan=0` at one moment is not enough to drop an index: it might serve seasonal queries, constraints, or periodic jobs.

If `pg_stat_statements` is configured by DBAs, it helps rank queries by total time, call count, and returned rows. Never assume the extension is installed or that every app has permission to install it.

## 13. Evaluate Against a Representative Workload, Not One Query

An index can accelerate query A while degrading write throughput or altering query B's plan. Evaluate a **workload suite** before concluding:

| Scenario | Data / Conditions | Key Metrics |
|---|---|---|
| Small tenant, latest 20 orders | A few dozen rows/tenant | Latency, plan, planning overhead |
| Large tenant, latest 20 orders | Millions of orders/tenant | Buffers and rows scanned to return 20 rows |
| Very wide date window | Returns many rows | Seq Scan vs. Index Scan, fetch, network bytes |
| Narrow empty window | Returns near-zero rows | Index seek, planning overhead |
| Status report | `GROUP BY status` | Aggregates, sort/hash, input rows |
| Continuous order writes | Heavy `INSERT`/`UPDATE` | Throughput, WAL, locks, CPU, index maintenance |
| Competing queries | Concurrent reads and writes on same table | p95/p99, lock waits, transaction contention |

For each scenario, record **before and after**:

- Java median and p95/p99 latency.
- `Planning Time`, `Execution Time`, and actual rows from lab `EXPLAIN ANALYZE`.
- `shared hit/read`, temp I/O, and rows removed by filter.
- Returned row count, row width, and network payload volume.
- DB CPU/IO, pool waits, concurrent load, deadlocks/timeouts.
- Write throughput and commit latency.

Compare under **equivalent representative conditions**. Benchmarking once on a cold cache and again on a warm cache creates fake "improvements" unrelated to the index. Run multiple rounds, alternate execution order sensibly, and log cache/instance conditions to reduce bias.

### 13.1. When Should You Consider Keyset Pagination?

With `ORDER BY created_at DESC, id DESC`, `OFFSET 100000 LIMIT 20` can force the DB to process and discard huge numbers of rows even with a good index.

When the UI navigates sequentially by cursor (without jumping arbitrarily to page 5000), consider **keyset pagination**:

```sql
SELECT id, created_at, total_amount
FROM sales_orders
WHERE tenant_id = ?
  AND (created_at, id) < (?, ?)
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

In descending order, tuple comparison on matching ordered columns lets queries resume directly from the previous page's boundary. Include the `id` tie-breaker for deterministic ordering, and verify boundary, NULL, type, and collation handling. Keyset does not fit every pagination UI, but is worth evaluating whenever offsets grow deep.

## 14. MySQL, Oracle, and SQL Server: Same Idea, Different Tools

This lesson uses PostgreSQL for examples, yet asking "Which plan did the DB choose?" is universal. Exact commands and output fields cannot be copied verbatim across engines:

| DBMS | Example Tools | Points to Keep in Mind |
|---|---|---|
| PostgreSQL | `EXPLAIN`, `EXPLAIN (ANALYZE, BUFFERS)`, `FORMAT JSON` | Distinguish estimated vs. actual, read `loops`/buffers |
| MySQL | `EXPLAIN SELECT ...`, `EXPLAIN FORMAT=JSON ...`, `EXPLAIN ANALYZE` on supported versions | Inspect `type`, `key`, `rows`, `Extra`, or execution tree by version |
| Oracle Database | `EXPLAIN PLAN`, `DBMS_XPLAN`, execution plans in diagnostic tools | Distinguish estimated plan vs. actual cursor plan by version/privileges |
| SQL Server | Estimated/Actual Execution Plans in management tools, DMVs/Query Store | Check scans/seeks, actual vs. estimated rows, warnings, memory grants |

Do not equate PostgreSQL `cost` units with Oracle or SQL Server cost units. Even within one DBMS, optimizer upgrades can shift plan choices. When a performance regression happens, capture **version, plan, SQL, schema/indexes/statistics, and workload** for comparison.

## 15. Common Optimization Mistakes

| Bad Reflex | Consequence | Better Approach |
| --- | --- | --- |
| See `Seq Scan`, add an index immediately | Hurts write speed, may not speed up reads | Check selectivity, table size, and actual plan |
| See `Index Scan` and declare the query healthy | May still hide many heap reads, sorts, or loops | Read actual rows, loops, filters, buffers, and latency |
| Compare `cost` to milliseconds | Misjudges optimization priorities | Use cost to understand planner choices; measure real time |
| Run `EXPLAIN ANALYZE UPDATE` in production | Can modify data and fire triggers | Measure in test environments; use plain `EXPLAIN` for estimates |
| Index every column in `WHERE` | Redundant indexes, slower writes, wasted disk | Design around query patterns and workload |
| Test on a table with a few rows | Planner picks seq scan; false production conclusions | Seed representative data, update statistics |
| Test only `tenant_id=1` | Misses data skew and parameter-sensitive plans | Test diverse realistic parameter values |
| Write `DATE(created_at)` then wonder why index isn't used | Loses index-friendly range bounds | Use half-open ranges or matching expression indexes |
| Use `SELECT *` on wide tables | Increases bytes transferred, heap reads, and memory | Select only needed columns |
| Time `executeQuery()` without fetching rows | Misses most data transfer cost | Measure until all rows are consumed |
| Focus on DB when endpoint is bottlenecked on pool | Adding indexes does not fix pool starvation | Separate pool wait, DB time, network, and mapping |
| Hard-assert "plan must be Index Scan" | Flaky tests when stats/versions change | Verify correctness, latency, and treat plans as signals |
| Compare before/after under different cache states | Credits index for cache warming | Standardize workload and run repeated trials |
| Ignore write-workload cost | Faster reads at the expense of badly degraded writes | Measure `INSERT`/`UPDATE`/`DELETE` and contention too |

## 16. Integrated Practice Exercises

The exercises below use PostgreSQL and a configured `DataSource`. Never run stress tests or `EXPLAIN ANALYZE` on production without controlling load and side effects.

### Exercise 1: Comparing With and Without an Index

In a lab environment, populate a large table and record plans/latencies for the `tenant_id` + `created_at` query before adding the composite index. Create `idx_sales_orders_tenant_created_id`, run `ANALYZE`, and re-measure with the same parameter sets. Do not judge from a single run or plan.

### Exercise 2: Inspecting Operators and Row Counts

Run `EXPLAIN (ANALYZE, BUFFERS)` for a low-volume tenant and a high-volume tenant. Record `Seq Scan`/`Index Scan`/`Bitmap Heap Scan`, estimated vs. actual rows, `loops`, and `shared hit/read`. If row estimates diverge sharply, update statistics in the lab and compare again.

### Exercise 3: Checking Sort and `LIMIT`

Compare queries with and without `ORDER BY created_at DESC, id DESC`. Check whether the plan contains `Sort` and how many rows the DB reads to emit `LIMIT 20`. Test a single-column index vs. composite index and note maintenance costs.

### Exercise 4: Sargability and Time Ranges

Compare `DATE(created_at) = ...` with `created_at >= ... AND created_at < ...`. Use the same UTC date boundaries or convert local day boundaries accurately. Verify identical query outputs, not just speed.

### Exercise 5: Bind Parameters and Plans

Call `OrderPlanInspector.explainOrders(...)` across several tenants and date ranges. Compare the `PreparedStatement` plan with `EXPLAIN` on literal SQL using the same values. If they differ, check generic/custom plans, driver settings, and transactions before concluding.

### Exercise 6: Impact on Writes

Load additional rows via transactional `PreparedStatement` batching, measuring throughput and commit latency with and without secondary indexes in a test environment. Evaluate whether the gain for one `SELECT` justifies the cost on `INSERT`/`UPDATE`.

### Exercise 7: Comparing DB and JDBC Measurements

Use `JdbcLatencyProbe` to measure borrow time, SQL + fetch time, and row counts. Compare with `EXPLAIN ANALYZE` under the same test conditions, analyzing gaps caused by pool, network, fetch, and Java mapping.

### Exercise 8: Optimizing Pagination

Compare deep `OFFSET` against keyset pagination on `(tenant_id, created_at DESC, id DESC)`. Verify stable ordering without duplicates or omissions on a steady snapshot; evaluate behavior under concurrent inserts.

## 17. Checklist Before Concluding an Index Helps

1. Did you capture the **exact SQL and parameters** from the JDBC call path?
2. Are returned data and business ordering still accurate?
3. Did you inspect `EXPLAIN` and `EXPLAIN ANALYZE` in an appropriate environment?
4. Do you understand `cost`, `estimated rows`, `actual rows`, `loops`, `Index Cond`, `Filter`, and `Buffers`?
5. Does the index column order match `WHERE`, `ORDER BY`, `JOIN`, and `LIMIT`?
6. Did you consider data skew, parameter types, generic/custom plans, and statistics freshness?
7. Did you measure **JDBC latency including fetch**, alongside pool waits, network, row count, and memory?
8. Did you evaluate both read **and** write workloads, not just a single `SELECT`?
9. Did you run multiple trials under comparable conditions and record DB/driver/index/statistics versions?
10. Do you have a rollback plan for index/query changes if production regresses?

## Key Takeaways

- **An index is a data-access path**, not a guarantee of fast queries.
- **`EXPLAIN` shows the intended plan; `EXPLAIN ANALYZE` actually executes the SQL** and must be used carefully.
- Read `estimated rows`, `actual rows × loops`, `Index Cond`, `Filter`, `Sort`, and `Buffers` to locate expensive steps.
- Composite indexes should align with **filter patterns, sort order, and data distribution**; every index adds storage and write overhead.
- `PreparedStatement` parameter types, exact SQL text, data skew, and **generic/custom plans** can alter optimizer decisions.
- **Measure both DB and Java/JDBC sides:** connection borrow, SQL execution, `ResultSet` fetching, and object mapping are separate costs.
- Optimize only after pinpointing the bottleneck and verifying across representative workloads, DBMSs, and drivers.

An evidence-based evaluation process keeps JDBC developers away from guesswork optimization: **inspect the plan → read row-count and I/O signals → form a hypothesis → test a small change → re-verify both business correctness and latency**. As a result, SQL and index improvements speed up queries without compromising system stability.
