# Distinguishing Expire-After-Write from Expire-After-Access

> **Chapter:** TTL and Expiration  
> **Module:** DATA_CACHING

A cache key is written at 10:00 with a 5-minute expiration. Users read that key every 30 seconds. At 11:00, will the cached copy still be returned? The answer depends on whether the system chooses **expire after write** or **expire after access** (often called *time to idle* — TTI). Both policies can use the same "5 minutes" number, yet produce very different lifecycles and data freshness.

This lesson belongs to the **DATA_CACHING** module: designing caches to reduce latency and data-source load while controlling correctness, freshness, and capacity. We will use timelines, business examples, and Caffeine, Redis, and Spring Cache configurations to understand both policies, connecting cache keys, TTL, eviction, invalidation, cache stampede prevention, and how to measure operational effectiveness.

## 1. Learning Objectives

After this lesson, you can:

1. State precisely the **timer start point** and **deadline renewal events** of each policy.
2. Calculate a key's expiration time across a sequence of writes and reads.
3. Distinguish **logical expiration**, **physical reclamation**, **capacity eviction**, and **business invalidation**.
4. Choose a time policy aligned with data change rate, access frequency, and staleness limits.
5. Configure Caffeine and understand how to model both semantics in Redis and Spring Cache.
6. Test and measure impacts on hit rate, source load, memory, latency, and data correctness.

## 2. Two Clocks on the Same Cache Key

Each cache entry typically has a **key**, a **value**, and information used to decide when the value is no longer allowed to be reused. Even when both refer to a "5-minute TTL," the two timing approaches operate differently:

| Attribute | **Expire after write** — `expireAfterWrite` | **Expire after access** — `expireAfterAccess` |
| --- | --- | --- |
| Time calculation start | When the entry is created or **its value is replaced by a new write**. | When the entry is created or **most recently accessed by a qualifying read/write**. |
| Does a cache-hit read renew the deadline? | **No.** | **Yes.** |
| Does a value-updating write renew the deadline? | **Yes**, per provider semantics. | **Yes**, because it is an access/write. |
| Continuously read key | Still expires after a fixed interval from the last write. | Can survive for a very long time if intervals between accesses stay below the timeout. |
| Rarely used key | Expires once past the post-write mark. | Expires if left unaccessed long enough. |
| Primary purpose | Bound how long a copy is kept **since write**; create periodic reload opportunities. | Remove **inactive** data; prioritize retaining actively used keys. |
| Risks to watch | Hot keys expiring cause many concurrent requests to miss. | Hot keys may never self-expire due to reads; data may become stale if the source changes without invalidation. |

### Expiration Deadline Formulas

For an expiration duration `D`:

~~~text
Expire after write:
    expiration_deadline = last_successful_write_time + D

Expire after access:
    expiration_deadline = last_qualifying_access_time + D
~~~

"Write" here means creating/replacing the **cache entry**; someone writing to the **database** does not alter the cache clock without a corresponding update/invalidation. For expire-after-access, "access" consists of operations defined by the provider as qualifying accesses; for example, Caffeine refreshes the deadline on entry reads/writes. Not every Redis client or cache provider automatically extends expiration on reads.

**Terminology note:** TTL is commonly used to mean the maximum lifetime of an entry from a specified moment; TTI emphasizes **inactivity time**. In design discussions, always state "TTL after write" or "TTI after access," because writing only "TTL = 300 seconds" does not fully describe the behavior.

## 3. Timeline: Same 5 Minutes, Different Outcomes

Two independent caches start with `product:42 = version 8` at 10:00. One cache uses `expireAfterWrite(5 minutes)`; the other uses `expireAfterAccess(5 minutes)`. After the write, the key is read only at **10:04**, and **no other requests occur** before evaluating at 10:06.

| Time | Event | After Write | After Access |
| --- | --- | --- | --- |
| **10:00** | Write `product:42` | Deadline = **10:05** | Deadline = **10:05** |
| **10:04** | Valid key read | **Hit**; deadline **remains 10:05** | **Hit**; deadline shifts to **10:09** |
| **10:05** | No new accesses | Post-write time limit reached | Still valid due to the 10:04 read |
| **10:06** | Observe state **before performing a new read** | **Logically expired** | **Not expired** |

At 10:06, if an actual read occurs: the expire-after-write cache will **miss** and may reload; the expire-after-access cache will **hit** and extend the deadline further to around 10:11. Therefore, even "checking by reading" can **alter the state of the example itself** under an expire-after-access policy.

~~~text
                          10:00      10:04    10:05    10:06    10:09
                             |          |        |        |        |
Expire after write:         WRITE ------READ-----EXPIRE
                             deadline stays 10:05 after READ

Expire after access:        WRITE ------READ--------------- EXPIRE
                             deadline shifts from 10:05 to 10:09
                             (assuming no further reads after 10:04)
~~~

### What If the Key Is Read Every Minute?

With `expireAfterWrite(5 minutes)`, hits at 10:01, 10:02, 10:03, and 10:04 **do not delay the 10:05 mark**. A request after that mark misses and may trigger reloading the entry.

With `expireAfterAccess(5 minutes)`, each hit sets a new deadline; if the gap between reads remains under 5 minutes, the key can stay alive for hours or days. This is **good for keeping hot keys in memory**, but **not a guarantee that data stays fresh relative to the database**.

## 4. Neither Policy Automatically Reflects Source Data Changes

Suppose product details were cached at 10:00, but the database updates the price at 10:02. Without an invalidation/update mechanism, a still-valid cache may continue returning the old price:

~~~text
10:00 Cache receives product:42 with price=159000, version=8.
10:02 Database commits price=149000, version=9.
10:03 Client GETs product:42; cache may return version=8.
~~~

- **Expire after write:** the old copy can be returned until expiration after the last write (unless invalidation/eviction occurs earlier).
- **Expire after access:** each request reading the old copy can continue **extending the lifetime of that very old copy**, leaving no staleness bound based on TTI alone.

**Choosing a timeout does not replace consistency rules.** When the source changes, the application must invalidate or update dependent keys at the appropriate time, possibly with version/generation tracking. If an operation requires exact data at transaction time (e.g., inventory reservation, payment, or sensitive permission checks), verify against the authoritative source or use an appropriate consistency protocol; do not treat a cache hit as proof of correctness.

### Distinguish "Entry Age" from "Data Age"

An entry **written to the cache at 10:05** was not necessarily built from source data **fresh at 10:05**. The loader may have read a lagging replica, an old snapshot, or a value queued in transit. Therefore:

~~~text
entry_age = now - cache_write_time
source_data_age = now - source_version_or_business_timestamp
~~~

These two quantities can differ. `expireAfterWrite` bounds **entry_age since the cache write**, and does not automatically guarantee `source_data_age` if the input was already stale or a write race occurred. Knowing business freshness requires source versions/timestamps and an appropriate update policy.

## 5. When Should You Choose Expire-After-Write?

**Expire after write** fits when you want each entry to have a chance to be rechecked after a defined interval since creation/replacement, regardless of how heavily it is accessed.

Examples:

- **Product prices on display pages:** if the business tolerates brief lag on reference prices, post-write TTL combined with update invalidation can bound the stale copy window.
- **Frequently read dashboard reports:** even if the key is very hot, the system still needs recomputation after each validity window; post-write TTL meets that goal.
- **Partner API responses:** without change signals, reloading at a fixed interval after write avoids holding a snapshot for too long.
- **Infrequently changing operational configs with a recheck limit:** prevents "staying alive forever due to heavy reads" without ever being rechecked.

**Benefits:** bounds how long an entry is used based on the last cache write and prevents continuous reads from extending it. In high-traffic systems, post-write TTL is easy to reason about and makes it straightforward to set "recheck after at most N minutes" when the loader reconstructs data accurately.

**Trade-offs:** extremely hot keys may expire during peak traffic. When many requests miss simultaneously, a **cache stampede** can occur: the same key is loaded multiple times unless single-flight/load coalescing is in place. If many keys are written together, they can also expire together. **TTL jitter**, refresh-ahead, selective warm-up, and source load concurrency limits can smooth spikes.

**Note:** a new write performed by the application **back into the cache** starts a new TTL window. Rewriting the same old value without actually checking the source lets TTL renewal mask staleness. The policy must align with the trustworthiness of the written data.

## 6. When Should You Choose Expire-After-Access?

**Expire after access** is useful when the main goal is keeping **recently used** entries and reclaiming **inactive** ones, for example:

- **Mapping or lookup data that rarely changes:** region codes, internal lookup tables, derived values that remain stable for long periods.
- **Pure computation results depending entirely on input parameters and algorithm version:** if identical inputs always yield identical outputs, retaining active keys is beneficial.
- **Sessions or temporary state with inactivity expiration rules:** an idle timeout policy matches "drop once unused long enough," though absolute lifetime limits and security controls may still be needed.
- **Local caches needing to free rarely used items:** combine `expireAfterAccess` with `maximumSize` or `maximumWeight` to manage capacity.

**Benefits:** hot keys maintain high hit rates; cold keys gradually expire from inactivity. This can reduce reload overhead for useful entries and keep the active working set resident longer.

**Important trade-off:** continuous access can prevent an entry from **ever expiring due to idleness**, even after the source changes. When caching mutable data, do not use `expireAfterAccess` alone without invalidation, maximum age limits, source-checking refreshes, or versioning.

For instance, consider a public info page read by thousands of users every minute and updated hourly. A 15-minute idle timeout **does not force an hourly refresh**; the key can live for days because there is never a quiet 15-minute gap.

## 7. Can the Two Policies Be Combined?

With some providers like Caffeine, you can apply **both `expireAfterWrite` and `expireAfterAccess`** on the same cache:

~~~java
Cache<String, ProductDto> cache = Caffeine.newBuilder()
    .expireAfterWrite(Duration.ofMinutes(30))
    .expireAfterAccess(Duration.ofMinutes(5))
    .maximumSize(10_000)
    .build();
~~~

An entry stops being served when **either expiration condition** is satisfied. This combination typically means:

- Expire if **unused for 5 minutes**.
- And even if read continuously, expire **30 minutes after the last write/replacement**.

Example: written at 10:00, read at 10:04, 10:08, 10:12, ... continuously every 4 minutes. The idle deadline keeps moving forward, but the post-write deadline stays around **10:30**. If read for the last time at 10:04 and not read again, the entry expires via idleness around **10:09**, earlier than the post-write limit.

This is an **age limit from cache write**, not necessarily an absolute limit from when the data was created at the source. If the application refreshes/puts a new value, the post-write deadline recalculates. To bound source data age, add metadata (timestamp/version) and corresponding verification logic.

### What About Redis?

Redis does not natively combine two deadlines on a single key using just one ordinary TTL. If every `GETEX ... EX 300` extends TTL on read, a hot key can live indefinitely because the main TTL keeps resetting. To enforce an **absolute age limit**, you can:

1. Store `createdAt` or `sourceVersion` inside the value; the application layer checks the hard deadline before returning data.
2. Use auxiliary metadata/keys or generations with an absolute expiration, and only allow idle TTL extension up to the hard deadline.
3. Avoid sliding TTL and use post-write TTL instead; proactively refresh/reload when needed.

These approaches must control **atomicity between reading, checking the deadline, and extending TTL** if strong guarantees are required, especially with multiple concurrent instances. Adding a `createdAt` field without checking it on the read path solves nothing.

## 8. Logical Expiration Differs from Physical Reclamation

"TTL has elapsed" does not mean memory is freed **at that exact millisecond**. Distinguish:

| Event | Meaning |
| --- | --- |
| **Logical expiration** | Entry is no longer valid to return as a cache hit under the time policy. |
| **Physical removal/cleanup** | Internal structures actually reclaim the entry and its memory. |
| **Capacity eviction** | Cache removes entries upon reaching item/memory limits, which can happen **before TTL**. |
| **Business invalidation** | Application proactively removes entries upon learning data changed, which can also happen **before TTL**. |

Caffeine performs maintenance tied to cache operations and can support a scheduler for timed cleanup. Redis checks expiration on access and actively cleans expired keys in the background. Consequently, measuring memory right after a deadline passes may not show an immediate drop, even though new accesses already treat the key as a miss.

**Neither post-write TTL nor post-access TTL guarantees an entry survives until its deadline**: the cache may evict early under memory pressure or invalidate when the source changes.

## 9. Caffeine: Configuration and Read/Write Behavior

### 9.1. Expire After Write

Java example, assuming `ProductDto` and `loadFromDatabase` are defined in the application:

~~~java
Cache<Long, ProductDto> writeCache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();

ProductDto product = writeCache.get(
    42L, this::loadFromDatabase
);

// Repeated reads do not renew the deadline from the last write.
ProductDto cached = writeCache.getIfPresent(42L);

// Updating the cache value starts a new post-write timer.
writeCache.put(42L, updatedProduct);
~~~

`get` and `getIfPresent` hits do **not** extend `expireAfterWrite`. However, a `put` that replaces the value resets the write timestamp under these semantics.

### 9.2. Expire After Access

~~~java
Cache<Long, ProductDto> accessCache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterAccess(Duration.ofMinutes(5))
    .recordStats()
    .build();

ProductDto first = accessCache.get(
    42L, this::loadFromDatabase
);

// If the entry is still valid, a read refreshes the idle deadline.
ProductDto next = accessCache.getIfPresent(42L);
~~~

These are two **independent caches for comparison**. There is no need to create both in the same service if only one policy is chosen.

### 9.3. Notes on Nulls, Exceptions, and Entry Replacement

- Caffeine `Cache<K,V>` does not store `null` value mappings. A loader returning null does not create an entry for later reuse.
- A loader throwing an exception does not create a successful entry. Subsequent calls can attempt loading again.
- To cache "not found," use a **non-null sentinel** with an appropriate TTL to avoid confusing cache misses with not-found results.
- When using `refreshAfterWrite`, distinguish **refresh** from **expiration**. Refresh is normally triggered by a qualifying access after the refresh threshold; it does not mean deleting the entry at the deadline. Depending on the API/cache loader, the old value may still be served during an asynchronous refresh.
- `maximumSize` can cause an entry to be evicted before its time limit. Expiration and capacity limits solve different problems.

### 9.4. Single-JVM Scope

A Caffeine cache is **local memory**. Two instances storing `product:42` have independent clocks and access histories; one instance reading the key continuously does not refresh the other instance's idle deadline. Similarly, calling `invalidate(42L)` on instance A does not automatically remove the entry on instance B. Cross-instance freshness requires broadcasting invalidation or using a shared cache architecture when required by the business.

## 10. Redis: GET Does Not Extend TTL; GETEX Can Create Sliding TTL

Redis applies key lifetimes via commands such as `SET ... EX`, `EXPIRE`, or `PEXPIRE`. With a standard `GET` read command, TTL **does not auto-extend**. Thus, the basic behavior of a string key created with `SET ... EX 300` aligns closely with **expire after write / TTL assignment**.

### 10.1. Post-Write Expiration with SET EX

~~~redis
SET tenant:acme:product:42 '{"id":42,"price":159000}' EX 300
GET tenant:acme:product:42
TTL tenant:acme:product:42
~~~

`GET` returns the value without pushing the expiration deadline forward. After 300 seconds from `SET`, the key expires if no further expiration is set or extended. `TTL` returns remaining seconds: `-2` when the key does not exist, `-1` when the key exists without expiration, or a countdown value when an expiration is set. `PTTL` uses milliseconds.

### 10.2. Post-Access Expiration with GETEX

Since **Redis 6.2**, the `GETEX` command can **read and extend TTL in a single command**:

~~~redis
SET tenant:acme:product:42 '{"id":42,"price":159000}' EX 300

# On each successful read like this, TTL resets to 300 seconds.
GETEX tenant:acme:product:42 EX 300

TTL tenant:acme:product:42
~~~

For a valid existing key, `GETEX ... EX 300` fetches the value while resetting its expiration. That is how a **sliding idle timeout** is implemented in Redis. If the key is missing/expired, `GETEX` returns non-existent and does not auto-create data; the application must load from the source and write it back.

Comparison:

| Redis Read Command | Extends TTL? | Behavior |
| --- | --- | --- |
| `GET key` | **No** | Suitable for keys with post-write expiration when no other extension runs. |
| `GETEX key EX 300` | **Yes**, if key exists | Suitable when renewal after every valid read is required. |
| `GET key` then `EXPIRE key 300` | **Possible**, but two operations | Race between read and extension plus extra round trip; consider `GETEX`. |

**Operational impact:** `GETEX` mutates TTL metadata; every read becomes an expiration-update operation, increasing server work and replication/logging overhead depending on Redis configuration. Under extremely high hit traffic, do not assume TTI on Redis has the same cost as `GET`.

### 10.3. Key Updates Affect TTL

~~~redis
# Start a new TTL window from the write operation.
SET tenant:acme:product:42 '{"id":42,"price":149000}' EX 300

# If the goal is to preserve the old deadline when replacing the value:
SET tenant:acme:product:42 '{"id":42,"price":149000}' KEEPTTL
~~~

Under Redis semantics, a `SET` replacing a value normally **clears the old TTL** unless an expiration option like `EX`/`PX` or `KEEPTTL` is specified. `KEEPTTL` retains the existing deadline; if the key has no TTL, it does not create one. This is an important detail when updating a cache with `SET` while preserving the expiration policy.

### 10.4. Limits with Multiple Instances and Multi-Tier Caches

Shared Redis lets instances observe the same key and deadline. However, if each instance has a **Caffeine near-cache**, a Caffeine hit **does not call GETEX on Redis**, so it does not refresh Redis's idle TTL. The two tiers can have different clocks.

Conversely, if the application calls Redis `GETEX` on every read, the key can be retained even if the source value changed. Design explicitly which layer owns freshness, which owns inactivity timeouts, and how invalidations reach instances.

## 11. Spring Cache: TTL Is Determined by the Cache Provider

Annotations such as `@Cacheable`, `@CachePut`, and `@CacheEvict` express **when to read, write, or remove cache entries**, but **do not define a uniform default post-write or post-access TTL across all providers**.

### 11.1. Post-Write CaffeineCacheManager Configuration

~~~java
@Configuration
@EnableCaching
public class CacheConfig {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productDetails");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofMinutes(5)));
        return manager;
    }
}

@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetails", key = "#p0")
    public ProductDto findById(Long id) {
        return repository.findById(id);
    }
}
~~~

With this configuration, calls to `findById(42L)` through the Spring proxy read the cache; on hits, they do not extend Caffeine's post-write deadline.

### 11.2. Switching to Expire-After-Access

If the business only needs an idle timeout, one provider configuration line can change:

~~~java
manager.setCaffeine(Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterAccess(Duration.ofMinutes(5)));
~~~

The `@Cacheable` annotation **does not change**; what changes is the provider semantics. With Caffeine, a cache hit through the Spring Cache API can count as an access and extend the entry's lifetime under the expire-after-access policy.

Under the default proxy mechanism, **self-invocation** (a method inside the same bean calling `findById` directly) can bypass the interceptor, resulting in no cache read as expected. Verify actual call paths go through the proxy.

### 11.3. Spring Data Redis

Example TTL configuration for Redis via Spring Data Redis:

~~~java
@Bean
RedisCacheManager redisCacheManager(
        RedisConnectionFactory connectionFactory) {
    RedisCacheConfiguration configuration =
        RedisCacheConfiguration.defaultCacheConfig()
            .entryTtl(Duration.ofMinutes(5));

    return RedisCacheManager.builder(connectionFactory)
        .cacheDefaults(configuration)
        .build();
}
~~~

`entryTtl` sets the TTL when a cache entry is written under this configuration; **do not infer that every @Cacheable hit extends the TTL**. To get TTI for Redis, you must use an API/provider and Spring Data Redis version supporting those semantics or implement the read path with `GETEX`/an equivalent mechanism. Also verify in practice that all relevant read paths properly extend the deadline and do not bypass other cache layers.

With Spring Cache, putting a minute count in an annotation or writing "TTL 300" in technical docs without specifying the `CacheManager` is insufficient to verify the actual policy.

## 12. Does Sliding TTL Prevent Reloading Data?

Consider a service storing configuration snapshots received from an external API. An entry is loaded at 09:00; the source changes at 09:30; users read the cache every minute.

~~~text
expireAfterWrite(10 minutes):
09:00 write -> expires around 09:10 if no additional writes occur.
A read at 09:09 does not push the deadline; an access after 09:10 will need a reload.

expireAfterAccess(10 minutes):
09:00 write -> read every minute -> idle deadline keeps shifting.
09:30 source changes, yet cache can still return the 09:00 snapshot.
10:00 if users still read every minute: no idle timeout has occurred.
~~~

Therefore, **TTI is unsuitable as the sole freshness policy** for mutable data. Options:

1. **Combine post-write and post-access limits:** Caffeine allows combining both; the entry expires by whichever condition arrives first.
2. **Event-driven invalidation on source changes:** delete/update keys post-commit or via durable events; account for read–write races.
3. **Controlled refresh:** background refresh, per-key coalescing, avoiding duplicate source loads; never confuse refresh with expiration.
4. **Version/timestamp:** check for a sufficiently fresh source timestamp on the read path or on a defined validation schedule.
5. **Critical business conditions:** read the source directly at decision time if cached copies cannot satisfy required consistency.

**Post-write expiration also does not solve every case**: if the loader fetches a stale snapshot or rewrites an old value, the expiration starts from the cache write. Ensuring correctness requires controlling the data source and update ordering.

## 13. Impacts on Hit Rate, Capacity, and Cache Stampede

### 13.1. Hit Rate and Reload Cost

Suppose a service receives 200 reads/second, with an 80% hit rate under post-write TTL. Average cache lookup takes 1 ms, source load 50 ms, and post-miss cache write 2 ms. In a simplified model assuming each miss triggers one load and ignoring contention:

~~~text
Q = 200 requests/second
h = 0.80

Origin loads/s  ≈ 200 × (1 − 0.80) = 40
Mean latency    ≈ 1 + (1 − 0.80) × (50 + 2)
                ≈ 11.4 ms
~~~

Suppose switching to TTI raises hit rate to 95% on the **same workload**:

~~~text
Origin loads/s  ≈ 200 × (1 − 0.95) = 10
Mean latency    ≈ 1 + (1 − 0.95) × (50 + 2)
                ≈ 3.6 ms
~~~

These numbers are **quantitative examples only**, not a claim that TTI always improves things this way. Costs may rise due to TTL renewals in Redis, holding more entries in memory, or serving insufficiently fresh data. Nor can p95/p99 be derived by applying the mean formula directly; actual latency distributions must be measured.

### 13.2. Memory Pressure

- Post-write TTL lets entries old enough since their last write expire, even if read continuously.
- TTI keeps hot keys and frees unused ones, which can improve memory utility for skewed hot/cold workloads.
- TTI can retain too many entries when the active key set is large. Set `maximumSize`, `maximumWeight`, or Redis memory budgets.
- **Eviction** can happen before expiration in both models; a long expiration is not a guarantee an entry survives to its deadline.

Choosing TTI solely for a higher hit rate without measuring memory/evictions can let old keys occupy space, evict other keys, and reduce net benefit.

### 13.3. Simultaneous Expiration and Stampedes

With post-write TTL, many entries created at startup can expire at the same time. With TTI, many entries sharing similar access patterns can also expire in batches when traffic drops. When a hot key expires, concurrent misses can load simultaneously.

Corresponding mitigations:

- **Per-key single-flight**: one request loads while others wait for the same result within the process/cache provider scope.
- **Concurrency limits and backpressure**: protect the source when many distinct keys miss together.
- **TTL jitter**: spread key deadlines when business rules allow.
- **Pre-expiration refresh / refresh-ahead**: avoid piling load onto waiting request paths.
- **Controlled negative caching**: reduce repeated queries for absent keys, using an appropriate TTL and never caching timeouts as absent.

None of these measures replaces timely invalidation when source data changes.

## 14. Choosing a Policy by Business Semantics

| Data Group | Primary Need | Starting Approach to Test | What Must Be Added/Verified |
| --- | --- | --- | --- |
| Periodically updated dashboard, opened continuously | Must recheck on an interval | **After write** | TTL matching allowed freshness; refresh and load coalescing on expiration. |
| Stable code table lookup, rarely changing data | Keep used keys, drop cold keys | **After access** | Invalidation when config changes; capacity and age limits if needed. |
| Product detail page with changing prices | Needs both speed and staleness bound | **After write**, optionally combined with idle | Post-commit invalidation and load/race handling. |
| Session expiring when user stops acting | Idle timeout is a business rule | **After access** | May also need absolute lifetime limit, logout/revocation, and security policies. |
| Finalized historical report, immutable values | Long reuse, little need to refresh | **Idle expiration** or long TTL may work | Key by version/inputs, memory bounds. |
| Permissions/inventory requiring accuracy at decision time | Strict correctness | **Do not use TTL as the sole guarantee** | Authoritative source or appropriate consistency mechanism. |

These are **starting suggestions**, not universal formulas. First determine the acceptable staleness limit, then evaluate change frequency, re-access frequency, load cost, and capacity. If choosing sliding TTL, document what conditions force keys to refresh when the source changes.

## 15. Testing with a Controllable Clock

Expiration tests using long `Thread.sleep` calls are slow and flaky due to scheduling effects. With Caffeine, you can configure a controllable `Ticker` in tests, advance simulated time, and check outcomes:

~~~java
// Illustrative test configuration; fakeTicker is controlled by the test.
Cache<Long, String> cache = Caffeine.newBuilder()
    .ticker(fakeTicker::read)
    .expireAfterWrite(Duration.ofMinutes(5))
    .build();

cache.put(42L, "v8");                   // t = 0
fakeTicker.advance(Duration.ofMinutes(4));
assertEquals("v8", cache.getIfPresent(42L));
fakeTicker.advance(Duration.ofMinutes(2));
assertNull(cache.getIfPresent(42L));    // t = 6 minutes; expired after write
~~~

`fakeTicker` in the snippet is a hypothetical test fixture with `read()` and `advance(Duration)`, not a built-in Java variable. In an `expireAfterAccess` test, after advancing 4 minutes and reading a hit, advancing 2 more minutes will **still hit**, because idle time is only 2 minutes; it misses only after more than 5 minutes without access. When writing assertions, ensure the **actual read order** is exact, because test reads also extend TTI.

### Test Matrix

| Scenario | After Write (`D = 5 minutes`) | After Access (`D = 5 minutes`) |
| --- | --- | --- |
| Write `t=0`, no access, read `t=6` | Miss | Miss |
| Write `t=0`, read hit `t=4`, read `t=6` | Miss | Hit, because idle mark shifted at t=4 |
| Write `t=0`, replace value at `t=4`, read `t=6` | Hit; write mark updated at t=4 | Hit; access mark updated at t=4 |
| Write `t=0`, hit every 1 minute until `t=20` | At least one expiration and reload if loader runs | Can stay a hit if no eviction/invalidation occurs |
| Write `t=0`, invalidate `t=2`, read `t=3` | Miss | Miss |
| Cache full and entry evicted at `t=2` | May miss at t=3 despite unexpired TTL | May miss at t=3 despite unexpired idle timeout |

When testing Redis, you can use `TTL`/`PTTL` and `GET`/`GETEX` commands with dedicated keys in an integration environment. Because Redis relies on server real time, integration tests must allow tolerance and avoid overly strict millisecond assertions; unit tests of time policies should use fake clocks whenever possible.

## 16. Measuring Operational Effectiveness Before and After Policy Changes

Replacing `expireAfterWrite` with `expireAfterAccess` may raise hit rate, yet **does not prove overall improvement by itself**. Collect before/after metrics under workloads with matching traffic characteristics:

| Metric | Meaning |
| --- | --- |
| **Hit/miss rate per cache** | Are keys being reused more? |
| **Load count and load latency** | How many source reconstructions were avoided? |
| **Origin QPS, DB CPU/I/O, external calls** | How did origin system load change? |
| **p50/p95/p99 API latency** | Did user latency improve or degrade? |
| **Entry count, memory size, eviction rate** | Did TTI retaining hot keys overfill the cache? |
| **Data age and stale-result incidents** | Are freshness/correctness bounds being met? |
| **Redis TTL extensions, Redis latency/network** | Did TTI via `GETEX` raise server and network costs? |
| **Expirations and load bursts over time** | Are there spikes when many keys expire together? |
| **Invalidation delay, refresh failure** | Are source changes detected and refreshed? |

In particular, track **the distribution of inter-read intervals for the same key**. If many keys are re-accessed after 1 minute but remain unchanged for hours, TTI may be worth trying. If source data changes every 10 minutes and keys are read every second, TTI **without source-triggered refresh** can be wrong even at near-100% hit rate.

Do not attach individual cache keys, user IDs, or high-cardinality tenant IDs as metric labels; high cardinality and sensitive data waste resources and create data risks. Aggregate by cache name, business group, and outcome type.

## 17. Common Design Mistakes

1. **Calling both policies "5-minute TTL":** failing to specify post-write vs. post-access causes operators to misunderstand deadlines.
2. **Assuming every read extends TTL:** standard Redis `GET` does not extend; `GETEX` is what can implement sliding TTL.
3. **Assuming expire-after-access automatically bounds staleness:** hot keys may never expire due to continuous reads.
4. **Using Redis `SET` and forgetting TTL:** `SET` without expiration can clear old TTL; the key becomes non-expiring.
5. **Confusing expiration with immediate memory cleanup:** logical TTL and physical cleanup may not occur at the same time.
6. **Assuming a key with remaining TTL cannot disappear:** eviction or invalidation can remove keys early.
7. **Failing to coordinate multi-tier caches:** a Caffeine hit does not automatically refresh the underlying Redis TTL.
8. **Not handling simultaneous misses:** a hot key expiring can trigger hundreds of duplicate load requests.
9. **Confusing entry age with source data age:** writing an old snapshot into the cache does not make it fresh data.
10. **Neglecting transactions/invalidation:** source updates do not change the cache clock until a corresponding cache operation occurs.

## 18. Practice Scenarios

### Exercise 1 — Calculate the Deadline

An entry is written at 08:00 with a 10-minute expiration. Reads occur at 08:06 and 08:09. There are no new writes. What is the deadline under each policy?

**Hint:** after write is **08:10**; after access shifts to **08:19** following the 08:09 read. Assumes all reads before the deadline hit and no other effects occur.

### Exercise 2 — Hot Key and Stale Data

A cache has a 15-minute post-access expiration; a key is read every 20 seconds. The source changes at 09:30. By 11:00, why might the cache still hold the 09:00 copy?

**Hint:** there is no 15-minute idle gap, so TTI never forces a reload. Invalidation, a post-write age limit, or version/refresh checks are needed.

### Exercise 3 — Redis Had a TTL That Disappeared

Initially, the application runs `SET key value EX 300`. After an update, a developer calls `SET key newValue`. `TTL key` returns `-1`. What bug is this and how do you fix it?

**Hint:** the new `SET` dropped the old expiration; use `SET ... EX 300` to start a new TTL or `KEEPTTL` if intentionally keeping the prior deadline.

### Exercise 4 — Comparing Two Redis Read Approaches

You want a session to expire after 30 minutes of inactivity. Is using `GET` to read the session sufficient?

**Hint:** no, `GET` does not extend TTL. You can use `GETEX key EX 1800` if supported by Redis/client, while also defining an absolute lifetime limit and logout/revocation policy.

### Exercise 5 — Multi-Instance Cache

Three instances use Caffeine `expireAfterAccess(5 minutes)`. A key on instance A is read every minute, while B is not read for 7 minutes. What happens?

**Hint:** idle deadlines are **per-instance**. Instance A's entry may remain valid while B's may have expired; sharing/invalidation policies are needed if cross-instance freshness matters.

### Exercise 6 — Choosing a Policy

A report is read every second, updated in the database every 30 minutes, and users tolerate at most 5 minutes of data lag. Should you use only `expireAfterAccess(5 minutes)`?

**Hint:** no. Continuous hits extend the deadline and can retain stale copies past 5 minutes. You need post-write TTL/refresh aligned with data age and invalidation when the report changes; exact deadlines must account for how the source publishes data.

## Summary

**Expire after write** counts time from **the most recent cache value creation or replacement**; frequent reads do not extend it. **Expire after access** counts time from **the most recent qualifying access**; hot keys can be retained for a long time, while cold keys expire when inactive. Both policies have value: post-write sets a revalidation window for the copy, while post-access retains actively used keys. You can combine both in Caffeine or design hard age limits alongside sliding TTL in Redis. Freshness and correctness still require invalidation/updates, versioning, race controls, and reading authoritative sources at critical steps. Verify your choice through **hit/miss, source load, p95/p99, capacity, TTL extension cost, and actual data age**.
