# Index Fragmentation: How to Measure and Its Meaning Across DBMSs

B-tree indexes allow a database to locate rows and scan key ranges without scanning the entire table. During `INSERT`, `UPDATE`, and `DELETE` operations, index pages can split, become partially empty, or drift apart physically in storage. Over time, an index structure can exhibit logical fragmentation, low page density, or wasted space. These phenomena can sometimes increase the number of pages read, reduce cache efficiency, and slow down key-ordered scans.

However, an index with a high fragmentation percentage is not automatically the cause of slowness. The meaning of the metric depends on the DBMS, index type, page count, query pattern, and storage layer. SQL Server reports leaf-page logical fragmentation in its own way; PostgreSQL can measure leaf density and leaf fragmentation via extensions; MySQL InnoDB exposes page counts without a universal equivalent fragmentation percentage; Oracle provides its own structural statistics. You cannot apply the same threshold or rebuild command blindly across all engines.

In `DATABASE_PERFORMANCE`, index maintenance must start from measurement and workload impact. Distinguish logical fragmentation, page density, bloat, and free space; measure the exact index serving critical queries; evaluate read costs before and after; and only then decide between `REORGANIZE`, `REBUILD`, `COALESCE`, `REINDEX`, or doing nothing. Overly frequent maintenance also consumes I/O, CPU, logs, and temporary space, and can cause blocking.

## 1. B-Tree Indexes and Forms of Fragmentation

B-trees are typically organized into pages (or blocks). Leaf-level pages hold index keys and row-locating information, while upper-level pages guide traversal to the target key range.

When an index is created, pages are arranged in logical key order. Over time, data modifications can cause the physical layout to diverge from its initial state.

### 1.1. Logical Fragmentation

Logical fragmentation occurs when the logical key order of leaf pages no longer aligns well with their physical order in the file or tablespace. When a query scans a key range, the database may have to jump across scattered storage regions instead of reading pages in a favorable physical sequence.

This concept is engine-dependent. SQL Server computes a logical fragmentation metric from page ordering in a B-tree. PostgreSQL provides `leaf_fragmentation` in the `pgstattuple` extension. In InnoDB, you should not infer an equivalent percentage solely from page counts or file size.

### 1.2. Page Density

Page density reflects how full pages are. A low-density page holds fewer entries than its capacity, spreading the same set of keys across more pages.

Low density can:

- Increase the number of leaf pages read during range scans.
- Increase index size and the working data footprint required in the buffer cache.
- Increase page reads when the working set does not fit entirely in RAM.
- Increase backup, replication, or maintenance overhead due to a larger index.

However, pages with too little free space can trigger more page splits when new keys are inserted. An intentionally lower fill factor sometimes reduces splits for workloads with random inserts or updates that expand entry sizes.

### 1.3. Bloat and Reusable Space

Bloat is structural space occupied without proportional useful data. Causes include deleted rows or index entries, version-creating updates, unreclaimed pages, or uncompacted structures.

Bloat is not identical to logical fragmentation. An index can have relatively good page order yet remain oversized due to low density; conversely, an index with scattered leaf pages can still maintain high density.

### 1.4. Index Fragmentation vs. Table Fragmentation

Index fragmentation concerns the index structure. Table fragmentation concerns how rows are stored in a heap, clustered storage, or segment. A table can have well-organized indexes while table data is scattered; conversely, a compact table can have a bloated secondary index.

When a query uses an index to find keys and then fetches many rows from the table, the cost may lie in table lookups rather than index leaf pages. Inspect the execution plan and actual access counts to separate the two cost sources.

## 2. Why Does Fragmentation Occur?

### 2.1. INSERTs Into the Middle of Key Ranges

If new keys frequently land between existing keys, the database must insert entries into the corresponding leaf page. When a page lacks space, the engine splits the page and redistributes entries across another page. Allocating new pages can break physical contiguity along key order.

Random keys such as UUID v4 distribute inserts across many regions of the B-tree. This tends to increase page splits, random writes, and cache footprint compared to sequential keys, though actual outcomes depend on the engine, key width, and workload.

### 2.2. DELETE and UPDATE

`DELETE` can leave empty space in leaf pages or mark entries as obsolete. Updating an indexed column can amount to deleting the old entry and inserting a new one. Updates that enlarge rows or entries can also exhaust page space.

Some engines reuse intra-page space or perform gradual cleanup. Not every deletion immediately returns file space to the operating system.

### 2.3. Write Load and Fill Factor

Fill factor sets the target page fullness when creating or rebuilding an index on engines that support it. Leaving free space can curb splits in certain insert/update workloads, at the cost of making the index occupy more pages upfront.

Do not pick a low fill factor for every index. Read-mostly, rarely modified indexes benefit from high density; indexes with random inserts or frequent updates may need headroom. Measure page splits, page density, index size, and read workloads after changing it.

### 2.4. Data Growth and Table Lifecycle

Indexes on continuously written tables can change structure frequently. Rarely modified historical tables can stay stable for a long time. For daily or monthly partitioned tables, each partition has its own lifecycle and access pattern; measure per partition instead of applying one maintenance operation across the entire table.

## 3. When Does Fragmentation Affect Performance?

### 3.1. Range Scans and Index Scans

Queries reading a range of keys may traverse many leaf pages. If pages are scattered or the index spans more pages than needed, read counts and I/O costs can rise. The effect is more pronounced when the working set exceeds buffer cache or storage latency is high.

### 3.2. Point Lookups

Queries seeking a single key typically traverse the root, intermediate pages, and one leaf page. For point lookups, logical fragmentation across leaf pages tends to matter less than in range scans. Low page density can still inflate index size and lower cache efficiency, but do not assume a high fragmentation percentage automatically slows point lookups.

### 3.3. Index-Only or Covering Access

When an index contains all columns a query needs, the engine can avoid reading the table or heap under certain conditions. A large index with many leaf pages increases the pages that must be scanned. In PostgreSQL, index-only scans also rely on the visibility map; in SQL Server, covering indexes can avoid key lookups; on other engines, their respective mechanisms must also be considered.

### 3.4. Caching Can Mask or Amplify Impact

If the entire index fits in RAM, scattered reads may incur little physical I/O. Once the working set outgrows RAM, a large, low-density index can drive up cache misses. Hence, the same index can perform very differently between a warm cache and a cold cache.

Measure logical reads, physical reads, buffer hit ratios, storage latency, and p95/p99. Do not rely solely on a single warm-cache run time.

## 4. Reading the Right Metrics Before Maintenance

Metrics typically worth examining:

| Metric | Question to Answer |
|---|---|
| Page count / leaf pages | Is the index large enough for structural issues to matter? |
| Logical fragmentation | Are leaf pages out of physical order by the engine's definition? |
| Page density / average leaf density | How much useful data does each page hold? |
| Deleted entries / dead tuples | Are many deleted or uncleaned entries present? |
| Index size | How much space does the index occupy? |
| Usage statistics | Is the index actually used by the workload? |
| Read and write counters | Which reads does the index serve, and what write overhead does it add? |
| Query latency and reads | Are critical queries noticeably affected? |

### 4.1. Page Count Is Crucial Context for Interpretation

A tiny index can report a high fragmentation percentage while spanning only a few pages. Rebuilding it rarely brings meaningful benefit, and the operation's cost can exceed the reads saved.

Conversely, moderate fragmentation on a massive index serving continuous range scans may warrant investigation. Always inspect page count, index size, and usage together.

### 4.2. Usage Statistics Are Not Fragmentation Statistics

Counts of seeks, scans, or lookups reveal how an index is used, not directly whether it is fragmented. Unused indexes may be candidates for removal to reduce write overhead, though unique constraints, foreign keys, rare workloads, and statistics reset intervals must be checked before dropping them.

### 4.3. Optimizer Statistics Differ From Structural Statistics

`ANALYZE` or `DBMS_STATS` gathers data distribution statistics so the optimizer can estimate cardinality and choose plans. Updating optimizer statistics does not mean an index has been compacted or defragmented.

Conversely, rebuilding an index alters its structure and in some engines refreshes or updates a portion of statistics, but rebuilding should not be treated as a substitute for deliberate statistics management.

## 5. SQL Server: Measuring Logical Fragmentation and Page Density

SQL Server provides the DMV `sys.dm_db_index_physical_stats` to inspect physical structural details of indexes and heaps. For rowstore B-trees, commonly tracked columns include:

- `avg_fragmentation_in_percent`: logical fragmentation percentage based on leaf-page ordering.
- `avg_page_space_used_in_percent`: average percentage of page space used.
- `page_count`: number of pages at the inspected level.
- `index_level`: B-tree level; `0` is the leaf level.
- `alloc_unit_type_desc`: allocation unit type.

### 5.1. Measurement Query for a Table

~~~sql
SELECT
    OBJECT_SCHEMA_NAME(ps.object_id) AS schema_name,
    OBJECT_NAME(ps.object_id) AS table_name,
    i.name AS index_name,
    ps.index_type_desc,
    ps.index_level,
    ps.page_count,
    ps.avg_fragmentation_in_percent,
    ps.avg_page_space_used_in_percent
FROM sys.dm_db_index_physical_stats(
    DB_ID(),
    OBJECT_ID(N'dbo.Orders'),
    NULL,
    NULL,
    'SAMPLED'
) AS ps
JOIN sys.indexes AS i
    ON i.object_id = ps.object_id
   AND i.index_id = ps.index_id
WHERE ps.index_level = 0
  AND ps.alloc_unit_type_desc = 'IN_ROW_DATA'
ORDER BY ps.page_count DESC;
~~~

The query filters to the leaf level of in-row data to focus on what range scans typically traverse. If the table is partitioned or spans multiple allocation units, include `partition_number` and examine corresponding rows. The DMV also returns rows for other structures; do not apply B-tree interpretations to columnstore indexes.

### 5.2. Choosing LIMITED, SAMPLED, or DETAILED Mode

`sys.dm_db_index_physical_stats` supports these scan modes:

- `LIMITED`: fastest, inspects less detail; suited for initial surveys.
- `SAMPLED`: samples pages to estimate metrics on large indexes.
- `DETAILED`: inspects many more pages in depth and consumes more resources.

Do not run `DETAILED` across every index in an entire database during peak hours without assessing cost. Start with `LIMITED` or `SAMPLED`, filter for large indexes and critical workloads, and inspect specific candidates closely afterward.

### 5.3. Meaning of avg_fragmentation_in_percent

This measures the logical ordering of leaf pages relative to physical next-page order as defined by SQL Server. It is not the percentage of lost data or free space. Read it alongside `page_count` and page density.

A small index with a high percentage does not necessarily warrant rebuilding. An index with low fragmentation yet low page density can still span many pages and increase I/O. Rules of thumb like 5%, 10%, or 30% seen in older documentation are only rough references; decisions should rest on size, query patterns, and maintenance cost.

### 5.4. REORGANIZE and REBUILD

- `ALTER INDEX ... REORGANIZE` incrementally reorganizes leaf pages and is generally less disruptive; it is not equivalent to recreating the entire index.
- `ALTER INDEX ... REBUILD` recreates the index, can compact pages, and can change fill factor. Online capability, blocking behavior, logging, and edition/version requirements depend on configuration.

Examples:

~~~sql
ALTER INDEX IX_Orders_CreatedAt
ON dbo.Orders
REORGANIZE;
~~~

~~~sql
ALTER INDEX IX_Orders_CreatedAt
ON dbo.Orders
REBUILD WITH (ONLINE = ON);
~~~

`ONLINE = ON` is not supported for every index type, version, or edition; the operation may still acquire short locks at specific phases and consume additional resources. Verify support before using it.

`REORGANIZE` does not automatically update statistics the way a full index rebuild does; if optimizer statistics need refreshing, schedule `UPDATE STATISTICS` separately. A rebuild may update index statistics, yet workload statistics requirements should still be evaluated.

## 6. PostgreSQL: Measuring Leaf Density and Fragmentation With pgstattuple

PostgreSQL does not expose a standard B-tree fragmentation percentage in ordinary usage statistics views. `pg_stat_user_indexes` reports scan counts and tuples read/fetched, not structural fragmentation.

The `pgstattuple` extension provides `pgstatindex` to inspect a B-tree index. The extension must be installed and appropriate permissions granted:

~~~sql
CREATE EXTENSION IF NOT EXISTS pgstattuple;

SELECT *
FROM pgstatindex('public.ix_orders_created_at');
~~~

Commonly inspected fields:

- `tree_level`: depth of the B-tree.
- `index_size`: index size in bytes.
- `internal_pages` and `leaf_pages`: page counts at respective levels.
- `empty_pages` and `deleted_pages`: empty or deletion-marked pages as measured by the extension.
- `avg_leaf_density`: average fill density of leaf pages.
- `leaf_fragmentation`: degree of physical scatter across leaf pages as defined by `pgstattuple`.

### 6.1. Interpreting Results

Low `avg_leaf_density` can indicate the index spans more pages than necessary. High `leaf_fragmentation` indicates scattered leaf pages by the extension's definition; do not equate it directly with SQL Server's `avg_fragmentation_in_percent`.

`pgstatindex` must read index structures to collect metrics, incurring I/O and CPU proportional to size. Do not run it in bulk across every large index during peak hours without measuring impact.

### 6.2. Distinguishing pg_stat_user_indexes From pgstatindex

~~~sql
SELECT
    schemaname,
    relname,
    indexrelname,
    idx_scan,
    idx_tup_read,
    idx_tup_fetch
FROM pg_stat_user_indexes
WHERE schemaname = 'public'
ORDER BY idx_scan DESC;
~~~

This query shows how indexes have been used since the relevant statistics reset. It does not measure page density or leaf fragmentation. Combine usage statistics with `pgstatindex` to identify indexes that are large, fragmented, and genuinely critical to workloads.

### 6.3. VACUUM, REINDEX, and pg_repack

- `VACUUM` clears dead tuples and makes space reusable under PostgreSQL rules; regular `VACUUM` is not equivalent to rebuilding an entire B-tree index.
- `REINDEX` recreates the index, compacting the structure and eliminating bloat.
- `REINDEX CONCURRENTLY` reduces write-blocking duration compared to a standard rebuild in supported scenarios, though it demands extra space, time, and synchronization work.
- `pg_repack` is an external extension/tool that reorganizes tables or indexes with lower designed blocking, subject to proper installation, privileges, disk space, and operational conditions.

Example:

~~~sql
REINDEX INDEX CONCURRENTLY public.ix_orders_created_at;
~~~

Verify PostgreSQL version, index type, and `REINDEX CONCURRENTLY` limitations before deploying. Do not launch multiple large rebuilds simultaneously merely because one fragmentation metric looks high.

## 7. MySQL InnoDB: Page Statistics and Fragmentation Measurement Limits

InnoDB organizes indexes using B-trees. Index pages are managed across tablespaces and the buffer pool. MySQL stores persistent index statistics in `mysql.innodb_index_stats`, but has no universal B-tree fragmentation percentage equivalent to SQL Server.

Inspect statistics:

~~~sql
SELECT
    database_name,
    table_name,
    index_name,
    stat_name,
    stat_value,
    sample_size,
    last_update
FROM mysql.innodb_index_stats
WHERE database_name = DATABASE()
  AND table_name = 'orders'
ORDER BY index_name, stat_name;
~~~

Common `stat_name` entries include `size`, `n_leaf_pages`, and prefix cardinality stats like `n_diff_pfxNN`. Exact names and values depend on version, persistent statistics settings, and `ANALYZE TABLE` state.

### 7.1. Interpreting InnoDB Statistics

- `size` generally represents the index's page count.
- `n_leaf_pages` represents the sampled/recorded leaf page count.
- `n_diff_pfxNN` supports estimating distinct values across key prefixes.

These metrics clarify index size and shape, but do not yield a logical fragmentation percentage. Do not take `size` or `n_leaf_pages` and treat them as a fragmentation percentage.

### 7.2. Combining With Usage and I/O

You can combine:

- `performance_schema.table_io_waits_summary_by_index_usage` to inspect per-index I/O.
- The `sys` schema if installed and exposing relevant summary views.
- `SHOW ENGINE INNODB STATUS` to observe buffer pool, I/O, and InnoDB internals.
- `EXPLAIN ANALYZE` to inspect actual row counts and per-iterator timing.
- File I/O and buffer pool statistics to spot physical reads.

Not every index with many pages is fragmented. A large index may simply reflect a high row count or wide keys.

### 7.3. ANALYZE TABLE and OPTIMIZE TABLE

`ANALYZE TABLE` updates optimizer statistics; it does not rebuild the index to compact it.

`OPTIMIZE TABLE` on InnoDB generally reorganizes/rebuilds the table depending on version and configuration. Because the clustered index holds row data, this operation can rebuild both the table structure and secondary indexes, consuming I/O, temporary space, logs, and time. Online capabilities and locking behavior must be verified on your exact version.

Example:

~~~sql
ANALYZE TABLE orders;
OPTIMIZE TABLE orders;
~~~

Do not run `OPTIMIZE TABLE` solely because an index is large. First confirm whether bloat or page distribution is causing an issue, and assess free disk space and write workload impact.

## 8. Oracle Database: Inspecting B-Tree Index Structure

Oracle can gather structural statistics using:

~~~sql
ANALYZE INDEX ix_orders_created_at VALIDATE STRUCTURE;
~~~

Afterward, the session-scoped `INDEX_STATS` view exposes fields such as:

- `HEIGHT`: B-tree height.
- `LF_ROWS`: number of leaf entries.
- `DEL_LF_ROWS`: leaf entries marked deleted per structural stats.
- `LF_BLKS`: number of leaf blocks.
- `BR_BLKS`: number of branch blocks.
- `PCT_USED`: space usage percentage per structural statistics.
- `BTREE_SPACE` and `USED_SPACE`: total structure space and used space as defined by Oracle.

Example:

~~~sql
SELECT
    name,
    height,
    lf_rows,
    del_lf_rows,
    lf_blks,
    br_blks,
    pct_used,
    btree_space,
    used_space
FROM index_stats;
~~~

`INDEX_STATS` is populated by the validate structure operation and is scoped to the session; it is not an always-updated view across all indexes. Validation can read many blocks and generate load, so schedule it carefully.

### 8.1. DBMS_STATS Does Not Replace Validate Structure

`DBMS_STATS` collects optimizer statistics such as row counts, block counts, distinct values, and histograms. These help the optimizer estimate cost and cardinality. They do not directly report how scattered leaf blocks are or how many deleted entries remain.

After a rebuild, decide whether to gather optimizer statistics per system policy. Do not conflate the two goals: physical structure and query optimization statistics.

### 8.2. COALESCE and REBUILD

- `ALTER INDEX ... COALESCE` merges eligible leaf blocks and frees space for reuse per Oracle mechanics.
- `ALTER INDEX ... REBUILD` recreates the index, reorganizing and compacting the structure; the `ONLINE` option carries its own limitations and costs.

Examples:

~~~sql
ALTER INDEX ix_orders_created_at COALESCE;
~~~

~~~sql
ALTER INDEX ix_orders_created_at REBUILD ONLINE;
~~~

`COALESCE` and `REBUILD` do not have identical scopes of impact. Choose based on deleted leaf entries, block utilization, size, workload, and your version's locking/online capabilities.

## 9. Comparing Measurement Approaches Across DBMSs

| DBMS | Common Measurement Source | Notable Metrics | Key Limitations |
|---|---|---|---|
| SQL Server | `sys.dm_db_index_physical_stats` | `avg_fragmentation_in_percent`, `avg_page_space_used_in_percent`, `page_count` | Primarily applies to rowstore B-trees; pick `LIMITED`/`SAMPLED`/`DETAILED` by cost |
| PostgreSQL | `pgstattuple`/`pgstatindex`; `pg_stat_user_indexes` | `avg_leaf_density`, `leaf_fragmentation`, `leaf_pages`, `idx_scan` | Usage views do not measure fragmentation; `pgstatindex` reads the index |
| MySQL InnoDB | `mysql.innodb_index_stats`, Performance Schema | `size`, `n_leaf_pages`, per-index usage and I/O | No universal fragmentation percentage equivalent to SQL Server |
| Oracle | `ANALYZE INDEX VALIDATE STRUCTURE`, `INDEX_STATS` | `HEIGHT`, `LF_ROWS`, `DEL_LF_ROWS`, `LF_BLKS`, `PCT_USED` | `INDEX_STATS` is session-scoped from validate; `DBMS_STATS` covers optimizer stats |

Never compare percentages directly across engines. Even when two metrics share the word "fragmentation," page definitions, index levels, measurement scope, and update timing can differ.

## 10. When Should You Maintain an Index?

Decisions should rest on multiple conditions simultaneously:

1. The index is large enough that read cost or storage footprint is meaningful.
2. Critical queries actually use that index.
3. Query plans and runtime metrics show index scans/range scans account for significant cost.
4. Low page density, bloat, or fragmentation is confirmed with the engine's proper tool.
5. Physical reads, logical reads, cache pressure, or latency plausibly correlate with the index structure.
6. Expected benefits exceed rebuild/reorganize costs and operational risks.

### 10.1. Do Not Maintain Simply Due to a High Percentage

A small index showing 80% fragmentation across just a few dozen pages is rarely worth touching. A huge index serving continuous range scans with low density and high physical reads merits investigation.

### 10.2. Do Not Automatically Rebuild Rarely Used Indexes

A rarely scanned index may still enforce `UNIQUE` constraints or back a `FOREIGN KEY`. Before dropping an index, check dependent constraints, seasonal workloads, infrequent reports, and the statistics collection window.

### 10.3. Prioritize the Right Indexes

If a table has 30 indexes, not all of them require maintenance. Select candidates by size, usage frequency, I/O cost, and query criticality. Targeted maintenance reduces overhead and makes results easier to isolate.

## 11. Costs and Risks of REBUILD/REORGANIZE

Rebuilding or reorganizing may require:

- Reading and writing large numbers of pages.
- CPU for sorting and rebuilding structures.
- Transaction log, WAL, or redo log volume.
- Temporary space or parallel space for old and new index copies.
- Locks or metadata locks at certain stages.
- I/O contention with production queries.
- Statistics updates that alter execution plans.
- Increased replication lag or log apply time on replicas.

"Online" does not mean zero resource cost or zero blocking. An online operation can still consume substantial I/O, log bandwidth, and memory, and acquire short locks at start/finish or during synchronization.

### 11.1. Check Space Before Rebuilding

Ensure sufficient capacity for:

- The new index or temporary copy.
- Transaction log / WAL / redo log growth.
- Temp/work areas if the engine requires sorting.
- Headroom for ongoing writes during maintenance.

Running out of space mid-operation can cause failure, trigger heavy cleanup pressure, or affect the entire database.

### 11.2. Choose Timing and Scope

Prefer low-traffic windows, process one index or small batch at a time, cap concurrency, and watch logs, I/O, and latency. For partitioned tables, maintain only problematic partitions rather than the whole table if the engine supports it.

Avoid running multiple large rebuild jobs concurrently on shared storage if they contend for I/O. Account for backups, replication, vacuum, checkpoints, and active batch jobs.

## 12. Fill Factor and Page Density: Balancing Reads and Writes

A lower fill factor leaves headroom for intra-page inserts/updates, reducing page splits in certain workloads. In exchange, the index spans more pages, increasing size and page reads.

A high fill factor keeps the index compact—beneficial for reads and caching—but pages fill rapidly under random inserts. Splits can then rise and generate extra writes.

Example strategies:

| Workload | Testing Direction |
|---|---|
| Mostly read-only index | High density, reduce page count if it does not cause splits |
| Sequential append inserts at key tail | Measure tail-page contention and splits; do not blindly lower fill factor |
| Random key inserts | Test leaving headroom; measure splits and index size |
| `UPDATE`s enlarging entries | Measure post-update splits and tune fill factor to distribution |
| Rarely used index, historical data | Consider partitioning or data lifecycle before periodic rebuilds |

Do not pick one universal fill factor for all indexes. Each index has distinct key distribution, write rate, and query patterns.

## 13. Pre- and Post-Maintenance Measurement Workflow

### 13.1. Before Making Changes

1. Identify the index and queries needing improvement.
2. Save execution plans and representative parameters.
3. Measure p50/p95/p99, logical reads, physical reads, CPU, and elapsed time.
4. Collect page count, density, fragmentation, or bloat using the engine-appropriate tool.
5. Inspect index usage and write frequency.
6. Check current load, free disk space, log capacity, and replication health.
7. Record current fill factor, partitioning, and index options.

### 13.2. Performing Maintenance

1. Choose `REORGANIZE`, `REBUILD`, `COALESCE`, `REINDEX`, or no action.
2. Execute within an appropriate window and concurrency limit.
3. Monitor progress, I/O, logs, blocking, and free space.
4. Abort or defer if production latency, storage queue depth, or replication lag crosses thresholds.
5. Confirm completion and valid index state.

### 13.3. After Making Changes

1. Remeasure structure with the same tool and scan mode.
2. Rerun queries with the same parameters and comparable data.
3. Compare execution plans, page reads, CPU, elapsed time, and p95/p99.
4. Check whether statistics need updating per policy.
5. Observe write workloads for elevated page splits or write amplification.
6. Monitor replicas and other queries sharing the index.
7. Document observed benefits to refine future maintenance policy.

A single measurement right after a rebuild can look artificially good due to warmed caches or refreshed statistics. To isolate causes, compare under equivalent cache and load conditions, or run multiple measurement rounds.

## 14. Maintenance Decision Example for an Orders Index

Suppose an `orders` table has 80 million rows and an index on `created_at`. Daily reports run time-range scans. SQL Server reports a high `page_count`, substantial logical fragmentation, and low page density. Actual plans show high page reads, rising physical reads, and p95 above baseline.

A sensible workflow:

1. Confirm reports actually use this index.
2. Inspect `page_count` and focus strictly on the leaf level.
3. Cross-check logical fragmentation with page density.
4. Measure logical/physical reads and storage latency for the queries.
5. Review insert patterns and current fill factor.
6. Estimate log volume, disk space, and rebuild duration.
7. Test `REORGANIZE` or `REBUILD` in a representative environment.
8. Remeasure query performance, index size, page density, and write workload.

If rebuilding raises page density yet queries show no drop in reads or latency, fragmentation may not be the main bottleneck. Investigate predicates, selectivity, partition pruning, memory grants, storage latency, or plan regressions.

If insert page splits surge right after rebuilding, the fill factor may be too high for the write workload. Adjust and test an appropriate fill factor instead of running rebuilds repeatedly.

## 15. Common Misconceptions

- **Treating fragmentation percentage as corrupted data rate:** it is a structural metric, not an integrity error.
- **Applying 10% or 30% thresholds across every engine:** definitions and impacts differ across DBMSs.
- **Ignoring page count:** a high percentage on a tiny index rarely matters.
- **Looking only at fragmentation without density:** low page density can matter even when logical fragmentation is low.
- **Confusing bloat with logical fragmentation:** related phenomena, yet distinct.
- **Using usage statistics as fragmentation statistics:** scan counts say nothing about page ordering.
- **Assuming `ANALYZE TABLE` or `DBMS_STATS` compacts indexes:** updating optimizer statistics is not structural rebuilding.
- **Assuming regular `VACUUM` equals `REINDEX` in PostgreSQL:** dead tuple cleanup and index rebuilding are different operations.
- **Treating MySQL `n_leaf_pages` as a fragmentation percentage:** it is a page count statistic, not a fragmentation metric.
- **Assuming online rebuilds are free:** they still consume I/O, log bandwidth, temp space, and locks at certain stages.
- **Rebuilding every index on a fixed schedule:** drives unnecessary write amplification and maintenance load.
- **Skipping post-maintenance measurement:** leaves you blind to whether the workload actually improved.
- **Ignoring write workloads:** higher density can trigger more page splits.
- **Ignoring replication lag and log growth:** maintenance impacts the entire distributed topology.

## 16. Checklist for Measuring and Maintaining Index Fragmentation

- [ ] Identified the index type and DBMS in use.
- [ ] Distinguished logical fragmentation, page density, bloat, and table fragmentation.
- [ ] Confirmed critical queries actually use the index.
- [ ] Measured page count or leaf page count.
- [ ] Used the proper tool and understood engine-specific metric definitions.
- [ ] Selected an appropriate scan mode to avoid overly heavy stats scans.
- [ ] Reviewed usage statistics, physical/logical reads, and query latency.
- [ ] Checked fill factor and insert/update patterns.
- [ ] Weighed expected benefits against I/O, CPU, logs, temp space, and blocking.
- [ ] Checked free disk space and replication health before maintenance.
- [ ] Selected the right operation: reorganize, rebuild, coalesce, reindex, or none.
- [ ] Executed maintenance in narrow scope with abort thresholds.
- [ ] Remeasured structure and queries under equivalent conditions.
- [ ] Checked statistics and execution plans post-change.
- [ ] Monitored write workloads, page splits, caching, and replicas afterward.
- [ ] Recorded results to calibrate ongoing maintenance policy.

Index fragmentation is a structural characteristic that must be interpreted in light of your DBMS and workload. Measure the right metrics alongside page count, density, usage, and query cost before deciding on maintenance. A `REBUILD` is only worthwhile when it measurably improves data access or storage efficiency without imposing write, log, I/O, and disruption costs greater than the gains achieved.
