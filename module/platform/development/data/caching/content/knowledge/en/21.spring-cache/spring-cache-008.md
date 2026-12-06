# Distinguishing `condition` and `unless`

> **Module:** DATA_CACHING · **Chapter:** Spring Cache

An API returns course metadata from PostgreSQL and uses Spring Cache to reduce response time. Two rules exist: **only use caching for eligible requests** and **do not store results if a DTO is not worth caching**. Both sound like "cache when a condition holds", yet they must run at **two different points in time**. Choosing the wrong point can serve stale data, bypass permission checks, or hammer the database continuously.

Spring Cache provides two important attributes:

- **`condition`:** a SpEL expression evaluated **before looking up the cache**. If false, the annotation skips lookup/put for that call; the method still executes.
- **`unless`:** a SpEL expression evaluated **after the method returns a result**, right before cache put. If true, **the new result is not written to the cache**. It does not delete existing cache entries and is not a filter applied to every hit.

In the **DATA_CACHING** module, we design caches to reduce latency and data-source load while controlling correctness, freshness, and capacity. This lesson focuses on `condition` and `unless` in `@Cacheable`, connecting them to `@CachePut`, `@CacheEvict`, Caffeine, Redis, Spring Cache, TTL, invalidation, stampede protection, and operational testing.

## 1. Learning outcomes

After this lesson, you will be able to:

1. Determine precisely when `condition` and `unless` are evaluated.
2. Predict cache hit/miss, method execution counts, and whether a put occurs in each case.
3. Write accurate SpEL using arguments, `#root`, `#result`, null, and `Optional`.
4. Distinguish `@Cacheable`, `@CachePut`, and `@CacheEvict` regarding conditional attributes.
5. Explain the restriction of `@Cacheable(sync = true)` when using `unless`.
6. Avoid confusing cache conditions with authorization, consistency, and invalidation.
7. Design appropriate TTLs, tenant/locale-scoped keys, `sourceVersion`, and Caffeine/Redis tiers.
8. Write integration tests for proxies, hits, misses, nulls, exceptions, concurrent misses, and stale fills.

## 2. Mental model: cache entrance gate and exit gate

~~~mermaid
flowchart TD
    Start["Method call via Spring proxy"] --> Pre{"Is condition true?"}
    Pre -->|"No"| Bypass["Bypass cache, invoke method"]
    Bypass --> Return1["Return result directly"]
    Pre -->|"Yes or omitted"| Read["Lookup cache by key"]
    Read --> Hit{"Cache hit?"}
    Hit -->|"Yes"| Return2["Return cached value; skip method"]
    Hit -->|"No"| Invoke["Execute method"]
    Invoke --> Result["Successful result returned"]
    Result --> Post{"Is unless true?"}
    Post -->|"Yes"| NoPut["Skip writing new result"]
    Post -->|"No or omitted"| Put["Cache put per policy/provider"]
    NoPut --> Return3["Return result"]
    Put --> Return3
~~~

This is the primary path of a simple **synchronous** `@Cacheable` operation. Source errors, multiple cache annotations, async return types, and `sync=true` have their own rules.

**Quick rule of thumb:** `condition` is the **entrance gate to cache lookup**; `unless` is the **veto gate against cache put after computing a result**.

### 2.1. The biggest contrast

~~~text
condition = true  -> May look up the cache
condition = false -> Skips lookup, method still runs

unless = true     -> Do not cache-put the newly computed result
unless = false    -> May cache-put the newly computed result
~~~

The negative phrasing of `unless` often causes confusion: it does not mean "save when the expression is true", but rather "**do not save if the expression is true**".

## 3. `condition` is evaluated before cache lookup

Example caching public metadata only for the Vietnamese locale:

~~~java
@Cacheable(
    cacheNames = "coursePublicV3",
    key = "#tenantId + ':' + #locale + ':' + #courseId",
    condition = "#tenantId > 0 && #locale == 'vi'"
)
public CourseView findPublic(
        long tenantId, String locale, long courseId) {
    return repository.loadPublic(tenantId, locale, courseId);
}
~~~

With `tenantId=17` and `locale="vi"`, `condition` is true: Spring checks the cache; on a hit it returns the value, on a miss it runs the method and may cache the result. With `locale="en"`, `condition` is false: Spring **neither looks up nor puts** through this operation; the method still runs.

### 3.1. `condition = false` does not abort the method

A common mistake is writing `condition="#isAuthorized"` expecting Spring to reject unauthorized requests. That is wrong. The expression only governs the cache operation; the business method still runs and must enforce authorization itself.

### 3.2. `condition = false` does not delete existing entries

Suppose Redis holds key K from a previous request with 80 seconds of TTL left. The current request has `condition=false`:

~~~text
Cache K stays in Redis.
Current request skips lookup and calls repository.
Another request with condition=true can still hit K.
~~~

If a new rule requires "never serve entry K again", use invalidation, versioned keys, or a read path with real runtime checks—never expect `condition` to delete values.

### 3.3. `condition` must use data available before invocation

Suitable:

- `#tenantId > 0`.
- `#locale == 'vi'`.
- `#minSourceVersion == null` to bypass cache when requests require fresh versions.
- `#requestOptions.useCache` when options is a trusted parameter.

Unsuitable:

~~~java
// WRONG: #result does not exist when condition is evaluated.
@Cacheable(cacheNames = "course", condition = "#result != null")
public CourseView read(long id) {
    return repository.load(id);
}
~~~

`#result` is unavailable prior to lookup. To decide caching based on the return value, use `unless`.

### 3.4. Avoid expensive I/O inside SpEL

An expression calling a remote service to decide whether to cache adds latency even on hits. For complex rules, move logic into a service, compute a flag at the right boundary, and pass it as a clearly managed input.

## 4. `unless` vetoes cache put after invocation

Example caching only valid DTOs up to 64 KiB estimated size:

~~~java
@Cacheable(
    cacheNames = "coursePublicV3",
    key = "#tenantId + ':' + #locale + ':' + #courseId",
    unless = "#result == null || #result.estimatedBytes > 65536"
)
public CourseView findPublic(
        long tenantId, String locale, long courseId) {
    return repository.loadPublic(tenantId, locale, courseId);
}
~~~

On a cache miss, the method runs and returns `CourseView`. Spring then checks `unless`:

- Result is null: `unless=true`, **skip cache put**.
- Result exceeds 65,536 bytes via `estimatedBytes`: **skip cache put**.
- Small, valid result: `unless=false`, may put per provider rules.

### 4.1. `unless = true` does not mean "return null"

The computed result is still returned to the caller; only **writing it into the cache** is skipped. Oversized values return normally over HTTP, though subsequent requests miss and query the DB again.

### 4.2. `unless` does not invoke the method again

A cache miss invokes the repository once on the normal path; `unless` only inspects the result. It does not retry, alter the result, or fall back. If an uncacheable result receives 1,000 req/s on one key, the source will keep getting called repeatedly.

### 4.3. `unless` does not filter an existing cache hit

When an entry already exists:

~~~text
GET key K -> HIT -> returns cached value.
Method does not run.
No fresh result exists to evaluate unless.
~~~

Hence `unless` **does not protect responses against revoked permissions or stale cached entries**. When business rules require checks even on hits, check on a path that always runs, or use reliable source/version/epoch checks.

## 5. Complete behavior table of `@Cacheable`

| `condition` | Lookup | Method runs? | `unless` | New put? | Returns |
| --- | --- | --- | --- | --- | --- |
| false | Not executed | **Yes** | Not evaluated | No | Method result |
| true | HIT | **No** | Not evaluated on hit | No | Cached value |
| true | MISS | **Yes** | false | Possibly yes | New result |
| true | MISS | **Yes** | true | **No** | New result |
| true | MISS | Throws exception | No successful result | Not on normal path | Exception |
| Omitted | HIT | No | Not evaluated | No | Cached value |
| Omitted | MISS | Yes | Omitted | Per provider | New result |

If the `CacheManager` does not allow nulls or disables null caching, actual put behavior adjusts accordingly. This table describes annotation decisions, not a guarantee that every provider accepts every value.

### 5.1. Four illustrative invocations

~~~java
@Cacheable(
    cacheNames = "previewV2",
    key = "#id",
    condition = "#useCache",
    unless = "#result == null || #result.temporary"
)
public Preview read(long id, boolean useCache) {
    return source.loadPreview(id);
}
~~~

Suppose:

1. `read(7,false)`: skips cache lookup; source runs.
2. `read(7,true)`: cache miss, source returns `temporary=true`; **no put**.
3. `read(7,true)`: miss again, source returns `temporary=false`; **put**.
4. `read(7,true)`: cache hit, source skipped, `unless` not evaluated on any new result.

Share a key across requests only when representations are truly identical. When `useCache` changes returned data types or permissions, reflect full scope in the key or split caches.

## 6. Combining `condition` and `unless` properly

~~~java
@Cacheable(
    cacheNames = "publicCourseV4",
    key = "#tenantId + ':' + #locale + ':' + #courseId",
    condition = "#publicProjection && #tenantId > 0",
    unless = "#result == null || !#result.cacheable || #result.estimatedBytes > 65536"
)
public CourseProjection read(
        long tenantId, long courseId,
        String locale, boolean publicProjection) {
    return repository.loadProjection(
        tenantId, courseId, locale, publicProjection);
}
~~~

In this example:

- `publicProjection=false`: annotation bypasses cache; **does not mean private data is blocked**.
- `publicProjection=true`, cache hit: returns existing entry.
- `publicProjection=true`, cache miss: method runs, then `unless` can veto cache put.

For distinct public/private projections, separate methods/cache names or include projection in the key to prevent accidental cross-sharing.

### 6.1. When to prefer `condition`?

When the decision is known **before lookup**:

- Request demands strong consistency and must skip eventual caches.
- Debug/batch mode should avoid cached copies.
- Query uses an option incompatible with the cache contract.
- Caching makes no sense for a certain input class.

### 6.2. When to prefer `unless`?

When the decision depends on **the post-invocation result**:

- Result is null.
- Result is too large to keep in cache.
- Response carries a temporary status flag unsuitable for caching.
- Result is a confirmed negative outcome that policy chooses not to store.

**Bottom line:** `condition` controls **both cache reads and writes** for a `@Cacheable` call; `unless` never prevents the initial lookup.

## 7. SpEL: parameters, `#root`, and `#result`

Spring Cache uses Spring Expression Language (SpEL) for `key`, `condition`, and `unless`. Know which variables exist at each phase.

| Variable | Example | Notes |
| --- | --- | --- |
| `#tenantId` | `#tenantId > 0` | Parameter name when name metadata is present |
| `#p0` / `#a0` | `#p0 > 0` | First parameter by position |
| `#root.args[0]` | `#root.args[0] > 0` | Access from argument array |
| `#root.methodName` | `#root.methodName == 'read'` | Method metadata |
| `#root.targetClass` | Type metadata | Class in evaluation context |
| `#result` | `#result == null` | Only when evaluation context already has the result |

To use parameter names like `#tenantId` reliably, the Java build must retain parameter-name metadata (e.g., compiling with `-parameters`). When uncertain, use `#p0`/`#root.args[0]` and integration tests.

### 7.1. Using `#result` in `unless`

~~~java
@Cacheable(
    cacheNames = "course",
    key = "#p0",
    unless = "#result == null || !#result.active"
)
public CourseView read(long courseId) {
    return repository.load(courseId);
}
~~~

This expression matches the post-invocation phase because the result exists. The `||` short-circuits so `#result.active` is not dereferenced when null.

### 7.2. SpEL errors are runtime errors too

Writing `unless = "#result.status.name() == 'DRAFT'"` when the method can return null causes a cache miss to throw an expression error after the source read finished. Cache expression errors need testing, metrics, and logs—never "catch and return null" to hide them.

### 7.3. Do not turn SpEL into a business workflow

Overly long expressions calling methods, querying DBs, or checking authorization are hard to observe and reuse. Compute a clear `cacheable` flag at the business layer, or switch to an explicit cache service when policies involve multiple states/versions.

## 8. `#result`, `Optional`, null, and exceptions

### 8.1. `Optional` is not always exposed as an `Optional`-typed `#result`

Where Spring Cache supports `Optional<T>`, the abstraction unwraps `Optional` to work with its inner value. Under Spring Cache semantics, `#result` in post-invocation expressions is typically **the inner `T` object**, not the `Optional` wrapper; `Optional.empty()` appears as null.

~~~java
@Cacheable(
    cacheNames = "courseOptionalV2",
    key = "#tenantId + ':' + #courseId",
    unless = "#result == null"
)
public Optional<CourseView> find(
        long tenantId, long courseId) {
    return repository.findPublic(tenantId, courseId);
}
~~~

With compatible configs/versions, `Optional.empty()` will not be cached by the predicate above. Never write `#result.isEmpty()` if `#result` is already `CourseView` or null. Test on your actual Spring Framework and `CacheManager`.

### 8.2. Exceptions are not results for `unless` to veto

When a method throws `DataAccessException`, Spring has no successful return value to evaluate `unless` on the normal path; the exception propagates unless handled elsewhere.

~~~java
// Anti-pattern: source error disguised as not found.
try {
    return repository.findOrNull(courseId);
} catch (DataAccessException ex) {
    return null;
}
~~~

Even if `unless="#result == null"` prevents storing null, the API may still return a **false 404** instead of 503/timeout. Separate confirmed not-found from source errors clearly.

### 8.3. Negative caching differs from caching raw null

A system may need negative caching for IDs proven not to exist:

~~~java
sealed interface LookupResult<T>
    permits Found, ConfirmedNotFound {}

record Found<T>(T value) implements LookupResult<T> {}
record ConfirmedNotFound<T>() implements LookupResult<T> {}
~~~

This illustrates Java 17+ types. `ConfirmedNotFound` is created only when the source **reliably confirms non-existence**. Negative TTLs are normally shorter than positive ones and must be invalidated on CREATE/RESTORE. `unless` can choose to skip storing a sentinel, yet **cannot assign a different TTL** if the provider/cache name only has one fixed TTL.

### 8.4. Never cache timeouts as `NOT_FOUND`

~~~text
DB query succeeds with 0 rows        -> May be CONFIRMED_NOT_FOUND
DB timeout/connection loss         -> SOURCE_ERROR
Replica hasn't replayed CREATE     -> May be a stale snapshot
Permission denied masked as 404    -> Permission decision, not shared key
~~~

Never use `exceptionally(error -> null)` or catch exceptions to null as a default negative caching strategy.

## 9. `unless` does not protect against stale existing hits

Suppose yesterday the source allowed caching DTO v41. Today course metadata changed or policy disabled caching, yet Redis still holds key K v41.

~~~text
Request -> @Cacheable -> condition=true -> HIT v41
                                     -> returns v41
Method does not run; unless never sees a new result.
~~~

If the team merely adds:

~~~java
unless = "#result == null || !#result.cacheable"
~~~

existing entries **are not deleted**. For policy/contract changes:

1. Invalidate exact keys or bump generation.
2. Change namespaces/versions when schemas are incompatible.
3. Propagate invalidation to Caffeine L1 on other JVMs.
4. Check freshness directly on the read path if required by business rules.

### 9.1. Read-your-writes failures

A client that just updated course v43 needs read-your-writes. Cache already holds v42. Use:

~~~java
@Cacheable(
    cacheNames = "courseEventualV3",
    key = "#tenantId + ':' + #courseId",
    condition = "#requiredMinVersion == null"
)
public CourseView read(
        long tenantId, long courseId, Long requiredMinVersion) {
    return source.readMeetingVersion(
        tenantId, courseId, requiredMinVersion);
}
~~~

Requests with `requiredMinVersion=43` **bypass the cache**. Still, `readMeetingVersion` must query the primary/caught-up replica or return an appropriate error. Bypassing avoids stale cached values, without forcing lagging DB replicas to catch up automatically.

### 9.2. Why not use `unless` with `sourceVersion`?

~~~java
// Insufficient for read-your-writes:
@Cacheable(
    cacheNames = "courseEventualV3",
    key = "#tenantId + ':' + #courseId",
    unless = "#result.sourceVersion < #requiredMinVersion"
)
public CourseView read(
        long tenantId, long courseId, Long requiredMinVersion) {
    return source.read(tenantId, courseId);
}
~~~

On a v42 HIT, the method does not run, so the predicate never compares v42 against 43. The expression also risks null comparisons. Enforcing `minVersion` requires bypassing/validating hits and guarding puts—not just `unless`.

## 10. `@CachePut`: `condition`/`unless` only control cache updates

`@CachePut` differs from `@Cacheable`: it **executes the method** to obtain a result and updates the cache with it, instead of returning a cache hit to skip invocation.

~~~java
@CachePut(
    cacheNames = "coursePublicV3",
    key = "#tenantId + ':' + #courseId",
    condition = "#tenantId > 0",
    unless = "#result == null || !#result.cacheable"
)
public CourseView refresh(long tenantId, long courseId) {
    return source.loadFresh(tenantId, courseId);
}
~~~

| Situation | Method runs? | Put into cache? |
| --- | --- | --- |
| `condition=false` | **Yes** | No |
| `condition=true`, `unless=false` | **Yes** | Yes if provider accepts |
| `condition=true`, `unless=true` | **Yes** | No |
| Method throws exception | Runs, yet fails | No successful result to put |

**Important:** `condition=false` on `@CachePut` does not skip the DB write/refresh. Never use cache annotations to decide whether business logic runs.

### 10.1. `@CachePut` does not delete the old value when the new result is uncacheable

If the cache holds v41 and `refresh` returns v42 with `cacheable=false`, `unless` vetoes **putting v42**. Value v41 **is not deleted automatically**. If v41 is no longer valid, invalidate it or switch keys/versions rather than relying only on `unless`.

### 10.2. Never arbitrarily stack `@Cacheable` and `@CachePut`

One annotation wants to **skip the method on hits**, the other wants to **always run the method**. Combining them on one method makes condition/result evaluation confusing, especially with `#result`. Split reads and refreshes into two operations with explicit contracts and test through Spring proxies.

## 11. `@CacheEvict`: has `condition`, no `unless`

`@CacheEvict` removes entries. It provides `condition`, `beforeInvocation`, and `allEntries`, yet **has no `unless` attribute**.

~~~java
@CacheEvict(
    cacheNames = "coursePublicV3",
    key = "#tenantId + ':' + #courseId",
    condition = "#tenantId > 0"
)
public void updateCourse(
        long tenantId, long courseId, CourseChange change) {
    repository.update(tenantId, courseId, change);
}
~~~

With default `beforeInvocation=false`, eviction runs after the method succeeds per the cache interceptor. If the method fails and throws, default eviction normally skips.

### 11.1. `beforeInvocation=true`

~~~java
@CacheEvict(
    cacheNames = "coursePublicV3",
    key = "#tenantId + ':' + #courseId",
    beforeInvocation = true
)
public void updateCourse(
        long tenantId, long courseId, CourseChange change) {
    repository.update(tenantId, courseId, change);
}
~~~

The entry is evicted **before** the method runs even if the method subsequently fails. If the source has not committed, a concurrent reader missing the cache can load the old snapshot and repopulate it before the writer commits. Hence `beforeInvocation=true` is not inherently more consistent.

### 11.2. `condition` and `@CacheEvict` timing

`condition` decides whether eviction runs per the evaluation context; `beforeInvocation` changes when it runs. When evicting before invocation, you cannot rely on an uncomputed result. When business rules require checking "update actually changed state" and "DB commit succeeded", use explicit outcome/transaction-aware invalidation instead of stuffing logic into an expression.

### 11.3. `allEntries=true` can be very costly

~~~java
@CacheEvict(cacheNames = "coursePublicV3", allEntries = true)
public void invalidateAll() {
    // Use only with operational planning and authorization.
}
~~~

A large Redis cache may need to scan/delete many keys depending on `RedisCacheWriter` and client setup. Never wipe everything just because one course was renamed; prefer exact keys, dependency invalidation, or generation bumps.

## 12. `@Cacheable(sync=true)` and `unless` restrictions

To limit concurrent misses loading the same key:

~~~java
@Cacheable(
    cacheNames = "coursePublicV3",
    key = "#tenantId + ':' + #courseId",
    sync = true
)
public CourseView find(long tenantId, long courseId) {
    return repository.loadPublic(tenantId, courseId);
}
~~~

`sync=true` asks supporting providers to coordinate per-key loaders within the cache operation. It **does not create a distributed lock across 8 JVMs** or guarantee the source loads only once cluster-wide.

In Spring Cache, key restrictions on `@Cacheable(sync=true)` include:

1. **Does not support `unless`.**
2. Supports only a single cache in the sync operation.
3. Cannot be arbitrarily combined with other cache-related operations on the same method.

~~~java
// Do not use: sync=true conflicts with unless in Spring Cache.
@Cacheable(
    cacheNames = "coursePublicV3",
    sync = true,
    unless = "#result == null"
)
public CourseView find(long courseId) {
    return repository.load(courseId);
}
~~~

### 12.1. When you need both single-flight and result vetoing

Consider:

- Using Caffeine `Cache.get(key, mappingFunction)` or `AsyncLoadingCache` with explicit loader/policy.
- Building a cache-aside service with **per-key single-flight** that only puts valid results; avoid non-atomic `getIfPresent → load → put`.
- Representing confirmed `NOT_FOUND` with a sentinel carrying a dedicated TTL if business permits.
- Using `unless` with `sync=false` when measured concurrency and source load are acceptable.

Across multiple JVMs, add source bulkheads or coordination/leases if the source cannot handle multi-JVM loads. TTL jitter and `sync=true` only partially address cache stampedes, and do not replace version fencing.

## 13. Spring proxies, self-invocation, and annotations not running

`@Cacheable` operates through a caching interceptor; in standard Spring proxy mode, calling a method on the same bean via `this.` bypasses the interceptor.

~~~java
@Service
public class CourseService {
    @Cacheable(
        cacheNames = "coursePublicV3",
        key = "#courseId",
        unless = "#result == null"
    )
    public CourseView find(long courseId) {
        return repository.load(courseId);
    }

    public CourseView findInternally(long courseId) {
        return this.find(courseId); // self-invocation via this
    }
}
~~~

On the `this.find` path, the annotation normally **does not apply** in default Spring proxy mode. Neither `condition` nor `unless` runs. Similarly, tests using `new CourseService()` without a Spring context/proxy do not trigger annotations.

### 13.1. Proxy checklist

- `@EnableCaching` or matching auto-configuration present.
- Bean created and managed by Spring.
- Call passes **through proxy**, not internal self-invocation.
- `CacheManager` and cache name exist; SpEL keys resolve cleanly.
- Method/class is proxyable under JDK/CGLIB configuration.

### 13.2. `CompletableFuture`/reactive results

Recent Spring Framework versions (e.g., 6.1) support certain `CompletableFuture`/reactive return types in the cache abstraction, yet adaptation and async provider retrieval depend on version and configuration. Never assume synchronous behavior carries over verbatim to async wrappers without testing your exact Spring Framework, `CacheManager`, and serializer.

## 14. TTL and eviction are independent of `condition`/`unless`

`condition` and `unless` do not configure expiration. Cacheable results still need lifetime and capacity bounds on the provider.

Spring Data Redis example:

~~~java
@Bean
RedisCacheConfiguration courseCacheConfig() {
    return RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofSeconds(120))
        .disableCachingNullValues();
}
~~~

This is only the config object; attach it to **`RedisCacheManager` and the right cache name**. Also verify serializer, key prefix, and Spring Data Redis version.

Caffeine example:

~~~java
CacheManager caffeineManager() {
    CaffeineCacheManager manager = new CaffeineCacheManager("coursePublicV3");
    manager.setCaffeine(Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .recordStats());
    return manager;
}
~~~

`maximumSize` is an entry-count eviction policy, not an exact heap-byte cap; `expireAfterWrite` bounds age from write/load time, without guaranteeing freshness if source data changes before TTL.

### 14.1. `unless = true` does not reset TTL for a new result

When a put is vetoed, no new value is written by that operation. If an old entry exists from another write path, `unless` **neither deletes nor updates its TTL**. That is why **skipping put** differs from **evicting**.

### 14.2. `condition = false` does not expire old entries

A request bypassing cache neither extends, shortens, nor deletes another entry's TTL via the annotation. When policies change, run explicit invalidation or namespace migration.

### 14.3. Never reset hard freshness deadlines between Redis and Caffeine

~~~text
T0 Redis L2 loads sourceVersion=42, hardExpiresAt=T0+120s.
T0+110s Caffeine L1 fetches value from Redis.
If L1 grants a fresh 30s TTL without checking hardExpiresAt:
T0+125s can still serve v42 past business deadline.
~~~

An L1 hit skips the method and never evaluates `unless`. Carry an envelope with `loadedAt`/`hardExpiresAt` or enforce `minVersion` checks when contracts require it.

## 15. Keys and authorization matter more than these two predicates

Here is a dangerous example:

~~~java
@Cacheable(
    cacheNames = "privateCourseV1",
    key = "#courseId",
    condition = "#tenantId > 0"
)
public CourseView privateCourse(
        long tenantId, long userId, long courseId) {
    authorization.checkAccess(tenantId, userId, courseId);
    return repository.privateProjection(tenantId, userId, courseId);
}
~~~

Once an authorized user populates the cache, the next call with the same `courseId` can hit **before the method executes**. `authorization.checkAccess` inside the method gets skipped.

### 15.1. Protective design

1. Authorization must live on a path that **always executes** before cached data is used, or cache only genuinely public data.
2. Keys must carry tenant, locale, projection, filters, and contract version whenever they alter results.
3. Never cache permission decisions whose staleness risk violates security SLOs.
4. Use `sourceVersion`/permission epochs or source checks aligned with revocation requirements.
5. Never treat a caller-supplied boolean `condition` as proof of authorization.

### 15.2. Why even adding `userId` to the key is not enough?

User-scoped keys prevent cross-user sharing, yet if permissions **are revoked** mid-TTL, cache hits still return ALLOWED. Correct keys are necessary, **not a guarantee of up-to-date authorization**.

## 16. Read-your-writes, replica lag, and stale fill

Suppose:

~~~text
T0 Primary and replica both hold course v41.
T1 Writer COMMITs primary v42.
T2 Old Redis entry is evicted.
T3 Replica lags at v41 for 2 seconds.
T4 Cache miss reads replica v41, puts with 120-second TTL.
~~~

The system amplified **2 seconds of replica lag into 120 seconds of stale cache**. Neither `unless="#result != null"` nor `condition="#tenantId > 0"` prevents this.

### 16.1. Freshness requirements must be modeled explicitly

- Eventual consistency: bounded staleness acceptable.
- Read-your-writes: after an UPDATE, client must see at least its committed version.
- Monotonic reads: a client that saw v42 must never revert to v41 if required by contract.
- Security-critical reads: require reliable verification to avoid serving revoked permissions.

### 16.2. `condition` to bypass eventual caches

~~~java
@Cacheable(
    cacheNames = "courseEventualV3",
    key = "#tenantId + ':' + #courseId",
    condition = "#requiredMinVersion == null"
)
public CourseView read(
        long tenantId, long courseId, Long requiredMinVersion) {
    return source.readMeetingVersion(
        tenantId, courseId, requiredMinVersion);
}
~~~

When `requiredMinVersion` is non-null, the annotation skips cache lookup. Still, the source must read the primary/caught-up replica or fail if the version is not reached, never silently querying an arbitrary replica.

### 16.3. Stale fill after invalidation

~~~mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as Primary / replica
    participant W as Writer
    participant Redis
    A->>DB: Read v41 (before publish)
    W->>DB: COMMIT v42
    W->>Redis: Invalidate / bump generation
    A->>Redis: SET v41 with new TTL
    Note over Redis: Stale fill without version fencing
~~~

`sourceVersion`, `minVersion`, generations, and **atomic** conditional stores at publish time are required for strong guarantees. `unless` sees a miss's v41 result without knowing a writer on another JVM just committed v42; even `SET NX` on an empty key post-invalidation would accept v41.

## 17. Caffeine L1 and Redis L2: annotations do not create multi-level caches automatically

~~~mermaid
flowchart LR
    Req["Spring request"] --> L1["Caffeine L1"]
    L1 -->|"Miss"| L2["Redis L2"]
    L2 -->|"Miss"| DB["DB/source"]
    DB --> L2
    L2 --> L1
~~~

A single `@Cacheable` using one cache manager does not automatically run this pipeline. `CompositeCacheManager` typically chooses the first manager supporting the cache name, **without reading L1, then L2, and filling L1**. True two-tier caching requires a dedicated service/decorator or specialized manager.

### 17.1. Which operation does `condition` govern?

If the annotation points to the Redis manager, `condition=false` bypasses **the Redis operation managed by that annotation**. Code inside the method could still read Caffeine manually. To bypass all tiers for strong reads, route and control the whole pipeline.

### 17.2. Which operation does `unless` govern?

If the annotation manages only Redis, `unless` vetoes Redis puts. It does not veto a manual `caffeine.put()` inside the method or a separate custom manager's put. Multi-level caches must align eligibility, TTL, and freshness across tiers.

### 17.3. Redis `DEL` does not delete pod L1s

Invalidating a Redis key does not purge Caffeine L1 across JVMs. You need fan-out events, generation checks, L1 TTLs, or controlled fallbacks. An L1 hit bypasses the method and all `unless` checks.

## 18. Transactions and invalidation ordering

DB transactions and Redis caching are two separate systems. Putting `@CachePut` or `@CacheEvict` on a method does not make Redis participate in PostgreSQL's atomic commit.

~~~text
Risk A:
    CachePut v42 -> DB ROLLBACK -> Redis holds uncommitted data.

Risk B:
    CacheEvict before COMMIT -> Reader misses, loads old v41
    -> Reader puts v41 with fresh TTL after DB COMMIT v42.
~~~

A common organization:

~~~text
BEGIN DB
  UPDATE course, bump sourceVersion
  INSERT outbox CourseChanged(version=42)
COMMIT
  -> event consumer
  -> invalidate Redis + Caffeine L1
  -> next loader reads sufficiently fresh source
~~~

Outboxes record intent atomically with the transaction, yet do not make events instantaneous or stop stale fills by themselves. `@TransactionalEventListener(phase=AFTER_COMMIT)` fits some in-JVM workflows, while crash-resilient systems need durable events/retries.

### 18.1. Post-method `@CacheEvict` is not guaranteed post-commit

Ordering among cache interceptors, transaction interceptors, and proxies varies with configuration. Never assume `beforeInvocation=false` guarantees Redis eviction executes **after the database has committed**. Test with real transactions and choose explicit boundaries.

### 18.2. Newer cache entries must never be overwritten by older loaders

If loader A with v41 arrives after writer B published v42, atomic conditional puts keyed on `sourceVersion`/generation are appropriate. SpEL running in one JVM does not become an atomic compare-and-set across Redis Cluster.

## 19. Metrics to verify the impact of both conditions

| Logical metric | Meaning |
| --- | --- |
| `cache_eligible_requests_total` | Requests eligible for caching |
| `cache_condition_bypassed_total` | Requests skipped via `condition=false` |
| `cache_unless_veto_total` | Results vetoed from put |
| `cache_hit_total` / `cache_miss_total` | Hits/misses on actual lookups |
| `cache_put_total` | Successful puts per cache/provider |
| `source_load_total` | Real repository/source invocations |
| `source_load_duration_seconds` | Source latency, p95/p99 |
| `api_request_duration_seconds` | End-to-end latency |
| `redis_cache_operation_seconds` | Redis GET/SET/DEL latency |
| `cache_payload_bytes` | Result payload sizes by bucket |
| `cache_eviction_total` | TTL/size/explicit removals per provider |
| `db_query_total` / `db_pool_wait_seconds` | Source QPS/pool pressure |
| `cache_stale_response_total` | Responses breaching freshness SLO |
| `cache_invalidation_lag_seconds` | DB commit to cache invalidation lag |
| `cache_expression_error_total` | SpEL/caching policy failures |

These are illustrative metric names; **Spring Cache does not emit all of them automatically**. Counts for `condition=false` and `unless=true` especially require custom instrumentation. Caffeine stats, Micrometer, and Redis exporters cover part of the picture.

### 19.1. Compute hit ratio with the right denominator

If 30% of requests evaluate `condition=false`, they **never look up the cache**. Never count them as cache misses when computing lookup efficiency:

~~~text
Eligibility rate = eligible requests / total requests
Cache hit ratio  = cache hits / actual cache lookups
Source avoidance = requests not hitting source / total requests
~~~

### 19.2. Cost of vetoing

If `unless` vetoes all large results, Redis RAM drops while database/serializer CPU rises as those requests miss repeatedly. Monitor veto rate by payload bucket alongside source loads/sec and heap/GC to decide whether to paginate, split projections, or compress.

### 19.3. Protecting cardinality and privacy

Never put full cache keys, user IDs, tokens, or high-cardinality tenant IDs into metric labels. Use cache name, outcome, type, and size buckets; for hot keys, rely on sampled traces/logs with masking and RBAC.

## 20. Integration test: proving evaluation order

To verify, create a service counting actual method runs:

~~~java
@Service
public class CacheRuleProbe {
    private final AtomicInteger sourceCalls = new AtomicInteger();

    @Cacheable(
        cacheNames = "probeV1",
        key = "#p0",
        condition = "#p1",
        unless = "#result == null || #result.startsWith('SKIP')"
    )
    public String lookup(String key, boolean allowCache) {
        int call = sourceCalls.incrementAndGet();
        if ("missing".equals(key)) {
            return null;
        }
        if ("large".equals(key)) {
            return "SKIP-" + call;
        }
        return "VALUE-" + call;
    }

    public int calls() {
        return sourceCalls.get();
    }
}
~~~

This illustrative service needs `@EnableCaching` and must be called **through the Spring proxy**. It uses `#p0` and `#p1` to avoid depending on parameter-name metadata.

### 20.1. Scenario `condition=true`, `unless=false`

~~~text
Cache starts empty, sourceCalls=0.
lookup("K", true) -> VALUE-1, calls=1, put K.
lookup("K", true) -> VALUE-1, calls=1, HIT.
~~~

### 20.2. Scenario `condition=false`

~~~text
lookup("B", false) -> source runs, no lookup/put for B.
lookup("B", false) -> source runs again, no lookup/put for B.
~~~

If K was already cached, `lookup("K", false)` still bypasses and calls source; entry K **is not evicted**.

### 20.3. Scenario `unless=true`

~~~text
lookup("large", true) -> SKIP-..., no put.
lookup("large", true) -> new SKIP-..., source runs again.
lookup("missing", true) -> null, no put.
lookup("missing", true) -> null, source runs again.
~~~

### 20.4. Simple Spring test example

~~~java
@SpringBootTest
@EnableCaching
class CacheRuleProbeIntegrationTest {
    @Autowired CacheRuleProbe probe;
    @Autowired CacheManager cacheManager;

    @Test
    void conditionBypassesLookupAndUnlessVetoesPut() {
        Cache cache = cacheManager.getCache("probeV1");
        assertNotNull(cache);
        cache.clear();

        int before = probe.calls();
        String first = probe.lookup("course-735", true);
        String second = probe.lookup("course-735", true);
        assertEquals(first, second);
        assertEquals(before + 1, probe.calls());

        probe.lookup("large", true);
        probe.lookup("large", true);
        assertEquals(before + 3, probe.calls());
        assertNull(cache.get("large"));

        probe.lookup("bypass", false);
        probe.lookup("bypass", false);
        assertEquals(before + 5, probe.calls());
        assertNull(cache.get("bypass"));
    }
}
~~~

This assumes JUnit 5, Spring Test, proper imports, and a `CacheManager` bean dedicated to `probeV1`. In real tests, use an isolated in-memory manager like `ConcurrentMapCacheManager("probeV1")`, never `clear()` production Redis; avoid running tests sharing counters/namespaces in parallel.

### 20.5. Testing "`unless` does not apply on hit"

~~~text
1. In isolated test cache, directly seed K="OLD".
2. Call lookup("K", true).
3. Returns "OLD", sourceCalls does not increment.
4. Even if running the method now would return null or "SKIP",
   unless does not remove the existing value.
~~~

This is a critical check for authorization/freshness rules: if `OLD` must not be served, enforce policy **before or on hit**, not only via post-result `unless`.

## 21. Extended test matrix

| Case | Setup | Expectation |
| --- | --- | --- |
| `condition` false, cache empty | Bypass input | Method runs, no put |
| `condition` false, cache has K | K exists | Method runs, K remains intact |
| `condition` true, cache hit | K exists | Method skipped, `unless` not evaluated on new result |
| `condition` true, cache miss | Valid result | Method runs, put when `unless` false |
| `unless` true | Oversized result | Method runs, no put |
| Null result | Source returns null | Null-safe `unless`, uncached if policy forbids |
| `Optional.empty` | Optional return | Verify `#result` adaptation |
| Source timeout | DB error | Exception never turns into `NOT_FOUND` |
| SpEL missing parameter names | Build without `-parameters` | `#p0` still works |
| SpEL null dereference on result | Null result | Test catches expression error |
| `@CachePut` `condition=false` | Refresh method | Method still runs, no put |
| `@CachePut` `unless=true` | Invalid result | No new put; old entry not auto-deleted |
| `@CacheEvict` default | Method fails | Do not assume entry was deleted |
| `@CacheEvict` `beforeInvocation` | Method fails | Eviction may have occurred upfront |
| `sync=true` + `unless` | Conflicting annotations | Unsupported config detected |
| Self-invocation | `this.cachedMethod()` | Interceptor bypassed in proxy mode |
| Tenant isolation | Two tenants with same `courseId` | No shared value leakage |
| Authorization revoke | Stale `ALLOWED` cached | Never serve stale permission past security SLO |
| Source `minVersion` | Cache v41, need v42 | Bypass/validate hit, load sufficiently fresh source |
| Replica lag | Replica v41, primary v42 | Never publish v41 against freshness policy |
| Stale fill | Loader A arrives after invalidation | Version/generation guard works |
| Multi-instance L1 | Redis evicted, L1 remains | Fan-out/resync or hard deadline enforced |
| Concurrent miss | 100 requests same key | Measure source loads, coordinate per provider |
| Redis outage | L2 timeout | Fallback bounded with timeouts/bulkheads |
| Rolling deployment | Two versions share cache | Compatible key/schema migration |

### 21.1. Concurrency testing

When using `sync=true`, use latches/barriers to make multiple callers miss key K simultaneously and count real source invocations. Never rely on `Thread.sleep(10)`. Across multiple JVMs/Redis, test multi-instance concurrency since local sync creates no distributed lease.

### 21.2. Transaction testing

Use two independent transactions/connections: reader starts before commit, writer commits and invalidates, slow loader completes afterward. Inspect actual values in Redis and Caffeine L1 rather than mocking service results.

## 22. Case study exercise: course caching and read-your-writes

An online learning platform runs 8 Spring Boot instances, Caffeine L1, Redis L2, and PostgreSQL primary/read replicas. The metadata API serves **20,000 requests/s**; **15%** of requests require reading at least a freshly committed version. Some results are oversized, and some IDs do not exist. A team proposes:

~~~java
@Cacheable(
    cacheNames = "courseV3",
    key = "#courseId",
    condition = "#result != null",
    unless = "#result.sourceVersion < #minVersion",
    sync = true
)
public CourseView read(
        long tenantId, long userId,
        long courseId, Long minVersion) {
    authorization.checkAccess(tenantId, userId, courseId);
    return replica.load(courseId);
}
~~~

They believe this config ensures only non-null results are cached, no stale reads occur, cluster-wide duplicate loads are eliminated, and tenant is unnecessary in the key.

**Questions:**

1. List at least four direct bugs in the annotation and method.
2. How should `condition` be changed so the 15% of requests needing `minVersion` bypass the eventual cache?
3. Why does `unless` fail to stop a v41 cache hit when the client requires v42?
4. Write a null-safe `unless` to avoid caching nulls, and state its limitation.
5. If `sync=true` is removed to use `unless`, how do you prevent duplicate loads on hot keys?
6. What is a suitable key for public metadata across multiple tenants and locales?
7. Why is placing authorization inside a `@Cacheable` method dangerous?
8. If all large DTOs are vetoed, what happens to DB QPS and p99?
9. Does `@CachePut` with `condition=false` still invoke the update method?
10. How can a loader reading lagging replica v41 write back to Redis after a v42 commit? What blocks it?
11. Pick at least eight metrics and six test cases before rollout.

### 22.1. Suggested solutions

**1.** `condition` uses `#result` prior to invocation; `sync=true` forbids `unless`; key omits tenant/user/locale/projection scope; authorization inside the cached method is skipped on hits; `unless` does not guard hits; missing null checks on `#result` and `minVersion`; replica does not satisfy read-your-writes automatically.

**2.** `condition = "#minVersion == null"` bypasses the cache for version-constrained requests. Still, the source path must read primary/verified replicas or fail if the version is not met.

**3.** On a cache hit, the method does not run so there is no fresh result for `unless` to inspect. You must bypass or validate version **before serving hits**.

**4.** Example: `unless="#result == null"`. It blocks null puts on misses, **does not fix** source errors converted to null, and does not delete existing entries.

**5.** Use Caffeine atomic loaders/`AsyncLoadingCache`, a single-flight service, bounded DB concurrency, and cross-JVM coordination if source load requires it.

**6.** Example: `course-public:v3:tenant=17:locale=vi:id=735`. For user-specific data, do not merely add `userId` and drop authorization; enforce proper permission checks.

**7.** Cache hits skip the method, skipping `authorization.checkAccess`. Auth must sit on a path that always executes.

**8.** Consistently vetoed large results cause repeated misses, driving up DB QPS and p99. Split pages/projections, and measure hotness, payload bytes, CPU/GC, and source budgets.

**9.** Yes. `@CachePut` still executes the method; `condition` governs only the cache update.

**10.** A loader reads v41 during replica lag and can `SET` v41 into the cleared key after DB commit v42. You need `sourceVersion`, `minVersion`/generation, a sufficiently fresh source, and atomic conditional publishing.

**11.** Metrics: eligibility, bypass, veto, hit/miss, source loads, DB QPS/pool wait, Redis RTT, payload bytes, API p95/p99, invalidation lag, rejected stale fills. Tests: `condition` bypass, `unless` null/large veto, hit skips `unless`, `sync`/`unless` conflict, self-invocation, tenant isolation, authorization revocation, replica lag, stale fill, Redis outage.

## 23. Checklist before using `condition` and `unless`

~~~text
Is the goal to bypass lookup or veto cache put?
Does condition use only pre-invocation data?
Does unless genuinely need #result post-invocation?
Remembered that unless=true means DO NOT store result?
Is the unless expression null-safe and Optional-aware?
Are SpEL parameter names backed by -parameters, or using #p0/#root.args?
Avoided confusing condition=false with rejecting requests/authorization?
Understood condition=false skips the cache without deleting entries?
Understood unless=true does not evict existing entries?
Verified @Cacheable HIT bypasses the method and unless as expected?
Do keys include tenant, locale, projection, filters, and schema version?
Does authorization run even when a cached value HITs?
Do minSourceVersion requests bypass/validate cached entries?
Understood @CachePut still executes the method when condition=false?
Understood @CacheEvict has condition but no unless, and beforeInvocation is clear?
Is cache invalidation aligned with the DB commit boundary?
Does sync=true conflict with unless or multiple cache operations?
If sync is omitted, does the source have single-flight/bulkheads against stampedes?
Are timeouts/503s prevented from turning into fake null/NOT_FOUND?
Do confirmed NOT_FOUNDs have separate negative TTLs/invalidation?
Do vetoed oversized results avoid excessive repeated source queries?
Is the actual CacheManager Redis, Caffeine, or custom multi-tier?
Were Spring proxies and self-invocation tested with real beans?
Are TTL/eviction configured independently of condition/unless?
Does Redis L2 → Caffeine L1 preserve loadedAt/hard deadlines?
Do replica lag and stale fills require sourceVersion/generation CAS?
Does a new policy invalidate old entries/switch namespaces when needed?
Do metrics cover hit/miss, bypass, veto, source QPS, and p95/p99?
Do tests cover hit, miss, exception, null, Optional, and concurrency?
Have multi-JVM, Redis outage, auth revocation, and DB transactions been tested?
~~~

**Takeaway:** In Spring Cache, **`condition` decides whether to look up the cache before the method runs**, while **`unless` decides whether to skip putting the result after it has been computed**. `condition=false` never blocks the method; `unless=true` never deletes an old entry; `@Cacheable` hits normally skip the method and do not evaluate `unless` against any fresh result. `@CachePut` always executes the method, `@CacheEvict` has `condition` but no `unless`, and `@Cacheable(sync=true)` does not support `unless`. These two predicates only behave properly alongside **properly scoped cache keys, authorization, TTLs, invalidation, version fencing, stampede protection, and source load measurement**.
