# Oversized Keys, Heavily Accessed Keys, and Load Concentration Risks in Redis

## 1. Problems That Start in Key Design

Redis is a key–value data store supporting multiple data types: String, Hash, Set, Sorted Set, List, and Streams. One key might store a String of a few bytes, a Hash with millions of fields, or a large Sorted Set powering a leaderboard. Conversely, a key storing only a few bytes can still handle tens of thousands of requests per second.

In the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, key design must serve caching, TTL, persistence, replication, clustering, and Java clients. As data volume or traffic grows, an unexamined key choice can saturate server CPU, inflate tail latency, waste memory, congest the network, slow down recovery, or push all load onto a single Redis primary.

**Three issues to distinguish:**

| Concept | Nature | Example | Primary Risk |
|---|---|---|---|
| **Big key** | A key holding a very large value, many elements, or a large memory footprint | `HSET tenant:42:users ...` creating a Hash with millions of fields | Full-data commands run slowly, return huge responses, and take heavy resources to delete/migrate |
| **Hot key** | A key accessed far too frequently relative to a node's processing capacity | `GET price:flash-sale:42` receiving most requests of a campaign | CPU/network saturation, command queueing, rising response times |
| **Hot shard / hot node** | One primary bearing most of the data or command volume in a multi-shard system | Many keys sharing hash tag `{tenant42}` landing in one slot | Adding other nodes does not relieve the concentrated bottleneck |

These three phenomena can happen independently or simultaneously. A large key is not necessarily heavily accessed; a hot key is not necessarily large; a hot shard can consist of thousands of small keys sharing load. **A key that is both big and hot** is especially dangerous because every request is expensive and happens continuously.

### Learning Objectives

After this lesson, you will be able to:

1. Identify big keys, hot keys, and hot shards using both application and Redis signals.
2. Understand impacts on command latency, RAM, network, AOF/RDB, replication, and Cluster.
3. Safely use `MEMORY USAGE`, `SCAN`, `SLOWLOG`, and per-shard metrics.
4. Choose data-structure redesigns, key partitioning, local caching, response limits, and cache stampede prevention.
5. Analyze trade-offs in atomicity, querying, TTL, aggregation, and consistency when splitting keys.

## 2. What Makes a Key a Big Key?

A key is considered a *big key* when its **size or element count** is large enough to cause problems for the current load, hardware, and command patterns. Redis has no universal threshold fitting every system: 2 MiB of data may be acceptable for a rarely accessed background job, yet completely unsuitable if every HTTP request `GET`s and transfers it over the network.

Big keys have at least two dimensions:

- **Memory footprint:** includes payload, metadata, and internal structure overhead. `MEMORY USAGE key` estimates this; for nested structures, the `SAMPLES` option trades accuracy against measurement cost.
- **Element count or response size:** a Hash with many fields, a Sorted Set with many members, a long Stream, or a giant List causes full-scan commands to generate high CPU/response sizes even if each individual element is tiny.

| Data Type | Logical Size Check | Operations Prone to Heavy Work |
|---|---|---|
| String | `STRLEN key` (bytes) | `GET` returning whole String, overwriting large Strings |
| Hash | `HLEN key` (field count) | `HGETALL`, `HKEYS`, `HVALS` |
| Set | `SCARD key` (member count) | `SMEMBERS` and large-set operations |
| Sorted Set | `ZCARD key` (member count) | Unbounded `ZRANGE`, `ZRANGE ... WITHSCORES` on large sets, union ops |
| List | `LLEN key` (element count) | `LRANGE key 0 -1`, operations traversing many elements |
| Stream | `XLEN key` (entry count) | Wide range reads, storing Streams without a trim policy |

Logical counts do not replace actual RAM bytes. Two Hashes with 100,000 fields each can use drastically different amounts of RAM due to field-name lengths, value lengths, internal encoding, and overhead. Similarly, *short String keys* do not automatically save memory if you end up creating millions of separate keys.

### 2.1. Why Do Commands on Big Keys Cause Slowdowns?

Redis executes most data commands on a primary sequentially on the main processing path. Commands processing millions of elements or preparing massive responses can make other commands wait. The table below shows general tendencies; exact complexity depends on the command and Redis version:

| Command | Primary Behavior | Risk |
|---|---|---|
| `GET big:string` | Returns entire String | Huge response, copying/serialization, network and client buffer congestion |
| `HGETALL huge:hash` | Returns all fields and values | CPU and response size scale with field count; raises tail latency |
| `SMEMBERS huge:set` | Returns all members | Heavy RAM usage for response; lengthens service time |
| `LRANGE huge:list 0 -1` | Reads the entire list | Large response and application receives unneeded data |
| `ZRANGE huge:zset 0 -1` | Reads many ordered elements | Cost scales with number of members returned |
| `DEL huge:key` | Deletes key and may free large structure on command thread | Can cause latency spikes |
| `UNLINK huge:key` | Removes key from keyspace then frees memory asynchronously when eligible | Usually reduces blocking time, though background freeing load remains |

`HSCAN`, `SSCAN`, `ZSCAN`, and `SCAN` break scanning into smaller calls, **but do not shrink a big key into a small one**. They help avoid returning all data in one response and crowding work into one command. If a single key holds too much data, you still need to redesign key partitioning or retention policies.

### 2.2. Consequences Beyond Latency

Big keys can trigger cascading effects:

- **Memory pressure:** large keys consume a substantial share of RAM. With eviction enabled, hot keys may be evicted because huge low-value keys sit around, or the whole workload suffers memory pressure.
- **Persistence:** RDB snapshots and AOF rewrites process dataset state. During fork and copy-on-write, writes touching many memory pages can raise peak memory; exact effects depend on configuration and write volume.
- **Replication/failover:** full resynchronizations or large writes increase network traffic, replica initialization time, and lag; failover duration (RTO) on massive datasets must also be weighed.
- **Deletion, expiration, migration:** freeing or transferring large values between nodes can trigger spikes, especially for frequently updated keys.
- **Application heap:** a massive `HGETALL` response can allocate many Java objects, drive up garbage collection, and trigger application OOM even before Redis runs out of RAM.

## 3. Hot Keys: Tiny Data, Massive Request Volume

A key is *hot* when its request rate or operation cost exceeds the desired load distribution. A 20-byte String hit continuously by `GET` can still be a hot key despite having zero size issues.

Example of a flash-sale product price:

```text
                    40,000 requests/sec
App instance A ───┐
App instance B ───┤
App instance C ───┼─── Redis primary ── GET product:42:price
App instance D ───┘

Value in Redis: "99000" (very small)
Yet all requests contend for the same primary's resources.
```

**Hotness is not just QPS.** At the same 10,000 commands/sec, `GET` on a small String costs far less than `HGETALL` on a large Hash. Monitor together: request rate per key/key group, command type, average payload, CPU, network throughput, p95/p99 latency, and the key's location in Cluster.

A quick estimate of network pressure: **50,000 GETs/sec × 3 KiB per response ≈ 146.5 MiB/sec of payload data**, before protocol framing, TCP overhead, and other traffic. When those requests all hit one primary, adding more Java threads only increases resource contention.

### 3.1. Hot Reads and Hot Writes Require Different Solutions

| Load Type | Example | Common Mitigation Approaches |
|---|---|---|
| **Hot read** | Reading config, prices, feature flags, dashboard stats | In-process caching, request coalescing, appropriate TTL, replica reads if staleness is acceptable |
| **Hot write** | `INCR page:view:today`, updating a shared leaderboard | Partition counters/collections, batch updates if business allows, distribute across multiple primaries |
| **Hot mixed read/write** | Balances/stock read and mutated continuously | Analyze consistency requirements first; consider changing data domain, queues, or authoritative store |
| **Big + hot** | A large Hash hit by `HGETALL` on every request | Bound responses and split the data model first; then reduce request rate |

**There is no absolute QPS threshold** for a hot key. For the same key and config, thresholds shift with CPU, network, I/O, persistence, command complexity, and other workloads on the node. The right gauge is **measured load against SLOs and capacity**.

### 3.2. Hot Keys and Cache Stampede Are Related Concepts

Cache stampede (*thundering herd*) occurs when many requests suffer a cache miss simultaneously—for example, when a TTL expires—and concurrently query the database and rewrite the same key:

```text
Hot key's TTL just expired
             |
  1,000 concurrent GETs -> nil
             |
  1,000 concurrent database queries
             |
  Database and Redis suffer a sudden load spike
```

A hot key is a **high-frequency access pattern**. A stampede is a **burst of load from many requests regenerating data concurrently**, which can affect a hot key or a group of keys expiring together. Do not label every hot key scenario a cache stampede.

## 4. Hot Shards and Load Concentration in Redis Cluster

Redis Cluster distributes keys across **16,384 hash slots**, assigned to primaries. By default, slots are hashed from the key name; when a key has a valid `{...}` hash tag, Redis uses only the substring inside the braces to compute the slot.

Example:

```text
order:{tenant-42}:1 ─┐
order:{tenant-42}:2 ─┼── same hash tag -> same slot -> same primary
cart:{tenant-42}:8  ─┘

order:{tenant-43}:1 ───── different hash tag -> may map to another slot / primary
```

Hash tags are useful when multiple keys must reside in the **same slot** for transactions, Lua scripts, or multi-key commands in Cluster. However, if every key for a massive tenant carries `{tenant-42}`, adding more nodes cannot automatically spread that tenant's keys: a single slot belongs to one primary at any time.

### 4.1. Designs That Cause Load Concentration

- **Overly broad hash tags:** tagging every key with `{global}` or every key of a huge customer with `{tenantId}`.
- **Global aggregation keys:** `stats:all:views`, `leaderboard:global`, `cart:all-users` acting as shared update bottlenecks.
- **Skewed sharding keys:** partitioning by country or tenant when one group dominates traffic.
- **Uneven data and traffic:** primaries hold nearly equal slot counts, yet one primary holds most hot or heavy keys.
- **A cluster with one primary taking most reads/writes:** adding replicas can offload some *read traffic* but does not distribute single-key writes.

### 4.2. Checking Hash Slots

In Redis Cluster, you can test:

```bash
redis-cli -c CLUSTER KEYSLOT 'order:{tenant-42}:1'
redis-cli -c CLUSTER KEYSLOT 'order:{tenant-42}:2'
redis-cli -c CLUSTER KEYSLOT 'order:{tenant-43}:1'
```

The first two commands yield the same slot, while the third likely differs. Also check which primary owns that slot and the primary's actual load—never judge balance from slot counts alone. `CLUSTER KEYSLOT` is a Cluster command; standalone servers neither need nor support the same slotting mechanism.

**Trade-off when distributing keys:** multi-key operations spanning **different hash slots** may fail to execute as a single multi-key command or transaction on Redis Cluster. Some Java libraries split commands or aggregate results, but do not turn multiple primaries into an atomic transaction. Load-splitting designs must respect consistency boundaries.

## 5. Systematic Detection of Big Keys and Hot Keys

No single metric diagnoses every case. Combine application signals, Redis inspection, and per-primary load distribution.

### 5.1. Start from Symptoms

| Symptom | Suspect Cause Group | What to Collect |
|---|---|---|
| Redis p99 spikes suddenly without major QPS growth | Big-key commands, event-loop blocking, saturated bandwidth | SLOWLOG, response sizes, CPU, latency |
| RAM grows rapidly for one data type | Growing element counts in big keys or key explosion | `INFO memory`, `MEMORY USAGE`, `SCAN`, data-type sizes |
| One primary has high CPU while others are idle | Hot shard, hot key, skewed slot distribution | Per-primary CPU/QPS/bytes, routing, hash tags |
| Database load spikes after each TTL expiry wave | Cache stampede or synchronized expirations | Time-series cache hit/miss, TTL patterns, DB QPS |
| Java client timeouts or rising GC | Large responses, memory pressure, queueing, backpressure | Heap/GC, payload sizes, Lettuce/Jedis metrics, server metrics |
| Replica lag or slow backups | Heavy writes, huge dataset, giant keys, persistence pressure | Replication offset/lag, AOF/RDB status, COW memory |

Distinguish **root causes** from **symptoms**. Redis timeouts can stem from network issues, connection pools, blocked client threads, or slow commands on a primary; merely raising timeouts hides the problem.

### 5.2. Read-Only Redis Inspection Commands

These examples only inspect state:

```bash
redis-cli INFO memory
redis-cli INFO stats
redis-cli INFO cpu
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
redis-cli LATENCY DOCTOR
redis-cli TYPE app:tenant:42:orders
redis-cli MEMORY USAGE app:tenant:42:orders
redis-cli HLEN app:tenant:42:orders
```

- `INFO memory` shows overall memory and fragmentation; `INFO stats` reports command counts, cache hits/misses, evictions, and version-specific aggregates.
- `INFO cpu` and `INFO commandstats` reflect CPU/command load at the **server or command-type level**, not immediately naming which key is hot.
- `SLOWLOG` records commands whose execution time exceeded the configured threshold, excluding client wait time, network transit, or queueing. A hot key hit by ultra-fast `GET` calls may **never appear** in SLOWLOG.
- `LATENCY DOCTOR` helps when latency monitoring is appropriately enabled; absence of entries does not prove the server had no spikes.
- `MEMORY USAGE` estimates memory for one key; for Hashes/Sets/Sorted Sets, `SAMPLES` trades accuracy against speed. Avoid running deep scans on lots of huge keys during peak traffic.

**Check element count by data type:**

```bash
redis-cli TYPE app:big:hash
redis-cli HLEN app:big:hash
redis-cli SCARD app:big:set
redis-cli ZCARD app:big:zset
redis-cli LLEN app:big:list
redis-cli XLEN app:big:stream
redis-cli STRLEN app:big:string
```

These examples assume sample keys match those types. Calling `HLEN` on a List or Set returns `WRONGTYPE`; in inspection scripts, check `TYPE` first and choose the matching length command. Also handle keys whose TTL expires between `TYPE` and the subsequent check.

### 5.3. Scanning for Big Keys

```bash
redis-cli --bigkeys
```

`redis-cli --bigkeys` scans the keyspace and highlights standout keys by logical size per type (exact evaluation varies by tool version). It is handy for **discovering candidates**, though it does not replace measuring memory footprints and actual command costs. Scanning still consumes resources; run it deliberately during low-traffic windows, especially on large datasets.

You can also scan by prefix:

```bash
redis-cli SCAN 0 MATCH 'app:tenant:*:orders' COUNT 100
```

`SCAN` returns **a new cursor and a batch of keys**. Keep iterating with the returned cursor until it equals `0`; never assume one pass returns everything. `COUNT` is a hint, so returned counts vary; keys may be added or deleted mid-scan, and keys may repeat. Inventory tools must tolerate these variations.

**Redis Cluster:** each primary maintains its own keyspace. Run stats and scans on every relevant primary; a single `SCAN` or `--bigkeys` on one node does not cover the entire cluster.

### 5.4. Finding Hot Keys

Redis can expose key-usage hints when configured with an **LFU** policy. On supported servers and tools:

```bash
redis-cli OBJECT FREQ app:config:global
redis-cli --hotkeys
```

`OBJECT FREQ` and `--hotkeys` depend on an LFU configuration (such as `allkeys-lfu` or `volatile-lfu` eviction policies) and use **approximate**, decaying frequency counters. They are not exact per-key QPS meters, and you should not switch production eviction policies solely to enable a measurement tool.

Without LFU, rely on:

- Java/API-layer telemetry: top endpoints, top key groups/prefixes, and volumes using **redacted or hashed** identifiers to avoid leaking sensitive data.
- APM/tracing and sampled Redis command timings; tag *key categories* rather than recording raw keys containing personal IDs.
- Command rates, CPU, network, and latency **per primary**, comparing before and after campaigns or config changes.
- A dataset copy/load-replay environment and appropriate profilers; validate hypotheses in isolation.

Never leave `MONITOR` running on busy production Redis to "see which keys are hot": it generates huge output, adds heavy overhead, and exposes command payloads. If `MONITOR` is strictly necessary, tightly bound duration, access, and log retention.

## 6. Redesigning Big Keys: Shrinking the Unit of Processing

Redesigns must start from **read/write patterns** and desired consistency. Not every large Hash must be exploded into individual keys: doing so can drastically increase memory overhead and command counts.

### 6.1. Bucketing a Giant Hash into Bounded Chunks

**Initial design:**

```text
user:all-profile                (1 Hash)
  field user:1 -> ...
  field user:2 -> ...
  ...
  field user:2_000_000 -> ...
```

**Bucketed design:**

```text
user:profiles:bucket:00         (Hash)
user:profiles:bucket:01         (Hash)
...
user:profiles:bucket:63         (Hash)

bucket = stableHash(userId) modulo 64
field = userId
value = serialized profile data
```

Benefits: bounds each Hash's size and allows distribution across slots/primaries as long as buckets are not forced into one hash tag. Applications compute the bucket with a hash function that is **stable across all instances**, never relying on randomness or Java configuration that shifts across restarts.

Trade-offs:

- Single-user reads remain efficient once the bucket is computed, but "fetch all users" must traverse multiple keys.
- Scaling from 64 to 128 buckets changes the mapping, requiring a migration plan / versioned key scheme.
- Hash TTLs apply at the key level (field-level TTL features depend on Redis version and supported commands); expiration should not be inferred implicitly.
- An atomic operation on one Hash does not automatically remain atomic across multiple Hashes in different slots.

When an entity's fields are frequently accessed together, keeping a small **per-entity** Hash (such as `user:42:profile`) instead of a global Hash—or splitting huge fields into separate keys read only on demand—often works well.

### 6.2. Avoid Reading Full Values When Only a Subset Is Needed

| Problem-Prone Pattern | Need-Based Alternative |
|---|---|
| `HGETALL user:42:profile` every request when only `name` is needed | `HGET`/`HMGET` only the needed fields |
| `SMEMBERS group:42:members` fetching millions of IDs | `SSCAN` with bounded batches, or redesign pagination |
| `ZRANGE ranking:global 0 -1` | `ZRANGE ranking:global 0 99` for top 100; read bounded windows |
| `LRANGE queue:all 0 -1` | Have consumers pop elements incrementally; use Streams for consumer groups and ACK |
| `GET serialized:tenant:42` returning multi-MB blobs | Split by entity/chunk, or choose a storage system suited for large blobs |
| Unbounded Stream growth | Retention/trim policies, stream partitioning, and long-term archival if needed |

Note: `HSCAN`/`SSCAN`/`ZSCAN` are incremental scans and **do not guarantee a consistent snapshot** under concurrent modifications; duplicates can appear. Offset pagination over changing lists also needs stability rules if APIs prohibit skips or duplicates.

### 6.3. Bounding Growth and Retention

For a Stream acting as an event queue:

```redis
XADD events:orders MAXLEN ~ 100000 * type created order_id 42
XLEN events:orders
```

`MAXLEN ~` uses approximate trimming to reduce overhead compared to exact length caps. This is merely a **length-limiting policy** example; it does not ensure entries have been processed by consumers and does not automatically address pending entries, replay, auditing, or long-term retention. For transactional data, retention must align with business requirements and reprocessing workflows.

For large String caches, set sensible TTLs, cap payload sizes, and avoid caching a single "all records" blob that forces rewriting the entire blob to change one field. Huge, sequentially scanned, or primary-durability values may belong in object storage or a database, leaving Redis to hold metadata, small indexes, or hot subsets.

### 6.4. Deleting Big Keys Safely

```redis
UNLINK cache:huge:result
```

`UNLINK` can reduce blocking when freeing large structures by reclaiming memory in the background. However, it **does not return every byte of RAM instantly** and does not fix whatever caused the key to grow huge. Check memory afterward and verify no client continues recreating the key under the old design. If the key relates to important business data, ensure backup, retention, and migration policies are in place before deleting.

## 7. Mitigating Hot Reads While Controlling Freshness

### 7.1. Adding an L1 Cache in the Java Process

For data read very frequently yet updated rarely, a bounded local cache inside each Java instance can cut Redis traffic:

```mermaid
flowchart LR
    R["HTTP request"] --> L1{"Data in Java local cache?"}
    L1 -- Yes --> APP["Serve from app RAM"]
    L1 -- No --> REDIS["GET Redis"]
    REDIS --> SET["Store in L1 with short TTL/size cap"]
    SET --> APP
```

Example: shipping-rate configuration changing a few times a day under thousands of requests per second. An L1 cache of a few seconds or tens of seconds can shed most Redis load, provided acceptable staleness is defined.

**Explicit constraints:**

- Each Java instance holds its own copy; updating a Redis key **does not automatically evict** copies in every process.
- Short TTLs provide eventual consistency; longer TTLs cut load further at the cost of staler data.
- Cap L1 entry counts/memory so you do not create a massive cache inside the Java heap.
- If faster propagation is needed, combine with Pub/Sub invalidation, versioned keys, or appropriate client-side caching; still handle reconnects and missed notifications.
- Avoid long-TTL L1 caches for balances, permissions, stock, or strongly consistent data unless freshness guarantees are explicitly solved.

### 7.2. Reading from Replicas When Staleness Is Acceptable

In primary/replica architectures, you can route part of **read-only traffic** to replicas to reduce CPU/network load on the primary. This fits only if the application tolerates replicas potentially **missing the most recent writes** due to asynchronous replication. Hot writes to a single key must still go through the primary owning that key.

Replica reads also require accounting for failover, replica lag, connection distribution, and data verification. Never equate "having many replicas" with higher write throughput on a single key.

### 7.3. Mitigating Cache Stampedes

For high-traffic cache keys, combine several techniques:

1. **Bounded TTL jitter:** spread out expiration times across **many keys** created at the same time. Do not apply arbitrarily to keys with strict business deadlines.
2. **Request coalescing / single flight:** within one Java process, multiple concurrent misses trigger a single reload task while waiting requests share its result.
3. **Stale-while-revalidate:** serve a slightly stale value in a controlled way while one worker refreshes it if business rules permit; define a maximum stale window.
4. **Distributed lock/lease if truly needed:** `SET lock:key token NX PX milliseconds` elects one refresher. Must use an ownership token and verified unlock, accounting for lease expiry, crashed processes, and retries. A lease-based Redis lock **does not replace** correctness guarantees for financial updates or consensus systems.
5. **Admission control and backend load shedding:** rate limits, backoff, queues, or fallbacks so cache misses cannot overwhelm the database.

Example with Lettuce adding small TTL jitter when caching reconstructible data:

```java
import io.lettuce.core.api.sync.RedisCommands;
import java.util.concurrent.ThreadLocalRandom;

static void cacheWithJitter(
        RedisCommands<String, String> redis,
        String key,
        String payload) {
    long baseTtlSeconds = 3600L; // 1-hour base TTL
    long extraSeconds = ThreadLocalRandom.current().nextLong(0, 301);
    redis.setex(key, baseTtlSeconds + extraSeconds, payload);
}
```

This snippet applies when caching many similar keys that can tolerate a 60-to-65-minute TTL with a valid String `payload`. It **does not prevent** a stampede if all requests miss simultaneously on **a single hot key**; that case requires single-flight coalescing, pre-expiry refresh, or access throttling.

## 8. Handling Hot Writes and Bucketed Aggregation

### 8.1. The Global Counter Problem

```redis
INCR metric:page:homepage:views:2026-11-29
```

`INCR` is atomic on a primary; concurrent clients do not cause lost updates under normal server operation. Yet hundreds of thousands of `INCR` commands must still be processed by the primary owning that key. Being atomic **does not automatically distribute CPU across multiple primaries**.

### 8.2. Splitting a Counter into Multiple Buckets

Example with 16 buckets:

```text
metric:page:homepage:views:2026-11-29:00 ->  350
metric:page:homepage:views:2026-11-29:01 ->  421
...
metric:page:homepage:views:2026-11-29:15 ->  385

Total views = SUM(16 buckets)
```

Applications select a bucket via a deterministic hash of request ID / user ID or another suitable distribution method. **Avoid a fixed hash tag** across all buckets if the goal is spreading across multiple Redis Cluster primaries.

For each view, the client increments exactly one bucket key:

```java
import io.lettuce.core.api.sync.RedisCommands;

static void countView(
        RedisCommands<String, String> redis,
        String stableRequestId,
        String day) {
    int bucket = Math.floorMod(stableRequestId.hashCode(), 16);
    String key = String.format(
            "metric:page:homepage:views:%s:%02d", day, bucket);
    redis.incr(key);
}
```

This example demonstrates **bucketing**, not exact counting under request retries: retrying the same request ID will still call `INCR` again. If **each event must be counted exactly once**, add idempotency/deduplication, decide where state lives, and analyze failure modes.

**Trade-offs of write sharding:**

- Reading the total requires fetching multiple keys and summing them; the total may **not be an instantaneous snapshot** while buckets keep changing.
- Multi-key `MGET` in Cluster requires same-slot keys if sent directly to the server; when buckets span slots, the app must read per node or use a client supporting scatter/gather and aggregate itself. That aggregation is not a cluster-wide atomic transaction.
- Too few buckets still run hot; too many inflate key counts, memory, network traffic, and total-query cost.
- Every bucket needs proper lifecycle/TTL handling. `INCR` does not set a TTL automatically; apply expirations safely without multi-step races.
- Strong invariants like non-negative inventory or accounting balances **cannot** simply be split into buckets while keeping correctness intact.

### 8.3. When Data Needs Strict Ordering or Exact Transactions

If business rules enforce strict update ordering per entity (such as deducting non-negative stock), consider:

- Keeping the consistency unit per entity on one shard and **evaluating maximum acceptable throughput**.
- Splitting domain ownership genuinely—for example, inventory per warehouse instead of one global balance—when business modeling allows it.
- Buffering write requests in Streams/queues and partitioning consumers by entity ID to serialize processing in the application layer. Design ACKs, retries, idempotency, pending entries, and suitable persistence; queues do not automatically provide "exactly once."
- Treating the primary transactional database as the source of truth when ACID or cross-system coordination is required; Redis can hold caches, indexes, or derived counters.

**Never** shard an account balance across multiple keys and sum them to authorize spending unless backed by a sufficiently strong consistency protocol. Never trade correctness—lost updates or violated invariants—for throughput.

## 9. Designing Hash Tags to Spread Load While Supporting Multi-Key Ops

Key design must balance two requirements side by side: **do related keys need atomic multi-key operations?** and **do they need to spread across multiple primaries?**

| Key Pattern | Advantage | Risk |
|---|---|---|
| `cart:{user:42}`, `coupon:{user:42}` | Same slot; convenient multi-key ops per user | If one user is ultra-hot, that slot takes high load |
| `cart:{tenant:acme}:user:42`, `cart:{tenant:acme}:user:43` | All tenant keys share a slot | A large tenant can become a severe hot shard |
| `cart:{user:42}:items`, `cart:{user:43}:items` | Spreads across users while keeping each user's data in one slot | Cross-user queries across slots need separate handling |
| `metric:views:bucket:00` through `...:63` without shared tag | Opportunity to spread keys across slots | Cross-bucket aggregation/ops are non-atomic |

Note that keys without hash tags can still **coincidentally** hash to the same slot, and keys with different hash tags can hash to the same slot as well. Verify actual dispersion using `CLUSTER KEYSLOT` and topology rather than inferring from names alone.

### 9.1. Do Not Hastily Put Every Key Under One Hash Tag

A common anti-pattern is putting `{global}` on all keys to avoid `CROSSSLOT` errors in multi-key commands. That accidentally turns Redis Cluster into a single bottleneck for most of the application's data. Instead:

1. Identify **true transaction boundaries**: a user, an order, a warehouse, or a bucket.
2. Apply hash tags only to key groups requiring co-location.
3. For cross-group aggregations, design controlled fan-out/aggregate steps, materialized metrics, or appropriate storage tools.
4. Test load skew across primaries with realistic data, especially large tenants and peak seasons.

Redis Cluster partitions **hash slots**, not per-key request rates directly. Moving other slots to new nodes will not cure a single key driving most of the traffic; relieving a single hot key requires changing application access patterns or splitting the data.

## 10. Costs and Risks of Changing Key Designs

Splitting one key into multiple keys is a **data contract change**. Plan migration and consistency deliberately:

| Risk | Question to Answer | Mitigation |
|---|---|---|
| **Loss of atomicity** | Where do invariants that previously lived in one key reside now? | Redefine the atomic unit; never assume cross-slot transactions |
| **Dual-read / dual-write** | Can old and new versions diverge during migration? | Versioned namespaces, reconciliation checks, staged cutover |
| **Hash function changes** | Where do old keys live after increasing bucket count? | Version bucket schemes and maintain a transition map instead of changing modulus abruptly |
| **TTL drift** | Could one bucket expire early during aggregation? | Standardize retention and monitor missing key counts |
| **Memory growth** | Do many small keys add metadata overhead? | Measure `MEMORY USAGE` and total memory before and after |
| **Increased fan-out** | How many shards must one request touch? | Cap bucket counts, cache aggregated results, batch sensibly |
| **Command retries** | Could a client resend writes after a timeout? | Idempotency and per-command retry policies |
| **Hard rollback** | Does the old model still receive writes during transition? | Define data normalization and verification steps before turning off legacy writes |

### 10.1. Migrating a Big Hash to Multiple Buckets

Suppose you have a huge `user:all-profile` Hash and want to move to `user:profiles:v2:bucket:NN`:

1. Measure current size and usage: `HLEN`, `MEMORY USAGE`, `HGET`/`HGETALL` ratios, latency, and memory headroom.
2. Choose bucket count from actual distribution, access patterns, and atomicity boundaries. Add `v2` prefix to avoid schema confusion.
3. Write a batched backfill tool using `HSCAN`, throttled to protect production. Scan output may contain duplicates and data may mutate mid-scan.
4. If v1 still receives writes, plan change synchronization (e.g., error-handled dual-writes, change stream/event log, or controlled write freeze). A single scan pass is incomplete if v1 keeps mutating.
5. Validate data by comparing field counts and values via sampling or full checks; test v2 read paths and monitor per-primary load.
6. Cut over via feature flags or controlled routing; watch cache hit rates, errors, timeouts, and drift.
7. Clean up old data only after v2 is confirmed stable and recovery paths exist. Use `UNLINK` appropriately for huge keys and monitor memory afterward.

In Java, ensure every service and batch job uses **the exact same bucket mapping function**. One app bucketing via `hashCode() % 64` while another reads with a different algorithm makes data appear as "missing keys" even though Redis stored them correctly.

## 11. Sample Investigation Case: Sale Event Spikes p99

**Scenario:** A three-primary Redis Cluster serves an e-commerce platform. When a flash sale starts, Java request p99 jumps from 25 ms to over 400 ms. Total cluster memory stays well below alert thresholds; one primary approaches CPU saturation while the other two primaries stay mostly idle.

**Initial signals:**

- Requests for `GET campaign:2026:11:29:price` surge; each value is only a few dozen bytes.
- Every campaign key carries hash tag `{campaign:2026-11-29}`, landing in the same slot.
- Whenever the price key's TTL expires, hundreds of app instances query the database simultaneously to reload it.
- `SLOWLOG` shows no unusually slow single commands because each individual `GET` is fast.

**Analysis:** this is primarily a **hot read + hot shard**, compounded by a **cache stampede at TTL expiry**, not a big key. Increasing client timeouts may reduce some errors without removing the root cause.

**Improvements:**

1. Add a short-TTL L1 cache for prices if brief update lag is acceptable, paired with invalidation when prices change.
2. On cache misses, use single flight so concurrent threads in the same instance do not all hit the database together.
3. Avoid forcing all campaign keys into one shared hash tag unless multi-key atomicity demands it; scope hash tags to entities truly needing transactions.
4. If high direct Redis QPS remains necessary, evaluate replicas for lag-tolerant reads while monitoring replication lag.
5. Define SLOs and observability: Redis QPS per primary, p95/p99, L1 hit rate, database reload count, CPU/network, and Java client errors.

**Verification:** replay a simulated workload in a test environment comparing Redis request counts, CPU/slot distribution, database QPS, and p99 before and after. Never mistake a "single throughput benchmark win" for correctness during price updates and failovers.

## 12. Hands-On Practice in Lab Redis

Run the data-creation commands below only in a learning environment. Keys use the `lab:key-design:` prefix and can be deleted afterward.

### Exercise 1 — Observing a Growing Hash

```bash
redis-cli HSET lab:key-design:users user:1 Alice user:2 Bob
redis-cli HLEN lab:key-design:users
redis-cli MEMORY USAGE lab:key-design:users
redis-cli HGET lab:key-design:users user:1
redis-cli HSCAN lab:key-design:users 0 COUNT 10
```

Try adding synthetic data in bounded batches and watching `HLEN`, `MEMORY USAGE`, and `HGETALL` response length in the lab. Explain why growing from 2 to 20,000 fields drastically changes `HGETALL`'s impact while `HGET` fetches only one field.

### Exercise 2 — Even a Small Key Can Be Hot

```bash
redis-cli SET lab:key-design:promo:price 99000
redis-cli STRLEN lab:key-design:promo:price
redis-cli MEMORY USAGE lab:key-design:promo:price
```

Design a simulated workload in an isolated environment with multiple clients issuing `GET` on this key. Monitor CPU and p95/p99 rather than just looking at `STRLEN`. Describe how an L1 cache cuts Redis requests and discuss the impact if the price changes while L1 still holds stale entries.

### Exercise 3 — Testing Hash Slots

In a lab Redis Cluster:

```bash
redis-cli -c CLUSTER KEYSLOT 'cart:{tenant42}:user:1'
redis-cli -c CLUSTER KEYSLOT 'cart:{tenant42}:user:2'
redis-cli -c CLUSTER KEYSLOT 'cart:{user:1}:items'
redis-cli -c CLUSTER KEYSLOT 'cart:{user:2}:items'
```

The first two keys share a slot. The latter two usually map to different slots (without a mathematical guarantee against hash collisions). Explain why a tenant-wide hash tag eases certain multi-key commands yet creates a hot shard when a tenant grows very large.

### Exercise 4 — Designing Counter Sharding

Create 8 bucket counter keys; have Java threads increment deterministic buckets and verify the total by summing reads. Then:

- Describe the difference between **each atomic `INCR`** and **an instantaneously consistent multi-bucket sum**.
- Specify what state must be stored if the API retries a request and double-counting is forbidden.
- Propose how to migrate from 8 to 16 buckets while still reading historical data.
- Analyze why many bucket keys can increase memory overhead.

## 13. Self-Check Questions

1. Is a 10-byte String receiving 100,000 `GET`s/sec a big key or a hot key? Why?
2. What risks does a 1-million-field Hash carry if only one field is read via `HGET` per minute? What extra risks arise if `HGETALL` is called?
3. Why is `HLEN` insufficient to measure a Hash's memory usage accurately?
4. Why might `SLOWLOG` fail to catch a heavily read hot key?
5. How do `redis-cli --bigkeys` and `--hotkeys` differ in purpose and prerequisites?
6. Why does `SCAN` break work into chunks without turning one giant Hash into many small keys?
7. How does hash tag `{tenant42}` affect load distribution in Redis Cluster?
8. Why does adding Redis replicas increase read capacity without automatically increasing write capacity for a hot counter?
9. Splitting a counter into 32 buckets sacrifices which properties of single-key reads and writes?
10. How should you handle simultaneous cache misses occurring right when a hot key expires?
11. Why can't `UNLINK` serve as the sole fix for big keys?
12. When changing bucket counts, why are versioned naming and a migration plan necessary?

## 14. Summary of Design Principles

| When You Detect | Check First | Resolution Path |
|---|---|---|
| **Large key** | Data type, element count, `MEMORY USAGE`, full-key reads | Bound responses, split by entity/bucket, set retention, use `UNLINK` for cleanup |
| **Heavily read key** | Read QPS, payload, p99, cache hit rate, freshness requirements | L1 cache, request coalescing, suitable replica reads, tune TTL/invalidation |
| **Heavily written key** | Write QPS, business invariants, accuracy, retry behavior | Partition by domain/bucket, idempotency, suitable queue/stream processing |
| **Hot primary** | Per-primary CPU/network/QPS, hash tags, slot mapping | Redesign hash tags/partitioning, rebalance slots where appropriate |
| **Miss burst** | Synchronized TTLs, reload concurrency, database load | Jitter, single flight, stale-while-revalidate, load limiting |

Bottom line: strong key design does more than keep reads/writes accurate and names readable. It must bound **per-operation cost**, **data volume inside one key**, and **the load borne by any single shard**. Always ground key-splitting decisions in access patterns, real measurements, and atomicity boundaries; load-shedding techniques are only truly valuable when business correctness remains intact.
