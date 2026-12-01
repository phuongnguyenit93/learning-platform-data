# Range, List, and Hash Partitioning by Access Pattern

Table partitioning splits a large logical table into multiple smaller data segments according to a defined rule. Applications can still query the parent table as a single table, while the DBMS stores and manages the individual partitions separately. When query predicates match the partition key, the optimizer can eliminate irrelevant partitions (partition pruning), reducing the amount of data that must be read. Partitioning also supports data lifecycle management, index maintenance, and staged archival.

Three common strategies are **Range**, **List**, and **Hash**. Range groups data into contiguous intervals, typically suitable for timestamps or sequential numbers. List groups by discrete values such as regions or business categories. Hash distributes key values across partitions via a hash function, typically used to spread data evenly when queries frequently filter by that key. Each strategy serves a different access pattern; choosing the wrong partition key can force queries to scan every partition and make the system more complex.

In database performance optimization, you should start from access patterns and the data lifecycle rather than adopting partitioning simply because a table has grown large. This lesson explains how Range, List, and Hash partitioning work, how to combine them, how to design indexes and constraints, and the procedure for measuring partition pruning, data distribution, and operational costs.

## 1. What Problems Does Table Partitioning Solve?

A large table can hold hundreds of millions or billions of rows. As data grows, several operations become expensive:

- Queries needing only one time slice must read a wide range of data.
- Deleting expired data with `DELETE` generates excessive logs, dead tuples, or undo/redo and puts pressure on replication.
- Rebuilding indexes or performing full-table maintenance takes a long time.
- Hot data and historical data have different storage, backup, or access requirements.
- Certain administrative tasks require isolation by tenant, region, or data period.

Partitioning divides a table into segments with clear boundaries. If a query specifies a predicate on the partition key, the DBMS can access only the partitions capable of containing matching rows. For example, a query fetching November events can skip partitions for all other months.

Partitioning typically provides three groups of benefits:

1. **Reduced read scope:** partition pruning eliminates irrelevant segments before or during planning/execution.
2. **Lifecycle management:** old partitions can be detached, archived, truncated, or dropped instead of deleting row by row, depending on DBMS capabilities.
3. **Scoped maintenance:** creating or rebuilding indexes, loading data, and managing statistics on a per-segment basis.

Partitioning does not automatically make a query faster. If a query does not filter on the partition key, the DBMS may have to access all partitions. Many partitions also increase metadata, planning overhead, number of index objects, and operational work.

## 2. Core Concepts

- **Partitioned table:** a logical table split into partitions.
- **Partition key:** the column or expression that determines which partition a row belongs to.
- **Partition boundary:** the boundary defining which values belong to which partition.
- **Partition pruning/elimination:** removing partitions that are guaranteed not to contain matching rows.
- **Partition-local index:** an index built separately on each individual partition.
- **Global index:** an index spanning multiple partitions as a single shared structure; support varies by DBMS.
- **Default partition:** a fallback partition receiving values that do not match any declared partition, if supported by the DBMS.
- **Subpartitioning:** dividing a partition into child subpartitions according to a second rule.

Applications normally query via the logical table name. The DBMS routes writes to the appropriate partition and uses metadata to select partitions when reading. Declaration syntax, storage layout, index management, and degree of automation vary across PostgreSQL, MySQL, SQL Server, Oracle, and other DBMSs.

## 3. Choosing a Partition Key by Access Pattern

The partition key is the most consequential decision. A good key must serve frequent queries and distribute data in alignment with management goals.

Analyze:

- Which columns appear most often in `WHERE` clauses.
- Predicates over time intervals or value ranges.
- Equality predicates on tenant, customer, region, or data type.
- Whether queries typically read one partition or must combine many partitions.
- Whether joins can execute partition-wise.
- How frequently late-arriving data or updates occur.
- Whether data distribution is skewed along the partition key.
- Retention, archival, and expiration policies.

For example, the `events` table is commonly queried by time:

~~~sql
SELECT event_id, tenant_id, event_type
FROM events
WHERE occurred_at >= TIMESTAMP '2026-11-01 00:00:00'
  AND occurred_at <  TIMESTAMP '2026-12-01 00:00:00';
~~~

Partitioning by `occurred_at` can allow skipping other months. If most queries instead filter by `tenant_id` without a time predicate, monthly partitioning cannot reduce the number of partitions opened. In that case, appropriate per-partition indexes, subpartitioning, or an alternative storage model may be needed.

### 3.1. Do Not Pick a Partition Key Just Because It Has Many Values

High NDV does not automatically make a column a good partition key. For example, partitioning by `order_id` can create too many partitions or fail to help time-based queries. Hash partitioning by `customer_id` can spread many customers across partitions, yet queries filtering by `created_at` will not automatically eliminate partitions.

Choose a key frequently used by critical queries while balancing partition size and maintainability.

### 3.2. The Partition Key Should Be Immutable

If the partition key changes, rows may have to be moved from one partition to another. Such updates can be expensive, require locks, and carry DBMS-specific restrictions. A record creation timestamp column is usually more stable than a status or region column that can change.

If data can arrive late, you need a procedure to place rows into historical partitions or handle out-of-bounds rows. Never assume all data always arrives in chronological order.

## 4. Range Partitioning — Partitioning by Intervals

Range partitioning divides a value domain into contiguous intervals. Each partition receives a non-overlapping range, such as one month, one quarter, or an ID range.

This strategy fits when queries frequently filter by range and data follows a time-based lifecycle.

Example of monthly event partitioning:

~~~sql
CREATE TABLE events (
    event_id BIGINT NOT NULL,
    tenant_id BIGINT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB,
    PRIMARY KEY (occurred_at, event_id)
) PARTITION BY RANGE (occurred_at);

CREATE TABLE events_2026_11
PARTITION OF events
FOR VALUES FROM ('2026-11-01 00:00:00+00')
             TO ('2026-12-01 00:00:00+00');

CREATE TABLE events_2026_12
PARTITION OF events
FOR VALUES FROM ('2026-12-01 00:00:00+00')
             TO ('2027-01-01 00:00:00+00');
~~~

This uses illustrative PostgreSQL syntax. The `FROM` bound is inclusive and `TO` is exclusive, so adjacent intervals do not overlap at the start of the month. Timestamp types and time zones in the example are standardized on UTC.

### 4.1. Benefits of Range

- Date/month range queries may open only the partitions overlapping the interval.
- New data can be ingested into the current or future partition.
- Old data can be detached/archived/dropped by time unit.
- Different storage policies can be applied to hot and historical data.
- Index maintenance can target individual partitions rather than the entire logical table.

### 4.2. Choosing Interval Size

Partition size must fit data growth rate and query windows:

| Size | Advantages | Risks |
|---|---|---|
| Daily | Very granular pruning for daily queries; easy daily data deletion | Partition count grows rapidly, increasing metadata and management complexity |
| Monthly | Balances partition count against common query scopes | Queries spanning a few hours still open the entire month's partition |
| Quarterly | Fewer partitions, easier management | Larger partitions, less granular maintenance and pruning |
| Yearly | Simple for slow-growing data | May not be small enough to reduce query or maintenance costs |

There is no universal size for every table. Estimate row count and storage size per period, number of retained periods, concurrent partitions, and query frequency. Partitions that are too small inflate object counts; partitions that are too large diminish management benefits and can lengthen maintenance.

### 4.3. Half-Open Boundaries

For timestamps, prefer half-open intervals `[start, end)` instead of ending at end-of-day timestamps:

~~~sql
WHERE occurred_at >= TIMESTAMP '2026-11-01 00:00:00'
  AND occurred_at <  TIMESTAMP '2026-12-01 00:00:00'
~~~

This avoids timestamp precision issues and aligns with contiguous partition boundaries. For timezone-aware timestamps, compute boundaries in the business timezone and convert consistently to the stored type and timezone.

### 4.4. Late-Arriving Data and Out-of-Range Intervals

A monthly partition may receive older events synchronized late. Pre-create historical partitions or establish a process to route late rows into the correct partition. If no matching partition exists, `INSERT` may fail unless the DBMS supports a default partition.

A default partition prevents write errors on undeclared values, but can mask missing new partitions. Monitor the default partition size and periodically move rows out into proper partitions. Some DBMSs cannot split or attach around a default partition if rows remain that violate new boundaries without migrating them first.

## 5. List Partitioning — Partitioning by Value Lists

List partitioning assigns discrete values or groups of values to specific partitions. It fits when data falls into stable categories and queries routinely filter by those categories.

For example, splitting data by region:

~~~sql
CREATE TABLE customers (
    customer_id BIGINT NOT NULL,
    region_code VARCHAR(10) NOT NULL,
    email VARCHAR(320) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    PRIMARY KEY (region_code, customer_id)
) PARTITION BY LIST (region_code);

CREATE TABLE customers_north
PARTITION OF customers
FOR VALUES IN ('NORTH');

CREATE TABLE customers_south
PARTITION OF customers
FOR VALUES IN ('SOUTH');

CREATE TABLE customers_central
PARTITION OF customers
FOR VALUES IN ('CENTRAL');
~~~

The example uses PostgreSQL syntax. When a query filters `region_code = 'NORTH'`, the DBMS can access only the NORTH partition if partition pruning applies.

### 5.1. When Is List Appropriate?

- Geographic regions with a limited, relatively stable set of values.
- Data groups with distinct retention policies or access permissions.
- Queries that typically read only one or a few groups.
- Need to detach, archive, or relocate specific data groups independently.

### 5.2. Limitations of List

- The value list can grow over time and require creating new partitions.
- If one group dominates the dataset, that partition can become very large.
- Queries not filtering on the list key may have to open all partitions.
- Changing the classification value can force rows to move across partitions.
- If there are too many groups, partition count and management tasks escalate quickly.

List partitioning by `status` is usually unsuitable if status changes frequently. An order transitioning from `NEW` to `PAID` may have to move between partitions. If queries regularly inspect all statuses or filter by time, status partitioning may yield little commensurate benefit.

### 5.3. Values Not in the List

When a new value appears, the DBMS may reject the `INSERT` if no matching partition or default partition exists. Define a procedure for adding new groups before the application produces new values.

If using a default partition, monitor the values landing there. A default partition should not become a long-term dumping ground for unmanaged values.

## 6. Hash Partitioning — Partitioning by Hash Function

Hash partitioning applies a hash function to the partition key and distributes rows across partitions by modulus remainder or the DBMS's internal hashing mechanism. The goal is typically to distribute data relatively evenly when key values have a suitable distribution.

PostgreSQL example:

~~~sql
CREATE TABLE user_activity (
    activity_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    action_type TEXT NOT NULL,
    PRIMARY KEY (user_id, activity_id)
) PARTITION BY HASH (user_id);

CREATE TABLE user_activity_p0
PARTITION OF user_activity
FOR VALUES WITH (MODULUS 4, REMAINDER 0);

CREATE TABLE user_activity_p1
PARTITION OF user_activity
FOR VALUES WITH (MODULUS 4, REMAINDER 1);

CREATE TABLE user_activity_p2
PARTITION OF user_activity
FOR VALUES WITH (MODULUS 4, REMAINDER 2);

CREATE TABLE user_activity_p3
PARTITION OF user_activity
FOR VALUES WITH (MODULUS 4, REMAINDER 3);
~~~

With 4 partitions, each partition receives a subset of `user_id` values according to PostgreSQL's hash rule. Queries with an equality predicate on `user_id` can prune down to the corresponding partition. Exact syntax and distribution behavior depend on the DBMS.

### 6.1. Benefits of Hash

- Spreads many keys across a fixed number of partitions.
- Can reduce per-partition size compared to a single large table.
- Well suited for equality lookups on the key or a set of keys.
- Avoids pre-declaring every distinct value as in List partitioning.
- Can help balance storage load when the key has balanced cardinality and frequency.

### 6.2. Limitations of Hash

- Does not preserve key ordering; range queries generally do not benefit as with Range partitioning.
- Queries without a predicate on the partition key may have to open every partition.
- A hot key still always maps to a single partition; hashing does not split one single value across multiple partitions.
- Changing the partition count may require data redistribution or a migration workflow.
- Even distribution by row count does not guarantee even distribution by row size or processing cost.

Hash partitioning on `tenant_id` can distribute many tenants across partitions, yet one massive tenant still concentrates in a single partition. If a few tenants generate most of the load, measure skew and consider dedicated strategies such as time-based subpartitioning, isolating large tenants, or custom sharding designs.

### 6.3. Choosing the Number of Partitions

The partition count should balance distribution against overhead:

- Too few partitions: each partition remains large and resources may be underutilized.
- Too many partitions: metadata, planning, opening indexes, and maintenance incur extra cost.
- Partition count should fit value volume, key distribution, node count, or system parallelism.
- Changing partition count later may require moving data and updating applications/metadata.

Do not pick the partition count solely equal to CPU core count. Partitioning is a data organization choice; execution parallelism is a separate execution decision depending on the DBMS.

## 7. Comparing Range, List, and Hash

| Criterion | Range | List | Hash |
|---|---|---|---|
| Splitting method | Contiguous value intervals | Enumerated value groups | Hash of key |
| Suitable access pattern | Time ranges, ID ranges, dates | Filtering by region or discrete group | Equality lookups by key, spreading many keys |
| Data ordering | Range-based locality | Grouped by value | Does not preserve key order |
| Partition pruning | Strong for range predicates on partition key | Strong for listed values | Strong for matching predicates on hash key |
| Lifecycle management | Convenient when data expires by interval | Convenient when groups have separate lifecycles | Less convenient for time-based archival |
| Primary risks | New partitions, late-arriving data, uneven ranges | New groups, oversized groups, mutable values | Hot keys, partition count, redistribution |
| Example | Events by month | Customers by region | Activity by `user_id` |

Choose Range when range queries and retention policies are central. Choose List when value groups are stable and queries typically scope to a group. Choose Hash when distributing many keys and queries frequently filter by equality on that key.

## 8. Subpartitioning and Combining Multiple Strategies

Some DBMSs support multi-level partitioning. For example, Range by month followed by Hash by `tenant_id` within each month:

- Range on `occurred_at` bounds the time span and supports monthly deletion/archival.
- Hash on `tenant_id` divides each month's data into smaller buckets.
- Queries filtering by both month and tenant can prune at both Range and Hash levels if the optimizer supports it and predicates match.

Conceptual example:

~~~text
events
├── events_2026_11  [Range: month 11]
│   ├── hash_0      [Hash: tenant]
│   ├── hash_1
│   ├── hash_2
│   └── hash_3
└── events_2026_12  [Range: month 12]
    ├── hash_0      [Hash: tenant]
    ├── hash_1
    ├── hash_2
    └── hash_3
~~~

Subpartitioning can improve data organization when two distinct access patterns matter, but the physical partition count grows as the product of partitions at each level. With 36 months and 16 hash partitions per month, there are 576 child partitions. This count can create substantial overhead.

Not all DBMSs support the same combinations or the same level of pruning. Verify syntax, limits, and actual plans. Before adopting subpartitioning, compare it against a single partition key paired with suitable indexes.

## 9. How Does Partition Pruning Work?

Partition pruning is the ability to eliminate partitions that cannot contain rows matching the predicates. The optimizer uses the partition key and boundaries to deduce the data scope that must be accessed.

Example with Range on `occurred_at`:

~~~sql
SELECT event_id, event_type
FROM events
WHERE occurred_at >= TIMESTAMPTZ '2026-11-10 00:00:00+00'
  AND occurred_at <  TIMESTAMPTZ '2026-11-12 00:00:00+00';
~~~

If the table is partitioned by month, the query only needs data in November and can skip partitions for other months. If the query interval crosses a month boundary, two or more partitions may need to be accessed.

### 9.1. Predicates Must Be Compatible with the Partition Key

The query:

~~~sql
WHERE occurred_at >= :from_time
  AND occurred_at < :to_time
~~~

directly expresses a range on the partition key. This is usually the easiest form to prune.

In contrast:

~~~sql
WHERE DATE(occurred_at) = DATE '2026-11-19'
~~~

applies a function to the partition key. Some optimizers can rewrite expressions, but you should not assume pruning always happens. Writing a half-open range condition on the raw column is generally clearer:

~~~sql
WHERE occurred_at >= TIMESTAMP '2026-11-19 00:00:00'
  AND occurred_at <  TIMESTAMP '2026-11-20 00:00:00'
~~~

Ensure both bounds are computed in the proper business timezone if the column is a timezone-aware timestamp.

### 9.2. Predicates on Non-Partition-Key Columns

If the table is Range-partitioned by `occurred_at` but the query only has:

~~~sql
WHERE tenant_id = 77
~~~

the optimizer cannot eliminate partitions based on `tenant_id` without an applicable inference relationship. It may have to access every partition and then use local indexes or scan each partition to find the tenant.

This does not mean the query is inevitably slow: an index on `tenant_id` in each partition can still locate data quickly. However, the number of partitions opened and planned remains a factor to measure.

### 9.3. Static and Runtime Pruning

Some DBMSs can determine which partitions to access during planning (static pruning). In other cases, parameter values are only known at execution time, so pruning occurs at runtime or execution time. This capability depends on the DBMS, version, prepared statements, joins, and how parameters are passed.

When using prepared statements, check actual plans with representative parameters. Do not assume every generic plan prunes the same way as a custom plan optimized per parameter set.

### 9.4. Verifying Pruning

In the execution plan, look for:

- Number of partitions listed or actually accessed.
- Removed/pruned partitions, if displayed by the tool.
- Which partitions show scan operators.
- Row counts and buffers per partition.
- Planning time when there are many partitions.

Field names differ by DBMS. Do not judge merely from the parent table name in SQL; read the plan to confirm partition pruning actually took place.

## 10. Indexes on Partitioned Tables

Partitioning and indexing solve two different problems:

- Partitioning divides the data scope and can eliminate irrelevant partitions.
- Indexes locate rows within the data scope the query must access.

A partitioned table usually still needs indexes inside each partition. For instance, an `events` table partitioned by month where monthly queries filter by `tenant_id` and `event_type`. An index on `(tenant_id, event_type, occurred_at)` or another suitable column order can locate rows within the pruned partition.

### 10.1. Local Indexes

A local index is attached to a single partition. Each partition has its own index structure. Advantages:

- Easy to maintain or rebuild per partition.
- When dropping/detaching a partition, its corresponding index can be handled alongside the partition.
- Each index is smaller than a full-table index in many cases.

Disadvantages:

- Multi-partition queries may have to access multiple indexes.
- Each partition needs its own statistics and index structure.
- If a query does not prune, the overhead of opening and searching across many indexes can increase.

### 10.2. Global Indexes

Some DBMSs support global indexes spanning multiple partitions. A global index can be useful when queries look up a key that does not include the partition key. However, global indexes can complicate drop/truncate/switch partition operations because consistency must be maintained between the index and the partitions.

Not every DBMS supports global indexes for all partition types. For example, in PostgreSQL, unique indexes on a partitioned table must include all partition key columns; there is no general global index in the way Oracle or certain other systems support. Check version-specific documentation.

### 10.3. Unique Indexes and Primary Keys

Partitioning can affect how `PRIMARY KEY` and `UNIQUE` are enforced:

- If uniqueness is checked only within each partition, the same value could appear in multiple partitions.
- To guarantee table-wide uniqueness, the DBMS may require unique keys to include the partition key or require a global index.
- Foreign keys referencing a partitioned table may have product-specific restrictions.

In PostgreSQL, `PRIMARY KEY`/`UNIQUE` constraints on a partitioned table must include all partition key columns so the system can enforce uniqueness across partitions without a global index. For example, if partitioning by `occurred_at`, `PRIMARY KEY (event_id)` does not meet this requirement; `PRIMARY KEY (occurred_at, event_id)` is valid, though it does not guarantee `event_id` is globally unique across the table if the same ID occurs at different timestamps.

If business rules require globally unique `event_id`, a separate registry table or another identifier mechanism can be used depending on the architecture and DBMS. Never drop uniqueness constraints merely to bypass partitioning restrictions.

## 11. Partition-Wise Joins and Multi-Table Queries

When two tables are compatibly partitioned on the join key, some DBMSs can execute a partition-wise join: joining corresponding partition pairs rather than combining all data through a large intermediate set.

Commonly required conditions:

- Both tables have compatible partitioning by key and boundaries.
- The join condition expresses a relationship on the partition key.
- The optimizer supports partition-wise joins and configuration permits it.
- Other predicates do not prevent partition inference.

For example, `orders` and `order_items` both Range-partitioned by `order_date` or a suitable time key. A query filtering on one month and joining on `order_id` can process only the matching partitions if the design and DBMS allow it.

If two tables are partitioned on different keys, the join may have to open many partitions and exchange more data. Partitioning does not automatically make joins faster; inspect the plan, row counts per partition, hash/sort spills, and intermediate data volumes.

## 12. Managing Data Lifecycle with Partitions

A major advantage of Range partitioning is managing data over time. Instead of deleting rows one by one:

~~~sql
DELETE FROM events
WHERE occurred_at < TIMESTAMPTZ '2025-01-01 00:00:00+00';
~~~

you can detach or drop pre-2025 partitions if the retention policy allows. Partition operations usually reduce processing volume compared to `DELETE` over millions of rows, though locking, logging, replication, and data preservation requirements differ by DBMS.

A retention workflow:

1. Identify retention duration and expired partitions.
2. Verify whether partitions contain retained data, late-arriving data, or legal-hold data.
3. Detach or archive partitions using the DBMS's mechanism.
4. Verify the archive is readable and restorable.
5. Drop the partition after retention conditions are fulfilled.
6. Monitor storage, metadata, and replication.

Never drop a partition based solely on its name or creation date. Check actual boundaries, time zones, and retention policies.

### 12.1. Creating Future Partitions

For time-based data, partitions must be created before a new period arrives. An operational job can pre-create one or several months ahead. Alert if future partitions have not been created, or if `INSERT` starts landing in the default partition or failing.

### 12.2. Archiving and Detaching

Detaching a partition can convert data into an independent table for compression, moving to other storage, or separate backup. Online/concurrent operations and lock requirements vary by DBMS. Read version documentation and measure lock duration on the parent table.

## 13. Data Distribution and Handling Skew

Partitioning does not guarantee every partition has equal size or load.

### Range Skew

If new data always concentrates in the current interval, the latest monthly partition may be larger than historical partitions. This can be normal for time-series data. However, if a period experiences a volume spike, monitor storage and write load.

### List Skew

One region or tenant may account for most of the dataset. List partitioning by region then produces one huge partition and several small ones. Inspect row counts, sizes, and throughput per group.

### Hash Skew

Hash helps distribute many key values, but cannot split a single hot key across multiple partitions. If one tenant owns 40% of the data, that entire tenant still maps to a single hash partition. Inspect top keys, MCVs, NDV, and row counts per partition.

### Do Not Measure Row Count Alone

Two partitions with identical row counts can differ in size if payload widths differ. Processing costs can also diverge if one group experiences heavy index lookups, large JSON payloads, or frequent updates. Monitor:

- Row count and storage size per partition.
- Page count and index size.
- Read/write ratio and throughput.
- CPU, I/O, cache hit rate, and wait events.
- Partitions accessed per query.
- p95/p99 latency by tenant, region, or time range.

## 14. Example: Choosing a Strategy by Workload

Suppose a system stores payment transactions:

- Reports commonly fetch transactions by date range.
- Support services look up by `transaction_id`.
- Some reports filter by `merchant_id` and date range.
- Data older than 7 years is archived.
- A few merchants have much higher volume than others.

### Option: Range by Time

Partition by `created_at` monthly or quarterly:

- Daily/monthly reports can prune partitions.
- 7-year retention can drop/archive old partitions.
- Single `transaction_id` lookups may have to open many partitions without a time predicate or global index.

### Option: Hash by `transaction_id`

Hash by `transaction_id` distributes rows across multiple partitions:

- Lookups by `transaction_id` can prune if the DBMS supports hash pruning.
- Time-based reports may have to access many partitions.
- Time-based archival is harder because data from multiple years is scattered across hash partitions.

### Option: Range by Time, Index by Merchant

Partition by `created_at`, creating local indexes suited to `merchant_id` and `created_at`:

~~~sql
CREATE INDEX payments_merchant_created_idx
ON payments (merchant_id, created_at);
~~~

Queries by merchant and time can prune partitions by time and then search by merchant within each partition. `transaction_id` lookups without `created_at` may still search across multiple partitions; evaluate the frequency and latency requirements of this use case.

### Option: Subpartitioning

Range by month then Hash by `merchant_id` can split each month into smaller parts. However, a large merchant still sits in a single hash remainder within each month, and the physical partition count increases. If a hot merchant is the bottleneck, a dedicated strategy for that merchant or an additional distribution key may be needed; do not add a partition level merely to have more partitions.

The final choice depends on query proportions, retention, merchant distribution, and DBMS capabilities. Benchmark each option with a representative workload rather than comparing only a single reporting query's runtime.

## 15. Common Design Mistakes

- **Partitioning on a column absent from queries.** Most queries must open all partitions and get no pruning.
- **Creating too many small partitions.** Metadata, planning, and maintenance increase while each partition lacks enough data to provide benefit.
- **Creating too few large partitions.** Maintenance and retention remain costly, and range queries may read too much data.
- **Hashing on a key with hot keys.** A hot value still concentrates on one partition.
- **List partitioning on a frequently changing status.** Rows must migrate across partitions whenever status changes.
- **Failing to pre-create future partitions.** `INSERT` fails or piles into the default partition.
- **Using the default partition as long-term storage.** Unexpected data is hidden and the default partition bloats.
- **Overlooking unique key limits.** Table-wide uniqueness guarantees can be inadvertently lost.
- **Assuming all indexes are global.** Many DBMSs only provide local indexes or require the partition key in unique indexes.
- **Ignoring skew.** One oversized or overheated partition becomes a bottleneck.
- **Assuming partitioning always speeds things up.** Planning overhead and multi-partition access can slow queries down.
- **Dropping partitions without checking retention.** Late-arriving data or business-retained data can be lost.

## 16. Partitioning Design and Verification Process

1. **Collect workload.** Identify frequent queries, filters, joins, sorts, frequencies, p95/p99 targets, and read/write ratios.
2. **Define goals.** Is partitioning for query pruning, retention, maintenance, load distribution, or data isolation?
3. **Choose partition key.** Favor columns appearing in critical predicates, stable over time, with suitable distribution.
4. **Choose strategy.** Range for intervals, List for discrete groups, Hash for key distribution; consider subpartitioning only with two clear requirements.
5. **Estimate sizing.** Calculate rows/storage per partition, current partition count, and total partitions over the full retention window.
6. **Design indexes and constraints.** Determine local/global indexes, unique keys, primary keys, foreign keys, and DBMS constraints.
7. **Design operations.** Schedule new partition creation, late-arriving data handling, default partition management, archival, detaching, and dropping.
8. **Verify pruning.** Run `EXPLAIN` with representative predicate forms and parameters; confirm how many partitions are actually accessed.
9. **Measure distribution and skew.** Compare row counts, sizes, index sizes, CPU, I/O, and throughput per partition.
10. **Benchmark full workload.** Measure p50/p95/p99, planning time, execution time, I/O, cache, and write impact.
11. **Verify correctness.** Check boundaries, `NULL` values, out-of-range data, unique/FK constraints, and cross-partition queries.
12. **Deploy with monitoring.** Track pruning, default partition growth, oversized partitions, partition creation jobs, and insert errors.

## 17. Differences Across DBMSs

Range, List, and Hash concepts are widespread, but implementation capabilities differ:

| DBMS | Support and Points to Check |
|---|---|
| PostgreSQL | Declarative partitioning supports RANGE, LIST, HASH; partitioned indexes and constraints have specific rules; unique constraints on partitioned tables must include the partition key; supports partition pruning and partition-wise joins under matching conditions |
| MySQL | Partitioning offers RANGE, LIST, HASH, and KEY methods; has restrictions on foreign keys, unique keys, and storage engines; verify rules requiring partition expression columns in every unique key and version-specific pruning support |
| SQL Server | Partition functions/schemes split data by RANGE and boundaries; partition switching and aligned indexes help lifecycle management; do not assume List/Hash partitioning equivalent to PostgreSQL syntax |
| Oracle | Supports multiple partitioning types such as range, list, hash, and composite; provides local/global indexes and maintenance options; check feature licensing and version support |

Never copy DDL between DBMSs without verification. In particular, uniqueness enforcement, foreign keys, global indexes, partition switching, and runtime pruning can differ significantly.

## 18. Pre-Production Partitioning Checklist

- [ ] The partition key appears in critical queries and is stable over time.
- [ ] Range/List/Hash strategy matches access patterns and retention.
- [ ] Partition size and count stay within verified operational limits.
- [ ] Handling of late-arriving data and out-of-bounds values is defined.
- [ ] New partition creation is scheduled with alerts for missing partitions.
- [ ] Default partition is monitored and has a cleanup procedure.
- [ ] Indexes are designed for queries within individual partitions.
- [ ] `PRIMARY KEY`, `UNIQUE`, and `FOREIGN KEY` still enforce global requirements properly.
- [ ] Partition pruning has been verified via execution plans.
- [ ] Number of partitions accessed has been measured for queries both with and without the partition key.
- [ ] Skew in row count, storage size, CPU, and I/O has been checked.
- [ ] Partition-wise joins have been evaluated where multiple tables interact.
- [ ] Archive, detach, drop, and data recovery procedures exist.
- [ ] Read/write workloads have been benchmarked before and after partitioning.
- [ ] Applications, ORMs, migrations, and operational tools understand the partitioned table structure.

Range, List, and Hash partitioning are three ways to organize data for different access patterns. Range fits interval queries and time-based lifecycles; List fits stable, discrete value groups; Hash fits distributing many keys and equality lookups on the partition key. Effectiveness depends on pruning capability, per-partition indexes, data distribution, and DBMS implementation. Start from the workload, design clear boundaries and constraints, and verify using execution plans, accessed partition counts, latency, and operational cost before rolling out to production.
