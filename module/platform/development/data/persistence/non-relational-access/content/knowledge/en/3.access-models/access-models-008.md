# Avoiding Hot Keys, Oversized Records, and Unbounded Partitions

## 1. Problem Statement: A Good Storage Model Must Withstand Data and Traffic Growth

In Java applications using NoSQL, a data model can run very fast with a few thousand records yet degrade sharply as users or traffic grow. Often the culprit is not a cluster-wide lack of CPU or RAM, but **too many operations concentrating on a single key, a single record, or a single storage partition**.

Imagine an article management service: a viral post receives tens of thousands of views, likes, and comments; an enterprise account generates millions of events; a social graph has one user following huge numbers of accounts. Designs that look sensible at first can trigger three problems:

1. **Hot key / contention point:** many operations converge on one key, row, or synchronization point, causing resource bottlenecks or write contention.
2. **Oversized record / big key:** one document, value, or list under a single key grows continuously, increasing read/write cost, network transfer, and memory pressure.
3. **Unbounded partition:** all data for an entity pours into one partition with no practical bound on row count, bytes, or retention time.

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access document, key-value, wide-column, and graph models via MongoDB, Redis, Cassandra, and Neo4j. When selecting drivers and designing reads/writes, indexes, consistency, transactions, scalability, and error handling, examine **which unit actually bears the load**. Adding nodes to a cluster will not automatically fix the problem if every request still lands on that single unit.

After this lesson, you should be able to:

- Distinguish hot keys, write contention, big documents/big keys, wide partitions, and supernodes.
- Spot designs containing unbounded arrays, lists, partitions, or relationships.
- Design **time-based bucketing**, **controlled sharding**, **child-record splitting**, **key-based pagination**, and data size caps.
- Explain trade-offs in queries, transactions, consistency, and result-merging costs after distributing writes.
- Measure and test skewed workloads rather than testing only uniform averages.

## 2. Understanding the Three Problem Types Properly

| Issue | Symptoms | Example | Primary Risk |
|---|---|---|---|
| **Hot key / contention point** | One key receives a disproportionate share of requests; p95/p99 spikes under high concurrency | Every like updates `posts._id=P-101` or Redis `like_count:P-101` | Bottleneck at one key, row, node/partition; write conflicts or long queues |
| **Oversized record** | Document/value size or list length grows with element count | Embedding every comment into `comments[]` inside one MongoDB document | High bandwidth and memory cost; heavy updates/deserialization; hits size ceilings |
| **Unbounded partition** | Row or byte count of a partition grows indefinitely | Cassandra `PRIMARY KEY ((customer_id), event_time)` storing lifetime history | Slow partition reads, compaction/repair pressure, tombstones, uneven distribution |
| **Graph supernode** | One node has massive relationship count; queries fan out broadly | One `(:User)` connected to millions of `:FOLLOWS` edges | Expensive traversals, relationship updates can contend depending on operations |

These problems can co-occur, yet **are not identical**. A tiny Redis key can still run hot if hit tens of thousands of times per second. A large MongoDB document that is rarely touched incurs I/O overhead without write contention. A Cassandra partition with millions of rows may not be immediately hot yet causes trouble during queries or maintenance.

In this context, **hot key** mainly refers to a key absorbing disproportionate traffic. Lock contention is a possible symptom inside the engine or application code; it does not imply all NoSQL stores share the same internal locking mechanics.

## 3. Analyze Load Before Designing Access Keys

Systems must describe **access patterns**, not just entities:

| Question | Example for Post `P-101` | Design Consequence |
|---|---|---|
| What is read, by which key? | Read post body by ID | Document + ID-keyed cache works well |
| What is written, how often? | Each like updates a counter | Single row holding total count can become a write hotspot |
| Which lists are queried? | 30 latest comments on the post | Store comments separately, sorted and paginated |
| How long does data live? | Interaction events retained 90 days | Partition by time with appropriate TTL |
| Which units skew? | 1% of posts take 80% of reads | Load tests must include hot posts, not just random IDs |
| How accurate must it be? | Inventory must be exact; view counts can lag | Decides whether counters can be sharded and summed asynchronously |

Measure **distribution across keys/partitions**, not just aggregate requests per second. For example, 20,000 requests/second where 10,000 hit a single `postId`: servers may have idle capacity while that single key saturates.

A simple mental model:

> **Heat of a storage unit ≈ concurrent operations hitting that unit × cost per operation.**

This is a reasoning aid, not an exact latency formula: replication, network limits, schedulers, query types, and storage engines all matter. Still, it clarifies when to **reduce operations** (caches, batching, request coalescing), **cut per-op cost** (indexes, narrow reads, pagination), or **spread operations** (shards/buckets).

## 4. Avoiding Hot Keys: Tailor to Workload Type

### 4.1. Hot Reads: Offload the Source, Control Refresh Timing

Suppose `GET /posts/P-101` drives 30% of traffic. If content rarely changes, cache by ID in Redis, put public assets behind a CDN, or cache in-process at the app tier. These cut MongoDB read volume.

However, **a Redis key itself can become a hot key**. Redis Cluster does not automatically split one key across nodes: each key maps to one hash slot served by one shard. Hashing the same `postId` always hits the same location.

Situational options:

- **Application-level request coalescing / single-flight:** concurrent cache misses trigger only one source load per process; coordinate across processes if needed.
- **TTL jitter:** prevent thousands of keys from expiring at the exact same second by adding small random offsets to TTLs.
- **Multi-tier caching or eligible replica reads:** reduce load on one node; requires invalidation rules and awareness of replica lag.
- **Trim returned payloads:** list endpoints return summaries; detail endpoints fetch full bodies.
- **Guard the source during stampedes:** timeouts, rate limits, concurrency limits, circuit breakers, and serving stale only when business rules allow.

Do not blindly duplicate a Redis key into ten copies to spread read load without a plan for **distributed reads, refreshes, and invalidating every copy**. That adds consistency overhead.

### 4.2. Hot Writes: Many Updates Hitting One Record

Initial like-counter design:

~~~text
MongoDB collection: posts
{ _id: "P-101", title: "...", likeCount: 1200 }

On every like:
  db.posts.updateOne({ _id: "P-101" }, { $inc: { likeCount: 1 } })
~~~

`$inc` is atomic within one MongoDB document. That avoids naive read-modify-write lost updates, **but does not eliminate the centralized write point**: every like still mutates the same document. When individual likes must also be tracked to prevent double-counting, idempotency and event identity must still be handled.

If business logic accepts **approximate or slightly lagged** counts, use a *sharded counter* splitting totals across buckets:

~~~text
like_counter:{postId}:{shardId}
like_counter:P-101:0  -> 351
like_counter:P-101:1  -> 278
like_counter:P-101:2  -> 305
like_counter:P-101:3  -> 292

Displayed total = sum of read shards / latest aggregated value
~~~

The app picks a shard from `eventId` or a stable distribution key, increments that shard, and sums on read or via a periodic projection. Redis can use `INCR` across keys; MongoDB can use separate counter documents. To avoid double-counting on retries, record action IDs or use proper idempotent processing. Spreading `INCR` without idempotency does not ensure a like is counted once.

**Trade-off:** lowers per-row write pressure at the cost of reading more keys or aggregating results; displayed totals may lag. In Redis Cluster, note that keys sharing a `{hashTag}` land in the same hash slot: accidentally tagging all counter shards identically piles them onto one Redis shard. For account balances, inventory, or strict spending limits, **never replace an exact authoritative check with summed independent counters**. Use reservations, contention control, or quota-allocation models with clear invariants.

### 4.3. Distributed Locks and Transactions Can Also Bottleneck

A coarse distributed lock like `lock:all-orders` forces every order through one queue. When contention is actually per order, `lock:order:{orderId}` narrows scope. Still, distributed locks introduce lease expiration, retries, crashes, and fencing issues; for critical data, prefer consistency primitives of the **authoritative store** (conditional updates, transactions, unique constraints, compare-and-set) whenever feasible.

MongoDB optimistic concurrency example:

~~~javascript
db.orders.updateOne(
  { _id: "O-108", status: "PENDING", version: 7 },
  { $set: { status: "PAID" }, $inc: { version: 1 } }
)
// modifiedCount = 1: succeeded
// modifiedCount = 0: status/version changed or order missing
~~~

Conditional updates enforce business rules, though a continuously mutated entity can still suffer high conflict/retry rates. In that case, analyze whether independent writes can be split, business mutations serialized per entity, or update frequency lowered without breaking invariants.

### 4.4. Hot Partitions from Poor Shard Key Choices

In MongoDB sharding, low-cardinality shard keys (e.g., `region` with a handful of values) or skewed distributions cause imbalance. Monotonically increasing range shard keys also risk piling writes onto one chunk/shard in certain setups.

Hashed shard keys can distribute **distinct key values** better for suitable queries; **they do not split a single logical key value across multiple shards**. If all writes target `_id=P-101`, spreading writes requires changing data structure (e.g., counter shards)—merely switching from ranged to hashed will not fix it.

Changing a shard key also impacts queries: range queries or queries missing the shard key may scatter across shards. Weigh write distribution, targeted routing, and fan-out cost together.

## 5. Oversized Records: Avoid Unbounded Arrays and Values

### 5.1. MongoDB: Documents Should Not Swallow All Child Data

Suppose all comments are embedded inside the post:

~~~javascript
{
  _id: "P-101",
  title: "A popular post",
  comments: [
    { id: "C-1", text: "...", createdAt: ISODate("2026-01-01T00:00:00Z") }
    // Grows indefinitely with comment volume
  ]
}
~~~

Problems include:

- MongoDB enforces a **16 MiB cap per BSON document**. Unbounded arrays can hit that ceiling.
- Reading basic post metadata drags along huge payloads unless fields are projected out.
- Writing many comments to one document increases contention on that entity and document size management overhead.
- Paginating elements inside a massive array scales poorly compared to separate child records backed by indexes.

Bounded design:

~~~javascript
// posts: store post attributes and compact summary fields
{ _id: "P-101", title: "...", recentCommentCount: 81234 }

// comments: each comment is its own document
{
  _id: ObjectId("65a100000000000000000001"),
  postId: "P-101",
  createdAt: ISODate("2026-01-01T00:00:00Z"),
  authorId: "U-19",
  text: "..."
}

db.comments.createIndex({ postId: 1, createdAt: -1, _id: -1 })

// Page 1: fetch only the 30 newest comments
db.comments.find({ postId: "P-101" })
  .sort({ createdAt: -1, _id: -1 })
  .limit(30)
~~~

For subsequent pages, use **keyset pagination** with the (`createdAt`, `_id`) pair of the prior page's last item:

~~~javascript
db.comments.find({
  postId: "P-101",
  $or: [
    { createdAt: { $lt: ISODate("2026-01-01T00:00:00Z") } },
    {
      createdAt: ISODate("2026-01-01T00:00:00Z"),
      _id: { $lt: ObjectId("65a100000000000000000001") }
    }
  ]
}).sort({ createdAt: -1, _id: -1 }).limit(30)
~~~

This illustrates the sort/cursor rule: cursor timestamp and ID must come from **the actual last record of the prior page**, not hardcoded values. `_id` serves as a tie-breaker stabilizing order when timestamps collide. Verify indexes using `explain` on realistic data.

**When should you embed?** When the subset is small, element count **is bounded by business rules**, and child data is read/updated alongside the parent—for example, up to five tags or a few configuration entries. Avoid embedding lists that grow unboundedly with user activity or time.

### 5.2. Redis: Big Keys Are Not Just Long Strings

A `big key` can be a huge JSON String, a Hash with countless fields, or a List/Set/Sorted Set holding millions of items. Full-read commands like `HGETALL` or `LRANGE key 0 -1` incur heavy network/CPU cost; deleting a huge key can spike latency while freeing memory.

Example storing a user's entire timeline:

~~~text
Poor fit:
  SET timeline:U-1 "<JSON containing millions of posts>"

More suitable depending on needs:
  Store the authoritative timeline in a time-queryable store
  Cache page 1 or small pages with TTL and item caps
  Use ZRANGE/HSCAN incrementally or fetch individual IDs rather than all at once
~~~

Key practices:

- Cap item counts and byte sizes per key where business rules permit.
- Read only the needed slice; use cursors/pagination and avoid full-collection commands on hot paths.
- Redis provides `UNLINK` to decouple memory reclamation from synchronous key deletion; still monitor memory and workload impact.
- Track unusually large keys/element counts, memory consumption, and command latencies. TTL does not cure oversized values while the key remains live.

### 5.3. Cassandra: Row Size Differs from Partition Size

In Cassandra, small rows do not guarantee a small partition. One partition can hold vast clustering rows; oversized partitions strain queries, compaction, repair, memory, and I/O. TTL expirations also leave tombstones for a period rather than instantly purging bytes from disk.

Unbounded example:

~~~sql
CREATE TABLE events_by_stream (
    tenant_id uuid,
    stream_id uuid,
    event_time timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY ((tenant_id, stream_id), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id DESC);
~~~

Every event for `(tenant_id, stream_id)` lands in one partition whether retained 1 day or 10 years. For high-rate streams, that partition grows forever. Putting `LIMIT 50` on queries **does not stop the partition from growing**.

### 5.4. Neo4j: Avoid Stuffing Unbounded Lists into Properties

In graphs, never turn a `(:User {id})` node into a giant `allFollowerIds` array property; relationships fit far better. Yet attaching millions of edges to one node creates a **supernode**, making full-neighborhood traversals expensive.

Mitigations depend on queries: filter by relationship type/direction, apply selective predicates early, bound traversal depth, paginate by suitable keys, maintain separate projections/summaries, or—only with performance evidence—consider intermediate grouping/time nodes. Splitting a supernode complicates traversals; never split purely because degree looks high. Run `PROFILE`/`EXPLAIN` and benchmark on realistic graph sizes.

## 6. Unbounded Partitions: Designing Bounded Buckets and Shards

### 6.1. Time-Based Bucketing

A straightforward way to bound Cassandra data puts a **time bucket** in the partition key:

~~~sql
PRIMARY KEY ((tenant_id, stream_id, bucket_yyyymm), event_time, event_id)
~~~

Instead of one lifetime partition per stream, each month gets its own partition. Fetching latest events reads the current bucket, stepping back to prior buckets when needed.

Key points:

- **Monthly** buckets work only when event rates are modest and real partition sizes stay acceptable.
- Streams emitting millions of events/day may require **daily or hourly** buckets; never judge size from bucket naming alone.
- Querying across multiple buckets increases read trips and requires merging results; pick bucket granularity from both **write rate** and **typical read window**.
- Enforce one timezone (usually UTC) and clear bucket boundary rules so events do not land in wrong periods across timezones.

### 6.2. Adding Shards When Time Buckets Still Run Too Hot

If one stream emits heavy bursts within a single hour, even hourly partitions can overload. Add `shard` to the partition key:

~~~sql
CREATE TABLE events_by_stream_bucket (
    tenant_id uuid,
    stream_id uuid,
    bucket_yyyymm text,
    shard int,
    event_time timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY (
        (tenant_id, stream_id, bucket_yyyymm, shard),
        event_time,
        event_id
    )
) WITH CLUSTERING ORDER BY (event_time DESC, event_id DESC);
~~~

In this example, `bucket_yyyymm` takes values like `202611` and `shard` ranges `0..7`. Higher workloads warrant revisiting bucket duration and shard count; field names above assume monthly buckets, so switching to daily/hourly requires updating both contract and column names.

~~~mermaid
flowchart LR
    A["Java writes event to stream S"]
    B["Compute UTC bucket from event_time"]
    C["Select shard via hash(eventId) mod N"]
    D1["Partition S / bucket / 0"]
    D2["Partition S / bucket / 1"]
    D3["Partition S / bucket / ..."]
    DN["Partition S / bucket / N-1"]
    R["Java read: choose needed buckets,\nread shards and merge by time"]
    A --> B --> C
    C --> D1
    C --> D2
    C --> D3
    C --> DN
    D1 --> R
    D2 --> R
    D3 --> R
    DN --> R
~~~

**Key insight:** writers and readers must share the exact same bucket and shard calculation rules. For a given event, deriving shard from `eventId` must remain deterministic so retries hit the same row. Changing shard count from 8 to 16 requires a read strategy for historical data (e.g., time/stream-versioned config or migration); never change the constant expecting old data to relocate itself.

### 6.3. Java Example with Cassandra Java Driver

Using DataStax/Apache Cassandra Java Driver 4.x (`CqlSession`, `PreparedStatement`). `eventId` is the event's stable UUID; `eventTime` and bucket use UTC. Session setup, retries, and timeouts live in application bootstrap.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.UUID;

public final class StreamEventWriter {
    private static final int SHARDS = 8;
    private static final DateTimeFormatter BUCKET_FORMAT =
            DateTimeFormatter.ofPattern("uuuuMM").withZone(ZoneOffset.UTC);

    private final CqlSession session;
    private final PreparedStatement insert;

    public StreamEventWriter(CqlSession session) {
        this.session = session;
        this.insert = session.prepare(
                "INSERT INTO events_by_stream_bucket " +
                "(tenant_id, stream_id, bucket_yyyymm, shard, event_time, event_id, payload) " +
                "VALUES (?, ?, ?, ?, ?, ?, ?)"
        );
    }

    public void append(
            UUID tenantId,
            UUID streamId,
            UUID eventId,
            Instant eventTime,
            String payload
    ) {
        String bucket = BUCKET_FORMAT.format(eventTime);
        int shard = Math.floorMod(eventId.hashCode(), SHARDS);

        session.execute(insert.bind(
                tenantId, streamId, bucket, shard, eventTime, eventId, payload
        ));
    }
}
~~~

In production, also specify:

- **Idempotency:** upserting the same primary key avoids *duplicate-key rows*; if payload or timestamp changes across retries, or business processing must occur exactly once, enforce appropriate invariants and checks.
- **Durability and consistency:** select replication factor, consistency levels, timeouts, and retries properly; one driver call never creates a distributed transaction with another database.
- **Late-arriving events:** derive buckets consistently from `eventTime` or `ingestTime` per contract; late events may write into older buckets.
- **Deletion/retention:** TTLs and compaction must fit retention windows, tombstone counts, and late arrivals; measure instead of assuming TTL automatically keeps partitions clean.

### 6.4. Reading Across Multiple Partitions

Querying one concrete partition:

~~~sql
SELECT event_time, event_id, payload
FROM events_by_stream_bucket
WHERE tenant_id = ?
  AND stream_id = ?
  AND bucket_yyyymm = ?
  AND shard = ?
  AND event_time <= ?
LIMIT 50;
~~~

To fetch **the 50 newest events across the entire stream**, the API cannot query just one shard. It must:

1. Identify the latest time bucket that can contain events.
2. Query shards in that bucket with bounded concurrency.
3. Merge results by `(event_time DESC, event_id DESC)` and pick the global top 50.
4. Step back to earlier buckets if needed; track per-bucket/shard cursors (or a reconstructible cursor protocol).
5. Bound fan-out, memory, and execution time; on SLA breach, return an error or partial results **only if the API contract allows**.

`LIMIT 50` caps only each individual query, not the combined 8-shard total. `event_time <= ?` is only an upper time bound; when paginating, application code must compare `(event_time, event_id)` and exclude items at or before the cursor in strict order to avoid duplicates or skips on tied timestamps. Multi-shard reads add requests and complexity. If the primary use case reads only the latest 50 events, consider maintaining a **bounded "latest 50" projection** with defined refresh and rebuild rules.

### 6.5. Estimating Partition Size Before Choosing a Bucket

Suppose a stream emits **200 events/second** with **500-byte** average payloads across **16 shards**. *Payload-only* estimate per partition:

\[
\text{bytes/partition} \approx
\frac{\text{events/sec} \times \text{bytes/event} \times \text{seconds/bucket}}
{\text{shard count}}
\]

- **1-day** bucket: `200 × 500 × 86,400 / 16 = 540,000,000 bytes`, roughly **540 MB payload/partition**.
- **1-hour** bucket: `200 × 500 × 3,600 / 16 = 22,500,000 bytes`, roughly **22.5 MB payload/partition**.

Actual disk size includes keys, metadata, SSTable overhead, compression, and tombstones; load can also skew across shards. This calculation is a starting check to weed out clearly unbounded designs, **not a universal Cassandra "safe partition" rule**. Validate via real measurements, query shapes, compaction behavior, and version-specific guidance.

For low-traffic streams, 16 shards add needless overhead; pick shard counts from load distribution and managed updates.

## 7. Comparing Mitigations Across NoSQL Engines

| Technology | Common Hotspots / Size Issues | Applicable Solutions | Trade-offs to Remember |
|---|---|---|---|
| **MongoDB – document** | One heavily updated document; unbounded embedded arrays | Split child collections, bounded embedding, compound indexes, optimistic concurrency, sharded counters where valid | App/aggregation joins; multi-doc transaction cost; hashed shard keys cannot split one hot document |
| **Redis – key-value** | Heavily read/written key; huge Hash/List/ZSET; cache stampedes | Tiered caching, payload trimming, TTL jitter, paged reads, intentional multi-key/sharding, `UNLINK` | Key splitting complicates invalidation, aggregation, consistency; TTL does not prevent stale reads |
| **Cassandra – wide-column** | Overly wide time partitions; excessive rows or write density in one partition | Hourly/daily/monthly buckets, added shards, proper clustering columns, sensible TTL/retention | Read fan-out and merging; managing bucket/shard versions, compaction, tombstones |
| **Neo4j – graph** | Supernodes with massive edges, broad traversals; concentrated edge writes | Filter edge types/directions, early predicates, start-node indexes/constraints, dedicated projections, optional hub nodes | Alters graph structure and traversal semantics; high degree alone does not prove a bottleneck |

### When Not to Scatter Writes Arbitrarily

A view counter can tolerate lagged aggregation; **sellable inventory** usually cannot. Splitting one SKU's stock across 16 shards and letting each decrement independently allows 16 concurrent requests to oversell total stock. Partitioned inventory works only with pre-allocated **quotas/reservations** maintaining invariants, or by routing final approval to an authoritative concurrency-controlled store.

Similarly, *eventual consistency* on a projection is insufficient for APIs promising "charged exactly once." Define authoritative owners, conditional writes, idempotency, and timeout-retry handling explicitly.

## 8. Migration Plan When Data Is Already Hot or Oversized

In running systems, fixing schemas takes more than editing primary keys. A safe workflow:

1. **Measure and confirm:** identify top keys/partitions by request rate, size, p99, errors/timeouts, retries, and slow queries.
2. **Design the new model:** bound element/byte/time limits per unit; verify query patterns and consistency properties.
3. **Create a versioned structure:** e.g., `events_by_stream_bucket_v2` with `bucket + shard`; manage reading both old and new buckets.
4. **Controlled batch backfill:** read the authoritative source, write idempotently to the new model; checkpoint progress without spiking load.
5. **Sync live changes during transition:** via CDC/outbox or defined mechanisms; handle late events and duplicate writes.
6. **Verify and gradually shift reads:** compare row counts, checksums/key fields, latency, p99, and pagination ordering; cut over fully only after targets pass.
7. **Retire legacy data per policy:** after rollback/retention windows clear and recovery options are verified.

**Application-level dual writes** to two independent stores risk succeeding on one and failing on the other. If used, build reconciliation/compensation tooling and error handling; outbox or CDC usually manages sync more reliably when an authoritative source exists.

## 9. Testing, Observability, and Operations

### 9.1. Do Not Test Only Uniform Traffic

Include both normal and skewed extreme cases in test suites:

- **Hot read:** 50% of traffic reading the same `postId`; test cache hits and simultaneous cache misses.
- **Hot write:** hundreds of threads incrementing a counter or updating the same `orderId`; watch conflicts, retries, and latency.
- **Large record:** documents near acceptable array limits; Redis keys with hundreds of thousands of entries; APIs reading only page 1.
- **Wide partition:** streams with millions of rows, heavy tombstones, and late arrivals; query inside and across buckets.
- **Graph skew:** abnormally high-degree nodes; profile concrete traversal queries with `PROFILE`.
- **Failure/recovery:** Redis disconnects, slow Cassandra nodes, lagging or replaying consumers; verify retry/backoff and convergence.

### 9.2. Observability Metrics

| Area | Metrics / Evidence to Collect | Question to Answer |
|---|---|---|
| API/Java | p50/p95/p99, throughput, timeouts, queue depth, retry counts | Do users experience slowdowns under skewed load? |
| Key distribution | Top keys by request rate, write volume, and size | Do a few keys dominate traffic? |
| MongoDB | Profiler/slow queries, `explain`, document sizes, write conflicts, shard activity | Is a specific document, index, or shard bottlenecking? |
| Redis | Latency/slowlog, memory usage, big keys, evictions, hit/miss | Are full-collection ops or cache stampedes occurring? |
| Cassandra | Partition sizes, tombstones, read/write latencies, compaction, GC/repair, load balance | Does bucketing keep sizes and load within measurable bounds? |
| Neo4j | Query plans, traversal duration, rows/relationships expanded, contention | Are queries genuinely degraded by supernodes? |
| Sync | Outbox/consumer lag, replays, source-vs-projection drift | Can correct results be rebuilt after failures? |

For extreme values, inspect **max, high percentiles, per-tenant/key breakdowns, and trends over time**—never judge solely by cluster-wide averages.

### 9.3. Example Acceptance Criteria

Instead of declaring "partitions must be under X MB" for every system, define measurable project criteria: `p99 GET /posts/{id}` below API latency target under realistic skew; conflict rate within acceptable bounds; test partitions can be read, repaired, and compacted within target windows; multi-shard APIs stay within request and memory budgets.

Specific thresholds come from benchmarks on your database version, replication settings, data model, and infrastructure. **No single shard count, TTL, or bucket duration fits every workload.**

## 10. Design Exercises

### Exercise 1 — View Counter

A news site has a viral article where every view directly updates `viewCount` on the same MongoDB document. Propose how to relieve the hotspot if view counts may lag by 30 seconds.

**Solution hints:** buffer views through batching/queues, or split counters into shards and periodically merge into an aggregated total, cutting direct writes on the article document. Specify duplicate-event handling, display lag, and consumer-failure reconciliation. If unique views are required, enforce ID-based deduplication.

### Exercise 2 — 3-Year Interaction History

A Cassandra table uses `PRIMARY KEY ((user_id), event_time)` storing all user actions for three years. Why does `LIMIT 20` fail to solve the root issue?

**Solution hints:** `LIMIT` caps only returned rows per query; the partition still grows endlessly. Add sufficiently narrow time buckets; if a fresh bucket still runs hot, add shards. Build the API to read across buckets and merge for the global top 20; audit retention and tombstones.

### Exercise 3 — Oversized List Cache

Redis stores one JSON String holding all comments of post `P-101`, yet the API displays only the first 25 comments. Redesign the model.

**Solution hints:** store comments separately in MongoDB indexed by `postId, createdAt, _id`; use cursor/keyset pagination and cache page 1 or individual pages with TTL and size caps. Never rewrite the full JSON of all comments on every new comment.

### Exercise 4 — Is a Hashed Shard Key Enough?

All like increments for post `P-101` hit the same MongoDB document. Does switching the shard key to hashed eliminate the hotspot?

**Solution hints:** No. Hashed shard keys distribute **distinct key values**; one document still resides on one shard. Reduce document write frequency, split counter shards, or change the write model if requirements allow.

### Exercise 5 — Supernodes

In Neo4j, a user node has several million relationships. Must it immediately be split into virtual sub-nodes?

**Solution hints:** No. First measure real queries with `PROFILE`; check whether queries scan all edges or can filter by direction/type, use indexes/constraints, and bound results. Consider remodeling the graph only if that node demonstrably bottlenecks queries/updates and after evaluating semantic impacts.

## 11. Practical Takeaways

- **Hot keys** are load-distribution issues: pinpoint the exact key, document, partition, or lock absorbing traffic.
- **Oversized records** are unit-bounding issues: avoid unbounded arrays/collections/values; split child data and paginate via indexes.
- **Unbounded partitions** are lifecycle and key-modeling issues: add time buckets, shard when justified, and measure real partition size and load.
- **Distributing writes always has a cost:** reads require fan-out/merging, sync can lag, retries need idempotency, and changing shard rules requires migration plans.
- **Pick solutions around business invariants:** view counts can lag, whereas inventory or money must never sacrifice correctness merely to spread writes.

Across MongoDB, Redis, Cassandra, and Neo4j, the best starting checklist remains: **which queries run, which keys bear the load, which units grow over time, how exact must data be, and how do you recover?** Answering those five questions steers driver choice and read/write design before tuning raw hardware.
