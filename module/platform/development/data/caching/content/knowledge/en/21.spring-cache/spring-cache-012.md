# TTL and Eviction Capabilities Depending on the Cache Library

## 1. Why does the same `@Cacheable` give entries different lifetimes?

In the **Spring Cache** chapter of the **DATA_CACHING** module, suppose a Spring Boot service uses the annotation:

~~~java
@Cacheable(cacheNames = "productDetails", key = "#productId")
public ProductSnapshot findById(String productId) {
    return repository.load(productId);
}
~~~

In development, the application uses `ConcurrentMapCacheManager`; a product read yesterday can remain in the cache today unless removed. Switching to Caffeine with `expireAfterWrite(30s)`, requests after 30 seconds reload. Switching to Redis with a 120-second TTL, entries expire in Redis; if Redis runs low on memory, keys can be evicted **before** TTL depending on eviction policy. **The method and annotation stay identical, yet cache lifecycles change.**

This is the core principle: **Spring Cache defines the cache access interface and invocation timing, while TTL/expiration, capacity limits, eviction strategies, and many operational traits depend on the cache provider**.

These three needs sound similar yet differ fundamentally:

1. **TTL/expiration:** when is an entry no longer considered valid by time?
2. **Capacity eviction:** when the cache fills up, which entries get removed to make room?
3. **Active invalidation:** when source data changes, does the app proactively invoke `@CacheEvict`, `Cache.evict`, or emit events?

In DATA_CACHING, all three serve the goal of **cutting latency and data-source load while controlling correctness, freshness, and capacity**. A fast cache hit serving an old price is not success; a tiny TTL sending every request to the database likewise fails load-reduction goals.

### Learning outcomes

- Distinguish the **Spring Cache abstraction** from **Caffeine, Redis, `ConcurrentMapCache`, JCache/Ehcache**, or specific providers.
- Determine whether a provider supports `expireAfterWrite`, `expireAfterAccess`, variable TTL, refresh, maximum size/weight, and eviction policies.
- Configure per-**cache-region** TTLs for Caffeine and Redis; know what Spring Boot properties support vs. what requires beans.
- Precisely understand `@CacheEvict`, `@CachePut`, `Cache.clear`, `beforeInvocation`, `allEntries`, and transactional consistency limits.
- Design expiration within the data source's **freshness budget**, including across Caffeine L1 and Redis L2.
- Test against real providers and measure hits/misses, expiration/eviction, heap/GC, Redis memory, DB QPS, p95/p99, and stale reads.

## 2. Boundaries of the Spring Cache abstraction

Spring Cache provides these primary components:

| Component | Responsibility | Does not guarantee itself |
| --- | --- | --- |
| `@EnableCaching` | Activates cache annotation processing per config | Creating TTLs or choosing business-fit providers |
| `@Cacheable` | Checks cache; on miss runs method and caches result per rules | Expiring entries after a set duration |
| `@CachePut` | Executes method and updates cache with result | Writing DB + cache in a distributed transaction |
| `@CacheEvict` | Requests deleting entry or whole region by key/`allEntries` | Firing automatically on DB change without an explicit call path |
| `@Caching` | Groups multiple cache annotations | Atomicity across distinct caches |
| `@CacheConfig` | Shares default cache names/key generator/resolver | Provider TTLs, eviction, or serializers |
| `CacheManager` | Looks up/defines caches by name | Identical semantics across all managers |
| `Cache` | Get, put, evict, clear contract; optional loading ops per implementation | Size bounds, refresh, persistence, replication, strong consistency |
| `CacheResolver` | Dynamically selects caches per invocation | Automatically building a coherent L1/L2 system |

Example:

~~~java
@Cacheable(cacheNames = "productDetails", key = "#id")
public ProductSnapshot find(String id) {
    return repository.load(id);
}
~~~

With the exact same annotation, Spring handles **keys and hit/miss logic**, while `CacheManager` decides which implementation processes keys/values. Switching `CacheManager` from Caffeine to Redis alters not only latency, but also serialization, TTL/eviction, cross-pod sharing, network errors, null handling, and invalidation semantics.

### 2.1. Distinguishing logical cache names and physical keys

`productDetails` is a **cache name/region**, not necessarily a Redis prefix or server data-structure name without inspecting provider config.

~~~text
@Cacheable(cacheNames="productDetails", key="'v4:t:' + #tenant + ':p:' + #id")
                   |
                   v
Spring CacheManager -> Corresponding Cache object
                   |
          +--------+----------+
          |                   |
       Caffeine             Redis
     key in JVM      serialized Redis key with prefix,
                       TTL, codec, and server policies
~~~

Keys must carry tenant, locale, currency, authorization scope, or schema version **whenever those dimensions alter values**. TTLs only make wrong keys expire slightly sooner; they never fix data cross-contamination.

### 2.2. Do not look for a TTL parameter on `@Cacheable`

Standard Spring Cache annotations offer no universal TTL attribute such as `@Cacheable(ttlSeconds=30)` across providers. If you encounter similar attributes in a codebase, they are custom annotations or extensions—never assume they are standard Spring Cache API.

Hence:

~~~java
@Cacheable(cacheNames = "productDetails", key = "#id")
~~~

**does not mean** entries live 30 seconds, 5 minutes, or forever. Inspect the `CacheManager`/`CacheResolver` beans, region configurations, and actual runtime provider.

## 3. TTL and eviction matrix by provider

| Common provider | TTL/expiration | Capacity limits/eviction | Refresh/loader | Scope |
| --- | --- | --- | --- | --- |
| Spring `ConcurrentMapCache` | No built-in automatic TTL in base implementation | No dedicated max size/weight policy | Spring can invoke loaders through Cache API | Single JVM |
| **Caffeine** | `expireAfterWrite`, `expireAfterAccess`, per-entry expiry policy | `maximumSize` or `maximumWeight`, admission/eviction | `LoadingCache`, `AsyncLoadingCache`, `refreshAfterWrite` per setup | Single JVM |
| **Redis** via `RedisCacheManager` | Redis key TTL from cache config; configurable per region | Server/deployment-managed Redis `maxmemory` and `maxmemory-policy` | No automatic app refresh or distributed single-flight | Shared across JVMs |
| **JCache/JSR-107 provider** | `ExpiryPolicy` if implemented by provider | Provider-specific limits/eviction | API/provider-dependent | Provider-dependent |
| **Ehcache** | Ehcache expiration/lifecycle mechanisms | Resource pools and eviction per Ehcache config | Version/mode-dependent | Config-dependent |
| **Custom `Cache`** | Implementation-defined | Implementation-defined | Implementation-defined | Design-dependent |

Having a manager on the classpath does not guarantee Spring picks the intended one. **When multiple `CacheManager` beans exist**, specify default beans, qualifiers, `cacheManager` attributes, or `CacheResolver`. Spring Boot versions auto-configure providers from dependencies and properties, yet custom beans can alter selection.

### 3.1. Never equate TTL with eviction

~~~text
ExpireAfterWrite 30s: entry becomes invalid after the specified time.
MaximumSize 10,000: entry may be dropped early to preserve capacity.
CacheEvict P123: app proactively invalidates upon known data changes.
Redis maxmemory: Redis may evict keys for space even before TTL expires.
~~~

Entries can live **shorter than TTL** due to eviction or invalidation, yet without invalidation events, TTL **never proves source data stayed unchanged**.

### 3.2. Which values count as "stale"?

Every system needs at least one explicit definition:

- **Age since cache write:** time of the last Caffeine put/Redis `SET`.
- **Age since source read:** when the snapshot was actually fetched from the DB/source.
- **Age since source commit:** source carries revision/commit timestamps; requires handling clocks and transaction semantics.
- **Revision older than known latest data:** local event/revision watermarks.

These timestamps are not equivalent. Pick TTLs from the **freshness contract**, not arbitrary numbers that "feel fast".

## 4. `ConcurrentMapCache`: convenient yet has no built-in TTL

Spring's `ConcurrentMapCacheManager` is handy for learning, small tests, or app-lifetime data:

~~~java
import org.springframework.cache.CacheManager;
import org.springframework.cache.concurrent.ConcurrentMapCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SimpleCacheConfiguration {
    @Bean
    CacheManager cacheManager() {
        return new ConcurrentMapCacheManager(
            "productDetails", "categoryNames"
        );
    }
}
~~~

`ConcurrentMapCache` wraps a JVM `ConcurrentHashMap`. Entries remain until `evict`/`clear`, cache garbage collection, or process exit. **There is no automatic `expireAfterWrite(30s)` or `maximumSize(10_000)`** here.

### 4.1. Three easily overlooked consequences

1. **Unbounded temporal staleness:** if the DB changes and the app fails to evict, cached snapshots remain stale indefinitely.
2. **Memory growth:** expanding query keys/tenant variants grow the map endlessly, straining GC and heap.
3. **Each pod holds its own map:** evicting on Pod A does not clear Pod B.

### 4.2. Null caching differs from native `ConcurrentHashMap`

Native `ConcurrentHashMap` forbids null values, whereas Spring's `ConcurrentMapCache` can use an internal marker for nulls when permitted. Check the `CacheManager`'s real behavior rather than inferring from the backing map type. Cached nulls representing "not found" go stale once entities are created later.

### 4.3. Cases where it may be acceptable

An immutable map of country codes loaded at startup with no sensitive data, tiny cardinality, and periodic restarts can safely use `ConcurrentMapCache` when its lifecycle is explicit. For prices, inventory, permissions, or frequently changing source data, **lacking TTL/size bounds** is a structural gap that `@Cacheable` alone cannot solve.

## 5. Caffeine: TTL and capacity limits configured on the provider

Caffeine fits **in-JVM L1 caching** with explicit capacity and expiration policies. Spring provides `CaffeineCacheManager` so `@Cacheable` delegates to it.

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CaffeineConfiguration {
    @Bean
    CaffeineCacheManager cacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager(
            "productDetails", "categoryNames"
        );
        manager.setCaffeine(
            Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(45))
                .recordStats()
        );
        return manager;
    }
}
~~~

This assumes caching support is active (`@EnableCaching` or matching config) with Caffeine/Spring cache integrations on the classpath. Here both cache names share the same manager and therefore **the shared builder policy** of 45 seconds and per-cache capacity; never treat `maximumSize(20_000)` as a combined quota shared across both regions.

### 5.1. `expireAfterWrite`: expires relative to entry creation/update

~~~text
00:00  @Cacheable miss -> method loads v12 -> Caffeine puts v12
00:20  @Cacheable hit  -> returns v12
00:44  @Cacheable hit  -> returns v12
00:45+ Entry expired -> method can re-run and cache v13
~~~

Read hits **never extend** `expireAfterWrite`. However, a `put`/replacement starts a new expiration window. If that value came from a Redis L2 snapshot already 90 seconds old, Caffeine's write age **does not equal source age**.

### 5.2. `expireAfterAccess`: expires after idle inactivity

~~~java
Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterAccess(Duration.ofMinutes(5))
    .recordStats();
~~~

Hot keys read continuously can live indefinitely in cache. Thus `expireAfterAccess` works well to shed **cold/rare keys**, yet **never enforces a hard freshness bound** on changing prices or mutable business data.

### 5.3. Combining write-based and access-based expiration

Sometimes you want **no snapshot older than 60 seconds since write**, while **evicting keys idle for 10 seconds** to save heap:

~~~java
Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(60))
    .expireAfterAccess(Duration.ofSeconds(10));
~~~

Entries expire whenever either expiration policy invalidates them. Never interpret this as "60 + 10 = 70 seconds". TTL remains solely a cache-layer bound; the source can still change earlier.

### 5.4. Per-entry expiry and business deadlines

Items may carry distinct lifetimes—such as 5-second flash-sale prices vs. 1-hour product descriptions. Caffeine supports **variable expiration** via `Expiry<K,V>`. Compute durations from trusted timestamps (`freshUntil`), guard against overflow/clock skew, and define handling when remaining time ≤ 0.

This is a **direct Caffeine policy**, not a standard Spring `@Cacheable` TTL attribute. If per-entry TTL is unnecessary, per-region fixed TTLs are simpler to test.

### 5.5. Logical expiration differs from physical cleanup

Expired entries are never returned as valid hits, yet when they are **physically removed from heap**, when removal listeners fire, or when GC reclaims them depends on cache traffic and maintenance. Never treat expiration deadlines as a promise that background threads reclaim objects at that exact millisecond.

For proactive cleanup in special cases, Caffeine exposes `cleanUp()` and scheduler options per version; still, calling maintenance does not replace proper TTL design.

## 6. Caffeine eviction: `maximumSize` and `maximumWeight` are not TTLs

~~~java
Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(2))
    .recordStats();
~~~

`maximumSize` instructs Caffeine to bound entry counts via admission/eviction; **entries can be evicted before 2 minutes** if the cache fills. In exchange, the cache avoids retaining unbounded rare keys.

### 6.1. When entries vary dramatically in size

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;

Cache<String, ProductSnapshot> cache =
    Caffeine.newBuilder()
        .maximumWeight(64L * 1024 * 1024)
        .weigher((String key, ProductSnapshot value) -> estimateRetainedBytes(value))
        .build();
~~~

`estimateRetainedBytes` is an application-defined function returning a non-negative integer that must be tested; it is not a built-in Caffeine method. `maximumWeight` tracks **total weigher-computed weight**, without automatically measuring true Java heap retained bytes. For mutable values, weight measured at insertion can drift if objects mutate; prefer immutable values.

`maximumSize` and `maximumWeight` are **mutually exclusive capacity policies**, not independent limits on one cache builder.

### 6.2. Caffeine admission and eviction affect hit ratios

If 500 hot products serve most reads while search traffic emits hundreds of thousands of one-off keys, the cache should avoid letting the long tail evict hot keys. Admission/eviction policies and heap limits determine whether the hot set stays resident.

Measure:

- Caffeine hit/miss and eviction counts.
- Estimated size/weight from provider stats.
- Heap used, GC pauses, and container restarts.
- Source load QPS and p95/p99 after cold misses/evictions.

Never assume a 95% hit rate means freshness is safe; stats do not verify `sourceRevision`.

### 6.3. Refresh is not eviction

Caffeine's `refreshAfterWrite` makes a **loading cache** eligible to reload asynchronously/synchronously when read after a threshold. It **does not delete keys on a timer** and is not a background cron scanning all keys.

~~~java
import com.github.benmanes.caffeine.cache.LoadingCache;

LoadingCache<ProductKey, ProductSnapshot> loading =
    Caffeine.newBuilder()
        .maximumSize(10_000)
        .refreshAfterWrite(Duration.ofSeconds(20))
        .expireAfterWrite(Duration.ofMinutes(2))
        .build(key -> repository.loadSnapshot(key));
~~~

This illustrates **direct Caffeine `LoadingCache`**, not what every `@Cacheable` does by default. Caches built via `CaffeineCacheManager#setCaffeine` with Spring Cache annotations can have different loading mechanics; **never configure `refreshAfterWrite` without a loader expecting automatic refreshes**. When refreshing, design reload executors, source budgets, hard freshness deadlines, and test on your exact version/provider.

### 6.4. Caffeine policy comparison table

| Mechanism | When it occurs | Can entry reload? | Does not guarantee |
| --- | --- | --- | --- |
| `expireAfterWrite` | Elapsed time since write/replacement | Subsequent miss can load | DB stayed unchanged meanwhile |
| `expireAfterAccess` | Idle without reads long enough | Subsequent miss can load | Maximum age of hot values |
| `maximumSize` | Cache hits capacity/admission limits | Post-eviction miss can load | Keeping every key until TTL |
| `maximumWeight` | Total weight needs trimming | Post-eviction miss can load | Exact automatic heap byte sizing |
| `refreshAfterWrite` | Reading an eligible stale entry | Can refresh in background | Every key refreshes right on schedule |
| `invalidate(key)` | Application explicitly calls it | Next read can load | Automatic notice to other JVMs |

## 7. `RedisCacheManager`: TTL is a Redis key policy, not an annotation attribute

With Spring Data Redis, `RedisCacheManager` manages Redis-backed caches. Each entry typically becomes a Redis key plus serialized value; Redis `EXPIRE`/`PEXPIRE` governs key lifetime per config.

Java configuration example:

~~~java
import java.time.Duration;
import java.util.Map;
import org.springframework.cache.CacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
class RedisCachesConfiguration {
    @Bean
    CacheManager redisCacheManager(RedisConnectionFactory factory) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofSeconds(90))
                .disableCachingNullValues();

        Map<String, RedisCacheConfiguration> regions = Map.of(
            "productDetails", defaults.entryTtl(Duration.ofSeconds(30)),
            "categoryNames", defaults.entryTtl(Duration.ofMinutes(15)),
            "searchResults", defaults.entryTtl(Duration.ofSeconds(20))
        );

        return RedisCacheManager.builder(factory)
            .cacheDefaults(defaults)
            .withInitialCacheConfigurations(regions)
            .build();
    }
}
~~~

These durations are **illustrative values**. Derive real values from change frequency, stale budgets, read/write traffic, hit ratios, and source QPS. The code shows standard Spring Data Redis APIs; verify dependency versions before copying verbatim.

### 7.1. Per-cache-name TTL

In the setup above:

| Cache name | Example TTL | Purpose |
| --- | ---: | --- |
| `productDetails` | 30 seconds | Product display prices may change |
| `categoryNames` | 15 minutes | Category names change infrequently |
| `searchResults` | 20 seconds | Result sets vary with queries and index updates |
| Unspecified region | 90 seconds | Default if manager allows dynamic regions |

`@Cacheable(cacheNames="categoryNames")` uses 15 minutes because of **the region's `RedisCacheConfiguration`**, not the annotation. Switching the manager to Caffeine does **not carry this TTL map over to the new provider**.

### 7.2. Spring Boot properties for a simple single policy

When relying on Spring Boot auto-configuration **without replacing it with a custom manager bean**, properties can configure defaults per version:

~~~yaml
spring:
  cache:
    type: redis
    cache-names: productDetails,categoryNames
    redis:
      time-to-live: 90s
      cache-null-values: false
~~~

`spring.cache.redis.time-to-live` sets the default TTL for Boot auto-configured caches. It **does not configure distinct per-region TTLs**. For per-region TTLs, use `RedisCacheManagerBuilderCustomizer`/`RedisCacheConfiguration` matching your version, or an explicit manager bean.

If your app **already defines a custom `CacheManager` bean**, never assume the Boot YAML properties above override it. Inspect the active `CacheManager` and configuration at runtime.

### 7.3. Common Redis TTL pitfalls

~~~redis
SET product:K "snapshot-v12"
TTL product:K
EXPIRE product:K 60
TTL product:K
~~~

- `TTL` returns `-1` when a key exists with no expiry, and `-2` when absent.
- Using direct Redis ops `SET key value` followed by `EXPIRE` as **two separate commands** risks leaving keys with no TTL if the client crashes in between. Use `SET ... EX`/`PX` or atomic scripts/transactions when needed.
- `RedisCacheManager` TTL config does not govern arbitrary `StringRedisTemplate` writes; template writes **do not inherit the manager's TTL**.
- `RedisTemplate` may use a different key serializer/prefix than `RedisCacheManager`. Never `DEL` a guessed key name if the physical key is encoded differently.
- When Redis evicts a key early, the next `@Cacheable` call reloads it; never treat `TTL 30s` as a promise the key survives a full 30 seconds.

### 7.4. Per-entry variable TTL

Some Spring Data Redis releases support **TTL functions/dynamic TTL** computed from keys/values. This is a provider/version-specific API, not a standard Spring Cache annotation attribute. Verify exact APIs (`TtlFunction` or equivalent), Spring Data Redis/Redis server versions, null/zero duration semantics, overflow, and serialization.

If entities carry individual `freshUntil` timestamps, an alternative is an explicit Redis-ops adapter computing TTL from **remaining lifetime**:

~~~text
remaining = snapshot.freshUntil - trustedNow
effectiveRedisTtl = min(regionTtl, remaining)
if remaining <= 0:
    do not publish snapshot as fresh
~~~

**Never reset source age** merely because a snapshot is written from another cache tier. If Redis was unreachable for seconds or replicas lag, services must still enforce `freshUntil` if required by correctness contracts.

### 7.5. Time-to-idle in Redis must be verified explicitly

Caffeine's `expireAfterAccess` and Redis key TTL **are not equivalent by default**. A Redis `GET` normally does not extend an existing TTL. Some Spring Data Redis versions emulate **time-to-idle** via commands like `GETEX` when supported by Redis server; enable explicit config and weigh its cost/semantics.

Never document "Redis 60s TTL resets on every `@Cacheable` hit" unless your manager/commands actually perform it.

## 8. Redis eviction from `maxmemory`: completely different from region TTL

Redis manages memory at the instance/shard level and evicts keys upon hitting `maxmemory` per `maxmemory-policy`.

| Redis policy | General meaning | Risk to understand |
| --- | --- | --- |
| `allkeys-lru` | Evicts keys by approximate recency | Unexpired keys can vanish |
| `allkeys-lfu` | Favors keeping frequently accessed keys by estimate | Does not guarantee every hot key survives |
| `volatile-lru` | Considers only keys with TTL for eviction | Persistent keys can starve memory |
| `volatile-ttl` | Favors evicting eligible keys with shortest TTL | Cache rebuild cost does not always track TTL |
| `noeviction` | Refuses to drop keys to accept writes past budget | Writes/cache puts fail with memory errors |

Exact policies and behaviors depend on Redis version/config. **Spring's `RedisCacheConfiguration.entryTtl(30s)` does not choose Redis's `maxmemory-policy`**; server-level policies are not controlled from annotations.

### 8.1. Problem of sharing Redis across differing risk profiles

If Redis stores both **rebuildable product caches** and **unique session/rate-limit/lock state**, `allkeys-lru` can evict critical state with severe consequences. Isolate workloads or define durability/correctness boundaries cleanly. Cache loss is acceptable when the source can rebuild; Redis **must never become the sole source of truth** for irreplaceable business data simply because `RedisCacheManager` is used.

### 8.2. Redis key eviction does not clear Caffeine L1

~~~text
Pod A Caffeine: key K -> v12
Redis L2:        key K -> v12
Redis evicts K due to maxmemory.
Pod A keeps serving v12 on L1 hit.
~~~

If policy forbids L1 from serving once L2 drops a key, add explicit invalidation/tracking/version checks. Conversely, if L1 may serve within `freshUntil`, that absorbs miss bursts. **Never assume two cache tiers share the same eviction lifecycle.**

### 8.3. Expiration and eviction can trigger cache stampedes

1. 5,000 hot keys expire at the same instant.
2. Multiple pods miss Redis and local caches together.
3. Every pod queries the DB, overloading it.
4. Retries lengthen latency and amplify errors.

TTL jitter under hard freshness caps, per-key single-flight, source bulkheads and retry budgets, rate-limited prewarming, and controlled event invalidation mitigate the risk. **Shortening TTLs** improves freshness while raising misses and source load; measure the trade-off.

### 8.4. Persistence and replication do not turn TTL into a correctness guarantee

A Redis primary can ACK a cache write before replicas receive it, and failover can lose the newest entry/version. Restoring Redis from an old snapshot can likewise resurrect stale values. Server TTLs bound key age, yet never prove `sourceRevision` is current after failover. Use revision metadata and source verification per business contract.

## 9. JCache, Ehcache, and other providers: abstraction names do not unify policies

Spring integrates with JCache/JSR-107 or providers like Ehcache depending on versions and setup. With these technologies, TTL and eviction stem from **provider expiry policies, resource pools, and behaviors**, never from assuming everything acts like Caffeine/Redis.

### 9.1. JCache and `ExpiryPolicy`

JCache defines expiry on **creation**, **access**, or **update** via `ExpiryPolicy`. Verify which policy the provider applies, at what manager scope, and whether Spring runs `JCacheCacheManager` or another adapter. Creation/access/update hooks can differ from Caffeine `expireAfterWrite` or Redis key TTL.

Questions before deployment:

1. Do entries expire after creation, access, update, or a combination?
2. Is there a real size/weight cap, or only time expiration?
3. Does the provider store in heap, off-heap, disk, or cluster? Do tiers have distinct eviction policies?
4. Do identically named regions across deployments share **identical provider configs**?
5. How does the provider handle nulls, exceptions, listener callbacks, and transaction awareness?

Never copy an `ExpiryPolicy` snippet from another library version into production without checking packages (`javax.cache` vs. Jakarta compatibility), dependencies, and provider versions.

### 9.2. Ehcache and resource pools

Ehcache enforces its own expiration and resource limits across heap/off-heap/disk depending on config. Logical expiration does not mean all storage pools reclaim space simultaneously. Swapping Spring `CacheManager` does not transfer these policies to Redis or Caffeine.

### 9.3. Custom Spring Cache implementations

Spring permits custom `Cache`/`CacheManager` adapters. If an organization builds a "TwoLevelCacheManager" combining Caffeine + Redis, **its TTL/eviction/invalidation capabilities are whatever that custom code implements**. Seeing a class implement `Cache` never proves:

- L1 and L2 share an absolute freshness deadline.
- L1 invalidations broadcast to all pods.
- Writes across both tiers are atomic.
- Source loaders coalesce cluster-wide.
- `clear()` removes only that region's keys safely in Redis Cluster.

Custom managers require dedicated integration tests and documented contracts rather than blind trust in annotations.

## 10. `@CacheEvict`: active deletion, not automatic memory eviction

Spring offers `@CacheEvict` so applications can proactively remove one or more entries.

~~~java
import org.springframework.cache.annotation.CacheEvict;

@CacheEvict(
    cacheNames = "productDetails",
    key = "'v4:tenant:' + #tenantId + ':product:' + #productId"
)
public void invalidateProduct(String tenantId, String productId) {
    // Call processed by Spring cache interceptor.
}
~~~

**`@CacheEvict` is application-logic invalidation**, not `maximumSize`/`maxmemory` capacity eviction. If another service mutates the database without invoking this path or publishing a domain event, the annotation never runs.

### 10.1. `allEntries = true`: invalidating an entire cache region

~~~java
@CacheEvict(cacheNames = "categoryNames", allEntries = true)
public void invalidateAllCategoryNames() {
    // Clears the entire region managed by the provider.
}
~~~

In Caffeine, clearing a local region is fast yet causes cold misses. In Redis, the provider must delete many physical keys in that region; cost and key-discovery mechanics depend on implementation, prefixes, batching, and cluster topology. Never assume `allEntries=true` is a **single atomic Redis command** or a global broadcast to other JVMs' Caffeine caches.

When `allEntries=true` is set, key expressions do not act as partial filters; control scope via cache regions/configs or selective protocols.

### 10.2. Default `beforeInvocation` and deletion timing

~~~java
// Default: cache eviction runs after method succeeds.
@CacheEvict(
    cacheNames = "productDetails",
    key = "#id",
    beforeInvocation = false
)
public void invalidateAfterMethod(String id) {
    // ...
}

// Deletes before method runs, even if method later fails.
@CacheEvict(
    cacheNames = "productDetails",
    key = "#id",
    beforeInvocation = true
)
public void invalidateBeforeMethod(String id) {
    // ...
}
~~~

With `beforeInvocation=false` (default), the interceptor normally evicts after the method completes **successfully per invocation semantics**. With `true`, eviction runs beforehand **regardless of whether the method succeeds or fails**.

**Never equate "after method succeeds" with "after DB transaction commits".** Proxy advice ordering, transaction boundaries, and transaction-aware cache wrappers can run eviction before commit or defer it per provider/config; verify on your real setup.

### 10.3. Eviction keys must match cached keys

~~~java
@Cacheable(
    cacheNames = "productDetails",
    key = "'v4:tenant:' + #p0 + ':product:' + #p1"
)
public ProductSnapshot find(String tenantId, String productId) {
    return repository.find(tenantId, productId);
}

@CacheEvict(
    cacheNames = "productDetails",
    key = "'v4:tenant:' + #p0 + ':product:' + #p1"
)
public void invalidate(String tenantId, String productId) {
    // ...
}
~~~

Reads and deletes use **the exact same canonical key**. If `find` defaults to `SimpleKey(tenant,id)` while `invalidate` uses a concatenated `String` `tenant:id`, Spring misses the mapping. When using a custom `KeyGenerator`, reuse the same generator/rules consistently.

### 10.4. Conditional `@CacheEvict`

~~~java
@CacheEvict(
    cacheNames = "productDetails",
    key = "'v4:tenant:' + #tenantId + ':product:' + #productId",
    condition = "#tenantId != null"
)
public void invalidateIfScoped(String tenantId, String productId) {
    // ...
}
~~~

`condition` evaluates in the SpEL cache context. If false, eviction skips. Avoid careless conditions on critical invalidation paths; pair with key validation and explicit exception policies.

### 10.5. Programmatic `Cache.evict` and `Cache.clear`

~~~java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;

void evictByManager(CacheManager manager, String key) {
    Cache cache = manager.getCache("productDetails");
    if (cache == null) {
        throw new IllegalStateException("Unknown cache region");
    }
    cache.evict(key);
}
~~~

Programmatic key deletion fits event consumers processing domain events. Yet `Cache.clear()` and newer methods vary in timing/atomicity across providers; verify exact behavior. Never assume deleting a Redis key clears derived Caffeine entries on other pods.

## 11. `@CachePut`, `@Caching`, and how they differ from TTL refresh

### 11.1. `@CachePut` executes the method and updates the cache

~~~java
@CachePut(
    cacheNames = "productDetails",
    key = "'v4:tenant:' + #p0 + ':product:' + #p1"
)
public ProductSnapshot recalculate(
    String tenantId, String productId
) {
    return repository.loadCurrentSnapshot(tenantId, productId);
}
~~~

`@CachePut` never skips execution on existing entries: it executes the method and puts the **return value** under the key. Under expire-after-write, updates start a new TTL window from write time; under per-region Redis TTL, puts reset the entry's TTL accordingly.

**This does not guarantee the return value is the latest DB revision.** If the method reads a stale replica or an update finishes out of order, `@CachePut` publishes older data. Spring Cache annotations do not inspect `sourceRevision`.

### 11.2. `@Caching` groups operations without creating a cross-cache transaction

~~~java
import org.springframework.cache.annotation.Caching;

@Caching(evict = {
    @CacheEvict(cacheNames = "productDetails",
        key = "'v4:tenant:' + #tenantId + ':product:' + #productId"),
    @CacheEvict(cacheNames = "searchResults", allEntries = true)
})
public void invalidateProductAndSearch(
    String tenantId, String productId
) {
    // ...
}
~~~

Evictions may run sequentially against the provider; a network failure mid-way can leave only one region cleared. Stacking annotations never forms a distributed transaction across Caffeine, Redis, search indexes, and the database.

### 11.3. Cache refresh, cache put, and cache eviction differ

| Mechanism | Who triggers it? | Is old entry servable while running? | Correctness additions needed |
| --- | --- | --- | --- |
| `@CacheEvict` | App invokes proxied method | Misses post-evict; held references unaffected | Commit timing, exact keys, fan-out |
| `@CachePut` | App runs method and writes return value | Until put completes; key remains readable | Revision guard, transaction alignment |
| Caffeine refresh | Provider when eligible entry is read | Can serve stale copy mid-refresh | Hard freshness deadline, load error handling |
| Redis TTL expiry | Redis at TTL deadline | Expired entries stop hitting | Source loaders, stampede control, data age |
| Capacity eviction | Caffeine/Redis under memory budget | Can cause misses anytime | Fallbacks and source capacity bounds |

Different operations can touch the same key concurrently. When writers, events, and loaders arrive out of order, a late `put` can resurrect an invalidated snapshot; test concurrency races, not just annotation order in source files.

## 12. Multiple cache regions with different TTLs in one Spring app

A realistic system might contain:

- `productDetails`: read-heavy, 30-second freshness budget.
- `categoryNames`: rarely modified, cached 15 minutes.
- `searchResults`: query/filter-dependent, kept only 10 seconds.
- `authorizationDecisions`: may require source verification per check or tight coherence; avoid caching long by default.

There are **two ways** to set per-region policies, each with trade-offs.

### 12.1. One custom `CacheManager` holding distinct Caffeine caches

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.List;
import org.springframework.cache.Cache;
import org.springframework.cache.caffeine.CaffeineCache;
import org.springframework.cache.support.SimpleCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.cache.annotation.EnableCaching;

@Configuration
@EnableCaching
class PerRegionCaffeineConfiguration {
    @Bean
    SimpleCacheManager cacheManager() {
        Cache products = new CaffeineCache(
            "productDetails",
            Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(30))
                .recordStats()
                .build()
        );

        Cache categories = new CaffeineCache(
            "categoryNames",
            Caffeine.newBuilder()
                .maximumSize(2_000)
                .expireAfterWrite(Duration.ofMinutes(15))
                .recordStats()
                .build()
        );

        Cache search = new CaffeineCache(
            "searchResults",
            Caffeine.newBuilder()
                .maximumSize(5_000)
                .expireAfterWrite(Duration.ofSeconds(10))
                .recordStats()
                .build()
        );

        SimpleCacheManager manager = new SimpleCacheManager();
        manager.setCaches(List.of(products, categories, search));
        return manager;
    }
}
~~~

This uses `CaffeineCache`/`SimpleCacheManager` from Spring Framework. Each `CaffeineCache` has **its own cache instance** and independent expiration/capacity policy, accessed through one `CacheManager`. Spring manages bean lifecycle. In production, also configure null handling, key generators, metrics exposure, and tests.

**Limitation:** this setup is **per-JVM local L1**, sharing nothing across pods. `@CacheEvict` on Pod A never clears Pod B's Caffeine.

### 12.2. Multiple `CacheManager`s: select explicitly in annotations

~~~java
@Bean("fastCacheManager")
CaffeineCacheManager fastCacheManager() {
    CaffeineCacheManager manager =
        new CaffeineCacheManager("productDetails");
    manager.setCaffeine(Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(30)));
    return manager;
}

@Bean("slowCacheManager")
CaffeineCacheManager slowCacheManager() {
    CaffeineCacheManager manager =
        new CaffeineCacheManager("categoryNames");
    manager.setCaffeine(Caffeine.newBuilder()
        .maximumSize(2_000)
        .expireAfterWrite(Duration.ofMinutes(15)));
    return manager;
}

@Cacheable(
    cacheManager = "fastCacheManager",
    cacheNames = "productDetails",
    key = "#p0"
)
public ProductSnapshot product(String productId) {
    return repository.load(productId);
}
~~~

These snippets illustrate configuration/service classes assuming required imports. When multiple managers exist, the cache interceptor must know **which manager** via annotations or a global default. If multiple managers share the `productDetails` name, a misconfiguration silently swaps TTLs across environments.

### 12.3. Why not apply a single TTL to all data?

Applying a uniform 60-second TTL to category names, prices, search results, and permissions:

- Rarely changing category names reload too often.
- Prices stay stale too long if contracts allow only 5 seconds.
- High-cardinality search results stress memory differently than product details.
- Revoked permissions must be verified at an authoritative source at decision time.

Tailor policies by **business impact, write/read ratio, source load cost, size, and acceptable staleness**. Providers enforce numbers/mechanics; they do not know which business trade-offs are right.

## 13. When do annotations take effect? Proxies, keys, nulls, and exceptions

Even properly configured TTLs go **unused** if method calls bypass the Spring cache interceptor.

### 13.1. Self-invocation bypasses proxies in standard mode

~~~java
@Service
class ProductService {
    public ProductSnapshot getForApi(String id) {
        return this.findCached(id); // Self-invocation, normally bypasses proxy.
    }

    @Cacheable(cacheNames = "productDetails", key = "#id")
    public ProductSnapshot findCached(String id) {
        return repository.load(id);
    }
}
~~~

In **Spring proxy mode**, calling `this.findCached(...)` inside the same object skips the cache interceptor. Every call hits the DB and **creates no cache entries**, misleading learners into thinking TTL is too short. Call through a properly proxied bean or extract responsibilities into another bean; alternative proxy/AspectJ setups behave differently.

### 13.2. Default vs. custom cache keys

Without an explicit `key`, Spring uses the configured key generator—typically `SimpleKeyGenerator`:

- No parameters: one shared default key.
- One parameter: that parameter if valid.
- Multiple parameters: composite key.

Changing `find(id)` to `find(tenantId,id)` or adding locale shifts key semantics. Use explicit key expressions when scope matters:

~~~java
@Cacheable(
    cacheNames = "productDetails",
    key = "'v4:tenant:' + #p0 + ':locale:' + #p1 + ':p:' + #p2"
)
public ProductSnapshot find(
    String tenantId, String locale, String productId
) {
    return repository.load(tenantId, locale, productId);
}
~~~

Keys constructed via String interpolation need encoding/canonicalization rules so delimiters inside values cannot collide; for sensitive data, avoid raw identifiers in keys/logs. No TTL setting fixes two tenants accidentally sharing a key.

### 13.3. Null caching and negative caching

~~~java
@Cacheable(
    cacheNames = "productDetails",
    key = "#id",
    unless = "#result == null"
)
public ProductSnapshot findMaybe(String id) {
    return repository.findOrNull(id);
}
~~~

`unless` conditionally skips caching null results; providers vary between sentinel-based null storage, disallowing nulls, and configurable options. When "not found" is a reliable DB conclusion and **negative caching** is desired, use an explicit value type (`Found`/`NotFound`) with an appropriate short TTL rather than treating all `null`s alike.

**Never turn exceptions/timeouts into `NotFound`**: unreachable DBs or Redis do not prove an entity is absent. Caching transient outages too long prolongs errors even after the source recovers.

### 13.4. `condition` and `unless` do not teach the provider TTLs

~~~java
@Cacheable(
    cacheNames = "productDetails",
    key = "#id",
    condition = "#id != null",
    unless = "#result == null"
)
public ProductSnapshot find(String id) { /* ... */ }
~~~

`condition` decides cache eligibility for the call, normally evaluated pre-execution; `unless` vetoes storing **the return value** post-execution. Neither defines expiration, max size, memory eviction, or DB-change invalidation.

### 13.5. `sync = true` and concurrent loaders

~~~java
@Cacheable(
    cacheNames = "productDetails",
    key = "#id",
    sync = true
)
public ProductSnapshot find(String id) {
    return repository.load(id);
}
~~~

`sync=true` asks supporting providers to coordinate same-key loads. Never assume all providers support it identically; Spring enforces constraints on combining `sync=true` with other annotation attributes (such as `unless` or multiple caches) depending on framework version.

**Not a distributed lock.** With local Caffeine across 12 pods, each pod still loads a missing key once. When Redis misses simultaneously, the source can receive 12 requests; add L2 coordination or source bulkheads if that load is unacceptable.

### 13.6. Cache errors and fallbacks

A custom `CacheErrorHandler` alters how Spring handles read/write/evict errors compared to defaults. If middleware **swallows Redis timeouts as misses** and invokes loaders unconditionally, a Redis outage turns into DB overload. Swallowing **evict** errors lets stale copies outlive contracts.

Distinguish clearly:

~~~text
CACHE_HIT          -> entry valid per policy, value present.
CACHE_MISS         -> no valid entry on provider.
CACHE_UNAVAILABLE  -> timeout/connection/failover error.
SOURCE_NOT_FOUND   -> DB/source confirmed entity absent.
SOURCE_UNAVAILABLE -> DB/source inconclusive.
~~~

Design retries, timeouts, circuit breakers, and fallbacks per state rather than a blanket "cache fail → query database" rule for all errors.

## 14. Database transactions, `@CacheEvict`, and races providers cannot fix

Caffeine and Redis enforce TTLs and eviction, yet **do not participate atomically in your PostgreSQL transactions**.

### 14.1. Evicting before commit can reload stale data

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant D as Database
    participant C as Cache
    participant R as Reader
    W->>D: BEGIN, UPDATE P123 revision 21
    W->>C: EVICT P123 before COMMIT
    R->>C: GET P123 -> miss
    R->>D: SELECT from committed snapshot
    D-->>R: revision 20
    R->>C: PUT revision 20
    W->>D: COMMIT revision 21
    Note over C: Cache can keep v20 until next invalidation
~~~

If the transaction rolls back, pre-commit eviction also purged the cache needlessly. **Flipping `beforeInvocation` does not synchronize with DB transactions**, since proxy advice order does not equate to transaction commit boundaries.

### 14.2. Post-commit eviction is better yet retains a failure window

A cleaner flow:

~~~text
DB transaction:
    UPDATE product SET revision = 21
    INSERT outbox ProductChanged(revision=21)
    COMMIT both or ROLLBACK both

After COMMIT:
    Relay/CDC publishes event
    Consumer evicts Redis L2
    Fan-out invalidates Caffeine L1 on pods
~~~

**Transactional outbox** persists the event **before commit in the same transaction** as the source update. Post-commit, publishers/relays emit durable events. `@TransactionalEventListener(phase=AFTER_COMMIT)` helps for in-process callbacks, yet if the process dies right after commit before completion, events are lost; durable delivery requires outbox/CDC or equivalent protocols.

### 14.3. Read–invalidate–put: late stale loaders

~~~mermaid
sequenceDiagram
    participant A as Reader A
    participant D as DB
    participant W as Writer
    participant C as Caffeine/Redis
    A->>C: Read K -> miss
    A->>D: Load product K
    D-->>A: snapshot v20
    Note over A: Pauses before put
    W->>D: COMMIT v21
    W->>C: invalidate K
    A->>C: put v20
    Note over C: Old version re-inserted after invalidation
~~~

`@Cacheable` does not track snapshot `sourceRevision`. Neither `Caffeine.maximumSize`, `expireAfterWrite`, nor Redis `entryTtl` blocks a v20 loader writing after a v21 event.

Contract-dependent fixes:

- **Versioned cache keys**: embed trusted revisions/epochs in keys so old loaders write obsolete keys ignored by new readers.
- **Revision watermarks/fencing**: publish paths verify minimum versions and reject lower revisions; checks and puts must be atomic relative to invalidations.
- **Source validation**: verify DB/trusted metadata at decision points when strong consistency is required.
- **Freshness bounds**: where bounded staleness is allowed, TTLs and absolute deadlines cap exposure; never mistake this for strict read-after-write.

In Redis, watermarks stored **only inside the deleted key** vanish on `DEL`/expiry/failover, leaving keys unprotected once gone. Rely on durable lifecycle metadata or source checks.

### 14.4. Updating two cache regions is not atomic

A product update can affect:

~~~text
productDetails[P123]
searchResults[tenant=42,filter=ssd,page=1]
categoryProducts[C17]
recommendations[segment=retail]
~~~

Evicting only `productDetails` never updates `searchResults` or `categoryProducts`. `@Caching(evict=...)` declares multiple regions without creating a distributed transaction across managers. Build **dependency mappings** via domain events or versioned namespaces for complex query dependencies.

### 14.5. Rollbacks must be tested against a real database

~~~text
Given: DB product revision 20 and cache v20.
When: writer UPDATEs revision 21 yet transaction ROLLBACKs.
Then: DB remains v20; cache must never serve v21 as committed state.
~~~

A `@CachePut` executing inside the transaction and publishing pre-commit can cache an **uncommitted value** despite DB rollback. A 30-second TTL merely expires the bad value 30 seconds later rather than preserving correctness when served. Test commit/evict/put protocols in integration setups instead of mocking annotations.

## 15. Caffeine L1 and Redis L2: two TTLs do not add up to accurate freshness

A common architecture:

~~~mermaid
flowchart TD
    Q["API request"] --> A{"Caffeine L1 hit?"}
    A -->|Yes and valid| B["Return local snapshot"]
    A -->|No| R{"Redis L2 hit?"}
    R -->|Yes and valid| P["Populate snapshot into L1"]
    P --> B
    R -->|Miss| L["Source loader with timeout/bulkhead"]
    L --> D["Authoritative database"]
    D --> V["Check revision + freshness"]
    V --> S["Conditionally publish L2"]
    S --> P
    R -->|Redis unavailable| F["Bounded fallback / error per contract"]
~~~

Spring supplies per-provider `CacheManager`s, yet **two separate beans** for Caffeine and Redis do not create the L1→L2 flow above automatically. Build a custom coordinator/adapter or multi-level cache implementation with explicit contracts and tests.

### 15.1. TTL reset across tiers is a trap

~~~text
10:00:00 Redis L2 loads product v20 from source, TTL 120s.
10:01:59 Pod A Caffeine L1 misses, reads v20 from L2.
10:02:00 Redis L2 key expires.
10:02:29 L1 30s TTL (counted from 10:01:59) finally expires.
~~~

If the **source-read freshness budget** is 120 seconds, Caffeine stretched snapshot lifetime to ~149 seconds. Configuring "L1 30s, L2 120s" **does not prove** responses are never over 120 seconds stale.

### 15.2. Carry `sourceRevision` and `freshUntil` across tiers

~~~json
{
  "tenantId": "42",
  "productId": "P123",
  "sourceRevision": 21,
  "sourceReadAt": "2026-12-05T02:00:00Z",
  "freshUntil": "2026-12-05T02:02:00Z",
  "payload": {
    "displayPriceMinor": 450000,
    "currency": "VND"
  }
}
~~~

When promoting from Redis to Caffeine:

~~~text
remaining = freshUntil - trustedNow
effectiveL1Expiry = min(configuredL1Expiry, remaining)
if remaining <= 0:
    do not serve as fresh snapshot
~~~

Timestamps in JSON are illustrative; real apps must pick trusted clocks and account for skew/replication lag. If providers have fixed region TTLs without per-entry expiration, services must **check `freshUntil` when serving** and drop/revalidate expired snapshots instead of trusting fresh L1 TTLs blindly.

### 15.3. L2 invalidation does not propagate to L1 automatically

~~~text
Pod A L1: v20
Pod B L1: v20
Redis L2: v21 after writer update
~~~

While L1 hits, Pods A and B **never query Redis** to notice v21. Use domain event fan-outs, Redis client-side tracking with proper reconnect handling, short L1 TTLs, revision validation, or a combination. Remember Pub/Sub does not replay offline misses, and Streams consumer groups split messages rather than broadcasting to every L1.

### 15.4. Different `CacheManager`s have distinct eviction semantics

Caffeine L1 may evict entries via `maximumSize`, while Redis L2 evicts via `maxmemory`. A key can hit in L1 while missing in Redis, or vice versa. Metrics must distinguish **L1 hit, L1 miss → L2 hit, and L2 miss → source load** rather than reporting one blended hit ratio that hides which tier saves cost.

### 15.5. Failovers and cold memory

When a Redis L2 failover drops keys or 12 pods restart together, **thousands of concurrent L2 misses** occur. `@Cacheable(sync=true)` on Caffeine reduces duplicate work **within one pod**, yet cannot ensure one loader cluster-wide. Enforce source concurrency budgets, single-flight, deadlines, backoff+jitter, and rate-limited hot-set warming so Redis outages never dump all traffic onto the DB.

## 16. Measuring TTL and eviction properly in operations

### 16.1. Four distinct outcomes to separate

~~~text
L1 HIT:
    Caffeine returns value without calling Redis.

L1 MISS -> L2 HIT:
    Caffeine lacks value, yet Redis serves it.

L1 MISS -> L2 MISS -> SOURCE LOAD:
    Both tiers lack entry; repository must execute.

CACHE UNAVAILABLE:
    Connection, serialization, or provider failure;
    never treat as a valid miss by default.
~~~

Lumping misses and unavailable errors into a single "cache miss" hides whether TTL policies cause source load or errors are being masked.

### 16.2. Minimum metrics

| Group | Metric/signal | Operational question |
| --- | --- | --- |
| Spring abstraction | Cache name, get/put/evict calls, selected manager | Are annotations actually running on the right provider? |
| Caffeine | Hits/misses, evictions, estimated size, load success/failure | Do TTL/`maximumSize` balance load and memory? |
| JVM | Retained heap size, allocations/GC pauses, pod restarts | Does local caching inflate p99 via GC/OOM? |
| Redis | Keyspace hits/misses, `used_memory`, evicted/expired keys, command latency | Are keys disappearing from TTL or memory pressure? |
| Redis routing | Timeouts, reconnects, failover duration, replica lag | Are Redis outages misclassified as misses? |
| Source | DB QPS, query p95/p99, active connections, retries | Do expiry/invalidation spikes breach source budgets? |
| Correctness | Stale-age, version mismatches, rejected stale fills | Are caches serving expired snapshots? |
| Invalidation | Domain event lag, failed evicts, local fan-out backlog | Are pods missing source changes? |
| User impact | API p50/p95/p99, error rates | Do new TTL policies improve end-to-end UX? |

For Caffeine, `recordStats()` exposes provider counters; Spring Boot/Micrometer binds cache metrics depending on dependencies, cache visibility, and auto-binding config. Never assume enabling `@Cacheable` automatically exports all metrics, especially with custom `CacheManager`s.

### 16.3. Never confuse expired with evicted

Keys vanish from Redis due to TTL expiration, `maxmemory` eviction, or domain-event `DEL`—all causing misses for different reasons:

- **Expiration:** check whether the chosen TTL is too short.
- **Capacity eviction:** inspect Redis memory budgets and `maxmemory-policy`.
- **Explicit invalidation:** inspect write rates, event fan-outs, and key dependencies.
- **Cache clear/deploy:** inspect warmups, rolling restarts, and concurrency.

`expired_keys` and `evicted_keys` help diagnose Redis nodes, yet do not replace per-region instrumentation since Redis often hosts many regions/workloads.

### 16.4. Estimating two-tier effectiveness

Given request rate `R`, L1 hit ratio `H_1`, and L2 hit ratio **among L1 misses** `H_2`, ignoring refreshes/retries/concurrent duplicate loads:

\[
\mathrm{DBLoads/s} \approx R \times (1-H_1)\times(1-H_2)
\]

For `R=1,000/s`, `H_1=0.80`, `H_2=0.90`:

\[
1{,}000 \times 0.20 \times 0.10 \approx 20
\text{ DB loads/second}
\]

This is only a **design approximation**. Redis timeouts, concurrent hot-key waves, background refreshes, or multi-layer retries raise DB attempts. Conversely, single-flight coalescing makes loader calls lower than logical misses. Measure **requests, misses, loader calls, and source attempts** separately.

### 16.5. TTL tuning is a multi-objective optimization

| Change | Potential benefit | Side effects to measure |
| --- | --- | --- |
| Longer TTL | Higher hit ratio, lower source load | Wider stale window, longer retained memory |
| Shorter TTL | Lower policy max snapshot age | Higher source QPS, miss latency, stampedes |
| Larger max size | Retains more hot keys | Higher JVM heap/Redis memory |
| Smaller size cap | Lower memory footprint | Higher evictions/DB QPS/p99 |
| Prewarm hot keys | Lower first-request latency | DB load bursts if unthrottled |
| Event-driven eviction | Cuts post-update staleness | Fan-out rates, races, and replay overhead |

When comparing two TTLs, keep **workload, read/write distribution, key skew, pod count, and freshness contract** constant. Never compare off-peak and peak hours to declare one policy superior.

### 16.6. Alert on outcomes, not just parameters

"Caffeine TTL = 30 seconds" is a configuration parameter, not an SLO. SLOs look like:

~~~text
API p99 <= committed latency budget.
Stale product display age <= business freshness budget.
DB source QPS <= dependency protection cap.
Heap usage/GC pauses <= pod capacity budget.
Redis evictions and cache misses do not trigger retry storms.
Revoked permissions are never decided solely from stale cache.
~~~

Never use raw product IDs, user IDs, or cache keys as per-request metric labels: high cardinality and data-leak risks. Stick to cache region, provider, status, shard/zone, and error category; inspect specific keys via controlled sampled logs/traces.

## 17. Testing TTL and eviction: fake tickers and real Redis

### 17.1. Test A — Caffeine expiration after write

JUnit 5 example using a fake ticker to avoid real wall-clock waiting:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class CaffeineTtlTest {
    @Test
    void expiresAfterThirtySecondsOfWriteTime() {
        AtomicLong fakeNanos = new AtomicLong();
        Cache<String, String> local = Caffeine.newBuilder()
            .ticker(fakeNanos::get)
            .maximumSize(100)
            .expireAfterWrite(30, TimeUnit.SECONDS)
            .build();

        local.put("P123", "revision-12");
        assertEquals("revision-12", local.getIfPresent("P123"));

        fakeNanos.addAndGet(TimeUnit.SECONDS.toNanos(29));
        assertEquals("revision-12", local.getIfPresent("P123"));

        fakeNanos.addAndGet(TimeUnit.SECONDS.toNanos(2));
        assertNull(local.getIfPresent("P123"));
    }
}
~~~

This tests **logical expiry on read**, rather than asserting `estimatedSize()` hits zero at the exact nanosecond. Caffeine performs physical cleanup via maintenance cycles.

### 17.2. Test B — expire-after-access differs from expire-after-write

~~~text
1. Cache A configured with expireAfterWrite=30s.
2. Cache B configured with expireAfterAccess=30s.
3. Put K into both at t=0.
4. Read K every 10s until t=60s.
5. Cache A expires at the write deadline.
6. Cache B keeps hitting because each read resets the idle interval.
~~~

What this proves: `expireAfterAccess` imposes no hard age cap on **hot values**.

### 17.3. Test C — Redis TTL on real cache entries

In **test/local Redis** (never production):

~~~redis
SET lab:ttl:P123 "v12" EX 3
TTL lab:ttl:P123
GET lab:ttl:P123
~~~

Once wall-clock time passes expiration and Redis processes the key, `GET` returns nil. In Spring `RedisCacheManager` integration tests:

1. Configure a short TTL on `productDetails` for testing.
2. Call the method via **Spring proxy**; assert loader runs once.
3. Call again before expiry; assert hit and loader skipped.
4. Call after expiry; assert loader runs anew.
5. Verify physical Redis key/TTL using matching serializer/prefix or configured adapter metrics rather than guessing key names.

**Avoid long sleeps in unit tests** when provider fake tickers exist. Redis TTL tests are integration tests against real servers or time-controlled setups; avoid brittle millisecond-tight assertions.

### 17.4. Test D — capacity eviction rather than TTL

~~~text
Given:
  Caffeine maximumSize=100, TTL=1 hour.
When:
  Write 100 hot keys and read them under a defined workload.
  Write 10,000 more long-tail keys.
Then:
  Cache does not retain all 10,100 logical keys unboundedly.
  Monitor eviction counts, hit ratios, and source loads.
~~~

Never assert **which exact key** is evicted in strict FIFO/LRU order unless the provider guarantees it. Admission/eviction policies adapt to frequency/maintenance; verify provider-level invariants and workload outcomes.

### 17.5. Test E — two cache regions do not share TTLs

~~~text
Given:
  productDetails expireAfterWrite=30s.
  categoryNames expireAfterWrite=15m.
When:
  Store one entry in each region at t=0.
  Advance fake provider clock to t=31s.
Then:
  productDetails stops serving the old entry as a hit.
  categoryNames remains a valid hit unless evicted/invalidated.
~~~

If tests wrap two Caffeine instances inside Spring `SimpleCacheManager`, inject fake tickers **into each Caffeine instance** for deterministic checks. Calling a mocked service outside the Spring proxy fails to prove region configs were used.

### 17.6. Test F — `@CacheEvict` on exact keys

~~~text
1. Call find(tenant=42, id=P123) 1st time -> repositoryCalls=1.
2. Call find again -> repositoryCalls still =1.
3. Call invalidate(tenant=42,id=P123) via Spring proxy.
4. Call find again -> repositoryCalls=2.
5. Verify P124 and tenant=99 remain untouched.
~~~

If reads use `SimpleKey(tenant,id)` while evicts use a custom `String`, step 4 keeps returning the stale cached value. That is a **cache key mismatch**, not a TTL failure.

### 17.7. Test G — `beforeInvocation` and exceptions

~~~text
Given: cache holds K = v12.
Case 1: @CacheEvict(beforeInvocation=false), method throws exception.
Expected: not deleted along default post-success path.

Case 2: @CacheEvict(beforeInvocation=true), method throws exception.
Expected: eviction already requested before method ran.
~~~

Test with **real providers** to verify ordering and eviction failure paths. With Redis especially, eviction network errors trigger exceptions or custom `CacheErrorHandler` paths.

### 17.8. Test H — DB rollback must never publish uncommitted data

~~~text
1. DB product revision 20, Redis/Caffeine hold revision 20.
2. Start transaction: UPDATE product revision 21.
3. Inject failure forcing ROLLBACK.
4. Assert DB remains revision 20.
5. Assert cache never serves revision 21 as committed state.
~~~

If `@CachePut` runs prematurely before rollback, this test catches it. If an early `@CacheEvict` misses, readers reload v20; that does not violate revisions, yet wastes load and opens a race if writers commit right after.

### 17.9. Test I — read–invalidate–put

~~~text
Reader A cache-misses, reads DB revision 20.
Pause A before cache publish step.
Writer B commits DB revision 21 and emits invalidation.
Handler invalidates K.
Release A to put snapshot revision 20.

Assert per contract:
  If stale-fill after events is forbidden, publishing v20 must be rejected,
  or new readers must never resolve old revision keys.
~~~

Use latches/barriers or fault-injecting adapters for deterministic schedules. **Never rely on `Thread.sleep()` hoping a race manifests.** Assert returned response revisions, not just "current cache size".

### 17.10. Test J — Redis failover and source protection

~~~text
1. Redis L2 holds a hot set; pod Caffeine L1s are warm.
2. Inject Redis timeouts/connection drops or replica promotion in lab.
3. Observe L1 misses, DB attempts, retries, and connection pool saturation.
4. When Redis recovers, verify snapshot revisions and stale age.
5. Assert source load concurrency/retry budgets stayed within caps.
~~~

Test a scenario where Redis restores an older snapshot: DB is at revision 21 while Redis returns an unexpired v20. Tests must prove `sourceRevision`/`freshUntil`/validation policies reject stale data rather than merely checking `PING` succeeds.

### 17.11. Test K — concurrency with `@Cacheable(sync=true)`

~~~text
Given:
  Caffeine provider supports per-key sync loading.
  K is uncached.
When:
  100 threads concurrently call the same proxied @Cacheable method for K.
Then:
  Within one cache instance, does not spawn 100 identical source loads
  just for one key miss when the loader succeeds.
Next:
  Run across 8 pods to prove scope does not span the cluster automatically.
~~~

Count **per-JVM** source loads against your exact provider and framework version. If loaders throw or keys get invalidated continuously, reloads happen; never assert "loads once for the lifetime of the app".

### 17.12. Test L — invalidating multiple cache regions

~~~text
1. Cache productDetails[P123] and searchResults[query=ssd,page=1].
2. DB commit modifies P123, altering search membership.
3. Consumer evicts productDetails P123 and related search results.
4. Inject an evict failure between the two regions.
5. Verify retry/reconciliation/version strategies for the remaining stale region.
~~~

Never assume `@Caching(evict=...)` creates an atomic transaction across Caffeine, Redis, and search indexes. Test failure paths instead of only happy paths where every evict succeeds.

## 18. Diagnosing when TTL/eviction appears "not working"

### 18.1. Diagnostic decision tree

~~~mermaid
flowchart TD
    A["Cache serves overly stale data / never expires?"] --> B{"Does method cross Spring interceptor?"}
    B -->|No / unclear| P["Check @EnableCaching, proxies, self-invocation"]
    B -->|Yes| C{"Which CacheManager/CacheResolver runs?"}
    C -->|ConcurrentMapCache| M["No automatic TTL; switch to fitting provider"]
    C -->|Caffeine| F["Check expireAfterWrite/Access, region, ticker"]
    C -->|Redis| R["Check RedisCacheConfiguration, prefix, key TTL"]
    C -->|Other provider| O["Check expiry policy and provider contract"]
    F --> V{"Is source snapshot still within freshness budget?"}
    R --> V
    M --> V
    O --> V
    V -->|No| I["Add event/revision/freshUntil guards"]
    V -->|Yes| S["Measure hits/misses, evictions, p99, and source QPS"]
~~~

### 18.2. Scenario: Boot TTL configured yet keys never expire

Check in order:

1. Is the active bean really **Boot's auto-configured `RedisCacheManager`**? Did a custom bean override it?
2. Does the region name on the method match the one configured?
3. Did the call cross the proxy and actually cache an entry?
4. Which prefix/serializer formed the physical Redis key? Are you checking the wrong key in `redis-cli`?
5. Does other code use `StringRedisTemplate` to overwrite the same physical key with no TTL?
6. Did an operation call `PERSIST`, `SET` without expiry, or shift key formats dropping the deadline?
7. Does the Redis key actually exist with `TTL == -1`, or is it gone (`-2`)?

Never edit YAML TTL expecting a manually coded `CacheManager` bean to pick it up unless that bean reads those properties.

### 18.3. Scenario: Caffeine evictions spike despite long TTL

With `maximumSize(1_000)` under a workload of 100,000 distinct keys and a hot set > 1,000, the provider evicts well before TTL. Inspect `evictionCount` and key distributions; long TTLs never compensate for undersized capacity.

Conversely, with `expireAfterAccess(10m)` and a hot key read every second, that key survives indefinitely even after DB updates. Use `expireAfterWrite`, event invalidation, or source version checks per freshness rules.

### 18.4. Scenario: `@CacheEvict` called yet reads keep hitting

Common causes:

- Invalidation method called internally within the same bean, bypassing the proxy.
- `cacheNames` mismatch between `@Cacheable` and `@CacheEvict`.
- Mismatched key expressions: `SimpleKey` vs. `String`, omitted tenant/locale.
- Evicting on Manager A while reading from Manager B.
- Redis L2 evicted while Caffeine L1 retains old snapshot.
- In-flight requests repopulate stale copies post-invalidation.
- Transaction/callback/event failures or delivery lag.
- `condition` blocked eviction, or custom `CacheErrorHandler` swallowed failures.

Never rush to add `allEntries=true` to "fix" a key mismatch. Clearing entire regions risks stampedes and harms unrelated tenants.

### 18.5. Scenario: high cache hit ratio yet slow API

Caffeine read hits are cheap, yet APIs remain slow when:

- Payloads are huge and serialization/DTO mapping burns CPU.
- Caching lives in Redis, not local RAM; every hit pays network RTT.
- Provider lacks connection pool/channel capacity.
- Requests pile up waiting on one loader for a recently expired hot key.
- Heap/GC pauses inflate p99.
- The app runs extra uncached queries outside the cached method.

Measure **end-to-end latency**, cache get/put/evict timings, and source QPS. Nanosecond `map.get()` microbenchmarks do not reflect API p99.

### 18.6. Short runbook when swapping cache providers

~~~text
1. Record the active provider before and after the change.
2. Verify actual region names, serializers, keys, and TTL/expiry.
3. Measure per-region hits/misses and loader call counts.
4. Distinguish expiration vs. capacity eviction.
5. Verify correctness: revisions, freshUntil, tenant isolation.
6. Trigger a DB update and watch invalidations across all pods.
7. Test pod restarts/Redis outages and verify DB QPS and p99.
8. Sign off only when both SLOs and business freshness pass.
~~~

Never run `FLUSHALL`/`FLUSHDB` on production to test TTLs or swap providers; use test namespaces and controlled fault injection.

## 19. Practice exercise: choosing TTL and eviction across cache regions

### 19.1. Context

An e-commerce system runs **8 Spring Boot pods**, with PostgreSQL as the source of truth. Currently all services share:

~~~java
@Bean
CacheManager cacheManager() {
    return new ConcurrentMapCacheManager(
        "productDetails", "categoryNames",
        "searchResults", "availability"
    );
}
~~~

Each pod accumulates ~150,000 cached entries per day. Product details and search results stay stale too long; heap grows until GC pauses spike. The team wants Caffeine L1, optionally backed by Redis L2 for frequently shared keys across pods.

Exercise assumptions:

| Data type | Read/write profile | Illustrative freshness contract | Consequence if wrong |
| --- | --- | --- | --- |
| Product description | Read-heavy, rare writes | Max 60s stale from source read | UI displays outdated info |
| Display price | Read-heavy, flash-sale writes | Max 5s stale in UI | Old price displayed; checkout still checks DB |
| Category names | Read-heavy, rare changes | Max 15m stale | Category labels lag |
| Search results | High query variance, write/index updates | Max 20s stale | New/hidden products linger in results |
| Checkout availability | Write/read contention | Requires exact source transaction at checkout | Overselling stock |

**These budgets are hypothetical learning inputs**, not universal defaults. For availability or access control, never assume short TTLs suffice to uphold strict invariants.

### Task A — classify responsibilities

For each row, decide:

1. Should it be cached in the JVM at all?
2. If cached, which provider fits and why?
3. Do separate cache regions clarify policies?
4. Which TTLs bound **time since cache write**, and which deadlines track **`sourceReadAt`**?
5. How to size `maximumSize`/`maximumWeight` within memory budgets?
6. On DB updates, which events invalidate entries or derived query caches?

Initial experimental layout:

| Region | Caffeine L1 | Redis L2 | Additional policy |
| --- | --- | --- | --- |
| Product description | 20s write TTL, size cap | TTL ≤ 60s | Carry `freshUntil`, domain events on change |
| Display price | 2s write TTL, size cap | TTL ≤ 5s | Check revisions; checkout queries source |
| Category names | 5m write TTL | TTL ≤ 15m | Invalidate on rename |
| Search results | 5s write TTL, tight cap | TTL ≤ 20s | Canonicalize query keys, invalidate query dependencies |
| Checkout availability | Bypass cache or advisory hint only | Never authoritative source | DB transactions/conditional stock updates |

These numbers are **proposals to benchmark**, not automatic proof of hard freshness budgets. When L1 reads a near-expired L2 snapshot, still enforce `freshUntil`; tier TTLs never sum into allowed staleness.

### Task B — switch providers and define regions

Implement in your lab project:

1. Define a `SimpleCacheManager` with three Caffeine regions, each with its own TTL and size cap.
2. Or define a `RedisCacheManager` using `withInitialCacheConfigurations(...)` for those names.
3. Confirm `@Cacheable(cacheNames=...)` resolves the intended manager.
4. Make values immutable with `sourceRevision`, `sourceReadAt`, and `freshUntil`.
5. Include tenant/locale/currency/feature variants in keys whenever payloads vary.
6. Verify service calls cross Spring proxies; avoid self-invocation in tests.

**Never copy a Redis TTL config into Caffeine expecting identical behavior.** Write distinct expectations per provider.

### Task C — test hits, misses, expiry, and capacity

Run scenarios:

~~~text
T1: Request product P123 1st time -> repositoryCalls = 1.
T2: Request P123 2nd time before TTL -> repositoryCalls still = 1.
T3: Advance fake ticker past Caffeine TTL -> next request reloads.
T4: 100,000 distinct search keys -> verify capacity eviction and heap.
T5: Short Redis TTL test -> after expiry, @Cacheable reloads.
T6: Controlled Redis memory pressure -> keys can vanish before TTL.
T7: Redis unavailable -> misses do not flood DB unboundedly.
~~~

Collect cache hit/miss, actual loader counts, DB QPS, Redis GET rate, JVM heap/GC, and API p95/p99. A policy raising hit rate while increasing expired responses **fails**.

### Task D — test transactions and invalidation

~~~text
T8: Writer commits revision 21 -> productDetails v20 must expire/invalidate.
T9: Writer rolls back revision 22 -> never publish v22.
T10: Reader reads revision 20, paused;
     writer commits v21 and invalidates;
     reader resumes to put v20 -> verify stale-fill guard.
T11: Writer changes product category -> searchResults/category views
     must also invalidate or use versioned representations.
T12: Pod B offline when domain event fires -> verify reconnect/revalidate/TTL policy.
~~~

Assert more than HTTP 200. Verify **`sourceRevision`, freshness deadlines, local and Redis cache state, and source QPS**.

### Task E — compare before/after performance

| Metric | Prior `ConcurrentMapCache` | Post-change Caffeine/Redis |
| --- | --- | --- |
| API p50/p95/p99 | Measure on standard workload | Measure on identical workload |
| Cache hit/miss | Instrument manually if stats lacking | Enable Caffeine stats and measure Redis |
| Retained heap / GC pauses | Baseline | Verify capacity policy |
| Redis GET QPS | N/A or prior baseline | Measure remote load |
| DB QPS/load concurrency | Baseline | Measure misses, TTL, invalidation, retries |
| Stale response age | Measure from source metadata | Must remain within budget |
| Expired/evicted entry counts | Unsupported automatically by provider | Measure per provider |
| Fault recovery | Test restart | Test Redis failover/pod restart |

If Caffeine caps are too small, Redis GETs climb; if Redis TTL is too short, DB QPS climbs; if TTL is too long, freshness breaks. **A sound answer** is measured and tuned to workload needs, never a universal TTL number.

### Task F — write an architectural decision record (ADR)

Draft a concise ADR answering:

~~~text
Decision:
  L1 cache provider, L2 provider, cache region configurations.

Why:
  Read/write ratio, acceptable staleness, source cost, heap budget.

Contract:
  Source of truth, sourceRevision, freshUntil, cache keys,
  expired/evicted/missing/unavailable semantics.

Failure handling:
  DB rollback, invalidation lag, stale loaders, Redis outage,
  pod restart, multi-tenant isolation.

Measurements:
  Hit/miss, p99, DB QPS, stale age, heap/GC, Redis memory.

Trade-offs:
  Complexity, cost, retry policy, and residual stale windows.
~~~

An ADR lets future operators understand why a 5-second TTL was chosen for display prices instead of raising it to 5 minutes just to boost hit rates.

## 20. Checklist, common misconceptions, and self-check questions

### 20.1. Pre-deployment cache provider checklist

| Check | Question |
| --- | --- |
| Spring activation | Is caching enabled and do calls cross the interceptor/proxy? |
| Actual `CacheManager` | Are you running `ConcurrentMapCache`, Caffeine, Redis, or another provider? |
| Cache names | Do annotation region names match manager and policies? |
| Cache keys | Are tenant, locale, currency, schema version, and auth scope complete? |
| Provider TTL | Are `expireAfterWrite`/`entryTtl`/expiry policies right for this version and bean? |
| TTL semantics | Measured from cache put, source read, or source commit? |
| Absolute deadline | Do values carry `freshUntil`/revision when stale budgets require it? |
| Capacity | Measured Caffeine max size/weight and Redis `maxmemory`/eviction policies? |
| Null/NotFound | Separated missing data, negative cache, and timeouts? |
| Evict | Does `@CacheEvict` match key, region, manager, and timing? |
| All entries | Accounted for full-region clear cost and stampede risks? |
| Transactions | Do DB writes and evict/put uphold commit/rollback semantics? |
| Async/failures | Do sources have timeouts/bulkheads/retry budgets; are cache errors un-swallowed? |
| Multi-pod | Does L1 invalidation have fan-out/replay/TTL fallbacks? |
| Multi-tier | Does promoting Redis L2 into Caffeine L1 avoid resetting source age? |
| Race handling | Can in-flight loaders stale-fill after invalidation? |
| Metrics | Measured hits/misses, expirations/evictions, DB QPS, p99, stale age, and heap/GC? |
| Fault testing | Tested Redis loss/failover, pod restarts, DB rollbacks, and missed events? |

### 20.2. Misconceptions to eliminate

1. **"`@Cacheable` defaults to a 5-minute TTL."** Standard annotations guarantee no universal TTL; inspect the provider.
2. **"`ConcurrentMapCacheManager` automatically evicts when heap fills."** It lacks dedicated size/weight eviction policies like Caffeine.
3. **"`@CacheEvict` behaves identically to `maximumSize` eviction."** One is application invalidation; the other is capacity eviction.
4. **"Caffeine `expireAfterAccess` bounds hot-value age."** No; continuous reads extend the inactivity deadline.
5. **"`refreshAfterWrite` refreshes every key every N seconds automatically."** No; refresh depends on loading-cache support and reads.
6. **"Setting `spring.cache.redis.time-to-live` changes TTL on every `CacheManager`."** No; it only applies within matching Boot auto-configuration.
7. **"Redis `entryTtl(30s)` guarantees keys stay for 30s."** No; Redis eviction, invalidation, or failover can drop keys early.
8. **"Redis TTL resets on every `GET`."** Not by default; time-to-idle/`GETEX` needs explicit support/config.
9. **"`allEntries=true` deletes a pattern-matched subset of keys."** No; it targets the whole cache region per provider.
10. **"`beforeInvocation=false` definitely runs after DB commit."** Never assume; verify transaction boundaries and proxy ordering.
11. **"`@CachePut` writes only the freshest snapshot."** No; lagging replicas or stale loaders can return older revisions.
12. **"Spring `@Caching` creates a transaction across Redis and Caffeine."** No; operations are not atomic across providers.
13. **"Two `CacheManager`s for Caffeine and Redis automatically form two tiers."** No; you need an explicit coordinator or multi-tier implementation.
14. **"L1 TTL 30s + L2 TTL 120s guarantees snapshots are at most 120s stale."** False if L1 copies near-expired L2 entries with a fresh TTL.
15. **"`sync=true` is a distributed lock."** No; scope depends on the cache provider.
16. **"High hit ratio proves data is right."** No; verify `sourceRevision` and freshness contracts.

### 20.3. Self-check questions

1. Which operations does the Spring Cache abstraction actually handle, and where do TTL policies come from?
2. Why can the same `@Cacheable` keep entries forever in `ConcurrentMapCache` yet expire them in Caffeine?
3. How do `expireAfterWrite` and `expireAfterAccess` differ for continuously read hot keys?
4. When a cache configures both TTL and `maximumSize`, can keys be removed before TTL expires?
5. What extra component does `maximumWeight` require, and why doesn't it automatically equal retained heap bytes?
6. Does `refreshAfterWrite` run on caches lacking an appropriate loader?
7. Which keys does Redis `entryTtl` govern, and which layer manages `maxmemory-policy`?
8. When Spring Boot has a custom `CacheManager` bean, why might auto-config TTL properties be ignored?
9. How do you configure distinct TTLs for `productDetails` and `categoryNames` inside one manager?
10. How do `@CacheEvict(beforeInvocation=true)` and default behavior differ when a method throws an exception?
11. Why might `@CacheEvict` after a successful method still fail to run after DB commit?
12. How does `@CachePut` differ from `@Cacheable` regarding whether the method runs on a cache hit?
13. If a Redis L2 key updated to revision 21, why can Pod A still hit revision 20 in Caffeine L1?
14. If a Redis snapshot is 119 seconds old and the freshness budget is 120 seconds, should L1 receive a fresh 30-second TTL?
15. Why can a revision-20 loader still put after a revision-21 invalidation event?
16. How can Spring proxy self-invocation prevent cache annotations from running?
17. Why must Redis timeouts never be treated unconditionally as `NotFound` or cache misses?
18. When a source update affects both product details and search results, how should invalidation work?
19. Which tests verify TTL, eviction, rollbacks, stale fills, and failovers on the real provider?
20. Which metrics prove a caching policy cuts latency/source QPS without exceeding heap and stale budgets?

### 20.4. Conclusion

**Spring Cache standardizes how applications access caches, not the lifecycles, TTLs, and eviction mechanics of every library.** `ConcurrentMapCache` is simple yet never auto-expires; Caffeine provides configurable expiration, capacity caps, and loading/refresh; Redis brings key TTLs, `maxmemory` eviction, and distributed failure modes; JCache/Ehcache bring their own expiry/resource policies. `@CacheEvict` is **application-triggered invalidation**, not automatic memory-pressure eviction.

When implementing **DATA_CACHING**, verify the active cache provider and region, derive TTLs from freshness contracts, bound capacity, carry `sourceRevision`/`freshUntil` across tiers, align invalidation with DB commits, and shield sources from stampedes. Declare a policy successful only after testing real providers and measuring **cache hits/misses, expirations/evictions, p95/p99, DB QPS, heap/GC, and stale reads**—reducing latency and source load while keeping correctness, freshness, and capacity under control.
