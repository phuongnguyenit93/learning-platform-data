# TTL, Data Expiration, and Differences from Memory Eviction Policies

In the **key–value model**, applications commonly store a value under a key such as `cache:product:42`, `session:user:7`, or `rate-limit:client:15`. Some values are useful only for a bounded window: a query result cached for 5 minutes, a verification code valid for 2 minutes, or a deduplication marker needed for a single day.

**TTL (time to live)** defines how long a value is permitted to exist or remain valid. **Expiration** is the system treating data past that deadline as no longer usable. **Eviction**, by contrast, is a decision to reclaim memory/storage when room is needed for other data—even if a key has not yet expired.

These three concepts are related but not synonymous. Understanding their differences helps prevent bugs such as caches vanishing earlier than expected, login sessions staying valid too long, writes failing because memory filled up, or relying on TTL as permanent deletion while copies remain in backups.

> Running example: an e-commerce application stores product details—reconstructible from its primary database—in a key–value store such as Redis. Each cache key gets a 300-second TTL. When a user visits, the application returns the cached value if valid; otherwise, it reads from the primary source and populates a fresh cache entry.

## 1. TTL Defines the Logical Lifecycle of a Key

A data item with a TTL is normally bound to an **expiration deadline**. If set at time `t0` with TTL `T`, the expected expiration time is:

\[
t_{expire}=t_0+T
\]

For example, at 10:00:00 the application sets `cache:product:42` with a 300-second TTL:

~~~text
10:00:00    SET cache:product:42 = {...}, TTL = 300 seconds
10:01:30    Read key: still valid, ~210 seconds remaining
10:04:59    Read key: still valid, ~1 second remaining
10:05:00    Key reaches deadline; subsequent reads treat it as gone
~~~

In many key–value systems, once a key expires, reads behave as if the key **does not exist**, even though physical memory reclamation may occur later. Exact details depend on the product, configuration, and data type.

Key characteristics of TTL:

- **Time-bounded:** typically specified in seconds, milliseconds, or an absolute timestamp depending on the API.
- **Scoped to the managed data unit:** many systems attach TTL per key/item; some support per-field or per-column TTLs. Never assume every store supports TTL at the same granularity.
- **Mutable:** updating a TTL, refreshing a TTL, removing a TTL, or overwriting a value are operations that must be explicitly defined.
- **Not a guarantee of survival until expiration:** a key can be deleted explicitly, evicted, overwritten, or lost due to operational failure.
- **Not a guarantee of instant physical deletion at expiration:** background cleanup and memory/disk reclamation may lag.

### 1.1. Distinguishing Expiration Time from Reclamation Time

Look at these two milestones:

~~~text
Key created             Logical expiration          Physical memory cleanup
  |                           |                           |
  v                           v                           v
10:00:00 ----------------- 10:05:00 ------------------- 10:05:06
  Read succeeds (unless deleted/evicted)        Read sees key as absent
~~~

**10:05:00** is when the data becomes invalid under its TTL. **10:05:06** is merely an example of when memory is reclaimed. The system may clean up earlier or later depending on its mechanism and load.

If storing data with strict validity-time requirements, the application must never rely on guessing "has it been cleared from RAM yet?" Check expiration according to the store's contract or verify an explicit `expiresAt` timestamp in the business layer.

## 2. How Does Expiration Differ from Eviction?

Suppose a key is created at 10:00 with a 5-minute TTL, yet Redis memory fills up at 10:02. If the eviction policy picks this key, it disappears **before 10:05**. Users experience a cache miss at 10:02 even though three minutes remained on the original TTL.

| Attribute | **Expiration / TTL** | **Eviction / Memory Reclamation** |
|---|---|---|
| Purpose | End validity or lifecycle according to configured rules | Reclaim space/resources when capacity thresholds are reached |
| Primary trigger | Deadline reached | Memory pressure / capacity limits and eviction policy |
| Can happen before TTL? | No, when considering only the current expiration deadline | **Yes**, if the key is eligible for eviction |
| Keys without a TTL | Normally do not expire via TTL | **Can** be evicted if the policy includes all keys |
| Victim selection | Driven by the configured deadline | Driven by policy, e.g., LRU, LFU, random, or shortest remaining TTL |
| Read after key disappears | Usually returns miss / not found | Usually returns miss / not found |
| Reliable guarantee of retention? | **No**; TTL does not prevent early deletion or failure | **No**; eviction intentionally discards temporary entries |
| What must the app do? | Define deadlines and business-appropriate refresh logic | Handle misses, bound load, and monitor capacity |

Both events can affect the same key, yet **the reason for disappearance differs**. In Redis, metrics like `expired_keys` and `evicted_keys` help distinguish expiration trends from memory-policy evictions; these are aggregate counters, not per-key histories.

### 2.1. Two More Actions Easily Confused

**Invalidation** is the application proactively invalidating cached data because the underlying source changed—for instance, deleting `cache:product:42` right after updating a product price in the primary store. This is triggered **by a business mutation**, not by TTL expiration or memory pressure.

**Explicit deletion** is a direct delete command—triggered by user request, session termination, admin cleanup, or a maintenance job. Even though a read returns "key not found" in all cases, the system must track the cause to respond correctly.

~~~mermaid
flowchart TD
    K["Key exists"] --> T{"TTL deadline reached?"}
    T -->|Yes| X["Logical expiration: cache miss"]
    T -->|No| M{"Memory needs reclamation?"}
    M -->|Yes, policy picks key| E["Eviction: cache miss before TTL"]
    M -->|No| V{"App invalidation / delete?"}
    V -->|Yes| D["Explicitly deleted: cache miss"]
    V -->|No| H["Key continues serving reads"]
~~~

This diagram is a conceptual model. In practice, checks may execute at different stages and not necessarily in this exact visual order.

## 3. Ways to Define Time to Live

### 3.1. Fixed TTL: Expiring After a Fixed Duration

TTL is measured from write or expiration-setting time. Reads do not alter the deadline.

~~~text
10:00  Create cache, TTL = 10 minutes
10:06  Read cache, still expires at 10:10
10:09  Read cache, still expires at 10:10
10:10  Cache expires
~~~

This is common when a result can tolerate staleness up to a bounded window from fetch time. Remember that overwriting the value or resetting the TTL establishes a new deadline.

### 3.2. Sliding TTL / Idle Timeout: Refreshing on Activity

Each qualifying access pushes the deadline forward:

~~~text
10:00  Create session, idle timeout = 30 minutes -> expires 10:30
10:20  Qualifying activity -> new deadline 10:50
10:45  Qualifying activity -> new deadline 11:15
11:15  No further activity -> expires
~~~

Sliding TTL fits when ending a session after a period of **inactivity**, though you must define what counts as activity: does automatic background polling count as user interaction? Should TTL refresh on every request or only every few minutes to avoid turning every read into a metadata write?

**Idle timeout does not replace absolute lifetime.** A continuously active session could stay alive indefinitely with sliding TTL alone. When sessions require a maximum total lifetime, enforce an authoritative `absoluteExpiresAt` check as well.

### 3.3. Absolute Deadlines

Instead of saying "600 seconds from now," the application can specify:

~~~text
expiresAt = 2026-11-14T10:30:00Z
~~~

Absolute deadlines fit when expiration ties to a business milestone: promo tickets expiring at 10:30, tokens invalidated at a fixed cutoff, or sessions prohibited from lasting more than 8 hours past login.

System clocks, time zones, and clock skew require deliberate handling. Standardize stored timestamps (e.g., UTC) and never trust client clocks for security-sensitive expiration checks.

### 3.4. TTL Per Record, Not Per Field by Default

In a key–value store like Redis, TTL is ordinarily attached to the **key**. A hash holding multiple fields lives under one key; do not assume every field has an independent TTL across all versions/configurations. Certain versions or products offer field-level or sub-item TTL features, so check supported APIs and limits first.

Example:

~~~text
Key: session:user:7
Value:
  lastSeen = ...
  device = ...
  permissions = ...
Key TTL: 1800 seconds
~~~

If `permissions` must refresh every 1 minute while `device` persists for 30 minutes, a single key-level TTL cannot express both lifecycles cleanly. You can split keys, store per-field `expiresAt` values checked by the app, or use a mechanism with native field-level expiration.

## 4. Logical Expiration vs. Physical Deletion in NoSQL

Setting a TTL does not specify exactly when memory or disk space is freed. Systems enforce expiration using different strategies.

### 4.1. Passive / Lazy Expiration

When a command accesses a key, the system checks its deadline. If expired, it treats the read as a miss and may delete the key on the spot.

Advantage: avoids scanning the entire keyspace continuously. Disadvantage: unaccessed keys continue consuming resources until another cleanup pass reaches them.

### 4.2. Active Expiration / Background Cleanup

The system proactively finds and removes expired keys via background workers, random sampling, or scans. This reclaims memory from cold expired keys, though it is normally **not millisecond-exact per key**.

Redis combines access-time expiration checks with active background sampling. Consequently, an expired key **will not be returned on reads** even if its physical bytes have not yet been freed at the exact instant of expiration.

### 4.3. TTL in Other Data Stores

Not every NoSQL system implements TTL like an in-memory cache:

- **DynamoDB TTL:** an item carries a Unix epoch expiration attribute in seconds. Physical deletion is asynchronous; expired items can still appear in queries until deleted. If the app must never return expired items, it must filter/check expiration itself.
- **Cassandra TTL:** data with TTL expires under Cassandra's storage model; tombstones and compaction dictate when disk space is reclaimed. TTLs and tombstones must be factored into read/write load and operations.
- **Redis:** typically serves as a key–value store with key-level TTL; inline deadline checks and in-memory cleanup behave differently from asynchronous deletion in disk-backed stores.

The universal lesson is that **data deadline, visibility in reads, and physical space reclamation** can be three distinct events. When relying on a product's TTL, verify its contract on time units, read consistency, replica behavior, backups, and expiration enforcement.

## 5. Practicing TTL in Redis

Redis makes it easy to observe the distinction between TTL and eviction. The commands below illustrate Redis CLI usage; remaining times vary between runs.

### 5.1. Setting TTL Atomically During Write

~~~redis
SET cache:product:42 "{\"id\":42,\"name\":\"Wooden desk\"}" EX 300
GET cache:product:42
TTL cache:product:42
PTTL cache:product:42
~~~

- `EX 300`: sets expiration to 300 seconds.
- `PX 300000`: equivalent expiration in milliseconds.
- `TTL key`: returns remaining time in seconds.
- `PTTL key`: returns remaining time in milliseconds.

Set value and TTL **in one atomic operation** whenever the application forbids keys existing without an expiration. If you write:

~~~redis
SET temp:job:81 "processing"
EXPIRE temp:job:81 60
~~~

the process can crash between commands, leaving a key with no TTL. For Redis strings, `SET ... EX` or `SET ... PX` eliminates this gap on initial writes.

### 5.2. Interpreting TTL Output

| Command | Meaning of Return Value |
|---|---|
| `TTL existing-expiring-key` | Remaining seconds; may already be lower than initial value as time passes |
| `TTL existing-no-expiry-key` | `-1`: key exists with no expiration set |
| `TTL missing-key` | `-2`: key does not exist or has expired |
| `PTTL key` | Same semantics as `TTL`, measured in milliseconds |

Example:

~~~redis
SET demo:ttl "value" EX 120
TTL demo:ttl

PERSIST demo:ttl
TTL demo:ttl

DEL demo:ttl
TTL demo:ttl
~~~

After `PERSIST`, `TTL` returns `-1` if the key exists; after `DEL`, `TTL` returns `-2`. Each command reports success/failure reflecting key state at execution time.

### 5.3. Overwriting a Value Can Clear Its TTL

A common bug is updating a cached value with plain `SET` and assuming the old TTL remains intact. In Redis, `SET key value` by default **clears any existing TTL**; to preserve it, use an option such as `KEEPTTL` when supported.

~~~redis
SET cache:product:42 "version-1" EX 60
SET cache:product:42 "version-2"
TTL cache:product:42
~~~

Here, the TTL is cleared and the key can persist indefinitely unless deleted or evicted. To update the value and assign a fresh deadline:

~~~redis
SET cache:product:42 "version-3" EX 60
~~~

To update the value while keeping the existing deadline:

~~~redis
SET cache:product:42 "version-4" KEEPTTL
~~~

Commands that mutate fields inside a data structure may have different TTL semantics than replacing the entire key. Do not extrapolate `SET`'s rules blindly to every command.

### 5.4. Extending, Shortening, or Removing Expiration

~~~redis
EXPIRE session:7 1800
PEXPIRE session:7 1800000
PERSIST session:7
DEL session:7
~~~

These commands serve distinct purposes:

- `EXPIRE` / `PEXPIRE` assign a new relative expiration.
- `PERSIST` removes the deadline while keeping the value.
- `DEL` deletes the key.

Do not call `EXPIRE` on every incoming request just because a key uses TTL: doing so converts a fixed TTL into a sliding TTL and can keep keys alive longer than intended.

For string values, Redis provides `GETEX key EX seconds` to read and refresh TTL in one operation. Use this when business logic truly calls for activity-based renewal, while checking any maximum absolute lifetime separately if required.

### 5.5. Redis Timekeeping and Clocks

Redis stores expiration deadlines as absolute millisecond timestamps. Relative TTL commands are converted into deadlines at execution time. Sudden system-clock jumps can affect expiration, especially when migrating data between hosts with skewed clocks. Synchronize server clocks and never assume cleanup happens to the exact millisecond just because TTL precision is in milliseconds.

## 6. Eviction Policies When Memory Reaches Its Limit

In Redis, `maxmemory` sets the memory ceiling triggering eviction policies; `maxmemory-policy` decides how Redis behaves when an operation requires memory beyond that limit. This configuration applies per instance/node as deployed, not as a "cluster-wide shared TTL."

Common policy families:

| Redis Policy | Eligible Keys | Selection Principle |
|---|---|---|
| `noeviction` | No proactive eviction under this policy | Writes requiring additional memory may be rejected at the limit |
| `allkeys-lru` | All keys | Prefers least recently used keys via approximated LRU |
| `allkeys-lfu` | All keys | Prefers least frequently used keys via approximated LFU |
| `allkeys-random` | All keys | Random selection |
| `volatile-lru` | Only keys **with an expiration** | Approximated LRU within the expiring key subset |
| `volatile-lfu` | Only keys **with an expiration** | Approximated LFU within the expiring key subset |
| `volatile-random` | Only keys **with an expiration** | Random selection within the expiring key subset |
| `volatile-ttl` | Only keys **with an expiration** | Prefers keys with the shortest remaining TTL |

Redis's LRU/LFU policies use sampling/approximation—Redis does not maintain a globally exact ranking of every key at every instant. Eviction outcomes depend on the candidate pool, sampling timing, and configuration.

### 6.1. `allkeys-*` vs. `volatile-*`

`allkeys-*` can evict even keys **without a TTL**. If a key holds unique, non-reconstructible business data on the same instance as an `allkeys-lru` cache, it risks unexpected loss.

`volatile-*` considers only keys with an expiration. This **does not guarantee the system will never run out of memory**: if no eligible expiring keys remain or freed space is insufficient, memory-allocating writes may still fail.

Therefore, "using a volatile policy to protect important keys" is not enough to make Redis a durable primary store. Plan persistence, replication, backups, recovery, and workload isolation whenever data must be retained reliably.

### 6.2. `volatile-ttl` Is Not Expiration

Suppose at 10:01, three keys exist:

~~~text
cache:A → 15 seconds remaining
cache:B → 120 seconds remaining
cache:C → no TTL set
~~~

Under memory pressure with `volatile-ttl`, Redis prefers evicting keys with shorter remaining TTLs like `cache:A` **early**, even though A is still valid. `cache:C` is excluded from this policy's candidate set. This is **eviction using TTL as a priority signal**, not "deleting only expired keys."

### 6.3. `noeviction` Still Allows Keys to Expire

`noeviction` only tells Redis not to evict keys proactively for memory reclamation. Keys with a TTL still **expire at their deadlines** and can be reclaimed.

With `noeviction` at full memory, Redis may reject memory-allocating writes while some reads continue working. This failure mode must be managed carefully, especially for sessions, counters, or write-heavy services needing high availability.

### 6.4. Inspecting Configuration

Reference commands:

~~~redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
INFO memory
INFO stats
~~~

Never change eviction policies directly in production just to experiment. Create an isolated test environment with controlled data volumes, and pick policies based on **which values are reconstructible and how the system responds if they vanish**.

## 7. TTL Does Not Prevent Cache Misses or Inconsistency

In key–value caching, TTL serves two roles that are often conflated:

- **Bounding acceptable staleness** of a cached value within the policy window.
- **Allowing the system to reclaim unused values** without manually deleting every key.

TTL does not provide consistency with the primary data store. A value still well within its TTL becomes stale the moment the primary source changes.

### 7.1. Cache-Aside and Invalidation

~~~mermaid
flowchart LR
    A["Product Read API"] --> C[("Key–value cache")]
    C -->|"Hit, unexpired"| A
    C -->|"Miss: expired, evicted, or deleted"| P[("Primary store")]
    P -->|"Latest data per source contract"| A
    P -->|"SET ... EX"| C
    W["Price Update API"] --> P
    W -->|"After commit: invalidation"| C
~~~

Pseudocode:

~~~text
getProduct(productId):
    value = cache.get("product:" + productId)
    if value != null:
        return value

    value = primaryStore.getProduct(productId)
    if value != null:
        cache.set("product:" + productId, value, ttl=300s)
    return value

updatePrice(productId, newPrice):
    primaryStore.updatePrice(productId, newPrice)
    cache.delete("product:" + productId)
~~~

In cache-aside, updating the primary store and deleting the cache key are typically **not inside one atomic transaction**. This sequence can occur:

~~~text
R1: Cache miss, reads old price from primary.
W : Writes new price to primary.
W : Deletes cache key successfully.
R1: Writes the old price it just read into cache with a 300s TTL.
R2: Reads cache and observes the old price.
~~~

This is a **read/populate vs. write/invalidate race**; TTL only bounds how long the stale value lingers in cache. Depending on required consistency, use embedded value versions, conditional cache writes, reliable invalidation events, source re-checks at commit points, or another fitting design.

For critical decisions—such as payments, reservations, or authorization checks—consult the **authoritative source** with the required consistency guarantees. A 30-second TTL does not make a cache safe as a decision authority merely because the staleness window looks small.

### 7.2. When Many Keys Expire Together: Cache Stampede

Suppose 50,000 cache keys are populated at a campaign launch with an exact 600-second TTL. At second 600, large numbers expire nearly simultaneously. Thousands of concurrent requests miss and hit the primary database together.

To mitigate this effect:

1. **TTL jitter:** spread deadlines, e.g., `TTL = 600s + random(0..120s)` for caches tolerating that lifetime. If maximum staleness must never exceed 600s, spread *within* the 600s bound (e.g., `480..600`); never blindly extend past SLO limits.
2. **Single-flight / request coalescing:** concurrent requests missing the same key share one fetch; requires cross-process coordination if traffic spans multiple servers.
3. **Selective warm-up:** refresh hot keys ahead of expiration; avoid bulk-refreshing everything via one synchronized cron tick.
4. **Load shedding on misses:** rate limits, queues/bulkheads, timeouts, and controlled fallbacks so cache outages cannot cascade and take down the primary store.
5. **Stale-while-revalidate:** when business rules allow, temporarily serve a bounded stale copy while refreshing asynchronously; requires keeping the stale copy accessible.

That last point is crucial: once Redis expires a key and treats it as absent, the application **cannot simply GET the stale copy back from that expired key**. Serving stale data requires storing value + metadata with separate soft/hard timestamps, or holding stale copies in another layer with longer retention.

### 7.3. Both Overly Short and Overly Long TTLs Have Costs

| TTL | Upside | Cost / Risk |
|---|---|---|
| Very short | Less stale data; helpful for rapidly changing values | Low hit ratio, heavy primary load, frequent refreshes |
| Moderate | Balances hit ratio and freshness for typical workloads | Still requires invalidation and handling expiration load spikes |
| Very long | Saves primary reads if data is stable | Stale values linger longer; memory held longer if evictions are low |
| No TTL | Avoids time-based expiration | Risks retaining obsolete keys indefinitely without explicit cleanup |

No single TTL fits all keys. Choose deadlines based on **acceptable staleness, data mutation rate, cache-miss cost, memory capacity, and access patterns**.

## 8. TTLs for Sessions, Rate Limits, and Idempotency: Different Contracts from Cache

In key–value stores, TTL is not just for read caches. Temporary keys also act as **control state**, where expiring too early or too late carries serious consequences.

### 8.1. Sessions and One-Time Login Codes

Example:

~~~text
session:abc → userId=42, issuedAt=..., absoluteExpiresAt=...
Redis TTL: 1800 seconds
~~~

If TTL models an idle timeout, it can be extended on qualifying activity. If an 8-hour maximum session lifetime applies, each extension must be capped at **absoluteExpiresAt** rather than sliding endlessly.

For verification codes or security-sensitive tokens, know **who holds authority over expiration**. With signed self-contained tokens, validate token expiration per auth rules; a cache entry's TTL never replaces token verification. With server-side session state, fallback read paths and secondary caches must also honor expiration.

In features requiring immediate session revocation, waiting for TTL expiration is insufficient. Delete or revoke state at the authoritative session store and ensure auth paths verify live status.

### 8.2. Rate Limiting

A windowed counter might look like:

~~~text
rate-limit:user:42:window:202611141030 → 17
TTL: until this window is no longer needed
~~~

TTL cleans up old window counters. However, TTL **is not the rate-limiting algorithm itself**: the app still needs atomic counting, fixed/sliding window or token-bucket definitions, and threshold enforcement.

Incrementing with `INCR` and calling `EXPIRE` in a second command risks leaving an immortal counter if the process crashes in between. Use an **appropriate script/transaction or structure supporting atomic expiration per algorithm logic**. For abuse protection, analyze what happens on eviction: if evicting a counter resets the user's count, limits can be bypassed.

### 8.3. Idempotency and Duplicate Prevention

A payment API may use an `idempotencyKey` to remember outcomes:

~~~text
idem:payment:req-903 → {status: "completed", resultId: "payment-81"}
TTL: 24 hours
~~~

If the key expires after 24 hours, the same `idempotencyKey` is no longer recognized. Choose retention based on **how long clients may retry, business rules, and result durability**. For payments, never rely solely on an evictable cache key to guarantee "never double-charge forever"; enforce constraints, durable state, and retry handling at the authoritative source.

`SET key value NX EX seconds` helps acquire an atomic temporary lock, yet you still must handle stalled workers, timeouts, in-progress states, committed outcomes, and races after key expiration. For a TTL-based lease/lock, expiration **does not automatically stop a paused old worker from writing**. If stale writes must be blocked, use fencing tokens, version checks, or consistency guards at the target resource.

### 8.4. Presence, Telemetry, and Easily Reconstructible State

"Device active" or "user online" status can use short TTLs refreshed by heartbeats:

~~~text
presence:device:0091 → online
TTL = 90 seconds; heartbeat every 30 seconds
~~~

If a device goes offline, the key expires once heartbeats stop. Still, never treat "key exists" as absolute proof the device is alive **at this exact instant**. Define acceptable detection lag and handle late or duplicate heartbeats.

## 9. Is TTL a Data Retention and Deletion Policy?

TTL can **support** a data retention policy, yet it does not automatically satisfy full permanent-deletion requirements.

An expired key may still linger in:

- **Replicas, snapshots, and backups:** data may persist inside backups taken prior to expiration.
- **Logs and CDC/event streams:** values or derived events may have been recorded in downstream systems.
- **Search indexes or read models:** derived copies may survive until deleted or synchronized.
- **Unreclaimed memory/disk:** logical expiration precedes physical scrubbing.
- **Analytics warehouses and third-party systems:** copies ingested via separate pipelines.

If legal or business rules mandate "completely delete after duration X," establish a process covering **all data copies**, backup retention windows, deletion events, and verification per each system's contract. You cannot prove complete deletion simply by stating "Redis TTL = 86400."

Likewise, TTL is not a reliable scheduler for "send email or trigger job at exactly 10:30." Cache keyspace notifications, even if enabled, are not a durable event queue or exact-time trigger. Scheduled jobs require a durable scheduler/queue paired with business deadlines.

## 10. Monitoring Expiration and Eviction in Operations

Applications should monitor both causes of cache misses. Tracking aggregate cache hit ratio alone cannot tell you whether misses stem from overly short TTLs, undersized memory, or eviction policies.

### 10.1. Useful Metrics

| Metric | What Can It Answer? | Pitfalls When Interpreting |
|---|---|---|
| `keyspace_hits`, `keyspace_misses` | Read hit/miss activity inside Redis | Not automatically equal to API hit ratio; segment by workload |
| `expired_keys` | Rate at which expired keys are reclaimed | Cumulative count does not show exact expiration spikes per second |
| `evicted_keys` | Are evictions occurring due to memory limits? | Does not immediately identify which keys or requests were impacted |
| `used_memory`, `maxmemory` | Memory consumption and configured limit | Not an exact predictor of process RSS or whole-cluster footprint |
| Redis & API p95/p99 latency | Are misses/evictions causing tail latency spikes? | Low latency does not prove cached data is fresh |
| Primary load, QPS, fallback errors | Do misses or cache outages overload the primary store? | Correlate within matching time windows |
| Remaining TTL distribution | Are large batches of keys set to expire simultaneously? | Sample representatively; avoid blind full-keyspace scans in prod |
| Key size and cardinality | Which keys consume excessive memory? | Averages can hide oversized outliers |

In Redis:

~~~redis
INFO stats
INFO memory
INFO keyspace
TTL cache:product:42
PTTL cache:product:42
~~~

Counters `expired_keys` and `evicted_keys` are most informative when tracked as **rates per minute/hour** alongside read load, write throughput, and latency. For example, rising `evicted_keys` coinciding with higher API p99 and primary QPS suggests cache capacity pressure—though verify carefully, since higher misses can also stem from new traffic or heavy application invalidation.

### 10.2. Alerting by Impact

Do not apply one generic "cache hit ratio below 90%" alert across all key types. Different data carries different risks:

- Catalog caches can tolerate misses as long as the primary store handles the load.
- Stampede-prone hot-key caches need alerts when concurrent misses spike.
- Rate-limiting keys lost prematurely can weaken traffic protection.
- Unwanted session evictions can log users out prematurely.
- Temporary control keys like dedup/idempotency must either tolerate key loss safely or live in a durable store.

Tie SLOs and alerts to **latency, error rates, consistency bounds, and business impact**, not Redis memory alone.

## 11. Testing TTL and Eviction on a Representative Workload

A verification testbed can use a dedicated test Redis instance with distinct key groups:

- **Group A:** 100,000 product detail keys, 600s TTL, read under a Zipf/hot-key distribution.
- **Group B:** 10,000 session keys, 1,800s sliding TTL, uneven activity patterns.
- **Group C:** 20,000 temporary counters with 60s TTL.
- **Group D:** a set of keys without TTL to test whether the policy permits evicting them.

Scale counts, value sizes, TTLs, and request rates to reach memory pressure **safely in a test environment**. With 1 KiB values, 100,000 items already total ~97.7 MiB of raw payload—**excluding** key names, metadata, internal structures, fragmentation, replication, and other overhead.

### 11.1. Test Matrix

| Scenario | Fixed / Varied Parameters | What to Measure |
|---|---|---|
| **TTL without memory pressure** | Ample memory, keys with varied TTLs | When reads turn into misses; expired key counts |
| **Full memory + `allkeys-lru`** | Increase key count under steady workload | `evicted_keys`, hit ratio, hot-key survival, API p99 |
| **Full memory + `volatile-ttl`** | Mix of keys with and without TTL | Which keys get evicted; write errors when candidates run out |
| **Full memory + `noeviction`** | Prevent policy-based key eviction | Which operations fail; whether fallback degrades the app |
| **Synchronized expiration** | Many keys sharing identical creation time and TTL | Primary QPS spike, stampede, queuing, timeouts |
| **TTL jitter** | Same total keys with staggered deadlines | Peak load reduction vs. synchronized expiration |
| **Cache disconnected** | Cache reads/writes temporarily fail | Fallback behavior, rate limits, latency, error rates |
| **Overwrite / renew key** | `SET`, `SET ... EX`, `KEEPTTL`, `GETEX` | Whether deadlines persist as intended or clear/extend unexpectedly |

To draw valid conclusions, record Redis/driver versions, node count, machine specs, memory limits, key/value sizes, key distribution, sent vs. completed RPS, p95/p99 latency, error rates, and retry counts. Never report peak throughput while ignoring rejected or timed-out requests.

### 11.2. Example Result Analysis (Illustrative Numbers)

| Configuration | Hit Ratio | Evictions/min | Read API p99 | Observation |
|---|---|---|---|---|
| Ample memory, 600s TTL | 94% | 0 | 38 ms | Unpressured baseline |
| Reduced memory, `allkeys-lru` | 78% | 12,000 | 160 ms | Misses rise due to pre-TTL eviction |
| Same memory, 60s TTL | 64% | 0 | 210 ms | Misses driven mainly by short TTL lifetime |
| 600s TTL, synchronized expiry | 91% avg | 0 | 740 ms at peak | Average hit ratio hides synchronized spike |
| Valid staggered TTL + single-flight | 92% | 0 | 95 ms at peak | Mitigates stampede when implemented properly |

This is an **illustrative table for reasoning practice**, not a real product benchmark. Confirm root causes by correlating expiration/eviction timestamps, primary-store request surges, and execution conditions.

## 12. Choosing TTL and Eviction Policy by Data Purpose

| Key–Value Data | What Is TTL Typically Used For? | Is Eviction Acceptable? | Additional Design Concerns |
|---|---|---|---|
| Product detail cache | Bound staleness and prune unused items | Usually yes, with healthy fallback | Invalidation, jitter, stampede protection |
| Expensive query result cache | Control freshness | Possible, though heavy eviction spikes load | Headroom, warm-up, single-flight |
| Login session | End inactive/expired sessions | May cause premature logouts; depends on requirements | Absolute cap, revocation, authoritative state |
| Temporary OTP / secret | Bound validity window | Early loss hurts UX; over-retention adds risk | Security deadline validation, one-time consumption |
| Rate-limit counter | Clean up old window counters | May unexpectedly reset user limits | Atomicity, bypass prevention, failure handling |
| Idempotency / dedup key | Retain markers across retry window | May permit duplicate execution | Durable store / business constraints |
| Online presence / heartbeat | Mark inactivity | Often tolerates brief inaccuracy | Offline detection window, late heartbeats |
| Unique transactional data | Should not rely on cache-style TTL | Typically **no** | Persistence, replicas, recovery, policy-driven deletion |

Decision principle: **TTL expresses desired lifecycle; eviction expresses how the system reacts to resource pressure**. If a value can be dropped early, the application must reconstruct it or handle absence gracefully. If a value must never vanish before its deadline, choose a storage model and guarantees suited for durability—not merely a longer TTL.

## 13. Case Study Exercise

An e-commerce service manages four key types:

~~~text
cache:product:42       TTL = 10 minutes, rebuilt from Product DB
session:user:7         TTL = 30 minutes, refreshed on activity
idem:checkout:req-81   TTL = 24 hours, prevents duplicate checkout
rate-limit:user:7      TTL = 60 seconds, limit 100 requests/window
~~~

The system allocates only 1 GiB to the Redis instance, yet key volume surges during a flash sale. Operators evaluate `allkeys-lru`, `volatile-ttl`, and `noeviction`.

Answer the following:

1. If `cache:product:42` is evicted after 2 minutes, is that a TTL bug? What should the application do?
2. If `session:user:7` is removed by eviction, how are users affected? Can extending TTL fix this root cause?
3. If `idem:checkout:req-81` is evicted after 3 minutes, what happens when a client retries? Should Redis alone be trusted to prevent duplicate orders?
4. If `rate-limit:user:7` is evicted before the 60-second window ends, why is this an operational safety flaw?
5. Under `volatile-ttl`, if most memory is occupied by keys **without a TTL**, what failure can occur?
6. Under `noeviction`, do keys with TTL still expire, and what happens to new writes once memory is exhausted?

**Reasoning hints:** Product caches can tolerate eviction if the primary store and stampede protection absorb the load. Sessions, idempotency, and rate limits must be evaluated by the business cost of losing keys; never colocate critical state with an eviction policy lacking proper safeguards. `volatile-ttl` does not mean "only evict expired keys," and `noeviction` does not mean "no expiration."

When designing a key–value model, ask **three separate questions**: "When is this value logically invalid?", "Under memory pressure, can this value vanish early?", and "When a read misses, what will the system do?" Answering all three clearly equips you to choose the right TTLs, eviction policies, refresh mechanisms, and recovery paths.
