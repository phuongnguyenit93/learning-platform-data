# Memory Management with maxmemory and Eviction Policies

> **Chapter:** Redis for Caching  
> **Module:** DATA_CACHING

A Spring Boot service uses **Redis as a shared cache** across multiple instances. Initially Redis hit rate hits 96%, read latency drops, and the database runs lighter. After a promotion campaign, cache key count grows rapidly. Redis memory nears its limit, `evicted_keys` climbs, hot keys get reloaded repeatedly, and the database begins overloading. The operations team raises TTL from 5 minutes to 30 minutes hoping to boost hit rate; instead, memory pressure worsens. Another team sets `maxmemory-policy noeviction` to "keep the cache stable" and soon hits cache write errors when full.

The root cause lies in three easily conflated concepts:

- **`maxmemory`:** the memory threshold where Redis decides to handle capacity pressure according to its configured policy.
- **Eviction:** Redis choosing to remove certain keys to free space when memory is under pressure.
- **Expiration/TTL:** a key reaches its logical lifetime limit and should no longer be used, even when plenty of RAM remains.

Picking the right eviction policy is not merely "prefer hot keys". It must fit **access patterns, data lifetimes, what data is expendable, RAM budgets, source reload costs, and consistency needs**. Losing a cache key should simply cause a cache miss and reload; if the application cannot tolerate losing keys to eviction, re-evaluate using Redis cache and keyspace boundaries.

This lesson belongs to the **DATA_CACHING** module: designing caches to reduce latency and source load while controlling correctness, freshness, and capacity; practicing cache keys, TTLs, eviction, invalidation, stampede prevention, distributed caching, Caffeine + Redis + Spring Cache, and operational measurement.

## 1. Learning Objectives

After this lesson, you can:

1. Explain how `maxmemory` and `maxmemory-policy` affect caches as Redis nears capacity.
2. Distinguish **eviction**, **TTL expiration**, **invalidation**, and **write errors under noeviction**.
3. Compare **noeviction, allkeys-lru, allkeys-lfu, allkeys-random, volatile-lru, volatile-lfu, volatile-random, volatile-ttl**.
4. Select policies based on **hot-key distributions, recency, frequency, TTLs, data reconstructibility, and sensitivity**.
5. Build a **memory budget** covering the Redis dataset, metadata, overhead, fragmentation, replication/AOF buffers, fork/COW, and container memory limits.
6. Inspect Redis via `CONFIG GET`, `INFO memory`, `INFO stats`, `MEMORY USAGE`, `TTL/PTTL`, and interpret metrics accurately.
7. Implement Spring Cache/`RedisCacheManager` with TTLs, key prefixes, and fallbacks without treating the cache as a source of truth.
8. Design tests and incident runbooks for rising evictions, database load spikes, or Redis OOM errors.

## 2. Redis decision flow under memory pressure

~~~mermaid
flowchart TD
    A[App executes operation needing extra memory] --> B{Redis exceeds maxmemory per accounting?}
    B -->|No| C[Execute per command semantics]
    B -->|Yes| D{maxmemory-policy?}
    D -->|noeviction| E[Do not proactively evict keys; write command may be rejected]
    D -->|allkeys-*| F[Pick victim from entire keyspace per policy]
    D -->|volatile-*| G[Pick victim from keys with TTL]
    F --> H{Reclaimed enough memory?}
    G --> H
    H -->|Yes| C
    H -->|No| E
~~~

This diagram is a **conceptual model**, not an exact simulation of every Redis command or memory check point across all versions. Eviction triggers when Redis needs to reclaim memory, not as a background guarantee keeping resident bytes below `maxmemory` at every millisecond.

Key points:

- Redis does not ask the database which key is "business-critical". Policies inspect only metadata Redis manages: **TTL, recency, frequency, or random choice**.
- `maxmemory` does not enforce a cap **covering all OS memory and transient allocations**.
- When no eligible keys remain or enough memory cannot be freed, writes needing memory can be rejected.
- Eviction is an **acceptable cache-miss scenario by design**, yet can stress the source if occurring en masse.

## 3. Understanding maxmemory accurately

In Redis, `maxmemory` sets the target memory threshold for eviction:

~~~conf
# Example for a Redis cache node, not a default sizing rule.
maxmemory 5gb
maxmemory-policy allkeys-lfu
~~~

When Redis exceeds the threshold per eviction accounting, it applies `maxmemory-policy` to try freeing space. **Never interpret `maxmemory 5gb` as guaranteeing the OS sees the Redis process using at most 5 GiB RSS.**

### Different limit layers

| Limit/Quantity | Who manages it? | Key meaning |
| --- | --- | --- |
| `maxmemory` | Redis | Threshold triggering memory-pressure handling per eviction policy |
| `used_memory` | Redis accounting | Memory tracked by Redis via allocator for data and tracked overhead |
| `used_memory_rss` | OS/Redis observed | Process resident memory, including allocator/fragmentation effects |
| Container memory limit | cgroup/container runtime | Exceeding this can trigger an OOM kill of the process |
| VM/host memory | Operating system | Shared across Redis, OS, sidecars, and other processes |
| Database/storage capacity | Data source | Does not change merely by enlarging cache RAM |

In some Redis configs, `maxmemory 0` means no explicit eviction limit is configured. **Never take that as proof Redis can grow RAM infinitely**: it remains bounded by machine/container limits and allocators.

### Checking running configuration

~~~redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
INFO memory
~~~

In managed Redis services, some parameters may restrict editing; use provider parameter groups/consoles. `CONFIG GET` shows effective config if authorized, not necessarily change history or persistence state.

## 4. Complete table of common eviction policies

| Policy | Evictable key set | Key selection | Best fit when |
| --- | --- | --- | --- |
| `noeviction` | No proactive eviction on maxmemory | Rejects certain writes when out of space | Eviction loss forbidden; app handles write errors and manages capacity proactively |
| `allkeys-lru` | All keys | Approximate **least recently used** | Recency predicts next reads well |
| `allkeys-lfu` | All keys | Approximate **least frequently used**, with decay | Stable hot set or heavily skewed access |
| `allkeys-random` | All keys | Random selection | Uniform workload or simple low-overhead baseline |
| `volatile-lru` | Keys with TTL only | Relative LRU among eligible keys | Intentionally sparing non-TTL keys from eviction |
| `volatile-lfu` | Keys with TTL only | Relative LFU among eligible keys | Hotness meaningful across expiring keys |
| `volatile-random` | Keys with TTL only | Random among keys with TTL | Little need to optimize locality in TTL set |
| `volatile-ttl` | Keys with TTL only | Prefers keys closest to TTL expiry | Willing to sacrifice soon-to-expire entries when TTL semantics align |

**`allkeys-*` does not require keys to have a TTL.** The name `allkeys` means candidates include keys without expiration. Conversely, `volatile-*` inspects only keys **carrying an expiration**, regardless of key names or whether the app labels them "cache".

### A practical rule

If Redis **serves solely as a reconstructible cache** and most keys carry no immutability requirements, `allkeys-lfu` or `allkeys-lru` are sensible candidates to test. Still, **no single policy wins every workload**: hot-set churn, access distributions, source load cost, and TTLs can reverse conclusions.

## 5. allkeys vs. volatile: the biggest trap

Suppose Redis holds:

~~~text
user-session:1           (no TTL)
product:42               (TTL 300 seconds)
product:43               (TTL 300 seconds)
config:feature-flags     (no TTL)
~~~

Under `volatile-lru` or `volatile-lfu`, **only `product:42` and `product:43` are eligible**. Redis does not know whether `user-session:1` is cache or critical data. It checks only whether a key has an expiration set.

### What happens when no keys with TTL remain?

~~~text
Total memory exceeded maxmemory.
All keys with TTL have been evicted or none exist.
Remaining keys all lack TTLs.

volatile-* finds zero eligible victims
-> behaves like noeviction for writes requiring more RAM.
~~~

Thus choosing `volatile-lru` to "protect config and sessions" **does not guarantee Redis can keep accepting writes when full**. Growth in non-TTL data shrinks the memory left for cache.

### Data that must survive should not coexist with expendable cache

If one group of keys holds state that cannot vanish while another is reconstructible cache, it is usually far better to **separate Redis instances/deployments and budgets** or pick an appropriate durable store. Never rely on `volatile-*` alone to guard **data durability/business correctness**.

## 6. noeviction: why it is not "risk-free"

`noeviction` does not proactively remove keys at `maxmemory`. When Redis needs extra RAM, certain write commands return errors like:

~~~text
OOM command not allowed when used memory > 'maxmemory'.
~~~

Exact wording varies by version and command, yet it means Redis cannot accept an operation requiring additional memory under the current policy.

### Risk when using noeviction for caches

~~~text
Application reads DB successfully.
Application SETs Redis to cache it.
Redis returns OOM/rejected write.
Application ignores error assuming cache is populated.
Next request still MISSes -> reads DB again.
~~~

If the app mishandles cache write errors, full memory can drive repeated source loads and retries. In cache-aside, the app can **serve the freshly fetched DB value for the current request** despite cache-populate failure, while bounding subsequent misses so the DB does not overload.

### When can noeviction make sense?

- Workloads forbid Redis from dropping keys automatically, and the **application explicitly handles write errors** when full.
- Quotas and early alerts trigger proactive capacity scaling or data cleanup.
- Redis holds non-reconstructible state governed by separate storage policies rather than pure expendable cache.

**`noeviction` does not turn Redis into a durable database.** Persistence, replication, backups, failovers, and integrity still require evaluation per contract. "Not evicted" is completely different from "cannot lose data".

## 7. LRU: prioritizing recent reads

**Least Recently Used (LRU)** works on the idea:

~~~text
Key A was just read repeatedly.
Key B was read 3 minutes ago.
Key C has not been read for 30 minutes.

When short on RAM, prefer evicting C over A.
~~~

Redis implements an **approximate sampling-based LRU**, rather than maintaining an exact global LRU list across all keys in typical configurations. Sampling lowers management overhead compared to an exact global structure.

### When LRU helps

- The working set shifts by **recent activity**: today's news, recently opened categories, early pages of active listings.
- Recently read keys are likely to be read again soon.
- Older, rarely accessed data is cheap enough to reload.

### When LRU can be suboptimal

A batch job scanning millions of keys once marks many keys as "recently read" even though they are not a long-term hot set. Scan-style access can push steady hot keys out of cache under tight capacity.

LRU is also blind to **source load cost**: evicting an expensive rare report forces long recomputation on the next request while retaining a cheap recently read entry solely due to recency.

## 8. LFU: prioritizing frequent access

**Least Frequently Used (LFU)** aims to retain heavily accessed keys, avoiding one-time scans making cold keys look "fresh".

~~~text
product:42     -> read many times in recent windows
product:43     -> read once
report:rare    -> rarely read

When short on RAM, LFU tends to keep product:42.
~~~

Redis maintains an **approximate frequency counter** with tunable sensitivity and time decay rather than an unbounded exact counter since server boot.

### Things to watch

- **Decay** ensures keys that used to be hot but went cold gradually lose priority.
- A newly trending key today needs time/traffic to build frequency; LFU cannot predict the future.
- Sampling means eviction order is not strictly "lowest absolute read count".
- Monitor **keyspace churn**, batch scans, and seasonality; LFU does not beat LRU everywhere.
- LFU also does not directly measure **source recomputation time** or tenant priority.

Redis exposes LFU tuning parameters like `lfu-log-factor` and `lfu-decay-time` in supporting versions/configs. Tune them only after measuring real workloads; parameter tweaks cannot fix badly designed keys, oversized payloads, or broken TTLs.

## 9. When to use Random and volatile-ttl?

### `allkeys-random` / `volatile-random`

Selects victims pseudo-randomly without tracking recency/frequency:

- Acceptable when keys have fairly uniform read frequencies/costs or as an experimental baseline.
- Performs worse than locality-aware policies under skewed traffic, because very hot keys can be evicted.
- `volatile-random` considers only keys with TTLs; non-TTL keys stay protected yet can shrink the eligible pool.

### `volatile-ttl`

Prefers keys with the **nearest expiration** among keys carrying TTLs:

~~~text
key A: 5 seconds TTL left
key B: 60 seconds TTL left
key C: 10 minutes TTL left

When forced to evict, A is a natural candidate before C.
~~~

However, TTL reflects **remaining policy validity**, not access frequency or reload cost. A scorching-hot key with 5 seconds left can be evicted ahead of a cold key with 10 minutes left, causing premature misses before natural TTL expiry.

**Never assume "`volatile-ttl` is always optimal" just because Redis caches use TTLs heavily.** It fits only when remaining lifetime aligns with retention value and enough TTL keys exist for eviction to operate.

## 10. Expiration differs from eviction and invalidation

| Phenomenon | Cause | `evicted_keys`? | What do readers see? |
| --- | --- | --- | --- |
| **Expiration** | TTL elapsed | Not the eviction counter | Key invalid, GET misses |
| **Eviction** | Memory pressure + policy | Typically increments eviction counter | Key dropped even with TTL left |
| **Invalidation** | App/event deletes or switches generation | Not counted as maxmemory eviction | Miss or reads new namespace/version |
| **Key never populated** | Never loaded or cold start | No | Miss |
| **Redis network error** | Connection/timeout | Not necessarily | Cache error; must not be treated as ABSENT |

Redis expires keys on access (*passive expiration*) and via background sweeps (*active expiration*). Never treat TTL as a promise that Redis frees all memory **at the exact millisecond of expiry**. On the read path, an expired key must never be served as valid simply because memory hasn't been returned to the OS yet.

### An entry can be evicted before its TTL

~~~text
T=00s  SET product:42 EX 300
T=20s  Redis nears maxmemory; policy picks product:42 for eviction
T=21s  GET product:42 -> MISS, despite original 300s TTL.
~~~

Applications **must never rely on cache keys surviving their full TTL** for business correctness. TTL caps entry age; eviction can remove entries sooner. If an operation needs state guaranteed not to vanish for 5 minutes, never use a cache TTL as a persistence promise.

## 11. Plan a RAM budget before choosing a policy

Suppose a node/container allocates an **8 GiB memory limit** for Redis and related overhead. You consider setting:

~~~text
Container memory limit           = 8 GiB
Redis maxmemory                  = 5 GiB
Initial remaining headroom       = 3 GiB
~~~

**These are illustrative numbers**, not a universal 5/8 ratio for all systems. The remaining 3 GiB headroom must cover:

- Allocator fragmentation and differences between Redis allocated memory and OS RSS.
- Client input/output buffers, connection buffers, and operational structures.
- Replication backlogs and buffers if replicas exist.
- AOF/persistence buffers if enabled.
- Fork/copy-on-write during persistence snapshots, depending on write workload.
- Memory for the OS, TLS/sidecars, monitoring, and co-located processes sharing the limit.
- Transient allocations during large commands, Lua/functions, serialization, or batches.

When Redis stays under `maxmemory` yet RSS climbs too high, **cgroup OOM kills can still happen**. `maxmemory` is not an absolute wall covering every memory consumer.

### Preliminary planning formula

\[
\mathrm{MemoryBudget}
\geq \mathrm{EvictableDataset}
+ \mathrm{RedisOverhead}
+ \mathrm{RSS/FragmentationHeadroom}
+ \mathrm{Replication/PersistenceHeadroom}
+ \mathrm{TransientHeadroom}
\]

Never copy a fixed percentage from a blog post across environments. Measure `used_memory`, `used_memory_rss`, `mem_not_counted_for_evict`, write/replication load, and peak RSS under production-like conditions.

## 12. Reading INFO memory without misinterpreting numbers

Commands:

~~~redis
INFO memory
MEMORY STATS
~~~

Common fields:

| Field/Signal | How to Interpret | Pitfalls to Avoid |
| --- | --- | --- |
| `used_memory` | Memory tracked by Redis allocator for data and structures | Does not equal OS RSS |
| `used_memory_human` | Human-formatted `used_memory` | Not an independent metric |
| `used_memory_peak` | Peak allocated memory observed by server | Not peak RSS |
| `used_memory_rss` | Resident process memory per OS | Can exceed `used_memory` due to fragmentation/overhead |
| `maxmemory` | Configured threshold for eviction logic | Not a hard cgroup limit |
| `maxmemory_policy` | Active eviction policy | Does not show whether keys actually have TTLs |
| `mem_fragmentation_ratio` | Hint at RSS vs. allocated memory relationship | Do not interpret in isolation; inspect full INFO memory |
| `mem_not_counted_for_evict` | Certain replication/AOF buffers excluded from eviction accounting, where supported | Never assume they consume zero physical RAM |
| `allocator_*` or memory overhead breakdown | Allocated memory breakdown per Redis version | Field names and definitions vary across versions |

In many Redis configurations, eviction excludes certain **replication/AOF buffers** to avoid feedback loops: eviction generates replication/AOF writes, writes enlarge buffers, which would trigger further eviction. Hence an operational **estimate**:

\[
\mathrm{MemoryConsideredForEviction}
\approx \mathrm{used\_memory}-\mathrm{mem\_not\_counted\_for\_evict}
\]

This is an operational interpretation, **not an exact contract across all versions or command paths**. Meanwhile, `mem_not_counted_for_evict` still uses physical RAM and needs headroom.

### High RSS does not always mean a cache leak

If Redis freed many keys yet `used_memory_rss` remains high, the allocator may be retaining pages or experiencing fragmentation. Near a cgroup limit, that remains an operational risk even when the logical evictable dataset is small. Watch **trends** and allocator/OS stats before concluding a memory leak.

### OOM kill differs from noeviction errors

- **Redis returns OOM to writes:** server keeps running; certain operations are rejected per policy/capacity.
- **Container OOM kill:** kernel/container runtime terminates the process for exceeding real memory limits.

These two incidents leave different traces and require different responses. Never look only for Redis OOM replies to conclude a node isn't facing cgroup OOM.

## 13. Estimating single-key size with MEMORY USAGE

Measure a representative key:

~~~redis
SET product:v2:tenant:acme:id:42 \
  '{"id":42,"name":"Keyboard","price":149000}' EX 300

MEMORY USAGE product:v2:tenant:acme:id:42
PTTL product:v2:tenant:acme:id:42
~~~

The `\\` line breaks only format the multi-line command; in real Redis CLI, `SET` fits on one line. `MEMORY USAGE` returns Redis's byte estimate for key/value and encoding overhead. For large collections, sampling affects the number; sample diverse types and sizes rather than only the smallest key.

### Why can a 1 KiB payload consume more than 1 KiB?

- Redis object/key metadata and allocator overhead.
- **Key string** length; long tenant/schema/filter prefixes cost bytes.
- Encodings/hashtables/skiplists/intsets/listpacks of different data structures.
- TTL metadata and expiration structures when expiring.
- Fragmentation and buffers not directly attributed per key.

Never size Redis via `N × JSON size` alone. With 1 million keys of 1 KiB values, tens or hundreds of bytes of key strings and metadata add substantial overhead. Measure **average/p95/p99 key size**, value-size histograms, and per-group cardinality.

### Overly long keys and high cardinality

~~~text
product:v2:tenant:acme:id:42         -> short key, reused heavily.
search:v2:tenant:acme:q:<random-id>  -> unique key per request.
~~~

Millions of single-use keys consume RAM and force eviction to churn continuously. Before raising `maxmemory`, check whether keys can be normalized, un-reusable queries excluded from caching, per-tenant admission capped, or payloads trimmed.

## 14. LRU/LFU are approximate: maxmemory-samples

Redis normally picks eviction victims by **sampling a candidate set**; for LRU/LFU, approximation quality depends on sample size and workload. Relevant setting:

~~~redis
CONFIG GET maxmemory-samples
~~~

In supporting versions, you might configure:

~~~conf
maxmemory-samples 10
~~~

**10 is not optimal for every cluster.** Larger samples improve victim selection quality yet add CPU work per eviction check. When no eviction occurs or plenty of RAM remains, tuning this is rarely a top priority.

### Why sample size cannot fix every problem

If cache keys use random request IDs where 99% are read once, no LRU/LFU tuning creates hits. If values are massive, a few entries consume most RAM. If Redis holds non-TTL keys under `volatile-lru`, the algorithm may **lack enough candidates**. Those require fixing **keys, admission, capacity, or cache isolation**, not raising `maxmemory-samples`.

### Deliberate LFU tuning

Settings like `lfu-log-factor` and `lfu-decay-time` tune how Redis records and decays key hotness in supporting versions. If hot sets shift rapidly across campaigns, decay speed matters; if hot sets are steady, other values fit better. Still, **measure hit/miss and origin load** repeatably before tweaking defaults.

## 15. redis.conf, CONFIG SET, and effective scope

A configuration for a dedicated cache Redis:

~~~conf
# Illustrative values for an environment with adequate memory headroom.
maxmemory 5gb
maxmemory-policy allkeys-lfu
maxmemory-samples 10
~~~

Inspect runtime config:

~~~redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
CONFIG GET maxmemory-samples
~~~

In authorized lab environments, Redis allows runtime changes:

~~~redis
CONFIG SET maxmemory 5368709120
CONFIG SET maxmemory-policy allkeys-lfu
~~~

**Caution:**

1. `CONFIG SET` changes live config **immediately** if permitted; it can trigger immediate eviction if current memory already exceeds the new target.
2. Depending on deployment, runtime edits may **not persist across restarts**. Manage durable configuration via files/config management/platform parameter groups.
3. `CONFIG REWRITE` is not always supported or permitted on managed Redis; never rely on it as mandatory.
4. In Redis Cluster, nodes have **individual memory limits**; changing one node does not configure the whole cluster.
5. Before switching to `allkeys-*`, verify **every key type** in that instance is genuinely expendable under eviction.

**Never alter production `maxmemory-policy` "just to see what happens".** Test in isolated environments or authorized canaries with rollback plans and source-impact monitoring.

## 16. Mini-lab: seeing the difference between TTL and eviction

On a **dedicated test Redis**:

~~~redis
# Before changing config, verify endpoint belongs to test environment.
CONFIG GET maxmemory
CONFIG GET maxmemory-policy

# Assume test node has suitable RAM and holds no critical data.
CONFIG SET maxmemory-policy allkeys-lru
CONFIG SET maxmemory 10485760

SET demo:product:42 '{"id":42}' EX 300
SET demo:config:static 'small-value'

TTL demo:product:42
TTL demo:config:static

INFO memory
INFO stats
~~~

`TTL` typically returns:

- Remaining seconds if the key has an expiration.
- `-1` if the key **exists without expiration**.
- `-2` if the key **does not exist**.

`PTTL` works identically in milliseconds. When `allkeys-lru` evicts, **both `demo:product:42` and `demo:config:static` can be picked**, since both sit in the `allkeys` pool. Under `volatile-lru`, only the expiring key is eligible.

### Generating memory pressure in tests

Write a test harness inserting bounded-payload test keys in batches until memory nears `maxmemory`, then observe `evicted_keys` and surviving keys. **Never run `FLUSHALL`, `FLUSHDB`, or memory-exhausting loads on production Redis**. These commands merely illustrate inspection/config operations, not tasks to run blindly.

### What not to conclude from one small run

Because LRU/LFU sample candidates, a five-key micro-test cannot identify the best policy. Test with realistic **hotness distributions**, payload sizes, TTLs, and write rates across repeated runs, comparing stable ranges.

## 17. Spring Cache: RedisCacheManager governs TTL, not all Redis RAM

In Spring Boot, `@Cacheable` uses the cache abstraction and `RedisCacheManager` controls key/value layout and entry TTLs. However, **`maxmemory` and eviction policies are Redis server settings**, not attributes on `@Cacheable`.

Example:

~~~java
import java.time.Duration;
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
class ProductCacheConfig {

    @Bean
    RedisCacheManager redisCacheManager(RedisConnectionFactory factory) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .computePrefixWith(name -> "app:v2:" + name + "::")
                .disableCachingNullValues()
                .entryTtl(Duration.ofMinutes(5));

        RedisCacheConfiguration productDetails =
            defaults.entryTtl(Duration.ofMinutes(5));

        RedisCacheConfiguration categoryPages =
            defaults.entryTtl(Duration.ofSeconds(60));

        return RedisCacheManager.builder(factory)
            .cacheDefaults(defaults)
            .withInitialCacheConfigurations(Map.of(
                "productDetails", productDetails,
                "categoryPages", categoryPages))
            .build();
    }
}
~~~

This uses typical Spring Data Redis APIs; verify dependencies, cache serialization, and transaction/version policies in real apps. `computePrefixWith` does not guarantee tenant isolation if keys omit tenant or values depend on permissions.

### Two distinct configuration layers

| Spring / Application | Redis Server |
| --- | --- |
| `@Cacheable("productDetails")` picks cache group | `maxmemory` caps Redis capacity per policy |
| `RedisCacheManager` sets entry TTL | `maxmemory-policy` picks keys to evict under memory pressure |
| Key/value prefix/version/serializer | Redis memory accounting, eviction/expiration, and allocator |
| Miss handling, loaders, permissions, negative results | Keys can still be removed before TTL expires |

**Spring Cache does not guarantee keys survive until TTL expiry.** A cache hit can turn into a miss due to premature eviction; loaders must always have a reliable source reload path.

### Nulls and negative caching

`disableCachingNullValues()` neither turns `Optional.empty` into an exception nor replaces distinguishing FOUND/ABSENT/EMPTY/ERROR at the business layer. To cache "not found" briefly, use an explicit result type/sentinel with its own TTL; never cache timeouts as fake ABSENT results.

## 18. Redis in Caffeine L1 + Redis L2 architectures

~~~mermaid
flowchart LR
    R[Request] --> A[Caffeine L1 in JVM]
    A -->|MISS| B[(Redis L2)]
    B -->|MISS via TTL/eviction/invalidation| C[(Database/API)]
    C --> B
    B --> A
~~~

When Redis L2 faces memory pressure, **L2 hit rate drops**, yet requests hitting Caffeine L1 may temporarily hide the problem. Once L1 TTLs expire or new instances deploy, requests fall through to Redis, miss, and surge onto the database.

### Why enlarging Caffeine L1 isn't always the answer

- Each JVM keeps its own copy, increasing total heap and GC across instances.
- L1 hits can mask **excessive Redis L2 eviction** until a cold start or failover.
- Multi-instance L1 needs post-commit invalidation; Redis DEL does not clear other JVMs' RAM.
- Promoting L2 → L1 can **reset TTL and serve over-aged snapshots** unless source `hardDeadline` is preserved.

In multi-tier setups, track **L1 hit rate**, **conditional L2 hit rate on L1 misses**, and **origin load** separately. Never look solely at cluster-wide Redis hit rates while ignoring L1-served traffic.

## 19. Eviction can trigger cache stampedes

Suppose `product:42` is a hot key receiving 2,000 reads/sec. Redis evicts it under `maxmemory` despite 4 minutes of TTL remaining; simultaneously several Caffeine L1 instances also expire.

~~~text
T0  Redis evicts product:42.
T1  40 JVMs hit L1 MISS on product:42 together.
T2  All 40 JVMs hit Redis L2 MISS.
T3  40 loaders query DB for product:42 simultaneously.
T4  DB overloads, times out, requests retry.
~~~

**Eviction creates misses outside TTL schedules**, so TTL jitter **cannot prevent this scenario**. Combined defenses are required:

- **Per-key local single-flight in each JVM** so one pod does not launch hundreds of duplicate loaders.
- **Cluster/service-wide concurrent source load limits** so dozens of pods don't overwhelm the DB together.
- **Shared Redis L2**: once one loader refills it, others can re-check if supported.
- **Retry budgets, backoff, circuit breakers** for source errors.
- **Selective warm-up** after Redis restarts/failovers rather than reloading the entire keyspace.
- Track eviction rates over time and relieve capacity pressure if miss waves recur.

Distributed locks do not make data accurate or replace version/fencing. If a slow old loader finishes after commit/invalidation, it can still write stale data even after holding a lock.

## 20. Redis Cluster, replicas, and per-node memory budgets

In Redis Cluster, the keyspace splits across **hash slots** on primary shards. Each Redis node tracks memory accounting and `maxmemory` individually; never assume:

~~~text
Cluster has 3 primary shards, each maxmemory 5 GiB
=> all keys flexibly share 15 GiB like one unified pool.
~~~

In reality, a hash slot/shard can suffer **skew**: shard A holds more keys or bigger values than B/C, causing A to evict while B has spare room. Data on A does not migrate automatically to B just because B is free.

### Replicas also need RAM

If each primary has one replica, the dataset is mirrored on replicas. Physical capacity must budget primary + replica, replication buffers, failovers, and persistence if enabled. Never multiply primary count × `maxmemory` as the total cluster RAM cost.

### During failover

- A promoted replica may have slightly different memory headroom and keyspace state during transition.
- Recent writes/TTL/eviction states can be affected by asynchronous replication/failover semantics.
- After failover, application reconnects, hit/miss rates, and source load can fluctuate.
- Inspect effective policies/limits across all nodes rather than checking just one node.

**Redis replication does not automatically give strong read-your-writes across replicas.** When immediate post-commit visibility is mandatory, use appropriate source/version barriers; a key present on a replica does not prove it is the latest version.

## 21. Source load cost matters just as much as hit rate

When picking policies, ask not only "how many hits?" but also "how much does a miss cost?"

Consider two key classes:

| Class | Read pattern | Retention value |
| --- | --- | --- |
| Product detail | 5,000 reads/s, 10 ms per DB load | Cuts massive query volume |
| Monthly report | 1 read/hour, 2 minutes to compute | Rare reads, yet each miss is hugely expensive |

LRU/LFU mainly track recency/frequency and **do not know the report is far costlier to recompute**. Policy selection may require **partitioning cache groups**, admission rules, proactive refreshes, and tailored TTLs — or placing critical reports in a separate Redis instance/tier to guarantee capacity.

### Source-load model

Let:

- `Q` = application read QPS.
- `h_1` = overall L1 hit rate.
- `h_2` = L2 hit rate on L1 misses.

In a simplified one-load-per-miss model ignoring retries/single-flight:

\[
Q_{\mathrm{origin}} = Q(1-h_1)(1-h_2)
\]

With `Q=2,000/s` and `h_1=80\%`:

| Conditional L2 hit | Origin loads/s | Implication |
| ---: | ---: | --- |
| 95% | 20 | Redis retains useful working set |
| 80% | 80 | Origin load 4× higher than row 1 |
| 50% | 200 | Origin load 10× higher |

**Small hit-rate drops matter enormously** at high QPS or costly misses. Real origin load also depends on coalesced followers, retries, batching, source routing, and errors.

### Factoring CPU/GC into the equation

Large Redis memory cuts DB QPS yet increases RAM spend; Redis L2 hits incur network/deserialization; Caffeine L1 hits cut allocations yet increase retained heap and GC. Evaluate **p95/p99 latency + origin QPS + Redis memory/CPU + JVM heap/GC + network cost + freshness** together.

## 22. Choosing policies by actual access distributions

A decision matrix:

| Workload profile | Policy to test | Why | Risks to test |
| --- | --- | --- | --- |
| Pure reconstructible cache, stable frequency hot set | `allkeys-lfu` | Keeps heavily read keys | Newly hot keys need traffic to build scores |
| Hot set shifts fast by recency | `allkeys-lru` | Favors recent reads | Batch scans can flush stable hot keys |
| Near-uniform keys with weak locality | `allkeys-random` | Simple baseline | Can randomly evict useful keys |
| Non-TTL keys must be spared for explicit design reasons | `volatile-lru`/`volatile-lfu` | Evicts TTL keys only | Running out of TTL keys/headroom triggers write errors |
| Remaining TTL is a valid sacrifice signal | `volatile-ttl` | Evicts nearly expired keys | Very hot keys near expiry still get evicted |
| Zero auto-eviction allowed, app handles write errors | `noeviction` | No automatic key drops | OOM/rejected writes when memory fills |

**This is a testing starting point, not an absolute ranking.**

### Policy selection flow

~~~mermaid
flowchart TD
    A[Are all keys in Redis keyspace reconstructible?] -->|No| B[Separate durable data from cache if possible]
    A -->|Yes| C{Significant locality?}
    B --> D{Must non-TTL keys be protected?}
    D -->|Yes and inseparable| E[Test volatile-* and test when TTL keys run out]
    D -->|No| C
    C -->|Frequency / steady hot set| F[Benchmark allkeys-lfu]
    C -->|Recency / shifting hot set| G[Benchmark allkeys-lru]
    C -->|Near-uniform| H[Benchmark allkeys-random as baseline]
    F --> I[Measure hits, origin QPS, memory, p99, staleness]
    G --> I
    H --> I
    E --> I
~~~

If data **cannot be reconstructed** or requires durable semantics, evaluate Redis storage, persistence, and failover explicitly rather than tuning eviction alone. Never configure `allkeys-*` on a keyspace where losing a single key loses business state.

## 23. The "volatile is safe" trap and mixed workloads

A Redis node holds two groups:

~~~text
Group A: millions of expiring, reconstructible cache keys.
Group B: thousands of non-TTL keys holding critical state.
~~~

Picking `volatile-lru` protects Group B **from eviction**, yet fails to solve:

1. If Group B grows, RAM left for Group A shrinks.
2. Once Group A is nearly exhausted, new writes can be rejected.
3. A bug forgetting `EX/TTL` on a cache key removes it **from the eviction pool**.
4. Redis restarts, operator errors, or failovers can still affect Group B data.
5. Sharing CPU/network/memory limits lets Group A cache traffic degrade critical Group B ops.

**Architectural recommendation:** when data classes differ sharply in loss tolerance, TTLs, SLOs, and sensitivity, separating instances/clusters, memory configs, and admin permissions is far easier to control than mixing everything in one keyspace.

### Forgotten-expiration bugs

~~~redis
SET product:v2:tenant:acme:id:42 '{"id":42}' EX 300

# Another code path accidentally runs SET without EX:
SET product:v2:tenant:acme:id:42 '{"id":42}'

TTL product:v2:tenant:acme:id:42
~~~

Per standard `SET` semantics, writing without expiration/`KEEPTTL` **clears the prior TTL**. Under `volatile-lru`, this key ceases to be an eviction candidate afterward.

Test every cache write path: `@Cacheable`, `@CachePut`, warm-up, refresh, admin scripts, write-through. Never assume configuring TTL on one path protects all paths.

## 24. TTL, jitter, and capacity: age limits are not retention guarantees

TTL serves three distinct roles:

- **Policy freshness bound:** prevent serving snapshots older than permitted.
- **Footprint reduction:** unused keys gradually expire.
- **Miss/refresh pacing:** expirations trigger controlled reloads.

Raising TTL from 5 to 30 minutes keeps entries in cache longer, increasing the RAM needed for the working set. With fixed `maxmemory`, eviction can actually increase when cardinality is high or the hot set exceeds available memory.

### TTL jitter

If 100,000 keys warm up together with an exact 300-second TTL, they can expire in a wave 5 minutes later. Sampling TTLs in 240–300 seconds or a defined spread staggers expiration:

~~~java
long baseSeconds = 300;
long jitterSeconds = ThreadLocalRandom.current().nextLong(0, 61);
long ttlSeconds = baseSeconds - jitterSeconds; // 240..300
~~~

This uses **subtractive jitter** because 300 seconds is the post-write age cap: no TTL exceeds 300 seconds. Additive jitter lets some entries outlive the base TTL, acceptable only if the freshness contract permits it.

### Per-key TTL alone does not stop stale repopulation

~~~text
T1  Loader A reads DB version 8.
T2  Writer commits version 9 and invalidates Redis.
T3  Loader A runs SET version 8 EX 300 after invalidation.
~~~

The key carries a fresh 300-second TTL, yet **its data is stale**. Sufficiently fresh read sources, `sourceVersion`/generation, and atomic publish guards are needed so old loaders cannot regress data. Eviction policies only pick which keys to drop under RAM pressure; they know nothing about data versions.

## 25. Monitoring Redis cache health with one dashboard

| Metric | Observation Source | Signal |
| --- | --- | --- |
| `used_memory` / `maxmemory` | `INFO memory` | Proximity to eviction accounting threshold |
| `used_memory_rss` and cgroup memory | OS/container + Redis | OOM kill/fragmentation risk |
| `mem_not_counted_for_evict` | `INFO memory` if available | Buffers excluded from eviction threshold |
| `evicted_keys` | `INFO stats` | Cumulative keys evicted |
| `expired_keys` | `INFO stats` | Cumulative keys expired by TTL |
| `keyspace_hits`/`keyspace_misses` | `INFO stats` | Redis-level hits/misses, excluding L1 |
| `instantaneous_ops_per_sec` | `INFO stats` | Near-instantaneous Redis load |
| `rejected_connections` / command errors | `INFO stats` / logs by version | Connection/command issues; classify further |
| `used_cpu_user` / `used_cpu_sys` | `INFO cpu` | Cumulative CPU; compute delta/time |
| `dbN:keys` and `dbN:expires` | `INFO keyspace` | Total keys vs. expiring keys in logical DB |
| `redis_rtt_p95_p99` | Application/client tracing | Real JVM-observed latency including network/queues |
| `origin_load_qps` | Application/database | Source pressure following eviction |
| Caffeine L1 hit/miss/evictions | JVM metrics | Are Redis misses masked by L1? |
| `cache_write_failures_total` | Application | Noeviction/OOM/network/serialization errors |
| `cache_value_age_seconds` / stale hits | Application | Is cache fresh enough or merely present? |

**Cumulative counters must be converted to windowed deltas/rates** — never see `evicted_keys=1,000,000` and assume heavy eviction right now. Example:

\[
\mathrm{eviction\ rate}
=\frac{\mathrm{evicted\_keys}(t_2)-\mathrm{evicted\_keys}(t_1)}
{t_2-t_1}
\]

### Two common measurement errors

1. Redis `keyspace_hits/misses` count Redis lookups only, **excluding** requests served by Caffeine L1. That ratio is not the end-to-end hit rate.
2. Rising `evicted_keys` signals memory pressure, yet **real impact** depends on whether evicted keys are actually requested again. Correlate evictions with `origin_load_qps` and p95/p99.

### Alerting suggestions

- Memory near `maxmemory` **plus rising eviction rate** accompanied by rising origin QPS.
- RSS/cgroup memory near limit even if `used_memory` appears low.
- Redis write/OOM errors appearing.
- Sudden drop in Redis L2 hit rate after deploys or key-schema changes.
- Origin load growing faster than read traffic, signaling cache churn/stampede.
- Cache stale/version mismatches or invalidation lag exceeding freshness contracts.

Set alert thresholds from each cluster's **baseline, peak traffic, and capacity budget**, never hardcoding 80%/90% across all products.

## 26. Runbook for Redis out-of-memory / high-memory incidents

### Step 1 — Classify the incident

~~~text
Symptom A: evicted_keys rising; SETs still succeed.
  -> Memory pressure exists and eviction is occurring.

Symptom B: Redis returns OOM/rejected writes.
  -> Unable to free enough space or policy forbids eviction.

Symptom C: Redis process/container OOM killed.
  -> Exceeded physical memory limit, not just eviction threshold.
~~~

Check `INFO memory`, `INFO stats`, container memory, and application error logs; separate network timeouts/Redis unavailability from normal cache misses.

### Step 2 — Protect the source before "optimizing cache"

When eviction spikes, cache misses can flood the database:

- Cap concurrent source loads, especially across distinct keys.
- Use per-key single-flight in JVMs and source-level retry budgets.
- Pause non-essential **warm-up/refresh batches**.
- Enable/tune circuit breakers and timeouts; never retry infinitely.
- If stale entries exist within an **approved grace window**, fall back per contract; never serve stale arbitrarily for financial or sensitive permission data.

### Step 3 — Diagnose the cause of memory pressure

- Did key count/cardinality grow? Is a new namespace embedding request IDs in keys?
- Did p95/p99 payload sizes grow after a serializer change?
- Were TTLs omitted on a group due to `SET` without `EX`?
- Are non-TTL keys sitting inside a `volatile-*` policy?
- Did Redis `maxmemory` or container limits recently shrink?
- Is one Redis Cluster shard skewed while others have free space?
- Did replication backlog, AOF buffers, RSS, or COW grow?
- Did warm-up/refresh volume spike after deployment?

In production, prefer **bounded sampling and stats**; never run `KEYS *` or full-keyspace scan scripts on hot paths to "hunt big keys" recklessly.

### Step 4 — Pick the lowest-risk mitigation

Reduce cardinality/admission, shorten TTLs for lower-value groups, cap payload sizes, isolate cache groups, expand memory **where hosts/containers genuinely have headroom**, or adjust policies after evaluation. On managed Redis, deploy changes through supported config management with rollback plans.

**Never run `FLUSHALL`/`FLUSHDB` to "cure eviction".** Wiping all keys turns every request into a miss, causing a cache stampede that crashes the source right when the system is weakest.

### Step 5 — Verify recovery

Re-measure:

~~~text
Eviction rate drops or stays within acceptable budget.
Redis write errors stop rising.
RSS/container memory has headroom.
Source QPS/latency returns to safe range.
L1/L2 hits and API p95/p99 meet SLOs.
Stale/version mismatches do not increase.
~~~

Write a postmortem with before/after metrics rather than concluding "adding RAM fixed it" if a cardinality or missing-TTL bug remains.

## 27. Benchmarking eviction policies on simulated workloads

A controlled comparison should hold **dataset, Redis version, maxmemory, payloads, traffic, TTLs, and request mix** constant:

| Test Group | Policy | What to Compare |
| --- | --- | --- |
| A | `allkeys-lru` | Performance with recency and scans |
| B | `allkeys-lfu` | Long-term hot-key protection |
| C | `allkeys-random` | Locality-blind baseline |
| D | `volatile-lru` | Behavior when only part of keyspace has TTL |
| E | `volatile-ttl` | What happens when hot keys near TTL expiry |
| F | `noeviction` | Write errors near full, fallback resilience |

### Three-phase experiment

1. **Seed phase:** populate keys with realistic size distributions and explicit TTL/non-TTL ratios.
2. **Warm phase:** drive Zipf-like hotness or anonymized production traces until working set stabilizes.
3. **Pressure phase:** raise key cardinality or tighten memory in **test**, recording time-series metrics; optionally inject a scan burst and hot-set shift.

Collect:

- Redis hit/miss rate, `evicted_keys`/s, and `expired_keys`/s.
- Origin load QPS, DB CPU/latency, and source error counts.
- Redis CPU, RSS, memory, command latency.
- Caffeine L1 hits, API p50/p95/p99, JVM CPU/GC.
- Evicted keys actually re-requested, stale responses, and cache write errors.

**Never decide from a single run.** Approximate LRU/LFU and noisy traffic skew individual runs; repeat runs. When replaying alongside production sources, rate-limit/isolate so users are never impacted.

### Test diverse access patterns

- **Uniform:** keys read roughly evenly.
- **Heavy skew:** a small set receives most requests.
- **Scan burst:** a batch job scans many cold keys once.
- **Hot-set shift:** newly promoted items rise and later cool.
- **Update-heavy:** frequent invalidations/refreshes.
- **Large payloads:** a few giant keys dominate memory.
- **Multi-tenant:** a huge tenant crowds out smaller tenants' hot keys.

No built-in policy enforces per-tenant fairness. If one huge tenant evicts smaller tenants' hot keys, enforce **cache/budget/admission partitioning**.

## 28. Automated testing for eviction and cache correctness

| Scenario | Expectation |
| --- | --- |
| Spare Redis memory, key has TTL | GET hits before expiration absent invalidation/eviction |
| Redis near `maxmemory` with `allkeys-lru` | Even non-TTL keys can be evicted |
| `volatile-lru` with zero TTL keys | Memory-requiring writes can fail instead of evicting |
| `noeviction` when full | App handles Redis write error without returning corrupt source data |
| `allkeys-lfu` with hot keys + cold scan | Measure hot-key retention over multiple runs without demanding exact eviction order |
| Key with 300s TTL evicted early | Next request cleanly reloads accurate data from source |
| Loader misses Redis then DB times out | Timeout is not cached as `ABSENT` |
| Product negative cache with TTL | Upon INSERT commit, negative entry invalidates per contract |
| Redis L2 eviction across 20 JVMs | Source load concurrency stays within budget |
| L1 holds stale copy, L2 reloaded fresh copy | Version barrier/invalidation prevents stale reads where required |
| Loader v8 finishes after v9 commit | v9 is never regressed by stale repopulation |
| Redis replica failover | App handles reconnects/misses/timeouts without trusting cache as source of truth |
| Redis Cluster single-shard skew | Per-node metrics detect localized eviction/OOM |
| Serializer/namespace upgrade v1→v2 | No incompatible payload reads; dual-namespace footprint accounted for |
| RSS breaches headroom before `used_memory` hits maxmemory | cgroup/RSS alerts trigger |
| `SET` updates entry without expiration | Test catches keys becoming TTL-less |

### Unit-testing eviction handling in adapters

A unit test without filling real Redis:

~~~java
// Pseudocode using mock repository/cache adapter.
when(redisCache.get(productKey)).thenReturn(null); // Simulate miss/eviction.
when(repository.load(productKey)).thenReturn(productVersion11);

ProductDto result = service.getProduct(productKey);

assertEquals(11, result.version());
verify(repository, times(1)).load(productKey);
verify(redisCache).putWithTtl(eq(productKey), eq(productVersion11), any());
~~~

This verifies the **miss-handling path**, not Redis's actual eviction policy. Use integration tests against a memory-bounded dedicated Redis to verify `maxmemory-policy` and write errors.

### Never test by overflowing production

Never lower `maxmemory` to a few MiB or insert millions of dummy keys on a production cluster just to watch eviction. Use dedicated test containers/instances and enforce resource limits on the test host itself so shared hosts don't OOM.

## 29. Case Study: Hit Rate Drops Despite Large maxmemory

**Hypothetical context:**

~~~text
Redis cache node:
  Container memory limit:       8 GiB
  Redis maxmemory:              5 GiB
  Policy:                       allkeys-lru
  Current used_memory:          near 5 GiB
  Traffic:                      8,000 requests/s
  Redis key count:              6 million keys
  Key shape:                    search:v2:tenant:q:random-filter:page
  evicted_keys rate:            climbing every minute
~~~

The team proposes raising `maxmemory` to 7.5 GiB to retain more keys. Investigation reveals:

1. Most search keys are hit **once** due to near-random filter combinations.
2. Some 500 KiB values get written for huge queries yet rarely re-read.
3. A 30-minute TTL keeps millions of cold keys alive long enough to compete with top products for RAM.
4. Redis RSS and replication/AOF buffers have already spiked noticeably at times.
5. Application cold starts trigger extra `GET`s and concurrent populates across JVMs.

### Action plan to test

- Stop caching high-cardinality/near-zero-reuse queries.
- Separate cache groups/namespaces with shorter TTLs and size caps for search, protecting the product hot set in its own budget if needed.
- Canonicalize filter/query keys and cap payloads via pagination/summaries.
- Benchmark `allkeys-lfu` vs. `allkeys-lru` under **identical traffic**.
- Tune source load budgets and single-flight to stop stampedes.
- Only if RAM remains tight after curbing churn, consider raising capacity based on measured RSS/headroom and cost.

**No one can declare the winning policy upfront from this case study alone.** What is certain is that raising `maxmemory` without fixing key cardinality merely postpones the failure.

## 30. Case Study Exercises with Suggested Answers

### Exercise A — Volatile policy and non-TTL keys

Redis runs `volatile-lru`. Every TTL key has been evicted; remaining non-TTL keys fill almost all memory. What happens to a `SET new:key value` needing extra RAM?

**Hint:** It can be rejected because no eligible keys remain to evict, acting like `noeviction` over the remaining data. You need headroom, workload isolation, or fixed TTL/retention.

### Exercise B — LRU vs. LFU after a scan?

A set of product keys is read frequently while a batch task scans 1 million cold keys once. Which policy is worth benchmarking to curb scan disruption?

**Hint:** `allkeys-lfu` often retains hot sets better through scans than LRU. Still measure in practice, as Redis uses approximations and workloads evolve.

### Exercise C — Eviction before TTL

A key was `SET EX 600` at 10:00 yet evicted at 10:02. Does that violate the TTL contract?

**Hint:** No; TTL is a **maximum** validity window, not a retention guarantee. Subsequent requests must handle misses and reload.

### Exercise D — maxmemory and cgroup

Redis has `maxmemory=5 GiB` inside a `6 GiB` container, yet `used_memory_rss` nears 6 GiB while AOF/replication runs. Is it safe because `used_memory < 5 GiB`?

**Hint:** No. RSS/replication/persistence overhead can trigger a container OOM kill; measure headroom and adjust architecture/config.

### Exercise E — Calculating source load

An app sees Q=2,000 reads/s, `h1=80%`, and L2 hits drop from 95% to 50% due to eviction. Compute origin loads/s assuming one load per miss.

**Hint:** Before: `2000×0.2×0.05=20`/s; after: `2000×0.2×0.5=200`/s, a **10×** jump. With single-flight, actual loads may differ.

### Exercise F — TTL erased on re-SET

One code path writes `SET product:key value EX 300`, while another writes `SET product:key newValue` without EX. Under `volatile-lfu`, what happens?

**Hint:** The key can lose its expiration, drop out of the volatile eviction pool, and live too long. Audit all write paths/TTLs, using `KEEPTTL` when semantics fit.

### Exercise G — Read-your-writes

A user updates a product to version 19; Redis L2 evicted the old version, and a new loader reads version 18 from a replica and caches it. Did the eviction policy cause the stale data?

**Hint:** Eviction caused the miss, yet the **stale cause** is loading from an insufficiently fresh source without version barriers. Enforce commit watermarks/primary reads/replica watermarks.

### Exercise H — Cache containing unlosable data

One Redis instance holds critical sessions alongside reconstructible product caches. Should you switch to `allkeys-lru` to stop write errors when RAM fills?

**Hint:** Not before confirming sessions can tolerate eviction. Separate the two data classes or design durability/availability per class; `allkeys` can evict sessions too.

### Exercise I — Choosing between two options

Switching `allkeys-lru` to `allkeys-lfu` raises hit rate by 2 points, yet Redis CPU climbs and newly launched campaign keys suffer high latency for the first minute. Is LFU definitely better?

**Hint:** Not yet. Compare origin QPS, CPU/memory costs, hot-set shifts, user p95/p99, stale/error rates, and repeated trials.

## 31. Production Operations Checklist

- [ ] Determine whether Redis holds **reconstructible cache only** or data that must survive; never mix policies blindly.
- [ ] Document `maxmemory`, `maxmemory-policy`, and durable configuration across each Redis node/cluster.
- [ ] Measure `used_memory`, `used_memory_rss`, `mem_not_counted_for_evict` (if present), and cgroup RSS/headroom.
- [ ] Account for replication/AOF/persistence, fork/COW, allocator fragmentation, network buffers, and write load.
- [ ] Choose among `allkeys-*`, `volatile-*`, and `noeviction` based on which keys actually carry/lack TTLs.
- [ ] Recognize when volatile policies **run out of victims** as non-TTL memory grows.
- [ ] Never equate `noeviction` with durability; ensure the application handles Redis write OOM properly.
- [ ] Never treat TTL as a promise keys survive until deadline; eviction can happen earlier.
- [ ] Ensure all `SET`, `@Cacheable`, refresh, and warm-up paths set proper TTLs/prefixes/schemas.
- [ ] Keep random request IDs/nonces out of keys unless reusable.
- [ ] Measure p50/p95/p99 payload/value memory and cap oversized keys/values.
- [ ] Never cache timeouts/exceptions as `ABSENT` or fake success responses.
- [ ] Enforce source timeouts, retry budgets, circuit breakers, and single-flight when Redis misses climb.
- [ ] Budget memory per primary shard and replica; never treat Cluster as one global RAM pool.
- [ ] Implement post-commit invalidation/updates, versioning/generations, and stale-repopulation guards.
- [ ] Track Caffeine L1 and Redis L2 hit/miss/TTL/eviction metrics separately without mixing denominators.
- [ ] Monitor `evicted_keys` and `expired_keys` by rate rather than raw cumulative counters.
- [ ] Plot Redis CPU/RSS, RTT, origin QPS, DB connection pool, and API p95/p99 on one timeline.
- [ ] Benchmark policy changes under skew, scan bursts, hot-set shifts, and large payloads across repeated runs.
- [ ] Roll out production changes via config management/canaries with rollbacks, avoiding mass unintended evictions.
- [ ] Never run `FLUSHALL` or `KEYS *` loops in production as ad-hoc "capacity tests".
- [ ] Maintain a runbook distinguishing eviction pressure, Redis write OOM errors, and container OOM kills.

## Summary

**Managing Redis memory with `maxmemory` and eviction policies** is choosing **which copies to keep** when RAM is constrained. `allkeys-lru` tracks recency, `allkeys-lfu` favors relative frequency, `allkeys-random` ignores locality; `volatile-*` policies pick only TTL keys, while `noeviction` avoids dropping keys yet can reject writes. No policy replaces designing **cache keys, TTLs, size caps, reconstructible data boundaries, and source budgets**.

Remember **eviction differs from expiration**: keys can be dropped **before TTL** due to capacity pressure, and an unexpired key does not prove source snapshots remain accurate after updates. `maxmemory` is also **not a hard RSS limit**: factor in allocator overhead, replication/AOF, copy-on-write, and container headroom. Across Caffeine L1, Redis L2, and Spring Cache, never measure Redis hit rate alone; watch **conditional L1/L2 hits, eviction/expiration rates, origin QPS, Redis memory/CPU, JVM GC, p95/p99, write errors, and data freshness**. A successful cache saves resources **while still returning accurate results**, not simply holding the most keys.
