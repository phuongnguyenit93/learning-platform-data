# Partitioning Goals: Reducing Access Scope and Simplifying Data Lifecycle

When a table grows to hundreds of millions or billions of rows, every query and maintenance operation may have to work with a very large volume of data. Data partitioning (table partitioning) divides a logical table into multiple physical parts according to a rule, such as a time range, a list of values, or a hash function. If a query provides a condition matching that rule, the DBMS can eliminate irrelevant partitions before reading data. Partitioning also helps manage the data lifecycle: old data can be detached, archived, or removed piece by piece.

Within the scope of **DATABASE_PERFORMANCE**, database performance optimization is based on load measurements, execution plans, statistics, and data access mechanisms. Partitioning can reduce access scope, assist maintenance, and control growth, but it only delivers benefits when the partition key, splitting method, and queries align with the workload. Splitting a table into multiple parts does not by itself guarantee faster queries.

This lesson covers the goals of partitioning, the partition pruning mechanism, how to choose a partition key and partition size, RANGE/LIST/HASH strategies, the role of indexes inside each partition, how to manage the data lifecycle, and methods for verifying performance on large datasets.

## 1. What Is Data Partitioning?

Partitioning splits a logical table into multiple child tables or storage units according to a defined rule. Applications still query the parent table as a single logical object; the DBMS routes operations to the appropriate partitions.

For example, the `events` table stores events over time. Instead of keeping all data in a single physical table, it can be split into monthly partitions:

~~~text
Logical table: events
    |
    +-- events_2026_01
    +-- events_2026_02
    +-- events_2026_03
    +-- events_2026_04
    +-- ...
~~~

Applications can still write:

~~~sql
SELECT event_id, occurred_at, event_type
FROM events
WHERE occurred_at >= TIMESTAMPTZ '2026-04-01 00:00:00+00'
  AND occurred_at <  TIMESTAMPTZ '2026-05-01 00:00:00+00';
~~~

If the table is partitioned by `occurred_at` and the query predicate is compatible, the DBMS only needs to access the April partition. The January, February, March, and other month partitions can be eliminated before reading data.

### Parent Table and Child Partitions

Different DBMSs have different implementation models, but they commonly share the following concepts:

- **Partitioned table / parent table:** the logical object that applications query.
- **Partition / child partition:** the actual data segment containing a subset of rows according to the partitioning rule.
- **Partition key:** the column or expression that determines which partition a row belongs to.
- **Partition bound:** the condition defining the value domain accepted by a partition.
- **Partition pruning:** the process of eliminating partitions that cannot contain matching rows.
- **Partition maintenance:** operations to create, attach, detach, archive, or drop partitions.

Not every DBMS implements parent tables and child partitions identically. Always consult the documentation for the specific version and engine in use.

## 2. Two Main Goals: Reducing Access Scope and Managing Lifecycle

Partitioning is typically implemented for two groups of goals. They are related, yet each needs separate evaluation.

### Reducing Access Scope

If a query filters on the partition key, the DBMS can skip data segments that are guaranteed to be irrelevant. For example, querying one week of event history might read only one or two daily/weekly partitions instead of scanning an entire multi-year table.

Benefits can include:

- Reducing the number of data pages that must be read.
- Reducing the number of indexes or index ranges that must be accessed.
- Reducing the volume of data that must be filtered after reading.
- Supporting parallel processing per partition in some DBMSs.
- Reducing the scope of work for certain maintenance operations.

Partition pruning does not replace indexes. After selecting the right partition, the DBMS still needs to locate rows inside that partition using a sequential scan, index scan, or another access path.

### Simplifying the Data Lifecycle

Many systems enforce time-based retention policies: hot data is kept for a few months, older data is moved to cheaper storage tiers, and expired data is deleted according to policy.

If data is split by month, the operations team can handle each month as a single unit:

- Pre-create partitions for upcoming months.
- Load batch data into the corresponding partition.
- Detach old partitions from the active table.
- Export or archive the detached partition.
- Drop expired partitions after completing archival and verification steps.

Operating on a partition can be more efficient than running `DELETE` on millions of rows in an active table. However, detaching or dropping can still be affected by DDL locks, foreign key dependencies, replication, backups, and operational procedures.

## 3. How Does Partition Pruning Work?

Partition pruning is the most critical mechanism that enables partitioning to reduce access scope. The optimizer or executor determines which partitions can contain rows matching the predicates and eliminates the remaining partitions.

Suppose the `events` table is partitioned by month:

| Partition | `occurred_at` range |
|---|---|
| events_2026_01 | From 01/01 to before 01/02 |
| events_2026_02 | From 01/02 to before 01/03 |
| events_2026_03 | From 01/03 to before 01/04 |
| events_2026_04 | From 01/04 to before 01/05 |
| events_2026_05 | From 01/05 to before 01/06 |

The query:

~~~sql
SELECT COUNT(*)
FROM events
WHERE occurred_at >= TIMESTAMPTZ '2026-04-10 00:00:00+00'
  AND occurred_at <  TIMESTAMPTZ '2026-04-15 00:00:00+00';
~~~

only overlaps with the bounds of `events_2026_04`. All other partitions can be eliminated.

### Query Predicates Must Expose the Partition Key

For pruning to be effective, predicates generally need to constrain the partition key directly or use an expression compatible with the partitioning definition. For example:

~~~sql
WHERE occurred_at >= :from_time
  AND occurred_at < :to_time
~~~

Using a half-open interval avoids ambiguity at time boundaries. It also generally leverages indexes and partition pruning better than applying a function to the column:

~~~sql
WHERE DATE(occurred_at) = DATE '2026-04-12'
~~~

An expression containing a function does not necessarily prevent pruning in every engine, but recognition depends on the DBMS, the partition key expression, and how the predicate is written. Whenever possible, write predicates against the value domain of the raw column.

### Planning-Time and Execution-Time Pruning

Depending on the DBMS, pruning can occur during query planning or during query execution. For parameterized statements, parameter values might only be known at runtime. Some engines support execution-time pruning to eliminate partitions once parameters are bound.

Therefore, a plan inspected before parameter binding may display more partitions than are actually accessed at runtime. Inspect the actual execution plan or runtime statistics if the DBMS provides them.

### What Happens Without Pruning?

If a query does not filter on the partition key, the DBMS may have to examine many or all partitions. For example:

~~~sql
SELECT *
FROM events
WHERE event_type = 'LOGIN';
~~~

If `events` is partitioned by `occurred_at`, the `event_type` predicate cannot eliminate time-based partitions. The query may have to access every existing partition, unless another pruning strategy exists based on additional constraints.

This is why the partition key must be chosen around critical queries rather than merely picking a column that looks convenient for splitting data.

## 4. Choosing a Partition Key Based on Workload and Lifecycle

The partition key is a long-lasting architectural decision. A good key typically serves both common filter predicates and the way the data lifecycle is organized.

Evaluate the following questions:

1. Which columns do critical queries most frequently filter on?
2. Is data appended by time, tenant, region, or another key?
3. What attribute do retention and deletion policies rely on?
4. Is the value distribution uniform or skewed?
5. Do queries typically access a single partition or multiple partitions?
6. Are joins or aggregations needed along the partition key?
7. Is the key immutable throughout a record's lifecycle?
8. Are unique constraints and foreign keys compatible with the partitioning model?

### Time Key Example

Log tables commonly have `occurred_at` or `created_at`. Splitting by time is beneficial when:

- Queries primarily search over date/time ranges.
- New data is written continuously.
- Old data expires according to a retention policy.
- New partitions can be created on a schedule.

### Tenant Key Example

A multi-tenant table can be partitioned by `tenant_id` if the workload typically accesses one tenant at a time and tenant distribution is not overly skewed. However, if there is one very large tenant, LIST partitioning by individual tenant can create a hot partition or an excessive number of partitions.

Another option is HASH partitioning on `tenant_id` to spread tenants across a fixed number of partitions. However, hash partitioning is inconvenient for per-tenant time-based lifecycle management; combinations or alternative designs should be weighed.

### Avoid Choosing a Key Solely for High Cardinality

A column with millions of distinct values is not automatically a good partition key. Splitting by `customer_id` or `order_id` can create far too many small partitions, increasing catalog, planning, and maintenance overhead. The partition key must match how data is accessed and managed, not merely the number of distinct values.

## 5. Common Partitioning Strategies

DBMSs typically support one or more of the following strategies.

### RANGE Partitioning

RANGE splits data into non-overlapping intervals, commonly used for timestamps, sequence numbers, or ordered values.

Examples:

- One partition per day.
- One partition per month.
- One partition per year.
- One partition per ID range.

Advantages:

- Range queries can eliminate most partitions.
- Easy to identify old data to archive or delete.
- Easy to pre-create future partitions on a schedule.

Risks:

- If new data always lands in the latest partition, that partition can become a write hotspot.
- Late-arriving data or backfills may write into older partitions.
- Missing a partition for a new value range can cause `INSERT` to fail or route into a default partition if one exists.
- Choosing intervals that are too small causes the partition count to grow rapidly.

### LIST Partitioning

LIST splits data according to an explicit set of values, such as `region`, `category`, or `tenant group`.

Advantages:

- Well suited when the value domain is small and well-defined.
- Can isolate data by business grouping.
- Queries filtering on exact values can access only the corresponding partition.

Risks:

- New values require an onboarding rule.
- Certain popular values can produce very large partitions.
- Uncontrolled growth in the number of tenants or categories makes partition management complex.

### HASH Partitioning

HASH applies a hash function to the key to distribute rows across a predefined number of partitions.

Advantages:

- Distributes data relatively evenly if the hash key and input distribution are suitable.
- Avoids a single latest RANGE partition receiving all writes.
- Useful when queries frequently filter by equality on the hash key and the DBMS can pinpoint the corresponding partition.

Risks:

- Does not naturally support deleting old data by time.
- Queries without a predicate on the hash key may have to access all partitions.
- Changing the number of partitions may require redistributing data depending on the DBMS.

### Composite Partitioning (or Subpartitioning)

Some DBMSs allow multi-level partitioning, such as RANGE by month followed by HASH by tenant within each month.

~~~text
events
  |
  +-- RANGE: month 2026-04
  |      |
  |      +-- HASH bucket 0
  |      +-- HASH bucket 1
  |      +-- HASH bucket 2
  |
  +-- RANGE: month 2026-05
         |
         +-- HASH bucket 0
         +-- HASH bucket 1
         +-- HASH bucket 2
~~~

This model can combine time-based pruning with tenant-based data distribution. In return, the total number of subpartitions grows as the product of the levels. Calculate the total number of objects, indexes, DDL operations, and planning overhead before adopting it.

## 6. Choosing Partition Granularity and Count

Partition granularity determines how much data each partition holds and the total number of partitions to manage.

For example, with time-series data:

- Yearly partitions: few partitions, but a single-day query may have to read a lot of data within one partition.
- Monthly partitions: balances access scope, partition count, and lifecycle operations.
- Daily partitions: finer pruning, but partition count increases rapidly.
- Hourly partitions: only suitable when workload and scale truly demand it, as the number of partitions can become huge.

### Partitions Too Large

If each partition holds too much data:

- Narrow-range queries still have to work against a large partition.
- Partition indexes can become large and consume significant cache.
- Vacuum, analyze, backup, or index rebuilds on a partition can take a long time.
- Detaching or moving old data still involves handling large volumes.

### Partitions Too Small

If too many small partitions are created:

- The optimizer must manage and plan across more objects.
- Catalog metadata and metadata cache usage increase.
- Each partition may have small indexes, but the total number of indexes is large.
- DDL, backup, monitoring, and permissions become more complex.
- Many queries may have to open or inspect a large number of partitions.

### Choosing Granularity Using Metrics

Examine:

- Row growth rate per day/week/month.
- Typical query time windows.
- Retention period and deletion schedule.
- Target heap and index size per partition.
- Maintenance feasibility within operational windows.
- Maximum number of partitions stably manageable on the current version.

There is no single partition-count threshold that fits every DBMS. Benchmark with the projected partition count and realistic query patterns.

## 7. RANGE Partitioning Example in PostgreSQL

Suppose the system stores events by `occurred_at`. You can create the parent table:

~~~sql
CREATE TABLE events (
    event_id     bigint GENERATED BY DEFAULT AS IDENTITY,
    occurred_at  timestamptz NOT NULL,
    tenant_id    bigint NOT NULL,
    event_type   text NOT NULL,
    payload      jsonb,
    PRIMARY KEY (occurred_at, event_id)
) PARTITION BY RANGE (occurred_at);
~~~

PostgreSQL requires a unique constraint or primary key on a partitioned table to include all partition key columns so uniqueness can be enforced across all partitions via the partitioned table's indexing mechanism. That is why the example uses the composite primary key `(occurred_at, event_id)`. If business rules require `event_id` to be globally unique, uniqueness must be designed and enforced through another suitable mechanism; do not assume a primary key solely on `event_id` can be created on a table RANGE-partitioned by `occurred_at`.

Create the April and May partitions:

~~~sql
CREATE TABLE events_2026_04
PARTITION OF events
FOR VALUES FROM ('2026-04-01 00:00:00+00')
             TO ('2026-05-01 00:00:00+00');

CREATE TABLE events_2026_05
PARTITION OF events
FOR VALUES FROM ('2026-05-01 00:00:00+00')
             TO ('2026-06-01 00:00:00+00');
~~~

RANGE uses an inclusive lower bound and an exclusive upper bound. Therefore, a row with `occurred_at` equal to `2026-05-01` belongs to the May partition, not April.

### Creating Indexes on a Partitioned Table

You can create an index on the parent table:

~~~sql
CREATE INDEX idx_events_tenant_time
ON events (tenant_id, occurred_at DESC);
~~~

In PostgreSQL, the statement above creates a partitioned index and corresponding indexes on existing partitions. New partitions created directly with `PARTITION OF` automatically receive the corresponding indexes according to the parent table structure; when attaching an existing table with `ATTACH PARTITION`, ensure matching indexes are created or attached as required by the version.

Indexes still must match the workload. If queries only filter by time, partition pruning may already reduce the scope significantly; an index on `tenant_id` may be necessary for per-tenant queries within a partition, though not always required.

### A Query That Can Prune Partitions

~~~sql
SELECT event_id, occurred_at, event_type
FROM events
WHERE occurred_at >= TIMESTAMPTZ '2026-04-10 00:00:00+00'
  AND occurred_at <  TIMESTAMPTZ '2026-04-15 00:00:00+00'
  AND tenant_id = 9001;
~~~

The time predicate selects the April partition. Inside that partition, the tenant/time index or another access path proceeds to locate matching rows.

## 8. Partition Pruning Does Not Replace Indexes Inside Partitions

Partitioning answers the question "which chunk of data needs to be looked at?". An index answers the question "which rows inside that chunk should be located?".

Suppose a table holds 5 years of data partitioned by month. A one-day query selects only a single partition. If that partition still contains 100 million rows, reading the entire partition can still be expensive. An index on `tenant_id`, `occurred_at`, or `event_type` can narrow the scan inside the partition.

Conversely, if a query needs 70% of the rows in a partition, a sequential scan may be cheaper than an index scan because index access has to fetch many scattered heap pages.

### Parent Indexes vs. Partition Indexes

Index management depends on the DBMS:

- Some engines create corresponding indexes on each partition when an index is declared on the parent table.
- Some engines distinguish between local indexes and global indexes.
- A global index can support cross-partition lookups, but can complicate detach/drop partition operations.
- Local indexes attached to each partition are easier to maintain along the partition lifecycle, but queries spanning multiple partitions must combine results from multiple indexes.

PostgreSQL uses indexes attached to each partition; there is no single global B-tree index spanning all partitions in the way some other DBMSs provide. Understand your engine's exact capabilities when designing.

## 9. Partitioning, Unique Keys, and Foreign Keys

Partitioning affects how data integrity is enforced.

### Unique and Primary Keys

In PostgreSQL, a unique constraint or primary key on a partitioned table must contain all partition key columns. If a table is partitioned by `occurred_at`, a unique index solely on `event_id` cannot enforce uniqueness of `event_id` across partitions via a single global index.

Design options may include:

- A composite primary key that includes the partition key.
- Using IDs allocated from a sequence or generator to reduce collision risk, while understanding that a sequence by itself is not a unique constraint.
- Maintaining a global key lookup table if business requirements strictly require uniqueness checks independent of the partition key.
- Selecting a partition key aligned with the key and constraint model.

Do not drop uniqueness constraints just to simplify partitioning. Integrity must be preserved according to business requirements.

### Foreign Keys

Support for referencing and being referenced by partitioned tables varies by DBMS and version. Check foreign key support, indexes on the referencing side, behavior during partition detach/drop, and dependency constraints.

A partition cannot be safely removed if active referencing relationships or retention-protected data remain. Retention planning must account for related data as well.

## 10. Managing Time-Based Partition Lifecycles

For event, log, or historical transaction tables, a lifecycle workflow typically involves these stages:

1. Create future partitions before data arrives.
2. Load data into the active partition.
3. Monitor size, indexes, statistics, and growth rate.
4. Move old partitions to read-only state or archival storage if needed.
5. Detach expired partitions from the main table.
6. Archive, verify backups, and resolve dependencies.
7. Delete data once the approved retention period expires.

### Pre-Creating Partitions

Do not wait for the first `INSERT` of a new month to fail before creating the partition. Schedule partition creation far enough in advance to handle DDL errors and verification.

Example creating the June partition:

~~~sql
CREATE TABLE events_2026_06
PARTITION OF events
FOR VALUES FROM ('2026-06-01 00:00:00+00')
             TO ('2026-07-01 00:00:00+00');
~~~

Automation should check whether the partition already exists before creating it to avoid duplicate creation errors on job retries. Alert if no future partitions exist.

### Default Partition

Some DBMSs allow a default partition to catch values that do not match any specific partition. A default partition prevents `INSERT` failures on unexpected values, but it can mask missing partitions or bad data.

If using a default partition, monitor its row count. When creating a new partition whose bounds cover rows currently sitting in the default partition, those rows may need to be moved first; the DBMS may require constraint checks and corresponding locks.

Do not use a default partition as a substitute for scheduled partition creation.

### Detaching and Archiving Old Partitions in PostgreSQL

You can detach an old partition from the parent table:

~~~sql
ALTER TABLE events
DETACH PARTITION events_2025_01;
~~~

After detaching, `events_2025_01` becomes a standalone table. The operations team can export the data, move it to another tablespace or storage tier per procedure, verify the archive, and only then drop the table.

Syntax and locking levels for `DETACH PARTITION` can vary by version; PostgreSQL provides concurrent detach variants in supported versions. Review version-specific documentation and check constraints, indexes, foreign keys, triggers, replication, and backups before running in production.

Detaching and dropping a partition usually reduces work compared to row-by-row `DELETE`, but that does not mean the operation is completely lock-free or free of operational risk.

## 11. Data Loading and Backfills

Partitioning often accompanies continuous ingestion or batch loading. Design ingestion so rows route to the right partition without creating unnecessary contention.

### Loading in Partition Key Order

If data arrives roughly in chronological order, time-ordered ingestion can improve locality and simplify operations. However, not all workloads receive data strictly in order.

### Backfilling Old Data

A backfill batch may write into multiple old partitions. Check:

- Do the target partitions already exist?
- Do partition indexes need to be created or rebuilt?
- Are statistics updated after loading?
- Is there locking or contention with queries reading those partitions?
- Do WAL, replication lag, and I/O exceed thresholds?
- Should data be loaded into a staging table and then attached as a partition?

### Attaching a Partition from a Staging Table

In some DBMSs, you can load data into a standalone table, verify constraints/ranges, and attach that table as a partition. This approach can reduce the impact of bulk loads on the table serving live queries, though attach requirements and data validation depend on the engine.

In PostgreSQL, the table being attached must satisfy partition bounds and structural/index requirements. A validated check constraint matching the value domain can help avoid a full-table verification scan in certain cases. Consult version documentation before applying.

## 12. Partitioning and JOIN Queries

Partitioning can assist joins when two tables are partitioned on compatible keys. Some DBMSs can perform a partition-wise join: joining corresponding partitions rather than joining the entire two tables as single large sets.

For example, `orders` and `order_items` are both partitioned by order month or a matching relational key. If a query filters on a time range and has a compatible join condition, the DBMS can process partition pairs independently.

Conditions for benefit:

- Both tables have compatible partitioning strategies and bounds.
- The `JOIN` condition aligns with the partition key or allows pairing partitions.
- The query includes filters that enable pruning.
- Partition count and per-partition data volume are reasonable.
- The engine's optimizer supports partition-wise join in that scenario.

If two tables are partitioned incompatibly, the DBMS may have to access many partitions and perform a regular join. Do not partition both tables solely assuming joins will automatically speed up.

### Partitioning and Aggregations

Some DBMSs can aggregate per partition and combine partial results if the operation and predicates allow. This can reduce intermediate data volumes or leverage parallelism. However, the optimizer must preserve semantics, especially with `DISTINCT`, `ORDER BY`, `LIMIT`, and aggregates that cannot be combined trivially.

## 13. When Can Partitioning Make Queries Slower?

Partitioning carries overhead. Pay special attention to the following cases:

### Queries Not Filtering on the Partition Key

If a query must read all partitions, it may have to open multiple indexes, instantiate multiple scan nodes, and merge multiple result sets. An unpartitioned table may produce a simpler plan.

### Too Many Partitions

A large partition count increases metadata, planning time, number of index objects, and operational overhead. A query may have to examine thousands of partitions if pruning is ineffective.

### Skewed Data Distribution

One partition can grow much larger than others. This creates a hot partition, I/O imbalance, or uneven parallel worker distribution. Even hash partitioning does not guarantee perfect balance if the hash key or workload exhibits skew.

### Partitions Too Small

Many partitions with few rows can introduce high overhead relative to any benefit. Each partition still requires metadata, indexes, and maintenance work.

### Unsuitable Indexes Inside a Partition

Pruning selects the right partition, yet the query still scans the entire large partition. Appropriate indexes or access paths are needed for the remaining predicates.

### Complex DDL and Lifecycle Management

Creating, attaching, detaching, rebuilding indexes, and backing up many partitions requires operational schedules, permissions, and dependency controls. Without automation and monitoring, missing partitions or incorrect retention rules can cause outages or data loss.

## 14. Monitoring Partitions and Statistics

To sustain performance, observe both the parent table level and individual partitions.

Useful metrics include:

- Row count and heap size per partition.
- Index size per partition.
- Number of partitions accessed per query.
- Number of partitions pruned.
- Read/write access distribution across partitions.
- Data share in the default partition, if any.
- Data age and retention deadlines.
- Statistics and statistics freshness per partition.
- Autovacuum, analyze, dead tuples, and bloat per engine.
- Replication lag, backup duration, and I/O during maintenance.

Parent-level aggregate statistics do not always capture skew across individual partitions. Update statistics according to the DBMS's mechanisms and verify plans on both large and small partitions.

### Size Inspection Example in PostgreSQL

You can use size functions and system catalogs to inspect tables and indexes. Simple example for a known partition:

~~~sql
SELECT
    pg_size_pretty(pg_relation_size('events_2026_04')) AS heap_size,
    pg_size_pretty(pg_indexes_size('events_2026_04')) AS indexes_size,
    pg_size_pretty(pg_total_relation_size('events_2026_04')) AS total_size;
~~~

The relation name must be replaced with an existing partition in the system. With many partitions, fetch the list from partition catalogs and aggregate metrics using monitoring tools or appropriate administrative queries.

## 15. Reading Execution Plans to Verify Pruning

A partitioning design only delivers performance value when queries actually eliminate irrelevant partitions.

In PostgreSQL, you can use:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT event_id, occurred_at, event_type
FROM events
WHERE occurred_at >= TIMESTAMPTZ '2026-04-10 00:00:00+00'
  AND occurred_at <  TIMESTAMPTZ '2026-04-15 00:00:00+00'
  AND tenant_id = 9001;
~~~

When reading the plan, verify:

- How many partition scans are included in the plan?
- Is there `Subplans Removed` information indicating execution-time pruning?
- Do the accessed partitions match the predicate range?
- What are the rows and loops for each partition scan?
- Is there an index scan or a sequential scan inside the partition?
- What are buffers hit/read and temp I/O?
- Did Planning Time increase due to too many partitions?
- Do actual rows diverge significantly from estimated rows?

Node names and display formatting depend on the version. In some plans, partition scans appear under `Append` or `Merge Append`. Always inspect actual execution statistics rather than relying solely on estimated plans.

### Query Without Pruning

Also measure a query filtering only on `event_type`:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT COUNT(*)
FROM events
WHERE event_type = 'LOGIN';
~~~

If the plan accesses all partitions, that is expected when the predicate does not constrain `occurred_at`. If this query is critical, you may need an appropriate index on each partition, a different partition key, or a different storage model. Never change the partition key based on a single isolated query; evaluate the entire workload.

## 16. Benchmarking a Partitioning Design

Benchmarks should compare the partitioned table against an unpartitioned baseline or alternative granularities using the same data and workload.

### Data Preparation

Test data should reflect:

- Total row count and growth rate.
- Distribution by time or partition key.
- Skewed tenants/regions.
- Ratio of hot data to historical data.
- Short-range and long-range queries.
- Queries without the partition key.
- Rates of inserts, updates, deletes, and backfills.
- Realistic joins, aggregations, and reports.

Uniform synthetic data can mask hot partitions or skew in production.

### Metrics to Capture

| Measurement Group | Metrics |
|---|---|
| Pruning | Partitions scanned, partitions eliminated |
| Data access | Rows scanned, rows returned, buffers, physical reads |
| Timing | Planning time, execution time, p50/p95/p99 |
| Resources | CPU, memory, temp I/O, storage IOPS |
| Writes | Insert/update throughput, WAL/log volume, replication lag |
| Maintenance | Analyze/vacuum duration, index build, backup/restore |
| Lifecycle | Detach/archive/drop duration and resulting lock levels |
| Operations | Partition count, metadata, missing-partition errors, storage |

### Benchmark Procedure

1. Record DB version, schema, partition key, granularity, and indexes.
2. Load representative data with production-like distribution.
3. Gather statistics after loading.
4. Run representative queries with and without partition key predicates.
5. Measure narrow-range, wide-range, and historical data pagination queries.
6. Measure continuous `INSERT`, batch loading, and backfills.
7. Run at near-production concurrency.
8. Measure planning time, execution time, buffers, CPU, and I/O.
9. Test retention procedures in a staging/test environment.
10. Compare against an unpartitioned baseline or other granularities.
11. Assess operational overhead and recoverability.
12. Repeat measurements after changing the partition key, granularity, or indexes.

Do not conclude solely from a single query with good pruning. A design must also serve queries lacking the partition key, write operations, and maintenance.

## 17. Partitioning Design and Rollout Process

A practical workflow may include:

1. **Collect workload:** list critical queries, filter predicates, retention windows, and write frequency.
2. **Define goals:** reduce access scope, manage retention, improve ingestion, or distribute load.
3. **Choose partition key:** base on common filters, data distribution, and lifecycle.
4. **Choose strategy:** RANGE, LIST, HASH, or composite.
5. **Choose granularity:** calculate size per partition and partition count over the operational lifetime.
6. **Design indexes:** define access paths inside each partition.
7. **Review constraints:** primary key, unique, foreign key, check constraints, and referencing relationships.
8. **Plan DDL/migration:** how to create the new table, migrate data, verify results, and roll back.
9. **Automate lifecycle:** pre-create partitions, monitor missing partitions, archive, and enforce retention.
10. **Benchmark:** measure queries, writes, maintenance, and concurrency.
11. **Controlled rollout:** monitor plans, pruning, I/O, and data routing errors.
12. **Periodic review:** revisit when workload, scale, or retention policies change.

### Migrating a Large Table to a Partitioned Model

Do not assume a large live table can be converted into a partitioned table with a single command without service impact. The process may require creating a new table, dual-writing/syncing writes, backfilling in batches, verifying row counts and constraints, cutting over traffic, and finally dropping the old table. Details depend on the DBMS and downtime requirements.

Account for temporary storage during migration, replication, backups, permissions, triggers, views, foreign keys, and dependent jobs.

## 18. Common Mistakes

- **Assuming partitioning automatically speeds up queries:** without pruning or when reading most of the data, gains can be minimal.
- **Choosing a partition key solely by cardinality:** a high number of distinct values does not guarantee alignment with the workload.
- **Omitting predicates on the partition key:** queries end up accessing many partitions.
- **Partitions too small:** partition count and planning overhead grow.
- **Partitions too large:** access and maintenance scope remains wide.
- **Using LIST for millions of tenants:** partition count becomes unmanageable.
- **Using HASH for time-based retention:** deleting old data along a hash bucket is not straightforward.
- **Ignoring skew:** one hot partition can become a bottleneck.
- **Not pre-creating future partitions:** `INSERT` may fail or fall into a default partition.
- **Using a default partition without monitoring:** out-of-range data accumulates and blocks creating proper partitions.
- **Lacking suitable indexes inside partitions:** after pruning, the query still scans most of the partition.
- **Ignoring unique/FK constraints:** global constraints may be restricted by the partition key and engine.
- **Running DROP/DETACH without verifying retention and backups:** can cause data loss or break dependencies.
- **Benchmarking read queries only:** write, DDL, backup, and operational costs may increase.
- **Creating too many partitions without measuring planning time:** optimizer and metadata overhead can become significant.

## 19. Pre-Production Partitioning Checklist

- Partitioning goals are clearly defined: pruning, retention, ingestion, or data distribution.
- The partition key appears in critical queries or has a clear operational rationale.
- The RANGE/LIST/HASH strategy matches data distribution.
- Granularity balances access scope against partition count.
- Skew and hot partitions have been modeled.
- Indexes inside each partition support target queries.
- Unique, primary key, and foreign key constraints are properly enforced.
- A plan exists to pre-create partitions and handle out-of-range values.
- The default partition, if present, is monitored.
- Archive/detach/drop procedures and backup verification are in place.
- DDL locking, replication, and maintenance durations have been tested.
- Execution plans confirm pruning happens as expected.
- Queries both with and without the partition key have been benchmarked.
- Read, write, join, aggregate, and concurrent workloads have been measured.
- Alerts exist for partition count, size, and growth.
- A baseline and re-evaluation process exist for when the workload changes.

## Conclusion

Data partitioning serves two practical goals: reducing the scope of data that must be accessed when queries match the partition key, and simplifying the lifecycle by managing data in chunks by time or business grouping. RANGE, LIST, HASH, and multi-level partitioning offer different splitting approaches, each with its own benefits and costs.

Effectiveness depends on whether queries can prune partitions, per-partition size, data distribution, indexes inside partitions, and keeping the partition count manageable. Design around workload and retention, inspect execution plans, measure both reads and writes, and test maintenance procedures before deployment. Partitioning should only be kept when metrics confirm it reduces access work or simplifies the data lifecycle while keeping total operational cost acceptable.
