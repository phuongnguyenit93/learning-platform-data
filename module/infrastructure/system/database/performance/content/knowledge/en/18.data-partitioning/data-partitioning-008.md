# Verifying Partitioning Benefits and Distinguishing from Multi-Node Sharding

## Learning Objectives

After this lesson, you will be able to:

- Explain what problems table partitioning solves and the scenarios where partitioning does not improve queries.
- Select a partition key and strategy based on query scope, data distribution, retention lifecycle, and write patterns.
- Verify partition pruning, accessed partition counts, indexes, statistics, and planning costs through execution plans.
- Design before/after benchmarks to confirm impacts on latency, throughput, I/O, CPU, writes, and maintenance.
- Distinguish table partitioning inside one DBMS from sharding data across multiple servers, including routing and distributed transaction costs.

## 1. What Problems Does Data Partitioning Solve?

Table partitioning splits a large logical table into multiple physical or storage segments managed separately according to a rule. Applications still query the parent table as a unified dataset; the DBMS identifies which partitions can hold matching rows and accesses the needed parts.

Partitioning is typically considered when tables grow large, data exhibits clear distribution patterns, or retention follows time-based lifecycles. For instance, an events table may be split by month; order data may be split by year or tenant; a transactions table may use hash partitioning to spread rows relatively evenly across partitions.

Within the **DATABASE_PERFORMANCE** module, partitioning is a data organization technique supporting access paths, storage management, and maintenance. It does not automatically make every SQL query faster. Benefits appear only when the partitioning layout fits the workload and the DBMS can skip irrelevant partitions, reduce bytes read, or simplify operational tasks.

Partitioning also does not replace indexes. A query may access only one partition yet still scan that entire partition if a suitable index is missing. Conversely, a well-designed index on an unpartitioned table may already be fast enough for the current scale and query pattern.

## 2. Distinguishing Partitioning from Sharding

In many texts, the word "partition" is used for both logical table segments and data distributed across nodes. In this lesson, we use two practical meanings:

- **Partitioning:** dividing a table or dataset into partitions managed by the same DBMS or database cluster. Partitions typically remain under one administrative domain and are queried through a single logical table.
- **Sharding:** horizontally splitting data into shards and distributing them across multiple independent servers or database nodes. Applications, proxies, or a coordinator layer must route queries to the shard holding the data.

Sharding is also a form of key-based data splitting, but the operational distinction is placement across multiple nodes. Some distributed DBMSs call those distribution units partitions or shards; read your product's exact model carefully.

| Criterion | Partitioning Within One DBMS | Sharding Across Multiple Nodes |
| --- | --- | --- |
| Primary goal | Organize large tables, skip unneeded data segments, manage lifecycle and maintenance | Distribute storage capacity and processing load across multiple servers |
| Data placement | Partitions managed by the same DBMS/cluster | Shards reside on separate nodes |
| Routing | Typically handled by the DBMS optimizer and partition map | Requires a shard key and routing in the application, proxy, or distributed layer |
| Queries lacking the key | May scan many or all partitions within the same DBMS | May fan out to many shards and merge results over the network |
| Transactions | Usually within a single DBMS transaction domain | Multi-shard transactions may require a coordinator or distributed mechanism, with distinct costs and limits |
| Resource scaling | Does not add CPU/RAM/IOPS to the server | Can expand total resources by adding nodes, depending on architecture |
| Operations | Manage partitions, indexes, statistics, retention, and maintenance | Adds shard balancing, routing, data migration, node failures, and consistency |

Partitioning a table on one server does not mean the system has scaled out. If partitions share the same CPU, RAM, and storage devices, total capacity remains bounded by that server or cluster.

## 3. Common Partitioning Strategies

### Range Partitioning

Splits data by intervals of a key, usually time or sequential numbers. For example, one partition per month on `created_at`.

Range partitioning fits when queries commonly use range predicates such as from date A to date B, or when old data can be archived/dropped in stages.

Be careful that partition intervals cover incoming data. If no partition exists for a new value, writes may fail or route into a default partition if supported by the DBMS.

### List Partitioning

Splits data by a defined set of values, such as region, data type, or tenant group. Fits when the number of groups is bounded and the workload frequently filters by group.

If there are too many tenants or one tenant outgrows the rest, creating one partition per tenant adds complexity and imbalance. Evaluate partition counts, group sizes, and onboarding new groups.

### Hash Partitioning

Applies a hash function to the key to distribute rows across a fixed number of partitions. Hash partitioning generally spreads distinct key values relatively evenly when the key distribution is suitable.

Hash partitioning helps equality lookups on the partition key and workloads needing write distribution. It typically does not support effective pruning for value-range queries like range partitioning does.

### Composite or Subpartitioning

Some DBMSs allow multi-level splitting, such as range by month followed by hash by tenant within each month. This can combine time pruning with load spreading inside each interval.

In return, physical partition counts grow as the product of groups at each level. Use it only when workload and operations truly demand it; extra levels do not automatically bring gains.

## 4. Choosing a Partition Key by Workload

The partition key determines where rows live and which partitions the optimizer can prune. Picking the wrong key can force nearly every query to touch all partitions.

Evaluate these factors:

- **Common predicates:** do queries routinely filter on this key with equality or range conditions?
- **Selectivity:** how much data and how many partitions does a typical predicate retain?
- **Distribution:** are values uniform or heavily skewed? Does one tenant, date, or group generate most rows?
- **Write pattern:** do new rows primarily hit one partition or spread across many partitions?
- **Lifecycle:** can partitions be archived or dropped by time or business grouping?
- **Keys and constraints:** do `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, and join queries align with the partition key?
- **Growth:** how many partitions will exist after several years and how well does the DBMS handle that count?

For example, if most reporting queries filter by `created_at` and data is retained by month, time-based range partitioning fits. If online requests primarily look up orders by `tenant_id` without a time condition, monthly partitioning will not let those queries skip partitions.

Do not pick a partition key merely because a column has many distinct values. The key must align with query and operational patterns. A high-cardinality column absent from common predicates will not assist pruning.

## 5. Partition Pruning Is the Primary Mechanism to Verify

Partition pruning is the DBMS eliminating partitions that cannot hold rows satisfying query predicates. When pruning works, queries read a slice of data instead of all partitions.

Suppose a table is range-partitioned by `created_at`. The query:

```sql
SELECT order_id, customer_id, total_amount
FROM orders
WHERE created_at >= TIMESTAMP '2026-03-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-04-01 00:00:00';
```

may only need to access the March 2026 partition. Using a half-open interval `[start, end)` avoids ambiguity at month boundaries and matches common partition bounds.

In contrast, the next query omits any predicate on the partition key:

```sql
SELECT order_id, customer_id
FROM orders
WHERE customer_id = 4201;
```

The optimizer may have to inspect many or all partitions to locate the customer's orders, even if every partition indexes `customer_id`. Indexes reduce work inside each partition, yet cannot eliminate checking each partition without information enabling pruning.

### Predicates Must Be Compatible with the Partition Key

The following conditions can impede pruning or depend on optimizer rewrite capabilities:

- Wrapping the partition key in functions or incompatible casts.
- Comparing mismatched data types, forcing implicit conversion.
- Using complex expressions from which the optimizer cannot infer bounds.
- Querying through views or functions that obscure predicates, depending on inlining and optimization.

Favor direct predicates on the partition key with matching data types. For instance, if `created_at` is a timestamp, pass timestamp parameters rather than converting the column to a string in `WHERE`.

```sql
-- Direct predicate on the partition key
WHERE created_at >= ?
  AND created_at < ?;

-- Expression on column may impede pruning or index access
WHERE DATE(created_at) = ?;
```

Not every function necessarily blocks pruning; some DBMSs can infer ranges or support specific expressions. Confirm via plans on your actual engine version.

### Static and Runtime Pruning

Some DBMSs determine partitions to read at plan time (static pruning). In other cases, parameter values are only known during execution, pruning partitions at runtime.

With prepared statements, parameterized queries, or nested loops, verify whether pruning happens at execution time. A generic plan may list many partitions yet access only a subset at runtime; inspect the actual plan and actual partition accesses.

## 6. Monthly Range Partitioning Example in PostgreSQL

The following example illustrates an orders table split by month. For simplicity, the primary key includes both the partition key and ID because PostgreSQL requires unique constraints on partitioned tables to include all partition key columns.

```sql
CREATE TABLE orders (
    created_at TIMESTAMPTZ NOT NULL,
    order_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    status VARCHAR(16) NOT NULL,
    total_amount NUMERIC(19, 2) NOT NULL,
    PRIMARY KEY (created_at, order_id)
) PARTITION BY RANGE (created_at);

CREATE TABLE orders_2026_03
    PARTITION OF orders
    FOR VALUES FROM ('2026-03-01 00:00:00+00')
             TO   ('2026-04-01 00:00:00+00');

CREATE TABLE orders_2026_04
    PARTITION OF orders
    FOR VALUES FROM ('2026-04-01 00:00:00+00')
             TO   ('2026-05-01 00:00:00+00');
```

Monthly query:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, customer_id, total_amount
FROM orders
WHERE created_at >= TIMESTAMPTZ '2026-03-01 00:00:00+00'
  AND created_at <  TIMESTAMPTZ '2026-04-01 00:00:00+00'
  AND customer_id = 4201;
```

In the plan, verify only the March partition is accessed or other partitions are eliminated. If needed, create an appropriate index on the parent table to provision matching indexes on partitions:

```sql
CREATE INDEX ix_orders_customer_created
    ON orders (customer_id, created_at DESC);
```

The index locates customer orders within the chosen partition; partition pruning skips irrelevant months. The two mechanisms complement each other.

This example assumes partitions already exist for every time range holding data. Schedule future partition creation and decide how to handle late-arriving or out-of-range rows. A default partition can hold rows not matching existing partitions in PostgreSQL, though it requires monitoring and cleanup so unexpected data does not accumulate.

## 7. Partitioning Does Not Replace Indexes

Partitioning and indexing answer two distinct questions:

- Partitioning determines which data segments need inspection.
- Indexing determines how to find rows inside those segments.

For example, a table has 60 monthly partitions. A query looking up one order in one month prunes down to a single partition, yet if that partition holds 50 million rows without a suitable index, the DBMS must still scan most of those 50 million rows.

Conversely, an index on each partition locates keys quickly, yet a query lacking a partition key predicate may have to probe indexes across all 60 partitions. Opening and coordinating many index scans can cost more than probing a single index on an unpartitioned table.

When designing, specify all of:

- Partition key and predicates for pruning.
- Local indexes inside each partition to locate rows.
- Composite indexes aligned with `WHERE`, `JOIN`, and `ORDER BY`.
- Covered columns and index size overhead.
- Impact on `INSERT`, `UPDATE`, `DELETE`, and maintenance.

Local/global index concepts differ across DBMSs. Some products create matching indexes per partition; some support global indexes or nonaligned indexes. Verify platform capabilities rather than assuming every index shares the same scope.

## 8. Lifecycle Management and Maintenance Benefits

A major advantage of partitioning is managing data in groups with clear lifecycles.

For example, a system keeps 24 months of logs with one partition per month. When the oldest month expires, operators can detach, archive, or drop the partition instead of running `DELETE` across millions of rows.

Dropping a partition typically avoids massive row-level deletes and logs, yet still involves metadata, locks, catalog updates, indexes, and replication costs depending on the DBMS. Comply with backup, foreign key, audit, and retention policies before deleting data.

Partitioning can also assist:

- Rebuilding or maintaining indexes per partition.
- Batch-loading data into a standalone partition and attaching or switching it per DBMS mechanisms.
- Archiving older partitions onto slower storage.
- Tracking growth and storage usage by time or business unit.
- Running maintenance tasks on a subset of data rather than the entire table.

These are operational and lifecycle benefits. They remain valuable even when individual queries do not speed up dramatically.

## 9. Costs and Limitations of Partitioning

Partitioning adds structural and administrative work:

- Many partitions increase metadata, object counts, planning costs, and monitoring complexity.
- Each partition may need separate indexes, statistics, vacuum/analyze, or maintenance per DBMS.
- Queries without the partition key may have to inspect many partitions.
- Undersized partitions create too many objects; oversized partitions fail to provide fine-grained pruning.
- A skewed partition key can produce one hot or disproportionately huge partition.
- Changing the partition key or repartitioning may require moving data and rebuilding indexes.
- `UNIQUE`, `FOREIGN KEY`, and global index capabilities carry product-specific restrictions.

Partition pruning shrinks the number of segments accessed, yet does not eliminate the cost of aggregating results across multiple partitions. A full-history aggregation query may still read every partition while incurring coordination overhead.

Do not create one partition per day or per customer if counts will reach tens of thousands or millions without checking DBMS limits and costs. Choose partition size based on retention duration, data growth rate, index size, and query windows.

## 10. Skewed Data and Hot Partitions

Hash partitioning generally distributes evenly when hash functions and keys fit, yet does not guarantee uniform workload. Certain tenants or accounts may generate vastly more queries than others.

Time-based range partitioning can also create a write hotspot: all new rows enter the current partition. Under very high write concurrency, the newest partition absorbs far more pressure than older ones.

Measure:

- Row counts and storage sizes per partition.
- `INSERT`/`UPDATE` rates per partition.
- Requests, CPU, I/O, and lock waits per partition or key.
- Share of queries touching one partition vs. multiple partitions.
- Gap between the largest tenant and the median tenant.

If partitions skew, revisit the partition key, bucket count, subpartitioning, or distribution approach. Do not add new partitions merely because one partition is large if queries and resources are unaffected.

## 11. Partition-Wise Joins and Aggregations

Some DBMSs can execute `JOIN` or `GROUP BY` per corresponding partition pair instead of combining full datasets from both tables. This is commonly called partition-wise join or partition-wise aggregation.

For instance, `orders` and `order_items` are both partitioned by `created_at` with matching boundaries. When joining over a time range, the DBMS can join the March partition of `orders` with the March partition of `order_items` and then merge results.

Potential benefits include:

- Smaller intermediate datasets at each step.
- Increased per-partition parallelism.
- Less data exchange across segments in certain architectures.
- Leveraging pruning on both tables.

Eligibility depends on the DBMS: partition keys, partitioning strategies, boundaries, `JOIN` predicates, and optimizer settings may all need to align. If two tables are partitioned differently or predicates do not align, the system may still redistribute, repartition, sort, or hash data.

Do not partition two tables identically merely hoping the optimizer picks partition-wise joins automatically. Inspect execution plans and measure intermediate data volume, workers, CPU, memory, and I/O.

## 12. Distinguishing Partition Pruning from Shard Routing

Both partition pruning and shard routing eliminate unnecessary targets, yet operate at different layers.

- With partitioning, the DBMS optimizer or partition manager uses predicates on the partition key to choose partitions to read.
- With sharding, the routing layer uses the shard key to route queries to one or more nodes. Without the shard key, the system may broadcast/fan out to many shards.

For example, an orders system sharded by `tenant_id` can route `WHERE tenant_id = 42` to a single shard. A daily reporting query lacking a tenant may hit every shard, read data on each node, and merge results.

Within a shard, `orders` can still be partitioned by `created_at`. Two selection layers then apply:

1. Shard routing picks the node based on tenant.
2. Partition pruning inside the node picks the time range to read.

Two-tier designs can work well while raising complexity: shard keys, partition keys, tenant distributions, data balance, and cross-node compatibility must all be managed.

## 13. When Is Sharding Needed Instead of Partitioning Alone?

Partitioning helps manage large tables and reduce reads, yet if a single server's CPU, RAM, IOPS, or disk capacity nears saturation, splitting tables into partitions on that same machine does not create new hardware capacity.

Sharding is worth considering when:

- Data size exceeds reasonable storage or backup/restore limits of a single node.
- Read or write throughput exceeds a single server's CPU, RAM, or I/O capacity even after optimizing queries and schemas.
- Tenants or data domains must be placed onto independent clusters.
- Load or fault isolation is required across customer groups.
- A stable shard key can be defined to route most queries without fan-out.

Sharding introduces new costs:

- Queries lacking the shard key must fan out and merge results.
- Cross-shard `JOIN`s may require network transfers or application-level stitching.
- Multi-shard transactions require coordinators, sagas, or specialized consistency mechanisms.
- Global unique constraints and cross-shard foreign keys may not be supported directly.
- Adding shards or changing the shard key can require data migration and rebalancing.
- Backups, restores, failover, schema migrations, and observability span multiple nodes.

Thus, sharding is not an automatic next step after partitioning. First identify which resource limit is actually bottlenecked and whether tuning access paths, queries, indexes, retention, or vertical scaling resolves it.

## 14. Designing Benchmarks to Verify Partitioning

To prove partitioning helps, compare against an unpartitioned baseline or current structure using the same dataset and workload.

### Preparing Two Configurations

- **Baseline:** current table or schema, identical row count and data distribution.
- **Partitioned:** partitioned layout, indexes, and statistics tuned for the target workload.

Keep consistent:

- DBMS version and server configuration.
- Total row count, data size, and value distribution.
- Functionally equivalent indexes.
- Query parameters and query-mix proportions.
- Arrival rate, concurrency level, and measurement duration.
- Cache state, warm-up, and background tasks.

If comparing two structures with differing indexes, document those differences explicitly. When measuring partition pruning benefits alone, keep indexes equivalent where possible.

### Workload to Cover

Do not test only one query containing the partition key. Include:

1. Queries filtering a single partition.
2. Time-range queries spanning two or more partitions.
3. Queries without the partition key.
4. Full-history aggregation queries.
5. `JOIN` queries against other tables.
6. `INSERT`s into the current partition plus late-arriving data.
7. `UPDATE`/`DELETE` on rows in both older and current partitions.
8. Maintenance tasks such as analyze, vacuum, archival, or partition drops if part of real operations.

Queries lacking a partition key predicate are especially revealing: they expose multi-partition overhead and pruning boundaries.

## 15. Before-and-After Metrics to Collect

| Group | Metrics | Questions to Answer |
| --- | --- | --- |
| Latency | p50, p95, p99, planning time, execution time | Are queries genuinely faster or did only one percentile shift? |
| Throughput | Requests/s, transactions/s, rows/s | Does the system process more total work? |
| Pruning | Partitions considered, pruned, and actually accessed | Do predicates eliminate irrelevant segments? |
| I/O | Logical reads, physical reads, bytes, read/write latency | Did pages and bytes read decrease? |
| CPU and memory | CPU time, memory, sort/hash spills, cache hits | How did processing cost and intermediate data change? |
| Indexes | Size, scan/seek counts, cache footprint | Are per-partition indexes oversized or duplicated excessively? |
| Writes | Insert/update throughput, WAL/log bytes, lock waits | Did partitioning slow down or overheat the write path? |
| Operations | Time to create, attach/detach, archive, drop, analyze | Is lifecycle management simpler and predictable? |
| Balance | Size and load per partition | Are there hot partitions or data skew? |

Never conclude from cache hit ratio alone. A high hit ratio can accompany enormous logical reads; inspect actual pages and bytes read.

## 16. Reading Execution Plans to Confirm Pruning

Execution plans must answer three questions:

1. Did the DBMS recognize the partition key in the predicates?
2. How many partitions were pruned and how many were actually accessed?
3. Inside the selected partitions, is the access path efficient?

### PostgreSQL

Use `EXPLAIN (ANALYZE, BUFFERS)` to view actual plans and metrics:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, total_amount
FROM orders
WHERE created_at >= TIMESTAMPTZ '2026-03-01 00:00:00+00'
  AND created_at <  TIMESTAMPTZ '2026-04-01 00:00:00+00'
  AND customer_id = 4201;
```

Inspect partition names appearing in the plan, `Subplans Removed` lines if present, `loops`, actual rows, and buffer hits/reads. For runtime pruning, eliminated partitions may appear differently depending on plan and version.

### SQL Server

In the actual execution plan, inspect scan/seek operators on the partitioned table, accessed partition IDs or partition range properties, actual rows, and logical reads. Add `SET STATISTICS IO, TIME ON` for I/O and timing figures.

### MySQL

For partitioned tables, `EXPLAIN` can display selected partitions in the `partitions` column. Compare that list against the partitions truly needed by the predicate. Use `EXPLAIN ANALYZE` on supported versions to inspect actual rows and timings.

Plan syntax and detail vary across DBMSs. Do not compare operator names directly across products; compare partition counts, row counts, page counts, and durations.

## 17. Interpreting Benchmark Results

Illustrative example for a single-month orders query:

| Metric | Unpartitioned Table | Monthly Partitioned Table |
| --- | ---: | ---: |
| Total rows | 120 million | 120 million |
| Data scope examined | Full table | 1 monthly partition |
| Logical reads | 180,000 | 14,000 |
| p95 latency | 1,250 ms | 210 ms |
| Planning time | 4 ms | 7 ms |

Figures are illustrative. Partitioning can sharply cut page reads while increasing planning time due to managing multiple partitions. If the workload mostly queries single months, net gains may be clear; if most queries scan full history, results may differ.

Do not judge solely by one query's percentage improvement. Weight impact by workload share: a query dropping from 1 second to 200 ms that represents 0.1% of requests may matter less overall than a frequent query dropping from 30 ms to 20 ms.

Also evaluate throughput under concurrent queries. A design with low single-threaded latency that increases planning CPU, locks, or I/O under high concurrency may not be a win.

## 18. Cases Where Partitioning Brings No Benefit

- The table is still small and queries already read very few pages.
- Queries rarely filter on the partition key and must examine most partitions.
- The partition key does not match common filter patterns.
- Partitions are too small, partition count is too large, and management overhead exceeds gains.
- A hot partition holds most data or absorbs nearly all writes.
- Per-partition indexes duplicate heavily, inflating storage and write amplification.
- Aggregation queries must scan full history and cannot prune.
- The optimizer misestimates due to missing statistics or skewed distributions.
- Predicates wrap the partition key in expressions that prevent expected pruning.

In these cases, better indexing, SQL rewrites, statistics updates, narrower projections, or retention adjustments may be more effective.

## 19. Decision Process: Partitioning vs. Sharding

1. **Measure current limits.** Determine whether the bottleneck is page reads, CPU, RAM, IOPS, disk capacity, locks, or write throughput.
2. **Analyze workload.** Identify common predicates, share of queries containing the partition key, query ranges, and data lifecycle.
3. **Test partitioning on representative data.** Choose key, partition count, and indexes; verify pruning and planning cost.
4. **Assess operational benefits.** Measure archival, retention, index maintenance, and partition lifecycle operations.
5. **Check server resources.** If pruning reduces I/O yet CPU/RAM still hit limits, partitioning does not expand server capacity.
6. **Evaluate sharding feasibility.** Determine whether a shard key can route most requests and avoid fan-out.
7. **Model distributed costs.** Account for cross-shard `JOIN`s, multi-shard transactions, uniqueness, rebalancing, replication, and node failures.
8. **Compare total operational cost.** Include latency, throughput, infrastructure, application development, backup/restore, and incident recovery.
9. **Roll out in phases.** Pilot with one dataset or tenant group, verify routing and rollback capability before scaling out.
10. **Monitor continuously.** Track skew, partition growth, shard balance, query fan-out, and plan regressions.

## 20. Common Mistakes

- **Assuming partitioning automatically speeds up queries.** Without pruning or reduced reads, gains can be tiny.
- **Confusing partitioning with sharding.** Multiple partitions on one server add no CPU, RAM, or IOPS.
- **Picking a partition key by cardinality while ignoring predicates.** A high-cardinality column rarely appearing in `WHERE` fails to prune.
- **Failing to test queries lacking the partition key.** Queries may have to inspect every partition.
- **Creating too many partitions.** Planning, metadata, indexes, and maintenance can get expensive.
- **Forgetting to pre-create future partitions.** New data can fail writes or spill into the default partition.
- **Indexing every partition without checking total footprint.** Many local indexes consume cache and increase write amplification.
- **Ignoring skewed data.** One hot tenant or time window can create a local bottleneck.
- **Benchmarking read queries only.** `INSERT`, `UPDATE`, `DELETE`, maintenance, and retention are also impacted.
- **Adopting sharding prematurely.** Cross-shard queries, distributed transactions, and rebalancing can outweigh scaling benefits.

## 21. Pre-Deployment Checklist

- [ ] Clearly identified the problem to solve: access paths, storage capacity, retention, or hardware limits.
- [ ] Partition key appears in predicates of most target queries.
- [ ] Range/list/hash strategy matches data distribution and lifecycle.
- [ ] Projected partition sizes and counts calculated across multiple years.
- [ ] Plans exist for pre-creating new partitions and handling out-of-range data.
- [ ] Execution plans confirm partition pruning works.
- [ ] Per-partition indexes support `WHERE`, `JOIN`, and `ORDER BY`.
- [ ] Tested queries lacking the partition key and full-history scans.
- [ ] Measured planning time, p95/p99, throughput, logical/physical reads, and CPU.
- [ ] Checked partition skew, hot partitions, and write throughput.
- [ ] Evaluated retention, archival, detach/drop, and backup/restore.
- [ ] If sharding, defined shard key, routing, fan-out, and distributed transaction costs.
- [ ] Ran before/after benchmarks on identical representative data and workload.
- [ ] Post-deployment monitoring and rollback plans are ready.

## Conclusion

Partitioning organizes large tables into segments that can be accessed and managed independently. Query gains primarily come from partition pruning, when filter predicates let the DBMS skip irrelevant regions; inside each partition, suitable indexes and statistics remain essential. Verify using execution plans, actually accessed partition counts, logical/physical reads, planning time, latency, and throughput on a representative workload. Partitioning within one DBMS is not sharding: sharding distributes data across multiple nodes and scales hardware capacity while adding routing, fan-out, distributed transaction, and rebalancing costs. Choose the solution based on measured bottlenecks rather than table size alone.
