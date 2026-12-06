# Designing Fixed TTL and Per-Entry TTL

## Learning Objectives

Within the **TTL and Expiration** chapter of the **DATA_CACHING** module, this lesson helps you design cache lifetimes to reduce latency and data-source load while controlling correctness, freshness, and capacity. After this lesson, you can:

- Distinguish **fixed TTL**, **per-entry TTL**, and **absolute expiration deadline**.
- Understand the differences among **expire-after-write**, **expire-after-access**, **physical TTL**, **soft TTL**, and **staleness bounds**.
- Choose TTLs based on data mutation characteristics, re-read demand, business timing, and freshness budgets; identify cases **not to cache**.
- Design separate lifetimes for found results, non-existent results, rarely changing configurations, campaign-scoped data, and tenant-scoped data.
- Practice configurations and operational considerations with **Caffeine, Redis, and Spring Cache**.
- Verify effectiveness via hit ratio, latency, source read counts, evictions, stale data, and behavior when many keys expire simultaneously.

## 1. What Is TTL and What Does It Control?

**Time to Live (TTL)** is the duration a cache entry is considered valid under an established lifecycle policy. In a common design, once an entry expires, the next read will not use that value as a valid cache hit; the application must reload, revalidate, or handle it via another strategy.

For example, an entry written at **10:00:00** with a **300-second** TTL:

```text
10:00:00                          10:05:00
    |--------------------------------|
    |          TTL duration          |
    |                                |
 Cache write                     Expiration
```

In the **expire-after-write** model:

```text
expiresAt = timeOfWrite + configuredTTL
```

The formula expresses the basic idea; how a provider manages timestamps, precision, and entry cleanup depends on the technology. A **read** within the TTL window does not automatically renew the deadline under an expire-after-write policy. An **update write** to the entry usually resets the expire-after-write mark.

**What TTL does not prove:** that the data source remained unchanged at 10:04. If the database was updated at 10:01 without invalidation or revalidation, an entry with remaining TTL can still hold stale data.

Distinguish carefully:

| Concept | Meaning | Common Misconception |
| --- | --- | --- |
| **TTL** | Intended duration to keep an entry valid | Not synonymous with time data is guaranteed accurate |
| **Expiration** | Entry has expired and is no longer accepted under policy | Entry is not necessarily physically deleted at the exact expiration millisecond |
| **Eviction** | Provider removes entry due to quota/memory management | Can happen **before TTL** |
| **Invalidation** | Application proactively deletes/invalidates because data changed | No need to wait for TTL to elapse |
| **Refresh/revalidation** | Re-reading or verifying data against the source | Can happen before the entry expires |
| **Freshness** | Whether data still aligns with source state and business rules | Cannot be deduced solely from entry age |

Good TTL design must specify **which values may be used, for how long, after which events they must be discarded, and what happens upon expiration**.

## 2. Fixed TTL: One Common Expiration Rule

**Fixed TTL** applies the same duration to entries within a configuration scope, typically a cache, domain, or result category:

```text
product-detail: all entries have TTL = 5 minutes
category-tree:  all entries have TTL = 30 minutes
```

A product cache might use:

```text
product:123 -> cached at 10:00 -> expires at 10:05
product:456 -> cached at 10:03 -> expires at 10:08
product:789 -> cached at 10:04 -> expires at 10:09
```

Here, the **durations** are equal, while the **absolute expiration timestamps** differ because the entries were written at different times.

### 2.1. Advantages

- Simple, easy to explain and verify.
- Convenient to set TTL per cache name/domain in Spring Cache or Caffeine.
- Easy to predict maximum copy age *from cache write time*, given clear assumptions about the source and loading path.
- Less metadata to store than computing a separate deadline per entry.

### 2.2. Limitations

- Entries in the same domain may have different volatility and acceptable staleness.
- A TTL short enough for promotional pricing may cause rarely changing products to miss continuously.
- A TTL long enough to boost hit ratio may mask price changes or sensitive information.
- Fixed TTL does not align automatically with business milestones: ticket sales ending at 18:00, promotions ending at 23:59, or tokens expiring at a source-defined timestamp.

Fixed TTL **works best** when a group of entries shares relatively similar update behavior, freshness requirements, and query costs.

## 3. Per-Entry TTL: Each Entry Has Its Own Duration

**Per-entry TTL** lets each key/value receive an individually calculated lifetime. TTL can vary by:

- **Result type:** FOUND vs. NOT_FOUND; negative caching usually needs a shorter duration because a resource might soon be created.
- **Business timing:** promotional prices valid only until a campaign ends.
- **Source characteristics:** frequently modified records vs. rarely changing records have different staleness bounds.
- **Data scope:** tenant, region, data tier, or contract-specific rules.
- **Risk level:** public content may tolerate stale data; permission state or transaction-deciding values demand stricter handling.

Examples:

| Entry | Context | Starting TTL to Test |
| --- | --- | --- |
| `product:SKU-123` | Rarely changing description | 10 minutes |
| `product:SKU-999` | Successful lookup but **not found** | 20 seconds |
| `promotion:campaign-7` | Campaign ends in 90 seconds | At most 90 seconds, usually minus a safety margin |
| `config:tenant-42` | Requires config sync within 60 seconds | At most 60 seconds or event-driven invalidation |
| `availability:warehouse-3:SKU-123` | Inventory changes constantly | Possibly do not cache for order decisions; needs dedicated design |

These are **policy examples**, not standard Caffeine, Redis, or Spring Cache TTLs. Every value must be tuned to business rules and operational metrics.

### 3.1. Two Ways to Organize Per-Entry TTL

**Approach A: split into caches/domains with different TTLs.**

```text
positive-product-cache -> 10 minutes
negative-product-cache -> 20 seconds
promotion-cache        -> 1 minute
```

This approach is simple when the number of groups is small and each group has a clear policy.

**Approach B: each entry carries its own expiration info.**

```json
{
  "key": "pricing:prod:offer:v2:sku-SKU-123",
  "cachedAt": "2026-12-05T03:00:00Z",
  "businessDeadline": "2026-12-05T03:02:30Z",
  "sourceVersion": 42,
  "data": {
    "price": 199000,
    "currency": "VND"
  }
}
```

The application calculates TTL at write time from `businessDeadline` or a dynamic rule; the cache provider must **actually receive that TTL**. Simply adding a `businessDeadline` field to JSON does not make Redis/Caffeine expire on time.

If choosing Approach B, enforce **min/max TTL bounds, clock handling, negative values, and overflow checks**, and verify the value/source is still valid before caching.

## 4. Relative TTL, Absolute Deadline, and Access Renewal

The following three policies behave differently even when all are expressed as "300 seconds."

### 4.1. Expire-After-Write: Counted from Write

```text
10:00 write key     10:02 read key    10:05 expire
     |-------------------|-------------------|
     |      reads do not extend deadline     |
```

If the key is rewritten at 10:04, the expire-after-write deadline **may reset** per provider configuration. This makes sense when a fresh copy was loaded or validated as required. However, if the application rewrites the same old data to extend cache lifetime without checking the source, it can unintentionally prolong staleness.

### 4.2. Expire-After-Access: Counted from Most Recent Access

```text
10:00 write    10:04 read     10:08 read     10:13 expire if unread
     |--------------|--------------|----------------|
      5-min TTL extended after each qualifying access
```

An **expire-after-access** policy helps evict unused entries to free memory, but **should not be used as the sole freshness-bounding mechanism**. A continuously read hot key can live indefinitely in terms of copy age unless bounded by post-write limits, refreshes, or invalidation.

If the goal is both retaining active keys and limiting stale data, you can combine an **inactivity limit** with a **time limit since write/validation**. Do not describe expire-after-access as a TTL guaranteeing data is at most 5 minutes old.

### 4.3. Absolute Deadline: Must Not Exceed Business Milestone

For example, a promotion ends at **12:03:00 UTC**. An entry cached at 12:01:30 UTC has **only 90 seconds remaining**, even though the domain's default TTL is 10 minutes.

```text
Write TTL = min(policy TTL, remaining time until deadline)
```

If adding a safety margin for clock skew or communication, reduce the TTL further. If the deadline has passed, **do not cache under the old promotional terms**. For scheduled transitions, invalidation or building fresh data right at the boundary may still be necessary.

**Key distinction:** relative TTL decides how long from storage time; absolute deadline defines a final point that cannot be crossed. Redis supports both relative and absolute expiration commands, whereas in-process caches may need to compute remaining duration themselves.

## 5. How to Choose TTL Based on Evidence

Do not pick a TTL just because "5 minutes sounds reasonable." Evaluate five categories of information:

1. **Freshness requirements:** how long can stale data be tolerated? What happens if the source updates right after a cache fill?
2. **Update characteristics:** does data change on events, periodically, or at any time? Are reliable timestamps/versions or business deadlines available?
3. **Read repetition:** is the key queried again within the TTL window? Does the hot set shift over time?
4. **Source cost:** does a miss incur high database I/O, CPU, network, or API quota?
5. **Memory budget and expiration load:** long TTLs retain many keys; short TTLs raise misses and can trigger stampedes.

### 5.1. Initial Selection Table

| Data Characteristics | Often Suitable Starting Point | Must Verify |
| --- | --- | --- |
| Rarely changing config with reliable invalidation | Relatively long fixed TTL per domain | Invalidation reaches all instances/cache tiers, even on event failures |
| Each item has its own end time | Per-entry TTL aligned to deadline | Do not return value after deadline; verify clocks and versions |
| Found and not-found results | Different TTLs by result type | Newly created resources are not masked by negative entries |
| Sessions/credentials with source expiry | Never cache past original expiry; often requires source/permission check | Early revocation, permissions, and correctness mechanisms |
| Rapidly changing values with high error impact | Very short TTL or **do not cache** for business decisions | Authoritative source and required transactions |
| Large data, sparse access | Short TTL and appropriate eviction/admission | Memory, key count, actual hit benefit |

### 5.2. A Safer Formula for Entries with Deadlines

Suppose:

- `baseTTL` is the maximum TTL permitted by the domain.
- `deadline` is the timestamp when the value will **definitely become invalid** per a reliable business rule.
- `now` is the timestamp when deciding to write to cache.
- `safetyMargin` is a buffer for clock skew/latency per policy.

Then:

```text
remaining = deadline - now - safetyMargin
entryTTL  = min(baseTTL, remaining)

If entryTTL <= 0: do not write the entry under the current state.
```

Example: caching at **12:00:00**, `baseTTL = 600 seconds`, price validity ends at **12:03:10**, `safetyMargin = 10 seconds`.

```text
Time remaining until deadline = 190 seconds
remaining = 190 - 10 = 180 seconds
entryTTL  = min(600, 180) = 180 seconds

Expected expiration: 12:03:00 (before the 12:03:10 mark).
```

This remains an **upper bound accounting for a known deadline**. If the source changes prices earlier than scheduled, TTL cannot detect it: invalidation, revalidation, or proper source rules are required.

### 5.3. Avoid Misunderstanding Freshness Guarantees

If the source writes data at 10:01 and the app loads an old copy at 10:02 (for example, reading from a lagging replica), assigning a 30-second TTL **does not make that copy correct** for 30 seconds. TTL only governs the lifecycle of the **loaded value**, not the correctness of that load.

Some applications also store `sourceVersion`, `sourceUpdatedAt`, and `validatedAt`; these help decide when to recheck data, yet **internal metadata still does not prove the source hasn't changed** since validation.

## 6. Per-Entry TTL and Tricky Scenarios

### 6.1. Negative Results Need Their Own Lifetime

A non-existent ID can appear after a user creates a new resource. If a negative cache holds a `NOT_FOUND` marker for 10 minutes, requests after creation may keep seeing "not found."

Example:

```text
FOUND     -> 10-minute TTL
NOT_FOUND -> 20-second TTL
```

When creating, deleting, or restoring a resource, **invalidation** of related FOUND/NOT_FOUND states post-commit is required per contract. Short negative TTLs reduce discrepancy windows but do not prevent old requests from writing a NOT_FOUND marker back after creation; strict systems may require version/fencing, load coordination, or re-verification.

**Never cache timeouts or source errors as NOT_FOUND.** Technical failures do not prove a key does not exist.

### 6.2. Expiration Attached to Source-Returned Values

An API might return:

```json
{
  "productId": "SKU-123",
  "price": 199000,
  "validUntil": "2026-12-05T03:02:30Z",
  "sourceVersion": 42
}
```

The application should use `validUntil` only if it is a **meaningful validity boundary in the source contract**. Convert timezones, validate inputs, apply domain caps, and compute TTL close to the **actual write** into the cache. If message processing takes 20 seconds and then writes to Redis with a TTL computed 20 seconds earlier, the remaining retention window will be wrongly extended unless recomputed.

### 6.3. Entries in the Same Domain Having Different Policies

Suppose the domain is `product-detail`, yet:

- Product A has rarely changing public content;
- Product B has content valid only during a limited campaign;
- Product C is tenant-dependent and returned only while access rights remain valid.

A single domain-wide TTL may fall short. You can:

1. **Split cache names/namespaces** by value category and policy;
2. **Use per-entry TTL** from trusted metadata;
3. **Do not cache** cases needing per-decision source permission/state confirmation.

Do not use per-entry TTL as an excuse to skip authorization checks. Two requests from different tenants or permissions must still use properly scoped keys and enforce authorization.

### 6.4. TTL When One Value Depends on Multiple Sources

An aggregated view combining catalog, pricing, and inventory can face multiple deadlines:

```text
catalog valid per policy:           10 minutes
pricing promotion ends in:          90 seconds
inventory must be rechecked after:  15 seconds
```

If caching the **entire view** as one blob, the effective TTL must satisfy **every component**; you might start with `min(600, 90, 15) = 15 seconds`. This easily lowers hit rates. Often it is better to cache each part separately with appropriate TTLs and invalidation, then assemble results on read.

This is a decision about the **scope of cached data**, not just a single TTL number.

## 7. Simultaneous Expiration and Cache Stampede

When an application warms the cache for many keys at the same time, all may share the same deadline under a fixed TTL. Then a large number of keys expire near-simultaneously, creating a burst of loads hitting the source.

```mermaid
flowchart TD
    A[Many entries written at once] --> B[Same 300-second TTL]
    B --> C[Many entries expire at the same time]
    C --> D[Many cache misses]
    D --> E[Spike in source database/API QPS]
    E --> F[p95/p99 latency rises, possible overload]
```

For heavily read keys, even **a single key** expiring can cause hundreds of concurrent requests to reload it. That is a **cache stampede**. Per-entry TTL helps spread expiration times in some cases, but does not stop concurrent requests from racing to load the same key.

### 7.1. Bounded TTL Jitter

**Jitter** varies TTL by a small random amount to avoid having all keys expire at once. If `baseTTL = 300 seconds` is the **maximum freshness limit**, you can only shorten TTL:

```text
jitterPercent = 0.10
randomFactor  = a value in [0, 1]

effectiveTTL = baseTTL × (1 - jitterPercent × randomFactor)

Example TTL range: 270–300 seconds
```

Adding positive jitter to reach 300–330 seconds may **violate the freshness policy** if 300 seconds is already an upper bound. Therefore, distinguish a "target TTL" from a "maximum allowed TTL."

Jitter does not replace **single-flight** (coalescing requests loading the same key), controlled early reloads, concurrent load caps, or source protection on cache misses.

### 7.2. Soft TTL and Hard TTL

Some systems separate:

- **Soft TTL:** past this mark, the system should begin revalidation/refresh and may temporarily serve the old value if the business allows.
- **Hard TTL:** past this mark, an insufficiently fresh value must not be used under policy; the entry is discarded or must be revalidated.

For example, `softTTL=4 minutes` and `hardTTL=5 minutes`. Between minutes four and five, a request may receive old data while triggering a background refresh, **if the business contract permits**. Past hard TTL, stale data must not be silently served indefinitely when the source fails.

This is an **application design**; configuring a single Redis TTL command or a standalone Spring Cache annotation will not necessarily support soft/hard TTL on its own.

## 8. Applying Fixed and Per-Entry TTL with Caffeine

**Caffeine** is an in-process Java cache suitable for read-heavy data needing low latency and clear capacity policies. It provides expiration strategies and supports per-entry timing.

### 8.1. Fixed TTL with expireAfterWrite

Java example:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, Product> productCache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .build();
```

Entries in `productCache` have an expire-after-write duration of **5 minutes from their respective writes**. `maximumSize` bounds the **entry count**, not byte count. If value sizes vary widely, evaluate weight-based limits and actual memory usage.

Caffeine is not durable storage. When an application runs multiple instances, each JVM holds its own cache; a write/delete on one instance does not automatically invalidate another.

### 8.2. Fixed TTL by Inactivity Window

```java
Cache<String, Product> rarelyUsedCache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterAccess(Duration.ofMinutes(5))
        .build();
```

This example expires entries if unaccessed for 5 minutes per provider policy. **It sets no limit on total data age from write time.** For data requiring freshness, add expire-after-write, invalidation, or policy-based refresh/validation.

### 8.3. Per-Entry TTL with Expiry

Caffeine offers the `Expiry<K, V>` API for variable per-entry expiration. Example where the value holds a validated TTL:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;
import java.time.Duration;

record CachedOffer(Offer value, Duration ttl) {}

Expiry<String, CachedOffer> policy = new Expiry<>() {
    @Override
    public long expireAfterCreate(
            String key, CachedOffer value, long currentTime) {
        return value.ttl().toNanos();
    }

    @Override
    public long expireAfterUpdate(
            String key, CachedOffer value, long currentTime,
            long currentDuration) {
        return value.ttl().toNanos();
    }

    @Override
    public long expireAfterRead(
            String key, CachedOffer value, long currentTime,
            long currentDuration) {
        return currentDuration;
    }
};

Cache<String, CachedOffer> offerCache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfter(policy)
        .build();
```

In this example, each entry's TTL is determined by `CachedOffer.ttl`, expressed in **nanoseconds**. On reads, `expireAfterRead` returns `currentDuration` so it **intentionally does not extend the deadline**. On updates, `expireAfterUpdate` sets the duration from the update according to code rules.

**Mandatory conditions when using this pattern:** `ttl` must be positive, finite, and bounded before caching; do not convert huge `Duration` values that overflow `toNanos()`. If a value has already expired, do not store it as a valid offer. Expiry callbacks must be lightweight and free of unintended side effects. Memory/eviction quotas must still be configured independently.

This code sample does not yet handle concurrency with source updates, invalidation when promotions cancel early, or read flows with soft TTL. Those concerns must be designed in the application layer.

## 9. Applying with Redis: TTL Is a Per-Key Property

**Redis** supports setting expirations at the key level; even keys sharing a prefix can have different TTLs.

### 9.1. Relative TTL When Writing a Value

```text
SET catalog:prod:product:v1:SKU-123 "<product-json>" EX 300
SET catalog:prod:product-missing:v1:SKU-999 "NOT_FOUND" EX 20
SET pricing:prod:offer:v2:SKU-123 "<offer-json>" PX 90000
```

- `EX 300` sets a **300-second** expiration.
- `PX 90000` sets a **90,000-millisecond** expiration.
- `SET key value EX/PX` combines writing the value and TTL in one command, avoiding a gap between writing the value and calling expire in two separate commands.

`<product-json>` and `<offer-json>` represent serialized data. In real Redis usage, the application must normalize keys, serialize safely, and handle timeouts/errors.

### 9.2. TTL by Absolute Deadline

If the source provides a trustworthy deadline, Redis offers Unix timestamp expiration options:

```text
SET pricing:prod:offer:v2:SKU-123 "<offer-json>" EXAT <unix-seconds>
```

In the illustrative command, `<unix-seconds>` must be replaced with the Unix timestamp in **seconds** of the valid deadline; millisecond variants require matching units. Absolute expirations are evaluated against the server/cache clock, so account for clock skew and safety margins when business milestones are strict.

Another approach is computing **remaining TTL** in the application and using `EX` or `PX`. Compute it close to write time; if a job sits in a queue for a long time, do not compute remaining seconds when the request arrives and reuse that value unchanged after waiting.

### 9.3. Inspecting TTL and Special Return Values

```text
TTL catalog:prod:product:v1:SKU-123
PTTL catalog:prod:product:v1:SKU-123
```

Normally:

| TTL Output | Meaning |
| --- | --- |
| Positive number | Remaining time before expiration; `TTL` in seconds, `PTTL` in milliseconds |
| `-1` | Key exists but has **no expiration deadline** |
| `-2` | Key does not exist from Redis's perspective |

**Important pitfall:** overwriting with `SET key value` without an expire option usually **clears the old TTL**, leaving the key without an expiration. When updating values, deliberately reset TTL or use TTL-preserving behavior if aligned with the business contract; do not let update writes accidentally make keys immortal.

**How Redis deletes expired keys:** Redis combines detection on access with background cleanup; physical memory release may not occur at the exact expiration moment. Do not treat key counts remaining in memory as proof that an entry is still valid to read.

### 9.4. Redis TTL Does Not Solve Every Requirement Alone

- Data may be **evicted before TTL** if memory configuration and Redis policy permit.
- A hot key that just expired can still trigger multiple concurrent requests calling the source.
- Redis TTL **does not automatically invalidate L1 Caffeine** across application processes.
- Setting a TTL on a key does not protect against overwriting with stale values in race conditions.
- Values requiring specific permissions, tenants, or locales must use properly scoped cache keys, regardless of how short the TTL is.

## 10. Spring Cache: Configuring TTL per Cache Name and per Entry

**Spring Cache** is an abstraction layer for method caching. The `@Cacheable` annotation marks lookup/storage points; **TTL is determined by the cache provider and configuration**.

### 10.1. Fixed TTL by Cache Name

Example with Spring Data Redis:

```java
import java.time.Duration;
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Bean
RedisCacheManager cacheManager(
        RedisConnectionFactory connectionFactory) {

    RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofMinutes(5));

    return RedisCacheManager.builder(connectionFactory)
            .cacheDefaults(defaults)
            .withInitialCacheConfigurations(Map.of(
                "product-detail",
                defaults.entryTtl(Duration.ofMinutes(10)),
                "product-missing",
                defaults.entryTtl(Duration.ofSeconds(20))))
            .build();
}
```

In this example, two cache names have different TTLs. This is an illustrative configuration that must be checked for compatibility with the **actual Spring Data Redis version** and the project's serializer, prefix, and Redis permission configurations.

You can use `@Cacheable(cacheNames = "product-detail", ...)` for FOUND data. If the business wants to cache NOT_FOUND with a different TTL, route to the corresponding cache name or configure a provider supporting status-based TTL. Simply defining two cache names in config **does not automatically route null results into the negative cache**.

### 10.2. TTL Varying by Value

With Spring Cache, do not assume a default `@Cacheable` expression automatically picks TTL from a `validUntil` attribute inside the payload. If per-entry TTL is needed, consider:

- Splitting into multiple cache names when there are a finite number of TTL groups.
- Using a cache provider supporting **per-entry TTL** and configuring the corresponding version.
- Using direct Redis storage operations with `EX`/`PX`/`EXAT` from calculated TTLs, while maintaining the key and invalidation contract with the rest of the application.
- Customizing `CacheManager`/adapter if the system genuinely requires one cache name with per-item TTL.

Each option requires testing **cache hits, cache misses, updates, expirations, evictions, and invalidations**, because annotation syntax can hide differences across providers.

## 11. TTL, Eviction, Invalidation, and Capacity Must Be Considered Together

Short TTLs usually reduce entry retention time; long TTLs can raise hit probability if requests repeat. However, **increasing TTL does not always make the system faster**.

For example, a cache has a 1,000-entry limit, yet within 5 minutes 100,000 distinct keys arrive and each key is read only once. Even with a 10-minute TTL, many entries are evicted before reuse; the cache still pays write and memory costs. In this case, analyze the hot set, admission, key cardinality, and value size rather than merely tuning TTL.

| Change | Possible Expectation | Risks to Monitor |
| --- | --- | --- |
| Increase fixed TTL | Fewer misses if keys are re-read | Longer stale data; more entries/memory |
| Decrease fixed TTL | Limits copy age from write time | Higher origin QPS, worse p95/p99, stampedes |
| Add dedicated TTL for negative results | Avoid holding NOT_FOUND too long | Complexity in post-create invalidation |
| Business-deadline-aligned TTL | Avoid using values past known validity point | Clock skew; business deadline changing early |
| Add jitter | Reduce simultaneous expirations | Does not prevent stampedes on a single hot key |
| Add revalidation/soft TTL | Opportunity to serve fast while refreshing | Metadata access cost; conditional stale serving |
| Add event-driven invalidation | Reduce staleness when source changes before TTL | Delayed/lost events, races, and multiple cache tiers |

Distinguish **an entry existing** from **an entry being permitted to be served**. Some applications retain values to serve stale on source failure; in that case, set a **dedicated stale bound** rather than using infinite TTL to sidestep errors.

### 11.1. Updating TTL on New Writes or Rewrites

If a value has a fixed `validUntil`, rewriting that value into the cache **must not push the business deadline into the future**. Under simple expire-after-write, re-putting after 2 minutes could grant another full 5 minutes unless the application recalculates the remaining duration. Therefore, for data with an origin deadline, **recalculate TTL against the true deadline** before every write.

If a resource updates with a new version and a new `validUntil`, store **payload, sourceVersion, and corresponding expiration** consistently. Avoid pairing a new value with an old TTL or vice versa.

## 12. How to Test and Measure Design Effectiveness

Measure before/after under comparable traffic conditions, covering both cold and warmed caches. Good design balances **latency, source load, freshness, and capacity**.

### 12.1. Metrics to Include

| Metric | How to Interpret |
| --- | --- |
| **Hit ratio** | Percentage of lookups served by cache; broken down by domain/TTL class |
| **Miss / origin QPS** | Actual number of source DB/API reads, especially at expiration boundaries |
| **Latency p50/p95/p99** | Average experience and tail requests slowed by reloads |
| **Expiration and eviction rate** | Why entries leave: time expiration vs. memory pressure |
| **Entry count, serialized bytes, hot set** | Is TTL causing the cache to retain too much rarely used data? |
| **Stale served / freshness violations** | Were invalid data served? Requires reliable source cross-checks |
| **Refresh/revalidation rate** | Additional overhead spent keeping data fresh |
| **Stampede/concurrent load count** | How many requests simultaneously reload when one key expires |
| **Per-entry TTL distribution** | Are any entries getting TTL of 0, negative, overly long, or no expiration? |
| **Business-deadline violations** | Did any request use a value past `validUntil`? |

### 12.2. Mandatory Test Matrix

| Scenario | Expected Behavior |
| --- | --- |
| Fixed 5-minute TTL, read-only traffic | Does not extend the expire-after-write deadline |
| Expire-after-access 5 minutes, steady reads | Entry stays alive under inactivity policy, while freshness requires separate constraints |
| Entry has deadline sooner than fixed TTL | Not available as a valid copy after the deadline |
| Deadline already past at write time | Skip caching entry or handle as invalid value |
| Overwriting Redis entry without TTL | Catch risk of losing TTL; code must intentionally preserve/reset deadline |
| Source changes right after caching | Invalidation/revalidation behaves as required; do not mistake TTL for consistency guarantee |
| Resource created after negative hit | Old NOT_FOUND does not mask resource beyond allowed limit |
| Many keys expiring simultaneously | Origin QPS and p99 stay within design thresholds |
| One hot key expires, many requests | Single-flight/load-limiting mechanism works if designed |
| Cache memory full | Eviction occurs before TTL when needed without triggering query storms |
| Caffeine L1 + Redis L2 | Both tiers have TTL/invalidation policies compatible with requirements |
| Unsynchronized clocks or bad deadline data | Fails safe per rules without creating negative or huge TTLs |

### 12.3. Experimental Process for Choosing TTL

1. **Group data** by volatility and allowed freshness; do not lump distinct domains together just because they share a database.
2. **Measure read distribution and source load:** which keys repeat, what reloads cost, and what miss p95/p99 look like.
3. **Pick initial TTL** from freshness requirements and business deadlines, not merely target hit ratio.
4. **Set capacity limits, eviction policy, and stampede protection** accordingly.
5. **Test under representative workloads**, comparing hits, origin QPS, latency, evictions, memory, and true staleness.
6. **Tune under control:** increase TTL when data allows and useful hits occur; decrease/split TTL when freshness violations appear or keys behave differently.
7. **Document the operational contract:** each cache group has an owner, key format, data source, max TTL, invalidation, fallback, and metrics.

## 13. Case Study Exercise

An e-commerce service uses Redis as a shared cache with some Caffeine processing:

- **Product catalog:** 20,000 keys, updated via admin tool; changes must be reflected within 5 minutes.
- **Promotional prices:** each product has a different `validUntil`; product A expires in 70 seconds, B expires in 400 seconds.
- **Non-existent ID lookups:** new products can be created at any time.
- **Inventory counts:** change frequently and decide whether orders are accepted.
- The team sets one shared **10-minute** fixed TTL for all data types to boost hit ratio.

**Questions:**

1. Why can a 10-minute fixed TTL for all keys violate the catalog freshness requirement?
2. Should prices A and B both live for 10 minutes? Assuming a max domain TTL of 5 minutes and `safetyMargin=10 seconds`, calculate TTLs for A and B at cache creation time.
3. For NOT_FOUND keys, what risk does a 10-minute TTL pose when a user creates a new product?
4. Why can't expire-after-access of 5 minutes alone guarantee data is at most 5 minutes old?
5. A Redis entry currently has a 60-second TTL; the application calls `SET key value` without `EX`/`PX`. State the risk.
6. If 5,000 hot keys are prewarmed in the same second and all share a 300-second fixed TTL, what can happen 5 minutes later? What are suitable mitigations?
7. In a multi-instance system, does changing Caffeine's TTL automatically invalidate Redis or other L1 caches?
8. Which metrics prove the new TTL **actually reduces load** while still ensuring freshness?

**Reference Hints:**

- A 10-minute TTL can prevent new content from appearing for over 5 minutes without invalidation; use an appropriate TTL or guaranteed invalidation per requirements.
- For A: `70 - 10 = 60 seconds`, `min(300, 60) = 60 seconds`. For B: `400 - 10 = 390 seconds`, `min(300, 390) = 300 seconds`. If campaigns can change early, invalidation is still needed.
- NOT_FOUND can hide new products; shorter negative TTLs and post-create/restore invalidation are essential measures.
- Expire-after-access renews on reads; a hot key can stay alive very long and keep returning stale copies.
- `SET` without expire can strip TTL, creating non-expiring keys unless handled again.
- Simultaneous expiration causes burst misses and origin QPS spikes; use jitter within freshness limits, coordinated/single-flight reloads, and load limits.
- Each tier has its own lifecycle; design consistent TTL/invalidation across the topology.
- Observe hits/misses, origin QPS, p95/p99, expirations/evictions, stale served, memory, and business-deadline violations under comparable workloads.

## Takeaways

**Fixed TTL** is simple and suits entries with uniform lifecycle requirements. **Per-entry TTL** fits when values differ in volatility, FOUND/NOT_FOUND status, or business deadlines. Distinguish expire-after-write from expire-after-access, relative durations from absolute timestamps, and expiration from eviction or invalidation. For data with deadlines, never cache past the valid timestamp; for data that can change early, maintain update/validation strategies beyond TTL. When using Caffeine, Redis, and Spring Cache, verify **how the provider actually applies TTL**, per-entry capabilities, multi-tier interactions, and overwrite bugs. Finally, judge a TTL design successful only when observing **latency, source load, freshness, capacity, and mass-expiration behavior** together.
