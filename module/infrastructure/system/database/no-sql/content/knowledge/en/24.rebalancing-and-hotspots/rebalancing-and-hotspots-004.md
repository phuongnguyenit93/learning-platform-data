# Splitting Hot Keys and Aggregating Sharded Counters

A video may have millions of views, yet the system uses only one key:

~~~text
video:77:views = 12000000
~~~

Every view executes an increment operation:

~~~text
INCREMENT video:77:views BY 1
~~~

At first glance this looks optimal: tiny data, atomic update command, trivial total view read. Yet when tens of thousands of requests per second hit **the same single key**, most load still funnels into **one execution point/partition/leader or replica group owning that key**. Adding ten servers or increasing the cluster's shard count does not necessarily change where writes to that key land.

That is the **hot key** phenomenon. A key mitigation is **splitting a hot key into multiple sub-keys (striped/sharded counters)**, dispersing increments across many buckets, and summing those buckets when reading the total:

~~~text
video:77:views:bucket:00 = 1500000
video:77:views:bucket:01 = 1500001
video:77:views:bucket:02 = 1499998
...
video:77:views:bucket:07 = 1500001

Total views = sum of values across the 8 buckets
~~~

However, this technique has trade-offs: **writes are cheaper per key, yet reading the total may have to read many keys**; the sum is not necessarily an **atomic snapshot**; retries can double-increment; changing bucket counts can drop or double-count records if migration lacks strict rules. In particular, you cannot take an eventually consistent distributed counter and blindly use it as the sole authority deciding **how many tickets or inventory units remain sellable**.

This lesson belongs to the **Rebalancing and Hotspots** chapter of Database NoSQL. We will distinguish hot keys from hot partitions, explain causes and metrics, design multi-part counters, size bucket counts, distribute reads/writes, examine Redis, DynamoDB, MongoDB, and Cassandra examples, and address idempotency, correctness, TTL, migration, reconciliation, and operations.

## 1. What Is a Hot Key?

A **hot key** is a key receiving **disproportionately high** traffic or resource consumption relative to other keys, to the point that the path serving that key becomes the performance bottleneck.

Example:

~~~text
Cluster with 32 nodes.

100,000 small keys:
  each key averages 2 writes/second.

Key video:77:views:
  40,000 increments/second.
~~~

Even if the 100,000 small keys are spread fairly evenly, **video:77:views** concentrates 40,000 updates onto a single ownership unit per the storage mechanism. Throughput scalability no longer scales linearly with added machines.

A key can run hot due to:

- A suddenly viral video, post, or product.
- System-wide global counters: **global:pageviews**, **online-users**, **total-orders**.
- One large account/tenant generating far more requests than peers.
- A configuration or metadata record re-read on every request.
- A contended distributed lock, leader-election metadata, or queue head.
- A single session or resource receiving heavy concurrent state edits.

**Hot does not mean large in storage size.** An 8-byte integer can be far hotter than a multi-megabyte document if continuously updated.

## 2. Distinguishing Hot Key, Hot Partition, Hot Node, and Hot Range

| Phenomenon | Overload scope | Example | Investigation direction |
|---|---|---|---|
| **Hot key** | One logical key/item/document | Total view counter | Split effects, reduce writes, or cache reads |
| **Hot partition** | One partition holding many keys/rows | All events of an oversized tenant in one partition | Re-choose partition key/bucketing |
| **Hot range** | Contiguous key span receiving writes | Ascending timestamps inserting into tail range | Hash/bucket or split range |
| **Hot shard/node** | One shard or node far busier than peers | Multiple hot keys co-located on one node | Rebalance/change placement, capacity |
| **Hot leader/coordinator** | Decision/coordination point bottlenecked | All updates routed through one leader | Distribute ownership/requests |
| **Hot read path** | Massive reads of the same data | Config re-read by every request | Caching, replica reads, batching |

These phenomena can overlap. **One hot key** can overheat **one partition**, which overheats **one node**; yet increasing partition counts may not help if every update still targets the same logical key.

### Do Not Diagnose Only by Cluster-Average CPU

~~~text
Node A: 98% CPU, p99 write 950 ms
Node B: 22% CPU
Node C: 18% CPU
Node D: 25% CPU

Cluster average CPU: 40.75%
~~~

The cluster appears to have spare capacity, yet requests hitting Node A still stall. Observe **top keys, top partitions, per-shard throughput, queue depth, and p95/p99 by key group** instead of looking solely at cluster averages.

## 3. Why Adding Replicas or Shards Is Not Enough

Suppose the partition function is:

\[
\operatorname{shard}(K)=H(K)\bmod P
\]

Every increment targeting **the same K** yields the exact same hash value. When shard count increases from 4 to 16, **K remains a single logical key** and is still served by one responsible partition/shard, even if its physical location shifts.

~~~mermaid
flowchart LR
    U["40,000 increments/s"] --> H["key video:77:views"]
    H --> P["One partition / owner"]
    P --> N["Node or replica group"]
~~~

Replicas can boost **read capacity**, yet for writes that must pass through a primary or coordinate on the same item, extra replicas **do not turn one single update into N independent updates executable in parallel**.

To split the write path, change the **data model or how the effect is represented**:

~~~text
One key:
  video:77:views

Into multiple keys:
  video:77:views:bucket:00
  video:77:views:bucket:01
  ...
  video:77:views:bucket:63
~~~

If those buckets distribute across multiple physical partitions and each receives a share of requests, per-point load drops substantially.

## 4. Measure the Hotspot Accurately Before Changing Schema

Before splitting a counter, ask:

1. Is load mostly **reads** or **writes**?
2. Does the hotspot sit at the **key**, **partition**, **shard**, or **coordinator**?
3. Is a single request expensive due to **large payload** rather than high QPS?
4. Is the write a **SET**, **increment**, **conditional update**, or transaction?
5. Is the bottleneck **CPU, network, disk, lock/contention, write units, replica coordination**, or connection pools?
6. Do errors appear only during peak hours or continuously?
7. Can writes be batched/coalesced, or must every event persist individually?
8. Does the product need an **immediately exact total** or accept a few seconds of lag?

Useful metrics:

| Metric | Explanation |
|---|---|
| Writes/s by logical key or key group | Identify heavy hitters |
| Reads/s by key | Check whether write splitting is actually needed |
| p50/p95/p99 latency by operation | Measure user impact |
| Partition/node CPU, I/O, network | Spot resource saturation |
| Throttling/timeouts/retries | Detect breached limits |
| CAS/transaction conflict rate | Measure update contention |
| Queue length, pool wait | Spot bottlenecks upstream of the database |
| Replica lag | Separate stale reads from slow writes |
| Counter drift vs. event ledger | Measure correctness after splitting |
| Total-read fan-out | Measure read cost from multiple buckets |

Avoid exporting **extremely high-cardinality `key`/`tenantId` values** as default labels on every time-series metric. Use top-K sampling, controlled tracing, or database-side statistics instead.

## 5. Is Splitting Hot Keys Always Valid?

No. Classify the semantics first:

| Effect | Can be split into independent effects? | Notes |
|---|---|---|
| View count | Usually yes | Sum of increments |
| Click count per minute | Usually yes | Can bucket by time |
| Requests per tenant | Usually yes | Must define duplicate events |
| Like count | Conditionally | Like/unlike needs per-user uniqueness |
| Total transaction amount | Should not rely solely on increments | Requires ledger, currency, reconciliation |
| Non-negative inventory | Cannot split arbitrarily | Needs owner, escrow/quota, or transaction |
| Unique username | Cannot split freely | Unique constraint/authority |
| Single owner per seat | Cannot split freely | CAS/conditional claim |
| Active session count | Possibly, with proper lifecycle | Join/leave/TTL must prevent double counting |

**Algebraic validity does not automatically mean business validity.** Independent view increments can be summed; deciding "sell only while total stock stays positive" cannot be done by reading an arbitrary bucket.

## 6. Designing a Sharded Counter

Suppose metric **views** of `video-77` has **B = 8** buckets:

~~~text
views:video-77:bucket:0 = 14
views:video-77:bucket:1 = 18
views:video-77:bucket:2 = 16
views:video-77:bucket:3 = 15
views:video-77:bucket:4 = 20
views:video-77:bucket:5 = 12
views:video-77:bucket:6 = 19
views:video-77:bucket:7 = 16
~~~

Total:

\[
C=\sum_{i=0}^{B-1}C_i
\]

In the example above:

\[
C = 14+18+16+15+20+12+19+16=130
\]

An event increments only **one bucket**:

~~~text
Receive view(eventId)
  -> bucket = chooseBucket(eventId, B)
  -> atomicIncrement(bucket, +1)
~~~

On read:

~~~text
Read buckets 0..7
  -> sum values
  -> return total
~~~

Diagram:

~~~mermaid
flowchart TD
    E["Many view events"] --> SELECT["Choose bucket 0..7"]
    SELECT --> B0["Bucket 0"]
    SELECT --> B1["Bucket 1"]
    SELECT --> B2["Bucket 2"]
    SELECT --> B3["Bucket 3"]
    SELECT --> B4["Bucket 4"]
    SELECT --> B5["Bucket 5"]
    SELECT --> B6["Bucket 6"]
    SELECT --> B7["Bucket 7"]
    B0 --> SUM["Sum / aggregate"]
    B1 --> SUM
    B2 --> SUM
    B3 --> SUM
    B4 --> SUM
    B5 --> SUM
    B6 --> SUM
    B7 --> SUM
~~~

Each bucket still needs an **atomic increment** within the key/item/document scope supported by the engine. Splitting into many buckets does not fix a **GET-then-SET** lost-update bug inside each individual bucket.

## 7. Why Does This Reduce the Hotspot?

Suppose total load is:

\[
\lambda=48\,000\ \mathrm{updates/s}
\]

With **B = 32** buckets and ideal uniform spread:

\[
\lambda_{\mathrm{bucket}}\approx \frac{48\,000}{32}
=1\,500\ \mathrm{updates/s}
\]

No single key receives 48,000 updates/s; each receives around 1,500 updates/s.

Keep in mind:

- This is an **average estimate**, not a hard guarantee.
- Bucket assignment can skew; poorly distributed event IDs can overheat one bucket.
- Multiple buckets may still land on **the same physical partition**.
- A shared coordinator, replica quorum, proxy, or log can still bottleneck.
- Reading the total must touch multiple buckets, adding cost.
- Storage engines may enforce separate throughput limits by partition and write type.

**Splitting logical keys only creates an opportunity to spread load**; verify actual placement and measure after deployment.

## 8. Choosing Buckets Randomly vs. Deterministic Hashing

### Random Bucket

~~~text
bucket = randomInteger(0, B-1)
~~~

Pros:

- Statistically balanced when randomness is sound.
- Simple for genuinely independent events.

Cons:

- Retrying an event can route it to a **different bucket**.
- If dedup is required, another reliable lookup/dedup mechanism is needed.
- Hard to trace the original event solely from the bucket.

### Deterministic Hash by `eventId`

~~~text
bucket = stableHash(eventId) mod B
~~~

Pros:

- Retries of **the same `eventId`** hit the same bucket as long as B and hash version stay fixed.
- Easy to co-locate dedup markers alongside the bucket in some systems.
- Easy to reproduce/reconcile routing.

Cons:

- Requires a **stable `eventId`**, not generating a new ID on every retry.
- Hash input/encoding and B must be consistent across all clients.
- Changing B maps older events to new buckets unless versioned.
- If `eventId` has poor distribution or attacker-controlled values, an appropriate hash function is needed.

**Deterministic hashing does not prevent double counting by itself.** It only routes two deliveries of the same event to the same bucket; if both still call INCR, the sum is still wrong.

## 9. Choosing Buckets by Worker or Region

Another approach gives each worker/region its own slice:

~~~text
views:video-77:region:apac
views:video-77:region:eu
views:video-77:region:us
~~~

Pros:

- Can reduce write latency across WANs.
- Easy to track event origin by region.
- Suits regional aggregation when updates are independent.

Cons:

- A region experiencing a viral spike can become a **hot bucket**.
- Dynamic worker scaling complicates bucket lifecycle management.
- An event rerouted or retried across regions can be double-counted.
- If a region goes offline, the global total may be incomplete.

Often a **two-level** scheme is needed:

~~~text
metricId
  -> region
  -> bucketNumber
~~~

For example, 16 buckets per region; the global total sums all buckets across participating regions. Define when new regions register and how buckets are discovered so none are missed.

## 10. Sizing Bucket Count by Load and Read Budget

Suppose benchmarks show one bucket handles an **operational target max** of about 1,500 updates/s before p99 breaches SLO. This is an illustrative measurement, **not a fixed quota for Redis/DynamoDB/MongoDB/Cassandra**.

With expected peak 48,000 updates/s:

\[
B_{\min}=
\left\lceil\frac{\lambda_{\mathrm{peak}}}
{\lambda_{\mathrm{bucket,target}}}\right\rceil
=\left\lceil \frac{48000}{1500}\right\rceil=32
\]

You might consider **64 buckets** for headroom, though if total reads happen frequently, 64 reads or a 64-record query costs more than 16 buckets.

| B | Load per bucket at 48,000/s (ideal) | Buckets to aggregate |
|---:|---:|---:|
| 1 | 48,000/s | 1 |
| 8 | 6,000/s | 8 |
| 16 | 3,000/s | 16 |
| 32 | 1,500/s | 32 |
| 64 | 750/s | 64 |
| 128 | 375/s | 128 |

Numbers in the table aid reasoning only. Final design must measure actual throughput, write overhead, physical placement, hotness skew, throttling, and total-read p99.

**Do not multiply buckets endlessly.** Excess buckets inflate metadata storage, query count, cache cost, and migration complexity.

## 11. Distinguishing B Buckets from N Physical Shards

Suppose there are **B=64 logical counter buckets**, yet the database has only **4 physical shards**.

~~~text
64 logical buckets
       |
       v
4 physical shards
~~~

If hash placement is reasonably uniform, each physical shard holds roughly 16 buckets, sharing the load across four shards. Yet if the shard key uses only **`videoId`**, every bucket of `video-77` can still land on the same shard:

~~~text
Wrong shard key for dispersal:
  videoId = "video-77"

Buckets 00..63:
  all in the same partition by videoId
~~~

The shard key design must include the **bucket/partition token** component in whatever way the engine supports:

~~~text
logicalBucketKey =
  metricId + timeWindow + bucketId
~~~

Then pick partition/shard mapping so logical buckets can land across multiple physical units.

**Never equate "64 records" with "64 distributed hot partitions."** Verify routing keys, tokens/slots, query plans, and actual physical placement.

## 12. Which Data Fits Addition?

Ordinary addition satisfies:

\[
(a+b)+c=a+(b+c)
\]

and:

\[
a+b=b+a
\]

Hence independent deltas can be combined in any order and yield the same total **provided each delta is applied the exact required number of times**.

Example:

~~~text
Event E1: +1 view
Event E2: +1 view
Event E3: +1 view

Bucket 3: +2
Bucket 7: +1

Total delta = +3
~~~

Yet two critical distinctions remain:

- **Commutative** does not mean **idempotent**. Applying +1 twice yields +2, not +1.
- An aggregation can be arithmetically consistent yet violate the **metric definition**. Total views, unique viewers, and active sessions are three distinct concepts.

Before splitting, define precisely **what constitutes a valid event** and how many times an event may take effect.

## 13. Views, Likes, and Unique Users Differ

### Views

Each accepted event can add +1. Define bot filtering, minimum watch duration, and deduplication window.

### Likes

A user may like a video only once:

~~~text
Like(user-1, video-77) -> +1
Second Like(user-1, video-77) -> +0
Unlike(user-1, video-77) -> -1
~~~

Simply calling INCR on a random bucket double-counts. You need **user–video relationship state** or a reliable event lifecycle protecting uniqueness and state transitions.

### Unique Users

If `user-1` appears in bucket 2 and bucket 5, summing **per-bucket distinct counts** counts `user-1` twice.

~~~text
Bucket 2 distinct users: {A, B}
Bucket 5 distinct users: {B, C}

Sum of per-bucket distinct = 4
True union distinct = 3
~~~

To count uniques, use **set unions / mergeable distinct sketches** or a metric-wide dedup pipeline. With HyperLogLog, **merge the sketches properly**—never sum individual distinct estimates.

## 14. A General Data Model

Example daily multi-bucket counter:

~~~json
{
  "tenantId": "shop-a",
  "metricId": "video-77:views",
  "windowStart": "2026-11-14T00:00:00Z",
  "routingEpoch": 3,
  "bucketId": 17,
  "value": 85142,
  "updatedAt": "2026-11-14T09:10:00Z"
}
~~~

Logical identity should include:

~~~text
tenantId
metricId
timeWindow
routingEpoch (if versioned for bucket layout changes)
bucketId
~~~

The **counter bucket** stores a partial sum. The **metric definition/config** stores bucket count, routing epoch, event semantics, retention, and schema version.

Example:

~~~yaml
metric: "video-77:views"
tenant: "shop-a"
unit: "accepted-view-event"
window: "daily-UTC"
bucketLayout:
  epoch: 3
  count: 64
bucketSelection: "stableHash(eventId) mod 64"
aggregation: "sum"
authoritativeEventSource: "view-event-ledger"
servingFreshnessSLO: "5 seconds"
~~~

This is a descriptive structure, not an executable config for any specific database.

## 15. Write-Path and Read-Path Pseudocode

~~~typescript
type CounterConfig = {
  epoch: number;
  bucketCount: number;
};

async function recordView(
  tenantId: string,
  metricId: string,
  eventId: string,
  eventTimeUtc: string
) {
  const config: CounterConfig = await getCounterConfig(metricId);
  const window = toUtcWindow(eventTimeUtc);
  const bucketId = stableHash(eventId) % config.bucketCount;

  // This function must have dedicated idempotency/atomicity.
  await applyOnceToBucket({
    tenantId,
    metricId,
    window,
    epoch: config.epoch,
    bucketId,
    eventId,
    delta: 1
  });
}

async function readTotal(
  tenantId: string,
  metricId: string,
  window: string
) {
  const activeLayouts = await getLayoutsNeededForWindow(metricId, window);
  const bucketValues = await readAllParticipatingBuckets(
    tenantId,
    metricId,
    window,
    activeLayouts
  );

  return bucketValues.reduce((sum, value) => sum + value, 0);
}
~~~

The functions **stableHash**, **applyOnceToBucket**, and **readAllParticipatingBuckets** are conceptual contracts. Implement them according to your specific database driver, schema, retry logic, and consistency model.

Key note: **bucket count must not silently change between retries of the same event** without metadata/epochs keeping routing decisions stable.

## 16. Redis: Single Counter Key and `INCRBY`

Baseline case:

~~~redis
SET views:video-77 0
INCRBY views:video-77 1
GET views:video-77
~~~

On a single Redis instance, **INCRBY** avoids client-side GET-add-SET lost updates. However, one key still concentrates writes onto the owner of that key.

Switching to buckets:

~~~redis
INCRBY views:video-77:bucket:00 1
INCRBY views:video-77:bucket:01 1
INCRBY views:video-77:bucket:02 1
~~~

The application picks one bucket per view—not incrementing all three. To read the total, use **MGET** in compatible Redis topologies or pipeline multiple GETs, then sum client-side.

In **Redis Cluster**, multi-key commands require **the same hash slot**. If buckets span multiple slots, do not assume a single `MGET` across all buckets will work. Cluster-aware clients can issue grouped GETs/pipelines per node/slot, or maintain a separate aggregated read model.

## 17. Redis Cluster: Beware Hash Tags Co-Locating Buckets Into One Slot

Redis Cluster computes **16,384 hash slots**; the substring inside curly braces determines the hashed portion when using Redis hash-tag syntax.

Flawed design:

~~~text
views:{video-77}:bucket:00
views:{video-77}:bucket:01
views:{video-77}:bucket:02
~~~

Because all three share the hash tag **`video-77`**, they **map to the same slot**. Despite creating multiple keys, **the goal of spreading write load across slots is defeated**.

A more distributable layout:

~~~text
views:{video-77:00}:counter
views:{video-77:01}:counter
views:{video-77:02}:counter
~~~

Each bucket has its own hash tag, allowing mapping to different slots. **Distinct tags do not guarantee distinct slots** since hashes can collide; verify actual placement using the appropriate Redis Cluster inspection commands.

Trade-off: these buckets no longer share a slot, so you cannot use a single script/`MULTI` to atomically update or consistently read all buckets as one cross-slot unit.

**Same hash slot helps local multi-key atomicity; distinct hash slots help disperse hot writes.** These two goals can conflict and require an explicit choice.

## 18. Redis: Preventing Duplicate Retries Within One Bucket

Suppose `eventId` **`view-e1001`** arrives twice:

~~~text
Attempt 1:
  INCRBY bucket 1

Timeout after server incremented.

Attempt 2:
  INCRBY bucket 1

Result:
  Event counted twice.
~~~

**`INCRBY` is atomic, not idempotent by `eventId`.**

One idea records processed events and increments the counter in one Lua script on **a single Redis instance/slot**:

~~~lua
-- KEYS[1] = views:{video-77:07}:counter
-- KEYS[2] = views:{video-77:07}:seen
-- ARGV[1] = eventId

-- Educational example, insufficient to replace a durable event ledger.
local eventId = ARGV[1]
if not eventId or string.len(eventId) == 0 then
  return {err = "MISSING_EVENT_ID"}
end

-- In Redis Cluster, KEYS[1] and KEYS[2] must share the same slot.
local inserted = redis.call("SADD", KEYS[2], eventId)
if inserted == 0 then
  return 0  -- Event already seen in the bucket's dedup set.
end

redis.call("INCRBY", KEYS[1], 1)
return 1
~~~

**Critical limitations:**

- A Redis Lua script executes without interleaving from other commands, yet **has no SQL-style rollback if a command fails at runtime after earlier commands already wrote**. For example, if `SADD` succeeds and `INCRBY` hits a type error, state is left inconsistent. Validate types upfront, handle errors, and reconcile; the script above is illustrative only.
- The dedup set grows with event volume and can **consume far more memory than the counter itself**.
- Expiring the dedup TTL too early allows older events to be recounted.
- Replication/failover/persistence affect durability of both counters and markers.
- Scripts spanning multiple hash slots are not supported as cluster-wide transactions in Redis Cluster.

When **durable exactly-once effects** are required, persist events/markers in a store with suitable transactions/unique keys, then materialize counters via a replayable, reconcilable pipeline.

## 19. DynamoDB: Write Sharding for Counter Items

In DynamoDB, a hot item can hit per-item/partition serving limits and throttle depending on workload/configuration. Instead of updating one item:

~~~text
PK = COUNTER#video-77#views
value = ...
~~~

split into multiple items:

~~~text
PK = COUNTER#video-77#2026-11-14#B00
PK = COUNTER#video-77#2026-11-14#B01
...
PK = COUNTER#video-77#2026-11-14#B31
~~~

An illustrative **UpdateItem** using atomic addition:

~~~text
Key:
  PK = "COUNTER#video-77#2026-11-14#B07"

UpdateExpression:
  ADD #value :one

ExpressionAttributeNames:
  #value = "value"

ExpressionAttributeValues:
  :one = Number(1)
~~~

This is an API sketch, not a raw SDK JSON payload. In the real SDK, typed `AttributeValues`/expressions and capacity settings must match.

### Reading the Total

The application knows the B buckets, uses **`GetItem`/`BatchGetItem` or schema-appropriate queries**, and sums the values. If you pick a key layout enabling `Query` under a shared partition key:

~~~text
PK = COUNTER#video-77
SK = WINDOW#2026-11-14#B07
~~~

all buckets may still share the same **logical partition key** and fail to achieve the intended physical write sharding. Balance **convenient total reads** against **write throughput dispersal**, accounting for DynamoDB adaptive capacity and partition placement.

Splitting **physical bucket keys** to spread writes typically forces total reads to execute multiple `GetItem`/`BatchGetItem` calls.

## 20. DynamoDB: Idempotency and Transaction Markers

If each event must count once, an architecture can use:

~~~text
Counter item:
  PK = COUNTER#video-77#B07

Event marker:
  PK = VIEW_EVENT#view-e1001
  metricId = video-77
  bucket = 07
~~~

An illustrative transaction:

~~~text
TransactWriteItems:
  1. Put event marker
     Condition: marker does not yet exist.

  2. Update counter item
     ADD value +1.
~~~

When both operations sit inside the same transaction per DynamoDB guarantees and the marker has a stable unique identity, retries of a recorded event are blocked from incrementing again.

Remaining considerations:

- **Transactions carry cost and limits on item count, size, regions, and contention** per current service documentation.
- One marker per view can create **massive data volume**.
- If markers expire via TTL too soon, replaying old events can re-increment.
- API idempotency tokens may have a **time window**; use durable logical markers if workflows/replays span longer.
- Across multiple regions, verify transaction/replication/merge contracts separately.

Deriving the bucket from `eventId` and storing that bucket inside the marker prevents retries or reconciliation from moving the event to another layout.

## 21. MongoDB: Splitting One Counter Document Into Multiple Documents

Single-document design:

~~~javascript
{
  _id: "video-77:views",
  value: 12000000
}
~~~

Application update:

~~~javascript
db.viewCounters.updateOne(
  { _id: "video-77:views" },
  { $inc: { value: 1 } }
);
~~~

MongoDB executes single-document updates atomically within supported bounds, yet that document/owner still becomes a contention point under heavy writes.

Bucketed design:

~~~javascript
{
  _id: "shop-a:video-77:2026-11-14:B07",
  tenantId: "shop-a",
  metricId: "video-77:views",
  window: "2026-11-14",
  bucket: 7,
  value: 15321
}
~~~

Increment one bucket:

~~~javascript
db.viewCounterBuckets.updateOne(
  { _id: "shop-a:video-77:2026-11-14:B07" },
  {
    $inc: { value: 1 },
    $setOnInsert: {
      tenantId: "shop-a",
      metricId: "video-77:views",
      window: "2026-11-14",
      bucket: 7
    }
  },
  { upsert: true }
);
~~~

Under concurrent upserts, design **unique identity/indexes** and handle duplicate-key retries appropriately for your sharding scope; do not assume every unique index behaves identically across sharded collections.

### Reading the Total With Aggregation

~~~javascript
db.viewCounterBuckets.aggregate([
  {
    $match: {
      tenantId: "shop-a",
      metricId: "video-77:views",
      window: "2026-11-14"
    }
  },
  {
    $group: {
      _id: null,
      total: { $sum: "$value" }
    }
  }
]);
~~~

In a sharded cluster, aggregation may **fan out and merge** across shards. Inspect query plans, indexes, bucket counts, and actual consistency/read concern. An aggregation spanning multiple reads is **not automatically an atomic snapshot of all buckets**.

**Important:** if the shard key is solely `metricId=video-77`, all buckets stay on one shard. Design the shard key/placement so `bucketId` or `bucketKey` genuinely distributes data while keeping individual updates targeted.

## 22. MongoDB: `$inc` Does Not Provide Idempotency

An increment request:

~~~text
updateOne({bucketId:7}, {$inc:{value:1}})
~~~

times out after committing. Retrying the exact same command increments again.

For exactness, write a **unique event marker** and increment the bucket inside a multi-document transaction where supported by the deployment:

~~~text
Transaction:
  Insert processedEvent(eventId, metricId, bucketId)
    -> succeeds only if eventId does not exist yet.

  Update counter bucket:
    $inc value +1.

Commit.
~~~

On duplicate insert, distinguish **replay with identical payload** from **`eventId` reuse with different content**. When a transaction's commit outcome is unknown, verify the marker/ID before sending a new effect.

Still, one transaction per view may be too costly at extreme load. You can substitute a **durable event log** and an idempotent batch aggregation pipeline; the right trade-off depends on required latency and precision.

## 23. Cassandra: Counter Columns and Bucketed Partitions

Cassandra provides a **`counter`** data type for increment/decrement operations under supported models.

Example counter table partitioned by metric, date, and bucket:

~~~sql
CREATE TABLE views_by_bucket (
    tenant_id text,
    metric_id text,
    window_date date,
    bucket_id int,
    value counter,
    PRIMARY KEY ((tenant_id, metric_id, window_date, bucket_id))
);
~~~

Increment:

~~~sql
UPDATE views_by_bucket
SET value = value + 1
WHERE tenant_id = 'shop-a'
  AND metric_id = 'video-77:views'
  AND window_date = '2026-11-14'
  AND bucket_id = 7;
~~~

Buckets with the full composite partition key can map across multiple token ranges per the cluster partitioner, enabling distributed updates.

### Limitations of Cassandra Counters

- Counter increments are **not idempotent** on retry after an UNKNOWN outcome; they can apply twice.
- Counter columns carry **schema and operation restrictions**; do not treat them like ordinary integer columns or mix arbitrarily with non-counter columns.
- TTL and certain update/transaction forms are unsupported unlike ordinary rows; design explicit window lifecycles rather than assuming counters expire via TTL.
- Consistency level and replica repair govern counter reads/writes, yet **`QUORUM` does not replace event deduplication**.
- A logical partition can still run hot if you partition only by `tenantId`/`metricId` and make every bucket a clustering row inside that single partition.

The schema above gives **each bucket a distinct logical partition key**. To query a daily total, the application must read multiple partitions and sum, or maintain a separate rollup table.

## 24. Cassandra: Never Use Counters as the Authority Against Overselling

Suppose stock has `available=3`. Two checkouts both try to buy 2 units:

~~~text
Checkout A reads total = 3.
Checkout B reads total = 3.

A decrements bucket A: -2.
B decrements bucket B: -2.

Resulting total = -1.
~~~

Every increment/decrement succeeded per counter mechanics, yet the business invariant **`available >= 0`** was broken.

You cannot enforce **`global sum >= 2`** via a counter update on an independent bucket and treat it as equivalent to a transaction.

Protections:

- An authoritative item/row for stock with conditional writes.
- Reservations/escrow from per-shard/per-region allocated quotas.
- Transactions/conditional protocols within engine-supported scope.
- An inventory ledger and reconciliation, not merely a read-model count.

**Sharded counters scale throughput for additive deltas**, not self-authorized consumption of scarce finite resources.

## 25. What Does "Counting Accurately" Mean?

Before choosing a database, define three levels:

### 25.1. Exact by Event Identity

Every valid event counts **exactly once** per its ID and business rules:

~~~text
eventId E1 received 3 times -> effect +1
eventId E2 received 1 time  -> effect +1
Required total increase = +2
~~~

Requires durable uniqueness/deduplication or an equivalent pipeline.

### 25.2. Exact at a Snapshot

When reading the total, all bucket values reflect a **consistent state at one logical point**. Requires snapshots/transactions or provable version/watermark mechanics.

### 25.3. Eventually Correct / Bounded Staleness

The application accepts temporary lag in the total, converging once ingestion/aggregation catches up—for example, UI view counts refreshing within a few seconds.

These three requirements are distinct:

- Deduplication prevents **doubling effects**.
- Snapshots provide **consistent point-in-time reads**.
- Staleness SLOs bound **visibility delay**.

A system can deduplicate accurately while total reads remain eventual; or sum an exact snapshot of ingested data while missing late-arriving events.

## 26. Reading All Buckets Does Not Automatically Form a Snapshot

Suppose two buckets A and B have a **quantity transfer** between them:

~~~text
Initially:
  A=10, B=0, total=10.

Total read:
  reads A=10.

Transfer:
  A=0, B=10.

Total read:
  reads B=10.

Summed result:
  10 + 10 = 20.
~~~

The true total was always 10 before and after the transfer, yet reading two buckets at two instants yielded 20.

This proves **reading each bucket accurately on its own does not make summing multiple buckets an atomic snapshot**.

For **non-negative monotonically increasing** counters, summing staggered bucket reads often falls between states within the read window under certain assumptions, yet still **does not prove it is an API-guaranteed point-in-time total**, especially under retries, lost writes, corrections, or replication lag.

If an exact-at-time total is required, use transactions/snapshots or verified checkpoints rather than merely issuing B separate GETs.

## 27. Increments, Decrements, Corrections, and Consistency

Not all counters are monotonically increasing.

Example:

~~~text
+1 on like
-1 on unlike
+1 on undo unlike
~~~

Each transition must remain valid:

~~~text
NOT_LIKED -> LIKED: +1
LIKED -> NOT_LIKED: -1

Replay LIKE when already LIKED: +0
Replay UNLIKE when already NOT_LIKED: +0
~~~

State transitions for **`(userId, objectId)`** can be guarded conditionally in one item/document, emitting a **delta event** to update counters.

If you blindly assume in-order arrival:

~~~text
UNLIKE before LIKE
replayed LIKE
~~~

the total drifts. You need relationship versions, event-ID dedup, and out-of-order handling.

A **counter read model** can lag briefly while the **source-of-truth relationship state** stays accurate; document eventual consistency explicitly if that is the design.

## 28. Event Ledgers and Materialized Counters

A solid architecture when auditability is required:

~~~mermaid
flowchart LR
    E["Event ingress"] --> L["Durable event ledger / log"]
    L --> D["Dedup / validate / partition"]
    D --> B0["Bucket 0"]
    D --> B1["Bucket 1"]
    D --> B2["Bucket 2"]
    D --> BN["Bucket N"]
    B0 --> AG["Rollup / total"]
    B1 --> AG
    B2 --> AG
    BN --> AG
    AG --> API["Read API"]
~~~

The **ledger** records meaningful business events:

~~~json
{
  "eventId": "view-e1001",
  "tenantId": "shop-a",
  "metricId": "video-77:views",
  "eventTime": "2026-11-14T09:10:00Z",
  "delta": 1,
  "schemaVersion": 1
}
~~~

**Bucket counters** act as a materialized view of the ledger, enabling fast writes and policy-governed total reads.

Pros:

- Provides a source for reconciliation when counters drift.
- Can rebuild by partition/window.
- Can add/change bucket counts across epochs.
- Can detect invalid events and backfill late events.

Trade-offs:

- Storage/throughput cost for the ledger.
- Must handle at-least-once delivery and checkpoints.
- The event log itself can hit a **hot partition** if partitioned poorly.
- Event retention and deletion policies must be explicitly designed.

## 29. At-Least-Once Delivery and Idempotent Effects

A message broker/worker can deliver an event multiple times:

~~~text
Event E1 -> Worker A.
Worker A updates bucket.
Worker A crashes before ACKing message.
Broker redelivers E1 -> Worker B.
~~~

If B blindly increments, E1 counts twice.

One pattern is an **inbox/event marker**:

~~~text
Atomic unit:
  if eventId not yet processed:
    write eventId marker
    apply +1
  if already processed:
    do not increment again
~~~

Critically, **writing the marker and applying the effect must share the same atomicity boundary or equivalent recovery**:

- Writing the marker then crashing before incrementing → dropped event.
- Incrementing then crashing before marking → double-counted event.

When two stores cannot share a transaction, use a **stateful/ledger workflow and reconciliation**. Never call a counter "exactly once" merely because a handler has:

~~~text
if (!seen(eventId)) {
  increment();
  markSeen();
}
~~~

Those three separate calls have both race and crash windows.

## 30. A Bucket Can Use Batch Deltas Instead of Per-Event Increments

At massive scale, even 64 buckets with one command per event can overload or blow the budget.

A worker can coalesce:

~~~text
In 1 second:
  Events E1..E400 on bucket 07

Write:
  increment bucket 07 by 400
~~~

Pros:

- Fewer write operations and network round-trips.
- Leverages batch pipelines and backpressure.

Trade-offs:

- Adds lag between event and counter.
- Crashing before flush loses an in-RAM-only batch.
- Retrying a batch after flush timeout can re-add 400.
- Batch events need stable checkpoints/`batchId`.

Good designs use **durable log offsets/transactional checkpoints** or **batch markers** to determine cleanly whether a batch was applied. If the broker partition/log lacks stable offsets, track event IDs and processing state.

## 31. `batchId` and Offsets Must Not Be Misused

Suppose a batch is:

~~~text
metricId = video-77:views
bucketId = 7
sourcePartition = p03
firstOffset = 900
lastOffset = 1299
delta = 400
batchId = "p03:900-1299:bucket07"
~~~

For safe retries, **`batchId`** must match on retry of the exact same batch and never collide with another batch.

You cannot simply store **`lastOffset=1299`** if two workers process out of order without clear rules:

- Who owns the source partition?
- Are offset gaps allowed?
- How is an event routed across buckets?
- Is the checkpoint committed **with the effect** or can they drift?
- During consumer rebalancing, can an old worker keep running?

On ownership changes, leases/fencing or conditional checkpoints stop stale workers from overwriting newer state.

## 32. Bucketing by Time Windows

A video can accumulate views for years. If only 64 eternal buckets exist:

~~~text
views:video-77:bucket:00..63
~~~

write heat stays spread, yet tracking daily/monthly history and retention is harder.

You can create **time buckets**:

~~~text
views:video-77:2026-11-14:bucket:00..63
views:video-77:2026-11-15:bucket:00..63
...
~~~

Daily total:

\[
C_{\mathrm{day}}=\sum_{b=0}^{B-1} C_{\mathrm{day},b}
\]

Multi-day total:

\[
C_{\mathrm{range}}=
\sum_{d\in\mathrm{days}}
\sum_{b=0}^{B_d-1} C_{d,b}
\]

Pros:

- Convenient time-range queries.
- Old windows can be closed for rollup.
- Window-based retention/deletion is easier to plan.
- B can be tuned per window/epoch.

Cons:

- A 90-day × 64-bucket query would touch 5,760 bucket values without rollups.
- Late events can update a window thought to be closed.
- Timezones and day boundaries must be standardized.

## 33. Event Time, Processing Time, and Late Events

A view event occurs:

~~~text
eventTime:      23:59:59 UTC on the 14th
processingTime: 00:00:05 UTC on the 15th
~~~

Bucketing by **processingTime** adds the event to the 15th. If business logic counts by **eventTime**, it belongs to the 14th.

Definitions:

- **Event time:** when the event actually happened at the data source.
- **Processing time:** when the system received/processed the event.
- **Watermark:** boundary estimating whether late data may still arrive, per stream-processing models.

To avoid misattributing days:

1. Define time semantics in the metric contract.
2. Standardize on UTC timestamps and handle untrusted client clocks.
3. Define how long windows stay open for late events.
4. Once a window is finalized, emit a **correction/new version** if valid late events arrive.
5. Ensure rollups and caches update idempotently.

**Never mix UTC days and local midnights** across workers; differing day boundaries can split the same event across two windows.

## 34. TTL, Historical Data, and Replayability

TTL can clean up temporary buckets:

~~~text
per-minute metrics kept 7 days
daily rollups kept 1 year
raw event ledger kept per business policy
~~~

However:

- TTL deleting a bucket **does not guarantee the daily rollup already captured all events**.
- TTL deleting dedup markers allows old replayed events to be recounted.
- A late event arriving for an expired window needs a policy: drop, write a correction, or store separately.
- Counter types and TTL support vary by engine; e.g., Cassandra counter columns cannot use TTL like ordinary columns.
- TTL in Redis/MongoDB/DynamoDB differs in deletion timing and mechanics; never treat an expiration deadline as instantaneous disappearance.

Safe rule: **confirm rollup/verification checkpoints completed before purging required sources**, keeping a buffer for late events and recovery.

## 35. Tiered Aggregation: Minute → Hour → Day → Lifetime

When reading a lifetime total across thousands of windows, summing every raw bucket directly is inefficient.

A rollup design:

~~~mermaid
flowchart TD
    E["View events"] --> M["Minute buckets × B"]
    M --> H["Hourly rollup"]
    H --> D["Daily rollup"]
    D --> L["Lifetime total"]
    M --> NOW["Current window delta"]
    L --> READ["Read API"]
    NOW --> READ
~~~

When UI needs the current total:

~~~text
completed daily/hourly totals
+ active minute/day deltas
= displayed lifetime count
~~~

The big pitfall is **double-counting already-rolled-up periods**:

~~~text
Minute M already rolled into hourly H.
If total read fetches both H and M
  -> M is counted twice.
~~~

Track:

- Rollup watermark/covered interval.
- Version/epoch and finalized status.
- Included source offsets/IDs.
- Rules preventing overlapping reads of covered intervals.
- Reconciliation against the ledger or source buckets.

Never blindly run every minute:

~~~text
hourly += sum(minuteBuckets)
~~~

without **idempotent rollup** semantics; job retries will add the same interval multiple times.

## 36. Idempotent Rollups: Replace Snapshot or Apply Once-Only Delta

Two conceptual approaches:

### Replace Period Total by Version

~~~text
hour:2026-11-14T09
  sourceRange: 09:00..09:59
  sourceVersion: 42
  value: 115000
~~~

If the job recomputes the same `sourceVersion`, it **replaces** the result rather than adding again.

### Apply Delta by Unique `batchId`

~~~text
batchId: minute:09:03:v3
delta: 4200
~~~

The rollup accepts the delta once if `batchId` has not been applied yet. Requires transactions/markers or equivalent idempotent semantics.

Updating a source from 4200 to 4210 due to a late event requires:

~~~text
Correction delta: +10
or replace with new snapshot version: 4210
~~~

You cannot replay the entire 4210 as a new additive delta onto a rollup that already holds 4200.

## 37. When Reading the Total Becomes the New Hot Key

After splitting writes into 64 buckets, the application might receive **100,000 reads/s** asking for the lifetime total. If every read fetches 64 buckets:

\[
100000 \times 64 =
6400000\ \text{bucket reads/s}
\]

This illustrative calculation highlights **read amplification**, before accounting for caches, batching, or engine execution specifics.

Options:

- **Cached total** refreshed periodically.
- **Materialized rollup** as the primary read path.
- **Short cache TTL** aligned with the staleness SLO.
- **Push/stream aggregate updates** for dashboards.
- **Read replicas** if engine-supported and freshness allows.
- **Throttling or coalescing** concurrent requests for the same total.

Do not merely turn a hot write key into a **hot aggregate read query**. Measure both paths after changes.

## 38. Cached Totals and Result Freshness

Example API response:

~~~json
{
  "videoId": "video-77",
  "viewCount": 12850000,
  "computedAt": "2026-11-14T09:10:00Z",
  "freshness": "eventual"
}
~~~

The aggregated value may trail newly ingested events by seconds. This is usually fine for view counts, provided it is explicit in the contract.

A stricter API might expose:

~~~text
GET /metrics/video-77/views?consistency=authoritative
~~~

but must never label responses **authoritative** if it actually just sums eventually consistent replicas without snapshots or verification.

Distinguish:

- **Event ingestion acknowledged**.
- **Bucket update applied**.
- **Rollup committed**.
- **Cached total refreshed**.
- **Response delivered**.

Each milestone carries different latency and guarantees.

## 39. Changing Bucket Count: Modulo Shift and Layout Epochs

Previously:

~~~text
epoch 1:
  B=8
  bucket=hash(eventId) mod 8
~~~

After load grows, you want:

~~~text
epoch 2:
  B=32
  bucket=hash(eventId) mod 32
~~~

For many events, **the new bucket differs from the old bucket**. If a request was processed under epoch 1 and retries under epoch 2, it may route to a different bucket where the old dedup marker is invisible.

The fix is not simply changing **`BUCKET_COUNT=32`** across every service and hoping it works.

A contract should look like:

~~~yaml
metricId: "video-77:views"
layouts:
  - epoch: 1
    bucketCount: 8
    state: "DRAINING"
  - epoch: 2
    bucketCount: 32
    state: "ACTIVE"
assignment:
  identity: "eventId"
  useLayoutRecordedAtIngestion: true
~~~

Without storing each event's epoch or enforcing a strict cutover rule, post-change retries can double-count.

## 40. Migrating from 8 to 32 Buckets

A deliberate strategy:

~~~mermaid
flowchart TD
    A["Epoch 1: 8 buckets"] --> B["Persist new layout/epoch"]
    B --> C["Set cutover barrier/ingestion assignment"]
    C --> D["New events use epoch 2: 32 buckets"]
    D --> E["Old/retried events keep recorded epoch"]
    E --> F["Read total across both epochs without double-counting copies"]
    F --> G["Drain, reconcile, finalize epoch 1"]
    G --> H["Rollup/archive and clean up safely"]
~~~

Key points:

1. Maintain one authoritative **epoch decision source**.
2. Stamp each event/`operationId` with a **stable epoch** at ingestion.
3. Old and new workers can coexist without changing routing for the same event.
4. Read paths know which epochs still contain valid effects.
5. If copying/backfilling old data into new buckets, never sum **both the copy and the source** as two independent effects.
6. Keep checkpoints/verification and a rollback plan if cutover fails.
7. Clean up the old epoch only after windows and replay policies close safely.

In systems with an event ledger, you can **rebuild the entire counter in the new layout** from events and cut over reads to the new version once verified, rather than mixing unguarded copies.

## 41. Never Dual-Write Blindly During Migration

A flawed tactic:

~~~text
Each new view event:
  increment epoch 1 bucket
  increment epoch 2 bucket

Read:
  sum all epoch 1 and epoch 2
~~~

Result: every event is counted twice.

If dual-write is used in migration, define **explicit rules for which source is read, which version is shadow, per-event checkpoints, and when read authority switches**.

Example:

~~~text
Epoch 1: authoritative until cutover
Epoch 2: shadow/backfill for verification

Before cutover:
  read only epoch 1

After cutover with trusted barrier:
  read only epoch 2
~~~

Without proving consistency of shadow state and in-flight writes, never cut over with a naive flag flip.

## 42. Multi-Part Counters and Fault Tolerance

With 64 buckets:

~~~text
Bucket 0..31: serving normally.
Bucket 32: replica unavailable.
Bucket 33..63: serving normally.
~~~

How should a total read behave?

| Policy | Outcome | When appropriate? |
|---|---|---|
| **Fail closed** | Return error/do not certify total | Exactness required, missing bucket unacceptable |
| **Partial total** | Return interim total + mark partial | Dashboards/analytics accepting declared incomplete data |
| **Last known bucket** | Use cached value + stale metadata | Eventual UI with freshness SLO |
| **Retry/fallback** | Read another replica per protocol | Valid fallback exists within deadline |
| **Ledger recomputation** | Recompute from event source | Recovery/reconciliation, may be slow |

**Never return an incomplete-bucket total labeled as exact.** A response might include:

~~~json
{
  "total": 12850000,
  "complete": false,
  "missingBuckets": 1,
  "asOf": "2026-11-14T09:10:00Z"
}
~~~

Labels and structure are illustrative; if you cannot determine exactly which buckets failed, never fabricate confidence.

## 43. Integer Type Limits on Counters

A counter can overflow a **32-bit signed integer**, or summing buckets can overflow the accumulator type.

Check:

- Storage engine integer width.
- SDK/driver and JSON serializer numeric types.
- JavaScript `Number` represents integers accurately only within `Number.MAX_SAFE_INTEGER`.
- Overflow while summing buckets before widening types.
- Whether negative values/corrections are allowed.
- Unit consistency: never mix views, cents, and milliseconds.

Java example:

~~~java
long total = 0L;
for (long bucketValue : bucketValues) {
    total = Math.addExact(total, bucketValue);
}
~~~

**`Math.addExact`** throws on `long` overflow instead of silently producing a wrong total. For values exceeding primitive bounds or requiring decimals, choose appropriate types such as **`BigInteger`/`BigDecimal`** matching the metric semantics.

For money metrics, never use unchecked floats and never skip ledgers/audits simply because `BigInteger` is used.

## 44. Hot Read Keys: Sometimes a Sharded Counter Is Unnecessary

Suppose a configuration key is read 50,000 times/second yet written only once a day:

~~~text
config:pricing-rules
  reads/s = 50,000
  writes/day = 1
~~~

Splitting it into 64 counters is **inappropriate**. Better approaches:

- Local/in-memory cache with version or TTL.
- CDN/edge cache if suitable.
- Read replicas or cache fan-out.
- Request coalescing for concurrent lookups.
- Push invalidation or event-based config updates.
- Grouping co-read fields cleanly.

**The solution depends on the hotspot type**: read-heavy, write-heavy, large key, lock contention, and cross-shard fan-out are distinct problems.

## 45. Read Amplification and Write Amplification

Splitting one counter into B buckets creates a trade-off:

~~~text
Before:
  Each event = 1 write to one hot key.
  Each total read = 1 read.

After:
  Each event = 1 write to one of B keys.
  Each total read = up to B reads/aggregation.
~~~

Adding dedup markers:

~~~text
Each event = counter effect + marker/ledger/checkpoint.
~~~

Adding rollups:

~~~text
Each event = bucket update,
periodic rollup/cache update,
occasional reconciliation.
~~~

Thus, counter splitting lowers **contention on each hot write key** while potentially raising total operations, bytes, metadata, or background jobs. Never compare **single-key QPS** alone while ignoring **total cost per accepted event**.

## 46. Shard-Aware Batching and Load Distribution

Suppose a worker buffers 1,000 events:

~~~text
Bucket 0: 120 events
Bucket 1: 145 events
Bucket 2: 110 events
...
Bucket 7: 125 events
~~~

Instead of 1,000 increments, the worker can send at most B bucket deltas in one batch **if** the event source is durably checkpointed, `batchId` effects are idempotent, and timeouts are safely handled.

However:

- Overly large batches create bottlenecks and risk greater loss if buffered only in RAM.
- Batches sent to one physical shard must stay within resource budgets.
- Bulk write APIs can return **partial success**, requiring per-item tracking.
- Writing event markers/dedup records can still consume substantial work.
- Batching must not violate latency SLOs for events needing immediate visibility.

Benchmarks must measure **ingestion-to-visibility latency**, not just bucket write throughput.

## 47. View Counting Differs from Rate Limiting

Rate limiting looks similar to a counter:

~~~text
user-1 API calls in current minute
~~~

Yet the goal is **rejecting immediately once over threshold**, not merely displaying a sum.

If each request picks a random bucket and checks only that bucket:

~~~text
Global limit: 100 requests/min.
10 buckets, each sees <= 100.
~~~

A client can far exceed the true limit.

Viable approaches:

- One authoritative atomic counter/token bucket per principal if load permits.
- Pre-allocating quota/escrow to workers and decrementing locally.
- Hierarchical rate limiting (local + global) with bounded overshoot.
- Sliding-window logs/counters or approximate enforcement per contract.

**An analytics sharded counter does not automatically serve as an exact distributed rate limiter.** Hard limits require proper consumption-rights allocation and coordination.

## 48. Escrow/Quota: Splitting Writes While Preserving Total Budget

Suppose 100 remaining tickets must be sold across four regions.

One strategy:

~~~text
Global stock authority allocates:
  Region A quota = 25
  Region B quota = 25
  Region C quota = 25
  Region D quota = 25

Total allocated quota = 100.
~~~

Each region may confirm seat holds only within its **remaining local quota**. When exhausted, it must request more from the authority—never borrow silently from another region's quota.

Invariant:

\[
\sum_{\mathrm{regions}}Q_{\mathrm{allocated}}
\leq \mathrm{AvailableGlobal}
\]

With well-designed escrow, write decisions distribute without allowing allocated rights to exceed real inventory.

Still, you need:

- Atomic quota transfers between regions.
- Protection against double allocation and retries.
- Proper leases/expiry/reclaim of unused quota.
- Reservation ledgers and reconciliation.
- Handling an offline region holding quota for too long.

**Never sum sharded counters and use the eventually consistent result as a condition to grant more quota concurrently.**

## 49. Not Every CRDT Counter Protects Invariants

**G-counters** and **PN-counters** converge under proper merges, ensuring independent increments/decrements are all captured.

Example:

~~~text
Region A adds +5.
Region B adds +7.
Merged state -> total +12.
~~~

Yet if simultaneously:

~~~text
Global stock = 10.
Region A subtracts 8.
Region B subtracts 8.
~~~

a convergent counter can yield `-6`. It faithfully recorded both actions, yet **the business invariant was violated**.

CRDTs fit metrics and mergeable relations; hard constraints like **non-negative inventory** require escrow, an authority, or another protocol.

## 50. Multi-Tenant Hot Keys and Resource Fairness

One large tenant can dominate throughput:

~~~text
shop-a views/s = 50,000
shop-b views/s = 500
shop-c views/s = 350
~~~

With a single global queue/worker pool, `shop-a` can delay `shop-b/c` even when tenants use separate bucket keys.

Design considerations:

- Include `tenantId` in partition keys for clear identity.
- Per-tenant quotas or weighted fair scheduling.
- Dedicated pools/shards/clusters for hot tenants if needed.
- Prevent two tenants from sharing a bucket key via key collisions.
- Authorize and validate `eventId`/`metricId`.
- Track latency and backlog dashboards by tenant tier without exposing PII.

**Spreading counter keys does not automatically guarantee ingestion pipeline fairness.** An upstream bottleneck (queue partition, worker pool, or broker) can still starve smaller tenants.

## 51. Preventing Counter-Key Load Abuse

If users can supply `metricId` or `eventId`, they may try to:

- Flood requests to a popular metric.
- Craft colliding IDs to pile load onto one bucket.
- Send duplicate `eventId`s to bloat the dedup store.
- Create millions of metric IDs to exhaust storage limits.
- Send negative/huge deltas to trigger integer overflow or break invariants.

Defenses:

1. Authenticate user/tenant and authorize metric writes.
2. Validate event type, delta bounds, payload size, and timestamps.
3. Use collision-resistant hashing for adversarial inputs if needed.
4. Rate limit by principal/tenant and enforce quotas.
5. Never let external clients dictate arbitrary `bucketId`s when that could force hot buckets.
6. Scope operation IDs and dedup policies appropriately.
7. Reject replayed events past business retention windows.

Never assume a large bucket count mitigates abuse on its own.

## 52. Before-and-After Performance Measurement Scenario

Suppose in a controlled test:

~~~text
Before:
  Single counter key
  20,000 increments/s
  p99 increment = 600 ms
  throttling = 12%

After:
  32 buckets
  20,000 increments/s
  p99 increment = 35 ms
  throttling = 0.3%
  total read aggregates 32 buckets
~~~

These figures are **illustrative assumptions**, not actual product benchmarks. Conclusions remain incomplete without measuring:

- Duplicate or dropped event rate.
- Lag from ingestion until total reads reflect the event.
- Cost per 1,000 accepted events.
- Total-read p99.
- Load distribution across physical partitions.
- Recovery time when a bucket/node fails.
- Accuracy of daily/lifetime rollups.

An optimization that lowers write p99 while corrupting the total count is **not an acceptable improvement** for high-reliability metrics.

## 53. Fault Injection: Failures to Deliberately Induce

| Scenario | Risk | Evidence to verify |
|---|---|---|
| Crash before increment | Dropped event without replay | Do ledger/checkpoints reprocess it? |
| Crash after increment before ACK | Double increment on retry | Do markers/`batchId` block duplicates? |
| Counter bucket timeout | Unclear whether increment succeeded | Are UNKNOWN outcomes verified? |
| Replica failover | Loss of ACKed writes under weak config | Durability/replication guarantees |
| Concurrent worker increments | Lost updates if GET+SET | Atomic increments/CAS |
| Event arrives one day late | Wrong time window | Event time/watermarks/corrections |
| Changing B from 8 to 32 | Retries shift buckets | Stable layout epochs |
| Rollup job runs twice | Double counting | Idempotent source range/version |
| One bucket unreadable | Incomplete total | Fail closed / marked partial |
| Dedup TTL expires too early | Replay recounts event | Retention/replay contract |
| One tenant spikes sharply | Other tenants starved | Fair scheduling/quotas |
| Total reads exceed budget | Read amplification/slow shard | Cache/rollup/fan-out SLO |

Run fault injection in authorized environments with test data and recovery plans. Never infer from one clean test run that all failure schedules are safe.

## 54. Reconciliation: How to Know the Counter Is Right

With an authoritative event ledger, a reconciliation job can:

~~~text
1. Select specific metric + window.
2. Read valid eventIds from the ledger.
3. Deduplicate per business definition.
4. Compute expected delta/total.
5. Read counter buckets and rollups.
6. Compare expected vs. observed.
7. On mismatch, identify missing/duplicate/replayed events.
8. Emit checkpointed, audited corrections/rebuilds.
~~~

A reconciliation report:

~~~json
{
  "tenantId": "shop-a",
  "metricId": "video-77:views",
  "window": "2026-11-14",
  "expectedFromLedger": 2084301,
  "observedFromBuckets": 2084303,
  "difference": 2,
  "status": "REQUIRES_INVESTIGATION"
}
~~~

Never blindly run:

~~~text
counter -= difference
~~~

before knowing whether the drift stems from **duplicated batches, late events, wrong windows, or stale reads**, because blind patching compounds errors.

A sound policy can **rebuild materialized counters** from the verified source and cut over by version instead of applying un-audited positive/negative patches.

## 55. Separate SLOs for Writes, Reads, and Correctness

| SLO/metric | Question |
|---|---|
| **Ingestion success rate** | What share of valid events are durably accepted? |
| **p99 increment latency** | How long does one bucket update take? |
| **Bucket throttling rate** | Is any bucket exceeding its resource budget? |
| **Max/mean bucket throughput ratio** | Is distribution skewed? |
| **Ingest-to-visible lag** | How long until an event appears in totals? |
| **p99 aggregate read latency** | Does reading B buckets/rollups meet UX? |
| **Rollup backlog/age** | How current are window aggregations? |
| **Duplicate suppressed count** | How many retries were blocked? |
| **Counter reconciliation drift** | How far do materialized totals differ from ledger? |
| **Missing/partial bucket reads** | Are incomplete results returned? |
| **Cost per accepted event** | Does throughput justify storage/ops overhead? |
| **Recovery time after failover** | How quickly does the pipeline reconverge? |

Never collapse requirements into a single word **"fast."** High traffic may demand 50,000 writes/s while UI refreshes every 5 seconds; conversely, an accounting system may accept slower ingestion in exchange for an exact, auditable ledger.

## 56. A Practical Design Workflow

~~~mermaid
flowchart TD
    A["Identify hot key and business semantics"] --> B{"Read-heavy or write-heavy?"}
    B -->|"Read-heavy"| C["Caching, read replicas, coalescing"]
    B -->|"Write-heavy, additive deltas"| D["Select bucket count and placement"]
    B -->|"Hard invariant"| E["CAS / authority / escrow / transaction"]
    D --> F["Stable eventId, hash, and layout epoch"]
    F --> G["Atomic bucket update + dedup/ledger"]
    G --> H["Read sum or cached/rollup total"]
    H --> I["Time windows, late events, retention"]
    I --> J["Benchmark skew, p99, cost, correctness"]
    J --> K["Fault injection, migration, reconciliation"]
    C --> K
    E --> K
~~~

Detailed steps:

1. **Define the metric and event unit**: view, click, like, request, money, stock, or quota.
2. **Measure the hotspot cause**: QPS/key, physical partition, read/write ratio, contention.
3. **Define required correctness**: exact per-event count, point-in-time snapshot, or eventual with freshness SLO.
4. **Identify the authority**: direct counter or event ledger/materialized view.
5. **Design the bucket key** including tenant, metric, window, bucket, and epoch.
6. **Size bucket count from peak rates and measurements** instead of picking a trendy constant.
7. **Verify physical distribution**: do bucket IDs actually map to multiple partitions/nodes?
8. **Choose assignment**: random, `stableHash(eventId)`, worker, or region per semantics.
9. **Design idempotency**: markers/transactions, durable log offsets, or reconciliation.
10. **Design the read path**: direct sum, cached total, hierarchical rollup, or snapshots where needed.
11. **Design lifecycle**: TTL, time windows, late events, and backfill.
12. **Prepare for changing B**: layout epochs, cutover, shadow/dual-read if needed, and double-count prevention.
13. **Test failures**: post-commit timeouts, event replay, unavailable buckets, migrations, stale caches.
14. **Monitor correctness + performance**: not only throughput, but also total drift.

## 57. Common Pitfalls

| Pitfall | Why it is wrong | Correct understanding |
|---|---|---|
| "Adding nodes automatically splits hot keys" | One key still maps to one logical partition | Split effects/keys or change the data model |
| "A tiny document cannot run hot" | Heat depends on rate/contention | Measure per-key QPS and latency |
| "Creating 64 buckets splits across 64 physical shards" | Placement/hashing may co-locate them | Check partition keys and routing |
| "Redis keys sharing a hash tag distribute" | Same tag maps to the same slot | Use distinct tags when writes must spread |
| "`Hash(eventId)` prevents duplicates on its own" | Retries hitting the same bucket still increment | Dedup/transactions/ledger |
| "Atomic `INCRBY` means exactly-once" | Repeated sends increment repeatedly | Stable operation ID and effect record |
| "Redis Lua scripts auto-rollback on error" | Runtime errors leave prior writes intact | Pre-checks, protocols, reconciliation |
| "`QUORUM` solves idempotency" | Quorum does not track event intent | Markers/ledger/checkpoints |
| "Cassandra counters support TTL like normal rows" | Counters have operation restrictions | Separate lifecycle/rollup design |
| "B DynamoDB buckets sharing a PK stay balanced" | The physical partition can still overheat | Pick genuinely distributed write-sharding keys |
| "Summing N buckets is always an atomic snapshot" | Reads occur at different instants | Snapshots/rollup versions where needed |
| "Total distinct users = sum of per-bucket distincts" | Users can appear in multiple buckets | Set union/mergeable sketches or global dedup |
| "CRDT counters enforce `stock >= 0`" | Concurrent decrements can go negative | Escrow/quotas/CAS |
| "Changing B=8 to B=32 is just editing a constant" | Retried events shift buckets and duplicate | Epochs and migration protocols |
| "Dual-write two layouts then sum both" | Events are double-counted | Clear shadow/read authority/cutover |
| "Running `rollup += snapshot` is safe" | Retrying the rollup double-counts | Versioned replace or batch dedup |
| "Bucket TTL implies data reached rollups" | Rollups may lag behind | Checkpoints and retention buffers |
| "With one failed bucket, total is still exact" | Part of the data is missing | Fail closed or mark partial |
| "Views behave like likes" | Likes require relationship uniqueness | State transitions and event deltas |
| "Read-heavy hot keys need sharded counters" | Splitting worsens read amplification | Caching/replicas/coalescing |
| "On reconciliation drift, just add the diff" | Could be staleness or late events | Diagnose drift source before patching |
| "Fast counters mean a correct system" | Drift/double counts can hide silently | Correctness metrics + fault tests |

## 58. Practice Exercises

### Exercise 1 — Find the Source of Heat

A 16-node cluster sends 95% of increments to a single key. Explain why adding nodes is insufficient and what must be measured at the key, partition, node, and API levels before changing the schema.

### Exercise 2 — Choose Bucket Count

Peak is 60,000 increments/s, with a target of at most 1,200/s per bucket per internal benchmarks. Compute the minimum bucket count under uniform distribution and propose headroom; list three reasons this calculation is not a real-world guarantee.

### Exercise 3 — Random vs. Stable Hash

Event `E100` is sent three times due to worker timeouts. Compare picking a random bucket vs. `stableHash(eventId) mod B`. Explain why both still need deduplication if each event must count exactly once.

### Exercise 4 — Physical Placement

64 bucket records for the same video are sharded by `videoId`. Why does a hot partition persist? Design a key with a bucket component to spread load, and describe the trade-off for total-read queries.

### Exercise 5 — Redis Cluster Hash Tags

Compare two patterns:

~~~text
views:{video-77}:B00, views:{video-77}:B01
views:{video-77:B00}:value, views:{video-77:B01}:value
~~~

Which forces the same slot, and which can spread across slots? What must you inspect to verify keys actually reside on different nodes?

### Exercise 6 — Redis Lua Dedup

Write an illustrative script performing **`SADD eventId`** and **`INCRBY bucket`** in the same slot. Identify at least three limitations across failover, memory, TTL, and runtime errors that keep this from guaranteeing durable cluster-wide exactly-once.

### Exercise 7 — DynamoDB Write Sharding

Design 32 counter items for `video-77`. Outline `UpdateItem` incrementing one bucket, then design the `BatchGet`/`GetItem` path to sum the total and explain the impact if one bucket read fails.

### Exercise 8 — DynamoDB Transaction Markers

Two requests with the same `eventId` arrive concurrently. Propose `TransactWriteItems` combining a conditional `Put` event marker and `Update` bucket `ADD 1`. Analyze marker TTL, transaction limits, and retry timeouts.

### Exercise 9 — MongoDB Buckets

Write `updateOne` with `$inc` and `upsert` for a bucket document. Write a `$match` + `$group` aggregation to compute the total. Explain why sharding solely by `metricId` can still bottleneck.

### Exercise 10 — MongoDB and Event Dedup

A post-commit retry runs `$inc` again. Design a unique event marker and transaction paired with the bucket update, then identify the throughput/cost drawbacks if every view requires a multi-document transaction.

### Exercise 11 — Cassandra Counters

Create a counter table keyed by `metricId`, `windowDate`, `bucketId` and use `UPDATE value=value+1`. Explain why retried Cassandra counter updates risk double-counting and why TTL cannot be applied like on ordinary columns.

### Exercise 12 — Counters vs. Inventory

Two checkouts both see `stock=3` and try to buy 2. Let them decrement two independent buckets. What is the final sum? Design an authoritative source or escrow quotas to prevent overselling.

### Exercise 13 — Addition and Distinct Counts

Bucket A has users `{U1, U2}`, and Bucket B has `{U2, U3}`. Compute per-bucket totals and system-wide unique users. Explain how sets/sketches must be merged instead of summing per-bucket distinct counts.

### Exercise 14 — Snapshots

Two buckets start at `A=10, B=0`. A transfer moves 10 from A to B between two reads. Construct an execution history where a total read returns 20 even though the true total was always 10. Propose how to obtain a snapshot or use finalized rollups.

### Exercise 15 — Batch Event Processing

A worker receives 400 events for one bucket, writes `+400`, and crashes before checkpointing. Identify the double-count risk and design `batchId`/transactional checkpoints or ledger rebuilds.

### Exercise 16 — Time Windows

A view event occurs at 23:59:59 UTC but is processed after midnight. Contrast event-time vs. processing-time bucketing, late events, and corrections after a rollup is finalized.

### Exercise 17 — Rollups

Design minute buckets, hourly rollups, and daily totals. An hourly job retries twice; how do you avoid adding the same minute source range twice?

### Exercise 18 — Scaling from 8 to 32 Buckets

Event `E100` was processed under epoch 1 (`B=8`) and retries after epoch 2 (`B=32`) activates. Design metadata/`operationId` so the retry does not apply a second effect in the new bucket.

### Exercise 19 — Dual-Write Migration

During cutover, each event is written concurrently to both 8-bucket and 32-bucket layouts. Why is summing both layouts wrong? Design shadow layouts, verification, and pre/post-cutover read authority.

### Exercise 20 — Hot Read Path

64 buckets handle 20,000 increments/s, yet the total API is called 100,000 times/s. Estimate bucket reads/s without caching, then design a cached total/rollup with a 5-second freshness SLO.

### Exercise 21 — Rate Limiting

Global API limit is 100 requests/minute. Each request maps randomly to one of 10 buckets and checks only that bucket. Why does this fail to enforce the hard limit? Propose quota allocation/token-bucket authority.

### Exercise 22 — Tenant Fairness

One large tenant generates 90% of events on a shared worker pool. Propose fairness, quotas, isolated queues/pools, and metrics that avoid cardinality explosion or leaking tenant details.

### Exercise 23 — Partial Responses

One of 32 buckets is unreadable. Design API responses for both an eventual dashboard and an exact API, specifying when partial totals are permitted vs. when errors are mandatory.

### Exercise 24 — Reconciliation

The ledger shows expected count `10,005`, while the bucket sum is only `10,003`. Outline a plan to diagnose missing events, late events, stale reads, and duplicate corrections, then choose an audited rebuild/correction method.

### Exercise 25 — Fault Injection

Design tests deliberately triggering: crash after increment before ACK, failover, premature dedup TTL expiration, event replay, bucket-count migration, and rollup retry. For each fault, state the expected invariant, verification evidence, and recovery step.

### Exercise 26 — Before/After Benchmark

Compare a single counter against 16/32/64 buckets under identical workload. Design a benchmark covering p95/p99, throttling, bucket skew, physical partition distribution, aggregate read cost, freshness, and reconciliation drift.

### Exercise 27 — Full System Design

A social network must display view counts for 10 million videos, with some videos hitting 80,000 view events/s; most API calls only need counts updated within 3 seconds, yet the system must support event reconciliation. Propose:

1. Event source and logical `eventId`.
2. Hash/assignment and bucket counts backed by peak/benchmarks.
3. Shard key/physical placement.
4. Batching + idempotency mechanics.
5. Minute/hour/day/lifetime aggregation.
6. Redis/DynamoDB/MongoDB/Cassandra or a suitable hybrid architecture.
7. Read caching and freshness contract.
8. Changing B when a video spikes virally.
9. Fault injection, metrics, and reconciliation.

Never answer "just add Redis `INCR`" or "just add nodes" while ignoring **accuracy, duplicate writes, and data ownership**.

---

**Conclusion:** A **hot key** does not need to store many bytes; receiving too many reads/writes suffices to make it a bottleneck. For **counters with additive deltas**, splitting one logical key into **multiple buckets** spreads write load, yet only succeeds when **shard/partition placement actually distributes**. Each bucket requires atomic updates, while the whole system needs **event identity, idempotency, time windows, layout epochs, rollups, and reconciliation** for reliable results across retries, failovers, and bucket-count changes. Reading a multi-part total incurs **fan-out cost and snapshot limits**, often warranting cached totals or materialized rollups. For **hard invariants** such as non-negative stock, hard quotas, or unique seat ownership, never replace authoritative checks with an eventual sum; use **authoritative conditional writes, escrow/quotas, or transactions**. Good design not only spreads load across keys, but also proves **each effect applies the exact right number of times, what a sum means at read time, and how the system recovers and reconciles on failure**.
