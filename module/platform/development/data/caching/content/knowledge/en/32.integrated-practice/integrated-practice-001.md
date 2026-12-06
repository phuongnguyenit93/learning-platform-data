# Building a Bounded Cache for a Reference Catalog

## Practice Objectives

This lab builds a bounded cache for a **reference catalog** — data that is read frequently, changes infrequently, has a relatively stable structure, and is reused across many requests. Examples include lists of countries, provinces/cities, product categories, shipping methods, currencies, or business status codes.

The goal of the **DATA_CACHING** module is to reduce latency and data source load while controlling correctness, freshness, and capacity. Therefore, this lab does not just create a `Map` to hold data. We will design **proper keys, contractual TTLs, memory limits, eviction, controlled cache misses, invalidation, and operational observability**, then combine Caffeine, Redis, and Spring Cache in the appropriate places.

After this lesson, you will be able to:

- Determine which data is suitable for a reference cache and which is not.
- Write canonical cache keys by locale and catalog generation/version.
- Bound Caffeine using `maximumSize` or `maximumWeight` and explain the trade-offs.
- Choose TTLs based on freshness SLAs, add jitter, and enforce hard deadlines across multiple tiers.
- Combine Caffeine L1 with Redis L2 without resetting data age.
- Coalesce concurrent cache misses for the same key and protect the source with timeouts/bulkheads.
- Invalidate via post-commit events, handle duplicate/out-of-order events, and guard against stale loaders.
- Design fallbacks when Redis or the data source fails.
- Test hit/miss, capacity, expiry, concurrency, invalidation, and failure paths.
- Measure valid HITs, source loads, memory, eviction, p95/p99, and invalidation lag.

## 1. Problem Statement and Scope

An e-commerce application exposes the endpoint:

```http
GET /api/reference/catalog?locale=vi-VN
```

The endpoint returns a reference catalog list so clients can render forms and filters. Each request may read several hundred items. Data is updated through an admin portal; after an admin makes changes, the application must display the new version within an agreed timeframe.

Current state without a cache:

- Every request reads the same table or calls the same reference service.
- Most requests receive the same payload.
- The source database/service consumes CPU, connections, and network bandwidth for rarely changing data.
- p95 increases as traffic grows, even though the data does not need to be queried every time.

### 1.1. Assumed Business Requirements

The figures below are **practice assumptions**, not mandatory production configurations:

| Requirement | Assumed Value |
| --- | --- |
| Catalog | 5,000–20,000 entries per locale |
| Locales | vi-VN, en-US, ja-JP |
| Read traffic | 2,000 requests/s at peak |
| Write traffic | a few updates per hour |
| Freshness | updates normally visible within at most 60 seconds |
| L1 | Caffeine in each JVM |
| L2 | Redis shared across pods |
| L1 TTL | up to 5 minutes |
| L2 TTL | up to 30 minutes, still bounded by source deadline |
| Local capacity | approximately 32 MiB payload-weight per pod |
| L2 capacity | dedicated quota for the reference cache |
| Availability | may serve bounded stale data if the source temporarily fails |
| Security | public catalog; if a tenant-specific catalog exists, include the verified tenant in the key |

**Key point:** The 60-second freshness SLA is a hard business constraint. A 5-minute L1 TTL must not allow a snapshot to exceed the 60-second hard deadline. Backend TTL is only one of the bounds.

### 1.2. Out of Scope for This Cache

Do not mix the following into the reference catalog cache:

- Checkout prices that must be confirmed at transaction time.
- Inventory/reservations that change per transaction.
- Authorization/permission decisions requiring immediate revocation.
- Per-user personalized data if the key does not fully capture visibility.
- Ad-hoc query results with very high cardinality and virtually no reuse.

Separate caches may exist for those groups, but they require different freshness, key, and consistency contracts.

## 2. Data Contract Before Writing Code

Define the cache entry:

```text
Logical data:
  Catalog(locale, entries)

Identity:
  locale + catalogGeneration

Value metadata:
  schemaVersion
  sourceVersion
  generatedAt
  validUntil
  immutable payload

Freshness:
  hard validUntil <= source/business deadline

Capacity:
  L1 maximumWeight
  L2 TTL + Redis maxmemory/quota

Invalidation:
  CatalogChanged(locale, generation)

Failure:
  cache error != cache miss
  source error != NOT_FOUND
```

### 2.1. Locale Is Part of the Identity

A single `catalog` key cannot be used for all locales if the payload varies by language. The key must normalize the locale, for example `vi-VN`, `en-US`. Normalization must follow the API contract; do not blindly lowercase the entire string if BCP 47 semantics or the source ID requires preserving canonical casing.

### 2.2. Generation Is the Catalog Version

Each time an admin publishes a new catalog, the authoritative source increments `generation`. Including generation in the cache key prevents new requests from reading old entries:

```text
reference:catalog:k1:vi-VN:g104
reference:catalog:k1:vi-VN:g105
```

The generation 104 entry may remain physically in Redis until its TTL expires, but requests aware of generation 105 will not access it. Bounded TTLs are needed to clean up old entries; never advance generation from client input.

### 2.3. Public Catalog vs. Tenant-Specific Catalog

If the catalog is truly identical for all tenants, the key may contain only locale + generation. If a tenant has custom entries, the verified tenant must be part of the identity:

```text
reference:catalog:k1:tenant:t1:vi-VN:g105
```

The tenant must come from verified authorization/context. Never trust a raw client-supplied `X-Tenant-Id` header as proof of access.

## 3. End-to-End Architecture

```mermaid
flowchart TD
    A[HTTP request] --> B[Validate locale and access scope]
    B --> C[Read authoritative catalog generation]
    C --> D{Caffeine L1 hit and valid?}
    D -->|Yes| E[Return immutable catalog]
    D -->|No| F{Redis L2 hit and valid?}
    F -->|Yes| G[Promote with remaining hard TTL]
    G --> E
    F -->|No| H[Single-flight source load]
    H --> I[Validate schema, generation, validUntil]
    I --> J[Publish to Redis with bounded TTL]
    J --> K[Populate Caffeine with bounded TTL]
    K --> E
    I -->|Source/cache failure| L[Bounded stale fallback or controlled error]
    L --> E
    M[Admin commits catalog update] --> N[Transactional outbox event]
    N --> O[Advance generation / invalidate affected L1]
    O --> C
```

### 3.1. Read Flow

1. Validate the request and locale.
2. Determine the current generation from a trusted version source/registry.
3. Construct an immutable key from locale + generation (+ tenant if required).
4. Look up Caffeine L1.
5. On L1 miss, look up Redis L2.
6. On L2 hit, validate schema, identity, sourceVersion, and hard deadline.
7. Promote to L1 with **remaining TTL**, never granting a full fresh TTL.
8. If both miss, only one loader per key calls the source within each cache instance; limit source load.
9. Validate the snapshot before publishing.
10. Write L2/L1 with TTLs not exceeding the deadline; return the immutable result.

### 3.2. Update Flow

1. Admin writes changes to the database within a transaction.
2. The transaction increments generation and writes an outbox event in the same transaction.
3. After commit, the event consumer updates the generation registry/invalidates local L1.
4. Subsequent requests use the new generation.
5. Consumers process events idempotently and never downgrade generation if events arrive out of order.
6. TTL on old generations serves as final cleanup if a pod misses invalidation.

**Plain Redis Pub/Sub is not a durable event log.** If missing an event can violate the freshness SLA, you need an outbox/durable broker/reconciliation or an authoritative generation check.
## 4. Key and Value Design

### 4.1. Typed Key

```java
public record ReferenceCatalogKey(
        String tenantId,
        String locale,
        long generation) {

    public ReferenceCatalogKey {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId");
        }
        if (locale == null || locale.isBlank()) {
            throw new IllegalArgumentException("locale");
        }
        if (generation < 0) {
            throw new IllegalArgumentException("generation");
        }
    }
}
```

If the catalog is system-wide public, a well-defined sentinel scope can be used instead of a tenant; do not let clients choose the sentinel. An immutable record works well as a Caffeine key; nested lists/maps inside the value also require defensive copying.

### 4.2. Canonical Locale

```java
import java.util.Locale;
import java.util.Set;

public final class LocalePolicy {
    private static final Set<String> SUPPORTED =
            Set.of("vi-VN", "en-US", "ja-JP");

    public String canonicalize(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("locale required");
        }

        Locale parsed = Locale.forLanguageTag(raw.trim());
        String canonical = parsed.toLanguageTag();

        if (!SUPPORTED.contains(canonical)) {
            throw new IllegalArgumentException("unsupported locale");
        }
        return canonical;
    }
}
```

The example supports only the three locales in the problem statement. A real system must explicitly define a fallback locale (if any), rather than silently turning an unknown locale into `vi-VN`, as that could return the wrong representation.

### 4.3. Immutable Catalog Value

```java
import java.util.List;

public record ReferenceItem(
        String code,
        String label,
        int displayOrder,
        boolean active) {}

public record ReferenceCatalog(
        int schemaVersion,
        String tenantId,
        String locale,
        long generation,
        long generatedAtEpochMillis,
        long validUntilEpochMillis,
        List<ReferenceItem> items) {

    public ReferenceCatalog {
        items = List.copyOf(items);
    }

    public long estimatedBytes() {
        long total = 256;
        for (ReferenceItem item : items) {
            total += 96L
                    + 2L * item.code().length()
                    + 2L * item.label().length();
        }
        return total;
    }
}
```

`estimatedBytes()` is an **estimated payload weight**, not exact JVM heap bytes. Object headers, references, map/list backing arrays, alignment, and shared strings add overhead. The system needs calibration via heap profiling and a safety factor.

### 4.4. Do Not Put Mutable Objects in the Cache

If a caller can modify a list after receiving it, subsequent requests could see altered data without a source update. Use `List.copyOf`, immutable maps/DTOs, and never return ORM entities still attached to a persistence context. The cache should hold an **immutable read model**, not live mutable domain entities.

## 5. Capacity Design: Explicit Limits at Each Tier

A cache "with TTL" can still consume huge amounts of memory if key cardinality is high and traffic creates many keys before they expire. Capacity limits independent of TTL are required.

### 5.1. L1 Caffeine per Pod

Caffeine supports:

- `maximumSize`: limits the number of entries.
- `maximumWeight` + `weigher`: limits total estimated weight.
- Write/access expiration or per-entry expiry.
- Workload-appropriate admission/eviction policies.
- Statistics and removal listeners.

When catalog payload sizes vary across locales/tenants, `maximumWeight` is usually easier to express as a budget than `maximumSize`.

### 5.2. L2 Redis

Redis needs limits on:

- Per-key TTL.
- `maxmemory`/quota and eviction policy.
- Number of coexisting namespaces/generations.
- Max payload size and key cardinality.
- ACLs/credentials and network budget.
- Capacity for replicas, persistence buffers, and fragmentation.

If Redis is shared with sessions, rate limits, or control state, do not arbitrarily change `maxmemory-policy` for the entire instance. A cache-only workload may fit a dedicated Redis instance/cluster with a reviewed eviction policy; logical DB numbers do not provide memory isolation.

### 5.3. Example Sizing

Suppose each pod holds:

```text
20,000 catalog variants (locales + tenants + generations)
Average estimated payload = 1.2 KiB
Payload estimate = 20,000 × 1.2 KiB ≈ 23.4 MiB
Budget for cache weight = 32 MiB
```

This is only a payload estimate. Setting a 32 MiB budget does not mean heap grows by only 32 MiB. You must:

- Measure actual retained heap size.
- Leave headroom for object overhead and concurrent loads.
- Bound the actual number of tenants/locales/generations.
- Check how scaling pod count multiplies L1 memory.
- Load test with the largest payloads, not just the average.

### 5.4. Per-Entry Limits

An unusually large 20 MiB catalog can occupy most of L1. Set a `maxEntryWeight` and reject/skip caching oversized entries. You can still return the response from the source if the payload is valid without retaining it in cache, or paginate/shard the catalog.

## 6. Caffeine L1: Bounded Cache Configuration

Example using `maximumWeight`, weigher, expire-after-write, and statistics:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

public final class LocalReferenceCache {
    private final Cache<ReferenceCatalogKey, ReferenceCatalog> cache;

    public LocalReferenceCache() {
        this.cache = Caffeine
                .<ReferenceCatalogKey, ReferenceCatalog>newBuilder()
                .maximumWeight(32L * 1024 * 1024)
                .weigher((key, value) ->
                        (int) Math.min(
                                Integer.MAX_VALUE,
                                Math.max(1, value.estimatedBytes())))
                .expireAfterWrite(Duration.ofMinutes(5))
                .recordStats()
                .build();
    }

    public ReferenceCatalog getIfPresent(ReferenceCatalogKey key) {
        return cache.getIfPresent(key);
    }

    public void put(
            ReferenceCatalogKey key,
            ReferenceCatalog value) {
        cache.put(key, value);
    }

    public void invalidate(ReferenceCatalogKey key) {
        cache.invalidate(key);
    }

    public void invalidateAll() {
        cache.invalidateAll();
    }

    public long estimatedEntryCount() {
        return cache.estimatedSize();
    }

    public long evictionCount() {
        return cache.stats().evictionCount();
    }
}
```

### 6.1. Why Not Use `maximumSize` for Every Cache?

If all catalogs are roughly the same size, `maximumSize` is simple and easy to understand. If tenant A has 100 items while tenant B has 20,000 items, entries do not have equal cost. `maximumWeight` helps enforce a budget based on estimated payload.

### 6.2. The Weigher Must Be Cheap and Deterministic

- Do not call Redis/database inside the weigher.
- Do not serialize the entire payload on every weigh if an estimate can be computed once.
- Do not return negative/zero weights when the provider disallows them.
- Do not mutate the value after caching.
- Update the policy if weight calculation changes; capacity metrics may change semantics.

### 6.3. The 5-Minute TTL in the Example Is Only an L1 Upper Bound

Suppose the source `validUntil` has 20 seconds left; then L1 may keep it for at most 20 seconds, not 5 minutes. Promotion and per-entry deadlines are wired in the later sections.
## 7. L1 Read Path and Single-Flight Loader

A cache miss should not trigger one source request per caller when concurrent requests ask for the same key. Caffeine supports `Cache.get(key, mappingFunction)` to coalesce loading for the same key within a single cache instance according to the provider's semantics.

### 7.1. Repository and Generation Provider

```java
public interface ReferenceCatalogRepository {
    ReferenceCatalog load(
            String tenantId, String locale, long generation);
}

public interface CatalogGenerationProvider {
    long currentGeneration(String tenantId, String locale);
}
```

`CatalogGenerationProvider` must obtain the generation from an authoritative source (or a local snapshot updated via durable events/reconciliation). Never use a generation sent via query parameters/client input. If local generation can miss events indefinitely, generation keys alone are not sufficient to guarantee freshness.

### 7.2. Checking Generation Before and After Cache Lookup

```java
import java.time.Clock;

public final class ReferenceCatalogReader {
    private final LocalReferenceCache local;
    private final CatalogGenerationProvider generations;
    private final ReferenceCatalogRepository repository;
    private final Clock clock;

    public ReferenceCatalogReader(
            LocalReferenceCache local,
            CatalogGenerationProvider generations,
            ReferenceCatalogRepository repository,
            Clock clock) {
        this.local = local;
        this.generations = generations;
        this.repository = repository;
        this.clock = clock;
    }

    public ReferenceCatalog get(
            String verifiedTenant, String canonicalLocale) {
        for (int attempt = 0; attempt < 2; attempt++) {
            long generation = generations.currentGeneration(
                    verifiedTenant, canonicalLocale);

            ReferenceCatalogKey key = new ReferenceCatalogKey(
                    verifiedTenant, canonicalLocale, generation);

            ReferenceCatalog value = local.getOrLoad(
                    key,
                    k -> repository.load(
                            k.tenantId(), k.locale(), k.generation()));

            boolean sameGeneration =
                    generations.currentGeneration(
                            verifiedTenant, canonicalLocale) == generation;

            boolean valid =
                    value.generation() == generation
                    && clock.millis() < value.validUntilEpochMillis();

            if (sameGeneration && valid) {
                return value;
            }

            local.invalidate(key);
        }

        throw new IllegalStateException(
                "Catalog changed during read; retry request");
    }
}
```

This is an illustrative flow; `LocalReferenceCache.getOrLoad` wraps Caffeine's `cache.get`. Retries are bounded to avoid infinite loops when the catalog changes continuously. The source loader must return the exact requested generation or fail; never fetch an arbitrary newer/older snapshot and stamp it with the requested generation.

### 7.3. Caffeine Wrapper with Loader

This is the **complete version replacing the illustrative wrapper class in Section 6**, since the reader also needs the `getOrLoad` method. When assembling into a project, keep only one `LocalReferenceCache` definition; you can merge the statistics/invalidate methods from the earlier example into this class. Do not declare two classes with the same name in one package.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.function.Function;

public final class LocalReferenceCache {
    private final Cache<ReferenceCatalogKey, ReferenceCatalog> cache =
            Caffeine.<ReferenceCatalogKey, ReferenceCatalog>newBuilder()
                    .maximumWeight(32L * 1024 * 1024)
                    .weigher((key, value) ->
                            (int) Math.min(
                                    Integer.MAX_VALUE,
                                    Math.max(1, value.estimatedBytes())))
                    .expireAfterWrite(Duration.ofMinutes(5))
                    .recordStats()
                    .build();

    public ReferenceCatalog getOrLoad(
            ReferenceCatalogKey key,
            Function<ReferenceCatalogKey, ReferenceCatalog> loader) {
        return cache.get(key, loader);
    }

    public ReferenceCatalog getIfPresent(ReferenceCatalogKey key) {
        return cache.getIfPresent(key);
    }

    public void invalidate(ReferenceCatalogKey key) {
        cache.invalidate(key);
    }
}
```

To keep the example readable, the wrapper uses `expireAfterWrite(5m)` as a **memory retention upper bound**. The reader still checks `validUntil` and generation before returning; if the hard deadline is shorter than 5 minutes, the entry is rejected/invalidated upon read. Production systems can use per-entry `Expiry` to reclaim memory closer to the hard deadline.

### 7.4. Do Not Perform Slow Network Work in Weigher or Expiry Callbacks

Caffeine loaders are allowed to call the source per the loader contract, though with timeouts/bulkheads. Weigher and expiry callbacks must be lightweight and deterministic; never call Redis or a database inside them.

## 8. Redis L2: Versioned Serialization and Bounded TTL

L2 lets pods share snapshots, reducing database calls when L1 is cold. The Redis value needs schema version, locale/tenant/generation, source version, and hard deadline so readers can validate it.

### 8.1. Redis Key

```text
reference:catalog:k1:public:vi-VN:g105
reference:catalog:k1:tenant:t1:vi-VN:g105
```

Include an environment/service prefix if Redis is shared. Do not use raw URLs or serialized Java objects as keys. If key components can contain delimiter characters freely, use canonical length-prefixed encoding or a digest after canonicalization.

### 8.2. Codec and Store Interface

```java
import java.time.Duration;
import java.util.Optional;

public interface ReferenceCatalogCodec {
    String encode(ReferenceCatalog value);
    ReferenceCatalog decode(String raw);
}

public interface ReferenceCatalogStore {
    Optional<ReferenceCatalog> get(ReferenceCatalogKey key);
    void put(
            ReferenceCatalogKey key,
            ReferenceCatalog value,
            Duration ttl);
    void invalidate(ReferenceCatalogKey key);
}
```

Critical contract: `Optional.empty()` represents only **key does not exist**. Timeouts, connection errors, and decode failures must be reported as errors/typed outcomes, not converted into empty and causing unbounded source calls.

### 8.3. Redis Implementation Skeleton

```java
import java.time.Clock;
import java.time.Duration;
import java.util.Optional;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisReferenceCatalogStore
        implements ReferenceCatalogStore {

    private final StringRedisTemplate redis;
    private final ReferenceCatalogCodec codec;
    private final Clock clock;

    public RedisReferenceCatalogStore(
            StringRedisTemplate redis,
            ReferenceCatalogCodec codec,
            Clock clock) {
        this.redis = redis;
        this.codec = codec;
        this.clock = clock;
    }

    @Override
    public Optional<ReferenceCatalog> get(
            ReferenceCatalogKey key) {
        String raw = redis.opsForValue().get(redisKey(key));
        if (raw == null) {
            return Optional.empty();
        }
        return Optional.of(codec.decode(raw));
    }

    @Override
    public void put(
            ReferenceCatalogKey key,
            ReferenceCatalog value,
            Duration policyTtl) {

        if (value.generation() != key.generation()
                || !value.locale().equals(key.locale())
                || !value.tenantId().equals(key.tenantId())) {
            throw new IllegalArgumentException("catalog identity mismatch");
        }

        long remaining =
                value.validUntilEpochMillis() - clock.millis();
        long ttlMillis = Math.min(
                policyTtl.toMillis(), remaining);

        if (ttlMillis <= 0) {
            return;
        }

        redis.opsForValue().set(
                redisKey(key),
                codec.encode(value),
                Duration.ofMillis(ttlMillis));
    }

    @Override
    public void invalidate(ReferenceCatalogKey key) {
        redis.delete(redisKey(key));
    }

    private String redisKey(ReferenceCatalogKey key) {
        String scope = key.tenantId().equals("public")
                ? "public"
                : "tenant:" + key.tenantId();

        return "reference:catalog:k1:"
                + scope + ":"
                + key.locale() + ":g" + key.generation();
    }
}
```

**This is an adapter skeleton**; you must add input validation for tenant/locale to avoid delimiter collisions, a safe JSON codec, and metrics distinguishing MISS/ERROR/DECODE_REJECT. `tenantId="public"` is only an illustrative convention; production should use an explicit type/scope so it cannot collide with a valid tenant ID.

### 8.4. Hard Deadline Wins Over Configured TTL

`policyTtl` is only the cache layer's maximum duration. If a snapshot has 7 seconds remaining until `validUntil`, Redis may hold it for at most 7 seconds. If the snapshot has already expired, do not SET it and do not return it as a valid HIT.
## 9. L1/L2 Orchestration: Preserving Remaining TTL on Promotion

L2 HIT flow:

1. Redis GET value.
2. Decode and verify schemaVersion/tenant/locale/generation.
3. Verify `now < validUntil`.
4. Compute `remaining = validUntil - now`.
5. Populate L1 only if remaining is positive.
6. Set L1 expiry to `min(L1 policy max, remaining)` or have the reader check the hard deadline on every HIT.
7. If invalid, do not promote; handle reload/invalidation per policy.

### 9.1. TTL Amplification Example

```text
Source snapshot validUntil = 12:01:00
Redis GET                 = 12:00:55
L1 configured TTL         = 5 minutes

Wrong: L1 lives until 12:05:55
Correct: L1 hard lifetime <= 5 seconds
```

Redis backend TTL may be shorter than the hard deadline due to capacity policy. Using PTTL as the business deadline is not mandatory, but L1 must never exceed the hard `validUntil` and must not ignore invalidations/revocations.

### 9.2. Promotion Pseudocode

```java
long remainingMillis =
        value.validUntilEpochMillis() - clock.millis();

if (remainingMillis <= 0) {
    return ReloadRequired.STALE;
}

Duration l1Ttl = min(
        configuredL1MaxTtl,
        Duration.ofMillis(remainingMillis));

local.putWithExpiry(key, value, l1Ttl);
```

`putWithExpiry` is a wrapper that must be implemented using per-entry expiry or an adapter supporting explicit TTLs. Do not assume all Spring Cache providers support per-entry TTLs through `@Cacheable`.

## 10. Integrating Spring Cache When Custom Orchestration Is Not Needed

For a simple cache, Spring Cache reduces boilerplate:

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class SpringReferenceCatalogReader {
    private final ReferenceCatalogRepository repository;

    public SpringReferenceCatalogReader(
            ReferenceCatalogRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "referenceCatalog",
        key = "#p0",
        unless = "#result == null"
    )
    public ReferenceCatalog load(ReferenceCatalogKey key) {
        return repository.load(
                key.tenantId(), key.locale(), key.generation());
    }
}
```

### 10.1. Limitations to Know

- `@Cacheable` has no portable TTL attribute across providers.
- TTL is configured in the Caffeine/Redis CacheManager or custom adapter.
- `sync=true` depends on the provider and is typically not a distributed lock across pods.
- Self-invocation in proxy mode can bypass the interceptor.
- Authorization must run in the use case before the cached method; a HIT can skip the method body.
- `unless` evaluates the result after the method executes; exceptions must not be turned into NOT_FOUND automatically.
- If you need per-entry hard deadlines, remaining TTL, typed cache errors, and generation fencing, explicit service/store orchestration is usually clearer than a single annotation.

### 10.2. Configuring Redis Per-Cache TTL

```java
RedisCacheConfiguration defaults =
        RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofMinutes(10))
                .disableCachingNullValues();

Map<String, RedisCacheConfiguration> perCache = Map.of(
        "referenceCatalog",
        defaults.entryTtl(Duration.ofMinutes(30))
);

RedisCacheManager manager =
        RedisCacheManager.builder(connectionFactory)
                .cacheDefaults(defaults)
                .withInitialCacheConfigurations(perCache)
                .build();
```

This is a Spring Data Redis configuration pattern; check the API version and the actual CacheManager selected by Spring. The 30-minute TTL here must still be bounded by hard deadline validation; changing configuration does not retroactively shorten the TTL of keys already written.

## 11. Negative Caching for Non-Existent Catalog Codes

A request looking up `countryCode=ZZZ` may return NOT_FOUND. Caching negative results avoids repeated queries for invalid IDs, but it must be short-lived and invalidated when an admin adds a new code.

```text
Found item:
  cache by catalog generation and data freshness policy

NOT_FOUND from source:
  short-TTL negative marker, proper scope

Source timeout / Redis error:
  ERROR, do not cache as NOT_FOUND
```

If the negative marker uses the same generation key, when an admin publishes a new generation, new requests automatically switch to the new namespace. Do not use a global negative marker if existence differs by tenant or visibility.

### 11.1. Never Cache Source Failures as Negative Results

If the repository times out and the service catches the exception and returns an empty list, `@Cacheable` might store a fake result. Distinguish:

- NOT_FOUND: the source returned a confirmed non-existence result.
- EMPTY: valid query with zero items.
- TIMEOUT: result unknown because the source did not respond.
- REDIS_ERROR: cache backend failure, not a key MISS.

### 11.2. Bounding Negative Key Cardinality

A client can send millions of random codes. Negative caching every code can inflate cardinality and memory usage. Validate format, rate-limit, use short negative TTLs, maximum capacity, and an admission policy; do not cache arbitrary invalid inputs.
## 12. Generation-Based and Post-Commit Event Invalidation

When an admin updates a catalog, the simple approach is deleting old cache keys. However, generation-based namespaces allow readers to switch to new data without needing to know where every old key still resides.

### 12.1. Event Contract

```json
{
  "eventType": "ReferenceCatalogChanged",
  "eventSchemaVersion": 1,
  "tenantId": "public",
  "locale": "vi-VN",
  "generation": 105,
  "committedAt": "2026-12-05T04:00:00Z"
}
```

The event must:

- Be written in the same transaction as the catalog update (transactional outbox).
- Clearly identify tenant/locale and generation.
- Carry a version so consumers can handle schema compatibility.
- Be idempotent on broker redelivery.
- Never downgrade generation when an older event arrives after a newer one.
- Have retry/DLQ/reconciliation if durable delivery is required.

### 12.2. Consumer Updating Generation via Max

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicLong;

public final class LocalCatalogGenerations {
    private final ConcurrentHashMap<String, AtomicLong> values =
            new ConcurrentHashMap<>();

    public long current(String scopeAndLocale) {
        AtomicLong value = values.get(scopeAndLocale);
        if (value == null) {
            throw new IllegalStateException("generation not initialized");
        }
        return value.get();
    }

    public void advance(String scopeAndLocale, long eventGeneration) {
        values.computeIfAbsent(
                scopeAndLocale, ignored -> new AtomicLong(eventGeneration))
              .accumulateAndGet(eventGeneration, Math::max);
    }
}
```

This is a local in-memory illustration. On pod restart, generation must be seeded from an authoritative registry; if a pod misses events, durable event replay or reconciliation is required. Never treat a local `ConcurrentHashMap` as the sole source of truth if the freshness SLA requires every pod to observe updates.

### 12.3. Invalidating Old L1 and L2 on Demand

With generation in the key, new requests do not look up old generations. You can proactively delete old keys to reduce memory, but you do not necessarily have to synchronously DEL every old key on the critical path. Old Caffeine L1 entries still need TTL/cleanup; event consumers can invalidate by tenant/locale prefix or generation index if the implementation supports doing so safely.

### 12.4. Invalidation Must Never Run Before Commit

If you invalidate before transaction commit, a new request may load uncommitted source state and re-cache the old value. Use after-commit events/outbox. Event consumers process idempotently and use monotonic generations to resist out-of-order delivery.

## 13. Failure Behavior: Redis/Source Errors Are Not Cache MISSes

Explicitly design all outcomes:

| Outcome | Meaning | Behavior |
| --- | --- | --- |
| L1 HIT valid | Snapshot is valid | Return value |
| L1 MISS | No local entry | Try L2 |
| L2 HIT valid | Valid snapshot | Promote with remaining TTL |
| L2 MISS | Key does not exist | Load source within budget |
| L2 ERROR | Redis timeout/connection | Bounded fallback or controlled error |
| STALE | Hard deadline/generation invalid | Reject; reload per policy |
| SOURCE ERROR | Origin timeout/failure | Bounded stale only if business allows |
| DECODE ERROR | Unsupported schema/codec | Reject, metric/alert, do not fake unbounded MISS |

### 13.1. Bounded Stale-If-Error

A public reference catalog may allow stale data within a grace window during a source outage, if the business accepts it. The value must include:

- Soft deadline to trigger refresh.
- Final hard deadline.
- Source version/generation.
- No security-sensitive fields.
- Metrics measuring stale-served responses.

After the hard deadline, return a controlled error or explicitly designed degraded response; never serve stale indefinitely just to keep the endpoint returning 200.

### 13.2. Fallback Must Not Amplify Source Load

If Redis is down, 2,000 requests/s must not hit the DB simultaneously. You need per-key single-flight, origin bulkhead/rate limiting, bounded queues, timeouts, and retry budgets. When the budget is exhausted, controlled degradation is better than crashing the authoritative source.
## 14. Preventing Cache Stampedes When Catalogs Expire

A per-locale catalog can be a hot key. When thousands of requests encounter a MISS simultaneously, they must not all call the repository at once.

### 14.1. Single-Flight Within a JVM

Caffeine's `Cache.get(key, loader)` coalesces loading for the same key within a cache instance. This reduces duplicate work on one pod; 10 pods can still load the same key concurrently if their L1 caches are cold at the same time.

### 14.2. Origin Bulkhead and Deadlines

- Limit concurrent source loads.
- Set timeouts shorter than the request deadline.
- Retry only transient errors and within a budget.
- Do not let waiters hold source permits while waiting on the leader.
- Use a bounded queue; return controlled overload when full.
- A distributed lease may be used for hot keys, but leases require owner tokens, expiry, and fencing so stale leaders cannot publish late.

### 14.3. TTL Jitter

If many tenants/locales are prewarmed together, add jitter that **only shortens** TTLs within the hard freshness budget:

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class CacheTtlJitter {
    public static Duration shorten(Duration base) {
        if (base == null || base.isZero() || base.isNegative()) {
            throw new IllegalArgumentException("base TTL");
        }
        long percent = ThreadLocalRandom.current().nextLong(85, 101);
        return Duration.ofMillis(base.toMillis() * percent / 100);
    }
}
```

With a 60-second base TTL, the illustrative range is 51–60 seconds. Production code must check overflow and sub-millisecond durations; jitter must never exceed `validUntil`. For a reference catalog, jitter spreads expirations across keys/tenants; it does not solve a single hot key.

### 14.4. Selective Refresh-Ahead

Hot catalogs can be refreshed in the background once past soft TTL, provided:

- Only one refresh per key.
- An origin budget and timeout exist.
- Old snapshots are kept in stale grace only if business policy permits.
- Hard deadlines are not altered.
- All tenants/locales are not refreshed every minute without reuse.
- Refresh errors do not delete a still-valid value if stale policy allows serving it.

## 15. Redis Capacity and Eviction Policy

TTL alone does not bound total memory if key cardinality grows faster than keys expire. Redis needs a `maxmemory` quota and an appropriate eviction policy.

### 15.1. Cache-Only Redis vs. Shared Redis

- For a dedicated cache Redis, policies such as `allkeys-lru`/`allkeys-lfu` may fit after benchmarking.
- For a Redis shared with sessions, rate limits, or control state, changing eviction policy can corrupt non-cache data.
- Redis logical databases do not provide memory isolation.
- If different quotas/guarantees are needed, consider a separate instance/cluster or service-level limits.

### 15.2. Cleaning Up Old Generations

Generation keys prevent accessing old entries but do not immediately delete them. Use finite TTLs; proactive cleanup should only:

- Target pre-designed namespaces/tenants/locales with an index or key pattern.
- Use rate limiting, small batches, and observability.
- Avoid `KEYS`/full Redis scans in production.
- Never use `FLUSHDB`/`FLUSHALL` on shared Redis.

### 15.3. Admission and Per-Entry Limits

Do not cache:

- Invalid/empty catalogs caused by source errors.
- Payloads exceeding max entry bytes.
- Unsupported locales/tenants.
- One-off queries without reuse.
- Hard-expired snapshots.

If the catalog grows too large, paginate or shard by domain instead of expanding Redis maxmemory indefinitely.

## 16. Stale Loader Race and Fencing

Generation-based keys reduce overwrites across versions, yet an old loader can still write into an old namespace or be used by a stale reader if a pod has not updated its generation yet.

```mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as Catalog source
    participant W as Admin writer
    participant C as Cache
    A->>DB: Read generation 104
    DB-->>A: Snapshot g104
    Note over A: Loader A is delayed
    W->>DB: Commit generation 105
    W->>C: Publish event / advance generation
    A->>C: Put g104
    Note over C: New requests must use g105
```

### 16.1. Invariant

Once a request has observed generation 105, it must not return generation 104 as the current catalog. Readers must obtain generation from a synchronized authority/registry rather than selecting keys from a stale local value.

### 16.2. Why Generation Keys Still Need TTLs

Old key g104 may remain in Redis after an update; TTL reclaims memory. New generation makes it unreachable for compliant readers, not physically gone. Monitor old-generation key counts/bytes and perform controlled cleanup.

### 16.3. Never Downgrade Generation on Out-of-Order Events

Consumer receives g105 and then g104: apply `max(current, eventGeneration)` only; never write current=104. If generation can reset after restore/replication, use a new epoch/namespace or authoritative version contract to avoid ABA.
## 17. Test Plan for the Reference Catalog Cache

A cache is only complete when **returned results**, **source load**, **capacity**, and **failure behavior** are all tested. Do not merely test that calling a method twice returns the same object.

### 17.1. Minimum Test Matrix

| Group | Scenario | Assertion |
| --- | --- | --- |
| Key | Different locale | Different key, no label mixing |
| Key | Generation incremented | Reader uses new namespace |
| Scope | Different tenant | Tenant-specific catalogs not shared |
| Immutability | Caller mutates list | Cached snapshot remains unmodified |
| L1 | Repeated same key | Source loaded once |
| L1 | Weight exceeds budget | Entries evicted, cache stays bounded |
| TTL | Hard deadline elapsed | Stale snapshot not served |
| L2 | Redis HIT | Promoted with remaining TTL |
| L2 | Redis ERROR | Not treated as MISS |
| Negative | NOT_FOUND then CREATE | New generation sees item |
| Invalidation | Duplicate/out-of-order event | Generation does not regress |
| Race | Loader g104 arrives late after g105 | New requests do not return g104 |
| Stampede | N callers for same key | One source load in local instance |
| Capacity | N one-off keys | Does not grow unbounded |
| Failure | Source timeout | No fake empty cached |
| Recovery | Source/Redis recover | Cache refills within budget |

### 17.2. Testing Locale and Generation Separation

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ReferenceCatalogKeyTest {
    @Test
    void localeAndGenerationArePartOfIdentity() {
        ReferenceCatalogKey vi =
                new ReferenceCatalogKey("public", "vi-VN", 10);
        ReferenceCatalogKey en =
                new ReferenceCatalogKey("public", "en-US", 10);
        ReferenceCatalogKey newer =
                new ReferenceCatalogKey("public", "vi-VN", 11);

        assertNotEquals(vi, en);
        assertNotEquals(vi, newer);
    }

    @Test
    void tenantSpecificCatalogsDoNotShareKeys() {
        ReferenceCatalogKey t1 =
                new ReferenceCatalogKey("t1", "vi-VN", 10);
        ReferenceCatalogKey t2 =
                new ReferenceCatalogKey("t2", "vi-VN", 10);

        assertNotEquals(t1, t2);
    }
}
```

If the catalog is public, use only the public scope per contract. Tenant isolation tests are still required for tenant-specific variants if the system supports them.

### 17.3. Fake Ticker for Expiration Tests

```java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class ReferenceCacheExpiryTest {
    @Test
    void entryExpiresAfterConfiguredWriteDuration() {
        AtomicLong nanos = new AtomicLong();

        Cache<String, String> cache = Caffeine.newBuilder()
                .ticker(nanos::get)
                .expireAfterWrite(Duration.ofSeconds(10))
                .build();

        cache.put("vi-VN", "catalog-v10");
        assertEquals("catalog-v10", cache.getIfPresent("vi-VN"));

        nanos.set(Duration.ofSeconds(11).toNanos());
        assertNull(cache.getIfPresent("vi-VN"));
    }
}
```

A fake ticker makes tests deterministic without waiting on `Thread.sleep`. Hard deadline tests must verify envelope `validUntil`, since provider TTL and business deadline are distinct conditions.

### 17.4. Capacity Tests Without Depending on Specific Key Eviction

With W-TinyLFU/admission policies, do not assert "key A is always evicted first." Instead:

- Insert enough entries so total weight exceeds maximum.
- Call `cleanUp()` when the test needs maintenance to run.
- Assert estimated weight/entry count stays within bounds per provider contract.
- Assert eviction/removal metrics increment.
- Assert frequently accessed hot entries behave appropriately for the workload, without assuming FIFO.

## 18. Testing Single-Flight and Generation Races

### 18.1. N Callers for the Same Key

```java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class SingleFlightTest {
    @Test
    void concurrentSameKeyLoadsOncePerCacheInstance()
            throws Exception {
        Cache<String, String> cache = Caffeine.newBuilder().build();
        AtomicInteger loads = new AtomicInteger();
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(8);

        try {
            Callable<String> task = () -> cache.get("vi-VN", key -> {
                loads.incrementAndGet();
                started.countDown();
                try {
                    if (!release.await(2, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("test timeout");
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(e);
                }
                return "catalog-v10";
            });

            Future<String> first = pool.submit(task);
            assertTrue(started.await(2, TimeUnit.SECONDS));

            Future<String>[] others = new Future[7];
            for (int i = 0; i < others.length; i++) {
                others[i] = pool.submit(task);
            }

            release.countDown();

            assertEquals("catalog-v10", first.get(2, TimeUnit.SECONDS));
            for (Future<String> future : others) {
                assertEquals("catalog-v10",
                        future.get(2, TimeUnit.SECONDS));
            }
            assertEquals(1, loads.get());
        } finally {
            release.countDown();
            pool.shutdownNow();
        }
    }
}
```

This test demonstrates coalescing **within a single Caffeine cache instance**. It does not prove distributed single-flight across multiple pods. In a production test suite, you can use `List<Future<String>>` instead of a generic array to avoid unchecked warnings.

### 18.2. Testing Generation Race

Force the sequence:

1. Reader A obtains generation 104 and starts loading.
2. Admin commits generation 105.
3. Generation provider advances to 105.
4. A finishes g104.
5. Reader A must detect the generation change and invalidate/retry or return a controlled retry.
6. New requests only use g105.

Do not merely assert that the event handler ran; assert that the **final response** is not g104.
## 19. Redis/Testcontainers Integration

A mocked Map does not verify Redis TTL, serializers, key prefixes, or timeouts. Use an isolated Redis instance in CI:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class ReferenceRedisFixtureTest {
    @Container
    static final GenericContainer<?> redis =
            new GenericContainer<>("redis:7-alpine")
                    .withExposedPorts(6379);

    @Test
    void redisContainerIsAvailable() {
        assertTrue(redis.getMappedPort(6379) > 0);
        // Wire the project's RedisConnectionFactory/client here.
        // SET two locale/generation keys with different TTLs.
        // Assert GET, PTTL, invalidation and codec behavior.
    }
}
```

This is a fixture skeleton; wire the project's actual Spring Data Redis/Lettuce/Jedis client to complete the assertions. Pin image and client versions; never use production Redis or sensitive data.

### 19.1. Assertions Against Real Redis

- Keys for vi-VN and en-US are distinct.
- Generation 104 and 105 do not overwrite each other.
- `PTTL` is within a reasonable range and non-negative when a key exists with expiry.
- `TTL=-1` is detected if policy mandates expiry.
- `DEL` of key g104 does not delete g105.
- Decoding an invalid schema is an error/reject, not NOT_FOUND.
- Redis timeouts are classified as ERROR and do not push source loads past budget.
- Values promoted to L1 do not exceed source `validUntil`.

## 20. Spring Integration Tests and Auth Boundaries

If the application uses Spring Cache, test through Spring-managed beans:

- `@EnableCaching`/auto-configuration is active.
- `@Cacheable` is actually intercepted via proxy.
- The selected CacheManager is Caffeine or Redis as expected.
- Two calls with the same key produce one source load.
- Two locales/generations produce separate entries.
- `@CacheEvict`/event invalidation targets the right key.
- `condition` and `unless` exhibit expected semantics.
- Self-invocation in standard proxy mode can bypass the interceptor.
- Authorization executes **before** the cached reader, so it still runs on cache HIT.

An auth boundary test should:

1. First request passes authorization and cache MISSes.
2. Second request still passes authorization and cache HITs.
3. Revoke permission.
4. Next request is DENIED even though the entry remains in L1/L2.

Public catalogs may not need principal-specific ACLs; if tenant/private catalogs are added, isolation tests are mandatory. Including tenant in a cache key does not automatically grant access to the caller.
## 21. Observability: Distinguishing Valid Cache HITs from Storage HITs

A single global `cache_hit_rate` metric can hide bugs: Redis returning bytes with the wrong schema; L1 HIT past the hard deadline; tenant mismatch rejected; cache ERROR miscounted as MISS.

### 21.1. Recommended Metric Set

| Metric | Meaning |
| --- | --- |
| `reference_cache_lookup_total{tier,result}` | Lookup by L1/L2 and HIT/MISS/STALE/ERROR |
| `reference_cache_valid_hit_total` | Values that actually passed validation |
| `reference_cache_origin_load_total{result}` | Actual source loads started/finished |
| `reference_cache_load_duration` | Source load latency |
| `reference_cache_entry_weight` | Estimated weight currently resident in L1 |
| `reference_cache_eviction_total{cause}` | Eviction/expiration/removal cause |
| `reference_cache_generation` | Current generation with bounded labels |
| `reference_cache_invalidation_lag` | Commit until pods know the new generation |
| `reference_cache_stale_rejected_total` | Values rejected due to hard deadline/version |
| `reference_cache_decode_error_total` | Schema/codec errors |
| `reference_cache_singleflight_waiters` | Callers waiting on the same loader |
| `reference_cache_origin_rejected_total` | Bulkhead/rate-limit rejections |

Metric names are conventions only. Never use arbitrary locales, tenant IDs, raw keys, or catalog item codes as labels if they create high cardinality; use cache family/tier/result and bounded dimensions.

### 21.2. Storage HIT Differs from Valid HIT

```text
Redis GET returns bytes
    -> storage_hit = 1

Decode schema, identity, generation and deadline pass
    -> valid_hit = 1

If any validation fails
    -> stale/schema/scope reject, not valid_hit
```

Dashboards should show both steps separately. If storage HIT is high while valid HIT is low, many legacy/stale entries or serializer mismatches may be lingering.

### 21.3. Calculating Overall Hit Rate Correctly

Suppose:
- L1 HIT = 80% across all requests.
- Redis L2 HIT = 75% across L1 MISSes.

Fraction of requests served from cache:

\[
H = 0.80 + (1-0.80)\times0.75 = 0.95
\]

The 95% result holds only for a sequential read path without bypass/errors/stale rejections and where the L2 denominator is **L1 misses**. Never add 80% + 75%.

### 21.4. MISS Does Not Equal a Database Query

Single-flight, batch loads, refresh-ahead, retries, and cancellations cause source loads to differ from lookup misses. Record metrics at the loader boundary to measure actual origin work.

## 22. Load Testing and Capacity Validation

Use a representative workload:

```text
2,000 requests/s
Locales: vi-VN 70%, en-US 25%, ja-JP 5%
Catalog updates: 3/hour
10 application pods
L1 max weight: 32 MiB/pod
L2 Redis: bounded memory quota
```

### 22.1. Scenarios to Run

1. **Warm steady state:** all locales hot; measure valid HIT and p95/p99.
2. **Cold start:** restart multiple pods simultaneously; measure peak source LOAD.
3. **Hot key expiry:** expire vi-VN during peak traffic; measure single-flight waiters.
4. **High cardinality:** generate many tenant/locale/generation variants; verify capacity.
5. **Large payload:** catalog near max entry weight; verify it does not dominate L1.
6. **Redis outage:** timeout/failure; verify origin bulkhead.
7. **Source outage:** stale-if-error within grace window and hard deadline.
8. **Update burst:** rapid consecutive events; verify monotonic generation.
9. **Miss storm:** many invalid locales/codes; verify validation/admission.
10. **Pod scale-out:** add cold pods; check total origin loads.

### 22.2. Origin Budget Sizing Example

With 2,000 requests/s and 98% combined L1+L2 valid hit, logical cache misses are roughly:

\[
2000 \times (1-0.98)=40\ \text{misses/s}
\]

However, during a Redis outage or cold namespace, source loads can approach 2,000/s without coalescing/bulkheads. Capacity planning must consider **worst-case miss rate**, not just warm steady-state hit rate.

### 22.3. L1 Headroom Scales with Pod Count

If each pod has a 32 MiB L1 budget and there are 20 pods, cluster-wide heap weight budget is roughly 640 MiB, excluding object overhead. Scaling from 10 to 20 pods nearly doubles memory spent on local copies. L1 cuts network/Redis latency but duplicates data; L2 shares snapshots.

### 22.4. Pass Criteria

- Hard freshness is not violated.
- Zero cross-locale/tenant contamination.
- L1 resident weight stays within budget.
- Redis memory and eviction/write errors remain within thresholds.
- Origin QPS/concurrency stays under safe budget during cold start/outages.
- p95/p99 stay within SLO.
- Event invalidation lag stays within freshness SLA.
- Cache errors are classified accurately, not disguised as MISS/NOT_FOUND.
## 23. Operational Runbook

### 23.1. When Database Load Increases After Enabling Cache

1. Check L1/L2 valid HITs by cache family.
2. Check Redis errors/timeouts, key prefixes, and serializers.
3. Check actual source LOADs, hot keys, and high-cardinality misses.
4. Check whether the cache is evicting due to memory pressure.
5. Check whether event invalidation is purging too broadly.
6. Enable bulkheads/rate limits and bounded fallback.
7. Selectively prewarm hot catalogs; do not warm every tenant/query.
8. Adjust TTL only if the freshness SLA permits.
9. Re-canary and monitor DB pool wait/p95/p99.

### 23.2. When Old Catalog Still Appears After an Admin Update

1. Fetch the committed generation from the authoritative source.
2. Compare generation registries across each pod.
3. Inspect event/outbox lag, duplicates, and consumer errors.
4. Check which pod L1 still holds the old key and which Redis L2 key/generation is being read.
5. Check whether an old loader published after the event.
6. Advance generation or perform controlled cache bypass if needed.
7. Never run `FLUSHDB`/`FLUSHALL` on shared Redis.
8. Confirm the new response and invalidation lag after remediation.

### 23.3. When Redis Memory Nears Limit

- Check `used_memory`, `maxmemory`, fragmentation, and shard skew.
- Inspect key counts by namespace/generation and payload sizes.
- Check for keys without TTL (`TTL=-1`).
- Check `evicted_keys` and cache SET failures.
- Reduce retention of old generations and enforce max entry size.
- Consider a dedicated quota/instance for the cache.
- Check origin budget before purging many keys.

### 23.4. When Redis Fails

- Distinguish connection errors/timeouts from true MISSes.
- Keep origin load below the bulkhead budget.
- Allow stale catalogs only within the grace window if policy is approved.
- After the hard deadline, return controlled error/degraded responses.
- Verify circuit breaker half-open recovery does not trigger a stampede.
- When Redis recovers, avoid rewriting the entire catalog all at once.
## 24. Wiring L1, L2, and Source into a Single Read Path

The preceding components can be combined using the following algorithm. This is **orchestration pseudocode**: the types were defined earlier; timeouts/typed outcomes and per-entry expiry require project-specific adapters.

```java
public ReferenceCatalog getCatalog(
        VerifiedCatalogScope scope, String rawLocale) {

    String locale = localePolicy.canonicalize(rawLocale);

    for (int attempt = 0; attempt < 2; attempt++) {
        long generation =
                generationProvider.currentGeneration(
                        scope.tenantId(), locale);

        ReferenceCatalogKey key = new ReferenceCatalogKey(
                scope.tenantId(), locale, generation);

        ReferenceCatalog value = local.getOrLoad(key, requestedKey -> {
            // L2 error must be distinguishable from an L2 MISS.
            Optional<ReferenceCatalog> shared = l2.get(requestedKey);

            if (shared.isPresent()
                    && isValid(shared.get(), requestedKey, clock.millis())) {
                return shared.get();
            }

            ReferenceCatalog loaded = source.load(
                    requestedKey.tenantId(),
                    requestedKey.locale(),
                    requestedKey.generation());

            validateOrThrow(loaded, requestedKey, clock.millis());

            Duration ttl = remainingBoundedTtl(
                    loaded.validUntilEpochMillis(),
                    clock.millis(),
                    l2Policy.maxAge());

            if (!ttl.isZero() && !ttl.isNegative()) {
                l2.put(requestedKey, loaded, ttl);
            }
            return loaded;
        });

        boolean generationStillCurrent =
                generationProvider.currentGeneration(
                        scope.tenantId(), locale) == generation;

        if (generationStillCurrent
                && isValid(value, key, clock.millis())) {
            return value;
        }

        local.invalidate(key);
    }

    throw new CatalogChangedDuringReadException();
}
```

In production code, inject `localePolicy`, `generationProvider`, `local`, `l2`, `source`, `clock`, and `l2Policy`. `VerifiedCatalogScope` must be created after authorization. If Redis GET fails, `l2.get` must throw or return a typed ERROR. Fall back to bypassing L2 only when **origin budget** and policy allow it; never catch all exceptions and pretend they are `Optional.empty()`.

### 24.1. Helpers Must Validate Both Identity and Freshness

```java
boolean isValid(
        ReferenceCatalog value,
        ReferenceCatalogKey key,
        long nowMillis) {

    return value.schemaVersion() == SUPPORTED_SCHEMA
            && value.tenantId().equals(key.tenantId())
            && value.locale().equals(key.locale())
            && value.generation() == key.generation()
            && nowMillis < value.validUntilEpochMillis();
}

Duration remainingBoundedTtl(
        long validUntilMillis,
        long nowMillis,
        Duration policyMaxAge) {

    long remaining = validUntilMillis - nowMillis;
    if (remaining <= 0) {
        return Duration.ZERO;
    }
    return min(policyMaxAge, Duration.ofMillis(remaining));
}
```

If `isValid` returns false, never return the value just because Redis/Caffeine reported a HIT. Metrics should record the reason: schema, tenant, locale, generation, or hard deadline.

### 24.2. Separating Authorization from Cache Reader

```text
HTTP controller
  -> authorization.requireCatalogRead(actor, requestedTenant)
  -> VerifiedCatalogScope
  -> ReferenceCatalogFacade.getCatalog(scope, locale)
  -> L1 -> L2 -> source
```

A public catalog may have simple authorization, but if tenant-specific data exists, the scope must be verified before building the key. Do not place mandatory permission checks inside a method intercepted by Spring `@Cacheable` because a HIT can skip the body.

## 25. Lab Implementation Roadmap

Proceed in order so benefits can be measured and bugs caught early:

### Step 1 — Measure Uncached Baseline

- Record endpoint QPS and p50/p95/p99.
- Count source queries/requests and average duration.
- Measure payload bytes, entry counts, and locale/tenant counts.
- Measure DB CPU/connection pool wait.
- Choose the freshness SLA and origin load budget.

### Step 2 — Implement Identity and Immutable Value

- Canonicalize locales against an allowlist.
- Use ReferenceCatalogKey(tenant, locale, generation).
- Define schemaVersion, sourceVersion, validUntil.
- Defensive-copy collections; never cache mutable entities.
- Test locale/generation/tenant separation.

### Step 3 — Enable Bounded Caffeine L1

- Choose maximumWeight or maximumSize based on size distribution.
- Enforce max entry weight.
- Set TTL upper bound and hard deadline validation.
- Enable statistics.
- Test expiration/capacity/single-flight using a fake ticker and concurrency tests.

### Step 4 — Add Redis L2

- Choose prefix/versioned keys.
- Use a versioned JSON/schema codec.
- Set TTL bounded by source validUntil.
- Distinguish MISS, ERROR, and decode rejects.
- Test TTL/PTTL against real Redis in CI.

### Step 5 — Wire the Read Path

- Generation provider reads authoritative versions.
- L1 → L2 → source following the defined flow.
- Promote L2 values using remaining hard TTL.
- Protect the source with bulkheads/timeouts.
- Never serve stale past the hard deadline.

### Step 6 — Add Invalidation

- Admin updates and generation increments occur in the same transaction.
- Write outbox events in the same transaction.
- Consumers advance generation using max.
- Support retries/replay/reconciliation.
- Test duplicate, out-of-order, pod restart, and missed-event cases.

### Step 7 — Observe and Canary

- Dashboards for valid HIT, source LOAD, memory, eviction, invalidation lag.
- Enable cache for a subset of traffic.
- Warm hot locales within a bounded budget.
- Ramp traffic when p99, source load, and freshness meet targets.
- Provide a feature flag/bypass if Redis/cache fails.

### Step 8 — Post-Deployment Evaluation

Compare under the same workload:

- How much did source LOAD decrease?
- How did p95/p99 change?
- How much did memory/Redis network increase?
- Did stale rejects/served exceed SLA?
- Did evictions or cache write errors increase?
- Did scaling out multiply L1 beyond the heap budget?
- Did the cache cost more than the source for low-reuse entries?
## 26. Lab Exercises and Completion Criteria

### 26.1. Tasks

Build a reference catalog cache for three locales (`vi-VN`, `en-US`, `ja-JP`) meeting these requirements:

1. Cache key includes tenant scope, locale, and generation.
2. Catalog value is immutable and includes schema/source version and validUntil.
3. Caffeine L1 is bounded to 32 MiB weight per pod.
4. L1 never serves snapshots past the hard deadline.
5. Redis L2 uses versioned prefixes and bounded TTLs.
6. Concurrent callers for the same key do not trigger multiple source loads within a pod.
7. Admin updates increment generation and emit post-commit outbox events.
8. Duplicate/out-of-order events do not regress generation.
9. Redis timeout is distinct from MISS; source timeout is distinct from NOT_FOUND.
10. Metrics cover valid HIT, source loads, eviction, invalidation lag, and p95/p99.
11. Tests cover capacity, expiry, invalidation, generation race, and Redis TTL.
12. Runbooks exist for Redis outage, stale catalog, and origin overload.

### 26.2. Sample Test Data

```json
{
  "schemaVersion": 1,
  "tenantId": "public",
  "locale": "vi-VN",
  "generation": 105,
  "generatedAtEpochMillis": 1796439600000,
  "validUntilEpochMillis": 1796439660000,
  "items": [
    {
      "code": "CATEGORY_ELECTRONICS",
      "label": "Điện tử",
      "displayOrder": 10,
      "active": true
    },
    {
      "code": "CATEGORY_HOME",
      "label": "Gia dụng",
      "displayOrder": 20,
      "active": true
    }
  ]
}
```

Timestamps are illustrative fixtures. In tests, use `Clock.fixed(...)` to avoid wall-clock dependencies.

### 26.3. Acceptance Scenarios

| Scenario | Expected Outcome |
| --- | --- |
| Two GETs for same key/generation | L1 HIT on second call, single source load |
| Locale en-US after vi-VN | Never returns Vietnamese labels |
| Generation 106 after update | Reader does not use g105 |
| L2 HIT with 4s hard TTL remaining | L1 retains for at most 4 seconds |
| Source returns expired snapshot | Not published/served |
| 20 concurrent callers on MISS | One loader in local cache instance |
| Event g106 then g105 | Current generation remains 106 |
| Redis timeout | ERROR; bounded source fallback |
| Source timeout | Does not cache fake NOT_FOUND/empty |
| L1 weight exceeds budget | Cache bounded, evictions observable |
| Pod restart | Generation re-seeded from authority |
| Missed event | Detected via replay/reconciliation or freshness guard |

### 26.4. Self-Check Questions

1. Why does TTL not replace a capacity limit?
2. Why must locale and generation be in the key?
3. When is tenant required in the key?
4. How does maximumWeight differ from maximumSize?
5. Why is estimatedBytes() not an exact heap measurement?
6. Why must L1 not be granted a full new TTL when promoted from L2?
7. Why is Caffeine single-flight not equivalent to a distributed lock?
8. Why is Redis ERROR not a MISS?
9. Why is NOT_FOUND different from TIMEOUT?
10. Why must generation increment after commit and be merged using max?
11. Why do generation-based namespaces still need TTL cleanup?
12. Why can a stale loader write g104 after g105 has been published?
13. Why does Redis DEL not clear Caffeine across every pod?
14. Why can a global hit rate hide stale/decode errors?
15. During a Redis outage, what should you do to avoid sending 2,000 requests/s straight to the DB?

### 26.5. Answer Key

1. TTL only bounds age; high-cardinality keys can still fill memory before expiring.
2. Locale changes representation; generation changes snapshot.
3. Whenever the catalog has tenant-specific data; tenant must be verified.
4. Size counts entries; weight limits estimated cost per entry.
5. JVM object overhead, references, alignment, and shared objects are not fully accounted for.
6. Because source age has already elapsed; only remaining hard TTL preserves freshness.
7. Single-flight normally applies only within one cache instance/JVM.
8. Redis failing to respond does not prove the key is absent.
9. NOT_FOUND is an authoritative result; TIMEOUT means outcome is unknown.
10. So new requests do not read uncommitted snapshots; max prevents old events from downgrading versions.
11. Old keys are no longer accessed yet still occupy physical memory.
12. The loader read the old snapshot before the update and finished late; generation checks/fencing are required.
13. Caffeine is independent local memory per JVM.
14. A HIT may be a physical storage HIT that fails schema, generation, or hard deadline validation.
15. Bulkhead/rate limit, single-flight, bounded queue, controlled degradation, and budgeted fallback.

### 26.6. Definition of Done

- [ ] Key/locale/generation/tenant scope tested.
- [ ] Value is immutable, schema-versioned, and carries a hard deadline.
- [ ] L1 capacity is bounded and measured.
- [ ] L2 Redis TTL is bounded and serializer is versioned.
- [ ] L2→L1 promotion does not extend source age.
- [ ] Cache misses for the same key are coalesced within the local instance.
- [ ] Origin concurrency and timeouts are budgeted.
- [ ] Invalidation happens post-commit with monotonic, recoverable generation.
- [ ] Redis ERROR/source ERROR are distinguished from MISS/NOT_FOUND.
- [ ] Stale generation is never served once a newer generation is known.
- [ ] Metrics and dashboards by cache tier/family are complete.
- [ ] Outage/stale/overload runbooks have been rehearsed.

## Key Takeaways

**Building a bounded cache for a reference catalog** is an exercise in coordinating identity, freshness, capacity, and operations. Keys must accurately represent locale, generation, and tenant scope; values must be immutable, carrying schema/source versions and a hard validUntil. Caffeine L1 needs maximumWeight/maximumSize, while Redis L2 needs TTL/quotas and a versioned serializer. When promoting L2 to L1, use only the **remaining hard TTL**, never granting a fresh full lifetime. Generations and outbox invalidation move new requests to new snapshots; single-flight, jitter, and origin bulkheads reduce stampedes without replacing freshness checks. Distinguish valid HITs from storage HITs, MISSes from ERRORs, and NOT_FOUND from source timeouts. Consider the cache complete only when you have tested **capacity, expiry, concurrency, invalidation, failure, and recovery**, and measured source LOAD, p95/p99, memory, and invalidation lag under a representative workload.
