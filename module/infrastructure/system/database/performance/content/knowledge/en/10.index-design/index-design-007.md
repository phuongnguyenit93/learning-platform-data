# Write, Storage, and Cache Costs of Each Index

Indexes help a DBMS locate rows faster, but every index created requires storage space, buffer cache memory, and maintenance work whenever data changes. A table with many indexes can serve many read queries well while slowing down `INSERT`, `UPDATE`, and `DELETE` operations, increasing transaction log volume, and consuming more cache. Index design is therefore a balancing act between read benefits and maintenance costs across the entire workload.

In the **DATABASE_PERFORMANCE** module, performance optimization must rely on workload measurement, execution plans, statistics, and data access mechanics. The **Index Design** chapter equips learners to evaluate the write, storage, and cache costs of each index. This lesson explains how a DBMS updates indexes when data changes, why wide or redundant indexes amplify writes, how index size affects cache and I/O, and how to measure in order to decide whether to keep, adjust, or drop an index.

After completing this lesson, you will be able to:

- Describe the work a DBMS performs during `INSERT`, `UPDATE`, and `DELETE` on a heavily indexed table.
- Explain how index count, width, tree height, and fragmentation affect storage and cache.
- Distinguish between table write cost, index write cost, log write cost, and stale-version cleanup work.
- Evaluate the impact of indexes on HOT updates, page splits, buffer cache, and write amplification.
- Identify redundant, rarely used, or low-value indexes relative to their cost.
- Measure costs and benefits using PostgreSQL statistics and equivalent metrics in other DBMSs.
- Propose controlled changes and verify results on a representative workload.

## 1. Indexes Incur Costs Across the Entire Data Lifecycle

### 1.1. Indexes Are Not Used Only for Reads

When a `SELECT` query uses an index, the DBMS reads the index structure to locate keys and determine row locations. However, indexes also participate in the write path. Whenever data changes, the DBMS must ensure every affected index accurately reflects committed data and satisfies constraints.

On a table with many indexes, a single write operation may have to:

- Write or modify table data pages.
- Locate the appropriate position in each B-tree index.
- Insert or remove entries in affected indexes.
- Split pages if an index page lacks sufficient free space.
- Write WAL, redo log, or transaction log records for recovery.
- Update statistics and space-management structures per engine mechanics.
- Generate additional background work for checkpoints, background writers, vacuum, or purge later.

A simple `INSERT` creates one row in the table while also adding entries to the primary index, unique indexes, and multiple secondary indexes. As index count rises, the number of structures requiring maintenance rises too.

Not every index is modified on every `UPDATE`. If a statement modifies only an unindexed column, some engines can skip touching the corresponding index entries. However, updating a key column, an `INCLUDE` column, an expression index input, or a column affecting a partial index predicate may require updating affected index structures. Understand the exact rules of your DBMS.

### 1.2. Example of the Cost of Multiple Indexes

Suppose the **orders** table has the following indexes:

~~~sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL
);

CREATE INDEX idx_orders_customer
    ON orders (customer_id);

CREATE INDEX idx_orders_status
    ON orders (status);

CREATE INDEX idx_orders_created
    ON orders (created_at);

CREATE INDEX idx_orders_customer_created
    ON orders (customer_id, created_at);
~~~

A single `INSERT` may need to create entries for the primary key and all four secondary indexes. If the application inserts 5,000 orders per second, the DBMS must maintain tens of thousands of index entries per second on top of table and log writes.

An `UPDATE` modifying only **status** may need to update **idx_orders_status**, while indexes on `customer_id` or `created_at` may not need modification. Yet if another index includes the updated column via `INCLUDE` or an expression depending on that column, index maintenance can still occur.

This example shows that index count is not an abstract cost. It ties directly to write frequency, changing columns, and each index's structure.

### 1.3. Faster Reads Can Make Writes Slower

A new index can cut rows scanned and pages read for critical queries. Yet an index can also:

- Increase `INSERT` time due to adding entries.
- Increase `UPDATE` time when indexed columns change.
- Increase `DELETE` time due to removing or marking old entries.
- Increase WAL/redo/transaction log volume and replication traffic.
- Consume backup storage and lengthen recovery time.
- Increase cache pressure from additional index pages.
- Increase maintenance work such as vacuum, purge, rebuilds, or statistics updates.

You cannot evaluate an index solely by the execution time of the `SELECT` query it helps. Examine the full read/write workload and service-level objectives.

## 2. How Does a DBMS Maintain Indexes During Writes?

### 2.1. INSERT

For `INSERT`, the DBMS creates a new table row and inserts required entries into all indexes applicable to that row.

For a B-tree, the engine locates the appropriate leaf page for the key, inserts the entry in sorted order, and updates the structure if necessary. If the page is full, a page split may occur. If the index enforces a unique constraint, the DBMS must also verify uniqueness under transaction and isolation rules.

Factors affecting `INSERT` cost:

- Number of indexes to update.
- Width of index keys and payloads.
- Distribution of new keys: monotonically increasing vs. random.
- Page fill level and likelihood of page splits.
- Concurrency level and contention on hot pages.
- Log write speed and durable log flush latency.
- Cache hit rate for index pages being modified.

Monotonically increasing keys often concentrate inserts at the trailing edge of the tree, which can improve locality and reduce splits in interior pages. Under very high write rates, however, that trailing edge can become a hotspot. Random keys spread insert locations across pages, yet can dirty more pages, increase splits, and degrade locality. There is no universal best key pattern; measure with your actual write distribution.

### 2.2. UPDATE

`UPDATE` can affect indexes in two ways:

- If unindexed columns change, the engine may modify only the row data and avoid modifying some indexes.
- If index key columns or data stored inside an index change, the DBMS must update entries so queries continue seeing new values according to the engine's MVCC or locking rules.

An `UPDATE` can also cause a row to move if its size grows and the old page lacks space. In a heap table, this can create a new row version on a different page. Indexes may need to point to the new location depending on the engine and update mechanism.

In PostgreSQL, HOT (Heap-Only Tuple) updates can avoid modifying indexes when updated columns are not referenced by any index and the new tuple version fits on the same heap page. HOT reduces index maintenance and WAL volume. Indexing many columns reduces HOT eligibility whenever those columns are frequently updated. Leaving free space on heap pages can help HOT succeed, at the trade-off of larger table size.

Never treat HOT as guaranteed for every `UPDATE` that leaves the primary key untouched. Check exact conditions, `fillfactor`, index types, and columns referenced by indexes.

### 2.3. DELETE and Stale Data Versions

`DELETE` typically does not immediately erase every byte of a row and its index entries physically. In MVCC-based DBMSs such as PostgreSQL and InnoDB, old versions may have to be retained until no active transaction can see them.

Consequences can include:

- Stale index entries continuing to occupy pages for a period.
- Pages or tables requiring vacuum/purge to reclaim reusable space.
- Rising dead-tuple or garbage ratios if cleanup falls behind.
- Indexes growing larger than necessary for the live dataset.
- Queries having to skip extra obsolete entries depending on engine mechanics.

In PostgreSQL, `VACUUM` reclaims reusable space and updates visibility information; ordinary `VACUUM` does not necessarily shrink table or index files on the filesystem. In InnoDB, purge cleans up old versions once no longer needed. Page reclamation and reuse mechanics differ by engine.

Separate the immediate cost of `DELETE` from deferred cleanup work. A delete-heavy workload can continue generating I/O and CPU pressure during subsequent vacuum or purge phases.

### 2.4. Unique Indexes and Constraints

A unique index both accelerates access and guarantees keys do not duplicate. On writes, the DBMS must verify no conflicting value exists under engine rules. This is an essential cost of maintaining correctness.

Do not drop a unique index merely to speed up writes if it enforces a business constraint. If you want to change how uniqueness is enforced, you need an alternative design that preserves exact semantics and concurrency safety. Likewise, indexes supporting foreign keys can speed up validation and related operations, though whether a DBMS creates child-side indexes automatically varies. Check your specific engine.

## 3. How Do Index Count and Width Affect Storage?

### 3.1. What Consumes Storage Space?

A B-tree index typically stores:

- Keys used for sorting and searching.
- Row locators, TIDs, RIDs, or row-identifying keys depending on the DBMS.
- `INCLUDE` or payload columns if supported by the index.
- Page headers, metadata, and page-management structures.
- Free space reserved via fill factor.
- Obsolete entries or unreclaimed space depending on engine mechanics.

Size depends on row count, key width, locator width, additional columns, data types, compression level, page size, fill factor, and fragmentation.

An index on `BIGINT` is typically much smaller than an index across multiple long string columns. Still, a narrow key does not automatically mean a good index: factor in selectivity, access order, and workload.

### 3.2. Composite Indexes and Per-Column Cost

A composite index on `(customer_id, created_at, status)` stores combined keys. It can serve queries filtering on matching prefixes, yet every entry must carry data for all key columns. Adding a wide column enlarges the entire index.

Example:

~~~sql
CREATE INDEX idx_orders_customer_created
ON orders (customer_id, created_at);
~~~

Compared with:

~~~sql
CREATE INDEX idx_orders_customer_created_status_amount
ON orders (customer_id, created_at, status, total_amount);
~~~

The second index can cover more queries, yet also stores `status` and `total_amount`. This increases size, cache pages needed, and maintenance overhead whenever those columns change.

Do not put every `SELECT` column into the index key solely to avoid lookups. In some DBMSs, payload columns can go in `INCLUDE` so they do not participate in key ordering; in other systems, columns added to a secondary index still expand the index structure. Choose the syntax and semantics appropriate for your DBMS.

### 3.3. Identifiers Repeated in Secondary Indexes

Some DBMSs store the clustered key or primary key as the row locator inside every secondary index. For example:

- InnoDB stores the primary key inside every secondary index entry.
- SQL Server uses the clustered key as the row locator for nonclustered indexes when a table has a clustered index.

Consequently, a wide primary key inflates the size of every secondary index. The impact multiplies by the number of indexes rather than staying confined to the primary index.

On tables with many secondary indexes, choosing a compact, stable identifier can reduce total storage footprint. However, changing a primary key affects relationships, applications, replication, and queries. Evaluate the whole system before making changes.

### 3.4. B-Tree Depth and Lookup Cost

A B-tree grows taller when entry counts and key sizes reach the point where an internal page can no longer reference enough child pages below. More levels can increase page accesses during lookups, especially if root or upper-branch pages are not cached.

However, do not assume a slightly larger index immediately adds a tree level. Height depends on page size, fan-out, key width, and entry count. DBMSs usually keep upper tree pages cached quite effectively.

Check tree depth or structural statistics where provided by your DBMS, while prioritizing runtime metrics: logical reads, buffer hits, physical reads, query latency, and index page counts.

### 3.5. Backup, Replication, and Operational Footprint

Indexes are durable structures and are typically backed up or rebuilt during recovery. Large indexes increase:

- Backup size and backup transfer time.
- Restore time or post-recovery index rebuild time.
- Storage footprint on replicas.
- Log volume generated as indexes are maintained.
- Time needed to build new indexes or alter schemas.
- Maintenance, integrity-checking, and monitoring overhead.

In environments with multiple replicas or regions, a redundant index multiplies costs across the entire infrastructure.

## 4. Buffer Cache and Index Working Set

### 4.1. Indexes Compete with Table Data for Cache

A DBMS keeps table and index pages in its buffer pool or shared buffers. Adding more indexes or widening existing ones increases the number of pages eligible for caching. When the combined working set exceeds cache memory, less-used pages are evicted and must be re-read on subsequent accesses.

A small, frequently used index can stay mostly resident in cache and keep queries fast. A huge, rarely used index can displace critical table pages or other hot indexes. This creates an indirect cost even for queries that never touch the new index.

Cache does not hold indexes alone. It also holds heap/table pages, metadata, data read by other queries, and sometimes sort/hash workspaces. Therefore, evaluate the impact of adding an index on the system-wide working set.

### 4.2. Hit Rates Must Be Read in Context

A high buffer hit ratio is generally a good sign of reduced storage reads, but you cannot judge an index by hit rate alone:

- An index can have high hit rates yet contain too many entries that must be scanned.
- An index can hit cache well while subsequent heap accesses trigger scattered reads.
- A new index can boost the target query's hit rate while evicting other data from cache.
- An aggregate hit rate can mask cache misses on a specific workload.
- A massive index with high cache hits still consumes RAM and reduces memory available elsewhere.

Measure per index or per query when your DBMS supports it, and correlate with latency, blocks read, CPU, and device I/O.

### 4.3. Working Set Size and Access Frequency

The working set is the set of pages actively required by the workload over a time window. If critical indexes and hot table regions fit comfortably in cache, many queries can execute with minimal physical I/O.

If indexes outgrow cache, needed pages can thrash continuously. Queries may have to re-read root/branch/leaf or heap pages repeatedly. Upper B-tree levels are accessed far more often than leaf levels, giving them different caching characteristics.

Observe index size, scan frequency, buffer hits/reads, and latency. Do not compare total index size directly against RAM to draw conclusions; page hotness and the active working set determine what must stay cached.

### 4.4. Cache Pressure from Redundant Indexes

A rarely used yet very large index can create cache pressure and raise write overhead. If an index exists solely for an infrequent query, weigh:

- The value of that infrequent query.
- Write overhead added to every related `INSERT`/`UPDATE`/`DELETE`.
- Storage and cache pages occupied.
- Alternatives such as another index, query rewrite, or background processing.
- Uniqueness constraints or business guarantees protected by the index.

Never drop a unique index or constraint-backing index merely because its scan count is low. Some indexes deliver their primary value by enforcing correctness rather than serving read scans.

## 5. Write Amplification and Logging

### 5.1. Why One Logical Write Causes Multiple Physical Writes

An application may issue a single `INSERT` or `UPDATE`, yet the DBMS must modify multiple structures and write logs for durability and recovery. One logical operation can trigger:

- Table page writes.
- One or more index page writes.
- WAL, redo log, or transaction log writes.
- Metadata or space-management page writes.
- Temporary or split page writes.
- Background writer or checkpoint writes later on.

Write amplification describes the ratio between bytes actually written to storage and logical bytes requested by the application. Exact calculation depends on the measurement layer and storage technology. When a single application write triggers multiple index page modifications and log records, write amplification rises.

There is no fixed multiplier valid across all DBMSs. Measure bytes written or I/O across layers and clarify the scope of each metric.

### 5.2. How Indexes Increase Log Volume

When index entries are inserted, deleted, or updated, changes must be logged according to the engine's recovery protocol. A table with many indexes generally produces more log volume during writes, especially when multiple indexed columns change.

Consequences can include:

- Increased WAL/redo/transaction log volume.
- Higher write bandwidth demand and pressure on log devices.
- Increased replication lag as replicas receive and apply more changes.
- Longer checkpoint or crash recovery times.
- Higher log backup and archival storage costs.

If a workload is bottlenecked by log write throughput or commit flushes, adding indexes can slow transactions even if those indexes are rarely used by `SELECT` queries.

### 5.3. Page Splits and Logging

When a B-tree page is full, an insert can trigger a page split. The engine must redistribute entries onto a new page and update adjacent/parent pointers. This increases both dirty pages and log volume.

Page splits are not always a severe issue. Some splitting is normal as an index grows. Watch split rates, write latency, page fill levels, key patterns, and insert distributions. Only consider adjusting fill factor, key design, or ingestion patterns when splits correlate with elevated write overhead or fragmentation.

### 5.4. Cost of UPDATE Across Multiple Indexes

If an `UPDATE` modifies three columns indexed by three separate indexes, the DBMS may have to update entries in all three structures. If a column appears in multiple indexes, maintenance work multiplies.

Example:

~~~sql
UPDATE orders
SET status = 'SHIPPED',
    updated_at = CURRENT_TIMESTAMP
WHERE order_id = 10001;
~~~

If both `status` and `updated_at` appear in several indexes, updating a single order touches multiple structures. If `status` is used only in a low-priority report, evaluate whether a dedicated index on `status` justifies updating overhead on every order transition.

Dropping a status index is not always right either. An index can be highly valuable if queries filter for pending orders representing a tiny slice of the table. Inspect selectivity and query frequency.

## 6. Attributes That Increase Index Cost

### 6.1. Index Count

Every index maintains its own separate structure. More indexes mean more write work, more storage, and more pages competing for cache.

However, index count alone is insufficient to judge. A table with 10 small, stable indexes can run more smoothly than a table with 3 very wide, heavily updated, frequently splitting indexes. Evaluate size and update frequency for each index.

### 6.2. Key and Payload Width

Wider keys produce larger entries. Indexes on long strings, many columns, or large payloads fit fewer entries per page, require more pages, and can deepen the B-tree.

Consider:

- Can a shorter key preserve uniqueness?
- Do all projected columns actually belong in a covering index?
- Do columns vary widely in length?
- Can `INCLUDE` or engine-specific payload mechanisms be used?
- Does the index duplicate a prefix of another index?

Never alter data types or truncate keys if doing so breaks uniqueness or introduces business errors. Width must be balanced with data semantics.

### 6.3. Frequent Updates on Indexed Columns

An index on a rapidly changing column can incur heavy maintenance. For instance, **last_seen_at** updated on every user action: if indexed on a table with millions of users, every update generates substantial index work.

Ask:

- Which queries genuinely require this index?
- Can queries filter differently or use aggregated data?
- Can update frequency be reduced or batched?
- Does the index need real-time accuracy, or can an auxiliary table/layer serve it?
- What is the impact on HOT updates or equivalent mechanisms?

An index can accelerate a rare query while slowing down every frequent update.

### 6.4. Low-Selectivity Indexes

An index on a column with only a few distinct values—such as **is_active**, **status**, or **gender**—can be ineffective if every query selects a large portion of the table. The DBMS may choose a table scan instead of the index.

Still, a low-selectivity index can be worthwhile when:

- Queries frequently filter for a very rare value.
- A partial/filtered index retains only the rows of interest.
- The index covers the query and is much smaller than the table.
- The column is combined with higher-selectivity columns.
- The workload needs sorting or pagination in index order.

Do not judge an index solely by single-column cardinality; inspect data distribution and actual query predicates.

### 6.5. Duplicate and Prefix Indexes

Two indexes may be exact duplicates, or one may be a prefix of another. Example:

~~~sql
CREATE INDEX idx_orders_customer
ON orders (customer_id);

CREATE INDEX idx_orders_customer_created
ON orders (customer_id, created_at);
~~~

The second index can serve some queries filtering only by `customer_id` because `customer_id` is its leading prefix. Yet the two are not always completely interchangeable: the single-column index is smaller, can be cheaper to scan in some cases, or may differ in uniqueness, `INCLUDE` columns, partial predicate, or collation.

Before dropping a prefix index, check:

- Whether the index is `UNIQUE`.
- Which queries currently use the single-column index.
- Whether the composite index shares identical leading column order, predicates, collation, and operator class.
- Whether the smaller index provides a meaningful cache advantage.
- Whether the index supports a constraint or special mechanism.

Drop only with supporting evidence and a rollback plan.

## 7. Measuring Costs and Benefits of Each Index

### 7.1. Establishing a Baseline

Before adding or dropping an index, capture a representative workload baseline:

- Throughput for `INSERT`, `UPDATE`, `DELETE`, and `SELECT`.
- p50, p95, and p99 latency of critical transactions.
- Errors, timeouts, deadlocks, and retries.
- CPU, RAM, I/O latency, IOPS, and bytes read/written.
- Table size and individual index sizes.
- Buffer hits/reads or logical reads.
- WAL/redo/transaction log generation.
- Replication lag and backup duration where relevant.

Record the measurement window and load level. Cumulative counters since DBMS startup may not represent a specific measurement interval. If counters are reset, record the reset timestamp and follow appropriate operational permissions.

### 7.2. Example Index Measurement in PostgreSQL

PostgreSQL provides statistics views to observe index usage. Example:

~~~sql
SELECT
    schemaname,
    relname AS table_name,
    indexrelname AS index_name,
    idx_scan,
    idx_tup_read,
    idx_tup_fetch,
    pg_size_pretty(pg_relation_size(indexrelid)) AS index_size
FROM pg_stat_user_indexes
ORDER BY pg_relation_size(indexrelid) DESC;
~~~

General meaning of these columns:

- **idx_scan:** number of index scans initiated according to statistics.
- **idx_tup_read:** number of index entries returned by scans.
- **idx_tup_fetch:** number of live table rows fetched via simple index scans per PostgreSQL's statistics definition.
- **pg_relation_size:** physical on-disk size of the index.

Do not interpret `idx_scan = 0` as proof an index is useless if the statistics window has not covered a full business cycle, if statistics were recently reset, or if the index enforces a constraint/uniqueness. Also keep in mind that certain scan types and query mechanisms may not register in simple counters the way a reader expects.

To inspect per-index buffer hits/reads:

~~~sql
SELECT
    schemaname,
    relname AS table_name,
    indexrelname AS index_name,
    idx_blks_read,
    idx_blks_hit
FROM pg_statio_user_indexes
ORDER BY idx_blks_read DESC;
~~~

`idx_blks_read` counts blocks read into shared buffers per statistics; it does not necessarily equal physical disk reads. `idx_blks_hit` counts blocks found already in shared buffers. Cross-check with I/O timing and OS metrics.

### 7.3. Measuring Table and Index Size

You can inspect table and index sizes in PostgreSQL:

~~~sql
SELECT
    schemaname,
    relname AS table_name,
    pg_size_pretty(pg_relation_size(relid)) AS table_size,
    pg_size_pretty(pg_indexes_size(relid)) AS indexes_size,
    pg_size_pretty(pg_total_relation_size(relid)) AS total_size
FROM pg_stat_user_tables
ORDER BY pg_total_relation_size(relid) DESC;
~~~

`pg_relation_size` gives the size of the main table fork; `pg_indexes_size` sums all indexes on the table; `pg_total_relation_size` includes the table, indexes, and associated components such as TOAST per function definition. These represent on-disk footprint, not bytes currently resident in cache.

Individual index sizes are returned by `pg_relation_size(indexrelid)` as in the earlier query. Comparing index size against `idx_scan` and workload identifies indexes consuming substantial space relative to usage.

### 7.4. Combining with Query Statistics

If `pg_stat_statements` is installed and enabled, inspect queries consuming the most time or blocks:

~~~sql
SELECT
    calls,
    round(total_exec_time::numeric, 2) AS total_exec_ms,
    shared_blks_hit,
    shared_blks_read,
    temp_blks_written,
    left(query, 180) AS query_sample
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 30;
~~~

Use this data to locate queries that could benefit from an index. Then check execution plans with representative parameters and re-measure. An index with low `idx_scan` may still be vital for a critical query or unique constraint; an index with high scans can still be costly if every write maintains many entries.

### 7.5. Limitations of Index Usage Statistics

Index usage counters are typically cumulative statistics that can be reset, do not distinguish every reason an index is touched, and do not directly measure total write overhead imposed by the index.

Combine multiple signals:

- Index usage statistics.
- Index size.
- Volume and types of write statements.
- Update frequency on indexed columns.
- Execution plans and logical/physical reads.
- Query and transaction durations.
- Log generation, I/O, and replication metrics.
- Constraint and business requirements.

Never drop an index automatically based on a single statistics column.

## 8. Monitoring Costs in Other DBMSs

### 8.1. MySQL InnoDB

InnoDB stores tables in clustered indexes alongside secondary indexes. Secondary indexes carry the primary key, so primary key width affects every secondary index.

Observation sources include:

- `SHOW TABLE STATUS` or `INFORMATION_SCHEMA` metadata for table and index sizes as reported by the engine.
- Performance Schema and `sys` schema views for index access statistics, depending on version and instrumentation configuration.
- InnoDB buffer pool metrics for page reads, page gets, and cache residency.
- Redo log, dirty pages, checkpoint, and purge metrics to evaluate write overhead.
- `EXPLAIN ANALYZE` for access paths, actual rows, and execution timing.

View names, columns, and granularity vary across MySQL versions. Consult the documentation for your running version and never directly equate MySQL counters with PostgreSQL's `idx_scan` or `idx_blks_read` as if they shared identical definitions.

### 8.2. SQL Server

SQL Server provides the following sources:

- `sys.dm_db_index_usage_stats` for recorded seeks, scans, lookups, and updates.
- `sys.dm_db_index_operational_stats` for operational activity such as leaf inserts, updates, deletes, and page latches.
- `sys.indexes`, `sys.index_columns`, and `sys.partitions` for index structure and metadata.
- Actual execution plans and `SET STATISTICS IO, TIME ON` for logical reads, physical reads, and timing.
- Log usage, wait statistics, and replication metrics to assess write impact.

DMVs have specific scopes and counter lifetimes. Some statistics reset on instance restart, database offline events, or metadata changes. Record the observation window and scope.

### 8.3. Oracle

Oracle provides statistics in data dictionary and dynamic performance views, subject to privileges:

- `DBA_INDEXES`, `ALL_INDEXES`, or `USER_INDEXES` for metadata and related sizes.
- `DBA_IND_STATISTICS` or corresponding views for index optimizer statistics.
- `V$SEGMENT_STATISTICS` for segment-level activity metrics.
- AWR/ASH or appropriate diagnostic tools to correlate I/O, buffer gets, physical reads, and SQL timing.

Some features such as AWR depend on edition, licensing, and organizational policy. Use only sources authorized in your environment, and consult version-specific documentation to interpret counters properly.

### 8.4. Comparing Within the Proper Scope

Every DBMS defines scan, logical read, physical read, update count, and cache hit differently. Before comparing metrics, clarify:

- Whether the counter is scoped per statement, index, table, database, or instance.
- Since when the counter has accumulated and whether it was reset.
- Whether background operations or internal lookups are counted.
- How many entries a single scan may read.
- Whether physical reads may be served from lower-level OS/storage caches.
- Whether measurements come from the same load window.

The goal is to understand the relationship between index cost and workload within the same DBMS, not to build a cross-engine leaderboard of counters.

## 9. Auditing Redundant and Infrequently Used Indexes

### 9.1. Indexes Unused During the Measurement Window

An index with low scan counts is a candidate for review, but before drawing conclusions, check:

- Did the statistics window span a full business cycle?
- Are there month-end jobs, periodic reports, or emergency queries that run infrequently?
- Does the index enforce a unique constraint, primary key, or referential check?
- Do any queries use the index via a specialized execution path?
- Were statistics reset after a restart or maintenance operation?
- Is the index used on a read replica or another environment?

An index used only a few times a month may still be valuable if that query is critical and lacks an alternative.

### 9.2. Duplicate or Overlapping Indexes

Two indexes with identical key columns and order can be duplicates if they do not differ in uniqueness, predicate, collation, operator class, or `INCLUDE` columns. One index can be a prefix of another, though it is not always completely interchangeable.

Example:

~~~sql
CREATE INDEX idx_customer
ON orders (customer_id);

CREATE INDEX idx_customer_created
ON orders (customer_id, created_at);
~~~

The second index can serve some queries filtering on `customer_id`, yet the first index is smaller and can be useful when scanning only `customer_id`. Inspect plans and actual costs for both before merging or dropping.

### 9.3. Partial or Filtered Indexes

If queries target only a small subset of the table, a partial index in PostgreSQL or a filtered index in SQL Server can cut size and maintenance overhead compared to a full-table index.

PostgreSQL example:

~~~sql
CREATE INDEX idx_orders_pending_created
ON orders (created_at)
WHERE status = 'PENDING';
~~~

If only 2% of orders are in `PENDING` status and the workload frequently queries those orders, the index can be dramatically smaller than an index on all `status` or `created_at` values. When status changes, rows enter or leave the partial index, so write overhead still occurs for transitions flipping the predicate between true and false.

The optimizer uses a partial index only when it can prove the query predicate implies the index predicate. Test plans with actual SQL statements and realistic parameters.

### 9.4. Never Drop Indexes on Intuition

Before dropping an index, follow a safe plan:

1. Verify whether the index backs a constraint or data-integrity role.
2. Collect statistics across a representative business window.
3. Identify queries and execution plans relying on the index.
4. Check whether the index is duplicated or covered by another index.
5. Estimate rebuild cost if restoration is needed.
6. Use invisible/disabled index features if supported and appropriate in your DBMS.
7. Monitor the workload long enough after the change.
8. Drop permanently only when no regressions appear and a rollback path exists.

Never disable a unique index or constraint-backing index if doing so compromises data integrity guarantees.

## 10. Example: Evaluating an Index Against a Workload

### 10.1. Context

An e-commerce system has an **orders** table receiving heavy `INSERT` and `UPDATE` traffic. The engineering team created a separate index on **status** to support a dashboard:

~~~sql
CREATE INDEX idx_orders_status
ON orders (status);
~~~

The dashboard runs many times per minute:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE status = 'PENDING'
ORDER BY created_at
LIMIT 100;
~~~

Meanwhile, the application updates `status` multiple times as orders progress through fulfillment. The index helps the dashboard locate `PENDING` orders, yet every status update may require maintaining the index.

### 10.2. Questions to Measure

- What percentage of the table is currently in `PENDING` status?
- Does the dashboard actually select a small subset of data?
- Must the index scan read many heap pages?
- Would a composite index `(status, created_at)` avoid a sort or reduce lookups?
- How many times per second does `status` change?
- How large is the current index?
- How do `INSERT`/`UPDATE` p95 latency and WAL generation change?
- Can a partial index cover `PENDING` only?

### 10.3. An Optimization Hypothesis

If only a small fraction of orders are `PENDING` and the dashboard primarily reads those rows, a partial index can shrink footprint:

~~~sql
CREATE INDEX idx_orders_pending_created
ON orders (created_at)
WHERE status = 'PENDING';
~~~

This index contains only rows matching the predicate. When an order leaves `PENDING`, its entry is removed from the index; when an order enters `PENDING`, an entry is added. Thus, the index can be much smaller while still incurring write work on transitions across the predicate boundary.

Test in a representative environment and compare against the existing `status` index. If the dashboard needs additional columns, evaluate covering or `INCLUDE` depending on the DBMS, factoring in extra size and maintenance cost.

### 10.4. Illustrative Results Table

| Metric | Status Index | Partial Index | Notes |
|---|---:|---:|---|
| Index size | 1.8 GB | 140 MB | Partial index is smaller because it stores only `PENDING` rows |
| Dashboard p95 | 120 ms | 55 ms | Target query improved |
| UPDATE status p95 | 9 ms | 10 ms | Update cost nearly unchanged in this test |
| WAL/sec | 42 MB | 38 MB | Reduced in the hypothetical workload |
| Buffer reads | 4,200 | 900 | Fewer pages read |

These numbers are illustrative only, not predictions for a real system. Actual results depend on status ratios, queried columns, status transition rates, configuration, and DBMS index internals.

If the partial index improves the dashboard while significantly slowing status updates at peak load, weigh the read/write ratio and service objectives. Never decide solely from index size.

## 11. Cost-Aware Index Design Process

A practical process follows these steps:

1. **Identify target queries:** extract from logs, APM, or query statistics; record frequency, parameters, and latency targets.
2. **Characterize write workload:** `INSERT`/`UPDATE`/`DELETE` rates per second, frequently updated columns, and transaction sizes.
3. **Read execution plans:** inspect access paths, actual rows, loops, lookups, sorts, buffers, and I/O.
4. **Propose minimal indexes:** choose key columns, order, `INCLUDE`, or predicates based on filter conditions and access order.
5. **Estimate costs:** evaluate entry counts, entry width, index size, existing index count, and column churn.
6. **Run before/after experiments:** hold data snapshot, parameters, cache policy, concurrency, and test duration consistent.
7. **Measure both reads and writes:** latency, throughput, errors, log generation, I/O, and cache.
8. **Check side effects:** bloat, page splits, replication lag, backups, build/rebuild impact, and storage.
9. **Decide:** keep, tune, or drop the index based on net benefit and correctness requirements.
10. **Monitor post-deployment:** confirm trends in live traffic and maintain a rollback plan.

### 11.1. Per-Index Evaluation Matrix

| Attribute | Question |
|---|---|
| Query target | Which queries or constraints does the index serve? |
| Read frequency | How often do those queries run in the measurement window? |
| Read benefit | Does it reduce rows scanned, logical reads, lookups, or latency? |
| Write frequency | How often are indexed columns inserted, updated, or deleted? |
| Width | How many bytes per entry do keys and payload occupy? |
| Storage | How much disk space and cache pages does the index consume? |
| Logging | How does the index affect WAL/redo/log generation? |
| Maintenance | Are page splits, bloat, vacuum/purge, or rebuilds significant? |
| Overlap | Does another index cover the same query or prefix? |
| Constraints | Does the index enforce uniqueness or a business rule? |
| Decision | Keep, adjust, replace, or drop? What is the evidence? |

### 11.2. Selecting Guardrail Metrics

Beyond target query latency, define guardrails before testing:

- Write transaction p95/p99 stays within target.
- Write throughput does not drop beyond acceptable bounds.
- WAL/redo log volume and replication lag stay within allowed limits.
- RAM and buffer cache remain sufficient for critical workloads.
- Errors, deadlocks, and timeouts do not increase.
- Backup size and duration stay within budget.
- Business results and constraints remain unchanged.

Guardrails prevent a local optimization from degrading overall system health.

## 12. Common Mistakes

**Creating an index for every column used in WHERE.**  
Every index incurs write and cache costs. Weigh query frequency, selectivity, plans, and existing indexes.

**Measuring only SELECT queries after adding an index.**  
`INSERT`, `UPDATE`, `DELETE`, log generation, replication, and cache may pay a heavier price.

**Assuming an index with low scan counts is useless.**  
It may enforce uniqueness, back a constraint, or serve a rare but critical job. Observe across a full business cycle.

**Ignoring primary key width.**  
In engines storing the clustered key in secondary indexes, a wide key inflates every secondary index.

**Putting every SELECT column into the index.**  
Covering indexes reduce lookups while increasing size, write cost, and cache footprint.

**Adding more indexes to fix every slow query.**  
Excessive indexes raise write amplification, log volume, and cache pressure. Inspect execution plans and access paths first.

**Dropping an index immediately when scan counters are zero.**  
Counters may have reset or missed periodic workloads. Verify constraints and batch schedules.

**Tuning fill factor or rebuilding on a fixed schedule without measuring.**  
Reserved free space enlarges indexes; rebuilds consume I/O and resources. Adjust only with evidence that page splits or fragmentation harm performance.

**Comparing differently defined counters across DBMSs.**  
Logical reads, physical reads, index scans, and update counts are not uniform across engines. Read version-specific documentation and measurement scopes.

## 13. Conclusion

Every index provides an access path while introducing maintenance, storage, and buffer-cache costs. `INSERT` may add entries to many indexes; `UPDATE` on indexed columns adds index modification work; `DELETE` can leave obsolete versions requiring vacuum or purge. Wide indexes and excessive secondary indexes increase page counts, write amplification, log generation, and cache competition.

Index design must start from actual workloads. Measure read queries, write rates, index width, size, buffer usage, and log costs. Use DBMS statistics to spot rarely used or redundant indexes, while always checking constraints and business cycles before dropping anything. Partial, composite, or covering indexes can reduce costs in certain scenarios, yet both reads and writes must be verified.

An index should be kept only when its benefit to queries or constraints justifies its maintenance and operational cost. Final decisions must be confirmed through repeatable measurements under a representative workload while preserving data correctness and sufficient headroom for other operations.

## Self-Check Questions

1. Why does an `INSERT` on a heavily indexed table do more work than an `INSERT` on a table with few indexes?
2. How can an `UPDATE` on an unindexed column differ from an `UPDATE` on a column present in multiple indexes?
3. What costs does PostgreSQL's HOT update reduce, and what are its main preconditions?
4. Why may a `DELETE` in an MVCC DBMS not immediately reclaim all index space?
5. How does primary key width affect secondary indexes in InnoDB and SQL Server?
6. How can a large index with a high buffer hit ratio still create cache pressure?
7. How does write amplification relate to index maintenance and logging?
8. Why should you not drop an index solely because `idx_scan` equals zero?
9. How can a partial index reduce storage size, and in which situations does it still incur write overhead?
10. Design a before/after measurement plan for adding a covering index, covering read latency, write latency, size, cache, and log generation.

An effective index design satisfies critical queries and constraints while keeping combined read, write, storage, cache, and maintenance costs within operational limits.
