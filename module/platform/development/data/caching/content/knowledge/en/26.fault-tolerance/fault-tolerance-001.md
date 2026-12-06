# Distinguishing Cache Errors from Normal Cache Misses

When an application calls Redis to fetch a product, two situations look very similar on the surface: **Redis validly replies that the key does not exist**, or **Redis fails to reply due to a connection loss/timeout**. If the code handles both by returning `null` and then querying PostgreSQL, the application loses the information needed to protect the data source. In a normal state, a cache miss is an expected part of the cache-aside algorithm. When a Redis Cluster experiences an outage, thousands of "false misses" can simultaneously flood the database, causing **cascading failures from the cache to the authoritative source**.

Even more dangerously, some systems turn a cache error into `NOT_FOUND` and return HTTP 404, or use a count of `0` to replace an unverified result. A Redis timeout does not prove that a product was deleted, an order does not exist, or a balance is zero. **Properly classifying cache outcomes is a prerequisite for maintaining both performance and correctness.**

The lesson **"Distinguishing Cache Errors from Normal Cache Misses"** belongs to the **Fault Tolerance** chapter of the **DATA_CACHING** module. The goal of the module is to design caches to **reduce latency and source load**, while controlling **freshness, correctness, and capacity**; practicing cache keys, TTL, eviction, invalidation, cache stampede prevention, distributed caching with **Caffeine, Redis, and Spring Cache**, and measuring operational effectiveness. Here we learn how to **define HIT/MISS/STALE/ERROR states**, distinguish Redis errors, codec errors, loader errors, and source errors, choose business-driven fallbacks, limit traffic when the cache fails, and test and observe the system.

## 1. An Incident Story: "Redis Timeout" Turns into "Out of Stock"

Suppose there is an endpoint:

```http
GET /api/products/p-42/availability HTTP/1.1
Authorization: Bearer <redacted>
```

The application initially uses:

```java
public Availability getAvailability(ProductKey key) {
    Availability cached = cache.get(key);
    if (cached != null) {
        return cached;
    }
    return repository.loadAvailability(key);
}
```

This snippet is only safe if `cache.get` has a clear contract: **return null only when the entry is not found, while errors must be reported separately**. However, an overly "convenient" wrapper might do:

```java
Availability get(ProductKey key) {
    try {
        return redisGet(key);
    } catch (Exception ignored) {
        return null;
    }
}
```

From that point on, every Redis error is treated as a miss. When the Redis Cluster loses connectivity, the API does not see cache errors, and thousands of requests go straight to the database together. If the source-calling code continues with:

```java
try {
    return repository.loadAvailability(key);
} catch (Exception ignored) {
    return Availability.outOfStock(); // Dangerous: a DB error is not out of stock.
}
```

then **cache loss + overloaded source** turns into incorrect inventory data.

### Foundational Principle

> **Not having a cached value is completely different from not knowing whether a cached value exists because the cache backend is failing.**

Both states may lead to the same action of reading the source, but **their causes, metrics, retry budgets, and result reliability are different**.

## 2. Modeling Cache Lookup States

At least the following states should be separated:

| State | Meaning | What can be asserted? |
| --- | --- | --- |
| **HIT_VALID** | Cache has a value, matching schema/scope and still valid | Can be used according to the freshness/consistency contract |
| **MISS** | Cache validly replied that no usable entry exists | Unknown whether the source has data |
| **HIT_STALE** | An old copy exists, past soft TTL or requiring refresh | Use only if the stale policy permits |
| **EXPIRED/INVALID** | Entry is ineligible for use due to hard deadline/schema/version/scope | Must not be treated as a valid hit |
| **CACHE_UNAVAILABLE** | Cannot determine entry due to cache I/O error, timeout, failover | Must not conclude the cache is empty |
| **CACHE_DECODE_ERROR** | Received bytes/value, but decoding or envelope validation failed | The entry has an issue, not synonymous with business NOT_FOUND |
| **CACHE_OPERATION_REJECTED** | Cache operation rejected by policy, quota, or configuration | Not a source result |

The application does not necessarily expose all states as a public enum; however, **metrics, logs, and fallback orchestration must preserve the cause**.

### A Decision Flowchart

```mermaid
flowchart TD
    A[Authenticated/authorized request] --> B[Read cache]
    B --> C{Lookup outcome}
    C -->|HIT_VALID| H[Return value if contract is met]
    C -->|MISS| L[Read source via single-flight/budget]
    C -->|HIT_STALE| S{Stale policy permits?}
    S -->|Yes, within deadline| ST[Return labeled stale; controlled refresh]
    S -->|No| L
    C -->|UNAVAILABLE / DECODE_ERROR| E[Mark cache degraded]
    E --> F{Source budget available?}
    F -->|Yes| L
    F -->|No| D[Degraded / 503 / fail-closed per business logic]
    L --> G{What did source return?}
    G -->|FOUND| P[Return value, cache put if safe]
    G -->|Valid NOT_FOUND| N[Return domain NOT_FOUND; negative cache if appropriate]
    G -->|SOURCE_ERROR| X[Return error or permitted fallback]
```

Note that **source states** are a separate axis: `FOUND`, `NOT_FOUND`, `FORBIDDEN`, `SOURCE_UNAVAILABLE`, `CONFLICT` cannot be inferred from a cache miss.

## 3. A Cache Miss Is a Successful Result of the Cache API

A simple Redis request:

```redis
GET "product:{tenant-A}:p-42:v3"
```

If Redis processes it successfully but the key does not exist, the RESP-level response is a form of **nil/null bulk reply** (represented appropriately depending on the RESP version/client). That is a **valid cache miss**.

Example observed via `redis-cli`:

```text
GET product:p-42
(nil)
```

This can happen because:

- The key has never been cached.
- The key's TTL has expired.
- The key was evicted due to a memory policy.
- The application proactively invalidated it after a source change.
- The cache recently started up or Redis data was legitimately cleared.
- The namespace/key version changed during a deployment.
- The key was constructed from different parameters than the stored key.

From a `GET` returning nil, **you cannot automatically know for sure whether the cause is expiry, eviction, or never having existed**. Analyzing it requires expiration/eviction statistics, invalidation traces, key versions, and timestamps.

### Two Things Redis nil Does *Not* Prove

1. It **does not prove PostgreSQL does not have product p-42**.
2. It **does not prove parallel requests will only generate one source query**.

In cache-aside, a normal miss leads to a **bounded loader**, and the loader determines the business result.

## 4. A Cache Error Means the Entry State Is Inconclusive

In contrast to a miss, a Redis timeout can occur:

```text
Client -> GET key K
          (network timeout)
Client does not know:
  - Whether Redis received the command
  - Whether key K exists
  - What the current value is
  - Which node the Cluster is routing K to
```

This uncertainty cannot be turned into an assertion that "K does not exist."

| Situation | Correct Interpretation |
| --- | --- |
| GET returns valid nil | MISS |
| GET returns valid serialized value | Possible HIT; still must check schema/scope/freshness |
| TCP connect refused | CACHE_UNAVAILABLE |
| Pool acquisition timeout | CACHE_UNAVAILABLE / RESOURCE_EXHAUSTED |
| Redis command timeout | CACHE_UNAVAILABLE / UNKNOWN_OUTCOME |
| Redis auth rejected | CACHE_UNAVAILABLE / CONFIG_OR_PERMISSION_ERROR |
| Unhandled `MOVED`/`ASK` by client | Routing/topology issue, not a miss |
| Corrupted JSON payload | CACHE_DECODE_ERROR |
| Out of memory on SET | CACHE_WRITE_ERROR, does not make the source NOT_FOUND |
| Source SQL returns 0 rows | Business result may be NOT_FOUND, not a cache miss |

A cluster-aware Redis client can handle redirects automatically, but when retries/deadlines are exceeded it must still **classify the failure** rather than emitting a false cache miss.

## 5. "Product Not Found" Is a Domain Result, Not a Cache State

An authoritative source may return:

```text
Database query successful:
    0 rows for product (tenant-A, p-42)
    -> Domain NOT_FOUND
```

That result is different from:

```text
Redis query successful:
    no cached entry for (tenant-A, p-42)
    -> Cache MISS
```

And also different from:

```text
Redis query failed:
    connection timed out
    -> Cache UNAVAILABLE
```

An API may need four states:

```text
FOUND(ProductCard)
NOT_FOUND
FORBIDDEN
SOURCE_UNAVAILABLE
```

Do not let a cache wrapper return `null` with three meanings: MISS, NOT_FOUND, and NETWORK_ERROR. Callers cannot perform proper fallbacks if information is lost at the adapter layer.

### An Example with Orders

If Redis errors while reading `order-123`, you must not automatically return HTTP 404. For an order, returning 404 is only valid when source/authorization logic confirms that state according to the contract. If the database is also unavailable, a `503 Service Unavailable` may be more accurate than `404` because **it is unknown whether the order exists**.

## 6. Caching Null and Negative Caching: Two Different Concepts

There are valid source results where "no object exists." The application may choose **negative caching**:

```json
{
  "kind": "NOT_FOUND",
  "sourceRevision": 42,
  "validatedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:00:05Z"
}
```

This entry **exists in the cache**, so at the cache layer it is a **HIT**, while the payload carries the business meaning **NOT_FOUND**.

| Cache lookup | Value in cache | Business result |
| --- | --- | --- |
| MISS | No entry | Unknown |
| HIT | `FOUND(ProductCard)` | FOUND |
| HIT | `NOT_FOUND` (negative entry) | NOT_FOUND verified at cache time |
| ERROR | No value received | Unknown |
| HIT | `FOUND(count=0)` | Successful count equal to 0 |

**Do not turn timeout errors into negative entries**: if Redis/DB flickers and gets cached as NOT_FOUND, the system could return false 404s for many seconds/minutes.

### Negative TTL Usually Must Differ from Positive TTL

A resource may have just been created, or permissions/states may have just changed. Therefore, negative TTL usually needs to be **short and tied to CREATE/permission-change invalidation**. There is no single TTL number right for every business case. Especially for newly created data, read-your-writes may require bypassing the negative cache or requiring minRevision.

## 7. Caching Zero, Empty Strings, and Empty Collections

A common programming language bug:

```javascript
const count = await redisGetCount(key);
if (!count) {
  return calculateFromDb();
}
return count;
```

If `count=0`, the `if (!count)` branch treats it as a miss, even though 0 is a **valid result**. Similarly:

- `""` can be a valid string.
- `false` can be a valid Boolean.
- `[]` can be a valid empty query result.
- `Optional.empty()` can represent the source having no data; Spring/cache providers have their own policies for storing it.

Hit/miss should be represented by an **explicit status**, rather than relying on the truthiness of a value.

For example:

```text
CacheRead = Hit(value) | Miss | Unavailable(error) | Invalid(reason)
DomainRead = Found(value) | NotFound | Forbidden | SourceFailure
```

These two types correspond to **two abstraction layers**. Keeping them separate ensures accurate metrics and fallbacks.

## 8. Redis Cluster: Routing Errors Are Not Cache Misses

In Redis Cluster, a key belongs to a specific hash slot. When topology changes, a client may encounter:

| Signal | Common Meaning | Correct Handling |
| --- | --- | --- |
| `MOVED` | Slot owner has changed | Cluster-aware client updates route and retries with bounds |
| `ASK` | Slot is migrating; temporary redirect | Client sends according to slot migration protocol, with deadline |
| `TRYAGAIN` | Operation temporarily cannot be processed | Retry with backoff and limit |
| `CLUSTERDOWN` | Cluster cannot serve requests yet | Mark unavailable; circuit breaker/fallback |
| `READONLY` | Node does not accept writes due to role or state | Classify write error/topology; not absent key |
| Connection reset/timeout | Connection path uncertain | Mark unavailable; consider unknown outcome |
| `NOAUTH`/`NOPERM` | Wrong Auth/ACL | Redis config/permission error; do not hot-retry infinitely |

**Do not manually parse `MOVED` into "key is not here so it does not exist"**. A proper Cluster-aware Redis client will route it; if it ultimately fails, that is cache backend unavailable, not a miss.

### Timeouts and Unknown Outcomes of Cache Writes

With `GET`, a timeout leaves the client unaware of the value; an idempotent retry under read semantics is usually acceptable within budget. With `INCRBY` or an update script, **a timeout can occur after Redis has already executed the command**. Retrying blindly can **apply the side effect twice**.

Therefore, reading the cache and writing counters/locks require **different retry policies**. A cache error is not always safe to retry without bounds.

## 9. Redis nil vs Exceptions in Java/Spring

With `StringRedisTemplate`:

```java
String json = redis.opsForValue().get(key);
```

On a normal synchronous Redis call path:

- If the command succeeds but the key is absent, `json` is usually `null`.
- If the command fails, the implementation/driver may throw `DataAccessException` or an equivalent error.
- If the command succeeds and returns a string not matching the JSON schema, the error occurs at the **deserialization layer**, not as a miss.

An adapter should not do:

```java
try {
    return redis.opsForValue().get(key);
} catch (RuntimeException error) {
    return null; // Hides the root cause.
}
```

Instead, **preserve the error outcome type** so the service layer decides whether to use a fallback or return degraded.

### Beware of Pipeline/Transaction APIs

Some Redis client abstractions have special return semantics when called inside a pipeline/transaction. Do not take a `null` result on a **special command path** and immediately assume it is a GET miss like on the normal synchronous path. Check the contract of the client/version in use and run integration tests against real Redis.

## 10. Caffeine: Local Caches Can Also Encounter Errors

Caffeine operates inside the JVM without a Redis round-trip, yet **loading does not always succeed**.

You may encounter:

- `Cache.getIfPresent(key)` returns null because native Caffeine has no value.
- `Cache.get(key, loader)` invokes the loader and the loader throws an exception.
- `LoadingCache.get` returns an error from the loader.
- An async loader future completes exceptionally or is cancelled.
- A cache entry is evicted/expired; this is an expected miss.
- The application exceeds heap budget or experiences long GC pauses; this should not be treated as a "normal miss."
- `refreshAfterWrite` has refresh/error mechanics depending on mode; verify the behavior of the actual provider.

### Distinguishing Two Read Paths

```java
ProductCard cached = caffeineCache.getIfPresent(key);
```

Returns null when there is no value in the native cache; that is a **cache miss**, which does not prove the source lacks the product.

```java
ProductCard value =
    caffeineCache.get(key, k -> repository.loadCard(k));
```

This path **combines lookup and loader**. If the repository times out, the error travels through the loader path. Do not label that error **CACHE_UNAVAILABLE** just because the stack trace passes through Caffeine: the true cause is **SOURCE_UNAVAILABLE**.

**Classify by where the error originated**, not merely by the outermost wrapper class name.

## 11. Spring Cache: `Cache.get(key)` and Cached Nulls

The Spring Cache abstraction provides:

```java
Cache.ValueWrapper wrapper = cache.get(key);
```

Important contract:

- `wrapper == null` typically represents no mapping in the cache → **MISS**.
- `wrapper != null` indicates a mapping exists, though `wrapper.get()` **may be null** if the implementation allows cached nulls.
- If `cache.get(key)` throws a provider error, that is a **CACHE ERROR**.
- `Cache.get(key, Callable)` may invoke the source loader in the same API; exceptions here must distinguish **loader failure** from backend error.

Example:

```java
Cache.ValueWrapper wrapper = cache.get(key);

if (wrapper == null) {
    // Cache MISS.
} else {
    Object value = wrapper.get();
    // value may be null depending on provider policy.
}
```

Do not do:

```java
Object value = cache.get(key).get(); // NPE on MISS.
```

And do not conclude `value==null` is necessarily a miss across all Spring Cache implementations. Between native Caffeine and the Spring adapter, null support can differ because Spring uses a sentinel/adaptation mechanism.

## 12. `@Cacheable` Can Hide the Difference If Uninstrumented

A method:

```java
@Cacheable(
    cacheNames = "productCard",
    key = "#p0.tenantId().toString() + ':' + #p0.productId().toString()"
)
public ProductCard read(ProductKey key) {
    return repository.loadCard(key);
}
```

From the controller side, you only see `ProductCard` returned or an exception. At the cache interceptor, however, any of the following can occur:

1. HIT → **method body is not executed**.
2. MISS → repository is called, then cache is put.
3. Cache GET error → depending on `CacheErrorHandler`, it may **propagate the error or bypass the cache** to call the repository.
4. Cache PUT error → the method retrieved the source value, but caching failed; the error may be handled per configuration.
5. Loader/source error → error from repository, not a cache miss.

**If you only count repository invocations**, you can confuse valid MISSes with CACHE_UNAVAILABLE triggering fallbacks. Metrics are needed at the cache operation level, not just at the business method.

### The Self-Invocation Trap

In standard Spring proxy mode, calling `this.readCached(...)` inside the same bean can bypass the caching interceptor. As a result, every request queries the DB. This is a **configuration/proxy bypass**, not a Redis miss or Redis outage.

You must test through the actual Spring bean/proxy and verify the runtime `CacheManager`/cache adapter is correct.

## 13. `CacheErrorHandler`: Handling Errors Does Not Mean Fixing the Cache

Spring Cache allows configuring a `CacheErrorHandler` for errors in the corresponding cache operations, including GET/PUT/EVICT/CLEAR.

There are two common handling approaches:

- **Propagate:** let the cache error bubble up to the caller. Suitable when there is no safe fallback source, or when the failed operation carries correctness risks.
- **Suppress/log:** ignore the cache error so code continues in certain situations, such as a cache GET error when the source can still serve.

**Suppressing a GET error typically causes the system to proceed as a cache miss at the annotation layer**, calling the method/source loader. This is **fail-open for availability**, not proof that Redis returned a miss. Without instrumenting suppressed errors, dashboards may show rising DB load while the cache appears to have "zero errors."

### Sketch of a Differentiating Handler

```java
import org.springframework.cache.Cache;
import org.springframework.cache.interceptor.CacheErrorHandler;

final class ReadFallbackCacheErrorHandler
        implements CacheErrorHandler {

    @Override
    public void handleCacheGetError(
            RuntimeException exception, Cache cache, Object key) {
        // Emit metric: cache_get_error, region, exception family.
        // DO NOT log raw key if it contains tenant/user/PII.
        // Only suppress GET if source fallback has a budget at another layer.
    }

    @Override
    public void handleCachePutError(
            RuntimeException exception, Cache cache,
            Object key, Object value) {
        // Cache write failed: source read may still have succeeded.
        // If write failure is unacceptable, propagate.
        // This example intentionally propagates so the caller knows.
        throw exception;
    }

    @Override
    public void handleCacheEvictError(
            RuntimeException exception, Cache cache, Object key) {
        // Eviction failure can leave stale entries -> do not ignore unconditionally.
        throw exception;
    }

    @Override
    public void handleCacheClearError(
            RuntimeException exception, Cache cache) {
        throw exception;
    }
}
```

This is a **policy illustration**, not a configuration to turn on verbatim in every service. The handler must be registered using the method appropriate for the Spring version in use, such as a suitable `CachingConfigurer`, and **interceptor ordering with source fallbacks must be tested**.

### The Problem with Suppressing

If GET errors are suppressed without a source limiter, 50,000 requests/s can flood PostgreSQL. If EVICT errors are suppressed after commit, an old cached value can still be served even though the DB was updated. **Policies must be chosen per operation and business case**, not just "ignore all errors."

## 14. Failed GET, PUT, and EVICT Have Different Consequences

| Operation | On Error | Main Risk | Policy to Consider |
| --- | --- | --- | --- |
| **GET** | Unknown whether value exists | False miss leading to DB storm | Bounded fallback or degrade |
| **PUT** | Cannot store new result | Reduced hit rate; cache may keep previous value depending on update path | Observe; check consistency/stale policy |
| **EVICT** | Old copy may remain | Stale read after DB commit | Retry/outbox, version floor, fail-closed if mandatory |
| **CLEAR** | Uncertain whether cache region is empty | Old entries not removed | Do not assert purge succeeded on error |
| **LOCK/UNLOCK** | Outcome may be unknown | Duplicate loader, held lease, or deleting wrong lock | Token, lease, bounded wait, idempotency |
| **INCRBY** | May have applied before timeout | Double increment on retry | Dedupe/event ID, CAS/reconciliation |

A failed PUT **does not necessarily** make the current source-read response wrong; however, if PUT participates in a refresh/version-guard protocol for coherence, it can affect future reads. A failed EVICT can be more severe than a failed GET.

**Do not mix cache read errors with consistency maintenance errors.**

## 15. Fail-Open and Fail-Closed Depend on Data Type

**Fail-open on cache read:** cache fails → still allow reading from the source within budget to maintain service.

**Fail-closed:** if required data/verification capability cannot be guaranteed, reject or degrade rather than returning unverified results.

| Use Case | Handling Direction on Cache Error |
| --- | --- |
| Public product description page | Read DB/read model while source budget remains |
| Product recommendations | May omit recommendations or return a safe fallback |
| Notification count badge | May hide badge or show "updating", do not fabricate a fake 0 |
| Bounded-stale operational dashboard | May return stale within hard freshness deadline and attach `asOf` |
| Finalized report | Fetch durable artifact/snapshot, do not treat Redis as source |
| Available stock quantity | Decide inventory hold/deduction in source transaction |
| Revoked permissions | Must check permissions at trusted source/policy; do not fail-open from wrong cache |
| Payment limits / security rate limits | Do not disable controls just because Redis failed |
| Identity or auth tokens | Do not treat inability to fetch cache as "allowed" |
| Write flows requiring strong invalidation | Require retry/compensation/version check before confirming consistency |

**"Cache is an optional optimization" does not mean every operation can safely ignore cache errors.** Many organizations use Redis for rate limiting, distributed locks, or session/auth; those can be **business dependencies**, no longer best-effort cache-aside.

## 16. Place Authorization Before Both Cache Hits and Fallbacks

Unsafe example:

```java
@Cacheable(cacheNames = "orderById", key = "#orderId")
public Order read(UserPrincipal actor, UUID orderId) {
    authorization.assertCanRead(actor, orderId);
    return repository.load(orderId);
}
```

If a cache hit causes Spring to skip the method body, `authorization.assertCanRead` might **not run**, which is especially dangerous if the key lacks tenant/actor/visibility scope.

A better structure:

```text
API
  -> AuthorizedOrderFacade (always invoked)
       -> validate authenticated tenant/actor
       -> authorize scope/permission
       -> CachedOrderReader
            -> cache lookup / bounded source fallback
```

- Keys include tenant ID and every dimension affecting representation.
- Authorization must not be skipped on a cache HIT.
- Source fallbacks must still query within tenant scope; do not use bare IDs for cross-tenant lookups.
- Do not log raw keys/tokens/emails on Redis errors.
- Permission errors must not be "fixed" into cache misses.

**A cache error is never a reason to relax access controls.**

## 17. TTL/Expiration Causes Misses, Not Redis Errors

An entry with:

```text
Key: productCard:t-A:p-42:v3
Redis SET TTL: 30s
T=0  cache put
T=31 Redis GET -> nil
```

This is a **normal expiration miss**. Redis is still serving properly. If the controller calls PostgreSQL again and loads the value, that is a valid cache-aside cycle.

### Eviction and Memory Pressure

If Redis configured `maxmemory` with an eviction policy removes a key before TTL, a subsequent GET can also be a miss. That is **not a command error**, though it can be a signal that capacity/policy is preventing the cache from meeting its goal.

Distinguish:

- **Operational symptom:** rising miss rate due to eviction.
- **Failure of Redis command:** timeout/error.
- **Business correctness:** source result and freshness policy.

High legitimate misses still require operational action: increasing memory budget, fixing admission, TTL, key cardinality, or hot set, rather than merely opening a circuit breaker.

## 18. Soft TTL, Hard Deadline, and Stale Data

A cached envelope may contain:

```json
{
  "schemaVersion": 3,
  "sourceRevision": 42,
  "validatedAt": "2026-12-05T03:00:00Z",
  "softRefreshAt": "2026-12-05T03:00:10Z",
  "hardExpiresAt": "2026-12-05T03:00:30Z",
  "payload": {
    "id": "p-42",
    "name": "Balo"
  }
}
```

Suppose Redis keeps the entry physically for the full 30 seconds:

- Before `softRefreshAt`: HIT_VALID if schema/scope/revision match.
- After `softRefreshAt` but before `hardExpiresAt`: can be HIT_STALE, **serve stale within bounds** and trigger refresh per policy.
- After `hardExpiresAt`: **must not be served as a valid hit**; if policy disallows further staleness, fail/degrade or load from source.

**Cache physical TTL and business hard deadline are two different concepts.** Physical expiry determines when the backend deletes the entry; hard deadline determines **whether the application is still allowed to use the entry**.

### A Common Mistake

If a Redis key is given TTL=10 seconds and is deleted right at soft TTL, the system **has no stale value left to fall back on**. For stale-if-error to actually work, there must be **somewhere to retain the stale value** until the allowed deadline—for example, an envelope that stays alive past the soft deadline while being blocked at the hard deadline—or a separate backup copy with a clear memory policy.

## 19. `stale-if-error` Does Not Mean Serving Stale Indefinitely

Two common ideas:

1. **Stale-while-revalidate:** serve the old copy within an allowed window while refreshing.
2. **Stale-if-error:** when refresh fails, return the old copy **within an allowed error window**.

In HTTP there are `Cache-Control: stale-while-revalidate=N`, `stale-if-error=N` per protocol where supported. In Redis/Caffeine application caches, the application must **implement it or use an adapter with a clear contract**; it does not happen automatically just by attaching HTTP headers.

Example:

```text
softRefreshAt = T+10s
hardExpiresAt = T+30s

T+15s Redis/DB temporarily unavailable:
    Value T can be used if business permits.
    Response carries asOf=T and status STALE.

T+35s Redis/DB still unavailable:
    Value past hard deadline -> do not return as current figures.
```

### Do Not Apply Stale to All Data

- Public catalog pages: short staleness may be allowed.
- Operational metrics dashboards: may return labeled stale.
- Newly written payment/order status: may require `minRevision` or source.
- Revoked access permissions: do not use wrong stale authorization.
- Checkout prices and balances: must be verified at the source/transaction.

**Stale fallback is a business contract**, not an "enabled by default" error-reduction measure.

## 20. Read-Your-Writes and `minRevision` When Cache Fails

After a writer commits product revision 43, the client may request:

```text
GET product p-42
Required minRevision >= 43
```

An L1 hit at rev42, even with remaining TTL, **fails the requirement**. Redis L2 at rev42 does too. If Redis fails, you can fall back to the database/source, but you must verify the read source is fresh enough (e.g., reading primary when replicas lag).

An envelope:

```json
{
  "sourceRevision": 42,
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": {"id":"p-42"}
}
```

is insufficient for a request needing rev43, even if `hardExpiresAt` has not passed.

**A HIT must be validated against the request contract**, not only by physical key presence.

### Stale Fill

A rev42 loader may start before the rev43 commit and finish after invalidation. If it writes rev42 back after the old value was deleted, the cache can "resurrect" the old copy. A successful `Cache GET`/hit does not solve this race. Version-aware puts, generation floors/tombstones, or policy-based source checks are needed.

## 21. Serializer/Schema Errors Differ from Missing Keys

With Redis, this can happen:

```text
GET key K -> JSON bytes present
JSON parse fail / unknown schema / required field missing
```

This is **CACHE_DECODE_ERROR**.

It should not be treated as a normal MISS that **repeatedly loads the source** without handling the corrupted entry:

- A corrupted entry may stay in Redis across many requests.
- It can arise from a rolling deploy of two serializer versions.
- An older application instance may not be able to read a newer schema.
- There could be wrong tenant/visibility data or a security bug.
- Someone changing code might think hit rate improved while actually masking an incompatible serialization incident.

### Actions to Consider

1. Log in a controlled manner: **cache region, schema version, codec error family**.
2. Track a separate decode error metric.
3. If policy allows, invalidate **the exact corrupted key**/namespace and load from source within budget.
4. Do not "best effort" deserialize missing required fields for financial/permission decisions.
5. Use schema/version namespaces, backward-compatible rollouts, or bounded dual-read/dual-write when needed.
6. Test rolling deployments and rollbacks with real Redis data.

**Do not retry JSON parsing 100 times**; retries help transient errors, not persistently stored incompatible schemas.

## 22. An Explicit Cache Result Type in Java

Instead of letting `null` carry every meaning, you can model:

```java
import java.time.Instant;

sealed interface CacheRead
    permits CacheHit, CacheMiss, CacheUnavailable, CacheInvalid {}

record CacheHit(
    ProductCard value,
    long sourceRevision,
    Instant hardExpiresAt
) implements CacheRead {}

record CacheMiss() implements CacheRead {}

record CacheUnavailable(
    String operation,
    Throwable cause
) implements CacheRead {}

record CacheInvalid(
    String reason,
    Throwable cause
) implements CacheRead {}

record ProductCard(
    String productId,
    String name,
    long priceMinor
) {}
```

Here `CacheHit` holds a ProductCard domain payload, **not Domain NOT_FOUND**. If negative caching is desired, use an additional `CachedProductOutcome` type or a separate sealed domain result with its corresponding expiration.

Benefits:

- Compiler/call sites force consideration of multiple states.
- Metrics have clear outcomes.
- No hidden fallback inside the Redis adapter.
- Easy to test error injection.
- Able to distinguish stale/invalid after reading the envelope.

**Do not expose raw `Throwable` in JSON responses**; it is only for internal handling/logging, where sensitive information must be redacted.

## 23. Illustrative Redis Adapter: nil, IO Error, and Decode Error

An adapter path using `StringRedisTemplate` and Jackson:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;

import java.time.Instant;

record ProductEnvelope(
    int schemaVersion,
    long sourceRevision,
    Instant hardExpiresAt,
    ProductCard payload
) {}

final class RedisProductCache {
    private final StringRedisTemplate redis;
    private final ObjectMapper mapper;

    RedisProductCache(StringRedisTemplate redis, ObjectMapper mapper) {
        this.redis = redis;
        this.mapper = mapper;
    }

    CacheRead get(String key) {
        final String json;
        try {
            json = redis.opsForValue().get(key);
        } catch (DataAccessException ex) {
            // Redis error, NOT a cache miss.
            return new CacheUnavailable("GET", ex);
        }

        if (json == null) {
            // Redis successfully answered: key absent.
            return new CacheMiss();
        }

        final ProductEnvelope envelope;
        try {
            envelope = mapper.readValue(json, ProductEnvelope.class);
        } catch (JsonProcessingException ex) {
            return new CacheInvalid("DECODE_ERROR", ex);
        }

        if (envelope.schemaVersion() != 3
                || envelope.payload() == null
                || envelope.hardExpiresAt() == null) {
            return new CacheInvalid("BAD_ENVELOPE", null);
        }

        return new CacheHit(
            envelope.payload(),
            envelope.sourceRevision(),
            envelope.hardExpiresAt()
        );
    }
}
```

This is a **self-contained classification example**, not a complete cache library. It still needs key construction, metrics, timeouts, an object mapper supporting `Instant`/Java records, an encoder, cache write/invalidation, a circuit breaker, tenant scope checks, and exception mapping per the actual Redis driver/version.

### What the Adapter Intentionally Does Not Do

- Does not call PostgreSQL directly.
- Does not turn errors into `CacheMiss`.
- Does not treat expired values as HIT_VALID.
- Does not delete corrupted entries by default (requires a policy).
- Does not decide authorization in place of the API façade.
- Does not hide Redis outages behind unbounded retries.

The application may catch additional specific driver/codec runtime exceptions, but avoid `catch (Exception) { return Miss; }`. Programming bugs should not be silently converted into Redis errors.

## 24. Service Orchestration: Each Outcome Takes Its Own Branch

An intentional expression at the boundary:

```java
public ProductCard readProduct(UserPrincipal actor, ProductKey key) {
    authorization.assertCanRead(actor, key);

    CacheRead cached = redisCache.get(cacheKey(key));

    if (cached instanceof CacheHit hit) {
        boolean withinDeadline =
            clock.instant().isBefore(hit.hardExpiresAt());

        if (withinDeadline &&
            hit.sourceRevision() >= requiredMinRevision(actor, key)) {
            return hit.value();
        }
        // Value exists but fails freshness/version.
        metrics.increment("cache_read_invalid_freshness");
    }

    if (cached instanceof CacheUnavailable) {
        metrics.increment("cache_read_unavailable");
    } else if (cached instanceof CacheInvalid) {
        metrics.increment("cache_read_invalid");
    } else if (cached instanceof CacheMiss) {
        metrics.increment("cache_read_miss");
    }

    // Bounded source loader, not unconditional DB fallback.
    return sourceLoader.loadWithBudget(key);
}
```

This is a **service sketch** that needs real `UserPrincipal`, `ProductKey`, `authorization`, `clock`, `metrics`, `sourceLoader`, and revision policy. `loadWithBudget` must handle `SOURCE_NOT_FOUND` and `SOURCE_ERROR` separately rather than returning a ProductCard with no concept of errors.

Important point: **the same fallback may be called after MISS or ERROR, but metrics and admission differ**. When cache errors occur en masse, the source budget is the protective barrier.

## 25. Source Loader Must Distinguish Source Errors from Cache Errors

When reading the source, separate:

```text
DB query succeeded, 1 row -> FOUND
DB query succeeded, 0 rows -> NOT_FOUND
DB connection pool exhausted -> SOURCE_UNAVAILABLE
SQL query timeout -> SOURCE_TIMEOUT
DB constraint/version conflict -> SOURCE_CONFLICT
Authorization denied -> FORBIDDEN
```

Do not write:

```java
try {
    return repository.findById(id).orElse(null);
} catch (Exception ignored) {
    return null; // Mixes NOT_FOUND with SOURCE_UNAVAILABLE.
}
```

If the cache can store negative entries, **only cache NOT_FOUND verified at the source**, with the proper scope and expiration.

### A Two-Layer Silent Anti-Pattern

```text
Redis GET timeout -> adapter returns null
DB query timeout -> repository returns null
Controller sees null -> HTTP 404
```

False data errors have worse consequences than returning an explicit error. When order/product state cannot be verified due to infrastructure failure, a **5xx/503 with a correlation ID** is usually more honest than a false 404, unless security policy requires masking details while still classifying correctly internally.

## 26. Should Cache GET Errors Always Be Ignored to Prioritize Availability?

Possibly, but conditions must be imposed:

- The source has a fallback path and is reachable.
- The request has sufficient deadline.
- Fallback concurrency/QPS is bounded.
- Authorization and revision/freshness contracts are not violated.
- Errors are instrumented as `CACHE_UNAVAILABLE`.
- A circuit breaker prevents every request from retrying a dead Redis.
- Degraded mode/queue shedding is in place when the source exceeds budget.

If these are not met, "ignore cache exception" can **break the source** and cause the incident to spread.

### Do Not Choose a Uniform Policy for Every Endpoint

For example:

- `/catalog`: can fail-open to projection/DB.
- `/checkout/confirm`: do not use Redis cache as the source for inventory/transaction decisions.
- `/admin/report-final`: must read durable report snapshot or report unavailable, do not automatically use old numbers.
- `/authz`: permission checks must be accurate; do not fail-open on Redis error without a trusted alternative permission source.
- `/recommendations`: can omit the suggestions section while preserving purchasing functionality.

**Fault tolerance is a per-use-case policy, not a system-wide `ignoreRedisErrors=true` flag.**

## 27. Retries: Only Handle Potentially Transient Errors

An application should not retry all errors the same way.

| Error | Retry? | Why |
| --- | --- | --- |
| Cache MISS | Do not repeatedly retry GET; use source loader | No reason the key will appear instantaneously |
| Redis transient timeout | Maybe 0–1 times within budget, depending on operation | May recover; but excessive retries add load |
| `MOVED`/`ASK` | Cluster-aware client handles per protocol | Routing, not business miss |
| Wrong Redis AUTH/ACL | Usually do not hot-retry | Credentials/config must be fixed |
| Invalid JSON/schema | Do not retry as transient | Entry remains invalid until fixed/invalidated |
| Valid Source `NOT_FOUND` | Do not retry just to turn into FOUND | Negative policy per business logic |
| DB transient timeout | Maybe bounded retry if read is safe | Must consider load and request deadline |
| Redis `INCRBY` timeout | Do not retry blindly | Command may have already applied |
| EVICT error after commit | Retry/durable invalidation per policy | Leaving stale copy affects correctness |

A simple equation for retry budget:

\[
T_{\text{retry total}}
\le T_{\text{request deadline}}
- T_{\text{other work}}
\]

If the request deadline is only 200ms and Redis GET already took 150ms, adding three 150ms retries is pointless.

### Exponential Backoff with Jitter

For permitted retries, use backoff and jitter to avoid thousands of JVMs retrying in phase. Do not do `while(true) { redis.get(key); }` on a hot path. **Timeouts must cover connect, pool acquire, command, and total request** according to the tools in use.

## 28. Circuit Breakers and Open State

A circuit breaker helps avoid calling a continuously failing cache backend.

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Error rate exceeds threshold
    OPEN --> HALF_OPEN: Cooldown expires
    HALF_OPEN --> CLOSED: Probe succeeds per policy
    HALF_OPEN --> OPEN: Probe fails
```

In the `OPEN` state:

- Do not keep calling Redis on the same timeout-causing path.
- Requests can use fallback with a source budget or return degraded.
- Emit `circuit_state` and open duration metrics.
- When half-open, probe **with bounds** to avoid creating a new wave.

### Do Not Lump Every Outcome into Circuit Failure

- A valid cache miss is **not** a failure.
- An expired entry is **not** a failure.
- A persistent serializer error may require an alert/deployment rollback, not necessarily opening a network circuit for every key.
- A configuration credential error is an issue to fix, not a signal for continuous retries.
- Separate breakers can be used for Redis GET and DB loaders depending on system structure.

**A circuit breaker does not create additional DB capacity.** If the Redis circuit is open, the source still needs a bulkhead/limit.

## 29. Bulkhead: Protecting PostgreSQL When Redis Fails

Suppose:

```text
API traffic:          50,000 requests/s
Caffeine L1 hit:      90%
Redis L2 hit:         80% on L1 misses
Source safe budget:   700 aggregate loads/s
```

When both caches are healthy:

\[
Q_{\text{L2}}=50.000(1-0{,}90)=5.000/s
\]

\[
Q_{\text{source}}=5.000(1-0{,}80)=1.000/s
\]

Under these assumptions, **even in normal state** the source bears 1,000 loads/s, **exceeding the 700/s budget**. The design fails requirements even before Redis fails. You must improve hit rates, batching, projections, or reduce source loads.

If Redis becomes unavailable:

\[
Q_{\text{source fallback candidate}}=5.000/s
\]

which is **5 times** the previous source load and over **7 times** the safe 700/s budget.

### Why Conditions Must Be Separated Before Saying "Degrade"

You cannot choose unlimited fallback just because every request is important. You need:

- Source concurrency limits.
- Request rate limits by endpoint/tenant group.
- Single-flight for hot keys.
- Bounded queues and permit acquisition timeouts.
- Controlled degraded/503 responses when permits run out.
- Prioritizing transactional paths requiring the source over analytics/recommendations.
- Alerting on both **source QPS baseline** and post-outage traffic.

**A cache error must not automatically cause a source outage.**

## 30. A Local Semaphore Is Not a Cluster-Wide Limit

A Java example:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

final class BoundedSourceLoader {
    private final Semaphore permits = new Semaphore(12);
    private final ProductRepository repository;

    BoundedSourceLoader(ProductRepository repository) {
        this.repository = repository;
    }

    ProductCard load(ProductKey key) {
        boolean acquired = false;
        try {
            acquired = permits.tryAcquire(40, TimeUnit.MILLISECONDS);
            if (!acquired) {
                throw new SourceBusyException("source capacity exceeded");
            }
            return repository.loadCard(key);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new SourceBusyException("interrupted", interrupted);
        } finally {
            if (acquired) {
                permits.release();
            }
        }
    }
}
```

`ProductRepository`, `ProductKey`, and `SourceBusyException` are application types that must be declared. `tryAcquire(40ms)` is the **permit wait** limit; it does not automatically bound the JDBC query duration. Separate driver/DB timeouts are required.

If there are 20 JVMs, each allowing 12 concurrent source loads:

\[
L_{\max,\text{cluster}}\approx20\times12=240
\]

This is the **ceiling from local semaphores**, not a coordinated cluster-wide limit. When autoscaling to 40 JVMs, the number can rise to 480. If the DB safely handles at most 150 concurrent queries, 12 per instance is still too high. You need autoscaling-aware quotas, a centralized limiter at the source, or other coordination.

## 31. Single-Flight: Reduces Duplicate Loads, Does Not Cure a Full Cache Outage

For a hot key K:

```text
500 concurrent requests K
  -> local Caffeine get(key, loader)
  -> one loader per cache instance/JVM if coalescing properly
  -> other callers wait for the loader
```

Single-flight can reduce **duplicate source loads for the same key**. However:

- 500 different keys can still spawn 500 loaders.
- 20 JVMs can still have 20 loaders for the same K.
- A failing loader can trigger synchronized retries from followers.
- Waiters still consume memory/threads/futures.
- It does not provide distributed transactions or data version guards.
- Redis shared cache only shares values **after a valid put occurs**.

### When the Leader Fails

```text
200 followers waiting on one loader K
Leader DB timeout
200 callers receive error
All callers retry immediately -> 200 new load attempts
```

You need an appropriate error cooldown, retry backoff+jitter, request deadlines, bounded waiter counts, and a source circuit breaker. Do not cache DB errors as `NOT_FOUND` just to stop followers from retrying.

## 32. When Cache Read Fails, Should Stale L1 Be Returned?

Possibly, for some read models:

```text
Caffeine L1 has snapshot validatedAt=T0
Redis L2 unavailable at T0+15s
Hard deadline of snapshot T0+30s
```

If business permits staleness for 30 seconds, the application may return the L1 snapshot until the hard deadline, accompanied by `asOf` and an appropriate status. However:

- L1 may retain the entry physically longer than the hard deadline.
- The source revision may have changed.
- The user may require a newer minRevision.
- Authorization must be checked before the hit.
- For payment/inventory decisions, staleness may be forbidden.
- L1 across different JVMs may hold different revisions.

**Stale fallbacks must have clear provenance/age**, not "any object still sitting on the heap" being used.

## 33. L1 Caffeine + L2 Redis: Each Tier's Failure Has Its Own Meaning

```mermaid
flowchart TD
    R[Authorized read] --> L1{Caffeine L1}
    L1 -->|HIT_VALID| V[Return value]
    L1 -->|MISS| L2{Redis L2}
    L1 -->|HIT_STALE| SP[Check stale policy / minRevision]
    SP -->|Not met| L2
    L2 -->|HIT_VALID| PRO[Promote L1, keep source deadline]
    PRO --> V
    L2 -->|MISS| LOAD[Bounded source loader]
    L2 -->|ERROR| FB{Degrade policy + source budget}
    FB -->|Allowed| LOAD
    FB -->|No capacity| ERR[Explicit unavailable / fail-closed]
    LOAD --> DB[(Authoritative source)]
```

### Three Cases to Distinguish

1. **L1 MISS, L2 HIT:** normal; promote and return value.
2. **L1 MISS, L2 MISS:** normal; a permitted loader fetches from source.
3. **L1 MISS, L2 ERROR:** backend error; do not call the source unboundedly, and emit a degraded metric.

If the L1 cache adapter fails due to custom code/serialization, that is a **different** error from a Redis outage. You can bypass L1 and try L2 within budget if the contract permits, but do not permanently mask configuration errors.

**Two `CacheManager`s do not automatically create this pipeline.** An actual adapter/tiered cache must coordinate these states.

## 34. Cache Write Errors: Keep the Response or Make the User Wait?

Suppose:

```text
T0 cache miss
T1 DB load succeeded: ProductCard rev42
T2 Redis SET timeout
```

The application **already has a valid source value**. If the cache is only a read optimization, it can return ProductCard to the client and record `cache_put_error`; the request does not need to fail just because the cache could not store the value.

However, distinguish:

- **Read-through PUT of a new snapshot:** cache write errors mainly affect hit rate and future loads.
- **Invalidation/PUT ensuring freshness after update:** cache write failure may leave other readers seeing old copies.
- **Cache used as session/state/lock:** write errors can affect correctness and should not automatically fail-open.
- **Cached result contains sensitive info:** wrong cache key/serializer can lead to leaks; must fail-closed when scope cannot be verified.

**Do not design a single "ignore all Redis writes" policy** shared between read optimization and consistency protocols.

## 35. Eviction/Invalidation Errors After DB Commit

A writer updates data:

```text
T0 begin transaction
T1 UPDATE product -> revision 43
T2 COMMIT
T3 evict cache key K
T4 Redis timeout at T3
```

If the application ignores the error at T4 with no recovery path, a rev42 cache entry could be served until TTL or longer depending on configuration. **This is not a cache miss**; it is an **invalidation failure** impacting correctness.

Measures:

- Emit events **after commit** with retries.
- Transactional outbox/CDC when durable invalidation is required.
- Version/generation keys help avoid reading old entries.
- Read-your-writes `minRevision` for critical requests.
- TTL/hard freshness bounds the staleness window.
- Reconciliation and dead-letter monitoring.

An in-process `AFTER_COMMIT` listener is not automatically durable if the app crashes after commit before sending the event. If freshness SLOs are strict, a recovery path is required.

## 36. Stale Fill: A Race That Is Not a Redis Error

```mermaid
sequenceDiagram
    participant A as Reader A
    participant DB as PostgreSQL
    participant W as Writer
    participant C as Redis
    A->>DB: Read product rev42
    DB-->>A: Rev42
    W->>DB: UPDATE rev43; COMMIT
    W->>C: DEL cache K succeeded
    A->>C: SET cache K rev42 after DEL
    Note over C: Stale fill even though Redis is completely healthy
```

If Redis GET at the final T returns rev42, that may be an **infrastructure cache HIT** yet **incorrect data for freshness** under the contract. This situation must not be called a "Redis error."

### Protections

- Version-aware put comparing revisions.
- Generation/floor/tombstone surviving DELETE if needed.
- Atomic compare-and-put in the cache where appropriate.
- Post-commit invalidation with retry/reconciliation.
- Request-level `minRevision` checks.
- Authoritative source for decisions that must not be stale.

**A HIT does not automatically mean "correct and fresh."** Both cache operation success and policy validation success are required.

## 37. Source Load Spikes from Legitimate Misses Also Need Protection

A cache miss is not an error, yet a **miss storm** can still occur:

- Rolling deployment changes key namespace v3→v4.
- Entire Caffeine fleet restarts during high traffic.
- Synchronized TTLs cause thousands of keys to expire simultaneously.
- Redis eviction due to maxmemory pressure.
- A marketing campaign generates countless new keys.
- Hot keys are invalidated concurrently.

Therefore, source loaders cannot apply bulkheads **only on Redis errors**. Even legitimate `MISS`es need:

- Per-key single-flight.
- Admission control by query cost.
- Bulkhead/concurrency limits.
- Selective warmup/precomputation.
- TTL jitter/refresh planning.
- Capacity sizing/eviction monitoring.
- Retry budgets and queue shedding.

What differs is **triage and recovery**: normal misses require optimizing hits/capacity; cache errors require fixing backend/connectivity/config and protecting fallbacks.

## 38. A Cache Error Does Not Mean the Redis Server Is Dead

Errors can occur across multiple layers:

```text
Application
  -> Spring Cache interceptor / custom adapter
  -> Serializer / key encoder
  -> Redis client / connection pool
  -> Network / TLS
  -> Redis node / shard / Cluster
```

Examples:

| Layer | Error | How to Investigate |
| --- | --- | --- |
| Key generation | Missing Tenant ID, invalid key | Check key contract and tests |
| Spring proxy | Self-invocation bypassing cache | Check bean/method call path |
| Codec | JSON format/schema mismatch | Check serializer version, rolling deploy |
| Connection pool | Pool wait timeout | Check pool size, leaked connections, latency |
| Network | TLS/DNS/reset/packet loss | Check network errors and endpoints |
| Redis node | CPU latency, eviction/OOM | Check node metrics, maxmemory/policy |
| Redis Cluster | MOVED/ASK/resharding | Check topology refresh/retry budget |
| Cache policy | Entry too old or wrong scope | Check TTL, hard deadline, auth |
| Source loader | PostgreSQL timeout | Do not label as Redis failure |

**Do not unconditionally increase TTL to "fix timeouts"** if the root cause is pool exhaustion or cluster routing; doing so can prolong stale data without fixing the underlying failure.

## 39. Spring Reactive/Async Cache: Errors Can Arrive After the Method Returns

In Spring Framework supporting caching for `CompletableFuture` and Reactor `Mono`/`Flux` (since 6.1 and depending on provider), cache operations or source loaders can **complete asynchronously**. In that case:

- Errors may surface in a `CompletableFuture` exceptional completion.
- A reactive publisher may emit `onError` after subscription.
- Async Redis lookup errors must be distinguished from **empty completion**.
- `Mono.empty()` from the source may be a valid result; it does not mean cache miss or Redis unavailable.
- `CacheErrorHandler` should not be assumed to handle **every error emitted after method return** identically to the synchronous path.

Dangerous example:

```java
Mono<ProductCard> read(ProductKey key) {
    return redisReactiveLookup(key)
        .onErrorResume(error -> Mono.empty())
        .switchIfEmpty(repository.loadReactive(key));
}
```

This code **hides every error as empty**, leaving the fallback unaware of whether Redis failed or the key was truly absent. It can also mask schema/security failures if the catch is too broad.

### A Better Approach

```text
reactiveRedisLookup(key):
    onNext(Hit(value)) | onNext(Miss)
    onNext(Unavailable(error)) | onNext(Invalid(reason))

service:
    flatMap by explicit outcome
    budgeted source fallback
    preserve source onError as source failure
```

Use a reactive client supporting true non-blocking I/O if running WebFlux; do not call `StringRedisTemplate.opsForValue().get` directly on the event loop expecting `Mono` to make the I/O non-blocking.

## 40. HTTP Responses When Both Cache and Source Fail

An API should avoid:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"available":false}
```

if the server simply could not verify the source due to a Redis/DB outage.

A more honest contract for an endpoint unable to serve:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 5

{
  "type": "about:blank",
  "title": "Service temporarily unavailable",
  "status": 503,
  "detail": "The requested state could not be verified."
}
```

`Retry-After` should only be sent when appropriate retry guidance exists; `5` here is an example, not a promise that the system will definitely recover in 5 seconds. Do not expose Redis hosts, internal stack traces, or sensitive keys in public responses.

### If Intentionally Returning Stale

The API may choose a response with metadata:

```json
{
  "state": "STALE_BUT_ALLOWED",
  "asOf": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:00:30Z",
  "product": {"id":"p-42","name":"Balo"}
}
```

Use this only if **policy permits and the deadline has not passed**, not as a way to always return 200 and hide every error.

## 41. Observability: Distinguishing MISS and ERROR with Metrics

Do not have just a single `cache_miss_total` counter for every failure.

| Metric | Purpose |
| --- | --- |
| `cache_lookup_total{outcome="hit/miss/error/invalid/stale"}` | Know what the cache returned |
| `cache_command_error_total{family="timeout/auth/cluster/codec"}` | Classify errors |
| `cache_get_latency_seconds` p95/p99 | Detect Redis slowdown right before outage |
| `cache_put_error_total` | Cache write failure |
| `cache_evict_error_total` | Invalidation failure affecting freshness |
| `cache_circuit_state` | Circuit open/half-open |
| `cache_fallback_attempt_total{reason=...}` | Fallback load due to miss vs error |
| `source_load_total{outcome="found/notfound/error"}` | Actual source outcomes |
| `source_load_inflight`, `source_load_duration_seconds` | Source concurrency and p99 |
| `source_bulkhead_rejected_total` | Has the budget been exceeded? |
| `coalesced_load_total` / waiter latency | Is single-flight effective? |
| `redis_evicted_keys`, `redis_expired_keys` | Separate eviction/expiry from command failure |
| `redis_memory_used`, connection pool wait | Investigate capacity |
| `cache_revision_gap` / `commit_to_visible_lag` | Are cache hits stale beyond SLO? |
| `http_503_total`, `http_404_total` | Detect false 404s or abnormal degradation |

### Hit Rate Must Have a Clear Denominator

\[
H=\frac{N_{\text{hits}}}
{N_{\text{hits}}+N_{\text{misses}}}
\]

If lookup errors are excluded from the denominator, the hit rate can look **artificially high** during an outage. You can publish **hit rate over successful cache lookups**, while reporting **cache availability/error rate** separately.

\[
A_{\text{cache lookup}} =
\frac{N_{\text{hits}}+N_{\text{misses}}}
{N_{\text{hits}}+N_{\text{misses}}+N_{\text{errors}}}
\]

These are illustrative definitions for internal metrics, not defaults across all libraries. INVALID/STALE states must be counted consistently across dashboards.

**Do not attach raw cache keys, tenant IDs, user IDs, or PII as unbounded metric labels.**

## 42. Logging and Tracing: Preserving Root Causes Without Leaking Data

A controlled log entry:

```json
{
  "event": "cache_lookup_failed",
  "cacheRegion": "productCardL2",
  "operation": "GET",
  "backend": "redis-cluster",
  "errorFamily": "TIMEOUT",
  "attempt": 1,
  "deadlineRemainingMs": 70,
  "traceId": "trace-example-123",
  "fallback": "SOURCE_REJECTED_BY_BUDGET"
}
```

Do not log:

- Raw JWTs, session cookies, API tokens.
- Emails/phone numbers/PII from cache keys.
- Secret Redis passwords/connection strings.
- Full sensitive values.
- A dynamic metric label for every key.

### Useful Trace Spans

```text
HTTP request
  -> Authorization
  -> Cache L1 GET [MISS]
  -> Redis L2 GET [TIMEOUT]
  -> Source budget [ACQUIRED]
  -> PostgreSQL query [FOUND]
  -> Redis L2 PUT [ERROR]
  -> HTTP 200
```

A request may **succeed at the HTTP level** yet contain **two Redis errors**. If you only measure HTTP 5xx, operations teams may miss that the cache backend is failing and DB load is rising.

## 43. Proper Alerting: Do Not Rely Solely on Error Rates

Alerts/investigation triggers:

- Redis error rate rises above a threshold over a measurement window.
- Cache lookup latency p99 approaches the request deadline.
- Source fallbacks caused by cache errors spike abnormally.
- DB pool wait/concurrency approaches its limit.
- Redis evictions rise continuously, lowering hit rate.
- Serialization/decode errors appear after deployment.
- Cache invalidation retry backlog grows.
- `commit_to_visible_lag` exceeds the freshness SLO.
- Circuit breaker remains open for an extended period.
- A cache region suddenly returns many `NOT_FOUND`s after an outage.

### SLIs Must Tie to Experience and Correctness

An application might survive a Redis outage while returning 200 for most requests via fallback, but if DB p99 climbs from 50ms to 3s and timeout rates rise, that is not success. Monitor simultaneously:

1. **Cache health**.
2. **Source protection**.
3. **User-visible availability/latency**.
4. **Freshness/consistency/security**.

Set alerts based on measured baselines and service budgets, rather than copying arbitrary thresholds from examples.

## 44. Test Matrix for Cache Outcome Classification

| Situation | Expected |
| --- | --- |
| Valid protocol Redis GET nil | MISS, not ERROR |
| Redis GET valid value | HIT_VALID if metadata meets policy |
| Redis GET timeout | CACHE_UNAVAILABLE, not MISS |
| Redis connection refused | CACHE_UNAVAILABLE |
| Wrong Redis auth/ACL | CONFIG/PERMISSION ERROR, no infinite hot-retry |
| Redis `MOVED`/`ASK` during resharding | Client redirects per protocol, no fake miss |
| Redis `CLUSTERDOWN` | Backend unavailable, bounded fallback |
| Redis SET timeout after DB load | Cache PUT error, source result can still return per policy |
| Redis EVICT fail after DB commit | Retry/version guard/freshness policy |
| Malformed JSON schema | CACHE_DECODE_ERROR, do not treat as NOT_FOUND |
| Java Caffeine `getIfPresent` absent | Local cache miss |
| Caffeine loader throws SQL timeout | SOURCE_ERROR, do not label as Redis failure |
| Spring `Cache.get` returns null wrapper | MISS |
| Spring cached-null wrapper | HIT mapped per provider contract |
| Cache key holds value 0 | HIT with 0, not miss |
| Valid negative `NOT_FOUND` | Domain NOT_FOUND HIT, with negative TTL |
| DB reads 0 rows after cache miss | Domain NOT_FOUND |
| DB timeout after cache miss | SOURCE_UNAVAILABLE |
| Both cache outage and source outage | Do not return fake 404/0 |
| L1 MISS, L2 HIT | Safe promote, do not reset hard deadline |
| L1 HIT rev42, request minRevision=43 | Do not serve rev42 as valid |
| L1 MISSED after eviction | Valid miss, monitor capacity |
| 1,000 keys expire together | Do not treat as command error; prevent miss storm |
| 20 JVMs simultaneous hot-key miss | Do not assume distributed single-loader |
| Same-key loader fails | No unbounded retry storm |
| Cache circuit open | Fallback has source budget, clear metrics |
| Source semaphore out of permits | Degraded/error per contract |
| Authorization revoked | Do not use cache hit to bypass auth |
| Redis key holds another tenant's payload | Invalid/security failure, do not return to caller |
| Rolling deploy changes codec/schema | Detect decode error and rollback/namespace strategy |
| L2 timeout suppressed in Spring CacheErrorHandler | Source load has budget and error metric |
| CacheErrorHandler evict suppressed | Test detects stale entry after commit |
| Reactive `Mono.empty()` from source | Not synonymous with Redis timeout |
| Follower cancels shared future | Do not accidentally cancel another caller's work |
| Redis outage recovery | Half-open/probe, controlled hit rate/QPS recovery |

**Test with real providers** for Redis Cluster/serialization and Spring Cache adapters; in-memory mocks cannot prove failover, timeout, and error translation behavior.

## 45. Fault Injection: Reproducing Cache Failures Under Control

A test plan in a test/staging environment:

### Case A — Normal Miss

```text
1. Pick new key K, source has product.
2. Verify Redis GET nil.
3. Call API through cache adapter.
4. Expect source load within budget and value put.
5. Call again: HIT.
6. Check outcome metrics: MISS -> HIT.
```

### Case B — Redis Unreachable

```text
1. Make Redis endpoint timeout from application test.
2. Send 500 requests for same K across 2 JVMs.
3. Count CACHE_UNAVAILABLE, do not record as MISS.
4. Measure actual source loads and concurrency.
5. Verify source does not exceed source budget.
6. When Redis recovers, retry/probe within bounds.
```

### Case C — Corrupted Cache Data

```text
1. Write invalid JSON schema payload into exact test key.
2. GET still succeeds at Redis command level.
3. Adapter returns CACHE_DECODE_ERROR.
4. Use invalidation/quarantine/rebuild per policy.
5. Do not turn value into NOT_FOUND or leak to another tenant.
```

### Case D — Failed GET vs Failed EVICT

```text
1. Cache GET timeout: source fallback if allowed.
2. Writer commits new revision.
3. Make cache EVICT fail.
4. Verify invalidation event is retried or version guard blocks stale.
5. Do not report correctness success unless contract is satisfied.
```

### Case E — TTL/Eviction

```text
1. Let key expire normally -> MISS.
2. Apply controlled eviction pressure.
3. Measure cache miss rate and evicted_keys.
4. Do not call this a Redis command failure.
5. Verify source load remains bounded.
```

### Case F — Both Cache and DB Fail

```text
1. Redis unavailable.
2. PostgreSQL source query timeout.
3. API returns failure/degraded per domain contract.
4. No fake HTTP 404, fake count=0, or fake outOfStock.
5. Logs/traces identify two separate errors.
```

**Fault injection testing must occur in authorized environments with load limits**, never deliberately breaking production to confirm theory.

## 46. Example Contract Tests for a Redis Adapter

A test skeleton:

```java
@Test
void cacheMissIsNotCacheUnavailable() {
    redisFake.replyWithMissingKey();

    CacheRead result = cache.get("product:t-A:p-42");
    assertInstanceOf(CacheMiss.class, result);
}

@Test
void redisTimeoutIsNotConvertedIntoMiss() {
    redisFake.failGetWithTimeout();

    CacheRead result = cache.get("product:t-A:p-42");
    assertInstanceOf(CacheUnavailable.class, result);
}

@Test
void malformedPayloadIsClassifiedSeparately() {
    redisFake.replyWithString("{not-json");

    CacheRead result = cache.get("product:t-A:p-42");
    assertInstanceOf(CacheInvalid.class, result);
}

@Test
void zeroIsAValidCachedCount() {
    countCacheFake.replyWithCount(0);

    CountCacheRead result = countCache.read("paid-count:t-A:today");
    assertEquals(0, ((CountHit) result).value());
}
```

`redisFake`, `countCacheFake`, `CountCacheRead`, and `CountHit` are illustrative fixtures/types; implement according to your test framework and actual client. The test above only verifies **outcome mapping**; integration tests with real Redis, Spring proxies, and fault injection are required to prove network outage behavior.

### Tests Must Assert on Fallbacks

```text
Given Redis GET timeout
And source budget exhausted
When request arrives
Then source loader is NOT invoked
And API returns explicit degraded/unavailable
And cache_lookup_total{outcome=error} increases
And cache_lookup_total{outcome=miss} does NOT increase
```

This is the decisive difference in fault tolerance.

## 47. Runbook When "Cache Miss" Rate Spikes Suddenly

1. **Determine which outcome increased:** real misses or suppressed errors?
2. Check logs/metrics of `CacheErrorHandler` and custom adapters.
3. Check Redis get p99, timeouts, pool wait, cluster routing.
4. Check Redis `evicted_keys`/`expired_keys` and memory pressure.
5. Check key namespace, serializer, or TTL changes after deployment.
6. Check Caffeine JVM restarts/rolling deployments/cold starts.
7. Check DB fallback QPS, connection pool wait, source concurrency.
8. Check negative/cache-zero value mapping and schema versions.
9. Check circuit breaker state and retry amplification.
10. Check stale values, hard deadlines, and version floors.
11. If Redis is truly failing, activate bounded fallback/degraded policy.
12. If misses are due to eviction, consider capacity/admission/TTL/working set.
13. If MISSes are due to a version rollout, warm up selectively; do not relax SLO with prolonged staleness.
14. If errors are decode mismatches, fix rollout/namespace/codec; do not hot-retry.
15. After recovery, confirm hit rate, source QPS, and p99 return to safe thresholds.

**Do not fix every miss spike by immediately increasing Redis memory.** If Redis timeouts are being turned into misses by a handler, adding memory does not solve connectivity; if there is a key explosion, adding RAM only masks the symptom temporarily.

## 48. Runbook When Redis Cluster Is Unavailable

### Upon Detection

- Record scope: node, slot, tenant/cache region, operation GET/PUT/EVICT.
- Confirm whether error is timeout/topology/ACL/codec or true miss.
- Activate preconfigured circuit breaker and source bulkhead.
- Prioritize critical reads; restrict analytics/recommendations in degraded mode.
- Block unbounded retries and request queue growth.
- Do not turn errors into NOT_FOUND or zero.

### During Investigation

- Check cluster health, failover, resharding, and client topology refresh.
- Check connection pools, TLS/DNS/network between instances and Redis.
- Check whether retry/timeout budgets are multiplying request load.
- Check whether DB/projection fallback is nearing capacity.
- Check whether cached stale values are still within hard deadlines.
- Check backlogged invalidation events and reconciliation capability.

### During Recovery

- Allow bounded circuit breaker half-open probes.
- Warm up hot keys selectively; do not fire the entire corpus at once.
- Resume necessary post-commit invalidation retries.
- Compare version/source revision before serving old snapshots.
- Verify cache fill, p99, and source QPS return to safe levels.
- Verify source correctness, not just Redis ping success.

Redis coming back online **does not automatically prove every missed invalidation was applied**; you must check the consistency backlog and replay.

## 49. Case Study: Redis Outage During Peak Hours

A hypothetical e-commerce platform:

```text
Application:
    20 Spring Boot JVMs
    Caffeine L1 local
    Redis Cluster L2 shared
    PostgreSQL authoritative source

Traffic:
    50,000 GET/s
    L1 hit = 90%
    L2 conditional hit = 80% on L1 misses

Source:
    aggregate/product loads average 300ms
    safe QPS budget = 700 loads/s
    safe concurrent source load = 150

Caching:
    ProductCard positive TTL = 30s
    NOT_FOUND negative TTL = 5s
    Dashboard stale policy = max 30s if asOf present
    Payment/stock decisions do not rely on stale

Fault:
    Redis Cluster timeout 30s
    A current handler catches every exception and returns null
    Clients simultaneously retry errors 3 times
    Some writers just COMMITTED revision 43 but invalidation failed
```

### Questions

1. How do Redis GET nil and GET timeout differ?
2. Does a cache MISS prove the product does not exist in PostgreSQL?
3. If Redis returns cached `NOT_FOUND`, is that a MISS or HIT at the cache layer?
4. If a cached count equals 0, should it be treated as a MISS?
5. If Redis GET succeeds but JSON is corrupted, how should it be classified?
6. When a loader in `CaffeineCache.get(key,loader)` throws a DB timeout, is it a source error or cache error?
7. How can `CacheErrorHandler` suppressing GET errors increase source load?
8. Why can a post-commit cache EVICT failure be more dangerous than a PUT failure on source read?
9. Why are `MOVED`/`ASK`/`CLUSTERDOWN` not Redis key misses?
10. If Redis `INCRBY` times out, why can blind retries double-increment?
11. Can a 20s-old stale Dashboard be returned when the hard deadline is 30s? Under what conditions?
12. Can stale authorization be returned when a user's permissions were just revoked?
13. If all L1 misses fall through to the DB during a Redis error, what is the source candidate QPS?
14. If the DB sustains 700 loads/s, is unlimited fallback safe?
15. If 20 JVMs each limit to 12 concurrent source loads, what is the local total ceiling? Does it meet the safe limit of 150?
16. Why does per-JVM single-flight not guarantee a cluster-wide single loader?
17. When a handler ignores Redis errors, which metric distinguishes real misses from errors?
18. Can a rev42 cache hit be used for a request requiring `minRevision=43`?
19. If Redis recovers but invalidation events were lost, should all cached values be trusted immediately?
20. Propose a 5-step runbook to recover without causing a DB stampede.

### Quantitative Analysis

L2 calls in normal state:

\[
Q_{L2}=50.000\times(1-0{,}90)=5.000/s
\]

Source calls when Redis L2 hits 80% on L1 misses:

\[
Q_{source}=5.000\times(1-0{,}80)=1.000/s
\]

The source safely handles **700 loads/s**, so even in normal state it exceeds budget. Hit ratio, batch/query design, materialization, or load limits must be improved.

When Redis is unavailable:

\[
Q_{\text{potential fallback}}=5.000/s
\]

This level is **5 times** normal source traffic and over **7 times** the 700/s budget.

If the source takes 300ms:

\[
N_{\text{requests during a load}}=5.000\times0{,}3=1.500
\]

This is the **number of fallback candidate requests arriving in 300ms**, which does not automatically mean 1,500 concurrent DB queries if single-flight/source limiters exist.

If there are 20 JVMs × 12 permits:

\[
20\times12=240\ \text{concurrent loads}
\]

240 still exceeds the safe concurrent source load of **150**, because local semaphores do not create a global budget.

### Proposed Policy Outline

- **MISS:** via bounded loader; on source success, can put in cache.
- **CACHE_UNAVAILABLE:** separate metric, circuit breaker, fallback only within source quota.
- **HIT_STALE:** serve only within hard deadline and per use case; do not apply to transactional decisions.
- **DECODE_ERROR:** quarantine/invalidate exact key, fix serializer/rollout; do not treat as NOT_FOUND.
- **SOURCE_NOT_FOUND:** negative cache only after verification, proper TTL/invalidation.
- **SOURCE_ERROR:** degraded/5xx, do not fabricate fake count=0/404.
- **EVICT_FAIL:** durable retry/version guard/reconciliation; do not ignore correctness.
- **RECOVERY:** half-open probes, controlled warmup, check invalidation backlog, monitor DB QPS and freshness.

## 50. Checklist Before Allowing Cache Fail-Open

- [ ] Every code path distinguishes cache HIT/MISS/ERROR.
- [ ] Cache reads have explicit outcomes; do not catch all errors and return null.
- [ ] Domain `NOT_FOUND` and cache `MISS` are two separate states.
- [ ] Count=0/empty list/false/null are mapped per contract.
- [ ] Redis GET nil is not recorded as a command failure.
- [ ] Unhandled Timeout/ACL/Cluster redirects are not treated as misses.
- [ ] Codec/schema mismatches have dedicated metrics/rollback/invalidation policies.
- [ ] Caffeine loader exceptions are attributed to the right source (cache vs source).
- [ ] Spring CacheErrorHandler has separate GET/PUT/EVICT/CLEAR policies.
- [ ] Suppressing cache GET errors still emits the `CACHE_UNAVAILABLE` metric.
- [ ] Source fallbacks have QPS/concurrency budgets, not unlimited.
- [ ] Timeouts, retries, and jitter stay within the request deadline.
- [ ] Circuit breakers do not count valid cache misses as errors.
- [ ] Single-flight has a clear scope, not assuming a distributed single-loader.
- [ ] Follower waiters have deadlines and queue limits.
- [ ] Physical TTL and hard freshness deadline are distinguished.
- [ ] Stale-if-error has a place to store stale values and valid time bounds.
- [ ] Cached values meet minRevision/tenant/schema/visibility if requested.
- [ ] Authorization always executes before cache hits.
- [ ] Post-commit invalidation errors have retries and reconciliation.
- [ ] Tests exist for stale fills and Redis timeouts/failovers.
- [ ] Cache outages do not create fake business 404/COUNT=0/OUT_OF_STOCK.
- [ ] Cache error + source error produce clear degraded/error responses.
- [ ] Metrics exist for lookup errors, source fallback reasons, DB QPS, p99, and freshness.
- [ ] Plans exist for cold starts, prewarming, recovery, and rollout rollbacks.
- [ ] Cache remains an optimization layer; the authoritative source enforces strong invariants.

## Conclusion

**A normal cache miss is a valid lookup result: the backend replied that no usable entry exists. A cache error is a situation where the backend or adapter cannot reply properly, so the application does not know whether the entry exists.** Both may lead to reading the source, yet they must be classified differently, because **a cache miss is not a business NOT_FOUND, a cache timeout is not a cache miss, and a source failure is not a business result of zero**.

In DATA_CACHING, fault tolerance does not stop at `try/catch`ing exceptions and querying PostgreSQL. You must separate **HIT/MISS/STALE/UNAVAILABLE/DECODE_ERROR** from source states, check **TTL/hard deadlines, source revisions, and tenant scope**, distinguish GET/PUT/EVICT failures, and apply **circuit breakers, single-flight, source bulkheads, deadlines, and retry budgets**. With Caffeine, Redis Cluster, and Spring Cache, verify the real behavior of providers and `CacheErrorHandler`, and measure **cache error rates, miss rates, fallback QPS, latency, freshness, and business correctness**. Only a system that **never fabricates results when infrastructure fails and never drags the data source down with the cache** truly achieves fault tolerance.
