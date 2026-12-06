# TTL, Expiration, and Eviction Policies When Memory Reaches Its Limit

## 1. Why Can a Redis Key Disappear Even When the Application Did Not Delete It?

In Redis, a successful `SET` does not mean a value will live forever. A key can disappear due to **expiration**, **memory-pressure eviction**, **application deletion**, **overwriting/renaming**, or **loss during an outage if persistence and replication do not protect the data**.

Suppose a Java service writes shipment status into Redis:

```redis
SET tracking:shipment:S-101 "IN_TRANSIT" EX 300
```

Redis replies `OK`. Five minutes later, the application calls `GET tracking:shipment:S-101` and receives `nil`. That may be completely valid by contract: this key is a **five-minute TTL cache**, so after expiration the application must read from the authoritative source again. Yet if another key is a transaction receipt that must never be lost, Redis evicting that key under `maxmemory-policy allkeys-lru` is a **lifecycle design bug**.

This lesson belongs to the **Redis Storage** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, which practices NoSQL access design in Java, compares MongoDB, Redis, Cassandra, and Neo4j, and weighs consistency, durability, indexing, and failure handling. The focus here is **TTL, expiration mechanics, memory limits, and Redis eviction policies**. The goal is knowing **which data may vanish, why it vanished, how applications react, and how to test that behavior**.

After this lesson, you will be able to:

1. Configure TTLs in seconds/milliseconds and distinguish keys that exist, have no TTL, or no longer exist.
2. Understand that Redis uses **passive/lazy expiration** and **active expiration** without promising millisecond-exact physical deletion.
3. Explain all eight `maxmemory-policy` groups and select among them per workload.
4. Write Java operations in Lettuce or Spring Data Redis that attach TTLs **atomically with the write** when required.
5. Prevent cache stampedes, cache avalanches, stale data, and refreshes that strip TTLs.
6. Distinguish expiration/eviction from persistence, replication, failover, and uncertain write outcomes.
7. Monitor `expired_keys`, `evicted_keys`, memory pressure, hit/miss rates, and test edge cases.

## 2. Lifecycle of a Key: Expire, Evict, Delete, and Data Loss Are Four Different Paths

A simplified view:

```mermaid
flowchart TD
    WRITE[Java writes key to Redis] --> ACTIVE[Key exists]
    ACTIVE -->|TTL reached| EXP[Expired]
    ACTIVE -->|Memory pressure and policy permits| EVICT[Evicted]
    ACTIVE -->|DEL/UNLINK or overwrite| REMOVE[Deleted or replaced]
    ACTIVE -->|Crash/failover drops unpersisted write| LOSS[Lost after failure]
    EXP --> MISS[GET may return nil]
    EVICT --> MISS
    REMOVE --> MISS
    LOSS --> MISS
    MISS --> READ[App decides to read source / report error / rebuild]
```

A `nil` reply **carries no reason** for why the key is missing. Redis `GET` does not return "MISS_BECAUSE_TTL", "MISS_BECAUSE_EVICTION", or "MISS_BECAUSE_RESTART." Diagnosing requires combining business contracts, inspection commands, metrics, logs, and operational context.

| Mechanism | Condition | Requires TTL? | Involves `maxmemory`? |
| --- | --- | --- | --- |
| **Expiration** | Key passed its expiration timestamp | Yes | Can occur even with abundant free RAM |
| **Eviction** | Memory exceeded managed threshold and policy picked key | Depends on policy: `volatile-*` requires TTL; `allkeys-*` does not | Yes |
| **Explicit deletion** | `DEL`, `UNLINK`, overwrite, app logic | No | Not necessarily |
| **Post-incident data loss** | Write did not survive per AOF/RDB/replication/failure model | No | Not necessarily |
| **Never existed** | Key was never created or key name/scope is wrong | No | No |

If a logged-in user loses their session, the cause could be an intentionally short TTL, RAM-pressure eviction, unpersisted session state before failover, or the app accidentally querying the wrong key. Never "fix" everything by simply raising TTLs: longer TTLs **increase the live dataset and eviction pressure**.

### 2.1. Classify Data Before Configuring Redis

| Data Type | Can Auto-Expire? | Can Be Evicted? | How to Recover |
| --- | --- | --- | --- |
| Product catalog cache | Yes, after reasonable cache lifetime | Yes, if reconstructible | Re-read MongoDB or authoritative source |
| Order detail cache | Yes, per freshness policy | Yes, if API tolerates misses | Read primary source; never equate miss with "no order" |
| Login session | Yes, per session policy | Only if business accepts abrupt logouts | Re-login or restore session per architecture |
| Rate-limit counter | Yes, per control window | Weigh carefully: early eviction breaks rate policy | Design keys/windows/reliability appropriately |
| Transaction idempotency receipt | Delete only after retry/reconciliation window | **Should not** allow arbitrary eviction if sole proof | Durable receipt at source with sufficient guarantees |
| Unprocessed queue/event | Retention after meeting contract, not arbitrary TTL | Eviction can drop work | Persist events/jobs durably with replay/checkpoints |
| Graph projection / cached report | Yes, per TTL/refresh policy | Yes, if rebuildable | Regenerate from events/source |

These are policy examples, not universal mandates. **A key deserves the label "cache" only when losing all keys truly loses no unique information and breaks no invariants.**

## 3. What Is TTL? Relative TTL vs. Absolute Expiration

`TTL` (*time to live*) is the remaining lifetime of a key before Redis considers it expired. Redis also supports specifying an **absolute expiration timestamp**.

Redis CLI example:

```redis
SET product:42:summary '{"price":250000}' EX 120
TTL product:42:summary
PTTL product:42:summary
```

- `EX 120` attaches roughly 120 seconds of lifetime.
- `TTL` returns remaining seconds at second resolution.
- `PTTL` returns remaining milliseconds.
- Once expiration passes, the key should no longer be treated as valid even before memory is physically reclaimed.

TTL is **not time since last access**, unless the application or advanced configuration explicitly refreshes expiration upon reads.

### 3.1. Special Return Values of `TTL`/`PTTL`

| Result | Meaning | Java Handling |
| --- | --- | --- |
| Non-negative integer | Key exists with remaining lifetime | Can compute/display TTL, watching resolution |
| `-1` | Key **exists with no expiration** | Check whether contract allows immortal keys |
| `-2` | Key **does not exist** | Cache miss or other state; never guess cause |

Example:

```redis
SET demo:ttl "value" EX 30
TTL demo:ttl
PERSIST demo:ttl
TTL demo:ttl
DEL demo:ttl
TTL demo:ttl
```

Expected: the first `TTL` returns remaining seconds; after `PERSIST`, it returns `-1`; after `DEL`, it returns `-2`. The first number need not equal exactly 30 because time elapsed.

Returning `-2` **does not prove the key ever expired**: it might never have existed or was just deleted/evicted. If a use case needs history, design a separate receipt or event log.

### 3.2. Expiration-Related Commands

| Command | Function |
| --- | --- |
| `EXPIRE key seconds` | Attach relative expiry in seconds |
| `PEXPIRE key milliseconds` | Attach relative expiry in milliseconds |
| `EXPIREAT key unixSeconds` | Attach absolute expiry in epoch seconds |
| `PEXPIREAT key unixMilliseconds` | Attach absolute expiry in epoch milliseconds |
| `TTL key` / `PTTL key` | Read remaining lifetime |
| `EXPIRETIME key` / `PEXPIRETIME key` | Read absolute expiry timestamp on supporting Redis (e.g., Redis 7+) |
| `PERSIST key` | Strip expiration, keeping key if present |
| `SET key value EX ...` | Write value and attach TTL in one command |
| `SET key value PX ...` | Write value and attach millisecond TTL in one command |
| `SET key value KEEPTTL` | Replace value while keeping existing TTL |
| `GETEX key EX ...` | Read and simultaneously update TTL on supporting Redis (Redis 6.2+) |

Do not assume every deployment runs the same Redis version. Before adopting a newer command, verify server version, client library, Redis Enterprise/managed service support, and ACL policies.

### 3.3. Setting Absolute Timestamps and System Clocks

Redis records expiration as an absolute timestamp when storing state. If the server clock jumps forward sharply or infrastructure suffers severe skew, keys may expire unexpectedly. Clock synchronization and NTP monitoring are vital operations tasks.

For business deadlines like "verification code expires strictly at 12:00 UTC," never rely solely on key existence when audit proof is required. Persist `expiresAt` in a sufficiently reliable source and check it during verification; Redis can serve as a fast-access layer. If expiry governs monetary or order transitions, define the authoritative source and failover behavior.

## 4. `SET` and `EXPIRE`: Saving and Setting TTL Requires Atomicity

A common flawed implementation:

```redis
SET otp:user-101 "123456"
EXPIRE otp:user-101 300
```

If the connection or process fails between commands, `SET` succeeded while `EXPIRE` never ran. The OTP key can linger **with no TTL**; that is a severe security bug if the system relies on expiration to prevent code reuse.

The right approach when writing a value with TTL:

```redis
SET otp:user-101 "123456" EX 300
```

This is **one Redis command**, so the server executes value storage and TTL assignment atomically within the command's single-key scope. Similarly:

```redis
SET checkout:attempt:OP-101 "PENDING" PX 15000
```

The second command sets a 15,000 ms TTL, purely illustrating TTL; never use a 15-second `PENDING` key as the final idempotency receipt for a transaction that may retry across days.

### 4.1. Plain `SET` Can Erase an Existing TTL

Suppose:

```redis
SET cache:order:101 "OLD" EX 120
TTL cache:order:101
SET cache:order:101 "NEW"
TTL cache:order:101
```

A plain `SET` without a TTL policy typically **strips the old expiration** because it replaces the key's value. Afterward `TTL` returns `-1`, leaving the cache immortal (unless evicted/deleted). This is a frequent bug when implementing `refreshCache` and forgetting the TTL.

To renew TTL when refreshing, use `SET key value EX duration`. To **keep the old deadline** despite replacing the value:

```redis
SET cache:order:101 "NEW" KEEPTTL
```

Yet `KEEPTTL` is not automatically right for every case. If a key only had 1 second left, writing a fresh value while preserving the old TTL causes the new data to vanish in roughly 1 second; choose according to your cache contract.

### 4.2. Commands That Modify Values Without Necessarily Dropping TTL

Operations mutating the **contents** of a key without replacing the whole key typically preserve expiration. For example:

```redis
HSET cart:101 itemCount 2
EXPIRE cart:101 1800
HSET cart:101 totalItems 3
TTL cart:101
```

Modifying a Hash field via `HSET` normally does not clear the TTL attached **to the Hash key**. Commands like `INCR` or `LPUSH` also follow rules preserving expiration on existing keys, unlike `SET` replacing a key.

Even so, do not guess from command names alone. When combining `RENAME`, `RESTORE`, `SET`, or high-level libraries, inspect each contract. Unit/integration tests must assert `TTL` after updates, especially across upgrades or cache-layer refactors.

### 4.3. Conditional TTL Assignment: NX, XX, GT, LT

Redis supports conditional options on `EXPIRE` in supporting versions:

```redis
EXPIRE cache:order:101 300 NX
EXPIRE cache:order:101 300 XX
EXPIRE cache:order:101 600 GT
EXPIRE cache:order:101 30 LT
```

- `NX`: set expiry only when the key has no expiration yet.
- `XX`: set expiry only when the key already has an expiration.
- `GT`: update expiry only if the new expiration timestamp is **greater than** the current expiry.
- `LT`: update expiry only if the new expiration timestamp is **less than** the current expiry.

Use these options only where supported by server version and never combine them arbitrarily. For `GT`/`LT`, a key without expiration is treated as having infinite expiry under comparison semantics. If the app intends "cap expiry so it cannot be extended further," `GT` has the opposite effect; test cases where keys are absent or lack TTLs.

### 4.4. `GETEX` and Sliding Expiration

```redis
GETEX session:101 EX 1800
```

This command reads the value and resets expiration to 30 minutes from the operation, per supported Redis syntax. It fits **sliding expiration** models when business logic extends active sessions on access.

However:

- Regular `GET` does not refresh TTL.
- `GETEX` mutates key state, triggering writes/replication and altering lifecycle.
- If every read resets TTL, a key can outlive expected retention policies.
- For sessions with a **hard absolute cap** (such as 24 hours max from login), also enforce `absoluteExpiresAt`; sliding expiration must never exceed the hard limit.
- Under memory pressure, a refreshed TTL does not shield the key from eviction if policy permits.

Never turn on sliding expiration just to boost cache hit ratios when business rules require fixed-interval expiry.

## 5. How Does Redis Expire Keys?

Redis uses two complementary mechanisms:

1. **Passive/lazy expiration**: when a client accesses an expired key, Redis checks and handles it as expired, preventing stale reads.
2. **Active expiration**: Redis periodically checks and reclaims keys whose expiration has passed even when nobody accesses them, via background work per Redis version mechanics.

This yields two consequences:

- **Logical expiration** and **physical memory reclamation** do not necessarily occur in the exact same millisecond.
- Large numbers of keys expiring simultaneously can spike CPU, memory, and latency around that timestamp.

### 5.1. "TTL = 60" Does Not Mean Deletion Happens at Exactly Second 60

Once the deadline passes, applications should not consider the key valid. Redis tries to reclaim keys proactively or on access. Still, a monitor watching RAM may not see memory drop immediately due to expiration scanning intervals and the memory allocator.

Never write integration tests like "sleep exactly 1,000 ms then assert RAM dropped by X bytes." Test **read semantics** and allow reasonable wait windows for memory/metric reclamation.

In supporting Redis versions, `active-expire-effort` tunes how aggressively background expiration runs, trading CPU for fewer expired keys lingering in data structures. Adjust it only with metrics and testing; never treat raising effort as a substitute for sensible TTLs or RAM sizing.

### 5.2. `expired` Keyspace Notifications Are Not a Durable Event Queue

Redis can emit keyspace/keyevent notifications when enabled. However, these notifications use Redis's Pub/Sub mechanism and are **not a durable replayable event log**.

Important:

- `expired` notifications fire when Redis actually processes the expiration, not guaranteed at the exact TTL millisecond.
- If consumers are disconnected when emitted, notifications can be lost.
- Never use notifications as the sole trigger for money transfers, order refunds, contract cancellations, or mandatory audits.
- When workflows must fire at a deadline, persist the deadline/operation in an authoritative store and run a recoverable scheduler/job or durable queue.

For example, "auto-cancel unpaid orders after 15 minutes" should not rely solely on `pending-order:<id>` expiring and a listener catching the notification. You need a **recoverable process** that checks order state upon execution and handles retries/idempotency.

### 5.3. Replication and Expiration

In deployments with replicas, expiration interacts with replication. The primary coordinates expiration and propagates deletions to replicas; replicas may behave as if keys expired logically by clock even while physical removal/propagation is in flight.

Therefore:

- Never treat a key lingering on a replica or client-side cache as proof a business deadline hasn't passed.
- Never assume all replicas reclaim RAM simultaneously.
- During failover, check remaining TTLs, node clocks, replication lag, and recovered state.
- TTL does not guarantee an ACKed write survives failover; that is a separate AOF/RDB, replication, and durability question.

## 6. TTL Governs Lifetime, Not Proof of Freshness

A cache key sitting with 200 seconds of TTL left **does not prove its value is the latest version**.

Timeline:

```text
t0  MongoDB authoritative order S-101 = IN_TRANSIT, version 7
t1  Redis caches version 7 with TTL = 300 seconds
t2  MongoDB updates order = DELIVERED, version 8
t3  Cache invalidation event is delayed
t4  Redis GET returns version 7, TTL remains 240 seconds
t5  Consumer invalidates/refreshes, Redis eventually returns version 8
```

At `t4`, the key has not expired yet, yet it is **stale** relative to the authoritative source. TTL caps only how long a key stays **from when the TTL was attached**, not whether the value during cache fill was up to date or whether invalidation ran reliably.

Even `EX 300` does not guarantee "data is at most 5 minutes stale" in every architecture: if cache fill reads from a lagging replica, the record started stale; if faulty refreshes reset TTL, it persists longer. Guaranteeing freshness requires source versions, clear update watermarks, and matching read policies.

### 6.1. Which Business Cases Fit TTL?

| Use Case | What Role Does TTL Play? | What Else Is Needed for Strict Requirements? |
| --- | --- | --- |
| Recommendation lists | Caps how long result snapshots live | Refresh rules, deployment version |
| Mutable price cache | Reduces load on source | Invalidation on price change; never settle payments from stale cache |
| Public delivery tracking | Accepts bounded display lag per policy | Version/watermark and canonical source for confirmation actions |
| OTP | Auxiliary enforcement of short validity | Hard expiry, single-use guard, security, authoritative verification |
| Session | Inactivity or absolute timeout | Safe refresh management, permissions, logout handling |
| Rate limit | Defines control window | Atomic ops, non-disruptive eviction policy |
| Idempotency receipt | Retains trace to block duplicate retries | Sufficiently long retention, durable storage, no arbitrary eviction |

**Shorter TTL is not always "safer"**: it can raise source read traffic and cache stampedes. Longer TTL is not always "cheaper": it enlarges the live dataset and staleness exposure. Balance freshness, performance, RAM, and correctness.

## 7. TTL by Redis Data Type: What Level Does Expiration Apply To?

Redis supports Strings, Hashes, Lists, Sets, Sorted Sets, Streams, and more. Under the traditional model, expiration attaches to the **key holding the structure**, not independently to each element of a List, Set, or Sorted Set.

| Structure | Example | Meaning of `EXPIRE` |
| --- | --- | --- |
| String | `order:101:summary` | Entire string value expires |
| Hash | `session:101` with multiple fields | Entire hash key expires |
| List | `jobs:pending` | Whole list expires, not individual jobs |
| Set | `online:users` | Whole set expires |
| Sorted Set | `leaderboard:hourly` | Whole sorted set expires |
| Stream | `events:shipment:101` | Whole stream key expires |
| JSON/module-specific | Depends on Redis module | Verify module contract and key-level TTL |

If a Sorted Set holds events where **each element must live 24 hours from write time**, `EXPIRE feed:key 86400` only bounds **the whole key**, without pruning members older than 24 hours when new members arrive.

### 7.1. Per-Member Retention Requires Explicit Operations

Example storing timestamps as scores in a Sorted Set:

```redis
ZADD device:events:100 1732871700 "EVT-101"
ZADD device:events:100 1732871800 "EVT-102"
ZREMRANGEBYSCORE device:events:100 -inf 1732871750
```

`ZREMRANGEBYSCORE` removes members with scores up to the chosen cutoff; the application computes the epoch-second threshold. This is **application-enforced per-member retention**, completely distinct from `EXPIRE` on the whole key.

For Redis Streams, evaluate `XTRIM` and stream max-length/min-ID retention alongside consumer groups and pending entries. Never set a short TTL on an entire stream holding unprocessed jobs expecting individual jobs to finish safely.

### 7.2. Notable Exception: Hash Field Expiration in Newer Redis

Newer Redis versions (from Redis 7.4 in supporting deployments) offer **hash field expiration** commands such as `HEXPIRE`/`HPEXPIRE`, allowing TTLs on **individual hash fields**. This is an added capability and **does not mean List/Set/ZSet members gain independent TTLs automatically**.

When using hash field expiration, check Redis server versions, client libraries, and data structures—especially when multiple services run different client versions. Never assume `EXPIRE hash:key` and `HEXPIRE hash:key field` operate on the same scope.

## 8. `maxmemory` and Why Redis Needs Eviction Policies

When many keys live in RAM, Redis needs an operational memory ceiling. `maxmemory` sets the threshold triggering Redis's memory management policy when exceeded; `maxmemory-policy` decides whether keys can be evicted or RAM-growing commands rejected.

Example config:

```conf
maxmemory 512mb
maxmemory-policy allkeys-lru
```

These numbers are illustrative, **not production defaults**. Reserve memory for the OS, Redis overhead, buffers, replication/AOF, fragmentation, container overhead, and traffic bursts.

Important distinctions:

- `maxmemory` does not equal disk size for AOF/RDB.
- `maxmemory` is not a promise that process RSS stays strictly under that threshold.
- Eviction algorithms inspect Redis memory accounting per its internal rules; some buffers/overhead are counted differently from `used_memory`.
- Large commands, replication buffers, or allocator behavior can push process RAM well above pure key-value bytes.
- If **no eligible key exists to evict** under the active policy, Redis can reject memory-increasing commands with errors like `OOM command not allowed...`.

### 8.1. `noeviction` Does Not Mean "Redis Never Deletes Keys"

Configuration:

```conf
maxmemory 512mb
maxmemory-policy noeviction
```

`noeviction` means **no proactive key eviction due to `maxmemory`**. Yet keys with TTLs still expire, applications can still call `DEL`, and data can still be lost in incidents if persistence/replication are inadequate.

Once memory hits the limit, commands needing extra RAM can fail. Read-only or memory-freeing commands may continue per Redis semantics. So `noeviction` is not universally "better": it guards against **arbitrary eviction** at the expense of **write availability** when RAM runs out.

For transaction data that must never vanish, `noeviction` is only **one factor to evaluate**, not a substitute for AOF, replication, backups, atomic boundaries, and capacity planning.

### 8.2. Eviction Does Not Wait for TTLs to Expire

If Redis nears full RAM while many keys still have long TTLs left, `allkeys-lru` can evict a key that **has not yet expired**. That is normal eviction behavior; it raises cache misses while letting new writes continue within resource bounds.

Conversely, an expired key may temporarily occupy RAM due to active expiration cadence until reclaimed. **Expiration** and **eviction** cooperate yet trigger on different conditions.

## 9. `maxmemory-policy` Options You Must Know

Redis offers several policies to pick candidates once `maxmemory` is exceeded. Policy names encode **the eligible key set** and **the selection criterion**:

| Policy | Eligible Eviction Set | Selection / Meaning |
| --- | --- | --- |
| `noeviction` | None evicted for `maxmemory` | Returns errors on memory-allocating commands that cannot fit |
| `allkeys-lru` | All keys | Prefers least recently used keys via **approximate** LRU |
| `allkeys-lfu` | All keys | Prefers least frequently accessed keys via **approximate** LFU |
| `allkeys-random` | All keys | Picks randomly without considering utility |
| `volatile-lru` | Only keys with an expiration | Approximate LRU among keys that have TTLs |
| `volatile-lfu` | Only keys with an expiration | Approximate LFU among keys that have TTLs |
| `volatile-random` | Only keys with an expiration | Random among keys that have TTLs |
| `volatile-ttl` | Only keys with an expiration | Prefers keys with nearer expirations per Redis selection |

### 9.1. `allkeys-*` vs. `volatile-*` Candidate Sets

Suppose Redis contains:

```text
A: cache:product:1      TTL=300s
B: cache:product:2      TTL=600s
C: idempotency:OP-101   no TTL
D: critical:counter     no TTL
```

- `allkeys-lru` or `allkeys-lfu` **can evict C and D** if chosen by the algorithm, despite having no TTL.
- `volatile-lru`, `volatile-lfu`, or `volatile-ttl` choose only keys with expirations like A/B.
- If no keys with TTL remain and Redis still needs RAM, `volatile-*` **has no eligible candidates** and memory-growing commands can fail with OOM like `noeviction`.
- `noeviction` never removes A/B for memory pressure, yet A/B still expire at their TTLs.

Never think `volatile-lru` "completely protects permanent keys across every failure." It only excludes them from **eviction selection**; crashes, accidental deletions, and persistence errors remain separate risks.

### 9.2. LRU Is Recency, LFU Is Frequency

- **LRU (Least Recently Used):** fits when recently accessed keys are likely to be accessed again soon. Products with campaign-driven demand waves often fit LRU.
- **LFU (Least Frequently Used):** helps when a core set of keys sees consistently high access frequency and needs "hot keys" shielded across waves of new entries. Redis uses an approximate frequency counter with decay, not an exact lifetime access count.
- **Random:** simple; works when access has little locality or heuristic tracking is unnecessary.
- **TTL-based:** worth considering when soon-to-expire keys carry less value, though that is merely a business assumption, not universally true.

Redis LRU/LFU use sampling/approximation instead of maintaining an exact global list on every access. Settings like `maxmemory-samples` and LFU parameters trade CPU/memory for accuracy; tune them only after measuring real workloads.

### 9.3. Eviction Is Policy-Driven Data Loss

When Redis caches reconstructible sources, eviction is **normal operation**: the next request misses and reloads. When Redis holds a **payment-limit counter**, evicting the key can reset the quota and break policy. When Redis holds a **unique operation receipt**, eviction can cause retries to look brand new and trigger duplicate effects.

Never mix data with conflicting survival guarantees on a single Redis instance using an `allkeys` eviction policy and expect key naming conventions to protect critical keys. Key prefixes do not create an eviction shield.

## 10. Choosing Policies by Read/Write Paths and Reconstructibility

A decision table:

| Workload | Policy Often Worth Testing | Rationale and Conditions |
| --- | --- | --- |
| Redis as **pure cache**, all keys rebuildable | `allkeys-lru` or `allkeys-lfu` | Uses RAM fully for caching, evicting less useful entries |
| TTL session cache plus some TTL-less keys | Evaluate `volatile-lru` while watching OOM risk | TTL-less keys avoid eviction, yet can fill all RAM |
| Cache where TTL mirrors declining value | `volatile-ttl` if appropriate | Picks soon-to-expire keys, ignoring hotness |
| Session data where sudden drops are severe | Evaluate `noeviction` plus capacity/HA | TTL expiration still valid; OOM fails new session writes |
| Counters/rate limits that must not drop under RAM shortage | Avoid free eviction; typically `noeviction` or dedicated store | Must handle OOM errors and match durability needs |
| Idempotency receipts guarding money/inventory | Prevent eviction; consider authoritative store outside cache | Lost markers can cause duplicate side effects |
| Incomplete queues/jobs | Never use policies that drop jobs arbitrarily | Requires durable queue/stream and explicit retention |

**There is no single best policy for all systems.** For mixed workloads, consider **separating Redis deployments/instances by data tier**: evictable caches, sessions/rate-limits with specific RPOs, and authoritative state using stricter safeguards. Redis Cluster partitions by hash slot/node without creating per-key business protection zones.

### 10.1. Bad Example: `volatile` Policy When Cache Keys Have No TTL

```text
maxmemory = 512mb
maxmemory-policy = volatile-lru
cache:product:1  -> no TTL
cache:product:2  -> no TTL
cache:product:3  -> no TTL
```

When Redis fills RAM, **`volatile-*` finds zero eviction candidates**. The system can start throwing OOM errors despite thinking an LRU policy was enabled.

If it is genuinely a rebuildable cache, `allkeys-lru` is usually better to evaluate, or ensure every cache key receives a TTL. Never patch this by endlessly increasing `maxmemory` without checking why keys lack TTLs.

### 10.2. Bad Example: `allkeys-lru` for Unique-Value Data

```text
idempotency:payment:OP-101 -> APPLIED, no TTL
cache:popular-products     -> ...
maxmemory-policy           -> allkeys-lru
```

When RAM runs tight, Redis can evict receipt `OP-101`. A client retry after a timeout fails to find the key and may trigger a second payment side effect.

The fault **does not** lie in LRU picking the "wrong" key; the architecture allowed Redis to discard a key that had to survive. Move receipts to storage with proper durability/retention or separate workloads and change policies—while still enforcing idempotency where side effects occur.

## 11. Sizing Redis Memory: Key Payloads Are Only Part of RAM

Redis stores keys/values, hash tables, metadata, allocator overhead, replication/AOF buffers, client output buffers, and internal structures. Cached JSON bytes **do not equal** total process RAM used.

Diagnostic commands:

```redis
INFO memory
INFO stats
INFO keyspace
MEMORY STATS
MEMORY USAGE cache:order:101
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

Never run millions of `MEMORY USAGE` calls or `KEYS *` in production to measure memory. To sample keys, use controlled scanning like `SCAN`, keeping in mind `SCAN` can return duplicates and provides no snapshot while keys mutate.

| Metric or Setting | Explanation |
| --- | --- |
| `used_memory` | Memory reported by Redis allocator for data/structures per Redis accounting |
| `used_memory_rss` | Physical process memory reported by the operating system |
| `used_memory_peak` | Peak observed memory consumption |
| `mem_fragmentation_ratio` | Indicator of fragmentation/overhead; interpret in context |
| `maxmemory` | Ceiling for memory management policies |
| `maxmemory_policy` | Policy applied under RAM shortage |
| `evicted_keys` | Count of keys evicted over the metric lifetime |
| `expired_keys` | Count of keys expired via TTL over the metric lifetime |
| `keyspace_hits / keyspace_misses` | Cache access efficiency per Redis definitions |
| `dbN:keys,expires,avg_ttl` | Keyspace and TTL stats per database when present |

Rising `evicted_keys` proves memory pressure caused evictions, distinct from `expired_keys` rising due to TTLs. Both can increase cache misses. Measure **rates** over time rather than comparing cumulative totals across process restarts.

### 11.1. Why Can RSS Stay High After Many Keys Expire?

Allocators retain freed arenas for reuse; fragmentation, allocator pages, and buffers can keep `used_memory_rss` from dropping immediately alongside `used_memory`. This does not imply Redis still serves expired keys.

Inspect `used_memory`, `used_memory_rss`, fragmentation, and host/container memory pressure together. Never conclude TTL is broken from RSS alone.

### 11.2. Estimating Capacity from Write Rate and TTL

For a cache where each key is written once and expires naturally, a rough estimate:

\[
\text{live keys} \approx \text{new keys per second}\times \text{TTL seconds}
\]

\[
\text{dataset bytes} \approx \text{live keys}\times \text{average bytes per key and value}
\]

This is only a **rough estimate**: actual usage depends on repeated updates, TTL distribution, value sizes, key metadata, secondary indexes/collections, buffers, replication, fragmentation, and cache hit patterns. If keys have TTLs refreshed continuously, new-key-rate formulas break down.

Illustrative example: 2,000 new keys/sec with a 300-second TTL gives roughly 600,000 concurrent live keys under simple steady state. Actual RAM must be measured in Redis on a representative workload rather than multiplying `600,000 × JSON bytes` and setting `maxmemory` right at that figure.

### 11.3. Data Sizes and Memory Spikes

Beyond steady-state datasets, reserve capacity for:

- Commands producing large temporary results in RAM.
- Copy-on-write during RDB snapshots/AOF rewrites, depending on environment.
- Replication buffers and slow-reading clients.
- Active expiration waves processing many simultaneous expirations.
- Connections, Lua scripts, and complex operations.
- Container, kernel, and infrastructure `memory.max` limits.

Maintain **headroom** so Redis fits safely inside host/container caps. Setting `maxmemory = 100% RAM` risks the OS OOM killer terminating the process before eviction can save it.

## 12. Java with Lettuce: Attaching TTL Alongside Writes

**Lettuce** is a Java Redis client supporting sync and async execution. For cache data, an adapter can use `SETEX` or `SET key value EX` to **write and set TTL in a single command**, rather than calling `SET` then `EXPIRE`.

Example using Lettuce synchronous API:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

final class LettuceTtlExample {
    public static void main(String[] args) {
        RedisClient client =
            RedisClient.create("redis://localhost:6379");

        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {

            RedisCommands<String, String> commands =
                connection.sync();

            // SETEX: write value and TTL in one Redis command.
            String result = commands.setex(
                "cache:product:42",
                120,
                "{\"price\":250000}"
            );

            System.out.println(result);       // Typically "OK".
            System.out.println(
                commands.ttl("cache:product:42")
            );
            System.out.println(
                commands.get("cache:product:42")
            );
        } finally {
            client.shutdown();
        }
    }
}
```

This snippet illustrates local Redis usage. In long-lived web apps, **manage a shared RedisClient/connections appropriately at the application tier**, reusing connections/pools as needed instead of creating a new client and connection per HTTP request.

### 12.1. Reading TTL and Interpreting the Three States

A diagnostic helper can classify states clearly:

```java
enum KeyExpiryState {
    MISSING,
    NO_EXPIRATION,
    EXPIRING
}

record KeyTtl(
    KeyExpiryState state,
    long secondsRemaining
) {}

final class TtlClassifier {
    static KeyTtl classify(Long ttl) {
        if (ttl == null) {
            throw new IllegalStateException(
                "No TTL result from Redis");
        }
        if (ttl == -2L) {
            return new KeyTtl(KeyExpiryState.MISSING, -2);
        }
        if (ttl == -1L) {
            return new KeyTtl(
                KeyExpiryState.NO_EXPIRATION, -1
            );
        }
        if (ttl >= 0) {
            return new KeyTtl(KeyExpiryState.EXPIRING, ttl);
        }
        throw new IllegalStateException(
            "Unexpected Redis TTL value: " + ttl);
    }
}
```

Never interpret `ttl <= 0` as "expired": `TTL=0` can mean the key is still alive with under one second remaining in second-level reporting, whereas `-1` means the key **has no expiry**—the exact opposite meaning.

In business logic, `MISSING` still does not explain why the key vanished. For caches, re-read the canonical source; for payment/idempotency evidence, a missing key may require branching to **unverified** rather than assuming "the operation never ran."

### 12.2. A `SETEX` Timeout Does Not Prove the Key Was Not Written

Suppose the server completes `SETEX`, yet the response is lost. Lettuce can report a timeout in Java while both the key and TTL actually exist in Redis.

For rebuildable caches, rewriting the same value/TTL is usually acceptable under freshness policies. For counters, single-use tokens, receipts, or side-effecting operations, never retry blindly purely from a socket error. Require idempotency and reconciliation at an appropriate source.

Under Redis Cluster, keys must route to the right hash slot via the driver; multi-key scripts must obey **same-slot** constraints. Never chain multiple commands assuming they become an atomic transaction.

## 13. Spring Data Redis: TTL in Adapters

Spring Data Redis provides `StringRedisTemplate` and `RedisTemplate`, giving the application tier Java APIs instead of raw Redis CLI.

Simple adapter example for a shipment status cache:

```java
import java.time.Duration;
import java.util.Optional;
import java.util.concurrent.TimeUnit;

import org.springframework.data.redis.core.StringRedisTemplate;

final class ShipmentStatusCache {
    private static final Duration CACHE_TTL =
        Duration.ofMinutes(3);

    private final StringRedisTemplate redis;

    ShipmentStatusCache(StringRedisTemplate redis) {
        this.redis = redis;
    }

    Optional<String> find(
        String authenticatedTenantId,
        String shipmentId
    ) {
        return Optional.ofNullable(
            redis.opsForValue().get(
                key(authenticatedTenantId, shipmentId)
            )
        );
    }

    void put(
        String authenticatedTenantId,
        String shipmentId,
        String status
    ) {
        redis.opsForValue().set(
            key(authenticatedTenantId, shipmentId),
            status,
            CACHE_TTL
        );
    }

    Long ttlSeconds(
        String authenticatedTenantId,
        String shipmentId
    ) {
        return redis.getExpire(
            key(authenticatedTenantId, shipmentId),
            TimeUnit.SECONDS
        );
    }

    Boolean invalidate(
        String authenticatedTenantId,
        String shipmentId
    ) {
        return redis.delete(
            key(authenticatedTenantId, shipmentId)
        );
    }

    private static String key(String tenantId, String id) {
        // Production: validate/encode key segments to avoid
        // collisions, delimiter ambiguity and unbounded keys.
        return "tracking:" + tenantId + ":" + id;
    }
}
```

`opsForValue().set(key, status, CACHE_TTL)` issues an operation with expiration per client contract; **never split it manually into separate SET then EXPIRE calls**.

Watch out for:

- `authenticatedTenantId` must come from a verified security context, never an arbitrary query parameter.
- `status` here is a plain string; real systems may store `version`, `updatedAt`, or a DTO with a stable codec.
- Key names must exclude PII, sensitive tokens, or unbounded strings; bound/escape/encode each segment.
- `redis.getExpire()` can return `null` or throw exceptions depending on API/connection state; never conflate infra errors with missing keys.
- `delete` returning `false` means the key was not removed in that call; it does not prove the underlying business entity does not exist.
- The three-minute TTL here is **illustrative** and must follow freshness/availability requirements.

### 13.1. Cache-Aside at the Application Tier

Basic flow:

```java
import java.util.Optional;

interface AuthoritativeShipmentStore {
    Optional<String> readStatus(String tenantId, String id);
}

final class ShipmentTrackingService {
    private final ShipmentStatusCache cache;
    private final AuthoritativeShipmentStore source;

    ShipmentTrackingService(
        ShipmentStatusCache cache,
        AuthoritativeShipmentStore source
    ) {
        this.cache = cache;
        this.source = source;
    }

    Optional<String> trackingStatus(String tenantId, String id) {
        Optional<String> cached = cache.find(tenantId, id);
        if (cached.isPresent()) {
            return cached;
        }

        Optional<String> actual =
            source.readStatus(tenantId, id);

        actual.ifPresent(value ->
            cache.put(tenantId, id, value));

        return actual;
    }
}
```

This is **minimal cache-aside**, suitable for views tolerating eventual consistency. It does not yet address races between cache miss/DB read and updates, lacks negative caching or single-flight, and does not classify Redis timeout/connection failures.

Never use this snippet to decide **refunds**, **state transitions**, or **balance checks** if stale cache could affect correctness. Paths requiring read-your-writes or transactional checks must use appropriate sources and policies.

### 13.2. Using Spring Cache with Per-Cache-Name TTLs

When using `@Cacheable`, TTLs can be configured per cache:

```java
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
class RedisCachePolicy {

    @Bean
    RedisCacheManager redisCacheManager(
        RedisConnectionFactory factory
    ) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofMinutes(5))
                .disableCachingNullValues();

        return RedisCacheManager.builder(factory)
            .cacheDefaults(defaults)
            .build();
    }
}
```

This illustrates a single default TTL. Production requires defining key/value serializers with schema versions, protecting sensitive data, tenant-scoped prefixes, and invalidation rules. Default serializers may fail cross-version reads or security needs; never assume annotations are safe automatically.

### 13.3. `@Cacheable` and TTL Do Not Make Projections Authoritative

A method:

```java
@org.springframework.cache.annotation.Cacheable(
    cacheNames = "productCards",
    key = "#tenantId + ':' + #productId"
)
public ProductCard loadProduct(
    String tenantId, String productId
) {
    return productSource.find(tenantId, productId);
}
```

can read from cache for the TTL duration. However:

- When a product's price changes, cached results stay stale until invalidation/refresh.
- `@CacheEvict` after an update does not resolve races with uncommitted source transactions or concurrent readers.
- Cache configuration TTLs can differ from TTLs written directly to the same key via `StringRedisTemplate`.
- In multi-tenant setups, keys must include tenant scope and read permissions; caches are not authorization.
- When Spring Cache enables **time-to-idle** in supported versions, reads may refresh expiry via `GETEX`; understand how that differs from fixed TTL.

Only use `@Cacheable` when the method fits cache semantics and staleness within the published window is allowed.

## 14. Cache Lifetimes Need Refresh and Invalidation Strategies

A complete cache policy covers at least four decisions:

1. **When to create the key?** Cache-aside on miss, preloading, or write-through.
2. **When does it expire?** Fixed TTL, sliding expiration, or absolute deadline.
3. **When to invalidate before TTL?** When source data changes, schema updates, or permissions are revoked.
4. **What to do on miss/error?** Read source, serve approved stale fallback, wait within deadline, or fail explicitly.

A typical architecture:

```mermaid
flowchart TD
    REQ[Java API tracking request] --> CACHE[(Redis cache)]
    CACHE -->|Hit| POLICY{Fresh enough for this use case?}
    POLICY -->|Yes| OUT[Return cached result]
    POLICY -->|No or unverifiable| SOURCE[(Authoritative database)]
    CACHE -->|Miss / expired / evicted| SOURCE
    SOURCE -->|Read succeeds| PUT[SET with TTL and version]
    PUT --> OUT
    SOURCE -->|Timeout/error| ERR[Controlled error or approved fallback]
    WRITE[Authoritative update] --> EVENT[Outbox / change event]
    EVENT --> INVALIDATE[Invalidate/refresh cache]
    INVALIDATE --> CACHE
```

For services requiring exact reads of recently changed status, **bypass the cache** or require `version >= minVersion` from a qualified source. TTL **does not replace** MongoDB read preferences/read concerns/causal sessions, Cassandra consistency levels, or Neo4j bookmarks.

### 14.1. Race Condition: Cache Re-Populated with Stale Data After Invalidation

Examine the timeline:

```text
t0  Thread A: Redis cache miss for order 101.
t1  Thread A: reads MongoDB -> status=IN_TRANSIT, version=7.
t2  Thread B: updates MongoDB -> DELIVERED, version=8.
t3  Thread B: deletes cache order 101 (invalidation).
t4  Thread A: SET cache order 101 = IN_TRANSIT, version=7, EX 300.
t5  Thread C: reads cache and sees version=7 (stale).
```

At `t4`, the cache holds stale data **after a successful invalidation**. A 300-second TTL only bounds how long stale data survives; it never prevents the race. This is a classic bug when cache fills race with updates.

Mitigations:

- Store **source version** in the cache record and permit writes only if not lower than the current cached version via synchronized/atomic logic.
- Drive invalidations/refreshes from sequenced events that reject older updates.
- For sensitive use cases, never rely on cache for decisions; read the authoritative source.
- Use conditional/atomic Redis updates when caching versions; account for TTL and eviction, since losing the key loses the version barrier.
- Test actual A/B interleavings and rapid mutations, not just single cache misses.

Unsynchronized double-delete tricks still leave a race window and cannot satisfy every consistency promise.

### 14.2. Cache Stampede and Thundering Herd

When a hot key expires, concurrent requests all hit misses:

```text
1000 requests --> GET hot-key --> nil
              --> 1000 queries to authoritative database
              --> database overload / timeout
```

This is a **cache stampede**. Very short TTLs trigger frequent misses; identical TTLs across hundreds of thousands of keys can cause a **cache avalanche** when they expire together.

Common mitigations:

- **TTL jitter**: spread expiration times within the allowed freshness budget.
- **Single-flight/request coalescing** within a process, or cross-instance with reliable coordination.
- **Prewarming** or proactive refresh of hot keys before TTL expires.
- **Stale-while-revalidate** if business rules allow briefly serving stale values under hard bounds.
- **Negative caching** for not-found outcomes, with short TTLs and invalidation when new records appear.
- **Rate limits/bulkheads** on cache refills to avoid hammering the primary store when Redis fails.
- **Graceful degradation**: when both source and cache fail, return clear errors rather than fabricating data.

### 14.3. TTL Jitter Must Not Exceed Freshness Budgets

If a cache allows a maximum 300-second TTL, never add random `0..60` seconds and keep claiming "at most 5 minutes stale." Instead, subtract random jitter within the allowed window:

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

final class CacheTtlPolicy {
    static Duration nextTtl() {
        long maxSeconds = 300;
        long reduceBy = ThreadLocalRandom.current()
            .nextLong(0, 61);
        return Duration.ofSeconds(
            maxSeconds - reduceBy); // 240..300 seconds.
    }
}
```

Jitter **does not make stale source data fresher**. It simply reduces synchronized expirations and spreads refresh load.

### 14.4. Negative Caching Needs Bounds and Permission Checks

If users query a non-existent product, caching a `NOT_FOUND` sentinel for a few seconds can cut wasted queries under repeated hits. However:

- The product may be created immediately afterward; negative caches require short TTLs or invalidation.
- `NOT_FOUND` must be separated from database timeouts, permission errors, and mapping bugs.
- In multi-tenant environments, never share negative keys across tenants if that leaks existence or blocks valid access.
- Never cache a connection exception as "does not exist."

A cache miss or negative entry **must never be used as proof that an earlier write failed to commit**.

### 14.5. Cache-Refresh Locks Only Mitigate Performance Contention

A commonly used short lease:

```redis
SET lock:cache:product:42 "random-owner-token" NX PX 3000
```

`NX` lets only one caller acquire the lock if absent, while `PX` bounds lock duration here. On release, verify the owner token and delete atomically (e.g., Lua comparing values) so you do not delete a lock acquired by another caller after the old lease expired.

```lua
-- KEYS[1] = lock key, ARGV[1] = owner token
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

This is a **cache-refill optimization**: if the lock expires early, two callers may both query the source. Never rely on this simple lock pattern as sole proof for exactly-once financial transactions or operations needing distributed fencing.

## 15. Eviction and Persistence/Replication Address Different Risks

Redis data can be protected across restarts by RDB or AOF per configuration, and replicated to replicas. Those features **do not automatically disable eviction**.

| Mechanism | What Does It Protect or Manage? | What Does It Not Replace? |
| --- | --- | --- |
| TTL | Defines how long a value stays valid | Source freshness, durability, access control |
| Eviction policy | Picks which keys to drop under RAM shortage | Backups/recovery, business retention |
| RDB snapshot | Rebuilds state from periodic snapshots | Latest post-snapshot writes, accidental deletes |
| AOF | Logs writes to rebuild state per fsync mode | Off-failure-domain copies, zero-loss guarantees |
| Replication | Keeps copies for HA/reads where permitted | Independent backups, automatic strong consistency |
| Backup/restore | Recovers from data loss or bad operations | Instant availability, memory bounds on live nodes |

If Redis holds rebuildable product caches, losing cache on failover is acceptable, though **post-failover cache stampedes** need planning. If Redis holds sessions or receipts, evaluate RPO/RTO and write durability at ACK time; eviction and TTL must obey data constraints.

### 15.1. `WAIT` Does Not Prevent Eviction

`WAIT` waits for replication acknowledgments per Redis command/connection conditions, while `WAITAOF` in supporting versions waits for AOF conditions. Neither **prevents** `allkeys-lru` from evicting keys when Redis fills up.

Never confuse **received by replica** with **retained across lifecycle**, nor equate replica ACK with fsync on every node. Even with stronger ACKs, an eviction policy that can drop vital receipts still breaks later retry correctness.

### 15.2. Failover While Keys Still Have TTLs

Redis generally stores expiration deadlines so that upon recovery from persistence or replication, keys continue honoring their target deadlines rather than resetting full TTLs from restart time.

Verify through testing:

1. Write a key with a 120-second TTL.
2. Read TTL before inducing failure.
3. Perform controlled failover/restart in test.
4. Read key and TTL after recovery.
5. Verify the key does not "live forever" or reset its TTL against contract.
6. For unpersisted write loss, classify it accurately as a durability loss rather than labeling it "expired."

Node clocks and replication state shape real behavior. Never generalize one successful failover test into proof that every policy/replica preserves TTL identically under all failures.

## 16. Redis Cluster, Multi-Tenancy, and Per-Node Memory Limits

In Redis Cluster, keys are sharded across hash slots on masters/nodes. Each node enforces memory limits and eviction locally. Hence:

- One shard holding hot keys or large data can hit memory pressure even while cluster-wide RAM looks plentiful.
- Keys from tenant A and tenant B can share a node; `allkeys-lru` cannot tell which tenant's data matters more.
- A cluster-wide `maxmemory-policy` is a **configuration management goal** to verify per node, not an automatic value-aware classifier.
- Multi-key Lua scripts or transactions must respect hash slot constraints.
- Monitor rebalancing, failover, and eviction per node rather than only cluster averages.

When you need both short-TTL evictable caches and non-evictable receipts, **separate deployments or storage tiers** are far safer than relying on distinct prefixes inside one shared memory pool.

### 16.1. Do Not Confuse Container Memory Limits with `maxmemory`

In memory-capped containers, leave headroom for Redis overhead, fragmentation, snapshot copy-on-write, buffers, and auxiliary processes. When the OS/container kills the process for exceeding RAM, that happens **outside** Redis's eviction logic. `maxmemory` manages dataset/memory usage under Redis accounting; it does not guarantee RSS stays below container caps at all times.

Meanwhile, with `noeviction` enabled, applications must handle **OOM write failures**. That is part of availability design—never translate write errors into cache misses that flood the primary DB endlessly.

## 17. Observing Expiration and Eviction in Operations

Build dashboards broken down by **Redis instance/node, cache namespace, and use case**, within available metric limits.

Measurements:

| Metric or Signal | Question |
| --- | --- |
| `expired_keys` / growth rate | How many keys expired normally via TTL? Are there simultaneous spikes? |
| `evicted_keys` / growth rate | Is Redis dropping keys due to RAM shortage? Does policy fit workload? |
| `keyspace_hits/misses` | How do hit ratios shift before/after evictions? |
| `used_memory` vs. `maxmemory` | Is dataset nearing eviction or OOM thresholds? |
| `used_memory_rss` / fragmentation | Is there unexpected allocator overhead or fragmentation? |
| `instantaneous_ops_per_sec` | Did Redis load jump from miss/refill loops or scripts? |
| `p95/p99` latency | Are expire storms or memory pressure hurting tail latency? |
| OOM errors | Are writes rejected under `noeviction`/`volatile-*`? |
| Authoritative source load/timeouts | Are cache misses amplifying primary DB traffic? |
| TTL histogram (controlled sampling) | Are keys meant to expire showing `TTL=-1`? |
| `connected_clients` / client buffers | Are slow clients and output buffers creating memory pressure? |
| Replication/persistence health | Are misses caused by failover/data loss or eviction? |

`INFO stats` and `INFO memory` provide visibility, though exact field names can vary by Redis version. Verify commands/metrics against your live deployment.

### 17.1. Alerting on the Right Root Cause

Common scenarios:

- **`evicted_keys` spikes, hits drop, DB traffic rises:** memory pressure/eviction is degrading cache effectiveness.
- **`expired_keys` spikes hourly alongside DB traffic:** many keys likely share batch creation times and identical TTLs; check jitter/prewarming.
- **`used_memory` near `maxmemory`, write OOMs rising, `evicted_keys=0`:** policy is likely `noeviction` or `volatile-*` lacking TTL keys.
- **`TTL=-1` on keys meant to expire in 5 minutes:** a plain `SET` write path likely stripped expiration or a migration wrote TTL-less keys.
- **High RSS while `used_memory` fell:** likely fragmentation/allocator retention rather than expired keys still being served.
- **Misses jump after failover:** check replication lag and persistence rather than blaming short TTLs.

Never put full key names, user IDs, or sensitive tokens in metric labels due to high cardinality and leak risks. Use controlled sample logging for debugging.

### 17.2. When Should TTL and Policy Be Tuned?

Adjust settings based on measurable results:

1. Define KPIs: cache hit ratio, DB QPS, p95/p99, RAM, OOM errors, and evicted key counts.
2. Measure baselines under normal and peak load.
3. Test TTL/jitter or policy tweaks in a representative environment.
4. Compare not just Redis latency but source DB load and response quality.
5. Assess critical-key loss risk, failovers, CPU, and RAM cost.
6. Roll out carefully with a rollback path.

Never pick `allkeys-lfu` merely because it sounds smarter than LRU. Redis uses approximations; real efficiency depends on actual access distributions, item sizes, and how fast hotness shifts.

## 18. Test Matrix for TTL, Eviction, and Failure Cases

Test suites must verify **key semantics**, **performance under low RAM**, **recoverability**, and **business correctness**. Run against disposable/test Redis instances rather than altering `CONFIG SET maxmemory` in production.

| ID | Experiment | What to Verify |
| --- | --- | --- |
| T1 | `SET key EX 2` then `TTL` | Appropriate non-negative TTL, eventually `GET=nil` |
| T2 | `SET key` without TTL | `TTL=-1` |
| T3 | `PERSIST` on live key | Expiration stripped, value remains |
| T4 | `DEL` a key | `TTL=-2`, without inferring cause from `-2` |
| T5 | `SET EX` overwritten by plain `SET` | Old TTL lost; test catches regression |
| T6 | `SET EX` followed by `SET KEEPTTL` | TTL preserved/not dropped |
| T7 | `HSET` on Hash with TTL | Key TTL preserved per command semantics |
| T8 | `GETEX EX` on session | TTL extends per sliding policy; separate hard cap enforced |
| T9 | Many keys expiring simultaneously | Reads do not return expired keys; measure expire storm/latency |
| T10 | `noeviction` with capped RAM | Memory-growing writes can fail OOM; expired keys still expire |
| T11 | `allkeys-lru` under memory pressure | `evicted_keys` rises, TTL-less keys can vanish |
| T12 | `volatile-lru` with zero TTL keys | Can hit OOM despite LRU policy name |
| T13 | `volatile-ttl` with varied TTLs | Observes bias toward sooner-expiring keys; no claim of exact global order |
| T14 | `allkeys-lfu` with hot/cold keys | Compare hit ratio vs. LRU under skewed load |
| T15 | 500 concurrent cache misses | Source load, latency, and single-flight/jitter effectiveness |
| T16 | Stale cache fill after fresh invalidation | Stale cache cannot break read-your-writes on critical paths |
| T17 | Redis restart/failover with active TTL keys | Contracted TTLs stay reasonable per persistence/replication |
| T18 | AOF/RDB fails to save a just-ACKed write | Separate crash data loss from eviction |
| T19 | Receipt/idempotency key inside cache workload | Cannot be evicted if required as evidence |
| T20 | TTL on Sorted Set of multiple events | Whole key expires, not per-member auto-expiry |
| T21 | `ZREMRANGEBYSCORE` by cutoff | Older members pruned properly, newer ones remain |
| T22 | `expired` keyspace notification delayed/lost | Critical workflows do not rely on notification alone |
| T23 | Huge payloads, slow clients | RAM overhead, buffers, and container limits stay safe |
| T24 | Redis Cluster skewed hot keys | Monitor per shard rather than cluster totals |

### 18.1. Testing Expiration Without Exact Millisecond Timing

Java pseudocode example:

```java
void keyEventuallyExpires(RedisCommands<String, String> redis)
    throws InterruptedException {

    redis.setex("test:short-lived", 2, "ok");
    assert "ok".equals(redis.get("test:short-lived"));

    long deadlineNanos =
        System.nanoTime() +
        java.util.concurrent.TimeUnit.SECONDS.toNanos(6);

    while (System.nanoTime() < deadlineNanos) {
        if (redis.get("test:short-lived") == null) {
            return; // Logical expiration observed.
        }
        Thread.sleep(50);
    }
    throw new AssertionError("Expected key to expire");
}
```

In Java, `assert` executes only with `-ea`; real tests should use JUnit/AssertJ. The six-second wait illustrates avoiding flaky tests under small loads; run in an environment with controlled clocks and Redis. Never assert at exact 2,000 ms boundaries and declare a failure due to scheduler/jitter variance.

### 18.2. Memory-Pressure Policy Tests Must Use Isolated Redis

An eviction experiment requires a dedicated test Redis instance with `maxmemory` high enough to start yet below the total dataset loaded:

1. Launch a disposable Redis instance free of user data.
2. Set the target `maxmemory` and `maxmemory-policy` for the experiment.
3. Pre-load a set of TTL keys and TTL-less keys with controlled payloads.
4. Increase load until eviction or OOM occurs.
5. Record `INFO stats`, `INFO memory`, `TTL`, and `GET` outcomes.
6. Compare `allkeys-*`, `volatile-*`, and `noeviction` across clean resets.
7. Measure business outcomes when critical keys vanish, not only Redis metrics.

Never run `KEYS *` in production to discover which key got evicted: an evicted key is already gone from the keyspace. Test suites can cross-check against a seeded source key list; production requires metrics/logs/audits if per-key tracing is needed.

### 18.3. How Should Applications React to OOM Errors?

When Redis is strictly a cache, a write OOM can be allowed to **skip cache fill** while still returning the source read, with metrics/alerts; never let cache write failures alter business outcomes while the source is healthy.

When Redis is the sole recorder of critical state, **an OOM write failure cannot be treated as success**. The API must return a justified error or unknown outcome depending on send/receive phase, guard idempotency, and avoid executing downstream effects assuming the write succeeded.

If a MongoDB write commits while the subsequent Redis cache update hits OOM, the accurate state is **source committed, cache update failed**, requiring invalidation/replay to converge. Never roll back or declare a MongoDB write failed simply because Redis cache is full.

## 19. Anti-Patterns and Fixes

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Separate `SET` then `EXPIRE` for OTP/session | Crash between commands leaves TTL-less key | Write atomically via `SET ... EX/PX` |
| Updating cache via plain `SET` without TTL | Key lives indefinitely unintentionally | Supply new TTL or intentional `KEEPTTL` |
| Treating `TTL=-1` as expired | Key is actually alive with no expiry | Classify `-1`, `-2`, and non-negative values |
| Relying on keyspace `expired` events for money transfers | Delayed/lost events, no replay | Durable workflows, schedulers, canonical state |
| Using Redis TTL as proof of freshness | Key exists while data is stale | Versioning, invalidation, authoritative reads |
| `volatile-lru` for TTL-less caches | Zero eviction candidates, OOM | Use `allkeys` if evictable, or attach valid TTLs |
| `allkeys-lru` for sole idempotency receipts | Marker vanishes before retry | Persist durable receipts or separate workloads |
| Thinking `noeviction` prevents all key loss | TTL/DEL/crashes still occur | Separate expiration, durability, and eviction |
| Increasing TTL to "solve" cache misses | Raises stale data and RAM pressure | Measure source QPS, freshness, capacity, policy |
| Same TTL for batch-created keys | Simultaneous expiry, cache avalanche | TTL jitter/prewarming within freshness budget |
| Cache miss -> all requests query source | Stampede overloads DB | Single-flight, concurrency caps, prewarm |
| Negative-caching a DB timeout | False "not found," hides outages | Cache only confirmed not-found results |
| Attaching TTL to a Stream of pending jobs | Entire stream can expire mid-work | Workflow-driven retention/ack/checkpoints |
| Assuming Sorted Set members expire individually | Old members remain until whole key trims | Trim by score or change model |
| Watching `used_memory` while ignoring RSS/buffers | Container still faces OOM killer | Budget headroom, monitor RSS/replication buffers |
| Sharing one policy across tenants/data classes | Eviction ignores business criticality | Separate Redis deployments and bound workloads |
| Returning cache miss on Redis timeout | Masks infra errors, triggers source spike | Policy-driven fallback, observability, deadlines |
| Retrying non-idempotent cache/tx ops after timeout | Duplicate side effects | Operation IDs, reconciliation, proper atomicity |

## 20. Hands-On Exercise: Designing Redis for a Logistics System

A Java app uses MongoDB as the **authoritative source** for orders, Redis for caching, Cassandra for event history, and Neo4j for relationship projections. There are three distinct Redis needs:

1. **Tracking cache**: shipment status for customers; data may lag within a budget and rebuilds from MongoDB.
2. **OTP/session**: strict expiration, must never live forever if TTL attachment fails.
3. **Idempotency receipt**: detects whether a refund request already applied; must not disappear merely because cache RAM filled up.

The environment runs Redis Cluster with 4 masters, and a peak wave creates hundreds of thousands of keys simultaneously.

**Tasks:**

1. Determine whether Redis is authoritative for each key type, consequences of key loss, and recovery source.
2. Pick TTLs and policies for tracking cache; explain why `allkeys-lru` or `allkeys-lfu` can fit when **every key** in that instance is rebuildable.
3. Design keys and write OTPs with one `SET ... EX`; is an absolute expiry also needed?
4. Explain why idempotency receipts must not share `allkeys-lru` if they are sole proof; propose a durable source and sufficient retention.
5. Implement `ShipmentStatusCache` using Spring Data Redis or Lettuce with `get`, `set with TTL`, `TTL`, and `invalidate`.
6. Demonstrate a stale cache-fill race after invalidation; propose versioning/read routing for delivery confirmation screens.
7. Measure `expired_keys`, `evicted_keys`, cache hit/miss, `used_memory`/RSS, p95/p99, OOMs, and MongoDB load during cache outages.
8. Build tests comparing `noeviction`, `volatile-lru`, `allkeys-lru`, and `volatile-ttl` on disposable Redis, identifying which keys can be dropped.
9. Explain why `EXPIRE` on a Stream or Sorted Set is not per-event TTL.
10. Propose how to prevent avalanches when thousands of keys share an expiration without exceeding the staleness budget.
11. Run controlled failovers, check remaining TTLs, and separate unpersisted write loss from expiration.
12. If Redis cache hits OOM after MongoDB committed, how should the app report business status and handle subsequent invalidation?

**Evaluation criteria:** solutions must cleanly separate **why keys disappear**, **lifetime semantics**, **memory-pressure behavior**, **risks to non-reconstructible data**, and **error-handling strategies**. No single config fits cache, OTP, and idempotency receipts alike.

## 21. Checklist Before Deploying TTL and Eviction in Redis

1. **Classify data:** which keys can drop/rebuild vs. unique state or business proof?
2. **Define exact TTLs:** fixed TTL, sliding, absolute deadline, or non-expiring? Is there a hard cap?
3. **Set TTL atomically:** use `SET EX/PX` or equivalents; avoid `SET` then `EXPIRE` windows when guarantees matter.
4. **Verify refreshes:** does `SET` erase TTL? Is `KEEPTTL` used intentionally?
5. **Understand `TTL -1/-2`:** no expiry differs from missing key.
6. **Know TTL scope:** key-level for String/Hash/List/Set/ZSet/Stream, noting hash-field expiry on supporting versions.
7. **Pick the right policy:** `allkeys`/`volatile`, LRU/LFU/random/TTL, or `noeviction` matching data loss tolerance.
8. **Protect vital keys from eviction:** isolate instances/sources or redesign before enabling `allkeys`.
9. **Size memory properly:** leave `maxmemory` headroom for allocators, buffers, snapshots, and container limits.
10. **Separate expiration and eviction:** `expired_keys` differs from `evicted_keys`; also track OOMs.
11. **Avoid relying on `expired` notifications for mandatory workflows:** use durable schedulers/events/reconciliation.
12. **Set explicit cache freshness rules:** TTL does not satisfy read-your-writes; use versions/invalidation.
13. **Prevent stampedes/avalanches:** jitter, coalescing, prewarming, deadlines, and bounded fallbacks.
14. **Plan failover and recovery:** RDB/AOF/replication do not replace eviction/TTL and vice versa.
15. **Test on representative datasets:** hot keys, multi-tenancy, lists/Streams, synchronized TTLs, shard skew, network faults.
16. **Secure keys and metrics:** exclude PII/secrets from public prefixes and metric labels; enforce tenant scoping and ACLs.
17. **Handle misses and errors differently:** valid `nil` differs from Redis timeouts, OOMs, and parse errors.
18. **Verify RPO/RTO when Redis holds critical state:** never treat `SET OK` as proof of surviving every failure.

**Conclusion:** TTL answers **"how long is this key valid?"**, while eviction answers **"when Redis runs short on RAM, which keys may be dropped?"** Both operate independently of durability, replication, and canonical freshness. A well-engineered Java service using Redis **attaches TTLs correctly, picks `maxmemory-policy` per data-loss tolerance, controls cache refreshes, monitors expiration/eviction, and tests both disappearing keys and write rejections**.
