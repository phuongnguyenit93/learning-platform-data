# Distinguishing Access Acceleration from Business Requirements for Data Freshness

## 1. Caching Reduces Latency, but Can Make Data Stale

Caching keeps a copy of data close to the reader to reduce database queries or remote service calls. It improves latency and throughput, yet every copy can diverge from the source data after an update.

Therefore, the design question is not merely "is this data read frequently?" but also:

- How stale can the user or use case tolerate the data being at most?
- Must a user immediately read back a change they just wrote?
- Does the data govern access permissions, money, inventory, or capacity?
- If the cache is unavailable, can the system read the source directly?
- Who is responsible for invalidation when data changes?

**Data freshness is a business requirement; caching is an optimization technique.** Do not pick a TTL just because a number seems convenient. Define the freshness contract for each data type and each operation.

This lesson belongs to the **Caching and Performance** chapter of the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE** module. The module applies Clean Architecture to separate business policies from UI, databases, and frameworks under the **Dependency Rule**, while designing entities, use cases, boundaries, adapters, composition roots, and dependency tests.

After this lesson, you can distinguish cacheable reads from decisions requiring fresh data; place caching in adapters; select TTLs and invalidation according to the freshness contract; prevent data mixing across tenants/locales; and test hits, misses, expiry, and invalidation.

## 2. Define the Freshness Contract Before Caching

A TTL is only meaningful when tied to a concrete requirement. For example:

| Data / Operation | Appropriate freshness | Handling |
| --- | --- | --- |
| Course title and description on catalog page | May tolerate a few minutes of delay | Cache-aside with TTL and invalidation |
| Avatars or rarely changing taxonomy | May tolerate longer delay | CDN or application cache |
| Remaining seats displayed on page | May be slightly stale hint if UI makes it clear | Short cache; re-verify upon enrollment |
| Seat reservation/enrollment decision | Must rely on authoritative state at write time | Do not use cached count for the final decision; transaction/atomic update |
| Recently revoked access permission | Must satisfy security requirements | Read authoritative source or use an appropriate version/revocation mechanism |
| Final payment status | Needs reliable reconciliation | Use authoritative payment status; cache only for display if permitted |

Three common requirement levels exist:

- **Strong/current read:** the operation must observe the latest authoritative state under the system's consistency model. Bypass the cache or verify inside a transaction.
- **Bounded staleness:** tolerates a copy stale by at most a specified duration; TTL is part of the contract.
- **Eventual consistency:** tolerates updates propagating asynchronously; requires invalidation/refresh mechanisms and handling for delayed events.

Beyond maximum staleness, specify **read-your-writes**: after a user renames a course, must their very next request immediately see the new title? If yes, return the newly written data, update/invalidate the cache after commit, or read from the primary source for that flow.

## 3. Caching Lives Outside Business Policy

The application defines a catalog-reading port using internal types:

```java
package com.acme.learning.catalog.application.port.out;

import java.util.Objects;

public record CourseKey(
    String tenantId,
    String courseId,
    String locale
) {
    public CourseKey {
        if (tenantId == null || tenantId.isBlank()
                || courseId == null || courseId.isBlank()
                || locale == null || locale.isBlank()) {
            throw new IllegalArgumentException("INVALID_COURSE_KEY");
        }
    }
}
```

```java
package com.acme.learning.catalog.application.port.out;

public record CourseSummary(
    String courseId,
    String title,
    long version
) {}
```

```java
package com.acme.learning.catalog.application.port.out;

import java.util.Optional;

public interface CourseCatalogReader {
    Optional<CourseSummary> findSummary(CourseKey key);
}
```

The use case knows only `CourseCatalogReader`. It does not import Caffeine, Redis, Spring Cache, or framework annotations.

In the outer layer, the database-reading adapter can be wrapped with a cache-aside decorator:

```java
package com.acme.learning.catalog.adapter.out.cache;

import com.acme.learning.catalog.application.port.out.*;
import com.github.benmanes.caffeine.cache.Cache;
import java.util.Optional;

public final class CachingCourseCatalog implements CourseCatalogReader {
    private final CourseCatalogReader source;
    private final Cache<CourseKey, CourseSummary> cache;

    public CachingCourseCatalog(
            CourseCatalogReader source,
            Cache<CourseKey, CourseSummary> cache) {
        this.source = source;
        this.cache = cache;
    }

    @Override
    public Optional<CourseSummary> findSummary(CourseKey key) {
        // Caffeine does not store a mapping if the loader returns null.
        var value = cache.get(
            key,
            missingKey -> source.findSummary(missingKey).orElse(null)
        );
        return Optional.ofNullable(value);
    }

    public void invalidate(CourseKey key) {
        cache.invalidate(key);
    }
}
```

`CourseKey`, `CourseSummary`, and `CourseCatalogReader` are application-owned contracts. `CachingCourseCatalog` is an adapter/decorator: on a cache miss it reads the source; on a cache hit it returns the stored copy. The cache does not alter the meaning of the use case and can be removed while the application keeps working.

Example Caffeine configuration in the composition root:

```java
import com.acme.learning.catalog.application.port.out.*;
import com.acme.learning.catalog.adapter.out.cache.CachingCourseCatalog;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<CourseKey, CourseSummary> cache = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();

CourseCatalogReader catalogReader =
    new CachingCourseCatalog(jdbcCourseCatalog, cache);
```

`jdbcCourseCatalog` is the data-source adapter implementing the same port. Caffeine appears only in the composition root and the cache adapter; the use case is unaware of this library.

## 4. TTL Does Not Replace Invalidation

`expireAfterWrite(5 minutes)` limits how long an entry remains in the cache after being written to it. It does not guarantee every read sees fresh data:

- The source might be a lagging read replica.
- Another node might have just updated the data.
- An invalidation event might arrive late or be lost.
- A request might read the old version while an update is in progress.

Distinguish two common Caffeine policies:

| Policy | Meaning | Guarantees max data age? |
| --- | --- | --- |
| `expireAfterWrite` | Expires after a duration since the cache write | Yes, for the entry's age in that cache |
| `expireAfterAccess` | Expires after a duration without access | No; a hot entry can stay alive indefinitely if continuously read |

If the freshness contract states "cached copies are no older than 5 minutes", `expireAfterWrite` is more suitable than `expireAfterAccess`. Even then, TTL does not replace choosing a read source with the right consistency.

### 4.1. Invalidate After Commit

When updating the catalog:

1. Write data to the database.
2. Wait for the transaction to commit successfully.
3. Invalidate the corresponding key.
4. The next read fetches fresh data from the source.

Do not invalidate before commit: a concurrent request can miss the cache, read the old row prior to commit, and load the old row back into the cache.

Within a single process, `invalidate(key)` can be called after the transaction succeeds. Across multiple instances, a Caffeine cache is local to each process; invalidation events must be broadcast to all nodes. A transactional outbox records the event in the same database transaction, after which a worker delivers the event so all nodes invalidate. TTL serves as a fallback age bound if events arrive late.

A race can still happen between a cache miss reading the source and an invalidation that just ran. If freshness is strict, include a version/generation in the key or check version on load rather than relying solely on a single invalidate call. For data allowing bounded staleness, a short TTL plus invalidation is typically simpler.

### 4.2. Negative Caching

The example above does not cache `Optional.empty()` results: the loader returns `null`, so Caffeine stores no entry. This prevents a newly created course from remaining hidden until the miss cache TTL expires.

If non-existent lookups are expensive and negative caching is desired, use an entry explicitly representing `Found`/`NotFound` with a shorter TTL, and invalidate upon creation. Never apply the same long TTL to missing data if it can appear shortly afterward.

## 5. Cache Keys Must Include Every Dimension Affecting the Result

A key containing only `courseId` can leak data or return wrong content if the result also depends on tenant, locale, content version, or access permissions.

In the example, `CourseKey` already includes `tenantId`, `courseId`, and `locale`. If results depend on roles/entitlements, two approaches apply:

- Cache non-sensitive catalog data first, then enforce authorization in the application for each request.
- If genuinely caching permission-filtered results, the key must include the appropriate authorization scope/version and invalidate when permissions change.

Never put access tokens or secrets in a cache key. Avoid caching personalized responses in a shared cache without explicit partitioning and policy.

## 6. Do Not Use Cache as the Decision Source for Freshness-Sensitive Data

For example, remaining seats may be cached to display an approximate figure. However, the enrollment command must verify capacity inside an atomic write operation.

An illustrative SQL pattern:

```sql
BEGIN;

UPDATE courses
SET enrolled_count = enrolled_count + 1
WHERE tenant_id = :tenant_id
  AND id = :course_id
  AND enrolled_count < capacity;

-- Only when UPDATE affects exactly one row:
-- INSERT enrollment within the same transaction.
-- If no rows were updated: return COURSE_FULL.

COMMIT;
```

Handle rollback if inserting the enrollment fails, and enforce a unique/idempotency constraint so retried requests do not increment the counter twice. This is the responsibility of the persistence adapter/transaction boundary. A cached count can serve the UI, but never decides reservation rights.

Similarly, granting access or confirming payments must rely on an authoritative source. If the business allows a short cache, make explicit that it is display-only; the final command step still re-verifies.

## 7. Testing the Cache: Hits, Expiry, Tenant Isolation, and Invalidation

Use a fake `Ticker` to test time without calling `sleep`. Example using JUnit 5 and Caffeine.

```java
package com.acme.learning.catalog.adapter.out.cache;

import com.acme.learning.catalog.application.port.out.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CachingCourseCatalogTest {
    private Cache<CourseKey, CourseSummary> newCache(AtomicLong nanos) {
        return Caffeine.newBuilder()
            .expireAfterWrite(Duration.ofMinutes(5))
            .ticker(nanos::get)
            .build();
    }

    @Test
    void cacheHitAvoidsSecondSourceReadAndEntryExpires() {
        var nanos = new AtomicLong();
        var sourceReads = new AtomicInteger();

        CourseCatalogReader source = key -> {
            sourceReads.incrementAndGet();
            return Optional.of(
                new CourseSummary(key.courseId(), "Clean Architecture", 1)
            );
        };

        var reader = new CachingCourseCatalog(source, newCache(nanos));
        var key = new CourseKey("tenant-a", "course-1", "vi");

        reader.findSummary(key);
        reader.findSummary(key);
        assertEquals(1, sourceReads.get());

        nanos.addAndGet(Duration.ofMinutes(6).toNanos());
        reader.findSummary(key);
        assertEquals(2, sourceReads.get());
    }

    @Test
    void cacheKeySeparatesTenants() {
        var nanos = new AtomicLong();
        var sourceReads = new AtomicInteger();

        CourseCatalogReader source = key -> {
            sourceReads.incrementAndGet();
            return Optional.of(
                new CourseSummary(
                    key.courseId(),
                    "Title for " + key.tenantId(),
                    1
                )
            );
        };

        var reader = new CachingCourseCatalog(source, newCache(nanos));
        var tenantA = new CourseKey("tenant-a", "course-1", "vi");
        var tenantB = new CourseKey("tenant-b", "course-1", "vi");

        assertEquals(
            "Title for tenant-a",
            reader.findSummary(tenantA).orElseThrow().title()
        );
        assertEquals(
            "Title for tenant-b",
            reader.findSummary(tenantB).orElseThrow().title()
        );
        assertEquals(2, sourceReads.get());
    }

    @Test
    void invalidationMakesNextReadLoadUpdatedValue() {
        var nanos = new AtomicLong();
        var title = new java.util.concurrent.atomic.AtomicReference<>("Old title");

        CourseCatalogReader source = key -> Optional.of(
            new CourseSummary(key.courseId(), title.get(), 2)
        );

        var cache = newCache(nanos);
        var reader = new CachingCourseCatalog(source, cache);
        var key = new CourseKey("tenant-a", "course-1", "vi");

        assertEquals("Old title", reader.findSummary(key).orElseThrow().title());

        title.set("New title");
        reader.invalidate(key);

        assertEquals("New title", reader.findSummary(key).orElseThrow().title());
    }

    @Test
    void missingEntryIsNotCached() {
        var nanos = new AtomicLong();
        var sourceReads = new AtomicInteger();

        CourseCatalogReader source = key -> {
            if (sourceReads.incrementAndGet() == 1) return Optional.empty();
            return Optional.of(new CourseSummary(key.courseId(), "Created", 1));
        };

        var reader = new CachingCourseCatalog(source, newCache(nanos));
        var key = new CourseKey("tenant-a", "new-course", "vi");

        assertTrue(reader.findSummary(key).isEmpty());
        assertEquals(
            "Created",
            reader.findSummary(key).orElseThrow().title()
        );
        assertEquals(2, sourceReads.get());
    }
}
```

These tests verify cache hits, expiration under `expireAfterWrite`, tenant isolation, invalidation, and non-caching of misses. They do not prove transaction/outbox distribution of invalidation across multiple nodes; that requires integration tests with an actual database and message broker.

## 8. Measuring Performance Alongside Freshness

Track both sets of metrics:

| Performance | Freshness / Reliability |
| --- | --- |
| Hit rate, miss rate | Entry age when read |
| Latency p50/p95/p99 | Stale reads after an update |
| Database/provider call count | Invalidation publish and processing lag |
| Cache size, evictions | Refresh/load error rate |
| CPU and memory | Requests forced to bypass cache |

A high hit rate does not prove a cache is correct. A cache can be very fast while continuously serving stale data. Conversely, an overly short TTL preserves freshness yet drives high origin load and yields little performance benefit.

Measure under realistic workloads, set memory bounds, monitor evictions, and provide fallbacks on cache errors. When caching is purely an optimization, cache errors should usually fall back to reading the source if the source is healthy; never turn a cache outage into a wrong business outcome.

## 9. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Picking TTL by guesswork | Data becomes staler than the business accepts | Define the freshness contract first |
| Using `expireAfterAccess` to bound age | Hot entries can remain stale for a very long time | Use `expireAfterWrite` when max age is needed |
| TTL only, no invalidation | Users who just wrote data still see old values | Invalidate after commit |
| Invalidating before commit | A cache miss can reload the old row | Invalidate after commit |
| Caching authorization decisions | Revoked permissions continue to be granted | Read authoritative source / versioned permissions |
| Key missing tenant/locale | Wrong data returned across scopes | Include every dimension affecting the result |
| Caching misses as long as hits | Newly created records stay hidden | Do not cache misses or use a short negative TTL |
| Using cached counts to reserve capacity | Overbooking under concurrent requests | Atomic update/transaction |
| Assuming local invalidation updates all nodes | Other nodes continue serving stale copies | Outbox/event fanout or distributed cache |
| Measuring only hit rate | Freshness violations go unnoticed | Measure data age and post-update stale reads |

## 10. Implementation Workflow

1. Document which data is cached and which use cases read it.
2. Specify max staleness, read-your-writes, and source of truth.
3. Place the read port in application; implement the cache decorator in adapter.
4. Design keys with tenant, locale, and every dimension affecting the result.
5. Choose `expireAfterWrite`, size bounds, and negative caching policy.
6. Invalidate after commit; use outbox/events when multiple instances exist.
7. Bypass the cache or re-verify in a transaction for critical decisions.
8. Test hits/misses/expiry/invalidation/tenant isolation.
9. Monitor latency alongside stale-reads and invalidation lag.

**Conclusion:** Caching optimizes the read path; the freshness contract defines how stale data can be while remaining acceptable. Placing caching in adapters keeps application policies intact and free of library dependencies. Use TTL plus invalidation for bounded-staleness data; use authoritative sources and transactions for decisions requiring fresh data. Never trade business correctness for a higher hit rate.
