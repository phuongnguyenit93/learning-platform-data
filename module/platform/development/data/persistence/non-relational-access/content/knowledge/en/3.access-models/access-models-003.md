# Partition Keys, Intra-Partition Ordering, and Size Limits

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access NoSQL storage across document (MongoDB), key-value (Redis), wide-column (Cassandra), and graph (Neo4j) models. To design efficient reads and writes, you must know how data is grouped, how results are ordered, and how large or heavily loaded each data group can grow.

Three core concepts of this lesson:

1. **Partition key** determines which rows are placed in the same logical partition and helps the system locate where to serve a request.
2. **Clustering order** enables retrieving a range of records or the latest records without sorting the entire dataset.
3. **Size and load limits** force you to control record counts, storage size, read/write throughput, and maintenance cost per partition.

These concepts are most explicit in **Apache Cassandra**. When comparing MongoDB, Redis, and Neo4j, distinguish Cassandra's partition key from MongoDB's shard key, Redis Cluster's hash slots, and Neo4j's relationships between nodes: these mechanisms serve different purposes.

## 1. What Problem Does a Partition Key Solve?

Consider the API **fetch the 20 most recent order events of a customer**. When the system holds hundreds of millions of events, reading everything and filtering in Java will not scale. Queries must locate the target data group and read directly in the right order.

In Cassandra, rows sharing the same **partition key** belong to the same **logical partition**. Cassandra computes a token from this key and distributes partitions across nodes per cluster configuration. With replication enabled, copies of the same partition may reside on multiple nodes; "same partition" does not mean only one physical copy exists.

**Clustering columns** sort rows within each partition. The two components have distinct jobs: the partition key decides *which group a row belongs to*, while the clustering key decides *where the row sits inside that group*.

~~~text
Logical partition A: (shop-a, customer-42, 2026-11)
  2026-11-29 16:00  event-003
  2026-11-29 15:50  event-002
  2026-11-28 08:12  event-001

Logical partition B: (shop-a, customer-42, 2026-10)
  2026-10-31 23:40  event-009
  2026-10-30 09:15  event-008

hash(token(partition key)) -> token range -> partition replicas
~~~

That ordering only applies **within each partition**. Cassandra does not automatically maintain a global chronological order across the October and November partitions. This detail is easy to miss when designing history screens, annual reports, or cross-customer queries.

## 2. Analyzing PRIMARY KEY in Cassandra

The CQL table below serves a customer's event history screen, bucketed by month:

~~~sql
CREATE TABLE order_events_by_customer (
    tenant_id    text,
    customer_id  uuid,
    bucket_month text,
    occurred_at  timestamp,
    event_id     uuid,
    order_id     uuid,
    event_type   text,
    payload      text,
    PRIMARY KEY (
        (tenant_id, customer_id, bucket_month),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id DESC
);
~~~

| Component | Columns | Meaning |
| --- | --- | --- |
| **Composite partition key** | `(tenant_id, customer_id, bucket_month)` | Full combination identifies a partition; Cassandra computes the token from this tuple. |
| **Clustering columns** | `(occurred_at, event_id)` | Identifies rows inside the partition and sorts descending; `event_id` prevents key collisions when events share a timestamp. |
| **Regular columns** | `order_id`, `event_type`, `payload` | Stores business content; does not determine partitioning or clustering order. |

Distinguish the syntax:

~~~sql
-- Only customer_id is the partition key:
PRIMARY KEY (customer_id, occurred_at, event_id)

-- All three columns inside the inner parentheses form the composite partition key:
PRIMARY KEY ((tenant_id, customer_id, bucket_month), occurred_at, event_id)
~~~

With the second design, a query targeting a partition must know **all of `tenant_id`, `customer_id`, and `bucket_month`**. Knowing only `customer_id` is insufficient to route a specific partition read. A multi-column key does not mean Cassandra automatically supports efficient lookups by an arbitrary subset of the key.

**Write semantics:** the entire primary key combination identifies a row. Normal Cassandra writes behave as **upserts**; writing the exact same primary key again updates values rather than throwing a duplicate key error like an RDBMS unique constraint. If inserting only when absent is required, conditional `IF NOT EXISTS` (LWT) can be considered, evaluating its cost and scope of guarantees.

### 2.1. Reading the Right Partition, Leveraging Clustering Order

~~~sql
SELECT occurred_at, event_id, order_id, event_type
FROM order_events_by_customer
WHERE tenant_id = 'shop-a'
  AND customer_id = 11111111-1111-1111-1111-111111111111
  AND bucket_month = '2026-11'
LIMIT 20;
~~~

With `CLUSTERING ORDER BY (occurred_at DESC, event_id DESC)`, rows inside the partition are organized to read newest records first. When a time range is needed, apply predicates on a clustering prefix:

~~~sql
SELECT occurred_at, event_id, order_id, event_type
FROM order_events_by_customer
WHERE tenant_id = 'shop-a'
  AND customer_id = 11111111-1111-1111-1111-111111111111
  AND bucket_month = '2026-11'
  AND occurred_at >= '2026-11-01T00:00:00Z'
  AND occurred_at <  '2026-12-01T00:00:00Z'
LIMIT 20;
~~~

These queries work well because equality predicates cover the full partition key and the range predicate applies to the first clustering column. Clustering column ordering is scoped only to the partition. Arbitrary `ORDER BY` on `event_type` or across all tenants does not become efficient solely from this table.

If another API searches by `order_id` without knowing customer and bucket, design another **access path**, such as an `events_by_order` table with a matching partition key. Indexes may be considered based on product capabilities and real workload, yet you should not expect one wide-column table to serve every predicate combination like relational SQL.

`ALLOW FILTERING` does not fix a poorly designed partition key: the engine may have to read lots of data before discarding non-matching rows. `LIMIT 20` only caps returned rows; it **does not shrink the partition** and does not cure a hot partition.

### 2.2. Ordering Does Not Automatically Span Across Partitions

If November has 8 events and the screen needs 20, the service can read 8 rows from November and continue reading October for the rest. That is **two queries** across two partitions, not a global sort provided by Cassandra.

If events can arrive late or have timestamps modified, the application must define merge behavior, query-range limits, and pagination while data changes. Business cursors typically need to track `bucket_month` and the last clustering key such as `(occurred_at, event_id)`. A driver's **paging state** belongs to one specific query and does not automatically become a merged cursor across buckets.

When multiple events share a timestamp, `event_id` keeps the two rows distinct inside the partition; however, a random UUID **does not prove actual occurrence order**. If strict order is required, the event producer must supply a reliable sequence/offset or sort key.

## 3. Choosing Partition Keys by Query and Load Distribution

A good partition key balances two goals: **quickly locating the data to read** and **spreading load and size across many partitions**. No single key is optimal for every read pattern.

| Partition Key Design | Advantages | Disadvantages |
| --- | --- | --- |
| `customer_id` | Querying all history of one customer is straightforward | Unbounded partition growth; large customers easily get hot |
| `tenant_id` | Querying per tenant is simple | Large tenants pack massive data into a single partition |
| `(tenant_id, customer_id)` | Isolates customers across tenants | Multi-year customer histories still build huge partitions |
| `(tenant_id, customer_id, bucket_month)` | Caps growth by month | Multi-month reads must query multiple buckets; ultra-hot customers can still overload |
| `(tenant_id, customer_id, bucket_day)` | Partitions are typically smaller | Long-history queries increase round trips |
| `(tenant_id, customer_id, bucket_day, stripe)` | Spreads write load for an extremely hot customer | Reads must fan out across stripes and merge |

**Having distinct keys does not guarantee a hot key gets split.** Cassandra hashes the partition key to place partitions onto token ranges; if one customer has a very high write rate to a single partition, that partition's replica group still absorbs the pressure. Adding nodes while keeping the same key does not necessarily resolve a hotspot.

When picking a partition key, determine: whether the API has tenant/customer/time range upfront; rows per customer per day; skew between typical and extreme customers; whether TTL/deletes apply; how far pagination goes; replication factor, consistency levels, and latency bounds.

A composite key does not automatically distribute evenly if its components have low variance. Adding `tenant_id` does not distribute load in a single-tenant deployment; conversely, adding columns to a partition key can prevent an API from knowing enough key parts for a direct read.

## 4. Bounded Partitions: Controlling Storage Size and Load

There is **no single universal optimal partition size threshold** across all Cassandra versions, hardware, and workloads. Deployments may have their own technical limits/configurable guardrails. During design, measure **data size, row/cell counts, row sizes, tombstone counts, read/write latency, compaction, and streaming/repair** instead of only asking "can the database still accept writes?".

### 4.1. Estimate Before Choosing a Bucket

~~~text
rows_per_partition ≈ average_events_per_day × days_per_bucket
payload_bytes ≈ rows_per_partition × avg_serialized_row_bytes

actual_storage_cost = payload + metadata/index/encoding overhead
                    + tombstones + related storage/compaction costs
~~~

Suppose one customer produces **10,000 events/day**, averaging **2 KiB** per event excluding overhead:

| Bucket Length | Event Count | Estimated Payload |
| --- | ---: | ---: |
| 1 day | 10,000 | Around 19.5 MiB |
| 30 days | 300,000 | Around 586 MiB |
| 90 days | 900,000 | Around 1.72 GiB |

At this rate, a monthly bucket risks creating wide partitions, raising scan and maintenance overhead. Daily bucketing shrinks each partition but increases partition count during historical queries. If a customer generates **200,000 events/day**, even a daily bucket can grow huge, requiring striping or changing the write model.

These are **sizing estimates for the problem**, not hard limits or universal Cassandra defaults. Target values should be validated against production-like data, prioritizing high percentiles of events per customer, peak write rates, and p95/p99 latency.

### 4.2. Wide Partitions Differ from Hot Partitions

A **wide partition** holds a large volume of data. Broad range reads, compaction, backup/streaming, or repairs can consume more RAM, I/O, and time. Even when a query only reads the 20 latest rows, background operations touching wide partitions still matter.

A **hot partition** receives heavy traffic within a short window. Even a small partition can become hot if tens of thousands of writes/second target it; adding nodes does not automatically split one logical partition. Conversely, a very large partition that is rarely read may not be hot yet still cause maintenance trouble.

**TTL and tombstones:** expired or deleted data does not physically vanish immediately; tombstones must remain long enough for safety mechanisms and get cleaned up via compaction. Many short-lived rows or large range deletes can raise read overhead over a period. When tuning retention, `gc_grace_seconds`, repair, and compaction, account for replica settings to avoid resurrected deleted data.

### 4.3. Time Bucketing and Striping

**Time bucketing** starts a new partition per month, day, or hour:

~~~text
(shop-a, customer-42, 2026-11)
(shop-a, customer-42, 2026-12)
(shop-a, customer-42, 2027-01)
~~~

The upside is clear history boundaries, simple retention policies, and support for newest-to-oldest reads. The downside is fan-out when querying across many buckets. Overly short buckets increase request count; overly long buckets bloat partitions.

**Striping** adds an application-computed segment, e.g., `stripe = hash(eventId) % 8`:

~~~text
(shop-a, customer-42, 2026-11-29, 0)
(shop-a, customer-42, 2026-11-29, 1)
...
(shop-a, customer-42, 2026-11-29, 7)
~~~

Since each stripe is a distinct partition key, write load spreads across more partitions. However, reading the 20 latest events requires fetching candidates from all stripes and **merging by clustering key** in Java. This is a deliberate trade-off between reducing write hotspots and increasing read cost; only add stripes when measurements prove the need.

Bucket calculation must follow a consistent rule (typically **UTC**), including for late-arriving events. If writers calculate buckets in local time while readers use UTC, data can land in partitions outside the read window. Changing bucket/stripe rules later requires a migration, backfill, and legacy-read support plan.

## 5. Accessing from Java: Queries Must Know the Partition Key

The Cassandra Java Driver supports CQL, prepared statements, and result pagination; it **does not automatically pick buckets, fix hot partitions, or merge order across multiple partitions**.

Example reading events in one bucket with Java Driver 4.x (assuming `session` already has keyspace and lifecycle managed):

~~~java
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

import java.time.Instant;
import java.util.UUID;

// Prepare once and reuse across many requests.
PreparedStatement recentEvents = session.prepare(
    "SELECT occurred_at, event_id, order_id, event_type " +
    "FROM order_events_by_customer " +
    "WHERE tenant_id = ? AND customer_id = ? AND bucket_month = ? " +
    "AND occurred_at >= ? AND occurred_at < ? LIMIT 20"
);

// tenantId: String; customerId: UUID; bucketMonth: String.
// fromUtc and toUtc: Instant matching the bucket being read.
BoundStatement statement = recentEvents.bind(
    tenantId, customerId, bucketMonth, fromUtc, toUtc
);

for (Row row : session.execute(statement)) {
    UUID eventId = row.getUuid("event_id");
    Instant occurredAt = row.getInstant("occurred_at");
    String type = row.getString("event_type");
    // Map to DTO or push into bounded processing stream.
}
~~~

This example focuses on the *access pattern*, omitting cluster setup, authentication, timeouts, and DTO mapping. Real applications must configure timeouts, operation-aware retries, connection pools, and metrics. `PreparedStatement` instances should be reused; in synchronous queries, the driver fetches subsequent pages during iteration.

If the 20 latest events span multiple buckets, the service runs logic like:

~~~text
1. Determine the current bucket in UTC.
2. Read up to N events in that bucket.
3. If fewer than N found, step back to the previous bucket.
4. Stop when N reached, retention boundary hit, or data exhausted.
5. Return a cursor recording the last bucket and clustering key.
~~~

With multiple parallel-written stripes, you cannot read one stripe completely before moving to the next; candidates must be fetched and merged in order. If data can be inserted late into older buckets, paginating over mutating data **is not by default an immutable snapshot**. Exact repeatable reporting needs may require a cutoff, snapshot, or dedicated pipeline.

**Fetch size differs from LIMIT and partition size.** Fetch size controls how many rows the driver pulls per page from the server; `LIMIT` caps total query results; neither alters actual stored data inside the partition. Cassandra does not provide flexible relational `OFFSET` pagination to replace key-based paging state/cursors.

### 5.1. Safe Writes and Retries

~~~sql
INSERT INTO order_events_by_customer (
    tenant_id, customer_id, bucket_month,
    occurred_at, event_id, order_id, event_type, payload
) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
~~~

`bucket_month` should be derived from `occurred_at` via a shared rule. When retrying the same event, keep the same `event_id` to overwrite **the same primary key**, preventing duplicate business rows caused by generating a fresh UUID per retry. For out-of-order events, design version/event sequence rules at the source.

If one event is stored across multiple tables serving different queries, synchronization, replay, and drift-repair mechanisms are needed. Cassandra's `BATCH` statement is not an isolated cross-partition ACID transaction with general rollback like an RDBMS. LWT should only be used when invariants require conditional writes within its supported scope and consensus cost is acceptable.

## 6. Comparing MongoDB, Redis, and Neo4j

| Engine | Location or Distribution Mechanism | How Ordering Works | Notable Limits/Risks |
| --- | --- | --- | --- |
| **Cassandra** | Partition key defines logical partition and token; replicas depend on topology | Clustering columns sort within partition | Wide/hot partitions, tombstones, compaction, fan-out |
| **MongoDB sharded cluster** | Shard key distributes documents/chunks across shards | Indexes support filtering and sorting; shard keys do not create Cassandra-like clustering order | Hot shards, scatter-gather, low-selectivity shard keys, max ~16 MiB BSON document |
| **Redis Cluster** | Key hash slot determines owning node | Sorted set orders by score **within one key** | Hot/big keys, RAM pressure, multi-key ops across slots |
| **Neo4j** | Nodes and relationships; storage/distribution varies by edition | Traversal and `ORDER BY` per query/index | Supernodes, traversal explosion, sorting cost |

### 6.1. MongoDB: Shard Key and Index Are Two Separate Decisions

MongoDB stores documents; in a sharded cluster, the **shard key** affects routing and document distribution across shards. However, fetching a customer's newest orders still requires evaluating indexes:

~~~javascript
db.orders.createIndex({ customerId: 1, createdAt: -1 });

db.orders.find({ customerId: "customer-42" })
         .sort({ createdAt: -1 })
         .limit(20);
~~~

If the query includes an appropriate shard key, the router can target the relevant shard. Omitting the shard key can trigger multi-shard scatter-gather queries; hashed shard keys spread certain write patterns better yet can make range queries on that key less localized. A shard key is **not** intra-partition clustering order like in Cassandra.

MongoDB also enforces a **roughly 16 MiB BSON document size limit**. Embedding full event histories into an unbounded array within one document risks hitting this cap or causing update contention. That is a *document* size issue, distinct from a wide partition holding many rows in Cassandra.

### 6.2. Redis: Slots, Keys, and Sorted Sets

Redis Cluster maps keys onto **16,384 hash slots**, then assigns slots to nodes. Hash tags in curly braces force keys sharing the tag onto the same slot to support allowed multi-key operations; this does not create chronological ordering.

~~~text
ZADD recent-orders:{customer-42} 1795920000 order-1001
ZADD recent-orders:{customer-42} 1795920100 order-1002
ZRANGE recent-orders:{customer-42} 0 19 REV
~~~

Sorted sets allow reading the 20 members with highest scores within **one key**. When two members share the same score, Redis breaks ties lexicographically by member, which does not necessarily reflect business order; custom tie-breaking rules may be needed.

A key with vast membership or high request volume still stresses a single node and RAM. Splitting into daily/monthly keys shrinks individual key sizes yet requires application-level merging. Forcing all hot keys under one hash tag can also create hotspots because all those keys land in the same slot.

### 6.3. Neo4j: Relationship Paths Are Not Clustering Keys

Neo4j models data as nodes and relationships. Orders by customer can be queried as:

~~~cypher
MATCH (c:Customer {id: $customerId})-[:PLACED]->(o:Order)
RETURN o.id, o.createdAt
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

`ORDER BY` is a query clause, not proof that relationships are physically stored in time order like Cassandra clustering columns. If a `Customer` has millions of relationships, the query may traverse, filter, and sort many results. Inspect execution plans, starting-node indexes, neighborhood size, and traversal scalability.

Graphs excel at multi-hop relationship queries; choosing between Neo4j and Cassandra must rest on the **full set of access patterns**, not just one recent-orders API.

## 7. Bad Design Example and Fix

Suppose a table is created as:

~~~sql
CREATE TABLE events_bad (
    tenant_id text,
    occurred_at timestamp,
    event_id uuid,
    customer_id uuid,
    payload text,
    PRIMARY KEY (tenant_id, occurred_at, event_id)
);
~~~

All events of a tenant are crammed into a single `tenant_id` partition. When a large tenant has hundreds of millions of events and an API wants the 20 latest events of one customer:

1. The partition grows without bound, risking a wide/hot partition.
2. Filtering by `customer_id` misses the partition key, leaving no direct access path.
3. Adding nodes does not split a hot logical partition into multiple partitions.
4. `LIMIT 20` does not shrink data accumulated under the same partition key.

The appropriate fix for the customer screen is the `order_events_by_customer` table with partition key `(tenant_id, customer_id, bucket_month)` and clustering `(occurred_at DESC, event_id DESC)`. If a tenant-wide dashboard is also needed, build a separate read/aggregation model (e.g., daily event counts) rather than re-scanning every customer's full detail.

Changing this design requires **data backfill, thorough verification, and switching read/write paths**. Swapping a Java prepared statement without changing the storage model cannot fix the root cause.

## 8. Testing and Monitoring

During load testing, populate skewed data: many small customers and a few massive ones. Compare monthly/daily/hourly buckets across these cases:

| Test Case | Metrics or Issues to Check |
| --- | --- |
| Fetch 20 latest events in one partition | p50/p95/p99 latency, timeouts, rows read |
| Fetch history across 3–12 buckets | Round-trip count, total latency, cursor correctness |
| One customer writing at very high rate | Replica hotspot, throughput, pending tasks, write latency |
| TTL and deleting old data | Tombstone scans, compaction backlog, read warnings |
| Scaling nodes or changing replication | Token/replica balance, streaming/repair, persistent hotspots |
| Request retries or duplicate messages | Duplicate business events or misplaced bucket writes? |

Use Cassandra administrative tools (such as `nodetool tablestats`), tracing, warning logs, and version-appropriate metrics. Partition size must be evaluated alongside replication factor, consistency level, compaction strategy, and actual latency—not extrapolated from cluster-wide average write rates.

**Hands-on exercise:** typical customers generate 5,000 events/day, while 1% of customers generate 150,000 events/day. Average event size is 1.5 KiB. An API needs to fetch the 50 latest events and query 90-day history. Estimate the storage size of daily and monthly buckets, propose partition/clustering keys, evaluate when striping is needed, and describe a multi-bucket cursor. Then use benchmark results to tune the design; do not choose a bucket based on an arbitrary size threshold alone.

## 9. Guiding Principles

In Cassandra, a solid access model must simultaneously satisfy: **APIs supply the full partition key** to locate target data; **clustering columns reflect actual query ordering or ranges**; and **row counts, storage size, and traffic per partition are bounded** via bucketing, retention, or load distribution informed by measurement.

When working with MongoDB, Redis, or Neo4j, evaluate their own distinct mechanics: shard keys/indexes in MongoDB, keys/slots/sorted sets in Redis, and indexes/relationships/traversals in Neo4j. Understanding these differences enables Java applications to select drivers, model data, structure queries, and handle errors in a way that scales as data volume grows.
