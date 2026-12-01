# Choosing a Partition Key and Handling Skewed Data Distributions

## Why Does the Partition Key Determine Performance?

Data partitioning divides a large table or dataset into smaller segments according to a rule. Applications can still query the logical table as a unified object, while the DBMS only needs to access relevant partitions when query predicates allow eliminating unneeded parts. Partitioning also supports data lifecycle management, maintenance, and certain parallelization strategies.

Design effectiveness depends heavily on the partition key. This key determines which partition each row lands in, how many partitions queries can prune, whether data and write load stay balanced, and how convenient maintenance or old-data deletion is.

A good partition key balances several objectives:

- Frequent queries can filter on the key to achieve partition pruning.
- Data is distributed evenly enough by row count, storage size, and access load.
- A few popular values do not funnel all work into a single hot partition.
- Partition count does not grow so large that it creates planning, metadata, and operational overhead.
- The key is immutable, meaningful across the data lifecycle, and compatible with integrity constraints.
- Writes, updates, joins, and maintenance execute at acceptable cost.

No single partition key is optimal for every workload. A key well suited for time-based queries can create a write hotspot on the current partition. A hash key can distribute evenly yet fails to prune time-range queries. A tenant key supports data isolation, yet one massive tenant can create severe load skew.

Within **DATABASE_PERFORMANCE**, choosing a partition key must rest on load measurements, statistics, execution plans, and data access mechanisms. This lesson guides you through evaluating candidate keys, measuring skew, identifying hot partitions, choosing range/hash/list or multi-level partitioning, and verifying gains and costs after changes.

## Distinguishing Partitioning, Fragmentation, and Sharding

DBMSs use different terminology and implementations, but conceptually they can be distinguished:

- **Partitioning:** dividing a table or dataset into partitions by rule, typically managed within a single DBMS or cluster.
- **Sharding:** distributing data across multiple independent nodes or shards; the application or coordinator layer may need to route queries to shards.
- **Sharding key:** the key determining which shard owns a record; issues of even distribution, hot keys, and routing capability are similar, with added network and distributed operations overhead.
- **Subpartitioning:** further splitting a partition into smaller segments according to a second rule if supported by the DBMS.

Partitioning within a single server does not automatically increase that machine's total CPU, RAM, or I/O capacity. It can reduce the volume of data scanned, ease data management, and enable parallel processing, yet all partitions can still contend for the same physical resources. If the bottleneck is a single node's hardware limit, evaluate an appropriate scaling architecture instead of expecting partitioning alone to solve it.

## Partition Keys and Access Patterns

### Start from the Real Workload

Before selecting a key, gather the primary queries and operations:

- Queries filtering by tenant, customer, region, date, or status.
- Queries reading by time intervals and queries fetching latest records.
- Frequent joins and join-link columns.
- Frequency of `INSERT`, `UPDATE`, `DELETE`, and when writes occur.
- Retention, archival, backup, restore, and maintenance tasks.
- Data size, growth rate, and retention period.
- Distribution of row counts and bytes across each candidate key value.
- Distribution of QPS/TPS, CPU, I/O, and latency by key or partition.

Do not pick a partition key merely because a column has many distinct values. High cardinality does not guarantee even distribution. A key with millions of distinct values where most rows cluster around a handful of values still produces skew. Conversely, a low-cardinality key may distribute very evenly yet create too few partitions to leverage parallelism or lifecycle management.

### Criteria for Evaluating Candidate Keys

| Criterion | Question to Answer | Risk If Unsuitable |
|---|---|---|
| Partition pruning | Do common queries filter on the key? | Must open many or all partitions |
| Row distribution | Are row counts balanced across partitions? | Some partitions grow huge |
| Byte distribution | Is data size balanced across partitions? | One partition holds wide rows or large payloads |
| Load distribution | Are QPS, writes, CPU, and I/O concentrated? | Hot partition or hot key |
| Cardinality | Are there enough values for a sensible partition count? | Too few or too many partitions |
| Stability | Does the key change during a row's lifecycle? | `UPDATE` may have to move rows across partitions |
| Join locality | Do frequently joined tables use compatible keys? | High shuffle, network, or multi-partition access cost |
| Data lifecycle | Can data be archived or dropped by this key? | Complex retention, expensive bulk deletes |
| Uniqueness constraints | Are primary key/unique constraints compatible? | Hard to enforce desired uniqueness |
| Operability | Can partitions be pre-created, monitored, and maintained? | Errors when new data exceeds bounds or metadata overload |

A good key typically serves both critical read paths and some administrative workflows. However, one partition key does not need to optimize every query; local indexes, auxiliary tables, or separate storage structures can serve secondary access patterns.

### Choose a Stable Key with Business Meaning

The partition key should generally remain immutable over a row's lifetime. If a row frequently changes its partition key, the DBMS may have to move the row from one partition to another. In some DBMSs, updating the partition key may be restricted or executed as a delete plus re-insert, affecting locks, triggers, replication, and transactions.

For example, `created_at` typically never changes after event creation, fitting time-based partitioning. `status` frequently transitions from `NEW` to `PROCESSING` to `COMPLETED`, so partitioning by `status` can cause constant row movement. `tenant_id` is usually stable, though unusually large tenants must be checked.

Do not use a nullable column or dirty values without defining rules for `NULL`s, out-of-domain values, and default partitions. Such values can pile into one partition or cause write failures when no matching partition exists.

## Common Partitioning Strategies

### Range Partitioning

Range partitioning divides data by contiguous intervals, commonly timestamps or increasing numbers.

Example partitioning an events table by month:

~~~sql
-- Illustrative PostgreSQL-style syntax
CREATE TABLE events (
    event_id BIGINT NOT NULL,
    tenant_id BIGINT NOT NULL,
    event_time TIMESTAMP NOT NULL,
    event_type VARCHAR(40) NOT NULL
) PARTITION BY RANGE (event_time);

CREATE TABLE events_2026_11
PARTITION OF events
FOR VALUES FROM ('2026-11-01') TO ('2026-12-01');

CREATE TABLE events_2026_12
PARTITION OF events
FOR VALUES FROM ('2026-12-01') TO ('2027-01-01');
~~~

Advantages:

- Time-range queries can eliminate out-of-range partitions.
- Easy retention management via detach/drop partition where supported by the DBMS.
- Older partitions can be placed on cheaper storage tiers.
- Scheduled creation of new partitions keeps growth manageable.

Risks:

- New data typically concentrates in the current partition, creating a hot partition.
- Queries lacking time predicates may have to access many partitions.
- Intervals too small create too many partitions; intervals too large make each partition heavy.
- Late-arriving data or unexpected timestamps require matching partitions.
- Delayed partition creation jobs can cause `INSERT` failures or dump rows into a default partition.

Range partitioning fits when queries and data lifecycle have a clear time dimension. It does not automatically balance write load if all new writes land in the current interval.

### Hash Partitioning

Hash partitioning applies a hash function to the key to spread rows across a fixed number of partitions. If the key has sufficiently diverse distribution and a good hash function, row counts can be more balanced than range or list.

Conceptual example:

~~~text
partition_number = HASH(tenant_id) MOD partition_count
~~~

Actual syntax depends on the DBMS. Some products specify bucket counts or modulus/remainder pairs; some manage hash partitions automatically.

Advantages:

- Distributes diverse keys across multiple partitions.
- Can prevent all new records from hitting a single sequential region.
- Equality lookups on the hash key can pinpoint one or a small set of partitions.
- Useful when the workload primarily looks up rows by the distribution key.

Risks:

- Range queries generally cannot prune partitions effectively.
- Queries omitting the partition key may have to access all partitions.
- If one specific key generates most of the load, hashing does not split that hot key.
- Changing the partition count alters mappings and may require data redistribution depending on the system.
- Hash partitioning does not automatically solve large joins unless tables are compatibly distributed.

Hashing `tenant_id` can balance many tenants, yet if a single tenant generates most transactions, all load for that tenant still lands in the same partition. This is key-level skew even when the hash function distributes distinct values evenly.

### List Partitioning

List partitioning assigns specific values or groups of values to individual partitions, commonly for regions, data types, or business units.

Conceptual example:

~~~sql
-- Illustrative syntax; partition definitions depend on the DBMS
CREATE TABLE sales (
    sale_id BIGINT,
    region_code VARCHAR(10),
    sale_time TIMESTAMP
) PARTITION BY LIST (region_code);
~~~

Advantages:

- Easy to isolate data by business group.
- Queries filtering an exact region prune cleanly.
- Different storage or security policies can be applied per group.

Risks:

- The value set can evolve and require configuration updates.
- One large region or category can become a hot partition.
- Queries without a region filter may scan many partitions.
- A new value without a matching partition can be rejected or land in the default partition.

Do not use list partitioning on a heavily skewed attribute without a strategy for large groups. Creating one partition per customer can generate excessive objects and metadata overhead when customer counts are huge.

### Composite and Subpartitioning

Some DBMSs support multi-level partitioning or composite keys. For example, first-level partitioning by time, then splitting each partition by hash of `tenant_id`. Concept:

~~~text
events
  ├── range(event_time): 2026-11
  │      ├── hash(tenant_id): bucket 0
  │      ├── hash(tenant_id): bucket 1
  │      └── ...
  └── range(event_time): 2026-12
         ├── hash(tenant_id): bucket 0
         ├── hash(tenant_id): bucket 1
         └── ...
~~~

This preserves time-based pruning while spreading multiple tenants within each interval. However, it multiplies child partition counts and complicates administration, backups, restores, and queries. DBMSs may limit subpartitioning types, depth, or combinations of range/hash/list.

A composite partition key can also be multiple columns within a single range/list rule. Never assume all engines share identical syntax or pruning behavior. Consult documentation and execution plans for the exact version in use.

## Measuring Skewed Data Distributions

### Distinguishing Row-Count Skew from Storage-Size Skew

One partition having the same row count as another does not guarantee equal storage size. Rows vary in size due to JSON, text, blobs, or variable-length columns. Measure at least:

- Row count per partition.
- Bytes or storage footprint per partition.
- Page count and index utilization.
- Growth rate over time.
- Read/write counts, QPS/TPS, and I/O per partition.
- CPU, latency, and queuing per partition if exposed by the system.

For example, partition A holds 10 million tiny rows while partition B holds 4 million rows with large payloads. Counting rows alone leads to wrong conclusions about storage balance.

### Quantitative Skew Metrics

Start with the ratio between the largest partition and the median:

~~~text
skew_ratio = max(partition_size) / median(partition_size)
~~~

If `skew_ratio` is near 1, partition sizes are fairly balanced. If high, investigate the cause. The median is usually more informative than the mean when a few extreme partitions exist.

You can also use the coefficient of variation:

~~~text
CV = standard_deviation(partition_sizes) / average(partition_sizes)
~~~

A low CV indicates relatively uniform sizes; a high CV indicates wide dispersion. There is no universal threshold across all systems. Track trends over time against operational targets.

Measure load skew separately:

~~~text
load_skew_ratio = max(partition_QPS) / median(partition_QPS)
~~~

One partition can be large yet rarely touched; another can be small yet absorb most writes and become a hotspot. Storage skew and load skew are two distinct problems.

### Querying Key Distribution Statistics

If the partition key is `tenant_id`, analyze row counts and shares per tenant:

~~~sql
SELECT
    tenant_id,
    COUNT(*) AS row_count
FROM events
GROUP BY tenant_id
ORDER BY row_count DESC
FETCH FIRST 20 ROWS ONLY;
~~~

This measures key-level data distribution, which does not always mirror physical partition size. If hash-partitioned by `tenant_id`, map each tenant to the physical partition chosen by the engine. If partitioned by time, measure across time intervals and tenant groups together to spot combinations creating load skew.

Measuring over time also matters. One tenant may look small in total volume yet trigger a write burst within a single hour. Use measurement windows short enough to catch peak spikes yet long enough to avoid random noise.

## Identifying Types of Skew and Hot Partitions

### Key-Value Skew

Some values appear far more often than others. For example, the largest tenant accounts for 40% of rows, or one category holds most products.

With hash partitioning on `tenant_id`, that massive tenant still lands in one partition. Hashing distributes distinct keys evenly, not individual values. That is why histograms and per-key frequencies matter, not just distinct value counts.

Options to consider:

- Split large tenants into multiple sub-buckets.
- Use a composite key combining `tenant_id` with a stable spreading component.
- Isolate large tenants' workload or data into dedicated tables/partitions.
- Use subpartitioning if supported by the DBMS.
- Route large tenants with a custom strategy when sharding architecture permits.

Every approach must ensure tenant queries can still locate the relevant buckets. Adding buckets while forcing every query to scan all buckets may ease write skew at the expense of read cost.

### Hot Partitions from Monotonically Increasing Keys

Range partitioning on timestamps typically sends all new records to the current partition. Under heavy writes, the current partition can become a hotspot for page latches, index contention, WAL/logging, or I/O, while older partitions sit mostly read-only.

Mitigations:

- Split the current time partition into hash buckets by tenant or another spreading key.
- Distribute writes across multiple shards or nodes if write capacity must scale horizontally.
- Design indexes to avoid concentrating updates into the exact same page range if the engine suffers contention.
- Use batch inserts and tune concurrency to system capacity.
- Measure lock time, latches, log flushes, and I/O separately to isolate the true bottleneck.

Do not blindly switch to hash partitioning. If read workloads primarily filter by time ranges, losing partition pruning can spike read cost. Time-based range subpartitioned by tenant hash is one option, provided overhead and partition counts are evaluated.

### Hot Keys and Hot Rows

A hot key is a key value accessed frequently; a hot row is a specific row read or updated concurrently by many transactions. Both can happen inside the same partition, yet they are not identical.

For example, many transactions update the balance of a single account. Partitioning by `account_id` does not resolve contention on that single row. You may need to redesign the update flow, use queues, batch transactions, shard counters across buckets, or alter the data model.

If partitioning merely relocates storage while all transactions still update the exact same row, lock contention remains. Inspect wait events, lock graphs, lock hold durations, and update rates per key.

### Skew from NULL or Default Values

If the partition key is frequently `NULL` or uses a sentinel default like `UNKNOWN`, rows can pile into one special partition. Measure the share of `NULL` and default values before rollout.

Options:

- Enforce valid partition key values with `NOT NULL` if business rules permit.
- Define a dedicated `NULL`/default partition and monitor its size and load separately.
- Assign valid partitioning values at the write layer when clear rules exist.
- Never replace `NULL` with a single shared constant if doing so lumps unrelated entities into one hot partition.

### Skew from Late-Arriving or Backdated Data

An event system may receive delayed events, historical imports, or updates to prior periods. If partitioned by `event_time`, writing into old partitions scatters write load and raises index/maintenance cost. If partitioned by `ingestion_time`, business queries filtering by `event_time` may fail to prune effectively.

Distinguish event time (when the event occurred) from ingestion time (when the system received the record). Pick the key matching query and retention goals. If both matter, store both columns, add suitable indexes, or partition/subpartition on one key and index the other.

## Partition Pruning and Partition Keys

### How Does Partition Pruning Work?

Partition pruning is the DBMS's ability to eliminate partitions that cannot hold rows matching query predicates. With range partitioning on `event_time`, a query with a specific time condition may open only partitions intersecting that range.

Example:

~~~sql
SELECT event_id, event_time, tenant_id
FROM events
WHERE event_time >= TIMESTAMP '2026-11-01 00:00:00'
  AND event_time <  TIMESTAMP '2026-12-01 00:00:00';
~~~

With monthly partitions, the query may touch only the November partition. Verify from the actual execution plan that the other partitions are eliminated.

If the query lacks a predicate on the partition key, the DBMS may have to open or scan many partitions. In some engines, dynamic pruning can happen when partition key values arrive from a join or runtime parameter; exact support depends on the DBMS and version.

### Query Predicates Must Match the Partition Key

Filter predicates should compare the partition key directly against constants or compatibly typed parameters. Functions or conversions on the column can impede pruning if the optimizer cannot rewrite the expression.

For example, instead of filtering with `DATE` on `event_time`, use a half-open time interval with matching boundaries. Likewise, bind parameters with the right timestamp type and business timezone.

With composite partition keys, queries must provide sufficient predicates for effective pruning per engine rules. If partitioned by `tenant_id` and time, filtering only `tenant_id` may prune some branches while still reading many time partitions; filtering only time may read every tenant bucket in that interval.

### Verifying Pruning in Plans

In execution plans or runtime stats, look for:

- Planned partition scan count.
- Actually opened or scanned partition count.
- Pruned partitions.
- Rows read and returned per partition.
- Full partition scans caused by missing predicates.
- Whether partition key predicates undergo casts or function wrapping.
- Whether joins trigger dynamic pruning.

Field names and presentation vary by product. Use `EXPLAIN`/actual plans or monitoring tools specific to your DBMS.

## Partitioning and Indexes

### Local Indexes and Global Indexes

Some DBMSs provide local indexes where each partition owns its own index segment; some support global indexes spanning multiple partitions. Layout affects queries, uniqueness, rebuilds, detach/drop operations, and availability.

Local indexes are generally convenient when maintaining or dropping a partition, because the index lives alongside that partition. However, queries omitting the partition key may have to probe many local indexes. Global indexes aid cross-partition lookups, yet complicate partition maintenance; some engines require updating or rebuilding global indexes when detaching/dropping partitions.

Never assume local/global indexes share identical names or behavior across PostgreSQL, Oracle, SQL Server, MySQL, and distributed DBMSs. Verify the exact capabilities of your product and version.

### Unique Constraints and the Partition Key

Some DBMSs require unique constraints or primary keys on partitioned tables to include the partition key so uniqueness can be enforced via local indexes. Other products support global unique indexes or dedicated mechanisms.

For instance, if partitioned by `event_time` while `event_id` is table-wide unique, creating `UNIQUE(event_id)` may be restricted on some engines lacking global indexes. Depending on requirements, you may need a composite key `(event_time, event_id)`, a separate registry table, or another global ID mechanism.

Never alter primary keys just to satisfy partitioning rules without reviewing references and application contracts. Check data integrity and cross-partition uniqueness enforcement.

### Partition Key in Indexes

Indexes on frequently queried columns may still benefit from including the partition key to support pruning or efficient lookups. For example, a local index on `customer_id` inside each time partition serves `customer_id` queries once pruning narrows the time window. If a query omits time, the DBMS may have to search `customer_id` across many partitions.

Consider indexes combining the partition key and query columns, without blindly stuffing every column into every index. Measure partition accesses, page reads, lookups, and write overhead.

## Handling Skew: Practical Strategies

### Hash Subpartitioning or Bucketing

When a large tenant creates excessive load inside a partition, split that tenant's data into sub-buckets using a stable spreading key, such as a hash of `entity_id`:

~~~text
bucket = HASH(entity_id) MOD bucket_count
partition = (tenant_id, bucket)
~~~

That tenant's data is then spread across multiple buckets. Queries by tenant may have to hit all buckets belonging to that tenant, yet each bucket is smaller and write load is distributed.

Trade-offs:

- Tenant-scoped queries require fanning out across multiple buckets.
- `entity_id` queries can target a single bucket when the key is known.
- Changing `bucket_count` may require redistributing data.
- The hash function and key encoding must stay consistent across services.
- A single hot `entity_id` still maps to one bucket and can cause a hot key.

Bucketing is not free load balancing; it trades concentrated write contention for extra routing and multi-bucket reads.

### Isolating Outlier Data Groups

If one massive tenant or customer accounts for a dominant share, isolate it into a dedicated partition, table, or shard. Typical tenants share a common strategy; huge outliers get custom policies.

This allows independent resource tuning and maintenance, at the expense of query, routing, backup, and deployment complexity. Establish clear rules so applications know where data lives and ensure global queries merge results in proper order.

### Re-Choosing Range Intervals

With time-based range partitioning, oversized partitions slow down maintenance; undersized partitions inflate partition counts. Size intervals around data growth rate and common query windows—such as daily, weekly, or monthly.

If a single day generates massive volume, daily partitions can still run hot. Subpartition by hash or shorten the interval. If daily volume is low, daily partitioning creates thousands of partitions for little payoff.

### Separating Reads and Writes by Need

Some workloads write continuously to the current partition while heavily reading historical data. Offload historical queries to a separate storage tier or replica, archive old partitions, or build summary tables for reporting.

This is a larger architectural step than picking a partition key. Evaluate freshness, replication lag, consistency, and operational cost. Do not replicate data to another system before defining clear ownership of consistency.

## Example: Choosing a Key for a Multi-Tenant Events Table

Suppose an event-logging system has these traits:

- New rows arrive continuously.
- Operational queries typically filter by `tenant_id` and an `event_time` range.
- Historical reports mostly scan by time.
- Data is retained for 13 months, then archived or deleted.
- Some tenants are hundreds of times larger than average tenants.

Three options are weighed:

| Option | Advantages | Risks |
|---|---|---|
| `Range(event_time)` | Time-based pruning and convenient retention | Current partition absorbs most writes; huge tenants can dominate |
| `Hash(tenant_id)` | Spreads different tenants; tenant queries can target one partition | Large tenants remain hot; time-range history queries traverse many partitions |
| `Range(event_time) + hash(tenant_id)` | Time pruning plus spreading tenants within each interval | Many child partitions; queries hit multiple buckets and management gets complex |

If historical time-range queries dominate load and retention is critical, `Range(event_time)` is a sound starting point. If a few tenants skew write load, hash subpartitioning by tenant or entity buckets can reduce concentration. Still, test on representative data to size buckets and quantify tenant query fan-out costs.

A test evaluation can compare:

- Largest and median partition row count and size.
- QPS/TPS and p95/p99 per partition.
- Partitions pruned in tenant-and-time queries.
- I/O, CPU, lock/latch waits, and write throughput.
- Partition archive/drop durations.
- Partition count and planning overhead.
- Fan-out when querying huge tenants or global reports.

Never select an option solely on balanced row counts. The goal is balancing critical load and lowering actual query cost.

## Process for Evaluating and Verifying a Partition Key

1. **Collect workload:** query fingerprints, filter predicates, joins, sorts, read/write ratios, concurrency, and retention requirements.
2. **Profile data:** cardinality, histograms, row counts, bytes, `NULL`s, default values, and top keys by frequency.
3. **Propose candidate keys:** assess pruning, data balance, load balance, stability, uniqueness, and join locality.
4. **Simulate distribution:** estimate rows/bytes per partition alongside skew ratio, CV, and load distribution.
5. **Check hot keys:** identify which tenants, accounts, or values generate disproportionate load; distinguish hot partitions from hot rows.
6. **Run experiments:** use a representative copy of data and workload; never alter production partitioning on estimates alone.
7. **Inspect plans:** verify partition pruning, accessed partitions, rows read, and index costs.
8. **Measure resources:** CPU, I/O, latency, queues, lock/latch waits, throughput, and replication if applicable.
9. **Test operations:** new partition creation, late-arriving data, default partition, retention, backup, restore, and schema changes.
10. **Compare full workload:** reads, writes, reports, joins, archival, and large-tenant edge cases.
11. **Controlled rollout:** prepare a migration plan, integrity checks, skew monitoring, and rollback plan.
12. **Periodic review:** data and load distributions shift over time; a key that fits today can turn into a hotspot as scale grows.

## Common Mistakes

- **Choosing a key solely for high cardinality:** many distinct values do not guarantee uniform distribution.
- **Choosing `tenant_id` without measuring large tenants:** one tenant may dominate rows or load.
- **Using time-based range and ignoring the current hot partition:** all new writes may hit the exact same region.
- **Using hash and expecting range queries to prune:** hashing does not preserve time ordering.
- **Creating one partition per customer:** partition counts and metadata can explode.
- **Measuring row counts only:** ignoring bytes, IOPS, QPS, CPU, and p95/p99.
- **Confusing hot partitions with hot rows:** splitting partitions does not fix contention on the same row.
- **Adding buckets without updating queries:** queries may fan out across every bucket.
- **Omitting composite keys or tenant scope:** queries or joins may hit the wrong scope.
- **Not preparing future partitions:** `INSERT` fails or spills into the default partition.
- **Forgetting late-arriving data:** writes to historical partitions can create unexpected load.
- **Assuming partitioning increases hardware capacity:** partitions on the same node still contend for shared resources.
- **Ignoring uniqueness and indexes:** global constraints may be limited by the engine.
- **Failing to measure pruned partitions:** the table is partitioned yet queries still scan almost everything.

## Partition Key Selection Checklist

- [ ] Verified whether common queries filter on the candidate key.
- [ ] Measured cardinality and value distribution, not just distinct value count.
- [ ] Compared row counts and storage sizes across partitions.
- [ ] Measured QPS/TPS, CPU, I/O, and latency per partition or key.
- [ ] Identified hot tenants/keys and distinguished hot partitions from hot rows.
- [ ] Evaluated range, hash, list, and subpartitioning against the workload.
- [ ] Verified pruning behavior for queries both with and without the key.
- [ ] Assessed key immutability and row-movement cost.
- [ ] Checked join locality, primary key, unique constraints, and foreign keys.
- [ ] Evaluated partition count, metadata, and planning overhead.
- [ ] Prepared future partitions, default partition, and late-arriving data handling.
- [ ] Tested on representative data and load before deployment.
- [ ] Re-measured reads, writes, retention, backup/restore, and critical queries.

## Conclusion

The partition key governs where data is placed, which segments queries can eliminate, and whether load concentrates in one spot. Picking a key solely on cardinality or an isolated query easily leads to imbalanced partitions, hot partitions, or expensive fan-out.

Start from the workload and data lifecycle, measure distribution by rows, bytes, and load, and compare range, hash, list, or multi-level strategies. When skew appears, distinguish storage skew, load skew, hot keys, and hot rows before choosing a fix. Finally, use execution plans, resource metrics, and representative testing to confirm partition pruning, balance, and end-to-end workload performance after tuning.