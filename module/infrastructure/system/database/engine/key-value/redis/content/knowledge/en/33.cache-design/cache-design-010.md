# Hot Keys, Multi-Level Caching, and Client-Side Caching in Redis

Redis delivers low latency and supports String, Hash, Set, Sorted Set, Streams, plus TTL, persistence, replication, and clustering. Yet placing Redis between the application and database **does not automatically make a system handle heavy traffic**. If most requests hit a single key, one Redis node can still saturate; if thousands of instances refresh cache together on TTL expiry, the backing database can still collapse.

In the **Cache Design** chapter, this lesson covers three closely connected techniques:

1. **Hot keys:** detecting and offloading keys that receive disproportionate traffic.
2. **Multi-level caching:** placing fast local caches near the application ahead of Redis and the origin data source.
3. **Client-side caching with Redis:** leveraging Redis invalidation notifications so client caches refresh when data mutates.

The goal is not merely raising hit rates, but controlling **data staleness, per-tier load, write correctness, and resilience when Redis fails**.

## 1. Distinguishing Hot Keys, Big Keys, and Cache Stampedes

A **hot key** is accessed far more frequently than other keys—it may hold just a few bytes as a String. A **big key** holds an oversized value or element count, like a Hash with millions of fields or a massive Sorted Set. A key can be both hot and big, yet the two issues have distinct causes and fixes.

| Phenomenon | Example | Impact |
|---|---|---|
| Read hot key | `GET catalog:product:42` receives 30,000 requests/s | CPU, bandwidth, and latency on one node spike even though each command is O(1). |
| Write hot key | `INCR api:counter:global` runs continuously | All updates funnel into one key; read replicas do not relieve write pressure. |
| Big key | `SMEMBERS users:active` on a huge Set | Huge replies, high network traffic, slow processing, and buffer bloat. |
| Cache stampede | A popular key's TTL expires; 500 requests hit the DB simultaneously | Sudden DB spike; instances keep overwriting the same value. |
| Cache penetration | Repeated queries for missing IDs always miss | Traffic hits DB continuously because absent results are uncached. |
| Cache avalanche | Many keys expire simultaneously or Redis goes down | Massive concurrent traffic floods the origin tier. |

Redis Cluster splits keyspace across **16,384 hash slots** distributed among primaries. However, **one key maps to one slot**, so adding shards does not split commands for that single key across primaries. Migrating a hot key's slot to a quieter node gives temporary relief, yet cannot remove the hotspot if one key dominates cluster traffic.

### 1.1. Diagnose Before Picking a Fix

Never look only at cluster-wide average CPU. Identify which node is bottlenecked, which commands generate load, bytes transferred, and failed requests.

Useful diagnostic commands in authorized environments:

```bash
redis-cli INFO stats
redis-cli INFO commandstats
redis-cli INFO cpu
redis-cli INFO memory
redis-cli SLOWLOG GET 20
redis-cli LATENCY DOCTOR
```

- `INFO commandstats` aggregates counts and time by **command type**, not individual keys. `SLOWLOG` tracks only server-side execution exceeding thresholds, excluding network I/O and full request latency.
- `redis-cli --bigkeys` scans for large keys; run carefully on large datasets and do not confuse it with finding frequently accessed keys.
- `redis-cli --hotkeys` relies on **LFU** eviction metadata, so it works only when Redis uses an LFU eviction policy; never switch production eviction policies just to run this flag.
- `MONITOR` streams live commands at heavy performance cost and risks exposing sensitive values; avoid leaving it enabled in production.
- At the application or proxy tier, sample accesses by **normalized key pattern** (e.g., `catalog:product:{id}`), tracking per-key frequency split by read/write. Never include raw session IDs, tokens, or PII in metric labels or logs to avoid data leaks and cardinality explosions.

Monitor per-node Redis ops/sec, network ingress/egress, CPU, hit/miss, p95/p99 latency, connections, DB latency, key creation rate, and timeouts. When one key dominates traffic, verify whether the data **truly requires a single shared copy** or can be served across tiered read layers.

## 2. Ways to Offload Hot Keys

No single technique fits all hot keys. Decisions depend on **reads vs. writes, value size, staleness tolerance, and consistency bounds**.

| Approach | Best Fit | Cost or Limitation |
|---|---|---|
| **Short-TTL L1 in-process cache** | Frequently read, slowly changing keys tolerating a few seconds lag | Copies live on every instance; needs memory caps and invalidation |
| **Request coalescing / singleflight** | Concurrent misses on one key | Deduplicates **within one instance**; multiple instances can still hit Redis/DB |
| **Stale-while-revalidate** | Reads tolerating brief staleness | Requires hard stale caps and controlled background refresh |
| **Read from replicas** | Read-heavy workloads tolerating replication lag | Replication is usually async; reads can lag and primary write load remains |
| **Precompute / materialized view** | Expensive aggregates like leaderboards | Needs update pipelines and refresh-failure fallbacks |
| **Key splitting or replication** | Hot read keys still overloaded despite local caches | Requires syncing copies; risks divergence and extra write cost |
| **Rate limiting, load shedding** | Abusive spikes or untrusted clients | Requires request prioritization; may reject or serve stale |

**Example:** a promotional product has a 3 KB JSON payload and gets 30,000 reads/second. If every request runs `GET` against one primary, Redis pushes ~**90 MB/s of payload** (before protocol, TLS, and network overhead). An L1 cache with a 95% hit rate cuts Redis traffic to ~**1,500 reads/s** (~4.5 MB/s payload) under that assumed load and distribution. Measure real values since hit rates vary per instance.

### 2.1. Special Care for Write Hot Keys

Do not fix `INCR global:views` by letting every instance update an uncoordinated local copy and pretending it is one counter. If business rules accept approximate analytics, **shard the counter**:

```text
views:article:42:part:00
views:article:42:part:01
views:article:42:part:02
...
views:article:42:part:15
```

Each request picks a shard via hash or randomness and increments only that shard; a periodic job sums shards for display. Trade-off: totals lag behind real time, reads get more complex, and missing shards on node failures need handling. In Redis Cluster, spread shards **across different hash slots**; never wrap them in one shared hash tag that forces them onto one slot. For balances, inventory, payments, or exact counters, pick a write store with the required consistency guarantees before designing caches.

## 3. Multi-Level Architecture: L1 – L2 – Origin Data Source

Common layout in Java applications:

```mermaid
flowchart TD
    R["HTTP request"] --> A["L1: Caffeine / in-JVM cache"]
    A -->|"Hit"| H["Return result"]
    A -->|"Miss"| B["L2: Redis"]
    B -->|"Hit"| C["Write short-TTL L1"]
    C --> H
    B -->|"Miss"| D["Origin: database / service"]
    D --> E["Build payload, set TTL + jitter"]
    E --> F["Write L2 Redis"]
    F --> G["Write L1"]
    G --> H
```

- **L1 – local cache:** in-process RAM, commonly Caffeine. Ultra-fast with zero network hop; each instance maintains its own entries and lifecycle. Scaling out instances scales **total L1 memory**.
- **L2 – Redis:** shared across instances, offloading the database. Redis manages TTLs, acts as central cache, and supports tracking/invalidation. Across Redis Cluster resharding or failover, clients need proper topology discovery and reconnect config.
- **Origin data source:** database or service owning authoritative truth. In cache-aside, Redis holds a disposable copy; durable data must live in and recover from the origin per business requirements.

### 3.1. Cache-Aside Read Path

1. Check L1 by key and version/namespace if applicable.
2. On L1 miss, query L2 Redis. On hit, populate L1 with a TTL bounded below the entry's remaining lifetime if enforcing age limits.
3. On L2 miss, query the origin; if valid, populate L2 and L1. For missing records, decide whether to **negative-cache**.
4. If Redis or the DB slows or fails, enforce deadlines, circuit breakers, and fallback policies; never retry unboundedly.

Across multiple processes, **instance A's L1 does not automatically know when instance B's data changed**. Short TTLs bound staleness simply; invalidation shrinks that window when mutations occur.

### 3.2. Per-Tier Hit Rate and Traffic Math

Suppose traffic is 50,000 requests/second, overall L1 hit ratio is 97%, and L2 hit ratio on **L1 misses** is 95%:

```text
Traffic reaching Redis    ≈ 50,000 × (1 - 0.97) = 1,500 requests/second
Traffic reaching database ≈  1,500 × (1 - 0.95) =    75 requests/second
```

This assumes one lookup per request with no refreshes, prefetches, or retries. When sizing, add invalidations, health checks, oversized values, error paths, and concurrent misses. Track **L1 hit ratio, L2 hit ratio on L1 misses, and database QPS** as separate metrics; a single blended hit rate can mask Redis or DB overload.

## 4. TTL, Invalidation, and Staleness Challenges

Fast yet wrong cache data breaks business logic. For pricing, product status, authorization, carts, or inventory, define **maximum allowable staleness** before setting TTLs.

| Policy | How It Works | When to Use |
|---|---|---|
| Short TTL | L1 expires entries quickly | Read-heavy, slowly changing data tolerating brief TTL lag |
| TTL + jitter | Adds randomness to each key's TTL | Prevents synchronized expirations; trades uniform staleness bounds |
| Event-driven invalidation | Emits delete/refresh events after successful writes | Needs fast update propagation; events can lag or drop on non-durable channels |
| Redis server-assisted tracking | Redis pushes key-change invalidations to tracked clients | Shrinks L1 staleness while tracking stays connected; needs disconnect fallback |
| Versioned / immutable keys | Version lives in key; updates write new keys | Prevents old values overwriting new ones; needs version pointer & lifecycle cleanup |
| Read-through with version check | Verifies version before caching fetched data | Useful when a reliable version source exists to stop refill races |

### 4.1. Why "Write DB Then DEL Cache" Still Races

Consider two concurrent requests on `catalog:product:42`:

```text
T1 Reader: misses cache, begins reading old value from database
T2 Writer: commits new value to database
T2 Writer: DEL catalog:product:42 in Redis
T1 Reader: receives old DB value and SETs it back into Redis
```

The cache was deleted yet promptly refilled with stale data. Redis worked fine; two valid threads interleaved and the invalidation strategy lacked race protection.

Practical mitigation levels:

- For low-sensitivity data, **finite TTL + post-commit invalidation + stale monitoring** often suffices, accepting brief staleness windows.
- Embed an authoritative **data version** so stale refills cannot overwrite newer versions via atomic Redis conditional writes; reading the authoritative version must match consistency guarantees.
- Use versioned keys like `catalog:product:42:v17`. Publishing the active version pointer must align with commits and refresh cleanly; renaming keys alone does not create strong consistency.
- For critical data, pair transactions/outbox, conditional writes, or stronger origin paths instead of promising instant cache consistency across all writes.

**Distinguish two facts:** deleting cache after DB commit reduces stale windows, yet **never forms an atomic transaction** spanning Redis and the DB. If the network drops right before deletion, a durable outbox can retry invalidation while finite TTLs and alerts act as backup.

### 4.2. Negative Caching and Stale-While-Revalidate

For non-existent IDs, store a sentinel (e.g., `{"missing":true}`) with a **very short TTL**. Separate "not found" from timeouts or Redis outages; never cache system errors as "absent." If a record is created right afterward, negative cache still returns missing until expired or invalidated.

Stale-while-revalidate uses two limits:

- **Soft TTL:** once passed, trigger background refresh (at most one per key) while returning the stale value temporarily.
- **Hard TTL:** once exceeded, stop serving stale; requests must fetch from the origin or return an error per policy.

A catalog page might allow 5 seconds of staleness; permission revocations or checkout totals generally must not rely on stale caching this way.

## 5. Java Example: L1 Caffeine, L2 Redis, and Database

This example uses Spring Boot, Spring Data Redis, Caffeine, and a repository returning product JSON. L1 uses a **2-second** lifetime and L2 uses **90–119 seconds** with jitter—illustrative values for a catalog tolerating very brief lag.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

@Service
public class ProductCacheService {
    private final StringRedisTemplate redis;
    private final CatalogRepository repository;

    private final Cache<Long, String> l1 = Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofSeconds(2))
            .build();

    public ProductCacheService(
            StringRedisTemplate redis, CatalogRepository repository) {
        this.redis = redis;
        this.repository = repository;
    }

    public String findJson(long productId) {
        // Cache.get executes one mapping function per key at a time.
        return l1.get(productId, this::loadFromRedisOrDatabase);
    }

    private String loadFromRedisOrDatabase(Long productId) {
        String key = "catalog:product:" + productId;
        String cached = redis.opsForValue().get(key);
        if (cached != null) {
            return cached;
        }

        String json = repository.findProductJsonById(productId);
        if (json == null) {
            return null; // Negative caching omitted in this basic example.
        }

        long seconds = 90 + ThreadLocalRandom.current().nextInt(30);
        redis.opsForValue().set(key, json, Duration.ofSeconds(seconds));
        return json;
    }

    // Invoked once a product-update invalidation event is processed.
    public void invalidateLocally(long productId) {
        l1.invalidate(productId);
    }
}
```

`CatalogRepository` is an application data interface exposing `findProductJsonById(long)`. This code demonstrates **read paths and TTL setup** without cross-instance consistency or refill race guards. In production, add:

- Redis invalidation upon commit plus cross-instance L1 notifications or client tracking invoking `invalidateLocally`.
- Stale-refill protection (versioning/conditional writes) if data cannot tolerate TTL-length staleness.
- Timeouts, circuit breakers, and bounded fallbacks on Redis errors so instances do not stampede the DB. Currently, Redis failures propagate exceptions per client defaults.
- Memory bounds for large values, L1 eviction/hit/miss metrics, tenant/namespace isolation, and resilient serialization. Note `maximumSize(10_000)` caps estimated entry count, not exact heap bytes.
- Respecting remaining L2 Redis TTL when filling L1. Never let L1 keep an entry alive longer than L2's remaining lifetime or business expiry allows.

**Important note:** Caffeine's `Cache.get(key, mappingFunction)` coalesces concurrent loads **per key inside one JVM**. Across 20 instances, all 20 can still miss together. When stampedes exceed Redis/DB headroom, add shared-tier concurrency caps or stale-while-revalidate.

## 6. Redis Server-Assisted Client-Side Caching

Starting in **Redis 6**, Redis supports **client-side caching** via `CLIENT TRACKING`. Redis notifies clients whenever tracked keys change or are deleted, allowing clients to evict L1 entries and reload on the next read.

Unlike subscribing to custom business event topics, Redis tracking monitors accessed keys and mutations executed in Redis. It **delivers invalidations**, not new payloads, and does not automatically refresh arbitrary application caches.

### 6.1. Default Per-Key Tracking

Over RESP3, the server pushes invalidation **push messages** over the client's connection. Dev-environment test with two terminals:

Terminal A:

```bash
redis-cli -3
```

On connection A:

```redis
CLIENT TRACKING ON
GET catalog:product:42
```

Terminal B on a separate connection:

```redis
SET catalog:product:42 "{\"name\":\"Updated Edition\"}"
```

On mutation, Redis sends an invalidation notification to tracking clients (display depends on client and interactive mode). The client must remove `catalog:product:42` from L1 before using it again.

**Note:** this assumes connection A remains alive and Redis supports RESP3. Enabling `CLIENT TRACKING ON` at the protocol level does not make a plain `HashMap` or Caffeine cache self-invalidate. Your driver must parse push messages, run eviction callbacks, and manage tracking connection lifecycles.

### 6.2. Three Common Tracking Modes

| Mode | Example Command | Semantics and Trade-offs |
|---|---|---|
| Default tracking | `CLIENT TRACKING ON` | Redis tracks every key the client reads to push invalidations; consumes server tracking state. |
| Opt-in | `CLIENT TRACKING ON OPTIN` then `CLIENT CACHING YES` before tracked reads | Tracks only explicitly flagged reads; fits apps caching a small subset of keys. |
| Prefix broadcast | `CLIENT TRACKING ON BCAST PREFIX catalog:` | Redis pushes invalidations for all matching prefixes without per-client key tracking; noisier traffic. |

With `OPTIN`, `CLIENT CACHING YES` applies to the next command on **the same connection**. Under pooling, pipelining, or multiplexing, drivers must preserve command ordering on one connection; never issue `CLIENT CACHING YES` on one connection and read on another.

`BCAST` shines when many instances cache keys sharing prefixes across large keyspaces. However, it broadcasts changes even for keys an instance never cached; overly broad prefixes like `user:` flood the network with invalidations. Scope prefixes tightly by data family instead of mixing tenants or sensitivity levels.

### 6.3. RESP2, RESP3, and Notification Connections

- **RESP3:** invalidations travel as push messages on the active connection; drivers must parse and dispatch callbacks.
- **RESP2:** typically opens a dedicated connection running `SUBSCRIBE __redis__:invalidate`, passes its client ID to command connections via `CLIENT TRACKING ON REDIRECT <client-id>`. The notification connection must stay up; missed invalidations during disconnects are not replayed.
- **Redirect / tracking lifecycle:** connection replacement, reconnects, failovers, or Redis Cluster node shifts may require re-registering tracking on new connections. Never assume enabling it once at startup lasts forever.

Redis Cluster distributes keys across multiple nodes. Client tracking must cover connections to every node holding relevant keys; tracking only a single seed node will miss invalidations from other primaries.

### 6.4. Invalidation Is Not Strong Consistency

Invalidation pushes cut staleness but are **not a durable event log**, provide no exactly-once guarantee, and never replace application transactions. Consider this race:

1. Client reads an old value from Redis and prepares to store it in L1.
2. Redis updates the key and sends an invalidation.
3. Callback evicts L1 before the read thread finishes storing the old value.
4. Read thread writes the stale value into L1 **after eviction ran**.

Without coordinating **cache-fill** and **invalidation**, stale values persist even when notifications arrive on time.

A defensive design uses a per-key **generation counter** in L1:

```text
read(key):
    g0 = generation[key]
    value = read_redis(key)
    if generation[key] != g0:
        # Invalidated mid-fetch; discard fetched value.
        retry_with_bound_or_return_without_caching()
    else:
        cache_l1_if_generation_still_equals(key, g0, value)

on_invalidation(key):
    atomically:
        generation[key] += 1
        remove_l1(key)
```

Checking generation and writing L1 must coordinate atomically with incrementing generation and removing L1; separate check-then-write steps still race. This pseudocode guards local races, not **missed invalidations during connection drops**.

Upon tracking disconnects, primary failovers, slot moves, or lost tracking state, the safe action is to **flush affected L1 caches or bump generations, then re-establish tracking before trusting cached entries**. Keep bounded TTLs as a safety net. For strict read consistency, query or verify against the authoritative origin instead of relying on tracking alone.

## 7. Choosing an Invalidation Mechanism by Data Requirements

Redis offers Pub/Sub, keyspace notifications, Streams, and client tracking for different purposes:

| Channel | Carried Information | Can Events Drop When Subscriber Offline? | Best Fit |
|---|---|---|---|
| `CLIENT TRACKING` | Invalidated key names (client evicts local copy) | Yes; flush/recover cache on reconnect | L1 caches backed by Redis reads to shrink staleness |
| Business Pub/Sub | App-emitted events (can include ID/version) | Yes; Pub/Sub keeps no offline backlog | Best-effort cache sync paired with TTL safety net |
| Keyspace notifications | Redis key-mutation events when enabled | Yes; non-durable and adds overhead | Diagnostics or best-effort invalidation |
| Redis Streams / outbox | IDed events; consumer groups manage replay/pending | Replayable within retention and ops rules; needs idempotency | Cache updates requiring auditability and retries |

Even with Streams, emitting events separately after DB commit leaves a crash window before publishing. A **transactional outbox** recording events inside the DB transaction prevents silent update drops. Invalidation consumers must also be idempotent and retry-safe.

**Choosing guarantees by dataset:**

- Catalogs, articles, static config: short L1 TTL + L2 Redis + best-effort invalidation usually works well.
- Sorted Set leaderboards: cache top-N snapshots with short TTL; tolerate bounded lag instead of wiping on every `ZINCRBY`.
- Frequently mutated Sets/Hashes: caching whole collections wastes RAM and invalidation churn; cache targeted fields or well-scoped query results.
- Streams carrying business events: never treat L1 as authoritative for `XREADGROUP`, pending state, or acknowledgements; keep consumer state driven by Redis and event workflows.
- Sessions, authorization, balances, inventory: enforce exact correctness and revocation windows; uncontrolled local caches risk honoring revoked access or overselling.

## 8. Preventing Multi-Tier Cache Stampedes

Shifting hot-key load to L1 often concentrates **expiration misses**: thousands of instances miss together and slam Redis or the DB. Layer multiple defenses:

1. **TTL jitter:** spread key expirations, especially after batch pre-warming or synchronized creation.
2. **Local singleflight:** coalesce concurrent requests for one key inside each JVM instead of issuing duplicate loads.
3. **Shared-tier concurrency caps:** on L2 misses, let only a small number refresh while others wait briefly or read approved stale copies.
4. **Soft/hard TTL:** serve stale within safe limits and refresh asynchronously to avoid blocking spikes.
5. **Backoff, circuit breakers, and load shedding:** when Redis or DB degrades, fail fast or degrade gracefully to preserve system stability.

Simple Redis coordination example:

```redis
SET lock:catalog:product:42 <random-token> NX PX 5000
```

Only the `OK` recipient rebuilds the cache while the lock holds. Others wait with **bounded jittered timeouts**, read valid stale data, or error cleanly. On release, **verify token ownership atomically before deleting** (typically Lua) so expired holders never delete another worker's lock.

Lock TTL provides bounded coordination: if rebuilds exceed 5 seconds, two workers can overlap; if a holder crashes, the lock expires. For **cache regeneration**, occasional duplicate computation is harmless if stale overwrites are blocked. For business operations requiring strict mutual exclusion, simple Redis locks do not replace proper transactional/locking designs.

## 9. Monitoring Multi-Level and Client-Side Caching

An optimization succeeds only if it offloads **the right bottleneck** without introducing data correctness bugs.

| Metric Group | What to Observe |
|---|---|
| L1 | Hits/misses by key pattern, evictions, cache size, JVM heap/GC, data age, invalidation counts |
| L2 Redis | Hits/misses, per-node ops/s, CPU, network bytes, p95/p99 latency, connections, memory, evictions, cluster redirects |
| Tracking / invalidation | Events received, receive/process lag, disconnect count, reconnect cache flushes, events per prefix |
| Origin data source | Queries/s, latency, connection pool usage, concurrent loads, errors, spike levels |
| Correctness | Sampled/versioned stale rates, negative-cache bugs, hard-TTL breaches, fallback counts |
| System performance | p50/p95/p99 response times, error rates, throughput, timeout / load-shedding rates |

Avoid raw-key labels at multi-million-key scale. Track **controlled top-K hot keys** in separate diagnostics while keeping operational metrics tagged by namespace or domain group. In multi-tenant apps, track per-tenant load so one tenant's hot key does not starve others.

### Minimal Drill Scenario

Suppose 10 Java instances share a 3-primary Redis Cluster and DB storing products. One featured item surges to 30,000 GET/s.

1. **Baseline:** capture ops/s on the primary holding the key, app p99, Redis bandwidth, DB QPS, and current hit rate.
2. **Enable 2s L1 TTL:** measure L1 hits, Redis load, and JVM heap. Confirm 2-second staleness fits product requirements.
3. **Test invalidation:** update product price and measure how fast all 10 instances stop returning old data. Disconnect one instance's event stream, reconnect, and verify cache flush/resync works per policy.
4. **Trigger stampede:** expire many entries closely. Measure duplicate DB queries and singleflight/soft-TTL effectiveness.
5. **Simulate Redis outage:** temporarily block Redis in staging. Confirm circuit breakers/deadlines stop thousands of requests from slamming the DB and verify clean recovery.
6. **Verify correctness:** compare JSON payloads, versions, TTLs, hit rates, misses, and p99 against SLOs—never celebrate throughput while ignoring staleness.

**Expected result:** Redis handles fewer requests, DB sees no abnormal spikes, updates propagate within allowed lag, and disconnects never leave L1 stale indefinitely.

## 10. Common Pitfalls

| Pitfall | Why It Causes Problems | Fix |
|---|---|---|
| Adding shards to fix one hot key | One key still lives on one slot/primary | Use L1, precompute, replica reads if staleness allowed, or semantic splitting |
| Relying only on Redis with every read hitting one key | Redis CPU/bandwidth saturates | Add near-app L1 cache and track hit rate |
| Setting infinite TTL because Pub/Sub or tracking is enabled | Missed messages on disconnect leave infinite staleness | Keep bounded TTLs and flush L1 when tracking confidence drops |
| Assuming invalidation arrival prevents races | Concurrent reads can refill stale values post-eviction | Use generation/version counters and atomic fill/invalidate coordination |
| Unconditional `GET` → `SET` for version-sensitive caches | Older readers overwrite newer values | Conditional writes, versioned keys, or matching consistency model |
| Retrying every timed-out Redis command | Amplifies load and duplicates non-idempotent writes | Retry budgets, jittered backoff, idempotency, deadlines |
| Enabling tracking on pools without connection management | Tracking binds per connection; commands and pushes diverge | Use official driver support with explicit lifecycle handling |
| Caching unboundedly inside JVM | Heap bloat, GC pauses, OOM as instances scale | Cap entry count/bytes, monitor value sizes and GC |
| Long-caching authorization state | Revoked access remains active | Align TTL to security rules, use reliable invalidation, or check origin |

## 11. Applied Exercise

An e-commerce platform runs Spring Boot and Redis Cluster to cache product info, category Sets, and leaderboard Sorted Sets. During flash sales, ~40,000 requests/s hit one product while Redis uses a 10-minute TTL. When it expires, thousands of concurrent queries slam the database. Product info tolerates at most **3 seconds** of staleness, whereas inventory requires stricter accuracy.

Design the solution covering:

1. Distinguish hot keys vs. big keys and explain how to detect them from app/Redis metrics without logging sensitive raw IDs.
2. Choose L1/L2 setup, TTLs, jitter, and singleflight; explain why Caffeine hit rates differ across JVMs.
3. Choose between default `CLIENT TRACKING`, `OPTIN`, or `BCAST PREFIX`, and explain handling multi-node Cluster invalidations and client disconnects.
4. Trace the read-refill vs. write-invalidation race; specify generation/version guards or justify bounded staleness.
5. Decouple product cache from inventory logic: name the authoritative inventory store and prevent overselling during Redis failover.
6. Build a before/after validation table: Redis QPS, DB QPS, L1 hit rate, p99, stale rate, missed invalidations, and recovery time.

One valid design uses a 1–2s L1 TTL, longer jittered L2 Redis TTL, price-change invalidation, and hard TTLs capping staleness. Rebuild via singleflight with DB rate limits under degradation. For inventory, never deduct stock solely from product cache; validate/update against the authoritative transactional store with idempotency.

**Pass criteria:** drills reproduce hot keys and stampedes, prove Redis/DB load drops after changes, read responses stay within the 3-second staleness bound under committed scope, and network-partition/failover consistency limits are explicitly stated.

## References

- [Redis — Client-side caching](https://redis.io/docs/latest/develop/reference/client-side-caching/): `CLIENT TRACKING`, RESP3, invalidation, `BCAST`, and `OPTIN`.
- [Redis — CLIENT TRACKING](https://redis.io/docs/latest/commands/client-tracking/): syntax and key-tracking options.
- [Redis — Key eviction](https://redis.io/docs/latest/develop/reference/eviction/): LFU/LRU and memory management policies.
- [Redis — Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): slot mapping and single-key distribution limits.
- [Caffeine — User guide](https://github.com/ben-manes/caffeine/wiki): JVM caching, eviction, expiration, and loading mechanics.
