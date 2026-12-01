# Hotspots Caused by a Single Key, a Data Group, or a Time Range

## 1. A Multi-Node NoSQL Cluster Can Still Bottleneck at One Point

A ticketing platform places data across 12 shards. On a normal day, the system handles about 20,000 requests per second. When tickets go on sale for a concert, 100,000 people repeatedly check **the same event** and race to buy **the same group of seats**.

Charts show:

~~~text
Shard A:  1,800 ops/s, p99 = 20 ms
Shard B:  2,100 ops/s, p99 = 24 ms
Shard C:  1,900 ops/s, p99 = 22 ms
Shard D: 48,000 ops/s, p99 = 2,300 ms, many timeouts
Shard E..L: plenty of spare resources
~~~

Strangely, **the overall cluster still has free CPU, RAM, and disk space**. Adding more nodes or increasing the replication factor will not necessarily relieve Shard D. The root cause may be:

- A **single hot key**: everyone reads/updates the object `EVENT#E01` or `COUNTER#VIEW#E01`.
- A **hot data group**: all activity for tenant `T17` or catalog `EVENT#E01` concentrates on one partition/shard.
- A **hot time range**: all newly created transactions have the latest timestamps and therefore land in the tail range of an index, shard, or time bucket.

These three patterns have different causes, symptoms, and remedies. They can also occur simultaneously.

This lesson belongs to the **Database NoSQL** module, chapter **Rebalancing and Hotspots**, focusing on distinguishing **hot key**, **hot group/partition**, and **hot time range**, observing them in production, adjusting the data model, and avoiding breaking business invariants while spreading load.

### What Will You Learn?

1. Identify hotspot levels: request key, logical partition, physical shard, index, cache, and network.
2. Explain why uniform hashing by *key count* does not guarantee uniformity by *traffic*.
3. Diagnose using QPS, bytes, CPU/I/O, queues, p99, throttling, and replication lag.
4. Distinguish remedies for **a single key** from remedies for **a group of keys** and **a monotonically increasing time range**.
5. Apply sharded counters, write bucketing, caching, coalescing, queues, rate limiting, isolated placement, resharding, and read models.
6. Analyze consistency, uniqueness, ordering, and transaction limits when splitting a hotspot across multiple locations.
7. Relate concepts to DynamoDB, Cassandra/ScyllaDB, MongoDB, Redis Cluster, and Elasticsearch/OpenSearch.
8. Design load tests and fault injection to verify the effectiveness of changes.

## 2. What Is a Hotspot? Do Not Confuse High Data Volume With High Load

A *hotspot* is a location receiving workload exceeding its serving capacity while resources elsewhere remain underutilized.

That location can be:

- An item/document/key.
- A logical partition.
- A partition key or token range.
- A shard/tablet/chunk.
- A primary shard of a search index.
- A Redis hash slot.
- A leader/coordinator.
- A queue, CPU core, disk, or network link.

### 2.1. Size Hotspot

~~~text
Shard A: 100 GB
Shard B: 110 GB
Shard C: 900 GB
~~~

C may be nearing disk capacity, making compaction, backup, recovery, and resharding difficult. Yet if it is barely accessed, this is **storage skew**, not necessarily a throughput hotspot.

### 2.2. Operation-Count Hotspot

~~~text
Shard A: 2,000 ops/s
Shard B: 2,100 ops/s
Shard C: 40,000 ops/s
~~~

C can saturate CPU, queues, or request limits even when storing little data.

### 2.3. Byte-Volume and Operation-Cost Hotspot

Two shards both receive 10,000 writes/s, yet:

~~~text
Shard A: each write is about 1 KB.
Shard B: each write is about 200 KB.
~~~

B has much higher write bandwidth and storage churn. Counting raw requests alone gives an incomplete picture.

### 2.4. A Single Operation Can Be Unusually Expensive

Examples:

- Updating a small counter: few bytes, yet massive contention.
- Scanning a 10-million-row partition: low QPS, yet huge read amplification.
- Writing a document with many secondary indexes: high write amplification.
- Querying with sort/aggregate: heavy CPU/RAM consumption on the coordinator.

**Heat depends on the actual cost of operations**, not just request count.

## 3. Three Primary Sources

| Hotspot source | Co-located unit | Typical symptom | Why it is hard to split |
|---|---|---|---|
| **Single key** | Same business key/primary key | One item receives most GET/UPDATE traffic | Hashing the same key always yields the same target; atomic ops require coordination |
| **Data group** | Same tenant, course, category, partition, or slot | Many keys sharing one logical partition/owner | Low-cardinality shard key or oversized group load |
| **Time range** | Ascending key, latest timestamp, active time bucket | New writes concentrate in the tail range | Range locality funnels all new mutations into the same segment |

An example combining all three:

~~~text
Campaign TENANT#T17 / EVENT#E01 (hot group)
    |
    +--> COUNTER#E01 (single hot key)
    |
    +--> ORDERS#2026-11-14#CURRENT (hot time bucket)
~~~

You cannot solve all of them merely by adding an index or a hash function.

## 4. Hotspot Caused by a Single Key

### 4.1. Global Counter Example

~~~json
{
  "id": "VIEW_COUNT#EVENT#E01",
  "count": 5982741
}
~~~

Each view sends:

~~~text
INCREMENT VIEW_COUNT#EVENT#E01 BY 1
~~~

At 50,000 views/second, every mutation targets the same key. Hashing places that key into **one logical placement**; increasing the total shard count does not automatically multiply one key into 50,000 independent owners.

### 4.2. Read-Hot Key

A popular post may receive hundreds of thousands of GETs/second yet few UPDATEs. For suitable data, caching and request coalescing can reduce reads hitting the source.

### 4.3. Write-Hot Key

A continuously updated item:

~~~text
UPDATE stock SET quantity=quantity-1
WHERE productId=P101
~~~

If all updates must preserve atomicity on the same stock count, they need some **ordering/decision point**. Splitting the item into 16 counters and summing them can increase throughput, yet does not automatically prevent overselling.

### 4.4. Read Hotspots and Write Hotspots Differ

| Aspect | Read-hot key | Write-hot key |
|---|---|---|
| Common bottleneck | QPS, network, cache misses | Atomic update contention, throughput, replication |
| Viable offloading | Cache, CDN, coalescing, replica reads when allowed | Batching, sharded counters, event append, queues, partitioned ownership |
| Trade-offs | Stale data, invalidation | Ordering, uniqueness, exactness, reconciliation |
| Key question | How stale can reads be? | Which operations strictly require the same atomic decision? |

### 4.5. Hashing Cannot Split One Key

Suppose:

\[
\text{shard}(K)=H(K)\bmod16.
\]

For $K=\texttt{VIEW\_COUNT\#E01}$, the result is always identical. Hashing only makes **different keys** appear evenly distributed; it does not split traffic for **the same key**.

To distribute load, you must **change the data unit or the access pattern**, not just the shard count.

## 5. A Single Hot Key Can Emerge from Seemingly Independent Operations

### 5.1. Shared Metadata Record

An application writes many distinct events, yet every writer updates:

~~~text
TENANT#T17#LAST_UPDATED_AT
~~~

Events spread across many shards, yet this metadata record receives one UPDATE per event, creating a secondary hotspot.

### 5.2. Global Clock or Sequence

A counter issuing sequential IDs:

~~~text
GLOBAL_ORDER_SEQUENCE = GLOBAL_ORDER_SEQUENCE + 1
~~~

Every new order contends on the same item. Even if order data is hashed by `orderId`, **the sequence generator** remains the bottleneck.

Depending on uniqueness and ordering requirements, you can use distributed IDs, sequence range allocation, or a dedicated coordinator.

### 5.3. Materialized Aggregate

~~~text
Course C101 -> totalEnrolled += 1
~~~

Enrollment writes are well distributed, yet the materialized count for one key still concentrates load. This is write amplification turning a distributed set of operations into a single hotspot.

### 5.4. Global Lock

A distributed lock key shared across all tenants:

~~~text
LOCK#IMPORT
~~~

can serialize too much otherwise independent work. Often a lock scoped by tenant or resource suffices, provided the split tasks truly share no invariant.

### 5.5. A Single Leader Receiving All Requests

Even across different storage shards, the application might route all mutations through one coordinator, one queue consumer, or one gateway instance. Then the hotspot lives in the **routing/application layer**, not the shard key.

## 6. Hotspot Caused by a Data Group

### 6.1. Sharding by `tenantId`

~~~text
shardKey = tenantId
~~~

Suppose:

~~~text
Tenant T01: 100 requests/s
Tenant T02: 120 requests/s
Tenant T17: 45,000 requests/s
Tenant T18: 90 requests/s
~~~

T17 dominates the load. Evenly hashing tenant names does not split T17; all keys within that tenant may be assigned to the same logical partition or physical placement depending on the model.

### 6.2. Low-Distinction Key Groups

For example, a shard key or index partition key:

~~~text
status = PENDING | PAID | FAILED
~~~

If 90% of items have `status=PENDING`, all PENDING activity can concentrate on one or a few keys/partitions/slots. This is the **low-cardinality partition key** phenomenon.

### 6.3. Courses, Campaigns, and Projects

A typical course has 500 learners, while a famous course has 5 million learners. If enrollment data is co-located by `courseId`, the famous course can become a massive, hot partition.

### 6.4. A Hot Group Can Contain Many Keys

~~~text
TENANT#T17#USER#U001
TENANT#T17#USER#U002
TENANT#T17#USER#U003
...
~~~

Each individual key sees only 5 QPS, yet millions of keys belonging to T17 can overload one shard if the shard key is solely `tenantId`.

Unlike a single hot key, **a group can be split by a subkey** if queries and invariants allow.

### 6.5. Hot Group Caused by Custom Routing

In a search engine or Redis Cluster, custom routing/hash tags intentionally co-locate all documents/keys of a tenant into the same shard/slot to reduce fan-out or support multi-key operations.

Co-location makes certain operations faster and easier to make atomic, yet can turn an entire giant tenant's workload into a hotspot.

## 7. Hotspot Caused by a Time Range

### 7.1. Continuously Ascending Range Keys

Suppose shards are split by timestamp:

~~~text
Shard A: [2026-11-01, 2026-11-07)
Shard B: [2026-11-07, 2026-11-14)
Shard C: [2026-11-14, +inf)
~~~

All new events on November 14 go to Shard C. As time advances, the hotspot moves along **the newest range**.

This is commonly called a **hot tail**, **moving hotspot**, or **monotonic-key hotspot**.

### 7.2. Auto-Increment ID

A shard key shaped like:

~~~text
ORDER#000001
ORDER#000002
ORDER#000003
...
~~~

when range-sharded by `orderId`, pushes new orders into the last range. Switching the ID from numeric to string does not fix it automatically if string ordering still grows in the same direction.

### 7.3. All Writes Landing in One Time Bucket

~~~text
PK = EVENT#2026-11-14
SK = 09:15:00.000#EVT1
SK = 09:15:00.001#EVT2
...
~~~

If there is only one partition key for the current day, 1 million events/second hit a single logical partition. Daily bucketing is better than dumping all time into one key, yet **the current day can still be too hot**.

### 7.4. Secondary Indexes Also Have a Hot Tail

A base table distributed by `userId` may be fine, while an index on monotonically increasing `createdAt` can concentrate writes into the index's newest range.

Evaluating primary data while ignoring secondary indexes leads to the false conclusion: "The shard key is evenly distributed—why are we still throttling?"

### 7.5. "Latest" Queries Add More Heat

Hot time ranges are not caused by writes alone. Dashboards frequently run:

~~~text
ORDER BY createdAt DESC LIMIT 100
~~~

Every reader hits the newest range, while historical ranges are rarely read. A **read-hot tail combined with a write-hot tail** can emerge.

### 7.6. Late-Arriving Events

An event occurs at 08:00 but arrives at 12:00. Routing by `eventTime` writes to an older bucket; routing by `ingestionTime` writes to the current bucket.

Choosing event time vs. ingest time affects:

- Distribution.
- Retention.
- Range queries.
- Replay/reconciliation.
- Ability to close/compact old buckets.

Never let two producers use different rules for the same table.

## 8. Hotspots Can Emerge in Secondary Layers

A NoSQL write request rarely stops at a single item:

~~~mermaid
flowchart TD
    A["Write event"] --> B["Base table"]
    B --> C["Secondary index"]
    B --> D["Counter/aggregate"]
    B --> E["CDC / Outbox"]
    E --> F["Search projection"]
    E --> G["Cache invalidation"]
~~~

Hotspot forms:

| Layer | Hotspot | Symptom |
|---|---|---|
| Base table | One PK/partition | Throttling, CAS contention, high p99 |
| Secondary index | Status `PENDING` or latest timestamp | Index write lag, query p99 |
| Counter/materialized view | One aggregate record | Update contention |
| CDC/outbox | One event stream partition | Consumer lag, delayed projections |
| Search | One primary shard | Indexing queue, refresh pressure |
| Cache | One popular key or slot | CPU/network saturation on cache node |
| Application | One coordinator or lock | Thread pool/queue wait |

**Fixing a hotspot in the base table can simply shift the bottleneck to an index, stream, or cache.** Trace and measure across the entire write path.

## 9. Analyzing Load Distribution Instead of Looking Only at Total QPS

### 9.1. Averages Easily Hide Skew

A 10-shard cluster receiving 100,000 ops/second averages 10,000 ops/second/shard. Yet:

~~~text
Shard 1..9: ~5,000 ops/s each.
Shard 10:   55,000 ops/s.
~~~

That is a hotspot even though the average appears within each node's capacity.

### 9.2. Load Share on the Hottest Shard

A custom analytical metric:

\[
\text{MaxShardShare}
=\frac{\max_i Q_i}{\sum_i Q_i}.
\]

With total Q at 100,000 ops/second and the hottest shard at 55,000:

\[
\text{MaxShardShare}=55\%.
\]

If all 10 shards were completely uniform, each would be around 10%. A large discrepancy signals a need to investigate the cause.

### 9.3. Skew Ratio

~~~text
SkewRatio = maxShardLoad / averageShardLoad
~~~

In the example:

\[
55{,}000 / 10{,}000 = 5.5.
\]

The hottest shard bears 5.5 times the average load.

**Note:** These are custom analytical metrics, not mandatory standard names in any NoSQL engine. If shards have different capacities, normalize load against each shard's actual capacity.

### 9.4. Top-Key Share

For key K:

\[
\text{TopKeyShare}
=\frac{\text{request rate of K}}
{\text{group-wide request rate}}.
\]

If one key contributes 80% of writes to a partition, sharding by another user field may help little; you must address K or the structures depending on K.

### 9.5. Separate Reads, Writes, and Scans

Do not mix disparate costs into a single **ops/s** number:

~~~text
GET small item:         1 operation.
UPDATE with 3 indexes:  1 logical operation + write amplification.
SCAN million rows:      1 API request, huge resource cost.
~~~

Track read/write counts, bytes, returned rows, storage I/O, index/compaction work, and queue length separately.

## 10. Metrics to Measure at Each Level

| Level | Useful metrics | Signal |
|---|---|---|
| Key/partition | Read/write QPS, bytes, throttled requests, top keys | One key dominates |
| Shard | CPU, disk IOPS, network, queue, p95/p99 | One shard diverges from peers |
| Router | Targeted vs. scatter-gather, redirects, stale mappings | Queries hit too many shards |
| Database | Timeouts, conflicts, lock/CAS retries | Contention rising |
| Index | Write backlog, search/index latency, segment/refresh | Hot secondary index |
| Stream/CDC | Consumer lag, oldest pending age | Downstream falling behind |
| Cache | Key miss rate, hit rate, evictions, hot slots | Cache node overloaded |
| Application | Pool saturation, request coalescing, retry count | Upstream bottleneck |

### 10.1. Per-Shard p99

If the cluster-wide p99 is 100 ms while tenant T17 experiences 3 seconds p99, a system-wide dashboard understates the impact. Break down by shard, tenant class, Region, and operation.

### 10.2. Do Not Attach PII to Metric Labels

Emails, usernames, raw tenant tokens, or `requestId` can be both sensitive and high-cardinality.

You can use hashed/anonymized top-N hot keys in diagnostic systems with proper access controls and retention limits. Never write raw secrets into logs/traces.

### 10.3. Measure Latency at Both Source and Client

The database may see UPDATE complete in 30 ms while the client sees 2 seconds due to connection pools, gateways, retries, or network issues. A DB-only metric misses the full journey.

### 10.4. Does Adding Replicas Help?

For read workloads where consistency allows, adding read replicas can distribute read load. For single-key writes needing one authoritative owner, adding replicas can **increase replication overhead** rather than multiplying write throughput.

## 11. Diagnostic Workflow Before Making Changes

### Step 1 — Classify the Incident

Observe:

~~~text
Mostly reads or writes?
One item or many items?
One tenant/category or all tenants?
Only the current hour or all time ranges?
Throttling from base table, index, cache, or consumer?
~~~

### Step 2 — Confirm the Distribution

Gather QPS, bytes, p99, and throttling by shard/partition. Identify top keys, top tenants, and time buckets.

### Step 3 — Correlate Queries and Data Model

Inspect:

- Current partition/shard key.
- Secondary index keys.
- Operations updating aggregates/counters.
- Queries lacking sufficient routing keys.
- Operations involving locks or cross-item transactions.

### Step 4 — Distinguish the Root Cause

If **one key** dominates load: reduce touches to that key or change the storage structure.

If **one group** dominates load: split into sub-buckets, isolate the tenant, or change placement.

If **the newest range** receives all writes: apply hashing/striping within the time range, change the partition scheme, or separate hot/cold tiers.

### Step 5 — Identify Invariants Before Changing Anything

Answer:

~~~text
Can counters lag by a few seconds?
Can inventory ever go negative?
Must usernames be unique across the whole tenant?
Do events require total ordering?
Must a user immediately read back what they just wrote?
~~~

Skipping these questions allows a latency fix to corrupt business correctness.

### Step 6 — Benchmark and Select a Solution

Measure before and after under the same workload, including peak and failure cases. Measure not just average throughput, but also p99, error rate, consistency, and resource consumption.

## 12. Mitigating Read Hotspots: Caching, Replicas, and Request Coalescing

### 12.1. Caching Infrequently Changing Data

If 100,000 users view the same concert description:

~~~text
GET /events/E01
~~~

instead of sending every GET to the database, use:

~~~text
Clients
   |
   v
CDN / Edge cache
   |
   v
Application cache
   |
   v
NoSQL source
~~~

A high cache hit ratio cuts read QPS hitting the hot source key.

### 12.2. Freshness Trade-Offs

Ticket prices, remaining seats, or event cancellation status can change. Define:

- Allowed TTL or `max-age`.
- Cache invalidation on source changes.
- Version/ETag if available.
- Whether `stale-while-revalidate` is acceptable.
- Which endpoints must read from the authoritative source.

For instance, the **event description** can be stale for a few seconds, whereas remaining sellable seats at checkout should not be decided from an eventual cache.

### 12.3. Cache Stampede

A hot key's TTL expires. Thousands of requests miss the cache concurrently:

~~~text
t0: Cache E01 expired.
t1: 10,000 requests -> miss.
t2: 10,000 requests -> source GET E01.
~~~

The hotspot snaps back to the source right when the cache expires.

### 12.4. Request Coalescing / Single-Flight

Requests for the same key within a short window share **one source fetch**, then share the result:

~~~text
10,000 requests miss E01
          |
          v
Single-flight E01
          |
          v
1 source GET
          |
          v
10,000 responses
~~~

In-process single-flight only coalesces requests within that single application instance. With 100 instances, 100 concurrent source GETs can still occur; account for the scope of caching/coalescing.

### 12.5. TTL Jitter

If 100,000 keys expire at the exact same instant, the source can suffer a massive wave of misses. Adding bounded random jitter to TTLs desynchronizes refreshes.

Do not apply jitter to arbitrarily extend validity of security tokens or revoked permissions.

### 12.6. Read Replicas

For data whose contract permits reading from lagging replicas, distributing reads across read replicas reduces read load. However, queries requiring **read-your-writes**, auth state, or freshly committed data may need a stronger read path.

### 12.7. Negative Caching

If thousands of bots repeatedly probe a nonexistent key, briefly caching `NOT_FOUND` reduces load. However, if the key is later created, negative caching can hide the new record from users. Proper invalidation or short TTLs are required.

## 13. Mitigating Write Hotspots: Controlled Batching and Aggregation

### 13.1. Not Every Event Must Update the Counter Immediately

For example, 100,000 page views/second where the dashboard only needs an approximate total every few seconds.

Instead of:

~~~text
100,000 INCREMENT requests per second to one item.
~~~

the application can aggregate:

~~~text
Events -> 100 workers
Each worker accumulates in bounded memory
Every 1 second flush one delta to the source
~~~

Each worker sends one delta instead of thousands of updates, reducing write QPS to the hot item.

### 13.2. Do Not Ignore Durability

Accumulating in RAM and losing state on process crash drops counts. If the count matters, use:

- A durable queue/log.
- Checkpoints.
- Event ID deduplication.
- At-least-once processing with idempotent aggregation.
- A counter system with well-defined semantics.

### 13.3. Avoid Double Counting on Flush Retries

~~~text
Worker sends delta +500.
Database commits +500.
ACK is lost.
Worker retries delta +500.
~~~

Without idempotency, the count increases by 1,000 instead of 500.

A design can store **per-worker `lastCommittedSequence`** or use an event ledger so each delta applies once under the contract. Transactions/conditional writes must guard both sequence and value together within what storage supports.

### 13.4. Batching Reduces Operations, Not All Contention

If every worker still updates **the same item**, flushing deltas lowers contention frequency, yet that single item still has a write capacity ceiling.

To scale throughput past a single-key bottleneck, you may need **sharded counters or a changed aggregate unit**.

### 13.5. Per-Key Queueing

A queue partitioned by business key can serialize mutations for the same key:

~~~text
orderId -> queue partition -> single consumer per partition
~~~

This eliminates races and wasted concurrency, yet can create a **hot consumer partition**. If business invariants mandate total ordering for a key, that key's throughput remains bounded by that serialization point.

## 14. Sharded Counters: Splitting One Logical Value Into Multiple Physical Parts

### 14.1. Structure

Replace:

~~~text
COUNTER#E01 -> 5000000
~~~

with:

~~~text
COUNTER#E01#BUCKET#00 -> 312450
COUNTER#E01#BUCKET#01 -> 309811
COUNTER#E01#BUCKET#02 -> 314108
...
COUNTER#E01#BUCKET#15 -> 311600
~~~

Logical total:

\[
C(E01)=\sum_{b=0}^{15} C(E01,b).
\]

### 14.2. Choosing a Bucket on Write

An event has a stable `eventId`. Compute:

\[
b=H(\text{eventId})\bmod16.
\]

Distinct events spread across buckets. Retrying the same `eventId` selects **the same bucket**, yet that alone **does not prevent duplicate increments**.

### 14.3. Strengths

- Reduces contention on a single item.
- Increases parallel write capability when buckets are distributed appropriately.
- Allows adjusting bucket counts with a versioning/migration process.

### 14.4. Read Trade-Offs

To obtain an exact sum at a logical point in time, you must read all buckets with appropriate consistency/snapshot semantics.

If you read:

~~~text
Bucket 0 at t1.
Bucket 1 at t2.
...
Bucket 15 at t16.
~~~

while writes are ongoing, the result is not automatically **an atomic snapshot**.

For view counts, an approximate total may be acceptable. For money/inventory, you cannot assume a business rule is satisfied merely because an eventually consistent sum of counter buckets looks positive.

### 14.5. Do Not Increase Bucket Counts Arbitrarily

More buckets:

- Reduce write contention.
- Increase reads needed to compute the total.
- Increase metadata/storage overhead.
- Complicate rebuild/reconciliation.

Benchmark bucket counts against peak writes and aggregate read frequency.

### 14.6. Ensuring Idempotency

If the count must be exact, each event must be added only once under an idempotency contract:

~~~text
Event E1001 -> bucket 7.
Apply E1001 if no processed marker or sequence exists yet.
Atomically update bucket 7 along with the marker if supported.
~~~

If the marker and update live in two independent stores, atomicity is not automatic. You need an outbox/ledger, a CRDT with appropriate semantics, or reconciliation.

### 14.7. A Sharded Counter Is Not a Vault

An available balance that must never go negative requires strict enforcement on debit. Splitting an account balance into 32 buckets and letting multiple Regions debit concurrently can produce a negative balance or approve two over-limit spends.

You can allocate **escrow quotas** per bucket with guarded limits, or use an authoritative ledger/transaction. Never use approximate sharded counters for monetary decisions.

## 15. Spreading a Hot Group With Composite Partition Keys

### 15.1. From Single Tenant to Tenant + User

Before:

~~~text
PK = TENANT#T17
SK = USER#U101
SK = USER#U102
...
~~~

When T17 grows huge, all users can pack into a single logical partition.

After:

~~~text
PK = TENANT#T17#USER#U101
PK = TENANT#T17#USER#U102
...
~~~

Independent users can be distributed more evenly, depending on the engine's placement algorithm.

### 15.2. Trade-Off

Fetching data for **one user** is easier to route. However, "get all users of T17" can become a large fan-out.

To serve a tenant-wide dashboard, build a query table/materialized view/analytics projection per tenant instead of scanning every user on the interactive request path.

### 15.3. Bucketing by Subkey

For a group with millions of events:

~~~text
PK = TENANT#T17#BUCKET#00
PK = TENANT#T17#BUCKET#01
...
PK = TENANT#T17#BUCKET#31
~~~

The bucket can be derived from `eventId`, `userId`, or a subkey.

**Derive from `userId`** if you need to co-locate one user's events in a single bucket.

**Derive from `eventId`** if you prioritize distributing independent writes; however, events for the same user may span multiple buckets.

This shows that sharing a tenant prefix says nothing by itself about locality.

### 15.4. Deterministic Routing

If the same entity must be read/written from a single exact bucket, use a deterministic function:

~~~text
bucket = hash(tenantId, userId) mod 32
~~~

All services/workers must use the same encoding, hash algorithm, and bucket count/version.

If writes pick a random bucket while reads query only the bucket computed from `userId`, data will "disappear" from queries.

### 15.5. Query Fan-Out

To retrieve all events for a tenant in a day across 32 buckets:

~~~text
READ bucket 00..31
MERGE / SORT / AGGREGATE
~~~

Measure subquery count, network bytes, tail latency, and partial-result behavior.

### 15.6. Uniqueness Across Buckets

If two requests create `username=alice` and pick different buckets based on random `eventId`, **per-bucket local unique indexes/conditional writes do not protect tenant-wide uniqueness**.

Typical solutions:

- A unique claim key deterministically routed by `(tenantId, usernameCanonical)`.
- Conditional create or transaction at the authoritative location.
- Keep profile data distributed while keeping the uniqueness claim singular.

Never trade away integrity for write distribution.

## 16. Hot Group: Isolate the Tenant or Split the Group?

### 16.1. Isolating a Large Tenant

If T17 has hundreds of users yet huge overall traffic, directory-based routing can place T17 onto dedicated shard/node capacity.

~~~text
Tenant T17     -> Dedicated Shard D
Other tenants  -> Shared Shards A/B/C
~~~

Benefits:

- Reduces impact on smaller tenants.
- Simplifies tracking per-tenant capacity/cost.
- Can satisfy isolation/residency requirements.

### 16.2. Simply Moving the Hotspot May Not Solve It

If tenant T17 demands 100,000 writes/s while Shard D handles only 30,000 writes/s, isolation merely separates the overload from the rest.

You must **partition data within the tenant itself**, throttle, batch, or optimize the workload.

### 16.3. Virtual Buckets or Subshards

A hybrid approach:

~~~text
Tenant T17 -> 64 logical buckets

Buckets 00..15 -> Shard D
Buckets 16..31 -> Shard E
Buckets 32..47 -> Shard F
Buckets 48..63 -> Shard G
~~~

The directory can reassign buckets during load balancing without changing the key-to-bucket hash.

### 16.4. Lifecycle of a Small Tenant Growing Large

Initially T17 is small, then becomes a major customer. A system needs a workflow:

1. Detect growth.
2. Choose split/isolated placement strategy.
3. Copy snapshot and replay mutations.
4. Switch ownership with epoch/fencing.
5. Refresh route caches.
6. Reconcile and clean up safely.

Updating a directory row does not automatically move the underlying data.

## 17. Hot Time Range: Bucketing Combined With Hashing

### 17.1. Single-Level Time Bucket

Example:

~~~text
PK = EVENT#DAY#2026-11-14
SK = TIMESTAMP#eventId
~~~

Helpful for daily reads, yet all of today's writes hit one PK.

### 17.2. Time Bucket + Hash Bucket

Change to:

~~~text
PK = EVENT#DAY#2026-11-14#B00
PK = EVENT#DAY#2026-11-14#B01
...
PK = EVENT#DAY#2026-11-14#B31
SK = TIMESTAMP#eventId
~~~

With a stable `eventId`:

\[
b=H(\text{eventId})\bmod32.
\]

Today's writes spread across 32 logical buckets instead of one.

### 17.3. Reading an Entire Day

A query fetching all events on November 14 needs:

~~~text
Query B00..B31
Merge by (timestamp, eventId)
Apply page limit
~~~

You cannot simply apply `LIMIT 100` per bucket and concatenate arbitrarily if the API demands **the global latest 100**. You must merge using a shared comparator.

### 17.4. Reading One Device for One Day

If the primary query is `(deviceId, day)`, you can choose:

~~~text
PK = DEVICE#D17#DAY#2026-11-14
SK = timestamp#eventId
~~~

Different `deviceId` values spread out. However, a single device generating 80% of all events can still form a hot partition; in that case, add extra bucketing per device/time segment.

### 17.5. Choosing the Time Bucket Size

One day, one hour, or five minutes?

| Bucket | Pros | Cons |
|---|---|---|
Day | Fewer partitions, easy daily queries | Day can grow too large/hot |
Hour | Smaller partition size and shorter heat window | Daily query reads 24 buckets per entity |
5 minutes | Finer time dispersion/retention | Many partitions; long queries fan out widely |

In practice, partition count is multiplied by hash buckets/devices. Choose based on throughput, partition size, and query shape.

### 17.6. Late-Arriving Events and Retention

If events route by `eventTime`, late events can target an old time bucket. If that bucket is closed or moved to cold storage, define a policy:

- Allow reopen/backfill.
- Route the event to a correction stream.
- Keep a grace window.
- Reject overly stale events with an explicit reason.

Do not rely on automatic TTL/retention that silently drops late events when business completeness is required.

### 17.7. Indexes Can Still Run Hot

The base table distributes by `(day, bucket)`, yet a GSI using partition key `day=2026-11-14` still concentrates writes. Design indexes for the workload too, not only the base table.

## 18. Hash-Based vs. Range-Based: Preserving Locality Where Needed

### 18.1. Hashed Key

Hashing a sequential key like `orderId` spreads new orders across partitions while keeping point lookups by `orderId` targeted.

In return, a query:

~~~text
WHERE orderId BETWEEN 1000 AND 2000
~~~

loses `orderId` locality and requires fan-out.

### 18.2. Range Key

Range sharding preserves locality for `orderId`/timestamp range queries. However, a current tail receiving most writes can overheat.

### 18.3. Hybrid

One approach:

~~~text
Route by (day, hash(deviceId) mod B).
Within partition sort by occurredAt.
~~~

Thus:

- Hashing/bucketing distributes writes.
- Local time ordering supports intra-partition range queries.
- Global time scans require multiple subqueries.

### 18.4. Not All Systems Expose Physical Placement Control

In managed databases, the application chooses the partition key but cannot choose which node stores each bucket. Real behavior also depends on per-partition limits, adaptive capacity, indexing, replication, and engine partition splitting.

Even a sound logical model must be benchmarked on the actual product and deployment topology.

## 19. Hotspots and Backpressure: Preventing Cascading Failures

### 19.1. Overload Cascade

~~~text
Hot partition slows down
      |
      v
Application requests wait
      |
      v
Connection pool fills up
      |
      v
Client timeouts and retries
      |
      v
Hot partition receives even more load
~~~

This is an amplification loop. One hotspot can take down multiple endpoints if they share thread/connection pools.

### 19.2. Per-Key / Per-Tenant Rate Limiting

You can enforce quotas:

~~~text
tenant T17: max X requests/s per contract.
event E01: max Y check requests/s.
~~~

Rate limiting caps how much a tenant/hot key affects neighbors, though rejected requests must still be tracked in operational SLIs per contract.

### 19.3. Backpressure

Instead of accepting unbounded load:

- Use bounded-capacity queues.
- Slow down producers when consumers lag.
- Return 429/503 per contract with appropriate `Retry-After`.
- Cap concurrency for hot keys.
- Prioritize critical requests.

### 19.4. Retries With Jitter

If 10,000 clients all retry after exactly 100 ms, load spikes repeat rhythmically. Exponential backoff with jitter spreads retries out.

Business conflicts such as an already-claimed username **should not be retried indefinitely**. Only transient errors deserve bounded retry policies.

### 19.5. Bulkheads

Isolate resources across activities:

~~~text
Checkout pool
Search pool
Analytics pool
~~~

A hot analytics query must not exhaust the checkout connection pool.

### 19.6. Load Shedding Is Not Data Optimization

Load shedding keeps the system controlled under overload; it does not balance the shard key distribution. Once the peak passes, fix the underlying structure/operation cost if hotspots recur.

## 20. DynamoDB: Hot Partition Keys, Hot Items, and Secondary Indexes

### 20.1. Partition Key Governs Distribution

DynamoDB is a managed service: the application defines the partition key and optional sort key; the service manages physical partitions. Do not compute `hash(PK) mod nodeCount` to route manually.

Example:

~~~text
Table: EventCounters
PK = EVENT#E01
views = 9,000,000
~~~

If every view updates the same PK, this is a **hot item**. Service adaptive capacity and partition splitting/rebalancing have limits and must not be assumed to split a single item into unlimited independent write targets.

### 20.2. Sharded Counters

Design:

~~~text
PK = EVENT#E01#COUNT#00
PK = EVENT#E01#COUNT#01
...
PK = EVENT#E01#COUNT#31
~~~

Each event picks a bucket from `eventId`; updates across distinct items spread out better.

To compute the total, read all buckets and sum. Reading across multiple items does not automatically provide an atomic point-in-time snapshot. If exactness is required, handle duplicates/retries.

### 20.3. Low-Cardinality GSI

A GSI:

~~~text
GSI_PK = status
GSI_SK = createdAt
~~~

If most new jobs have `status=PENDING`, thousands of writes can concentrate onto a single logical GSI partition key.

An alternative design:

~~~text
GSI_PK = STATUS#PENDING#B00
GSI_PK = STATUS#PENDING#B01
...
GSI_PK = STATUS#PENDING#B31
GSI_SK = createdAt#jobId
~~~

Workers querying `PENDING` must fan out across 32 buckets and merge. Also, pending state updates propagate asynchronously to the GSI, as GSIs do not support strongly consistent reads.

**Warning:** Do not use an eventually consistent GSI to grant exclusive job processing if two workers could see the same job; use conditional updates/claims on the authoritative base item.

### 20.4. Single-Value Hot Key

If PK holds only one value for all rows:

~~~text
PK = GLOBAL
SK = EVENT#...
~~~

varying SK alone does not spread a single logical item collection across multiple partition keys. You must add entropy to PK aligned with access patterns, not merely add a sort key.

### 20.5. Classify Throttling

DynamoDB throttling can relate to:

- Hot keys or hot GSI keys.
- Configured capacity/quotas.
- Item sizes and access patterns.
- Specific tables or regions hitting peaks.
- Transaction retries and contention.

Do not blame every throttle on one hot key. Inspect metrics, request-level throttle reasons, and hot-key diagnostics provided by the service.

### 20.6. Exact Quotas

If the business rule is "only 100 coupons may be redeemed," a 32-item sharded counter incremented independently **does not guarantee the sum stays at or below 100**. You need quota reservation/escrow, conditional claims, or transactions matching the invariant.

## 21. Cassandra/ScyllaDB: Hot Partitions and Wide Partitions

### 21.1. Partition Key Hashes to a Token

In Cassandra/ScyllaDB systems, the logical partition key passes through the partitioner for token placement. A fixed partition key maps to one token and is stored by the corresponding replica set per configuration.

Example:

~~~sql
CREATE TABLE activity_by_course (
    course_id text,
    occurred_at timestamp,
    event_id uuid,
    learner_id text,
    action text,
    PRIMARY KEY ((course_id), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id ASC
);
~~~

If course `C101` is hugely popular, the `course_id=C101` partition can become massive and hot.

### 21.2. Adding a Day Bucket to the Partition Key

~~~sql
CREATE TABLE activity_by_course_day (
    course_id text,
    activity_day date,
    occurred_at timestamp,
    event_id uuid,
    learner_id text,
    action text,
    PRIMARY KEY (
        (course_id, activity_day),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id ASC
);
~~~

Partitioning by `(course_id, activity_day)` splits data across days and prevents one partition from growing forever.

**However:** If C101 generates 500,000 events/second today, today's partition for C101 is still extremely hot.

### 21.3. Adding a Write Bucket

~~~sql
CREATE TABLE activity_by_course_day_bucket (
    course_id text,
    activity_day date,
    bucket smallint,
    occurred_at timestamp,
    event_id uuid,
    learner_id text,
    action text,
    PRIMARY KEY (
        (course_id, activity_day, bucket),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id ASC
);
~~~

The application router chooses the bucket deterministically from `eventId`. Full-day queries must query multiple partitions and merge.

### 21.4. Clustering Keys Do Not Split Physical Load

If the partition key is `(course_id, activity_day)`, adding clustering column `eventId` **does not split the partition across multiple tokens**. This is a common misconception.

### 21.5. Large Partitions and Tombstones

Overly large partitions can cause:

- I/O-heavy single-partition reads.
- Heavy compaction and repair.
- CPU-heavy tombstone scans.
- Long data streaming times during recovery.

Do not aim for a single fixed partition size across all deployments; measure against real data, engine version, and current operational guidance.

### 21.6. Materialized Counts

If every enrollment writes both to an event bucket and updates a total-learners row for course C101, that total row remains hot. Separate analytics/eventual aggregates or use an appropriate counter design.

### 21.7. LWT Does Not Replace Sharding

Lightweight transactions (`IF NOT EXISTS`) are useful for a unique claim decision, yet add consensus coordination and do not distribute a heavily contended business key.

Do not use a plain `INSERT` as a create-if-absent check in Cassandra expecting a duplicate-key error like MongoDB.

## 22. MongoDB: Single Hot Document, Shard Key, and Hot Range

### 22.1. Hashed Shard Key

In a properly configured MongoDB sharded cluster, you can use a hashed shard key:

~~~javascript
sh.shardCollection(
  "academy.learners",
  { learnerId: "hashed" }
);
~~~

A sequential `learnerId` can be distributed better across hash ranges than sharding in raw ascending order.

### 22.2. A Single Hot Document Is Still One Point

~~~javascript
db.events.updateOne(
  { _id: "E01" },
  { $inc: { viewCount: 1 } }
);
~~~

If tens of thousands of writers update document `E01` concurrently, hashing `_id` still does not turn one document into many documents.

Mitigations include:

- Caching / coalescing reads.
- Writing view events into a distributed collection.
- Aggregating asynchronously.
- Using sharded counters if freshness and exactness permit.

### 22.3. Ranged Shard Key and Ascending Keys

~~~javascript
sh.shardCollection(
  "academy.orders",
  { createdAt: 1 }
);
~~~

This illustrates the concept of a ranged shard key, not a recommended default shard key. When every new order has an ascending `createdAt`, writes risk piling onto the newest range/chunk.

Real shard-key choices also depend on index support, cardinality, uniqueness, shard-key selection criteria, and MongoDB's balancer/chunk-splitting mechanics.

### 22.4. Secondary Indexes Can Be Another Bottleneck

A collection sharded by `learnerId` but queried/written by `createdAt` can still hit index costs, hot pages, or query fan-out. Measure both index operations and data locality.

### 22.5. Jumbo Chunks or Hard-to-Split Ranges

If a data range concentrates on one shard due to key skew or insufficient shard-key granularity, chunk splitting/moving may not relieve the hotspot as expected. Inspect balancer status, chunk/range sizes, and sharding limits of your MongoDB version.

### 22.6. Unique Indexes Across Shards

MongoDB enforces specific rules for unique indexes on sharded collections tied to the shard key and supported index shapes. Never assume a per-shard unique email index enforces cluster-wide uniqueness on its own.

Changing a shard key to relieve a hotspot requires checking all existing unique constraints.

### 22.7. Do Not Bypass MongoDB Routing

In a sharded cluster, `mongos` and MongoDB-managed metadata handle routing. Do not compute `Java hashCode mod shardCount` to hit physical shards directly and bypass that mechanism.

## 23. Redis Cluster: Hot Slots and Hot Keys

### 23.1. Slot Mapping

Redis Cluster distributes keys across **16,384 hash slots**, then assigns slots to nodes.

~~~text
Redis key -> hash slot -> node
~~~

A single hot key cannot be split merely by migrating its slot to another node. Migration may shield neighbors, yet the key's load remains intact.

### 23.2. Hash Tags Can Cause Hot Slots

~~~text
user:{T17}:profile
user:{T17}:settings
user:{T17}:events
user:{T17}:sessions
~~~

Keys sharing hash tag `T17` route to the same slot per Redis Cluster rules.

That helps multi-key commands/scripts, yet an extremely hot T17 will concentrate on a single slot/node.

### 23.3. Avoid Unnecessary Grouping

If each user's data is independent, instead of tagging by tenant, scope hash tags per user or resource:

~~~text
user:{T17:U101}:profile
user:{T17:U101}:settings
user:{T17:U102}:profile
~~~

Each user's key group shares a slot while different users distribute across slots. Choose the exact scope needing atomic multi-key operations—never group wider than required.

### 23.4. Counter Shards

~~~text
views:E01:00 -> 120
views:E01:01 -> 133
views:E01:02 -> 115
~~~

If counter keys are designed to hash across slots, writes spread out. However:

- Summing requires multiple reads.
- Atomic scripts across keys in **different slots** are not supported as standard single-slot multi-key atomic ops.
- Failover/replication/persistence affect durability.

This pattern suits eventual counts, not authoritative balances or inventory.

### 23.5. Read Hotspot on the Cache

Moving a hot key from the database into Redis relieves the DB yet can saturate one Redis node's CPU or network.

For static or slowly changing data, consider local in-process caches, CDNs, or a cache hierarchy so Redis does not become the new hotspot. Clear invalidation/TTL policies are essential.

### 23.6. `MOVED` and `ASK`

In Redis Cluster, cluster-aware clients handle slot mappings and resharding redirects. Hard-pinning a key to an old node causes errors once a slot migrates.

## 24. Elasticsearch/OpenSearch: Hot Shards in Indexing and Search

### 24.1. Document Routing

A search index distributes documents across primary shards by routing key/ID and may also maintain replica shards.

If custom routing puts all documents of tenant T17 onto one primary shard:

~~~text
_routing = T17
~~~

a hot tenant can overload indexing/search on that shard while other shards sit idle.

### 24.2. Search Can Scatter–Gather

A query without a routing constraint can run across many shards. When queries hit a hot index/range, p99 is governed by the slow shard.

If queries only target T17 and custom routing fits, supplying routing reduces fan-out; yet it simultaneously risks packing all of T17 onto one primary shard.

### 24.3. Single Write Index in Time Series

In data streams/time-series indices, new writes generally hit the **current write index/backing index**. Rollover segments data across its lifecycle, yet does not automatically ensure peak writes spread evenly across the primary shards of the current index.

### 24.4. Hot Shards from the Indexing Pipeline

Beyond document routing, consider:

- Segment creation/merging.
- Refresh pressure.
- Bulk indexing queues.
- Translog/storage I/O.
- Mapping/indexing cost.

A shard holding roughly equal data to peers can still run hot if it receives most writes or expensive queries.

### 24.5. Do Not Overuse Primary Shards

Increasing shard counts can help in some cases, yet increases:

- Metadata, file handles, and heap overhead.
- Query fan-out.
- Recovery and coordination cost.

Balance shard size, indexing distribution, search fan-out, and hardware. Never pick a universal "standard shard count" for every index.

### 24.6. Search Is Not the Authority for Uniqueness

Search-before-insert by email suffers from refresh lag and races. Even when search shards are evenly balanced, unique claims must be enforced at an authoritative source.

## 25. Hot Consumer Partitions and Event-Stream Bottlenecks

### 25.1. Keyed Event Streams

An event log partitioned by `courseId`:

~~~text
partition = hash(courseId) mod N
~~~

If most events belong to course `C101`, one stream partition/consumer becomes a hotspot.

### 25.2. Does Splitting the Key Break Ordering?

If you split course C101 into 16 sub-partitions, events for the same course process in parallel yet lose simple total ordering across the course.

If lifecycle operations:

~~~text
CREATE course
UPDATE course
DELETE course
~~~

must apply in order, you may need one metadata stream alongside independent sub-entity streams.

### 25.3. Splitting Events by Sub-Entity

One option:

~~~text
courseId + learnerId -> stream partition
~~~

Each learner's actions stay ordered per learner while different learners process in parallel.

In return, course-level aggregation must merge and track watermarks/lag separately.

### 25.4. Consumer Lag Is Not Always the Database's Fault

The NoSQL source may write fast while a slow consumer partition delays search indexes, analytics, or cache projections by hours. When fixing hotspots, measure **end-to-end visibility lag** rather than only source write latency.

## 26. Hotspots Across Regions and Replicas

### 26.1. Global Read Hotspot

A globally popular product can be cached at edge/CDN locations to reduce network distance and source read load.

If data changes frequently, design per-Region invalidation/freshness contracts.

### 26.2. Write Hotspots Do Not Disappear With Active-Active

If two Regions concurrently update the same stock counter or claim the same username, eventual replication creates conflicts. Accepting writes in multiple Regions does not mean each Region can independently allocate the same scarce resource without coordination.

### 26.3. Pre-Allocated Quotas

For example, 100 tickets allocated:

~~~text
Region A: quota 60.
Region B: quota 40.
~~~

Each Region sells only within its granted quota. If allocations are atomically guarded without double allocation, Regions can sell in parallel within local limits.

However, you must handle:

- Rebalancing quota when one Region sells out while another has tickets left.
- Safe quota revocation/transfer.
- Failover and outstanding reservations.
- Ambiguous payment outcomes.

This is the **escrow/allocated capacity** pattern, not arbitrarily splitting a global counter and decrementing locally.

### 26.4. Home Region for a Key

Another approach routes all sensitive mutations for a business key to a single home Region/leader. This protects a single decision point, at the cost of cross-Region latency and availability impact when the home Region is unreachable.

## 27. When Must You Reshard or Migrate?

### 27.1. Moving a Shard Does Not Equal Splitting a Hot Key

Moving a hot tenant to a healthy node reduces contention with other tenants. Yet if a single item needs 100,000 atomic writes/second, relocating it does not give it infinite throughput.

### 27.2. Choosing the Target

Example:

~~~text
Old schema:
  PK = COURSE#C101

New schema:
  PK = COURSE#C101#DAY#2026-11-14#B05
~~~

Determine:

- Will all historical data migrate or only new data?
- How long will old and new readers coexist?
- Which single source of truth governs during cutover?
- How are DELETEs and late updates handled?
- Are any uniqueness rules or counters being semantically split?

### 27.3. Snapshot and Change Log

A live-write migration can follow:

~~~text
1. Capture snapshot watermark.
2. Copy historical data to the new schema.
3. Replay mutations after the watermark.
4. Reconcile keys, versions, and tombstones.
5. Cut over router using a placement epoch.
6. Prevent old writers from continuing to commit.
7. Monitor and clean up after a safe window.
~~~

### 27.4. Dual Writes Are Not Automatically Atomic

If the application PUTs to two separate tables/buckets, one write can succeed while the other fails.

During migration, use idempotency, checkpoints, reconciliation, and an authoritative write rule. Never call two separate PUTs a distributed transaction.

### 27.5. Stale Routers

~~~text
Router X uses epoch 41: T17 -> Shard A.
Directory epoch 42: T17 -> Shard B.
~~~

Shard A must reject stale writes or use guarded forwarding/redirection—never accept mutations creating split owners after cutover.

### 27.6. Tombstones and Resurrected Data

If a record was deleted at the source while an old copy existed at the destination, replaying without versions/tombstones can resurrect it.

Retain deletion metadata long enough and use versions/generations so stale events never win during schema migration.

## 28. Java Example: Partitioning Events by Day and Hash Bucket

### 28.1. Goal

Design an activity table for a hugely popular event:

~~~text
courseId = C101
activityDay = 2026-11-14 (UTC)
eventId = EVT-1001
occurredAt = 2026-11-14T09:15:00Z
~~~

To avoid a single partition for all C101 events in a day, create 32 logical buckets:

~~~text
PK = COURSE#C101#DAY#2026-11-14#BUCKET#00..31
SK = TIME#2026-11-14T09:15:00Z#EVT#EVT-1001
~~~

### 28.2. Deterministic Bucket Selection Function

The following Java snippet illustrates logical routing via `String.hashCode`. This is **not** a physical sharding algorithm managed by a NoSQL engine:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;

public final class ActivityBucketRouter {
    private final int bucketCount;

    public ActivityBucketRouter(int bucketCount) {
        if (bucketCount <= 0) {
            throw new IllegalArgumentException("bucketCount must be positive");
        }
        this.bucketCount = bucketCount;
    }

    public int bucketOf(String eventId) {
        // Stable in Java as long as the input string does not change.
        // If multiple languages route together, standardize hash
        // and encoding at the protocol level.
        return Math.floorMod(eventId.hashCode(), bucketCount);
    }

    public String partitionKey(
            String courseId,
            Instant occurredAt,
            String eventId
    ) {
        LocalDate utcDay = occurredAt
                .atZone(ZoneOffset.UTC)
                .toLocalDate();
        int bucket = bucketOf(eventId);

        return "COURSE#" + courseId
                + "#DAY#" + utcDay
                + "#BUCKET#" + String.format("%02d", bucket);
    }

    public String sortKey(
            Instant occurredAt,
            String eventId
    ) {
        return "TIME#"
                + DateTimeFormatter.ISO_INSTANT.format(occurredAt)
                + "#EVT#" + eventId;
    }
}
~~~

**Conditions for use:**

1. `eventId` must remain stable across retries.
2. Define clear delimiter/escaping rules if `courseId`/`eventId` can contain separator characters.
3. Every writer must use the same UTC day and timestamp formatting rules.
4. Never silently change `bucketCount` from 32 to 64 over existing data.
5. `String.hashCode` is an accessible example, not an automatic fit for multi-language systems or attacker-controlled keys; production requires choosing an appropriate hash/partition policy and benchmarking it.
6. Hashing `eventId` to pick a bucket does not create idempotency on its own: if the same `eventId` is inserted under the same key, the write must use conditional or overwrite semantics as appropriate.

### 28.3. When the Hash Input Lacks Entropy

If `eventId` is stuck at a constant value due to a bug, all writes still land in one bucket. A good hash cannot fix undistinguished inputs.

If `eventId` is derived from a timestamp rounded to the second and thousands of events share the same ID, fix event identification first rather than endlessly increasing bucket counts.

### 28.4. Reading an Entire Day

A reader queries 32 buckets:

~~~text
for bucket in 00..31:
    query PK = COURSE#C101#DAY#2026-11-14#BUCKET#bucket
~~~

To fetch the latest 100, each bucket returns its newest entries by SK (under a consistent comparator). The coordinator runs an ordered merge to pick the global top 100.

### 28.5. Merge Pseudocode

~~~text
readLatest(courseId, day, limit):
    streams = []

    for bucket in allBucketsForSchemaVersion():
        streams.add(queryBucketDescending(
            courseId,
            day,
            bucket,
            limit
        ))

    heap = priorityQueue(orderByOccurredAtAndEventIdDescending)
    pushFirstFromEachStream(heap)

    result = []
    while result.size < limit and not heap.empty:
        item, stream = heap.pop()
        if notAlreadySeen(item.eventId):
            result.add(item)
        pushNextFromStream(heap, stream)

    return result
~~~

This illustrates the algorithm. Production also needs:

- Per-bucket cursors/pagination.
- Timeouts and partial-failure semantics.
- Bounds on parallel subqueries.
- Snapshot/consistency handling during ongoing writes.
- `eventId` deduplication if migration or at-least-once ingestion creates duplicates.
- Policies for older schema versions with different bucket counts.

### 28.6. Choosing 32 Buckets Is Only an Assumption

There is no rule that "every system should use 32." Benchmark 4, 8, 16, 32, or other counts against peak write throughput, read fan-out, and partition size.

## 29. Consistency and Correctness Constrain How Load Can Be Split

### 29.1. An Analytics Counter Differs from an Inventory Counter

**Page views:** If a dashboard tolerates 3-second lag and duplicate reconciliation, sharded counters/async aggregation are viable.

**Inventory:** If two requests try to buy the last ticket, both must not win. A fragmented counter without a global reservation mechanism can cause overselling.

### 29.2. Unique Keys Cannot Be Issued Independently Across Buckets

If each username-creation request picks a random bucket:

~~~text
Request A: username=alice -> bucket 3 -> SUCCESS.
Request B: username=alice -> bucket 7 -> SUCCESS.
~~~

Each bucket enforces local uniqueness, yet the system ends up with two owners.

Route claims by the **same unique business key** and use a conditional create/unique index with sufficiently strong scope.

### 29.3. Cross-Group Transactions

If an order updates three items across three shards, splitting data to relieve a hotspot can turn a previously single-partition transaction into a cross-partition one.

Evaluate:

- Does the database support transactions at the required scope?
- What is the latency/throughput of cross-shard transactions?
- How are retries and unknown outcomes handled?
- Can a ledger/outbox/saga preserve invariants instead?

### 29.4. Causal Ordering

If create, update, and delete of the same entity must follow order:

~~~text
v10 CREATE
v11 UPDATE
v12 DELETE
~~~

scattering events across different buckets can cause a consumer to receive v12 before v10. Projectors need versions/generations and stale-event guards, or same-entity events must route to one event partition to preserve per-entity order.

### 29.5. Read-Your-Writes

With eventual caches/replicas, a user who just updated their profile may read stale data. Use:

- Reads from the appropriate source/leader.
- Session tokens or minimum versions.
- Versioned cache invalidation.
- Optimistic UI with rollback on failure.

Relieving a read hotspot must not silently break an API promising RYW.

### 29.6. Summing Across Buckets Is Not an Atomic Snapshot

~~~text
Bucket A read at t1: 100.
Bucket B read at t2: 200.
Between t1 and t2, new writes occur.
~~~

The sum 300 is not necessarily the value at any single instant. This is fine for approximate analytics, not as an exact available balance.

### 29.7. Distributed Rate Limiting

If a rate limiter is sharded by Region, each Region may allow 100 requests/s, totaling 200 requests/s across two Regions.

If a global cap of 100 is required, you need quota allocation or coordination; per-Region local limits do not automatically enforce a global quota.

## 30. Solution Selection Matrix by Hotspot Type

| Phenomenon | Candidate solutions | Main trade-offs |
|---|---|---|
One key heavily GETted | CDN/cache, read replicas when allowed, coalescing | Stale data, invalidation |
One counter continuously INCREMENTed | Delta batching, sharded counters, event logs | Sum requires merging; idempotency/exactness |
One unique claim heavily contended | Conditional create, admission control, per-key queue | Single decision point hard to split freely |
One huge tenant | Directory isolation, per-user/resource sub-buckets | Tenant-wide scans, migration |
One course with too many events | Composite PK by course/day/bucket | Course/day queries require fan-out |
`status=PENDING` piling in GSI | `status+bucket` GSI, queue/read model | Queries read multiple buckets; eventual GSI |
Monotonically increasing timestamp | Hashing/striping inside time bucket | Global range queries require merging |
"Latest data" query causing read-hot tail | Cache latest window, materialized top-N | Freshness and rebuilds |
Redis shared hash tag too large | Narrow hash tags, split independent resources | Some multi-key ops become harder |
Hot search primary shard | Routing strategy, index/shard planning | Fan-out/overhead, reindexing |
Hot consumer partition | Partition by sub-entity, scale consumers if partitioned | Group-wide ordering |
One node overloaded with independent keys | Rebalance/move buckets/chunks | Streaming, route epochs, cutover |
Entire cluster uniformly overloaded | Scale capacity, optimize queries, load shedding | Cost; not just fixing the shard key |
Large storage yet low QPS | Splitting/retention/cold storage | Repair/backup/operational complexity |

**Do not deploy multiple interventions simultaneously without metrics**, because it becomes very hard to tell which change improved latency and which skewed data.

## 31. Skewed Load-Testing Models

### 31.1. Uniform Tests vs. Hotspot Tests

A benchmark generating uniformly random `userId` values can make every shard look healthy. Production workloads are often heavily skewed: a few users, campaigns, or time windows drive most traffic.

Include at least:

1. **Uniform keys:** evenly distributed baseline.
2. **Single hot key:** 70–90% of writes targeting one key.
3. **Hot tenant:** many distinct keys yet 70% of traffic from one tenant.
4. **Monotonic time:** all writes with ascending timestamps/IDs.
5. **Burst:** peaks lasting tens of seconds to minutes matching real demand.
6. **Read/write mixed:** concurrent updates alongside latest and aggregate reads.

### 31.2. Metrics to Capture

~~~text
Throughput completed operations/s
p50/p95/p99 end-to-end latency
Timeout/throttling/error rates
Per-shard utilization and skew
Per-key read/write distribution
Retry attempts and queue depth
CDC/index/cache lag
Total and per-tenant resource cost
Correctness and idempotency failures
~~~

### 31.3. Fair Solution Comparisons

For example, compare:

~~~text
Baseline: one daily PK.
Variant A: daily PK + 8 hash buckets.
Variant B: daily PK + 32 hash buckets.
Variant C: per-device daily PK.
~~~

Hold payload, traffic shape, hardware, and read conditions constant. If Variant B raises write throughput yet makes the global top-100 query take 5 seconds, evaluate both goals.

### 31.4. Test at the Real Consistency Level

Do not benchmark using eventual reads when production requires strong reads and unique transactions. Weak-consistency throughput proves nothing about strong-consistency capacity.

### 31.5. Compare Cost

A solution lowering p99 by multiplying subqueries 32x can sharply raise network, read capacity, and billing.

Measure cost per successful operation, cache hit rate, storage amplification, and total background work.

## 32. Fault Injection and Recovery

### 32.1. Hot Partition During Failover

When the node holding a hot key fails, traffic shifts to the new replica/leader that is still recovering. If all clients retry simultaneously, the hot key can overload the new target.

Verify:

- Is there a retry storm?
- Does the new leader/replica have sufficient capacity?
- Do stale reads violate the contract?
- Do unknown outcomes cause duplicate increments/charges?

### 32.2. Cache Stampede

Simulate a hot key expiring right as 50,000 clients issue GETs simultaneously. Compare:

- No cache.
- Simple TTL cache.
- Cache + single-flight.
- Cache + TTL jitter + `stale-while-revalidate` where permitted.

Measure source QPS and p99, not just average cache hit ratio.

### 32.3. Consumer Crash After Commit

~~~text
Consumer reads EVT-101.
Consumer increments counter.
Consumer crashes before saving checkpoint.
Consumer restarts and receives EVT-101 again.
~~~

Verify the count does not increment twice if the contract demands exactly-once effect. An idempotency marker or equivalent mechanism is required.

### 32.4. Rebalancing Under Live Writes

While a hot bucket moves from Shard A to B:

- Send continuous writes.
- Simulate stale router caches.
- Inject timeouts after commit.
- Issue a DELETE followed by a replayed old UPDATE.
- Verify versions/tombstones.

Never accept lost mutations, split owners, or resurrected deleted data.

### 32.5. Do Not Run Destructive Tests Arbitrarily in Production

Fault injection requires clear environments, blast-radius bounds, rollback, and telemetry. For sensitive resources, obtain operational approval before injecting network partitions or replica disruptions.

## 33. Common Misconceptions

| Misconception | Why it is wrong | Correct approach |
|---|---|---|
| Having 20 shards means one key splits load across 20 shards | A stable key usually has one logical placement/owner | Change the data model or reduce accesses to the key |
| Even key hashing means even load | Keys vary wildly in heat | Measure QPS and bytes per key |
| Adding read replicas raises UPDATE throughput on the same item | Writes may still coordinate on one owner | Separate read/write hotspots and consistency |
| Splitting a counter into buckets is always better | Summing reads costs more and may not be instantaneously exact | Choose based on freshness, idempotency, invariants |
| Sharded counters work for account balances | Eventual sums may fail to keep balances non-negative | Use a ledger/escrow/transaction as appropriate |
| Increasing physical shards solves a hot partition | The hot partition can still sit on one shard | Split the logical partition or redesign |
| `tenantId` is a perfect shard key because there are many tenants | One tenant can generate most traffic | Isolate and subpartition large tenants |
| Adding a clustering column spreads load in Cassandra | Clustering does not change the partition token | Change the partition key/buckets |
| DynamoDB GSIs self-balance so keys don't matter | GSIs have their own access patterns, hotspots, and capacity | Measure and bucket indexes by workload |
| Storing data by day always eliminates hotspots | Today still receives all current writes | Combine time bucketing with hash/device buckets |
| Timestamp range keys suit all new writes | Monotonic keys create hot tails | Hash/stripe; range-align to queries |
| Adding a random suffix to PK needs no read changes | Readers lacking the suffix cannot find the data | Deterministic mapping or controlled fan-out |
| Local unique index per bucket enforces tenant-wide uniqueness | Two claimants can hit different buckets | One authoritative unique claim |
| Broader Redis hash tags are always easier to use | Too many keys in one tag create a hot slot | Group only the scope needing multi-key atomicity |
| Adding Elasticsearch replicas removes write-hot shards | Primary shards remain the main indexing target | Address routing/primary shards and indexing load |
| Caching relieves hotspots with no downsides | Stale data and stampedes can occur | Use TTL/invalidation/versions/coalescing |
| Dual writes to two schemas always both succeed | Two independent writes can partially commit | Migrate via log/checkpoint/reconciliation |
| Moving a hot tenant to another shard solves it | One tenant can exceed an entire shard's capacity | Subpartition or reshape workload |
| Increasing bucket count from 16 to 32 leaves old data untouched | Modulo mapping shifts; old readers miss keys | Schema versioning and migration |
| Good mean latency proves no hotspot exists | p99 on a hot shard can still be sky-high | Measure tail latency by shard/key/tenant |
| High global QPS means all shards work evenly | One shard can saturate while many sit idle | Track skew ratio and max-share |
| Throttling always means the database is too small | Could be hot key/GSI, client retries, quotas, or indexes | Classify the cause before scaling capacity |
| Independent event UPDATEs need no ordering | Late events can corrupt projections/counters | Versions, idempotency, and tombstones |
| Silently returning partial top-N on shard failure is fine | Results can be globally wrong | Explicit partial-result contract or fail query |
| One big bucket minimizes fan-out so it's always best | Write hotspots and partition size can blow up | Balance read vs. write trade-offs |

## 34. Exercise 1 — Classify Three Hotspot Types

A system exhibits these phenomena:

~~~text
A. 80% of GETs hit PRODUCT#P101.
B. 70% of writes belong to tenant T17, across 2 million userIds.
C. All new events have ascending createdAt and land in the
   newest chunk.
D. A COUNTER#TOTAL_ENROLLED is updated 50,000 times/second.
E. Status=PENDING holds 95% of items in a GSI.
~~~

Tasks:

1. Classify each as hot key, hot group, or hot time range.
2. Name the confirming metric for each phenomenon.
3. Propose a solution for each case.
4. State the consistency or query-cost risk of that solution.

## 35. Exercise 2 — Calculate Skew

A cluster has 10 shards with total load 100,000 ops/second. The hottest shard receives 55,000 ops/second.

1. Calculate average ops/second/shard.
2. Calculate `MaxShardShare`.
3. Calculate `SkewRatio`.
4. If all 10 shards have 15,000 ops/second/shard capacity, why might total theoretical cluster capacity still fail to complete requests on the hot shard?
5. Propose how to measure hot keys and decide whether to split the logical partition.

**Hint:** Average 10,000 ops/second; max share 55%; skew ratio 5.5.

## 36. Exercise 3 — Hot Single-Key Counter

An application sends 100,000 INCREMENTs/second to:

~~~text
VIEW_COUNT#E01
~~~

The dashboard tolerates up to 5 seconds of lag, and the reconciled total must be accurate.

1. Why does hashing `E01` across 32 physical shards still place `E01` in only one location?
2. Propose 16 or 32 counter buckets.
3. How should the bucket be selected from `eventId`?
4. If an event is delivered twice, why does deterministic bucket selection alone fail to prevent double counting?
5. Design an appropriate checkpoint/dedup mechanism.
6. Compare total-read cost before and after sharding.

## 37. Exercise 4 — Avoiding Oversell When Distributing Writes

A product has exactly 10 tickets left. The system creates 10 counter buckets and lets each Region decrement an arbitrary bucket.

1. Does this guarantee total quantity stays non-negative?
2. Why does reading an eventual sum before issuing a ticket fail to eliminate races?
3. Propose conditional reservation at an authoritative source.
4. Alternatively, pre-allocate quota/escrow to two Regions summing to 10.
5. When Region A runs out of quota while Region B still has some, how should quota be transferred without double-issuing?

## 38. Exercise 5 — Hot Tenant

A SaaS service has:

~~~text
9,999 tenants: 100 writes/second each.
Tenant T17:    50,000 writes/second.
Shard key = tenantId.
~~~

Tasks:

1. Explain why hashing `tenantId` does not split T17's writes.
2. Compare isolating T17 on a dedicated shard vs. splitting T17 into 32 sub-buckets.
3. If queries usually filter by `learnerId`, which subkey should you choose?
4. If a dashboard needs all rows of T17, how does read cost change?
5. Propose metrics ensuring smaller tenants are unaffected.

## 39. Exercise 6 — Hot Time Range

A system writes events as:

~~~text
PK = EVENT#DAY#2026-11-14
SK = TIMESTAMP#eventId
~~~

It generates 200,000 events per second on the current day.

1. Why is the daily time bucket still hot?
2. Design an added hash bucket keyed by `eventId`.
3. With 32 buckets, what must a full-day read do?
4. If a user asks for the latest 100, why can you not simply concatenate 100 rows from each bucket?
5. Design a comparator using `timestamp` and `eventId` for deterministic ordering.
6. For late-arriving events, should bucketing use `eventTime` or `ingestionTime`?

## 40. Exercise 7 — Ascending Keys and Range Sharding

An `orders` collection has an ascending shard key:

~~~text
ORDER#100001
ORDER#100002
ORDER#100003
...
~~~

1. Which range receives most new writes?
2. How does a hashed shard key help across distinct `orderId` values?
3. What trade-off does a `BETWEEN` query on `orderId` incur?
4. If there is also a `createdAt` index, what hotspot might still remain?
5. If each order later receives heavy updates, is hashing `orderId` enough to solve one ultra-hot order?

## 41. Exercise 8 — DynamoDB GSI

A table has:

~~~text
Base PK = JOB#jobId
GSI PK  = status
GSI SK  = createdAt
~~~

During peak, 95% of jobs have `status=PENDING`.

1. Why can a high-cardinality base PK still suffer from a hot GSI?
2. Design `status + bucket` as the GSI partition key.
3. How must workers reading all `PENDING` jobs fan out?
4. Why is an eventual GSI not a tool for granting exclusive job processing?
5. Propose a conditional claim on the base item.

## 42. Exercise 9 — Cassandra

Table:

~~~sql
CREATE TABLE events_by_course (
    course_id text,
    occurred_at timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY ((course_id), occurred_at, event_id)
);
~~~

Course `C101` is overheating.

1. What is the partition key?
2. Why do clustering columns not distribute writes across different tokens?
3. Design a table using `(course_id, day, bucket)` as the partition key.
4. How must `day` and `bucket` be known when querying?
5. If a course produces hundreds of millions of events daily, which metrics guide bucket count selection?
6. What impact do heavy tombstones in a large partition have on reads/repairs?

## 43. Exercise 10 — Redis Cluster

Keys:

~~~text
cache:{T17}:user:U001
cache:{T17}:user:U002
cache:{T17}:user:U003
...
~~~

1. Are they likely mapped to the same hash slot per Redis Cluster rules?
2. What is the benefit of sharing a slot for certain multi-key operations?
3. If T17 is extremely hot, how does a hot slot emerge?
4. Propose narrowing the hash tag per user/resource.
5. Which prior multi-key operations might be affected?
6. Why does migrating the slot to another node not necessarily solve a hot key?

## 44. Exercise 11 — Elasticsearch Routing

A search index has 12 primary shards. All documents of tenant T17 use custom `routing=T17`, and T17 generates 80% of indexing writes.

1. Why can one shard run hot even though the index has 12 primary shards?
2. If custom routing is removed, what changes for per-tenant searches?
3. Why does simply adding replica shards not split primary indexing load?
4. Propose an alternative data or routing scheme suited to an oversized tenant.
5. Describe the impact on reindexing/rollover and query fan-out.

## 45. Exercise 12 — Cache Stampede

A hot key is cached with `TTL=60` seconds; 30,000 concurrent requests arrive right as the key expires.

1. Estimate source GET volume without coalescing.
2. How does single-flight reduce GETs on one instance?
3. Why can 100 instances still generate multiple source GETs?
4. How does TTL jitter help?
5. When the data is checkout pricing, can you arbitrarily use `stale-while-revalidate`?
6. In which scenarios does cache invalidation require version/ETag?

## 46. Exercise 13 — Mutation Retries and Idempotency

A consumer processes:

~~~text
EVT-101: increment course count by 1.
Database committed.
Consumer crashes before saving checkpoint.
Consumer restarts and receives EVT-101 again.
~~~

1. If incremented again, by how much is the count wrong?
2. Does routing both attempts to the same bucket automatically prevent duplicates?
3. Design a marker or sequence for exactly-once application.
4. If the marker lives in a different store from the counter, what is the transaction risk?
5. When atomic effects cannot be guaranteed, what role does reconciliation play?

## 47. Exercise 14 — Hot Partition During Failover

The node hosting a hot partition hits 2-second p99 and then fails. Tens of thousands of clients retry against the newly promoted replica.

1. Why can a retry storm rapidly overload the new replica?
2. Propose bounded retries/backoff/jitter.
3. Can coalescing or per-key queueing help reduce load?
4. How must unknown-outcome writes be handled?
5. Which metrics distinguish prolonged failover from an actual hot key?

## 48. Exercise 15 — Designing a Benchmark

A team tests four options:

~~~text
A: single partition key by course.
B: course + day.
C: course + day + 8 buckets.
D: course + day + 32 buckets.
~~~

Workload:

- 70% of writes to course `C101`.
- Remaining 25% of events spread across 10,000 courses.
- 5% reads for aggregates and latest 100 of `C101`.
- Bursts at 10x average for 2 minutes.

Tasks:

1. Hold payload/engine/hardware constant for comparison.
2. Collect throughput, p99, throttling, and per-shard skew.
3. Measure latest-100 latency and subquery count.
4. Measure aggregate consistency and duplicate rate.
5. Inject a failover mid-burst.
6. Select the option fitting SLAs/SLOs, not merely the highest peak writes/s.

## 49. Exercise 16 — Schema Migration Under Live Writes

A system migrates from:

~~~text
OLD: PK = COURSE#C101
NEW: PK = COURSE#C101#DAY#2026-11-14#BUCKET#b
~~~

While copying the snapshot, data continues to be UPDATEd and DELETEd.

1. Define the snapshot watermark.
2. Describe post-snapshot mutation replay.
3. Explain why DELETEs must not be skipped.
4. Design cutover with routing epochs/fencing.
5. If a stale router writes to OLD after cutover, what response should occur?
6. If a request times out after commit, how must a retry via NEW be reconciled?
7. State conditions for safely deleting OLD data.

## 50. Exercise 17 — Analyzing a Real Service

A learning platform shows these symptoms:

~~~text
Source DB read p99: 25 ms.
Source DB write p99: 35 ms.
Search visibility lag: 50 minutes.
Event stream partition 7 lag: 8 million events.
All events for course C101 use stream key=C101.
~~~

1. Is the bottleneck in the source DB?
2. Is this a data-group hotspot on the event stream?
3. If the stream is partitioned by `learnerId`, how is course-level ordering affected?
4. Propose how to preserve per-learner ordering while maintaining course-level aggregates.
5. Which metrics prove search has caught up after the change?

## 51. Summary

Hotspots in NoSQL are not merely a story of "one node is too busy." They usually start from **a key or access model concentrating too much work onto the same coordination unit**.

Three core forms:

1. **Single hot key:** One item/document/counter receives massive GET/UPDATE traffic. Hashing does not split a key; you need caching, coalescing, batching, sharded counters, or changes to how invariants are enforced.
2. **Hot data group:** Many records sharing a tenant, course, status, or hash tag pack into one logical partition/shard/slot. You can split by subkey, isolate the tenant, use directory placement, or build a read model.
3. **Hot time range:** Ascending keys or the current time bucket funnel all new writes/queries into the tail range. You can combine time bucketing with hashing/striping, while accepting query fan-out and designing merges.

Principles to uphold:

- **Uniform key distribution does not mean uniform load.** Measure request rates, bytes, operation costs, and p99 per key/partition/shard.
- **Do not inspect only the base table.** Secondary indexes, counters, caches, CDC, search, and consumer partitions can all become hotspots.
- **Do not mechanically solve single-key hotspots by raising shard count.** To spread load, change the data unit or reduce touches to the key.
- **Every bucketing scheme carries a read cost.** Fan-out, merging, pagination, and snapshot consistency must be factored in upfront.
- **Protect uniqueness, inventory, balances, and ordering.** Data that is "evenly split" yet lets two buyers both win is a broken design.
- **Short-term load relief and data-model fixes are two different tasks.** Rate limiting, caching, and backpressure stabilize incidents; changing partition keys/indexes addresses the deeper cause.
- **Migrations need safe protocols.** Snapshots, replay, epochs/fencing, idempotency, and reconciliation are essential when moving a hot group to a new schema/owner.
- **Test with realistic skewed workloads.** Uniform benchmarks often mask single hot keys, hot tenants, and moving time ranges.

The ultimate question when a NoSQL system hits a hotspot is not **"How many shards should we add?"**, but:

> **"Is load concentrating around a single key, a routing group, or a time range; which operations strictly require a single decision point; and how can the remaining work be distributed while preserving data correctness, freshness, and query cost?"**
