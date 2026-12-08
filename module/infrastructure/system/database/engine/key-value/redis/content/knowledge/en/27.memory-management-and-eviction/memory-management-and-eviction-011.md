# Detecting Key Leaks and Capacity Forecasting in Redis

## 1. Lesson Objectives and Why This Topic Matters

Redis is frequently chosen as a cache, session store, rate limiter, leaderboard, and fast-access data tier thanks to its in-memory processing model. However, access speed does not make memory infinite. A Java application can push Redis near full RAM just from a single `SET` missing a TTL, a Hash accumulating fields without trimming, or a Stream continuously receiving `XADD` without retention.

A common incident:

- Redis initially uses 2 GiB of RAM, then climbs to 7 GiB after three weeks.
- `DBSIZE` and `INFO keyspace` show key counts steadily rising.
- Many keys have `TTL = -1` despite being designed as temporary caches.
- Upon hitting `maxmemory`, Redis begins evicting or returning OOM depending on policy.
- Operations suspects the Java service's JVM is "leaking", yet the true cause lies in Redis key lifecycles and data structures.

This lesson belongs to the **Memory Management and Eviction** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. The learning context covers Redis Strings, Hashes, Sets, Sorted Sets, Streams, TTL, persistence, replication, clustering, Java clients, and performance diagnostics.

Upon completion, learners can:

1. Distinguish **logical key leaks**, **value bloat**, **internal overhead**, and **high RSS from allocator/fragmentation**.
2. Read `INFO keyspace`, `INFO memory`, `INFO stats`, `MEMORY STATS`, `DBSIZE`, and `maxmemory` configurations.
3. Use `SCAN`, `TTL`/`PTTL`, `TYPE`, and `MEMORY USAGE` to isolate abnormal namespaces and keys without blocking everything via `KEYS *`.
4. Distinguish **expiration** from **eviction** and understand `noeviction`, `allkeys-*`, and `volatile-*`.
5. Design sensible TTLs, retention, and cardinality caps for sessions, caches, Hashes, Streams, Sets, and Sorted Sets.
6. Build time series of **key counts, bytes, TTL coverage, churn, evictions, and RSS** per namespace/primary.
7. Estimate future capacity growth from **key arrival rate, lifetime, average size, value growth, and load peaks**.
8. Forecast when `maxmemory`/RAM limits will be breached, build seasonal scenarios, and budget headroom for COW, replication, AOF, and client buffers.
9. Write a Java/Jedis program to observe Redis and perform bounded key sampling.
10. Establish a runbook for abnormal growth without deleting the wrong data or disrupting production stability.

> **Overarching principle:** rising key counts **do not automatically prove** a bug; compare against the designed data lifecycle. Conversely, flat key counts **do not rule out** memory leaks if Hash/Stream/JSON values keep expanding or buffers grow. Forecasts must measure **per Redis primary/shard and physical host RAM**, not merely total cluster capacity.

## 2. What Does "Key Leak" Mean in Redis?

Unlike lost-reference memory leaks in native applications, a **key leak** in Redis is usually an **application-layer data lifecycle bug**:

- A key has lost its business value yet still exists.
- A namespace creates keys faster than deletion or expiration unintentionally.
- Keys are written under new names on every request without retention.
- A single key stores an ever-growing collection of members/entries even though old history is no longer needed.
- Data copies without remaining owners are kept alive.

Example:

```redis
SET cache:product:1001 "{...}"
SET cache:product:1002 "{...}"
SET cache:product:1003 "{...}"
```

If all of these were caches meant to self-expire after 1 hour, yet code only calls `SET`, data can stay forever until evicted, manually deleted, or the instance is replaced.

Meanwhile:

```redis
SET cache:product:1001 "{...}" EX 3600
```

attaches a time-based maximum lifecycle to the key.

### 2.1. Four Growth Patterns to Distinguish

| Symptom group | Key count | Size per key | Suggested cause |
| --- | --- | --- | --- |
| **Key-count leak** | Climbing continuously | May be small | Missing TTL/deletion or unboundedly changing key names |
| **Value bloat** | Nearly unchanged | Growing sharply | Untrimmed Hash fields, Set members, Stream entries, Lists/Sorted Sets |
| **Overhead/metadata growth** | Rising or flat | Cannot explain total RAM | Client buffers, scripts/functions, dictionaries, replication, AOF |
| **High RSS / fragmentation** | May be dropping | Dataset shrank | Allocator hasn't returned memory to OS, peak history, or COW |

Never define a leak simply as `used_memory_rss > used_memory`: that can stem from memory allocator mechanics rather than keys never getting deleted.

### 2.2. Not Every Key Without a TTL Is Wrong

Some keys intentionally live long:

- Feature flag configurations used as lookup sources.
- Workflow state managed by a separate business lifecycle.
- Official service catalog data.
- Indexes, aggregate counters, or Redis structures with dedicated pruning mechanisms.

**A leak is defined by violating lifecycle expectations**, not by a blanket rule that "every key must have a TTL".

### 2.3. Document the Source of Truth Explicitly

If Redis is strictly a cache for PostgreSQL, TTLs and eviction apply. If Redis is the sole place storing a job Stream or deduplication tokens, losing keys via eviction breaks business correctness.

Right at investigation start, classify which category keys belong to:

```text
Rebuildable cache?
Session with an expiration policy?
Business data needing durability?
Log/queue needing retention and ACK?
Redis module metadata?
```

The exact same `UNLINK` can be safe for an expired cache yet dangerous for a transactional key.

## 3. Key Lifecycle Model: Create → Use → Expire Value → Free

A key must not have only a "create" step:

```text
       Java producer/service
                 |
             SET / HSET /
          XADD / ZADD / SADD
                 |
                 v
            Key created
                 |
          Read / updated
                 |
        +--------+---------+
        |                  |
     TTL / EXPIRE     Business cleanup
        |                  |
        +--------+---------+
                 |
                 v
            Key deleted
                 |
       RAM may be reused
       (RSS may not drop immediately)
```

At design time, every key class should answer:

- **Who creates it?** Service, worker, scheduled job, or consumer?
- **When and how often is it created?** Per user, session, request, tenant, or day?
- **Who deletes/prunes it?** Redis TTL, business workflow, `UNLINK`, `XTRIM`, `ZREMRANGEBYSCORE`?
- **How long can it live?** Minutes, hours, 30 days, or intentionally unbounded?
- **Maximum bounds?** Keys, fields, entries, members, and bytes per tenant?
- **Recovery source?** Can this key be dropped when RAM runs short?
- **Evidence proving cleanup works?** TTL coverage, retention tests, stable key counts?

Without an answer for **when data ceases to exist**, leak risk climbs as traffic and customer counts grow.

## 4. Common Leak Causes in Java Applications

### 4.1. Cache Keys Missing Expiration

Leak-prone pattern:

```java
// Anti-pattern: every productId creates a cache key with no expiration.
jedis.set("cache:product:" + productId, serializedProduct);
```

If a product appears and is never read again, the key persists until deleted/evicted. Pattern for temporary caches:

```java
// Set expiration if cache contract allows.
jedis.set("cache:product:" + productId, serializedProduct,
          new redis.clients.jedis.params.SetParams().ex(3600));
```

Important condition: **a 1-hour TTL does not fit every cache**. It must follow SLAs, mutation frequency, and ability to reload from the source of truth.

### 4.2. Overwriting a Key with SET Wipes Old TTL

In Redis, a standard `SET` on a key with a TTL **clears the prior TTL** unless an expiration or `KEEPTTL` option is supplied.

```redis
SET demo:mem:session:1 "v1" EX 1800
TTL demo:mem:session:1
SET demo:mem:session:1 "v2"
TTL demo:mem:session:1
```

`TTL` after the second `SET` usually returns `-1`: the key still exists, yet no longer expires.

To keep the TTL when updating a String:

```redis
SET demo:mem:session:1 "v3" KEEPTTL
```

Or intentionally set a new TTL:

```redis
SET demo:mem:session:1 "v3" EX 1800
```

**Do not assume every mutating command clears TTL.** For example, `HSET` updating a field of a Hash with key-level expiration typically **does not erase the key's TTL**. Verify each command's semantics.

### 4.3. Key Names Containing Unbounded Timestamps/RequestIds

```text
cache:search:<queryHash>:<currentEpochMillis>
session:login:<userId>:<newUUID>
job:status:<requestUUID>
```

If every request generates **a new key name** without expiration, cardinality scales with request count rather than long-lived entity count.

Potential fixes:
- Use stable keys instead of timestamps when tracking "latest state".
- Set TTLs if data is temporary results.
- Store data in a bounded structure if needing a finite set.
- Move event logs to a Stream/broker with clear retention/cleanup.

### 4.4. Unbounded Aggregate Structures

```redis
HSET demo:mem:profiles u1 "..."
SADD demo:mem:unique-users u1
ZADD demo:mem:rankings 123 u1
XADD demo:mem:events * type login user u1
```

Top-level key count rises by only 4, yet internal size grows with fields/members/entries:

- `HLEN` counts Hash fields.
- `SCARD` counts Set members.
- `ZCARD` counts Sorted Set members.
- `XLEN` counts Stream entries.
- `LLEN` counts List elements.

**Key-level TTL does not cap element counts before the key expires.** For data retaining partial history, design trimming/removal matching the data's nature.

### 4.5. Completed Jobs Leaving Markers Forever

For example, `job:result:<uuid>` created per run and never deleted. At 1 million jobs per day, even a few hundred bytes per key adds up rapidly.

Set **result retention** matching query needs; for critical workflows, persist final status in a durable database and expire the Redis cache copy accordingly.

### 4.6. Unintentional "Infinite TTL Renewal"

A sliding-session system may call `EXPIRE` on every request. If bots or periodic processes touch it continuously, the key may **never expire**.

This is not missing TTL (`TTL` stays positive), so measuring "fraction of keys with TTL" **cannot catch it**. You may need:
- A maximum absolute age (*absolute expiry*) in addition to idle timeout.
- Independent logout/revocation state.
- Per-device maximum session caps.
- Tracking **key age / creation cohorts** at the application layer.

## 5. Quick Observation: INFO keyspace and DBSIZE

Start with lightweight, read-only commands:

```redis
INFO keyspace
DBSIZE
```

Example `INFO keyspace`:

```text
# Keyspace
db0:keys=1500000,expires=600000,avg_ttl=1220000
```

Interpretation:
- `keys=1500000`: keys in DB 0 per Redis stats.
- `expires=600000`: keys holding expiration metadata.
- `avg_ttl=1220000`: statistical average TTL (milliseconds), not average key age.
- `DBSIZE` on a connection to that DB returns the key count in the currently selected DB.

### 5.1. TTL Coverage Ratio

A reference metric:

\[
TTL\_coverage = \frac{expires}{keys}
\]

In the example:

\[
TTL\_coverage = \frac{600000}{1500000} = 40\%
\]

**Do not immediately conclude "60% of keys are leaking".** Many keys legitimately do not need TTLs. Compare each **namespace's** actual ratio against that namespace's lifecycle contract.

### 5.2. INFO keyspace Does Not Identify Which Prefix Grew

`INFO keyspace` aggregates per logical DB, not per prefix. It does not reveal:
- Which 100,000 keys just appeared.
- Whether `session:*` or `cache:*` grew.
- Byte size of individual keys.
- Growing fields inside a bloated Hash.
- Per-tenant TTL coverage.

Follow up with `SCAN` and sampling.

### 5.3. DBSIZE Is Not Total Keys Across a Whole Redis Cluster

In Redis Cluster, data distributes by hash slot. `DBSIZE` or `INFO keyspace` on one node reflects only **that node's** keyspace. For cluster-wide totals, collect from **each slot-owning primary** and aggregate carefully.

Never add primaries and replicas together as distinct keys: replicated keys will be **double-counted**.

### 5.4. Snapshots and Expiration Are Not Instantaneous

Redis removes expired keys via access/lazy checks and active expiry. Some past-deadline keys may linger briefly in counters at a given instant. A single `DBSIZE` reading is not an "atomic snapshot" of all keys created/expired during a window.

Use time series across multiple points to confirm trends.

## 6. INFO memory: Understanding RAM Consumption Layers

```redis
INFO memory
MEMORY STATS
MEMORY DOCTOR
```

Example output snippet:

```text
used_memory:4294967296
used_memory_rss:5368709120
used_memory_peak:4831838208
used_memory_dataset:3590000000
used_memory_overhead:704967296
maxmemory:6442450944
mem_not_counted_for_evict:100663296
mem_fragmentation_ratio:1.25
allocator_frag_ratio:1.08
allocator_rss_ratio:1.05
```

Values are illustrative; actual Redis outputs return more metrics and vary by version.

### 6.1. Core Fields

| Field | Interpretation |
| --- | --- |
| `used_memory` | Bytes allocated and tracked by Redis via allocator |
| `used_memory_dataset` | Portion attributed to dataset per Redis definition |
| `used_memory_overhead` | Overhead managing data and internal structures |
| `used_memory_rss` | Process resident RAM observed by the OS |
| `used_memory_peak` | Peak `used_memory` ever recorded |
| `maxmemory` | Configured eviction/OOM threshold for the Redis instance |
| `mem_not_counted_for_evict` | Transient memory like replication/AOF buffers excluded from eviction comparisons |
| `mem_fragmentation_ratio` | RSS vs. logical allocated memory ratio; needs context from other metrics |
| `allocator_frag_ratio` | Allocation gap/allocator fragmentation level |
| `allocator_rss_ratio` | Relationship between allocator resident pages and allocations |

A structural identity in `INFO`:

\[
used\_memory\_dataset = used\_memory - used\_memory\_overhead
\]

This split follows **Redis's own definition**; it does not mean you can take `used_memory_dataset` to predict exact RSS after deletions.

### 6.2. What Does "RSS > used_memory" Mean?

When keys are deleted, Redis returns allocations to the memory allocator, yet the allocator **has not yet returned RAM pages to the OS**. Thus:

```text
Before deletion:
  used_memory = 5 GiB
  RSS         = 5.6 GiB

After deleting many keys:
  used_memory = 3 GiB
  RSS         = 5.3 GiB
```

Redis data shrank while RSS stayed high. This is not automatically a "new key leak". The allocator can reuse freed regions for subsequent writes.

### 6.3. Distinguishing Data from Buffers and Overhead

Components consuming RAM outside application payloads:

- Client input/output buffers.
- Replication backlog and replica buffers.
- AOF-related buffers.
- Hash tables/dictionaries and TTL management metadata.
- Lua scripts/functions and Redis modules.
- Rehashing overhead.
- Memory during resharding/migration.
- Copy-on-write pages during `BGSAVE`/AOF rewrite.

**Never divide total resident RAM by key count to compute "average bytes per key"** and conclude every key weighs that much. That ratio mixes in topology/traffic-dependent overhead.

### 6.4. Why Are MEMORY STATS and MEMORY DOCTOR Needed?

`MEMORY STATS` exposes finer breakdowns of memory and fragmentation; `MEMORY DOCTOR` gives heuristic diagnostics. They are supporting tools, **not an automated proof of whether the app leaks keys**.

A sound conclusion compares:
- `used_memory_dataset` vs. key count/sizes.
- `used_memory_overhead` vs. clients/replication/AOF.
- `used_memory_rss` vs. peak, allocator fragmentation, and real RSS.
- Memory growth timestamps vs. deployments, traffic, and TTL/eviction policies.

## 7. TTL and PTTL: Detecting Keys Missing Expiration

Observation commands:

```redis
TTL key
PTTL key
```

In modern Redis:

| Result | `TTL` | `PTTL` |
| --- | --- | --- |
| Key exists, has expire | Remaining time, **seconds** | Remaining time, **milliseconds** |
| `-1` | Key exists yet **has no expire** | Same meaning |
| `-2` | Key **does not exist** | Same meaning |

Example:

```redis
SET demo:mem:cache:1 "{\"id\":1}" EX 60
TTL demo:mem:cache:1
PTTL demo:mem:cache:1

SET demo:mem:persistent:1 "kept"
TTL demo:mem:persistent:1

TTL demo:mem:missing:1
```

Expectation: cache returns positive TTL; persistent key returns `-1`; missing key returns `-2`.

### 7.1. Separating -1 from -2 in Diagnostic Tools

A buggy script might treat any negative value as "key has no TTL". Yet `-2` means the key vanished—for example, expired during `SCAN`. That skews denominators.

When sampling:
- `ttl >= 0`: key had expiration at query time.
- `ttl == -1`: key existed without expiration.
- `ttl == -2`: key did not exist at query time; track under races/disappeared rather than leaks.

### 7.2. TTL Is Not Key Age

A key with `TTL=3600` might have been created moments ago or lived for a year while constantly renewed. Redis does not automatically track a business **`creation timestamp`** for every key.

To detect abnormally long-lived cohorts, store `createdAt`/`lastTouchedAt` in reliable metadata or emit creation/expiration metrics in the service.

### 7.3. Fixed vs. Sliding Expiration Policies

**Fixed TTL**: key self-expires after a fixed duration from creation/write.

**Sliding TTL**: specific reads/writes actively refresh the expiration time.

```text
Fixed:
  created 12:00, TTL 1h -> expires around 13:00

Sliding:
  created 12:00, TTL 1h
  touched 12:50 -> new expire around 13:50
  touched 13:40 -> new expire around 14:40
```

Sliding sessions can be valid, yet if a maximum absolute age is required, enforce an independent **absolute deadline** to prevent indefinite session retention.

### 7.4. Commands Affecting TTL

| Operation | Typical key-level effect |
| --- | --- |
| `SET key value EX 3600` | Writes value and sets expiration |
| `SET key value` | Overwrites String, **clears existing TTL** |
| `SET key value KEEPTTL` | Writes value and retains existing TTL |
| `EXPIRE key 3600` | Sets/updates TTL if conditions met |
| `PERSIST key` | Removes expiration, making key non-TTL |
| `HSET hash f v` | Usually updates field without clearing **Hash key's** expiration |
| `RENAME` | TTL travels with the renamed key |
| `DEL`/`UNLINK` | Removes key, frees data per command semantics |

Redis also offers `EXPIRE NX/XX/GT/LT` in supported versions to conditionally set/compare deadlines; never apply them blindly before understanding current TTLs.

### 7.5. Expiration Is Key-Scoped, Not Internal Retention

A `sessions:tenant42` Hash with a 1-year TTL can still bloat rapidly over 12 months. If each session should expire after 24 hours, packing every session into one Hash without pruning fields may be unsuitable.

Newer Redis versions support field-level expiration, yet **check version/API and ops policies**. Common patterns use separate per-session keys with TTLs or bounded data structures with controlled cleanup.

## 8. Expiration Differs from Eviction: Do Not Mix Up Both Counters

**Expiration** occurs when a key's logical lifetime ends. Redis detects/deletes it via active expiry and on key access.

**Eviction** is Redis selectively removing keys to free memory upon hitting `maxmemory` management conditions under `maxmemory-policy`.

```text
                   Key in Redis
                        |
                +-------+-------+
                |               |
           TTL expires    maxmemory pressure
                |               |
             Expire           Evict
                |               |
          expired_keys       evicted_keys
```

Both flows can coexist, and `evicted_keys` must never be treated as expired key counts.

### 8.1. Observing Metrics

```redis
INFO stats
```

Commonly seen metrics:

- `expired_keys`: keys removed by expiration.
- `evicted_keys`: keys evicted due to memory pressure.
- `keyspace_hits` and `keyspace_misses`: Redis-defined hits/misses, not a direct substitute for product hit ratio.
- `total_error_replies` and command error metrics: help diagnose OOM/command failures depending on version.

Cumulative counters grow across server uptime. To measure rates, compute **time-window deltas** rather than reading a single large counter.

### 8.2. Per-Minute Rate

If `evicted_keys` rises from 1,000 to 1,600 over 10 minutes:

\[
eviction\_rate = \frac{1600-1000}{10}=60\ \text{keys/min}
\]

However, if counters reset on restart, subtraction yields negatives. Metric pipelines must detect resets/primary switches and use reset-aware `rate` functions.

### 8.3. Evictions Can Mask Leaks

When `allkeys-lru` is enabled, key counts may **stop growing** because Redis evicts older keys to make room for new ones. A "flat `DBSIZE`" dashboard in this case does not prove key lifecycles are well designed.

Signals to inspect together:
- Key creation rate remains high.
- `evicted_keys` rises sharply.
- `used_memory` hugs `maxmemory`.
- Hit ratio drops.
- Cache-miss latency rises.
- Many keys lack TTLs in supposedly temporary namespaces.

## 9. maxmemory and maxmemory-policy: Bounded Memory

Inspect effective configuration:

```redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
CONFIG GET maxmemory-samples
```

`maxmemory` is the threshold Redis uses to decide eviction/OOM per policy; it is **not an absolute ceiling on RSS/host RAM**.

### 9.1. Basic Policy Groups

| Policy | Eligible keys | Meaning |
| --- | --- | --- |
| `noeviction` | Does not auto-evict keys for room | Commands needing more memory may be rejected when short per policy |
| `allkeys-lru` | All eligible keys | Approximate least recently used selection |
| `allkeys-lfu` | All eligible keys | Approximate least frequently used selection |
| `allkeys-random` | All eligible keys | Random selection |
| `volatile-lru` | Only keys with expiration | Approximate LRU over volatile subset |
| `volatile-lfu` | Only keys with expiration | Approximate LFU over volatile subset |
| `volatile-random` | Only keys with expiration | Random over volatile subset |
| `volatile-ttl` | Only keys with expiration | Prioritizes shorter remaining TTL |

Some newer Redis releases add further eviction policies/features. Never assume default lists or availability are identical across Redis OSS/Cloud/Enterprise.

### 9.2. What If volatile-* Has No TTL Keys?

If memory hits the threshold yet the TTL key set is insufficient/empty, a `volatile-*` policy can **fail to find eligible victims**; memory-requiring writes may then return OOM.

Therefore, "turning on `volatile-lru` to protect non-TTL keys" **will not save the system if leaking non-TTL keys occupy most of RAM**.

### 9.3. allkeys-lru Does Not Fix Buggy Code

If an app needlessly creates 1 million new cache keys per hour, `allkeys-lru` may keep RSS within usual bounds, yet:
- Increases cache churn.
- Evicts useful data.
- Lowers hit ratio.
- Drives up backend load.
- Adds latency and network cost.

Fixing the **data lifecycle** remains top priority before merely adding RAM or changing policies.

### 9.4. noeviction Does Not Mean All Writes Fail

`noeviction` refuses to delete keys just to make room. When memory is constrained, operations needing extra memory can be rejected, while reads or memory-reducing commands can still run; exact behavior varies by command/module and Redis version.

Never build application assumptions that "once OOM happens, Redis accepts zero commands". Handle per-command errors properly and monitor memory pressure.

### 9.5. Do Not Set maxmemory Right Against Physical RAM

On an 8 GiB machine, setting `maxmemory 8gb` is dangerous. Redis also needs memory for:
- Replication/AOF buffers.
- Copy-on-write during `BGSAVE`/AOF rewrite.
- Client connections.
- Allocator fragmentation and RSS overhead.
- OS, TLS, module runtime.
- Peak/rehashing fluctuations.

Pick `maxmemory` from **usable RAM after headroom**, never equal to total host RAM.

## 10. Using SCAN Instead of KEYS to Find Abnormal Namespaces

`SCAN` iterates the keyspace cursor by cursor without locking/blocking across the whole dataset like a giant `KEYS *` pass.

```redis
SCAN 0 MATCH "cache:product:*" COUNT 100
```

Redis returns a new cursor and keys found in that step. To complete a full iteration, keep passing the returned cursor until the new cursor equals `0`.

### 10.1. COUNT Is a Hint, Not a LIMIT

`COUNT 100` **does not guarantee** 100 keys per call. One `SCAN` may return:
- Fewer than 100.
- More than 100.
- Zero keys even while cursor remains non-zero.

Thus clients must never stop merely because one batch returned an empty list.

### 10.2. MATCH Does Not Cut Total Work Like a Prefix Index

`SCAN ... MATCH "session:*"` does not turn the Redis keyspace into a prefix-indexed B-tree. Filtering runs after scanning a slice of keyspace; a rare prefix may take many `SCAN` iterations to find enough keys.

On large systems, rate-limit `SCAN`, pick off-peak windows, and watch latency/CPU while scanning.

### 10.3. SCAN Is Not a Consistent Snapshot

During a scan, keys can be added, deleted, or expired. Redis permits:
- Returning the same key multiple times.
- Missing keys modified mid-traversal.
- Keys disappearing before the next `TTL`/`MEMORY USAGE` call.
- Aggregate counts drifting relative to a single point in time.

When counting by prefix, **deduplicate or present results as sampled estimates**; never treat `SCAN` totals as exact-to-one-key accounting on an actively written system.

### 10.4. Scanning Redis Cluster Per Primary

A `SCAN` executed on **one Redis node** only walks keys in that node's database, never crossing shards automatically. In Redis Cluster:
1. Discover the list of slot-owning primaries.
2. Run bounded `SCAN` on each primary.
3. Tag metrics with primary ID, slot ownership, and timestamp.
4. Never double-count data from replicas of the same primary.
5. Handle topology changes mid-scan by marking runs non-comparable or re-running safely.

### 10.5. When Is KEYS Still Acceptable?

`KEYS pattern` can be handy on tiny labs or tightly controlled ops on minuscule keysets. Never run `KEYS *` inside HTTP requests or recurring monitors on multi-million-key instances.

## 11. Sampling Individual Key Sizes with MEMORY USAGE

`MEMORY USAGE` reports the bytes Redis estimates/measures for a key and value, including corresponding allocator/administrative overheads.

```redis
TYPE demo:mem:cache:1
MEMORY USAGE demo:mem:cache:1
MEMORY USAGE demo:mem:cache:1 SAMPLES 5
MEMORY USAGE demo:mem:cache:1 SAMPLES 0
```

For nested/aggregate types, `SAMPLES` controls how many elements are sampled. The default is typically 5; `SAMPLES 0` inspects all nested values and can be costly on huge keys.

### 11.1. MEMORY USAGE Differs from strlen

Example:

```redis
SET demo:mem:small "x"
STRLEN demo:mem:small
MEMORY USAGE demo:mem:small
```

`STRLEN` returns 1 payload byte, yet `MEMORY USAGE` can return tens of bytes due to metadata, key name, and allocation. Exact numbers vary by Redis version, allocator, and configuration.

Hence, creating **10 million keys of 1 byte each** still costs substantial RAM from per-key overhead.

### 11.2. SAMPLES 0 Is Unnecessary for Every Production Key

When a Hash or Stream is huge, `SAMPLES 0` traverses many elements and can add noticeable latency. Safe procedure:
- Sample with default `MEMORY USAGE key` first.
- For suspected giant keys, inspect a bounded set of representative keys.
- Use `SAMPLES 0` only in labs or after evaluating workload, size, and run windows.
- Never fire millions of memory usage commands in an unbounded pipeline.

### 11.3. MEMORY USAGE Does Not Equal Whole-Host RSS

Summing `MEMORY USAGE` across keys **is not** a complete formula for RSS. Client buffers, replication, allocator fragmentation, and OS memory still exist. Cross-check with `INFO memory`.

### 11.4. A nil Result Does Not Mean a Key Leak Was Fixed

If a key expires between `SCAN` and `MEMORY USAGE`, the command returns nil. Diagnostic tools must record **disappeared** to avoid dividing by zero, rather than treating nil as 0 bytes and skewing average sizes downward.

## 12. Using TYPE, OBJECT ENCODING, and Structure Lengths

A huge key can be a String or an aggregate holding many elements.

```redis
TYPE demo:mem:some-key
OBJECT ENCODING demo:mem:some-key
MEMORY USAGE demo:mem:some-key
```

Once the type is known, pick the cardinality command:

| Redis data type | Command to check element count/length |
| --- | --- |
| String | `STRLEN key` |
| Hash | `HLEN key` |
| List | `LLEN key` |
| Set | `SCARD key` |
| Sorted Set | `ZCARD key` |
| Stream | `XLEN key` |

Redis can optimize small structure encodings with `listpack`/`intset` or compact forms depending on version. Crossing thresholds triggers encoding conversions, causing **bytes per element to scale non-linearly**.

### 12.1. One Giant Hash Is Also a Memory Leak

```redis
HSET demo:mem:customer-index user:1 "..."
HSET demo:mem:customer-index user:2 "..."
HSET demo:mem:customer-index user:3 "..."
HLEN demo:mem:customer-index
MEMORY USAGE demo:mem:customer-index
```

Even while key count stays 1, field count can grow without bound. If each field holds state for an expired session that was never deleted, that is a **value-level leak**.

### 12.2. Streams Have No Automatic Product-Aware Retention

```redis
XADD demo:mem:events * type click user u1
XLEN demo:mem:events
```

Without retention/trimming, a Stream grows with event volume. One option (only when business tolerates dropping old events):

```redis
XADD demo:mem:events MAXLEN ~ 100000 * type click user u1
```

`~` enables approximate trimming to lower CPU cost. Check pending entries, consumer groups, and replay needs before trimming; never delete unprocessed events solely to cut RAM.

### 12.3. Sorted Sets Need Time-Based or Top-N Retention

```redis
ZADD demo:mem:scores 12 user:1
ZADD demo:mem:scores 13 user:2
ZCARD demo:mem:scores
```

If business logic only needs the top 1,000 ranked users, design top-N retention or purge old entries per business rules (e.g., `ZREMRANGEBYRANK`, `ZREMRANGEBYSCORE`), rather than letting the ZSet grow forever.

### 12.4. Never Delete Data Just Because a Key Is Big

A 500 MiB Hash might be a vital index. Before trimming/removing:
- Identify the owner.
- Identify dependent users and workflows.
- Check AOF/RDB/backups and recovery times.
- Define retention rules for how much to keep.
- Use batched operations to avoid blocking.
- Test application outputs before/after cleanup.

## 13. redis-cli --bigkeys, --memkeys, and --keystats

`redis-cli` includes keyspace inspection modes:

```bash
redis-cli -h 127.0.0.1 -p 6379 --bigkeys
redis-cli -h 127.0.0.1 -p 6379 --memkeys
redis-cli -h 127.0.0.1 -p 6379 --keystats
```

`--keystats` exists in newer `redis-cli` releases; do not assume older binaries support it. Check `redis-cli --help` on your actual tool; these are diagnostic examples, not mandatory commands.

### 13.1. --bigkeys

Scans for large keys by logical size/length per data type and summarizes type distributions. Helps spot:
- Abnormally long Strings.
- Hashes with excessive fields.
- Sets with excessive members.
- Abnormally long Streams/Sorted Sets.

### 13.2. --memkeys

Measures estimated memory per key, helping prioritize keys consuming the most RAM. A key with a short payload can still have high overhead; comparing `--memkeys` with `--bigkeys` exposes that gap.

### 13.3. --keystats

In supported CLI versions, reports size distributions and prominent keys, combining key counts/sizes with memory consumption.

### 13.4. Do Not Scan Production Unboundedly

These modes use `SCAN` yet still issue **many commands**. With tens of millions of keys:
- Run during off-peak windows with ops notification.
- Rate-limit using `redis-cli`'s `-i` interval option.
- Use appropriate read-only credentials (some commands need higher privileges).
- Avoid printing key names holding PII/tokens to public logs.
- On Cluster, the tool may scan only the connected node; verify actual scope of your CLI version.

### 13.5. Do Not Abuse MONITOR and KEYS

`MONITOR` streams live commands and can cause heavy overhead/leak sensitive payloads; `KEYS *` can stall Redis noticeably on large keyspaces. For ongoing investigation, prefer application metrics, `INFO` snapshots, and rate-limited scans.

## 14. Classifying Leaks by Namespace and Owner

A Redis shared across services easily falls into the "nobody owns this prefix" trap:

```text
cache:product:*
session:web:*
rate:login:*
job:result:*
stream:notification:*
analytics:visitor:*
tenant:{id}:*
```

Maintain a **key contract** table:

| Namespace | Owner | Purpose | Expected TTL/retention | Cardinality bound |
| --- | --- | --- | --- | --- |
| `cache:product:*` | Catalog | Product data cache | 1 hour, with invalidation | By recently accessed products |
| `session:web:*` | Identity | Login session | 30 min idle + absolute max | By active valid sessions |
| `rate:login:*` | Auth | Temporary rate limit | By rate-limit window | By valid IP/user/window |
| `job:result:*` | Worker | Completed job result | 24 hours post-completion | By completed jobs/day |
| `stream:notification:*` | Events | Event log | Per retention/replay SLA | By bytes/entries and consumer lag |

**Numbers are design examples**, not universal defaults for real data.

### 14.1. Counting Keys Per Prefix with SCAN

For a small temporary namespace:

```redis
SCAN 0 MATCH "session:web:*" COUNT 200
```

Accurate counters must iterate until cursor 0 while handling duplicates and churn. Running a single `SCAN 0` gives a **sample**, not the prefix total.

### 14.2. No-TTL Ratio Per Prefix

Define:

\[
noTTL\_rate(prefix)=
\frac{keys\_without\_expire}{existing\_keys\_sampled}
\]

If 90% of `session:web:*` keys ought to have a 30-minute TTL yet 40% of sampled keys return `TTL=-1`, that is a strong signal to investigate.

Meanwhile, 100% of `catalog:config:*` keys lacking TTL can be completely by design.

### 14.3. Measuring by "Creation-Day Cohort"

If producers attach creation timestamps (in separate keys, values, or metrics):
- Keys created on day D.
- What percentage survive at D+1, D+7, D+30?
- Mean/95th percentile values at each milestone?
- Are some keys never entering cleanup paths?

Cohorts detect leaks **even while key count stays flat due to eviction**.

### 14.4. Security Cost and Metric Label Cardinality

Never push dynamic key names, `userId`, `sessionId`, `requestId`, or `tenantId` into **Prometheus labels** for every key: it causes metric cardinality explosion. Instead use prefix/owner/type/DB/shard and sampling while protecting PII.

## 15. Distinguishing Data Leaks from Fragmentation and Buffers

Quick investigation table:

| Symptom | Check first | High likelihood |
| --- | --- | --- |
| `db0:keys` rising, low TTL coverage | `INFO keyspace` + prefix/TTL `SCAN` | Missing expiration or cleanup |
| `DBSIZE` flat, `used_memory_dataset` rising | `MEMORY USAGE`, `HLEN`/`XLEN`/`ZCARD` | Aggregate/value bloat |
| `used_memory` drops, `used_memory_rss` stays high | Peak/allocator RSS/fragmentation | Allocator retaining pages/fragmentation |
| `used_memory_overhead` surges | `MEMORY STATS`, client/replication buffer fields | Overhead, not necessarily key leak |
| `evicted_keys` rising, key count flat | `INFO stats`, maxmemory policy | Eviction masking key creation rate |
| `expired_keys` low, temp keys rising | TTL coverage and producer metrics | Expiration not set or broken refresh |
| COW/RSS climbs during `BGSAVE` | `INFO persistence`, RSS, fork/COW | Temporary snapshot overhead |
| One shard full, others idle | Per-primary `INFO`, hash slot distribution | Skew/hot tenant |

### 15.1. Must Fragmentation Always Be "Fixed"?

Not every high fragmentation ratio is an incident. If Redis just freed many keys after a large usage peak, the allocator may retain pages for reuse. Check:
- Does absolute RSS still fit within the host budget?
- How large are `allocator_frag_bytes` and `allocator_rss_bytes`?
- Did `used_memory_peak` drop or keep rising?
- Are there OOM/cgroup limits or latency issues?
- Is there enough RAM for `BGSAVE` and failover?

Never restart production solely to make dashboard RSS look smaller without a backup/HA plan.

### 15.2. Active Defragmentation Does Not Replace Fixing Leaks

Redis has **active defragmentation** on applicable builds/configs. It helps resolve allocator fragmentation under certain conditions yet costs CPU; it will not make non-TTL keys vanish or shrink unbounded Hashes.

When evaluating it, measure effectiveness via metrics and load tests rather than enabling it just to beautify a ratio.

## 16. Capacity Forecasting Starts with Two Independent Questions

Two distinct questions:

1. **How many bytes will Redis need to store the dataset over its expected lifecycle?**
2. **How much physical RAM does the host/container need for Redis to run safely with replication, persistence, and traffic?**

Question (1) involves cardinality, TTLs, sizes, and overhead; question (2) also depends on RSS, fragmentation, COW, client buffers, workloads, and co-located processes.

```text
       Traffic / unique entities / request rate
                         |
                         v
              Key creation + retention
                         |
                    Key count
                         |
           Average/percentile key memory
                         |
                    Dataset bytes
                         |
           +-------------+--------------+
           |                            |
      Redis overhead                 Growth peaks
           |                            |
           +-------------+--------------+
                         |
                   used_memory
                         |
         Fragmentation / buffers / COW
                         |
                    RSS/host RAM
                         |
                  Capacity plan
```

This is an **estimation** model, not a Redis function returning one ideal RPO/RAM figure.

### 16.1. Minimum Variables

| Variable | Unit | Definition |
| --- | --- | --- |
| `K(t)` | keys | Surviving keys at time `t` |
| `λ(t)` | keys/second | Rate of creating new keys |
| `μ(t)` | keys/second | Rate of keys deleted/expired/evicted |
| `L` | seconds | Effective average key lifetime |
| `S` | bytes/key | Average key size via `MEMORY USAGE` or trusted sample |
| `M_dataset(t)` | bytes | Dataset volume from cardinality and size |
| `M_overhead(t)` | bytes | Management/buffer overhead measured by Redis |
| `M_used(t)` | bytes | `used_memory` in Redis |
| `M_rss(t)` | bytes | OS RSS / `used_memory_rss` |
| `M_limit` | bytes | Effective `maxmemory` per instance |
| `H` | bytes | RAM headroom for peaks/copy-on-write/OS and safety |

The symbol `t` denotes time, not a Redis command.

### 16.2. Pure Key Growth Model

Over a short measurement interval:

\[
\Delta K \approx created\_keys - deleted\_keys - expired\_keys - evicted\_keys
\]

This is a logical accounting model. Redis lacks a simple built-in counter reporting exact `created_keys` per prefix. To measure creation sources accurately, instrument producers or infer from key counts/metrics across multiple points, noting that updating existing keys does not raise cardinality.

### 16.3. When Eviction Occurs, Key-Count Models Can Mislead

If Redis continuously evicts upon hitting `maxmemory`:

```text
Every minute: 5,000 keys created
Every minute: ~5,000 keys evicted

DBSIZE stays nearly flat.
Wasteful key creation stays high.
```

Forecasting from `DBSIZE` alone misses cache churn and hit-ratio risks. Include **application creation rate** and **Redis eviction rate**.

## 17. Estimating via "Arrival Rate × Lifetime"

When new keys arrive at a steady rate with finite lifetimes, use **Little's Law** intuition:

\[
K_{\mathrm{steady}} \approx \lambda \times L
\]

where:
- `λ`: **unique** new keys per second.
- `L`: average time a key stays in the system.
- `K_steady`: concurrent live keys at steady state.

### 17.1. 30-Minute Session TTL Example

Suppose an app generates 100 new session keys/second; each lives ~1,800 seconds without renewal:

\[
K \approx 100 \times 1800 = 180000\ \text{keys}
\]

If `MEMORY USAGE` samples average 600 bytes/key:

\[
M_{\mathrm{keys}} \approx 180000 \times 600
=108000000\ \text{bytes}
\]

That is about **108 MB** (decimal units), before counting other non-key overhead/RSS or traffic variance.

### 17.2. What If TTL Is Forgotten?

At the same 100 keys/second rate, after seven days:

\[
K_{7d} = 100 \times 7 \times 24 \times 3600
=60480000\ \text{keys}
\]

At 600 bytes/key:

\[
M_{7d}\approx36.288\ \text{GB}
\]

Whereas with a 30-minute TTL, steady state was only about **108 MB**. That shows how a small lifecycle bug creates an enormous difference.

### 17.3. Conditions Required to Use This Formula

- `λ` is the **unique key creation** rate, not total `SET` commands.
- Lifetime includes TTL renewals.
- No significant eviction drops keys prior to expiry in the model.
- Key sizes are sampled representatively.
- Traffic stays stable long enough to reach steady state.
- No huge customer cohorts heavily skew distributions.

If data has multi-tiered retention or hourly rate swings, model by cohort/time rather than a single mean `λ`.

## 18. Multi-Namespace Memory Forecasting Formula

A real Redis instance holds multiple key groups:

\[
M_{\mathrm{dataset}}(t)
\approx
\sum_{i=1}^{n}
K_i(t)\times\overline{S_i}(t)
\]

Where `i` is namespace/type/cohort and `S_i` is the corresponding measured memory bytes/key.

Example:

| Namespace | Key count | Bytes/key (sample avg) | Estimate |
| --- | ---: | ---: | ---: |
| `cache:product:*` | 500,000 | 900 | 450 MB |
| `session:web:*` | 200,000 | 650 | 130 MB |
| `rate:login:*` | 300,000 | 110 | 33 MB |
| `job:result:*` | 100,000 | 1,500 | 150 MB |
| **Total estimated keys** | **1,100,000** | — | **763 MB** |

Cross-check against `used_memory_dataset`, without expecting an exact match because:
- Sampling has error.
- Keys mutate mid-scan.
- Some Redis overhead is classified differently.
- Key size depends on data encoding, allocator, key length, and cardinality.
- Some Redis modules/indexes hold memory not trivially attributed per scanned key.

### 18.1. Mean Size Is Easily Skewed by Giant Keys

Suppose:
- 999 keys of 100 bytes.
- 1 key of 50 MB.

Median key size is only 100 bytes, yet total RAM is dominated by **one key**.

Therefore track:
- Mean bytes/key.
- Median/P50.
- P95/P99.
- Top-N keys.
- Total bytes by type/prefix.
- Estimated total `MEMORY USAGE` (within same sampling scope).

Never forecast from medians alone while ignoring heavy tails.

### 18.2. Type Distributions Can Shift with Releases

Deploying a change from `SET session:<id> JSON` to a single Hash `HSET sessions:<id> payload` can drop top-level key count sharply while increasing Hash key size. Comparing key counts before/after without data types lacks context.

## 19. Linear Forecasting from Time Series

If data grows roughly linearly over a stable window:

\[
g = \frac{M(t_2)-M(t_1)}{t_2-t_1}
\]

where `g` is the **average bytes added per day/hour**.

Forecast:

\[
M(t+\Delta t)\approx M(t)+g\times\Delta t
\]

Time until threshold `T`:

\[
days\_to\_limit \approx \frac{T-M(t)}{g}
\]

valid only when `g>0`, `M(t)<T`, and trend assumptions hold.

### 19.1. Remaining Capacity Example

A Redis primary has:
- `maxmemory = 6 GiB`.
- `used_memory` start of week = 3.6 GiB.
- `used_memory` after 7 days = 4.3 GiB.
- Early warning threshold per policy = 80% maxmemory = 4.8 GiB.

Estimated growth rate:

\[
g=\frac{4.3-3.6}{7}=0.1\ \text{GiB/day}
\]

Time to threshold:

\[
days=\frac{4.8-4.3}{0.1}=5\ \text{days}
\]

**Simulation conclusion:** if the trend holds without eviction/cleanup intervention, this primary may cross the 80% warning threshold in roughly **5 days**.

### 19.2. Why Must You Not Report "Redis Will Crash in 5 Days"?

Because:
- `maxmemory` is not physical RAM.
- Eviction may flatten the `used_memory` curve while degrading hit ratio.
- Cleanup/TTL may curb growth.
- Weekend traffic, marketing, or releases can shift load suddenly.
- RSS and `BGSAVE` can hit host OOM **before** `used_memory` reaches `maxmemory`.
- `noeviction` may return OOM errors before the process crashes.

Forecasts must state **threshold**, **metric**, **node scope**, **assumptions**, and **confidence**, rather than presenting a fabricated exact crash timestamp.

### 19.3. If Growth Rate Is Zero or Negative

Never divide by 0 or report negative days. Interpret:
- `g=0`: no linear trend toward the threshold in the measured window.
- `g<0`: memory is shrinking; check whether due to TTL, eviction, cleanup, or workload shift.
- Near threshold even when `g≤0`: still evaluate **peaks and headroom**; never conclude absolute safety.

## 20. Seasonal, Campaign, and Tenant-Growth Forecasting

A 7-day linear window falls short when systems experience:
- Weekday vs. weekend traffic shifts.
- Campaigns or flash sales at 10× traffic.
- Batch imports of millions of products/users.
- Large tenants adding abnormal volumes.
- Rolling out a JSON payload twice as long.
- Extending retention from 7 days to 30 days.
- Migrating from compact Hashes to another encoding.
- Cache warming and cold starts after failover.

### 20.1. Three Capacity Scenarios

| Scenario | Assumption | Usage |
| --- | --- | --- |
| **Base** | Current traffic/sizes, TTL working properly | Normal estimation |
| **High growth** | Arrival rate 2×, retention unchanged | User-expansion planning |
| **Leak / regression** | 20% of temp namespace loses TTL or sizes spike | Testing alerts and limits |

Never average the three scenarios and call it a "safe forecast". Availability plans must cover severe scenarios weighted by probability/impact.

### 20.2. Cohort-Based Estimation

Let `A_d` be keys created on day `d` and `p_{d,t}` be the fraction surviving on day `t`:

\[
K_t \approx \sum_{d\leq t} A_d\cdot p_{d,t}
\]

This fits when:
- Key lifetimes differ across groups.
- One group frequently renews TTL.
- Long-term data has 30/90-day retention.
- Customer growth is non-linear.

From app logs/metrics, store **aggregated** statistics and avoid exporting raw sensitive session/user names into metric systems.

### 20.3. Choosing Measurement Windows and Spotting Anomalies

For forecasting:
1. Collect memory every 30–60 seconds or at an appropriate cadence.
2. Aggregate hourly/daily.
3. Exclude days with deployments, backups, failovers, or migrations.
4. Compare matching hours/days of week.
5. Compare slopes from 7/14/30-day windows against each other.
6. Alert when slope jumps multiples above baseline.
7. Upon anomaly detection, investigate prefix/type before scaling RAM.

A robust approach uses median daily growth rates and measures dispersion so a brief cache-warming spike does not distort the whole trend.

## 21. Calculating Headroom: maxmemory Is Not the RSS Ceiling

Two invariants must be evaluated separately:

\[
M_{\mathrm{eviction\_accounted}} < maxmemory
\]

and

\[
RSS_{\mathrm{peak}} + COW_{\mathrm{peak}}
+ RAM_{\mathrm{other}} + safety\_margin
< RAM_{\mathrm{available}}
\]

The first governs eviction/OOM mechanics; the second governs host/container safety during background persistence and OS variance.

### 21.1. mem_not_counted_for_evict

Redis exposes `mem_not_counted_for_evict`, primarily representing certain AOF/replication buffers **excluded from eviction math**.

Approximate interpretation:

\[
M_{\mathrm{eviction\_accounted}}
\approx used\_memory - mem\_not\_counted\_for\_evict
\]

Not every RSS byte is counted against `maxmemory`, and this component fluctuates with writes/replication lag. Use Redis's own metrics and assess buffer slack.

### 21.2. Host RAM Budget Example

Suppose a host has 16 GiB RAM:

| Component | Hypothetical peak |
| --- | ---: |
| Redis process RSS (already includes allocations and some buffers) | 9 GiB |
| Extra memory during `BGSAVE`/AOF rewrite COW | 3 GiB |
| OS, other processes, and host runtime | 2 GiB |
| Safety margin | 1 GiB |
| **Total required** | **15 GiB** |

Under this scenario, roughly 1 GiB remains. If peak RSS jumps by 2 GiB from concurrent traffic and COW, OOM threatens.

**Do not double-count** replication/client buffers already included in the Redis RSS figure in the table. COW must be measured per process/cgroup and real incidents, not estimated with a universal fixed percentage.

### 21.3. Why Do BGSAVE/AOF Rewrites Matter?

Redis snapshot/rewrite mechanisms can fork processes and create **copy-on-write pages** as the parent keeps serving writes. With high write rates, slow snapshots, large datasets, or memory near limits, COW can exceed physical RAM even while `used_memory < maxmemory`.

Observe:

```redis
INFO persistence
INFO memory
```

Fields such as `rdb_last_cow_size`/`aof_last_cow_size` assist estimation depending on version. Also inspect **container cgroup memory** and OS metrics, as Redis `INFO` alone may miss child/host memory.

### 21.4. Budget Headroom for Peaks, Not Averages

If daily peak RSS reaches 9 GiB while staying at 5 GiB most of the day, sizing for 5 GiB invites OOM right during peak business traffic.

Use P95/P99 or realistic peak scenarios for memory, adding safety margins and capacity plans well ahead of danger points.

## 22. Redis Cluster: Forecast Per Shard, Not Total RAM Alone

In Redis Cluster, each primary owns a slice of hash slots; memory and `maxmemory` across nodes can differ. A cluster with plenty of spare aggregate RAM can still see **one shard fill up first**.

```text
Primary A: used = 7.5 GiB / maxmemory 8 GiB
Primary B: used = 3.0 GiB / maxmemory 8 GiB
Primary C: used = 2.5 GiB / maxmemory 8 GiB

Total used = 13 GiB out of 24 GiB total limit.
Yet Primary A already uses ~93.75% of its own limit.
```

Looking only at the average:

\[
\frac{13}{24}\approx54.2\%
\]

might lead you to conclude "the cluster has tons of headroom", while A is close to evicting/OOMing.

### 22.1. Why Do Shards Skew?

- Hash tags creating **hot slots** concentrating a single tenant.
- Differing key sizes across slots.
- A namespace mapping heavily onto a few primaries.
- Recent resharding moving uneven key volumes.
- One primary carrying heavier Redis module/index overhead.
- Differing TTLs/retention across data classes.
- Traffic inflating replication/AOF/client buffers on one node.

### 22.2. Per-Primary Capacity Model

For each primary `p`, compute:

\[
utilization_p \approx
\frac{used\_memory_p -
mem\_not\_counted\_for\_evict_p}
{maxmemory_p}
\]

This ratio aligns closely with eviction accounting, yet always check actual RSS and node policy. When `maxmemory=0`, this ratio **does not apply**; use actual RAM budgets and service configs.

Across the cluster, watch:
- **Max utilization across primaries**, not just average.
- Key count and bytes/shard.
- Per-primary growth slope.
- Slots/shard and bytes/slot distribution.
- Replica headroom and failover readiness.
- Recovery/resharding duration if rebalancing becomes necessary.

### 22.3. Do Not Count Replicas as Additional Unique Data Capacity

Replicas hold copies of primary data. For **unique key capacity**, sum only primaries. Yet for **infrastructure RAM budgets**, include both primaries and replicas, especially when each replica sits on its own host/container.

Example with 3 primaries, 6 GiB dataset each, 1 replica per primary:
- Logical keyspace ~18 GiB (ignoring overhead/variance).
- RAM for data copies ~36 GiB before overhead and headroom.
- Never quote 36 GiB as the cluster's "unique dataset capacity".

### 22.4. Failover Changes Workloads and Memory

When a replica is promoted:
- It assumes the primary role and write traffic.
- Buffers/persistence behavior and client counts can shift.
- New keys distribute according to slot ownership.
- A node with less RAM than the old primary may run out of headroom.

Sizing must ensure **replicas can survive promotion load**, not just light read-only traffic.

## 23. Designing Growth and Retention Alerts

Instead of a single generic "memory > 80%" alert, use layered signals:

| Alert group | Metric | Action trigger |
| --- | --- | --- |
| **Dataset growth** | `used_memory_dataset` slope per primary | Find growing namespace/type |
| **Key count growth** | `INFO keyspace keys` slope | Check TTL/prefix |
| **TTL drift** | Fraction of `TTL=-1` in temp prefix | Trace producer, `SET` overwrites |
| **Large objects** | P95/P99 `MEMORY USAGE`, `XLEN`, `HLEN` | Enforce proper trimming/retention |
| **Eviction pressure** | `evicted_keys` rate, cache miss ratio | Tune TTL/capacity |
| **Expiration churn** | `expired_keys` rate | Inspect overly short TTLs/high churn |
| **RSS risk** | RSS, COW, fragmentation, cgroup | Add RAM, tune allocator/persistence |
| **Cluster skew** | Max per-primary utilization | Rebalance safely |
| **Forecast** | Days to warning/limit | Plan capacity |
| **Read/write availability** | OOM responses, latency, error rate | Protect SLO |

### 23.1. Reference Alert Policy Examples

- **Warning:** eviction accounting >70% `maxmemory` and forecast slope predicts <14 days to 85%.
- **Critical:** eviction accounting >85% `maxmemory` or OOM/evictions visibly degrading quality.
- **TTL drift:** `session:*` namespace lacks TTL in >5% of samples when contract requires all sessions to expire.
- **Aggregate growth:** `XLEN`/`HLEN` crosses owner-defined caps.
- **RSS risk:** host headroom for COW peak drops below safety budget.

**Thresholds are discussion examples**, not safe defaults for every Redis. Calibrate using real data and per-service SLOs.

### 23.2. Separating Application and Infrastructure Alerts

An 85%-full Redis cache expected to evict may be normal; yet if it stores critical sessions or jobs, eviction may be unacceptable.

The same metric must be interpreted by:
- `maxmemory-policy`.
- Whether data is cache or state.
- Miss/latency SLA.
- Failover readiness.
- COW and cgroup headroom.

### 23.3. When Metrics Reset or Nodes Swap Roles

After restarts/failovers, cumulative counters like `evicted_keys`/`expired_keys` can reset. Forecasting tools must:
- Track node ID, role, and start time/uptime.
- Detect counter resets.
- Never stitch an old primary and new primary into an unlabeled series.
- Avoid false slope spikes during key full sync/restore.

## 24. Bounded Key Sampling Workflow

Without a separate key-metadata pipeline, a periodic probe job can be used:

```text
Chosen cadence (e.g., every few hours)
              |
              v
      Discover primary nodes
              |
              v
     INFO memory/keyspace/stats
              |
              v
  SCAN prefix per primary
     bounded pages, key count,
         duration, and QPS
              |
              v
       TTL + MEMORY USAGE
              |
              v
  Aggregate by prefix/type
 (never export key names/tokens)
              |
              v
     Time-series + forecast
```

### 24.1. Bounded Sampling Differs from Full Census

A **full scan** iterates all the way to cursor 0 and can take a long time across millions of keys. A **sampled scan** stops after N pages or M keys to bound load.

Reports must include:
- `sampled_keys`.
- `pages_scanned`.
- `scan_completed` true/false.
- Percentage of keys with TTL in sample.
- Mean/percentile sizes in sample.
- Prefix/primary/timestamp.
- Bounds and confidence intervals if modeled statistically.

**Do not carelessly extrapolate sample ratios across the whole cluster**: keys returned by `SCAN` are not an ideal uniform random sample, especially when scanning only the head.

### 24.2. Deduplication and Expiration Races

A key can appear multiple times in `SCAN`. With bounded samples, use a bounded `Set` to deduplicate without retaining millions of key names in collector RAM.

When a key expires between `SCAN` and `TTL`/`MEMORY USAGE`, count the disappearance instead of firing false error alerts.

### 24.3. Choosing ACLs and Access Privileges

Jobs need read rights for `INFO`/`SCAN`/`TTL`/`MEMORY USAGE` accordingly. Never grant `+@all` or share admin passwords; follow Redis ACLs, TLS, and credential hygiene. Key names may contain sensitive details, so emit only aggregated metrics.

## 25. Java/Jedis: Reading Memory Metrics Without Mutating Data

Illustrative modern Jedis code; connect to a lab Redis or authorized primary. This is **not** a complete Prometheus exporter.

```java
import redis.clients.jedis.Jedis;
import java.util.HashMap;
import java.util.Map;

public final class RedisMemoryInfoProbe {
    static Map<String, String> parseInfo(String source) {
        Map<String, String> result = new HashMap<>();

        for (String line : source.split("\\r?\\n")) {
            if (line.isBlank() || line.charAt(0) == '#') {
                continue;
            }
            int separator = line.indexOf(':');
            if (separator > 0) {
                String name = line.substring(0, separator);
                String value = line.substring(separator + 1);
                result.put(name, value);
            }
        }
        return result;
    }

    static long asLong(Map<String, String> m,
                       String key, long fallback) {
        try {
            return Long.parseLong(m.get(key));
        } catch (RuntimeException error) {
            return fallback;
        }
    }

    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            Map<String, String> mem = parseInfo(jedis.info("memory"));
            Map<String, String> stats = parseInfo(jedis.info("stats"));

            long used = asLong(mem, "used_memory", -1);
            long rss = asLong(mem, "used_memory_rss", -1);
            long dataset = asLong(mem, "used_memory_dataset", -1);
            long limit = asLong(mem, "maxmemory", -1);
            long excluded = asLong(
                mem, "mem_not_counted_for_evict", 0);

            System.out.println("used_memory_bytes = " + used);
            System.out.println("rss_bytes = " + rss);
            System.out.println("dataset_bytes = " + dataset);
            System.out.println("maxmemory_bytes = " + limit);
            System.out.println("excluded_for_evict = " + excluded);
            System.out.println("evicted_keys = " +
                stats.getOrDefault("evicted_keys", "unknown"));
            System.out.println("expired_keys = " +
                stats.getOrDefault("expired_keys", "unknown"));

            if (limit > 0 && used >= 0) {
                long accounted = Math.max(0, used - excluded);
                double utilization = (double) accounted / limit;
                System.out.printf("eviction-accounted ratio=%.3f%n",
                    utilization);
            }
        }
    }
}
```

### 25.1. Items to Harden for Production

- Use TLS/ACL connections, timeouts, and pools meeting organizational standards.
- Redis Cluster: probe each primary/replica by role, not one endpoint alone.
- Collect `INFO keyspace` for per-DB key counts and `expires`.
- Collect memory/OS/cgroup metrics to compute RSS/COW headroom.
- Attach timestamp, node ID, role, and Redis version.
- Track counter resets to calculate eviction/expiration rates.
- Never use `used_memory_rss / maxmemory` as a sole "utilization" metric; they serve different purposes.

### 25.2. Notes on Parsing INFO

`INFO memory` includes `#` comment lines and fields added/removed across versions. Parsers must:
- Skip blank lines.
- Skip headings.
- Tolerate unknown fields.
- Distinguish missing metrics from true zero values.
- Never throw exceptions taking healthchecks down if a field is absent on older Redis.

## 26. Java/Jedis: Bounded Namespace SCAN, TTL, and MEMORY USAGE

The code below illustrates **bounded sampling**; it does not try to scan all of Redis unconditionally. `ScanParams` and `ScanResult` follow Jedis 5.x+; verify exact APIs against your actual dependency.

```java
import java.util.HashSet;
import java.util.Set;

import redis.clients.jedis.Jedis;
import redis.clients.jedis.params.ScanParams;
import redis.clients.jedis.resps.ScanResult;

public final class RedisKeyLeakSampler {
    private static final int MAX_PAGES = 50;
    private static final int MAX_KEYS = 300;

    public static void main(String[] args) throws InterruptedException {
        Set<String> seen = new HashSet<>();
        int noTtl = 0;
        int withTtl = 0;
        int disappeared = 0;
        long sumMeasuredBytes = 0;
        int measuredCount = 0;

        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            ScanParams params = new ScanParams()
                .match("demo:mem:session:*")
                .count(100);

            String cursor = "0";
            int pages = 0;
            boolean complete = false;

            do {
                ScanResult<String> page = jedis.scan(cursor, params);
                pages++;
                cursor = page.getCursor();

                for (String key : page.getResult()) {
                    if (seen.size() >= MAX_KEYS) {
                        break;
                    }
                    if (!seen.add(key)) {
                        continue;
                    }

                    long ttl = jedis.pttl(key);
                    if (ttl == -2) {
                        disappeared++;
                        continue;
                    }
                    if (ttl == -1) {
                        noTtl++;
                    } else {
                        withTtl++;
                    }

                    Long memory = jedis.memoryUsage(key);
                    if (memory != null) {
                        sumMeasuredBytes += memory;
                        measuredCount++;
                    }
                }

                complete = "0".equals(cursor);
                if (!complete && pages < MAX_PAGES
                        && seen.size() < MAX_KEYS) {
                    // Light throttling to avoid running full speed.
                    Thread.sleep(20);
                }
            } while (!complete && pages < MAX_PAGES
                    && seen.size() < MAX_KEYS);

            System.out.println("pages=" + pages);
            System.out.println("scanned_unique=" + seen.size());
            System.out.println("complete=" + complete);
            System.out.println("with_ttl=" + withTtl);
            System.out.println("no_ttl=" + noTtl);
            System.out.println("disappeared=" + disappeared);
            System.out.println("measured=" + measuredCount);

            if (measuredCount > 0) {
                double avg = (double) sumMeasuredBytes / measuredCount;
                System.out.printf("avg_memory_usage=%.1f bytes%n", avg);
            }
        }
    }
}
```

### 26.1. Sample Code Does Not Print Key Names

The collector logs aggregate metrics without printing session/user names. This reduces risks of leaking PII/tokens into logs. Even without printing keys, the collector's Redis ACLs must adhere to least privilege.

### 26.2. Do Not Treat Sample as Total Prefix Keys

`MAX_KEYS=300` is a **load and memory cap on the job**, not a claim Redis returned a perfectly representative random sample of 300 keys. Use results to catch `TTL=-1` signals, compare trends under the same method, and investigate deeper in a controlled window.

### 26.3. Code Illustrates Only One Standalone Node

On Redis Cluster, `SCAN` and `MEMORY USAGE` above hit only that specific connection. Run samplers against **each primary** while handling topology/failover; never call `JedisCluster.scan()` assuming one cursor traverses the whole cluster.

### 26.4. Races to Accept

If a key expires after `PTTL` yet before `MEMORY USAGE`, the memory result can be null. Track `measuredCount` separately from `withTtl`/`noTtl` to avoid skewed averages or division by zero.

### 26.5. Cost of SCAN and MEMORY USAGE

Even without `KEYS *`, jobs can create load if hundreds of instances run concurrently. Enforce **concurrency limits** for collectors, schedule jitter, timeouts, and circuit breakers when Redis is overloaded.

## 27. Java: Calculating days-to-limit Safely

A helper calculation for dashboards:

```java
public final class RedisCapacityForecast {
    /**
     * @param currentGiB current usage measured at same node/policy
     * @param dailyGrowthGiB positive net growth from a stable window
     * @param thresholdGiB target warning threshold (not host crash)
     */
    public static double daysToThreshold(
            double currentGiB,
            double dailyGrowthGiB,
            double thresholdGiB) {

        if (!Double.isFinite(currentGiB)
                || !Double.isFinite(dailyGrowthGiB)
                || !Double.isFinite(thresholdGiB)) {
            throw new IllegalArgumentException("Invalid metric");
        }

        if (currentGiB >= thresholdGiB) {
            return 0.0;
        }

        if (dailyGrowthGiB <= 0.0) {
            return Double.POSITIVE_INFINITY;
        }

        return (thresholdGiB - currentGiB) / dailyGrowthGiB;
    }

    public static void main(String[] args) {
        // 4.3 GiB now, +0.1 GiB/day, warning at 4.8 GiB.
        System.out.println(daysToThreshold(4.3, 0.1, 4.8));
        // Approximately 5.0 days, not an exact failure deadline.
    }
}
```

### 27.1. Avoid Forecasting from Two Noisy Data Points

The code computes the formula accurately, yet **inputs** must be sanitized:
- Choose sensible time windows.
- Strip counter resets and failover/reshard shifts.
- Never treat a negative growth rate during active eviction as safety.
- Separate peaks/seasonality.
- Supply upper/lower bounds and growth scenarios.
- Evaluate host RAM/COW, not just `maxmemory`.

### 27.2. Forecasts Must Drive Action

From "5 days left to threshold", translate into:
- Who owns it?
- Prioritize fixing a leak or adding RAM?
- Raise shard quotas, add primaries, or shorten retention?
- When must decisions happen before SLO impact?
- How to prove the change flattened the slope?

A forecast figure lacking owner, mitigation, and decision deadline has little operational value.

## 28. Case Study A — Steadily Growing Redis Session Store

A login management app creates keys:

```text
session:web:<uuid>
```

Business requirement: each session expires after 30 minutes idle, and must never survive longer than 30 days from creation.

### 28.1. Symptoms

- New sessions grow with user count.
- `INFO keyspace` shows keys climbing steadily daily.
- Part of sampled `session:web:*` has `PTTL=-1`.
- Continuously accessed sessions keep positive TTLs yet live beyond 30 days.
- After a deploy, `used_memory_dataset` grows faster than traffic.

### 28.2. Two Coexisting Causes

**Cause 1:** `SET` updating session data forgot `EX` or `KEEPTTL`, stripping key expiration.

**Cause 2:** activity-based TTL renewal ran indefinitely without enforcing the 30-day absolute expiry.

### 28.3. Improved Design

1. Create sessions with TTL matching idle policy.
2. Every update path must have an explicit contract to preserve or reset TTL.
3. Store `createdAt` and `absoluteExpiresAt` in an appropriate source.
4. Never extend TTL past the absolute deadline.
5. Track counts of active/logged-out/pending-cleanup sessions.
6. Flag `PTTL=-1` as a test failure in this namespace.
7. Alert on no-TTL ratio, cohorts > 30 days, and key-count slope.
8. When cleaning legacy sessions, never bulk-delete production without verifying user impact.

### 28.4. How to Verify

```redis
SCAN 0 MATCH "session:web:*" COUNT 100
PTTL session:web:known-test-key
MEMORY USAGE session:web:known-test-key
```

Use a known test key in a lab environment; never guess production UUIDs or log session keys.

## 29. Case Study B — A Bloating Stream Despite Flat DBSIZE

A service receives click logs and writes:

```redis
XADD stream:clicks * type view product p101
```

Initially `XLEN` = 10,000; after one month = 20,000,000.

Meanwhile:
- `DBSIZE` stays nearly unchanged.
- `INFO memory used_memory_dataset` climbs continuously.
- `MEMORY USAGE stream:clicks` climbs sharply.
- `XLEN stream:clicks` scales with event volume.

### 29.1. Why Is a TTL on the Stream Not Enough?

If the Stream key never expires because consumers always read it, putting a 30-day TTL on **the whole key** deletes all entries at once on expiry—including freshly written ones. That is not "retain each event for 30 days".

Proper policies are needed:
- `XTRIM MAXLEN` to retain at most N entries.
- `XTRIM MINID` to trim by Stream ID/timestamp threshold.
- `XADD ... MAXLEN ~ ...` if approximate length is acceptable.
- Check consumer groups, pending entries, replay, and unprocessed counts.
- Archive audit data in a suitable durable store.

### 29.2. Do Not Trim Solely to Cut Memory

If consumers still need older entries, trimming destroys replay data. Redis Streams hold events, yet retention is system-designed; align it with processing guarantees and SLAs.

## 30. Case Study C — Redis Memory Drops Yet RSS Does Not

A batch job imports 10 million keys, using ~8 GiB Redis `used_memory`. Afterward 6 million keys are deleted; `used_memory` drops to ~4 GiB, while RSS stays ~8 GiB.

### 30.1. Do Not Conclude a Key Leak from RSS Alone

Hypothesis: the allocator has not returned pages to the OS yet; Redis can reuse pages. Check:

```redis
INFO memory
MEMORY STATS
```

Inspect:
- Did `used_memory` drop?
- Did `used_memory_dataset` drop?
- Was `used_memory_peak` high?
- What are `allocator_frag_bytes`/`allocator_rss_bytes`?
- How much RAM remains on host/container?
- Is a COW/child process present?
- Does memory keep climbing during normal workloads afterward?

### 30.2. Prioritize Real Risk

If RSS is 8 GiB on a 16 GiB host with no OOM and the allocator reuses memory, continue observing. If RSS hugs cgroup limits while `BGSAVE` needs COW, plan capacity/defragmentation/HA restarts with backups—never restart blindly and lose data.

## 31. Case Study D — Cluster Has Spare Total RAM Yet One Shard Is Full

Three Redis Cluster primaries:

```text
A: 7.5 / 8 GiB   (93.75%)
B: 3.0 / 8 GiB   (37.50%)
C: 2.5 / 8 GiB   (31.25%)
```

One huge tenant creates millions of keys with a fixed hash tag:

```text
cache:tenant:{tenant42}:item:<id>
```

All keys sharing hash tag `tenant42` map to the same slot, concentrating massive data onto one primary.

### 31.1. Why Adding Cluster-Wide RAM May Not Help

Adding replicas to A adds copies, yet **never splits the unique keyspace** onto other primaries. Adding a new primary without migrating slots or redesigning keys leaves `tenant42` stuck on A.

Needed:
- Analyze bytes/slot/tenant.
- Evaluate removing the hash tag if multi-key atomicity is unneeded.
- Or distribute across appropriate bucket tags.
- Reshard/balance procedurally, never deleting/renaming keys carelessly.
- Recognize hot-slot/hot-key CPU/latency risks, not just RAM.

### 31.2. Avoid Changing Hash Tags in Ways That Break Transactions

Multi-key operations in Redis Cluster usually require keys in the same slot; changing hash tags to scatter keys can trigger `CROSSSLOT`. Assess transaction/script needs and data migration plans before renaming keys.

## 32. Lab CLI A — Observing Before Changing Any Keys

On a **lab** Redis:

```redis
INFO keyspace
INFO memory
INFO stats
MEMORY STATS
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
DBSIZE
```

Record:

1. `keys`, `expires`, and `avg_ttl` in relevant DBs.
2. `used_memory`, `used_memory_dataset`, and `used_memory_overhead`.
3. `used_memory_rss` and `used_memory_peak`.
4. `mem_not_counted_for_evict`.
5. `maxmemory`, `maxmemory-policy`.
6. `expired_keys`, `evicted_keys`.

**Question:** is a node with `used_memory=4 GiB`, `rss=6 GiB`, and declining `keys` necessarily leaking keys? Why?

## 33. Lab CLI B — Reproducing a Missing-TTL Bug on Demo Keys

Use only keys prefixed `demo:mem:*` in a lab Redis; never run in production.

```redis
SET demo:mem:session:1 "created" EX 60
TTL demo:mem:session:1

SET demo:mem:session:1 "updated"
TTL demo:mem:session:1

SET demo:mem:session:1 "fixed" EX 60
TTL demo:mem:session:1
```

### 33.1. Expectations

- After `SET ... EX 60`: TTL is positive and counts down.
- After plain `SET`: TTL becomes `-1`.
- After `SET` with `EX` again: TTL returns positive.

### 33.2. Verifying TTL Preservation

```redis
SET demo:mem:session:1 "keep" KEEPTTL
TTL demo:mem:session:1
```

Expect TTL to be preserved and keep counting down; this solves String updates when policy does not require resetting expiration.

### 33.3. Cleaning Up Lab Keys

```redis
UNLINK demo:mem:session:1
```

`UNLINK` frees data non-blockingly in many cases; the command still **deletes the key**, so use only on controlled demo keys.

## 34. Lab CLI C — Distinguishing Key Count from Value Size

On a lab Redis:

```redis
HSET demo:mem:hash f1 "hello"
HLEN demo:mem:hash
MEMORY USAGE demo:mem:hash

HSET demo:mem:hash f2 "hello world"
HSET demo:mem:hash f3 "a longer value"
HLEN demo:mem:hash
MEMORY USAGE demo:mem:hash

DBSIZE
```

**Expectation:** Hash fields/bytes increase even though top-level key count stays one (aside from other demo keys).

A single `MEMORY USAGE` check does not always grow by exact payload bytes because encodings/allocations step across thresholds. The lesson is monitoring **internal cardinality** too.

When finished:

```redis
UNLINK demo:mem:hash
```

## 35. Lab CLI D — SCAN, Key Types, and Memory Sampling

In the lab, create keys prefixed `demo:mem:scan:*`:

```redis
SET demo:mem:scan:a "short" EX 120
SET demo:mem:scan:b "longer payload" EX 120
HSET demo:mem:scan:c field "value"

SCAN 0 MATCH "demo:mem:scan:*" COUNT 10
TYPE demo:mem:scan:c
MEMORY USAGE demo:mem:scan:c
PTTL demo:mem:scan:c
```

`PTTL demo:mem:scan:c` is expected to return `-1` because the demo Hash has no TTL.

Key points:
- Pass returned cursors to complete the full iteration.
- Never assume the first batch contains all three keys.
- Duplicates may appear across batches.
- Never conclude "no keys" just because one batch is empty before cursor hits 0.

Clean up lab:

```redis
UNLINK demo:mem:scan:a demo:mem:scan:b demo:mem:scan:c
```

## 36. Capacity Calculation Lab: Work It Out on Paper

Given a service:
- 50 new keys/second, each with a 1-hour TTL.
- Average `MEMORY USAGE` = 500 bytes/key.
- Host has `maxmemory=2 GiB`.
- Overhead/other keys already use ~600 MiB of `used_memory`.
- Traffic can 3× during a 1-hour peak.

### 36.1. Normal State

\[
K = 50 \times 3600 = 180000\ \text{keys}
\]

\[
M = 180000 \times 500 = 90000000\ \text{bytes}
\]

Roughly **90 MB** estimated key memory.

### 36.2. Sustained 3× Peak

\[
K_{\mathrm{peak}} = 150 \times 3600 = 540000\ \text{keys}
\]

\[
M_{\mathrm{peak}} = 540000\times500
=270000000\ \text{bytes}
\]

Roughly **270 MB** if the high arrival rate lasts long enough and keys follow proper lifecycles.

### 36.3. If TTL Is Lost for Three Days

\[
K_{3d}=50\times3\times24\times3600
=12960000\ \text{keys}
\]

\[
M_{3d}=12960000\times500
=6.48\ \text{GB}
\]

With this bug, a 2 GiB `maxmemory` can trigger eviction/OOM **well before three days**, depending on policy, overhead, and other data. Do not use the 6.48 GB calculation to claim Redis will actually reach that size under an active cap.

### 36.4. Additional Questions

1. If `allkeys-lru` is enabled, will `DBSIZE` still grow to 12.96 million keys?
2. If `volatile-lru` is enabled while new keys lack TTL, does Redis have eligible keys to evict?
3. If the cache runs on Redis Cluster with one hot slot, does 2 GiB total across nodes help the hot shard?
4. For `BGSAVE`, what memory must be budgeted besides `used_memory`?
5. Why should you not divide `total RSS` by key count to infer key size?

## 37. Runbook: Abnormal Key/Memory Growth in Production

### Step 1 — Assess Impact and Protect Data Safety

- Are there OOM responses, latency, eviction, failover, or host OOM?
- Does Redis store cache or non-rebuildable data?
- What are `maxmemory-policy` and headroom?
- Are `BGSAVE`/AOF rewrite, full sync, resharding, or migration running?
- Are RDB/AOF/backups healthy?
- Which Redis nodes/cluster shards are affected?

**Never immediately delete keys by prefix** before confirming owner, TTL, dependent workflows, and recovery options.

### Step 2 — Collect Read-Only Metrics

```redis
INFO memory
INFO keyspace
INFO stats
INFO persistence
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

Collect from **every primary** in Cluster. Attach timestamp, role, and version.

### Step 3 — Classify Growth Mechanism

- `keys↑ + used_memory_dataset↑` → investigate key cardinality.
- `keys≈ + used_memory_dataset↑` → investigate Hash/Stream/Set/Sorted Set/value sizes.
- `used_memory↓ + rss≈` → investigate allocator/fragmentation.
- `used_memory_overhead↑` → investigate clients/replication/AOF/modules.
- `evicted_keys↑ + cache miss↑` → investigate key churn/hit ratio/eviction policy.
- One shard's utilization↑ fast → inspect hash tags and skew.

### Step 4 — Identify Namespace and Owner

- Look up key contracts.
- Run bounded `SCAN` sampling by prefix/primary.
- Inspect `TTL/PTTL` and `MEMORY USAGE` distributions.
- Check `HLEN/XLEN/ZCARD/LLEN` on suspected keys.
- Compare recent Java service, schema, traffic, and retention changes.
- Never log raw keys containing tokens/sessions/PII.

### Step 5 — Select Risk-Reducing Action

| Cause | Priority |
| --- | --- |
| Cache without TTL | Fix producer to create keys with TTL; review cleanup carefully |
| `SET` overwrite dropping TTL | Use `EX`/`PX`/`KEEPTTL` per contract |
| Unbounded aggregate growth | Design trimming/retention and check consumers |
| Hot tenant/shard | Balance hash tags/slots per plan |
| Client/AOF/replication buffers | Fix backlog/connection/IO root cause, not just key deletion |
| High fragmentation | Measure allocator/host RSS, evaluate defrag/capacity |
| Valid load growth | Add capacity/narrow cache scope/improve hit ratio |
| Eviction hurting SLA | Adjust cache strategy/capacity rather than blindly lengthening TTLs |

### Step 6 — Controlled Cleanup

If keys truly need removal:
1. Owner approves sample keys and scope.
2. Backups/recovery exist matching data criticality.
3. Prioritize fixing the producer first to stop recurring leaks.
4. Use bounded `SCAN`, small batches, and QPS limits.
5. Verify every key belongs to the deletion-approved set.
6. Use `UNLINK`/`DEL` fitting key size and version.
7. Monitor latency, hit ratio, `expired_keys`/`evicted_keys`, and RSS.
8. Keep stop/cancel switches and business rollback ready if trouble occurs.

**Do not** run `FLUSHALL`/`FLUSHDB` or pipeline `DEL` across millions of production keys to fix leaks without authorization/procedures.

### Step 7 — Verify Post-Fix

- Prefix TTL coverage matches contract.
- Key creation/expiration/churn return to equilibrium.
- `used_memory_dataset` growth slope flattens or matches projections.
- `evicted_keys`/OOM rate drops if eviction was an issue.
- P95/P99 Redis latency does not degrade.
- Host RSS/COW headroom stays safe during peak hours.
- No business side effects were broken by cleanup.

### Step 8 — Put Preventive Measures in Place

- Add TTL/retention tests in Java services.
- Assign owners/schemas/TTLs to every namespace.
- Alert when no-TTL key percentages breach contracts.
- Maintain per-primary/shard trend dashboards.
- Forecast threshold crossings across multiple scenarios.
- Periodically audit rarely used yet memory-heavy prefixes.
- Drill backup restores/node swaps/failovers alongside capacity changes.

## 38. Common Misconceptions

| Misconception | Consequence | Accurate understanding |
| --- | --- | --- |
| Rising key count always means a leak | False positives when valid users grow | Compare against lifecycle/traffic |
| Flat key count means no leak | Misses bloating Hashes/Streams | Track value cardinality and bytes |
| `TTL=-1` means key does not exist | Misses non-TTL keys | `-1` exists without expiry, `-2` missing |
| `INFO keyspace expires/keys` gives exact leak share | Misclassifies valid permanent keys | Measure per prefix contract |
| `avg_ttl` is key age | Wrong retention model | Statistical remaining lifetime |
| `SCAN COUNT 100` returns exactly 100 keys | Stops early/skews stats | `COUNT` is a hint; cursor `0` marks end |
| `SCAN` returns each key once | Double-counting | Deduplicate during measurement |
| One `SCAN` on Cluster covers all keys | Misses other shards | `SCAN` every primary |
| `MEMORY USAGE` equals payload length | Misses overhead | Accounts for key/value allocations |
| `MEMORY USAGE SAMPLES 0` is always free | Spikes latency | Expensive on large aggregates |
| `used_memory_rss > used_memory` proves a leak | Unfounded restarts | Inspect fragmentation, peaks, buffers |
| Lowering `used_memory` drops RSS immediately | False alerts | Allocator may retain pages |
| `maxmemory` is a hard RSS limit | Host OOM on fork/buffers | Budget RSS/COW/OS headroom |
| Enabling `allkeys-lru` stops leaks | High churn and misses | Fix producer/TTL/retention |
| `volatile-lru` evicts all old keys | OOM when non-TTL fills RAM | Only keys with expire are eligible |
| Eviction equals expiration | Misdiagnoses cache loss | Two separate mechanisms |
| Monitoring only Cluster totals | Misses hot shards | Track per-primary utilization |
| Counting replicas in logical keyspace | Double-forecasts data | Logical dataset sums primaries; infra RAM counts replicas |
| Raising TTL saves RAM | Can worsen usage | Longer TTLs retain keys longer |
| Key TTL gives per-field Hash retention | Hash bloats | Need field caps/field expiry on supported versions |
| Streams with consumer groups auto-delete ACKed entries | Stream keeps growing | `ACK` does not mean trim |
| Using `KEYS *` for quick debugging | Blocks event loop | Bounded `SCAN` |
| Leaving `MONITOR` on around the clock | Hurts performance, leaks payloads | Safe metrics/sampling |
| Linear forecast is a hard SLA | Misforecasts under volatile traffic | Scenarios and confidence |
| Clean up first, fix producer later | Leak returns | Fix lifecycle + measure outcomes |
| Using `FLUSHALL` to fix incidents | Wipes critical data | Scoped cleanup, approvals, backups |
| Redis cache and Redis source of truth share one policy | Loses business data | Classify durability before eviction |

## 39. Production Checklist: Controlling Leaks and Capacity

1. **Key owner:** every prefix has a responsible team/service.
2. **Key purpose:** cache, session, queue, state, or index?
3. **Lifecycle:** verifiable TTL or cleanup/retention.
4. **Never assume every key needs a TTL:** document legitimate exceptions.
5. **Prevent `SET` from inadvertently wiping TTLs.**
6. **Enforce absolute lifetimes if sliding TTLs cannot run forever.**
7. **Cap cardinalities on Hashes/Streams/ZSets/Lists/Sets.**
8. **Track creation rates and cleanup rates in producers.**
9. **Collect `INFO keyspace/memory/stats` per node.**
10. **Monitor both `used_memory_dataset` and `used_memory_overhead`.**
11. **Monitor RSS, allocator fragmentation, and peaks.**
12. **Budget headroom for replica/AOF/client buffers and COW.**
13. **Verify `maxmemory-policy` matches data value.**
14. **Separate `evicted_keys` and `expired_keys`.**
15. **Avoid abusing `SCAN`/`KEYS`/`MONITOR` in production.**
16. **All samplers bound keys/pages/QPS/duration.**
17. **Observability tools use scoped read-only ACLs.**
18. **Never export raw session/token keys into telemetry.**
19. **Track mean, P95/P99, and top-N key sizes.**
20. **Maintain 7/14/30-day growth slopes and peak scenarios.**
21. **Set host/container memory headroom thresholds.**
22. **For Cluster, forecast per primary and check shard skew.**
23. **Replicas hold enough RAM to survive primary promotion.**
24. **Detect restarts/metric counter resets.**
25. **Include TTL/retention tests when deploying Java producers.**
26. **Load-test encodings/cardinalities with representative data.**
27. **Never delete critical data to treat leaks without backups.**
28. **Maintain scoped, batched, stoppable cleanup procedures.**
29. **Verify fixes via slopes, eviction rates, and SLOs.**
30. **Assign capacity ownership and decision deadlines.**

## 40. Self-Check Questions

1. How does a key leak differ from memory fragmentation?
2. Why can `used_memory_dataset` climb while key count stays flat?
3. What do `keys`, `expires`, and `avg_ttl` from `INFO keyspace` mean?
4. How does `TTL=-1` differ from `TTL=-2`?
5. Why can a standard `SET` wipe an existing TTL?
6. What case does `KEEPTTL` solve, and what does it not solve?
7. Can a session key with a continuously positive TTL still violate an absolute lifetime limit?
8. Why is `SCAN COUNT 100` not a 100-key limit?
9. When can `SCAN` return duplicates or skip keys?
10. Does `MEMORY USAGE` include key/value overhead?
11. Why must `SAMPLES 0` be used cautiously on large Hashes/Streams?
12. Which problems do `HLEN`, `XLEN`, and `ZCARD` help uncover?
13. How do `evicted_keys` and `expired_keys` differ?
14. When `allkeys-lru` keeps `DBSIZE` flat, can a key leak still exist?
15. Under `volatile-lru`, are non-TTL keys eligible for eviction?
16. Why is `maxmemory` not a physical RAM ceiling?
17. Why can `BGSAVE` cause OOM even when `used_memory` is below `maxmemory`?
18. With 100 new keys/second and an 1,800-second TTL, what is steady-state cardinality?
19. What is the multi-prefix dataset estimation formula?
20. When does linear forecasting cease to be valid?
21. Why measure P95/P99 key sizes instead of averages alone?
22. Is a cluster with low total memory yet one shard at 95% dangerous?
23. Should replicas be added to a Cluster's logical key count?
24. Does a bounded Java scanner prove exact cluster-wide no-TTL ratios?
25. How do you translate forecast results into action before SLOs suffer?

## 41. Official References

- Redis — [INFO](https://redis.io/docs/latest/commands/info/): `memory`, `keyspace`, and `stats`, plus `used_memory_dataset`, `used_memory_rss`, `expired_keys`, and `evicted_keys`.
- Redis — [MEMORY USAGE](https://redis.io/docs/latest/commands/memory-usage/): measuring key/value allocations, `SAMPLES` for aggregates.
- Redis — [MEMORY STATS](https://redis.io/docs/latest/commands/memory-stats/): memory breakdown and fragmentation.
- Redis — [MEMORY DOCTOR](https://redis.io/docs/latest/commands/memory-doctor/): heuristic memory diagnostics.
- Redis — [SCAN](https://redis.io/docs/latest/commands/scan/): incremental keyspace iteration, `COUNT`/`MATCH`, and snapshot limits.
- Redis — [TTL](https://redis.io/docs/latest/commands/ttl/) and [PTTL](https://redis.io/docs/latest/commands/pttl/): expiration and `-1`/`-2` values.
- Redis — [SET](https://redis.io/docs/latest/commands/set/): `EX`, `PX`, `KEEPTTL`, and overwrite behavior.
- Redis — [EXPIRE](https://redis.io/docs/latest/commands/expire/): setting key expiration.
- Redis — [Key eviction](https://redis.io/docs/latest/develop/reference/eviction/): `maxmemory`, eviction policies, `mem_not_counted_for_evict`.
- Redis — [Memory optimization](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/memory-optimization/): data encodings, RSS/allocator, memory optimization.
- Redis — [Redis CLI](https://redis.io/docs/latest/develop/tools/cli/): `--bigkeys`, `--memkeys`, `--keystats`, and keyspace inspection.
- Redis — [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/): `XADD`, `XTRIM`, retention, and consumer groups.
- Redis — [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): hash slots, shard distribution, and replication.
- Redis — [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/): RDB, AOF, fork, copy-on-write, and memory reservations.
- Redis — [Jedis Java client](https://redis.io/docs/latest/develop/clients/jedis/): connecting and operating Redis from Java.

**Conclusion:** detecting key leaks in Redis requires comparing **the designed data lifecycle** against key counts, TTL coverage, value sizes, and creation/deletion rates per namespace. `SCAN`, `MEMORY USAGE`, and `INFO` help isolate issues without providing an atomic cluster-wide snapshot; high RSS does not automatically mean a key leak, and eviction can mask rising cardinality. Capacity forecasting requires modeling **arrival rate × lifetime × bytes/key**, alongside peak traffic, overhead, fragmentation, `BGSAVE`/AOF, and primary skew. When abnormal growth appears, fix producers/retention, protect must-keep data, run controlled cleanups, and verify slopes and SLOs rather than blindly adding RAM or bulk-deleting keys.
