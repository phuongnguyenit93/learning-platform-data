# Distinguishing Key Eviction, Key Expiration, and Out-of-Memory Errors

## 1. Same missing key in Redis, yet three causes and one error have different meanings

In the **Redis for Caching** chapter of the **DATA_CACHING** module, Redis lets multiple JVMs share computed data to reduce latency and database load. However, not every `GET` returning `nil` shares the same cause; and not every full-memory state in Redis results in successful eviction.

Suppose an endpoint returns product information:

~~~http
GET /products/42/summary
~~~

The application reads:

~~~redis
GET shop:product-summary:v2:t17:42
~~~

Four situations commonly occur:

1. **Expiration:** the key was given a 120-second TTL and its lifetime ended.
2. **Eviction due to memory pressure:** Redis approached/exceeded `maxmemory`, and a policy like `allkeys-lru` dropped the key despite remaining TTL.
3. **Explicit deletion/invalidation:** the application sent `DEL`/`UNLINK` after a database update, or an operator deleted it validly.
4. **Write rejected due to out of memory (Redis OOM rejection):** Redis uses `noeviction` or lacks eligible keys to drop; a memory-requiring command is rejected with an `OOM` error instead of automatically making room.

The first three normally make `GET` return `nil`, while the fourth typically appears on the **write path** such as `SET`, `HSET`, or cache population. They can also happen sequentially: a key expires, a loader queries the DB and attempts `SET`, and `SET` fails with OOM.

### Business transaction example

~~~text
12:00:00  product 42 cached in Redis with 120-second TTL
12:01:10  wave of other keys written into Redis
12:01:11  Redis hits maxmemory threshold and evicts product 42
12:01:12  API GET product 42 -> nil despite nearly 50s of expected TTL left
12:01:12  application queries DB to reload
~~~

Seeing only `GET nil`, an operator might wrongly conclude "TTL was too short". Raising TTL then fails to fix memory eviction; Redis keeps dropping keys, and DB QPS plus API p99 stay high.

**Learning objective:** accurately distinguish causes of key disappearance, understand `maxmemory-policy` and OOM errors, design resilient cache-aside/Spring Cache paths, and measure performance and freshness rather than blindly increasing TTL or RAM by intuition.

## 2. Glossary: expiration, eviction, deletion, and OOM

| Concept | Who or what triggers it? | What can Redis return afterward? | Observable signals | Typical handling |
| --- | --- | --- | --- | --- |
| **Expiration** | TTL / absolute expire timestamp reached | `GET` → `nil` | `expired_keys` rises; key previously had TTL | Cache miss, reload within load budget |
| **Eviction** | Redis must free memory per `maxmemory-policy` | `GET` → `nil` | `evicted_keys` rises | Review capacity, policy, hit rate, and working set |
| **Explicit deletion/invalidation** | `DEL`, `UNLINK`, or app logic | `GET` → `nil` | App traces/events, command audit; does not auto-increment the two counters above | Accept miss, guard against writer races |
| **Redis OOM rejection** | Command needs memory but Redis cannot/may not evict enough | Write command may return `OOM ...` | Error replies, command failures, memory pressure | Check policy, headroom, handle write failures |
| **Process/host OOM** | OS/container out of RAM, may kill Redis | Connection fail/restart rather than just OOM reply | Container `OOMKilled`, RSS, restarts | Fix RAM limits/overhead/fragmentation |

### 2.1. Similarities and differences

- **Expiration** occurs because a key's *time* elapsed, even when `maxmemory` has plenty of free room.
- **Eviction** occurs due to *capacity policy*, and can drop keys **before TTL**.
- **Deletion** is an *explicit request* from an app or operator; it does not mean eviction from RAM shortage.
- **Redis OOM** is a *rejected command*, not an event proving a key was just deleted.
- **Host/container OOM** is a process/infrastructure failure, completely different from Redis returning a structured command error.

In operational reports, never lump "cache expired/evicted/OOM" into one combined metric when diagnosing root cause: each has distinct fixes and impacts.

### 2.2. GET returning nil stores no cause metadata

~~~redis
GET product:42
# (nil)
~~~

At read time, Redis only reports **no valid value exists for the key**. GET never answers "key evicted by LRU" or "key deleted at 12:01". Once a key vanishes, `TTL key` normally also just reports non-existence.

To know *why*, correlate **time-series metrics, invalidation logs/traces, TTL history, and Redis config evidence**. Redis metrics are usually **instance-level**, so they cannot prove which individual key was evicted without extra instrumentation.

## 3. Expiration: TTL is an expiry condition, not a retention guarantee

### 3.1. Attaching TTL and checking remaining lifetime

~~~redis
SET demo:product:42 "{\"revision\":10,\"name\":\"Keyboard A\"}" EX 120
TTL demo:product:42
PTTL demo:product:42
~~~

- `EX 120` sets lifetime in **seconds**.
- `PX 120000` sets lifetime in **milliseconds**.
- `TTL` returns remaining time in seconds; `PTTL` in milliseconds.
- `EXPIRE key 120` can attach/reset an expiration on an existing key.
- `PERSIST key` removes a key's expiration if present; it is **not** a way to refresh values or guarantee valid data.

Special return values of `TTL`/`PTTL`:

| Value | Meaning |
| --- | --- |
| Non-negative number | Remaining lifetime in command units |
| `-1` | Key exists **without expiration** |
| `-2` | Key **does not exist** |

A cache key missing its TTL (`TTL = -1`) does not mean Redis is broken. Yet under `volatile-*` policies, non-TTL keys **are excluded from eviction candidates** and can contribute to Redis running out of reclaimable keys.

### 3.2. How does Redis expire keys?

Redis uses **passive expiration** and **active expiration**:

- When an expired key is accessed, Redis detects it and treats it as absent.
- Redis also runs background sweeps to clear expired keys internally without waiting for reads.
- Because physical reclamation and allocator management are separate steps, **do not assume heap/RSS drops the exact millisecond TTL hits 0**.

Crucial point: once TTL expires, the app **must not treat the value as valid just because memory hasn't been returned to the OS**. Conversely, an unexpired key can still be evicted under memory pressure or deleted by the application.

### 3.3. Long TTL does not guarantee fresh data

~~~text
Redis key: product 42, revision 10, 90s TTL remaining
Database: writer already COMMITted revision 11
~~~

Redis can still serve revision 10 if invalidation arrived late or got dropped. TTL bounds **age since cache population**, not whether source data changed.

For checkout prices, authoritative inventory, revoked permissions, or strict consistency needs, use sufficiently reliable data paths, invalidation events/revision checks, or cache bypass per policy; never inflate TTL solely to cut DB QPS.

### 3.4. Do not confuse GET with TTL extension

An ordinary `GET` **does not extend TTL**. Only if the app calls `GETEX`, `EXPIRE`, replacing `SET`, or a specific library/manager's time-to-idle feature can key age shift. Know whether **your actual read path updates TTL**.

With `RedisCacheManager`, TTL/TTI mechanics depend on config and Spring Data Redis version. Refreshing TTL on every hit can keep a hot key stale indefinitely unless reliable invalidation/revisions are present.

## 4. Eviction: Redis removes keys to enforce memory bounds

### 4.1. Why are keys with remaining TTL removed?

Redis configures `maxmemory` and `maxmemory-policy`. When an operation pushes Redis over/near the eviction-accounted memory limit, Redis selects eligible keys per policy to free room for writes.

~~~text
Redis maxmemory = 256 MiB
Accounted cache data + overhead ≈ 254 MiB
A SET command needs more memory
    -> Redis picks eviction victims per policy
    -> keys with remaining TTL can still be removed
    -> attempts executing command
~~~

Eviction does not wait for TTL. Under `allkeys-lru`, a key with 1 hour of TTL remaining can vanish if accessed less than others while Redis needs RAM. "SET with EX 3600 succeeded" **is no guarantee the key survives 3,600 seconds**.

### 4.2. Eviction policy differs from cache admission

Redis evicts to enforce `maxmemory`, yet **cannot tell whether a preloaded key is business-useful**. Preloading a million cold keys can push active hot keys serving users out of cache.

Hence also apply:

- Application admission policies to skip caching keys unlikely to be re-read.
- Caps on value sizes, key cardinality, and preload rates.
- Isolation between cache and Redis data that **cannot be lost**.
- Headroom for bursts, allocators, and structures excluded from cache-key eviction accounting.

### 4.3. Eviction is not invalidation

An evicted key may be reloaded from DB; Redis does not know if the DB has newer data. Memory eviction **never replaces** post-commit invalidation, nor stops slow loaders from writing stale snapshots after `DEL`.

### 4.4. Redis LRU and LFU are approximations

Redis's LRU/LFU policies pick victims via statistical sampling algorithms rather than an exact global **LRU** across all keys. Never promise "the least-used key is strictly evicted" or "hot keys can never be evicted". Validate under realistic workloads and tune policy parameters carefully.

## 5. maxmemory policy table: allkeys, volatile, and noeviction

Redis supports multiple eviction policies. For a Redis instance acting as a **reconstructible cache**, common picks are `allkeys-lru` or `allkeys-lfu`; when un-evictable data exists, carefully assess the storage model first.

| Policy | Eligible key set | General selection criteria | Risks to remember |
| --- | --- | --- | --- |
| `allkeys-lru` | All keys | Approximate LRU | Keys with remaining TTL can be lost |
| `allkeys-lfu` | All keys | Approximate access frequency | Rapidly shifting workloads may adapt slowly |
| `allkeys-random` | All keys | Random | Does not protect hot keys |
| `volatile-lru` | **Keys with expiration only** | LRU within TTL group | Zero TTL keys → zero victims |
| `volatile-lfu` | Keys with expiration only | LFU within TTL group | Non-TTL keys still occupy RAM un-evicted |
| `volatile-random` | Keys with expiration only | Random | Hot TTL keys can still be evicted |
| `volatile-ttl` | Keys with expiration only | Prefers keys nearest expiration | Does not fit all workloads |
| `noeviction` | Never proactively evicts for maxmemory | Rejects certain memory-growing writes | App must handle write OOM errors |

`volatile-*` means only that eviction candidates must have a TTL; it **does not guarantee TTL keys survive until expiry**. Nor does it mean "non-TTL keys can never disappear": apps can still `DEL`/`UNLINK` them, or instances can restart/fail over.

### 5.1. Example misconfiguration of volatile-lru

~~~text
maxmemory-policy volatile-lru

Key A: counter:global       no TTL, 120 MiB
Key B: session:1            no TTL, 60 MiB
Key C: product:42           with TTL, 1 KiB
Key D: product:43           with TTL, 1 KiB
~~~

Redis can evict C and D under memory pressure, yet **cannot pick A/B** because they lack expirations. Once all TTL candidates are gone and Redis still needs write space, commands can return **OOM** even under a policy named "lru".

This is especially dangerous when nobody realizes "permanent" keys consume most memory. Monitor TTL coverage, keyspace composition, and OOM conditions — not just the policy name.

### 5.2. Example choosing noeviction

If Redis stores data that should not drop automatically, `noeviction` may fit better than an eviction policy, yet **a rejected write does not mean the app can fail silently**. In cache-aside, a failed `SET` may be handled as "unable to populate cache" so the request returns accurate source data alongside metrics/circuit breakers.

If Redis simultaneously holds queues, locks, idempotency keys, or non-expendable sessions, enabling shared `allkeys-lru` can break those mechanisms. **Separating instances/resources by durability and eviction tolerance** is usually safer.

## 6. Redis OOM errors: cache misses and cache write failures are two separate things

### 6.1. Under what conditions does OOM occur?

When Redis is under memory pressure, a command needing more resources may be rejected if policy **forbids eviction** or Redis cannot find/reclaim enough eligible victims. Errors typically arrive as command replies:

~~~text
(error) OOM command not allowed when used memory > 'maxmemory'.
~~~

Exact messages vary by version and client API. The core takeaway is that **the write failed**; never assume the cache operation succeeded.

Read-only ops like `GET` can still succeed, and expiration/explicit deletion still proceed. Redis does not necessarily halt all commands the instant a `SET` gets OOM.

### 6.2. Redis OOM differs from container OOMKilled

| State | Signal | Meaning |
| --- | --- | --- |
| Redis returns `-OOM` to `SET` | Client gets Redis command error | Redis process stays alive; one command rejected |
| Redis connection timeout | Client misses response deadline | Could be network/server/pool; do not jump straight to OOM |
| Redis container `OOMKilled` | Redis restarts/dies, connections reset | OS/container ran out of physical RAM or hit cgroup limit |
| JVM `OutOfMemoryError` | Java app allocation failure | App heap/native memory, not Redis OOM |
| Key missing | Redis `GET` → `nil` | Could be expiration/eviction/DEL; do not infer OOM |

Redis may obey `maxmemory` while process RSS climbs from fragmentation, buffers, or infrastructure. Therefore **Redis OOM replies** and **host OOM kills** need distinct alerts and runbooks.

### 6.3. A request can read DB cleanly then fail at cache put

~~~text
API: GET product 42
Redis: MISS
DB: returns accurate rev12
App: Redis SET value EX 120
Redis: -OOM
~~~

If code treats `SET` as mandatory to build a response, users receive 500 **despite the DB returning valid data**. When Redis acts purely as a read accelerator in cache-aside, a sensible policy returns the valid DB value (if permitted by business rules), records `cache_put_failed_total{reason="oom"}`, and bounds subsequent source loads.

Conversely, where Redis stores **mandatory state** (locks/idempotency/queues), never "swallow OOM" and claim business success. Classify whether Redis acts as an **optional cache** or a **mandatory dependency**.

### 6.4. Eviction might not save oversized writes either

Even with `allkeys-*`, not every write can succeed. Oversized payloads, insufficient reclaimable memory, overhead/fragmentation, or infra issues can still cause failures. Bound **max value bytes**, key/batch counts, and `SET` failure handling. Never raise `maxmemory` endlessly to accommodate an uncacheable object graph.

## 7. DEL, UNLINK, invalidation, and expiration do not replace one another

### 7.1. Explicit deletion

~~~redis
DEL shop:product-card:v2:t17:42
UNLINK shop:category-list:v2:t17:7
~~~

- `DEL` removes the named key; it can incur deallocation latency depending on data type and structure size.
- `UNLINK` detaches the key from the keyspace immediately and offloads heavy memory reclamation to a background thread where applicable; helpful when deleting large values to reduce blocking.
- Both are **explicit deletions**, neither "key expired by TTL" nor Redis dropping keys for `maxmemory`.
- For a freshly deleted cache key, the next `GET` returns `nil` regardless of how much old TTL remained.

`UNLINK` does not promise instant RSS drops and cannot fix fragmentation alone. Benchmark command latency and memory release in staging before swapping `DEL` for `UNLINK` everywhere.

### 7.2. Post-database-commit invalidation

A standard cache-aside write flow:

~~~text
DB transaction:
    UPDATE Product rev12
    COMMIT succeeds

After commit:
    invalidate product detail
    invalidate related category/search projections
~~~

Deleting cache **before** DB commit lets a reader miss, read old DB state, and repopulate pre-commit. Yet even deleting **after** commit races with slow loaders that already read old data and write back after invalidation.

For strict freshness, use **generation/versioned keys, revision guards, or compare-and-set** to block slow loaders from reviving stale snapshots. List/group keys may need invalidating both old and new groups when a record changes category.

### 7.3. Redis maxmemory eviction is not a business invalidation mechanism

If Redis happens to evict an unrelated key, the next read loads current DB state, yet that **does not prove** other updated values were invalidated. Relying on eviction to "auto-clean stale data" is a broken design for data that must update promptly after commit.

### 7.4. Why not watch expired_keys/evicted_keys to count DELs?

`INFO stats` separates `expired_keys` and `evicted_keys`. An app-issued `DEL` normally **does not increment** either counter in the sense of expiration or maxmemory eviction. To measure explicit invalidations, instrument separately:

~~~text
cache_invalidation_total{cache="productCard", outcome="success"}
cache_invalidation_total{cache="productCard", outcome="failure"}
~~~

Avoid putting product IDs, user IDs, or raw cache keys into metric labels due to high cardinality; use controlled traces/logs for per-key debugging.

## 8. Maxmemory is not RSS: what memory is Redis counting?

### 8.1. Numbers to inspect together

~~~redis
INFO memory
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
INFO stats
~~~

Useful indicators:

| Metric | General Meaning | Note |
| --- | --- | --- |
| `maxmemory` | Configured Redis threshold driving eviction | Not a hard host/container RAM limit |
| `used_memory` | Memory tracked by Redis allocator for data/structures | Does not automatically equal process RSS |
| `used_memory_peak` | Peak `used_memory` observed | Reveals bursts, not current load |
| `used_memory_rss` | Process resident memory per OS | Can exceed `used_memory` due to fragmentation and overhead |
| `mem_fragmentation_ratio` | One view of RSS vs. allocator memory | Never interpret alone; inspect full INFO memory |
| `mem_not_counted_for_evict` | Replication/AOF memory/buffers excluded from eviction comparison, where supported | Still requires headroom beyond `maxmemory` |
| `evicted_keys` | Cumulative keys evicted by policy since stats start | Instance-wide count, not per cache name |
| `expired_keys` | Cumulative keys expired and processed by Redis | Does not directly measure DELeted keys |
| `keyspace_hits/misses` | Redis lookup stats | Does not replace API/cache-name hit rates |

Never subtract `used_memory` from `used_memory_rss` and claim all of it is a "memory leak"; fragmentation, allocator page retention, buffers, and cleanup timing all play a role. If memory drops after `DEL` while RSS stays flat briefly, Redis hasn't necessarily failed to free the keys.

### 8.2. Eviction can happen even while RSS has headroom

Redis checks its **maxmemory eviction accounting**, rather than waiting for the OS to report low container RAM. If `maxmemory` sits well below the machine/container limit, Redis proactively evicts to honor its cache budget even while host RAM remains free.

Conversely, setting `maxmemory` too close to the container limit leaves insufficient room for:

- Replication/AOF buffers, special allocations, and metadata.
- Allocator fragmentation and unreturned OS pages.
- Temporary buffers during large commands.
- Memory for restarts, persistence forks, or migrations depending on setup.
- Runtime/co-located process overhead if sharing hosts.

Some memory classes are excluded from eviction thresholds; hence **setting `maxmemory = container memory limit` is rarely safe**. Size headroom from empirical testing rather than applying one fixed ratio everywhere.

### 8.3. When raising maxmemory still fails to solve OOM

If key cardinality grows unboundedly or entries are abnormally large, raising `maxmemory` only delays pressure. Check:

- How many keys have TTL vs. no TTL?
- Are sessions/queues/locks living forever on a cache instance?
- Do stale namespaces/schemas linger after deployments?
- How big are p95/p99 payloads; is a multi-hundred-MiB key reasonable?
- Does key creation rate outpace expiration/eviction?
- Is prewarming inserting un-read keys?
- Are `volatile-*` policies starved of expiring keys to evict?

Optimize capacity by **trimming candidates, bounding value sizes, enforcing TTLs, tuning admission/eviction, and separating workloads** before scaling RAM/nodes.

## 9. Metric-based diagnosis: same misses, different charts

### 9.1. Cumulative counters must be converted to rates

`INFO stats` may show:

~~~text
expired_keys: 120000
evicted_keys: 8000
keyspace_hits: 9000000
keyspace_misses: 500000
~~~

These are **totals since counter start/reset**, not per-second events. When investigating an API p99 spike, compute **deltas/rates over that window**:

~~~text
expired/s = Δexpired_keys / Δtime
evicted/s = Δevicted_keys / Δtime
miss/s    = Δkeyspace_misses / Δtime
~~~

Never sum `keyspace_hits/misses` across a shared Redis instance and report it as `productSummary`'s isolated hit rate. Instrument the app by `cache_name`, `outcome`, `tier`, and route template, keeping product IDs out of labels.

### 9.2. Symptom matrix

| Observation | Primary Hypothesis | Verify |
| --- | --- | --- |
| `expired_keys/s` spikes, eviction flat | Many keys hitting TTL together | TTL distribution, preload timing, hot-key misses |
| `evicted_keys/s` climbs, plenty of TTL left | Working set exceeds memory budget; policy drops keys | `maxmemory`, policy, `used_memory`, cache hit rate |
| `SET` gets OOM, `evicted_keys/s` near 0 | `noeviction` or `volatile-*` lacking victims | Policy config, TTL coverage, error replies |
| `SET` gets OOM despite ongoing eviction | Insufficient memory freed or huge values/batches | Payloads, headroom, error replies, Redis logs |
| `GET` returns nil after writer commit | Valid invalidation likely just ran | Trace `DEL`/`UNLINK`, event revisions |
| `GET` nil with flat expired/evicted | Explicit delete, never populated, restart, replica/failover, or wrong instance | Key builder, logs, topology |
| `used_memory` drops yet RSS stays high | Allocator/fragmentation or OS page retention | Full `INFO memory`, RSS, load history |
| High API p99, rising DB QPS | Miss burst/stampede or Redis outage | In-flight loaders, pool wait, timeouts |
| Redis client connection errors | Redis/network/failover/process crash | Health checks, container status, retries |
| Very high hit rate yet rising stale reads | Long TTLs/dropped invalidation or stale loader refills | Writer events, revisions/epochs, source consistency |

Never diagnose conclusively from **a single metric**. In Redis Cluster, inspect **per node/shard**: cluster totals can hide one hot shard evicting or hitting OOM while others have spare RAM.

### 9.3. Keyspace notifications aid observation, not durable auditing

Redis supports **keyspace notifications** for specific events when enabled. Useful in test/observability setups to watch expired/evicted/del events, yet:

- Notifications rely on Pub/Sub, so disconnected subscribers **get no replay**.
- Expiration notifications fire when Redis actually cleans up keys, not necessarily at exact TTL expiry.
- Notification event classes must be enabled explicitly; never assume they're on by default covering everything.
- Listeners/notifications add overhead that must be assessed under heavy key churn.

Therefore never use keyspace notifications as an **official audit log** or lossless invalidation guarantee. When events must survive crashes, use outboxes/brokers/streams with retention and checkpoints.

## 10. Impact of expiration, eviction, and OOM on cache-aside paths

A request passing Redis and DB has three main decision points:

~~~mermaid
flowchart TD
    A[GET product 42] --> G{Redis GET}
    G -- Valid HIT --> H[Return cache value]
    G -- MISS because key absent --> L[Read database]
    G -- Redis error/timeout --> F[Bounded fallback / return error]
    L --> V{Source data valid?}
    V -- No record --> N[Absent, negative cache if valid]
    V -- Present --> P[Try populating Redis with TTL and version guard]
    P -- Success --> R[Return DB value]
    P -- Cache OOM / optional error --> E[Record metric, return DB value if policy allows]
    F --> B[Bulkhead, rate limit, deadline]
    B --> L
~~~

**Behavior summary:**

| Redis state | READ `GET` | DB fallback | WRITE `SET` | Takeaway |
| --- | --- | --- | --- | --- |
| Key expired | Normally MISS | Load if needed | Succeeds if memory/policy permits | TTL can cause cold misses |
| Key evicted | MISS | Load | Can evict another key to make room | Tight RAM causes churn |
| Key DEL/UNLINKed | MISS | Load | Repopulate **only if version stays current** | Invalidation alone doesn't block stale fills |
| Redis OOM while other keys exist | Surviving keys can still HIT | Misses can load DB | Memory-growing writes rejected | Never report cache populate success |
| Redis process down | Error/timeout | Bounded fallback or fail closed | Impossible | Never dump full traffic onto DB |

### 10.1. Spring Cache does not distinguish MISS causes automatically

Example:

~~~java
@Cacheable(
    cacheNames = "productSummary",
    key = "#p0 + ':' + #p1"
)
public ProductSummary getSummary(String tenantId, long productId) {
    return repository.loadSummary(tenantId, productId);
}
~~~

With a Redis-backed `CacheManager`, the interceptor sees `Cache.get(key)` returning no value whether expired, evicted, or explicitly invalidated. Yet when the provider throws on a Redis timeout or OOM during `put`, that is **not** a normal cache miss.

Spring Cache abstraction **does not know why a key was missing**, nor does it provide complete retry/fallback/consistency behavior automatically. Whether exceptions propagate or get handled depends on `CacheErrorHandler`, cache adapters, and actual config. Never assume exceptions are always swallowed or safely retried.

### 10.2. A cache error handler must classify outcomes

Where Redis serves strictly as a **read accelerator**, design a cache gateway:

~~~java
public ProductSummary readThrough(ProductKey key) {
    try {
        ProductSummary cached = redisCache.getValidated(key);
        if (cached != null) return cached;
    } catch (RedisConnectionFailureException | QueryTimeoutException e) {
        metrics.recordCacheReadError(e);
        // Proceed to source strictly within granted budget.
    }

    ProductSummary loaded = sourceLoadLimiter.withPermit(
        () -> repository.loadCurrentSummary(key));

    try {
        redisCache.putIfCurrent(key, loaded);
    } catch (RedisSystemException e) {
        metrics.recordCacheWriteFailure(e);
        // Cache is purely an optimization. Decide to return loaded per contract.
    }

    return loaded;
}
~~~

**This code is an architectural sketch, not a standalone compiling class**: `ProductKey`, `redisCache.getValidated/putIfCurrent`, `sourceLoadLimiter`, and `metrics` are application-defined interfaces. Handle timeouts and exceptions matching your Spring Data Redis/client version; OOM errors may wrap under different exception classes. Never catch broad `RuntimeException` blindly if it can mask logic, authorization, or DB errors.

Crucially:

- Cache GET misses differ from cache GET errors.
- Cache write OOM must never report fake success.
- Source loads need concurrency/rate limits to stop stampedes.
- `putIfCurrent` must enforce generation/revision guards rather than unconditional `SET` after commits.
- When cache is a **mandatory business dependency**, never apply "ignore error and return success" as you might for a pure cache.

### 10.3. When a hot key expires, stop hundreds of requests hitting DB together

~~~text
T0: hot-key product 42 TTL expires
T1: 100 near-concurrent GETs -> Redis MISS
T2: 100 source queries -> DB pool saturation
T3: API p99 spikes even though Redis lost just one key
~~~

Eviction under memory pressure shows the same pattern. This is a **cache stampede** (many requests reloading one key) rather than a TTL-only bug. Mitigations:

- Local per-key single-flight; distributed coordination if multiple JVMs hit Redis.
- TTL jitter **across keys**; does not fix a single hot key alone.
- Rate/concurrency-limited early refresh for hot keys.
- Source loader budgets, timeouts, circuit breakers, and bounded retries.
- Stale-while-revalidate/stale-if-error strictly when freshness contracts allow.

## 11. Three hypothetical incidents: distinct fixes despite identical cache misses

### 11.1. Incident A — Synchronized TTL expiry causes miss storm

~~~text
09:00:00  preload 100,000 keys, all EX 300
09:05:00  expired_keys/s spikes suddenly
09:05:01  DB QPS climbs; Redis evicted_keys stays flat
09:05:02  API p99 degrades for several seconds
~~~

**Investigation:** keys loaded together share one TTL; synchronized expirations trigger a burst of source loads. Raising Redis `maxmemory` rarely helps because keys legitimately expired and stopped serving.

**Remediation:** TTL jitter within freshness bounds, staggered preloading, budgeted early refreshes, single-flight, and DB load limiters. Never raise TTL past permitted staleness.

### 11.2. Incident B — Working set exceeds RAM, Redis evicts continuously

~~~text
maxmemory-policy allkeys-lru
used_memory hugs maxmemory
evicted_keys/s climbs steadily
hot-key GETs occasionally MISS despite long remaining TTL
DB QPS stays high; each preload evicts another key
~~~

**Investigation:** check entry counts, payload sizes, hot/cold skew, legacy namespaces, key cardinality, and per-shard Redis memory. Never blame "Redis bugs" when the policy did exactly what it was configured to do: evict to free RAM.

**Remediation:** enforce hot-set admission, cap preloads, shrink payloads, fix key cardinality, tune TTLs per contract, or expand RAM with headroom if cost-justified. Evaluate `allkeys-lfu` for steady hot sets via benchmarks first.

### 11.3. Incident C — Volatile policy lacks victims, SET hits OOM

~~~text
maxmemory-policy volatile-lru
Most keys lack TTLs
used_memory hugs maxmemory
evicted_keys/s stays near zero
SET product:42 ... EX 120 -> OOM
GET on some existing keys still returns values
~~~

**Investigation:** non-TTL keys sit outside `volatile-lru`'s candidate set. Redis cannot free space per policy, so it rejects memory-growing writes.

**Remediation:** fix TTLs on keys that are genuinely cache, move un-evictable state to another Redis, choose a policy matching instance role; expand RAM only after budgeting cost and headroom. Apps must report cache put failures and shield DB fallbacks.

### 11.4. Do not apply one cure to all three incidents

| Measure | TTL burst | Eviction churn | OOM via volatile/noeviction |
| --- | --- | --- | --- |
| Raise `maxmemory` | Rarely helps expired keys | Helps if working set is reasonable | Temporarily reduces errors without fixing policy mismatch |
| Increase TTL | Cuts expiry frequency yet adds staleness | Keeps cold keys longer and worsens churn | Worsens memory pressure |
| TTL jitter | Spreads expiration moments | Does not fix capacity deficit | Does not make non-TTL keys evictable |
| Single-flight | Cushions source bursts | Cuts duplicate loads | Reduces DB load when populates fail, without curing OOM |
| Fix admission/key size | Little effect on synchronized timing | Very helpful | Eases memory pressure |
| Change eviction policy | Does not stop expiration bursts | Can help | Often essential if aligned with business rules |

## 12. Safe Lab: Observing Expiration, Eviction, and OOM Differently

**Run exclusively on a dedicated test Redis**, never on Redis holding sessions, queues, idempotency markers, or production data. `CONFIG SET` can change policies/trigger immediate evictions, so never test on shared user-facing instances.

Before testing, record baselines:

~~~redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
INFO memory
INFO stats
DBSIZE
~~~

`DBSIZE` counts keys in the selected DB, not RAM bytes or how many keys carry TTLs.

### 12.1. Experiment A: key expires by TTL despite abundant RAM

~~~redis
SET lab:expire:1 "hello" EX 3
TTL lab:expire:1
GET lab:expire:1
~~~

After more than three seconds:

~~~redis
GET lab:expire:1
TTL lab:expire:1
INFO stats
~~~

Expected: `GET` returns `nil`, `TTL` returns `-2` once gone, `expired_keys` increments when Redis processes expiration. `evicted_keys` must not increment solely from TTL expiry.

**Never assert counter increments down to the exact millisecond**: active/passive expiry runs asymmetrically, and concurrent test keys also shift metrics.

### 12.2. Experiment B: eviction before TTL

Pick a test Redis with finite `maxmemory` safely above base instance memory, enabling:

~~~redis
CONFIG SET maxmemory-policy allkeys-lru
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
~~~

Write keys with long TTLs:

~~~redis
SET lab:evict:hot "hot-value" EX 600
SET lab:evict:cold:1 "cold-value" EX 600
TTL lab:evict:cold:1
~~~

Use a test harness to insert **bounded-size, bounded-count** values in batches to raise memory pressure. Observe:

~~~redis
INFO stats
INFO memory
MEMORY USAGE lab:evict:hot
TTL lab:evict:cold:1
~~~

Expected: `evicted_keys` climbs once Redis hits `maxmemory` and starts dropping keys; an unexpired key can vanish. Naming a key "hot" confers zero Redis preference; eviction depends on **actual accesses** and approximate LRU.

Writing only a few tiny keys may fail to trigger pressure — proving only that the test didn't trigger eviction, not that the policy failed.

### 12.3. Experiment C: OOM with noeviction

On a fresh test Redis or after cleaning test data properly:

~~~redis
CONFIG SET maxmemory-policy noeviction
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
~~~

Write controlled-size keys until hitting the limit:

~~~text
SET lab:oom:next <test-payload> EX 600
-> OOM command not allowed ...  (once memory fills per policy)

GET lab:previous
-> can still return existing values
~~~

Expected:

- Client receives a command error, **not `nil` or SET success**.
- `noeviction` does not increment `evicted_keys` under memory pressure.
- Keys can still expire by TTL or be DELeted under `noeviction`.
- App records cache write failures; source fallback stays bounded.

Never hardcode "exactly 100 SETs hit OOM": base memory and allocators differ by version, data structures, and payload sizes.

### 12.4. Experiment D: volatile-lru starving for victims

On a clean test Redis:

~~~redis
CONFIG SET maxmemory-policy volatile-lru
SET lab:pinned:1 "no-expiration"
TTL lab:pinned:1
# TTL = -1 if key exists without expiration
~~~

Insert **many non-TTL keys** until memory pressure hits. `volatile-lru` cannot pick these keys as victims, so memory-growing writes can fail with OOM once too few expiring keys remain.

Contrast this with setting TTLs on **actual cache keys** or isolating pinned data on a separate instance. Never slap TTLs onto locks, idempotency/queues, or durable business data just to silence OOM errors.

### 12.5. Experiment E: explicit deletion differs from eviction

~~~redis
SET lab:delete:1 "manual" EX 600
TTL lab:delete:1
DEL lab:delete:1
GET lab:delete:1
~~~

The key disappears after `DEL` despite remaining TTL; this is not expiration. Compare test logs with Redis counters. You can also test `UNLINK` on large keys in test environments to check detach/cleanup timing, while **never expecting instant RSS drops immediately after the command**.

### 12.6. Lab completion criteria

Record a table for each experiment:

| Scenario | GET/SET outcome | Pre-event TTL | Δexpired_keys | Δevicted_keys | Redis OOM reply? |
| --- | --- | --- | --- | --- | --- |
| Expiration | Measure | Measure | Measure | Measure | Measure |
| Eviction | Measure | Measure | Measure | Measure | Measure |
| Noeviction OOM | Measure | Measure | Measure | Measure | Measure |
| Volatile no candidates | Measure | Measure | Measure | Measure | Measure |
| DEL/UNLINK | Measure | Measure | Measure | Measure | Measure |

Never paste assumed numbers into reports as real benchmark outputs.

## 13. Choosing policy and capacity by Redis's role

### 13.1. Redis dedicated to reconstructible cache

When all keys can reload from DB and tolerate loss under memory pressure:

- `allkeys-lru` generally fits when recency locality helps.
- `allkeys-lfu` is worth testing for repeatedly accessed hot sets.
- TTL still protects data age per freshness contracts; TTL never promises retention duration.
- Memory headroom and value size caps remain mandatory; **allkeys policies do not guarantee every SET succeeds**.
- Measure hit/miss, `evicted_keys/s`, DB QPS, and API p99 under identical workloads before finalizing policy.

Never pick `allkeys-lfu` merely because it sounds "smarter": fast-shifting hot sets, value sizes, and traffic shapes can reverse real results.

### 13.2. Redis holding both cache and critical state

When one Redis instance stores product caches, sessions, locks, idempotency markers, and queues:

- `allkeys-*` can evict locks/sessions/idempotency keys the business cannot lose.
- `volatile-*` spares non-TTL keys, yet pinned keys can push other SETs into OOM.
- `noeviction` drops no keys, yet rejects memory-growing writes.
- Key prefixes **do not isolate memory budgets or fault domains**.

Consider **splitting Redis deployments/instances by role and durability**. Choose `maxmemory-policy` by what data is expendable, not just to suppress OOM counts.

### 13.3. Budgeting with measured payloads and overhead

An estimate:

~~~text
400,000 entries × 1.2 KiB serialized payload
    = 480,000 KiB
    ≈ 468.75 MiB payload
~~~

**Never set `maxmemory = 469 MiB` from this math**: Redis also stores key bytes, metadata, data-structure encodings, allocator overhead, buffers, and fragmentation. p99 values can dwarf averages.

Use `MEMORY USAGE` on representative key samples, node `INFO memory`, key cardinality, TTL distributions, replica/persistence overhead, and real benchmarks to size RAM. When adding replicas/nodes, measure network and failover costs too.

### 13.4. Long TTLs can worsen eviction churn

With 10 million cold keys:

- Reasonably short TTLs let rarely used keys expire and free RAM.
- 24-hour TTLs keep cold keys around, pushing hot keys into continuous eviction when `maxmemory` is tight.
- Enabling early refresh for all keys burns DB QPS without raising useful hit rates.

**Never optimize `expired_keys/s` in isolation.** Balance API p95/p99, hot-key hits, DB load, freshness, and RAM spend. Set TTLs from freshness constraints and access skew, not simply hoping fewer keys vanish.

## 14. Production runbook for eviction or OOM incidents

### 14.1. Confirm symptoms and blast radius

Collect within the **same time window**:

~~~text
API p95/p99, timeout rate, and 5xx
Cache GET HIT/MISS/ERROR, SET success/failure
Redis expired_keys/s, evicted_keys/s
Redis maxmemory, used_memory, used_memory_rss
Redis error replies and OOM counts if any
DB QPS, query p99, connection pool wait
Redis Cluster memory/errors per node
~~~

Never diagnose solely from "Redis memory 99%". In Cluster mode, one shard can suffer OOM or heavy eviction while other shards still have spare RAM.

### 14.2. Classify root cause before acting

~~~mermaid
flowchart TD
    A[Cache MISS or SET failure] --> B{Redis still connected?}
    B -- No --> N[Network, process, failover]
    B -- Yes --> C{SET gets OOM error?}
    C -- Yes --> O[Policy, TTL coverage, maxmemory, payloads]
    C -- No --> D{evicted_keys/s rising?}
    D -- Yes --> E[Working set, policy, RAM budget]
    D -- No --> F{expired_keys/s rising?}
    F -- Yes --> T[TTL, preload, refresh cadence]
    F -- No --> I[DEL, new keys, schema, topology]
~~~

This diagram shows **hypothesis prioritization**, not proof that every incident has a single cause. Eviction and expiration can occur simultaneously.

### 14.3. Protect the database and users first

1. Cap concurrent source loads, queues, and DB fallback QPS.
2. Enforce single-flight/dedup for hot-key loaders, plus cluster coordination if multiple JVMs miss together.
3. Throttle or pause non-critical prewarm/refresh jobs while source is strained.
4. Apply timeouts, retry budgets, backoff, and circuit breakers within request deadlines.
5. Serve stale **only within business-permitted windows**; permissions/transaction prices may require failing closed or reading authoritative sources.
6. Never run `FLUSHALL`/`FLUSHDB` to "free RAM" in production, as that turns the entire cache into misses and wipes critical keys.

### 14.4. Remediate verified root causes

| Cause | Long-term Action | Proof of Success |
| --- | --- | --- |
| Synchronized TTL expiry | Jitter, staggered preload, budgeted refresh | Smaller DB spikes, spread-out expirations |
| Continuous eviction | Admission, payload sizing, hot-set focus, RAM + headroom if justified | Lower evictions, improved hits and p99 |
| Volatile missing key TTLs | Fix cache key lifecycles or isolate pinned data | Lower OOMs, higher write success |
| Noeviction on pure cache | Consider eviction policy matching cache role | Fewer write failures within intact contracts |
| Container OOMKilled | Measure RSS/buffers, adjust container/node budgets | Restarts stop, latency stabilizes |
| Overly broad invalidation | Refine dependency map, group keys | Smaller miss bursts with unchanged freshness |
| Stale-fill | Atomic generation/revision guards | Zero old-snapshot puts in tests |

Never stop investigating merely because `SET` succeeds again. Verify API p99, error/timeout rates, DB QPS, Redis memory, and stale-read SLOs all recover.

## 15. Test matrix: distinguishing cache errors and preserving data correctness

Redis cache tests must verify more than "two reads call the repository once." Prove **why keys vanished, how writes behave under memory pressure, and how the API reacts on Redis failures**.

| Scenario | Test | Required Outcome |
| --- | --- | --- |
| TTL expired | Short `SET EX`, pass deadline | `GET` nil; not attributed to maxmemory eviction |
| Key with remaining TTL evicted | Test Redis `allkeys-lru` under memory pressure | `GET` nil despite remaining TTL; `evicted_keys` rises |
| Deleted via DEL/UNLINK | Delete unexpired key | Key gone explicitly; not counted as expired/evicted |
| `noeviction` when full | Push SETs to memory budget | SET can fail with OOM; GET on surviving keys still works |
| `volatile-lru` with all non-TTL keys | Fill test Redis with pinned keys | Zero victims → OOM instead of dropping pinned keys |
| Both TTL and eviction rising | Preload while applying memory pressure | Both counter/miss sources separated |
| Cache-aside SET OOM | Redis GET misses, DB returns value, SET fails | Do not report fake populate success; respond/fall back per contract |
| Redis process OOMKilled | Bound staging RAM and apply controlled load | Distinguish timeouts/restarts from Redis OOM replies |
| Synchronized expiration | Many keys sharing TTL | DB source limits/single-flight protect p99 |
| Hot key evicted across many JVMs | Concurrent bursts across instances | Local locks are not mistaken for global coordination |
| Wrong-tenant cache key | Tenant A/B share resource ID | Zero cross-tenant data leakage |
| Revision changes after loader starts | Pause loader, DB commits new revision, invalidates | Guard rejects stale-fill |
| DB replica lag | Load from stale replica after invalidation | Reject populating lower revision than `requiredRevision` |
| Redis L2 deleted while Caffeine L1 persists | Writer commits, JVM B keeps local cache | B invalidates or falls back per freshness contract |
| Redis Cluster one hot shard | Concentrate load on one slot/node | Per-node metrics detect local eviction/OOM |
| OOM recovery | Lower preload or fix policy in test | SET succeeds again, error rate drops, staleness flat |
| Payload size caps | Abnormally large value | App rejects caching or enforces limits without cascading OOM |

### 15.1. Testing stale-fill with barriers instead of random sleeps

Illustrative Java code:

~~~java
CountDownLatch oldSnapshotLoaded = new CountDownLatch(1);
CountDownLatch allowPublish = new CountDownLatch(1);

// Test loader records generation before loading.
long generationAtStart =
    cacheCoordinator.currentGeneration("t17", 42L);

ProductSummary old = repository.loadFromPrimary("t17", 42L);
oldSnapshotLoaded.countDown();

if (!allowPublish.await(5, TimeUnit.SECONDS)) {
    throw new AssertionError("Timed out awaiting writer commit");
}

// After test thread committed and invalidated:
boolean accepted = cacheCoordinator.putIfGenerationMatches(
    "t17", 42L, generationAtStart, old);
~~~

The coordinator thread awaits `oldSnapshotLoaded`, commits a new revision, verifies generation bumped per policy, then calls `allowPublish.countDown()`. Expect `accepted == false` and subsequent requests never seeing stale data past freshness SLOs.

`cacheCoordinator` is an application-defined adapter, not a built-in Redis API. On Redis, `putIfGenerationMatches` must execute **atomic check-and-write** (e.g., a Lua script over keys in the same Redis Cluster hash slot). Tests must perform real commits; Spring tests using auto-rolling-back `@Transactional` often skip `@TransactionalEventListener(AFTER_COMMIT)`.

### 15.2. Testing Spring Cache error handling

When using `RedisCacheManager` and `@Cacheable`:

1. On **normal MISS**, verify method body executes and populates value.
2. On **GET timeout**, verify policy explicitly bypasses/fails closed and never logs timeouts as normal misses.
3. On **PUT OOM**, verify responses honor contract; cache errors are measured rather than silently ignored.
4. On **eviction**, verify subsequent reads reload without causing DB stampedes.
5. On **decode/schema errors**, verify corrupt values are never served and invalidation runs appropriately.

Never assume `@Cacheable` automatically provides distributed locks, retries, or consistency. Behavior depends on the provider, Spring Cache `ErrorHandler`, and custom adapters.

### 15.3. Performance evaluation measurements

Run identical workloads across configs:

| Config | What to Compare |
| --- | --- |
| A | Test Redis below `maxmemory`, reasonable TTLs |
| B | Redis `allkeys-lru` with working set exceeding RAM |
| C | Redis `volatile-lru` with many non-TTL keys |
| D | Redis `noeviction` under memory pressure |
| E | Tuned policy + admission/single-flight |

Collect **API p50/p95/p99, Redis GET/SET latency and error rates, `expired_keys/s`, `evicted_keys/s`, Redis memory/RSS, DB QPS, retry/fallback rates, and stale reads**. If p99 improves yet Redis drops sessions/idempotency keys via eviction, the design has failed.

## 16. Comprehensive Lab: Diagnosing Three Redis Incidents

### Context

A Spring Boot service uses Redis as a shared cache for:

~~~text
Product(id, tenantId, name, revision)
GET   /products/{id}/summary
PATCH /products/{id}/name
~~~

Cache key:

~~~text
shop:product-summary:v2:tenant=t17:id=42
~~~

DB is the authoritative source. Product cache TTL is two minutes (illustrative only). A worker preloads hot keys into Redis and multiple JVMs serve traffic.

### Task 1 — Identify root causes

Consider three hypothetical metric snapshots:

| Observation | Incident A | Incident B | Incident C |
| --- | --- | --- | --- |
| `expired_keys/s` | Spikes at 12:00 | Little change | Little change |
| `evicted_keys/s` | Near 0 | Climbs steadily | Near 0 |
| Redis `SET` OOM | No | Rare/no | Rises sharply |
| Policy | `allkeys-lru` | `allkeys-lru` | `volatile-lru` |
| Keys with TTL | Most have TTL | Many keys with long remaining TTL | Mostly non-TTL keys |
| DB QPS | Brief spike | Sustained high | Rises as populates fail |

Conclude which of A, B, C best matches **expiration burst, eviction churn, or OOM from lacking victims**; list extra evidence to check before confirming.

### Task 2 — Design remediations

1. For A, propose TTL jitter, staggered preloading, and bounded refreshes/loaders.
2. For B, propose measuring hot set, `MEMORY USAGE`, key cardinality, eviction policy, and capacity.
3. For C, identify which keys are genuinely cache to give proper TTLs; separate pinned state and switch policy **only if Redis's role permits**.
4. Implement cache-aside GET separating `HIT`, `MISS`, and `ERROR`; bound DB fallbacks.
5. Implement PUT treating Redis `OOM` as **cache write failure** when Redis is purely an optimization, never returning fake success for mandatory dependencies.
6. Guard against stale fills if a reader loads rev10 while a writer commits rev11 and evicts.
7. Emit `cache_get_total{outcome}`, `cache_put_total{outcome}`, source QPS, Redis eviction/expiration, and freshness metrics.
8. Run fault injection strictly on test Redis, never changing `CONFIG SET` on shared production.

### Task 3 — Write results report

Report must include:

- Data flow diagram DB → Redis, plus Caffeine L1 if used.
- Differences between TTL expiration, memory eviction, explicit DEL/UNLINK, and Redis OOM.
- Chosen `maxmemory-policy` and justification of **which data is expendable**.
- API p95/p99, timeouts, DB QPS, Redis `used_memory`/RSS, expired/evicted key rates, and write errors.
- Version/invalidation test results, not just hit rates.
- Rollback plan and alerts for rising `SET OOM` or `evicted_keys/s`.

### Self-Check Questions

- Can a single Redis `GET` returning `nil` tell whether the key expired, evicted, or was DELeted?
- Can a key with 30 minutes of TTL remaining be evicted by `allkeys-lru`?
- How do `TTL = -1` and `TTL = -2` differ?
- Does Redis need the application to send DEL for keys to expire?
- Does `noeviction` stop keys from expiring by TTL or being explicitly deleted?
- Why can `volatile-lru` return OOM despite having "lru" in its name?
- Does `allkeys-lfu` guarantee hot keys are never evicted?
- Does `maxmemory` equal `used_memory_rss` or the container hard limit?
- Why are Redis `-OOM` and container `OOMKilled` two distinct incident classes?
- For pure cache, if DB returned a value yet Redis PUT hits OOM, must the request return 500?
- When Redis stores idempotency keys, may OOM errors be ignored to report transaction success?
- Does `UNLINK` mean memory RSS drops instantaneously?
- Why can lengthening TTL make eviction churn worse?
- Why must `evicted_keys` never be used to measure writer-triggered invalidations?
- Does single-flight blocking duplicate loads also stop an old loader writing after eviction?
- Which metrics separate a TTL burst from a working set exceeding RAM?
- Why shouldn't expendable cache share a single `allkeys-lru` Redis with locks/sessions/idempotency keys?
- How do you prove tuning `maxmemory`/policy reduced p99, DB QPS, and OOM **without breaking freshness**?

**Conclusion:** In **Redis for Caching**, **expiration** is a key reaching TTL, **eviction** is Redis dropping keys under memory pressure per policy, **DEL/UNLINK** is explicit deletion, and **Redis OOM** is rejecting memory-growing commands when room cannot or may not be freed. All can produce cache misses or write failures, yet require **different remedies**. Measure `expired_keys`, `evicted_keys`, `maxmemory`, used memory/RSS, cache GET/SET errors, API p95/p99, and DB QPS; design TTLs, policies, admission, fallbacks, and version guards around freshness contracts. Only then does **DATA_CACHING** cut latency and source load while safeguarding correctness, freshness, and capacity.
