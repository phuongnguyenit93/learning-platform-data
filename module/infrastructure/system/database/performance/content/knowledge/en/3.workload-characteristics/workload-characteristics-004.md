# Data Size, Working Set, and Growth Rate

## Lesson Objectives

When evaluating database performance, total storage capacity tells only part of the story. A table may hold terabytes of historical data while daily queries read only a tiny slice. Conversely, a much smaller working set can still impose heavy pressure if it is continuously updated, carries many indexes, or does not fit in the buffer cache.

After this lesson, you will be able to:

- Distinguish stored data size, record count, index size, and working set.
- Explain how access locality, buffer caching, and data distribution affect performance.
- Measure growth over time and build capacity forecasts accounting for load, auxiliary storage, and retention policies.
- Identify the effects of growing data on I/O, memory, indexes, statistics, backups, and recovery.
- Plan measurement and validation when data changes or when scaling the system.

This content belongs to the **Workload Characteristics** chapter of the **DATABASE_PERFORMANCE** module. The module trains database performance optimization methods based on load measurement, execution plans, statistics, and data access mechanisms. Therefore, size and growth must be viewed in relation to actual queries, concurrency levels, and resources consumed by the database.

## 1. Three Concepts to Separate

### 1.1. Data Size

Data size describes the amount of data a system manages or occupies. Depending on the question, the metric may be:

- Number of records or objects.
- Logical size of business data.
- Physical size on disk of tables, indexes, and auxiliary structures.
- Total database size, including multiple objects and DBMS storage overhead.
- Size of transaction logs, temporary space, replicas, backups, and data exports.

These measurements are not synonymous. Two tables with the same row count can have vastly different sizes due to column lengths, data types, NULL values, compression levels, storage formats, and index structures. File size on disk can also exceed actively used data due to empty pages, fragmentation, or unreclaimed space.

When stating that a table is 100 GB, clarify whether that refers to table data alone, data plus TOAST/LOB, data plus indexes, or total related physical storage. Without agreeing on scope, day-to-day or cross-environment comparisons can lead to wrong conclusions.

### 1.2. Working Set

The working set is the set of data and index pages frequently accessed by a group of workloads during an observation window. It is the portion of data that directly drives buffer cache demand and I/O for the running load.

For example, an online store keeps 5 years of history totaling 2 TB, yet during peak hours most requests only read active products, current inventory, and orders from the past few weeks. The transactional flow's working set can be dramatically smaller than total data. Meanwhile, quarter-end reporting queries may access a much wider historical range and create a different working set.

The working set is not necessarily static. It varies with:

- Time windows and business cycles, such as peak hours, month-end close, or promotional seasons.
- Query types, users, tenants, or data regions.
- Read and write frequencies, as well as temporal and key locality.
- Table sizes, indexes, partitions, and execution plan access paths.
- Cache policies, RAM capacity, and activity from other processes.

When a critical workload's working set exceeds what can be effectively retained in buffer cache, the system may have to read pages from storage more frequently. However, you cannot conclude this merely by comparing total table size against RAM: examine the portion of data actually accessed, the size of required pages, DBMS and OS caches, concurrency levels, I/O speed, and competing workloads.

### 1.3. Growth Rate

Growth rate describes how storage capacity or record counts change over time. It can be measured as:

- Absolute growth, such as GB per day or rows per hour.
- Relative growth rate, such as percentage per month.
- Net growth after accounting for deleted, expired, or compressed data.
- Gross growth of individual components such as tables, indexes, logs, replicas, and backups.

Growth is not always steady. Batch data loads, business events, sales campaigns, or retention windows can produce sharp spikes. A useful forecast must rely on a long enough measurement series to recognize cycles and outliers.

## 2. Components That Make Up Database Size

Capacity should be broken down by component because each component has distinct access characteristics and costs.

| Component | Contents | Performance Impact to Observe |
|---|---|---|
| Table data | Business rows and columns | Pages to read, scan size, write and update costs |
| Indexes | Structures supporting lookups, joins, and sorting | Accelerates certain queries but consumes space and increases write and maintenance costs |
| Out-of-line data | Large values such as long text, JSON, or LOB/TOAST objects depending on DBMS | Can increase I/O when queries fetch large payloads; storage layout depends on DBMS |
| Free space and fragmentation | Partially filled pages, dead row versions, or unreclaimed space | Increases physical size and the number of pages to manage or scan |
| Transaction logs | Logs supporting recovery and replication | Increases write I/O, disk usage, and log shipping traffic |
| Temporary data | Intermediate results from sorting, hashing, joins, or queries | Can cause heavy I/O when exceeding memory limits |
| Replicas and backups | Duplicated data for recovery, standby, or analytics | Increases storage, network demand, and backup/restore duration |

Do not sum components from sources with mismatched scopes. For instance, a database size measurement may exclude off-site backups; table size may exclude indexes; volume usage may include logs and temporary files across multiple databases.

## 3. Measuring Size and Growth Rate

### 3.1. Define Scope and Units of Measurement

Before collecting metrics, specify clearly:

1. Are you measuring at the database, schema, table, partition, index, or entire server level?
2. Is the figure logical size, allocated physical size, or actual used space?
3. Does it include out-of-line data, indexes, logs, temporary space, and replicas?
4. At what timestamp, in what time zone, and after which maintenance events was the measurement taken?
5. Are all numbers in consistent units (bytes, KiB, MiB, GiB, TiB)?

Keeping raw byte counts when storing baseline measurements enables consistent unit conversions and avoids rounding errors. When reporting, specify clearly whether decimal units (1 GB = 1,000,000,000 bytes) or binary units (1 GiB = 1,073,741,824 bytes) are used.

### 3.2. Example: Measuring Size in PostgreSQL

The following queries illustrate how to inspect sizes in PostgreSQL. Visibility and level of detail may depend on version, permissions, and system configuration.

Total size of the current database:

```sql
SELECT
    current_database() AS database_name,
    pg_database_size(current_database()) AS size_bytes,
    pg_size_pretty(pg_database_size(current_database())) AS size_pretty;
```

Ranking tables by total related size:

```sql
SELECT
    schemaname,
    relname,
    pg_table_size(relid) AS table_bytes,
    pg_indexes_size(relid) AS index_bytes,
    pg_total_relation_size(relid) AS total_bytes,
    pg_size_pretty(pg_table_size(relid)) AS table_size,
    pg_size_pretty(pg_indexes_size(relid)) AS index_size,
    pg_size_pretty(pg_total_relation_size(relid)) AS total_size,
    n_live_tup,
    n_dead_tup
FROM pg_stat_user_tables
ORDER BY pg_total_relation_size(relid) DESC
LIMIT 20;
```

`pg_table_size` reflects the size of the table and associated components such as TOAST, excluding indexes. `pg_indexes_size` measures the index portion. `pg_total_relation_size` sums both. The `n_live_tup` and `n_dead_tup` columns in the statistics view are estimates, not exact point-in-time counts. Statistics values can change after `ANALYZE`, `VACUUM`, or ongoing system activity.

To view the size of each index on a specific table, use:

```sql
SELECT
    indexrelid::regclass AS index_name,
    pg_relation_size(indexrelid) AS size_bytes,
    pg_size_pretty(pg_relation_size(indexrelid)) AS size_pretty
FROM pg_index
WHERE indrelid = 'public.orders'::regclass
ORDER BY pg_relation_size(indexrelid) DESC;
```

These queries are PostgreSQL-specific examples and cannot be used verbatim on MySQL, SQL Server, Oracle, or other DBMSs. In production environments, store periodic snapshots in a monitoring system to track trends; a single ad-hoc query only shows state at that instant.

### 3.3. Calculating Absolute Growth and Growth Rate

Suppose the size of a table group is \(S_1\) at time \(t_1\) and \(S_2\) at time \(t_2\). If the interval is \(d\) days, the average net daily growth is:

\[
g_{day} = \frac{S_2 - S_1}{d}
\]

If \(S_1 > 0\), the average compound daily growth rate can be estimated as:

\[
r_{day} = \left(\frac{S_2}{S_1}\right)^{1/d} - 1
\]

For example, a database grows from 400 GiB to 460 GiB in 30 days:

- Average net growth: \(60 / 30 = 2\) GiB/day.
- Compound daily growth rate: \((460/400)^{1/30}-1\), approximately 0.47% per day.

These two numbers answer different questions. Absolute growth helps with short-term capacity planning. Relative growth rate helps when scale tends to grow proportionally. If data exhibits seasonality, batch loads, or deletion policies, do not extrapolate a short-term average across an entire year without examining historical series.

### 3.4. Distinguishing Gross Growth from Net Growth

Net growth is the size difference between two measurements. Gross growth is the total volume of newly added data before subtracting deleted, expired, or reclaimed portions. For example, if a system writes 20 GiB daily and deletes 15 GiB of expired data, net growth may only be around 5 GiB/day, yet the system still processes writes, logs, index updates, and cleanup work corresponding to the larger volume.

This distinction matters when evaluating performance. Two systems with identical net growth can have vastly different write loads, log generation, vacuum/cleanup activity, and maintenance costs.

## 4. Understanding and Estimating the Working Set

### 4.1. The Working Set Is Not Just the Largest Tables

A large table is not necessarily the most frequently accessed data. A billion-row log table may be queried only over a narrow date window. A status table of a few GB may be read and updated continuously on every business request.

To estimate the working set, observe both objects and access patterns:

- Which tables, partitions, and indexes appear in critical queries?
- Do queries access by key, by time range, via sequential scan, or by joining multiple tables?
- How many pages are served from cache versus read from storage?
- Is hot data concentrated in specific keys, tenants, or partitions?
- How does the working set shift between peak hours, end-of-day processing, and reporting windows?

A query may return only 20 rows yet still read many pages if filter predicates lack selectivity or the execution plan is unsuitable. Conversely, a query returning thousands of rows can be efficient if related data is stored contiguously and read within a reasonable range.

### 4.2. Measuring by Query and by Object

Combine multiple observation sources:

1. **Query statistics:** identify frequently executed queries, total time, average time, call counts, and blocks read/served from cache if provided by the DBMS.
2. **Execution plans:** use `EXPLAIN` or equivalent tools to inspect scan types, indexes used, estimated/actual row counts, and buffer accesses.
3. **Object statistics:** examine access counts, rows read/modified, size growth, and partition or index health.
4. **Resource telemetry:** correlate cache hits, IOPS, read latency, throughput, memory, and concurrent load.
5. **Time-series measurement:** repeat across multiple time windows and business cycles so a single snapshot is not mistaken for long-term behavior.

In PostgreSQL, `EXPLAIN (ANALYZE, BUFFERS)` helps inspect a representative query:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, status, created_at
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC
LIMIT 50;
```

`ANALYZE` actually executes the query, so use it only on appropriate queries and environments; weigh the impact if the query modifies data or incurs heavy load. The `BUFFERS` option reports blocks accessed across buffer categories tracked by PostgreSQL. It helps explain the access path of a single run, though it does not by itself describe the application's entire working set.

If a query statistics tool like `pg_stat_statements` is available, use it to find query groups consuming significant time or blocks. Metrics typically accumulate since the last reset and aggregate across multiple runs and objects. Therefore, combine execution plans, object statistics, and monitoring data to determine the working set; do not deduce the exact working set from an aggregated counter alone.

### 4.3. Cache Hit Ratio Is Not the Only Goal

A high cache hit ratio is generally a positive signal, but it is not enough to confirm good performance. A system can show a high hit ratio from repeatedly reading a small set of pages while an infrequent reporting query still scans large volumes from disk. A low hit ratio can also be acceptable for large sequential-scan workloads if storage delivers sufficient throughput and low latency.

When evaluating cache, examine together:

- Actual query latency and p95/p99 percentiles.
- Blocks read from storage, cache-hit blocks, and scanned data size.
- Concurrency level and contention with other processes.
- Query type and SLA expectations.

Do not add RAM, tune cache settings, or create indexes based solely on a single hit ratio. First determine which queries are slow, which pages they access, and whether the root cause is insufficient cache, unselective data reads, or another bottleneck.

## 5. How Growth Rate Affects Performance

### 5.1. Growing Size Can Alter Access Paths

As tables and indexes grow:

- Pages to scan increase if queries still read the same proportion of data.
- Indexes can occupy more cache space; hot pages may be evicted from memory.
- A query previously suited to an index scan may exhibit different costs as selectivity or data distribution shifts.
- Stale statistics can cause the optimizer to misestimate row counts and pick poor plans.
- Joins, sorts, and aggregations may consume more CPU, memory, or temporary storage.
- Maintenance tasks like vacuum, analyze, index rebuilds, backups, and restores may take longer.

Not every large table is slow. If queries bound their scope properly, appropriate indexes or partitions exist, and storage handles the load, a system can serve large datasets efficiently. The issue lies in the relationship between size, access pattern, and resources.

### 5.2. Increasing Writes and Contention

Growth can also reflect higher write volume. When multiple sessions write to the same keys or data regions, the system can encounter lock, latch, page, or log contention. Additional indexes increase update work per write. With partitioning, the partition key choice can either distribute load well or create a hotspot depending on design.

Therefore, distinguish two scenarios:

- **Data grows while access load stays constant:** check working set size, index effectiveness, scan ranges, and maintenance impact.
- **Both data and write rate grow:** check write throughput, logs, checkpoints or equivalent mechanisms, lock waits, write distribution, and background processing duration.

### 5.3. Capacity Growth Drives Operational Requirements

Larger databases typically require more time and resources for backups, replica seeding, integrity checks, and recovery. If RTO/RPO targets remain unchanged, backup/restore duration and data transfer bandwidth can become architectural limits. Measure actual durations and run periodic restore drills rather than relying solely on backup file sizes.

Additionally, reserve capacity for logs, temporary data, replicas, backups, maintenance operations, and large data loads. A volume barely sufficient for current data can run out of space when the system needs temporary files or must retain logs longer.

## 6. Growth Forecasting and Capacity Planning

### 6.1. Collect Comparable Metric Series

Schedule capacity tracking using consistent scope and methodology. Frequency depends on growth rate and operational needs: fast-growing systems may require daily or more frequent snapshots; stable systems may measure weekly. Alongside periodic snapshots, record events such as bulk loads, retention changes, index creations, table restructurings, and DBMS upgrades.

Each sample should include timestamp, object, size in bytes, estimated or actual row count if available, table size, index size, log size, and notes on operational changes. Do not mix metrics before and after a measurement method change without adjusting scope.

### 6.2. Linear Forecasting

If absolute growth is relatively steady, capacity after \(T\) days can be estimated as:

\[
S_{future} = S_{current} + g_{day} \times T
\]

For example, current data is 600 GiB and observed net growth is 8 GiB/day. Linear forecast after 90 days:

\[
600 + 8 \times 90 = 1320\;GiB
\]

This is an estimate for the measured component assuming the growth rate holds steady. It does not automatically cover logs, backups, temp space, free space needed for maintenance, or extra growth from newly added indexes.

### 6.3. Compound Growth-Rate Forecasting

If data grows roughly by a percentage rate, a compound model can be used:

\[
S_{future} = S_{current} \times (1+r)^T
\]

Where \(r\) is the growth rate per time unit and \(T\) is the corresponding number of time units. This model is sensitive to errors in growth rate over long forecast horizons. Use it only when historical data shows a matching trend; compare forecasts against new measurements and update assumptions.

### 6.4. Scenario Planning Instead of a Single Number

A capacity plan should include at least these scenarios:

| Scenario | Assumption | Usage |
|---|---|---|
| Baseline | Growth rate close to representative historical rate | Routine operational planning |
| High | Additional users, transactions, data, or large ingestion waves | Checking headroom and scaling timeline |
| Low | Slower growth or retention purging data faster | Evaluating whether scaling can be deferred |

Headroom is the reserve capacity needed for fluctuations, growth, and operational tasks. No single reserve percentage fits every system. Required headroom depends on growth speed, hardware/resource provisioning lead time, volume limits, maintenance windows, recovery procedures, and acceptable risk level.

When calculating storage needs, separate these items:

- Table data and out-of-line data.
- Existing indexes and planned future indexes.
- Transaction logs and temp space at peak load.
- Read replicas, standby replicas, and backups per retention policy.
- Free space for maintenance, reorganization, and recovery operations.

Do not multiply total current usage by a single factor if components grow under different rules. For instance, retention policies may stabilize table data after a while, whereas logs or backups still depend on daily write volume.

## 7. Measures for Managing Growing Data

### 7.1. Retention and Archival Policies for Old Data

Determine how long data needs to remain in the transactional system to support business operations and frequent queries. Expired data can be purged, moved to cheaper storage tiers, or offloaded to an analytical warehouse if legal and business rules permit.

Before deleting or archiving, verify:

- Is the data still referenced by foreign keys, reports, reconciliations, or business workflows?
- What are the retention period and audit requirements?
- Is historical querying still needed under different latency expectations?
- Will batch deletion cause prolonged locks, log spikes, or replica impact?
- Can work be processed in small batches, by time window, or by partition to minimize impact?

Retention policies must be agreed upon with data owners and business stakeholders. Never delete data unilaterally just to reclaim space.

### 7.2. Data Partitioning

Partitioning splits a logical table into physical segments according to a key or rule. For time-growing historical data, partitioning by day, month, or quarter can enable queries to skip irrelevant partitions (partition pruning), simplify retention management, and support per-part maintenance.

Partitioning helps only when query predicates align with the partition key and the DBMS can prune unneeded segments. Too many partitions, poorly sized partitions, or queries lacking the partition key can increase planning and operational overhead. Check execution plans to confirm partition pruning actually occurs.

### 7.3. Indexes and Statistics

As data grows, indexes help avoid scanning excessive pages, though indexes themselves grow in size and update cost. Create or alter indexes only after identifying critical queries, inspecting plans, evaluating selectivity, and measuring both read and write impacts.

Statistics must reflect current data distribution. After large data loads or major shifts in value distribution, consider refreshing statistics according to your DBMS's mechanisms. If the optimizer misestimates row counts, join plans or access paths can perform poorly even when suitable indexes exist.

### 7.4. Compression and Storage Tiers

Compression reduces storage footprint and bytes read from disk, though it typically consumes CPU for compression/decompression and can affect update efficiency. Cold storage tiers or data warehouses suit infrequently accessed data, though you must weigh retrieval latency, data movement cost, and recovery requirements.

Evaluate compression or tiering using a representative workload. Compare space saved, CPU, I/O, query latency, ingestion speed, and operational cost before rolling out broadly.

## 8. Assessment Workflow When Data Grows

When the system starts slowing down as storage grows, follow this sequence:

**Step 1 — Confirm the trend.** Compare snapshots over the same scope to pinpoint which tables, indexes, or components are growing fast. Check recent ingestion events, retention changes, and maintenance activity.

**Step 2 — Identify affected workload streams.** Collect slow queries, p50/p95/p99, throughput, timeouts, concurrency levels, and timestamps. Determine whether the issue affects OLTP, OLAP, or both.

**Step 3 — Estimate the working set.** Examine frequently executed queries, accessed data ranges, involved indexes and partitions, cache buffer reads, and actual I/O.

**Step 4 — Check plans and statistics.** Compare estimated rows against actual rows, scan types, joins, sorts, and temp data. Check whether statistics reflect current data distribution.

**Step 5 — Identify the bottleneck.** Correlate CPU, RAM, cache, IOPS, I/O throughput and latency, lock waits, logs, temp space, and maintenance activity. Do not assume data growth is the direct cause of latency.

**Step 6 — Choose a change with a clear hypothesis.** Examples include bounding query ranges, adding or tuning indexes, updating statistics, partitioning, adjusting retention, offloading reports to an analytical system, or scaling resources.

**Step 7 — Re-measure.** Use the same representative data, queries, and comparable concurrency. Compare p95/p99, throughput, I/O, CPU, memory, storage size, write overhead, and impact on other workloads.

## 9. Practical Example: Orders Growing Over Time

An e-commerce application stores `orders` and `order_items` tables. The size of `orders` grows steadily as every transaction creates a new order. Initially, an admin page fetching the 50 most recent orders responds quickly. After a year, the query starts slowing down.

Do not jump immediately to adding RAM or deleting old data. Check:

1. Does the query filter by `customer_id` or `created_at`?
2. Does an existing index match the filter predicates and sort order?
3. Has the actual number of rows read increased substantially?
4. Has the working set of the table and indexes changed relative to the buffer cache?
5. Are historical reports scanning the same table during peak hours?
6. Do statistics reflect current value distribution?

If the query typically retrieves a customer's newest orders, you might test a composite index suited to the access path, such as `(customer_id, created_at DESC)` in PostgreSQL. This is only a hypothesis to validate: inspect `EXPLAIN (ANALYZE, BUFFERS)`, verify sort order alignment, and measure additional write costs incurred by the index.

If historical reporting is causing large scans, consider time-based partitioning or offloading reports to a replica/analytical store. The decision depends on partition-key filtering capability, data freshness requirements, and resource isolation needs. After making changes, check both admin page latency and p95/p99 of order-creation transactions.

## 10. Common Mistakes

- **Using row count as the sole proxy for size.** Row width, data types, indexes, and out-of-line data can cause sizes to differ vastly.
- **Equating total size with working set.** A small subset of data may be accessed continuously while most historical data is rarely read.
- **Assuming a high cache hit ratio always means good performance.** Evaluate query latency, actual I/O, workload type, and response percentiles.
- **Forecasting from a single snapshot.** Growth may be seasonal, batch-driven, or shift once retention policies take effect.
- **Looking only at net growth.** New writes and old deletions can generate heavy write load, logs, and cleanup overhead even when total size barely moves.
- **Waiting until volumes are nearly full before planning.** Account for provisioning lead time, headroom, logs, temp space, backups, and recovery requirements.
- **Adding indexes to fix every large-data issue.** Indexes incur storage and write costs; target the right queries and measure before/after.
- **Partitioning without verifying pruning.** Having partitions does not mean queries automatically read less data.

## 11. Size and Growth Investigation Checklist

- [ ] Clearly defined the scope and units for every storage measurement.
- [ ] Separated sizes of tables, indexes, logs, temporary data, replicas, and backups.
- [ ] Collected periodic snapshots using a consistent methodology.
- [ ] Calculated absolute growth, growth rates, and spike events.
- [ ] Distinguished gross growth from net growth.
- [ ] Identified the queries and objects forming the working set of critical workloads.
- [ ] Correlated cache, I/O, execution plans, and concurrency levels.
- [ ] Built capacity scenarios and defined headroom aligned with scaling lead times.
- [ ] Evaluated retention, partitioning, indexes, and storage tiers using a representative workload.
- [ ] Checked the impact of changes on performance, backups, restores, and other workloads.

## Conclusion

Data size indicates storage scale, working set indicates the portion of data and indexes actively accessed by the workload, and growth rate indicates how resource demand will evolve over time. These three concepts are interconnected yet not interchangeable.

In database performance optimization, measure each component, observe queries and execution plans, correlate cache behavior with I/O, and forecast capacity using verifiable trends. As data grows, choices such as indexing, partitioning, retention, compression, or scaling resources must be grounded in measured bottlenecks and validated against the same workload before and after adjustment.
