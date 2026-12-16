# Fallback to the Data Source When Cache Fails

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish cache misses from cache failures and determine when to fall back to the primary data source.
- Design fallbacks for cache-aside or read-through while preserving the data contract.
- Protect the database or data source from overload when many requests bypass the cache simultaneously.
- Combine timeouts, circuit breakers, bulkheads, concurrency limits, and stale-if-error by risk level.
- Handle data consistency, access permissions, and write cases when the cache is unavailable.
- Test cache outages, cache recovery, and verify SLIs/SLOs alongside business correctness.

## 1. The Role of Fallback During a Cache Incident

A cache stores data copies to reduce read latency and load on the primary data source. In the cache-aside model, the application reads the cache first; if suitable data is absent, it reads the primary source and may write the result back to cache. With read-through, a library or cache layer performs the origin load on a cache miss.

When the cache stops working, the application can read directly from the data source if architecture permits. This mechanism is typically called fallback or cache bypass. The goal is to preserve critical functionality while the cache is failing.

However, fallback is not free. Caches usually absorb the majority of read traffic. If the cache stops working, that same request volume floods the database, search service, or origin API. A database that is healthy while caching works can quickly saturate when forced to handle full traffic. At that point, a cache error turns into a cascading failure at the data source.

Therefore, fallback must answer three questions simultaneously:

1. **Is bypassing the cache permitted?** Which data can be read from the primary source and which must fail closed or return a temporary state?
2. **How much fallback load can the data source tolerate?** Concurrency, timeouts, rates, and request scope must be bounded.
3. **How do we safely return to caching?** Cache stampedes, stale data overwriting newer data, and load spikes right as the cache recovers must be avoided.

A sound fallback preserves the business contract within defined bounds. It is not simply catching every cache error and firing an unbounded query at the database.

## 2. Distinguishing Cache Miss from Cache Unavailable

These two states carry different meanings and must be measured separately.

| State | Meaning | Typical Behavior |
| --- | --- | --- |
| Cache hit | Valid entry exists for the requested key. | Return cached data if version, TTL, and access rights match. |
| Cache miss | Cache is working normally, but no entry exists or entry is expired. | Read primary source, then optionally populate cache. |
| Cache timeout | Request to cache receives no response within time budget. | Stop waiting on cache and apply fallback/circuit breaker per policy. |
| Cache connection error | Cannot connect, socket resets, or cache connection pool fails. | Record failure, limit retries, and avoid waiting indefinitely. |
| Cache server unavailable | Cache node/cluster is down, failing over, or lacks quorum per system semantics. | Switch to degraded mode if allowed and protect the data source. |
| Cache response invalid | Entry has bad format, bad schema, or fails integrity checks. | Do not use entry; treat as untrusted data and log separate error. |
| Cache stale | Entry exists but is older than freshness policy. | Read origin, refresh, or use stale-if-error if business permits. |

Cache misses are usually a normal part of operation. Cache unavailability is an infrastructure or connectivity failure. Merging both into a single metric makes it hard for operations teams to spot actual cache incidents and estimate traffic shifting to the primary source.

Some cache clients return `null` for both misses and errors if configuration or exception-handling wrappers are unclear. Design APIs to distinguish hit, miss, and error outcomes—or at minimum record separate metrics/logs before deciding on fallback.

## 3. Choosing Fallback Policy by Data Type

Not every request should fall back the same way. Consider criticality, freshness, origin read cost, and consequences of returning stale data.

| Data Type | Potentially Suitable Policy | What to Protect |
| --- | --- | --- |
| Public product catalog | Read primary source; optionally use stale-if-error briefly. | Do not overload database; clearly indicate data may be stale. |
| Business configuration | Read authoritative source or use validated copy still valid per policy. | Do not apply stale configuration if it causes wrong transactions. |
| Balance or payment status | Usually requires reading authoritative source and verifying freshness. | Do not return old values as current; do not drive wrong financial decisions. |
| Access rights / authorization | Fail closed if verification cannot be completed per security policy. | Never grant access simply because cache or dependency is unavailable. |
| Infrequently changing content | May serve stale copy within an approved limit. | Bound data age and attach freshness indicators. |
| Personal / tenant data | Fall back to source with tenant and authorization checks. | Never bypass permission checks when cache fails. |
| Reconstructible data | Can return degraded state or rebuild within limits. | Avoid concurrent mass rebuilds consuming origin resources. |

Classify data by authoritative source, consistency level, freshness requirements, and business impact. Do not use stale data for decisions prohibiting old data, and do not fail open in security checks.

## 4. Fallback Flow in Cache-Aside

A basic read flow can be described as follows:

```text
Data read request
       |
       v
Read cache within short timeout
       |
       +---- Hit and valid entry ----> Return result
       |
       +---- Miss -------------------> Read primary source
       |                                  |
       |                                  v
       |                             Return result
       |                                  |
       |                                  v
       |                             Best-effort cache populate
       |
       +---- Cache error/timeout ----> Check fallback policy
                                          |
                              +-----------+-----------+
                              |                       |
                      Fallback allowed          Not allowed
                              |                       |
                              v                       v
                    Read source with limits     Fail closed/degraded
                              |
                              v
                    Return result if valid
```

Key points:

- Cache calls must enforce short timeouts so requests are not held long.
- Fallback applies only to designated error types and data classes.
- Source reads must pass through load limits, never bypassing pools or rate limits.
- Record cache errors separately from cache misses.
- Populating cache after fallback should be best-effort; cache write failures must not discard a result successfully read from the primary source.
- Populated entries must carry appropriate TTL/version and must not overwrite newer data.

## 5. Protecting the Data Source When Cache Loses Effectiveness

### 5.1 Cache Stampede Phenomenon

When the cache is cleared, restarted, or unreachable, many requests asking for the same key can hit the database concurrently. If a single hot key receives thousands of requests, the database may execute the exact same query thousands of times. This is a cache stampede or thundering herd.

Load-reduction measures:

- **Single-flight / request coalescing:** merge requests for the same key so only one origin load is in progress; others wait for the shared result within bounds.
- **Bounded concurrency:** cap concurrent fallback queries.
- **Rate limiting / admission control:** cap origin access rates and reject early once capacity is exhausted.
- **Jittered TTL:** stagger expiration times so many keys do not expire together.
- **Stale-while-revalidate:** return older data within permitted limits while a background task refreshes.
- **Circuit breaker:** pause calls to a failing cache or origin briefly to stop repeated overloading requests.
- **Bulkhead:** isolate fallback pools or semaphores so fallback cannot starve workers/connections of other critical paths.

Single-flight typically helps when many requests ask for the same key. It does not solve millions of distinct keys falling back together; in that case, total load caps and degraded-mode policies are needed.

### 5.2 Concurrency Limits and Timeouts

Suppose the data source can process a fixed query rate while keeping SLOs. During a cache outage, the application must cap concurrent fallback queries within that capacity. Requests exceeding the limit can receive a retryable overload response, enter a bounded queue, or receive stale data if policy allows.

Fallback timeouts must fit inside the end-to-end deadline. If a request has a 500 ms budget, it cannot wait 500 ms on cache and then wait another 500 ms on the database. Allocate the budget—for instance, 30 ms for cache and 350 ms for source read, leaving the remainder for processing and response. Exact values must come from actual SLOs.

Do not retry cache calls multiple times inside a single request while the cache is unavailable. One brief retry is suitable only if the error is known to be transient and total time stays within deadline. Unbounded retries amplify load and prolong requests.

### 5.3 Bulkheads and Dedicated Pools

If fallback shares the entire connection pool with critical paths, a cache outage can exhaust all connections and block other operations from reaching the database. Use semaphores, dedicated pools, or per-operation limits to reserve headroom.

Dedicated pools do not create extra database capacity. The sum across pools must fit inside what the database can handle. Account for total connections across all replicas, workers, and services, not just a single instance's limit.

## 6. Circuit Breakers and Degraded Mode

A circuit breaker stops the application from repeatedly calling a failing cache or dependency. A typical model has three states:

- **Closed:** requests flow to the cache; errors are counted against thresholds.
- **Open:** stop calling the cache temporarily and switch to fallback or degraded responses.
- **Half-open:** allow a limited number of probes to determine whether the cache has recovered.

When the breaker is open, the application must keep enforcing limits on fallback. Bypassing the cache without bounding the origin simply shifts the overload from cache to database.

Degraded mode means serving partial functionality or controlled quality reduction. Examples:

- Temporarily hiding recommendation metrics while still allowing product viewing.
- Returning the latest catalog data within stale-age bounds.
- Rate-limiting direct search queries.
- Deferring reports or non-essential background jobs.
- Failing fast on operations that risk corrupting data if the authoritative source cannot be verified.

Degraded mode must be predefined, tracked with dedicated metrics, and have clear exit criteria. Do not silently serve stale data or skip permission checks.

## 7. Stale-If-Error and Stale-While-Revalidate

In some cases, older cached data is still more useful than no data. Two common patterns:

- **Stale-if-error:** if the primary source or cache refresh errors, return a stale entry within a defined maximum age.
- **Stale-while-revalidate:** return the stale entry immediately while refreshing in the background for newer data.

Use these only when business logic accepts that level of staleness. For instance, public catalogs may allow minutes of staleness; payment states or access rights generally must not use stale data without controls.

Entries should hold metadata such as `createdAt`, `expiresAt`, `version`, or source revision. When returning stale data, measure stale age and record it in telemetry. Do not extend TTLs indefinitely while the primary source continues failing.

If the cache is completely down and stale entries cannot be read from it, stale-if-error helps only if another copy (local cache, CDN, replica, or snapshot) remains accessible. Clarify where the stale source resides and whether it has an independent failure domain.

## 8. Data Consistency When Cache Fails

### 8.1 Is the Cache Just a Copy or Part of Business Decisions?

If the cache holds only reconstructible copies from the database, database read fallback is usually appropriate. However, some systems use cache to store sessions, rate-limit counters, distributed locks, idempotency state, or unpersisted temporary data. In those cases, the cache is no longer merely a performance copy.

Before bypassing the cache, determine:

- Does the data have a durable source?
- Can it be rebuilt without losing in-progress state?
- Does the cache participate in authorization, deduplication, locking, or transaction limits?
- Is reading from a lagging replica acceptable?
- If the cache records state before the database, does a recovery or reconciliation mechanism exist?

If the cache holds the sole state of an unpersisted operation, bypassing it can lose information or create duplicate transactions. When semantics are unclear, fail closed or place requests in a controlled wait state rather than assuming origin reads suffice.

### 8.2 Write Ordering and Invalidation

With cache-aside, a common rule is committing the primary source successfully first and then invalidating or updating the cache. If the database commits successfully but cache invalidation fails, the application must log the invalidation error and apply repair mechanisms (background retries, outbox, version checks, or bounded TTL).

Never treat a cache write as proof that a transaction committed. The database or authoritative system decides business outcomes. When the cache is down, writes can proceed if the primary source and consistency contract permit; afterward, ensure the cache is repopulated or invalidated upon recovery.

If the system uses write-through or write-behind, semantics differ. With write-behind, the cache may hold data not yet written to the origin. Cache loss can mean data loss. Do not enable origin-read fallback as if the cache were merely a copy; recover the write queue or journal per design.

### 8.3 Preventing Old Data from Overwriting New Data During Cache Recovery

A race condition can occur:

1. Request A reads old data from the origin.
2. Request B updates new data and invalidates the cache.
3. Cache recovers; slow Request A finishes and writes old data into the cache.

To prevent this, use monotonically increasing versions, compare-and-set, generation keys, or source version checks before writing to cache. Short TTLs only reduce the lifetime of bad entries; they do not prevent stale overwrites.

## 9. Example Implementation of Bounded Fallback

The Java example below illustrates a cache-aside structure. This is conceptual code; client names, semaphores, and metrics should be replaced with your actual application APIs.

```java
public Product findProduct(String productId) {
    try {
        Optional<Product> cached = cacheClient.get(productId, Duration.ofMillis(30));
        if (cached.isPresent()) {
            metrics.cacheHit();
            return cached.get();
        }
        metrics.cacheMiss();
    } catch (CacheUnavailableException ex) {
        metrics.cacheError();
        circuitBreaker.recordFailure(ex);
    }

    if (!fallbackGate.tryAcquire()) {
        throw new ServiceDegradedException("Fallback capacity exhausted");
    }

    try {
        Product product = productRepository.findByIdWithTimeout(
            productId, Duration.ofMillis(350));

        // Cache write is best-effort; source result remains authoritative.
        try {
            cacheClient.put(productId, product, Duration.ofMinutes(5));
        } catch (CacheUnavailableException ex) {
            metrics.cacheWriteFailure();
        }
        return product;
    } finally {
        fallbackGate.release();
    }
}
```

In a real implementation, pay attention to:

- Distinguish cache misses from cache exceptions; the example above illustrates only one exception type.
- The circuit breaker can be checked before calling the cache to avoid repeatedly waiting on timeouts.
- The fallback gate must enforce concurrency limits and release safely.
- Repository calls must enforce timeouts at the driver/database level, not only at the calling layer.
- Not all data is safe to return if the primary source is unreachable.
- Best-effort cache writes need version/invalidation strategies to prevent stale overwrites.
- If data does not exist, decide whether to negative-cache it and set an appropriate TTL.

### 9.1 Negative Caching

Negative caching stores "not found" results briefly to reduce repeated queries for nonexistent keys. During a cache outage, fallback can cause many requests to query the same nonexistent ID. However, negative entries can hide newly created data if TTL is too long or invalidation is wrong.

Negative-cache only when:

- Not-found results are clearly defined and not confused with timeouts or origin failures.
- TTL is short enough for data creation velocity.
- Invalidation runs when new records are created.
- Negative caching does not replace authorization checks or mask access errors.

## 10. Testing When Cache Fails

### 10.1 Scenarios to Cover

| Scenario | Impact | Expected Behavior |
| --- | --- | --- |
| Cache server stopped | Cache endpoint unresponsive. | Requests fall back within bounded timeouts and concurrency. |
| Partial cache timeouts | Some cache requests slow or time out. | Circuit breakers/timeouts prevent prolonged waits; no infinite retries. |
| Single cache node lost | A subset of keys or shards unreachable. | Handle hits/misses/errors per topology; do not assume uniform cache behavior. |
| Cache cluster failover | Cache endpoint or topology changes. | Clients reconnect boundedly without causing connection storms. |
| Cache returns schema-corrupt data | Entry fails parsing or version incompatible. | Discard invalid entries, record metrics, and fall back per policy. |
| Cache cold start | Cache empty after restart. | Repopulate gradually with origin load bounds and stampede avoidance. |
| Prolonged cache outage | Fallback runs longer than anticipated. | Degraded mode, rate limits, and primary source protection hold system together. |
| Cache recovery | Endpoint becomes operational again. | Half-open probes succeed, controlled warm-up runs, new data is not overwritten by stale values. |

### 10.2 Testing Procedure

1. Record baseline cache hit/miss/error, database QPS, pool wait, latency, error rate, and queue depth.
2. Identify data classes allowed to fall back and those required to fail closed.
3. Record incoming load, replica count, concurrency, and initial cache state.
4. Induce controlled cache failure: stop nodes, block connections, or inject latency in a test environment.
5. Verify cache errors are separated from misses and fallback applies only to authorized requests/data types.
6. Monitor database QPS, connection pools, CPU, queues, and latency as traffic shifts to origin.
7. Step up load or extend the outage within defined bounds to find where the origin begins saturating.
8. Remove the fault and observe circuit breakers, cache reconnect, warm-up, and cache repopulation.
9. Reconcile data, versions, idempotency, and transactions inside the failure window.
10. Verify SLIs/SLOs and time to return to steady state.

### 10.3 Stop Conditions

Predefine stop thresholds based on primary source capacity and risk, for example:

- Database CPU, connection count, or query latency exceeds limits.
- Fallback concurrency or queues reach maximum thresholds.
- Error rate or p99 exceeds SLOs/guardrails.
- Business transactions fail, duplicate, or lose data.
- Cache outage spreads to other dependencies or target scope exceeds plan.
- Unable to remove fault or verify recovery state.

Upon hitting a threshold, stop increasing load, remove the fault, and shift to recovery procedures. Do not keep pushing just to hit a target RPS if the primary source has reached safety limits.

## 11. Metrics and Evidence to Monitor

To evaluate fallback, inspect cache, data source, and application together.

| Group | Metrics / Evidence | Question |
| --- | --- | --- |
| Cache | Hit ratio, miss rate, error rate, timeout, latency, connection error | Is the cache truly unavailable or merely missing? |
| Fallback | Fallback request count, fallback concurrency, rejected fallback, fallback duration | How many requests divert to origin and do they exceed limits? |
| Source | QPS, CPU, query latency, lock wait, connection count | Can the primary source handle fallback load? |
| Queue/pool | Pending borrowers, pool wait, queue depth, oldest age | Are requests piling up or connections exhausting? |
| Application | p50/p95/p99, error rate, timeout, success ratio | How are UX and SLIs shifting? |
| Circuit breaker | State transition, failure count, half-open probe result | Does the breaker open/close at the right times? |
| Data correctness | Version, stale age, missing/duplicate record, reconciliation | Does fallback return accurate and sufficiently fresh data? |
| Recovery | Reconnect rate, cache warm-up, source QPS, time to stable | Does cache recovery trigger another stampede? |

Tag metrics by service, cache cluster, key class, or endpoint where appropriate. Avoid placing raw cache keys or sensitive data in high-cardinality labels.

## 12. Example: Catalog Cache Fails During Peak Hours

Suppose a catalog API receives 2,000 requests/second. Normally cache hit ratio is 95%, so the primary source receives around 100 requests/second. When the cache cluster disconnects, all requests can divert to the database.

If the database sustains only 500 requests/second while keeping p99 within SLO, full fallback can overload the database several times over. Query latency climbs, pools queue up, requests time out; client retries add even more load.

An effective policy can include:

1. Short cache timeouts and circuit breaker opening once errors exceed threshold.
2. For public catalog data, serving stale copies from local/CDN caches if data age remains within accepted limits.
3. Limiting direct database fallback via semaphores/rate limits.
4. Coalescing requests for the same product/category key to eliminate duplicate queries.
5. Rejecting early or shedding non-essential features once fallback capacity runs out.
6. When cache recovers, probing boundedly and repopulating gradually without scanning the whole catalog at once.
7. Checking versions so old requests do not overwrite newer entries.

After testing, reports must state the share of requests served stale, primary-source fallback ratio, database peak QPS, p99, error rate, rejected requests, and time until cache stabilizes. Do not report only "API still returned 200," as that reveals neither freshness nor load shifted onto the database.

## 13. Common Mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Treating cache misses as cache outages | Wrong metrics and fallback policies; hides infrastructure failures. | Separate hit/miss/error/timeout. |
| Unbounded fallback for all requests | Database or primary source hit by thundering herd. | Bounded concurrency, rate limits, bulkheads, admission control. |
| Retrying cache multiple times per request | Increases latency and holds workers uselessly. | Short timeouts, breakers, and finite retries only if truly needed. |
| Returning stale for all data types | Risks wrong business or security decisions. | Classify freshness and fail-closed on sensitive data. |
| Bypassing cache used as sole source | Loses sessions, locks, counters, or unpersisted state. | Define cache semantics and recover journals/state before bypass. |
| Failing committed transaction on cache write error | Reports error despite primary commit; client retries create duplicates. | Decouple primary commit from best-effort cache writes; add repair/invalidation. |
| All requests warming keys on cache recovery | Cache stampede and database load spike. | Gradual warm-up, jitter, single-flight, concurrency limits. |
| Skipping stale-overwrite checks | Old data overwrites newer entries after outage. | Use versions/generations and conditional writes. |
| Monitoring cache health only | Misses primary source overloading from fallback. | Track source QPS, pool wait, latency, and queues. |

## 14. Pre-Acceptance Checklist

- [ ] Cache misses are separated from timeouts, connection errors, and cache unavailability.
- [ ] Every data class has an explicit fallback policy or fail-closed policy.
- [ ] Cache calls and source calls enforce timeouts inside the end-to-end deadline.
- [ ] Fallback limits concurrency, rate, and queues; bulkheads are applied where needed.
- [ ] Stampede mitigations such as single-flight, jitter, or stale-while-revalidate are present.
- [ ] Circuit breakers have appropriate states and open/half-open thresholds.
- [ ] Access permissions and consistency are never bypassed when cache fails.
- [ ] Write paths clearly specify authoritative source, invalidation, and repair when cache writes fail.
- [ ] Cache recovery enforces bounded warm-up and version checks against stale overwrites.
- [ ] Metrics cover cache, fallback, primary source, pools/queues, SLIs, and data correctness.
- [ ] Stop conditions and fault removal/recovery procedures are established.
- [ ] Business data is reconciled before declaring a pass.

## Conclusion

Falling back to the data source preserves functionality when the cache fails, yet can abruptly shift load to the database and trigger cascading incidents. Teams must distinguish cache misses from cache errors, tailor policies by data type, bound timeouts and concurrency, protect the origin with bulkheads/rate limits/circuit breakers, and preserve permission and consistency semantics. Testing must cover both cache outage and cache recovery, measure primary source load, and verify data after the system returns to normal.
