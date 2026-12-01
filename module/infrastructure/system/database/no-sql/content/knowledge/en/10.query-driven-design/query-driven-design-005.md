# Choosing Partition Keys Based on Distribution and Access Limits

In distributed NoSQL databases, the **partition key** does more than locate a single record. It directly influences **where data is stored, where read/write requests are processed, the size of the storage unit, and how evenly load is distributed**. A good key choice must simultaneously satisfy two potentially conflicting goals:

1. **Keep data commonly accessed together within an appropriate access scope** to avoid cluster-wide scans or issuing excessive requests.
2. **Avoid concentrating too much data or traffic onto a single key/partition** that bottlenecks part of the cluster while other parts sit idle.

For example, partitioning all events by **tenantId** makes reading one customer's data convenient. Yet if one large customer generates 40% of writes, that customer's partition can become a bottleneck. Conversely, partitioning by **random eventId** usually spreads writes evenly, yet a query like "get the 100 newest events of customer X" may have to read many places or require a derived table.

**Choosing a partition key is a query- and workload-driven decision, not merely picking the field with the most distinct values.** In this lesson, we analyze key-distribution metrics, access limits, partitioning styles, Cassandra/DynamoDB/HBase examples, and testing methods before locking in a design.

> Throughput limits, latencies, sizes, and bucket counts below are **illustrative assumptions**. Specific NoSQL engines have their own logical/physical partition models, limits, split mechanisms, and optimizations; never take examples as default product specifications.

## 1. Distinguishing identifiers, primary keys, partition keys, and sort keys

Suppose each event in a retail system has:

~~~json
{
  "eventId": "evt-6ef17",
  "tenantId": "shop-42",
  "orderId": "order-810",
  "eventTime": "2026-11-14T09:05:00Z",
  "type": "ORDER_PAID",
  "amountMinor": 249000
}
~~~

There are at least four key-related concepts:

| Concept | Responsibility | Example |
| --- | --- | --- |
| **Entity/event ID** | Identifies an entity or event; should stay stable across retries and storage moves | `eventId` |
| **Primary key** | Uniquely identifies a record per the database contract | `eventId` or combination `tenantId + eventTime + eventId` |
| **Partition/shard key** | Determines data grouping or request routing to a partition/shard | `tenantId`, `(tenantId, day)`, `hash(eventId)` |
| **Sort/clustering key** | Orders records within an identified key scope | `eventTime + eventId` |

In **Cassandra**, the primary key can consist of a partition key and clustering columns. In **DynamoDB**, a table can use a simple partition key or a composite primary key consisting of partition key + sort key. With **MongoDB sharding**, the shard key and document `_id`/unique key are not necessarily identical. In **HBase**, row keys are sorted lexicographically by bytes and regions are split by row-key ranges.

Therefore, the word **partition** can carry two meanings that must be separated:

- **Logical partition:** the group of records sharing the same partition-key value, such as all events for `(shop-42, day D)`.
- **Physical partition/shard/region:** the unit the engine uses to manage and distribute data across machines; the relationship between logical and physical partitions depends on the product.

Many logical keys can reside on one physical partition, or a system may have mechanisms to split/rebalance key ranges. However, never assume the engine will **automatically split every arbitrary hot key** while keeping query/write semantics intact.

## 2. "Query-driven design" starts from access paths

Before deciding a partition key, list the actual requirements to serve:

| API or job | Available filters | Ordering/output | Expected frequency | Latency requirement |
| --- | --- | --- | --- | --- |
| Write event | `tenantId`, `eventId`, `eventTime` | Write exact logical event | 12,000 req/s at peak | p99 under 200 ms |
| Lookup one event | `eventId`; sometimes `tenantId` known | Single record | 3,000 req/s | p99 under 100 ms |
| Customer timeline | `tenantId` | 100 newest events | 2,000 req/s | p99 under 250 ms |
| Intraday report | `tenantId`, time range | Totals by event type | 200 req/s | Can take several seconds |
| System-wide investigation | `type`, time range | Multi-tenant, ad-hoc queries | Rare | Can run as batch |

These numbers are lesson examples. The goal is **not treating every query as equally important**. A rare batch query can be routed to a data lake or separate read model to keep the primary write path and real-time APIs simple.

### 2.1. Identify the "access scope" of a request

For each query, ask:

- Is the full partition key known **before** sending the request?
- Does the query need a **point lookup**, a time range, or scanning across multiple partitions?
- Which field sorts the results, and can the database return them pre-ordered?
- Does the API paginate via keyset/cursor or offset?
- How many records/bytes must one request read, not merely how many records it returns?
- If fanning out to multiple partitions, **how many branches** and what is the merge/sort cost?
- Are there tenant/user access-control constraints? Does the partition key help narrow the queried data scope?

A query returning only 20 records yet having to read millions of records to find them is still a poor design, even though the response payload is tiny.

### 2.2. Workload is not just total RPS

A total of **12,000 writes/s** does not tell you whether that is 12,000 distinct keys or 10,000 updates to **the exact same key**. You need distributions:

- **Requests/s by tenant, user, device, document, partition key.**
- **Number of distinct keys** per time window.
- **Share of top 1 / top 10 / top 1% keys** and the access skew curve.
- **Record sizes**: average, p95/p99; accumulated row/partition size per day.
- **Read/write ratio**, conditional operations, retries, and background work.
- **Bursts** over a few seconds, 10-minute sustained peaks, multi-hour peaks.
- **Growth** per tenant, per day, per product group.

If historical data is insufficient, document assumptions and run multiple scenarios instead of generating uniformly random keys only.

## 3. Two distinct problems: capacity distribution and load distribution

A partition key can produce nearly equal-sized data groups while still causing traffic imbalance.

**Capacity distribution:** How many records/bytes are stored under each logical key? One tenant with 10 million records vs. another with 10 thousand means equal tenant counts do not imply equal sizes.

**Load distribution:** How many requests/s, bytes/s, CPU, or read/write ops hit each key? A tiny key updated 5,000 times/second can be far hotter than a huge key read only a few times an hour.

Example:

| Tenant | Stored events | Peak writes/s | Peak reads/s |
| --- | ---: | ---: | ---: |
| shop-01 | 30,000,000 | 4,800 | 1,500 |
| shop-02 | 3,000,000 | 200 | 120 |
| shop-03 | 9,000,000 | 300 | 180 |
| Other tenants | 50,000,000 total | 6,700 total | 4,200 total |

If partitioned purely by **tenantId**, `shop-01` can become a hot logical partition even if all other tenants spread out smoothly. If the engine hashes `tenantId` for placement, a good hash only spreads **different tenants**, not splitting the 4,800 writes/s of **shop-01 itself**.

### 3.1. Formula for estimating hot-key load

Suppose there are 16 equal-capacity physical partitions, 16,000 requests/s total; **40% of requests hit a single partition-key value**, while the remaining 60% distribute evenly. If the hot key sits entirely on one partition with no special hot-splitting mechanism, estimated load is:

\[
L_{\text{hot}} \approx 0.40\times 16{,}000 +
\frac{0.60\times 16{,}000}{16}
= 7{,}000\ \text{requests/s}
\]

The remaining 15 partitions receive roughly **600 requests/s** each in the ideal model. Cluster-wide average load is **1,000 requests/s/partition**, so looking at averages hides a partition serving 7 times the average.

This is only an illustrative model: in real systems, replicas, bytes/s limits, CPU/IO, hash slots, adaptive splitting, and data placement alter results. The key point is that **access-frequency skew** must be measured independently of key count.

### 3.2. High cardinality does not guarantee good distribution

An **eventId** field has billions of distinct values. If each event is written once, `hash(eventId)` can spread writes evenly. Yet if 90% of reads target only **the 100 newest events** of one tenant, partitioning by `eventId` still suffers read hot spots on those values—or triggers hundreds of queries to assemble one timeline.

A **tenantId** field has fewer values and looks less distributed; in return, it can support per-tenant queries very well. The challenge is choosing **enough granularity for both throughput and queryability**, rather than blindly maximizing key count.

## 4. Hash partitioning, range partitioning, and key consequences

### 4.1. Hash partitioning

In a simple hash model:

~~~text
partition = HASH(partitionKey) mod N
~~~

The hash function is illustrative; real engines use token rings, hash slots, consistent hashing, adaptive partitioning, or other algorithms. With many well-distributed **distinct** partition keys, hashing reduces placement skew across nodes.

~~~mermaid
flowchart LR
    A["Distinct logical keys"] --> H["Hash / token routing"]
    H --> P1["Partition / node A"]
    H --> P2["Partition / node B"]
    H --> P3["Partition / node C"]
    H --> P4["Partition / node D"]
~~~

However:

- A hot key always maps to the same logical route, so hashing **does not spread requests targeting the same key**.
- Reads over a **partition-key range** are no longer adjacent after hashing.
- If data is organized by a **sort/clustering key inside a logical partition**, outer hashing does not destroy ordering within that scope.
- Adding a node does not necessarily move exactly `1/N` of data as in naive modulo; check the product's actual rebalancing mechanism.

### 4.2. Range partitioning

Range partitioning splits keys into contiguous intervals:

~~~text
Region A: [0000, 2000)
Region B: [2000, 5000)
Region C: [5000, 8000)
Region D: [8000, +∞)
~~~

Pros: scans over **key ranges** and prefix queries can leverage data locality. Cons: **monotonically increasing IDs or timestamps** can push all new writes into the tail region, creating a *moving hotspot*. When the tail region splits, the hot spot migrates along with the newest key range.

This commonly occurs when:

- Placing the current timestamp at the start of a row key.
- Choosing an incrementing sequence as a range-sharded key.
- Every new write across the system shares today's date prefix.

Adding buckets/salting or reversing key component order can improve distribution, though it often complicates range queries. Reversing timestamps to read newest records first **does not automatically solve write hotspots**.

### 4.3. Composite keys do not mean the engine hashes every component equally

Consider a logical key consisting of:

~~~text
tenantId + dayBucket + eventTime + eventId
~~~

Differences can be substantial:

- **Cassandra:** partition key might be `(tenantId, dayBucket)`, while `eventTime` and `eventId` are clustering columns. Only the **partition key** enters hash/token routing.
- **DynamoDB:** partition key might be `TENANT#42#DAY#20261114`, and sort key `TS#...#EVENT#...`; the sort key organizes items sharing the same partition key.
- **HBase:** the entire row-key byte sequence participates in byte ordering and region placement; component order inside the row key dictates scan scope and hot ranges.
- **MongoDB:** shard keys can be compound or hashed fields per supported configurations; shard-key order and type affect query routing and data distribution.

You cannot assume a four-field key splits load four ways. You must know **which part actually drives routing**, and which part only handles sorting/uniqueness.

## 5. Access limits: throughput, capacity, and fan-out

Partition-key selection must respect **real limits of the processing unit**, rather than assuming "NoSQL scales horizontally so there are no limits."

### 5.1. Size limits

An oversized logical partition can:

- Increase read cost and metadata overhead.
- Consume memory/cache during queries or compaction.
- Make repair, rebuild, migration, and backup harder.
- Generate tombstones or heavy background work on bulk deletes/TTL expiration.
- Hit product hard limits or recommended performance thresholds.

Conversely, slicing too finely can force queries to touch many partitions, increasing request overhead and management cost.

### 5.2. Rate and operation-type limits

Two partitions both holding 10,000 documents can require vastly different resources:

- A point lookup of a 500-byte document differs from a range query returning 5 MB.
- Conditional or transactional writes require more coordination than plain writes.
- One write may also update secondary indexes or projections.
- Retries after timeouts can amplify load.
- A contended key being updated repeatedly differs greatly from keys inserted once.

Do not flatten limits on **bytes/s**, **capacity units**, **IOPS**, **CPU**, or **conditional writes** into a single generic "max requests/s" number. Measure in units matching the workload.

### 5.3. Multi-partition query limits

If an API must read 16 buckets:

~~~text
API listEvents(tenantId)
   ├── bucket 00: newest K items
   ├── bucket 01: newest K items
   ├── ...
   └── bucket 15: newest K items
            ↓
       Merge by time + eventId
            ↓
       Return K records for tenant
~~~

Increasing bucket count usually relieves hot writes, yet:

- Increases branch calls and total read work.
- Increases tail-latency risk driven by **the slowest branch**.
- Makes stable pagination harder because each bucket has its own cursor.
- Can consume far more capacity even when returning only K final records.
- Forces the application to handle per-branch timeouts/retries and snapshot consistency if required.

Access limits therefore include **partitions touched per request**, not merely per-partition resource limits.

### 5.4. Data-scope and authorization limits

Keying by tenant helps queries touch only one tenant's data, reducing accidental cross-scope leaks from filter bugs. Yet **a partition key is not an authentication or authorization mechanism**. An API must still:

- Authenticate the caller and resolve authorized tenants.
- Never trust a client-supplied `tenantId` without checking permissions.
- Protect secondary access paths like lookup by `eventId`, exports, and admin/reporting.
- Enforce tenant predicates on reads, updates, deletes, and async event processing.

When sharing a cluster across multiple tenants, consider **noisy neighbors**: one hot tenant slowing down others. Partitioning, per-tenant quotas/rate limiting, and resource isolation may need to be combined; a good key alone does not guarantee strict isolation.

## 6. End-to-end design example: per-tenant event timeline

Sample requirements:

~~~text
12,000 events/s at peak.
40% of events come from 1 large tenant.
Lookup event by eventId.
Show 100 newest events per tenant.
Fetch events by tenant within an arbitrary time range.
Retain active data for 90 days.
Allow late events and retries.
~~~

We will compare four options.

### 6.1. Option A: partition by tenantId

~~~text
PK = tenantId
SK = eventTime#eventId
~~~

**Pros:** Per-tenant queries are very natural; a single query can read a time range inside one logical partition if supported by the product. **Cons:** large tenants can create oversized partitions and concentrate writes. A 90-day retention keeps growing partitions daily.

This often looks attractive on paper because fan-out is low, yet you must prove **the largest tenant** stays well below size and rate ceilings.

### 6.2. Option B: partition by tenantId + day

~~~text
PK = tenantId#YYYYMMDD
SK = eventTime#eventId
~~~

**Pros:** Caps logical partition growth to one time bucket. Single-day queries have a clean scope. **Cons:** Today's partition for a hot tenant still receives most writes; queries spanning 90 days may have to read up to 90 daily partitions depending on strategy. If retaining 30 days hot and reading 90 days, another storage tier or read policy is needed.

An often-missed point: **daily buckets split historical capacity, not necessarily instantaneous write load**. All events for the large tenant today still hit the same partition key.

### 6.3. Option C: tenantId + day + hash bucket

~~~text
PK = tenantId#YYYYMMDD#bucket
SK = eventTime#eventId

bucket = stableHash(eventId) % 16
~~~

Each distinct event lands in one of 16 logical buckets for that tenant/day.

**Pros:** If `eventId` distributes well, many distinct events spread across multiple logical partitions; a hot tenant no longer depends on a single daily partition. **Cons:** Querying tenant/day must scan/merge 16 buckets, and even more across multiple days; changing bucket count requires versioning and migration.

**Critical condition:** Use an identical **stableHash** across services, versions, and languages. Never use a runtime's default hash function whose output can vary across versions or processes. If `eventId` changes on retry, the same logical event could land in a different bucket and create duplicates.

There is no reason to pick 16 just because it looks neat. Bucket count must be derived from hot-tenant traffic, actual per-partition write limits, max read fan-out, and headroom.

### 6.4. Option D: partition by eventId

~~~text
PK = eventId
attributes = tenantId, eventTime, type, amountMinor
~~~

**Pros:** Point lookups by `eventId` and writes across many distinct IDs distribute easily with proper hash routing. **Cons:** Tenant timelines are no longer contiguous; you need a tenant/time **index/read model** or expensive multi-shard queries.

A system might choose **D as the authoritative write source**, and **C as a read model** for per-tenant queries. In return, the application accepts synchronization cost, reconciliation, duplicate-message handling, and potential read lag from the read model.

### 6.5. Comparing the four options

| Criterion | A: tenant | B: tenant + day | C: tenant + day + bucket | D: eventId |
| --- | --- | --- | --- | --- |
| Hot-tenant writes | Easily hot | Today's bucket still hot | Usually spreads better across distinct events | Usually spreads across many IDs |
| Logical partition size | Grows long-term | Bounded by day | Bounded by day and bucket | Usually small (one key per event) |
| Read 100 newest events of a tenant | Low fan-out | May read multiple days | Reads multiple buckets and days, merges | Needs index/read model |
| Read `eventId` without knowing tenant | Not direct | Not direct | Not direct | Convenient |
| Range query by tenant | Convenient within supported bounds | Fan-out by day | Fan-out by day and bucket | Needs index/read model |
| Operational complexity | Initially low, hotspot risk | Medium | Higher, cursor/merge needed | May need derived-data sync |

The right option is not automatically "most buckets". Evaluate **read load and write load together**, especially for large tenants, multi-day queries, and ID lookups.

## 7. Quantifying bucket count instead of guessing

Assumptions:

- Largest tenant peaks at **4,800 writes/s**.
- Testing indicates one logical partition in the chosen configuration should take at most **800 writes/s** to meet the p99 SLO with sufficient headroom.
- `eventId`s of the large tenant distribute fairly evenly under a stable hash.

Minimum bucket count under ideal load division:

\[
B_{\min} \ge \left\lceil\frac{4{,}800}{800}\right\rceil = 6
\]

Yet **6 buckets is not a deployment conclusion**:

- 800 writes/s is an **empirical operating threshold**, not a fixed limit of Cassandra/DynamoDB/HBase.
- Hashing distributes in expectation; variance and hot events/keys still exist.
- Headroom is needed for spikes, secondary indexes, retries, compaction, and node failures.
- Raising bucket count can push read p99 past targets.
- A single hot key updated repeatedly is not split by `hash(eventId)`.

You can test 8, 16, or 32 buckets in benchmarks, then pick the **smallest configuration with sufficient headroom** that still satisfies read fan-out targets. For queries needing only a subset of data, bucketing by time or another access dimension may beat random hashing.

### 7.1. Time bucketing

Splitting by **day**, **hour**, or **month** caps volume and query scope:

~~~text
tenantId#20261114
tenantId#20261114T09
tenantId#202611
~~~

Shorter buckets shrink data accumulated per partition, yet increase partitions read over long intervals. If all events arrive **in the current hour**, hourly bucketing **does not split concurrent writes**: everything still hits the single current hour bucket.

### 7.2. Hash bucketing

~~~text
tenantId#day#(hash(eventId) % B)
~~~

Hash bucketing spreads distinct events immediately at the same instant, fitting hot-tenant workloads. It trades off timeline locality and forces multi-branch merging.

### 7.3. Combining time and hashing

~~~text
tenantId + dayBucket + hashBucket
sort by eventTime DESC + eventId DESC
~~~

This balances **historical size** and **instantaneous load**. However, bucket count must not change arbitrarily inside a single key namespace. Embed structural versioning in metadata so readers know which old and new buckets to query; otherwise changing `B` from 16 to 32 alters routing for historical data and makes past records unfindable.

## 8. Multi-bucket queries and pagination

Suppose `tenant-42` spans 16 buckets and we need the 100 newest events across the tenant.

A possible strategy:

1. Query **each bucket** ordered by `(eventTime DESC, eventId DESC)`.
2. Fetch up to 100 newest events per branch.
3. Run a **k-way merge** on the same key pair to select the tenant's 100 newest events.
4. Store per-bucket cursors to resume the next page.

Pseudocode:

~~~text
listLatest(tenantId, day, limit, cursors):
    streams = []
    for bucket in configuredBuckets(tenantId, day):
        stream = queryPartition(
            pk = tenantId + day + bucket,
            order = (eventTime DESC, eventId DESC),
            cursor = cursors[bucket],
            pageSize = limit
        )
        streams.add(stream)

    result, nextCursors = mergeTopK(streams, limit)
    return Page(result, nextCursors)
~~~

This is **conceptual logic**, not a complete pagination implementation. Merging must handle:

- Multiple events sharing the **same eventTime** → `eventId` serves as a stable tie-breaker.
- New events arriving between page loads → can shift ordering without a snapshot/cutoff.
- Tracking how far each branch cursor progressed and unconsumed buffered items.
- One bucket timing out → fail, retry, or return partial page per contract?
- Late-arriving records with old `eventTime` → may appear on historical pages; define consistency rules.

If an API requires **a snapshot-consistent timeline** across multiple pages, that requirement may exceed multi-partition pagination without shared snapshots; design an explicit contract using time cutoffs, immutable data, or an appropriately ordered read model.

### 8.1. Few returned results does not mean a cheap request

To get top 100 across 16 buckets, fetching 100 per bucket can read up to **1,600 candidates** before merging. Across 90 days × 16 buckets, you cannot blindly read every bucket/day in one request without checking cost. Options:

- Walk backward from newest days and stop once enough results are gathered and older days can be proven not to hold newer data.
- Maintain daily summaries/indexes to skip empty days.
- Create a bounded "latest events by tenant" read model.
- Separate real-time queries from historical reporting and use a suitable analytics store.

Extra complexity is only worthwhile when solving a measured bottleneck.

## 9. Cassandra example: partitioning by tenant, day, and bucket

In Cassandra, partition keys and clustering columns are declared explicitly in CQL:

~~~sql
CREATE TABLE events_by_tenant_bucket (
  tenant_id text,
  event_day date,
  bucket smallint,
  event_time timestamp,
  event_id uuid,
  event_type text,
  amount_minor bigint,
  PRIMARY KEY (
    (tenant_id, event_day, bucket),
    event_time,
    event_id
  )
) WITH CLUSTERING ORDER BY (
  event_time DESC,
  event_id DESC
);
~~~

In this table:

- **(tenant_id, event_day, bucket)** is the **composite partition key** used for routing.
- **event_time** and **event_id** determine row order and uniqueness within a partition.
- **bucket** is computed deterministically by the application from `event_id`; it does not drift as days pass.
- Efficient queries must supply the full partition key.

~~~sql
SELECT event_time, event_id, event_type, amount_minor
FROM events_by_tenant_bucket
WHERE tenant_id = 'shop-42'
  AND event_day = '2026-11-14'
  AND bucket = 3
LIMIT 100;
~~~

This query reads **one bucket**, not the 100 newest events across the whole tenant. The application must query multiple buckets and merge when needed. For lookups by `event_id` alone without knowing tenant/day/bucket, another lookup index/table is required.

### 9.1. Watch logical partition size

Cassandra organizes storage around partitions; an oversized partition or one packed with tombstones can degrade reads, compaction, streaming, and repair. There is no universal optimal size across all clusters; set operational bounds from workload measurements.

When data expires via TTL, tombstones and compaction alter read/write costs. Picking overly long buckets just to have fewer partitions can build up major operational debt months later.

### 9.2. Watch correctness on retries

The same logical event must keep a stable **event_id** if the application wants retries to map to the same logical key. Generating a fresh UUID on every client retry turns duplicate deliveries into distinct events even with identical payloads.

Overwriting the same key can be idempotent in some patterns, yet you must understand update semantics for timestamps and other columns. If **insert-if-not-exists** or conditional write invariants are required, evaluate engine primitives (such as lightweight transactions) and coordination cost rather than treating a plain INSERT as strict deduplication in all cases.

## 10. DynamoDB example: PK/SK and access-path limits

A key–value/document design with composite primary key might use:

~~~text
PK = TENANT#shop-42#DAY#20261114#BUCKET#03
SK = TS#2026-11-14T09:05:00.000Z#EVENT#evt-6ef17

Attributes:
  tenantId, eventId, type, amountMinor, payload...
~~~

Querying by **PK** and conditions on **SK** reads one bucket's events within a time range. Enforcing tenant-wide `eventId` uniqueness may require ID generation, conditional writes, or a separate lookup table depending on schema.

DynamoDB-specific factors to measure:

- Hot partition keys can hit partition capacity/throttling limits before the table exhausts total provisioned capacity.
- Item size, capacity units, and read consistency mode affect actual operations consumed.
- A **GSI** (global secondary index), if used, has its own partition key and distribution model; it can get hot even if the base table is balanced.
- The service offers **adaptive capacity** / distribution optimizations, yet never treat that as a guarantee that arbitrary hot-key combinations split automatically, especially when key structure and workload prevent it.
- Creating many buckets spreads writes, yet complicates tenant Queries and increases branch count.

A common anti-pattern:

~~~text
PK = DAY#20261114
SK = TENANT#...#EVENT#...
~~~

If all writes for the day share one PK, **today's volume** and write rate can create a hot key. This pattern also hurts if primary queries always filter by tenant. Never start with "I need data by day" and ignore tenant distribution and live write volume.

**Security note:** a PK containing `tenantId` does not authenticate the tenant. If the API accepts `TENANT#...` from a client, the application must still verify the caller is authorized for that tenant.

## 11. HBase example: range row keys and salting

HBase sorts row keys lexicographically by bytes and splits data into regions by key range. With row key:

~~~text
tenantId#day#reverseTime#eventId
~~~

events for the same tenant/day sit contiguously, convenient for scans. However, new writes for a hot tenant can concentrate onto one region range.

One way to spread load:

~~~text
bucket#tenantId#day#reverseTime#eventId
bucket = stableHash(eventId) % 16
~~~

Different buckets then carry different prefixes, enabling distribution across multiple key ranges/regions. Keep in mind:

- The bucket prefix must be encoded deterministically with fixed width for byte sorting.
- If `bucket` is computed via `hash(tenantId)`, all events of one tenant still share the same bucket prefix—failing to solve hot tenants.
- Using `reverseTime` to scan newest-first only works if the encoding preserves the intended byte order.
- A per-tenant scan needs multiple bucket ranges and a merge step; HBase does not automatically turn multiple scans into one globally sorted stream.
- Region splitting/balancing improves distribution, yet does not replace moving-hotspot analysis.

In HBase, placing time at the **front** of the row key can favor global time scans while concentrating writes on the present. Placing tenant first favors per-tenant scans. Order components according to **primary read paths** and workload.

## 12. MongoDB sharding example: shard keys and query routing

In a sharded MongoDB collection, the **shard key** governs how data is partitioned and how the router targets queries to shards.

Options to examine:

~~~text
Shard key on tenantId (range or hashed, if supported by configuration)
  + Queries with tenantId: usually have an opportunity for targeted routing
  + Very large/hot tenant: can concentrate load or be hard to split as desired

Shard key based on eventId/hash(eventId)
  + Many distinct eventIds: can spread writes evenly
  + Tenant timeline queries: lack a routing key,
    risking scatter-gather without another access structure

Compound shard key tenantId + appropriate splitting component
  + Balances tenant query scope with distribution capability
  + Must evaluate monotonicity, chunk splittability, hash/range type
~~~

In MongoDB, a shard key's effectiveness also depends on **cardinality, frequency, monotonicity of key values, and query distribution**. Do not assume a compound shard key distributes evenly simply because it contains multiple fields. Rules for hashed/compound keys, unique indexes, resharding, and routing vary by version/setup; verify against the real configuration before choosing.

In particular, **indexes speed up filtering within a shard, yet do not turn a query missing the shard key into a targeted query**. Measure routing fan-out and shards touched, not only a single node's query plan.

## 13. Partition keys can impact other indexes

A base table that distributes nicely does not guarantee smooth writes if each event also updates:

- A **Global Secondary Index** by tenant/day.
- A **Search index** by event type.
- **Counters/aggregates** by tenant or by day.
- A **read table** holding the 100 newest events.
- A **queue/outbox** publishing changes to consumers.

For example, the primary table uses `eventId` and spreads evenly, yet a GSI uses partition key `DAY#20261114` for all events. Writes can bottleneck on the GSI. Map out:

~~~text
Each event
  ├── Write primary partition by eventId
  ├── Update read model by tenant + bucket
  ├── Update aggregate by tenant + time bucket
  └── Publish event to stream for analytics
~~~

One API write can generate **multiple data operations**. Thus partition-key selection must account for **the entire write path** and the consistency/latency limits of derived structures.

If you maintain one counter per `tenantId`, a hot tenant funnels all updates to a single document/cell/counter even when the event table is bucketed. You may need sharded counters, batch aggregation, or stream aggregation; changing keys only on the main table will not fix secondary bottlenecks.

## 14. Handling different types of hotspots

| Hotspot type | Symptom | Solutions to consider | Trade-off |
| --- | --- | --- | --- |
| **Hot tenant** | One tenant drives most writes/s | Tenant + hash bucket, quotas, isolate large tenants | Read fan-out, more partitions |
| **Hot key read** | One ID read repeatedly | Caching, replicas/read scaling per consistency, request coalescing | Freshness, invalidation, fallback |
| **Hot key write** | Many writers mutate the same item | Change write unit, sharded counters/aggregation, queuing/serialization | Consistency and aggregation lag |
| **Moving hotspot** | All new keys hit tail end of range | Hash/salt prefix, pre-splitting if suitable, change key order | Reduces range-scan locality |
| **Oversized partition** | One key accumulates huge history | Time bucketing, hash bucketing, retention | Multi-bucket queries |
| **Hot secondary index** | Base table fine, GSI/projection slow | Split index key, redesign read model | Sync cost, migration |
| **Hot time bucket** | All writes hit today's date/hour | Add tenant/source/hash bucket | Aggregate queries need merge |
| **Noisy neighbor** | One tenant raises p99 for others | Quotas, admission control, dedicated resources/tiers | Isolation and management cost |

**Hot reads** and **hot writes** are not the same. Caching often relieves repeated reads, yet does not solve contention when many requests want to **mutate the same record enforcing business invariants**. No partition-key trick lets two transactions updating the same resource be simultaneously completely independent and strongly consistent without coordination.

## 15. Mutating data over time and key stability

A good partition key should come from **stable attributes**, or include a plan for when attributes change. Example:

~~~text
PK = customerRegion
~~~

If a customer moves from region A to B, must all historical data migrate partitions? If not, "all customer orders" must know both old and new regions. If yes, migrations can be costly and disrupt writes.

Volatile fields include:

- Region, status, customer tier, permission group.
- Product category, assigned owner, operational route.
- Attributes re-normalized from user input.

By contrast, **tenantId** or **eventId** is typically far more stable. If a partition key must change, it is best to keep an **independent entity ID** and manage storage placement via routing structures or a versioned migration plan.

### 15.1. Late-arriving events

Suppose an event is measured at 23:58 on the 14th yet reaches the server at 00:05 on the 15th. If the **day bucket** comes from `eventTime`, it lands in day 14's partition. If from `ingestionTime`, it lands in day 15. The two choices answer different questions.

Before picking time-based keys, clarify:

- Do reports group by **event occurrence day** or **ingestion day**?
- Is there a query for "all events received today"?
- Which timestamp governs retention?
- Does a retried event keep the same bucket?
- If client `eventTime` is wrong or tampered with, are keys and deletion affected?

Usually you should store both **eventTime** and **serverAcceptedAt**. Which field enters the partition key must follow queries and the authoritative time source, rather than assuming one timestamp is inherently "more accurate".

## 16. Changing a partition key is not renaming a field

Once a system holds live data, moving from **PK = tenantId** to **PK = tenantId#day#bucket** is a major change:

1. Locate existing data and determine how to compute new keys for each record.
2. Deploy readers capable of reading both old and new versions during transition.
3. Write new data to the new structure; if dual-writing, manage idempotency and correctness across both paths.
4. Backfill historical data in batches with checkpoints, rate limits, and count/checksum reconciliation.
5. Verify query results, ordering, pagination, tenant permissions, and consistency while backfill runs.
6. Shift read traffic gradually in controlled percentages, then stop the old write path.
7. Clean up old data only after proving no readers/consumers still depend on it.

Some products offer resharding / shard-key change tools, yet costs, limits, and behaviors vary. Never assume a bad key choice can be fixed with a simple `ALTER TABLE` without data migration.

### 16.1. Versioning bucket rules

Example:

~~~text
V1: bucket = stableHash(eventId) % 8
V2: bucket = stableHash(eventId) % 32
~~~

If readers only use V2, they may **miss** old V1 events. Ways to handle this:

- Key rules by date range/version so readers know which data belongs to V1 vs. V2.
- Keep transition metadata so readers check the right old or new key.
- Backfill/move data to the new keyspace, then switch readers.
- Maintain an `eventId` → partition-location lookup table if point lookups are critical.

Never flip a single `BUCKET_COUNT` environment variable abruptly across services without a plan to read legacy data.

## 17. Testing partition keys with representative workloads

Choosing keys on paper alone is risky. A useful benchmark must reproduce **tenant, time, payload-size, and query-path distributions**, not merely run random inserts over uniform keys.

### 17.1. Test specification

~~~yaml
scenario: partition-key-selection
dataset:
  activeTenants: 10000
  totalEvents: 100000000
  avgPayloadBytes: 1200
  largeEventPercent: 5
workload:
  peakWritesPerSecond: 12000
  readsPerSecond: 5000
  hottestTenantWriteSharePercent: 40
  oneHotEventReadSharePercent: 10
  lateEventsPercent: 8
  retriesPercent: 2
queries:
  - pointLookupByEventId
  - latest100ByTenant
  - listByTenantAndTimeRange
  - aggregateByTenantAndDay
candidates:
  - tenantOnly
  - tenantDay
  - tenantDayHashBucket8
  - tenantDayHashBucket16
  - eventIdPlusReadModel
measure:
  - "offered / achieved RPS"
  - "p50/p95/p99 API and database latency"
  - "error rate, timeout, retry, throttling"
  - "hottest logical/physical partition load"
  - "partition bytes/items, compaction/index pressure"
  - "fan-out count, scanned bytes, pages per request"
  - "CPU, memory, disk I/O, network, cost"
  - "correctness: duplicate, stale result, lost update"
~~~

The numbers merely construct a **sample scenario**, not a ready-to-run config. Document topology, replication, consistency level, secondary indexes, database/driver versions, instance/disk types, network, and load generator.

### 17.2. Scenario matrix

| Scenario | Variation | What to observe |
| --- | --- | --- |
| **Uniform** | Tenants/requests nearly uniform | Baseline cost without hotspots |
| **Skew** | 40% of writes hit one tenant | Hot partitions, p99, throttling |
| **Hot item** | One event/item read or written repeatedly | Do hash buckets help or not? |
| **Burst** | Load triples for one minute | Queuing, spike absorption, fallbacks |
| **Data growth** | Grow from 1× to 10× events | Partition size, latency drift, maintenance |
| **Multi-day** | Queries spanning 1/7/90 days | Fan-out, merging, scanned bytes |
| **Bucket variants** | Compare B=8/16/32 | Trade-off between balanced writes and read fan-out |
| **Secondary index** | Enable/disable needed indexes | Does the bottleneck shift to secondary indexes? |
| **TTL/delete** | Concentrated expirations/deletions | Compaction, tombstones, storage lag |
| **Failure/rebalance** | Node failure or topology shift in test environment | Headroom and p99 under degraded capacity |
| **Late/retry** | Late-arriving events, duplicate sends | Correct bucket routing and no logical duplicates |

Measure both **offered throughput** and **achieved throughput**. If the load generator slows down when the database lags (coordinated omission), reduced request rate can make p99 look artificially good. When requests time out, count failed requests as well rather than only successful ones.

### 17.3. Illustrative results and decision

Suppose a test runs at **12,000 writes/s** peak, with 40% from `shop-01`:

| Option | Write p99 | Hottest logical partition load | `latest100` query p99 | Preliminary conclusion |
| --- | ---: | ---: | ---: | --- |
| tenantOnly | 910 ms | 4,800 writes/s | 65 ms | Fast reads, severe write hotspot |
| tenantDay | 650 ms | 4,800 writes/s in current day | 85 ms | Caps history size, write hotspot remains |
| tenantDayBucket8 | 220 ms | ~600 writes/s per `shop-01` bucket | 170 ms | Writes improve, reads pay fan-out |
| tenantDayBucket16 | 155 ms | ~300 writes/s per `shop-01` bucket | 260 ms | Better writes, reads near threshold |
| eventId + read model | 145 ms | Many distinct keys | 110 ms if read model keeps up | Pipeline cost; must measure lag and reconciliation |

**All numbers are synthetic to practice analysis**, not real Cassandra/DynamoDB benchmarks. You cannot declare `bucket16` best just for low write p99 if the `latest100` read SLO requires under 200 ms. Nor can you declare the read model best if business logic needs synchronous read-after-write while projection lag exceeds the contract.

Decisions must state **SLOs, load levels, skew assumptions, tested candidates, remaining limits, and conditions requiring re-verification**.

## 18. Practical rules of thumb

1. **Start from top queries and real filter conditions.** If a query lacks a partition key, plan explicitly which index, fan-out, or read model serves it.
2. **Measure top hot keys, not just unique value counts.** High cardinality does not guarantee even load.
3. **Evaluate size and load separately.** A tiny key can still be blazing hot; a huge key is not necessarily hot.
4. **Do not expect time buckets to split live write load.** If all writes hit "today", consider hash buckets or another mechanism.
5. **Do not hash everything blindly.** Hashing can destroy locality for critical range queries.
6. **When bucketing, design read paths and cursors simultaneously.** A write-only optimization simply shifts cost onto reads.
7. **Account for secondary indexes and derived aggregates.** Hotspots often hide in secondary update paths.
8. **Keep entity IDs stable and independent of storage layout when needed.** This helps migrations and idempotency.
9. **Never treat a partition key as authorization.** `tenantId` in a key is only for routing; enforce real permissions.
10. **Verify limits on the exact product configuration.** Node count, consistency, item size, indexes, and storage engine dictate real capacity.
11. **Plan for late events and retries.** Keys must be computed consistently from authoritative data.
12. **Leave headroom and a key-migration plan.** A design passing today's load still needs observability and a plan when top tenants grow severalfold.

## 19. Practice exercise: choosing keys for a ride-hailing app

A ride-hailing service has:

- 80,000 drivers and 4,000,000 historical rides.
- Ride volume grows by 100,000 rides/day.
- One major city generates 65% of ride requests during rush hour.
- Riders need **their 20 newest rides**, and drivers need **daily ride history**.
- Operations needs to query **active rides in an area**, with freshness under a few seconds.
- Dispatching must never assign the same driver to two concurrent rides.
- During promotions, one area's traffic can spike 5×.

Evaluate the candidates:

~~~text
A. PK = cityId
   SK = createdAt#rideId

B. PK = riderId
   SK = createdAt#rideId

C. PK = driverId#day
   SK = createdAt#rideId

D. PK = cityId#day#bucket
   SK = createdAt#rideId
   bucket = stableHash(rideId) % 16

E. PK = rideId
   + read models by rider/driver/active-city
~~~

### Task 1 — Distribution and limits

For each option, predict:

- Which partition can become the largest and hottest?
- What extra metrics must be measured to size the problem?
- If 65% of requests hit one `cityId`, does `hash(cityId)` spread that city's load across nodes?
- Does a daily bucket split the city's load during the current hour?
- Under D, how many branches does a city/day query touch and how must they merge?

### Task 2 — Query paths

Propose tables/access paths serving:

- **20 newest rides for one rider**.
- **7-day history for one driver**.
- **Active rides by area**, needing sub-several-second freshness.
- **Lookup one ride by `rideId`**.

Explain why a single table whose partition key optimizes one query does not automatically optimize the other three. If multiple read models are needed, specify authoritative source, sync lag, and duplicate-event handling.

### Task 3 — Correctness under concurrent updates

Suppose two requests try to assign the same idle driver to two rides simultaneously. Why does splitting ride data across many partitions **not enforce the invariant that a driver accepts at most one active ride**? Propose an atomic conditional decision point per driver or another coordination mechanism, including retries and failure handling.

### Task 4 — Design benchmarks

Construct at least four scenarios: uniform distribution, hot city, 5× traffic spike, and repeated updates to one driver/`rideId`. Measure **read/write p99, hot partitions, read branch count, errors, retries, partition size, and correctness under contention**.

### Solution guidance

Do not store all rides under **cityId** if one hot city drives most writes. A primary table keyed by **rideId** supports ride lookups and distributes creations, while **read models** serve rider/driver timelines and active area rides. If the city read table takes heavy writes, evaluate **city + time bucket + hash bucket** and measure fan-out cost. Driver assignment must go through an **atomic/consistent write path keyed by driver or an authoritative dispatch service**—never infer safety from ride records being partitioned.

**Conclusion:** A good partition key is not simply one that distinguishes many records. It is a balanced choice across **query selectivity**, **key-distribution skew**, **per-partition size and throughput**, **read fan-out**, **business invariants**, and **future migration cost**. Put all of these into your workload profile and falsifiable benchmarks before locking in a NoSQL design.
