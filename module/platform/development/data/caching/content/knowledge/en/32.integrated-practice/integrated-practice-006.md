# Coalescing Concurrent Requests and Verifying Source Load Reduction

> **Module:** DATA_CACHING · **Chapter:** Integrated Practice

An online learning platform opens enrollment for a very popular course. Within the first few minutes, the course detail API hits 8,000 requests/second. Redis and PostgreSQL stay up, yet cache keys for some requests are non-canonical, multiple JVMs miss the same key together after TTL expiry, and every request calls the database directly. The database executes thousands of identical queries; p99 jumps from 35 ms to over 1 second. The team increases Redis capacity, yet source load stays high because concurrent cache misses occur simultaneously across multiple application instances.

In this lab, we build a measurable read path:

1. Build **semantically accurate cache keys** so truly equivalent requests share a single entry.
2. Use **Caffeine L1** to absorb repeated reads inside each JVM.
3. Use **Redis L2** to share cached values across JVMs.
4. Use **single-flight** to coalesce concurrent loads for the same key inside a JVM.
5. Use **global/group bulkheads** to bound source load when many distinct keys miss together.
6. Use TTL jitter, invalidation, and version fencing to preserve freshness.
7. Measure source loads, concurrency, latency, hit ratio, and correctness before and after.
8. Run controlled tests and a representative load test proving database load reduction.

This is an integrated lab for the **DATA_CACHING** module: learn to design caches that cut latency and data source load while controlling correctness, freshness, and capacity; practice cache keys, TTL, eviction, invalidation, cache stampede protection, and distributed caching; apply Caffeine, Redis, and Spring Cache; and measure operational effectiveness.

## 1. Desired Outcomes

After this lesson, you will be able to:

- Describe the request path from HTTP endpoint through key factory, Caffeine L1, and Redis L2 to the database.
- Determine which requests may share keys and which must separate keys by tenant, locale, projection, filter, or revision.
- Implement per-key single-flight inside a JVM and distinguish it from total source load limits.
- Cap source concurrency with bulkheads, deadlines, and bounded queues/rejections.
- Structure Redis L2 so JVMs share values without confusing cache names, key prefixes, or serializers.
- Design TTL, jitter, source revisions, invalidation, and stale-fill protection.
- Write concurrency tests proving loaders actually coalesce rather than only testing sequential cache hits.
- Measure source load reduction via counters at the source boundary while tracking p95/p99, errors, freshness, and resource usage.
- Compare baseline vs. improved designs under identical workloads, cache states, and measurement windows.
- Make rollout/rollback decisions grounded in metrics and correctness.

## 2. Lab Context and Requirements

Assume the course management service exposes:

~~~http
GET /api/tenants/17/courses/735?locale=vi-VN&view=public
~~~

PostgreSQL is the data source. Popular courses are read heavily, while writes update titles, prices, publish statuses, or schedules.

### 2.1. Initial System State

| Component | Current Behavior |
| --- | --- |
| Spring Boot | 12 JVM instances |
| API | 8,000 GET/s during peak hours |
| PostgreSQL | Every cache miss runs the course detail query |
| Cache | No unified L1/L2 or non-canonical keys |
| TTL | Inconsistent across call sites |
| Invalidation | Some writers clear only local caches |
| Observability | Only overall API latency and total DB CPU |

### 2.2. Practice Targets

The thresholds below are **assumed lab targets**, not default SLOs for every system:

| Metric | Assumed Baseline | Post-Optimization Target |
| --- | ---: | ---: |
| Source reads/s for this workload | 8,000 | Under 500 at steady state |
| API p95 | 180 ms | Under 50 ms |
| API p99 | 900 ms | Under 120 ms |
| Max source loads same key/JVM | Hundreds | 1 |
| Max source loads per JVM total | Unbounded | 24 |
| Stale responses after publish | Unmeasured | 0 in correctness tests |
| Tenant/locale collisions | At risk | 0 |
| In-flight/permit leaks | Unmeasured | 0 after tests |

Never declare success solely because source QPS dropped. A system can lower DB load by returning stale data or leaking across tenants; that is a **failure**.

### 2.3. Scope of Assumptions

- One HTTP request in this lab needs one course detail lookup; real systems may read many cache keys.
- One source loader runs one query in the simple calculation; real loaders may issue multiple SQL statements or retries.
- TTL is not the sole freshness guarantee; writes/invalidation and source revisions govern which data may be served.
- Single-flight inside one JVM does not guarantee one loader across all 12 JVMs.

## 3. Target Architecture

~~~mermaid
flowchart TD
    Client["HTTP clients"] --> API["Spring Boot API"]
    API --> Auth["Authenticate / authorize"]
    Auth --> Key["Canonical key factory"]
    Key --> L1["Caffeine L1"]
    L1 -->|"MISS"| SF["Local single-flight"]
    SF --> L2["Redis L2"]
    L2 -->|"MISS / valid error policy"| Bulk["Source bulkhead"]
    Bulk --> DB["PostgreSQL"]
    DB --> Validate["Validate revision / projection"]
    Validate --> L2
    L2 --> L1
    L1 --> API
    Writer["Course writer"] --> DB
    Writer --> Outbox["Transactional outbox"]
    Outbox --> Invalidate["Versioned invalidation"]
    Invalidate --> L2
    Invalidate --> L1
    API --> Metrics["Metrics / traces"]
    SF --> Metrics
    Bulk --> Metrics
~~~

**Note on ordering:** the diagram shows a conceptual flow. In implementation, single-flight can wrap both L2 lookup and source fallback so callers on the same JVM do not execute duplicate Redis GETs/source loads for a cold L1 key. Clearly specify which boundary owns the flight and what result is shared.

### 3.1. Role of Each Layer

| Layer | Role | Should Not Bear Sole Responsibility For |
| --- | --- | --- |
| Key factory | Defines representation identity | Authorization |
| Caffeine L1 | Cuts latency and Redis reads within one JVM | Automatic sync across pods |
| Single-flight | Coalesces concurrent same-key computations inside a JVM | Bounding all keys / whole cluster |
| Redis L2 | Shares cache values across instances | Auto-classifying query groups without app instrumentation |
| Bulkhead | Bounds source load | Guaranteeing cache correctness |
| PostgreSQL | Source of truth | Absorbing unbounded fallback |
| Outbox/invalidation | Emits durable change signals | Instantaneous propagation to all L1s |
| Metrics/tracing | Proves impact and aids diagnosis | Replacing correctness tests |

### 3.2. Why Not Just Use a Single `@Cacheable`?

Spring Cache abstraction simplifies cache-aside, yet this lab requires explicit visibility and control over:

- L1 hits vs. L2 hits.
- Redis timeouts vs. cache misses.
- Source loader starts vs. cache lookup misses.
- Single-flight vs. bulkheads.
- Invalidation carrying source revision/generation.

`@Cacheable(sync=true)` can work if the provider supports the needed semantics, yet **never assume** the annotation creates a Caffeine L1 → Redis L2 pipeline or cross-JVM distributed locks. This lab uses an explicit facade to keep boundaries clear, then connects to Spring Cache near the end.

## 4. Define Keys Properly Before Optimizing

A key can be shared only when every input affecting the output matches. In this example:

~~~text
tenantId
courseId
locale
projection
source generation/revision requirement
~~~

Logical key:

~~~text
course-detail:v5:t17:c735:locale=vi-VN:projection=public:g43
~~~

Never put raw emails, tokens, or session IDs in keys. For sensitive tenant identifiers, use managed aliases or policy-compliant key structures.

### 4.1. Java Record as an Immutable Key

~~~java
public record CourseCacheKey(
    long tenantId,
    long courseId,
    String locale,
    String projection,
    long generation
) {}
~~~

Records provide component-based `equals()`/`hashCode()`. Canonicalize locale, projection, and defaults **before** constructing the key; never use mutable objects as keys.

### 4.2. Key Factory

~~~java
public final class CourseCacheKeyFactory {
    public CourseCacheKey create(
            long tenantId,
            long courseId,
            String locale,
            String projection,
            long generation) {
        String canonicalLocale =
            Locale.forLanguageTag(locale).toLanguageTag();
        String canonicalProjection =
            projection.trim().toLowerCase(Locale.ROOT);

        return new CourseCacheKey(
            tenantId,
            courseId,
            canonicalLocale,
            canonicalProjection,
            generation
        );
    }

    public String redisKey(CourseCacheKey key) {
        return "course-detail:v5:t" + key.tenantId()
            + ":c" + key.courseId()
            + ":l" + key.locale()
            + ":p" + key.projection()
            + ":g" + key.generation();
    }
}
~~~

Illustrative code; production must validate `tenantId`, `courseId`, and valid locales, cap lengths, and escape delimiters or encode components unambiguously. If Redis Cluster uses hash tags, choose tags based on multi-key atomicity needs and load distribution; avoid packing all keys under one massive tenant tag that creates a hot slot.

### 4.3. Testing Key Identity

~~~java
@Test
void keyMustSeparateTenantLocaleAndProjection() {
    CourseCacheKeyFactory factory = new CourseCacheKeyFactory();

    var a = factory.create(17, 735, "vi-VN", "public", 43);
    var same = factory.create(17, 735, "vi-vn", "public", 43);
    var otherTenant = factory.create(18, 735, "vi-VN", "public", 43);
    var otherLocale = factory.create(17, 735, "en-US", "public", 43);
    var privateView = factory.create(17, 735, "vi-VN", "private", 43);

    assertEquals(a, same);
    assertNotEquals(a, otherTenant);
    assertNotEquals(a, otherLocale);
    assertNotEquals(a, privateView);
}
~~~

This test covers illustrative dimensions. If responses also vary by currency, audience, feature policy, or filters, add them to identity and tests.

### 4.4. Authorization Runs Before Cache Lookup

Proper keys do not replace authorization. Requests must authenticate and verify permissions before returning L1/L2 hits. For private projections, verify keys carry full scope and policy; never let a shared cache hit skip mandatory permission checks.

## 5. Value Envelope: Separating Format, Source Revision, and Data Age

Cache values need metadata so readers know whether a value is servable:

~~~java
public record CacheEnvelope<T>(
    int formatVersion,
    String projectionSchema,
    long sourceRevision,
    long generation,
    Instant loadedAt,
    Instant hardExpiresAt,
    T value
) {}

public record CourseView(
    long id,
    String title,
    String status,
    long sourceRevision
) {}
~~~

`formatVersion` tracks codec/wire format; `projectionSchema` tracks DTO schema; `sourceRevision` tracks source version; `generation` tracks invalidation epoch. Each can evolve independently.

### 5.1. Validity Conditions for a Value

~~~text
tenant scope matches request
projection matches request
format/schema is supported by this reader
sourceRevision >= requiredMinRevision (if required)
generation == selected current generation
now < hardExpiresAt
semantic validation succeeds
~~~

If an entry fails any check, never return it as a HIT. Classify it as `EXPIRED`, `STALE`, `UNSUPPORTED_FORMAT`, `INVALID_ENVELOPE`, or `ERROR` so dashboards never lump everything into `MISS`.

### 5.2. Never Reset Age When Copying L2 to L1

If Redis returns an entry that is already 50 seconds old, Caffeine L1 must keep the exact same remaining hard deadline. Never apply a fresh 60-second L1 TTL that accidentally stretches data age to 110 seconds. Check `hardExpiresAt` in the envelope on every hit and cap physical TTL to remaining lifetime.

## 6. L1 Caffeine: Configuration and Stats

Basic configuration:

~~~java
Cache<CourseCacheKey, CacheEnvelope<CourseView>> l1 =
    Caffeine.newBuilder()
        .maximumSize(100_000)
        .expireAfterWrite(Duration.ofSeconds(20))
        .recordStats()
        .build();
~~~

The 20s TTL and 100,000 size are **lab settings**. Pick production settings from working set, object weight, heap headroom, GC behavior, and freshness contracts.

### 6.1. What to Measure on L1

- Hit/miss per cache family.
- Evictions and estimated entry count.
- Load success/failure and duration if using loading APIs.
- JVM heap, allocation rate, and GC pauses.
- L1 age/freshness at serve time.

`recordStats()` exposes per-instance statistics; it has no knowledge of tenant/category groups and does not measure Redis L2. Add instrumentation at the cache facade for group-level breakdowns.

### 6.2. L1 Must Be Bounded

Never use an unbounded map as a cache. When DTO sizes vary, consider `maximumWeight` and a `weigher` instead of `maximumSize` alone. Be careful not to invoke costly serializers on every hit just to weigh entries; use a fast, clearly defined estimator.

## 7. L2 Redis: Key Namespace, Serializer, and TTL

Redis L2 shares values across 12 JVMs. Example physical key:

~~~text
lp:course-detail:v5:t17:c735:lvi-VN:ppublic:g43
~~~

Serializers must agree across all readers/writers in namespace v5. Changing JSON field types, compression, or serializer defaults requires a versioned namespace or byte-tested compatibility contract.

### 7.1. Illustrative Spring Data Redis Configuration

~~~java
RedisCacheConfiguration v5Config =
    RedisCacheConfiguration.defaultCacheConfig()
        .computePrefixWith(name -> "lp:" + name + "::")
        .entryTtl(Duration.ofMinutes(2))
        .serializeValuesWith(
            RedisSerializationContext.SerializationPair
                .fromSerializer(v5Serializer));

Map<String, RedisCacheConfiguration> configs =
    Map.of("courseDetailV5", v5Config);

RedisCacheManager redisCacheManager =
    RedisCacheManager.builder(connectionFactory)
        .withInitialCacheConfigurations(configs)
        .build();
~~~

Skeleton configuration assuming `v5Serializer` and `connectionFactory` exist. Inspect real Redis keys after configuration because cache name prefixes and key expressions combine. Never assume `CompositeCacheManager` creates a read-through Caffeine L1 → Redis L2 pipeline.

### 7.2. Redis GET Outcomes

| Outcome | Meaning | Handling |
| --- | --- | --- |
| HIT | Bytes present and decoded/validated | Check hard age/revision, then return |
| MISS | Key does not exist | May load source within budget |
| ERROR | Timeout/connection/cluster error | Circuit breaker/fallback policy |
| UNSUPPORTED_FORMAT | Format unsupported by reader | Alert; do not decode blindly |
| INVALID_VALUE | Corrupt bytes/envelope | Scoped quarantine/evict; controlled fallback |

A Redis timeout does not prove the key is absent. Never count ERROR as MISS and distort hit ratios.

## 8. Single-Flight: Coalescing Same-Key Loads Within One JVM

Single-flight holds one active computation per key while concurrent callers wait for its result. It prevents 100 callers on the same JVM from launching 100 identical source loads.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant SF as Single-flight
    participant R as Redis
    participant DB as PostgreSQL
    A->>SF: cold key K
    SF->>R: GET K
    R-->>SF: MISS
    SF->>DB: one source load
    B->>SF: same K, join
    C->>SF: same K, join
    DB-->>SF: value v43
    SF->>R: conditional/versioned PUT
    SF-->>A: value v43
    SF-->>B: shared result
    SF-->>C: shared result
~~~

### 8.1. Illustrative Local Registry

~~~java
public final class SingleFlight<K, V> {
    private final ConcurrentHashMap<K, CompletableFuture<V>> flights =
        new ConcurrentHashMap<>();
    private final Consumer<K> onFollowerJoined;

    public SingleFlight(Consumer<K> onFollowerJoined) {
        this.onFollowerJoined = onFollowerJoined;
    }

    public V execute(K key, Callable<V> loader) throws Exception {
        CompletableFuture<V> mine = new CompletableFuture<>();
        CompletableFuture<V> existing = flights.putIfAbsent(key, mine);

        if (existing != null) {
            onFollowerJoined.accept(key);
            try {
                return existing.get();
            } catch (ExecutionException ex) {
                Throwable cause = ex.getCause();
                if (cause instanceof Exception e) throw e;
                if (cause instanceof Error e) throw e;
                throw new IllegalStateException(cause);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw ex;
            }
        }

        try {
            V result = loader.call();
            mine.complete(result);
            return result;
        } catch (Throwable error) {
            mine.completeExceptionally(error);
            if (error instanceof Exception e) throw e;
            if (error instanceof Error e) throw e;
            throw new IllegalStateException(error);
        } finally {
            flights.remove(key, mine);
        }
    }
}
~~~

This skeleton teaches state management and is not production-complete: add waiter deadlines, cancellation isolation, metrics, reentrancy protection, bounded executors, source bulkheads, and version fencing. The loader must **finish writing the cache or confirm publish policy before completing/cleaning up the flight**; otherwise a request arriving in the gap between cleanup and cache put starts a second loader.

Imports needed: `java.util.concurrent.*` and `java.util.function.Consumer`; unrelated imports are omitted.

### 8.2. Checking Cache Before and Inside the Flight

Practical flow:

~~~text
1. Authenticate/authorize.
2. Build canonical key K.
3. Read L1; if valid HIT -> return.
4. Enter single-flight(K).
5. Leader rechecks L1 (another request may have just filled it).
6. Leader reads Redis L2; if valid HIT -> fill L1 with remaining hard age -> return.
7. On L2 MISS, acquire source bulkhead permit.
8. Load authoritative source; validate tenant/revision/status.
9. Publish Redis value conditionally for active generation.
10. Fill L1 with remaining hard age.
11. Complete shared result; remove flight in finally.
~~~

Rechecking L1/L2 after becoming leader avoids redundant source loads if another thread filled the key right before the leader started. Specify behavior on Redis ERROR explicitly (fallback vs. fail per policy); never default every Redis error to MISS.

### 8.3. Caffeine `get(mappingFunction)`

Caffeine synchronous `Cache.get(key, mappingFunction)` coalesces per-key computations per provider semantics. You can use it instead of a custom registry if its contract fits. However, it does not limit concurrent source loads across **distinct keys**, nor does it provide distributed single-flight across 12 JVMs. Test on your exact version/provider.

### 8.4. Spring `@Cacheable(sync=true)`

`@Cacheable(sync=true)` asks the provider to synchronize same-key misses according to provider capabilities. It requires invocation through a Spring proxy, proper CacheManager setup, and real integration testing. It does not guarantee a single load cluster-wide across Redis Cluster or build an L1/L2 cascade.

## 9. Global and Group Bulkheads: Protecting the Source When Many Keys Miss

Per-key single-flight does not protect the DB when thousands of distinct keys go cold together. Add limits:

~~~text
per-key active loaders <= 1
per-group active loaders <= 8
global source loaders per JVM <= 24
bounded queue <= 100 leaders
wait deadline <= remaining request budget
~~~

Numbers are lab settings. `global=24` per JVM across 12 JVMs allows up to 288 cluster-wide source loads. If the database needs a hard global cap, design cluster-level capacity allocation/coordination or scale per-instance budgets against max autoscaling replicas.

### 9.1. Illustrative Semaphore Bulkhead

~~~java
public final class SourceBulkhead {
    private final Semaphore permits;

    public SourceBulkhead(int maxConcurrent) {
        this.permits = new Semaphore(maxConcurrent);
    }

    public <T> T execute(
            Duration maxWait,
            Callable<T> sourceCall) throws Exception {
        boolean acquired = permits.tryAcquire(
            maxWait.toMillis(), TimeUnit.MILLISECONDS);
        if (!acquired) {
            throw new SourceCapacityExceededException();
        }
        try {
            return sourceCall.call();
        } finally {
            permits.release();
        }
    }
}
~~~

`SourceCapacityExceededException` is an application-defined error. Production should use remaining request deadline instead of a fixed timeout, plus explicit queue/reject/stale policies. Permits must always release in `finally`, even if the source throws or cancels.

### 9.2. Only Leaders Hold Permits

Order:

~~~text
Request -> single-flight registry -> leader -> bulkhead -> source
                               \-> followers wait
~~~

Never force every follower to acquire a source permit before joining. If 100 same-key callers hold 100 permits, the bulkhead starves other keys while only one source query actually runs.

### 9.3. Group Caps

One category may span thousands of keys (pages/sorts/filters). Per-key single-flight coalesces within one key; group caps bound total concurrent loaders for that dependency group. Group classifiers must use enums/typed query classes—never create metric labels from raw queries or users.

## 10. TTL Jitter and Cache Refresh

Synchronized TTLs create expiry cliffs. Add jitter to stagger expirations:

~~~java
Duration ttlWithJitter(Duration base, double jitterFraction) {
    long baseMillis = base.toMillis();
    long spread = (long) (baseMillis * jitterFraction);
    long offset = ThreadLocalRandom.current()
        .nextLong(-spread, spread + 1);
    return Duration.ofMillis(Math.max(1, baseMillis + offset));
}
~~~

For example, a 120s base TTL with ±10% jitter yields 108–132s. This jitters physical retention; maintain a **hard freshness deadline** in the envelope so added jitter never exceeds the committed hard age.

### 10.1. TTL and Invalidation Solve Different Problems

- TTL bounds max age under policy when no events arrive.
- Invalidation signals known updates.
- Source revision/generation stops old loaders from overwriting after invalidation.
- Single-flight cuts duplicate loads during a miss burst.
- Bulkheads cap concurrent loads across distinct keys.

Never use long TTLs in place of invalidation when the business requires prompt update visibility.

## 11. Invalidation and Version Fencing

Suppose reader A loads course revision 42 and pauses. Writer B commits revision 43 and emits an invalidation event, then A resumes and writes 42 into the cache. Without a generation/version fence, `DEL K` alone lets the stale snapshot re-enter.

~~~mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as PostgreSQL
    participant W as Writer
    participant C as Cache
    A->>DB: Read course revision 42
    DB-->>A: v42, pause before publish
    W->>DB: Commit revision 43
    W->>C: Advance generation to 8
    A->>C: Attempt publish v42 under generation 7
    C-->>A: Reject stale publish
~~~

### 11.1. Writer Uses Transactional Outbox

~~~sql
BEGIN;

UPDATE course
SET title = :title,
    source_revision = source_revision + 1
WHERE tenant_id = :tenant_id
  AND id = :course_id;

INSERT INTO outbox_event(event_id, event_type, aggregate_id, payload)
VALUES (:event_id, 'CourseChanged', :course_id, :payload);

COMMIT;
~~~

Illustrative SQL. The outbox event commits in the same transaction as the domain update; consumers retry if Redis/L1 notifications fail. Outbox **does not** make every cache update instantaneously, so monitor consumer lag and enforce freshness/version policies on read.

### 11.2. Invalidation Event

~~~json
{
  "eventId": "evt-opaque-1008",
  "eventType": "CourseChanged",
  "tenantId": 17,
  "courseId": 735,
  "sourceRevision": 43,
  "occurredAt": "2026-12-05T04:00:00Z"
}
~~~

Illustrative payload; production needs schema version, authentication/trust boundaries, deduplication, and retention rules. Keep raw emails/tokens out of events. Consumers must handle duplicates/out-of-order arrivals without regressing generations.

### 11.3. Versioned Keys Instead of Delete-Only

Suppose course 735's current generation is 8:

~~~text
course-detail:v5:t17:c735:lvi-VN:ppublic:g8
~~~

When the writer advances generation to 9, new readers query `g9`. An old loader carrying `g8` can write only to `g8`; readers selecting `g9` ignore it. Old keys linger until TTL expiry, requiring memory/retention budgets. The active generation pointer needs a monotonic source of truth/version; never reset it backward during code rollbacks.

### 11.4. Conditional Publish

Concept:

~~~text
publish(candidate):
  read/check active generation and required source revision
  if candidate.generation != activeGeneration:
      reject stale fill
  if candidate.sourceRevision < requiredMinRevision:
      reject stale fill
  atomically publish only if conditions still hold
~~~

Checks and writes must execute without a TOCTOU gap (e.g., Lua/Redis Functions on co-slotted keys, or immutable versioned keys + authoritative pointers). Reading generation and issuing PUT in two non-atomic round trips can race in between. Redis atomicity does not span PostgreSQL; source revisions still come from the trusted source.

### 11.5. Mandatory Invalidation Race Test

~~~text
1. Loader A reads source v42 and blocks before publish.
2. Writer commits v43 and outbox advances generation 8.
3. Reader B requests minRevision=43 and obtains v43.
4. Release A; it attempts to publish v42/generation7.
5. Assert stale publish rejected.
6. Assert subsequent reads cannot select v42.
~~~

This proves the exact race. Also test duplicate events, out-of-order events, Redis timeouts, and replica lag; happy paths alone are insufficient.

## 12. Redis L2 and Multiple JVMs

Local single-flight caps same-key source loads at one **per JVM**. Across 12 independent JVMs, one cold key can still launch up to 12 local leaders if all miss Redis simultaneously. Redis L2 shares values once published, yet does not coalesce simultaneous GETs.

### 12.1. Levels of Guarantees

| Mechanism | Scope | Main Guarantee |
| --- | --- | --- |
| Caffeine `get(key, loader)` | One cache instance/JVM | Coalesces per provider semantics |
| Local single-flight map | One JVM | One in-flight computation per key |
| Redis L2 | Multiple JVMs reading same value | Shared cached value |
| Redis lease/lock | Multiple JVMs via shared coordinator | Limits duplicate leaders |
| Per-JVM source bulkhead | One JVM | Bounds local source concurrency |
| Cluster-wide source budget | Entire fleet | Bounds total source load with proper coordinator |

Never call local single-flight "cluster-wide exactly once."

### 12.2. Distributed Leases Have Trade-Offs

A common pattern:

~~~text
SET lock:{keyDigest} ownerToken NX PX leaseMillis
~~~

Only the owner runs the source load; waiters poll with backoff or await notification, bounded by request deadline. On release, use atomic compare-and-delete so only the current owner deletes the lock:

~~~lua
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
else
    return 0
end
~~~

`ownerToken` must be unique and random per acquisition. Never run unconditional `DEL lock`, because an expired lease may now belong to a new owner.

### 12.3. Leases Do Not Prevent Stale Writes by Themselves

~~~text
A acquires lease, reads v42, then pauses.
Lease expires.
B acquires lease, reads and publishes v43.
A resumes and attempts to publish v42.
~~~

Compare-and-delete protects only lock release. Blocking A from writing v42 requires a fencing token/epoch/sourceRevision checked at publish time. A random owner token is not a monotonic fencing token. If Redis failover can regress sequences, build reliable recovery protocols; never assume a bare `INCR` is durable/linearizable across all failover topologies.

### 12.4. When Is a Distributed Lock Unnecessary?

If duplicate source loads during a miss burst fit comfortably within the source budget, local single-flight + per-instance bulkheads are simpler and more resilient. Add distributed coordination only when:

- A single key is very expensive and many JVMs miss together.
- Source capacity cannot absorb worst-case fleet leaders.
- Substantial duplicate cross-instance loads are actually measured.
- Owner/fencing/timeout/failover tests and operational costs are acceptable.

Distributed locks add contention, latency, lease-expiry races, and failure modes; never add them merely because "a distributed cache needs locks."

## 13. Integrated Facade: A Testable Read Path

An interface decouples services from Caffeine/Redis details:

~~~java
public interface CourseCacheFacade {
    CourseView get(CourseCacheKey key, long requiredMinRevision);
}

public interface CourseSource {
    CourseView load(CourseCacheKey key);
}

public interface L2CourseCache {
    Optional<CacheEnvelope<CourseView>> get(CourseCacheKey key);
    boolean putIfCurrent(
        CourseCacheKey key,
        CacheEnvelope<CourseView> value);
}
~~~

Lab contracts. `putIfCurrent` denotes fenced conditional publishing; real implementations must be atomic per the consistency contract, never non-atomic check-then-set.

### 13.1. Facade Pseudocode

~~~text
get(key, minRevision):
  authorize already completed by caller

  l1Result = L1.get(key)
  if valid(l1Result, minRevision):
      record L1 HIT
      return value

  return singleFlight.execute(key):
      recheck L1
      if valid:
          return value

      l2Result = Redis.GET(key)
      classify HIT / MISS / ERROR / INVALID
      if valid(l2Result, minRevision):
          L1.put(value, remainingHardAge)
          return value

      acquire source bulkhead permit using remaining deadline
      sourceValue = source.load(key)
      validate sourceValue and minRevision
      envelope = create with current generation and hard deadline
      if L2.putIfCurrent(key, envelope):
          L1.put(envelope, remainingHardAge)
          return sourceValue
      else:
          reread current generation/value or retry boundedly
~~~

Pseudocode defining responsibilities; real code adds typed outcomes, timeout/error paths, sourceRevision lookups, retry budgets, executors, and metrics. On Redis ERROR, follow policy for fallback rather than defaulting all traffic straight to DB loads.

### 13.2. Rechecking Cache Inside the Leader

A request can miss L1 and wait on scheduling before becoming leader. Meanwhile, another request may fill L1/Redis. The leader should recheck caches per contract to avoid redundant source loads. Test the exact race: A misses, B fills, A enters loader; A must not call the source if B's value is valid.

### 13.3. When Publish Is Rejected Due to Generation Change

Never return the stale candidate just because the source query succeeded. Re-read the current value or reload within budget; if the request deadline expires, return a consistency/timeout error per API contract. Never loop retries endlessly while writers continuously update.

## 14. Spring Integration and `@Cacheable(sync=true)`

When using Spring Cache for a single tier:

~~~java
@Cacheable(
    cacheNames = "courseDetailV5",
    key = "@courseCacheKeyFactory.redisKey(#key)",
    sync = true
)
public CourseView loadCourse(CourseCacheKey key) {
    return repository.loadCourse(
        key.tenantId(), key.courseId(), key.locale());
}
~~~

Assumes `CourseCacheKeyFactory` is exposed as bean `courseCacheKeyFactory`; verify SpEL expressions against your real setup. `sync=true` depends on the cache provider and never guarantees cross-JVM distributed single-flight. Calls must go through the Spring proxy; self-invocation bypasses caching advice.

### 14.1. When to Prefer an Explicit Facade Over Annotations

- Separate L1/L2 metrics and error outcomes are required.
- Controlled fallbacks on Redis failures are required.
- Version/generation fencing on publish is required.
- Group/global bulkheads and deadlines are required.
- Cross-tier race testing is required.

Annotations shine when logic is simple and provider contracts suffice. Spring Cache can back an internal adapter; avoid stuffing complex consistency policies into SpEL or annotation flags.

### 14.2. Never Let Cache Hits Skip Authorization

If authorization lives inside a `@Cacheable` method and hits skip the body, permissions go unchecked. Keep authentication/authorization in a layer that always executes; include representation-affecting scopes in keys. Test cross-tenant/cross-user access against warmed caches.

## 15. Controlled Single-Flight Testing

Concurrency tests must control when callers start and when the source finishes. Never use `Thread.sleep()` hoping threads overlap.

### 15.1. Latched Fake Source

~~~java
public final class GateCourseSource {
    private final CountDownLatch entered = new CountDownLatch(1);
    private final CountDownLatch release = new CountDownLatch(1);
    private final AtomicInteger starts = new AtomicInteger();

    public CourseView load(CourseCacheKey key) {
        starts.incrementAndGet();
        entered.countDown();
        try {
            if (!release.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("source gate timeout");
            }
            return new CourseView(
                key.courseId(), "Redis cơ bản", "PUBLISHED", 43);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("source interrupted", ex);
        }
    }

    public boolean awaitEntered() throws InterruptedException {
        return entered.await(5, TimeUnit.SECONDS);
    }

    public void release() {
        release.countDown();
    }

    public int starts() {
        return starts.get();
    }
}
~~~

Key imports: `CountDownLatch`, `TimeUnit`, `AtomicInteger`. The fake source uses a timeout so tests fail fast rather than hanging if assertions break; still call `release()` in `finally`.

### 15.2. 32 Concurrent Callers for One Key

~~~java
@Test
void sameColdKeyStartsOneLoaderAndCompletesEveryCaller() throws Exception {
    int callers = 32;
    ExecutorService pool = Executors.newFixedThreadPool(callers);
    CountDownLatch ready = new CountDownLatch(callers);
    CountDownLatch start = new CountDownLatch(1);
    CountDownLatch followersJoined = new CountDownLatch(callers - 1);
    GateCourseSource source = new GateCourseSource();
    SingleFlight<CourseCacheKey, CourseView> singleFlight =
        new SingleFlight<>(key -> followersJoined.countDown());
    CourseCacheKey key =
        new CourseCacheKey(17, 735, "vi-VN", "public", 8);
    List<Future<CourseView>> futures = new ArrayList<>();

    try {
        for (int i = 0; i < callers; i++) {
            futures.add(pool.submit(() -> {
                ready.countDown();
                if (!start.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("start gate timeout");
                }
                return singleFlight.execute(key, () -> source.load(key));
            }));
        }

        assertTrue(ready.await(5, TimeUnit.SECONDS));
        start.countDown();
        assertTrue(source.awaitEntered());
        assertTrue(followersJoined.await(5, TimeUnit.SECONDS));
        assertEquals(1, source.starts());

        source.release();
        for (Future<CourseView> future : futures) {
            CourseView value = future.get(5, TimeUnit.SECONDS);
            assertEquals(735, value.id());
            assertEquals(43, value.sourceRevision());
        }
        assertEquals(1, source.starts());
    } finally {
        source.release();
        start.countDown();
        futures.forEach(f -> f.cancel(true));
        pool.shutdownNow();
        assertTrue(pool.awaitTermination(5, TimeUnit.SECONDS));
    }
}
~~~

JUnit 5 example using Section 8's `SingleFlight` with the `onFollowerJoined` hook. Remaining imports: `ExecutorService`, `Executors`, `Future`, `List`, `ArrayList`, `CountDownLatch`, `TimeUnit`, `assertTrue`, `assertEquals`. The test ensures all callers share the registry and holds the leader in-flight until all 31 followers have joined. The callback only counts down a latch without logging or blocking.

### 15.3. Conditions for a Meaningful Test

- Cache starts cold; key absent from L1/L2.
- Executor has enough workers so all callers pass the start gate concurrently.
- Source loader actually remains held in-flight while followers arrive.
- Test counts source starts **inside the source boundary**, not facade calls.
- All futures resolve within a timeout.
- Flight registry cleans up after both success and failure.
- Separate test with distinct keys catches accidental global locks serializing the entire cache.

Omitting `followersJoined` and checking only `starts=1` can pass spuriously when late callers simply hit the finished cache. The hook proves genuine **in-flight joining**.

### 15.4. Testing Multiple Keys Concurrently

~~~text
K1: 20 callers -> one leader
K2: 20 callers -> one leader
K3: 20 callers -> one leader

Expected:
  source starts per key <= 1
  K1/K2/K3 can overlap within global bulkhead
  one slow key does not block unrelated keys
~~~

Do not check loader counts alone; verify distinct keys progress concurrently while permits remain.

## 16. Testing Bulkheads and Fairness

Per-key single-flight does not prevent 1,000 distinct keys from launching 1,000 source loads. Stage multiple cold keys with a source gate holding accepted loads concurrently:

~~~text
64 distinct keys
64 concurrent callers
global source cap = 8
source fake blocks accepted calls

Assert:
  peak global active == 8 (test reached the cap)
  active never exceeds 8
  remaining calls are queued/rejected by policy
  after release, active returns to 0
  permits can be acquired by a later request
~~~

Testing with only 4 workers against cap=8 always satisfies `peak<=8` without testing saturation. Apply pressure **exceeding the cap** and prove the cap is reached.

### 16.1. Permit-Leak Test

~~~text
1. Fill all 8 permits with blocked source loads.
2. Make one loader throw.
3. Assert active count decreases.
4. Assert a new loader can acquire the released permit.
5. Complete remaining loads.
6. Assert active=0 and all permits returned.
~~~

### 16.2. Cross-Group Fairness Test

Keep one hot key/group hammering requests while sending a request for another critical key. If policy requires fairness, the second key must acquire a permit within deadline. Monitor wait durations and rejections by **group class**; low total source concurrency alone does not prove critical keys avoid starvation.

### 16.3. Deadlines and Bounded Queues

Never queue cold-key leaders unboundedly. Test queue capacity, max wait, rejected count, and deadline propagation. Once a request's deadline expires, never start an expensive source query just to finish after the client gave up.

## 17. Testing L1/L2 Across Every Branch

| Scenario | L1 | Redis L2 | Source | Expectation |
| --- | --- | --- | --- | --- |
| Warm hit | HIT | Not called | Not called | L1 returns quickly |
| L1 cold, L2 warm | MISS | HIT | Not called | Fill L1 with remaining hard age |
| Both cold | MISS | MISS | One leader within scope | Fill L2 then L1 |
| Redis timeout | MISS | ERROR | Per fallback policy | Do not count ERROR as MISS |
| Invalid bytes | MISS | INVALID_VALUE | Bounded fallback | Alert and quarantine right scope |
| Hard-expired envelope | Physically present | Physically present | Load/reject per policy | Never serve stale |
| Generation changed | Stale entry | Stale entry | Recheck/fence | Never select old generation |
| L1 stale, L2 fresh | STALE | HIT | Not called | Replace L1 preserving age |
| L1 fresh, L2 evicted | HIT | Not needed | Not called | Valid L1 still serves |

Tests must observe actual Redis command counts, not just facade `get()` calls. On L1 HIT, Redis command count stays flat. On L2 HIT, source loader count stays flat.

### 17.1. Testing Cache Errors

A Redis connection timeout is not a key miss. On `ERROR`, you can:

- Fail the request fast per policy.
- Fall back to the source if the bulkhead has capacity.
- Use stale-if-error only for permitted families before hard deadline.

Never allow unbounded fallback for every request when Redis goes down; that converts a cache outage into a database outage.

### 17.2. Testing Negative Caching

Cache `NOT_FOUND` only when the source confirms non-existence and policy allows it. `TIMEOUT`/`SOURCE_UNAVAILABLE` are not negative results. Test creating a course after negative caching and verify invalidation surfaces the new value.

## 18. Measuring Baseline and Post-Optimization Results

Measure before adding mechanisms, then measure each addition so you know which layer delivered each gain.

### 18.1. Three Experimental Runs

| Run | Configuration | Goal |
| --- | --- | --- |
| A — baseline | Uncached or uncoalesced cache misses | Measure initial source demand and latency |
| B — L1/L2 | Caffeine + Redis without single-flight | Measure steady-state hits and miss storms |
| C — integrated | L1/L2 + single-flight + bulkhead + invalidation | Measure duplicate-load drop and peak cap |

Keep workload, key distribution, source dataset, JVM count, request deadlines, and warmup/measurement durations identical. Never compare a warm-cache run against a cold-cache run.

### 18.2. Place Counters at Exact Boundaries

~~~text
http_requests_total
cache_l1_lookup_total{outcome}
cache_l2_lookup_total{outcome}
singleflight_leader_started_total
singleflight_follower_join_total
source_loader_started_total
source_query_total
source_loader_inflight
source_bulkhead_rejected_total
source_pool_wait_seconds
cache_stale_publish_rejected_total
cache_invalidation_lag_seconds
~~~

Names are suggestions. Never put raw keys, emails, user IDs, or dynamic tenant IDs in metric labels. Use bounded cache families, tiers, outcomes, query classes, and group classes.

### 18.3. Metric Definitions

**End-to-end cache hit ratio** in a single-lookup L1 → L2 model:

\[
h_{end}=\frac{L1Hits+L2Hits}{EligibleLookups}.
\]

With L1 hit ratio \(h_1\) and conditional L2 hit ratio \(h_2\):

\[
h_{end}=h_1+(1-h_1)h_2.
\]

**Source load reduction** against baseline:

\[
Reduction=1-\frac{SourceLoads_{after}}{SourceLoads_{baseline}}.
\]

Compare only within identical workloads/windows and semantics. If the "after" run rejects more requests, report **offered/admitted/successful requests**; never claim load reduction as a win if it came from dropping users.

**Coalescing ratio** in an equivalent window:

\[
Coalescing=1-\frac{SourceLoaderStarts}{EligibleColdLoadRequests}.
\]

This is approximate; document how retries, fallbacks, negative caches, and errors are treated. Track follower joins vs. leader starts separately.

### 18.4. Measuring Latency Properly

- API p50/p95/p99: entire request path.
- L1 lookup duration: L1 operation only.
- Redis client duration: includes client/network round trip.
- Source loader duration: loader DB work.
- Follower wait duration: time waiting for shared computation.
- DB pool wait: connection acquisition wait.

Never sum overlapping parent/child durations. Never average per-pod p99s to estimate fleet p99; aggregate compatible histogram buckets/observations.

## 19. Lab Workload Calculations

Assume 8,000 GET/s. Once steady state stabilizes:

- L1 hit ratio \(h_1=85\%\).
- Among L1 misses, conditional L2 hit ratio \(h_2=90\%\).
- Each valid L2 miss runs one source loader without retries/bypasses.

Projected source load rate:

\[
8{,}000\times(1-0.85)\times(1-0.90)=120/s.
\]

End-to-end hit ratio:

\[
0.85+0.15\times0.90=0.985=98.5\%.
\]

In this simple model, source loads drop from 8,000/s to 120/s:

\[
1-\frac{120}{8{,}000}=98.5\%.
\]

This is a **steady-state estimate**, not a measured benchmark. It does not predict cold starts, synchronized expirations, Redis outages, or high-variance key variants.

### 19.1. Stampede After a Hot Key Expires

Suppose one key receives 4,000 requests/s and the source loader takes 150 ms. Without coalescing:

\[
4{,}000\times0.15=600
\]

requests arrive during a single in-flight source load. Real source executions depend on concurrency, cache fill timing, and app scheduling; the math illustrates potential pressure.

With local single-flight:

- One JVM opens at most one loader per key per flight.
- 12 JVMs can still open up to 12 loaders without cross-instance coordination.
- Redis L2 lets requests arriving after a fill see the value; it does not cancel loaders already started earlier.

### 19.2. Source Concurrency and Little's Law

\[
L=\lambda W
\]

If 120 source loads/s average 100 ms, steady-state average in-flight loaders is ~12. That is not peak concurrency or a capacity guarantee; tail query durations, bursts, and DB pool contention drive peaks higher.

### 19.3. Per-JVM Limits Are Not Cluster-Wide Limits

With a per-JVM global bulkhead of 24 across 12 JVMs, theoretical cluster total reaches:

\[
24\times12=288
\]

concurrent source loads. HPA scaling replicas up increases total budget too. If the database needs a fleet-wide cap, design cluster-level capacity allocation/coordination or divide per-instance budgets by max expected replicas.

### 19.4. Never Let Waiters Exhaust HTTP Thread Pools

Coalescing 600 callers onto one future reduces source executions, yet blocking 600 servlet threads on `Future.get()` can still exhaust the HTTP thread pool. Monitor active threads, queues, waiter counts, and memory. Under heavy workloads, consider async/non-blocking waits and per-caller deadlines.

## 20. Step-by-Step Lab Procedure

Proceed step-by-step so each change's impact is isolated.

### Step 1 — Add Source Counter and Measure Baseline

Place a counter at the source repository/adapter immediately before querying the database:

~~~java
public CourseView loadCourse(CourseCacheKey key) {
    sourceLoads.increment();
    return repository.findCourse(
        key.tenantId(), key.courseId(), key.locale());
}
~~~

`sourceLoads` is an illustrative counter (e.g., Micrometer `Counter`). Never put it in controllers or cache facades, which count requests/lookups rather than source executions.

Record minimum baseline metrics:

- Offered/admitted/completed HTTP requests/s.
- Source loads/s and SQL queries/s.
- DB pool active/wait/timeouts.
- API p50/p95/p99 and error rate.
- JVM CPU/heap/GC and Redis CPU/network/memory.

### Step 2 — Add Canonical Key Factory

Implement the key factory and test tenant/locale/projection/generation. Run equivalent and non-equivalent variants:

~~~text
locale=vi-VN vs vi-vn -> same canonical key if policy defines
tenant=17 vs tenant=18 -> different keys
projection=public vs private -> different keys
generation=8 vs generation=9 -> different keys
~~~

Count logical requests vs. distinct canonical keys in the workload. Whenever key normalization shrinks distinct keys, verify query semantics stay intact.

### Step 3 — Add Caffeine L1

Warm the cache under a representative workload. Verify:

- L1 hits rise.
- Redis operations fall proportionally.
- Source loads fall.
- Heap/GC and evictions stay within budget.
- L1 entries never exceed hard freshness deadlines.

Run cold-start tests separately; never benchmark warm caches only.

### Step 4 — Add Redis L2

Verify physical keys, serializer, TTL, `formatVersion`, source revision, and generation. Run 2+ independent JVMs:

1. JVM A loads key K.
2. JVM B requests K.
3. Confirm B gets an L2 HIT without calling the source.
4. Confirm Redis bytes decode cleanly across all active readers.

### Step 5 — Add Local Single-Flight

Run latch tests with 32/100 same-key callers. Confirm:

- One leader per JVM.
- Followers join the same flight.
- Source starts drop.
- Every caller gets the right revision.
- Exceptions/timeouts still clean up the flight.

Also run 100 distinct keys concurrently to prove single-flight did not accidentally serialize all keys behind a global monitor.

### Step 6 — Add Bulkhead

Pick the global cap from source headroom, not guesswork. Trigger more cold keys than the cap, hold source loads behind a gate, and assert peak concurrency. Test source exceptions, cancellations, queue overflow, and expired deadlines.

### Step 7 — Add TTL Jitter and Invalidation

Stage synchronized expirations across many keys; compare miss spikes before and after jitter. Then have a writer commit a new revision, outbox emit an event, and the invalidation consumer advance generation. Test that old loaders cannot publish stale values.

### Step 8 — Run the Full Workload

Execute Runs A/B/C with identical workload, warmup, and duration. Save aggregated dashboard snapshots/CSVs, deployment markers, and run configurations for comparison.

### Step 9 — Decide

Roll out only if source load reduction is paired with:

- p95/p99 within SLO.
- Errors/rejections within budget.
- Zero cross-tenant/projection collisions.
- Zero stale revision/hard-age violations.
- Headroom remaining on DB, Redis, and JVM.
- Zero leaked in-flight entries or permits.

## 21. Integrated Test Matrix

| Case | Setup | Expected Outcome |
| --- | --- | --- |
| Warm L1 hit | Cache holds valid value | No Redis/DB calls |
| L1 miss, L2 hit | Evict L1, keep Redis | No DB call; populate L1 |
| Cold L1/L2 | Key absent from both | Single-flight source load |
| Same-key burst | 32/100 concurrent callers | One leader/JVM |
| Distinct-keys burst | Many distinct keys | Global cap never exceeded |
| Two-key concurrency | K1 loader blocked, K2 arrives | K2 progresses while permits remain |
| Tenant isolation | Two tenants sharing course ID | Never share values |
| Locale isolation | vi and en | Correct representation |
| Projection isolation | Public and private | No private field leaks |
| Query canonicalization | Semantically identical tags in different order | Same key if policy permits |
| Query differences | Different sort/filter/page | Different keys when outputs differ |
| Redis timeout | L2 unresponsive | ERROR, bounded fallback |
| Redis decode error | Corrupt bytes/unknown format | INVALID/UNSUPPORTED, never MISS |
| Source timeout | Loader hangs | Waiters time out per deadline; clean up |
| Source exception | Leader throws | Followers receive error outcome |
| Retry after failure | Source recovers | New flight starts per retry budget |
| Negative cache | Confirmed NOT_FOUND | Negative TTL per policy |
| Timeout vs. NOT_FOUND | Source timeout | Never cached as absent |
| L1 expiry | Entry past TTL | Miss/refresh per policy |
| TTL jitter | Many keys sharing createdAt | Expirations spread smoothly |
| Hard expiry | Physically present yet past hard age | Never served |
| L2-to-L1 copy | Aging L2 value | L1 keeps remaining hard age |
| Invalidation | Writer commits new revision | Generation/revision advances |
| Stale fill | Old loader completes post-invalidate | Publish rejected |
| Duplicate event | Same event sent twice | Idempotent |
| Out-of-order event | Rev44 arrives before rev43 | Revision never regresses |
| Replica lag | Primary v43, replica v42 | Never publish v42 under requirement 43 |
| Bulkhead throw | Loader throws exception | Permit released |
| Bulkhead cancel | Source task cancelled | Permit/gauge cleaned per contract |
| Queue full | Many distinct-key leaders | Bounded reject/degrade |
| Fairness | Hot group and cold group | No starvation violating policy |
| Multi-JVM | 12 processes miss cold key together | Measure local leaders and cross-node duplicates |
| Redis lease expiry | Owner A pauses, B acquires | A cannot delete B's lock |
| Fencing | A v42 finishes after B v43 | A cannot overwrite |
| Rolling restart | Multiple L1s turn cold together | Source cap protects DB |
| Telemetry outage | Collector down | Cache hot path never blocks indefinitely |
| Metrics cardinality | Millions of keys | Labels remain bounded |

## 22. Measuring Results and Reading Dashboards

A lab dashboard needs four sections:

### 22.1. Request Experience

| Panel | Dimension | Question |
| --- | --- | --- |
| HTTP RPS | Route template | How much offered load? |
| HTTP p50/p95/p99 | Route | How long are users waiting? |
| 2xx/4xx/5xx/timeouts | Route/outcome | Are rejections/failures rising? |
| Request concurrency | Route/instance | Thread/async saturation? |

### 22.2. Cache Tiers and Coalescing

| Panel | Dimension | Question |
| --- | --- | --- |
| L1 hit/miss/error | Cache family | How much does Caffeine absorb? |
| L2 hit/miss/error | Cache family | Does Redis cut source load? |
| Single-flight leaders | Family/group class | How many computations run? |
| Follower joins | Family/group class | How many requests coalesce? |
| Waiter duration p95/p99 | Family | Does coalescing stall callers? |
| In-flight keys/waiters | Family | Any leaks or excessive waiters? |
| Bulkhead active/rejected | Source class | Hitting cap? How many rejected? |

### 22.3. Source and Infrastructure

| Panel | Dimension | Question |
| --- | --- | --- |
| Source loads/s | Query class | How often is DB called? |
| SQL queries/s | Statement class | How many queries per loader? |
| DB pool wait/active | Pool | Connection contention? |
| DB CPU/IO | Database | Did real load drop? |
| Redis operations/latency | Node/command class | Is L2 running hot? |
| Redis memory/evictions | Node | Sufficient headroom? |
| JVM heap/GC | Instance | Is L1 adding memory pressure? |

### 22.4. Correctness and Freshness

~~~text
stale_read_detected_total
stale_publish_rejected_total
source_revision_below_requirement_total
hard_age_violation_total
invalidation_lag_seconds
outbox_backlog
cross_tenant_guard_failure_total
~~~

Treat correctness violation counters as **release blockers**, not metrics tucked away on a rarely checked dashboard.

### 22.5. Bounded Metric Labels

Sensible labels: `cache_family`, `tier`, `operation`, `outcome`, `group_class`, `query_class`, `error_class`. Avoid `raw_key`, `user_id`, `email`, `full_query`, dynamic tenant IDs, and per-record unique source revisions. Top-K diagnostics belong in sampled pipelines with RBAC, retention limits, and proper aliases.

## 23. Reading Results: Is Source Load Truly Reduced?

Illustrative **sample table**, assuming 8,000 offered GET/s across all runs:

| Metric | Run A Baseline | Run B L1/L2 | Run C Integrated |
| --- | ---: | ---: | ---: |
| Offered HTTP GET/s | 8,000 | 8,000 | 8,000 |
| Successful HTTP GET/s | 7,850 | 7,980 | 7,998 |
| Source loads/s | 8,000 | 420 | 120 |
| Source peak in-flight | 1,400 | 180 | 24 |
| API p95 | 180 ms | 55 ms | 32 ms |
| API p99 | 900 ms | 240 ms | 85 ms |
| L1 hit ratio | 0% | 85% | 85% |
| L2 conditional hit ratio | 0% | 65% | 90% |
| Source bulkhead rejects/s | 0 | 0 | 2 (brief burst) |
| Freshness violations | 0 observed | 0 observed | 0 observed |

This is an example for learning how to read metrics, not real benchmark numbers from a repository.

### 23.1. Run B Cuts Source Load via Cache Hits

Run B source reads sit near 420/s per \(8{,}000\times0.15\times0.35\). When key distributions involve many variants/cold keys, conditional L2 hits may fall short of steady-state targets. During expiry cliffs, multiple JVMs can still start loaders concurrently for the same key.

### 23.2. Run C Cuts Peak Concurrency

Single-flight coalesces duplicate loads within a JVM; bulkheads cap active source calls. Average source loads might not drop dramatically vs. Run B once caches are warm, yet **peak in-flight** drops sharply during miss storms. Those two metrics measure two distinct effects.

### 23.3. Never Ignore Rejections

Run C shows 2 rejections/s during a burst. Verify they align with policy, APIs return contractual responses, retries do not loop, and identify which key groups were affected. Never hide rejections behind successful throughput.

### 23.4. Prove Results Across Multiple Trials

Run multiple iterations with identical seeds/workload profiles; report medians alongside ranges or appropriate confidence intervals. Single runs get skewed by JIT warmup, GC, noisy neighbors, or Redis background tasks. Record run duration, warmup, dataset size, and topology.

## 24. Building Representative Workloads

A single-key workload tests hot-key stampedes yet misses key distributions and multi-key source budgets. Split profiles:

| Profile | Distribution | What It Proves |
| --- | --- | --- |
| Hot key | 90% requests on K, 10% other keys | Does single-flight coalesce properly? |
| Zipf-like | Small key group gets most traffic | Top keys and L1 absorption |
| Uniform | Many equally likely keys | Global bulkhead and memory |
| Cold-start | Empty caches, multiple JVMs starting | Warmup source budget |
| Expiry cliff | Many keys sharing close TTLs | Jitter and refresh capacity |
| Invalidation burst | One group updated continuously | Generation churn/stale-fill |
| Mixed | Hot + cold + absent + write events | Production-like behavior |

### 24.1. Illustrative k6 Script

~~~javascript
import http from 'k6/http';
import { check } from 'k6';
import { Counter, Trend } from 'k6/metrics';

const successful = new Counter('course_detail_success');
const duration = new Trend('course_detail_duration', true);

export const options = {
  scenarios: {
    hot_key: {
      executor: 'constant-arrival-rate',
      rate: 1000,
      timeUnit: '1s',
      duration: '3m',
      preAllocatedVUs: 100,
      maxVUs: 500,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<100', 'p(99)<200'],
  },
};

export default function () {
  const baseUrl = __ENV.BASE_URL;
  const response = http.get(
    `${baseUrl}/api/tenants/17/courses/735?locale=vi-VN&view=public`
  );
  duration.add(response.timings.duration);
  if (check(response, { 'status is 200': (r) => r.status === 200 })) {
    successful.add(1);
  }
}
~~~

This illustrates a **single hot-key** profile at 1,000 req/s. Scale rates only in provisioned test environments; never run load scripts against production casually. For multi-key distributions, vary URLs smoothly and avoid logging sensitive raw identifiers. k6 measures HTTP latency/throughput; source load counters, Redis stats, and DB pool wait must come from application/infrastructure telemetry.

### 24.2. Never Use the Load Generator as Your Source Counter

k6 knows how many HTTP requests were sent, not how many SQL statements executed. A request may hit L1, hit L2, get rejected, retry, or trigger multiple SQL queries. `source_loader_started_total` belongs in the source adapter; SQL query counts come from DB telemetry.

### 24.3. Measuring Cold-Start Correctly

A cold-start profile must explicitly verify:

- Is the test Redis namespace actually cold?
- Is Caffeine created fresh per process?
- How many instances start simultaneously?
- Does prewarm run before or alongside traffic?
- Does the source load budget still hold when HPA scales?

Never flush a shared Redis to simulate cold caches; use an isolated namespace/test cluster or clean up test-owned keys.

## 25. Runbook When Source Load Fails to Drop

### 25.1. Verify Measurements First

1. Compare offered, admitted, completed, and rejected HTTP requests.
2. Verify the source counter sits inside the real repository/adapter.
3. Distinguish loader starts from SQL statements and retry attempts.
4. Compare L1/L2 hit/miss/error/bypass within the same cache family.
5. Inspect workload key cardinality and distribution.

### 25.2. Diagnostic Decision Tree

~~~text
Source loads roughly equal cache miss requests?
  -> single-flight inactive, keys non-canonical,
     or source loads occur outside flight.

Source loads roughly equal JVM count for a hot key?
  -> local single-flight likely works;
     evaluate cross-instance duplication.

Source loads low yet SQL queries high?
  -> each loader runs multiple SQL statements or retries.

L1 hit low, L2 hit high?
  -> L1 TTL/eviction/instance churn; check heap and key identity.

L1 miss high, L2 miss high?
  -> cold namespace, key fragmentation, TTL or invalidation churn.

L2 errors rising?
  -> Redis/network/connection pool; never lump errors into misses.

Peak source high despite low average?
  -> expiry cliffs, bursts, distinct keys; add bulkheads and jitter.

Source load dropped yet p99 climbed?
  -> follower waits, slow leaders, blocked thread pools or queues.

Cache hits climbed yet stale reads appeared?
  -> generation/version/invalidation correctness broken.
~~~

### 25.3. Remediation by Root Cause

| Cause | Action |
| --- | --- |
| Non-canonical key | Fix key factory and contract tests |
| Key missing tenant/locale/projection | Add identity dimensions; invalidate faulty namespace |
| Same-key duplicates within a JVM | Single-flight or provider loading API |
| Cross-JVM duplicates | Shared L2; consider distributed coordination if measured need exists |
| Many distinct cold keys | Global/group bulkheads, bounded queues, admission |
| Synchronized TTLs | Jitter and refresh scheduling |
| Overly broad invalidation | Accurate dependency/group scoping |
| Stale loader overwriting | Source revision/generation fencing |
| Redis outage fallback storm | Circuit breakers, source budgets, controlled degradation |
| Pod-restart L1 churn | Budgeted rolling warmup, capacity/TTL tuning |
| Excessive follower waits | Deadline-aware waits, hard-aged stale-if-error or rejection |

Never raise TTLs across all keys reflexively; check freshness contracts and miss reasons first.

## 26. Rollout and Rollback Plan

### 26.1. Staged Rollout

~~~text
Stage 0: baseline metrics + source counter
Stage 1: canonical key factory + tests
Stage 2: Caffeine L1 on canary
Stage 3: Redis L2 versioned namespace
Stage 4: local single-flight + bulkhead
Stage 5: TTL jitter + versioned invalidation
Stage 6: increase traffic 1% -> 5% -> 20% -> 50% -> 100%
~~~

Percentages are illustrative; allow enough sample size and observation time per stage. If any step breaks semantics or freshness, halt rollout regardless of how clean the hit ratio looks.

### 26.2. Rollback Gates

**Stop immediately** upon seeing:

- Cross-tenant or private-projection responses.
- Source revisions lower than caller requirements.
- Stale permission/security decisions beyond policy.
- Deserialized values with wrong semantics (e.g., wrong price/currency unit).

**Pause expansion and investigate** if:

- API p95/p99 persistently breaches SLO.
- Source reads/s exceed headroom.
- Redis errors/timeouts or memory/evictions spike unusually.
- Invalidation lag exceeds freshness budget.
- Single-flight waiters/flights/permits leak.

### 26.3. Rollback Does Not Mean Flushing the Cache

When key schemas/serializers change, use versioned namespaces so older readers do not misread newer bytes. On rollback:

1. Disable new readers/writers via a tested feature flag.
2. Route back to the older namespace only if values still pass scope/revision/hard age.
3. If the old namespace is untrustworthy, fall back to bounded authoritative source reads.
4. Keep outbox/invalidation running for every namespace still serving readers.
5. Never run `FLUSHALL` or scan-delete across all of Redis for one cache family.

### 26.4. Rollback Must Account for Cold Starts

If the old namespace expired or missed invalidations during the rollback window, reverting code can trigger a source stampede. Keep global bulkheads, single-flight, and staged prewarm active on the rollback path.

## 27. Hands-On Exercises for Learners

### Exercise 1 — Key Identity

Design a key for:

~~~text
tenant=17
course=735
locale=vi-VN
projection=public
generation=8
~~~

Write at least 8 tests covering tenant, locale, projection, generation, defaults, and query canonicalization. Prove public/private views cannot collide.

### Exercise 2 — Same-Key Cold Miss

Launch 32 or 100 concurrent callers for the same key. Synchronize starts with `CountDownLatch`, hold the source loader in-flight, verify 1 leader per JVM, and verify all followers get the exact revision.

### Exercise 3 — Multi-Key Cold Miss

Send 64–100 distinct keys against a global source cap of 8. Prove peak active concurrency never exceeds 8, queueing/rejection follows policy, and zero permits leak.

### Exercise 4 — Caffeine + Redis

Warm L2, clear L1, send a request. Confirm L1 MISS, L2 HIT, zero DB calls. Then clear both test-owned namespaces and verify the cold path.

### Exercise 5 — Invalidation Race

Hold a v42 loader right before publish; have a writer commit v43 and bump generation; release the old loader. Prove v42 cannot become the current value.

### Exercise 6 — Load Testing

Run three profiles: hot key, Zipf-like, and uniform. Compare source QPS, peak in-flight, p95/p99, rejections, and freshness violations. Explain which profile benefits most from single-flight and why.

### Exercise 7 — Redis Outage

Simulate L2 timeouts. Prove ERROR is not counted as MISS, source fallback obeys bulkheads, request deadlines hold, and the DB stays inside budget.

### Exercise 8 — Result Analysis

Compute source load reduction:

~~~text
Baseline source loads = 6,000/s
After source loads    = 180/s
~~~

Explain why offered/admitted request rates and freshness/correctness metrics are still required before drawing conclusions.

Answer:

\[
1-\frac{180}{6{,}000}=0.97=97\%.
\]

This measures reduction in source loader starts over the assumed window. If the "after" system rejected 80% of requests or served stale data, 97% does not prove improvement.

## 28. Final Lab Acceptance Matrix

| Group | PASS Condition |
| --- | --- |
| Key identity | Zero collisions across tenant/locale/projection/filter/version |
| L1 | Bounded size/weight, hits skip Redis, hard age respected |
| L2 | Shared values under right namespace/serializer; errors classified |
| Single-flight | N concurrent same-key cold callers join one flight/JVM |
| Different keys | Progress concurrently within global/group budgets |
| Bulkhead | Peak source concurrency never exceeds cap |
| Waiters | Deadlines, cancellations, and completions yield explicit outcomes |
| TTL | Jitter never crosses hard freshness deadlines |
| Invalidation | Commits/updates propagate; event retries/dedup safe |
| Stale fill | Old loaders never overwrite newer generations/revisions |
| Multi-JVM | Local vs. cluster guarantees measured and stated accurately |
| Source protection | Redis outages/cold starts cause no unbounded fallback |
| Performance | Source QPS and peak in-flight meet targets |
| Latency | API p95/p99 meet SLO; waiter p99 stays reasonable |
| Correctness | Zero cross-tenant leaks, stale revisions, or projection leaks |
| Operations | Dashboards, alerts, runbooks, and rollback gates ready |

### 28.1. Immediate Stop Conditions

Stop rolling out immediately on any of:

- Wrong tenant, user scope, or projection returned.
- Source revision below required minimum returned.
- Value served past hard freshness deadline.
- Old loader publishes as current value after invalidation.
- Stale permission/security decisions beyond policy.

No hit ratio or p99 number excuses these bugs.

### 28.2. Conditions Requiring Investigation Before Scaling

- Source loads fell while HTTP rejections/timeouts climbed.
- Follower wait p99 stays high despite lower source QPS.
- Redis memory/evictions climb when warming both tiers.
- DB pool wait stays high or SQL query count per loader is disproportionate.
- One group/tenant class suffers starvation.
- Invalidation lag or outbox backlog grows steadily.

## 29. Self-Check Questions

1. Why might two requests for the same `courseId` not be allowed to share a cache key?
2. What does `Caffeine Cache.get(key, mappingFunction)` help with, and where are its limits?
3. Why can 100 same-key callers per JVM still cause up to 12 source loads across 12 JVMs?
4. How does single-flight differ from a global bulkhead?
5. Why should source permits be acquired only after a caller becomes leader?
6. Why must `Redis timeout` never be counted as `MISS`?
7. On a Redis L2 hit, should Caffeine L1 use a fresh TTL or remaining hard age?
8. Why does TTL jitter not replace invalidation?
9. Why doesn't `DEL K` stop an old loader from writing back a stale value?
10. How does a Redis lease's owner token differ from a fencing token?
11. Why can source loader starts differ from SQL statement counts?
12. Why isn't a 98.5% cache hit ratio enough to prove correctness?
13. Does calling a service twice sequentially prove single-flight?
14. How do you prove 31 followers actually joined the same flight?
15. Why does `peak <= 8` with 4 workers fail to test a bulkhead cap of 8?
16. When a follower times out, must the shared source load be cancelled?
17. Why can a shared `CompletableFuture` let one caller's cancellation break other callers?
18. Does `@Cacheable(sync=true)` automatically create a distributed lock across Redis Cluster?
19. If source loads fall while 80% of requests get rejected, is the load reduction successful?
20. Which metrics separate duplicate loads, slow sources, and waiter saturation?

### 29.1. Suggested Answers

**1.** Outputs can vary by tenant, locale, projection, permissions, filters, sort, page, or source generation. Keys must include every representation-affecting dimension.

**2.** Caffeine coalesces per-key computations inside one cache instance per provider semantics. It does not cap distinct keys or coordinate across 12 JVMs.

**3.** Each JVM owns an independent local cache and local single-flight; if all 12 JVMs miss before L2 populates, each JVM may launch one leader.

**4.** Single-flight collapses concurrent callers for the same key into one computation; global bulkheads cap total source loaders across many distinct keys.

**5.** Followers do not execute source queries. Holding permits on followers wastes capacity and can starve leaders for other keys.

**6.** A timeout does not tell whether the server holds the key. It is a provider error; fallbacks must respect policies and budgets.

**7.** Remaining hard age. Never reset data age when copying L2 to L1.

**8.** Jitter staggers expirations; invalidation reflects known source changes. Long TTLs or jitter cannot preserve correctness when source data updates.

**9.** Loaders that read before invalidation can finish after `DEL`; enforce source revision/generation fences on publish.

**10.** An owner token identifies lock ownership for compare-and-delete; a fencing token/epoch establishes monotonic order blocking old owners from publishing.

**11.** One loader may run multiple SQL statements or retries. Measure both loader starts and query counts.

**12.** Hit ratio says nothing about tenant, revision, permissions, or hard age compliance.

**13.** No. First call misses/fills, second hits; there is zero concurrency.

**14.** Instrument a callback right when followers find the existing in-flight future, holding the leader blocked until a latch confirms all followers joined.

**15.** The test never generates enough pressure to hit the cap. Use more concurrent callers than the cap while gating accepted source calls.

**16.** No. A follower can cancel only its own response stage while the leader keeps serving remaining waiters.

**17.** Because every caller shares one future instance; cancelling it breaks everyone. Use per-subscriber wrappers/stages or explicit cancellation contracts.

**18.** No. Semantics depend on the provider; verify with integration tests on real cache implementations. Annotations do not automatically create cross-JVM locks.

**19.** No. Report offered/admitted/successful rates plus errors/rejections while honoring user contracts.

**20.** Leader starts, follower joins, source starts/query count, in-flight per key/group/global, waiter p95/p99, bulkhead rejections, DB pool wait, API latency/errors, freshness violations, and invalidation lag.

## 30. Pre-Production Checklist

~~~text
KEY AND VALUE CONTRACT
Cache key includes tenant/locale/projection/filter/sort/page/generation?
Key factory canonicalizes inputs per semantics and has unit tests?
Key object immutable with stable equals/hashCode?
Serializer/version envelope has clear contract and golden bytes tests?
HardExpiresAt/sourceRevision preserved when copying L2 -> L1?
Authorization runs on every cache hit path?

L1 AND L2
Caffeine configured with appropriate maximumSize/maximumWeight and recordStats?
L1 hits issue zero Redis commands?
Redis namespace/prefix/serializer/TTL verified by integration tests?
Redis GET HIT/MISS/ERROR/INVALID distinguished?
Redis Cluster hash tags avoid hot slots?
Redis timeouts never trigger unbounded fallbacks?

SINGLE-FLIGHT AND BULKHEAD
Single-flight key matches cache/source identity?
Same-key callers truly join one in-flight computation?
Leader rechecks cache before calling source?
Cache publish/version validation finishes before flight cleanup?
Follower timeout/cancel never disrupts shared source load for others?
Exceptions/timeouts always complete shared future and clean up registry?
Global/group bulkhead permits acquired only by leaders?
Source concurrency cap sized for JVM count/HPA?
Queues bounded, deadline-aware, with explicit rejection policy?
Hot groups cannot starve other groups?

TTL AND INVALIDATION
TTL jitter never exceeds hard freshness deadline?
Expiry/eviction distinguished from explicit invalidation?
Writer persists outbox/durable invalidation intent?
Duplicate/out-of-order events never regress revision/generation?
Stale loaders fenced at publish time?
Replica lag never mistaken for fresh reads?
Negative cache used only for confirmed NOT_FOUND?
Permission/security data never uses disallowed stale-if-error?

MEASUREMENT
Baseline and after tested under identical workload, key distribution, topology?
Source loader counter placed at real source boundary?
SQL query count measured separately from loader starts?
Offered/admitted/completed/rejected request rates all reported?
L1/L2 hit/miss/error, leaders/followers, and waiter latency tracked?
Peak in-flight per key/group/global and DB pool wait tracked?
API p95/p99, Redis CPU/memory/network, JVM heap/GC tracked?
Metric labels bounded; zero raw keys/PII/user IDs?
Freshness/correctness violations have dedicated alerts?

TEST AND OPERATIONS
Cold same-key concurrency test uses latches/barriers and source gate?
Different-key concurrency test reaches bulkhead cap?
Tests cover Redis timeout, source exception, timeout, and cancellation?
Tests cover stale-fill after invalidation/generation bump?
Multi-JVM test uses real processes rather than multiple beans in one JVM?
Load tests include hot-key, Zipf-like, uniform, and cold-start profiles?
Runbook specifies source fallback budget and rollback path?
Canary defines abort thresholds and owner?
Proved source load drop without increasing rejections or stale results?
~~~

## 31. Conclusion

**Coalescing concurrent requests and verifying source load reduction** is an end-to-end discipline. Keys must be semantically sound before requests can safely coalesce; Caffeine L1 and Redis L2 must agree on namespaces and serializers; single-flight must merge same-key callers; bulkheads must protect the source when many distinct keys miss; and TTL, invalidation, and version fencing must prevent stale data.

To prove real impact, instrument **source loader starts at the true source boundary**, SQL query counts, peak in-flight concurrency, L1/L2 hits, follower wait, API p95/p99, DB pool wait, and freshness violations. Compare baseline against the integrated design under identical workloads, topologies, and cache states, reporting offered/admitted/successful requests so traffic drops are never mistaken for cache gains.

A design meets the mark when it **cuts duplicate source loads and caps peak concurrency** while every caller still receives the right tenant, projection, source revision, and hard freshness—and Redis errors, source timeouts, invalidations, or rolling restarts never leak data or trigger fresh database stampedes.
