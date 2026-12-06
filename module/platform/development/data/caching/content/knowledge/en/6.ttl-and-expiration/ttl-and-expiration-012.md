# Auditing Cache Entries Without an Expiration Time

> **Chapter:** TTL and Expiration  
> **Module:** `DATA_CACHING`

## 1. Problem: Does a Key Living Forever Mean the Cache Works Well?

Suppose `GET /products/P42` reads product prices from Redis. On the first run, the app fetches **100,000 VND** from the database and writes it to Redis. Two weeks later, the database price changed to **120,000 VND**, yet the API still returns 100,000 VND from cache. When checked:

```redis
TTL catalog:product:P42
```

Redis returns `-1`: the key **exists with no expiration time**. Without successful invalidation or version checks, the cache can hold stale values indefinitely, even though hit rate and latency look spotless.

In the **DATA_CACHING** module, the goal is not only reducing latency and source load, but controlling **correctness, freshness, and capacity**. Therefore, an entry without TTL must be **detected, explained, risk-assessed, and tested across update/delete paths**. This is essential practice when working with cache keys, TTL, eviction, invalidation, stampede prevention, distributed caching, Caffeine, Redis, or Spring Cache.

### Learning Objectives

After this lesson, you can:

1. Distinguish **no TTL**, **long remaining TTL**, **near-expiry TTL**, **non-existent key**, **evicted entry**, and **invalidated entry**.
2. Use Redis `TTL`/`PTTL` to identify keys without expiry; understand operations that can accidentally strip TTL.
3. Inspect Caffeine and Spring Cache, where missing expiration config creates entries that live until removed for other reasons.
4. Establish policies for data allowed to cache indefinitely, data required to expire, and data requiring version-based invalidation.
5. Design tests against stale data, memory growth, and bugs when caches scale across multiple instances.

## 2. Exact Definition: What Does "No Expiration" Mean?

A cache entry **with no expiration** (non-expiring / no TTL) has no automatic **time-based** expiry condition under the active configuration. It can still disappear for other reasons, such as:

- The application calling `DEL`, `UNLINK`, `invalidate()`, or `@CacheEvict`.
- The provider evicting keys upon hitting entry count, weight, or memory limits.
- Cache/process restarts where data is not restored per storage config.
- Key overwrites, operational deletions, or namespace changes.
- Another policy, such as weak/soft references on supporting providers, allowing removal.

Thus **"no TTL" is not synonymous with "guaranteed to exist forever."** It expresses a time-constraint property, not a data-durability guarantee.

| State | Served as Cache Hit? | Time-Based Expiration? | Watch Out For |
| --- | --- | --- | --- |
| Key with positive TTL | Yes, if not removed and data is eligible | Yes | Data can still go stale before expiring |
| Key without TTL | Yes, if key remains and not invalidated | No | Can stay stale long-term; can grow capacity |
| Key past TTL | No on normal read paths | Past deadline | Physical cleanup can lag behind logical expiration |
| Evicted key | No | May or may not have had TTL | Capacity eviction does not prove key was stale |
| Non-existent key | No | Not applicable | Distinguish never cached, deleted, evicted, or expired |

**TTL is not an absolute freshness contract.** An entry with a 60-second TTL can go stale right after loading if the database mutates at second one. Without TTL, long-term staleness becomes even likelier if invalidation isn't guaranteed.

### 2.1. Read Path of a Non-Expiring Entry

```mermaid
flowchart TD
    A[Client reads key] --> B{Key in cache?}
    B -- Yes --> C[Return cached copy]
    B -- No --> D[Loader reads source]
    D --> E[Write cache]
    E --> F{Attach TTL per policy?}
    F -- Yes --> G[Entry has expiration]
    F -- No --> H[Entry has no time-based expiry]
    C --> I{Did source change?}
    I -- Yes, not invalidated --> J[Risk returning stale copy]
    I -- No --> K[Valid response per known version]
```

On the hit path, the loader does not automatically recheck the source simply because data has lived a long time. If the app must read fresh copies after writes, design invalidation, version checks, refreshes, or direct authoritative source reads.

## 3. Redis: Detecting Keys Without Expiry

Redis has two most useful commands to check key lifetimes:

```redis
TTL catalog:product:P42
PTTL catalog:product:P42
```

- `TTL` returns remaining time in **seconds**; positive or `0` means the key exists and approaches expiration.
- `PTTL` returns remaining time in **milliseconds**, helpful when inspecting short-TTL keys.
- `-1` means **the key exists and has no expiration** when the command runs.
- `-2` means **the key does not exist** per lookup, whether never written, deleted, evicted, or expired.

**Do not confuse `-1` with `-2`**: some programs lump both into "negative values" and mishandle them. Furthermore, `TTL = 0` does not mean no TTL; it can mean less than one second remains before expiry.

### 3.1. Experimenting on Redis with a Dedicated Namespace

Run these commands on a Redis **dedicated to development/testing**, using namespace `lesson:ttl:` to avoid colliding with app keys:

```redis
# Key without TTL:
SET lesson:ttl:permanent "v1"
TTL lesson:ttl:permanent
# Expected: -1

# Key with 30-second TTL:
SET lesson:ttl:temporary "v1" EX 30
TTL lesson:ttl:temporary
# Expected: 0 to 30 depending on check timing

# Non-existent key:
TTL lesson:ttl:missing
# Expected: -2

# Clean up exact test keys afterward:
DEL lesson:ttl:permanent lesson:ttl:temporary
```

Lines starting with `#` are comments explaining operations; if your command runner rejects comments, strip them. Never run `KEYS *` or `FLUSHALL` on production Redis to perform this check.

### 3.2. When Does a Key Accidentally Become No-TTL?

**Case A: Initially written without an expiration.**

```redis
SET lesson:ttl:item "v1"
TTL lesson:ttl:item
# -1: SET lacked EX/PX/EXAT/PXAT
```

**Case B: Overwriting a key strips the old expiration.**

```redis
SET lesson:ttl:item "v1" EX 60
TTL lesson:ttl:item
# Positive remaining seconds

SET lesson:ttl:item "v2"
TTL lesson:ttl:item
# -1: standard SET overwrite drops previous TTL
```

To preserve existing TTL when overwriting with `SET`, Redis provides `KEEPTTL`:

```redis
SET lesson:ttl:item "v3" EX 60
SET lesson:ttl:item "v4" KEEPTTL
TTL lesson:ttl:item
# TTL remains; does not turn into -1
```

`KEEPTTL` retains the **existing** deadline and does not create one: applied to an entry without expiry, it stays without expiry. To set a fresh expiration on write, use `EX` or `PX` matching the contract.

**Case C: An explicit operation strips expiration.**

```redis
SET lesson:ttl:item "v5" EX 60
PERSIST lesson:ttl:item
TTL lesson:ttl:item
# -1: PERSIST removed the key's expiration

DEL lesson:ttl:item
```

`PERSIST` returns `1` if timeout was removed and `0` if unchanged; interpret responses alongside key existence and expiry state. Never run `PERSIST` on live app keys just to "try it out" in production.

### 3.3. Do Not Equate Sliding TTL with "No TTL"

A key continuously having its expiration renewed can **go a very long time without expiring**, yet differs from `TTL = -1`:

- Standard `GET` does not extend Redis TTL.
- The app can proactively use `EXPIRE` or `GETEX` with TTL-reset options to renew on access.
- If every request renews, a hot key almost always keeps a positive TTL; once accesses stop, it can expire.
- A `TTL = -1` key has no time limit whatsoever until given an expiration or deleted.

Therefore, inspect **both how the app writes and reads keys**, not just a single `TTL` snapshot.

## 4. Caffeine: What Happens Without Expiration Config?

Caffeine is a local cache per Java process. A cache with `maximumSize` yet **no `expireAfterWrite`, `expireAfterAccess`, or `expireAfter`** will not expire entries by time. Entries can still be removed by size eviction, `invalidate`, or other configured factors.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;

Cache<String, ProductView> products = Caffeine.newBuilder()
    .maximumSize(10_000)
    .recordStats()
    .build();

products.put("P42", productView);
ProductView result = products.getIfPresent("P42");
```

Here `productView` and `ProductView` are application data/types. `maximumSize(10_000)` **caps target entry count**, not entry lifetime in minutes or heap bytes. Upon hitting capacity, Caffeine may evict valid entries, including no-TTL entries.

To enable time-based expiration, configure it explicitly:

```java
Cache<String, ProductView> products = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();
```

This snippet assumes `import java.time.Duration;`. `expireAfterWrite` expires after duration from last creation or write/replacement; read hits do not renew it. `expireAfterAccess` is a different policy that can retain hot keys long under steady reads.

### 4.1. Testing "No TTL" with a Simulated Clock

You do not need to wait hours to verify whether an entry stays time-valid. Use a `Ticker` in tests:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Ticker;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import static org.junit.jupiter.api.Assertions.*;

AtomicLong nowNanos = new AtomicLong();
Ticker ticker = nowNanos::get;

Cache<String, String> noExpiry = Caffeine.newBuilder()
    .ticker(ticker)
    .maximumSize(100)
    .build();

Cache<String, String> expires = Caffeine.newBuilder()
    .ticker(ticker)
    .maximumSize(100)
    .expireAfterWrite(Duration.ofHours(1))
    .build();

noExpiry.put("P42", "v1");
expires.put("P42", "v1");

nowNanos.addAndGet(TimeUnit.DAYS.toNanos(2));
assertEquals("v1", noExpiry.getIfPresent("P42"));
assertNull(expires.getIfPresent("P42"));
```

This is an illustrative JUnit 5 test body; place it inside a test method with Caffeine/JUnit dependencies to execute. The model only tests **logical time** differences without evictions or other mutations. It does not prove no-TTL entries survive rising memory pressure or stay in heap after invalidation.

### 4.2. Notes When Using `LoadingCache`

`LoadingCache.get(key)` invokes the loader when the key **is absent**, evicted, or expired (if expiration exists). If an entry loaded **without TTL** remains present, the loader does not rerun merely because source data changed.

```text
Attempt 1: cache.get("P42") → miss → loader reads DB v1 → stores v1
DB: updates to v2
Attempt 2: cache.get("P42") → hits v1, skips loader
Attempt 3 hours later: if entry still exists → may keep hitting v1
```

Solutions must match freshness needs: `invalidate` on write, finite expiration, controlled refresh, version guards, or authoritative source reads at critical steps. With Caffeine across four JVMs, **invalidation on one JVM does not delete entries in the other three JVMs**.

## 5. Spring Cache: Annotations Do Not Add TTL Automatically

`@Cacheable` describes reading through cache and storing results when the method executes on miss. The annotation itself specifies no universal TTL across providers.

```java
@Service
public class CatalogQueryService {
    private final ProductRepository repository;

    public CatalogQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "catalogProducts", key = "#id")
    public ProductView getById(String id) {
        return repository.loadView(id);
    }
}
```

`ProductRepository` and `ProductView` are application types; the example assumes caching is enabled and a `CacheManager` is configured. If the backing cache is Caffeine without expiration, or Redis configured with **infinite/no-expiry** TTL, entries can persist according to provider behavior. Never assume "having `@Cacheable` gives keys a default timeout."

### 5.1. Example Explicit TTL for Caffeine via Spring

```java
@Configuration
@EnableCaching
public class CaffeineConfig {
    @Bean
    public CaffeineCacheManager cacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager("catalogProducts");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofMinutes(5)));
        return manager;
    }
}
```

This is a configuration class example; add Spring and Caffeine imports. TTL configuration here lives in the Caffeine provider. If the app has multiple `CacheManager`s, check which manager the `@Cacheable` method actually uses.

### 5.2. Example Explicit TTL for Redis via Spring Data Redis

```java
@Configuration
@EnableCaching
public class RedisCachingConfig {
    @Bean
    public RedisCacheManager cacheManager(RedisConnectionFactory connectionFactory) {
        RedisCacheConfiguration config =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofMinutes(5));

        return RedisCacheManager.builder(connectionFactory)
            .cacheDefaults(config)
            .build();
    }
}
```

This uses standard Spring Data Redis APIs; corresponding dependencies and imports are required. In many default configs, omitting `entryTtl` allows Redis caches to retain entries indefinitely. **Check your actual config and library version** instead of assuming every Spring Boot app shares identical defaults.

Specifically, never guess what `Duration.ZERO`, `0`, or an omitted TTL property means from field names alone. Frameworks and versions use different special values for "no expiry" vs. "expire immediately"; check documentation/providers and verify via Redis `TTL` after actually caching an item.

### 5.3. A Practical Integration Check

1. Call the API containing the `@Cacheable` method to populate cache.
2. Identify the **actual key name** written by `CacheManager` (it may be prefixed like `catalogProducts::P42`, depending on config and key generator).
3. If using Redis, run `TTL` on that exact key and verify a positive expiration matching policy—or `-1` if intentionally no-TTL.
4. If using Caffeine, inspect cache manager config and test expiration using `Ticker` or simulated time.
5. Update the source and re-read via API; verify invalidation or version guards work, rather than checking annotation syntax alone.

Claiming "TTL is configured" means little if the actual key is written by another code path or a provider ignoring that config.

## 6. Risks of Non-Expiring Entries

### 6.1. Indefinitely Prolonged Stale Data

If the source moves from v1 to v2 without reliable invalidation events, a no-TTL v1 key can return v1 on every hit for a long time. On a product description page, that is a UX bug; for checkout pricing, inventory, balances, or access permissions, it can be a **business or security bug**.

```mermaid
sequenceDiagram
    participant U as Client
    participant A as Application
    participant C as Cache without TTL
    participant DB as Data source
    U->>A: First read
    A->>C: GET P42
    C-->>A: Miss
    A->>DB: Read P42 v1
    DB-->>A: v1
    A->>C: PUT P42 v1, no TTL
    A-->>U: v1
    Note over DB: Data updated to v2
    U->>A: Read again much later
    A->>C: GET P42
    C-->>A: Hit v1
    A-->>U: v1 (stale)
```

Raising hit rate does not fix this risk. Measure **servedVersion** vs. **sourceVersion** or update propagation lag rather than watching only cache hits and latency.

### 6.2. Rising Cardinality and Capacity

No-TTL is especially dangerous for keys built from users, tenants, query parameters, or data versions. Suppose a system creates **50 new keys/second**, each occupying **3 KB resident** on average, with no eviction:

```text
New keys in 24 hours     = 50 × 86,400 = 4,320,000 keys
Estimated entry memory   = 4,320,000 × 3 KB = 12,960,000 KB ≈ 12.96 GB
```

This estimate uses decimal units and excludes buffers, extra overhead, or replication. Even when individual entries are small, memory grows fast. For local caches across multiple JVMs, holding the same working set on every instance multiplies total footprint.

**TTL and capacity limits are separate mechanisms:** TTL does not limit how many keys are created in a window; `maximumSize`/`maximumWeight` and Redis `maxmemory` protect capacity yet can evict unexpired entries. When evictions spike, hit rate drops and source load rises.

### 6.3. Redis `volatile-*` Policies Can Ignore No-TTL Keys

Redis **`volatile-*`** eviction policies select only keys with expiration info as eviction candidates. If a cache holds many **no-TTL** keys, they are excluded from eviction under that policy group. Upon reaching `maxmemory`, Redis may fail to free enough space and error on write commands needing more memory.

| Redis Policy | Can No-TTL Keys Be Evicted Under `maxmemory` Pressure? | Check Suggestion |
| --- | --- | --- |
| `allkeys-lru`, `allkeys-lfu`, and suitable `allkeys-*` | Yes | Include no-TTL keys in candidate pool |
| `volatile-lru`, `volatile-lfu`, `volatile-ttl`, and suitable `volatile-*` | Excluded from candidates simply for lacking expiration | Many `TTL=-1` keys can starve eviction candidates |
| `noeviction` | No auto-eviction for `maxmemory` | Memory-growing writes can fail at limit |

Verify policy details and memory-limit behavior for your Redis version. Never treat TTL as a capacity guarantee; `maxmemory-policy` must match the key types stored on that instance.

### 6.4. No-TTL Keys Can Still "Disappear"

No-TTL entries can be evicted, deleted manually, cleared across deployments, or lost if processes/caches do not persist. Thus, **never use cache as the sole durable data store** just because keys report `TTL=-1`.

With local Caffeine, JVM restarts wipe in-process entries. With Redis, recovery depends on persistence, replication, and infrastructure config; a non-expiring key is not safely stored like a database transaction.

## 7. When Can No-TTL Be Used Intentionally?

No-TTL can be reasonable, provided you **prove data stays accurate and capacity stays controlled**.

| Case | Is No-TTL Suitable? | Minimum Conditions |
| --- | --- | --- |
| Immutable content, content-hashed keys | Often yes | Content hash never mutates; size/retention caps for old versions |
| Rarely changing lookup tables | Possible with clear process | Reliable invalidation events, version checks, and memory caps |
| Hot-reloadable application configs | Risky without invalidation | Versioning or push updates to every instance |
| Frequently updated product prices | Usually avoid relying on no-TTL | Invalidation, versioning, source fallback at checkout |
| Access permissions and security policies | Needs very strict review | Zero tolerance for out-of-contract staleness; authoritative check path |
| Search queries with unbounded filter combos | Usually unsuitable | Bound cardinality, admission, and eviction; consider not caching |

**Versioned keys:** if resources have immutable versions, keys like `article:123:v8` can omit TTL without serving v7 when callers know exact version v8. However, you still need a way to determine the **current version** and clean old versions to avoid memory leaks. If the pointer `article:123:latest` is cached stale without TTL, versioned keys alone leave the problem half-solved.

## 8. Invalidation Is Mandatory If Data Changes Without TTL

When deciding to retain entries without time-based expiration, the application must define an **active deletion/update path** once origin data changes.

### 8.1. Cache-Aside with Post-Commit Invalidation

```text
PUT /products/P42
    → update database, commit succeeds
    → invalidate catalog:product:P42
    → next read misses and loads fresh copy
```

In Spring, `@CacheEvict` helps when using the right `CacheManager` and invocation timing. Still, DB transactions and Redis/local caches are not automatically atomic; if cache deletion fails after commit, an old no-TTL key can persist for a long time. For durable recovery, consider a **transactional outbox**: write invalidation intent inside the DB transaction, then have workers retry and monitor until completion.

Even after `DEL` succeeds, **race conditions** can occur:

1. Loader A starts reading source and gets v1.
2. Writer B writes v2, commits, and deletes cache key.
3. Loader A finishes late and writes v1 back to cache **without TTL**.
4. Subsequent hits keep seeing v1.

Contract-appropriate solutions: store `version` in values, check versions atomically before cache writes, use versioned keys backed by a trusted current-version source, or bypass cache at sensitive decision points. One cannot solve everything just by saying "invalidation was called once."

### 8.2. Caffeine L1 and Redis L2 Need Invalidation at Both Tiers

```text
Request → Caffeine L1 per JVM → Shared Redis L2 → Database
```

If Redis deletes a key yet Caffeine L1 on one JVM still holds no-TTL v1, requests to that JVM keep hitting v1 without reaching Redis. You need:

- Invalidation broadcast to each instance, handling offline instances and restarts.
- Durable events/replay or version checks to recover from dropped messages; plain Pub/Sub does not guarantee catch-up delivery.
- Finite TTL caps on maximum stale age if the contract cannot tolerate long staleness.
- Measuring **served version** per instance rather than assuming "L2 deleted" means every client sees the new version.

When **read-your-writes** is required, pass a minimum version from the write result to subsequent reads and accept cached entries only if new enough; otherwise read the authoritative source.

## 9. Auditing No-TTL in Operations

### 9.1. Define Expectations Before Scanning

Classify caches by policy, for example:

| Cache Namespace | Data Type | Illustrative Policy | Anomaly Detection |
| --- | --- | --- | --- |
| `catalog:product:*` | Changing prices and descriptions | 60-second TTL + post-commit invalidation | `TTL=-1` is a config violation |
| `lookup:immutable:*` | Content-hashed immutable data | No TTL, capacity bounded | No-TTL is valid; monitor memory/retention |
| `user:permissions:*` | Access scopes | Short TTL or version/source check per requirement | No-TTL or excessive staleness is a critical alert |
| `search:query:*` | High-variance search results | Short TTL, bounded cardinality | No-TTL keys inflate footprint |

TTLs here are **teaching examples**; pick values from real freshness budgets, source load, update rates, and business traits.

### 9.2. Sampling Redis Keys

```redis
SCAN 0 MATCH catalog:product:* COUNT 100
TTL catalog:product:P42
PTTL catalog:product:P42
MEMORY USAGE catalog:product:P42
```

`SCAN` iterates incrementally without blocking like a full `KEYS *` sweep; however, a full scan must advance the cursor until returning 0, may observe duplicates or keys mutating mid-scan, and still consumes resources. Use rate limits, sampling, or namespace metrics on production Redis. `MEMORY USAGE` estimates Redis memory for an existing key at query time, not full process RSS or replication cost.

A useful audit report includes **sample key count, `TTL=-1` percentage, namespace/owner, expected policy, estimated footprint, and detection timestamp**. Never log sensitive cache payloads just to audit TTL.

### 9.3. Minimum Dashboard

| Metric | Question Answered |
| --- | --- |
| No-TTL key ratio by namespace | Are any keys living indefinitely outside policy? |
| Redis `used_memory`, RSS, fragmentation | Is capacity growing from entries or allocator/runtime? |
| Redis `expired_keys` and `evicted_keys` | Are keys expiring on time or evicted by memory pressure? |
| Caffeine estimated size, eviction count, JVM heap/GC | Is the local working set overloading the app? |
| Cache hit/miss, loader time, p95/p99 | How does no-TTL affect latency and source load? |
| `sourceVersion` vs. `servedVersion` | Are fast hits returning stale data? |
| Invalidation success/failure, backlog | Are updates dropped or unapplied? |

A high `TTL=-1` percentage **does not automatically mean a bug** if the namespace holds immutable data. Conversely, even a tiny percentage can be dangerous if it hits critical permission keys. Always cross-check each namespace against its data contract.

## 10. Designing Tests for Keys Without TTL

### Test 1. Redis Distinguishes No-TTL and Missing

Create keys with and without expiry in a test environment and verify:

```text
SET lesson:ttl:noexpiry v1       → TTL = -1
SET lesson:ttl:expires v1 EX 30  → TTL within [0, 30]
TTL lesson:ttl:unknown          → -2
```

Treat `-1`, `-2`, and `0` as three distinct states. End the test by deleting the exact test keys.

### Test 2. Overwrite Strips TTL

1. Write a key with `EX 60`; confirm positive TTL.
2. Overwrite with standard `SET key v2`; verify TTL becomes `-1`.
3. Re-attach `EX 60`, then overwrite with `SET ... KEEPTTL`; confirm TTL stays positive.
4. Re-test through your app's Redis client/serializer layer, since wrapper APIs may emit different commands than expected.

### Test 3. Caffeine Without Expiry Still Evicts

Set `maximumSize(100)` with **no expiration**, load a key, advance a simulated `Ticker` by days; without size pressure, the key still hits. Then insert many more keys and measure evictions. Do not assert the very first key is guaranteed to evict, as Caffeine picks victims by access behavior; the goal is proving **no-TTL does not prevent eviction when capacity is capped**.

### Test 4. Does Spring Cache Apply a Real TTL?

Call the API to cache a value, identify the active `CacheManager`, then inspect the key with Redis `TTL` or test Caffeine expiration. Never just read app properties and assume: gather proof that keys **created by that exact code path** carry the right TTL.

### Test 5. Source Update When Key Lacks TTL

1. Load v1 into cache.
2. Update DB to v2.
3. Simulate a lost invalidation event or brief Redis failure.
4. Re-read; measure how long v1 persists and whether the API breaches contract.
5. Restore worker/invalidation and confirm v2 appears across all instances.
6. If read-your-writes applies, verify the writer never gets v1 back.

**Expected outcomes** must reflect stale tolerance. On endpoints disallowing staleness, read paths must verify source/version or error when unverifiable, rather than returning success with old data.

### Test 6. Memory Pressure and Restarts

- Continuously insert unique keys into a no-TTL namespace; record key/s growth, `used_memory`, evictions, and p99.
- Test Redis `volatile-*` policies when most keys lack TTL: are enough eviction candidates left or do writes start failing?
- Restart one test Caffeine instance; verify local cache goes cold and the source absorbs the misses.
- Never run `FLUSHALL` or broad deletes in production to test this behavior.

## 11. Remediation Playbook When Unexpected No-TTL Keys Appear

1. **Scope:** identify namespace, key type, owner, growth rate, memory footprint, and business criticality. Never print sensitive payloads.
2. **Trace key origin:** inspect actual write code paths to see whether `SET`, `PERSIST`, `CacheManager` defaults, or another config dropped TTL.
3. **Assess impact:** compare source/cache versions, data age, instances holding stale copies, stale rate, and memory growth.
4. **Fix root cause:** apply TTL on write, configure the provider per cache name; add invalidation/version guards if data changes rapidly. Ensure overwrite paths preserve or reset TTL.
5. **Handle backlog safely:** apply expirations to clearly identified keys or invalidate by namespace/key. Plan ahead for mass simultaneous expirations causing stampedes.
6. **Prevent recurrence:** integration tests verifying live TTLs, no-TTL ratio metrics, and policy-drift alerts.

When backfilling TTL onto old keys, consider which keys are still valid. Putting a 60-second TTL on a wrong value that already sat for days **does not immediately fix the wrong data**. In that case, invalidate or reload from the source before serving users.

## 12. Common Mistakes

**Mistake 1: "`TTL=-1` means the key expired."** `-1` means the key **exists without expiration**; `-2` means the key does not exist.

**Mistake 2: "Without TTL, a key will definitely exist forever."** Keys can still vanish via `DEL`, invalidation, eviction, non-persistent restarts, or other policies.

**Mistake 3: "`SET key newValue` keeps the old TTL."** Overwriting with a normal Redis `SET` strips prior TTL; use `KEEPTTL` or re-apply expiry per policy.

**Mistake 4: "Caffeine has `maximumSize`, so keys expire automatically."** Size-based eviction differs from time-based expiration.

**Mistake 5: "Adding `@Cacheable` gives a default 5-minute TTL."** TTL depends on the specific provider/`CacheManager` and configuration.

**Mistake 6: "A ~100% hit rate means the cache is great."** No-TTL entries can stay stale long-term, corrupting business data behind flattering latency.

**Mistake 7: "Redis `maxmemory` always evicts every key."** `volatile-*` policies consider only expiring keys; `noeviction` evicts none.

**Mistake 8: "Using versioned keys eliminates capacity management."** Every old version still consumes resources until removed per policy.

## 13. Self-Check Questions

**Question 1.** Redis returns `TTL catalog:P42 = -1`. What does this tell you, and what remains unproven?

*Hint:* The key exists without an expiry. It does not prove freshness, safety, or durability across restarts.

**Question 2.** A key originally had `TTL=60`. After the app calls `SET key newValue`, `TTL` becomes `-1`. Why?

*Hint:* Standard `SET` overwrites drop the old timeout; specify a new TTL or `KEEPTTL` to preserve remaining expiry.

**Question 3.** Caffeine only configures `maximumSize(10_000)`. After two days without access, must an entry expire due to time?

*Hint:* No. It has no time-based expiration; it can still leave via capacity eviction or invalidation.

**Question 4.** A product price query uses Spring `@Cacheable` and Redis, yet live keys show `TTL=-1`. What should you check?

*Hint:* `CacheManager`/provider, per-cache-name TTL config, actual write path, overwrite commands, and library version.

**Question 5.** Redis runs `volatile-lru`, 90% of keys have no TTL, and memory nears `maxmemory`. What is concerning?

*Hint:* No-TTL keys are outside the `volatile` eviction pool; Redis may run short of evictable keys and reject writes due to memory limits.

**Question 6.** Immutable content uses content-hashed keys without TTL. What still needs management?

*Hint:* Working set, cache size/weight, retention of old versions, eviction, monitoring, and handling of metadata or current-version pointers.

**Question 7.** Redis deleted an updated price key, yet an instance using Caffeine keeps returning the old price. Why?

*Hint:* Per-JVM L1 caches are independent of Redis L2; you need invalidation events, finite TTLs, replay, or cross-instance version checks.

## Takeaways

**A cache entry without expiration means it does not self-expire by time; it does not mean it is immutable, accurate forever, or immune to removal.** In Redis, `TTL=-1` is the direct signal to check, while `SET` without `EX/PX`, TTL-stripping overwrites, and `PERSIST` are common causes. In Caffeine and Spring Cache, verify the active cache provider's expiration configuration. Treat no-TTL as an **intentional design decision**: allow it only with a freshness contract, invalidation/versioning, capacity caps, and measurements of latency, source load, stale rate, and evictions. That ensures caching in **DATA_CACHING** genuinely cuts load while preserving correctness and operability.
