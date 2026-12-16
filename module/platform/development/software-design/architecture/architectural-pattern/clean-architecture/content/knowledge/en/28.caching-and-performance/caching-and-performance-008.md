# Testing Performance Alongside Correctness When Cache Fails or Data Is Stale

## 1. Cache Is Faster, but Can Produce Wrong Results

A learning platform displays a course catalog. Querying the database thousands of times per minute for the catalog can consume heavy resources; caching lowers latency and database load. Yet a cache can drop connections, serve stale data, be evicted mid-read, or store another tenant's data by mistake.

A cache is successful only when it improves performance while upholding the data contract required by the use case. A high hit ratio does not prove correctness.

This lesson belongs to the **Caching and Performance** chapter of Clean Architecture. After this lesson, learners can:

- Place caching in adapters conforming to the Dependency Rule.
- Decide which data may be stale and for how long at most.
- Handle cache misses, cache outages, invalidation failures, and stale-fill races.
- Prevent cache stampedes and cache-key collisions.
- Test correctness under cache failures and measure cold/warm performance.
- Choose fallbacks matched to data criticality.

## 2. Identify the Source of Truth and Freshness Contract

A cache is a reconstructible copy; the database or service owning fresh data is the **source of truth**. Before picking a TTL, define consistency levels per data type:

| Data | Is staleness acceptable? | Suggested policy |
| --- | --- | --- |
| Course descriptions, avatars | Usually yes for a short period | Few-minute TTL, stale-while-revalidate |
| Article/document lists | Depends on UX | Short TTL, invalidate on publish |
| Tuition/checkout prices | Very limited | Re-verify against source of truth at checkout |
| Remaining seats | Can cause overbooking | Atomic check/reservation on command |
| Course access permissions | Must not be stale in a way that grants wrong access | Read authoritative policy/entitlement |
| Search results | Bounded staleness acceptable | Cache by query/filter and TTL |

Explicitly specify:
- **Freshness bound:** maximum duration data is allowed to be stale.
- **Read-after-write:** must the user who just updated data see the change immediately?
- **Stale fallback:** when the source of truth fails, may stale data be returned?
- **Failure mode:** fail open for non-sensitive data, or fail closed for data affecting permissions/money/seats?

No single TTL fits every data type. TTL is part of the business/consistency contract, not merely technical tuning.

## 3. Place Caching in Adapters, Keep Use Cases Independent

The use case depends on a query port expressed in application terms:

~~~java
// application/CourseCatalogQuery.java
package com.acme.catalog.application;

import java.util.Optional;
import java.util.UUID;

public interface CourseCatalogQuery {
    Optional<CourseSummary> findById(UUID courseId);
}

public record CourseSummary(
    UUID id,
    String title,
    String description,
    long version
) {}
~~~

The cache adapter wraps the adapter reading origin data:

~~~text
GetCourseDetails use case
  -> CourseCatalogQuery port
      -> CachedCourseCatalogAdapter
          -> CacheStore
          -> SqlCourseCatalogAdapter (source of truth)
~~~

The application does not need to know about Redis, Caffeine, TTL, or cache eviction. The composition root selects decorators and configures the cache. The domain must not depend on cache provider annotations or APIs.

Caching can live in a decorator around an output port, a query adapter, or a read-model adapter. Pick a consistent boundary rather than scattering cache logic across controllers and entities.

## 4. Cache-Aside: Hits, Misses, and Cache Failures

Cache-aside typically works as follows:

1. Read the cache by key.
2. If a valid entry exists, return the result.
3. On a miss, read the source of truth.
4. Store the result in the cache with a TTL.
5. Return the result.

Minimal adapter example:

~~~java
package com.acme.catalog.infrastructure;

import com.acme.catalog.application.*;
import java.time.Duration;
import java.util.Optional;
import java.util.UUID;

public final class CachedCourseCatalogAdapter
    implements CourseCatalogQuery {

    private final CacheStore cache;
    private final CourseCatalogQuery source;
    private final Duration ttl;

    public CachedCourseCatalogAdapter(
        CacheStore cache,
        CourseCatalogQuery source,
        Duration ttl
    ) {
        this.cache = cache;
        this.source = source;
        this.ttl = ttl;
    }

    @Override
    public Optional<CourseSummary> findById(UUID id) {
        String key = "course:v1:" + id;

        try {
            Optional<CourseSummary> hit = cache.get(key);
            if (hit.isPresent()) return hit;
        } catch (CacheUnavailableException | InvalidCacheEntryException ignored) {
            // Cache error or unreadable entry: bypass cache, read source.
        }

        Optional<CourseSummary> result = source.findById(id);

        if (result.isPresent()) {
            try {
                cache.put(key, result.get(), ttl);
            } catch (CacheUnavailableException ignored) {
                // Do not break an authoritative read result.
            }
        }
        return result;
    }
}
~~~

Supporting contract:

~~~java
public interface CacheStore {
    Optional<CourseSummary> get(String key);
    void put(String key, CourseSummary value, Duration ttl);
    void evict(String key);
}

public final class CacheUnavailableException extends RuntimeException {
    public CacheUnavailableException(Throwable cause) {
        super(cause);
    }
}
~~~

`InvalidCacheEntryException` is an adapter exception for corrupt/undeserializable entries. Public top-level types in the Java example belong in separate files. Convert only cache-specific failures into cache misses; never catch generic exceptions from the source repository.

The example illustrates fail-open caching for a non-sensitive catalog: cache failures bypass the cache, yet errors from `source.findById` must still follow the source's error contract. Never catch all exceptions and pretend it was a cache miss; doing so hides mapping bugs or database failures.

For data requiring strong freshness, never let a cache outage automatically turn into a stale success. If the authoritative source is also unreachable, return an appropriate error.

## 5. Cache Keys Must Include Every Dimension Affecting the Result

A key using only course ID is insufficient if responses vary by tenant, locale, role, or visibility.

Example:

~~~text
course:v2:{tenantId}:{locale}:{visibilityScope}:{courseId}
~~~

The key must reflect inputs that change representation or access permissions. Omitting tenant/authorization scope lets the cache serve another user's data.

Rules:
- Normalize keys and bump schema versions when DTOs change.
- Never include tokens, secrets, or PII in keys.
- List queries must include filters, sorting, pagination, and tenant.
- Negative caching (caching "not found") needs a short TTL; if a resource is newly created, a stale negative entry can hide fresh data.
- Never cache responses containing personal data under shared keys.

## 6. Invalidation, TTL, and Stale-Fill Races

Cache-aside typically invalidates when data changes:

~~~text
BEGIN
  UPDATE courses SET title = ... , version = version + 1
  INSERT outbox CourseChanged(courseId, newVersion)
COMMIT

outbox relay -> evict/update course cache
~~~

Write the database first, emit invalidation after commit. Evicting before commit when a transaction rolls back allows a cache miss to reload the old value; emitting events before commit lets consumers act on uncommitted changes.

Yet post-commit invalidation still has a stale window: the process can crash before clearing the cache. An outbox makes invalidation reliably retryable. TTL bounds the duration of any remaining staleness.

### Race When a Cache Miss Coincides with an Update

1. Reader A misses the cache and reads DB version 4.
2. Writer B commits version 5 and invalidates the cache.
3. Reader A writes version 4 into the cache after invalidation.
4. Subsequent readers receive version 4 until the TTL expires.

Solutions when freshness matters:
- Include source version in cache entries; accept writes only if version is not lower than the current generation/version.
- Use a generation token/fencing: a reader populates the cache only if the generation has not changed since the read began; writers increment generation after commit.
- Use versioned keys and update a current-version pointer.
- For data requiring strict read-after-write, bypass the cache or read by authoritative version.

Calling `evict(key)` after commit alone is not enough to prevent stale-fill races.

## 7. Stale-While-Revalidate and Stale-If-Error

For less sensitive content, two thresholds can be maintained:
- Fresh TTL: duration an entry is considered fresh.
- Stale window: maximum duration allowed for serving a stale entry during refresh or source failure.

~~~text
t0              t1                 t2
|---------------|------------------|
fresh           stale-while-        stale window ends
                revalidate
serve cache     serve stale +       do not serve stale
                refresh async       beyond policy
~~~

Stale-while-revalidate reduces latency right after the fresh TTL expires: serve stale within bounds and refresh in the background. Stale-if-error allows serving a stale copy when the source fails, but only when the domain permits it.

Do not use stale fallback for:
- access permissions or account lock status,
- prices/payment terms requiring current confirmation,
- inventory/allocated seats,
- authorization or quota decisions.

When serving stale, include freshness metadata in telemetry or response metadata so operators know stale data is being served. Never allow unbounded staleness.

## 8. Cache Stampedes and Protecting the Source of Truth

When a popular key hits TTL expiration, thousands of requests can simultaneously hit the DB to refill it. This is a cache stampede.

Mitigations:
- **Single-flight/request coalescing:** one request loads the data while concurrent callers wait on the same result.
- **Distributed lock/lease:** useful across multiple application replicas; requires lease timeouts and fencing so expired locks do not let old workers overwrite newer data.
- **TTL jitter:** add/subtract small random offsets so many keys do not expire together.
- **Stale-while-revalidate:** keep serving stale within the allowed window.
- **Rate limits/bulkheads for cache refills:** cap load reaching the DB.

Negative caching reduces repeated lookups for non-existent IDs, provided TTL is short and creation triggers proper invalidation.

## 9. Cache Failure Policy: Fail Open or Fail Closed?

Avoid a single one-size-fits-all policy for every cache:

| Scenario | Appropriate behavior |
| --- | --- |
| Cache timeout, DB healthy, catalog data | Bypass cache, read DB; populate cache best-effort |
| Cache timeout, DB healthy, sensitive data | Bypass cache and read authoritative source |
| Both cache and DB failing, catalog stale still within window | May return stale with freshness signal |
| Both cache and DB failing, access permissions | Fail closed; do not grant access from stale cache |
| Cache returns corrupt/undeserializable entry | Treat as miss, emit metric/log; read source |
| Cache eviction fails after update | Outbox retry, TTL bound, and alert |

Fail open here means bypassing the cache to reach the source of truth, not returning a default answer. Fail closed means denying sensitive decisions when authoritative state cannot be verified.

Protect the DB during cache outages with bulkheads, connection pools, rate limits, and load shedding. If the cache carries heavy read load, bypassing everything at once can overwhelm the DB; plan capacity and controlled degraded modes.

## 10. Testing Correctness When Cache Fails or Data Is Stale

### Cache Hit Does Not Call Source

~~~java
@Test
void returnsCachedValueWithoutReadingSource() {
    CourseSummary cached = course("v1");
    when(cache.get("course:v1:" + id)).thenReturn(Optional.of(cached));

    var result = adapter.findById(id);

    assertEquals(Optional.of(cached), result);
    verifyNoInteractions(source);
}
~~~

### Cache Outage Bypasses Cache Without Hiding Source Errors

~~~java
@Test
void bypassesUnavailableCacheAndReadsSource() {
    when(cache.get(anyString()))
        .thenThrow(new CacheUnavailableException(new IOException()));
    when(source.findById(id)).thenReturn(Optional.of(course("v2")));

    var result = adapter.findById(id);

    assertEquals("v2", result.orElseThrow().title());
    verify(source).findById(id);
}
~~~

Also test `cache.put` failure: the source result is still returned. However, if `source.findById` fails, the adapter must propagate that error rather than returning empty/default.

### Testing Invalidation and Stale-Fill Races

Use a fake cache supporting generation/version:
1. Reader starts loading version 4 and observes generation 8.
2. Writer commits version 5, increments generation to 9, and emits invalidation.
3. Reader with version 4 completes; the cache rejects the write because generation changed.
4. Subsequent reads never receive version 4.

Test normal updates: after committing version 5, the cache is invalidated; the next read receives version 5. If the invalidation event fails, the outbox remains pending and the relay retries.

### Testing Stale Policies

- Fresh entry: return cached value.
- Stale entry within allowed window: return stale and trigger refresh per policy.
- Entry past stale window: do not return.
- Access permissions/seat availability: do not use stale fallback.
- Corrupt cache payload: treat as cache miss, invoke source, and increment metric.

## 11. Performance Testing: Measure Both Latency and System Load

Compare at least these scenarios:

| Scenario | Purpose |
| --- | --- |
| Cold cache | Measure miss and refill cost |
| Warm cache | Measure hit latency |
| Cache disabled | Uncached baseline |
| Cache outage | Measure fallback and DB load |
| Expiry/stampede | Measure burst when keys expire |
| Post-write invalidation | Measure freshness and read-after-write |
| Mixed read/write | Measure performance under realistic workload |

Measure:
- p50/p95/p99 latency and throughput.
- Cache hit/miss/error ratios.
- Database query rate, CPU, and connection pool saturation.
- Cache memory, eviction rate, and serialization cost.
- Stale response count/age.
- Refill concurrency, lock wait, and timeouts.
- Correctness assertions during benchmarks: versions never regress, tenants never leak data, no wrong permissions/seats returned.

Do not benchmark warm-cache alone and conclude the system is fast. A cache outage or simultaneous expiry can subject the DB to higher load than having no cache at all.

Use representative workloads, controlled warm-up, enough duration to observe tail latency, and multiple runs. Never pick arbitrary p99 thresholds; establish SLOs first and compare against the baseline.

## 12. Anti-Patterns and Checklist

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Caching all data with the same TTL | Business freshness violated | Per-data-type contract |
| Checking only hit ratio | Fast cache serving wrong data | Correctness + performance tests |
| Key containing only entity ID | Tenant/locale/permission leakage | Key includes every affecting dimension |
| Evicting before commit | Rollback causes wrong misses/refills | Invalidate after commit |
| Post-commit eviction only, no crash handling | Prolonged staleness | Outbox retry + TTL |
| No protection against stale-fill race | Old reader overwrites after invalidation | Generation/version fencing |
| Unbounded bypass on cache outage | DB overload | Bulkhead, load shedding, capacity plan |
| Stale fallback for authorization | Grants unauthorized access | Fail closed / authoritative check |
| Identical TTL for all keys | Expiry stampede | Jitter, single-flight |
| Swallowing all cache exceptions | Masks bugs/serialization errors | Catch classified cache errors specifically |

Review checklist:
- Are source of truth and freshness bounds clear?
- Which data types are allowed to be stale, and for how long at most?
- Are strict read-after-write requirements defined?
- Do cache keys include required tenant, locale, filter, and visibility scope?
- What bypass/fallback policy applies on cache outage?
- Does invalidation happen post-commit and durably via outbox?
- Are stale-fill races protected via version/generation?
- Are single-flight, TTL jitter, and refill limits in place?
- Could cache misses overload the DB when the cache is down?
- Do metrics track hit/miss/error, stale age, DB load, and tail latency?
- Do tests cover rollbacks, cache outages, corrupt entries, invalidation races, and concurrent refills?
- Do benchmarks cover cold/warm/outage/mixed workloads with correctness assertions?

## 13. Summary

A cache is a copy for performance; the source of truth still determines business state. Safe caching requires per-data-type freshness contracts, properly scoped keys, post-commit invalidation, crash resilience via outbox, and protection against stale-fill races.

In Clean Architecture, caching resides in adapters/decorators around ports; use cases and the domain do not depend on cache providers. When the cache fails, bypass to the source if viable; serve stale only when policy allows and within bounds. Tests must prove both accurate results and proper behavior during misses, outages, invalidation races, and stampedes.

**A good cache does not only make hits fast. It preserves data correctness under failure while proving performance gains across cold, warm, and degraded-mode measurements.**
