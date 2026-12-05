# Low-cardinality keys and hot partition risks

## Learning objectives

In Apache Cassandra, the **partition key** determines how a table's data is distributed and routed across the cluster. A key with only a few distinct values, or with one value receiving most of the traffic, can cause certain partitions to grow too large or serve too many queries. This is a critical concern when designing query-driven tables with **Spring Data Cassandra**.

After this lesson, you will be able to:

- Explain the **cardinality** of a partition key and distinguish it from uniform distribution of data and traffic.
- Identify why using values like `status`, `country`, or `is_active` as a standalone partition key is often dangerous for large tables.
- Describe **hot partitions**, **large partitions**, and **hot nodes**, and how they relate without being identical.
- Design composite partition keys, time buckets, or shards in a way that still serves CQL queries.
- Evaluate the cost of solutions: increasing partition count can help spread load, but makes reads and pagination more complex.
- Apply these decisions to entity mapping, repositories, and `CassandraTemplate` in Spring Data Cassandra.

## 1. How does the partition key relate to cardinality?

In Cassandra, a table is divided into **partitions**. Rows sharing the **entire partition key value** belong to the same logical partition. Cassandra uses the partitioner to compute a **token** from the partition key; the token and replication strategy determine which replicas are responsible for that partition.

**Key cardinality** is the number of **distinct** partition key values appearing in the dataset. For a composite partition key, you must count the number of **full combinations**, not each column individually:

```text
PRIMARY KEY (status, created_at, order_id)
  -> Partition key: status
  -> E.g. 4 statuses: only about 4 partitions for the entire table.

PRIMARY KEY ((tenant_id, status), created_at, order_id)
  -> Partition key: (tenant_id, status)
  -> Each tenant has at most one partition per status.

PRIMARY KEY ((tenant_id, status, bucket_day, shard), created_at, order_id)
  -> Partition key: (tenant_id, status, bucket_day, shard)
  -> One status of one tenant is split by day and shard.
```

The examples above only illustrate the **primary key declaration** in a `CREATE TABLE` statement. `created_at` and `order_id` are **clustering columns**: they distinguish and order rows **inside the partition**, but **do not create additional partitions**.

This leads to a common design mistake: adding many clustering columns and assuming data is now distributed across more nodes. If the partition key does not change, new rows still go into the same logical partition.

### Low cardinality does not automatically mean failure

A table with a few hundred rows and sparse reads using a low-cardinality partition key can still meet requirements. Risks emerge when combined with factors such as:

- **Many rows per key:** data piles up into a huge partition.
- **Many requests targeting one key:** a single partition receives most read/write load.
- **Skewed distribution:** one value, such as `PENDING`, accounts for most of the data while other values see little traffic.
- **Unbounded growth:** the partition keeps growing because data is not partitioned over time or lacks an appropriate lifecycle policy.

Therefore, you must examine **cardinality**, **partition size**, **load skew**, and **query patterns** together. The number of key values is only an initial signal.

## 2. Why can a partition become a hotspot in a distributed system?

Suppose a Cassandra cluster has many nodes and the keyspace uses an appropriate replication factor. A partition key, such as `(tenant=T1, status=PENDING)`, is hashed into a token. Cassandra determines a **replica set** responsible for that token.

```text
Requests hitting table orders_by_status:

  (T1, PENDING) ─┐
  (T1, PENDING) ─┼──> Same partition key
  (T1, PENDING) ─┘                │
                                 v
                       Partition token
                                 │
                                 v
                       Responsible replica set
                       (e.g. N2, N5, N8)

  (T1, SHIPPED) ──────> Different token, possibly different replica set
```

Replication improves availability and supports consistency level choices, yet it **does not scatter rows of a single partition independently across all nodes**. A hot partition still concentrates work on its responsible replica set; adding nodes to the cluster does not guarantee load reduction for this partition.

### Three concepts to separate

| Concept | Symptom | Typical cause |
| --- | --- | --- |
| **Large partition** | One partition holds very many rows or has a huge byte size. | Low-cardinality key; no bucketing; long-term data accumulation. |
| **Hot partition** | One partition receives excessive read/write volume relative to desired serving capacity. | Many requests to the same key; "celebrity key"; burst traffic in a short window. |
| **Hot node** | One node carries more CPU, I/O, network, or requests than other nodes. | Can result from one or more hot partitions, skewed data/load distribution, or other operational factors. |

A partition can be **small yet hot** when constantly read/written. A partition can also be **large yet rarely accessed**; even then, it still affects reads, streaming, compaction, or data repair when needed. The two phenomena are related, but neither metric can substitute for the other.

## 3. Common pitfall example: grouping all orders by status

Suppose a multi-tenant application has a dashboard: "Show the 50 latest `PENDING` orders for the current tenant." Requests always include `tenant_id` and `status`.

An initial design might look like:

```sql
CREATE TABLE orders_by_status_bad (
    tenant_id uuid,
    status text,
    created_at timestamp,
    order_id uuid,
    customer_id uuid,
    total_amount_cents bigint,
    PRIMARY KEY ((tenant_id, status), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Reading data:

```sql
SELECT created_at, order_id, customer_id, total_amount_cents
FROM orders_by_status_bad
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND status = 'PENDING'
LIMIT 50;
```

The query is **valid and key-aligned**: the full partition key is known, and results are ordered by `created_at DESC` within the partition. The issue lies in **the stream of data flowing into the partition**.

For a large tenant, every order currently in `PENDING` shares the partition key `(tenant_id, 'PENDING')`. It does not matter that `order_id` has millions of distinct values or `created_at` varies: those are clustering columns.

If one million rows sit in this partition and each row holds roughly 500 bytes of business data, the illustrative payload data alone is roughly:

```text
1,000,000 rows × 500 bytes/row ≈ 500 MB of logical data
```

This is **not a measurement of SSTable size**; actual disk size depends on storage format, overhead, compression, tombstones, and other factors. The figure shows that a single partition alone can accumulate substantial data.

Potential consequences:

1. Repeated reads of the `PENDING` list continuously hit the same partition; many dashboard users can create a **hot read partition**.
2. If many orders are created or updated in the same status, writes concentrate on the same partition; the corresponding replicas absorb most of the write load.
3. Transitioning an order from `PENDING` to another status involves handling records in both the old-status and new-status partitions. Deleting old entries can generate **tombstones**.
4. `LIMIT 50` caps the returned row count; it does **not** solve the oversized partition or concurrent load on the same key.

**Key point:** `PRIMARY KEY ((tenant_id, status), created_at, order_id)` may be syntactically sound and fit one specific query, yet fail scalability requirements when traffic or data concentrates on a few partitions.

## 4. Diagnosing the cause before changing keys

Before adding more columns to the partition key, identify **which type of overload is occurring**.

| Real-world observation | Question to answer | Investigation direction |
| --- | --- | --- |
| Partition grows steadily over months | Is data accumulating forever under the same key? | Time buckets, TTL/retention policies, time-windowed tables. |
| High read volume on one `PENDING` key | Are reads concentrated on a small set of keys? | Sharding, appropriate caching, summaries, or precomputed results. |
| Data size is modest, yet write spikes occur | Are many events updating one partition in a short burst? | Splitting by a stable key and rate-controlling writes. |
| A few tenants dominate the system | Is `tenant_id` already in the partition key, yet still hot? | Consider adding buckets/shards for those tenants; assess skew. |
| Queries slow when filtering non-key columns | Is the query scanning/filtering lots of data to return a few rows? | Redesign table for the query; avoid defaulting to `ALLOW FILTERING`. |

In Cassandra, multiple issues can coexist. For example, the `PENDING` status can be both a hot key due to constant dashboard polling and a large partition due to unfulfilled older orders.

## 5. Technique 1: increase cardinality using data already present in queries

The simplest approach is adding an attribute to the partition key that **every request already knows** and that can divide data into reasonable groups.

Examples:

- Querying data **by user**: consider `(tenant_id, user_id)` instead of `tenant_id` alone.
- Querying data **by store**: consider `(tenant_id, store_id)` if requests carry `store_id`.
- Querying data **by order**: consider `(tenant_id, order_id)` if all line items of one order are needed.

However, do not add a column solely because it has many values. When the partition key is `(tenant_id, status, user_id)`, an API knowing only `tenant_id` and `status` will **not** be able to read a single partition across all users. The API must know `user_id` or change how data is fetched.

Rule of thumb: **higher cardinality is only valuable when queries can still route by the key and data per partition stays reasonable**. Application access patterns dictate how columns are combined.

## 6. Technique 2: split partitions by time (time bucketing)

If the application typically reads orders by day, you can add `bucket_day` to the partition key:

```sql
CREATE TABLE orders_by_status_day (
    tenant_id uuid,
    status text,
    bucket_day date,
    created_at timestamp,
    order_id uuid,
    customer_id uuid,
    PRIMARY KEY ((tenant_id, status, bucket_day), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Instead of one `(T1, PENDING)` partition growing unboundedly, you now have partitions:

```text
(T1, PENDING, 2026-11-23)
(T1, PENDING, 2026-11-24)
(T1, PENDING, 2026-11-25)
...
```

Querying a single day:

```sql
SELECT created_at, order_id, customer_id
FROM orders_by_status_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND status = 'PENDING'
  AND bucket_day = '2026-11-25'
LIMIT 50;
```

Advantage: bounds data accumulated per time interval. Trade-off: a dashboard wanting "the 50 most recent orders **across all dates**" needs to query relevant buckets sequentially; you cannot omit `bucket_day` from `WHERE` and expect Cassandra to read everything chronologically.

**Two goals to distinguish**:

- For **immutable event tables**, the bucket is usually computed from the event timestamp and never changes.
- For **current-state tables**, if an order stays `PENDING` across multiple days, bucketing by **creation day** does not automatically move it into "today's" bucket. The dashboard must know which days to read. If grouping by status-change day, changing buckets means moving the entry to a new partition, not just updating a regular column.

Choosing day, hour, or month must be based on frequency, volume, and the time window the API actually reads.

## 7. Technique 3: shard a group that is still too hot

Time bucketing alone may still fall short. A large tenant might generate hundreds of thousands of orders in a single day with status `PENDING`.

In that case, add a **shard** (also called a *salt bucket*) to split one logical group into multiple physical partitions.

### 7.1. Schema with both time bucket and shard

```sql
CREATE TABLE orders_by_status_day_shard (
    tenant_id uuid,
    status text,
    bucket_day date,
    shard int,
    created_at timestamp,
    order_id uuid,
    customer_id uuid,
    total_amount_cents bigint,
    PRIMARY KEY ((tenant_id, status, bucket_day, shard), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Suppose the application defines `SHARD_COUNT = 16`. Orders for the same tenant, status, and day are spread across shards `0` through `15`:

```text
Tenant T1 / PENDING / 2026-11-25
  shard 0  -> Partition (T1, PENDING, 2026-11-25, 0)
  shard 1  -> Partition (T1, PENDING, 2026-11-25, 1)
  ...
  shard 15 -> Partition (T1, PENDING, 2026-11-25, 15)
```

These partitions now have distinct partition key values; the partitioner can distribute them to different tokens and replica sets. Actual load spread still depends on value distribution, topology, and traffic patterns.

### 7.2. Assigning shards deterministically

A simple approach is deriving the shard from a hash of `order_id`:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.UUID;

public final class OrderPartitioning {
    private static final int SHARD_COUNT = 16;

    public static int shardFor(UUID orderId) {
        // Illustration: UUID.hashCode() is deterministic for the same UUID value.
        return Math.floorMod(orderId.hashCode(), SHARD_COUNT);
    }

    public static LocalDate dayBucket(Instant createdAt) {
        return createdAt.atZone(ZoneOffset.UTC).toLocalDate();
    }

    private OrderPartitioning() {}
}
```

Benefits of deriving the shard from the order ID:

- The same `order_id` always resolves to the same shard on retries, provided **the algorithm and shard count remain unchanged**.
- Different orders tend to land in different shards when identifiers are well distributed.
- The application can recompute the shard when updating or deleting an order's entry, given `order_id` and the remaining key components.

This is an illustrative algorithm, not a mandate to use `UUID.hashCode()`. Production systems must standardize the hash function across services/languages and verify load distribution. Do not arbitrarily change `SHARD_COUNT` from 16 to 32 for existing data: reads, updates, or deletes could look in the wrong shard. When changes are needed, use a versioned strategy, migration plan, or metadata tracking the shard scheme per data cohort.

### 7.3. Writing and reading a single shard

With `SHARD_COUNT = 16` and the `order_id` below, `Math.floorMod(orderId.hashCode(), 16)` yields `shard = 0`:

```sql
INSERT INTO orders_by_status_day_shard (
    tenant_id, status, bucket_day, shard,
    created_at, order_id, customer_id, total_amount_cents
) VALUES (
    11111111-1111-4111-8111-111111111111,
    'PENDING', '2026-11-25', 0,
    '2026-11-25T08:15:00Z',
    22222222-2222-4222-8222-222222222222,
    33333333-3333-4333-8333-333333333333,
    250000
);

SELECT created_at, order_id, customer_id, total_amount_cents
FROM orders_by_status_day_shard
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND status = 'PENDING'
  AND bucket_day = '2026-11-25'
  AND shard = 0
LIMIT 50;
```

The query above returns only **the 50 newest rows of shard 0**, not the 50 newest orders across **all 16 shards**.

### 7.4. Returning the 50 newest orders when data spans multiple shards

If the dashboard needs the 50 newest orders for **one day and one status**, the application can:

1. Issue up to 16 queries across shards `0..15` with the same `tenant_id`, `status`, and `bucket_day`.
2. Fetch the top rows from each shard ordered by `created_at DESC, order_id ASC`; to determine the top 50 for a day, taking the top 50 rows from each shard is sufficient to merge in exact order over the read set.
3. Perform an **ordered merge** (*k-way merge*) across streams, comparing both `created_at` and `order_id` to handle equal timestamps.
4. Return the top 50 rows of the merged result, while tracking pagination state per stream if reading further pages.

```text
Shard 0:  [09:10] [09:01] [08:40] ...
Shard 1:  [09:12] [09:00] [08:55] ...
Shard 2:  [09:08] [09:02] [08:48] ...
...
             \      |      /
              K-way merge
                   |
            50 newest orders
```

The added cost is clear: splitting 1 partition into 16 can lower per-partition load, yet one dashboard page can trigger 16 queries. Latency will depend on the slowest shard, concurrency level, over-fetched row count, and merge overhead.

For multi-shard pagination, **a single Cassandra query's paging state does not represent the entire merged result set**. The application must manage cursors/read state per shard along with a stable merge rule; inserts or deletes between pages also affect observed order. When shard count is high, consider bounding time windows, caching, or precomputed views if appropriate.

### 7.5. How should you choose the shard count?

There is no default shard count right for every system. You can start from targets for **maximum partition size** and **maximum load per partition**, then measure in practice.

Illustrative example: a tenant/status/day group has about **1,000,000 rows**, with average business data of **500 bytes/row**. Distributed evenly across 16 shards:

```text
Before splitting: 1,000,000 rows × 500 B ≈ 500 MB logical / partition

After splitting across 16 shards (assuming even distribution):
  1,000,000 / 16 = 62,500 rows / partition
  500 MB / 16 ≈ 31.25 MB logical data / partition
```

This is only a **row count and payload estimate**, not a "safe" size threshold or a real storage footprint measurement. A 31 MB partition can still be too hot under heavy traffic; conversely, 16 shards can cause fan-out too expensive for the API. Verify with metrics and representative load tests.

## 8. Trade-offs often overlooked

### 8.1. High-cardinality keys can still skew load

Adding `tenant_id` can create many partitions system-wide, yet if one tenant drives 90% of requests, that tenant's partition remains hot. **High cardinality does not guarantee uniform traffic distribution.**

Similarly, keying by date distributes historical data, yet almost all write requests today target the current bucket. That is why you sometimes need shards or segmentation by an appropriate business attribute.

### 8.2. Random sharding helps writes but complicates reads

Assigning a random shard on write can spread events, yet if the shard is not stored or recomputable, a request accessing **one specific event** will not know which partition to hit. Deterministic hashing by identifier is usually better for retries and updates.

However, if the primary query is **top N across the entire group**, any shard could hold the newest item: you must fan out or maintain another view. Evaluate both write and read paths before choosing sharding.

### 8.3. Key changes mean moving partitions

In `orders_by_status_day_shard`, `status` is part of the partition key. Cassandra **does not update a partition key in place** via `UPDATE ... SET status = ...`. When an order transitions from `PENDING` to `SHIPPED`, you must:

1. Identify the old entry's key, including `tenant_id`, old status, bucket, shard, `created_at`, and `order_id`.
2. Write the entry to the partition with the new status (if the new-status dashboard needs to show the order).
3. Delete the entry from the old-status partition and handle partial-failure scenarios.

Illustrative CQL operations:

```sql
INSERT INTO orders_by_status_day_shard (
    tenant_id, status, bucket_day, shard,
    created_at, order_id, customer_id, total_amount_cents
) VALUES (
    11111111-1111-4111-8111-111111111111,
    'SHIPPED', '2026-11-25', 0,
    '2026-11-25T08:15:00Z',
    22222222-2222-4222-8222-222222222222,
    33333333-3333-4333-8333-333333333333,
    250000
);

DELETE FROM orders_by_status_day_shard
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND status = 'PENDING'
  AND bucket_day = '2026-11-25'
  AND shard = 0
  AND created_at = '2026-11-25T08:15:00Z'
  AND order_id = 22222222-2222-4222-8222-222222222222;
```

These two operations require proper business mechanisms for partial writes and retries; do not treat them as an isolated relational transaction. Deletes in Cassandra can create **tombstones**; tables with frequent status transitions require monitoring tombstone counts and lifecycle policies.

### 8.4. Not every problem is solved by adding partitions

| Approach | When suitable | Cost or limitation |
| --- | --- | --- |
| **Add business attribute to key** | Requests already know the attribute, e.g. `user_id` or `store_id`. | Queries lacking that attribute may need another table. |
| **Time bucketing** | Data has a time dimension; queries are typically time-bounded. | Cross-bucket queries must aggregate multiple results. |
| **Hash sharding** | A logical group still has too much data or load after bucketing. | Reading the full group needs fan-out; shard algorithm must stay stable. |
| **Query-specific summary table** | Dashboard only needs aggregates or a few featured records. | Must maintain derived data and handle sync lag. |
| **Appropriate caching** | Many repeated reads of the same result, tolerating staleness. | Cache invalidation, stale data, and load on cache miss. |
| **Retention limits/TTL** | Historical data has a clear business expiration. | TTL creates tombstones; does not fully solve hot writes. |

Creating indexes or using `ALLOW FILTERING` does not turn a hot partition into independent partitions. Indexes may help specific queries depending on Cassandra version and index type, but you must still evaluate read paths, write costs, and load distribution.

## 9. Connection to Spring Data Cassandra

Spring Data Cassandra provides **entity mapping**, **repositories**, `CassandraTemplate`, and CQL query support. These APIs make Java code cleaner, yet **do not alter Cassandra's partition routing rules**.

### 9.1. Mapping key components accurately

For `orders_by_status_day_shard`, the composite key class should accurately describe both groups:

- **Partition key columns:** `tenant_id`, `status`, `bucket_day`, `shard`.
- **Clustering columns:** `created_at`, `order_id`.

In the mapping, use `@PrimaryKeyClass` and `@PrimaryKeyColumn` with `PrimaryKeyType.PARTITIONED` or `PrimaryKeyType.CLUSTERED`, along with `ordinal` to specify ordering. The entity holds a `@PrimaryKey` field pointing to that key class.

Abbreviated mapping structure example:

```java
@PrimaryKeyClass
public class OrderStatusKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "status", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private String status;

    @PrimaryKeyColumn(name = "bucket_day", ordinal = 2,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate bucketDay;

    @PrimaryKeyColumn(name = "shard", ordinal = 3,
        type = PrimaryKeyType.PARTITIONED)
    private Integer shard;

    @PrimaryKeyColumn(name = "created_at", ordinal = 4,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private Instant createdAt;

    @PrimaryKeyColumn(name = "order_id", ordinal = 5,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.ASCENDING)
    private UUID orderId;

    // Add constructors, getters/setters, and equals/hashCode per project conventions.
}
```

This is an **illustrative skeleton**, not a standalone compilable Java class: you need imports for annotations, data types, and the key implementation details. Most importantly, distinguish `PARTITIONED` and `CLUSTERED` components accurately.

### 9.2. Repository queries one shard when given all keys

Example query from a repository mapping entity `OrderStatusRow` and key `OrderStatusKey`:

```java
public interface OrderStatusRepository
        extends CassandraRepository<OrderStatusRow, OrderStatusKey> {

    @Query("""
        SELECT *
        FROM orders_by_status_day_shard
        WHERE tenant_id = ?0
          AND status = ?1
          AND bucket_day = ?2
          AND shard = ?3
        LIMIT ?4
        """)
    List<OrderStatusRow> findLatestInShard(
        UUID tenantId,
        String status,
        LocalDate bucketDay,
        int shard,
        int limit
    );
}
```

This method requires all of `tenant_id`, `status`, `bucket_day`, and `shard`. Spring Data does not automatically merge results from 16 shards; the application service must orchestrate queries and merge when a group-wide list is needed. For large result sets, design proper paging/cursors instead of loading everything into a `List`.

The same applies to `CassandraTemplate` or prepared CQL: parameter binding keeps queries safe and clear, yet does not eliminate fan-out cost. If business logic frequently looks up orders by `order_id`, maintain a table/access path keyed by order ID rather than reverse-searching every shard of the dashboard table.

### 9.3. Consistency levels cannot cure a hot partition

Cassandra lets you choose a consistency level for reads/writes, such as `LOCAL_QUORUM` when topology and replication factor permit. Consistency level affects how many replicas must respond, latency, and availability. **Raising consistency level does not automatically split a partition** or make a query missing its partition key efficient.

With data duplicated across multiple tables to serve different read patterns, you must also design retries, idempotency, and reconciliation. Updating two tables does not become a fully isolated ACID transaction just by sharing a repository or `CassandraTemplate`.

## 10. Validating the design with metrics

Do not set a universal rule like "a partition under X MB is always safe" or "you must have at least Y shards." Real thresholds depend on hardware, workload, row size, consistency level, replica count, compaction, and read/write ratio.

### Pre-deployment checklist

1. **List query patterns:** which partition key columns does each API know? Does it need to read multiple buckets/shards?
2. **Estimate true cardinality:** count full partition key combinations, not individual column value counts.
3. **Measure skew:** which groups account for the most data, read QPS, and write QPS? Include peak hours.
4. **Estimate growth:** rows and payload per partition per hour/day/month; factor in TTL and deletes.
5. **Test reads:** percentile latency like p95/p99, bytes read, query count on fan-out, multi-shard pagination.
6. **Test writes:** throughput, latency, timeouts, retry requirements, data skew when status transitions move partitions.
7. **Operational observability:** load distribution across replicas/nodes, partition size histograms, tombstones, compaction, and large-partition alerts.
8. **Document shard strategy:** hash function, shard count, time buckets, timezone, and schema evolution plan.

Common observation sources include driver metrics, cluster monitoring metrics, table stats, and partition distributions from Cassandra administrative tools appropriate for your version. For suspect queries, controlled tracing can clarify the execution path. Evaluate with **representative data and traffic**, because tests on a few hundred rows do not expose skew in large tenants.

### Signs a design needs revision

- Adding nodes does not speed up a group of requests hitting the same hot key.
- A few partitions stand out dramatically larger than the rest.
- A dashboard reads the same data too frequently while fan-out or tombstone costs climb sharply.
- Adding shards pushes aggregate read latency past UI requirements even though write latency drops.
- Status transitions leave stale entries in the previous partition due to incomplete retries/reconciliation.

These signals help decide whether to **adjust buckets/shards, bound read windows, introduce summary tables, or change write flows**, rather than blindly adding columns to the partition key.

## 11. Practice exercises

**Scenario A — Boolean flag:** A table stores events using `PRIMARY KEY (is_processed, created_at, event_id)`, where `is_processed` has only two values. Millions of new events arrive daily, and workers regularly read unprocessed events.

**Questions:** What is the maximum number of partition key values? Why doesn't `event_id` help distribute events? If split by day, how must workers change how they read?

**Hint:** There are at most two partitions because `is_processed` is a single partition key; `created_at` and `event_id` are only clustering columns. Splitting by day adds more partitions, yet workers must know which buckets to process. Under high write rates, shards inside each bucket and multi-shard coordination may be needed, alongside managing status transitions and tombstones.

**Scenario B — Large tenant:** A system has 10,000 tenants, yet 95% of queries hit a single tenant. The partition key is `(tenant_id, status)`.

**Question:** Why does a large tenant count not guarantee avoiding hot partitions?

**Hint:** The theoretical partition count may be large, yet the actual workload is heavily skewed. The large tenant's statuses still absorb most of the load. Measure QPS/size per **key combination** and consider time buckets, shards, caching, or summary tables matching query requirements.

**Scenario C — Read/write trade-off:** An API needs the 100 newest records by `tenant_id + status` within one day. You plan to use 32 shards.

**Questions:** What is the write benefit? What extra read cost is incurred? Should you jump to 256 shards by default?

**Hint:** Writes can spread across more partitions, reducing concentration on a single key. Reading the whole day requires querying many shards and merging results, managing per-shard cursors, tail latency, and concurrency limits. Jumping to 256 shards without benchmarking can make fan-out costlier than the write-distribution gain.

## Summary

A **low-cardinality** partition key causes data and access requests to concentrate on few partitions; when one or a few keys receive excessive load, a **hot partition** emerges. Cassandra distributes by the **entire partition key**, while clustering columns only organize data **inside a partition**. Replication improves availability and supports consistency, yet does not automatically spread a hot key's load across the whole cluster.

The typical solution is adding a partitioning dimension already known to requests, splitting by time, or deterministic sharding, while balancing **write distribution** against **multi-partition read and paging overhead**. When implementing with Spring Data Cassandra, entity mappings, repositories, and `CassandraTemplate` must reflect the CQL keys accurately; real performance still depends on the partition model and workload characteristics.
