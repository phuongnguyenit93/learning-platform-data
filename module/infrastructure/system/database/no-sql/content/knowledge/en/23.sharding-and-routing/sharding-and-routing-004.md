# Low-Cardinality Keys, Monotonically Increasing Keys, and Skewed Distribution

## 1. When You Have Many Nodes, Yet Most Requests Hit One Place

A NoSQL system is split into multiple shards or partitions to increase capacity and throughput. However, **adding nodes does not guarantee load distributes evenly**. If the partition key choice is poor, one node can overload while many others sit nearly idle.

Suppose a system writes 80,000 events per second across 8 storage groups. Under ideal distribution:

\[
\frac{80,000}{8}=10,000\ \text{writes/s per group}
\]

Yet the application picks `status` as the partition key; 95% of events have `status = ACTIVE`. Then the `ACTIVE` value concentrates roughly:

\[
80,000 \times 0.95=76,000\ \text{writes/s}
\]

onto a single key or routing group, while the remaining groups have very little work.

Another scenario: the partition key is monotonically increasing `createdAt`, while the database splits data by **range sharding**. Even though every timestamp is distinct and cardinality is very high, **new records always fall into the highest value range**, creating a hotspot on the shard owning the trailing interval.

These two mistakes look different but share the same consequence: **skewed distribution**, causing hot keys/hot partitions/hot shards, high p99 latency, throttling, queue backlogs, and limited scalability.

This lesson belongs to **Database No SQL — Sharding and Routing**, focusing on three problem categories:

1. **Low-cardinality** keys offering too few values to distribute across.
2. **Monotonically increasing** keys concentrating new writes along time.
3. Keys with many values yet **skewed access frequency** still creating hotspots.

What needs optimizing is not merely “roughly how many GB each shard holds”, but **ensuring resources, requests, and business invariants are properly distributed**.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish partition key, shard key, sort/clustering key, physical shard, and logical partition.
- Understand cardinality, entropy, skew, hot key, hot partition, hot range, and temporal hotspot.
- Explain why hashing a low-cardinality key **does not** eliminate hotspots.
- Explain why range sharding on a monotonically increasing key piles writes onto one end of the range.
- Choose among hashing, composite keys, time bucketing, salting/striping, and workload-driven sharding.
- Estimate writes per shard, max-to-average load ratio, and query fan-out.
- Trade off write dispersion against querying by tenant, time, device, and uniqueness.
- Design keys on Cassandra, DynamoDB, MongoDB, Bigtable, and Redis Cluster without conflating semantics.
- Build a Java example generating stable, idempotent routing keys.
- Plan key migration, backfills, and load testing prior to production.

## 2. Core Vocabulary: One “Key” Plays Many Roles

Some names look similar yet have different boundaries across systems.

| Term | Role | Example |
|---|---|---|
| **Partition key** | Logical value identifying a data group / routing scope | `tenantId#deviceId#day` |
| **Shard key** | Field or tuple used by the router to pick a shard | `{customerId: 1}` or `{_id: "hashed"}` |
| **Sort key** | Orders items within a logical partition in systems with sort keys | `occurredAt#eventId` |
| **Clustering key** | Governs record ordering within a partition in wide-column models | `occurred_at, event_id` |
| **Hash/token** | Transformed partition key used for placement | Hash of key assigned onto a token ring |
| **Logical partition** | Group of data sharing one partition-key value | Events for one device on one day |
| **Physical partition** | Real resource/storage unit managed by the engine | A data segment on a node/disk |
| **Shard** | Distributed data unit, usually replicated | Subset of a collection or keyspace |
| **Hot key** | One key value receiving excessive traffic/CPU/I/O | `TENANT#mega` |
| **Hot range** | A key interval receiving excessive operations | Most recent timestamps |
| **Skew** | Data or load distribution deviating from balance | Top 1% of keys generate 80% of traffic |

**Do not assume one logical partition permanently maps to one fixed physical partition.** Managed services may split/move/rebalance according to internal policies. This lesson uses *logical keys* to describe risks; you must then verify **actual placement and throughput limits** per engine.

### 2.1. A Partition Key Is Not a Sort Key

Example store layout:

```text
Partition key: TENANT#t17#DEVICE#d42#DAY#2026-11-14
Sort key:      TS#2026-11-14T10:20:31.120Z#EVENT#e99
```

- The partition key groups a device's events for a day together logically.
- The sort key allows chronological reads within that group.
- An ascending sort key does not automatically create a **cluster-wide range-shard hotspot** if partition keys are hashed and well distributed; however, **a single overly hot partition key can still bottleneck**.

Do not equate “timestamp in the sort key” with “timestamp as a ranged shard key”.

## 3. Cardinality Is the Number of Distinct Values

Cardinality of a field or key tuple is the number of **distinct** values that can occur in the dataset or workload window under consideration.

Examples:

| Field | Example Cardinality | Notes |
|---|---:|---|
| `isDeleted` | 2 | Very low |
| `status` | 5 | Low |
| `countryCode` | 200 | Bounded; distribution may skew |
| `tenantId` | 50,000 | High, yet very large tenants may exist |
| `deviceId` | 5,000,000 | High; also inspect per-device frequency |
| Unique `eventId` | Near event count | High, often suitable for dispersing point writes |
| Millisecond timestamp | Potentially huge | High, yet strongly correlated with time |
| `(tenantId, deviceId, day)` | Depends on tenants/devices/days | Can be high and groups data for queries |

These are **illustrative figures**, not canonical cardinalities for these fields.

### 3.1. Cardinality of the Full Key Tuple

A composite key `(countryCode, userId)` can have far more distinct values than `countryCode` alone. Yet you must inspect the **routing algorithm**.

If range sharding orders by prefix `countryCode` then `userId`, all traffic for a popular country may still concentrate in the associated region depending on chunk splits. If the router hashes the **entire tuple**, distinct tuples disperse better, though `countryCode` queries may need fan-out.

Never claim “adding another field eliminates hotspots” if the added field does not genuinely participate in placement.

### 3.2. Cardinality Must Be Measured Over the Active Window

A store may hold 10 million historical `deviceId`s while only 100 devices actively send data today. High historical cardinality will not save a write hotspot if **active keys** number only 100.

Windows to measure:

- 1 minute during bursts.
- 5 or 15 minutes during steady writes.
- Peak hours.
- Days with batch imports.
- Peak schedules of large tenants.
- Reconnect spikes from millions of clients.

**Distinct keys across the table** and **distinct keys generating requests/s right now** are two different metrics.

## 4. Low Cardinality: Why Hashing Does Not Manufacture More Keys

Suppose order statuses have three values:

```text
PENDING   90%
PAID       8%
CANCELLED  2%
```

The application picks `status` as the partition key.

A stable hash function:

\[
placement = H(status) \bmod N
\]

with `N=8` shards produces **at most three distinct outputs** (in practice, collisions can map two to the same shard). Every `PENDING` has the same input and yields the same hash; it cannot be spread out simply by adding shards.

```mermaid
flowchart LR
    A["90,000 writes PENDING"] --> H["hash(status)"]
    H --> S1["Shard X: 90% traffic"]
    B["8,000 writes PAID"] --> H2["hash(PAID)"]
    H2 --> S2["Shard Y"]
    C["2,000 writes CANCELLED"] --> H3["hash(CANCELLED)"]
    H3 --> S3["Shard Z"]
```

### 4.1. Looking at the Numbers

Given 100,000 writes/s and 10 shards:

- Ideal level: 10,000 writes/s per shard.
- `PENDING`: 90,000 writes/s on one logical key.
- Even if `PAID` and `CANCELLED` sit on different shards, peak hits roughly 90,000 writes/s on one shard.

Peak-to-ideal ratio:

\[
\frac{90,000}{10,000}=9
\]

That is **9× the ideal average** before counting any other overhead.

### 4.2. Hashing vs. Salting

- **Hashing the same value:** `H("PENDING")` always yields the same output.
- **Salting/striping:** creates multiple logical values like `PENDING#00`, `PENDING#01`, ... using a varying identifier component.

Salting **alters the keyspace**, whereas merely hashing a low-cardinality field does not increase the number of keys.

### 4.3. Is “200 Countries” Enough?

Not necessarily. If 70% of requests come from one country, that single country key runs very hot despite ~200 distinct values. You must measure the **frequency distribution**, not just the distinct count.

## 5. Skewed Distribution: Many Keys, Yet Hot Keys Persist

Suppose there are 50,000 tenants. Most tenants are small, yet one tenant `mega-shop` generates 60% of transactions.

If you use:

```text
Partition key = tenantId
```

then all writes for `mega-shop` hit one very hot logical routing point. Cardinality of 50,000 **does not guarantee load balance**.

### 5.1. Zipf Distributions and the “Long Tail”

In many real workloads, a tiny fraction of keys are wildly popular while countless others are rarely touched:

```text
Key A      ███████████████████████████████████  60%
Key B      ██████                                10%
Key C      ███                                    5%
Other      ███████████████                       25%
```

That is **popularity skew**. A system whose hash distributes **many distinct keys** evenly can still overload because it cannot split the demand of **one single key**.

### 5.2. Hot Key and Hot Shard Are Not Identical

- A hot key can saturate CPU on one physical resource.
- A hot shard can be hot because it hosts **many moderately busy keys**, not necessarily one overloaded key.
- A hot range can be hot because new keys continuously route to the trailing edge.
- A hot node can be hot due to disk, compaction, or multiple hot shards colocated on that node.

Diagnosis must pinpoint **what is actually hot**, rather than only staring at node CPU.

## 6. Monotonically Increasing Keys and Tail-Range Hotspots

With **range-based sharding**, each shard owns a key interval, e.g.:

```text
Shard A: [0, 1,000,000)
Shard B: [1,000,000, 2,000,000)
Shard C: [2,000,000, +∞)
```

If the application continuously inserts records with ascending `createdAt`, `sequenceId`, or timestamps:

```text
10:00:01 -> 10:00:02 -> 10:00:03 -> 10:00:04 ...
```

new writes pile into the **highest range** (or lowest if descending). Shards storing older time periods receive few writes.

### 6.1. Diagram

```mermaid
flowchart LR
    W["Stream: 10:00, 10:01, 10:02, ..."] --> R["Range router"]
    R --> A["Shard A: old data"]
    R --> B["Shard B: intermediate data"]
    R ==> C["Shard C: latest range — hotspot"]
```

### 6.2. High Cardinality Still Does Not Help

A millisecond timestamp has millions of distinct values. The problem is not lack of distinct values, but **where new values land on the sorted axis**.

Even if splits occur, the “active receiving tail” keeps shifting forward. Splits and moves do not automatically disperse a continuously advancing **write frontier** when every write targets the same newest edge.

### 6.3. Does Reversing the Timestamp Solve It?

Inverting:

\[
reverseTime = T_{\max} - timestamp
\]

pushes new values to the **lowest end** instead of the highest end. If the range router still splits along that sorted axis, the hotspot merely **flips ends**, rather than disappearing.

Reverse timestamps are useful for reading newest records first within a key group, not for load distribution without a dispersing prefix.

### 6.4. Are Increasing Keys Always Bad?

No. If the database **hashes the full high-cardinality key before placement**, sequential values can scatter across many physical partitions despite rising monotonically. Conversely, if many writes target **one logical partition key** and the timestamp is just a sort/clustering key, the partition key's hash stays fixed.

Know **which field is hashed, which is range-ordered, and which only sorts within a partition**.

## 7. Three Hotspot Types to Distinguish Before Fixing

| Type | Symptom | Root Cause | Common Mitigations to Consider |
|---|---|---|---|
| **Low-cardinality key** | A few keys take nearly all traffic | Insufficient distinct routing values | High-cardinality composite, striping/salting |
| **Sequential range hotspot** | Writes keep piling onto the boundary shard | New keys always sit at one end of the range | Hashed placement, dispersing prefix, split streams |
| **Skewed high-cardinality workload** | One tenant/entity runs hot despite many keys | Zipfian access frequency | Per-tenant stripes, isolation, adaptive routing |
| **Wide/hot partition** | One partition has excessive rows/bytes/reads | Unbounded partition or missing time bucket | Bucketing + size/load bounds |
| **GSI/index hotspot** | Base table fine, yet index throttles | Poor index partition key/cardinality | Change index key, stripe index, read model |
| **Hot sort-key region** | One item collection gets heavy writes at newest sort edge | Stable PK storing many chronological events | Smaller time buckets + stripes if needed |
| **Placement imbalance** | Shards skewed despite fairly even keys | Splits/placement/replica overlap, capacity | Rebalance, add nodes, inspect placement |

Every mitigation carries **query and operational costs**; there is no universal formula.

## 8. A Good Shard Key Must Balance Multiple Goals

A good key is not merely high cardinality.

### 8.1. Criteria to Evaluate

1. **High effective cardinality:** enough active keys to spread load.
2. **Low skew:** no small handful of keys absorbs most traffic.
3. **Write distribution:** avoid funneling all writes onto a single range frontier.
4. **Read locality:** common queries hit the right partition/shard instead of scattering.
5. **Bounded partition size:** avoid infinitely growing partitions.
6. **Stable ownership:** keys rarely change as records update.
7. **Business access patterns:** filtering by tenant, device, user, and time works efficiently.
8. **Cross-tenant isolation:** never mix tenant data on key collisions.
9. **Uniqueness/idempotency:** retried records route identically without creating duplicates.
10. **Operational migration:** viable backfill, dual-read, cutover, and rollback paths.
11. **Vendor constraints:** item size, partition throughput, index restrictions, and shard-key rules.
12. **Security:** keys do not unnecessarily expose sensitive data in logs/URLs.

### 8.2. Common Trade-Offs

| Choice | Benefit | Price Paid |
|---|---|---|
| `PK=tenantId` | Convenient tenant queries | Large tenants easily run hot |
| `PK=eventId` hashed | Writes spread well | Listing by tenant/time needs indexes/scans |
| `PK=tenantId#day` | Groups daily data | Large tenants still run hot within a day |
| `PK=tenantId#deviceId#day` | Splits load by device | Tenant-wide queries fan out across devices |
| `PK=tenantId#deviceId#day#stripe` | Adds write paths for hot devices | Device/day queries must read multiple stripes |
| Range `createdAt` | Time-query locality | Sequential insert frontier |
| Hash `createdAt` as true key | Disperses distinct timestamps | Time-range queries lose locality |
| Pre-allocated per-region quota | Local writes under network partition | Must manage allocation and reconciliation |

## 9. What Does Hash Placement Solve?

A router might compute:

\[
shard = H(partitionKey) \bmod N
\]

With many distinct keys and a good hash, keys generally distribute fairly evenly when \(N\) is large enough. Note that this is an illustrative model:

- Some NoSQL systems use a token ring.
- Some use consistent hashing and virtual nodes.
- Some use range/chunk metadata.
- Some managed services adjust physical partitions automatically.
- Each shard also has replicas and placement constraints.

### 9.1. Hashing Increasing Keys

Suppose event IDs `1, 2, 3, 4, 5, ...`. If the **entire `eventId`** is hashed to pick a shard, ascending values no longer force every record to the tail of a range.

However, if `partitionKey = tenantId` and `sortKey = eventId`, hashing applies only to `tenantId`; all events of one tenant still belong to the same logical partition.

### 9.2. Hashing Does Not Split a Single Hot Key

`H("tenantMega")` still yields one fixed result. Hashing can split a **set of tenants**, not the requests of **one tenant** if `tenant` is the sole key.

### 9.3. Consistent Hashing, Rendezvous, and Virtual Nodes

These placement techniques distribute many keys across nodes and reduce key remapping when membership changes. Virtual nodes help balance ownership across nodes.

Yet they do not split a **single logical key receiving 50,000 writes/s** into 50 logical keys. To split one key, you must **change the key/operation model** or use an engine feature supporting scoped load splitting.

### 9.4. Hash Collisions and Stable Routing

Two distinct keys landing on the same shard/slot is normal. What matters is:

- The hash function is stable across replays/backfills.
- Key encoding is unambiguous.
- Routing versions are managed when changing algorithms or stripe counts.
- Never use non-deterministic hashes across processes/versions if clients compute keys themselves.
- Never use naive `hash % physicalNodeCount` for migrations without accounting for mass route changes when node counts change.

## 10. Composite Keys: Adding Dimensions for Distribution

One option is combining fields:

```text
tenantId
tenantId + deviceId
tenantId + deviceId + day
tenantId + deviceId + day + stripe
```

Tuple cardinality can grow when adding high-cardinality fields, but check:

- Does the router hash the whole tuple or only part of it?
- How many active devices does a tenant have?
- How many events/s does one device emit?
- How many bytes does one time bucket hold?
- Do actual queries know enough fields to target the partition?
- Is string concatenation unambiguously encoded?

### 10.1. Preventing String-Concatenation Collisions

Wrong:

```text
key = tenantId + deviceId
```

Because:

```text
("ab", "c") -> "abc"
("a", "bc") -> "abc"
```

Even using `#` requires escaping if inputs are allowed to contain `#`.

Alternatives include:

- Length-prefixed encoding.
- Fixed tuple serialization.
- Base64url per component.
- Canonical JSON or schema-based binary encoding.
- A shared key-builder helper used by both writers and readers.

Keys must be **deterministic**, independent of locale or unstable map iteration order.

### 10.2. Composite Keys Do Not Replace Indexes

`tenantId#deviceId#day` helps queries for a specific tenant/device/day, yet querying “all devices of a tenant over 3 years” still fans out heavily.

Key layouts must align with the **most common queries and fan-out budgets**. Separate tables/query models may be needed for other queries.

## 11. Time Bucketing

To avoid unbounded partitions, split by day/hour:

```text
PK = tenant#t17#device#d42#day#2026-11-14
SK = time#10:10:01.001#event#e001

PK = tenant#t17#device#d42#day#2026-11-15
SK = time#00:00:00.001#event#e999
```

### 11.1. Benefits

- Partitions have a finite lifecycle per bucket.
- Queries for one device on one day enjoy locality.
- TTL/archival/deletion can be planned per bucket.
- Bytes per partition become more predictable.
- Prevents a single partition from growing across years.

### 11.2. Limitations

If a device emits 20,000 events/s, every event on the **current day** still shares the same partition key. Switching to hourly buckets lowers **accumulated size**, yet within each hour traffic remains 20,000 events/s if there is only one active bucket.

**Time bucketing solves partition growth/bounding; it does not split write throughput of a hot stream within the same time window.**

### 11.3. Sizing Buckets with Numbers

Suppose:

- 500 events/s from one device.
- 800 bytes average payload per event.
- Payload only, excluding indexes/metadata/compression.

One day:

\[
500 \times 86,400 \times 800
= 34,560,000,000\ \text{bytes}
\]

Roughly 34.56 GB (decimal) of raw payload per day alone. One partition/day can be too large for some engines.

One hour:

\[
500 \times 3,600 \times 800
= 1,440,000,000\ \text{bytes}
\]

Roughly 1.44 GB/hour, which may still be large depending on the system.

Yet **instantaneous throughput remains 500 events/s** on the active bucket. When sizing buckets, evaluate size, QPS, partition count, query fan-out, and vendor limits together.

### 11.4. UTC and Boundaries

Time buckets should be defined consistently, typically in UTC:

```text
eventTime = 2026-11-14T23:59:59Z -> bucket 2026-11-14
eventTime = 2026-11-15T00:00:00Z -> bucket 2026-11-15
```

If using tenant timezones, define daylight saving time, timezone changes, late events, DST gaps, and day-query rules. Never derive dates from each server's default local timezone.

### 11.5. Event-Time or Ingestion-Time Buckets?

An event generated yesterday that arrives today:

- **Event-time bucket:** stored under occurrence day; timeline queries are accurate, but writes to older buckets must be allowed.
- **Ingestion-time bucket:** stored under arrival day; simpler ingest/TTL, but occurrence-time queries need extra handling.

Pick one explicit contract; if two services compute keys using different date definitions, data scatters unpredictably.

## 12. Salting/Striping: Splitting One Hot Key into Many

A hot device/day can use `S` stripes:

```text
tenant#t17#device#d42#day#2026-11-14#stripe#00
tenant#t17#device#d42#day#2026-11-14#stripe#01
...
tenant#t17#device#d42#day#2026-11-14#stripe#15
```

Choose the stripe by hashing an identifier that **varies across records**:

\[
stripe = H(eventId) \bmod S
\]

Do not use:

\[
stripe = H(deviceId) \bmod S
\]

when the goal is dispersing events of the **same `deviceId`**, because all events of that device would pick the same stripe.

### 12.1. Example: 76,000 Writes/s Across 16 Stripes

Under ideal distribution:

\[
\frac{76,000}{16}=4,750\ \text{writes/s per stripe}
\]

This is a **theoretical average**; it does not guarantee all 16 stripes land on 16 separate physical nodes, nor does it account for routing skew, hash collisions, limits, partition splitting, or replication.

### 12.2. Why Stripe by `eventId`?

- Each event has a stable ID.
- Two retries with the same event ID pick the same stripe.
- Distinct events spread across hashes.
- No need to generate a fresh random number on every retry.
- Keys can be reconstructed during backfills.

Even if `eventId` is sequential, a **good hash on `eventId`** still distributes; problems only occur if the router uses the raw value as a range or hashes a low-variance field.

### 12.3. When to Use Random Salts?

Random salts can distribute writes if each event persists its assigned stripe and retries reuse the same key. However, if a retry picks a new random salt, it can create two records for one logical event.

Prefer a **deterministic hash of a unique immutable event ID** for idempotency, unless the application persists the initial salt mapping first.

### 12.4. The Price of Striping

A query:

```text
GET last 100 events for device d42, day 2026-11-14
```

cannot read just one partition. It may need to:

1. Query all 16 stripes.
2. Fetch top recent records from each stripe.
3. Merge by `(occurredAt, eventId)`.
4. Deduplicate if the data pipeline is at-least-once.
5. Return results and track pagination cursors per stripe.

**Write scaling usually trades for read fan-out, merge CPU, network, memory, and complexity.**

## 13. Do Not Pick Stripe Count by Gut Feeling

Estimate using:

\[
S \gtrsim
\left\lceil
\frac{\lambda_{\text{hot key}}}
{\lambda_{\text{target per stripe}}}
\right\rceil
\]

where:

- \(\lambda_{\text{hot key}}\): peak throughput of the hot key.
- \(\lambda_{\text{target per stripe}}\): **benchmark-verified** target throughput of one logical routing unit under the real workload.

Example:

- Peak hot tenant = 48,000 writes/s.
- Planned target = 4,000 writes/s/stripe.

\[
S \geq \left\lceil \frac{48,000}{4,000}\right\rceil = 12
\]

You might test 12, 16, or another count within engine limits. Keep in mind:

- Hash distributions exhibit variance.
- Physical placement may colocate multiple stripes.
- Read queries scale up with `S`.
- A single `eventId` updated repeatedly still hits one stripe.
- Secondary indexes and auxiliary tables can remain hot.
- Adding stripes does not replace scaling overall cluster capacity.

Never assume `S=16` is the universal “standard” number.

### 13.1. Stripe Counts Must Be Versioned

If day one uses `S=8` and next month changes to `S=16`, the same `eventId` can map to a different stripe on replay:

\[
H(eventId)\bmod8 \ne H(eventId)\bmod16
\]

Store `routingVersion`/`stripeCount` per bucket or in record metadata, or maintain a mapping so both readers and writers find older data accurately. Never change a config value and assume existing data “moved” automatically.

### 13.2. Increasing Stripes Does Not Move Existing Records

Data already written into 8 stripes does not automatically move into 16 new stripes. To unify layouts you must backfill/migrate, or read both layouts during a transition window with deduplication and controls.

## 14. Query Fan-Out: The Flip Side of Write Dispersion

If querying one logical key must read multiple stripes, total subqueries are:

\[
Q_{\text{fanout}} = B \times S
\]

where:

- \(B\): number of time buckets queried.
- \(S\): number of stripes per bucket.

For example, querying 7 days with 16 stripes/day:

\[
Q_{\text{fanout}}=7\times16=112
\]

One user request can generate **112 subqueries** before merging.

### 14.1. Consequences

- Increases read capacity consumption and request counts.
- Tail latency is exposed to slower shards.
- Transfers more metadata and cursors.
- Opens more connections/streams.
- Requires concurrency limits and deadlines.
- May read excess data only to discard it during merge.
- Complicates pagination.

### 14.2. Top-K Merge

Each stripe stores events ordered by `occurredAt DESC, eventId`. The reader wants the 100 newest events.

Conceptual steps:

1. Query each stripe for the time range, fetching up to 100 candidates.
2. Use a heap to merge streams by sort order.
3. Take the top 100.
4. Save each stripe's cursor for subsequent pages.

You do not always have to load 100 items from all 16 stripes; streaming/bounding optimizations exist, provided you prove no higher-ranked record can be missed.

### 14.3. Pagination Under Concurrent Inserts

Paginating by per-stripe offsets while new events arrive causes duplicates or gaps. Keyset pagination with a cursor should carry:

- Last `(timestamp, eventId)` boundary.
- Per-stripe continuation tokens or positions.
- Routing version.
- Queried bucket scope.
- Snapshot/cutoff if the API requires stable pages.

Cursors must have expiration and size bounds; never let users craft tampered cursors to cross tenant boundaries.

### 14.4. A Dedicated Read Model Can Make Sense

For apps frequently needing “last 100 events of a device” at very high write rates, maintain:

- A **write-optimized striped event table**.
- A **read-optimized latest-events projection** per device, updated via an event pipeline with its own lag SLA.

However, an eventual projection must never serve as the sole authority for strict invariants when staleness matters.

## 15. End-to-End Example: Multi-Tenant IoT System

Suppose:

- 1,000 tenants.
- 5 million registered devices.
- 100,000 events/s at peak.
- 80% of traffic comes from 1% of active devices.
- Common APIs: ingest event, read device history over a date range, get event by ID.
- Retention: 90 days.
- Some industrial devices peak at thousands of events/s.

### 15.1. Option A — Partition by Tenant

```text
PK = tenantId
SK = occurredAt#eventId
```

**Problems:** large tenants become hotspots; partitions grow without bound; reading one device must filter through huge tenant volumes.

### 15.2. Option B — Partition by Device

```text
PK = tenantId#deviceId
SK = occurredAt#eventId
```

Better distribution across devices. Yet a hot device still has one key and an ever-growing partition.

### 15.3. Option C — Partition by Device and Day

```text
PK = tenantId#deviceId#dayUTC
SK = occurredAt#eventId
```

Bounds daily partition size; device/day queries are efficient. Yet an active device still writes solely to today's bucket.

### 15.4. Option D — Add Stripe by `eventId`

```text
PK = tenantId#deviceId#dayUTC#stripe
SK = occurredAt#eventId
stripe = stableHash(eventId) mod 16
```

Splits hot devices if storage actually distributes the stripes and cluster capacity suffices. In return, device-history queries must fan out across stripes.

### 15.5. Hot-Device Classification

Not every device needs 16 stripes. You can use:

- Normal device: 1 stripe.
- Hot device: 8 or 16 stripes.
- Ultra-hot device: more stripes / smaller buckets verified by benchmark.

However, **routing policies must be stable and versioned**. If classifications flip every minute without synchronized writer/reader metadata, records land in wrong places or readers must scan dozens of layouts.

### 15.6. Event ID and Idempotency

An event must have a stable ID from its source or be assigned one exactly once. If a client retries the same event after a lost ACK, it must use the **same ID and same routing version**, never creating two records across two stripes.

If global event-ID uniqueness is an invariant, use a unique conditional insert/ledger in the appropriate consistency domain; hashing into stripes does not enforce uniqueness across tables/indexes.

## 16. Java 17: Generating Daily Partition Keys with Stable Stripes

The code below builds keys for an event using:

- UTC to determine the day bucket.
- SHA-256 for stable hash bytes (not for security).
- `Integer.remainderUnsigned` for a non-negative stripe index.
- Base64url to encode each part and avoid delimiter collisions.
- `eventId` as the stripe source so events of the same device spread.
- A sort key containing ISO UTC timestamp and event ID.

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Base64;

public final class EventKeyPlanner {
    public record Keys(
        String partitionKey,
        String sortKey,
        int stripe
    ) {}

    private EventKeyPlanner() {}

    private static String encodePart(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing key part");
        }

        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(value.getBytes(StandardCharsets.UTF_8));
    }

    private static int stableStripe(String eventId, int stripeCount) {
        if (stripeCount < 1 || stripeCount > 1024) {
            throw new IllegalArgumentException("Invalid stripe count");
        }
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(eventId.getBytes(StandardCharsets.UTF_8));

            int unsignedHash = ByteBuffer.wrap(digest).getInt();
            return Integer.remainderUnsigned(unsignedHash, stripeCount);
        } catch (NoSuchAlgorithmException impossibleForStandardJdk) {
            throw new IllegalStateException(
                "SHA-256 unavailable", impossibleForStandardJdk
            );
        }
    }

    public static Keys forEvent(
        String tenantId,
        String deviceId,
        String eventId,
        Instant occurredAt,
        int stripeCount
    ) {
        if (occurredAt == null) {
            throw new IllegalArgumentException("Missing event time");
        }

        String day = occurredAt.atZone(ZoneOffset.UTC)
            .toLocalDate().toString();

        // Event ID must remain stable across retries.
        String encodedId = encodePart(eventId);
        int stripe = stableStripe(eventId, stripeCount);

        String pk = "TENANT#" + encodePart(tenantId)
            + "#DEVICE#" + encodePart(deviceId)
            + "#DAY#" + day
            + "#STRIPE#" + stripe;

        String sk = "TS#" + occurredAt.toString()
            + "#EVENT#" + encodedId;

        return new Keys(pk, sk, stripe);
    }

    public static void main(String[] args) {
        Keys first = forEvent(
            "t17", "d42", "evt-1001",
            Instant.parse("2026-11-14T10:20:31.120Z"),
            16
        );

        Keys retry = forEvent(
            "t17", "d42", "evt-1001",
            Instant.parse("2026-11-14T10:20:31.120Z"),
            16
        );

        System.out.println(first);
        System.out.println(first.equals(retry)); // true
    }
}
```

### 16.1. Limitations of This Example

- SHA-256 is used as a **stable hash**, not for encryption or security.
- `stripeCount` must come from a **versioned routing policy**; changing 8 to 16 changes routes.
- If an event's timestamp is mutated on retry, the sort key changes; ensure event time is stable or use an item ID and explicit update protocol.
- ISO-8601 strings sort well when formatted uniformly, yet `Instant.toString()` varies fractional-second length. To guarantee **lexicographic sorting matches chronological order at all precisions**, production should use fixed-width epoch milliseconds/microseconds or a fixed-width time codec.
- Base64url lengthens keys beyond raw IDs; check key-length limits and storage cost.
- Does not solve read fan-out, tenant-wide queries, global uniqueness, or permissions.
- Does not prove stripes land on separate physical partitions; measure in practice.

### 16.2. Why Not Use `String.hashCode()`?

Java's `String.hashCode()` is deterministic per Java's UTF-16 contract, yet polyglot systems break easily if Python/Go/JavaScript compute different hashes. Specifying SHA-256 + UTF-8 + first 4 bytes + unsigned modulo lets every client implement the identical rule.

If choosing Murmur3/xxHash or another hash for throughput, version the algorithm, seed, and byte order. Do not burn cryptographic hashing CPU on every event merely because this example used SHA-256.

## 17. Cassandra: Composite Partition Keys and Clustering Columns

Cassandra typically distributes data by token of the **partition key**. In a table with a composite partition key, the components inside the inner parentheses form the token, while clustering columns govern data ordering **inside** the partition.

### 17.1. Design Example for Device/Day/Stripe

```sql
CREATE TABLE events_by_device_day_stripe (
    tenant_id text,
    device_id text,
    event_day date,
    stripe smallint,
    occurred_at timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY (
        (tenant_id, device_id, event_day, stripe),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id ASC
);
```

Here:

- `(tenant_id, device_id, event_day, stripe)` is the **composite partition key**.
- `occurred_at, event_id` are the **clustering columns**.
- One device/day splits into multiple partitions by stripe.
- Querying a specific partition retrieves events by time range within that partition.

### 17.2. Querying One Stripe

```sql
SELECT occurred_at, event_id, payload
FROM events_by_device_day_stripe
WHERE tenant_id = 't17'
  AND device_id = 'd42'
  AND event_day = '2026-11-14'
  AND stripe = 3
  AND occurred_at >= '2026-11-14T10:00:00Z'
  AND occurred_at < '2026-11-14T11:00:00Z'
LIMIT 100;
```

To read all events for a device/day across 16 stripes, the application issues multiple queries and merges.

### 17.3. Avoid Giant Wide Partitions

Cassandra handles many rows per partition up to a point, yet oversized partitions cause:

- Read amplification on queries.
- Memtable/SSTable/compaction overhead.
- Slow repairs and streaming.
- Expensive tombstone scans.
- Latency and throughput hotspots.
- Paging/timeout issues.

Safe partition limits depend on version, data shape, and hardware; never cite “max X MB per partition” as a universal rule across all Cassandra deployments.

### 17.4. Ascending Clustering Time Does Not Distribute Data

If you choose:

```sql
PRIMARY KEY ((tenant_id, device_id), occurred_at, event_id)
```

every event of one device belongs to **one logical partition** even though `occurred_at` increases. Thus **changing sort order to `DESC` does not fix a hot partition**.

### 17.5. Counters and Hot Keys

A tenant-wide total counter can be a logical hotspot. Never scatter writes blindly and sum eventually if business rules enforce a hard quota immediately. Distinguish analytics counters that can converge from guards requiring atomic consistency.

## 18. DynamoDB: Partition Keys, Sort Keys, and Hot Logical Access Patterns

In DynamoDB, every item has a partition key and optionally a sort key. Key choices strongly govern Query access patterns and throughput distribution.

### 18.1. Unsuitable Design

```text
PK = STATUS#PENDING
SK = TS#2026-11-14T10:20:31.120Z#ORDER#O42
```

Most orders being `PENDING` sends writes into one very hot logical partition key. Having millions of sort-key values **does not turn items into different partition keys**.

The managed engine may apply adaptive capacity or split-for-heat under certain conditions; therefore do not assume one partition key permanently maps to one fixed physical partition. Still, designs funneling traffic into one logical key require benchmarking and cannot rely on automatic splitting for every workload.

### 18.2. Write-Distributed Design

```text
PK = TENANT#t17#DEVICE#d42#DAY#2026-11-14#S#05
SK = TS#2026-11-14T10:20:31.120Z#EV#e99
```

Each event picks a stripe based on event ID. Full-day queries must know all stripes or use another read model.

### 18.3. Item Example

```json
{
  "PK": { "S": "TENANT#t17#DEVICE#d42#DAY#2026-11-14#S#05" },
  "SK": { "S": "TS#2026-11-14T10:20:31.120Z#EV#e99" },
  "eventId": { "S": "e99" },
  "deviceId": { "S": "d42" },
  "temperature": { "N": "28.4" }
}
```

This is the low-level DynamoDB API **attribute value** representation, not plain JSON stored directly by high-level apps.

### 18.4. Adaptive Capacity Does Not Replace Key Design

DynamoDB has physical-partition management and adaptive capacity. Support for hot partition keys or sort-key ranges depends on table/index type, access pattern, and constraints such as LSIs in specific cases.

Do not make absolute claims that a partition key can never be physically split. Nor should you **assume** the service automatically resolves every hot-key pattern. Measure:

- Throttled read/write operations.
- Consumed vs. provisioned/on-demand capacity.
- Contributor Insights / hot keys if enabled and applicable.
- Access paths across the base table and GSIs.
- p95/p99 latency.
- Redistribution frequency and throughput after warm-up/bursts.

### 18.5. GSIs Can Create Their Own Hotspots

Even if the base table partitions well by `eventId`, a GSI:

```text
GSI_PK = status
GSI_SK = createdAt
```

can still run hot because `status=PENDING` and the sort key ascends. **Evaluate every index receiving writes**, not only the primary key.

If an index must query `status` by hour at high throughput, key it as `status#day#stripe` and fan out queries, or switch to a batch/eventual read model as requirements allow.

### 18.6. Do Not Forget Uniqueness

Salting can write the same business identifier under multiple keys if retries change the salt. For unique creation, use a stable key or appropriate transactions/conditional claims. Never assume `eventId` duplicates are impossible just because it is a UUID.

## 19. MongoDB: Hashed Sharding and Ranged Sharding

MongoDB supports shard-key strategies where **hashed sharding** and **ranged sharding** carry different trade-offs. Exact capabilities depend on version, collection, indexes, and topology.

### 19.1. Ascending Ranged Shard Key

A collection range-sharded on `createdAt` can concentrate new inserts into a trailing range.

```javascript
// Illustrates range sharding on a time field.
// Specific index prerequisites and commands depend on deployment config.
sh.shardCollection("app.events", { createdAt: 1 });
```

When new values always exceed prior ones, the chunk holding the newest timestamps bears the brunt. Auto-splitting/migration does not automatically equalize the **active write frontier**.

### 19.2. Hashed Key on Event ID

```javascript
db.events.createIndex({ _id: "hashed" });

sh.shardCollection("app.events", { _id: "hashed" });
```

This illustrates a hashed shard key on a unique event ID. With distinct event IDs, hash placement spreads inserts instead of piling onto a trailing range.

In return:

- Queries by `_id` route well.
- Queries by `tenantId + time range` lacking an appropriate shard key may **scatter-gather**.
- Local secondary indexes reduce per-shard scan cost without removing fan-out.
- Unique-index and shard-key restrictions must be checked against your exact MongoDB version.

### 19.3. Hashed Is Not the Only Choice

If the workload mainly queries each tenant's events over a time window, you may need:

- A compound shard key with a high-cardinality component.
- An appropriate read model/index.
- Time buckets per tenant/device.
- Zone sharding when data locality is needed.
- Write-distribution design for large tenants.

Never choose hashed `_id` solely for clean insert benchmarks while ignoring tenant-wide query cost.

### 19.4. Compound Keys and Prefixes

In range sharding, field order in a compound shard key matters; the leading prefix governs locality and targeted routing. Distinguish **hashed compound shard keys** (supported per version) from **ranged compound shard keys**, and do not assume every multi-field tuple is hashed in full.

### 19.5. Migration and Changing the Shard Key

Changing the shard key on a large collection can require MongoDB resharding tooling/procedures and substantial resources. Do not treat it like an instant `ALTER COLUMN`. Measure oplog/changes, cutover, balancer, indexes, storage, and version-specific impact.

## 20. Bigtable/HBase: Row-Key Order and Prefix Hotspots

In Bigtable and row-key-ordered stores, the **row key strongly dictates locality**. If many writes use row keys starting with ascending timestamps and data splits by key ranges, new writes pile into one tablet/region band.

### 20.1. A Poor Row Key

```text
2026-11-14T10:00:00.001Z#deviceA
2026-11-14T10:00:00.002Z#deviceB
2026-11-14T10:00:00.003Z#deviceC
```

With the timestamp first, new writes pile onto the end of the keyspace.

### 20.2. Dispersing Prefixes

You can use:

```text
s03#tenant17#deviceA#2026-11-14T10:00:00.001Z
s11#tenant17#deviceB#2026-11-14T10:00:00.002Z
s07#tenant17#deviceC#2026-11-14T10:00:00.003Z
```

where `sXX` derives from a sufficiently varying component such as event ID or device ID depending on distribution goals.

**If the prefix derives only from `deviceId`, all writes of a super-hot device still share one prefix.** To split a single device, include a per-event factor or bounded stripe.

### 20.3. Reverse Timestamps Do Not Solve Everything

A row key:

```text
tenant#device#reverseTimestamp
```

helps read “newest first” within the same prefix. Yet if one device is ultra hot, all writes still share `tenant#device` and pile onto the leading edge of that interval. Weigh salting/striping alongside query fan-out.

### 20.4. Do Not Overlook Row Scans

Salting ahead of `tenant/device` forces “all rows of device” scans to traverse multiple prefix ranges. Benchmark both read/scan bytes and throughput, not just write QPS.

## 21. Redis Cluster: Hash Slots and Hash-Tag Risks

Redis Cluster routes keys by hash slot. Typically each key maps to one of 16,384 slots distributed across cluster nodes. Curly-brace **hash tags** force distinct keys to hash only on the tagged substring.

### 21.1. Intentional Colocation Example

```text
event:{tenant17}:001
event:{tenant17}:002
event:{tenant17}:003
```

These keys share tag `tenant17` for routing, so they land in the **same hash slot** despite different event-ID suffixes.

That helps multi-key operations requiring one slot, yet risks a hot tenant creating a hotspot on that slot/node.

### 21.2. Dispersing with Full Keys

```text
event:tenant17:001
event:tenant17:002
event:tenant17:003
```

Without a hash tag forcing colocation, hashing the full key distributes better. In return, multi-key operations may hit **cross-slot constraints** depending on command/version.

### 21.3. One Giant Redis Key

If an entire tenant's data sits in one Redis hash key:

```text
HSET tenant17:events event001 ...
HSET tenant17:events event002 ...
```

multiple fields **are not multiple Redis Cluster keys** for hash-slot placement. They remain inside one key and are not sharded per field by the Cluster.

### 21.4. Resharding Slots Does Not Split One Hot Key

Moving a slot to another node changes placement; it does not let multiple nodes process one hot key concurrently. Change the data model or split logical keys when domain and command semantics permit.

## 22. Same Problem, Different Fixes

| Specific Problem | Do Not Jump To | Direction to Test |
|---|---|---|
| `status` has only 3 values | `Hash(status)` and add nodes | Add high-cardinality dimension/stripe |
| Ascending timestamp range | Reverse timestamp and call it balanced | Hashed placement or dispersing prefix |
| One tenant drives 70% of writes | Bare `tenantId` | Tenant-specific stripes or isolate workload |
| One device emits 20,000 events/s | Daily/hourly bucketing alone | Stripe by `eventId` + check fan-out |
| One GSI runs hot | Resharding only the base table | Redesign the GSI's key |
| Overly broad Redis hash tag | Adding random suffixes outside `{}` | Re-examine the hash-slot domain |
| 7 days × 32 stripes query | Increasing stripes endlessly | Read projection, adaptive routing, bounded fan-out |
| Hot global counter | Blind sharded counter used as hard quota | Strong guard, escrow, or allocation |
| Balanced data size, skewed CPU | Rebalancing solely by GB | Check routes, concurrency, CPU, and hot-key metrics |
| One hash key holds all data | Adding cluster nodes | Split logical keys/aggregates |

## 23. Measuring Skew: Don't Just Count Bytes per Shard

### 23.1. Max/Average Ratio

Given throughput across 8 shards:

```text
[4k, 5k, 6k, 4k, 5k, 5k, 5k, 46k] writes/s
```

Total:

\[
W=80,000\ \text{writes/s}
\]

Average:

\[
\bar w = 10,000\ \text{writes/s}
\]

Peak/average:

\[
\frac{46,000}{10,000}=4.6
\]

One shard handles 4.6× the average load, even while cluster-wide capacity remains unused.

### 23.2. Coefficient of Variation (CV)

You can use:

\[
CV = \frac{\sigma(w_i)}{\bar w}
\]

where \(\sigma\) is the standard deviation of throughput across shards and \(\bar w\) is the mean. A CV near 0 means shards carry similar load; high CV indicates skew.

However, CV does not state the **cause**: it could be a hot key, hot range, placement imbalance, differing read workloads, or unequal node capacities.

### 23.3. Key-Frequency Histogram

Top-K keys by QPS:

```text
Top 1 key:    39% writes
Top 10 keys:  74% writes
Top 1% keys:  91% writes
```

Inspect:

- Which key is hot?
- Which node/shard hosts it?
- When does load spike?
- Is it writes, reads, or updates/retries?
- Is it tied to a tenant, status, or the newest time bucket?

### 23.4. Entropy of Key Distribution

Given access probability \(p_i\) for key \(i\):

\[
H = -\sum_i p_i\log_2 p_i
\]

A uniform distribution has higher entropy than one concentrated on a single key, for the same keyset.

However, entropy computed over **key values** does not reflect **placement**: many keys can still hash onto one physical shard. Always measure per-shard traffic and capacity too.

### 23.5. Skew Over Time

An hourly-by-shard heatmap reveals:

- The trailing shard of a timestamp range heating up.
- A tenant running midnight batches.
- Bursts after network recovery.
- Load shifting to another shard during autosplits.
- A GSI becoming a bottleneck after traffic grows.

Taking a single snapshot at low traffic misses real hotspots.

## 24. Track Storage Skew Separately from Traffic Skew

Suppose every shard holds 100 GiB—perfect storage balance. Yet one shard receives 60% of requests.

**Storage balance ≠ request balance.**

Separate:

| Metric Group | Question |
|---|---|
| Bytes per shard | Is storage balanced? |
| Requests/s per shard | Is throughput balanced? |
| Read/write CPU | Which shard does heavy processing? |
| Disk IOPS/throughput | Is I/O saturated? |
| P95/P99 latency | Where is tail latency? |
| Retries/throttles/errors | Are capacity limits hit? |
| Cache hit rate | Does one shard suffer high cache misses? |
| Compaction/flush backlog | Does background work bottleneck? |
| Replica lag | Does a hot shard lag replicas? |
| Top partitions/keys | Which logical key is the hotspot? |
| Query fan-out | Does an API amplify requests? |
| Rebalance/split activity | Is the system moving data due to heat? |

A shard holding old data can be huge yet quiet; a shard holding the newest range can be tiny yet blazing hot.

## 25. Hot Reads and Hot Writes Rarely Share the Same Fix

### 25.1. Hot Writes

A key receives massive mutations:

- One shared counter.
- One stock item.
- One tenant stream.
- One status index.
- One time-range frontier.

Consider write striping, batching, append-only events, per-region allocation, or changing the partition key.

### 25.2. Hot Reads

A popular product receives hundreds of thousands of GETs/second while rarely changing. Solutions typically differ:

- Caching/CDNs.
- Read replicas if contract permits.
- Precomputed responses.
- Read fan-out controls.
- Hot-key replication in the cache tier.

Write salting does not automatically help hot reads; sometimes it forces every read to fan out.

### 25.3. Strict Read-Modify-Write

An inventory item with `available=1` must enforce a non-negative invariant. Splitting the counter across 16 shards and summing eventually could let 16 buyers think stock remains.

Better directions:

- Atomic conditional decrement at an authoritative guard.
- Finite reservation tokens.
- Per-region escrow quotas.
- Appropriate transactions/consensus.
- Accepting controlled contention when invariants outweigh peak throughput.

**Never trade correctness for an eventually consistent counter just to work around a hot key.**

## 26. An Index Also Has Its Own Partition Key

Every secondary index / GSI / materialized view can have a different routing path from the primary table.

Example:

```text
Base table:
  PK = eventId  // high cardinality

Index:
  PK = status   // only 3 values
  SK = createdAt
```

Base writes distribute nicely, yet every write must also update the index. A hot index slows or throttles the entire write pipeline.

### 26.1. Inventory Before Adjusting Keys

- Primary-key distribution.
- Secondary-index partition/sort keys.
- Search-index ingest path.
- Change-stream/CDC partitioning.
- Queue partition keys.
- Materialized views.
- Idempotency ledger.
- Counter/guard records.
- Cache key prefixes/hash tags.

You cannot evaluate only the **base table** shard key and declare the entire workflow scalable.

### 26.2. Denormalized Read Models

You can maintain a read model optimized for status/time queries, updated asynchronously from an event log. This relieves indexes from carrying every query on the write path, at the cost of eventual consistency and lag.

For strict business decisions, an eventual read model must never act as the authoritative guard.

## 27. Partition Keys and Data Locality

Not all data should be scattered with maximum randomness. Sometimes keeping same-tenant or same-aggregate data close together helps:

- Efficient range queries.
- Simpler per-key transactions/batches.
- Lower inter-node network traffic.
- Fewer cross-shard joins.
- Easier backup/archival of a data group.

Yet if one aggregate runs too hot, locality becomes a bottleneck.

### 27.1. The Balancing Act

Key design balances:

\[
\text{Write distribution}
\quad \longleftrightarrow \quad
\text{Read locality}
\]

Adding stripes raises potential write concurrency while increasing query fan-out. Grouping data improves read locality while raising contention.

### 27.2. Never Chase “Higher Cardinality at All Costs”

Using a unique event ID as the partition key scatters maximally, yet “all events for device D in 24 hours” becomes very expensive without an index or read model. Good schemas **balance the primary queries** and provide dedicated mechanisms for secondary queries.

## 28. Multi-Tenant Fairness and Isolation

When one large tenant heats up shared resources, other tenants suffer even with only a trickle of requests.

### 28.1. Noisy Neighbor

```text
Tenant mega: 60% writes
Tenant A:     1%
Tenant B:     1%
...
```

If `mega` and small tenants share nodes/partitions, `mega`'s CPU/I/O queues can spike p99 latency for small tenants.

### 28.2. Multi-Layer Mitigations

- Per-tenant rate limits.
- Fair queuing/scheduling.
- Tenant-aware admission control.
- Moving ultra-large tenants to dedicated pools.
- Sharding/striping large tenants.
- Appropriate batching/write buffering.
- Tenant-level data locality when isolation is required.
- Capacity planning per tenant peak, not just aggregate RPS.

### 28.3. Splitting Large Tenants Must Preserve Access Control

When a tenant spans many stripes, every read/write must enforce tenant ID and authorization. Routing hashes do not prevent cross-tenant data access.

Never let an unchecked salt/key allow a user to query the wrong tenant; validate tokens, scopes, and versions before fanning out.

## 29. Temporal Skew and Evolving Workloads

A shard key that works well early on can become a bottleneck as the product matures.

### 29.1. Shifts in Traffic Distribution

- One country/tenant grows to 80% of revenue.
- A new event type arrives at massive write volume.
- IoT devices flush 24 hours of buffered events after an outage.
- Batch imports share identical timestamps.
- A new app feature leaves 99% of records in `PENDING`.
- A new index updates the same key on every mutation.

### 29.2. Do Not Benchmark Only Average Production Data

Benchmarks should simulate:

- Peak traffic.
- Top tenants growing manyfold.
- One hot key scaled 10×.
- High-rate sequential keys.
- Near-Zipfian distributions.
- Many writers hitting the same device.
- Offline replay bursts.
- Rebalancing/splitting/compaction under load.
- Failovers and retry storms.

Load-testing 1 million records with uniform random keys looks deceptively balanced even when production skews sharply.

## 30. Changing Stripe Count on a Live System

Suppose initially:

```text
routingVersion = 1
stripeCount = 8
```

After load testing, you want:

```text
routingVersion = 2
stripeCount = 32
```

If two writers use different versions:

```text
Writer A: stripe = hash(eventId) % 8
Writer B: stripe = hash(eventId) % 32
```

the same `eventId` can land on two routes if a retry switches between writers.

### 30.1. Routing Policy Metadata

Store policy per entity/bucket:

```json
{
  "tenantId": "t17",
  "deviceId": "d42",
  "bucket": "2026-11-14",
  "routingVersion": 2,
  "stripeCount": 32,
  "hashAlgorithm": "sha256-first32-unsigned-mod"
}
```

Every writer must read policies with sufficient consistency, or the server must bind the key/version on first receipt. Otherwise a policy shift between request and retry creates duplicates.

### 30.2. Transition Strategy

1. Define the new schema and routing policy.
2. Upgrade readers to understand both version 1 and version 2.
3. Pick a cutover by bucket/time boundary or explicit epoch.
4. New writers use version 2 for events in the new scope.
5. Keep reading version 1 for historical data.
6. Backfill/repartition if unification is needed.
7. Verify counts, operation IDs, and query outputs.
8. Shift traffic gradually while monitoring p99 and fan-out.
9. Once safe, retire old-layout reads and archive/decommission.
10. Keep a rollback plan while old writers remain.

You do not always have to rehash all history: some designs **pin routing versions per time bucket**, letting readers know which buckets have 8 vs. 32 stripes. Cross-bucket queries must then support multiple policies.

## 31. Migrating the Shard Key on a Live Table

Changing the shard key is among the hardest NoSQL migrations because placement, indexes, and query paths are all intertwined.

### 31.1. Options

- Engine-supported online resharding per contract.
- Creating a new table/collection, backfilling, dual-writing or CDC.
- Migrating one hot tenant to the new layout in phases.
- Creating a read projection for legacy queries.
- Versioned application and routing rollouts rather than big-bang cutovers.

### 31.2. Backfills and Concurrent Writes

During backfill, source data keeps changing. A single snapshot copy misses writes occurring after the snapshot.

Use:

- Checkpointed snapshots with watermarks.
- CDC/change streams to capture deltas.
- Idempotent upserts by event ID/version.
- Dual-reads to verify outputs.
- Cutover after delta lag drops within threshold.
- Transactions/guards for operations needing strong correctness.

### 31.3. Dual Writes Are Not Automatically Atomic

```text
write old table -> success
write new table -> failure
```

The two tables diverge. If dual-writing, you need outbox/CDC, reconciliation, and an unambiguous source of truth, or transactions if both live in a supported domain.

Especially with at-least-once events, retries must preserve stable IDs so neither layout duplicates records.

### 31.4. Reading During Transition

You might try:

```text
read(newLayout)
if missing and policy allows:
    read(oldLayout)
```

Yet “missing in new” can stem from replica/index lag rather than an unmigrated record. When strong reads/snapshots are required, query both, deduplicate by operation ID, and pick the authoritative version.

### 31.5. Deleting Old Data

Once backfill finishes, never delete the old layout based on record counts alone. Verify:

- Zero remaining old writers.
- Records and versions match with zero duplicates.
- All read paths have switched.
- TTL/tombstones/backups follow retention.
- Indexes and query routing no longer reference the old location.
- A recovery plan exists if data is lost in the new layout.

## 32. Why “Just Add Shards” Does Not Fix Everything

Adding nodes increases aggregate capacity, yet if 80% of traffic must hit **one unsplittable key**, useful capacity remains capped by that bottleneck.

Simple model:

\[
Throughput_{\text{cluster}}
\leq
\min(
Throughput_{\text{aggregate capacity}},
Throughput_{\text{hot resource requirement}}
)
\]

Concretely, if one logical hot key has a single sequential update path capped at 5,000 ops/s and the app demands 20,000 ops/s on that key, adding 10 nodes will not push that key to 20,000 ops/s. You must:

- Reduce or coalesce operations.
- Change the data model to safely divide responsibility.
- Shard along an appropriate dimension.
- Change primitives/protocols or serve aggregated results asynchronously.
- Scale coordination if the engine supports it.

### 32.1. Bottlenecks Can Also Sit in Clients or Routers

A router burning CPU computing keys, a coordinator merging 100 subqueries, or a unique-ID service can bottleneck before the database. Looking solely at shard CPU misses upstream causes.

## 33. Production Hotspot Triage Runbook

### Step 1 — Confirm the True Hotspot

Collect:

- p99 latency by operation/tenant/shard.
- Read/write requests/s per shard.
- CPU/IO/network/cache metrics.
- Throttling and queue backlogs.
- Bytes stored.
- Replication lag / compaction backlogs.

### Step 2 — Find Top Logical Keys

Using contributor insights / top partitions or tracing, identify:

- Top 1/10/100 keys.
- Fields forming the key.
- Which tenant or time range dominates traffic.
- Reads vs. writes.
- One key or many keys sharing a hot shard.

Avoid logging PII/raw partition keys unnecessarily; hash/anonymize telemetry per policy.

### Step 3 — Inspect the Routing Strategy

- Hash or range?
- Which field is actually hashed?
- Compound key field order?
- Redis hash tags?
- Secondary-index keys?
- Is auto-splitting/rebalancing active?
- Are stripes truly placed on distinct physical resources?

### Step 4 — Check Invariants and Query Paths

Before salting:

- Is global key uniqueness required?
- Are multi-record transactions needed within an aggregate?
- How much will queries fan out?
- Are latest-state reads or eventual read models needed?
- What are the p99/throughput/cost SLAs?

### Step 5 — Test a Strategy in Staging

Reproduce:
- Low cardinality.
- Sequential writes.
- Hot tenants/devices.
- Read fan-out.
- Failovers/retries.
- Index writes.
- Production-like storage sizes and background work.

### Step 6 — Roll Out Gradually

Pick an approved tenant/bucket, ramp traffic with limits, monitor, and roll back via routing version. Never flip partitioning system-wide at once without a way to read historical data.

## 34. Multi-Objective Benchmarking

Measure multiple metrics together:

| Category | Metrics |
|---|---|
| Distribution | Max/avg shard RPS, CV, top-key shares |
| Throughput | Total writes/s, reads/s, succeeded vs. attempted |
| Latency | Write/read p50/p95/p99, timeouts |
| Capacity | CPU, disk IOPS, network, memory |
| Storage | Bytes/partition, rows/partition, replica footprint |
| Index | GSI/search/index write latency and throttling |
| Routing | Targeted query %, scatter-gather %, fan-out |
| Replication | Apply lag, repair/backfill/compaction |
| Correctness | Duplicate event IDs, lost events, uniqueness violations |
| Migration | Routing version coverage, dual-read mismatches, CDC lag |
| Cost | Read/write capacity units, data transfer, storage, compute |
| Operations | Queue backlog, split/rebalance rate, hot-key alarms |

### 34.1. Hypothetical Comparison Table

| Option | Peak Shard Writes/s | Read Fan-Out per Device/Day | Write p99 | Notes |
|---|---:|---:|---:|---|
| `PK=tenantId` | 60,000 | 1 if reading whole tenant | 400 ms | Large tenant runs too hot |
| `PK=tenant#device#day` | 9,000 | 1 | 90 ms | Distributes load by device |
| + 8 stripes | 2,200 | 8 | 45 ms | Higher fan-out |
| + 32 stripes | 1,100 | 32 | 43 ms | Diminishing returns, rising read cost |

Figures are **entirely hypothetical** and are not benchmarks of Cassandra, DynamoDB, MongoDB, or Redis. They illustrate how moving from 8 to 32 stripes may barely improve write p99 while quadrupling read fan-out.

### 34.2. Optimize Total Cost

Do not simply pick the option with maximum write throughput.

A decision model:

\[
Cost_{\text{total}}
=
Cost_{\text{write}}
+
Cost_{\text{read-fanout}}
+
Cost_{\text{storage/index}}
+
Cost_{\text{operations}}
\]

subject to SLA constraints:

\[
p99_{\text{read}} \leq SLA_{\text{read}}
\]

\[
p99_{\text{write}} \leq SLA_{\text{write}}
\]

and business invariants. Cost also includes migration risk, supporting new queries, and maintaining routing code.

## 35. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Using `status` as shard key | Only a few values, hotspot | Add a high-cardinality dimension/stripe |
| Using `countryCode` without measuring distribution | One market runs hot | Measure key frequencies; stripe if needed |
| Hashing a fixed key | Same hash still yields one route | Stripe by per-record ID |
| Assuming many tenants = balanced | Large tenant can dominate writes | Analyze tenant skew |
| Range-sharding ascending timestamps | Hotspot at start/end of range | Hashed placement / dispersing prefix |
| Reversing timestamps to “fix hotspots” | Moves hotspot to the other end | Add a distributed prefix |
| Calling an ascending sort key a global sequential hotspot | Confuses PK vs. SK scope | Inspect actual routing |
| Daily bucketing thinking write load is split | Current day's bucket stays hot | Stripe if needed |
| Striping by `deviceId` for a hot device | Device's events share one stripe | Hash `eventId`/record ID |
| Picking a new random salt per retry | Duplicates and hard lookups | Deterministic salt or persisted mapping |
| Increasing stripes infinitely | Fan-out, cursors, cost | Benchmark trade-offs |
| Changing `S=8` to `S=16` unversioned | Broken retries and key lookups | Versioned routing and migration |
| Measuring only bytes/shard | Misses request skew | Track RPS/CPU/p99/top-keys |
| Evaluating base table while ignoring GSIs | Index still throttles | Inspect entire write path |
| Hashing keys yet querying by tenant | Expensive scatter-gather | Compound keys or read models |
| Using Redis hash tags on a hot tenant | All keys hit one slot | Narrow hash-tag scope |
| Thinking virtual nodes split one hot key | One key still has one route | Change logical key/workload |
| Using eventual sharded counters for hard quotas | Can over-allocate past limit | Guards/escrow/transactions |
| Splitting aggregates while dropping atomicity | Orphan records | Appropriate workflows/transactions |
| Client clocks computing different days | Events land in wrong buckets | UTC/event-time policy |
| Ambiguous string concatenation of tenant IDs | Key collisions, leaked/corrupted data | Canonical encoding |
| Different hash algorithms between Java/Python | Inconsistent routing | Standardize algorithm/seed/version |
| Relying purely on auto-splitting | Engine may not split as hoped under some loads | Load-test and read docs |
| One-shot backfill then cutover | Drops writes during copy | Snapshot+CDC/reconciliation |
| Dual-writing and calling it atomic | Partial writes | Outbox/transactions/repair |
| Load-testing only uniform random keys | Misses production hot tenants | Test skew/bursts/sequential |
| Only adding nodes | Hot key still caps throughput | Split workload / change model |
| Unbounded fan-out queries | Request explosion | Bounded concurrency/cursors |

## 36. Practice Exercises

### Exercise 1 — Low Cardinality

A system has 10 shards, 100,000 writes/s, and 90% of records carry `status=PENDING`. The router hashes `status`.

**Task:** calculate ideal writes/s/shard, traffic from `PENDING`, and minimum peak/ideal ratio caused by the hot key. Why won't adding 10 more shards necessarily fix it?

**Hint:** ideal 10,000, `PENDING` 90,000, ratio 9; one hash value still has one route.

### Exercise 2 — Ascending Keys

A MongoDB collection is range-sharded by `createdAt`. Every new write has a larger timestamp than the last.

**Question:** why is there still a write hotspot despite very high cardinality? Does reversing the timestamp definitely solve it?

**Hint:** all new keys hit the trailing range; reversing may pile onto the leading range. True distributed routing is needed.

### Exercise 3 — Large Tenant

A system has 20,000 tenants, yet Tenant A generates 65% of writes. The partition key is `tenantId` alone.

**Task:** propose two different designs to split Tenant A's load, and state which queries become more expensive.

**Hint:** `tenant+device+timebucket` or per-tenant stripes; tenant-wide queries must fan out.

### Exercise 4 — Time Buckets

A device generates 500 events/s at 800 bytes each.

**Task:** estimate hourly/daily payload and explain why switching from daily to hourly buckets does not lower the device's instantaneous throughput.

**Hint:** 1.44 GB/hour, 34.56 GB/day; within the current hour it is still 500 events/s.

### Exercise 5 — Choosing a Stripe Field

A stream for device `d42` emits 10,000 events/s with 16 stripes.

**Question:** does `hash(deviceId)%16` or `hash(eventId)%16` distribute `d42`'s events better? What condition keeps retries from creating duplicates?

**Hint:** `eventId` varies across events and stays stable on retries; persist/pin routing version and event ID.

### Exercise 6 — Query Fan-Out

A query needs 14 days, each with 32 stripes.

**Task:** calculate the maximum partition queries if scanning all of them. Propose ways to bound load and paginate in order.

**Hint:** 14 × 32 = 448, bounded concurrency, Top-K merge, per-stripe cursors, or a dedicated read model if common.

### Exercise 7 — DynamoDB GSI

The base table has a very even `PK=eventId`, with a GSI on `status` sorted by `createdAt`. 95% of events have `status=ACTIVE`.

**Task:** explain why writes still throttle on the GSI despite an even base key; propose changing the index key or using a read model.

**Hint:** indexes are separate write paths with low-cardinality/hot ranges.

### Exercise 8 — Cassandra

A table uses `PRIMARY KEY ((tenant_id, device_id), occurred_at)`, and one device writes 2 million rows/day.

**Task:** does the clustering key split the partition across the token ring? Design a new composite PK and explain the query trade-off.

**Hint:** no; add a bucket/stripe to the partition key.

### Exercise 9 — Redis Cluster

Three keys:

```text
order:{tenantA}:001
order:{tenantA}:002
order:{tenantA}:003
```

**Question:** why do all three land in the same slot despite different suffixes? What is gained and lost by removing the hash tag?

**Hint:** hash tags hash only the text inside `{}`; removing it improves dispersion while potentially losing same-slot multi-key commands.

### Exercise 10 — CV and Max/Avg

Eight shards see writes/s:

```text
4k, 5k, 6k, 4k, 5k, 5k, 5k, 46k
```

**Task:** compute total, mean, and max/avg ratio; list three causes other than a hot logical key.

**Hint:** 80k, 10k, 4.6; range frontier, placement imbalance, compaction/cache/disk skew.

### Exercise 11 — Routing Version

Yesterday had 8 stripes; today has 16. An event from yesterday is retried.

**Task:** describe how the same `eventId` could hit two partition keys; pick a rule so retries still locate the right record.

**Hint:** pin `routingVersion` per bucket/operation ID instead of applying today's `S` to historical data.

### Exercise 12 — Hard Quota

A tenant has a quota of 100 jobs, so to scale writes a developer splits the `used` counter across 16 eventual shards.

**Question:** why can workers concurrently grant past the quota? Propose a safer design.

**Hint:** an authoritative conditional guard, reservation tokens, or guarded escrow allocations.

### Exercise 13 — Data Migration

The old table uses `PK=tenantId`; the new table uses `PK=tenantId#deviceId#day#stripe`. During backfill, users keep sending events.

**Task:** sketch a cutover plan avoiding lost/duplicated events and show how to detect mismatches.

**Hint:** snapshot watermark, CDC/outbox, idempotent writes, dual-reads/counters, and versioned routing policies.

### Exercise 14 — Workload-Driven Design

A service has:

- 90% writes appending IoT events.
- 8% reads querying one device for one day.
- 2% reads querying an entire tenant over 30 days.
- One hot device driving 20,000 writes/s.
- Read p99 SLA under 100 ms.

**Task:** propose partition key, sort key, trial stripe count, and a policy for tenant-wide queries. Which metrics determine the stripe count?

**Hint:** `tenant+device+day+stripe` from `eventId`, sorted by time+id; test multiple `S`; tenant-wide queries may need projections/analytics; measure p99/fan-out and distribution.

## 37. Shard/Partition Key Design Checklist

### Data Analysis

- [ ] Know distinct key counts for the **active workload**, not just full history?
- [ ] Have top 1/10/100 key stats by read/write QPS?
- [ ] Know traffic share from the largest tenant/device?
- [ ] Are there sequential fields like timestamps/sequences/ObjectIds?
- [ ] Distinguished range keys from hashed placement?
- [ ] Know target partition sizes/rows per engine?
- [ ] Defined event-time vs. ingestion-time policy?

### Distribution and Queries

- [ ] Does the key participating in routing have high effective cardinality?
- [ ] Is there a single hot key that pure hashing cannot split?
- [ ] Does composite-key field order match router/access patterns?
- [ ] Is salt/stripe computed from a field varying per record?
- [ ] Are stripes deterministic and idempotent across retries?
- [ ] Does query fan-out have bounds and a pagination strategy?
- [ ] Measured read locality after increasing stripes?
- [ ] Evaluated secondary indexes, queues, and cache keys?

### Correctness

- [ ] Are there invariants needing transactions/conditional guards?
- [ ] Does splitting partitions break uniqueness or idempotency?
- [ ] Is there a source of truth to reconcile duplicates?
- [ ] Separated operations needing strong reads from eventual projections?
- [ ] Are routing versions stored and looked up consistently?
- [ ] Is tenant key encoding collision-free and authorized?

### Operations and Change

- [ ] Benchmarked skewed, sequential, and burst workloads?
- [ ] Measured max/avg, CV, top-key shares, and p99?
- [ ] Measured traffic/index load/throttling per shard?
- [ ] Understood physical placement and autosplit behavior?
- [ ] Planned backfill+CDC/dual-read when changing keys?
- [ ] Defined rollback/cutover policies with old writers?
- [ ] Monitored routing versions and fan-out growth?
- [ ] Planned capacity/fairness for noisy tenants?

## 38. Official References

When designing for production, cross-check against your **exact version, deployment, topology, table/index type, and engine limits**:

- [MongoDB Sharding](https://www.mongodb.com/docs/manual/sharding/) — shard keys, range/hashed sharding, balancer, chunks.
- [MongoDB Hashed Sharding](https://www.mongodb.com/docs/manual/core/hashed-sharding/) — hashed shard keys and query locality.
- [MongoDB Shard Keys](https://www.mongodb.com/docs/manual/core/sharding-choose-a-shard-key/) — cardinality, frequency, monotonicity, and query patterns.
- [MongoDB Reshard a Collection](https://www.mongodb.com/docs/manual/core/sharding-reshard-a-collection/) — versioned shard-key change planning.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — partition/clustering keys, token distribution, partitions, and compaction.
- [Amazon DynamoDB Partition Key Best Practices](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-partition-key-design.html) — even distribution, write sharding, and capacity.
- [Amazon DynamoDB Write Sharding](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-partition-key-sharding.html) — suffix/hashed write sharding.
- [DynamoDB Adaptive Capacity](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-partition-key-design.html) — limits and realities of hot-partition handling; check per service mode.
- [Google Cloud Bigtable Schema Design](https://cloud.google.com/bigtable/docs/schema-design) — row keys, hotspots, and scan efficiency.
- [Google Cloud Bigtable Hotspots](https://cloud.google.com/bigtable/docs/schema-design#row-keys) — effects of sequential row keys and row ranges.
- [Apache HBase Book](https://hbase.apache.org/book.html) — row-key design, salting, and region hotspots.
- [Redis Cluster Specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/) — 16,384 hash slots and hash tags.
- [Redis Cluster Tutorial](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/) — placement and resharding.
- [Designing Data-Intensive Applications](https://dataintensive.net/) — data partitioning, skew, hot keys, secondary indexes.

Official documentation may vary by version. Throughput, latency, and partition-size numbers in this article are **hypothetical assumptions or calculation examples**, not SLAs or vendor guarantees.

## 39. Conclusion

**Low-cardinality keys offer too few values to spread load; monotonically increasing keys pile writes onto one edge of a range; and even high-cardinality keys create hotspots when a few values dominate traffic.** All three can make a multi-node cluster behave as though one node is carrying the load.

Solving them starts with **measuring real request distributions and understanding routing accurately**. Hashing a key with three values does not create thousands of routes; daily bucketing alone does not split a hot intra-day stream; inverting timestamps does not eliminate a hot frontier; virtual nodes cannot split a hot logical key. Composite keys, hashing, time bucketing, and salting/striping work only when the added field **genuinely participates in placement** without blowing past query fan-out and operational complexity budgets.

A sound design workflow is:

1. Measure top-key shares, max/average shard RPS, p99 latency, and bytes/partition.
2. Distinguish low-cardinality, sequential-range, and access-frequency skew.
3. Choose partition scope from dominant queries and business invariants.
4. Raise effective cardinality with composite keys/stripes in the right places; pick time buckets to bound growth.
5. Keep routing deterministic, versioned, and idempotent.
6. Measure read fan-out, secondary-index writes, and actual physical placement.
7. Test skew/bursts/failovers, then migrate with backfills/CDC and a clear rollback plan.

The final question is not **“how many distinct values does this shard key have?”**, but **“under real peak workloads, how many reads/writes does each node receive, which key or range forms a hotspot, and are the query and correctness costs paid to disperse load acceptable?”**
