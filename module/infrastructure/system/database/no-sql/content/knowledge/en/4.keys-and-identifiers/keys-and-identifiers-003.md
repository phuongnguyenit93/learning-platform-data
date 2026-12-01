# UUIDs, Ordered Identifiers, and Their Impact on Load Distribution

In a NoSQL system, every product, order, or event typically needs a **stable identifier** for access, reconciliation, and linking data. However, two identifiers that are both unique do not necessarily have the same impact on performance. Monotonically increasing IDs can help an index write more sequentially, yet can also concentrate all new writes onto a single data region. Random IDs can spread keys widely, yet force certain index structures to update across many scattered locations. Time-encoded IDs like UUIDv7 offer near-chronological ordering, yet **do not automatically solve load distribution**.

This lesson frames identifier selection within the **Keys and Identifiers** module of NoSQL Databases: separating entity IDs from keys used for partitioning, understanding UUID families and ordered IDs, and then choosing storage formats and testing against real queries and workloads.

## 1. Distinguishing entity ID, primary key, partition key, and sort key

Before comparing UUIDv4 and UUIDv7, separate four concepts:

| Concept | Responsibility | Example |
| --- | --- | --- |
| **Entity ID** | Stably names an entity; unchanged when attributes change | `orderId = UUIDv7(...)` |
| **Primary key** | Distinguishes records under the data store's uniqueness rules | `orderId`, or the pair `(tenantId, orderId)` |
| **Partition/shard key** | Determines which region/node a record or request routes to | `hash(orderId)`, `tenantId`, `(day, bucket)` |
| **Sort/clustering key** | Determines record ordering within the scope organized by that key | `createdAt#orderId` |

In some NoSQL databases, the primary key has only one component and also serves as the partition key. In others, the primary key consists of **partition key + sort key**. Some databases determine shards by hashing a user-chosen field, some use key ranges (*range partitioning*), and others manage partitioning differently. **There is no single universal routing rule across all NoSQL engines.**

Consider this document:

~~~json
{
  "orderId": "0196...-7...-...",
  "tenantId": "shop-17",
  "createdAt": "2026-11-14T08:20:00Z",
  "total": 350000
}
~~~

One design might use `orderId` as both the entity ID and the partition key. Another uses `tenantId` to co-locate orders from the same store. A third uses `day#bucket` to spread writes per day. **The exact same `orderId` value can produce vastly different load distributions** depending on how the data store uses it.

## 2. Which properties must be balanced when choosing an ID?

You cannot evaluate an ID solely by asking "will it collide?". You must examine all of these together:

1. **Unique within what scope?** One process, one node, one region, multiple regions, or system-wide?
2. **Where is it generated?** Application, offline client, centralized ID allocation service, or database?
3. **Is it ordered?** Strictly global monotonic, roughly time-ordered, monotonic within a single node, or completely random?
4. **How is the ID stored and compared?** 16-byte binary, string, 64-bit integer; byte comparison, numeric comparison, or string collation?
5. **Is the ID a routing key or just an attribute?** Hash partitioning, range partitioning, and ordered indexes behave differently.
6. **Do users see the ID?** IDs containing timestamps or machine info can leak metadata; unguessable IDs must never replace authorization.
7. **Does it need to be created before saving?** Distributed or offline systems often need to generate IDs without calling a shared allocator.

These properties create trade-offs—there is no single "best ID type for every NoSQL database."

## 3. What is a UUID and which versions matter?

A **UUID (Universally Unique Identifier)** is a 128-bit identifier. Its familiar textual representation consists of 32 hexadecimal digits separated by four hyphens:

~~~text
xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
           ^         ^
     version field  variant field
~~~

Example of a valid UUIDv4:

~~~text
550e8400-e29b-41d4-a716-446655440000
~~~

The canonical text form is **36 characters** long, whereas the UUID value itself is **16 bytes**. If your data store and drivers support a binary UUID or dedicated UUID type, evaluate using it instead of defaulting to long strings. Maintain consistency in encoding and comparison across all applications.

Notable versions:

| ID type | High-level construction | Typical ordering | Key considerations |
| --- | --- | --- | --- |
| **UUIDv4** | Mostly random bits; 122 random bits | No chronological order | Easy to generate distributedly; poor locality in ID-ordered indexes |
| **UUIDv1** | Timestamp alongside node identifier/value and clock sequence | Does not sort naturally by time when comparing canonical strings in all cases | May leak timestamp/node information depending on generation |
| **UUIDv6** | Reordered time layout from v1 to support ordering | Roughly chronological when represented/compared properly | Check library and data store support |
| **UUIDv7** | Millisecond timestamp prefix, followed by random/collision-avoidance bits and optional counter | **Roughly chronological** under compatible comparisons | Concentrates inserts at the tail of the ID range if stored ordered; does not guarantee true occurrence order across events |
| **UUIDv8** | Custom layout per version specification | Design-dependent | Use only with a clear identifier contract and compatibility requirements |

UUIDv4 and UUIDv7 are most commonly compared in new designs needing independent ID generation across processes. The modern standard defining these versions is **RFC 9562**.

### 3.1. UUIDv4: random, encodes no time

UUIDv4 has fixed version/variant bits and **122 bits allocated to randomness**. When using a proper random source, collision probability is negligible across many practical workloads; note that this is **not a mathematical proof that a collision can never occur**.

Pros:

- Requires no synchronized clocks or shared ID allocation server.
- Can be generated before sending a request, even when a device is offline.
- When **hashing the ID itself** for routing across many distinct IDs, keys tend to spread evenly.
- Does not directly encode creation time in the ID.

Cons:

- Creation order cannot be inferred from the ID; "newest first" queries require a timestamp field or another index structure.
- When stored in a **B-tree/B+tree ordered by ID**, new values land across many scattered regions, which can cause random writes, poor page cache efficiency, or page splits.
- In some systems, storing UUID strings instead of binary/UUID types inflates key and index sizes.

Java example:

~~~java
import java.util.UUID;

public class OrderIdExample {
    public static void main(String[] args) {
        UUID orderId = UUID.randomUUID(); // UUID version 4
        System.out.println(orderId);
    }
}
~~~

Java's `UUID.randomUUID()` produces UUIDv4. Do not assume Java 21 includes an equivalent built-in UUIDv7 generator; if you want UUIDv7, choose an appropriate library/implementation and verify generator correctness.

### 3.2. UUIDv7: time-prefixed

UUIDv7 uses the **first 48 bits for a Unix timestamp in milliseconds**. Next come version and variant bits, while the remaining bits hold randomness, counters, or sub-fields per standards-compliant generation. The total bits available after the timestamp and fixed bits is **74 bits**.

~~~text
UUIDv7 — 128 bits

| 48-bit timestamp (milliseconds) | version=0111 | 12-bit rand_a |
| variant=10 | 62-bit rand_b |

In some generator implementations, part of rand_a/rand_b may
be used according to the standard's counter/monotonicity rules.
~~~

Because the timestamp sits in the most significant bits, UUIDv7 **usually sorts close to generation time**, provided the system compares UUIDs using compatible byte/binary order or uniform canonical representation. However, note:

- Two IDs generated in the **same millisecond** are not guaranteed to reflect creation order unless the generator supports intra-millisecond monotonicity.
- Two machines with **clock skew** can generate IDs whose order differs from the actual event order.
- An ID can be generated before data is written/committed; ID order is therefore **not commit order**.
- The timestamp inside the ID comes from the generator; it cannot be treated as trusted business time if clients can tamper with it.

UUIDv7 is useful when you want **distributed ID generation** combined with rough chronological ordering. It does not replace an authoritative `createdAt` field managed by the system, nor does it replace an event sequence/offset when exact ordering is required.

### 3.3. Other ordered IDs

Some ecosystems also use:

| Type | Typical layout | Sortability | Trade-offs |
| --- | --- | --- | --- |
| **ULID** | 128 bits: 48-bit millisecond timestamp and 80 random bits; commonly 26-char Base32 string | Roughly chronological when encoded/compared properly; some generators offer monotonic mode | Not a UUID under UUID format/version rules; requires standardizing conversion and intra-millisecond generation |
| **KSUID** | 160 bits: second-resolution timestamp with custom epoch and 128 random bits; commonly 27-char Base62 string | Roughly chronological at second resolution | Larger than UUID; no exact ordering within the same second if purely random |
| **Snowflake-like ID** | Typically 64 bits holding timestamp, machine/worker ID, and sequence in a custom layout | Can increase roughly by time or per producer | Must manage worker IDs, clock rollbacks, sequence throughput limits; no single universal Snowflake layout |
| **Allocator-issued incrementing integer** | Sequence/counter | Ordered by allocator | Simple, but can create contention or depend on an allocator service; not a business timestamp |

For Snowflake IDs, do not assume every system uses identical bit widths. For instance, "41-bit timestamp, 10-bit worker, 12-bit sequence" is a common layout, but varies. You must check sequence ceilings per time window, worker ranges, and clock rollback behavior in the concrete implementation.

## 4. Why does ID ordering affect writes and load distribution?

Two independent mechanisms are easily conflated:

1. **Storage position inside index structures:** which region of a B-tree, LSM-tree, clustered index, or internal structure do new IDs insert into?
2. **Network and processing location:** which node/partition does the routing rule send the key to?

Ordered IDs can change the first mechanism. The second mechanism changes only when **the partition key, hash/range algorithm, and partitioning configuration rely on the ID's properties**.

### 4.1. Ordered indexes: better locality, risk of write concentration

Suppose an index maintains keys in ascending order:

~~~text
New UUIDv4:
... [00-1F] ... [20-3F] ... [40-5F] ... [60-7F] ... [80-FF]
          ↑              ↑                       ↑
        write          write                   write

Continuously generated UUIDv7:
... [older hours] ... [minutes ago] ... [latest timestamp]
                                               ↑↑↑
                                        sequential writes
~~~

In a B-tree/B+tree, near-monotonic IDs can provide **write locality** to adjacent pages, reducing random insertions and improving active page cache hit rates. However, if a single tail page/region absorbs too many concurrent writes, **page contention or write hot spots** can emerge. Actual outcomes depend on engine design, page size, buffer pool, lock/latch mechanisms, and write rate.

In an **LSM-tree** engine, writes typically go to a memtable and WAL before flushing/compacting; random-vs-sequential comparisons have different mechanics and effect sizes than B-trees. Consequently, you cannot claim "UUIDv7 is always faster than UUIDv4 on every NoSQL database" based solely on ID order.

### 4.2. Hash partitioning: time in UUIDv7 does not automatically create hot spots

In an illustrative model:

~~~text
partition = HASH(orderId) MOD N
~~~

With a well-distributed hash function, both UUIDv4 and UUIDv7 across many distinct IDs **can spread evenly** across N partitions. The timestamp prefix of UUIDv7 is no longer used directly to pick the partition because it passes through the hash.

~~~mermaid
flowchart LR
    G["Generate ID\nUUIDv4 or UUIDv7"] --> H["Hash entire ID"]
    H --> P0["Partition 0"]
    H --> P1["Partition 1"]
    H --> P2["Partition 2"]
    H --> P3["Partition 3"]
~~~

However, hashing only distributes **distinct key values**. If 40% of traffic accesses `productId = P123`, every request for that key still routes to the same partition/handler. Neither random nor ordered UUIDs **can split a single hot key receiving repeated reads/writes**.

Concrete example: 100,000 ops/sec arrive across four partitions. If **30,000 ops/sec target a single key** and the remaining 70,000 ops/sec distribute evenly, the partition holding the hot key receives roughly **47,500 ops/sec** (30,000 + 70,000/4), while the others receive roughly **17,500 ops/sec**. Cluster-wide CPU may not look saturated, yet the hot partition can be throttled.

This is an illustrative arithmetic model excluding replicas, caching, adaptive splitting, resource caps, and product-specific routing.

### 4.3. Range partitioning: increasing IDs can concentrate writes in one region

A system partitioning keys by range:

~~~text
Partition A: 0000 ... 2999
Partition B: 3000 ... 5999
Partition C: 6000 ... 8999
Partition D: 9000 ... +∞
~~~

If new keys always increase, new writes continuously hit the **tail partition**. This is a *moving hot spot*: when the tail range splits, the write peak simply moves to the new tail range. Automatic splitting/rebalancing in some engines can mitigate this, but it must be benchmarked on the real product and configuration.

UUIDv4 on a range index spreads writes more broadly across key ranges at the expense of index locality. UUIDv7, ULID, or sequences concentrate writes chronologically. Which is better depends on **workload, indexes, split mechanics, per-partition throughput limits, and queries**.

### 4.4. Comparison table to avoid false assumptions

| ID / routing | New write distribution tendency | Time-based query capability | Notes |
| --- | --- | --- | --- |
| UUIDv4 + full-ID hash | Usually even across many distinct IDs | Requires another time attribute/index | Hot keys stay hot |
| UUIDv7 + full-ID hash | Usually even across many distinct IDs | ID carries time, though cluster-wide order still requires querying/merging | Does not automatically cause hot partitions just for being ordered |
| UUIDv7 + ID range | Can concentrate writes on the newest key range | Can favor ID range scans if designed properly | Prone to write hot spots depending on engine |
| Incrementing sequence + range | Tends to pile onto the tail range | Ordering is straightforward within sequence scope | Requires sequence allocation and bottleneck mitigation |
| `tenantId` + tenant hash | Co-locates all tenant data on its corresponding partition | Sort key within tenant can use UUIDv7/createdAt | Large tenants can cause hot partitions |
| `day` + day range/hash | All "today" writes can concentrate by day | Convenient for reading by day | Often requires adding buckets if daily throughput is high |

**Core rule:** evaluate *ID value*, *partition key*, *partitioning type*, and *secondary indexes* together. You cannot predict load skew from a UUID string alone.

## 5. Designing from real queries: an orders example

Suppose a platform has these requirements:

- Fetch an order by `orderId`.
- List a store's orders chronologically, newest first.
- Sustain high write rates per second; during promotions, one large store accounts for most transactions.
- Low-latency order lookup; no duplicate creation on retries.

### 5.1. Option A: ID as the partition key

~~~text
PK = orderId (UUIDv4 or UUIDv7)
attributes = tenantId, createdAt, total, status, ...
~~~

If routed by hashing the full `orderId`, writes across distinct orders spread evenly. Point lookups by ID are fast. However, listing **a store's orders chronologically** requires another index or read model; scanning the entire table to filter and sort does not scale.

One option is building a secondary read index:

~~~text
INDEX:
    partitionKey = tenantId
    sortKey      = createdAt#orderId
~~~

The index enables per-store queries, yet if one `tenantId` is extremely hot, **the secondary index can become the bottleneck**, even if the primary table distributes writes evenly. Never measure only the primary table and assume the whole design is balanced.

### 5.2. Option B: tenant as partition key, UUIDv7 as sort key

~~~text
PK = tenantId
SK = orderId (UUIDv7)
~~~

Within a tenant, UUIDv7 can help return orders roughly in chronological order (provided comparisons are compatible and clock drift does not violate requirements). However, a high-traffic store channels all traffic onto a single logical partition key. This works well for many small tenants, but you must check logical region splitting and per-partition limits of the specific database.

When exact commit order or server receipt time is required, maintain a **trusted `createdAt` field and a stable tie-breaker**, instead of relying solely on client-generated IDs.

### 5.3. Option C: bucketing for hot tenants

~~~text
PK = tenantId#bucket
SK = createdAt#orderId

bucket = stableHash(orderId) % 16
~~~

Each order routes to one of 16 logical buckets. For example:

~~~text
shop-17#00  -> group 00 orders, sorted by time
shop-17#01  -> group 01 orders, sorted by time
...
shop-17#15  -> group 15 orders, sorted by time
~~~

**Benefit:** writes from one tenant across many distinct `orderId`s spread across multiple logical partition keys.

**Cost:** to fetch the 20 newest orders for `shop-17`, the application may have to query multiple buckets and **merge by `(createdAt, orderId)`**, manage multi-branch pagination/cursors, and avoid duplicates. If looking up by `orderId` without knowing the tenant or bucket, you need a way to derive the bucket or a secondary lookup table. Increasing bucket count from 16 to 32 also requires a key-versioning/migration plan: old records do not move automatically.

The `stableHash` function here is a **deterministic contract agreed across languages and versions**; never pick an arbitrary runtime hash function without verifying cross-service stability. Only add bucketing when load data proves it necessary.

### 5.4. When do you need two different keys for the same entity?

You can keep an immutable public `orderId` while using a separate storage key to optimize access:

~~~json
{
  "orderId": "<UUIDv7>",
  "partitionKey": "shop-17#08",
  "sortKey": "2026-11-14T08:20:00.123Z#<UUIDv7>",
  "tenantId": "shop-17",
  "createdAt": "2026-11-14T08:20:00.123Z"
}
~~~

There is no need to cram tenant, timestamp, entity type, shard, and environment into one public ID. Keeping an **independent ID** keeps the API contract stable when storage strategies evolve; routing keys and indexes can then be tailored to actual data access questions.

## 6. Does UUIDv7 actually replace a timestamp field?

Not entirely. Distinguish at least four timestamps:

1. **ID generation time:** for UUIDv7, this timestamp is encoded inside the ID.
2. **Server receipt time:** may differ from ID generation time, especially for offline/retrying clients.
3. **Transaction commit time:** data may sit in a queue or wait on contention before being accepted.
4. **Business effective time:** e.g., a room reservation starting tomorrow is completely different from record creation time.

An example:

~~~text
08:00:00  Device A generates UUIDv7-X while offline.
08:01:00  Device B sends and persists UUIDv7-Y successfully.
08:10:00  Device A reconnects, sends X, and persists it successfully.

By timestamp inside ID: X may precede Y.
By commit time:         Y precedes X.
~~~

If the requirement is "records created on devices in approximate chronological order," UUIDv7 can help. If the requirement is "orders most recently confirmed by the system," define a **server timestamp or commit-stream sequence**. For records with identical timestamps, use a tie-breaker for stable pagination.

Example of a descending query cursor:

~~~text
ORDER BY createdAt DESC, orderId DESC
cursor = (lastCreatedAt, lastOrderId)
~~~

This is the logical idea; exact syntax and index/key structures vary by NoSQL database. Using **keyset pagination** on the same key pair is generally more stable than large offsets, though you still must account for newly arriving records, edits/deletes, and snapshot consistency.

## 7. Distributed ID generation: collisions, clocks, and ordering

### 7.1. Uniqueness does not equal a global total order

With UUIDv4, there is no ordering mechanism. With UUIDv7 and ULID, timestamps group IDs generated around the same time, yet do not establish a **true total event/commit order across multiple nodes**. A Snowflake-style generator can assign worker IDs and sequences to avoid collisions, yet nodes remain susceptible to clock skew without tight coordination protocols.

Demanding "every event from everywhere has a unique, strictly monotonic commit order" is a different distributed systems problem than "IDs do not collide." When you genuinely need a total order, evaluate a sequencer/consensus log or narrow the scope needing ordering; the trade-off is coordination overhead and scalability limits.

### 7.2. What happens when the clock moves backward?

Suppose a node generates UUIDv7 in millisecond `T`, and then the system clock steps backward to `T-500` ms. Subsequent IDs may sort lexicographically smaller than earlier ones. This breaks any assumption that IDs are strictly increasing timestamps.

A proper generator can maintain monotonic state, handle clock rollbacks, increment counters, or wait for the clock, but the exact behavior is an **implementation contract**. Verify:

- Monotonicity scope: within one process, one node, or system-wide?
- Can maximum IDs generated within a single millisecond exceed counter/random capacity?
- Can a process restart lose anti-collision state?
- When the clock steps backward or drifts out of sync, does the generator error, block, or advance via another strategy?

For Snowflake-like IDs, also guarantee that two workers cannot accidentally share the same machine ID concurrently or rewind counters/clocks in a way that causes duplicates.

### 7.3. Handling collisions and retries in the business layer

Even though properly generated UUIDv4/v7 collisions are exceedingly rare, the system still needs a **uniqueness constraint** at the persisted entity scope if business rules demand it. When a write fails due to a duplicate key, distinguish an ID-generation collision from **a retry of the same operation**.

For example, when creating an order:

~~~text
POST /orders
Idempotency-Key: req-abc-123
Body: {...}

Client times out after server has already committed.
Client retries with the same Idempotency-Key.
Server must return the result of the previous operation,
not create a second order simply because the retry generated another ID.
~~~

Unique IDs solve **record identification**; *idempotency keys* and atomic write mechanisms solve **repeated invocations of a business command**. The two keys may share the same value in a specific design, but their responsibilities must not be conflated by default.

## 8. ID size and representation also carry costs

Many developers look only at the primary record's byte count and forget that keys appear everywhere:

- Primary and secondary indexes.
- Logical foreign keys or reference fields in other documents.
- Cache keys, message payloads, logs, traces, and APIs.
- Replicas, WALs, and network payloads.

A UUID value is **16 bytes**; its canonical text form is **36 ASCII characters**, and storing it as a string in a specific database can incur extra storage/metadata overhead. A 64-bit integer value is **8 bytes**. You cannot conclude from this that index sizes scale strictly in a 16:36:8 ratio, because headers, alignment, page layout, compression, pointers, and key duplication also factor in.

### 8.1. Representation ordering must be consistent

If the same UUID is stored as binary in one place and string in another:

- Verify byte ordering and conversions at the driver/database layer.
- Do not mix case-sensitive string collations or locale rules with UUID comparison expectations.
- For UUIDv7, "time-sortable" only holds when actual comparisons preserve the leading timestamp bits' order.
- If using ULID/KSUID, verify whether the chosen encoding preserves desired ordering.

In particular, never design a system around the display order of an ID without testing how the database stores and compares it. Standardize on a single serialization convention across applications, events, backups, and indexes.

### 8.2. IDs do not replace authorization

An unguessable ID is not an access control policy. `GET /orders/{orderId}` must still verify whether the caller is authorized to read that order. UUIDv7 exposes **approximate creation time**; sequential or Snowflake-like IDs can allow inferring ID generation rates or issuing infrastructure depending on their layout.

If an ID is publicly exposed and creation-time metadata is sensitive for your use case, evaluate UUIDv4 or an independent public token. Do not treat UUID randomness as your sole security mechanism, and never treat UUIDv7 timestamps as tamper-proof event evidence.

## 9. Benchmarking the real impact of IDs on NoSQL workloads

Choosing between UUIDv4 and UUIDv7 should be validated under **realistic partitioning, indexing, and query conditions**. A microbenchmark generating 1 million UUIDs to measure generator speed says very little about database throughput.

### 9.1. Designing a test matrix

Hold dataset size and operation mix constant while comparing options:

| Test | ID and storage key | Question |
| --- | --- | --- |
| A | UUIDv4, full-ID hash | What are write distribution, read-by-ID latency, and index footprint? |
| B | UUIDv7, full-ID hash | How does it differ from A under the exact same sharding mechanism? |
| C | UUIDv7, ID range | How much does insert locality improve, and does a moving hot spot appear? |
| D | UUIDv7, partitioned by tenant | Does a large tenant overload a single region? |
| E | UUIDv7, tenant + bucket | How much does balance improve, and how much fan-out do list queries pay? |
| F | Any ID + secondary time index | Does the GSI/secondary index bottleneck under concentrated writes? |

For a NoSQL product that does not support both hash and range partitioning, **only compare options the product actually supports**. Never attribute performance differences to UUID choice if you simultaneously changed node count, replicas, index settings, or instance types.

### 9.2. Creating a representative workload

A sample scenario:

~~~yaml
dataset:
  records: 5000000
  avgDocumentBytes: 1800
  largeDocumentPercent: 5
workload:
  sustainedWritesPerSecond: 12000
  pointReadsPerSecond: 24000
  listByTenantPerSecond: 2500
  peakMultiplier: 3
  hotTenantShareOfWritesPercent: 40
  hotKeyShareOfReadsPercent: 15
tests:
  - uniform_key_distribution
  - time_ordered_insert
  - hot_tenant
  - one_hot_key
  - new_node_or_rebalance
  - index_build_during_writes
~~~

All numbers above are **illustrative test-template figures**. In real testing, derive key distributions, document sizes, and peak spikes from application logs/traces, or explicitly document assumptions where telemetry is absent.

Metrics worth tracking:

- Offered/achieved throughput, API p50/p95/**p99**, and database query latencies.
- Error rates, timeouts, throttling, retries, and queue depth.
- Load **per partition/node**, rather than just cluster-average CPU.
- Index size, disk I/O, page splits/cache hits if exposed by the engine, and compaction metrics if applicable.
- Time-range query latency and number of partitions touched per request.
- Secondary index efficiency, scan counts, fan-out, and merge overhead.
- Where relevant: client-side ID generation cost, collision rates, behavior under clock rollback, and retry behavior.

To draw valid conclusions, run multiple iterations in a fixed environment, specify warm-up duration, check load-generator limits, and record database/driver versions. Set **p99, throughput, and cost thresholds** before inspecting results; if a test overloads the system, record rejected request counts as well, not just latencies of successful requests.

### 9.3. Illustrative result scenario

Suppose an experiment pushes 20,000 writes/sec with the following results:

| Configuration | Write p99 | Hottest partition load | Interpretation |
| --- | ---: | --- | --- |
| UUIDv4 + ID hash | 65 ms | 1.2x median | Relatively even distribution in the sample scenario |
| UUIDv7 + ID hash | 62 ms | 1.3x median | Time-prefixed ID does not noticeably skew hash routing |
| UUIDv7 + ID range | 240 ms | 5.8x median | Signs of write concentration on the newest key range |
| UUIDv7 + ID hash + daily index | 180 ms | Daily index throttled | Bottleneck lies in the secondary index, not the primary table |

These figures are **purely illustrative, not benchmarks of any specific product**. The takeaway is that you must inspect the **complete write path**—especially secondary indexes and partition keys—to locate bottlenecks. Changing the ID format cannot fix a bottleneck if writes still funnel into a single `day` key or hot tenant.

## 10. Choosing in common scenarios

### 10.1. Read-heavy entities by ID needing distributed ID generation

Choosing UUIDv4 is straightforward when chronological sorting by ID is not needed. UUIDv7 fits when you want new IDs to have rough chronological ordering for logs, tracing, or certain queries. If keys are **hashed across the entire ID**, both distribute well across many distinct IDs.

**Do not assume:** UUIDv4 always distributes load better than UUIDv7. Under hash partitioning, balance depends on the hash function and workload distribution; only testing confirms it.

### 10.2. Append-heavy logs or events, frequently queried by time range

UUIDv7, ULID, or timestamped sort keys can be helpful. However, **partitioning by day/hour** easily creates hot spots at the current time window. You may need to bucket by source, tenant, or hash value, and then merge when reading time ranges. If exact event ordering is required, use an authoritative stream offset/sequence.

### 10.3. Multi-tenant systems with highly skewed tenant loads

Event identifiers can use UUIDv7, but **partitioning by `tenantId` is what drives skew**. For very hot tenants, consider bucketing, rate limiting, multi-bucket query strategies, and dedicated isolation for large tenants. Do not expect switching from UUIDv4 to UUIDv7 to solve this.

### 10.4. Generating IDs offline

UUIDv4 or UUIDv7 can be generated client-side without calling the server, but upon reconnection you must handle **duplicate operations, skewed client clocks, edit permissions, and sync ordering**. Use UUIDv7 as a suggested client time; if you need ordering by server acceptance time, store a server timestamp separately.

### 10.5. Wanting shorter, roughly ascending IDs

Snowflake-like 64-bit IDs reduce byte size compared to UUIDs and provide near-chronological order, at the expense of higher generator operational complexity (worker IDs, clocks, sequences, restarts). Saving 8 bytes per ID only matters once you have measured total index, storage, and API payload costs.

## 11. Misconceptions to avoid

1. **"UUIDv7 is always faster than UUIDv4."** Not necessarily: random-vs-ordered behaves differently across B-trees, LSMs, hash partitioning, and range partitioning.
2. **"UUIDv7 is ordered so it balances shards automatically."** False: load distribution is governed by the partition key and routing mechanism.
3. **"UUIDv4 is random so there can't be hot keys."** False: a single ID value accessed repeatedly is still a hot key.
4. **"Increasing IDs mean every record is in true business order."** False: ID generation time differs from receipt, commit, and effective times; clocks can also skew.
5. **"Because the primary key is hashed, hot spots are impossible."** False: secondary indexes, tenant/day keys, hot items, and partition limits can still create bottlenecks.
6. **"Storing UUIDs as strings or binary is identical."** Not quite: key size, serialization, and comparison ordering can impact indexes and queries.
7. **"UUIDs don't collide, so constraints or idempotency aren't needed."** False: write-time uniqueness enforcement and retry handling address different problems than collision probability.
8. **"UUIDv7 timestamps can serve as absolute audit time."** Unsafe: timestamps come from the generator, which may run client-side and suffer clock skew.
9. **"Unguessable IDs are enough to protect resources."** False: every request must still be authenticated and authorized.

## 12. Case study exercise

An application ingests 30,000 events/second from 5,000 devices. Each event carries an ID and a timestamp. The UI needs to show a device's 100 newest events; downstream processing needs exact reconciliation of server-accepted events. A few devices emit data at 100x the rate of others.

Evaluate three designs:

**Design A**

~~~text
eventId   = UUIDv4
PK        = deviceId
SK        = createdAt#eventId
~~~

**Design B**

~~~text
eventId   = UUIDv7
PK        = hash(eventId)
SK        = eventId
~~~

**Design C**

~~~text
eventId   = UUIDv7
PK        = deviceId#bucket
SK        = serverAcceptedAt#eventId
bucket    = stableHash(eventId) % 8
~~~

Questions to answer:

1. In A, how can a hot device cause partition throttling even though the ID is UUIDv4?
2. In B, writes spread better, but what index/read model is needed to read a device's 100 newest events?
3. In C, how do you query and merge 8 buckets for the same device, preserve stable pagination, and handle increasing the bucket count over time?
4. If `eventId` is generated on a device whose clock is 10 minutes off, can UUIDv7 order be treated as server receipt/commit order?
5. Which metrics should be benchmarked to choose an option: write p99, hot partitions, fan-out branch count, index cost, dropped/duplicate events, and recovery time?

A sound approach keeps **stable, distributedly generated IDs** to identify events; uses **storage keys and indexes** designed for per-device/time queries; and maintains an **authoritative `serverAcceptedAt` or sequence/offset** when exact processing order matters. Add bucketing or secondary read models only after measuring the problem and accounting for read and migration costs.

The core takeaway of this lesson: **UUIDv4, UUIDv7, and ordered IDs solve identification with different characteristics; actual load distribution results from the ID, partition key, index layout, and access behavior combined.** Good design does not start by asking "which UUID is fastest," but by analyzing queries, key hotness, required ordering guarantees, and measurements on the target NoSQL database itself.
