# Planning and Management Overhead with Too Many Partitions

Data partitioning divides a large logical table into smaller physical segments according to a key such as time, customer, or region. When a query has predicates matching the partition key, the DBMS can eliminate irrelevant partitions (partition pruning), reducing the volume of data read and simplifying data lifecycle management. However, each partition is also an object requiring query planning, metadata management, statistics, indexes, and maintenance. If split too finely, a high partition count can drive up planning time, memory usage, DDL cost, and operational work.

This lesson belongs to the **Data Partitioning** chapter of the **DATABASE_PERFORMANCE** module. The **DATABASE_PERFORMANCE** module teaches a methodology for database performance optimization grounded in load measurements, execution plans, statistics, and data access mechanisms; topics include index design, SQL improvement, identifying transaction contention, I/O and memory bottlenecks, and verifying results after tuning. Consequently, partitioning design must balance pruning and data management benefits against planning, execution, maintenance, and operational costs across the entire workload.

## 1. What Problems Does Partitioning Solve?

Partitioning lets you divide a large table into parts according to a defined rule. Applications continue querying the logical table as a single table, while the DBMS selects relevant partitions whenever it can prove the query predicates only require a subset of data.

Common goals:

- **Partition pruning:** skipping partitions that cannot contain matching rows.
- **Lifecycle management:** deleting or archiving old data by detaching/dropping a partition instead of deleting millions of individual rows, provided the DBMS supports appropriate operations.
- **Scoping maintenance:** running index rebuilds, vacuum, analyze, backups, or data tasks per segment.
- **Data distribution:** organizing data by time, tenant, region, or key ranges to support storage and access architectures.
- **Increased parallelism:** some DBMSs can process independent partitions in parallel under suitable plans.

Partitioning does not automatically make queries faster. If a query does not filter on the partition key, the DBMS may have to access many or all partitions. In that case, the query pays the extra cost of managing many objects without receiving corresponding pruning benefits.

## 2. Why Do Too Many Partitions Increase Overhead?

Each partition typically carries its own metadata, constraints, statistics, indexes, and management state. As the partition count rises, both the DBMS and the operations team must handle more objects.

Key cost categories include:

1. **Query planning:** the optimizer must examine the partition structure, determine potentially relevant partitions, and build plans for the remaining ones.
2. **Metadata and memory:** metadata caches, relation descriptors, constraint info, indexes, and statistics consume memory and management effort.
3. **Execution initialization:** the executor may need to open, initialize, or track many partition objects, even if some are subsequently pruned at runtime.
4. **Locking and concurrency:** queries or DDL operations may interact with more relation objects, expanding lock management scope or metadata contention depending on the DBMS.
5. **Statistics and optimization:** collecting, storing, and utilizing statistics for many partitions increases administrative work; statistics on overly tiny partitions can also be poorly representative.
6. **Index maintenance:** each partition may have its own indexes or indexes managed via the parent table, multiplying the number of index objects.
7. **Operations and deployment:** creating, attaching, detaching, archiving, backing up, restoring, auditing permissions, and monitoring become more complex.

Overhead does not scale by a single universal formula across all DBMSs. Partition count, accessed partition count, partition key type, generic/custom plans, index layout, engine version, and workload characteristics all play a role.

## 3. Distinguishing Existing Partitions from Accessed Partitions

These figures have different meanings:

- **Total partition count:** all partitions defined on the table.
- **Candidate partitions:** partitions the optimizer must inspect based on information available at planning time.
- **Retained partitions:** partitions not pruned after applying predicates during planning or execution initialization.
- **Actually read partitions:** partitions whose scan operators actually execute and read data in a specific run.

A table with thousands of partitions where a query touches only a few can still incur noticeable planning cost if the DBMS must inspect extensive metadata. Conversely, a table with few partitions where a query reads all of them can consume heavy I/O and CPU despite low planning cost.

Therefore, do not merely count partitions. Measure planning time, execution time, pruned partitions, accessed partitions, and actual data read separately.

## 4. Partition Pruning and Execution Stages

Partition pruning is the process of eliminating partitions that cannot contain results given the query predicates. Depending on the DBMS, pruning can occur at multiple stages.

### 4.1. Plan-Time Pruning

When partition key values are known during optimization, the optimizer can identify relevant partitions before execution. For example, a monthly-partitioned table queried over a time range wholly within October can eliminate other monthly partitions.

```sql
SELECT event_id, created_at
FROM events
WHERE created_at >= TIMESTAMP '2026-10-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-11-01 00:00:00';
```

The half-open interval `[start of month, start of next month)` clearly defines the boundaries. If the partition key is `created_at`, the DBMS can pinpoint which monthly partitions require inspection.

### 4.2. Execution-Time Pruning

With parameterized queries or prepared statements, concrete values may only be known when the statement executes. Some DBMSs can defer pruning to executor initialization or during execution.

Example:

```sql
SELECT event_id, created_at
FROM events
WHERE created_at >= :from_time
  AND created_at < :to_time;
```

If the plan is generated before `:from_time` and `:to_time` are known, the optimizer may keep a generic plan. A DBMS supporting runtime pruning can still eliminate unneeded partitions once parameters arrive. This capability and how it appears in execution plans vary by product and version.

### 4.3. Pruning During Execution

Some plans have predicates depending on values produced by an outer operator, such as a nested loop where the partition key comes from an input row. The DBMS can change the set of accessed partitions per outer value. This can help, yet also increases partition initialization or check overhead if the outer input contains very many distinct values.

### 4.4. Conditions That Reduce Pruning Effectiveness

Factors that commonly degrade pruning include:

- Absence of predicates on the partition key.
- Predicates the optimizer cannot prove compatible with partition bounds.
- Wrapping the partition column in functions or incompatible casts.
- Expressions or conversions that prevent the DBMS from inferring a value range.
- Queries requesting a broad range that genuinely spans many partitions.
- Generic plans or parameterization mechanisms that do not leverage required info at plan time, depending on the product.

Inspect execution plans to verify pruning actually happens. Partitioning a table does not mean every query automatically benefits.

## 5. Planning Cost vs. Execution Cost

Query response time can consist of several components: parse/compile, planning, executor startup, data reads, operator processing, lock/I/O waits, and result transmission. In some applications, planning time is tiny; for short queries invoked thousands of times per second on a table with very many partitions, planning cost can take a significant share.

Distinguish:

- **Planning time:** time spent by the optimizer generating the plan.
- **Execution time:** time spent executing plan operators as measured by the DBMS.
- **Application latency:** latency observed by the application, including connection checkout, queuing, network, serialization, and steps outside the DB.

If planning time rises while execution time barely changes, optimizing scans or adding I/O will not fix the real bottleneck. Examine how much partition metadata the planner processes, pruning behavior, and query frequency. If execution time is high due to accessing many partitions, revisit predicates, partition keys, indexes, and data scope.

### 5.1. Repeated Overhead on Short Queries

A query reading a single row can have negligible execution time. Yet if that statement is re-planned continuously, cumulative planning CPU across the system can become substantial.

Hypothetical example:

- Average planning time: 4 ms.
- Average execution time: 1 ms.
- Frequency: 500 calls/second.

If re-planned every time, cumulative planning CPU can exceed execution work. This is an illustrative example, not an exact prediction of CPU or throughput; measure in practice and verify whether the DBMS reuses prepared plans.

### 5.2. Prepared Statements and Generic Plans

Prepared statements can reduce parse/plan cost by reusing plans. However, a generic plan is not always optimal for every parameter value. With partitioning, parameterization can affect plan-time pruning; runtime pruning can compensate in engines that support it.

When evaluating, test:

- Parameter values falling inside one partition.
- Parameter ranges crossing boundaries of two or more partitions.
- Common and rare parameter values.
- Reused prepared statements vs. queries executed directly with literals.
- Custom vs. generic plans if the DBMS exposes observation or control over them.

Do not disable plan caching or force recompilation just to improve pruning without measuring compilation overhead and workload impact.

## 6. Too Many Partitions Increase Management Overhead

Beyond the planner, each partition creates concrete administrative work.

### 6.1. Metadata and Catalogs

Each partition can require entries for schema, constraints, indexes, permissions, storage, statistics, and parent-table relationships. As counts grow, metadata reads, object caching, and catalog management get heavier. Some administrative tools must also enumerate and inspect every partition, slowing seemingly routine tasks.

### 6.2. Per-Partition Indexes

In many DBMSs, indexes on a partitioned table are implemented as corresponding indexes on child partitions or follow distinct local/global index mechanisms. As partition count grows, the number of index objects and index management tasks grows accordingly.

DBMS behaviors differ:

- PostgreSQL supports partitioned indexes on the parent table, with corresponding child indexes on partitions.
- Oracle distinguishes local and global indexes; partition maintenance operations can affect global index validity depending on operations and options.
- SQL Server supports partitioned tables/indexes and partition alignment; index configuration affects efficient partition switching.
- MySQL partitioning imposes engine-, key-, and index-specific rules and limits.

Never apply one DBMS's index management rules to another. Verify how indexes are created, updated, rebuilt, attached/detached, and recovered on your specific version.

### 6.3. Statistics and Data Analysis

The optimizer relies on statistics to estimate row counts. When partitions are too small, each segment holds few rows and histograms may fail to represent data distribution accurately. When data skews heavily across partitions, global statistics and per-partition statistics can tell different stories.

For example, with monthly partitions: the current month has many rows with `status = 'PENDING'`, whereas older months have almost none. A query reading only the current month needs statistics reflecting local distribution. If the DBMS relies solely on global or stale statistics, cardinality estimates can be wrong.

Track analyze timestamps, sample sizes, statistics freshness, per-partition distributions, and divergence between estimated and actual rows. Updating statistics across hundreds or thousands of partitions is also an operational task to budget for.

### 6.4. Vacuum, Cleanup, and Background Tasks

In MVCC databases, each partition may require separate vacuuming or cleanup. Many active partitions can generate numerous maintenance tasks and metadata tracking overhead. Even a small partition with high update rates still requires maintenance; old read-only partitions may call for different policies.

Classify partitions by lifecycle state: actively written, active, read-only, archived. Autovacuum, analyze, backup, compression, and retention policies should reflect that state rather than applying identical settings everywhere if the DBMS allows tuning per partition.

### 6.5. DDL and Partition Lifecycle

Creating, attaching, detaching, splitting, merging, dropping, or archiving partitions can affect metadata, locks, and indexes. With too many partitions, scheduling new partition creation, detecting missing partitions, syncing permissions, aligning constraints, and tracking indexes becomes a lengthy pipeline.

In particular, creating tiny partitions per day/hour or per tenant can make object counts grow faster than expected. Estimate partition counts across the entire retention window, not just currently active partitions.

## 7. Choosing Partition Granularity

Granularity is the logical size of each partition—such as daily, weekly, monthly, quarterly, or by ID range. Fine granularity makes retention and pruning more precise, but increases partition count. Coarse granularity lowers object counts, though queries may read broader data ranges.

Example for 5 years of retained data:

| Granularity | Approximate Time Partitions | Characteristics |
|---|---:|---|
| Daily | 1,826 | Very granular; many objects and creation/maintenance actions |
| Weekly | 261 | Fewer partitions; daily retention and queries may touch broader spans |
| Monthly | 60 | Easy to manage; narrow daily queries still read the containing monthly partition |
| Quarterly | 20 | Low count; monthly/daily queries may scan most of a quarter |

These figures are approximations excluding default partitions, future partitions, subpartitions, or external archival parts. Account for retention duration, tenant count, regions, and subpartitioning strategies.

### 7.1. Choosing by Query Distribution

If most queries fetch one month of data, monthly partitioning may fit. If the system routinely deletes data daily and single-day queries handle huge volumes, daily partitioning may be worth testing. If writes arrive roughly chronologically and queries read wide ranges, monthly or weekly partitions can balance object counts and pruning.

Do not pick partition granularity solely from table size. Examine:

- Share of queries filtering on the partition key.
- Width of common query windows.
- Deletion/retention cadence and archival requirements.
- Row count and size per partition.
- Ratio of new writes to historical reads.
- Average and p95/p99 partitions accessed per query.
- Costs of creation, attach/detach, and backup.

### 7.2. Avoid Partitioning on Individual High-Cardinality Values

Partitioning by `customer_id` across millions of customers can create an enormous number of partitions if each customer gets its own partition. Usually, hash partitioning with a bounded bucket count or another suitable strategy works better when the goal is data distribution. However, hash partitioning may not support time-based retention cleanly.

Multi-dimensional subpartitioning multiplies partition counts by the product of each dimension. For instance, 60 months times 32 hash buckets yields 1,920 leaf partitions. Always calculate total leaf partitions and corresponding index objects before designing multi-level layouts.

## 8. Example: Estimating Partition and Object Counts

Suppose an events table retains 3 years of data, partitioned by month, with 8 hash subpartitions by tenant bucket per month.

Approximate leaf partitions:

```text
36 months × 8 buckets = 288 leaf partitions
```

If each leaf partition has 4 indexes, there may be roughly:

```text
288 × 4 = 1,152 partition-level index objects
```

This is only a scale estimate; DBMSs represent parent/child indexes and metadata differently. Beyond the 288 active partitions, you may also need future partitions, a default partition, staging tables, or late-arriving data partitions.

Changing from 8 to 64 buckets raises leaf partitions to 2,304 and child indexes under the same assumption to 9,216. Finer splitting may distribute data more evenly while sharply increasing managed object counts. Prove that gains in parallelism, contention, or storage distribution outweigh that overhead.

## 9. Choosing Partition Keys and Predicates for Effective Pruning

The partition key should relate directly to frequent query filters and the data lifecycle. For event data, `created_at` typically fits if queries and retention are time-based. For tenant data, `tenant_id` can help if queries always filter by tenant, though tenant counts and skew must be weighed.

Principles:

- Pick a stable column with clear semantics used in frequent predicates.
- Use data types and query expressions compatible with partition bounds.
- Avoid wrapping the partition key in functions if the DBMS cannot infer ranges.
- For range partitioning, define start/end bounds and timezones clearly.
- For hash partitioning, pick bucket counts matching distribution needs and object limits.
- Ensure applications supply the partition predicate whenever possible.

Example preferring half-open intervals:

```sql
WHERE created_at >= :start_time
  AND created_at < :end_time
```

Instead of:

```sql
WHERE DATE(created_at) = :event_date
```

The first form usually matches range bounds and B-tree indexes more easily. If filtering by calendar day in a business timezone is required, compute `start_time` and `end_time` in the proper timezone at the application layer or use a DBMS-supported expression, then verify pruning.

## 10. Subpartitioning: When Is It Beneficial vs. Excessive?

Subpartitioning splits each top-level partition into smaller parts, such as range by month then hash by tenant. It can distribute data within each month, aid parallelism, or ease contention in some architectures.

However, leaf partition count equals the product of levels. With 120 months split into 16 hash buckets, the system has 1,920 leaf partitions. Splitting further by region into 8 parts raises leaf partitions to 15,360.

Before adopting subpartitioning, verify:

- What problem remains unsolved by single-level partitioning?
- Do queries actually filter on both keys?
- Is data distribution or independent management genuinely needed along the second dimension?
- How many leaf partitions and index objects will exist after several years?
- Does the DBMS support pruning across all levels and runtime pruning as expected?
- Can backup, restore, monitoring, and migration tools handle that scale?

If the second dimension helps only a handful of queries, a composite index or architectural sharding may fit far better than creating thousands of extra partitions.

## 11. Tracking Partitioning Overhead with Metrics

There is no single maximum partition count safe for every DBMS. Track trends and the impact of partition counts on planning, execution, and maintenance.

### 11.1. Query Metrics

| Metric | Meaning |
|---|---|
| Planning time | Time spent generating the plan before execution |
| Execution time | Time spent running plan operators |
| Application latency | End-to-end latency observed by the application, including outside the DB |
| Partitions pruned | Number of partitions eliminated from the query |
| Partitions scanned/accessed | Number of partitions actually opened or read |
| Rows estimated/actual | Cardinality accuracy at each partition/operator |
| Logical/physical reads | Pages read from cache vs. storage per DBMS |
| Planning CPU/memory | Resources consumed during planning if measurable |
| Lock/wait time | Waits on metadata, relation locks, I/O, or other resources |

Monitor both averages and high percentiles. Queries touching a single partition may stay fast while multi-partition rollups incur high planning or execution time. Grouping by query pattern reveals which workloads feel the impact.

### 11.2. Management and Maintenance Metrics

- Total partitions, active partitions, and empty partitions.
- Populated partition count and min/avg/max sizes.
- Index object counts and index sizes per partition.
- Time to create, attach/detach/drop partitions and lock wait durations.
- Analyze/vacuum/rebuild durations and maintenance error counts.
- Frequency of missing partitions or data falling into the default partition.
- Backup, restore, archive, and integrity verification durations.
- Metadata/catalog growth and object cache usage if exposed by the DBMS.

### 11.3. Measuring Before and After Changing Granularity

If tightening granularity from monthly to daily, do not measure single-day queries alone. Measure:

1. Single-day and multi-day range queries.
2. Queries without a partition key predicate.
3. Prepared statements with representative parameters.
4. Aggregation queries spanning the entire retention period.
5. Insert/update operations and concurrent write queries.
6. Planning time, execution time, and maintenance tasks.

Keep datasets, statistics, configuration, and load consistent. If anything cannot remain constant, document differences to avoid misattributing effects to partition count.

## 12. Reading Execution Plans with Many Partitions

Execution plans must show how the partitioned table is processed. Operator names and formatting vary by DBMS, so look for:

- List of retained or pruned partitions.
- Whether pruning occurred at planning or execution time.
- Number of partition scans and rows read per partition.
- Whether many empty or irrelevant partitions are scanned.
- Whether appropriate index seeks/scans occur inside each partition.
- Whether sorts/hashes/aggregates repeat per partition before final merging.
- Whether parallel append, partition-wise join, or partition-wise aggregate is used if supported.
- Whether estimated rows reflect differing distributions across partitions.

In PostgreSQL, `EXPLAIN (ANALYZE, BUFFERS)` can report planning/execution times, buffer stats, and pruning details depending on version and plan. Run it in an appropriate environment since `ANALYZE` executes the statement. In other DBMSs, use their corresponding execution plan and runtime statistics tools.

Illustrative PostgreSQL example:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT event_id
FROM events
WHERE created_at >= TIMESTAMP '2026-10-01 00:00:00'
  AND created_at < TIMESTAMP '2026-11-01 00:00:00';
```

Compare plans when querying one month, multiple months, and the full table. If planning time grows with total partition count while read partitions stay small, investigate planning/metadata overhead. If many partitions are actually read, re-examine query scope and partition key design.

## 13. Strategies to Reduce Overhead When Partition Counts Grow Large

### 13.1. Coarsen Granularity When Partitions Are Too Small

If partitioned daily while queries and retention primarily operate monthly, test merging into weekly or monthly partitions. Object counts drop, though narrow queries may read broader data ranges. Compare pruning, I/O, planning time, and retention costs together.

### 13.2. Combine Partitioning with Appropriate Indexes

Partitioning narrows scope at the partition level; indexes narrow scope inside each partition. The two mechanisms complement each other. For example, querying one tenant within one month can prune by time and then seek by `tenant_id` inside the remaining partition.

Do not create a dedicated partition per tenant if a composite index `(tenant_id, created_at)` inside monthly partitions already satisfies the workload. Measure accessed partitions and data read before adding another partitioning dimension.

### 13.3. Limit Pre-Created Partitions

You do not need to pre-create an unbounded number of future partitions. Automatically pre-create a reasonable horizon, monitor upcoming partitions, and maintain a job to provision more. Still, prevent writes from unexpectedly spilling into a default partition or failing because a new partition does not exist yet.

### 13.4. Automate the Partition Lifecycle

Use controlled schedules for creating, attaching, detaching, archiving, and dropping partitions. Automation should verify:

- The next partition exists before writes reach its interval.
- Bounds do not overlap or leave unintended gaps.
- Required indexes and constraints are in place.
- Permissions, compression, storage tier, and backup policies are set properly.
- Late-arriving data is handled per defined rules.
- Detach/drop operations have lock timeouts and recovery plans.

Automation cuts manual toil, but must be idempotent with logging, alerts, and post-execution verification.

### 13.5. Evaluate Partition-Wise Operations

Some DBMSs can execute joins or aggregations per partition when both sides share compatible partitioning. This can reduce data exchange or leverage parallelism. However, with excessive partitions, plan branches and initialization work also grow. Confirm from execution plans that partition-wise joins/aggregates actually trigger and deliver net benefit over overhead.

## 14. Key Differences Across DBMSs

Partitioning capabilities and practical limits vary considerably. The table below is directional only and does not replace version-specific documentation.

| DBMS | Points to Consider |
|---|---|
| PostgreSQL | Declarative partitioning, plan/runtime pruning, partitioned indexes, statistics, and catalog/relcache overhead; large partition counts can make planning and metadata heavy |
| MySQL | Partition pruning based on partition expressions, partition count limits, and engine/unique-key rules; check version limits and index capabilities on partitioned tables |
| SQL Server | Partition functions/schemes, partition elimination, aligned/nonaligned indexes, statistics, and partition-level maintenance impact |
| Oracle | Range/list/hash/composite partitioning, local/global indexes, partition pruning, partition maintenance operations, and partition/global statistics |

There is no universal "safe" partition count. Operational thresholds depend on version, hardware, query volume, pruning efficiency, index count, opened partitions, and tooling. Use metrics from your real environment or an equivalent benchmark to establish appropriate limits.

## 15. Practical Example: Monthly Events Table

Suppose `events` stores 7 years of events. Common queries include:

- Fetching events for one day or one month.
- Looking up a specific `event_id`.
- Aggregating an entire quarter for reporting.
- Deleting data past the retention window.

An initial design might partition monthly on `created_at` while creating a B-tree index on `event_id` if point lookups are needed. Time-range queries use half-open predicates to assist pruning.

Over 7 years, monthly partitions total about 84. Splitting daily yields roughly 2,557 partitions. Daily partitioning enables dropping data day by day, yet if retention is monthly and most queries are monthly, the extra partitions may not pay off.

Evaluation process:

1. Collect query shares for daily, monthly, quarterly, and `event_id` lookups.
2. Measure planning time, execution time, and application latency before changes.
3. Capture plans for single-day, single-month, quarterly, and full-range queries.
4. Record pruned partitions, accessed partitions, row counts, and buffer/page reads.
5. Compare monthly vs. daily layouts on a dataset clone with representative size and distribution.
6. Measure insert throughput, index costs, and analyze/vacuum or maintenance durations.
7. Measure partition create/detach/drop and backup/restore durations.
8. Pick the granularity whose total cost meets SLOs, retention, and operability.

If daily queries speed up while planning time, index object counts, and maintenance spike, daily partitioning may not be the best choice. If daily deletion is mandatory on massive volumes, operational benefits might justify that overhead. Base decisions on real requirements, not a single read benchmark.

## 16. Planning Changes When Many Partitions Already Exist

Never alter granularity or the partition key directly on a large system without a migration plan. A controlled procedure includes:

1. **Assess current state:** partition count, sizes, indexes, constraints, statistics, queries, and maintenance times.
2. **Define goals:** reduce planning time, shrink object counts, improve pruning, or simplify retention.
3. **Design target model:** partition key, granularity, leaf partition count, indexes, and late-data policy.
4. **Test migration:** use a data snapshot and representative workload; measure copy/repartition time, temporary space, and added load.
5. **Plan synchronization:** define how to catch up with ongoing writes during migration.
6. **Prepare cutover and rollback:** determine lock duration, check constraints, reconcile row counts, and define rollback steps.
7. **Roll out in phases:** migrate a small scope first if architecture permits.
8. **Monitor post-migration:** planning, pruning, latency, throughput, I/O, maintenance, and partition errors.

Changing partitioning can affect locks, indexes, constraints, replication, CDC, backups, and ETL tools. Check all dependencies before rollout.

## 17. Common Mistakes

- **Splitting daily or hourly by default:** partition counts surge even when the workload does not need that granularity.
- **Partitioning on excessive cardinality:** creating one partition per tenant or key with millions of values.
- **Checking only accessed partition counts:** overlooking planning time and metadata inspected.
- **Failing to verify pruning:** partitions exist, yet predicates do not eliminate irrelevant ones.
- **Using functions on the partition key:** prevents predicates from matching partition bounds or indexes cleanly.
- **Multiplying dimensions via subpartitioning:** leaf partitions and index objects outgrow operational capacity.
- **Ignoring local statistics:** differing distributions across partitions skew cardinality estimates.
- **Failing to automate future partitions:** inserts fail or spill unexpectedly into the default partition.
- **Overlooking local/global indexes:** detach/drop operations can invalidate indexes or require special maintenance.
- **Measuring a single query:** ignoring aggregate workloads, writes, prepared statements, and maintenance.
- **Assuming partitioning replaces indexing:** each partition may still need indexes for efficient row access.

## 18. Self-Check Exercises

### Exercise 1: Choosing Granularity

A log table retains 4 years of data. 80% of queries read by month, retention deletes by month, and some investigative queries read by hour.

**Question:** should you start evaluating daily or monthly partitions? Which metrics should be compared?

**Suggested answer:** monthly partitioning is the sensible starting hypothesis because it aligns with most queries and retention. Benchmark hourly queries to measure scan cost inside a monthly partition, and compare planning time, partition count, I/O, insert throughput, index objects, and maintenance against a daily layout. Do not decide from row count alone.

### Exercise 2: Many Partitions, Few Read

A table has 2,000 partitions. A query filters on one month and reads only one partition, yet planning time rose from 5 ms to 80 ms after partition count grew.

**Question:** what should be investigated?

**Suggested answer:** determine whether planning time scales with total partition count or metadata; inspect partition bounds, candidate partitions, prepared/generic plans, statistics, index objects, and DBMS version. Measure planning and execution separately, test coarser granularity in an equivalent environment, and verify pruning remains accurate.

### Exercise 3: Subpartitioning by Tenant

A table is already partitioned by month. The team wants to add 64 hash subpartitions on `tenant_id` because there are many tenants.

**Question:** what must be calculated before changing?

**Suggested answer:** calculate total leaf partitions over the full retention period, index object count, planning cost, maintenance, backup/restore, and partitions accessed per query. Confirm queries filter on tenant and the DBMS prunes across both levels. Compare against a composite index `(tenant_id, created_at)` inside monthly partitions.

### Exercise 4: Prepared Statements and Pruning

A parameterized query filters `created_at` over a time range, yet the plan does not clearly show partition pruning at planning time.

**Question:** what should be checked before concluding pruning is broken?

**Suggested answer:** check whether the DBMS supports runtime pruning, inspect the actual plan with concrete parameter values, compare prepared statements against literals, and test ranges spanning single and multiple partitions. Consult version documentation and measure how many partitions are actually accessed.

### Pre-Deployment Partition Design Checklist

- [ ] Partition key aligns with predicates and data lifecycle.
- [ ] Granularity matches workload, retention, and data size.
- [ ] Total partition count estimated across the full retention window.
- [ ] Leaf partition count calculated when using subpartitioning.
- [ ] Index object count and metadata overhead estimated.
- [ ] Plan-time/runtime pruning verified via execution plans.
- [ ] Planning time measured separately from execution time.
- [ ] Prepared statements, generic plans, and representative parameter sets tested.
- [ ] Clear plan exists for per-partition statistics and maintenance.
- [ ] Partition creation, attach, detach, archive, and drop automation is controlled.
- [ ] Impact on writes, locks, backups, restores, replication, and ETL assessed.
- [ ] Migration, cutover, data reconciliation, and rollback plans are ready.

Partitioning pays off when it eliminates enough unnecessary reads or simplifies the data lifecycle enough to outweigh management costs. Too many partitions can weigh down planning, metadata, indexes, statistics, maintenance, and operations even when each query reads only a few segments. Measure candidate, pruned, and actually accessed partitions separately; balance granularity against query patterns and retention; and verify on a representative workload before deployment.
