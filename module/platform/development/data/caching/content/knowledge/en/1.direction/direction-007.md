# Distinguishing Performance, Data Freshness, and Availability

> **Chapter:** Direction  
> **Module:** `DATA_CACHING`

## 1. Why Distinguish These Three Goals?

A cache retains previously computed or fetched results to serve subsequent accesses without always calling the data source. In the **DATA_CACHING** module, we learn how to design caches to cut latency and origin load while keeping correctness, freshness, and capacity under control. Three goals must be stated clearly from the start:

1. **Performance:** how fast users receive responses and how many requests the system can handle.
2. **Data freshness:** how closely returned results reflect the latest update at the data source.
3. **Availability:** whether the system continues serving a request **in accordance with the business contract** when a component is slow or fails.

For example, a product page renders in 15 ms thanks to Redis, yet still displays an old price after the price changed: **fast, but not fresh enough**. When the database goes down, the page still renders descriptions from the cache: **potentially available for informational viewing**, while pricing and ordering must follow separate rules. Conversely, checking inventory directly at the origin can give a more accurate count, yet increases latency and origin dependency.

You cannot conclude a cached system is "good" from a high cache hit rate alone. You must define **how fast**, **how stale is allowed**, and **what is allowed to happen when the origin fails**.

## 2. Definitions and How to Measure

| Dimension | Question to Answer | Typical Metrics | Risk Example |
| --- | --- | --- | --- |
| **Performance** | How long does a request take; what traffic can the system sustain? | Latency p50/p95/p99 (ms), requests/s, DB query count, CPU | Fast hits, yet concurrent misses cause p99 to spike |
| **Freshness** | How long does an origin update take to appear in responses? | Update lag, cached record age, rate of responses exceeding allowed staleness | Cache returns old price or status even while TTL remains |
| **Availability** | Does the request receive a valid outcome when errors occur? | Contract-compliant success rate, error/timeout rate, outage duration | DB fails, cache expires, service lacks a fallback path |

### 2.1. Performance: Speed and Load

**Latency** is the time from when a request is sent to when the response is received. For APIs, measure **end-to-end request latency**, including cache lookup, application processing, network connections, origin queries, and data serialization. `cache.get()` duration is only one slice of user-observed latency.

- **p50:** half of requests have latency at or below this value.
- **p95:** 95% of requests have latency at or below this value.
- **p99:** highlights the slowest requests, typically cache misses, lock contention, network errors, or origin calls.
- **Throughput:** requests completed per unit of time; evaluate alongside CPU, memory, DB connections, and error rate.

Suppose an API receives **1,000 requests/second**, with a **90%** hit rate, average hit latency **5 ms**, and average miss latency **85 ms**. If each miss requires exactly one DB read and other load sources are ignored, we estimate:

```text
DB reads/second ≈ 1,000 × (1 − 0.90) = 100
Average latency ≈ 0.90 × 5 ms + 0.10 × 85 ms = 13 ms
```

This is only an **expected average across two hit/miss groups**, not a formula for p95 or p99. You cannot take a weighted average of hit p95 and miss p95 to obtain system-wide p95. When misses cluster during an expiration wave, DB queues and tail latency can surge sharply even if the full-day average hit rate stays high.

**Good performance** must show up in both real latency and origin load, under normal traffic as well as traffic spikes.

### 2.2. Freshness: Is the Data Still Valid for the Present Moment?

Distinguish three related concepts:

- **Freshness:** how close the returned data is to the latest origin state. One way to measure it is the time from when a change is recorded at the origin until reads observe that change.
- **Consistency:** the guarantees governing how reads, writes, and copies observe state—for instance, whether a just-completed write must be visible immediately.
- **Business correctness:** whether the response obeys the operation's rules. For example, an approximate stock count may work as a hint on a category page, yet is **insufficient** to confirm an order.

**TTL (time to live)** is how long an entry is kept before being deemed expired by cache policy. TTL **does not equate** to a guarantee that "data is always fresh within that window." A record can become stale immediately after being cached if the origin changed; a cache may also read from a replica lagging behind the primary.

With `expireAfterWrite = 60s`, no serving after expiration, consistent origin reads, and no stale retention, an update occurring right after the cache is populated can remain hidden for nearly **60 seconds**. This is an illustrative scenario, **not an absolute guarantee** in every architecture. If `expireAfterAccess` extends TTL on each read, a continuously accessed key can survive very long; if `stale-while-revalidate` or `stale-if-error` is enabled, results may be served past the "fresh" TTL mark.

Define a **staleness budget** per data type, for example: "After a price is updated successfully, 99% of catalog views reflect the new price within 30 seconds"; "Checkout confirmation must verify authoritative state rather than relying on a stale cache copy." The two cases lead to different caching mechanisms.

### 2.3. Availability: Success per Contract, Not Just Returning HTTP 200

Availability is the ability to fulfill a clearly defined request. A successful response must satisfy **the reliability and freshness acceptable to the business**. Returning HTTP 200 with a wrong account balance does not count as available for a money transfer.

A cache can let a service continue returning read data when the DB or origin API is temporarily unreachable, **if** stale data stays within permitted limits. Yet the cache itself is a dependency that can fail: Redis loses connectivity, memory fills up, cache misses occur during an origin outage, or a reconnect storm overloads the DB. Therefore, decide in advance:

- **Controlled fail-open:** allow reading old stored copies, accompanied by an age limit, a staleness indicator, and a scoped set of applicable APIs.
- **Fail-closed:** reject the request if required fresh state cannot be verified; usually appropriate for payments, authorization, or inventory reservation.
- **Graceful degradation:** return partial functionality that remains useful, e.g. viewing product content while disabling order placement when stock cannot be verified.

**Low latency does not equal high availability**: timeouts can stem from overload, while a blazing-fast response carrying invalid data is still a business failure.

## 3. Timeline: One Cache, Three Different Outcomes

Suppose `product:42` holds price **100,000 VND**, the cache uses a 60-second TTL, and there is no active invalidation.

| Time | Event | What Is Observed |
| --- | --- | --- |
| `t = 0s` | Cache populated with price 100,000 VND | Very fast reads; data matches origin |
| `t = 1s` | Origin updates price to 120,000 VND | Cache may still return 100,000 VND: fast, yet stale |
| `t = 10s` | DB stops responding | Cache hits still serve product views; misses may fail |
| `t ≈ 60s` | Entry expires | Subsequent reads must call DB; if DB is still down, API may be unavailable |

At `t ≈ 60s`, there are three common options:

1. **Serve fresh data only:** reject the request when the DB cannot be read. Suitable for data needing accurate verification.
2. **Keep bounded stale copy:** serve the stored copy for an extra grace window if business allows; trade freshness for availability.
3. **Degrade functionality:** still show cached product name/description, yet disallow purchasing based on unverified price or stock.

The choice must depend on data semantics and user action, not merely whether Redis can still return a value.

```mermaid
flowchart TD
    A[Receive read request] --> B{Fresh enough cached copy?}
    B -- Yes --> C[Return cached copy]
    B -- No --> D[Read data origin]
    D -- Success --> E[Update cache and return result]
    D -- Failure --> F{Stale copy exists and business allows?}
    F -- Yes --> G[Return stale copy with marker and limit]
    F -- No --> H[Return error or safely degrade functionality]
```

The diagram shows decision flow and omits thread synchronization, load shedding, or concurrent access handling. A production design needs to address those factors as well.

## 4. Trade-offs Depend on Data Type

The numbers below are **examples for design discussion**, not universal standards for every system.

| Case | Primary Priority | Illustrative Staleness Budget | Reasonable Behavior When Origin Fails |
| --- | --- | --- | --- |
| Product descriptions and images | Fast reads, load reduction | A few minutes | Can display bounded stale copy if acceptable |
| Featured article lists | Fast and available under high load | 30–120 seconds | Can serve stale list briefly |
| Display price on catalog | Balance speed and freshness | A few to tens of seconds depending on SLA | Can display with last-updated timestamp; checkout price must be re-verified |
| Inventory at **order confirmation** | Business correctness | Do not rely on stale cache snapshot | Reject or wait to check authoritative source |
| Balance and transfer status | Correctness and transaction confirmation | Never accept stale copy to decide transfer | Fail closed or route to verified processing workflow |

A single entity may require **multiple cache policies by use case**. "In stock / out of stock" counts on a search page do not share the same requirements as inventory deduction inside a transaction. Separating read purposes is usually clearer than applying one global TTL across all APIs.

### A Testable Set of Requirements

Suppose the team defines for `GET /catalog/products/{id}`:

| Goal | Illustrative SLO | How to Verify |
| --- | --- | --- |
| Performance | API p95 ≤ 120 ms at target load | Measure end-to-end latency via load tests and production telemetry |
| Freshness | 99% of post-update checks reflect changes within ≤ 30 s | Compare origin version/write timestamp against responses across instances |
| Availability | ≥ 99.9% of read requests fulfilled per contract over 30-day window | Measure business-rule success, including timeouts and stale limits |

These three SLOs must be **tracked separately**. Improving p95 with a long TTL can break the freshness SLO. Allowing unbounded stale responses can make HTTP 200 rates look better without fulfilling the defined contract.

## 5. How Do Cache Mechanisms Affect Each Goal?

### 5.1. Cache Key and Data Scope

Keys must represent every context dimension that changes the result, such as `tenant`, product ID, language, schema version, or permission scope. If two users with different permissions share a key for personalized output, the cache can be **fast**, **wrong**, and even leak data.

For example: `catalog:v2:tenant-17:vi:product-42` is clearer than `product-42`. Never put raw sensitive data into keys or logs; key design must also account for length, entry count, and how entries are invalidated.

### 5.2. TTL, Invalidation, and Eviction

- **TTL:** the point at which the cache no longer considers an entry valid under its time policy. Short TTLs usually improve expected freshness but raise misses and origin load.
- **Invalidation:** deleting or marking an entry invalid when the origin changes. Can shrink the staleness window compared to waiting for TTL, yet requires handling lost events, update ordering, and read/write race conditions.
- **Eviction:** dropping entries due to capacity limits or size/frequency policies (such as LRU). Eviction **does not mean data is stale**; it lowers hit rate and can raise origin load.

For example: a DB update succeeds and issues a Redis key delete. If the delete fails, the old copy persists until TTL or the next edit. If multiple apps keep separate **local caches**, deleting on one instance does not automatically delete copies on others. For operations needing `read-your-writes` or strong consistency, simple TTL and key deletion are not enough to guarantee it.

**Capacity also enters the trade-off:** increasing TTL to raise hit rate can bloat memory; high eviction increases misses; expanding cache capacity raises cost. Measure payload size, key cardinality, and eviction rate instead of guessing larger TTLs.

### 5.3. Preventing Cache Stampedes

When a hot key expires, hundreds of requests can miss simultaneously and query the DB. The system suffers a **cache stampede**: both performance and availability degrade even though the cache worked well moments before. Common mitigations include:

- **Request coalescing / single-flight:** only one thread refreshes a given key; other threads share its result or wait within bounds.
- **TTL jitter:** add variation to expiration times so many keys do not expire simultaneously.
- **Pre-expiration refresh:** proactively update hot keys while still valid; bound the number of refresh tasks.
- **Bounded stale retention:** if the contract permits, serve a stale copy temporarily when the origin is slow or failing, with an age cap and retry limit.

These techniques do not replace freshness classification. Never use stale data to confirm a transaction requiring the latest state.

### 5.4. Where Do Caffeine, Redis, and Spring Cache Fit?

| Tool | Typical Role | Impact to Remember |
| --- | --- | --- |
| **Caffeine** | In-memory cache **inside a single Java process** | Very low latency; each instance has independent state so cross-instance invalidation requires extra design |
| **Redis** | Network-shared cache across multiple instances | Easier state sharing; must handle network latency, disconnects, eviction, TTL, and Redis overload |
| **Spring Cache** | Annotation/API abstraction to read, write, evict cache | Standardizes cache calls; TTL, capacity limits, and most failure handling depend on cache provider/config or app code |

For instance, Spring's `@Cacheable` reuses read results, while `@CacheEvict` can delete an entry when a write method succeeds. **Adding annotations alone does not guarantee** specific TTLs, consistent invalidation across all cache layers, safe stale serving, or resilience when the cache disconnects. Those must be designed and verified explicitly.

## 6. Illustrating a "Fresh First, Bounded Stale on Error" Policy

The pseudocode below clarifies three handling branches. An entry is retained until **hard TTL** so it can be used if the origin fails; a shorter **soft TTL** is how long it is considered fresh in the cache.

```text
readCatalogProduct(productId):
    key = makeKey(tenant, locale, productId)
    entry = cache.get(key)  # entry contains value, fetchedAt, freshUntil
    now = clock.now()

    if entry != null and now < entry.freshUntil:
        return ok(entry.value, stale=false)

    try:
        fresh = source.getProduct(productId)
        cache.put(
            key,
            value=fresh,
            fetchedAt=now,
            freshUntil=now + 30s,
            hardTtl=5m
        )
        return ok(fresh, stale=false)
    catch SourceUnavailable:
        if entry != null
           and policy.catalogAllowsStale
           and now - entry.fetchedAt <= 5m:
            return ok(entry.value, stale=true, fetchedAt=entry.fetchedAt)
        return unavailable(503)
```

In normal operation, reads are fast while the entry stays within `freshUntil`. Once soft TTL passes, requests attempt to read the origin to restore freshness. If the origin fails, the stale copy is used only if the API allows it and **entry age since fetch time** has not exceeded the configured cap.

This is **policy-explaining pseudocode**, not production-ready code. Real implementations must resolve concurrent access, timeouts, bounded retries, retaining entries past soft TTL, clock synchronization, distinguishing "not found" from origin errors, and cache write failures. Notably, `now - fetchedAt ≤ 5m` only bounds **cache entry age**; it **does not prove** the origin did not change within those 5 minutes. If strict update-lag limits are needed, compare origin versions/update timestamps or implement invalidation and corresponding verification.

### When the Cache or Origin Fails

| Cache | Origin | Handling Direction |
| --- | --- | --- |
| Healthy | Healthy | Hits return fast; misses read origin and populate cache |
| Failing | Healthy | Can fall back to reading origin, paired with rate limits to avoid load floods |
| Healthy | Failing | Serve only hits/stale copies within contract; misses without valid data error or degrade |
| Failing | Failing | Reject operations needing verified data; use only explicitly designed fallback modes |

Adding a cache as a new component can also **reduce** availability if every request waits on a long Redis timeout without an error-handling path. Timeouts and circuit breakers must fit traffic levels and endpoint semantics.

## 7. Measure Effectiveness Instead of Looking Only at Cache Hit Rate

Observe three metric groups together before and after adding caching, under comparable load:

| Group | What to Collect | Alerts to Investigate |
| --- | --- | --- |
| Performance | API p50/p95/p99 latency, hit/miss, DB QPS, connection count, CPU, throughput, evictions | High hit rate yet bad p99; constant evictions; DB QPS spikes on TTL expiry |
| Freshness | `sourceVersion` vs. `servedVersion` on audit samples, update propagation lag, cache age, invalidation errors | Cache serves old version past budget; one instance holds stale data post-write |
| Availability | Contract-compliant success, errors/timeouts, controlled stale serve rate, dependency disconnect duration | HTTP 200 still serving overly stale data; failover floods and crashes DB |

A minimal meaningful benchmark:

1. **Baseline:** run the same request suite with caching disabled (or switched off in test config); record latency and DB QPS.
2. **Normal load:** enable caching; measure hit/miss, p95/p99, memory, and DB QPS; mutate origin data to measure how fast cache reflects updates.
3. **Bursts and hot keys:** increase concurrency right as entries expire; check for stampedes or timeout errors.
4. **Fault injection:** slow down or disconnect Redis or fail the origin in staging; verify which endpoints may return stale data, which must error, and whether stale caps are enforced.
5. **Evaluate per SLO:** a solution passes only when it meets latency without violating freshness and correctness requirements.

To measure freshness, attach a **monotonically increasing version** or origin update timestamp to records and compare on verification reads. Measuring `age` solely from cache load time is not enough to detect divergence from the origin.

## 8. Self-Check Questions

**Scenario A.** An API has a 98% hit rate, yet every time a hot key expires, p99 jumps from 40 ms to 2 s. What should you conclude?

**Hint:** Average hit rate hides concurrent miss waves. Inspect latency distribution, DB QPS over time, single-flight, TTL jitter, and refresh policy.

**Scenario B.** A product price changed, yet Redis still returns the previous price with 20 seconds left on its TTL. The service responds in 3 ms with HTTP 200. What state are the three attributes in?

**Hint:** Performance is good; freshness fails if exceeding the update budget; availability is met only if the endpoint contract allows returning stale prices. Checkout must verify the authoritative price.

**Scenario C.** The DB is down for 3 minutes. Should `stale-if-error` be enabled globally across all APIs?

**Hint:** No. Classify data by purpose: reference content may allow bounded stale serving; transaction writes, stock confirmations, and critical permission checks require different guarantees.

## Key Takeaways

When designing a cache, always state three separate sentences: **how fast responses must be, how long data may be stale, and what the system may return when the origin cannot serve**. Only then choose cache keys, TTL, invalidation, eviction, stampede protection, local caching with Caffeine, distributed caching with Redis, or Spring Cache integration. Final effectiveness must be proven by latency, actual freshness, and the rate of requests completed **in compliance with the business contract**.
