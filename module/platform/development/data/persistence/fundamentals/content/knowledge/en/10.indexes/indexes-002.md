# Trade-offs Between Read Speed, Write Speed, and Storage in Index Design

## Learning Objectives

After this lesson, learners will be able to:

- Explain why adding an index can reduce query time while increasing write work and storage costs.
- Analyze the impact of index count, type, column order, and size on a Java application using a database.
- Select indexes based on actual queries, read/write ratio, selectivity, storage budget, and data consistency requirements.
- Measure results via execution plans, latency, write throughput, and storage size before deciding to deploy.

This lesson belongs to the **Indexes** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. In persistence design for Java applications, indexing is part of the schema and operational strategy: this decision affects queries, transactions, write latency, backups, recovery, and schema evolution.

## 1. Why Are There Trade-offs?

An index is an auxiliary data structure that helps the database management system find needed rows typically without reading the entire table. With a B-tree index, keys are organized in structured pages to support lookups, range queries, and ordered traversal. In return, the DBMS must **store this auxiliary structure and maintain it whenever data changes**.

On a table with millions of records, a query filtering very few rows can dramatically reduce the number of pages read thanks to an index. However, when inserting a new row, the database may have to add keys to each relevant index; when updating an indexed column, the database may have to update or version the corresponding index entries. Those operations consume CPU, memory, I/O, transaction log resources, and sometimes create additional contention.

Three main goals often conflict:

| Goal | What helps improve it? | Costs likely to arise |
| --- | --- | --- |
| Fast reads | Selective indexes matching filter predicates, sorting, and returned columns | Additional index pages, increased buffer cache pressure |
| Fast writes | Fewer auxiliary structures to maintain; favorable sequential writes | Read queries may have to scan more rows |
| Small storage footprint | Fewer indexes, compact keys, indexing only necessary subsets of data | Fewer fast access paths for queries |

These are **workload-specific** trade-offs, not a rule that having an index makes every query fast. If a query returns most of the table, sequential reading can be cheaper than traversing an index and randomly accessing many data pages. The query optimizer estimates costs and may intentionally avoid using an index.

### 1.1. Read Cost: Avoiding Unnecessary Reads, With an Extra Lookup Step

For example, a query fetching the 50 most recent orders for a tenant out of millions of orders:

- **Without a suitable index:** the DBMS may have to read many rows, filter, and then sort.
- **With a suitable index:** it can quickly locate the key range for the tenant and order status and scan the first 50 keys in the exact order.
- **When the index does not contain all returned columns:** after finding the keys, the database may still have to access the table to retrieve missing columns.

Intuitively, a B-tree reduces the search work to a few index pages plus the pages containing the result rows. Yet actual speed depends on data distribution, statistics, buffer cache, result row width, and table fetch count. An index well suited for a selective query is not necessarily good for a report reading nearly the entire table.

### 1.2. Write Cost: Every Index Must Be Maintained

Consider common operations:

- **INSERT:** creates the row and inserts entries into relevant indexes, potentially requiring index page splits (*page split*).
- **UPDATE:** if an indexed key changes, the DBMS must ensure the new access path points to the valid data version; both MVCC mechanics and update details depend on the engine.
- **DELETE:** corresponding index entries must be invalidated or cleaned up according to the DBMS's mechanism; space reclamation may occur later.
- **COMMIT and logging:** in a DBMS with WAL/redo logs, more index modifications can increase log volume and I/O, affecting commit latency, recovery, and replication.

A table with five secondary indexes does not mean every write is exactly five times slower. Cost depends on which columns change, index type, page residency in cache, concurrency level, engine execution mechanics, and hardware characteristics. Still, **every unnecessary index is a potential maintenance liability**.

### 1.3. Storage Cost: Beyond Disk Space Alone

Indexes occupy their own storage pages. Long keys, many columns, high row counts, and carried columns for covering queries (*covering*) can all increase size. Free space inside pages for writes, bloat from updates/deletes, logging, replicas, and backups are also part of operational cost.

Larger indexes can also evict useful data pages from RAM. Consequently, an index may speed up one query while occasionally slowing down others due to a lower cache hit ratio.

## 2. Running Example: A Multi-Tenant Order System

Suppose a Java application stores orders in PostgreSQL. Minimal table:

~~~sql
CREATE TABLE orders (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    customer_id  BIGINT NOT NULL,
    status       VARCHAR(16) NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    total_amount NUMERIC(14, 2) NOT NULL
);
~~~

The primary key already creates an access path on `id` in PostgreSQL; there is no need to create an identical index. The API frequently displays the 50 most recently paid orders:

~~~sql
SELECT id, customer_id, total_amount, created_at
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 50;
~~~

One index candidate is:

~~~sql
CREATE INDEX idx_orders_tenant_status_created_id
ON orders (tenant_id, status, created_at DESC, id DESC);
~~~

The meaning of column order in this query:

1. `tenant_id` and `status` are equality predicates that narrow down the key range.
2. `created_at DESC, id DESC` matches the result ordering, enabling retrieval of the first records without necessarily sorting the entire matching set.
3. `id` at the end provides deterministic ordering when multiple orders share the same creation timestamp, useful for pagination.

If only a `(status)` index is created, the number of distinct status values is usually small, so `status = 'PAID'` may match too many rows. PostgreSQL may choose a table scan over that index. Similarly, `(tenant_id, status, created_at)` is typically less optimal for a query filtering only on `created_at` without conditions on the preceding columns. The usefulness of the prefix rule also depends on the optimizer, engine, and query shape.

### 2.1. Two Optimization Approaches With Different Costs

**Approach A — composite B-tree index:** the index just created can serve multiple queries filtering by tenant and status, but it stores entries for all orders in all statuses. When status changes, this structure must be updated accordingly.

**Approach B — partial index with included data columns**, when most critical queries always search for `PAID` orders (PostgreSQL syntax):

~~~sql
CREATE INDEX idx_orders_paid_recent
ON orders (tenant_id, created_at DESC, id DESC)
INCLUDE (customer_id, total_amount)
WHERE status = 'PAID';
~~~

In Approach B, only rows satisfying `status = 'PAID'` belong to the index. Thus, if `PAID` orders are a small fraction, the index can be significantly smaller than a full-table index. The two columns in `INCLUDE` give the query a chance to read data directly from the index; **an index-only scan is not guaranteed** because PostgreSQL still evaluates row version visibility via the visibility map. Included columns also make each index entry larger.

If most orders are already paid, the size benefit of a partial index will be small. If the query passes `status` as a variable parameter, a prepared statement using a generic plan may not be able to prove the partial index predicate; this must be measured with the actual query style and execution mode.

These are **two candidates to compare**, not a recommendation to create both by default. Keeping both increases write and storage costs while they overlap heavily in the queries they can serve.

## 3. Index Options and the Three Types of Cost

| Option | When do reads benefit? | Write impact | Storage impact |
| --- | --- | --- | --- |
| No extra secondary index | Small table scans, queries reading most rows, or very write-heavy workloads | Minimal secondary index maintenance | Lowest secondary index footprint |
| Single-column B-tree | Equality or range lookups on a column useful for filtering | Maintain one additional key-ordered structure | Grows with row count and key size |
| Composite B-tree | Filter conditions and sort orders that commonly appear together | Higher cost when indexed keys change | Index entries are typically wider |
| Partial index | Queries consistently match the index's filter predicate | Fewer rows in the index; changes moving rows into/out of the filter set still incur cost | Can be substantially smaller if the filtered subset is small |
| Index with `INCLUDE` | Can avoid some table fetches when data and visibility allow | Maintain additional carried values | Each entry is wider; can affect page density |
| BRIN (PostgreSQL) | Range scans on data correlated with physical order, such as time-ordered logs | Usually lightweight because it stores page-range summaries | Very small, but matching rows must still be rechecked |
| GIN (PostgreSQL) | Conditions searching inside arrays, JSONB, text, and element sets | Can incur significant work updating inverted entries | Can be substantially large depending on data |

No absolute ranking exists for which type is fastest. For example, BRIN does not replace B-tree for exact 1-row lookups, yet it can be worthwhile for massive event tables inserted largely in chronological order under strict storage budgets. Types such as Hash, GiST, GIN, BRIN, and equivalents have engine-dependent syntax and limitations.

### 3.1. Index Count Is a Design Parameter

Imagine the `orders` table has these needs:

- API reading an order by `id`: already served by the primary key.
- API reading recently paid orders per tenant: candidate for a composite or partial index.
- Monthly revenue report needing most rows: may be better suited to sequential scan, batch aggregation, periodic summary tables, or partitioning.
- A rarely used search by `customer_id`: must weigh frequency and desired latency before adding an index solely for it.

Adding an index for every individual column is usually wasteful. Nor is a composite index equivalent to the sum of single-column indexes: key order determines which filters and sorts are served efficiently.

### 3.2. Key Size and Row Width

A rough estimate:

`Index size ≈ number of entries × average bytes per entry / fillfactor`

Assume an **illustrative scenario**, not a PostgreSQL measurement: 8 million entries, averaging 32 bytes/entry, and an 80% fill factor require roughly `8,000,000 × 32 / 0.8 = 320,000,000` bytes, or approximately 305 MiB. Actual size also depends on page headers, tuple pointers, metadata, engine deduplication/compression, row versions, key distribution, and fragmentation.

Adding multiple wide indexes on a large table causes total storage to grow rapidly. Disk space for index builds, WAL, backups, and replicas must be accounted for—not merely the primary file size at one point in time.

## 4. Why Can an Index Good for Reads Slow Down Writes?

Consider an order's lifecycle:

1. `INSERT` order with `status = 'NEW'`: the full-table B-tree receives a new entry; the partial index `WHERE status = 'PAID'` does not receive this entry yet.
2. `UPDATE` status `NEW → PAID`: the database must maintain the corresponding key or index entry; the order now enters the partial index.
3. `UPDATE` field `total_amount`: if the column is in `INCLUDE`, changing it may force updating index data; depending on engine/MVCC, updating a column not referenced by any index can sometimes take a cheaper write path.
4. `DELETE` order: valid state must be handled and associated index entries cleaned up.

In PostgreSQL, eligibility for a HOT update depends on not modifying columns referenced by relevant indexes and having enough space on the data page. An unnecessary index can inadvertently eliminate opportunities for update optimization. This mechanism should not be extrapolated verbatim to MySQL InnoDB or another engine.

High concurrent writes can also increase contention on index pages or I/O wait costs. On replicated systems, extra WAL can increase network traffic and replica lag. When deploying, therefore, measure both write throughput **and** p95/p99 write latency—not just the speed of an isolated `SELECT`.

## 5. Choosing Based on Workload and Service Constraints

A useful decision starts with **real queries, real traffic, and measurable goals**:

1. **List critical queries:** concrete SQL, `WHERE`, `JOIN`, `ORDER BY`, `LIMIT`, returned row counts, frequency, and p95/p99 latency.
2. **Characterize writes:** `INSERT`/`UPDATE`/`DELETE` ratios, frequently modified columns, transactions per second, batch sizes, concurrency levels, and transaction paths.
3. **Inspect distributions:** rows per tenant, `PAID` ratio, distinct value counts per column, data skew by tenant/time. The same query may perform well for a small tenant and poorly for a very large tenant.
4. **Define budgets:** storage growth allowance, RAM/cache limits, backup/restore time, minimum throughput, and maximum write latency.
5. **Select a few grounded candidates**, then test with data and query ratios close to production.

One can intuitively express the total cost of a workload as:

`C = w_read × cost_read + w_write × cost_write + w_storage × cost_storage`

where the weights reflect the importance of each objective, and the `cost` terms must be **normalized on the same scale** before comparing. The formula is a thinking aid, not a ready-made optimization equation. In practice, there are usually hard constraints: all key API queries must stay under a p95 threshold, write speed must not drop below a minimum, and storage must fit within budget.

**Hypothetical** example: adding an index drops read p95 from 120 ms to 25 ms, while reducing write throughput from 10,000 to 8,000 records/s and adding 320 MB. If the SLO requires read p95 under 50 ms, writes of at least 7,000 records/s, and there is enough storage budget, this may be an acceptable trade-off. If the service requires at least 9,000 records/s for writes, the same option fails the requirement; try a partial index, batched writes, or redesigning data access.

**Do not drop indexes serving data constraints.** Indexes backing `PRIMARY KEY`/`UNIQUE` protect data correctness and relationships in addition to speeding up reads. Never drop them merely because a report shows low read frequency.

## 6. Measuring Before Deciding With PostgreSQL

Testing should be conducted in a production-like environment with equivalent table size, data distribution, engine version, configuration parameters, and read/write ratio. Compare the state **before and after** adding each index candidate, including index build cost.

### 6.1. Inspecting the Query Plan and Page Reads

~~~sql
ANALYZE orders;

EXPLAIN (ANALYZE, BUFFERS)
SELECT id, customer_id, total_amount, created_at
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 50;
~~~

Key details to examine:

- `Seq Scan`, `Index Scan`, `Bitmap Heap Scan`, or `Index Only Scan`: which access path the DBMS chose.
- `actual time` and `rows`: actual time and row count; compare against estimated rows to spot stale or skewed statistics.
- `shared hit/read` in `BUFFERS`: extent of pages served from cache versus needing to be read in.
- `Sort`, `Sort Method`: whether sorting is still required and whether it uses memory or temporary disk.

`EXPLAIN ANALYZE` **actually executes** the query. The example above is a `SELECT`, so it is suitable for measuring reads; do not run `UPDATE`/`DELETE` versions on production data without impact controls. First-run timings, warm-cache timings, and high-concurrency timings can differ.

### 6.2. Measuring Index Size and Usage

~~~sql
SELECT pg_size_pretty(pg_relation_size('idx_orders_tenant_status_created_id'))
       AS index_size;

SELECT pg_size_pretty(pg_indexes_size('orders')) AS all_indexes_size,
       pg_size_pretty(pg_total_relation_size('orders')) AS table_with_indexes;

SELECT indexrelname, idx_scan, idx_tup_read, idx_tup_fetch
FROM pg_stat_user_indexes
WHERE relname = 'orders'
ORDER BY indexrelname;
~~~

`pg_indexes_size` returns the total size of the table's indexes; `pg_total_relation_size` includes the table, TOAST if present, and indexes. Usage counters such as `idx_scan` are meaningful only when considering **the collection window, statistics reset time, and workload type**; an index backing a constraint may still be mandatory even with a low scan count.

For application queries, `pg_stat_statements` can be used if the extension is enabled; also measure Java-side p95/p99, transaction throughput, commit duration, WAL generated, CPU, memory, cache hit ratio, bloat, I/O, and replica lag. Showing that a single `SELECT` gets faster is not enough to prove the entire service is faster.

### 6.3. Reproducible Experiment

| Measurement item | Before adding | After adding | How to evaluate |
| --- | --- | --- | --- |
| Critical `SELECT`: p50/p95/p99 | Record baseline | Measure same parameters and data | Does it meet SLO and stay stable under load? |
| `INSERT`/`UPDATE`: tx/s, p95 | Record baseline | Run same status update ratio | Do writes drop below service threshold? |
| Buffer reads/hits and plan | Save `EXPLAIN` output | Compare per query | Does it genuinely reduce work? |
| Table/index size, WAL | Record size and growth rate | Monitor after sustained updates/deletes | Are disk and backup budgets sufficient? |
| CPU, I/O, locks/replica lag | Observe under mixed load | Repeat load | Did the bottleneck shift elsewhere? |

Test on data representing **small tenants, large tenants, and varying status distributions**. With large datasets, an index can cause the query plan to change as row counts grow; results from a table with a few thousand rows are rarely reliable.

## 7. Connecting to the Persistence Boundary in Java

The repository/DAO layer must generate queries consistent with the chosen index. The following example uses JDBC and `DataSource` to keep filters and sort order stable:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class OrderQueries {
    public record OrderView(long id, long customerId,
                            BigDecimal totalAmount, Instant createdAt) {}

    public static List<OrderView> latestPaid(
            DataSource dataSource, long tenantId, int requestedLimit)
            throws SQLException {

        int limit = Math.max(1, Math.min(requestedLimit, 100));
        String sql = """
            SELECT id, customer_id, total_amount, created_at
            FROM orders
            WHERE tenant_id = ? AND status = 'PAID'
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """;

        List<OrderView> orders = new ArrayList<>();
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, tenantId);
            statement.setInt(2, limit);
            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    orders.add(new OrderView(
                        rs.getLong("id"),
                        rs.getLong("customer_id"),
                        rs.getBigDecimal("total_amount"),
                        rs.getTimestamp("created_at").toInstant()));
                }
            }
        }
        return orders;
    }
}
~~~

The same `PreparedStatement` safely supports parameters for `tenant_id` and `LIMIT`. Keeping `status = 'PAID'` as a fixed condition matches the illustrated partial index; if the API switches to filtering arbitrary statuses, the index design and execution plan must be revisited. Limiting returned rows protects both the database and the application, yet still requires an appropriate index to avoid scanning and sorting too much data.

For deep pagination, a large `OFFSET` can force the database to scan and discard many rows. Keyset pagination (*keyset pagination*) with `(created_at, id)` is a better candidate for recent-order feeds:

~~~sql
SELECT id, customer_id, total_amount, created_at
FROM orders
WHERE tenant_id = ?
  AND status = 'PAID'
  AND (created_at, id) < (?, ?)
ORDER BY created_at DESC, id DESC
LIMIT ?;
~~~

With PostgreSQL and a non-NULL timestamp key, this tuple comparison corresponds to finding rows older than the pagination cursor in descending order. Every API must continue enforcing tenant filtering to prevent cross-tenant data access.

## 8. Operations and Schema Evolution

Adding an index in a live transactional environment is a schema change with its own costs. In PostgreSQL, one can consider:

~~~sql
CREATE INDEX CONCURRENTLY idx_orders_tenant_status_created_id
ON orders (tenant_id, status, created_at DESC, id DESC);
~~~

This command is designed to reduce write blocking compared to regular index creation, but it typically takes more time/resources, has transaction restrictions, and requires monitoring if it fails. `CREATE INDEX CONCURRENTLY` cannot run inside a transaction block; when using Flyway/Liquibase or automated migrations, execution must be configured accordingly. Provision sufficient disk space during the build and monitor CPU/I/O impact.

To remove duplicate indexes, check dependent queries, `UNIQUE`/`PRIMARY KEY` requirements, and rollback plans before deploying. `DROP INDEX CONCURRENTLY` can be used in PostgreSQL where appropriate, but never automatically drop constraint-backing indexes or assume every engine offers identical features.

Additionally, remember:

- Many indexes lengthen physical backups and restores depending on the method; logical backups may rebuild indexes and incur that cost during restore.
- Frequent updates/deletes can cause bloat; monitor maintenance, `VACUUM`/autovacuum, and consider `REINDEX` when evidence warrants it rather than rebuilding unconditionally on a schedule.
- Sensitive data can appear in index pages, WAL, backups, and replicas; authorization, encryption, and retention policies must apply to the entire persistence layer, not just table rows.
- In MySQL InnoDB, the primary key is the clustered index and secondary indexes store the primary key to locate rows. This makes secondary index costs different from PostgreSQL; always measure on the actual target engine.
- For engines using LSM-trees (such as RocksDB), read/write/storage decisions also depend on memtables, SSTables, compaction, Bloom filters, and write/read amplification; B-tree formulas cannot be applied directly.

## 9. Common Mistakes

**"If a query is slow, add an index."** First identify the bottleneck: the query might skip an index because it matches too many rows, uses wrong joins, has stale statistics, lacks a result limit, suffers from N+1 queries in an ORM, or is waiting on locks/I/O. Indexes cannot fix every root cause.

**"Every column should have its own index."** Multiple single-column indexes often cannot replace a single composite index aligned with filter predicates and sort order, while increasing write overhead.

**"Index-only scan is always fastest."** Adding columns to `INCLUDE` can bloat the index, reduce cache residency, and slow down writes; PostgreSQL also depends on the visibility map.

**"An index with `idx_scan` equal to 0 should be dropped immediately."** Counters may have been recently reset, or the index may serve a rare but critical query, or enforce data integrity. A full business cycle must be evaluated.

**"A good `EXPLAIN` is enough."** Mixed workload performance, latency variance, write speed, disk space, WAL, and behavior as data grows must all be checked.

## 10. Thought Exercise

A Java system ingests many new events per second into a table `events(tenant_id, event_time, severity, payload)` with hundreds of millions of rows. Users frequently view the latest events for a tenant, whereas monthly reports scan most of the data. The operations team wants to optimize storage costs.

Propose **two options** (for example, a B-tree on `(tenant_id, event_time)` and a BRIN on `event_time` when physical-order correlation is strong enough). For each option, identify which queries benefit, the impact on ingestion, projected storage size, and the measurements needed. Should both indexes be kept? The answer depends on query ratios and SLOs, so state the decision criteria rather than merely answering yes or no.

### Key Takeaways

**An index is an investment in the read path, paid for by write maintenance and storage cost.** Good design starts with real queries, inspects execution plans, compares costs under mixed read/write load, and keeps the smallest number of indexes that still satisfy SLOs and data integrity constraints.
