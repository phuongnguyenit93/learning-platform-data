# Separating Cache Infrastructure Configuration from Business Rules

> **Module:** DATA_CACHING · **Chapter:** Spring Integration

A team is building a course-lookup API with Spring Boot. To speed it up, they add `@Cacheable` and Redis directly to `CourseService`. Months later, users complain newly created courses fail to appear, one tenant sees incorrect metadata, and every Redis TTL tweak forces edits to business code. When migrating from Caffeine to Redis Cluster, the team has to edit methods calculating tuition, checking permissions, and updating courses. The root cause goes beyond suboptimal Redis tuning: **business rules and cache infrastructure details were tangled together**.

Sustainable design does not mean "business code never knows caching exists"; it means **separating mandatory correctness invariants from swappable technical choices**. For instance, "revoked access rights must be checked with sufficient freshness" is a security rule; "cache copies in Caffeine for up to 15 seconds and Redis for up to 60 seconds" is an operational choice—valid only while it upholds that security rule.

In **DATA_CACHING**, the objective is lowering latency and origin load while controlling correctness, freshness, and capacity using cache keys, TTLs, eviction, invalidation, stampede defenses, Caffeine, Redis, and Spring Cache. This lesson focuses on the **boundary between domain/application logic and infrastructure**: dividing responsibilities, configuring via Spring, building cache adapters, orchestrating post-commit invalidation, testing provider swaps, and measuring impact.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **business rules**, **cache contracts**, **implementation mechanisms**, and **operational parameters**.
2. Spot anti-patterns where domain entities or business services depend directly on `RedisTemplate`, `Caffeine`, or ad-hoc String keys.
3. Design domain, application/use-case, cache-port, source-port, and Caffeine/Redis/Spring adapter layers.
4. Place `@Cacheable` at clean boundaries for simple policies; recognize when explicit cache-aside services or decorators are needed.
5. Configure `CacheManager`, TTLs, max sizes, serializers, and prefixes through Spring without letting them override permissions or consistency.
6. Keep cache keys accurate across tenant, locale, projection, and version while avoiding Spring proxy self-invocation traps.
7. Design post-DB-commit invalidation, prevent stale fills, and preserve hard freshness deadlines across L1/L2.
8. Test policies with standalone unit tests, adapters with integration tests, and full pipelines via fault injection and metrics.

## 2. Two Questions That Must Always Stay Separate

**Business question:** "Under these conditions, is serving a cached copy allowed?"

**Infrastructure question:** "If allowed, which technology and configuration find, store, or remove that entry?"

Examples:

| Decision | Owner | Explanation |
| --- | --- | --- |
| May this learner view this course? | **Business/security** | Independent of Redis or Caffeine |
| May a client that just committed v43 see v42? | **Consistency contract** | Read-your-writes requirement |
| May public results be up to 60s old? | **Business/SLO** | Maximum staleness ceiling |
| Set Redis `SET ... EX 40` or `PX 40000`? | **Infrastructure** | Physical expiration implementation |
| Cap L1 Caffeine at 20,000 entries? | **Infrastructure/operations** | Heap budget |
| Must DTOs distinguish tenant/locale? | **Data contract** | Parameters shaping representation |
| Use Redis prefix `course-public:v4:`? | **Cache schema/infrastructure** | Key encoding of the data contract |
| Is stale-if-error allowed? | **Business/SLO** | Cannot be decided solely from a Redis timeout |
| On Redis outage, fail closed or bypass cache? | **Business policy + reliability** | Infrastructure executes fallback within allowed limits |
| Pick JSON, CBOR, or Protobuf serializer? | **Infrastructure** | Depends on compatibility and CPU/bytes cost |

**Rule:** business defines the **boundaries**, infrastructure chooses how to stay inside them; infrastructure settings must never silently relax business limits.

### 2.1. TTL Is a Classic Dual-Boundary Example

Suppose public course metadata allows copies **at most 120 seconds old from a verified origin read**. That is a **hard freshness budget**. Ops configures:

~~~yaml
app:
  cache:
    course-public:
      redis-ttl: 90s
      caffeine-ttl: 15s
      maximum-local-entries: 20000
~~~

Numbers are illustrative. Setting Redis TTL to 90s and Caffeine TTL to 15s is a technical choice—it **does not mean** any value younger than 120s satisfies stronger versioning cases.

If L1 reads a 115-second-old entry from L2 and grants L1 a fresh 15s TTL, total source age reaches 130s. Infrastructure must **cap effective lifetime by the hard deadline** set by policy, not mint fresh TTLs upon entering L1.

### 2.2. Moving Strings Into Config Files Is Not Architectural Separation

Moving `redis://...` and `60s` into `application.yml` helps, yet falls short if the service still runs:

~~~java
if (redis.opsForValue().get("course:" + id) != null) {
    // Skips permission or source version checks here.
}
~~~

Clean boundaries demand proper **dependencies and data flows**, not merely relocating literals.

## 3. Anti-Pattern: One Service Doing Everything

Intentionally flawed example:

~~~java
@Service
public class CourseService {
    private final StringRedisTemplate redis;
    private final CourseRepository repository;

    public CourseView read(long tenantId, long userId, long courseId) {
        String key = "course:" + courseId;
        String json = redis.opsForValue().get(key);
        if (json != null) {
            return fromJson(json); // Skips permission/tenant/version checks.
        }

        authorization.checkAccess(tenantId, userId, courseId);
        CourseView value = repository.load(courseId);
        redis.opsForValue().set(key, toJson(value));
        redis.expire(key, Duration.ofMinutes(10)); // Two commands.
        return value;
    }
}
~~~

Beyond omitted illustrative fields/methods, this design packs eight distinct bugs:

1. **Key omits tenant and projection:** risks leaking wrong-scope data.
2. **Authorization sits behind the hit check:** hits skip permission checks.
3. **Redis APIs leak into business service:** swapping providers forces rewriting business flows.
4. **Serialization mixed into use case:** schema evolution breaks business code.
5. **No freshness or version contract:** stale entries can linger beyond assumptions.
6. **Separate `SET` and `EXPIRE`:** crashing between calls leaves keys with no TTL.
7. **Unbounded Redis error handling:** outages either crash the whole API or flood the DB.
8. **No clear invalidation contract:** DB writes do not know which entries to delete.

The fix is not wrapping every Redis call in `try/catch`; it is **restructuring responsibilities** so business policies are unit-testable independently while providers and operational edge cases live behind a clean contract.

## 4. Proposed Architecture: Domain, Application, Ports, Adapters

~~~mermaid
flowchart TD
    HTTP["HTTP / controller"] --> App["Application use case: CourseReadService"]
    App --> Security["Authorization / consistency policy"]
    App --> CachePort["CourseCachePort (interface)"]
    App --> SourcePort["CourseSourcePort (interface)"]
    CachePort --> RedisAdapter["Redis cache adapter"]
    CachePort --> LocalAdapter["Caffeine cache adapter or L1+L2 decorator"]
    SourcePort --> DBAdapter["PostgreSQL/origin adapter"]
    RedisAdapter --> Redis["Redis Cluster"]
    LocalAdapter --> Caffeine["Caffeine JVM"]
    DBAdapter --> DB["PostgreSQL"]
    Config["Spring @Configuration + Properties"] -.-> RedisAdapter
    Config -.-> LocalAdapter
~~~

This is a **Ports and Adapters / Hexagonal Architecture** variant. Class names are illustrative; not every project needs this exact interface count. What matters is **dependency direction**:

~~~text
domain/application -> interfaces defined for application needs
infrastructure      -> implements interfaces via Redis/Caffeine/Spring
composition root    -> wires implementations via dependency injection
~~~

Application code should not import `org.springframework.data.redis.*` or `com.github.benmanes.caffeine.*` or know how Redis computes hash slots. Domain entities should know nothing about `RedisCacheConfiguration` or provider TTL units.

### 4.1. Not Every Layer Needs Abstraction

A small service with a simple local Caffeine cache may be cleaner with Spring Cache annotations than an elaborate port hierarchy. Separate ports pay off most when:

- Swapping providers, building multi-tier caches, or injecting Redis faults in tests.
- Business freshness or negative caching rules outgrow simple annotations.
- Multiple modules share caches under differing contracts.
- Business code is already cluttered with Redis branching, serializers, and key prefixes.

**Never build an abstraction that hides Redis's name while leaking Redis details into the interface**, like `String getRawJson(String redisKey)` in the domain. Interfaces must express **use-case intent**.

## 5. Domain Contract: Which Copy May Be Served?

Domain/application code must state when a cached copy is valid without knowing whether it came from Redis, Caffeine, or an in-memory map.

Java 17+ data-model example:

~~~java
public record CourseQuery(
    long tenantId,
    long courseId,
    String locale,
    Long requiredMinVersion
) {}

public record AuthenticatedActor(String subjectId) {}

public record CachedCourse(
    CourseView value,
    long sourceVersion,
    Instant loadedAt,
    Instant hardExpiresAt
) {}

public interface CourseFreshnessPolicy {
    boolean mayUseCache(CourseQuery query);
    boolean mayServe(
        CourseQuery query, CachedCourse entry, Instant now);
    boolean mayStore(
        CourseQuery query, CourseView sourceValue);
    Instant hardDeadline(
        CourseView sourceValue, Instant sourceReadAt);
}
~~~

`CourseView` is an illustrative domain DTO; `Instant` comes from `java.time`. Policy owns **data validity rules**, not Redis codecs, Redis TTLs, or `maxSize`.

### 5.1. Public Metadata Policy Example

~~~java
public final class PublicCoursePolicy implements CourseFreshnessPolicy {
    private static final Duration MAX_AGE = Duration.ofSeconds(120);

    @Override
    public boolean mayUseCache(CourseQuery query) {
        return query.requiredMinVersion() == null;
    }

    @Override
    public boolean mayServe(
            CourseQuery query, CachedCourse entry, Instant now) {
        if (!now.isBefore(entry.hardExpiresAt())) {
            return false;
        }
        Long minVersion = query.requiredMinVersion();
        return minVersion == null
            || entry.sourceVersion() >= minVersion;
    }

    @Override
    public boolean mayStore(
            CourseQuery query, CourseView sourceValue) {
        return sourceValue != null && sourceValue.isPublic();
    }

    @Override
    public Instant hardDeadline(
            CourseView sourceValue, Instant sourceReadAt) {
        return sourceReadAt.plus(MAX_AGE);
    }
}
~~~

`isPublic()` is an assumed domain method. This policy illustrates **public content**; it does not automatically ensure a course remains public if permissions change post-load. Where immediate revocation is needed, add real-time checks, epochs, or invalidation guarantees.

### 5.2. Deadlines and Source Versions Are Business Data

An entry envelope:

~~~json
{
  "tenantId": 17,
  "courseId": 735,
  "sourceVersion": 42,
  "loadedAt": "2026-01-12T09:00:00Z",
  "hardExpiresAt": "2026-01-12T09:02:00Z",
  "value": {"title": "Cache Design"}
}
~~~

lets adapters verify origin age even after promoting data from Redis to Caffeine. **Never substitute Redis `SET` time or L2 read time for origin `loadedAt`** if doing so extends entry age past policy limits.

### 5.3. Policies Stay Provider-Independent Yet Evolve with Business Rules

Tightening "public metadata tolerates 120s staleness" to "at most 30s" is a **contract change**. It may require purging existing entries or rotating namespaces/epochs; updating Redis TTL for future `SET` calls **does not retroactively expire already-stored entries**.

## 6. Application Ports: Express Intent, Not Redis Commands

Projection cache port example:

~~~java
public interface CourseCachePort {
    Optional<CachedCourse> find(CourseQuery query);

    void put(
        CourseQuery query,
        CachedCourse value,
        Instant hardExpiresAt);

    void invalidate(long tenantId, long courseId);
}

public interface CourseSourcePort {
    CourseView readConsistently(CourseQuery query);
}

public interface CourseAuthorization {
    void checkCanRead(AuthenticatedActor actor, CourseQuery query);
}
~~~

`CourseCachePort.put` **hides** `SET EX`, `StringRedisTemplate`, Redis connections, and codecs. Instead, it expresses what the application cares about: query-scoped key, metadata-bearing entry, and non-exceedable deadline.

### 6.1. Why Not Return Raw JSON?

If the port returned JSON strings, business services would absorb serializer/schema concerns, null sentinels, and decoding errors. Returning a **contract-backed domain type** keeps tests clean while adapters choose JSON, CBOR, Protobuf, or in-memory Java objects.

### 6.2. Distinguish Misses from Infrastructure Failures

~~~text
find(query) returns Optional.empty()
  -> Cache holds no usable entry.

Redis connection timeout
  -> Infrastructure error; never turn into domain NOT_FOUND.

Origin confirms course does not exist
  -> Distinct domain outcome; not a Redis error.
~~~

An implementation may choose **fail-open miss → read origin** when business rules permit, yet must cap concurrency and handle origin overload. For security-critical decisions, cache and origin failures may require **failing closed**, never serving stale data.

### 6.3. An Interface Alone Does Not Enforce Consistency

If `find` returns v41 after access rights changed, the app still needs `mayServe` and/or authorization checks before returning. If slow loaders call `put` after v42 commits, adapters need version/generation fencing when required by contract. Never let "ports hide infrastructure" hide concurrency races.

## 7. Application Service Orchestrating the Read Path

Conceptual example independent of Spring cache providers:

~~~java
public final class CourseReadUseCase {
    private final CourseCachePort cache;
    private final CourseSourcePort source;
    private final CourseAuthorization auth;
    private final CourseFreshnessPolicy policy;
    private final Clock clock;

    public CourseReadUseCase(
            CourseCachePort cache,
            CourseSourcePort source,
            CourseAuthorization auth,
            CourseFreshnessPolicy policy,
            Clock clock) {
        this.cache = cache;
        this.source = source;
        this.auth = auth;
        this.policy = policy;
        this.clock = clock;
    }

    public CourseView read(CourseQuery query, AuthenticatedActor actor) {
        auth.checkCanRead(actor, query); // Must run even on cache hits.

        if (policy.mayUseCache(query)) {
            Optional<CachedCourse> entry = cache.find(query);
            if (entry.isPresent()
                    && policy.mayServe(query, entry.get(), clock.instant())) {
                return entry.get().value();
            }
        }

        CourseView fresh = source.readConsistently(query);

        if (policy.mayUseCache(query) && policy.mayStore(query, fresh)) {
            Instant loadedAt = clock.instant();
            Instant deadline = policy.hardDeadline(fresh, loadedAt);
            CachedCourse envelope = new CachedCourse(
                fresh, fresh.sourceVersion(), loadedAt, deadline);
            cache.put(query, envelope, deadline);
        }
        return fresh;
    }
}
~~~

`AuthenticatedActor` must come from a verified session/security context, never an unverified client-supplied `subjectId`. Assumes `CourseView.sourceVersion()` exists and `readConsistently` honors the consistency contract. This demonstrates **separation of concerns**, not full concurrency-safe cache-aside: production needs single-flight, Redis error handling, `loadedAt` reflecting verified origin read time, and stale-fill protection under concurrent writes.

### 7.1. Critical Rule: Permissions Sit Outside Caching

Calling `auth.checkCanRead(actor, query)` before `cache.find(query)` guarantees permission enforcement on every call. If auth checks themselves read a permission cache, that permission cache needs its own strict freshness and invalidation contract.

### 7.2. When to Bypass Caching?

`policy.mayUseCache(query)` returns false when `requiredMinVersion` or strong consistency is requested. The source port must then read the primary or a version-verified replica. "Bypass cache" **does not automatically mean** "the source is fresh enough".

### 7.3. Should Cache Put Be Best-Effort or Mandatory?

For rebuildable public metadata, failed cache puts can record metrics and still return the origin result safely; on ambiguous Redis timeouts, adapters need logging, retry budgets, and fencing. Never put `catch (Exception) { return staleCache; }` as a blanket fallback for permissions or payments.

## 8. Infrastructure Adapter: Translating Deadlines Into Physical TTLs

The Redis adapter handles:

- Building canonical Redis keys from contract fields.
- Serializing/deserializing envelopes with schema versions.
- Executing Redis `GET`, `SET ... EX/PX`, and targeted invalidation.
- Capping TTL by **`hardExpiresAt`**, operational config, and minimum valid TTL.
- Distinguishing cache misses, decode errors, timeouts, and stale envelopes.
- Measuring latency, failures, payload bytes, remaining TTL, memory, and rates.

### 8.1. Computing Effective TTL

~~~text
remainingBusinessLifetime = hardExpiresAt - now
configuredRedisTtl        = 90s

effectiveTtl = min(remainingBusinessLifetime, configuredRedisTtl)

If effectiveTtl <= 0:
    DO NOT PUT; never run SET EX 0.
Else:
    SET key envelope EX/PX effectiveTtl in one command.
~~~

When operating in milliseconds with tiny remaining lifetimes, avoid rounding down to 0 or rounding up past the deadline. For strict freshness, never rely on physical expiry alone: **keep `hardExpiresAt` inside the envelope** and validate on reads.

### 8.2. Redis Adapter Example for a String Key

~~~java
public final class RedisCourseCacheAdapter implements CourseCachePort {
    private final StringRedisTemplate redis;
    private final CourseCacheCodec codec;
    private final CourseCacheKeyFactory keys;
    private final Duration maxRedisTtl;
    private final Clock clock;

    @Override
    public Optional<CachedCourse> find(CourseQuery query) {
        String key = keys.redisKey(query);
        String encoded = redis.opsForValue().get(key);
        if (encoded == null) {
            return Optional.empty();
        }
        CachedCourse entry = codec.decode(encoded);
        if (!clock.instant().isBefore(entry.hardExpiresAt())) {
            return Optional.empty();
        }
        return Optional.of(entry);
    }

    @Override
    public void put(
            CourseQuery query,
            CachedCourse entry,
            Instant hardExpiresAt) {
        Duration remaining = Duration.between(clock.instant(), hardExpiresAt);
        Duration ttl = minPositive(remaining, maxRedisTtl);
        if (ttl.isZero() || ttl.isNegative()) {
            return;
        }
        redis.opsForValue().set(
            keys.redisKey(query), codec.encode(entry), ttl);
    }

    @Override
    public void invalidate(long tenantId, long courseId) {
        // Delete specific keys/projections via dependency index,
        // NEVER scan with an unbounded wildcard pattern.
    }
}
~~~

This is an **architectural sketch**, not copy-paste code: add constructors, `minPositive`, `invalidate` logic, schema codecs, and exception mapping. Notably, `put` lacks **`sourceVersion`/generation compare-and-set**, and client-computed TTLs do not eliminate Redis clock/expiry drift. Add those guarantees where required.

### 8.3. When Atomic Conditional Put Is Required

If A reads v41 slowly while B commits v42 and invalidates, A can still run `SET v41 EX 90` afterward. `SET EX` makes value + TTL atomic, **without comparing versions**. Adapters need Redis Lua/Functions or atomic compare-and-set/fencing against an authoritative `minVersion`/generation. When keys are empty after `DEL`, CAS comparing only against an existing entry **cannot block v41 from winning**; an independent generation/`minVersion` or fresh origin read is required.

## 9. Configuration Properties: Operational Knobs Outside Business Code

In Spring Boot, create typed properties:

~~~java
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.cache.course-public")
public record CourseCacheSettings(
    Duration redisTtl,
    Duration caffeineTtl,
    long maximumLocalEntries
) {}
~~~

In Spring Boot, records bind from external configuration when registered via `@EnableConfigurationProperties` or properties scanning:

~~~java
@Configuration
@EnableConfigurationProperties(CourseCacheSettings.class)
class CourseCacheInfrastructureConfig {
    // Declare Caffeine/Redis beans here.
}
~~~

~~~yaml
app:
  cache:
    course-public:
      redis-ttl: 90s
      caffeine-ttl: 15s
      maximum-local-entries: 20000
~~~

### 9.1. Never Turn a Business Policy Into an Unchecked Magic Number

If the origin enforces a 120-second hard max age, nobody flipping `redis-ttl: 90s` to `redis-ttl: 600s` should silently stretch freshness to 600 seconds. Adapters must cap TTL **at or below the hard deadline**. Config validation should reject negative, excessive, or policy-violating values.

### 9.2. Parameters Suitable for Externalization

| Group | Examples | Must Enforce |
| --- | --- | --- |
| Connection | Redis hosts, TLS, timeouts | Keep secrets/TLS out of code |
| Capacity | Caffeine max size/weight, Redis memory budget | Heap and eviction bounds |
| Expiration | Redis TTL, L1 TTL, jitter | Never exceed hard freshness |
| Serializer | JSON schema, compression | Backward compatibility |
| Retry/fallback | Cache op timeout, retry count | Prevent retry storms |
| Executor | Pool size, queue bounds | Prevent unbounded DB connections |
| Observability | Metric sampling, tracing | Avoid full-key/high-cardinality tags |
| Rollout | Feature flags, cache version | Prevent accidentally re-enabling old schemas |

Validate bounds too so abnormal, negative, or zero TTLs never silently mean "store forever".

### 9.3. Secrets Do Not Belong in Business Configuration

Redis passwords, TLS certificates, and access tokens belong in secret managers or environment injection, never hardcoded in source or printed in logs. Production pools and Redis endpoints adapt per environment, yet business outcomes **must never change** merely because endpoints changed.

## 10. Spring Cache Annotations: Concise When Policies Are Simple

Not every endpoint needs custom ports. For **genuinely public** metadata with properly scoped keys and provider TTLs meeting freshness SLOs, `@Cacheable` is pragmatic:

~~~java
@Service
public class PublicCatalogCacheFacade {
    private final PublicCourseSource source;

    @Cacheable(
        cacheNames = "coursePublicV4",
        key = "#tenantId + ':' + #locale + ':' + #courseId",
        unless = "#result == null"
    )
    public CourseView findPublic(
            long tenantId, String locale, long courseId) {
        return source.loadPublic(tenantId, locale, courseId);
    }
}
~~~

This facade bean lives at the **application/integration boundary**—never put `@Cacheable` on domain entities. Controllers or use cases must run any required access checks **before calling the facade** whenever data is not truly public.

### 10.1. What Stays Separated?

- **Business:** `PublicCourseSource` returns public projections per contract.
- **Cache declaration:** the facade method declares "cache this result under this key and condition".
- **Provider policy:** `CacheManager` governs Redis/Caffeine, TTLs, serializers, and capacity.
- **Monitoring:** operations are measured by cache name and provider.

This keeps **light coupling to Spring annotations** inside the facade, acceptable for simple requirements. Once complex SpEL rules proliferate, migrate to explicit services/ports.

### 10.2. `condition` and `unless` Are Not a Business Rule Engine

~~~java
@Cacheable(
    cacheNames = "coursePublicV4",
    key = "#tenantId + ':' + #courseId",
    condition = "#minVersion == null",
    unless = "#result == null"
)
public CourseView read(long tenantId, long courseId, Long minVersion) {
    return source.readMeetingVersion(tenantId, courseId, minVersion);
}
~~~

`condition` evaluates before lookup to bypass caching when `minVersion` is specified; `unless` evaluates post-method to skip storing nulls. Yet **`unless` does not validate cache hits**, the origin must still satisfy `minVersion`, and missing locale/projection dimensions in `key` cannot be fixed by annotations.

### 10.3. Caution with `sync=true`

`@Cacheable(sync=true)` asks the provider to coalesce same-key loaders within one cache instance, yet Spring Cache **disallows `unless` alongside `sync=true`** by design. Never combine both expecting Spring to merge them. If you need both single-flight and result-based vetoes, write an explicit loader/cache service and test concurrency.

## 11. Spring Configuration: CacheManager Belongs to Infrastructure

Caffeine manager example:

~~~java
@Configuration
@EnableCaching
class LocalCacheConfig {

    @Bean("courseLocalCacheManager")
    CacheManager courseLocalCacheManager(CourseCacheSettings settings) {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("coursePublicLocalV4");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(settings.maximumLocalEntries())
            .expireAfterWrite(settings.caffeineTtl())
            .recordStats());
        return manager;
    }
}
~~~

Uses Spring's Caffeine integration; add imports/beans and verify dependencies. `maximumSize` bounds entry count approximately per eviction policy, **not** exact heap bytes.

Redis manager example:

~~~java
@Configuration
class RedisCacheConfig {

    @Bean("courseRedisCacheManager")
    RedisCacheManager courseRedisCacheManager(
            RedisConnectionFactory factory,
            CourseCacheSettings settings) {
        RedisCacheConfiguration config =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(settings.redisTtl())
                .disableCachingNullValues();

        return RedisCacheManager.builder(factory)
            .cacheDefaults(config)
            .build();
    }
}
~~~

This defines **one `RedisCacheManager`**. When both Caffeine and Redis managers coexist, wire qualifiers or `CacheResolver` explicitly per facade rather than guessing which bean Spring picks.

### 11.1. One Bean Policy Rarely Fits All Cache Names

Search results, permission checks, negative lookups, and public metadata have distinct freshness and capacity needs. Applying 120s everywhere keeps negative entries cached far too long. Configure per-cache-name policies or dedicated adapters matching domain contracts:

~~~text
coursePublicV4:       TTL 90s, nulls disabled
courseSearchPageV3:   TTL 20s, generation-based keys
confirmedNotFoundV1:  TTL 10s, dedicated policy
permissionDecision:   never share general cache if security SLO forbids it
~~~

Values are illustrative. Short physical TTLs never replace invalidation when sensitive data mutates.

### 11.2. CompositeCacheManager Does Not Build L1 → L2

`CompositeCacheManager` searches managers in order and returns the first `Cache` matching the name. It **does not execute** "check Caffeine → check Redis → query DB → fill both tiers". True multi-tiering needs an explicit decorator, service, or `Cache` implementation with tested sequencing, TTLs, and invalidation.

### 11.3. Keep CacheManager Out of Domain Services

Never inject `RedisCacheManager` into `CourseRulesService` to call `getCache`/`evict` inside domain branches. Provider wiring belongs in the composition root and adapters; domain services emit decisions or domain events while the application coordinates cache updates.

## 12. Key Generation Is a Critical Contract Layer

Cache keys must capture every input affecting representation:

~~~text
course-public:v4:tenant=17:locale=vi:id=735
course-search:v3:tenant=17:category=42:sort=latest:p=0:size=50
~~~

Typical key dimensions:

- Tenant/region when data or permissions are tenant-partitioned.
- Locale/currency/timezone when representations vary.
- Public/private projection and schema version.
- Filters, sort order, page/size, and query contract.
- Source version/generation for dependency-driven caches.

### 12.1. KeyFactory Instead of Scattered String Concatenation

~~~java
public interface CourseCacheKeyFactory {
    String redisKey(CourseQuery query);
}

public final class CanonicalCourseKeyFactory
        implements CourseCacheKeyFactory {
    @Override
    public String redisKey(CourseQuery query) {
        return "course-public:v4:tenant=" + query.tenantId()
            + ":locale=" + normalizeLocale(query.locale())
            + ":id=" + query.courseId();
    }
}
~~~

`normalizeLocale` must canonicalize, escape, and validate; encode delimiters safely to prevent collisions. Never include raw usernames, access tokens, or sensitive PII in Redis keys since keys appear in logs and traces.

### 12.2. A Cache Name Does Not Automatically Partition Keys

`@Cacheable(cacheNames="course")` does not isolate tenants when `key="#courseId"`. CacheManager prefixes typically prepend only cache names/namespaces, not tenant IDs. Test **two tenants sharing the same `courseId`** with distinct content.

### 12.3. Key Versions and Serializer Versions

When changing JSON DTOs or codecs, bump to prefix `v4` or carry `schemaVersion` in envelopes. Rolling deploys let multiple versions share Redis; if an older Spring release fails decoding newer values, hits fail API calls. Plan migrations with **controlled dual-read/dual-write**, legacy namespace TTL expiration, and rollback safety.

## 13. Caffeine L1, Redis L2, and Explicit Multi-Tier Paths

~~~mermaid
sequenceDiagram
    participant API as Application
    participant L1 as Caffeine L1
    participant L2 as Redis L2
    participant DB as Origin DB
    API->>L1: find(K)
    alt L1 hit and fresh
        L1-->>API: Envelope
    else L1 miss
        L1->>L2: get(K)
        alt L2 hit and fresh
            L2-->>L1: Envelope
            L1-->>API: Envelope
        else L2 miss
            L2->>DB: Load K with consistency contract
            DB-->>L2: Versioned envelope
            L2-->>L1: Conditional fill / TTL cap
            L1-->>API: Result
        end
    end
~~~

This pipeline must be implemented **explicitly**—it never materializes merely by declaring two `CacheManager` beans.

### 13.1. Divide Responsibilities Across Tiers

| Tier | Implementation Responsibility | Must Never Decide Alone |
| --- | --- | --- |
| Caffeine L1 | Local objects/futures, sizing, short TTL, stats | Skipping security or extending hard age |
| Redis L2 | Shared bytes, serializer, TTL, connection timeouts | Overwriting newer source versions with stale ones |
| Source adapter | Primary/replica routing, query timeouts | Serving lagging replicas when `minVersion` is needed |
| Application | Choosing read/refresh/invalidate and fallbacks | Forcing providers to break business policies |
| Domain policy | Freshness, scope, authorization rules | Redis hosts, Caffeine `maxSize` |

### 13.2. Synchronizing Invalidation

When the DB commits v43 and Redis deletes key v42, Instance B's Caffeine L1 **can still serve v42**. Add event fan-out, fallback TTLs, generation checks, or consistency-tier validation. Never treat Redis `DEL` as instant cross-JVM invalidation.

### 13.3. Never Reset TTL When Copying

~~~text
L2 envelope loadedAt=09:00, hardExpiresAt=09:02.
09:01:55 L1 reads envelope from Redis.
If L1 grants 30s TTL from 09:01:55 -> serves until 09:02:25.
Contract permits only until 09:02 -> effective L1 TTL <= 5s.
~~~

L1 adapters must compute `min(configuredL1Ttl, hardExpiresAt - now)` and validate envelopes on reads when freshness matters.

## 14. @Cacheable and Spring Proxies Are Integration Details

Spring Cache annotations run via interceptors/proxies. Example:

~~~java
@Service
class CourseCatalogFacade {
    @Cacheable(cacheNames="coursePublicV4", key="#courseId")
    public CourseView load(long courseId) {
        return source.load(courseId);
    }

    public CourseView loadFromSameBean(long courseId) {
        return this.load(courseId); // Common self-invocation proxy bypass.
    }
}
~~~

Calling `this.load` inside the same bean bypasses the proxy in standard proxy mode, causing repeated cache misses. Unit tests calling `new CourseCatalogFacade()` also skip annotations. Test via **Spring-managed bean proxies** or use a programmatic cache service when internal calls are needed.

### 14.1. Use a Facade Bean as the Boundary

Controllers/use cases call `CoursePublicCacheFacade` through its proxy; the facade calls an unannotated origin service. This keeps business logic clean and testable while ensuring authorization sits **in front of the cached facade**, never inside the skippable method.

### 14.2. `condition`/`unless` Do Not Replace Full Cache Policies

`condition` runs pre-lookup, while `unless` vetoes puts post-method. Cached hits **are not re-evaluated by `unless`**. When every read must check hard age, permissions, or `minVersion`, an explicit cache port/service is far safer than post-invocation expressions.

### 14.3. Async Caches Have Distinct Lifecycles

Compatible Spring Framework/`CacheManager` versions support `CompletableFuture`/reactive adaptation, yet never assume every `@Cacheable` returning a future automatically uses Caffeine `AsyncLoadingCache`. Verify providers, thread pools, cancellation, and `sync=true` with tests. Calling `.join()` inside an HTTP handler still blocks threads even when the cache API returns futures.

## 15. Invalidation Is Business-Owned, Infrastructure-Executed

When course 735 is renamed, business logic knows which projections are impacted:

~~~text
CourseUpdated(tenant=17, courseId=735, version=43)
  -> exact object cache key
  -> category pages/counts if membership or sort changed
  -> search result dependencies if affected
  -> Caffeine L1 instances / Redis L2
~~~

**Business/application** defines **which entities and dependencies** invalidate; **adapters** execute `evict`, `DEL`, generation bumps, or event emission. Never let domain services hunt Redis keys with `KEYS course:*`.

### 15.1. Events/Outbox Bridge DB and Cache

~~~mermaid
sequenceDiagram
    participant W as Command handler
    participant DB as DB transaction
    participant O as Outbox publisher
    participant C as Cache invalidation consumer
    W->>DB: UPDATE course, version=43
    W->>DB: INSERT CourseChanged event
    DB-->>W: COMMIT
    O->>C: CourseChanged v43 (may retry/duplicate)
    C->>C: Invalidate exact/group keys
~~~

Outboxes record **event intent** inside the origin transaction so crashes post-commit recover. Events can still arrive late, repeat, or face temporary broker outages; consumers must be idempotent, track invalidation lag, and reconcile interrupted queues.

### 15.2. TransactionAwareCacheManagerProxy Has Limits

Spring wrappers can defer `put`/`evict` until after commit inside Spring-managed transactions. This **integration feature** helps, yet is not an atomic Redis–PostgreSQL transaction:

- Cannot replay cache updates after a crash between DB commit and Redis call.
- Cannot deliver post-commit callbacks to sibling Caffeine L1 instances.
- Cannot prevent a slow v42 loader from putting after v43 invalidation.

For high reliability, pair with transactional outboxes, retries, and version/generation fencing.

### 15.3. Do Not Rely on Default @CacheEvict to Assume Post-Commit

`@CacheEvict(beforeInvocation=false)` evicts after **successful method return** per the caching interceptor; advice ordering relative to `@Transactional` determines whether Redis evicts before or after DB commit. Verify exact ordering in integration tests instead of assuming "after method" means "after commit".

## 16. Stale-Fill Prevention Is a Cross-Layer Contract

Race example:

~~~text
T0 Loader A reads v41 from read replica.
T1 Writer B COMMITs v42 on primary.
T2 Invalidation DELs Redis key and bumps generation.
T3 Loader A completes, executes Redis SET v41 EX 90.
T4 Reader C reads v41 even though the replica caught up to v42.
~~~

Combining `SET` with TTL is atomic **inside Redis**, yet proves nothing about freshness. Separate two defenses:

1. **SourceVersion CAS:** reject writes whose incoming version is older than the current version.
2. **Generation/`minVersion` fencing:** reject old-lifecycle loaders attempting to fill **an empty key after invalidation**.

### 16.1. Why CAS Against Existing Values Alone Falls Short

After `DEL`, the key is empty, leaving no version to compare; a v41 loader can win `SET NX`. You need **authoritative metadata** tracking generation or required minimum source version outside the deleted entry, or reads routed to a sufficiently fresh source. Adapters enforce the atomic conditional write; application/domain logic supplies the requirement.

### 16.2. Primary/Replica Routing Belongs in the Source Adapter

The application passes `requiredMinVersion`; the source adapter routes to primary or waits boundedly for replica commit watermarks. Applications stay agnostic of replica hostnames while ensuring v41 is never served when v42 is required.

### 16.3. Never Cache Fake 404s

A lagging replica may return zero rows for a newly created course that already exists on primary. Caching that absence for 30s prolongs inconsistency. Negatively cache only **confirmed non-existence** with short TTLs and `CREATE` invalidation; Redis/DB timeouts are never `NOT_FOUND`.

## 17. Swapping Providers Must Never Alter Business Results

A clean cache adapter lets you swap:

~~~text
InMemoryCourseCacheAdapter
     |
CaffeineCourseCacheAdapter
     |
RedisCourseCacheAdapter
     |
TieredCourseCacheDecorator
~~~

while keeping the application's `CourseCachePort` contract intact. Still, providers carry distinct semantics:

| Difference | Caffeine | Redis | What to Standardize |
| --- | --- | --- | --- |
| Storage location | Local JVM | Remote shared | Cross-instance visibility |
| Value form | Java objects | Bytes/serializers | Schemas, null/negative outcomes |
| TTL | Cache-policy expiry | Server `EX`/`PX` expiry | Hard business deadlines |
| Eviction | `maxSize`/weight/expiry | `maxmemory`/TTL | Normal misses without data loss |
| Atomic loading | Local per-key API | No automatic cross-JVM coalescing | Stampedes, loader coordination |
| Invalidation | Local instance | Shared Redis keys | Fan-out, generations |
| Failures | Heap/GC pressure | Network/cluster outages | Error/fallback budgets |

**Swappability means preserving valid business behavior**, not pretending providers behave identically internally. Document non-equivalent capabilities in adapter contracts, such as cross-JVM invalidation and atomic version fencing.

### 17.1. Never Call Tests "Green" Only Because Fake Hits Match

An in-memory fake always returns v42 reliably, while real Redis faces timeouts, serializer mismatches, replica lag, and server TTLs. Supplement fake-backed contract tests with real Redis/Caffeine integration tests.

## 18. Feature Flags and Rollouts: Toggling Caches Safely

A flag `app.cache.course-public.enabled` can toggle cache-aside vs. direct origin reads, provided semantics are clear:

- When disabled, the source port still satisfies consistency requirements.
- Existing cached entries **do not vanish automatically**; policy changes require invalidation or namespace bumps.
- During Redis outages, DB fallback needs **bulkheads and rate limits** so instant full bypass does not take down the DB.
- Ramping cache usage from cold starts can trigger stampedes; pace rollout or prewarm boundedly.
- Never use config flags to disable mandatory authorization checks.

### 18.1. Can Environment Config Change at Runtime?

Spring `@ConfigurationProperties` normally bind at startup; live updates need explicit refresh mechanisms/feature flags—never assume editing a YAML file mutates existing cache beans immediately. For dynamic TTLs, account for **entries already cached**.

### 18.2. TTL Changes Are Not Retroactive

If keys were written with `SET EX 600` and config later drops TTL to 90s, old keys retain their original expiry. Migrate or invalidate if serving up to the old limit violates policy. Changing TTL on future puts never alters existing Redis keys.

### 18.3. Schema Migration

When DTO v4 breaks compatibility with v3:

~~~text
Release A: reads/writes course-public:v3:...
Release B: reads/writes course-public:v4:...
Rollout:   both versions coexist during transition.
Cleanup:   v3 keys expire via TTL once all v3 writers stop.
~~~

If rolling back B → A, confirm v3 remains valid or A can reload from origin; **never** assume Redis still retains all v3 keys. Avoid `KEYS course:*` mass deletes on live traffic.

## 19. Observability Separated from Business Policy

Keep domain code free of lines like:

~~~java
redisCommandTimer.record(...);
micrometerCounter.increment("cache_hit_" + courseId);
~~~

Adapters record latency, bytes, errors, and cache outcomes; application policies track **origin avoidance, freshness breaches**, and bypass/veto decisions. Every metric needs clear denominators and units.

| Metric | Owner | Purpose |
| --- | --- | --- |
| `cache_lookup_total` hit/miss/error | Adapter | Evaluates cache effectiveness |
| `cache_put_total` / failures | Adapter | Monitors write path |
| `cache_operation_duration_seconds` | Adapter | Redis/Caffeine latency |
| `cache_payload_bytes` | Adapter | Detects big keys and serialization cost |
| `cache_l1_eviction_total` | Caffeine adapter | Tracks heap/TTL pressure |
| `redis_memory_used_bytes` | Infrastructure | Capacity and evictions |
| `redis_timeout_total` | Adapter | Network/cluster trouble |
| `cache_eligibility_total` | Application/policy | How many requests qualify for caching |
| `cache_bypass_total` | Application/policy | Strong-read/bypass volume |
| `cache_stale_response_total` | Application/SLO | Freshness breaches |
| `stale_fill_rejected_total` | Publish adapter | Late loaders caught post-update |
| `db_source_reads_total` | Source adapter | Confirms origin load savings |
| `api_request_duration_seconds` | HTTP/application | True p50/p95/p99 |
| `invalidation_lag_seconds` | Event pipeline | Commit → stale entries invalidated |

Metric names are **illustrative**; Spring/Caffeine/Redis do not emit all of them automatically. For instance, `recordStats()` covers only part of Caffeine metrics, while policy bypasses and stale-fill rejections require explicit instrumentation.

### 19.1. Avoid High-Cardinality Metric Labels

Never create labels per `courseId`, `tenantId`, `userId`, or raw key. Use cache name, tier, operation, outcome, and size buckets; inspect hot keys via access-controlled sampling without logging tokens or PII.

### 19.2. Evaluate Overall Impact, Not Hit Ratio Alone

Example:

~~~text
10,000 GET/s, 95% hit ratio -> ~500 origin reads/s
10,000 GET/s, 50% hit ratio -> ~5,000 origin reads/s
~~~

This illustrates single-read misses; real systems involve L1/L2 tiers, coalescing, negative caching, and retries. Before disabling Redis in an emergency, confirm whether the origin can survive the miss jump—a "working fallback" at the API can be a DB meltdown.

## 20. Unit-Testing Boundaries Without Redis

Domain policies and application flows should have **unit tests requiring zero Spring context or Redis**. Fake cache example:

~~~java
final class FakeCourseCache implements CourseCachePort {
    private final Map<String, CachedCourse> values = new HashMap<>();
    int findCalls;
    int putCalls;

    @Override
    public Optional<CachedCourse> find(CourseQuery q) {
        findCalls++;
        return Optional.ofNullable(values.get(key(q)));
    }

    @Override
    public void put(CourseQuery q, CachedCourse value, Instant deadline) {
        putCalls++;
        values.put(key(q), value);
    }

    @Override
    public void invalidate(long tenantId, long courseId) {
        // Single-projection test: enumerate matching keys per contract.
    }
}
~~~

This is a pseudo-implementation; implement `key(q)` and `invalidate` for real tests. The point is **testing business rules without booting Redis**.

### 20.1. Policy Assertion Examples

~~~text
Given: query.requiredMinVersion = 43
Then:  mayUseCache(query) = false
And:   source port is called with requiredMinVersion = 43

Given: cached sourceVersion=42, hardExpiresAt=10:02
When:  now=10:03
Then:  mayServe(...) = false

Given: cached sourceVersion=44, hardExpiresAt=10:02
When:  now=10:01 and request asks for minVersion=43
Then:  mayServe(...) may return true if all other rules pass
~~~

Use `Clock.fixed` in Java tests instead of `Thread.sleep` for deterministic deadline checks. If `mayUseCache` disables caching whenever `minVersion` is non-null, the third case tests **the `mayServe` predicate** specifically rather than claiming the use case performs lookups when `minVersion` is non-null.

### 20.2. Testing Authorization on Hits

~~~text
Arrange: fake cache holds a scoped public/private entry.
Act: unauthorized user calls read(query) when cache would hit.
Assert: auth.checkCanRead runs and rejects the request;
        cached value is never returned.
~~~

This test matters more than how fast Redis GET runs. With Spring Cache facades, authorization must sit ahead of the cached facade.

## 21. Spring Integration Tests Against Real Providers

A separate test suite verifies wiring:

~~~java
@SpringBootTest
class CourseCacheWiringTest {
    @Autowired
    @Qualifier("courseLocalCacheManager")
    CacheManager localManager;

    @Test
    void localCacheIsConfigured() {
        assertNotNull(localManager.getCache("coursePublicLocalV4"));
    }
}
~~~

Add JUnit 5/Spring Test imports and real beans; never test Redis semantics using fakes. Use a dedicated test Redis or Testcontainers, and never call `clear()` on shared or production caches.

### 21.1. Testing Redis TTL and Serialization

~~~text
1. PUT entry with near hardExpiresAt and longer Redis config TTL.
2. Read PTTL on an isolated test key; TTL must be positive and not
   exceed remaining hard lifetime beyond acceptable tolerance.
3. GET via adapter; verify sourceVersion/tenant/locale/schemaVersion.
4. Test old-schema payloads, codec errors, Redis timeouts, and expired keys.
5. Verify Redis errors never convert into confirmed NOT_FOUND.
~~~

`PTTL` measures remaining milliseconds after elapsed time; never assert the exact initial millisecond value. Verify adapters set values and TTLs atomically via one `SET` with `EX`/`PX`/`Duration`, not separate `SET` then `EXPIRE`.

### 21.2. Testing Caffeine Sizing and Expiration

Test Caffeine with a fake ticker matching your API version so tests never sleep for real time. Verify evictions, origin load counts, concurrency, and that L1 TTL never exceeds envelope hard deadlines. Never mistake `maximumSize(20000)` for "caps heap at X MB".

### 21.3. Testing Spring Proxies

With annotations, invoke methods **through the Spring bean**; `this.cachedMethod()` inside the same bean bypasses the interceptor. Call twice with the same key and assert origin call counts to catch proxy or manager misconfigurations.

## 22. Correctness and Resilience Test Matrix

| Case | Setup | Expectation |
| --- | --- | --- |
| Domain test without Redis | Fake cache + fixed clock | Policy tested independently of Spring |
| Local config | L1 manager bean | Exact name, max size, expiry |
| Redis config | Redis manager bean | Proper TTL, serializer, prefix |
| Multiple CacheManagers | Caffeine + Redis in one app | Qualifiers/resolvers select cleanly |
| Tenant-scoped keys | Two tenants share `courseId` | No cross-tenant value sharing |
| Locale/projection | Same course, different locales | Distinct representations |
| Auth on hit | Warm cache, user loses rights | Auth still executes and denies |
| Read-your-writes | Client requires `minVersion=43` | Bypasses/validates cache; fresh origin |
| Hard deadline | Aging L2, fresh L1 copy | Does not extend origin age |
| Negative cache | Origin confirms not found | Short TTL + invalidation on `CREATE` |
| Redis timeout | L2 unavailable | Never becomes domain `NOT_FOUND` |
| Mass Redis outage | All instances bypass | DB bulkhead/concurrency limits hold |
| Caffeine eviction | Working set exceeds `maxSize` | Clean misses; origin stays protected |
| Hot-key burst | 100 requests for one key | Coalescing / origin load budgeted |
| Multiple JVMs | Concurrent L1 misses | Local single-flight never confused with distributed |
| `sourceVersion` race | Loader A v41, writer commits v42 | Fencing blocks stale fill |
| Empty Redis after `DEL` | Slow loader arrives late | Generation/`minVersion` protects |
| DB rollback | `CachePut` pre-commit | Uncommitted data never exposed |
| After-commit event lag | Slow outbox consumer | Lag metrics and freshness rules hold |
| Duplicate event | Event delivered twice | Invalidation is idempotent |
| Self-invocation | `this.cachedMethod()` | Test catches bypassed proxy |
| Rolling schema deploy | v3/v4 running concurrently | No cross-version deserialization errors |
| Flag cache off | Feature flag disabled | Reads origin accurately without DB overload |
| Big key | Oversized DTO result | Admission/size limits and QPS measured |
| Redis Cluster reshard | Slot ownership moves | Client handles redirects with bounded retries |
| Permission revocation | L1+L2 hold stale `ALLOWED` | Never violates security SLO |

### 22.1. Race Tests Require Two Real Threads

Mocking `repository.load()` to return v41 then v42 sequentially **does not test** DB/cache concurrency races. Place a barrier between snapshot load and cache publish; let the writer commit and invalidate between those points, then release the loader. Assert the cache never serves versions below the required floor.

### 22.2. Never Mistake Fake Fixtures for Provider Contracts

Fake caches may allow nulls or instantaneous puts, whereas `RedisCacheManager` involves serializers, TTLs, transaction awareness, and network faults, and Caffeine involves eviction and in-flight coalescing. Verify critical semantics directly on **real providers**.

## 23. Choosing Between Annotations and Ports

| Context | `@Cacheable` Facade | Explicit Cache Port / Service |
| --- | --- | --- |
| Simple public lookup, fixed TTL | **Suitable** | Likely overkill |
| Simple non-null caching | Concise with `unless` | Optional |
| Read-your-writes via `minVersion` | Can bypass via `condition` | **Clearer** for multi-step logic |
| Multi-tier L1/L2 | Bare annotations insufficient | **Fits well** with decorators |
| Per-result TTL / hard deadline | Provider/custom dependent | **Clearer** |
| Version fencing / stale fills | Annotations insufficient | **Explicit protocol needed** |
| Cross-JVM cache stampedes | `sync=true` insufficient | Coordinates leases/bulkheads cleanly |
| Framework-independent domain tests | Facade annotations still fine | **Very clean to test** |
| Sensitive authorization | Must sit outside cache facade | **Usually fits well** to control hits |
| Migrating Redis ↔ Caffeine | Swapping `CacheManager` may suffice | Clean adapter/DI swap |

These are design trade-offs, not dogma. **Stay minimal when rules are simple; be explicit when consistency and concurrency grow complex.**

## 24. Case-Study Exercise: Decoupling a Redis-Coupled Spring Service

An online learning platform runs:

- 8 Spring Boot instances; each JVM runs Caffeine L1 with Redis Cluster L2.
- PostgreSQL primary/replica; public metadata API takes 12,000 GET/s.
- Redis TTL 120s, L1 TTL 30s; business requires **maximum copy age of 120s from the origin**.
- Some requests pass `requiredMinVersion` after admin edits.
- Some endpoints return permission-dependent DTOs; permissions can be revoked immediately.
- Cache-aside currently lives inside `CourseService` using `StringRedisTemplate`, key `course:{id}`, and `SET` followed by `EXPIRE`.
- Post-commit code calls `redis.delete("course:" + id)` without notifying sibling L1 JVMs.

The team proposes replacing everything with `@Cacheable(cacheNames="course")` directly on `CourseService.read()` plus:

~~~yaml
spring:
  cache:
    type: redis
  data:
    redis:
      timeout: 200ms
~~~

They claim this "separates infrastructure from business logic", so keys, `sourceVersion`, and cross-JVM invalidation need no changes.

**Questions:**

1. List at least six defects in the original design and their fixes.
2. Which decisions belong to domain policy, application orchestration, and Redis/Caffeine infrastructure?
3. How can `CourseCachePort` be unit-tested independently of Redis?
4. What key fits tenant/locale/schema-scoped public metadata? Should permission DTOs share that key?
5. If L1 loads a 110-second-old value from Redis, what is L1's maximum allowed TTL?
6. Why can putting `@Cacheable` on a method containing authorization leak data?
7. How can requests requiring `requiredMinVersion=43` be handled via `condition` vs. a port?
8. Why do separate Redis and Caffeine `CacheManager` beans not form a two-tier pipeline automatically?
9. If a writer commits v43 while an old loader reads replica v42, why is Redis `DEL` insufficient?
10. During a Redis outage, why is falling back all 12,000 GET/s straight to the DB dangerous?
11. Propose a rollout checklist, eight metrics, and six tests proving the refactor works.

### 24.1. Suggested Solutions

**1.** Keys miss tenant/locale, auth can skip on hits, Redis APIs leak into services, `SET`+`EXPIRE` is non-atomic, `sourceVersion` is absent, sibling L1s stay uninvalidated, replica lag triggers stale fills, and provider errors/fallbacks lack budgets. Dropping in one annotation fixes none of these contracts.

**2.** Domain: freshness, permissions, result eligibility; application: read/put/invalidate flow, `requiredMinVersion`, coordination; infrastructure: Redis/Caffeine beans, serializers, physical TTLs, `maxSize`, connection timeouts, retries/metrics.

**3.** Port exposes `find/put/invalidate` returning `Optional<CachedCourse>`; unit-test policy with fake cache + fixed clock, and test Redis/Caffeine semantics separately on real providers.

**4.** Example `course-public:v4:tenant=17:locale=vi:id=735`. Never share with private/permission-sensitive views; always run authorization regardless of hit.

**5.** At most **10 seconds** under the 120s hard max age (or less for clock/provider margins). Setting a 30s L1 TTL uncapped breaches the deadline.

**6.** Cache hits skip the method body and any authorization inside it. Place auth ahead of the cached facade/port, and avoid sharing cached permission results without strict freshness.

**7.** With annotations, `condition="#requiredMinVersion == null"` bypasses eventual caches while origin queries enforce the version. With ports, `mayUseCache`/`mayServe` pair explicitly with version-enforcing origin routing.

**8.** Two `CacheManager` beans do not compose L1→L2 lookup/write-through. You need a decorator or cache implementation owning flow, TTLs, and invalidation.

**9.** `DEL` leaves an empty key that slow loaders can overwrite with v42 and fresh TTLs. Use version/generation fencing, fresh origin reads, and conditional publishing.

**10.** Cache outages convert 12,000 GET/s into DB reads/s, exhausting pools and CPU. Enforce bulkheads, deadlines, bounded concurrency, and business-appropriate failure policies.

**11.** Metrics: L1/L2 hits/misses, origin loads, Redis RTT/errors, payload bytes, API p95/p99, DB pool wait/QPS, stale responses, invalidation lag, rejected stale fills. Tests: tenant isolation, auth on hit, hard deadlines, `minVersion`, Redis outage, multi-JVM L1 invalidation, DB rollback, replica lag, stale fills, Spring proxy, schema migration.

## 25. Pre-Decoupling Checklist for Cache Infrastructure

~~~text
Has the domain defined which data is cacheable and its freshness bounds?
Are Redis TTLs and L1 TTLs capped by hard business deadlines?
Do business services still import RedisTemplate/Caffeine unnecessarily?
Do cache ports express business intent rather than Redis commands?
Do domain policies have unit tests free of Spring context and Redis?
Do cache keys include tenant, locale, projection, and schema version?
Does authorization execute on both cache hits and cache misses?
Do permission decisions have their own freshness/security SLOs?
Are NOT_FOUND, cache misses, and cache/origin errors separated?
Do adapters serialize values with sourceVersion/loadedAt/hardExpiresAt?
Are Redis puts atomic with TTL, avoiding zero/negative TTLs?
Do cache put paths enforce version/generation fences where required?
Can lagging-replica loaders overwrite after DB commit/invalidation?
Can source adapters satisfy requiredMinVersion/commit watermarks?
Does Caffeine L1 preserve hard freshness when populated from Redis L2?
Must Redis DELs fan out to all L1 instances?
Do DB transactions and cache invalidation use after-commit/outbox properly?
Are invalidation consumers idempotent with retries/DLQs/reconciliation?
Does @Cacheable sit on an appropriate facade without skipping auth?
Can Spring self-invocation bypass caching interceptors?
Does @Cacheable sync=true conflict with unless in configuration?
Do CacheManager/CacheResolver pick Caffeine vs. Redis unambiguously?
Is CompositeCacheManager mistakenly assumed to be a multi-tier cache?
Do ConfigurationProperties validate TTL, maxSize, and timeouts?
Are secrets, TLS, and Redis endpoints kept out of source code?
Are schema-versioned rolling deployments and rollbacks planned?
Can disabling the cache feature flag overload the DB or break consistency?
Are TTL reductions applied to existing keys or handled via migration?
Do metrics cover hits/misses, bypasses, stale reads, Redis RTT, DB QPS, API p99?
Do metrics and logs avoid full-key/userId/tenant high cardinality?
Have domain fakes, Redis integration, and Caffeine TTL/eviction been tested?
Have auth-on-hit, replica lag, stale fills, and multi-JVM flows been tested?
Are origin capacity, bulkheads, and circuit breakers defined for outages?
Does rollout have canaries, baselines, abort thresholds, and clear owners?
~~~

**Remember:** **Separating cache infrastructure from business rules** goes far beyond moving Redis hosts and TTLs into `application.yml`. Domain logic must own **permissions, correctness, and freshness rules**; applications coordinate **when to query origins, accept caches, publish, or invalidate**; and Spring/Caffeine/Redis adapters handle **key encoding, serializers, physical TTLs, `maxSize`, connections, retries, and metrics**. Use `@Cacheable` when policies are simple, and **explicit cache ports/decorators** for multi-tiering, `sourceVersion`, hard deadlines, error policies, and concurrency control. Good architecture lets you swap providers without changing business outcomes, while still enforcing **scoped keys, commit-aligned invalidation, stale-fill defenses, stampede bounds, and p95/p99 + origin-load telemetry**.
