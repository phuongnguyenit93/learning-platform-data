# Bucketing, Key Salting, and Scatter-Gather Read Cost in NoSQL

An application with millions of users can still bottleneck on **a single hot partition** if every transaction writes to the key `event-42` or every event from one device goes into the same partition. Adding machines and increasing total cluster capacity does not guarantee the hotspot disappears: data for the same key still typically routes to a single bounded ownership scope. A common technique is **bucketing** and **adding a dispersal prefix/suffix (salt/shard number) to the key** to split the write stream across multiple logical keys/partitions.

In return, however, a query to "view all data for event-42 over time" may have to read **multiple buckets**, merge results, deduplicate, globally sort, and paginate. Moreover, certain business invariants—such as never selling past the last ticket—**cannot** be protected merely by appending a suffix to the key.

This lesson, **"Bucketing, Key Salting, and Scatter-Gather Read Cost in NoSQL"**, belongs to the *Rebalancing and Hotspots* chapter of the Database NoSQL module. It analyzes time/ID bucketing, hashed vs. random suffixes, choosing bucket counts, designing merged reads, applications in DynamoDB, Cassandra/ScyllaDB, MongoDB, and Redis, and situations to avoid.

All throughput, storage, and latency numbers in examples are **assumptions for learning and experiment design**, not official product limits. Partition splitting capability, placement, indexing, and read costs depend on engine, version, throughput mode, replication, topology, and workload. Every decision must be verified using metrics from the target system.

## 1. What Is a Hotspot and Why Does Adding Machines Not Always Solve It?

A **hot key/hot partition** is a key or data range receiving workload beyond the serving capacity of its owning unit, even when the rest of the cluster has plenty of spare resources.

Example:

~~~text
8-node cluster:

Node 1: 90% of requests to partition event-42
Node 2:  2%
Node 3:  2%
Node 4:  1%
Node 5:  1%
Node 6:  1%
Node 7:  1%
Node 8:  2%
~~~

If the engine routes the same partition key to one owner or replica group, all writes to `event-42` contend for resources within that scope. Idle peer nodes do not automatically split a hot partition into eight independent parts.

Hotspots can arise at multiple layers:

| Layer | Typical hotspot | Is increasing buckets alone enough? |
|---|---|---|
| Partition/key ownership | Many writes to the same key/partition | Can help if it creates genuinely distinct partition keys |
| Single document/item | Concurrent edits to a counter or huge array | Requires data model and invariant changes |
| Index range | Continuous inserts into one index region | May need ordering/index/partitioning changes |
| Shard leader/replica group | All traffic hitting the same group | Needs proper ownership distribution |
| Global lock/quorum | Many transactions contending on the same quota | Buckets do not eliminate invariants requiring synchronization |
| Network/CPU/disk | Entire cluster already saturated | Buckets may not help and can even add overhead |
| A "whale" tenant | One tenant drives most traffic | Needs tenant isolation/routing and sub-keys |

**The first step must be identifying the bottleneck**, not applying bucketing blindly. A query scanning too much data can burn CPU even when partitions are evenly distributed. Conversely, an overly hot single key can trigger throttling while cluster-wide average CPU remains low.

## 2. Distinguishing Bucket, Partition, and Shard

These three terms are often used interchangeably, yet they are not synonymous:

- **Bucket:** a group of data actively created by the application via a rule, such as `deviceId + day` or `eventId + bucketNo`.
- **Partition:** a distribution/routing unit or storage range in the database model; some engines hash partition keys, while others also maintain separate physical partitions.
- **Shard:** a data region owned by a shard owner/replica group; details depend on technology and topology.

An application bucket **does not guarantee a 1-to-1 physical partition**. An engine may place multiple logical buckets onto the same physical node; conversely, some systems split physical data via their own mechanisms. This technique works only if **the new key rule genuinely spreads writes** inside the engine and the system has sufficient capacity across multiple ownership units.

Example:

~~~text
No bucketing:
  PK = "event-42"

Time bucketing:
  PK = "event-42#2026-11-14"

Salted bucket:
  PK = "event-42#2026-11-14#s03"
  PK = "event-42#2026-11-14#s11"
  ...
~~~

Both can be combined: **time** bucketing bounds data size, while **dispersal** suffixes control write concentration.

## 3. Query Patterns Must Be Written Before Choosing Keys

Suppose a system ingests activity events:

~~~json
{
  "eventId": "evt-9d82",
  "tenantId": "t01",
  "deviceId": "device-42",
  "occurredAt": "2026-11-14T10:20:31Z",
  "type": "CLICK",
  "payload": {
    "page": "/products/1001"
  }
}
~~~

Common queries:

1. Write an event by `deviceId`, timestamp, and `eventId`.
2. Read the 100 latest events for a device.
3. Read events in `[start, end)`.
4. Look up an event by exact `eventId`.
5. Aggregate clicks by hour/day.
6. Delete old data per retention policy.
7. Read all events of a tenant for a day to export reports.

If 90% of requests are writes and 10% are device/time reads, suffixes may pay off. If 90% are "read the device's full history in one call," too many suffixes force massive application fan-out. Design for the **real workload**, not just an insert benchmark.

### 3.1. Access-Pattern Table Before Selecting a Model

| Operation | Predicate | Order to preserve | SLO | Buckets potentially read |
|---|---|---|---|---|
| Ingest event | device, event ID | None | p99 write | 1 |
| Latest 100 | device | `occurredAt` descending | p95 GET | All relevant suffixes |
| Range query | device, `[T1, T2)` | `occurredAt` ascending | p99 GET | Time buckets × suffixes |
| Lookup by ID | `eventId` | None | p95 GET | 1 if directory/index exists |
| Daily aggregate | device/day | No global sort needed | Batch SLA | All buckets for the day |
| Export tenant | tenant/date | Possibly by key | Batch SLA | Potentially very many |

The same data model may not serve every operation well. When lookup by ID is common, you need **directory mapping** or an appropriate projection/index instead of scanning every suffix.

## 4. Time Bucketing: Reducing Size and Isolating Retention

Without bucketing:

~~~text
Partition key: deviceId
Sort key: occurredAt#eventId

device-42:
  events spanning many consecutive years
~~~

Daily bucketing:

~~~text
Partition key: deviceId#YYYY-MM-DD
Sort key: occurredAt#eventId

device-42#2026-11-13
device-42#2026-11-14
device-42#2026-11-15
~~~

Benefits:

- Bounds data volume per logical partition to a time window.
- Scanning a narrow window touches only relevant buckets.
- Retention can be handled by time boundary, depending on the engine.
- Historical data adds less weight to recent-data queries.
- Range scans can be bounded via partition key + sort order.

Limitations:

- If a device emits **100,000 events/second**, a daily bucket is still a hot key.
- Which timezone defines "day"? If clients pick local time, buckets drift; standardize on UTC or an explicit policy.
- Which bucket receives late-arriving events: by `occurredAt` or ingestion time?
- Query windows spanning multiple days must read multiple buckets.
- If a daily bucket grows too large, hourly buckets or extra suffixes are needed.

**Time bucketing primarily addresses size and query scope; it does not guarantee relief from a write hotspot occurring inside a single time bucket.**

## 5. Count-Based or Size-Based Bucketing

Beyond time, you can split by record count or size:

~~~text
order-history#customer-42#bucket-000
order-history#customer-42#bucket-001
order-history#customer-42#bucket-002
~~~

When a bucket hits a threshold (such as estimated size or record count), create a new bucket. You need a **directory/meta record** indicating the active bucket.

However, a "write everything to the newest bucket" pattern still has **one hot current bucket** if writes arrive rapidly. To distribute concurrent writes, multiple **active buckets** may be needed.

Operational questions:

- Who decides rollover and updates the directory atomically?
- Can two writers create a new bucket concurrently?
- Are bucket numbers stable across resharding?
- Can a duplicate event land in two buckets if retries do not pin routing?
- Which buckets must a historical range query inspect?

A bucket metadata table avoids unbounded scans, yet hot metadata itself must be guarded via CAS/atomic updates or sensible caching.

## 6. Suffix/Salt to Distribute Write Streams

For a hot logical key `event-42`, pick `B` buckets/suffixes:

~~~text
PK = event-42#b00
PK = event-42#b01
...
PK = event-42#b15
~~~

Each write goes to a suffix per a rule. If distribution is balanced and the engine genuinely distributes ownership, the hotspot can be split across multiple parts.

Suffix selection rules:

| Rule | Computation | Pros | Cons |
|---|---|---|---|
| Random | Random number in `[0, B)` | Spreads load when IDs are skewed | Retries must remember the chosen bucket |
| Deterministic hash | `hash(eventId) modulo B` | Same event ID always hits same bucket | Changing B alters mapping |
| Sub-entity hash | `hash(userId/deviceId) modulo B` | Fits sub-entity queries | One hot sub-entity still packs one bucket |
| Round robin | Incrementing counter modulo B | Fairly even via one sequencer | Sequencer can become a hot key |
| Time slot | minute/second modulo B | Easy to explain over time | Can bunch traffic/struggle with bursts |
| Adaptive placement | Directory picks bucket with capacity | Flexible balancing | Complex metadata/coordination and route lookup |

**Random is not "always the best" choice**; for idempotency, ID lookups, and timeout retries, a deterministic hash of a business/event ID is usually easier to manage.

## 7. Deterministic Suffix from Event ID

Conceptual rule:

\[
b = H(\mathrm{eventId})\bmod B
\]

Where `H` is a hash with sufficiently uniform distribution that is stable across application versions, and `B` is the suffix count.

Illustrative Java example:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

public final class BucketRouter {
    public static int bucket(String eventId, int count) {
        if (count <= 0) throw new IllegalArgumentException("count");
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] hash = digest.digest(
                eventId.getBytes(StandardCharsets.UTF_8)
            );
            long positive = ((long) (hash[0] & 0xff) << 24)
                | ((long) (hash[1] & 0xff) << 16)
                | ((long) (hash[2] & 0xff) << 8)
                | (long) (hash[3] & 0xff);
            return (int) (positive % count);
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }
}
~~~

Given the same `eventId` and `count`, this computation returns the same bucket. It is a **mapping-stability** choice within the stated hash rule, not a security or cryptographic signing solution. Distribution may not be perfectly uniform, yet the goal is avoiding severe skew under typical workloads.

When changing bucket count from 16 to 32, many older events map to different buckets under the new formula. **Never blindly read old data using B=32** if it was written under B=16. Store version/epoch/bucketCount or a directory to distinguish them.

### 7.1. Never Hash a Constant Value Across All Writes

If every request to the same event pool uses `H(eventId = "event-42")`, everything still lands in one bucket. The suffix must depend on **something that varies across writes**, such as an immutable `activityEventId`, `reservationId`, or client-generated request ID.

If the use case is "a global counter always updating the same record," adding a per-event-ID suffix yields **multiple sub-counters** requiring sum/aggregation queries; it is no longer a single atomic counter.

## 8. Random Suffixes and the Retry Problem

A writer generates a random suffix:

~~~text
POST event(evt-123)
  random bucket = b07
  write event-42#b07/evt-123
  server commits
  response lost

Retry event(evt-123)
  random bucket = b12
  write event-42#b12/evt-123
~~~

One event can appear in two places even though each bucket enforces local event ID uniqueness. Safer options:

- Use a deterministic hash of `eventId`.
- Or store `eventId → bucketId` in a directory with appropriate uniqueness/transactions.
- Or require clients to send a **stable idempotency key** and reuse the chosen bucket across retries.
- If picking a random bucket immutably upon intent creation, persist the choice before/within the same consistency boundary as the effect to avoid crash windows.

Never claim cluster-wide `eventId` uniqueness merely because each physical partition rejects duplicate keys. When the suffix is part of the primary key, two different suffixes can accept two records sharing the same business ID unless a global uniqueness mechanism exists.

## 9. Reading a Suffixed Key: From One Query to Fan-Out

Without suffix:

~~~text
Query partitionKey = event-42
  -> single read path to owner/partition
~~~

With 16 suffixes:

~~~text
Read event-42:
  -> Query event-42#b00
  -> Query event-42#b01
  ...
  -> Query event-42#b15
  -> Merge results
~~~

One logical query can generate **B physical queries**. If the user requests all data, the system must gather and merge across every bucket.

Incurred costs:

1. More RPC/SDK calls and connections.
2. More read operations/RCUs or CPU per bucket, including empty buckets.
3. Queries fanning out across multiple replica owners/shards.
4. Memory to hold intermediate results.
5. Global sorting if ordered by timestamp/score.
6. Deduplication during replay or dual-write migration.
7. More complex pagination cursors.
8. Overall latency bounded by the **slowest bucket**.
9. Retrying partial failures can cause duplicate reads or extra bandwidth.
10. Rate limiting and concurrency budgets must account for fan-out.

**Spreading writes usually pushes complexity onto reads.** This is the central trade-off of this chapter.

## 10. Read-Merge Cost Model

Let:

- `B`: number of buckets read per logical query.
- `Q`: logical read requests/second.
- `k`: items to return.
- `L_i`: latency of bucket `i`.
- `c_i`: read cost of bucket `i` in engine units.
- `M`: items materialized before returning.

Ideal model when all bucket queries run **in parallel**:

\[
T_{\mathrm{read}}\gtrsim
\max_{i\in[1,B]} L_i + T_{\mathrm{merge}}
\]

If split into concurrency-limited batches or dependent calls, duration can be higher. Rough total read cost:

\[
C_{\mathrm{read}} = \sum_{i=1}^{B} c_i + C_{\mathrm{merge}}
\]

If each bucket carries fixed per-request overhead, adding buckets increases cost even when total bytes read stay flat. If only the `k` newest records are needed, good cursor/top-k merge design trims fetched items yet **does not eliminate the overhead of opening many streams**.

### 10.1. Illustrative Numeric Example

An endpoint needs the latest 50 events. There are 16 suffixes; to guarantee enough candidates for the global top-50, a naive algorithm pulls up to the top 50 from each suffix:

~~~text
16 bucket queries × up to 50 items
=> May fetch up to 800 candidates
=> Global merge and return 50
~~~

This is a **simple single-round upper bound on candidate items**; it does not mean every bucket always has 50 items, or that every engine bills 800 records identically. Streaming k-way merge reduces actual materialized items, yet per-bucket requests/round trips and pagination must still be handled.

## 11. The Slowest Bucket Can Dictate p99

If 16 subqueries run in parallel and the response requires all buckets, a single bucket experiencing compaction, throttling, GC, or network jitter stalls the entire query.

Intuition:

~~~text
Bucket b00:  8 ms
Bucket b01: 10 ms
Bucket b02: 11 ms
...
Bucket b15: 320 ms

Global result cannot be complete before slow b15 resolves,
unless API allows partial results with explicit semantics.
~~~

In a simple model, increasing bucket count increases the probability that **at least one** subquery is slow. Yet there is no universal p99 formula without knowing latency distributions, failure correlations, hedging/retry mechanics, and concurrency limits.

Measure **logical request p95/p99**, not just average per-physical-query latency. Never use a single bucket's p99 as a proxy for the merged result's p99.

## 12. Optimal Bucket Count Balances Two Cost Curves

Increasing `B` can lower write pressure per partition while raising read fan-out. A directional model:

\[
C_{\mathrm{total}}(B) \approx
C_{\mathrm{writes}}(B) +
\alpha\cdot C_{\mathrm{reads}}(B) +
C_{\mathrm{metadata}}(B) +
C_{\mathrm{ops}}(B)
\]

Where `α` reflects read frequency and importance. This is not an equation you can solve exactly without measuring the engine.

Examples:

| Bucket count | Likely outcomes |
|---:|---|
| 1 | Simple reads, write key can run hot |
| 4 | Moderate write relief, small fan-out |
| 16 | More distributed writes, reads must merge more streams |
| 64 | Needs read concurrency limits, scans many streams |
| 256 | Metadata, empty queries, and tail latency can become significant |

**Do not pick 256 simply because it is bigger than 16.** If the engine still places buckets onto the same hot physical partition, benefit is small; if read-heavy, read costs may outweigh write dispersal gains.

## 13. Choosing Bucket Count from Write Load and Measured Capacity

Suppose a hot logical key receives `λ_hot` writes/second, and one physical ownership unit sustainably serves `μ_safe` writes/second at current payload, index, and SLO targets. Splitting evenly:

\[
B_{\min}\approx \left\lceil\frac{\lambda_{\mathrm{hot}}}{\mu_{\mathrm{safe}}}\right\rceil
\]

Illustrative example: `λ_hot=12,000` writes/s, **measured safe rate** `μ_safe=600` writes/s per independently routed bucket:

\[
B_{\min}=\lceil12{,}000/600\rceil=20.
\]

You might test `B=24` or `B=32` for headroom; this is **not a guarantee that 32 buckets will achieve 12,000 writes/s**. Reasons:

- Hashing can skew if a few sub-entities dominate traffic.
- Multiple logical buckets may still co-locate on one physical partition/leader.
- Writes carry indexes, transactions, replication, journals, compression, and rate limits.
- Table/account/node quotas may cap aggregate throughput.
- Hot-item contention remains if every write also updates a single summary record.
- 1-second bursts can far exceed 1-minute averages.

### 13.1. Adding Headroom

If you want each bucket to consume only fraction `u` of measured capacity, say `u=0.7`:

\[
B \gtrsim \left\lceil
\frac{\lambda_{\mathrm{peak}}}
{u\cdot\mu_{\mathrm{measured}}}
\right\rceil.
\]

Measure `μ_measured` with the exact item size, index count, replication mode, and concurrency; never apply a peak marketing figure universally. Incrementing B step-by-step and measuring write p99, throttling, and bucket skew beats relying on a formula alone.

## 14. Bucket Size and Write Rate Are Distinct Constraints

Illustrative example:

- One device emits 2,000 events/second.
- Average 1 KiB logical payload per event.
- Hourly buckets, no suffix.

Events per hour:

\[
2{,}000\times 3{,}600=7{,}200{,}000.
\]

Payload size is roughly 7.2 decimal GiB, **excluding indexes, metadata, replication, compression, logs, or engine overhead**. A daily bucket would be 24x larger.

You can combine time buckets and suffixes:

~~~text
PK = deviceId#UTC-hour#salt
SK = occurredAt#eventId

device-42#2026-11-14T10#b00
device-42#2026-11-14T10#b01
...
device-42#2026-11-14T10#b15
~~~

A 3-hour query inspects up to `3×16=48` bucket keys if all 16 suffixes are active. Directory metadata can help skip buckets that were never created.

## 15. Sort Keys Enable Efficient Merging

To merge without loading everything and sorting in full, each bucket should maintain query-aligned order:

~~~text
Partition key: tenantId#deviceId#hour#salt
Sort key:      occurredAt#eventId
~~~

If the engine supports ordered range scans by sort key, querying each bucket returns a time-sorted stream. The application merges streams instead of performing a global in-memory sort over all data.

Notes:

- Use UTC timestamps and a stable sortable type/format.
- Multiple events can share a timestamp; `eventId` acts as tie-breaker.
- "Most recently received" may require `ingestedAt` instead of `occurredAt`.
- Late events carry older `occurredAt`; define how they appear in pagination.
- Updating an event's sort key may require delete/re-insert in the engine.
- The sort key must define a **total order**, consistent across each stream and the merge.

## 16. K-Way Merge for Sorted Streams

Suppose each bucket returns events in descending time order:

~~~text
Bucket b00: 10:08/E8, 10:06/E6, 10:02/E2
Bucket b01: 10:07/E7, 10:05/E5
Bucket b02: 10:09/E9, 10:04/E4, 10:01/E1
~~~

Merged result:

~~~text
10:09/E9, 10:08/E8, 10:07/E7, 10:06/E6,
10:05/E5, 10:04/E4, 10:02/E2, 10:01/E1
~~~

A **priority queue/heap** holds the head element of each stream. Each time you pop the newest item, push the next item from that exact stream onto the heap.

With `B` streams and `k` emitted items, heap work is:

\[
T_{\mathrm{merge}}=O(k\log B)
\]

excluding DB I/O, network, decompression, pagination, and dedup. The heap holds $O(B)$ stream heads; page buffers require additional memory.

### 16.1. Python Example With In-Memory Streams

~~~python
from heapq import heappush, heappop
from datetime import datetime


def microseconds(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("Timezone required")
    return int(dt.timestamp() * 1_000_000)


def merge_newest(streams, limit):
    # Assume each stream is sorted DESC by occurredAt.
    heap = []
    result = []

    for bucket, items in streams.items():
        if items:
            heappush(
                heap,
                (-microseconds(items[0]["occurredAt"]), bucket, 0)
            )

    while heap and len(result) < limit:
        _, bucket, index = heappop(heap)
        result.append(streams[bucket][index])
        following = index + 1
        if following < len(streams[bucket]):
            item = streams[bucket][following]
            heappush(
                heap,
                (-microseconds(item["occurredAt"]), bucket, following)
            )
    return result


streams = {
    "b00": [
        {"eventId": "E8", "occurredAt": "2026-11-14T10:08:00Z"},
        {"eventId": "E6", "occurredAt": "2026-11-14T10:06:00Z"},
    ],
    "b01": [
        {"eventId": "E7", "occurredAt": "2026-11-14T10:07:00Z"},
        {"eventId": "E5", "occurredAt": "2026-11-14T10:05:00Z"},
    ]
}
print([r["eventId"] for r in merge_newest(streams, 3)])
# ['E8', 'E7', 'E6']
~~~

This **illustrates the merge algorithm** without database wiring. For equal timestamps, the snippet uses bucket name as tie-breaker; production systems should use a **global composite key** such as `(occurredAt, eventId)` and enforce the exact same ordering in queries, heap, and cursors. To save memory with paginated DB responses, add per-stream lazy fetching and continuation state.

## 17. Why `LIMIT K/B` Does Not Guarantee Global Top-K

A flawed idea: you want the latest 100 across 10 buckets, so fetch only 10 records per bucket.

Counterexample:

~~~text
Bucket b00 holds the 100 newest events across the entire system.
All other buckets hold only older events.

Reading 10 from b00 and 10 from the other 9 buckets
=> Misses 90 of b00's newest events.
~~~

Without knowing stream boundaries beforehand, fetching **up to K from each bucket** and taking global top-K is an easy baseline on a fixed snapshot, yet may load up to `B×K` candidates.

A better strategy is **lazy k-way merge**:

1. Fetch a small page from each bucket.
2. Push the head of each stream onto the heap.
3. As items are emitted, fetch more only from streams that run dry.
4. Stop once K valid results are emitted.
5. Persist resumable cursor state.

This cuts data transfer in many workloads, though you still pay fan-out overhead and do not automatically get a global snapshot.

## 18. Prune Time Buckets Before Merging

Example request:

~~~text
GET events?device=device-42
  &start=2026-11-14T10:20:00Z
  &end=2026-11-14T12:05:00Z
~~~

With `PK=deviceId#hour#salt` and `B=16`, inspect hours 10, 11, and 12—at most 48 partition keys. Exclude all hours outside the query window, then apply sort-key range predicates within each bucket if the engine supports them.

Clarify:

- Is the shared timezone UTC?
- Do queries use half-open intervals `[start, end)` to avoid boundary overlap?
- Are late events bucketed by event time or ingestion time?
- Do TTL/retention rules leave older buckets empty?
- Can a directory identify buckets that were never created?
- Can "latest" queries stop early when a trusted watermark proves older buckets hold no competing records?

## 19. Read Fan-Out Can Multiply System Load

If an endpoint receives `Q` logical requests/s and each request touches `B_touched` buckets on average:

\[
\text{Subqueries/s}\approx Q\cdot E[B_{\mathrm{touched}}].
\]

Illustrative example: 300 GET/s, 24 bucket queries/GET:

\[
300\times24=7{,}200\ \text{subqueries/s}.
\]

This is the logical call count, **not automatically physical connections or read capacity units**; SDKs may multiplex, batch, or cache, and engines use their own unit accounting.

Ways to bound overhead:

- Prune time buckets and skip empty buckets.
- Bound query ranges, result counts, and page sizes.
- Enforce bounded concurrency, connection pools, and overall deadlines.
- Avoid unbounded per-bucket retries.
- Use cached latest-K or materialized read projections for hot reads.
- Offload heavy reports to async jobs/analytical stores.
- For hot tenants, enforce per-tenant quotas and read fan-out budgets.

## 20. Scatter–Gather With Backpressure

~~~mermaid
flowchart TD
    A["GET latest events"] --> B["Resolve bucket keys and routing epochs"]
    B --> C["Fan-out with concurrency limit"]
    C --> D["Fetch sorted pages"]
    D --> E["Heap merge + dedupe"]
    E --> F{"Enough valid K?"}
    F -->|Not yet| G["Fetch next page from needed stream"]
    G --> D
    F -->|Yes| H["Return items + opaque cursor"]
~~~

If one bucket times out:

- **Fail the whole request** if the caller requires complete, exact results.
- **Partial response** when permitted by the API contract, explicitly returning `partial=true` and missing buckets.
- **Retry the bucket** within a bounded budget; never extend deadlines indefinitely.
- **Stale fallback** when allowed by the application, declaring data age.

Never silently return "latest 50" when the failing bucket might hold the newest event. In that case the result is **incomplete**, even if HTTP returns 200 under a different API contract.

## 21. Global Pagination Is Harder Than Single-Bucket Pagination

A cursor for a multi-bucket query typically needs:

- Query filters, sort order, and tenant identity.
- Routing epoch/bucket count applicable to the read range.
- Composite global last-emitted key with tie-breaker.
- Continuation token/last consumed key per bucket.
- **Fetched-but-unemitted items**, or an equivalent refetch rule.
- Snapshot/commit cutoff if the API promises point-in-time consistency.
- Query hash/version to prevent reusing a cursor with mismatched filters.
- Expiry, signature, and authorization checks.

Conceptual structure example:

~~~json
{
  "cursorVersion": 2,
  "tenantId": "t01",
  "queryHash": "sha256:...",
  "routingEpochs": [4, 5],
  "lastEmitted": ["2026-11-14T10:07:00Z", "evt-007"],
  "streams": {
    "hour10#b00": {"nextToken": "...", "bufferOffset": 3},
    "hour10#b01": {"nextToken": "...", "bufferOffset": 1}
  },
  "expiresAt": "2026-11-14T10:25:00Z"
}
~~~

This is merely a **pagination state pattern**. Never pass raw SDK tokens or sensitive metadata directly to untrusted clients. Use encrypted/signed opaque cursors or server-side cursor state with handles and TTLs.

Cursor size can grow with B; hundreds of streams can bloat cursor URLs. Choose server-side state when appropriate, accounting for storage, cleanup, and cursor expiry.

## 22. Cursors Must Track Fetched-But-Unemitted Items

Suppose bucket `b00` returns a page of 20 records, and the global merge emits only 3 records from `b00` before filling the user's page. If you save **the SDK next-page token after record #20** without keeping the 17 unemitted records, the next page skips those 17 records.

Three ways to handle this:

1. Store the unconsumed buffer in cursor state.
2. Advance position to the **last consumed record**, not the end of the fetched page, if the engine supports it.
3. Refetch from the composite last-emitted key using an appropriate predicate, trading duplicate reads for zero omissions.

Prove correctness across multi-stream pagination, including when a bucket exhausts pages, a token expires, and a route epoch changes mid-pagination.

## 23. Snapshots vs. Live Feeds Changing Between Pages

~~~text
Page 1 is read at 10:00:00.
New event E101 is written at 10:00:01.
Page 2 is read at 10:00:02.
~~~

If page 2 uses an offset like `skip=50`, E101 shifts older records' positions, causing duplicates or gaps. Keyset/composite-key cursors reduce some issues, yet you must specify:

- Does the API promise a **fixed snapshot** or a **live feed**?
- Should events arriving after page 1 appear on page 2?
- Should late events with `occurredAt` older than the cursor appear?
- How are deletes/tombstones between pages handled?
- Do reads across buckets share the same consistency mode?
- If the engine lacks global snapshots, is **best effort** acceptable?

A reliable high-water mark/commit cutoff can bound data that existed at page 1 time, whereas client-generated timestamps **do not create a global snapshot** if the database does not provide corresponding guarantees.

## 24. Deduplication and Uniqueness When One Event Can Land in Multiple Buckets

When each bucket is a separate key space, uniqueness of `(partitionKey, sortKey)` usually protects **only records within that exact partition**. If the same business ID can appear under two suffixes, data easily duplicates.

~~~text
event-42#b03 / evt-1001
event-42#b11 / evt-1001
~~~

At the read layer, a `seenEventIds` set can strip duplicates from responses. However, **read-time deduplication does not undo all side effects of a double-write** if that event already triggered counters, payments, webhooks, or alerts twice.

Distinguish:

| Goal | Common mechanism |
|---|---|
| Event retry does not create 2 records | Deterministic routing suffix from stable `eventId` |
| Two writers with same `eventId`: only one wins | Unique key/conditional insert within guaranteed scope |
| Same `eventId` may have moved buckets across epochs | Global ID mapping or transaction/dedup ledger |
| No duplicate items in response during migration | Deduplicate by business/event ID |
| Projections/counters do not double-count | Consumer idempotency by `eventId` |
| Different payload with same ID | Fingerprint conflict, never blind last-write-wins |

**Bucket key and business key are not always identical.** A record may use `(timeBucket, salt, eventId)` to spread load, while the application still needs to locate/lock a unique `eventId` at the business level.

## 25. Lookup by ID: Requiring Another Routing Path

If a caller knows `eventId` but not `hourBucket` or `salt`, querying all data can be expensive.

Three designs:

### 25.1. Recomputing Routing from ID

If `salt=hash(eventId)%B` and the time bucket is embedded in an immutable business ID or request metadata, lookup can recompute the key.

Condition: you must know the **routing epoch/bucket count used at write time** and the time bucket. If `eventId` does not encode time and the record lacks metadata, the hour cannot be derived on its own.

### 25.2. Directory Mapping

A mapping entry:

~~~json
{
  "eventId": "evt-1001",
  "tenantId": "t01",
  "routingEpoch": 4,
  "partitionKey": "t01#device-42#2026-11-14T10#b07",
  "sortKey": "2026-11-14T10:20:31Z#evt-1001"
}
~~~

Lookup: `Get directory by eventId → Get event by full primary key`. Costs an extra lookup/metadata record in exchange for avoiding multi-bucket scans.

Ensure the directory and record cannot diverge if a worker crashes. If the engine supports suitable transactions, write them atomically; otherwise, add repair/reconciliation and an idempotency policy.

### 25.3. Secondary Index or Projection

You can index by `eventId`. However, asynchronously updated indexes (depending on engine/mode) can lag. For APIs needing read-your-writes or using IDs for critical decisions, verify the index path's read consistency—never assume an index is always authoritative.

## 26. Distributed Counters: Many Small Counters Instead of One Hot Item

Suppose every view updates one counter:

~~~text
counter:product-1001 = 1_000_000
~~~

To avoid contending on one item, use `B` counters:

~~~text
counter:product-1001#b00 = 100_100
counter:product-1001#b01 =  99_940
...
counter:product-1001#b09 =  99_960
~~~

Each event picks a suffix. Final result:

\[
\text{views(product)}=\sum_{b=0}^{B-1}\text{counter}(product,b).
\]

Pros: writes distribute across multiple counters. Trade-offs: a logical read must read/sum multiple counters, and the result can be stale or incomplete if a bucket fails.

**Important:** a distributed counter is not automatically idempotent. A retried `viewEventId` can increment twice. If exact counts are required, use a dedup event log or appropriate idempotency mechanism. If approximate statistics suffice, the API must declare its error/aggregation policy.

### 26.1. Why Not Naively Use Distributed Counters for Hard Quotas?

If you merely check:

~~~text
SUM(available across buckets) >= requestedQuantity
~~~

and then decrement a single bucket, two clients can both see sufficient total capacity and oversell without a global atomic protocol. **Summing multiple counters** does not protect a strict invariant under concurrent writes.

Consider:

- One authoritative quota owner with conditional updates.
- Escrow/quota rights pre-allocated per bucket/region.
- Transactions/consensus matching the required scope.
- A reservation ledger and state machine with compensation.

Summing "views" is completely different from selling **the very last ticket**. The nature of the business invariant determines how far writes can be split independently.

## 27. Escrow Quotas: Giving Each Bucket Genuine Allocation Authority

An approach for a total quota of 1,000:

~~~text
Total capacity: 1000
Escrow rights:
  b00 = 150
  b01 = 150
  b02 = 150
  b03 = 150
  b04 = 150
  b05 = 150
  unallocated = 100
~~~

Each bucket may allocate only within the rights it holds. The sum of allocated plus unallocated rights must equal total capacity under the stated invariant.

Granting/rebalancing rights requires:

1. An authoritative source confirming rights transfers.
2. The source bucket stops spending transferred rights.
3. The target bucket never spends rights before receiving a valid transfer.
4. Each `transferId` is processed idempotently even across client timeouts.
5. When one bucket exhausts rights while another has surplus, rebalancing never causes overselling.
6. Under a network partition, one bucket may temporarily reject requests while quota exists elsewhere: this is the trade-off.

Escrow removes **per-request** synchronization by synchronizing **per batch of transferred rights**, without eliminating the quota conservation problem.

## 28. DynamoDB: Write Sharding via Suffix and Query Cost

A DynamoDB model for a device/day event log:

~~~text
PK = "TENANT#t01#DEVICE#device-42#DAY#2026-11-14#SALT#07"
SK = "AT#2026-11-14T10:20:31Z#EVENT#evt-1001"
~~~

The router can compute `salt=hash(eventId)%B`. On write, `PutItem` targets that exact PK/SK, optionally using conditional create-only if overwriting the same PK/SK must be prevented.

Reading all events for the day via Query:

~~~text
for salt in 0 .. B-1:
    Query(
      PK = makePk(tenant, device, day, salt),
      sortKeyRange = [start, end)
    )
merge results by (occurredAt, eventId)
~~~

This is pseudocode since the SDK has specific request and expression structures. Compared to a table scan, all target partition keys are known upfront. Still, each suffix incurs its own Query/Read capacity and pagination; also factor in projections, consumed capacity, item sizes, throttling, and maximum logical concurrency.

DynamoDB has physical partitioning, adaptive capacity, partition key distribution, and service-specific limits. **Never assert that one suffix always equals one physical partition**, or that B buckets scale write throughput linearly. If reading via a GSI, account for GSI consistency/lag and the risk of creating a new hot index key.

### 28.1. Distributed Counters in DynamoDB

A counter design with items:

~~~text
PK = COUNTER#product-1001
SK = BUCKET#00
...
SK = BUCKET#15
~~~

Because DynamoDB partitioning relies primarily on the partition key, items sharing the same PK still land under the same logical partition key, **failing the goal of write sharding**. For salting to affect routing, place it in the **partition key**, e.g.:

~~~text
PK = COUNTER#product-1001#B#00
SK = STATE
~~~

Then reading the total requires reading distinct PKs and summing. Placing the suffix in the **sort key** vs. in the **partition key** is a fundamental distinction.

## 29. Cassandra/ScyllaDB: Time Buckets Combined With Salt in the Partition Key

Example CQL schema:

~~~sql
CREATE TABLE events_by_device_hour_salt (
    tenant_id text,
    device_id text,
    hour_bucket text,
    salt int,
    occurred_at timestamp,
    event_id text,
    event_type text,
    payload text,
    PRIMARY KEY (
        (tenant_id, device_id, hour_bucket, salt),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id DESC
);
~~~

In this model, the partition key is the **four-tuple** `(tenant_id, device_id, hour_bucket, salt)`. When querying:

~~~sql
SELECT occurred_at, event_id, event_type
FROM events_by_device_hour_salt
WHERE tenant_id = 't01'
  AND device_id = 'device-42'
  AND hour_bucket = '2026-11-14T10'
  AND salt = 7
  AND occurred_at >= '2026-11-14T10:15:00Z'
  AND occurred_at <  '2026-11-14T11:00:00Z'
LIMIT 50;
~~~

Query the relevant `salt` values and merge in the application to view the entire device/hour. Do not assume CQL automatically reads **all partition keys** just because prefix columns were supplied. Limits of `IN`, `ALLOW FILTERING`, clustering order, and server paging vary by schema/version; avoid using full scans in place of controlled fan-out.

### 29.1. TTL, Tombstones, and Multi-Bucket Reads

With TTL/retention, each bucket can accumulate tombstones and compaction costs. Scanning 16 tombstone-heavy buckets can be far heavier than reading a compact list of live records. Write-heavy workloads with short TTLs must monitor read latency, tombstone warnings, and disk/compaction backlog.

Choosing large time buckets to cut partition count risks oversized partitions. Choosing tiny ones increases metadata/bucket fan-out. The sweet spot depends on volume per key, item size, query windows, and repair/retention policies.

## 30. MongoDB: Document Bucketing and Shard-Key Salting Are Different Techniques

MongoDB can use the "bucket pattern" in the sense of **packing multiple events into one document** to reduce document/index entries when appropriate:

~~~javascript
{
  _id: "device-42#2026-11-14T10#batch-001",
  deviceId: "device-42",
  hour: "2026-11-14T10",
  items: [
    {eventId: "e1", occurredAt: ISODate("2026-11-14T10:01:00Z")},
    {eventId: "e2", occurredAt: ISODate("2026-11-14T10:02:00Z")}
  ],
  count: 2
}
~~~

This is **grouping data inside documents**; it reduces index/metadata overhead, yet if every writer `$push`es into the same document, that bucket document becomes a **hot document** and grows continuously. You need size limits, rollover, concurrency control, and update rules.

Adding a **suffix to the partition/shard key** is different:

~~~javascript
{
  tenantId: "t01",
  deviceId: "device-42",
  hourBucket: "2026-11-14T10",
  salt: 7,
  eventId: "evt-1001",
  occurredAt: ISODate("2026-11-14T10:20:31Z")
}
~~~

A query index serving bucket reads:

~~~javascript
db.events.createIndex({
  tenantId: 1,
  deviceId: 1,
  hourBucket: 1,
  salt: 1,
  occurredAt: -1,
  eventId: -1
});
~~~

This is a **query index example**; it does not configure collection sharding by itself. To spread writes across shards, **the actual shard key must separate hot values**; if the shard key is only `tenantId+deviceId` without an effective dispersal component, writes for the same device still hit one shard even though `salt` is stored in the document.

MongoDB hashed sharding also cannot split a single ultra-hot shard key value: hashing the same value yields the same output. Verify range/hashed/compound shard-key semantics and query targetability in your MongoDB version.

## 31. Redis Cluster: Hash Tags Can Accidentally Funnel All Suffixes Into One Slot

Redis Cluster uses hash slots to distribute keys. With keys:

~~~text
events:{event-42}:b00
events:{event-42}:b01
events:{event-42}:b02
~~~

The braced substring acts as the hash tag; sharing `{event-42}` routes all keys to **the same hash slot**. Despite suffixes outside the tag, writes **fail to distribute as intended**.

A slot-dispersing layout can put the salt inside the tag:

~~~text
events:{event-42-b00}:data
events:{event-42-b01}:data
events:{event-42-b02}:data
~~~

However, once keys span multiple slots, Redis Cluster multi-key operations/scripts/transactions face different constraints; you cannot arbitrarily execute a single Lua script atomically across suffixes in different slots.

For counters:

~~~text
INCR views:{product-1001-b03}:count
INCR views:{product-1001-b10}:count
~~~

Reading the total requires GETting all buckets and summing. If an exact total is needed under concurrent writes, evaluate snapshot/read consistency/atomicity—do not treat summing replies from different instants as a global transaction.

### 31.1. Which Counters Fit Redis Best?

Counters like page views, hit metrics, or approximate analytics generally suit distributed buckets and eventual summing. Hard quotas (last coupon, last ticket) require stronger invariants and cannot be safely enforced simply by summing keys across Redis slots without a coordination protocol.

## 32. Search Engines: Routing and Time-Based Indices

In search engines with index partitioning/shard routing, a hot routing key concentrates writes onto one shard. Adding a routing suffix to spread writes means querying all data for a user/event may need to target multiple shards/routing values.

Conceptual example:

~~~text
index = events-2026-11-14
routing = device-42#salt-07
documentId = evt-1001
~~~

Looking up by `documentId` without knowing the routing may require broadening query scope or consulting a directory. Daily time indices bound history, yet do not fix a hot routing value within the current day.

Search engines also have refresh/segment merges and indexing visibility distinct from a transactional source DB. Never use a potentially stale search index as the authority for inventory holds or payments. Aggregated top-K search results incur coordinator merge, shard fan-out, and heap/sort costs; consult your product's routing and shard-sizing guidance.

## 33. Multi-Tenant: Bucketing Does Not Replace Tenant Isolation

One huge tenant can create hot keys while other tenants stay normal. A key:

~~~text
PK = tenantId#deviceId#hour#salt
~~~

scopes data clearly, yet you still need:

- Per-tenant write/read quotas so one tenant cannot exhaust shared capacity.
- Per-logical-request fan-out limits and per-tenant concurrency caps.
- Per-tenant TTL/retention and data access control.
- Tenant-specific bucket counts if workloads differ widely, paired with routing metadata.
- Safeguards against cross-tenant leaks through directories, cursors, caches, or result merges.
- Actual shard placement verification: do hot tenants still land on the same physical node?
- Never treat a salt as a security control or authorization boundary.

If each tenant has its own bucket count, all writers/readers must know the exact `B(tenant, epoch)`; stale metadata causes writes to wrong buckets or incomplete reads.

## 34. Changing Bucket Count: You Cannot Just Edit a Config Variable

Initially:

~~~text
Routing epoch 1:
  B = 8
  salt = hash(eventId) % 8

After upgrade:
  Routing epoch 2:
  B = 32
  salt = hash(eventId) % 32
~~~

If you simply change B from 8 to 32, events written under B=8 sit at different addresses than B=32 computes. **Never lose the read path for older data.**

Migration patterns:

1. **New writes use the new epoch, old writes stay in the old epoch.** Readers query both epochs for time ranges still holding data.
2. **Gradually backfill old data** into new buckets with event-ID dedup and checkpoints.
3. **Directory mapping** stores each event's actual epoch and bucket.
4. **Controlled dual-write** only once idempotency, reconciliation, and an authoritative source rule exist; otherwise writes multiply, counters double, and duplicates appear.
5. **Rebuild read projections** for frequent queries instead of forcing all readers to scan both layouts forever.

### 34.1. Routing Epochs and Old Clients

When multiple service versions run concurrently, determine:

- Are old writers still allowed to write epoch 1?
- At epoch switch, how are old writers fenced/disabled?
- Do new readers query all epochs still holding data?
- Are cursors issued under epoch 1 still usable?
- If backfill runs concurrently, are cross-epoch duplicates prevented?
- Before retiring an old epoch, is there proof all records moved or expired?

Migration is not merely a performance task; it affects lookup correctness, retries, and visibility.

## 35. Dual-Read During Transition

For a period, the system may need to read both old and new layouts:

~~~text
Old layout (epoch 1): B=8
New layout (epoch 2): B=32

Logical query:
  Query 8 old buckets
  Query 32 new buckets
  Merge + dedupe by eventId
~~~

Fan-out grows from 8 or 32 up to **40** during transition. Include this in your capacity budget/migration rollout. Use time/epoch pruning so reads do not open 40 queries once epoch 1 data has ended at a known boundary.

An event can appear in both layouts during backfill/dual-write. **Response deduplication** uses the business ID, while aggregate sums must avoid counting both copies. Pick one source by epoch/version, or run movements/aggregates through an idempotent process.

## 36. Ending a Migration Requires Explicit Criteria

Do not delete old buckets simply because the system "looks fine." Require proof:

- All writers moved to the new epoch or were fenced.
- Backfill completed per checkpoints, counts, and payload digests.
- New data written during migration has no gaps.
- Readers no longer depend on the old epoch via active cursors.
- Retries using older business IDs still resolve outcomes.
- Projections/search/analytics have converged.
- Backup/PITR and restore runbooks understand the new layout.
- Old-data TTL/retention executes safely.
- Old buckets may be deleted only after business obligations are confirmed complete.

For append-only data with short retention, letting old buckets expire naturally can replace full backfill. For long-lived transactional data, use a directory or verified migration.

## 37. Measuring Bucket Skew

"Having 32 buckets" does not prove traffic is evenly split. Measure `writesPerBucket` and `bytesPerBucket` over short intervals (e.g., 1 minute and shorter peak windows).

Directional metrics:

\[
\text{Skew ratio} =
\frac{\max_i(\mathrm{writesPerBucket}_i)}
{\frac{1}{B}\sum_i \mathrm{writesPerBucket}_i}
\]

If 16 buckets average 500 writes/s yet the hottest bucket gets 2,000 writes/s:

\[
\text{Skew ratio}=2{,}000/500=4.
\]

This indicates one bucket carries 4x average load. Yet the number alone does not identify the cause:

- Does the hash input have enough entropy?
- Does a random function/seed have a bug or truncated entropy?
- Are some buckets under-routed due to a partial rollout?
- Are two logical buckets placed on the same node/shard leader?
- Is there a retry storm on a few business IDs?
- Is `writesPerBucket` under-sampled or double-counted?
- Is one tenant/hot event driving asymmetric load?

### 37.1. Report Both Physical and Logical Skew

| Measurement level | Example metric | What it reveals |
|---|---|---|
| Logical buckets | Requests/s per suffix | Is the routing algorithm balanced? |
| Partition keys | Requests/s per full partition key | Which key is hot? |
| Physical owners | CPU/disk/network/request p99 per node/shard | Is capacity truly distributed? |
| Tenant | Writes/reads per tenant | Who is affected by a hot tenant? |
| Query fan-out | Buckets touched / logical GET | Cost of the read path |
| Business outcome | Missing/duplicate events | Is correctness intact? |

If suffixes distribute evenly across 32 buckets yet the engine places all 32 onto one physical owner, logical skew looks clean while the physical hotspot persists. Observe **both layers**.

## 38. Beware Poor Hash Inputs and Uneven Distributions

Several seemingly plausible rules cause skew:

~~~text
Bad idea A:
  salt = hash(deviceId) % 16
  -> all events from one hot device share the same suffix

Bad idea B:
  salt = (timestampSecond % 16)
  -> bursts within the same second pile into one bucket

Bad idea C:
  salt = random() but every process restarts with the same seed
  -> distributions collide if RNG is misconfigured

Safer candidate:
  salt = stableHash(immutableEventId) % 16
  -> retries of the same event hit the same bucket
~~~

If `eventId` is sequential, a well-dispersing stable hash helps more than taking trailing digits; yet strong cryptographic hashing is not strictly required for load balancing.

A vital condition: **the hash input must differ across writes you intend to separate**. For counters, you can use a business event ID; for workflows updating a single authoritative item, you cannot spawn "multiple independent items" while keeping single-item semantics intact.

## 39. Minimum Observability for Bucketed/Salted Systems

| Category | Metrics to watch |
|---|---|
| Write distribution | Writes/s, throttles, conflicts per bucket |
| Physical balance | CPU/memory/disk/IOPS per node/shard |
| Query expansion | Buckets/query, subrequests/query |
| Read cost | Read capacity, bytes returned, records examined |
| Tail latency | Write p50/p95/p99 and **logical GET** |
| Merge | Merge CPU time, heap/buffer memory, candidate/result ratio |
| Pagination | Cursor size, expiry, retries, pages per stream |
| Consistency | Duplicate IDs, missing data, out-of-order events |
| Routing | Bucket epoch, config drift, hash algorithm version |
| Migration | Old/new reads, backfill progress, dual-write conflicts |
| Tenant fairness | Hot tenants, per-tenant read fan-out, rate limiting |
| Storage lifecycle | Bucket sizes, TTL backlog, tombstones/compaction |
| Failures | Partial query failures, slow buckets, per-bucket timeouts |

A tracing span for a logical GET might look like:

~~~text
GET latest events for device-42 (requested K=100)
  routing lookup            2 ms
  bucket count              16
  scatter bucket queries   19 ms (max child)
  extra page fetches        8 ms
  merge + dedupe            4 ms
  serialization             2 ms
  total observed           35 ms
~~~

Numbers are illustrative. Measure real durations and parallel overlap; never sum overlapping child spans as if they ran sequentially.

## 40. Benchmarks Must Compare Both Writes and Reads on the Same Workload

An experiment measuring only insert throughput for B=1 vs. B=16 might conclude "B=16 is better," while reading latest-100 runs several times slower or blows past the read capacity budget.

Scenario matrix:

| Option | Key layout | Expectation |
|---|---|---|
| A | Single partition key, no bucket | Simple reads, prone to hot key |
| B | Daily bucket, no suffix | Bounds history, current-day key still hot |
| C | Hourly bucket, 8 suffixes | Splits hot writes, 8/hour fan-out |
| D | Hourly bucket, 32 suffixes | Further splits writes, 32/hour fan-out |
| E | Hourly bucket, 16 suffixes + latest-K projection | Bucketed writes, fast GET via projection |

For every option, hold constant:

1. Same payload and business event IDs.
2. Same tenant/device count, with one **hot device** distinct from normal peers.
3. Same read/write ratio and range queries.
4. Same durability/replication/consistency mode.
5. Equivalent retention/indexing settings.
6. Ramp-up load plus a high burst window.
7. Warm/cold cache runs and post-TTL/compaction runs if relevant.
8. Runs long enough to surface background operations, not just the first 10 seconds.
9. Both technical failures and business duplicates/missing records.
10. Recorded config/version/topology for reproducibility.

### 40.1. Result Table to Collect

| Metric | A | B | C | D | E |
|---|---|---|---|---|---|
| Achieved writes/s | Measure | Measure | Measure | Measure | Measure |
| Write p99 | Measure | Measure | Measure | Measure | Measure |
| Throttled writes | Measure | Measure | Measure | Measure | Measure |
| Logical GET p99 | Measure | Measure | Measure | Measure | Measure |
| Subqueries/GET | Measure | Measure | Measure | Measure | Measure |
| Read capacity/GET | Measure | Measure | Measure | Measure | Measure |
| Max bucket skew | Measure | Measure | Measure | Measure | Measure |
| Merge CPU/memory | Measure | Measure | Measure | Measure | Measure |
| Duplicate/missing IDs | Measure | Measure | Measure | Measure | Measure |
| Disk/index/storage footprint | Measure | Measure | Measure | Measure | Measure |

Never fabricate benchmark numbers. Conclusions must state **when each design excels**, not just name a single "winner."

## 41. Query Correctness When a Bucket Fails or Events Arrive Late

Test case:

~~~text
Bucket b00: E1 at 10:09
Bucket b01: E2 at 10:08
Bucket b02: E3 at 10:10
Bucket b03: TIMEOUT
Request latest 2.
~~~

If `b03` holds an event at 10:11, returning `E3/E1` as "global latest 2" is wrong. The API can choose to:

- Fail the query and return an error with retryable metadata.
- Return partial results with explicit missing-data markers, not labeled "complete newest."
- Serve a cached materialized result with a separate freshness/coverage contract.
- Wait for `b03` within a global deadline and retry within bounds.

**Partial success is a feature that must be designed**, not a hidden side effect of timeouts.

Late-event test:

~~~text
10:15 ingestion: E100 occurredAt=10:02
User already read page 1 (cutoff occurredAt=10:10)
User reads page 2 at 10:16
~~~

Depending on keyset cursor and snapshot contracts, E100 may appear on page 2, be skipped, or appear on a refreshed/new query. You cannot simultaneously promise a fixed snapshot and read live events arbitrarily without valid transaction snapshots/cutoffs.

## 42. Optimizing Reads With Materialized Views/Projections

When events are write-heavy yet GET latest-100 is very frequent, one pattern is:

~~~mermaid
flowchart LR
    A["Event writes to multiple suffix buckets"] --> B["Event log / CDC / Outbox"]
    B --> C["Latest-K materialized projection"]
    C --> D["Fast GET latest K"]
    A --> E["Historical range queries"]
~~~

A read projection can maintain top-K per device or per tenant/time window. Benefit: no B-bucket fan-out on every latest read.

Trade-offs exist:

- Projection updates can lag behind new writes.
- Duplicate events must be deduplicated by event ID.
- Out-of-order events must merge by a stable sort key/sequence.
- If a projection key is too hot, it can become a hot item itself.
- Rebuilding from source requires RTO planning, source/CDC retention, and version control.
- The API must declare whether this is *eventual latest* or carries read-your-writes guarantees.
- Projections can be lost on failure; they can be rebuilt, though GETs may be degraded meanwhile.

Choose a projection when **read volume × fan-out cost** exceeds projection maintenance cost, or when read SLOs cannot be met via scatter–gather.

## 43. Optimizing Reads With Hierarchical Buckets

Instead of querying 256 suffixes across a time period, use a hierarchical structure:

~~~text
Raw event buckets:
  device#hour#salt (64 suffixes)

Read summaries:
  device#minute -> count/min/max / top items
  device#hour   -> compact ordered digest
  device#day    -> aggregate statistics
~~~

APIs read overviews from summaries and fan out to raw buckets only on drill-down. Yet summaries are not automatically complete sources for detailed queries:

- A count summary cannot return full event payloads.
- A global latest-K summary must track up to what watermark it is current.
- Aggregations can double-count during event replay unless idempotent.
- Recomputing/backfilling when source events are edited/deleted needs a policy.

**Hierarchical buckets** differ from adding arbitrary indexes: every tier needs clear semantics and freshness contracts.

## 44. Hotspots Shifting to the Metadata/Cursor Service

When splitting a hot data key into buckets, applications often add a directory:

~~~text
device-42 -> active bucket list, routing epoch, next bucket
~~~

If every write **updates the directory on every request**, the directory becomes the new hot key. A better design keeps routing epochs/configs **rarely changing** and lets writers compute salts deterministically, consulting the directory only on epoch changes or required lookups.

Pitfalls:

- Stale directory on a writer causes writes to the wrong epoch.
- Routing metadata caches must not outlive rollout policies.
- A global sequence counter for round-robin salting introduces new contention.
- Server-side cursor state can blow up RAM if each GET holds hundreds of stream buffers.
- A read coordinator lacking bounded concurrency can DDoS its own database.

Every time you "add a metadata layer to solve a problem," check whether you **shifted the hotspot** onto the new layer.

## 45. Per-Tenant Bucket Counts: Adaptive Yet Complex

A multi-tenant application:

~~~text
Small tenant:  1 bucket/time period
Medium tenant: 8 buckets/time period
Large tenant:  64 buckets/time period
~~~

Benefit: small tenants keep simple reads while large tenants sustain heavy write load. However, routing is no longer a global constant.

You need:

- Metadata `(tenant, time period, epoch, B, hashAlgorithmVersion)`.
- Writers and readers sharing the same routing contract.
- Safeguards against thrashing B on short-term traffic blips.
- Policies for increasing bucket count at clean time boundaries.
- Visibility into active bucket counts and physical placement.
- Safe key and cursor migration.
- A `B_max` cap so a tenant never gets 10,000 buckets making GET prohibitively expensive.

Adaptive bucketing helps when tenant workloads vary dramatically, yet should not be deployed before **a simple fixed B** has been benchmarked and its limits proven.

## 46. Common Misconceptions

| Misconception | Why it is wrong | Correct approach |
|---|---|---|
| "Adding a suffix to any field spreads writes" | The engine may route solely by partition/shard key | Verify actual key ownership |
| "Hashing `deviceId` spreads events for that device" | The hash input never changes | Hash `eventId`/`intentId` |
| "Daily time buckets automatically fix hot writes" | All of today's writes still hit one key | Add a salt if the current bucket runs hot |
| "Application bucket = physical partition" | The engine may co-locate buckets under one owner | Measure physical placement |
| "Random suffixes are automatically idempotent" | Retries can land in different buckets | Stable hash/directory |
| "Unique keys per bucket ensure system-wide uniqueness" | Same business ID can appear in another bucket | Global ledger/mapping |
| "B=32 always doubles throughput over B=16" | Throttling/shared resources/skew can cap gains | Benchmark |
| "Read latest K: take K/B from each bucket" | One bucket can contain all top-K items | Proper heap merge |
| "Per-bucket SDK cursors alone are sufficient" | Fetched-but-unemitted items can be lost | Buffer/refetch logic |
| "Offset pagination is stable under concurrent writes" | Inserts shift offsets | Keyset/snapshot contract |
| "Even if one bucket times out, it's still global latest" | The failing bucket could hold the newest item | Explicit partial/fail contract |
| "More buckets always make reads faster" | Fan-out/candidates/merge overhead grow | Monitor logical GET p99 |
| "Redis hash tags are just text labels" | Hash tags co-locate keys into one slot | Check slot routing |
| "`$push` into a document bucket is always optimal" | Hot document/size limits | Rollover/concurrency |
| "A DynamoDB suffix in the sort key splits the partition key" | PK stays unchanged | Place suffix in the partition key |
| "CQL `WHERE` without salt reads all salts fine" | Partition key is incomplete | Controlled fan-out |
| "GSIs/search are always as fresh as the primary source" | Projections can lag | Revalidate on critical business decisions |
| "Changing B in config is all it takes" | Older items remain in the old epoch | Versioned routing/migration |
| "Read-time dedup is enough for counters" | Aggregates still double-count | Idempotent effects/aggregation |
| "Bucketed counters protect the last ticket" | Summing across keys is not atomic | Escrow/conditional quota owner |
| "Low average CPU means no hot key" | One owner may be saturated | Per-key/per-node metrics |
| "More buckets have zero storage overhead" | Indexes/metadata/empty reads grow | Cost model |

## 47. Exercise A — Choosing Keys for a Very Hot Device

**Context:** an IoT platform receives 2,000 events/second from `device-42`, each ~1 KiB logical payload, with 30-day retention. The API has two paths:

- Write an event by ID with event time.
- Read the latest 100 events within the last 2 hours.

Tasks:

1. Compute the event count and logical size of a 1-hour bucket, excluding indexes/replication.
2. Explain why `PK=deviceId#day` can still be a hot key.
3. Design `PK=tenantId#deviceId#hour#salt` with 8 and 32 salts.
4. Describe the stable hash input and how retries for the same event hit the same bucket.
5. For a 2-hour query, compute the maximum number of bucket keys to inspect.
6. Propose a global latest-100 algorithm that stays accurate even if one bucket holds over 100 of the newest events.
7. List the state required inside the cursor.
8. If B increases 8→32 at an hour boundary, which epochs must readers know?
9. Give one metric to detect bucket skew and one metric for read cost.
10. If one bucket times out, what response types may the API return?

## 48. Exercise B — Choosing Between Fixed and Adaptive Buckets

An analytics system has:

~~~text
Tenant A: 100 events/second
Tenant B: 1,000 events/second
Tenant C: 50,000 events/second
~~~

Suppose an illustrative benchmark shows one bucket safely handles 800 writes/second at the required SLO. Tasks:

1. Compute the lower-bound bucket count for each tenant.
2. Choose headroom and explain why that result is not a capacity guarantee.
3. Evaluate whether read-heavy Tenant A should use 64 buckets.
4. Propose a metadata layout for per-tenant bucket counts.
5. Outline how to raise bucket counts while keeping older data readable.
6. Compute subquery rate when Tenant C has 64 buckets and 400 GET/s.
7. Compare fan-out reads against a materialized latest-100 projection.
8. Explain why hashing `tenantId` alone does not solve Tenant C's hotspot.

## 49. Exercise C — Counters and Quotas Are Not the Same

Given two data items:

~~~text
views:product-1001 = view count (can be eventually consistent)
tickets:event-42 = remaining tickets (must never oversell)
~~~

Tasks:

1. Design 16 view counters and how to merge them on GET.
2. How do you prevent double-counting when an event is redelivered?
3. If you only check `SUM(available buckets)` and then decrement one bucket, trace the race leading to overselling.
4. Design escrow rights or an authoritative conditional update.
5. When one bucket exhausts its rights while another has surplus, how should the system respond?
6. When transferring quota between buckets, what must `transferId` guarantee?
7. If a bucket loses data, can the counter be rebuilt from an event ledger?
8. Can the RPOs of views and tickets differ?

## 50. Exercise D — Merged Reads and Cursors

Three streams sorted DESC by timestamp:

~~~text
b00: (9,A), (8,B), (3,C)
b01: (10,D), (7,E), (4,F)
b02: (9,G), (6,H), (2,I)
~~~

Assume tie-breaking by event ID in descending order.

1. Write out the global top-5 by hand.
2. Trace each heap pop/push step.
3. Why is taking 2 items/bucket not guaranteed to cover top-5 in general?
4. If `b00` fetched 3 items yet emitted only 1, what must the cursor retain?
5. If a new event `(11,J)` is written before page 2, how can offset pagination fail?
6. If `b02` times out, may the result be called "complete top-5"?
7. State the heap merge complexity for B streams and K results.
8. If reading 24 buckets at 400 logical GET/s, compute the theoretical subquery rate.
9. Name two ways to reduce fan-out without sacrificing correctness.
10. When B changes between two pages, how can a cursor still resume safely?

## 51. Self-Check Questions

1. How do a hot key and a hot node differ?
2. When does adding machines fail to fix a hot partition?
3. Does an application bucket always match a physical partition?
4. What does time bucketing solve, and what does it leave unsolved?
5. What rollover metadata does count-based bucketing require?
6. How do random and deterministic suffixes differ on retries?
7. Does a deterministic hash of `deviceId` spread events of that device?
8. Why is the minimum bucket count from write throughput only an estimate?
9. Why must bucket count consider both accumulated data and peak write rate?
10. How does a total-order sort key assist merging?
11. What is the heap complexity of a k-way merge?
12. Why can `LIMIT K/B` per bucket be wrong?
13. How can you read across multiple time buckets without querying all history?
14. How does fan-out impact read p99 and capacity?
15. When is returning partial results acceptable?
16. What information does a multi-bucket cursor require?
17. What bug occurs if fetched-but-unemitted items are discarded?
18. Does keyset pagination automatically provide a global snapshot?
19. Where must an event ID appearing under two suffixes be deduplicated?
20. What cost does directory mapping introduce while solving ID lookups?
21. Do sharded counters enforce hard quotas?
22. In which scenarios do escrow rights protect invariants?
23. Why must a DynamoDB suffix affect the partition key to distribute load?
24. Why do CQL queries usually require the full partition key including salt?
25. How does MongoDB document bucketing differ from shard-key salting?
26. Can Redis Cluster hash tags accidentally pack suffixes into one slot?
27. When changing B=8 to B=32, how is older data found?
28. How does dual-read migration temporarily raise fan-out?
29. Why must hash skew and physical placement skew be measured separately?
30. What costs does a materialized latest-K projection save, and what risks does it add?

## 52. Summary: Relieve Hot Writes While Paying for Merged Reads

**Time bucketing** helps manage partition size and historical scope. **Adding a salt/suffix to the partition or shard key** can spread write-heavy workloads across multiple data-ownership units. Both techniques are often combined when a device/tenant/event has both large accumulated volume and very high write traffic.

However, every added suffix can turn one logical read into many physical reads, increasing **scatter–gather RPCs, read capacity, merge CPU, tail latency, cursor complexity, deduplication, and migration effort**. Picking B solely from write throughput is insufficient; measure logical GET p95/p99, fan-out, skew, cost, and correctness as well.

Workflow to apply:

~~~text
1. Measure the exact hot key and physical owner.
2. List write/read access patterns and business invariants.
3. Choose time/size buckets to bound data volume.
4. Derive suffixes from stable event/intent IDs when writes must spread.
5. Verify the suffix actually affects routing/partition ownership.
6. Estimate bucket count from peak writes, headroom, and skew.
7. Design ordered per-bucket streams, k-way merges, and pagination.
8. Define partial failures, snapshot/visibility, and idempotency.
9. Benchmark both write throughput and read fan-out.
10. Maintain routing epochs and migration/recovery plans when changing bucket counts.
~~~

There is no single "best" bucket count for every NoSQL system. A successful design **genuinely disperses the hotspot, preserves business invariants, and still returns complete, properly ordered reads meeting SLOs at controlled cost**.
