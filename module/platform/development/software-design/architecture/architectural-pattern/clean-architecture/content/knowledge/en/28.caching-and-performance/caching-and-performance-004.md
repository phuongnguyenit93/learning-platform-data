# Designing Cache Keys, TTLs, and Invalidation Around the Application Contract

## Objectives

After this lesson, learners can:

- Identify which data is suitable for caching and which data should not be cached.
- Design cache keys that distinguish tenant, resource, and result variants.
- Select TTLs based on freshness requirements, system load, and query cost.
- Invalidate after the source data commits, accounting for race conditions and multiple instances.
- Place caching in adapters so use cases do not depend on Redis, Caffeine, or framework annotations.

## 1. Cache Is an Optimization, Not the Canonical Data Source

A cache holds a copy of data to reduce latency or load on the origin system. Canonical data still belongs to the database or owning service. A cache can be lost, expire, or contain stale values; use cases must never rely on the cache as the sole store of state.

Before caching, determine:

1. **Read frequency and read cost:** is the query expensive or repeated often enough?
2. **Data freshness:** can users tolerate data that is a few seconds/minutes stale?
3. **User scope:** do results vary by tenant, actor, role, locale, or permissions?
4. **Sensitivity:** does the data contain secrets, personal information, or authorization decisions?
5. **Behavior on cache failure:** can reads fall back to the origin, or must they fail due to cost/policy?

Do not cache access tokens, credentials, or authorization results long-term just because permission lookups are expensive. When caching sensitive data, specify encryption, TTL, eviction, and cache access control.

## 2. Application Defines the Query; Adapter Defines the Cache

Consider a use case reading document summaries. The application owns the contract and DTOs; the cache implementation resides in the adapter.

~~~java
// application/DocumentSummary.java
package example.application;

public record DocumentSummary(
    String documentId, String title, long revision
) {}
~~~

~~~java
// application/DocumentSummaryQuery.java
package example.application;

public record DocumentSummaryQuery(
    String tenantId, String documentId, String locale
) {
    public DocumentSummaryQuery {
        if (tenantId == null || tenantId.isBlank()
                || documentId == null || documentId.isBlank()
                || locale == null || locale.isBlank()) {
            throw new IllegalArgumentException("INVALID_SUMMARY_QUERY");
        }
        locale = java.util.Locale.forLanguageTag(locale).toLanguageTag();
    }
}
~~~

~~~java
// application/DocumentSummaryReader.java
package example.application;

import java.util.Optional;

public interface DocumentSummaryReader {
    Optional<DocumentSummary> find(DocumentSummaryQuery query);
}
~~~

The use case depends only on `DocumentSummaryReader`. It knows nothing about keys, TTL, Redis, Caffeine, or how the cache is invalidated. If the query requires authorization, the use case/policy checks permissions **before returning data**; the cache does not replace that step.

## 3. Design Cache Keys Around Every Dimension That Changes the Result

The key must include every input that affects the returned data. In the example above, at minimum:

- tenantId: prevents tenant A's data from being served to tenant B;
- documentId: identifies the resource;
- locale: if the title/summary is localized;
- representation/schema version: when the summary structure or computation changes.

~~~java
// adapter/cache/DocumentSummaryKey.java
package example.adapter.cache;

public record DocumentSummaryKey(
    int schemaVersion, String tenantId,
    String documentId, String locale
) {}
~~~

For an in-process cache, a record provides stable equality/hashCode at runtime. For Redis or a distributed cache, the adapter must serialize keys in an explicit namespaced and versioned format, such as `doc-summary:v2:{tenant}:{document}:{locale}`; encode or hash components so delimiters inside IDs cannot cause ambiguity. Never use an object's default `toString()` as a durable key format.

**Missing a dimension in the key is a correctness or security bug.** If results depend on role/permission scope, cache non-personalized data and check permissions separately; or include an appropriate permission fingerprint/version. Never use a plain role name if two users share a role yet hold different grants.

## 4. Cache Decorator in the Adapter

The decorator implements the same application port and wraps the real reader. Example using Caffeine for a single-process cache:

~~~java
// adapter/cache/CachedDocumentSummaryReader.java
package example.adapter.cache;

import com.github.benmanes.caffeine.cache.Cache;
import example.application.*;
import java.util.Optional;

public final class CachedDocumentSummaryReader
        implements DocumentSummaryReader {
    private final DocumentSummaryReader source;
    private final Cache<DocumentSummaryKey,
                       Optional<DocumentSummary>> cache;

    public CachedDocumentSummaryReader(
            DocumentSummaryReader source,
            Cache<DocumentSummaryKey, Optional<DocumentSummary>> cache
    ) {
        this.source = source;
        this.cache = cache;
    }

    @Override
    public Optional<DocumentSummary> find(DocumentSummaryQuery query) {
        var key = new DocumentSummaryKey(
            2, query.tenantId(), query.documentId(), query.locale()
        );
        return cache.get(key, ignored -> source.find(query));
    }
}
~~~

Caffeine's `cache.get(key, loader)` coordinates loading the same key within a single cache instance, reducing local cache stampedes. It does not guarantee a single read across multiple processes. `Optional.empty()` is also cached, so give negative results a short TTL and consider newly created resources immediately following a "not found" response.

The composition root chooses whether to use the decorator or the direct reader:

~~~java
@Bean
DocumentSummaryReader documentSummaryReader(
        SqlDocumentSummaryReader sql,
        Cache<DocumentSummaryKey, Optional<DocumentSummary>> cache
) {
    return new CachedDocumentSummaryReader(sql, cache);
}
~~~

This is a configuration fragment at bootstrap. If caching needs to be turned off for testing or incident mitigation, the composition root can register the direct reader without touching the use case.

A cache with explicit size bounds and TTL:

~~~java
@Bean
Cache<DocumentSummaryKey, Optional<DocumentSummary>> summaryCache() {
    return Caffeine.newBuilder()
        .maximumSize(50_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .recordStats()
        .build();
}
~~~

This configuration uses a fixed 30-second TTL. If negative results need a shorter TTL, use a separate cache for misses or Caffeine's `Expiry` to set per-value expiration; do not assume every entry in a cache requires the same freshness.

## 5. Choosing TTL by Freshness and Cost

TTL (time to live) is how long an entry is permitted to exist before expiring. Do not pick one universal number for all data.

| Data type | Illustrative starting TTL | Reason |
| --- | --- | --- |
| Rarely changing catalog | 5–30 minutes | Short staleness is acceptable |
| Frequently updated document summaries | 15–60 seconds | Reduces load while freshness remains important |
| Not-found results | 2–10 seconds | Avoids holding negative results long when resources are newly created |
| Access permissions/grants | Very short or uncached | Revocations must take effect quickly |
| Balances, payment status | Do not cache arbitrarily | Stale data can cause wrong financial decisions |

These ranges are only starting points; measure hit rate, latency, invalidation lag, and business requirements before finalizing.

Short TTLs shrink the stale window but increase origin reads. Long TTLs lower load but raise stale-data risk. **Jitter** can be added to keep batches of entries from expiring simultaneously:

~~~java
Duration ttlWithJitter(Duration base, RandomGenerator random) {
    double factor = 0.8 + random.nextDouble() * 0.4; // 0.8–1.2
    return Duration.ofMillis((long) (base.toMillis() * factor));
}
~~~

Jitter does not replace invalidation. It only spreads out expiration times. You also need cache size bounds and an eviction policy; TTL alone does not prevent memory growth if entries are never re-accessed or the cache lacks a capacity bound.

With simple Caffeine `expireAfterWrite`, every entry shares the same TTL. Per-entry jitter requires `Expiry` or a cache abstraction supporting dynamic expiration; calling a random helper while keeping fixed `expireAfterWrite` will not produce per-entry jitter.

## 6. Invalidation After Source Data Commits

A typical cache-aside flow:

1. Read: cache hit returns the result; cache miss reads the database and populates the cache.
2. Write: commit the database first.
3. After commit, the invalidation adapter deletes the related cache variants.

Do not delete cache entries before the transaction commits: if the transaction rolls back, the cache is cleared unnecessarily; worse, a concurrent request can read the pre-commit state from the database and repopulate the cache while the transaction is uncommitted.

For important data, write a domain event/outbox entry in the same transaction:

~~~java
// Pure domain event, emitted after the document changes revision.
public record DocumentUpdated(
    String tenantId, String documentId, long revision
) {}
~~~

An outbox relay turns the event into a message; the cache invalidation consumer deletes the document's keys. Thus, if the process crashes after commit, the outbox still retains the invalidation request for a worker to retry.

~~~java
// adapter/cache/DocumentCacheInvalidator.java
package example.adapter.cache;

import com.github.benmanes.caffeine.cache.Cache;

public final class DocumentCacheInvalidator {
    private final Cache<DocumentSummaryKey, ?> cache;

    public DocumentCacheInvalidator(Cache<DocumentSummaryKey, ?> cache) {
        this.cache = cache;
    }

    public void invalidateDocument(String tenantId, String documentId) {
        cache.asMap().keySet().removeIf(key ->
            key.tenantId().equals(tenantId)
                && key.documentId().equals(documentId)
        );
    }
}
~~~

If invalidation messages can be redelivered, key deletion must be idempotent. When multiple locales or schema versions exist, the invalidator must remove **all variants** of the resource, not just a single default key.

With local caches across multiple application instances, a load-balanced message consumer group may clear the cache of only **one** instance. Invalidation must be broadcast to every instance (pub/sub or a per-node consumer group), or use a shared distributed cache. Otherwise, remaining nodes retain stale entries until their TTL expires.

### Invalidation Can Race with Cache Fill

A common race:

1. Request A misses the cache and reads revision 4 from the database.
2. Request B updates to revision 5, commits, and deletes the cache entry.
3. Request A finishes slowly and writes revision 4 into the cache after the deletion.

TTL only limits how long the old value lingers; it does not prevent this race. For data requiring stricter freshness, use a version/generation fence: a cache fill writes only if the current generation still matches the generation when the read started; or include the revision in the key and read the current revision from the canonical source. For data accepting eventual consistency, state the stale window explicitly in the contract.

## 7. Do Not Mis-Cache Permissions or User-Scoped Data

Cache keys must reflect data scope. For instance, `documentId` may be globally unique, yet that does not prove the caller is authorized to read it. Safe flow:

1. Authenticate the actor in the inbound adapter.
2. The use case verifies tenant and resource permissions.
3. Once permitted, read the data via the query port/cache decorator.

If a summary contains fields visible only to a specific group of users, caching a shared result can leak data across groups. Separate shared data from personalized fields, or key by a verified permission scope. Never cache allow/deny decisions without a clear revocation strategy and permission versioning.

## 8. Testing Cache Keys, TTL, and Invalidation

### Decorator Unit Tests

~~~java
package example.adapter.cache;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import example.application.DocumentSummary;
import example.application.DocumentSummaryQuery;
import example.application.DocumentSummaryReader;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class CachedDocumentSummaryReaderTest {
    static final class CountingDocumentSummaryReader
            implements DocumentSummaryReader {
        private int calls;

        @Override
        public Optional<DocumentSummary> find(DocumentSummaryQuery query) {
            calls++;
            return Optional.of(new DocumentSummary(
                query.documentId(), "Title", 1L
            ));
        }

        int calls() { return calls; }
    }

@Test
void sameQueryUsesCachedValue() {
    var source = new CountingDocumentSummaryReader();
    Cache<DocumentSummaryKey, Optional<DocumentSummary>> cache =
        Caffeine.newBuilder()
        .maximumSize(100)
        .build();
    var reader = new CachedDocumentSummaryReader(source, cache);
    var query = new DocumentSummaryQuery("t-1", "d-1", "vi");

    reader.find(query);
    reader.find(query);

    assertEquals(1, source.calls());
}

@Test
void differentTenantDoesNotShareCacheEntry() {
    var source = new CountingDocumentSummaryReader();
    Cache<DocumentSummaryKey, Optional<DocumentSummary>> cache =
        Caffeine.newBuilder().maximumSize(100).build();
    var reader = new CachedDocumentSummaryReader(source, cache);

    reader.find(new DocumentSummaryQuery("t-1", "d-1", "vi"));
    reader.find(new DocumentSummaryQuery("t-2", "d-1", "vi"));

    assertEquals(2, source.calls());
}

@Test
void invalidationForcesReload() {
    var source = new CountingDocumentSummaryReader();
    Cache<DocumentSummaryKey, Optional<DocumentSummary>> cache =
        Caffeine.newBuilder().maximumSize(100).build();
    var reader = new CachedDocumentSummaryReader(source, cache);
    var query = new DocumentSummaryQuery("t-1", "d-1", "vi");

    reader.find(query);
    cache.invalidate(new DocumentSummaryKey(2, "t-1", "d-1", "vi"));
    reader.find(query);

    assertEquals(2, source.calls());
}

@Test
void documentInvalidationRemovesAllLocalesButKeepsOtherTenant() {
    var source = new CountingDocumentSummaryReader();
    Cache<DocumentSummaryKey, Optional<DocumentSummary>> cache =
        Caffeine.newBuilder().maximumSize(100).build();
    var reader = new CachedDocumentSummaryReader(source, cache);
    reader.find(new DocumentSummaryQuery("t-1", "d-1", "vi"));
    reader.find(new DocumentSummaryQuery("t-1", "d-1", "en"));
    reader.find(new DocumentSummaryQuery("t-2", "d-1", "vi"));

    new DocumentCacheInvalidator(cache).invalidateDocument("t-1", "d-1");
    reader.find(new DocumentSummaryQuery("t-1", "d-1", "vi"));
    reader.find(new DocumentSummaryQuery("t-1", "d-1", "en"));
    reader.find(new DocumentSummaryQuery("t-2", "d-1", "vi"));

    assertEquals(5, source.calls());
}
}
~~~

### Invalidation and Operational Tests

| Test case | What to prove |
| --- | --- |
| TTL expiration | Subsequent read calls the source again |
| Negative cache | Empty result expires quickly and does not hide a new resource |
| DocumentUpdated | All locale/version keys for the right tenant/document are deleted |
| Other tenant | Invalidation does not remove the wrong entry or return wrong data |
| Redelivered invalidation message | Repeated processing is safe |
| DB rollback | No invalidation/event is emitted for uncommitted changes |
| Process crash after commit | Outbox is still relayed so invalidation eventually occurs |
| Cache unavailable | Falls back to source or errors per policy; never returns wrong-scope data |
| Cache fill race | Old revision value does not overwrite newer generation if freshness requires it |

With Redis/distributed caches, integration tests are needed for serialization, namespacing, real TTL, and multi-instance invalidation. Caffeine unit tests do not prove a Redis cluster or message broker works properly.

## 9. Design Checklist

- [ ] Caching delivers measurable benefit and the data has a clear freshness policy.
- [ ] Key contains tenant, resource, locale/filter/projection, and schema version when needed.
- [ ] No secrets or personal data placed directly in keys/logs.
- [ ] Appropriate TTL; short negative cache; capacity bound and jitter when needed.
- [ ] Use case does not depend on caching libraries.
- [ ] Data writes commit before invalidating.
- [ ] Outbox protects critical invalidations from loss on process crash.
- [ ] Handling exists for multiple key variants and cache-fill/invalidation races.
- [ ] Cache is never used in place of authorization or the canonical data source.
- [ ] Metrics cover hit/miss, eviction, stale age, invalidation lag, and fallback rate.

## Key Takeaways

**The application defines what data to read; the adapter decides cache keys, TTL, eviction, and invalidation.** Cache keys must distinguish every dimension affecting the result, especially tenant and permission scope. TTL sets the tolerable stale window; post-commit invalidation refreshes promptly, while an outbox makes invalidation requests durable.

A cache can always miss or be lost. The use case must function correctly with caching disabled; tests must prove key isolation, expiration, invalidation, and behavior when the cache or source encounters errors.
