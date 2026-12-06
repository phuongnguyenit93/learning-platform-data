# Time to Live (TTL) and Age Limits of a Cache Entry

A cache entry should not be used forever just because it was loaded successfully. Data at the source may change, access permissions may be revoked, or the value structure may no longer match the application version. **Time to Live (TTL)** is a mechanism that sets a time limit on using a cache entry, helping the application periodically return to the data source or trigger a refresh process. TTL also helps infrequently used entries gradually leave the cache, but **TTL does not automatically verify that the data is still correct**.

This lesson belongs to the **TTL and Expiration** chapter of the **DATA_CACHING** module. We will define the age of a cache entry, distinguish expiration types, choose TTL thresholds and **hard age limits**, and then implement them with **Caffeine**, **Redis**, and **Spring Cache**. This design directly connects to cache keys, eviction, invalidation, cache stampede prevention, distributed caching, and operational effectiveness measurement. The goal is to reduce latency and source load while controlling **correctness, freshness, and capacity**.

## 1. Foundational Concepts

Consider cache-aside: when a request does not find a key in the cache, the application reads from PostgreSQL and stores the result to serve subsequent reads.

| Concept | Practical Definition | Avoid Confusing With |
| --- | --- | --- |
| **Cache entry** | An item consisting of a key, a value, and possibly metadata such as load time or expiration deadline | Record at the authoritative source |
| **Entry age** | The elapsed time since the entry was written/revalidated according to the chosen policy | Time since the source record was created |
| **TTL** | The duration an entry is allowed to exist or be considered valid under a specific expiration rule | Guarantee that data is always fresh relative to the source |
| **Expire / expiration** | The entry has passed its deadline and is not served as a valid cache hit | Eviction due to capacity pressure |
| **Hard age limit / hard deadline** | The final boundary after which the old value is **not served**, even during a refresh or source failure | Soft refresh threshold |
| **Refresh** | Attempting to update the value via a new load | Deleting an expired entry or guaranteeing it is fresh |
| **Invalidation** | Proactively invalidating one or more entries due to change information from the source | Automatic expiration by the clock |
| **Eviction** | Removing entries due to memory limits, entry count limits, or replacement policy | TTL expiration |

In a cache with only a fixed post-write TTL, this can be described as:

```text
writeAt     = time the cache entry was stored
TTL         = 60 seconds
expiresAt   = writeAt + 60 seconds
entryAge(t) = t - writeAt
```

Under conditions of reading/writing in the same process with a monotonic clock and no entry updates, the cache can return the value when `entryAge(t) < TTL` and treat it as a miss from the expiration time onward. If another policy such as **expire-after-access** is used, the expiration deadline is adjusted on access; in that case, TTL cannot be understood merely as the age since the initial write.

**Important rule:** you must explicitly specify **which event starts the TTL**, which actions **renew the TTL**, and whether **serving values past expiration** is permitted.

## 2. TTL Is Not Synonymous with Always-Fresh Data

Suppose the system caches reference prices:

```text
09:00:00  PostgreSQL: price=250000; Redis loads price=250000, TTL=30s
09:00:03  PostgreSQL commits price=240000
09:00:05  GET -> Redis has price=250000, still has TTL
09:00:29  GET -> Redis may still return price=250000
09:00:30  Redis entry expires
09:00:31  GET -> miss; reads source and loads price=240000
```

At `09:00:29`, the **cache entry age** is nearly 29 seconds, while the **staleness of the data relative to a source change** is nearly 26 seconds. These two quantities are not the same.

Conversely, a source record that **has not changed for a whole year** can still be the most accurate data, whether the cache loaded it 1 second ago or 20 seconds ago. A record's `sourceUpdatedAt` should not be interpreted as "the cache is stale."

In the ideal case consisting of **a single cache tier**, with TTL measured from a **sufficiently fresh authoritative source read**, no serving past expiration, and no stale-write race, if the source changes right after loading, the old result may continue to be returned up until near the end of the TTL. Therefore, TTL helps place **an upper bound on how long a confirmed result is reused**, but final correctness still depends on the source, update timing, and how re-reads are performed.

Situations where TTL **is no longer a system-wide staleness bound**:

- Re-reading from a **lagging read replica** after the cache expires.
- An L1 value reloaded from **L2 containing an old copy**, resetting the L1 age.
- Having **stale-while-revalidate**, **stale-if-error**, or a fallback serving old copies past expiration.
- A request that started before commit writing old data back into the cache **after invalidation**.
- TTL being **extended on every access**; frequently read keys might never expire.

For final checkout prices, quotas, or sensitive access permissions, even a very short TTL **does not replace verification on the authoritative path**.

## 3. Expiration Types and Their Effect on Entry Age

### 3.1. Expire-after-write: Limit from the Most Recent Write

Each time a value is successfully written or updated in the cache, the deadline starts over:

```text
10:00:00  SET product:42, TTL=30s  -> expires at 10:00:30
10:00:12  GET                      -> does not change deadline
10:00:20  GET                      -> does not change deadline
10:00:30  GET                      -> miss due to expiration
```

This type is simple, easy to budget age for, and suitable for cache-aside patterns with time-based freshness. However, **each write of an old value** can also reset the TTL mark; therefore, refreshing from an insufficiently fresh source must be avoided.

### 3.2. Expire-after-access: Expire When No Longer Used

An entry expires if it is not read/written for a specified duration:

```text
10:00:00  PUT  -> expected deadline 10:00:30
10:00:20  GET  -> deadline shifted to 10:00:50
10:00:40  GET  -> deadline shifted to 10:01:10
... if GET occurs every 20s, the entry can live for a very long time
```

This strategy is useful when wanting to retain frequently used entries and evict idle ones. However, **it is not a hard age limit**; data can stay stale indefinitely if relying solely on expire-after-access without a source-checking mechanism.

### 3.3. Absolute Deadline: A Fixed Point in Time

Instead of just having "20 seconds left," each entry carries a defined **final point in time**, for example:

```text
validatedAt  = 10:00:00
hardExpireAt = 10:01:00
```

When passing through multiple cache tiers, the `hardExpireAt` mark **must not be extended** just because an upper tier recently copied the value. If a reader cannot determine freshness while the contract requires a hard limit, it must read from an appropriate source or return a controlled error.

A deadline can be enforced using the remaining TTL at each tier, or using metadata and checking at read time. Absolute deadlines across multiple machines require accounting for **clock skew**; a timestamp transmitted over the network is just data and does not replace time synchronization and identifying a trustworthy timestamp issuer.

### 3.4. Soft TTL and Hard TTL

A flexible design approach:

- **Soft TTL:** after 40 seconds, the application should attempt to refresh. If the business allows, the old value may still be served while the refresh is running.
- **Hard TTL:** after 60 seconds from the last appropriate source validation, **the old copy must no longer be returned**; it must wait for a refresh or handle according to the error policy.
- **Successful refresh:** resets the deadline based on the new valid confirmation; a failed refresh **does not automatically extend the hard TTL**.

```mermaid
flowchart TD
    A[Read cache entry] --> B{Past hard deadline?}
    B -->|Yes| F[Do not serve old copy; read source or return error]
    B -->|No| C{Past soft TTL?}
    C -->|Not yet| D[Return cache hit]
    C -->|Yes| E[Trigger controlled refresh]
    E --> G[Only serve stale if contract still permits]
```

This is an **application policy**, not a uniform feature name across all products. For example, Caffeine's `refreshAfterWrite` and Redis expiration do not automatically create the same soft/hard TTL contract without explicit coordination.

## 4. Choosing TTL from Business Requirements

There is no TTL that is "right for every kind of data." First, ask:

1. **How slowly can a change at the source appear?** Product descriptions and payment statuses have different tolerance levels.
2. **How many times is the entry read and is it valuable to reuse?** A TTL that is too short can lower hit rates; too long can retain stale data.
3. **How many cache misses can the source handle?** Traffic spikes or many keys expiring simultaneously can overload the source.
4. **Is there reliable invalidation?** TTL can serve as a fallback path when events are lost or delayed.
5. **Are there multiple cache layers or replicas?** You must account for the latency of **the entire read path**.
6. **When the source fails, is serving stale allowed?** If so, what is the final limit, and is the data timestamp displayed?

### Illustrative Selection Matrix

These are **exercise assumptions**, not default values or technical guarantees for every product:

| Case | Starting TTL to Experiment With | Business Conditions to Verify |
| --- | --- | --- |
| Rarely changing product description content | 5–15 minutes | Is there a deletion mechanism when editing content, and is staleness within this window acceptable? |
| Reference prices on listing pages | 15–30 seconds | Actual price finalized at the authoritative place; does invalidation latency meet requirements? |
| Public configuration catalog | Several minutes to several hours | Is an emergency kill switch or immediate change required? |
| `NOT_FOUND` results for frequently created new resources | 2–10 seconds | Avoid hiding newly created records; must delete negative entry on create |
| Aggregated dashboards | 1–15 minutes | Is a "data as of..." timestamp shown and are reference reports distinguished from reconciliation? |
| Access permissions or transaction limits | Do not infer safety from a single TTL | The decision path must check via an authoritative mechanism according to revocation/business rules |

### Budgeting Across the Entire Read Path

Suppose the product owner requires: "After commit, the reference price must appear on the read path within **at most 30 seconds**."

One nominal budgeting approach:

```text
Wait time for cache entry to be rechecked:         <= 20 seconds
Source read / reload with enforced timeout:        <= 5 seconds
Propagation, queuing, and variance:                <= 5 seconds
------------------------------------------------------------------
Design budget:                                     30 seconds
```

These numbers are only meaningful if each limit **is enforced**, and responses after the deadline do not return old values. Do not blindly sum these numbers if steps run in parallel or retries are unbounded; you need realistic modeling and testing of failure paths.

If the requirement is only a **probabilistic SLO** ("99% of changes reflected within 30 seconds"), that differs from a **hard limit** ("no read after 30 seconds may see the old copy"). Measuring P99 cannot substitute for checking a hard deadline at read time.

## 5. How Does TTL Relate to Invalidation and Eviction?

TTL, invalidation, and eviction solve three different problems:

| Mechanism | Trigger | Impact |
| --- | --- | --- |
| **TTL expiration** | The entry's time has elapsed per policy | Not served as an unexpired hit; may be removed from cache |
| **Invalidation** | The system knows source data or dependencies changed | Deletes/marks invalid immediately without waiting for TTL |
| **Eviction** | Entry count, capacity, or replacement strategy exceeds threshold | Removes entries to control resources, even while TTL remains |

For example, Redis may **evict** a key with 25 seconds of TTL left when memory exceeds its limit. A subsequent read must handle the **cache miss** by reloading from the source; one cannot infer that the source deleted the record. Conversely, a value whose TTL has not expired can still be wrong immediately after an admin edits the source record, so proper invalidation is needed.

### TTL Does Not Replace Event-Driven Invalidation

```mermaid
sequenceDiagram
    participant W as Writer
    participant DB as PostgreSQL
    participant C as Redis
    participant R as Reader
    W->>DB: UPDATE + COMMIT new version
    W->>C: Invalidate key after commit
    R->>C: GET -> miss
    R->>DB: SELECT new version
    DB-->>R: Return new version
    R->>C: Re-cache with TTL
```

In practice, you must handle failed invalidation channels, duplicate or out-of-order events, and **stale fill**: an old read that started before commit can write old data back **after** invalidation completes. If the business requires strong guarantees, you must use version/generation, atomic conditional writes, or reads from the authoritative source; a single `DEL` and a TTL do not eliminate all races.

### Negative TTLs Should Usually Be Shorter

A `NOT_FOUND` result can become invalid immediately after a new record is created. Therefore, negative caching typically uses a short TTL, an explicit negative marker, and invalidation after `CREATE`. However, a `404` caused by missing permissions, timeout, or source error must not automatically be interpreted as "does not exist."

## 6. Redis: TTL Commands and Expiration Semantics

Redis allows setting expiration in seconds, milliseconds, or an absolute timestamp. Example:

```redis
SET catalog:prod:product:v2:t:tenant-A:id:p-42 "{\"price\":250000}" EX 60
TTL catalog:prod:product:v2:t:tenant-A:id:p-42
PTTL catalog:prod:product:v2:t:tenant-A:id:p-42
```

- `EX 60` sets a **60-second** expiration for the newly written key.
- `PX 1500` sets a **1,500-millisecond** expiration.
- `EXAT` and `PXAT` set an absolute expiration time using a Unix timestamp in seconds or milliseconds.
- `TTL key` returns remaining seconds; `PTTL key` returns remaining milliseconds.
- `TTL` or `PTTL` returns **-1** if the key exists but has no expiration, and **-2** if the key does not exist.
- `EXPIRE key 60` sets or updates the TTL of an existing key; `PERSIST key` removes the expiration so the key does not auto-expire by TTL.
- A normal `GET` **does not automatically extend TTL**.

Be careful when updating a value:

```redis
SET my:key "value-v1" EX 30
SET my:key "value-v2"
TTL my:key
```

A new `SET` command **removes the previous expiration by default**, unless an appropriate retention option like `KEEPTTL` is used. The snippet above usually results in `TTL = -1`. If the application relies on TTL to limit age and one write branch forgets `EX/PX`, the entry can persist indefinitely with respect to expiration. Set TTL within the same write operation to avoid the gap between `SET` and `EXPIRE`:

```redis
SET my:key "value-v2" EX 30
```

**Redis handles expired keys via passive access checks and active scanning.** An expired key may not be reclaimed from physical memory immediately, but on normal access Redis checks the expiration and does not return it as a valid value. Thus, **memory not dropping immediately does not prove TTL isn't working**. You must distinguish expired keys, evicted keys, and keys without TTL.

### Configurations to Check

- What `maxmemory` limit and `maxmemory-policy` are set? Unexpired keys may be evicted.
- Do any keys lose TTL due to overwrite commands or other serializers/writers?
- TTL is the expiration of the **physical key in Redis**, while Spring Cache's cache name and prefix may alter the key name.
- When Redis is unavailable, will the application read the source, serve bounded stale data, or return an error?
- If multiple services share Redis, are TTLs and key namespaces managed consistently according to contract?

Do not treat seeing a key in Redis as proof that the application will always retrieve it: TTL, eviction, access permissions, and network errors can all turn the read path into a miss.

## 7. Caffeine: Expire-After-Write, Expire-After-Access, and Refresh

Caffeine is an in-process JVM cache, typically offering low access latency. Example limiting entry count and TTL from write time:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.UUID;

Cache<UUID, ProductView> productCache = Caffeine.newBuilder()
    .maximumSize(50_000)
    .expireAfterWrite(Duration.ofSeconds(60))
    .recordStats()
    .build();
```

An entry written to the cache can be considered expired after 60 seconds even if continuously read. Switch to `expireAfterAccess(Duration.ofSeconds(60))` if entries should expire after 60 seconds **without access**, while understanding **there is no age limit from source validation** if using only this mechanism.

### Different TTLs Per Entry

Caffeine supports the `Expiry<K,V>` interface to define per-value expiration times. Conceptual example: `FOUND` values have a 60-second TTL, while `NOT_FOUND` markers have only 5 seconds.

```java
Expiry<String, LookupResult> expiry = new Expiry<>() {
    @Override
    public long expireAfterCreate(String key, LookupResult value, long now) {
        return TimeUnit.SECONDS.toNanos(value.isFound() ? 60 : 5);
    }

    @Override
    public long expireAfterUpdate(String key, LookupResult value,
                                  long now, long currentDuration) {
        return TimeUnit.SECONDS.toNanos(value.isFound() ? 60 : 5);
    }

    @Override
    public long expireAfterRead(String key, LookupResult value,
                                long now, long currentDuration) {
        return currentDuration; // Do not extend on every read.
    }
};
```

This is an **illustrative snippet**; it requires importing `Expiry`, `TimeUnit`, and defining `LookupResult` in the project. Per-entry TTL policies allow choosing age by semantics, yet every result must still be checked for freshness and errors per business contract.

### Refresh-After-Write Is Not Expiration

Caffeine provides `refreshAfterWrite` for caches with a suitable loader. After the refresh threshold, an access can trigger an **asynchronous** reload and typically still returns **the old value while the refresh runs**. This differs from `expireAfterWrite`, where an expired entry is not served as a normal hit.

```java
LoadingCache<String, ProductView> cache = Caffeine.newBuilder()
    .maximumSize(50_000)
    .refreshAfterWrite(Duration.ofSeconds(40))
    .expireAfterWrite(Duration.ofSeconds(60))
    .build(key -> authoritativeProductReader.load(key));
```

The sketch above illustrates **soft refresh at 40 seconds** and expiration at 60 seconds. Meeting a **true hard deadline** must also account for slow or failing refreshes, readers reading from stale replicas, and other cache layers. `refreshAfterWrite` does not guarantee the value is refreshed at exactly second 40: refreshes are typically triggered by an access after the threshold and may complete late.

**Local Caffeine does not automatically share expiration times or invalidation across instances.** Another instance may retain its own copy until its TTL; invalidation must be synchronized or the defined consistency model accepted.

## 8. Spring Cache: TTL Belongs to the Provider

Spring's `@Cacheable` attaches caching to a method, but **has no standard TTL parameter directly on the annotation**. TTL is managed by the specific `CacheManager`/provider.

```java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    // Authorization must be performed before calling this reader.
    @Cacheable(
        cacheNames = "productCardV2",
        key = "#p0.toString() + ':' + #p1.toString()",
        unless = "#result == null"
    )
    public ProductCard read(UUID tenantId, UUID productId) {
        return repository.findByTenantIdAndId(tenantId, productId)
            .map(ProductCard::from)
            .orElse(null);
    }
}
```

The example above requires imports, a constructor, and definitions of `ProductRepository` and `ProductCard` in the project. The key includes `tenantId` and `productId` to prevent cross-tenant data mixing; the method must be called through the Spring proxy for `@Cacheable` to take effect. On a cache hit, the method body **does not run**, so actor-based authorization must be enforced at a layer always invoked before the reader.

With Spring Data Redis, you can configure TTL for the `productCardV2` cache using `RedisCacheConfiguration`:

```java
RedisCacheConfiguration productConfig =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofSeconds(60))
        .disableCachingNullValues();

// Example configuration for RedisCacheManager when building cache regions:
// .withInitialCacheConfigurations(Map.of("productCardV2", productConfig))
```

With `CaffeineCacheManager`, you can configure a builder with `expireAfterWrite`. Exact configuration depends on the Spring version and how `CacheManager` is built; check the provider's actual TTL instead of assuming every cache gets a TTL from the annotation.

Also distinguish:

- `@Cacheable`: reads cache and computes/loads on miss.
- `@CachePut`: executes the method and stores the result; may **reset the TTL** for the key.
- `@CacheEvict`: invalidates; it is not a refresh and does not automatically guarantee ordering with transaction commits.

When updating source data, you must determine the timing of **post-commit** invalidation, prevent re-writing old values, and handle races rather than relying solely on long or short TTLs.

## 9. Multiple Cache Tiers: Age Limits Do Not Propagate Automatically

A common read path:

```text
Application -> Caffeine L1 (expire-after-write 15s)
            -> Redis L2 (TTL 20s)
            -> PostgreSQL
```

Scenario:

```text
T=0s   L1 and L2 have the same source-confirmed version
T=1s   PostgreSQL commits a new version
T=15s  L1 expires, reads old copy again from Redis L2 (TTL still remaining)
        L1 writes that copy and starts a new 15s TTL
T=20s  L2 expires
T=29s  L1 can still return the old copy loaded at T=15
T=30s  L1 finally expires
```

**The limit from the source is not `min(15s, 20s)`.** Each tier can extend age locally when copying an old entry from another tier.

### A Strategy for Preserving Hard Age

Include metadata about the **source validation time** in the value:

```json
{
  "schemaVersion": 2,
  "sourceRevision": 147,
  "validatedAt": "2026-12-05T02:00:00Z",
  "hardExpiresAt": "2026-12-05T02:01:00Z",
  "payload": {
    "productId": "p-42",
    "name": "Backpack"
  }
}
```

When L1 loads from L2, it must not blindly set `hardExpiresAt = now + 60s`. If only 7 seconds remain before the hard deadline, L1's usage limit must also be **at most 7 seconds** (after accounting for clock skew and transmission time).

If using a monotonic clock to measure TTL within the same JVM, do not send that clock's value directly to another instance for comparison. When exchanging metadata across the network, you can use timestamps from managed clocks, or pass remaining lifetime/measured age with safety margins and clock-skew handling. Ensure `validatedAt` genuinely represents an **authoritative source read**, not a reload from the L2 cache.

**Important:** a source read timestamp does not prove the source hasn't changed after that point. It only helps control **the age of the validation**. If you need to know whether a new version exists, you must add invalidation, revision checks, or a sufficiently consistent read path.

## 10. TTL and Source Load When Many Entries Expire Simultaneously

A TTL that is too short does not just reduce hit rate. If a large number of keys are written at the same time and share the same expiration, they can expire all at once:

```text
12:00:00  50,000 products are prewarmed with TTL 60s
12:01:00  Many keys expire simultaneously
12:01:01  Many miss requests -> concurrently query PostgreSQL
```

This is a common cause of **cache stampede/thundering herd**. Mitigations:

1. **TTL jitter:** if the business limit is 60 seconds, spread TTLs randomly, e.g., **50–60 seconds**, avoiding exceeding the hard 60-second boundary.
2. **Per-key single-flight/coalescing:** one process coalesces concurrent requests for a key into a single load.
3. **Source load limiting:** semaphores, rate limits, timeouts, backoff, and bounded queues.
4. **Controlled early refresh:** proactively refresh hot keys before expiration, without serving past the hard deadline.
5. **Tiering and selective prewarming:** warm truly popular data instead of the entire key set.
6. **Distributed coordination when needed:** distributed locks must have timeouts, mechanisms to prevent stale writers, and fallback plans; do not assume locking is a complete solution.

Caffeine can coalesce loading for the same key within one instance when using an appropriate loader, but does not coalesce misses across different instances. Redis is a shared cache, yet **does not automatically guarantee only one application runs the source query** when a key expires; application-level coordination may still be necessary.

### Choosing Too Long a TTL Also Has Costs

Long TTLs keep data longer, potentially increasing memory footprint and stale serving duration if invalidation fails. Yet it **does not guarantee an entry survives its full TTL**: eviction can drop keys early due to capacity pressure. TTL must therefore be designed alongside cache size, key cardinality, eviction policy, and capacity headroom.

## 11. Handling Source or Cache Failures

When Redis fails, a cache misses, or an entry exceeds its hard deadline, the system must have a **per-data-type error policy**:

| Data / Action | When Source Cannot Be Re-read | What Must Be Protected |
| --- | --- | --- |
| Non-critical article content or descriptions | Bounded stale copy may be used with "last updated" info if business permits | Do not serve stale past agreed limits |
| Reference dashboards | Old snapshot with timestamp may be returned | Do not present as real-time figures |
| Final price at order checkout | Reject/retry when unverifiable | Do not decide price using a potentially stale cached copy |
| Sensitive access permissions | Follow an appropriate fail-closed policy | Do not allow actions simply because a cached permission still exists |
| Inventory used for reservation | Verify/reserve at authoritative source or return error | Do not oversell due to stale cache data |

**Stale-while-revalidate** and **stale-if-error** can improve availability and latency for low-risk data; however, they are **exceptions to expiration policy** and need dedicated soft/hard deadlines. Never let an exception-handling branch silently return expired values indefinitely.

Distinguish two questions: "**Is serving an old copy allowed?**" is a business decision; "**Is data still in RAM or Redis?**" is merely a technical state.

## 12. Measuring TTL and Operational Effectiveness

Configuring `TTL=60s` is not enough to prove the system meets its goals. Observe **speedup effectiveness, source load, capacity, and freshness**:

| Metric | Question It Answers |
| --- | --- |
| Cache hit/miss rate by cache region | How many reads is the TTL allowing to be reused? |
| Misses by cause: absent, expired, evicted, decode error | Are source reads coming from TTL or RAM pressure? |
| Entry age at hit time (age histogram) | How old are the entries the application typically serves? |
| Refresh success/failure and refresh duration | Is the soft refresh threshold effective? |
| Stale response count and stale age | Are any reads exceeding soft TTL or hard deadline? |
| Event-to-visible lag, stale-read sampling | After a source change, how long until users see the new version? |
| GET p95/p99 latency and source QPS | Is an overly short TTL causing miss storms or higher latency? |
| Memory, key count, evictions, Redis expired keys | Is capacity under control? |
| Invalidation lag/failure | Is TTL having to carry every change because deletion is failing? |
| Clock skew or anomalous age metadata | Are deadlines across nodes being interpreted correctly? |

Do not attach millions of `tenantId` or `userId` values as high-cardinality metric labels. Group by cache type and endpoint group; when investigating specific keys, use logs/tracing with appropriate access controls and avoid storing sensitive data.

### A TTL Comparison Experiment

Assuming the same steady request set, test TTLs of 15, 30, and 60 seconds:

| Test TTL | Expectation | Risks to Measure |
| --- | --- | --- |
| **15 seconds** | Less frequent use of older cached copies | More misses, higher source load |
| **30 seconds** | Initial balance between hit rate and age | Does it satisfy business freshness? |
| **60 seconds** | May increase hit rate and reduce reloads | Stale copies may persist longer when invalidation fails |

These are only **hypotheses to measure**; there is no guarantee that hit rate scales linearly with TTL or that one TTL level is always optimal. Access patterns, eviction policy, key count, and data change frequency determine actual results.

## 13. Key Verification Cases

| Scenario | Expected Outcome |
| --- | --- |
| Continuous cache hits with expire-after-write | TTL is not extended by each GET |
| Continuous cache hits with expire-after-access | Deadline shifts with access as designed; not used as hard age without additional limits |
| Redis SET overwrites a key that has a TTL | New key still has an intentional TTL, avoiding accidentally becoming non-expiring |
| Key just past TTL | Read path handles miss/refresh per policy; does not assume source deleted the data |
| Key has TTL left but is evicted | Application reloads normally; does not assume key always survives full TTL |
| Source changes while key is unexpired | Invalidation or freshness deadline ensures read path sees new version within bounds |
| Old reader fills cache after writer invalidation | Staleness does not exceed contract; use revision/fencing if needed |
| L1 cache loads old copy from L2 | Does not reset hard age to L1's new write time |
| Read replica lags after TTL expires | Newly loaded copy is not assumed latest if source is still stale |
| Refresh fails right before hard deadline | Does not serve stale indefinitely; falls back/errors per business rules |
| Many keys expire simultaneously | Rate limits, jitter, and coalescing keep source QPS within bounds |
| Cache schema or key namespace changes | Old-version data is not decoded incorrectly under the new schema |
| Same ID across two tenants | Tenant A's TTL and key do not mix with tenant B's data |
| Servers have clock skew | Age/deadline metadata is not interpreted as negative or infinitely extended |

Some bugs only surface when **advancing a test clock or controlling time with a ticker**, actively inducing races between read-fill and invalidation, or intentionally failing Redis/the source right at expiration. Do not test only a single `PUT` followed by `GET`.

## 14. Applied Exercise: A Multi-Tier Catalog System

A system has the read path:

```text
Client -> API -> Caffeine L1 -> Redis L2 -> PostgreSQL primary
```

Reference price data may reflect changes with at most **30 seconds** of delay. The system currently configures:

- Caffeine `expireAfterAccess(20s)`.
- Redis `SET EX 30`.
- No event-driven invalidation.
- On Redis timeout, the API may serve old copies from Caffeine.
- Some read requests go to a PostgreSQL read replica, occasionally lagging by up to 8 seconds.

Analyze:

1. Why can `expireAfterAccess(20s)` retain stale prices longer than 30 seconds when the endpoint is called continuously?
2. If L1 is changed to `expireAfterWrite(10s)`, why can reloading from Redis L2 still extend the result's age relative to the source?
3. What latency segments beyond Redis TTL must be counted when the read source is a replica?
4. What mechanisms must be added to guarantee a 30-second **hard freshness deadline**, even when Redis or PostgreSQL fails?
5. If 500 popular keys expire in the same second, what approaches help avoid sending too many reads to PostgreSQL?
6. Which metrics prove the system reduces load while still meeting the reference price requirement?

**Hint:** age must be bounded **from a sufficiently fresh source validation**, without letting tiers extend the deadline; combine post-commit invalidation, a consistency-appropriate read path, and a fail policy when freshness cannot be verified. If the hard limit truly cannot be met during an outage, the application must **not return old copies as guaranteed valid data**. TTL is only one part of that design.

## Conclusion

TTL sets a time limit for **a cache entry under the chosen expiration policy**; it **does not automatically guarantee data matches the source at read time**. Expire-after-write limits age from write time, expire-after-access serves to remove unused data, and refresh-after-write assists updates without replacing a hard deadline. In real-world design, you must define the TTL start event, renewal behavior, hard age limits, invalidation, multi-tier cache effects, failures, and source latency. Choose and measure TTL alongside hit/miss rates, latency, evictions, source load, and **time to visibility of new versions** so caching is both fast and accurate within business-acceptable freshness.
