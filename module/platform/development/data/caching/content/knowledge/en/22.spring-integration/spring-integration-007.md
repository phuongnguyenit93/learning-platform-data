# Business-Aligned Error Handling via CacheErrorHandler

> **Module:** DATA_CACHING · **Chapter:** Spring Integration
>
> Spring Cache lets applications use caches via `@Cacheable`, `@CachePut`, and `@CacheEvict`, yet Redis timeouts, serializer failures, dropped connections, or overloaded cache providers can still fail requests. `CacheErrorHandler` lets you intervene when **a cache operation** throws a runtime exception: should the error be ignored so business execution continues (**fail-open**) or propagated to block or trigger dedicated handling (**fail-closed**)? The answer does not lie in a `try/catch` block—it lies in the **business contract, authoritative data source, freshness requirements, recovery guarantees, and origin load**. This lesson builds per-operation and per-cache-name policies with Java/Spring examples, testing methods, and operations across Caffeine and Redis.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe `CacheErrorHandler`'s role in Spring Cache and distinguish it from exceptions thrown by **business methods**, **cache loaders**, **SpEL keys**, **databases**, or **Redis drivers** outside Spring Cache.
2. Explain the four callbacks—`handleCacheGetError`, `handleCachePutError`, `handleCacheEvictError`, and `handleCacheClearError`—alongside their cache name, key, value, and exception context.
3. Choose **fail-open vs. fail-closed** per API and data category rather than applying a blanket "caches never matter" rule everywhere.
4. Implement a custom `CacheErrorHandler`, register it via `CachingConfigurer`, and verify `@Cacheable`/`@CachePut`/`@CacheEvict` calls traverse the Spring proxy.
5. Handle GET, PUT, single-key eviction, and region clear failures distinctly; separate cache misses, cache errors, authoritative `NotFound`, and DB timeouts.
6. Avoid assuming swallowing post-DB-commit eviction errors preserves consistency, or that throwing exceptions rolls back already-committed DB transactions.
7. Design timeouts, retry budgets, source bulkheads, circuit breakers, and metrics so Redis errors never cascade into database meltdowns.
8. Test failures using fault-injecting cache providers, transaction/outbox tests, and cross-JVM freshness protection with Caffeine L1/Redis L2.

## 2. Caches Are Replicas; Business Requirements Govern Error Policy

In a cache-aside read path:

~~~mermaid
flowchart TD
    A["Request reads product card"] --> B["Check auth + key scope"]
    B --> C{"@Cacheable queries CacheManager"}
    C -->|Valid hit| D["Return cached value"]
    C -->|Miss| E["Call repository/DB"]
    C -->|Cache GET error| F{"CacheErrorHandler policy"}
    F -->|Fail-open| E
    F -->|Throw/fail-closed| U["Error or safe service-level fallback"]
    E -->|Found| G["Cache PUT attempts to store result"]
    G -->|OK| H["Return source value"]
    G -->|Cache PUT error| I{"Error handler policy"}
    I -->|Best-effort| H
    I -->|Throw| U
    E -->|Authoritative NotFound| N["NotFound per contract"]
    E -->|DB error| U
~~~

**This diagram illustrates the standard non-sync `@Cacheable` flow**; exact behavior depends on provider, version, and operation. With `sync=true`/`Cache.get(key, Callable)`, verify the concrete code path because loader exceptions carry different semantics and not every error converts into "miss and run method".

### 2.1. Three States That Must Stay Separate

| State | Meaning | Correct Behavior |
| --- | --- | --- |
| **Cache miss** | Cache was queried successfully and held no entry | Load origin; cache if Found |
| **Cache error** | Entry could not be verified due to Redis/Caffeine/provider error | Follow fail-open/fail-closed policy; **never conclude NotFound** |
| **Authoritative NotFound** | Authoritative source confirmed non-existence | May return 404/negative-cache if scope/TTL permits |

A Redis timeout **is not** Redis `nil`; Redis `nil` **is not** proof the database lacks the entity. If code catches every `Exception` and returns `Optional.empty()`, the app can turn cache/DB failures into 404s and negatively cache false absences.

### 2.2. Business Decision Table

| Use Case | Cache Role | On Cache Error | Mandatory Safeguard |
| --- | --- | --- | --- |
| Public catalog card | Latency optimization; origin DB available | **May fail-open GET/PUT** and read origin | Origin timeouts, QPS limits, stale budget |
| Recommendations/search allowing partial output | Optimization; API accepts degraded results | May skip cache and return partial per contract | Never pretend output is complete when truncated |
| Authorization decisions | Security-critical; requires timely revocation | **Never default fail-open to allow** | Check authoritative source or fail closed |
| Checkout price / stock reservation | Transactional decision | Cache must never be final authority | Authoritative transaction/conditional update |
| Redis used for idempotency/locks/coordination | Carries side effects and uniqueness | **Never swallow errors and proceed blindly** | Proper idempotency, fencing, and durability |
| Post-DB-commit eviction | Restores replica freshness | May need outbox/retry/alert rather than silent swallow | Never claim DB rolled back once committed |

"Fail-open" on **cache reads** means bypassing the optimization layer and **attempting to read the origin per contract**; it **does not** mean skipping authorization or unconditionally serving stale data. "Fail-closed" can mean returning a controlled error or switching to a strong origin read—never acting on unverified information.

## 3. Where Does CacheErrorHandler Sit?

Spring Cache operates through the `Cache` abstraction (`get`, `put`, `evict`, `clear`). When a cache call **throws a `RuntimeException`** on paths covered by Spring Cache's error handler, the framework delegates the failure to the configured `CacheErrorHandler`.

~~~mermaid
flowchart LR
    S["Spring Cache AOP interceptor"] --> O["Cache operation"]
    O --> P["Cache provider Caffeine / Redis"]
    P -->|RuntimeException| H["CacheErrorHandler"]
    H -->|Return normally| R["Framework continues operation path"]
    H -->|Throw| E["Exception propagates"]
~~~

`CacheErrorHandler` is **not** a global exception handler for all of Spring Boot:

- It does not handle exceptions thrown by the **repository/DB** inside business methods.
- It does not catch **SpEL key evaluation**, cache-name resolution, or bean-creation exceptions.
- It does not replace `@ControllerAdvice` or HTTP API error mapping.
- It does not intercept direct Redis calls via `RedisTemplate` **outside** `@Cacheable`/`@CacheEvict`, unless wrapped manually.
- Loader errors inside `Cache.get(key, Callable)` may be wrapped by providers as `Cache.ValueRetrievalException` or thrown differently; never swallow business errors under a blanket "ignore all cache exceptions" rule.
- With multiple cache names, an invocation may touch multiple providers; a single handler callback does not prove all stores updated atomically.

### 3.1. The Four Core Callbacks

~~~java
package org.springframework.cache.interceptor;

public interface CacheErrorHandler {
    void handleCacheGetError(
            RuntimeException exception,
            org.springframework.cache.Cache cache,
            Object key);

    void handleCachePutError(
            RuntimeException exception,
            org.springframework.cache.Cache cache,
            Object key,
            Object value);

    void handleCacheEvictError(
            RuntimeException exception,
            org.springframework.cache.Cache cache,
            Object key);

    void handleCacheClearError(
            RuntimeException exception,
            org.springframework.cache.Cache cache);
}
~~~

This is an **illustrative API signature**, not code to recreate in your project; implement Spring's `CacheErrorHandler` rather than redeclaring the interface in its package.

| Callback | Common Scenario | What Happens If Handler Returns Normally? |
| --- | --- | --- |
| `handleCacheGetError` | `@Cacheable` Redis read times out | On standard lookup paths, Spring treats it like a miss and executes the method |
| `handleCachePutError` | Storing `@Cacheable`/`@CachePut` result fails | Cache error is suppressed on covered paths; source value may still be returned |
| `handleCacheEvictError` | `@CacheEvict(key=...)` fails to delete | Method/flow may succeed while **the old entry stays cached** |
| `handleCacheClearError` | `@CacheEvict(allEntries=true)` clear fails | Part or all of the region may retain entries, depending on provider and error |

Never assume "the handler returned normally, so the cache remained unchanged": a timeout can happen **after Redis executed the command but before returning the ACK**. For GET, reading the origin handles this cleanly; for PUT/EVICT/CLEAR, evaluate races, idempotency, and freshness.

### 3.2. What Is the Default?

Without custom configuration, Spring Cache typically uses `SimpleCacheErrorHandler`, which **rethrows** every cache exception. Errors are never hidden, yet for pure optimization caches a Redis outage can cascade errors into read APIs even while the DB is healthy. Classify policies per data group instead of blindly using defaults or blindly swallowing everything.

## 4. Failure Modes: Understand Causes Before Responding

| Cause | GET | PUT | EVICT/CLEAR | Starting Strategy |
| --- | --- | --- | --- | --- |
| Redis TCP/connect timeout | Unknown whether key exists | Unknown if write ran | Unknown if entry remains | Bounded deadline; fallback read if safe; reconcile writes |
| Redis primary failover/`MOVED` | Stale route; client refreshes topology | Ambiguous write outcome | Delete/clear may partially fail | Cluster-aware client, bounded replay-safe retries |
| Redis overloaded / pool exhausted | Cache access errors spike | Slow writes | Slow evictions | Bulkheads, backoff, load shedding, origin monitoring |
| Incompatible serializer/codec | Value decode fails | Value encode fails | Key conversion/prefix drifts | Config alert; never infinitely retry bad payloads |
| Unexpected local Caffeine error | Likely bug/config/loader path | May throw | Rare, yet possible | Never assume all errors are transient network blips |
| Wrong cache region/key | Strange hit/miss; often no exception | Writes wrong key/region | Evicts wrong target | Test keys/`CacheManager` with reader; error handler cannot fix bad keys |
| Origin DB error inside loader | Business source unavailable | — | — | **Never** classify as pure cache error; apply origin policy |

Most importantly: **classify by operation and business impact before deciding exception behavior**. A blanket "log and return on Redis errors" across GET/PUT/EVICT/CLEAR reduces 500s temporarily while silently leaving stale post-commit entries alive.

## 5. Designing Policies by Cache Name and Operation

`CacheErrorHandler` receives **`cache`, `key`, `value`, and `exception`**—not a parameter telling it whether the flow is checkout or UI display. Never smuggle business state via `ThreadLocal` or guess risk from HTTP paths. **Explicitly classify cache names and owners**:

~~~text
publicProductCards     -> best-effort GET/PUT; source DB remains authority
publicSuggestions      -> best-effort GET/PUT; degraded API contract defined
permissionDecisions    -> never skip errors to return "allowed"
checkoutQuotes         -> never use cached quotes as commit prices
idempotencyMarkers     -> never treat Redis errors as safe cache misses
mutationInvalidations  -> backed by outbox/reconciliation, never casually swallowed
~~~

### 5.1. Per-Operation Matrix

| Operation | Best-Effort Catalog | Sensitive / Strong-Freshness Data | Rationale |
| --- | --- | --- | --- |
| GET error | May **swallow to load origin** if budget permits | Throw or read authoritative source per contract | Cannot verify cached copy is valid or current |
| PUT error | May **swallow**, still returning origin result | Throw/alert depending on how cache affects invariants | Filling cache is an optimization, though sometimes protocol-significant |
| Single-key EVICT error | Do not swallow blindly; require TTL + designed retry/outbox | Treat as correctness incident needing recovery | Stale snapshots can keep serving after UPDATE/DELETE |
| Region CLEAR error | Do not swallow blindly | Escalate and reconcile strictly | Partial clear leaves mixed stale snapshots behind |

Default policies should **fail closed** for unclassified cache names, opening only for explicitly reviewed groups. A new `paymentAuthorization` cache must never silently inherit "ignore Redis errors" just because someone forgot to register a policy.

### 5.2. Fail-Open GET Is Not Business Fail-Open

~~~text
@Cacheable GET error
  -> swallow cache error
  -> invoke DB/origin read method
  -> if origin confirms Found: return Found
  -> if origin confirms Missing: return NotFound
  -> if origin times out: return error or source-contract fallback
~~~

If a business method returns `null` to signal a DB error, Spring may treat it as a valid result or providers may cache a null sentinel. **Repositories must distinguish authoritative `NotFound` from unavailability**, never catching exceptions to return `Optional.empty()`.

### 5.3. Retry by Operation, Not Merely Exception Type

- Cache GET: retrying certain connection errors can help if deadline budget remains and the driver supports it; once out of budget, fall back to origin.
- Cache PUT: for derived copies, **dropping the failed cache write** is often safer; late retries risk overwriting newer revisions or extending stale TTLs.
- Cache EVICT: retrying usually converges safely on "entry absent", though if another writer just repopulated a fresh value, a late `DEL` causes an extra miss; far worse, skipping invalidation leaves stale entries.
- Counters, locks, queues, idempotency keys: **never apply standard read-cache fail-open**; these carry side effects requiring explicit replay/fencing.

`CacheErrorHandler` **does not provide retries, circuit breakers, fencing, or outboxes**. It only decides whether provider exceptions continue propagating out of Spring caching advice. Transient classification and retries belong in a layer owning deadlines and replay safety.

## 6. CacheErrorHandler Example: Relaxing Only Best-Effort Read/Write Caches

The sample below **allowlists** caches that purely optimize UI reads. By default, it rethrows EVICT/CLEAR failures so invalidation issues are never hidden. For true post-commit durability in production, combine this with the outbox/reconciliation flows in Section 10.

### 6.1. Telemetry Without Leaking Cache Keys

~~~java
// CacheFailureTelemetry.java
public interface CacheFailureTelemetry {
    void record(
            String cacheName,
            String operation,
            String exceptionType);
}
~~~

~~~java
// LogCacheFailureTelemetry.java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
public final class LogCacheFailureTelemetry
        implements CacheFailureTelemetry {
    private static final Logger log =
            LoggerFactory.getLogger(LogCacheFailureTelemetry.class);

    @Override
    public void record(
            String cacheName,
            String operation,
            String exceptionType) {
        // Illustrative: real systems should use bounded-label counters,
        // sampled logs, trace IDs, and error-rate alerts.
        log.warn("Cache operation failed cache={} op={} type={}",
                cacheName, operation, exceptionType);
    }
}
~~~

Never log raw keys or serialized values: they may contain tenants, users, tokens, or personal data. Never attach keys as Prometheus/Micrometer labels since cardinality can reach millions.

### 6.2. Policy Across All Four Callbacks

~~~java
// BusinessCacheErrorHandler.java
import java.util.Set;
import org.springframework.cache.Cache;
import org.springframework.cache.interceptor.CacheErrorHandler;

public final class BusinessCacheErrorHandler
        implements CacheErrorHandler {

    private static final Set<String> BEST_EFFORT = Set.of(
            "publicProductCards",
            "publicSuggestions");

    private final CacheFailureTelemetry telemetry;

    public BusinessCacheErrorHandler(CacheFailureTelemetry telemetry) {
        this.telemetry = telemetry;
    }

    private void report(
            String op, Cache cache, RuntimeException error) {
        telemetry.record(
                cache.getName(),
                op,
                error.getClass().getSimpleName());
    }

    @Override
    public void handleCacheGetError(
            RuntimeException error, Cache cache, Object key) {
        report("get", cache, error);
        if (BEST_EFFORT.contains(cache.getName())) {
            // Fail-open: let Spring try the method/origin path
            // per the current operation's behavior.
            return;
        }
        throw error;
    }

    @Override
    public void handleCachePutError(
            RuntimeException error, Cache cache,
            Object key, Object value) {
        report("put", cache, error);
        if (BEST_EFFORT.contains(cache.getName())) {
            // Cache fill is not a business transaction.
            return;
        }
        throw error;
    }

    @Override
    public void handleCacheEvictError(
            RuntimeException error, Cache cache, Object key) {
        report("evict", cache, error);
        // Never silently ignore stale invalidations by default.
        throw error;
    }

    @Override
    public void handleCacheClearError(
            RuntimeException error, Cache cache) {
        report("clear", cache, error);
        // Region may have been only partially cleared.
        throw error;
    }
}
~~~

**Read the trade-off carefully:** propagating eviction/clear errors **does not prove the DB rolled back**. If a method commits the DB and Redis eviction times out, throwing causes HTTP 500 even though the business write succeeded. This provides **error detection, not recovery**, so business commands need idempotency and transaction-result handling. The after-commit/outbox sections elaborate.

**Never add sensitive data to this allowlist:** `publicProductCards` reflects an approved authoritative source and staleness policy; real apps should govern policy allowlists via config reviews and tests.

### 6.3. Registering via CachingConfigurer

~~~java
// CachingErrorConfiguration.java
import org.springframework.cache.annotation.CachingConfigurer;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.interceptor.CacheErrorHandler;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class CachingErrorConfiguration
        implements CachingConfigurer {
    private final CacheFailureTelemetry telemetry;

    public CachingErrorConfiguration(
            CacheFailureTelemetry telemetry) {
        this.telemetry = telemetry;
    }

    @Override
    public CacheErrorHandler errorHandler() {
        return new BusinessCacheErrorHandler(telemetry);
    }
}
~~~

Spring applies the error handler provided by caching configuration to corresponding cache operations. Merely declaring a `@Bean CacheErrorHandler` **does not always register it automatically** unless wired into caching infrastructure; `CachingConfigurer#errorHandler` makes registration explicit. With multiple `CachingConfigurer`s or multiple cache managers, verify Spring's bootstrap rules for your version rather than guessing precedence.

### 6.4. Redis vs. Caffeine Configuration Remains Separate

`CachingConfigurer#errorHandler` governs **error handling**, not cache stores or TTLs. You still configure `CacheManager` instances, for example:

~~~text
publicProductCards  -> RedisCacheManager (short TTL)
publicSuggestions   -> CaffeineCacheManager (size/expiry bounded)
permissionDecisions -> never rely on annotation caches as
                       authorization authority
~~~

With multiple managers, specify `cacheManager`/`cacheResolver` on operations or configure routing explicitly. Identical cache names in Redis and Caffeine **do not create L1/L2 automatically**. Avoid keying error policy strictly by name if one name ever gets reused for datasets with different sensitivity.

## 7. On @Cacheable: GET Errors Differ from Repository Errors

### 7.1. A Read Path Using Cache Purely for Optimization

~~~java
// ProductKey.java
public record ProductKey(
        long tenantId, long productId, String locale) {}

// ProductCard.java
public record ProductCard(
        long tenantId, long productId,
        String locale, long revision, String title) {}
~~~

~~~java
// ProductRepository.java
import java.util.Optional;

public interface ProductRepository {
    // empty only when primary confirms non-existence.
    // Timeout/500 must throw, never convert to empty.
    Optional<ProductCard> findFromPrimary(ProductKey key);
}
~~~

~~~java
// PublicProductReader.java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public final class PublicProductReader {
    private final ProductRepository repository;

    public PublicProductReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "publicProductCards",
        key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()",
        unless = "#result == null"
    )
    public ProductCard find(ProductKey key) {
        // Auth, tenant verification, and validation must sit at
        // a boundary executed on both hits and misses.
        return repository.findFromPrimary(key).orElse(null);
    }
}
~~~

When Redis GET fails and `BusinessCacheErrorHandler` **returns normally** in `handleCacheGetError`, Spring's standard lookup path treats it as a **miss** and runs the repository. If the repository returns Found, Spring attempts `put`; if Redis is still failing, the handler can ignore the cache PUT error for `publicProductCards` and return the origin result.

Never equate fail-open GET with **"Redis GET succeeded"**. It is a decision **allowing the request to proceed without trusting the cache**. When the database itself is down, return the origin error; handlers must never fabricate DTOs.

### 7.2. @Cacheable(sync=true) Requires Separate Verification

~~~java
@Cacheable(
    cacheNames = "publicProductCards",
    key = "#p0",
    sync = true
)
public ProductCard find(String productId) {
    return repository.findById(productId);
}
~~~

With `sync=true`, Spring may invoke the provider's `Cache.get(key, Callable)` to coordinate loaders. **Cache operation errors** and **`valueLoader` errors** can be thrown or wrapped differently; some implementations return `null` after an error handler swallows a lookup failure instead of re-invoking the loader as on non-sync paths. Never **extrapolate "swallow GET error = guaranteed DB fallback" across `sync=true` or every provider**.

Run integration tests on your exact Spring + Caffeine/Redis version simulating both:

1. Cache GET/provider error **before the loader runs**.
2. Loader executes and **repository throws**, or the provider fails mid-operation.

When deterministic fallback independent of provider internals is required, place `L1 → L2 → DB` orchestration in an explicit service with deadlines, bulkheads, and tests rather than relying solely on an annotation.

### 7.3. Keys and Authorization Must Never Be Skipped on Hits

A cached `ProductCard` for tenant 42 must never be returned to tenant 84 requesting `productId=982`. On cache hits, **the method body is skipped**, so authorization checks inside `find` do not protect hits. Endpoints/service wrappers must verify principal, scope, and permissions before proxy lookup; reader and writer keys must align on tenant, locale, and visibility.

### 7.4. Never Use Stale Cached Values to "Save" Every Request

During a Redis outage, JVM Caffeine L1 may retain rev 41 while the DB is at rev 42. Serving stale data depends on hard age, minimum revision, and business use case. Catalog pages with documented staleness bounds may allow explicit degraded reads. Revoked permissions or monetary transactions require authoritative checks or failing closed.

## 8. @CachePut: Business Method Succeeds Yet Cache Write Fails

`@CachePut` **always invokes the method** and then attempts to write the result to the cache, unlike `@Cacheable` which skips the method on hits.

~~~java
@CachePut(
    cacheNames = "publicProductCards",
    key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()"
)
public ProductCard recalculateCard(ProductKey key) {
    return repository.recalculateFromPrimary(key);
}
~~~

If the repository computes a valid `ProductCard` and the Redis PUT fails, a best-effort policy can **ignore the cache write failure** and return the origin value. The computed display value **does not require** Redis acceptance to be business-valid—provided the cache is purely a rebuildable copy.

### 8.1. PUT Failure After Redis Already Executed

~~~text
t0  Writer A sends SET cache rev41.
t1  Redis executes SET, but reply drops.
t2  Spring sees timeout -> handleCachePutError(...)
t3  Writer B has already written cache rev42.
t4  A late retry from A executes SET rev41 again.
~~~

**Swallowing the error** at t2 does not revert state already written; **late retrying** at t4 can regress the revision. For derived caches, avoid blind service-level `SET` retries after ambiguous timeouts; when retrying, use revisions/epochs/conditional updates under a verified protocol.

### 8.2. @CachePut on Methods with @Transactional

When a method writes to the DB and carries `@CachePut`, advice ordering relative to `@Transactional` can expose uncommitted values to the cache **before DB commit**. A subsequent DB rollback leaves unaccepted data in the cache. `CacheErrorHandler` **cannot fix advice-ordering bugs**. Separate transaction boundaries, use post-commit callbacks, or apply transaction-aware policies as in Section 10.

### 8.3. Never Hide Permanent Serialization Failures

Suppose the Redis serializer lacks support for a new DTO field or suffers a schema version mismatch. PUT errors happen **on every call**; permanently swallowing them drives hit rates to 0% silently. Emit metrics/alerts by exception type with dashboards and escalation; never retry bad payloads infinitely.

## 9. @CacheEvict and allEntries: Why You Cannot "Swallow All Errors"

### 9.1. Evicting One Key After Mutation

~~~java
@CacheEvict(
    cacheNames = "publicProductCards",
    key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()"
)
public void evictAfterUpdate(ProductKey key) {
    // Call only via Spring proxy after DB commit.
}
~~~

If `cache.evict(key)` throws, the handler can:

- **Throw**: surfaces the failure immediately, though if the DB committed, an error response does not mean the DB rolled back.
- **Return**: spares the client a cache error, yet the stale entry survives and keeps serving; acceptable only with explicit staleness contracts plus strong retry/reconciliation/TTL mechanisms.

### 9.2. Clearing an Entire Region Is Even Harder

~~~java
@CacheEvict(
    cacheNames = "publicProductCards",
    allEntries = true
)
public void publishNewCatalogEpoch() {
    // Caller must publish/commit before clearing cache.
}
~~~

A `RedisCacheManager` deletes a region by prefix/pattern using key scans such as `KEYS` or `SCAN` depending on writer configuration. In Redis Cluster, keys span multiple primaries; clearing is **not atomic**. `CacheErrorHandler` receives an exception without knowing **which keys were deleted** and which remain.

**Never treat `allEntries=true` as a transaction or tenant-scoped delete.** If a cache name holds multiple tenants, clearing wipes the entire region on that manager, not just the active tenant. Under heavy traffic, clearing also unleashes miss storms that spike DB QPS.

### 9.3. Eviction Errors in Multi-Cache Operations

~~~java
@org.springframework.cache.annotation.Caching(evict = {
    @CacheEvict(cacheNames = "publicProductCards", key = "#p0"),
    @CacheEvict(cacheNames = "publicCatalogSummary", allEntries = true)
})
public void invalidateDependentCaches(String key) {
    // Two cache names may execute as two separate operations.
}
~~~

There is no automatic atomic transaction across multiple cache names or providers. If evicting cards succeeds and clearing summaries fails, the system serves **mixed old and new revisions**. Handlers do not roll back prior evictions. Track dependencies explicitly, retry per region, use versioned outbox events, and measure convergence lag.

### 9.4. Even a Successful Eviction Can Be Repopulated with Stale Data

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant D as DB
    participant W as Writer
    participant C as Cache
    R->>C: miss K
    R->>D: SELECT K
    D-->>R: revision 41
    W->>D: UPDATE and COMMIT revision 42
    W->>C: @CacheEvict(K)
    C-->>W: success
    R->>C: PUT K=revision 41
    Note over C: Cache holds old version again after eviction
~~~

This is **stale repopulation**, not a provider exception, so `CacheErrorHandler` **never even sees a callback**. If brief eventual staleness is allowed, TTLs and hard age limits help form the policy; for stronger guarantees, add source revision/epoch fencing or transactional reads. `sync=true` coalesces same-key loaders within a provider, **never creating DB–cache transactions**.

## 10. Transaction Boundaries, AFTER_COMMIT, and Cache Errors After DB Writes

Principle: **the origin transaction outcome** and **the cache update outcome** are two distinct events.

~~~text
DB transaction:
    BEGIN
    UPDATE product revision 41 -> 42
    COMMIT                    <-- business write succeeded

After commit:
    invalidate Redis/Caffeine key
    [may succeed, error, or have unknown outcome]
~~~

Placing `@Transactional` and `@CacheEvict` on the same method **does not automatically** ensure eviction runs after DB commit: interceptors follow configured ordering. Early eviction lets concurrent misses reload stale data before commit. Pre-commit cache puts leave uncommitted values if the DB rolls back.

### 10.1. Separating Into a Dedicated Transactional Bean

~~~java
// ProductTransactionalWriter.java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductTransactionalWriter {
    private final ProductRepository repository;

    public ProductTransactionalWriter(ProductRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public ProductCard rename(ProductKey key, String title) {
        return repository.updateAndReturnNewRevision(key, title);
    }
}
~~~

~~~java
// ProductWriteFacade.java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.stereotype.Service;

@Service
public class ProductWriteFacade {
    private final ProductTransactionalWriter writer;

    public ProductWriteFacade(ProductTransactionalWriter writer) {
        this.writer = writer;
    }

    @CacheEvict(
        cacheNames = "publicProductCards",
        key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()"
    )
    public ProductCard rename(ProductKey key, String title) {
        // Writer is a separate bean: its transactional proxy commits
        // before this method completes normally.
        return writer.rename(key, title);
    }
}
~~~

This assumes `ProductRepository.updateAndReturnNewRevision` handles DB/transaction updates. Splitting beans makes the **writer's transaction** commit before the facade returns in simple flows. Still, a **crash between COMMIT and eviction** remains possible, and eviction errors can still throw from the facade after the DB write succeeded.

### 10.2. Triggering Post-Commit Invalidation via Events

~~~java
// ProductChanged.java
public record ProductChanged(ProductKey key, long revision) {}
~~~

~~~java
// ProductCommandService.java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public final class ProductCommandService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher events;

    public ProductCommandService(
            ProductRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public ProductCard rename(ProductKey key, String title) {
        ProductCard saved =
                repository.updateAndReturnNewRevision(key, title);
        events.publishEvent(
                new ProductChanged(key, saved.revision()));
        return saved;
    }
}
~~~

~~~java
// ProductAfterCommitListener.java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public final class ProductAfterCommitListener {
    private final PublicProductCacheInvalidator invalidator;

    public ProductAfterCommitListener(
            PublicProductCacheInvalidator invalidator) {
        this.invalidator = invalidator;
    }

    @TransactionalEventListener(
            phase = TransactionPhase.AFTER_COMMIT
    )
    public void onChanged(ProductChanged changed) {
        invalidator.evict(changed.key());
    }
}
~~~

~~~java
// PublicProductCacheInvalidator.java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.stereotype.Service;

@Service
public final class PublicProductCacheInvalidator {
    @CacheEvict(
        cacheNames = "publicProductCards",
        key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()"
    )
    public void evict(ProductKey key) {
        // Listener calls another bean -> goes through caching proxy.
    }
}
~~~

With an active transaction and matching config, `@TransactionalEventListener(AFTER_COMMIT)` processes events only once the transaction commits. **Events are not durable across process crashes**: in-memory events can vanish, listener failures cannot roll back committed DB changes, and HTTP retries can duplicate origin mutations.

### 10.3. Outbox So Invalidation Intent Is Never Lost

When changes must propagate reliably, use a **transactional outbox** in the origin DB:

~~~mermaid
flowchart TD
    A["DB transaction"] --> B["UPDATE product revision 42"]
    B --> C["INSERT outbox: invalidate K revision 42"]
    C --> D["COMMIT both business row and outbox row"]
    D --> E["Outbox worker reads pending events"]
    E --> F["Evict / publish invalidation across tiers"]
    F -->|"OK"| G["Mark delivered / checkpoint"]
    F -->|"Error"| H["Bounded retry + backoff; alert on lag"]
    H --> E
~~~

An outbox **persists intent durably** with the origin transaction, though consumers can receive duplicate or out-of-order events. Include `eventId`, `entityId`, `revision`, and `scope`; build idempotent, revision-ordered consumers. Across multi-pod Caffeine caches, evicting Redis L2 alone inside the worker does not clear stale L1s.

### 10.4. Does CacheErrorHandler Replace Outbox Retries?

**No.** `CacheErrorHandler` sees only the exception and cache operation context at execution time. It **knows nothing about** DB transaction commits, pending outbox rows, which pods received fan-out, or valid retry counts. Use the handler to **emit metrics/escalate** and let dedicated reconciliation recover. Never loop indefinitely inside error-handler callbacks on deadline-bound request threads.

### 10.5. Beware Direct `Cache.evict()` Calls

~~~java
org.springframework.cache.Cache cache =
        cacheManager.getCache("publicProductCards");
if (cache != null) {
    cache.evict(key);
}
~~~

Calling `Cache` directly **bypasses the Spring caching interceptor**, so any `CacheErrorHandler` registered for Spring annotations **will not catch those exceptions**. Invalidation workers calling `Cache` directly need their own `try/catch`, retries, and telemetry—or should call a proxied bean carrying `@CacheEvict`.

## 11. CacheErrorHandler with Caffeine L1 and Redis L2

A system may run:

~~~text
Pod A:
  Caffeine L1 [card K rev 41]
             |
  Redis L2 shared [card K rev 42]
             |
  DB primary [card K rev 42]

Pod B:
  Caffeine L1 [card K rev 42]
~~~

Here, when Pod A hits L1, **it never queries Redis L2**. Redis recovering, Redis updating, or Redis evictions succeeding do not update Pod A's L1. A `CacheErrorHandler` handling Redis errors cannot fix that coherence gap.

### 11.1. Error Classification by Cache Tier

| Tier / Failure | Viable Behavior | Limitation |
| --- | --- | --- |
| Caffeine L1 GET error | May skip L1 and query L2/origin if best-effort | Caffeine errors are rarely transient network issues; investigate |
| Redis L2 GET timeout | May fall back to origin within budget | Never convert timeouts to `NotFound`; never flood DB |
| Redis L2 PUT error | May return origin result and skip cache fill | Subsequent requests miss; late retries risk regression |
| Redis L2 EVICT error | Schedule repair via outbox/alert; swallow only if business-approved | L1 and L2 can stay stale post-commit |
| Caffeine L1 EVICT on one pod | Local entry removed | Other pods keep stale entries |
| Partial Redis L2 CLEAR error | Epoch/keyspace reconciliation; monitor | Unknown which keys were cleared |

### 11.2. Redis Pub/Sub Invalidation Has Its Own Failure Modes

When using Redis Pub/Sub to tell pods to clear Caffeine L1, a briefly disconnected subscriber **drops messages** and reconnects without replay. `CacheErrorHandler` is never invoked for **missed Pub/Sub messages** because no annotated cache operation threw locally. Use hard TTLs, revisions/epochs, replayable event logs, or periodic reconciliation per SLA.

### 11.3. Redis Cluster Failover and Write Ambiguity

Redis primaries can return connection errors, `MOVED`, `ASK`, or `READONLY` during role changes or slot migrations. A write whose ACK is lost might have **already executed** or been lost due to asynchronous replication lag during failover. Separate rebuildable cache-derived writes from locks, quotas, or idempotency state. **Never apply blanket swallow policies to side-effectful state.**

### 11.4. Cache Names Must Reflect Owners and Policies

If one cache name `productCards` mixes public UI cards with permission-dependent DTOs, the error handler cannot deduce from the cache name when fail-open is safe. Split cache names or push data policies to explicit verifiable boundaries. Labeling data "public" **never replaces per-request authorization checks**.

## 12. Fail-Open Without Overloading the Origin on Fallback

A Redis outage can push thousands of requests off the cache and onto the repository. If **every** formerly cached request hits the DB, cache availability gets preserved by crashing the **source of truth**.

### 12.1. Failure Cascade to Prevent

~~~mermaid
flowchart TD
    A["Mass Redis GET timeouts"] --> B["CacheErrorHandler swallows"]
    B --> C["Many @Cacheable calls hit DB together"]
    C --> D["DB connection pool saturates"]
    D --> E["API timeouts"]
    E --> F["Gateway/client retries"]
    F --> C
~~~

**Enable fail-open only for requests backed by budgeted origin fallback.** Handler callbacks lack DB pool visibility and full request deadlines; load protection belongs in services, repositories, and infrastructure.

### 12.2. Source Bulkhead at the Authoritative Boundary

~~~java
// BoundedProductSource.java - illustrates per-JVM concurrency control.
import java.util.Optional;
import java.util.concurrent.Semaphore;

public final class BoundedProductSource {
    private final ProductRepository repository;
    private final Semaphore permits = new Semaphore(32);

    public BoundedProductSource(ProductRepository repository) {
        this.repository = repository;
    }

    public Optional<ProductCard> find(ProductKey key) {
        // Never wait indefinitely when the origin is overloaded.
        if (!permits.tryAcquire()) {
            throw new SourceOverloadedException(
                    "Product source concurrency budget exhausted");
        }
        try {
            // DB query timeouts must also be configured on the repository.
            return repository.findFromPrimary(key);
        } finally {
            permits.release();
        }
    }
}
~~~

`SourceOverloadedException` is an application-defined exception mapped to an appropriate response (typically transient failure/load shedding); **never** turn it into `NotFound`. `Semaphore(32)` limits one JVM, not the whole cluster: 30 pods can still open 960 concurrent loads at 32 permits each. Enforce cluster-wide limits when origin capacity is small.

### 12.3. Supporting Resilience Mechanisms

| Mechanism | Benefit | Caveat |
| --- | --- | --- |
| Overall request deadline | Prevents Redis retries + DB fallback from exceeding API SLA | Deadline must span all layers without arbitrary resets |
| Redis command timeout | Stops threads from blocking too long | Timeout does not prove whether command ran |
| Circuit breaker for Redis | Cuts repeated calls to failing Redis | Open breaker sends all GETs to origin, risking DB collapse |
| Source bulkhead/semaphore | Caps concurrent loaders | Must reject cleanly rather than faking 404 |
| Per-hot-key single-flight | Coalesces same-key misses in one JVM | Does not span pods or bound distinct keys |
| Controlled TTL jitter/refresh | Smooths bulk key expirations | Does not cure cluster-wide cold miss on one ultra-hot key |
| Backoff + jitter | Dampens reconnect/retry storms | Requires max retry counts and budgets |
| Degraded responses | Keeps non-critical APIs partially available | Must comply with API contract; never fake completeness/freshness |

### 12.4. Do Not Retry All Cache Exceptions Alike

A `RedisConnectionFailureException` during failover may recover; incompatible key serializers or bad auth/ACL credentials require fixing config. Retrying the same payload endlessly helps nothing. Error handlers can record `exceptionType` and alert, while **detailed retry logic** belongs in the Redis client/service owning deadlines, circuit breakers, and operation semantics. Avoid stacking multiple retry layers without measuring total attempts.

### 12.5. Never Treat Stale Fallback as the Default Escape Hatch

When L1 holds rev 41, origin is at rev 42, and Redis is down, serving rev 41 is valid only if snapshot age stays within SLA and no transactional decision relies on it. For strict read-your-writes, clients supply `minRevision=42` to reject rev 41. Never let "degraded mode" bypass safety or security.

## 13. Observing CacheErrorHandler Without Masking Incidents

A normally returning handler lets requests succeed, meaning HTTP 5xx rates may **stay flat** even while Redis fails continuously. Instrument **the cache path**, **the origin path**, and **data freshness**.

| Group | Signals to Measure | Meaning |
| --- | --- | --- |
| Error handler | GET/PUT/EVICT/CLEAR failures by cache name, provider, exception type | Are fail-open/fail-closed rules behaving as designed? |
| Fallback | Cache-bypassed requests, DB/API fallbacks, rejected permits | Is a Redis outage driving dangerous origin load? |
| Redis | Connection failures, command timeouts, redirects, pool saturation | Network, topology, or configuration failure? |
| Caffeine L1 | Hit/miss, entry age, evictions, GC heap | Is L1 masking Redis errors or lingering stale? |
| Cache lifecycle | TTL expirations, clear latency, invalidation attempts/failures | How many replicas risk staleness? |
| Origin DB | QPS, pool utilization, p95/p99, 5xx, replica lag | Can the origin survive fallback traffic? |
| API | p50/p95/p99, timeout/error ratio, load shedding | Are users getting valid answers within deadlines? |
| Correctness | Stale reads, source revision gap, commit-to-visible, RYW violations | Are caches exceeding freshness budgets? |
| Outbox | Pending invalidations, oldest pending age, retry counts | Are post-commit eviction errors recovering? |
| Multi-pod | Per-pod and per-tier error/fallback/hit rates | Is one pod stuck with stale L1 or old topology? |

### 13.1. Micrometer Counter Example with Bounded Labels

~~~java
// MeterCacheFailureTelemetry.java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public final class MeterCacheFailureTelemetry
        implements CacheFailureTelemetry {
    private final MeterRegistry registry;

    public MeterCacheFailureTelemetry(MeterRegistry registry) {
        this.registry = registry;
    }

    @Override
    public void record(
            String cacheName,
            String operation,
            String exceptionType) {
        Counter.builder("data.cache.operation.errors")
                .tag("cache", cacheName)
                .tag("operation", operation)
                .tag("exception", exceptionType)
                .register(registry)
                .increment();
    }
}
~~~

Assumes Micrometer is on the classpath. Every tag must have bounded cardinality: statically declared cache names, the four operation names, and normalized exception families. Never tag raw keys, user IDs, unbounded tenant IDs, query strings, or tokens.

If both `LogCacheFailureTelemetry` and `MeterCacheFailureTelemetry` are `@Component` beans implementing the same interface, Spring hits **ambiguous injection**; in real applications pick one, use `@Primary`/`@Qualifier`, or compose them explicitly.

### 13.2. Alert on Impact, Not Raw Error Counts Alone

One failed Redis GET in 10,000 requests rarely warrants paging; 30% GET errors over 2 minutes paired with surging DB QPS and rejected fallbacks is critical. Post-commit `EVICT` errors on permission or visibility caches may require strict alerting alongside event lag. Track **time from DB commit until pods stop serving old revisions**, not merely Redis recovery time.

### 13.3. Sampled and Correlated Logging

Log cache name, operation, error family, and trace ID; apply redaction and sampling so outages never trigger log storms. Avoid logging payloads/values that may hold PII or secrets. During Redis failovers, traces should show the failed cache GET, origin fallback, DB load duration, and final outcome without printing raw Redis keys.

## 14. Bugs That CacheErrorHandler Cannot Fix

### 14.1. Wrong Cache Key or Missing Tenant

Readers cache by `productId` while writers invalidate by `tenantId+productId`. No exception is thrown, yet stale or wrong-tenant entries keep hitting. **`CacheErrorHandler` is never called**; fix via key-generation tests and proper scope enforcement.

### 14.2. Silent Stale Repopulation

Reader loads rev 41 pre-commit, writer commits 42 and evicts, reader puts rev 41 afterward. Every cache operation **succeeds**, so the handler sees zero errors. Solve with versions/epochs/hard age bounds and barrier tests, not `try/catch`.

### 14.3. Misconfigured Cache Name or CacheManager

An annotation points to `cacheNames="publicCards"` while the manager defines only `publicProductCards`. Cache resolution may fail before `Cache.get`/`put` runs, so `CacheErrorHandler` is not guaranteed to swallow it. Fix configuration/resolvers and add startup/integration tests.

### 14.4. Business Loader Errors

The repository times out or throws `DataAccessException` or another `RuntimeException` inside the method. That is an origin error; **never swallow it as Missing** via cache policy. Under `@Cacheable(sync=true)`, loader exceptions may wrap as `Cache.ValueRetrievalException`; preserve original semantics and origin error handling.

### 14.5. Direct Redis API Calls

A service calls `redisTemplate.opsForValue().get(key)` outside the Spring Cache interceptor. Even with `CachingConfigurer#errorHandler` registered, direct Redis calls **bypass this handler**. Handle errors in the service, dedicated decorator, or client layer.

### 14.6. Dropped Pub/Sub Connections Throw No Cache Operation Error

An invalidation consumer misses messages while offline and another pod's Caffeine holds stale data; no `@CacheEvict` method on that pod throws an exception. Adding `handleCacheEvictError` cannot repair missed Pub/Sub messages. Use durable events, replay/reconciliation, or appropriate TTLs.

## 15. Integration Testing Using Fault-Injecting Fake Caches

Unit tests calling `new BusinessCacheErrorHandler(...)` verify callback **return/throw** logic, yet never prove Spring invokes the handler through `@Cacheable` or `@CacheEvict`. Test through a **real Spring context and proxy** backed by a fake cache that selectively injects GET, PUT, EVICT, and CLEAR failures.

### 15.1. Switchable Fault-Injecting Cache

~~~java
// SwitchableFailureCache.java
import org.springframework.cache.Cache;
import org.springframework.cache.concurrent.ConcurrentMapCache;

public final class SwitchableFailureCache extends ConcurrentMapCache {
    public volatile boolean failGet;
    public volatile boolean failPut;
    public volatile boolean failEvict;
    public volatile boolean failClear;

    public SwitchableFailureCache(String name) {
        super(name);
    }

    @Override
    public Cache.ValueWrapper get(Object key) {
        if (failGet) throw new IllegalStateException("fake GET failure");
        return super.get(key);
    }

    @Override
    public void put(Object key, Object value) {
        if (failPut) throw new IllegalStateException("fake PUT failure");
        super.put(key, value);
    }

    @Override
    public void evict(Object key) {
        if (failEvict) throw new IllegalStateException("fake EVICT failure");
        super.evict(key);
    }

    @Override
    public void clear() {
        if (failClear) throw new IllegalStateException("fake CLEAR failure");
        super.clear();
    }
}
~~~

This local fake **tests only Spring caching advice semantics**; it does not simulate real connection resets, Redis serialization errors, Cluster failovers, or replica lag. For `sync=true`, providers invoke `get(key, Callable)`, so override that overload explicitly and run separate integration tests.

### 15.2. Annotated Service Under Test

~~~java
// TestCardStore.java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

public final class TestCardStore {
    public final ConcurrentHashMap<String, String> rows =
            new ConcurrentHashMap<>();
    public final AtomicInteger reads = new AtomicInteger();

    public String read(String key) {
        reads.incrementAndGet();
        return rows.get(key);
    }

    public void write(String key, String value) {
        rows.put(key, value);
    }
}
~~~

~~~java
// TestCardService.java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.CachePut;
import org.springframework.cache.annotation.Cacheable;

public class TestCardService {
    private final TestCardStore store;

    public TestCardService(TestCardStore store) {
        this.store = store;
    }

    @Cacheable(cacheNames = "publicProductCards", key = "#p0")
    public String read(String key) {
        return store.read(key);
    }

    @CachePut(cacheNames = "publicProductCards", key = "#p0")
    public String recalculate(String key) {
        return store.read(key);
    }

    @CacheEvict(cacheNames = "publicProductCards", key = "#p0")
    public void write(String key, String value) {
        store.write(key, value);
    }

    @CacheEvict(cacheNames = "publicProductCards", allEntries = true)
    public void clearRegion() {
        // Executed by Spring caching advice.
    }
}
~~~

### 15.3. Context Wiring the Handler (Using Proxy, Not Direct Calls)

~~~java
// TestCachingConfig.java
import java.util.List;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.CachingConfigurer;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.interceptor.CacheErrorHandler;
import org.springframework.cache.support.SimpleCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class TestCachingConfig implements CachingConfigurer {
    @Bean
    SwitchableFailureCache testCache() {
        return new SwitchableFailureCache("publicProductCards");
    }

    @Bean
    CacheManager cacheManager(SwitchableFailureCache cache) {
        SimpleCacheManager manager = new SimpleCacheManager();
        manager.setCaches(List.of(cache));
        manager.afterPropertiesSet();
        return manager;
    }

    @Bean
    TestCardStore store() {
        return new TestCardStore();
    }

    @Bean
    TestCardService cardService(TestCardStore store) {
        return new TestCardService(store);
    }

    @Override
    public CacheErrorHandler errorHandler() {
        return new BusinessCacheErrorHandler(
                (cacheName, operation, errorType) -> {
                    // Unit tests can count callbacks via fake telemetry.
                });
    }
}
~~~

Assumes all classes sit in compatible packages with Spring Context, Spring Cache, and JUnit 5 dependencies. `SimpleCacheManager` is not Redis and serves purely for controlled tests.

### 15.4. Testing Fail-Open GET and PUT

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;

public class CacheErrorIntegrationTest {
    @Test
    void getAndPutErrorsFallbackForBestEffortCache() {
        try (var ctx = new AnnotationConfigApplicationContext(
                TestCachingConfig.class)) {
            var cache = ctx.getBean(SwitchableFailureCache.class);
            var store = ctx.getBean(TestCardStore.class);
            var service = ctx.getBean(TestCardService.class);

            store.write("A", "rev7");
            cache.failGet = true;
            cache.failPut = true;

            // GET provider throws; GET handler swallows.
            // Body reads authoritative source; cache PUT throws;
            // PUT handler swallows; caller still receives source value.
            assertEquals("rev7", service.read("A"));
            assertEquals(1, store.reads.get());

            cache.failGet = false;
            cache.failPut = false;
            assertNull(cache.get("A")); // No entry after failed PUT.

            assertEquals("rev7", service.read("A"));
            assertEquals(2, store.reads.get());
            assertEquals("rev7", service.read("A")); // Cache hit.
            assertEquals(2, store.reads.get());
        }
    }
}
~~~

This tests the **standard non-sync `@Cacheable` path**. It exercises both GET and PUT callbacks through a real proxy; never assert only "HTTP returned 200" while ignoring rising origin load.

### 15.5. Testing Eviction Failure After Write: Origin Already Updated

~~~java
@Test
void evictionErrorDoesNotUndoAlreadyCompletedSourceWrite() {
    try (var ctx = new AnnotationConfigApplicationContext(
            TestCachingConfig.class)) {
        var cache = ctx.getBean(SwitchableFailureCache.class);
        var store = ctx.getBean(TestCardStore.class);
        var service = ctx.getBean(TestCardService.class);

        store.write("A", "rev7");
        assertEquals("rev7", service.read("A")); // Fill cache.

        cache.failEvict = true;
        assertThrows(IllegalStateException.class,
                () -> service.write("A", "rev8"));

        // Business method already wrote the fake source before evict failed.
        assertEquals("rev8", store.rows.get("A"));

        cache.failEvict = false;
        // Cache may still retain rev7; throwing handler did not evict it.
        assertEquals("rev7", service.read("A"));
    }
}
~~~

In the fake service, the store is in-memory; with real DBs, test transaction/commit boundaries and idempotency separately. Core lesson: **propagating a cache eviction exception does not roll back the business write**. If clients see the error and retry `write`, non-idempotent origin updates get duplicated.

### 15.6. Testing Region Clear and Sensitive Cache Names

~~~java
@Test
void clearErrorIsNotSwallowed() {
    try (var ctx = new AnnotationConfigApplicationContext(
            TestCachingConfig.class)) {
        var cache = ctx.getBean(SwitchableFailureCache.class);
        var service = ctx.getBean(TestCardService.class);
        cache.put("A", "rev7");

        cache.failClear = true;
        assertThrows(IllegalStateException.class,
                service::clearRegion);

        cache.failClear = false;
        assertEquals("rev7", cache.get("A").get());
    }
}
~~~

And test fail-closed enforcement for cache names outside the allowlist:

~~~java
@Test
void unknownCacheNameDoesNotFailOpen() {
    BusinessCacheErrorHandler handler =
            new BusinessCacheErrorHandler(
                    (cache, operation, error) -> {});
    var strictCache =
            new org.springframework.cache.concurrent.ConcurrentMapCache(
                    "permissionDecisions");
    var failure = new IllegalStateException("Cache unavailable");

    assertThrows(IllegalStateException.class, () ->
            handler.handleCacheGetError(
                    failure, strictCache, "someKey"));
}
~~~

The last test verifies policy directly and does not replace annotation-level integration tests. When creating the actual test file, place the `@Test` methods from Sections 15.5–15.6 **inside** `CacheErrorIntegrationTest`, reusing imports from Section 15.4.

### 15.7. Test Matrix Beyond Fake Caches

| Test Case | What Must Be Proven |
| --- | --- |
| Redis GET timeout | Best-effort GET falls back safely while DB obeys deadline/bulkhead |
| Redis PUT timeout after source success | No fake NotFound returned; cache may remain empty |
| Cache serializer exception | Alerts fire; same bad payload is not retried endlessly |
| EVICT failure after DB COMMIT | Outbox/pending repair runs and business response stays unambiguous |
| Partial Redis CLEAR failure | Region never assumed clean; epoch reconciliation runs |
| `@Cacheable(sync=true)` GET error | Verified on exact provider path; fallback never assumed |
| Cache loader/origin failure | Never swallowed by handler as a fake cache miss |
| Wrong tenant key | Cross-tenant data never leaks even without exceptions |
| Caffeine L1 on Pods A, B + Redis L2 | Evicting L2 does not auto-evict L1 on B |
| Redis primary failover | Command timeouts, routing refresh, retry budgets, origin QPS |
| Fail-open miss burst | DB pool stays healthy; excess load sheds cleanly |
| Missed Pub/Sub invalidation | TTL/epoch/reconciliation keeps staleness within contract |

**Never run destructive failovers in production just to verify handler behavior.** Use staging/test environments with matching Cluster/Sentinel Redis, fault proxies, traces, and controllable repositories.

## 16. Business Scenarios: Fail-Open or Fail-Closed?

### A. Redis GET Timeout with Healthy Public Catalog DB

An API renders product cards. Redis Cluster fails over; cache GET times out, repository methods can query primary, and there is no hard requirement that reads succeed only from cache.

**Decision:** For allowlisted best-effort caches, `handleCacheGetError` logs/emits metrics and returns so Spring runs the origin path. Enforce timeouts and source bulkheads; if the DB saturates, return transient errors or degraded responses per API contract. Never cache `Missing` merely due to Redis GET timeouts.

### B. Cache Used to Check Revoked Permissions

Redis stores `canApprove(user, invoice)` under a global handler swallowing GET errors. When Redis fails, the service defaults `canApprove=true` to "avoid blocking customers".

**Decision:** This is a **security vulnerability**. Never use a cache miss or error to grant permissions. Authorization checks must query an authoritative source or fail closed; keep this cache name off the best-effort allowlist. Short TTLs do not replace timely revocation enforcement.

### C. Database Errors Turned Into Optional.empty()

A repository catches `DataAccessException` and returns `Optional.empty()`; `@Cacheable` treats it as Missing and caches 404 for 60 seconds.

**Decision:** Misclassifies an **origin error** as **authoritative NotFound**. Fix the repository: distinguish Found, NotFound, and error, propagating/handling DB errors at the origin layer. `CacheErrorHandler` cannot fix this because it is not a cache operation error.

### D. Redis PUT Failure After Expensive Report Computation

A service spends 2 seconds computing a report from the DB and uses `@CachePut`. Redis fails serialization; the API returns 500 even though the valid report is ready.

**Decision:** If the report is a rebuildable copy, PUT can fail-open to return the result; alert on serializer errors, fix the schema/codec, and monitor origin CPU/loader concurrency since failed fills cause repeated recomputation. Never retry broken payloads infinitely.

### E. @CacheEvict Failure Post-Commit Causes Client UPDATE Retry

A writer commits revision 42, Redis `DEL` times out, the handler throws, and the API returns 500. The client retries an increment operation, creating revision 43 from one logical user action.

**Decision:** Never treat cache errors as proof of business rollback. Enforce idempotent mutations via request IDs, separate commit vs. invalidation outcomes, and use outbox/reconciliation. If returning `202`/eventual convergence is acceptable, state it in the contract rather than faking immediate consistency on stale-sensitive data.

### F. One Handler Swallowing All GET/PUT/EVICT/CLEAR

Moving from Caffeine to Redis, a team picks "log and return" for every callback to protect availability. Later, Redis invalidations fail for 30 minutes; HTTP 200 stays green while stale cards linger indefinitely.

**Decision:** Replace with **per-cache-name and per-operation** policies; allow fail-open only on approved GET/PUTs, while alerting/retrying/repairing EVICT/CLEAR failures. Best-effort eviction is acceptable only for regions with proven hard TTLs and staleness budgets, never globally.

### G. Pod B's Caffeine L1 Misses Invalidation Events

Pod A runs UPDATE and deletes Redis L2; Pod B temporarily loses Pub/Sub connectivity and retains Caffeine rev 41.

**Decision:** A's error handler cannot know B dropped a message. Use TTL/hard age bounds, revisions/epochs, or replayable event logs/reconciliation; measure commit-to-visible across all pods. For read-your-writes APIs, enforce minimum revisions or bypass local caches.

### H. @Cacheable(sync=true) Fails to Fall Back as Expected

A team tests non-sync `@Cacheable` and observes swallowed GET errors running the DB. Enabling `sync=true` to curb stampedes causes a code path to return null or throw an unexpected `ValueRetrievalException`.

**Decision:** Never extrapolate non-sync behavior to sync mode. Test `Cache.get(key, Callable)` directly on your provider/version; separate loader errors from provider errors. For strict fallback and deadlines, write an explicit service orchestrator instead of relying on `CacheErrorHandler`.

### I. Handler Logs Heavy Errors While HTTP 5xx Stays Flat

Redis flaps and 40% of GETs time out. The handler returns normally; traffic shifts to the DB, DB p99 skyrockets, yet HTTP 200 rates have not dropped yet.

**Decision:** Watch cache error rates, origin QPS, fallback counts, API p99, DB pool usage, and rejected loads. Add bulkheads, circuit breakers, and origin limits before waiting for 5xx spikes.

### J. Redis Key/Value Serializer Fails After Schema Upgrade

A new app release adopts a new key/value schema, and old pods fail to decode it. The handler swallows GET and loads the DB; new PUTs also fail. Pods exhibit wildly uneven hit rates.

**Decision:** This is a cache representation compatibility failure, rarely fixed by retries. Manage versioned schemas/prefixes, rolling-deployment compatibility, migrations, and TTL cleanup of legacy namespaces. Alert per app version and provider.

### K. @CacheEvict(allEntries=true) Fails Mid-Scan

A Redis cache holds millions of keys; clearing uses scan/delete batches. Timeouts strike mid-batch, and the handler sees a single exception.

**Decision:** Never assume "all cleared" or "none cleared". Inspect the cache writer and Redis Cluster topology, track clear latency, and reconcile by epoch. When switching catalogs atomically, versioned keys/snapshots are far easier to prove than clearing huge live regions.

### L. Handler Properly Configured Yet Bypassed by One Method

A service calls `this.evictAfterCommit(key)` inside the same bean on a `@CacheEvict` method. Stale entries remain and the handler logs nothing.

**Decision:** This is **self-invocation bypassing the Spring proxy**, not a cache provider failure. Extract into a separate bean called via proxy or invoke the Cache API directly with explicit error handling. Test via `ApplicationContext`; direct POJO tests miss AOP interception.

### M. Direct RedisTemplate Calls Bypass CacheErrorHandler

A handler is registered via `CachingConfigurer`, yet a background job calls `redisTemplate.opsForValue().set(...)` and hits unhandled timeouts.

**Decision:** `CacheErrorHandler` covers only the Spring Cache interceptor path. Direct `RedisTemplate`/client calls need their own resilience wrappers with replay safety, idempotency, timeouts, and metrics; never assume AOP intercepts arbitrary Redis calls.

### N. Late EVICT Retry Deletes a Freshly Populated Entry

Writer A evicts post-commit and loses the reply. Reader B loads revision 42 and caches it. A's late `DEL` retry deletes it, forcing an extra miss and load.

**Decision:** `DEL` on a rarely changing key is idempotent toward "absent", yet under concurrency late retries carry performance side effects. Derived caches can absorb occasional extra misses within budget; locks/coordination keys must never let delayed `DEL`s delete another owner's state—use tokens/fencing.

### O. App Adds a Sensitive Cache Name Without Configuring Policy

A team adds `sessionPermissions` with `@Cacheable`. A permissive global best-effort handler swallows Redis outages and returns an unsafe fallback permission.

**Decision:** Use an **allowlist with default throw** so unknown cache names never silently fail open. Review every cache for owner, freshness, tenant/permission scope, and origin fallback. Require tests and monitoring before adding any name to the allowlist.

### P. Fallback Caps 32 Concurrent Reads/Pod Across 60 Pods

A Redis outage causes 60 pods to fall back; at 32 reads each, cluster concurrency can hit 1,920 simultaneous DB calls.

**Decision:** Per-JVM semaphores do not cap cluster-wide load. Plan total origin capacity, add global rate limits/bulkheads where needed, implement load shedding, coalesce hot keys, and canary rules. Verify "best-effort GET" under peak cluster traffic, not single-pod tests.

## 17. Runbook When CacheErrorHandler Reports Error Spikes

### 17.1. Triage by Operation

~~~text
Cache GET errors spiking?
  -> Inspect Redis/Caffeine and fallback path.
  -> Are origin QPS/p99 rising? Is API still within SLO?
  -> Are fake NotFound or out-of-contract stale values being served?

Cache PUT errors spiking?
  -> Check codecs/schemas, Redis roles, network.
  -> Is the API recomputing expensive origin queries repeatedly?
  -> Are late retries regressing revisions or resetting TTLs?

Cache EVICT/CLEAR errors spiking?
  -> Are committed DB writes failing to invalidate?
  -> How big is the outbox/pending-repair backlog?
  -> Are TTLs/hard ages and read-your-writes still protected?
  -> Did a partial clear leave multi-pod L1s stale?
~~~

### 17.2. Ordered Response Procedure

1. **Protect correctness first:** identify whether affected cache names/operations hold sensitive data or drive business decisions. If so, route to strong origin reads or fail closed; never flip on global fail-open just to lower 5xxs.
2. **Inspect both API and origin:** correlate cache errors with DB QPS/pools, API p99, and stale violations. A handler smoothly swallowing cache errors while taking down the DB is still an outage.
3. **Verify Redis/Caffeine:** check failover/topology redirects, DNS/TLS/ACLs, Redis memory/CPU, client connection pools, serializers/schemas, and region prefixes.
4. **Throttle cascading load:** tighten origin bulkheads/load shedding, curb upstream retries, and pause bulk warmups while Redis recovers.
5. **Recover invalidations:** inspect outbox/consumer checkpoints, process failed keys/regions with revision guards, and track cross-pod lag.
6. **Verify convergence:** compare origin revisions against L1/L2 values across pods, verifying read-your-writes and TTLs. Never stop at "Redis PING is OK".
7. **Post-incident notes:** record start/recovery times, fail-open volume, peak fallback load, ambiguous writes, and follow-up fixes.

### 17.3. Rollback Criteria for a Policy Change

Switching a handler from strict to swallow is an improvement only if **all** hold simultaneously:

~~~text
No authorization or transaction correctness violations.
Stale reads stay within the freshness budget.
DB/origin QPS and p95/p99 remain safely bounded.
Cache operation errors are observed via metrics/alerts.
Eviction/clear failures have repair paths and clear owners.
Redis outage and cold-start load tests at representative scale PASS.
~~~

If any fails, roll back the policy or narrow the best-effort scope instead of stretching timeouts and swallowing more exceptions.

## 18. Design Exercise: Three Cache Names, One Redis Outage

### Scenario

A Spring Boot service has:

~~~text
publicProductCards:
  5,000 GET/s, 90% cache hits when Redis is healthy
  DB primary can serve current cards
  UI tolerates bounded staleness; never used for checkout totals

publicSuggestions:
  1,000 GET/s; may return empty/partial suggestions when degraded
  each miss runs a fairly CPU-expensive query

permissionDecisions:
  300 GET/s; permissions can be revoked immediately
  cache must NEVER decide "allow" without sufficient verification

Redis:
  failover causes 60% of cache GETs to time out for 20 seconds.
DB:
  safely sustains at most 700 cluster-wide reads/s (assumed).
~~~

### 18.1. Choosing Policies

| Cache | GET Error | PUT Error | EVICT/CLEAR Error |
| --- | --- | --- | --- |
| `publicProductCards` | Fail-open to origin **within budget**; shed to 503/degraded if saturated | Skip fill with metrics; avoid blind write retries | Alert + outbox/reconcile; tolerate staleness only within hard-age policy |
| `publicSuggestions` | Return partial/degraded or bounded origin read | Skip fill; measure cache effectiveness | Evict/clear on model/dataset updates; repair events |
| `permissionDecisions` | Never turn cache errors into "allow"; query authoritative source or fail closed | Never treat cache write as permission authority | Protect revocation; eviction failures are correctness incidents |

**Rough load math:** `publicProductCards` sees 5,000 GET/s; at 90% hits, baseline is ~500 misses/s if every miss loads origin. During a 60% failure outage, failing hits can push **thousands of extra reads/s**, far above the 700 reads/s DB cap. This rough calculation excludes loader coalescing, L1 hits, retries, and circuit-breaker rejections—showing why you **must never** enable fail-open on `publicProductCards` without bulkheads and rate limits. `publicSuggestions` adds heavy CPU cost and needs its own budget.

### 18.2. Self-Check Questions

1. If Redis PUT fails after the DB returns a valid card, should the API return 500 or the origin value? Why?
2. If Redis EVICT fails right after an UPDATE commits, does a handler returning normally prove the cache stays fresh?
3. When 10,000 keys cold-miss after a failover, does single-JVM per-key single-flight bound cluster DB QPS sufficiently?
4. When a permission cache GET fails and the service returns `true` for "fail-open", is that a cache-layer bug or a **business security decision bug**?
5. With `@Cacheable(sync=true)`, why test your exact provider/version instead of copying non-sync conclusions?
6. How do metrics and APIs separate cache GET errors, cache misses, authoritative `NotFound`, and DB unavailability?
7. When invalidating multiple L1 pods post-commit, why does Redis Pub/Sub reconnect not prove every pod received all events?

### 18.3. Suggested Solutions

1. Return the origin value with best-effort cache PUT if the business result does not depend on cache persistence and scope checks passed; still measure cache errors and origin load.
2. No. Timed-out evictions may not have run, may have run with lost ACKs, or stale readers may repopulate. Use outbox/revisions/TTLs/hard-age limits per contract.
3. No. Local single-flight only coalesces same-key calls inside one JVM; 30 pods can still spawn 30 loaders per key plus unlimited distinct-key misses.
4. It violates the authorization contract; cache unavailability does not confirm permission. Query the authoritative source or fail closed.
5. Spring/providers invoke `Cache.get(key, Callable)` with distinct error/loader semantics; handlers do not promise "every error falls back to invoking the method".
6. Maintain four explicit outcomes, separating cache errors, repository errors, and source-driven API statuses/typed results.
7. Pub/Sub never replays missed messages; use durable events, epochs, reconciliation, or hard TTLs depending on requirements.

## 19. Business-Aligned CacheErrorHandler Implementation Checklist

### 19.1. Data Contracts and Cache Classification

- [ ] Classified every cache name as **best-effort**, business-critical, or coordination state; defaulted unknown names to fail-closed.
- [ ] Documented source of truth, tenant/principal scope, sensitivity, and tolerable staleness for every value.
- [ ] Kept authorization checks active on cache hits; keys include full tenant, locale, projection, and visibility dimensions.
- [ ] Avoided using cached snapshots as final authority for payments, inventory, or security-critical permissions when current state is required.
- [ ] Distinguished cache miss, cache error, source `Found`, authoritative `NotFound`, and source failure.

### 19.2. Registration and the Four Callbacks

- [ ] Registered via `CachingConfigurer#errorHandler` or verified compatible setup rather than assuming a bare bean takes effect.
- [ ] Verified `handleCacheGetError` fails open only for approved cache names while others throw or read strong origin sources.
- [ ] Verified `handleCachePutError` returns valid best-effort results on fill failure without permanently hiding serializer bugs.
- [ ] Designed stale/invalidation repair for `handleCacheEvictError` without mistaking thrown exceptions for DB rollbacks.
- [ ] Planned partial-clear recovery, load bounds, and reconciliation for `handleCacheClearError`.
- [ ] Prevented error handlers from logging/tagging raw cache keys or PII values.
- [ ] Avoided infinite retries inside handlers; enforced deadlines and replay-safety rules per operation.
- [ ] Tested non-sync `@Cacheable` and `@Cacheable(sync=true)` separately on real runtime providers/versions.

### 19.3. Framework and Transaction Boundaries

- [ ] Routed annotated calls through Spring AOP proxies without self-invocation bypasses.
- [ ] Verified `CacheManager`/`CacheResolver`, cache names, SpEL/`KeyGenerator`, key prefixes, and serializers.
- [ ] Prevented business method/DB loader exceptions from turning into cache misses or `NotFound`.
- [ ] Added explicit error policies around direct `RedisTemplate`/`Cache.evict` calls outside caching interceptors.
- [ ] Verified DB transaction commit ordering relative to `@CachePut`/`@CacheEvict` rather than assuming post-commit.
- [ ] Used `AFTER_COMMIT` events, transaction-aware wrappers, or outboxes matching crash-durability needs.
- [ ] Provided `eventId`/revision/idempotency for retryable mutation/outbox consumers.
- [ ] Tested slow readers repopulating stale snapshots after eviction; enforced revisions/epochs/hard ages where required.

### 19.4. Origin Protection, Resilience, and Multi-Tiering

- [ ] Tested Redis connect/command timeouts, Cluster/Sentinel discovery, and topology failovers.
- [ ] Protected DB/origin pools during mass Redis failures via source bulkheads and cluster-level QPS budgets.
- [ ] Capped retry budgets across Redis drivers, services, gateways, and clients to stop retry amplification.
- [ ] Defined clear load shedding and degraded API responses when origin budgets run out.
- [ ] Prevented open circuit breakers from dumping full traffic onto an undersized DB.
- [ ] Designed cross-pod coherence and invalidation when pairing Caffeine L1 + Redis L2.
- [ ] Avoided relying solely on Pub/Sub for mandatory invalidation when subscribers can disconnect.
- [ ] Prevented late retries on ambiguous Redis writes from regressing revisions or extending stale TTLs.

### 19.5. Testing and Monitoring

- [ ] Tested fake providers failing GET, PUT, EVICT, and CLEAR individually through real Spring context/proxies.
- [ ] Verified fail-open GET invokes the source and PUT failures do not drop best-effort results.
- [ ] Verified fail-closed enforcement for cache names missing from the allowlist.
- [ ] Tested origin loader throws and `sync=true` explicitly without assuming uniform handler capture.
- [ ] Tested after-commit events, rollbacks, crash windows, eviction timeouts, and outbox retries.
- [ ] Tested multi-pod Caffeine L1, Redis Cluster clear/failover, stale repopulation, and negative caching.
- [ ] Instrumented cache errors by operation/name, origin QPS, fallback rejections, API p95/p99, revision gaps, and event lag.
- [ ] Used bounded-cardinality metric labels and sampled logs without exposing sensitive keys/values.
- [ ] Assigned owners, runbooks, alerts, canary gates, and rollback triggers if staleness or origin load breaches budgets.

## 20. Summary of Design Principles

To use `CacheErrorHandler` effectively, proceed in order:

~~~text
1. Identify business role:
   Is the cache purely an optimization or does it hold decision-critical state?

2. Classify failures:
   Cache GET, PUT, EVICT, CLEAR, or DB/loader errors?

3. Choose fail-open vs. fail-closed:
   Per cache name + operation + freshness/availability contract.

4. Preserve transactions:
   Origin commit, after-commit invalidation, outbox/repair where needed.

5. Protect the origin:
   Timeouts, deadlines, single-flight, bulkheads, bounded retries/load shedding.

6. Test thoroughly:
   Spring proxies, provider-specific sync mode, fault injection,
   concurrent stale-write races, and multi-JVM behavior.

7. Observe holistically:
   Track not just HTTP 5xx, but cache errors, origin QPS,
   API p99, event lag, and staleness violations.
~~~

**Remember:** `CacheErrorHandler` decides **whether a cache operation error propagates out of Spring caching advice**; it **cannot** fix wrong cache keys, failing database loaders, lost Pub/Sub events, stale-write races, or missing transactions. **Fail-open GET/PUT** keeps catalog read APIs resilient during Redis incidents when the origin has headroom and data scope is verified. **Evict/clear failures** risk leaving stale copies after commits and require dedicated recovery protocols. Optimization in `DATA_CACHING` succeeds only when cutting latency and origin load while upholding **correctness, freshness, and capacity** per the business contract.
