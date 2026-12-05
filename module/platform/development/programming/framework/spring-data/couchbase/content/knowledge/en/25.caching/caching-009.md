# Concurrent Requests Loading One Key and Cache Stampede Risks

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **cache hit**, **cache miss**, **cold start**, **hot key**, **cache stampede**, and **thundering herd**; recognize when concurrent requests load the same key simultaneously.
2. Describe accurately how default `@Cacheable` and `@Cacheable(sync = true)` behave in Spring Cache, including `sync` limitations and the role of `Cache.get(key, Callable)`.
3. Explain why storing Spring Cache entries in Couchbase **does not automatically imply** distributed single-flight across multiple JVMs, pods, or deployment regions.
4. Measure actual load when hundreds of requests miss the same key—especially when both the cache and source data reside in Couchbase.
5. Design cache keys, TTLs, eviction, negative-caching policies, prewarming, and source concurrency limits to curb stampedes while preserving data correctness.
6. Implement an **in-JVM per-key single-flight** coordinator using `ConcurrentHashMap` and `CompletableFuture`; understand cache re-checks, error handling, cleanup, and scope limits.
7. Evaluate a **distributed lease** using Couchbase KV insert-only documents, TTL, CAS, and fencing; know when not to introduce distributed locking for simple caches.
8. Test concurrency, multi-pod setups, timeouts, failures, rolling deployments, transactions, reactive backpressure, and operational metrics.

**Module scope:** `SPRING_DATA_COUCHBASE` builds a Couchbase access layer using document mapping, repositories, `CouchbaseTemplate`, and SQL++ queries, alongside buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs. In the **Caching** chapter, Spring Cache can store read models in Couchbase. Yet when an entry is absent or just expired, **multiple independent requests can simultaneously reload the result from source**. This lesson focuses on **cache-miss** contention, without confusing it with CAS conflicts when writing source documents.

> **Key takeaway:** A cache does not reduce source loads automatically when concurrent requests observe **the same miss**. Mitigating stampedes requires checking **what the cache provider supports, how wide locking reaches, what happens when a leader fails, and how many app instances exist**. Merely lengthening TTL or adding `sync = true` without testing your provider is insufficient.

## 1. Opening Scenario: One Hot Key Expires Simultaneously

An e-commerce application uses:

```text
Source bucket: appdata
Source scope:  catalog
Collection:    products

Cache bucket:  appdata
Cache scope:   cache
Collection:    entries

Cache name:    catalog.category-summary.v1
Logical key:   tenant-42::keyboards
TTL:           45 seconds
```

`CategorySummary` is a read model computed with SQL++ over many documents: published product count, sum of indicative prices, etc. Each computation can take hundreds of milliseconds depending on indexes, dataset size, and load.

Suppose the key is hot and its TTL expires:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant K as Couchbase cache
    participant Q as Source SQL++
    Note over K: Entry TTL expires at T0
    A->>K: GET(key)
    B->>K: GET(key)
    C->>K: GET(key)
    K-->>A: MISS
    K-->>B: MISS
    K-->>C: MISS
    A->>Q: Recompute category summary
    B->>Q: Recompute category summary
    C->>Q: Recompute category summary
    Q-->>A: Result
    Q-->>B: Result
    Q-->>C: Result
    A->>K: PUT(key)
    B->>K: PUT(key)
    C->>K: PUT(key)
```

All three requests compute the identical value. With 100 or 1,000 concurrent requests, the very cache meant to shed load subjects the backend to a query spike right when the entry expires.

### 1.1. Key Definitions

| Term | Meaning in Context |
| --- | --- |
| **Cache hit** | Valid entry exists for the key; value returns without running the source method |
| **Cache miss** | Entry is absent or expired; must fall back / load |
| **Cold start** | New app or namespace lacks cache entries; many keys miss |
| **Hot key** | One logical key queried at very high frequency |
| **Cache stampede** | Many requests concurrently recomputing one or a few missed entries |
| **Thundering herd** | Many tasks/clients waking up or awaiting one event simultaneously, causing a load spike |
| **Single-flight** | Only one task within a **defined coordination scope** loads a key; others share its result |
| **Distributed single-flight** | Coordination across multiple JVMs/pods/processes; requires shared state/locks and lease handling |
| **Cache avalanche** | Many keys expire or get cleared together, spiking miss rates broadly |
| **Stale repopulation** | An older reader puts an old value **after** a writer committed and evicted |

Cache stampedes and stale repopulation can occur together, yet their solutions differ. Single-flight reduces the number of **loaders**, without guaranteeing the newly loaded read model is the latest relative to concurrent source writes.

### 1.2. Cache Entries Differ from Business Documents

For example, the source document ID is `product::tenant-42::P1001`, whereas the summary cache logical key is `tenant-42::keyboards`. Cache names and keys are neither collection names nor source document IDs. Evicting a cache never deletes the source; cache TTL expiration never deletes products.

An app using Couchbase as **both cache and source** can still suffer stampedes: cache GETs are KV operations, whereas misses can trigger costly SQL++ scans/aggregations on the exact same cluster. That is why you must measure source load, not just hit ratios.

## 2. When Do Stampedes Happen?

### 2.1. Hot Key TTL Expiration

Many requests see the entry expire at nearly the same instant before the first loader finishes and calls PUT. This is the most frequent trigger.

### 2.2. New Deployment with a New Cache Name or Version

Bumping `catalog.category-summary.v1` to `v2` for a schema change starts the new namespace empty. Every request on new pods misses simultaneously even while v1 remains warm.

### 2.3. Deletion or Post-Mutation Invalidation

`@CacheEvict` deletes entries after source updates. Under high traffic immediately afterward, concurrent readers race to reload the same key. Proper eviction cuts staleness yet can still trigger an **invalidation-induced stampede**.

### 2.4. Cache Backend Unavailability

When the Couchbase cache collection loses connectivity or times out, apps may fail open to the source. If many requests fail open simultaneously, the resulting burst looks like a stampede even though cache entries **did not necessarily miss**.

### 2.5. Synchronized Expirations or Whole-Cache Clears

A batch prewarm inserting 20,000 entries at once with a 10-minute TTL makes all 20,000 expire together 10 minutes later. Likewise, `Cache.clear()` or rolling out a mismatched cache prefix triggers a sudden cold cache.

### 2.6. Repeated Negative Misses

When a non-existent SKU receives continuous traffic and policy forbids caching `null`/`Optional.empty()`, every request hits the source. Very short negative caching can shed load, subject to stale 404, security, and key cardinality limits.

### 2.7. Multiple Instances in One System

Each pod may hold its own local lock. Across 8 pods, "at most one loader per pod" still permits **8 SQL++ queries** for one key. Reducing further requires cluster-wide coordination or upstream load shedding.

## 3. Estimating Duplicate Loads Before Optimizing

A simple estimate via Little's Law:

\[
N \approx \lambda \times L
\]

Where:

- `N`: number of requests concurrently waiting/loading.
- `λ`: requests per second **for the same hot key** during the miss window.
- `L`: source load duration in seconds.

Suppose **250 requests/second** hit one key and computing the summary takes **0.8 seconds**. Upon expiry, roughly:

\[
250 \times 0{,}8 = 200
\]

requests overlap during a single source-load window without coordination or throttling. This estimates **burst magnitude**, not an exact invariant of 200 SQL++ queries every time; thread scheduling, queues, limits, and the first cache PUT shape actual counts.

### 3.1. Why Latency Can Self-Amplify

```mermaid
flowchart TD
    A["Hot key expiry"] --> B["Concurrent misses"]
    B --> C["Many SQL++ / KV source reads"]
    C --> D["Increased CPU, queuing, network"]
    D --> E["Source latency rises"]
    E --> F["Miss window widens"]
    F --> B
```

When load slows the source down, the miss window stretches, pulling even more concurrent loaders into flight. This positive feedback loop can cascade into widespread timeouts.

### 3.2. What Numbers Should You Measure?

Before picking locks or TTLs:

1. Requests/second grouped by **cache name and hot-key group**—never use raw keys as metric labels.
2. Cache hit/miss/error counts separately; never merge provider errors into misses.
3. Source load count per cache miss and load latency p50/p95/p99.
4. Active in-flight loads per instance and total waiting requests.
5. Cache put completion latency, put/evict error counts, and remaining TTL.
6. Couchbase CPU, Query Service latency/index scans, KV latency, and SDK pending operations.
7. Timeout rates, fallback activations, retries, and end-user latency.

Measure the **source loads / logical cache misses ratio** in concurrency tests to see how often one key is loaded redundantly, while defining metrics clearly when requests miss and then coalesce into a shared flight.

## 4. Default Spring Cache Does Not Lock When Multiple Threads Miss

Spring Cache supports `@Cacheable`. In default `sync = false` mode:

```java
@Cacheable(
        cacheNames = "catalog.category-summary.v1",
        key = "#p0 + '::' + #p1")
public CategorySummary categorySummary(
        String tenantId, String categoryId) {
    return computeSummaryFromSource(tenantId, categoryId);
}
```

With two near-simultaneous requests:

```text
Thread A: Cache GET -> miss
Thread B: Cache GET -> miss
Thread A: calls computeSummaryFromSource()
Thread B: calls computeSummaryFromSource()
Thread A: cache PUT
Thread B: cache PUT
```

The Spring Cache abstraction **does not lock per key by default** to stop concurrent executions. `@Cacheable` avoids invoking the method **once an entry exists**, rather than guaranteeing at most one loader during a miss window.

### 4.1. Why Does Even a Proper Key Still Stampede?

A key carrying tenant/category/locale keeps results **from mixing across contexts**. It does not coordinate concurrency. Good key design prevents collisions; stampedes happen when **many requests resolve the exact same right key and all miss together**.

### 4.2. `@CachePut` and `@CacheEvict` Do Not Solve Stampedes

- `@CachePut` always executes the method and updates the cache; concurrent calls still recompute.
- `@CacheEvict` deletes entries on events/updates and can cause immediate concurrent misses afterward.
- `@Caching` merely groups multiple cache annotations; it provides no single-flight.
- `transactionAware()` defers eligible puts/evicts until `afterCommit` inside active transactions; it does not lock concurrent source loaders.
- Source `@Version`/CAS guards optimistic locking on writes, not concurrent SQL++ reads.

## 5. `@Cacheable(sync = true)`: Helpful, Yet Not a Default Distributed Lock

Spring provides `sync = true`:

```java
@Cacheable(
        cacheNames = "catalog.category-summary.v1",
        key = "#p0 + '::' + #p1",
        sync = true)
public CategorySummary categorySummary(
        String tenantId, String categoryId) {
    return computeSummaryFromSource(tenantId, categoryId);
}
```

Per Spring Framework documentation, `sync = true` asks the cache provider to perform a **combined cache lookup + value loader** via APIs like `Cache.get(key, Callable<T>)` so ideally only one thread computes the value within a synchronization scope.

**Crucial point: this is a *hint*.** Providers may support per-key sync, synchronize locally only, or not synchronize as you expect. Never assume "`CouchbaseCacheManager` has `get(key, Callable)`, therefore it must hold a distributed lock."

### 5.1. Documented Restrictions on `@Cacheable.sync`

When `sync = true` is enabled:

1. **`unless()` is not supported.** Never write `sync=true, unless="#result == null"`.
2. **Only one cache name may be specified.** Multiple caches are disallowed in the same annotation.
3. **Cannot combine with other cache-related operations** on the same method per Spring's restrictions.
4. Actual synchronization depends on the **cache provider implementation**, not the annotation itself.
5. For async/reactive return types, the provider must support matching APIs and Reactor Context constraints apply (see Section 16).

**Invalid** example:

```java
// INVALID: sync=true cannot be combined with unless.
@Cacheable(cacheNames = "catalog.category-summary.v1",
           key = "#p0 + '::' + #p1",
           sync = true,
           unless = "#result == null")
public CategorySummary wrong(String tenantId, String categoryId) {
    return computeSummaryFromSource(tenantId, categoryId);
}
```

If you need to prevent null/negative caching, enforce it at the cache provider level, return a non-null typed outcome, or build a custom flow. Never drop `unless` silently without checking business semantics.

### 5.2. `CouchbaseCache.get(key, Callable)`: Having the API Does Not Prove Single-Flight Guarantees

Spring Data Couchbase Javadoc defines `CouchbaseCache.get(Object, Callable<T>)`: on a cache miss, the loader runs and the result is stored. However, Javadoc **does not automatically prove** the provider acquires a distributed lock or executes *exactly once* when 20 JVMs miss simultaneously.

Against your test cluster, test at minimum:

- 20–100 threads **in one JVM** hitting the same key: how many times does the source method execute?
- 2–8 JVMs/pods hitting the same key: what is the cluster-wide load count?
- When the loader throws: what error do waiters receive, and how soon can retries proceed?
- When cache GET or PUT times out: what fallback/error do callers see, and do duplicate loaders spawn?
- When entry TTL expires under load: how many concurrent loads occur?

Never rely on `synchronized` on a Spring bean as a cluster-wide lock; pods do not share JVM monitors.

### 5.3. When Is `sync=true` an Appropriate Optimization?

- Loading a key is expensive and the app runs mainly as a single JVM/instance.
- Integration tests prove the cache provider reduces loaders within your **expected scope**.
- The method targets a single cache without `unless` or stacked cache annotations.
- The loader has no non-idempotent side effects; results are recomputable.
- Follower wait times and timeouts fit within SLOs.

If the provider falls short, use an explicit local single-flight coordinator (Section 9), bulkheads, prewarming, or controlled distributed coordination (Section 11).

## 6. Configuring Spring Cache on Couchbase to Reproduce Stampedes

Example Java 17+ / Spring Boot / Spring Data Couchbase setup:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
    implementation 'org.springframework.boot:spring-boot-starter-cache'
    implementation 'org.springframework.boot:spring-boot-starter-web'
}
```

`spring-boot-starter-web` is only for demo REST endpoints; background services do not require it.

```yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
    username: app_user
    password: ${COUCHBASE_PASSWORD}
  data:
    couchbase:
      bucket-name: appdata
```

Enable caching and configure the summary cache on a dedicated collection:

```java
package com.example.catalog.cache;

import java.time.Duration;

import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.cache.CouchbaseCacheConfiguration;
import org.springframework.data.couchbase.cache.CouchbaseCacheManager;
import org.springframework.data.couchbase.core.CouchbaseOperations;

@Configuration(proxyBeanMethods = false)
@EnableCaching
public class SummaryCacheConfiguration {

    public static final String SUMMARY =
            "catalog.category-summary.v1";

    @Bean
    public CouchbaseCacheManager cacheManager(
            CouchbaseOperations operations) {

        var factory = operations
                .getCouchbaseClientFactory()
                .withScope("cache");

        var config = CouchbaseCacheConfiguration
                .defaultCacheConfig()
                .collection("entries")
                .entryExpiry(Duration.ofSeconds(45))
                .prefixCacheNameWith("app:catalog:")
                .disableCachingNullValues();

        return CouchbaseCacheManager.builder(factory)
                .withCacheConfiguration(SUMMARY, config)
                .disableCreateOnMissingCache()
                .build();
    }
}
```

Prerequisites:

- Bucket `appdata`, scope `cache`, and collection `entries` must pre-exist; the account needs KV RBAC permissions.
- Source documents live in `appdata.catalog.products`; cache entries **must not** be written into the source collection unless intentionally designed.
- `entryExpiry` here applies only to **cache entries**, leaving source document expiry untouched.
- `disableCreateOnMissingCache()` catches cache-name typos; revisit if dynamic cache creation is required.
- This is a **manual** manager bean. Do not leave duplicate Boot auto-configured managers competing without explicit selection.
- This configuration **does not establish distributed single-flight**; it only configures the backend, keyspace, and TTL.

### 6.1. Verify the Actual Provider Before Measuring

If the active `CacheManager` is `ConcurrentMapCacheManager` or `CaffeineCacheManager`, `sync` behavior will differ from Couchbase. Tests must verify the concrete manager class, cache name, scope/collection, TTL, and serialization. An in-memory benchmark never proves a Couchbase cluster prevents stampedes.

### 6.2. TTL Is Not a Timeout

- `entryExpiry(Duration.ofSeconds(45))`: **cache entry** lifetime.
- SDK `timeout(Duration.ofSeconds(2))`: **single operation** deadline.
- `source load timeout`: computation/query time budget.
- `single-flight wait timeout`: how long followers wait on a leader.

If followers wait 30 seconds while the HTTP request deadline is 3 seconds, single-flight simply shifts overload from SQL++ into application timeout queues. Configure bounded deadlines, bulkheads, and approved fallbacks.

## 7. Read Models and Sources: Never Cache Mutable Entities to Fight Stampedes

Example `ProductDocument`:

```java
package com.example.catalog;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("catalog")
@Collection("products")
public class ProductDocument {

    @Id
    private String id;
    @Field
    private String tenantId;
    @Field
    private String categoryId;
    @Field
    private boolean published;
    @Field
    private long priceCents;
    @Version
    private Long version;

    public ProductDocument() {}

    public String getId() { return id; }
    public void setId(String v) { id = v; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String v) { tenantId = v; }

    public String getCategoryId() { return categoryId; }
    public void setCategoryId(String v) { categoryId = v; }

    public boolean isPublished() { return published; }
    public void setPublished(boolean v) { published = v; }

    public long getPriceCents() { return priceCents; }
    public void setPriceCents(long v) { priceCents = v; }

    public Long getVersion() { return version; }
}
```

Immutable aggregate DTO:

```java
package com.example.catalog;

public record CategorySummary(
        String categoryId,
        long publishedCount,
        long sumPriceCents) {
}
```

Illustrative SQL++ source query (requires appropriate indexes and version verification):

```sql
SELECT p.categoryId,
       COUNT(1) AS publishedCount,
       SUM(p.priceCents) AS sumPriceCents
FROM `appdata`.`catalog`.`products` AS p
WHERE p.tenantId = $tenantId
  AND p.categoryId = $categoryId
  AND p.published = TRUE
GROUP BY p.categoryId;
```

In production, use parameterized queries (never concatenate raw SQL), DTO projections, and accurate field mappings; verify query plans with `EXPLAIN`, indexes, scan consistency, latency, and empty-category behavior (no group row returned). Even when source entities use `@Version`/CAS, concurrent summary reads still run duplicate SQL++ queries on misses—CAS only guards conflicting writes.

### 7.1. Never Use an "Exactly-Once Loader" to Hide Side Effects

Cache loaders must be **read-only and idempotent**. Never place side effects like invoicing, inventory deduction, or sending emails inside a `@Cacheable` body expecting `sync=true` to execute them once. Cache providers can run loaders multiple times or retry after exceptions/timeouts; business commands require proper transactions and idempotency keys.

## 8. Proving `sync=true` with Tests Rather Than Assumptions

A demo Spring bean using a synthetic delay to count executions easily:

```java
package com.example.catalog;

import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class SlowCategorySummaryReader {

    private final AtomicInteger loads = new AtomicInteger();

    @Cacheable(
            cacheNames = "catalog.category-summary.v1",
            key = "#p0 + '::' + #p1",
            sync = true)
    public CategorySummary get(String tenantId, String categoryId) {
        loads.incrementAndGet();

        // Artificial delay solely for concurrency testing;
        // production calls repository/SQL++ instead of sleeping.
        try {
            Thread.sleep(300);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                    "Loader interrupted", e);
        }

        return new CategorySummary(categoryId, 10, 1599000);
    }

    public int loadCount() {
        return loads.get();
    }

    public void resetCounter() {
        loads.set(0);
    }
}
```

**Warning:** `Thread.sleep` is strictly for simulating slow sources in **tests**—never put it in production code. Tests must call `SlowCategorySummaryReader.get` via the Spring bean proxy rather than `new` or self-invocation. `resetCounter()` does not delete the cache entry: evict the test key before each measurement.

### 8.1. Key Assertions

- With 50 threads calling **the same key** on an empty cache, `get` ideally executes the source **1 time** if the provider supports synchronized loading in the tested scope.
- With 50 threads calling **50 distinct keys**, expect parallel execution across keys rather than serializing the entire cache.
- With 3 pods each receiving 50 requests, cluster-wide loads may exceed 1 even when per-pod contention drops. Measure total cluster counts.
- When a loader throws, flights/locks must never remain stuck forever blocking future requests.
- When a cache PUT times out after loading, multiple followers may retry and trigger a secondary burst.

### 8.2. Never Extrapolate In-Memory Unit Tests to Couchbase

Spring Framework's `ConcurrentMapCacheManager` has its own concurrent loader behavior. Passing tests there **does not** prove `CouchbaseCacheManager` prevents stampedes in one JVM or across multiple JVMs. Run integration tests against your exact Spring Data Couchbase version and a Couchbase test cluster.

### 8.3. Source Load Counts Are Stronger Evidence Than Latency Alone

A benchmark showing improved latency with `sync` enabled might still execute 10 source queries instead of 1. Instrument counters at the **source layer** (repository/SQL++/remote call) alongside wait times and concurrency. Never count `Cache.get` calls as source loads.

## 9. In-JVM Single-Flight: Sharing One Load

When `sync=true` does not satisfy requirements on your provider, or you need explicit control over errors, timeouts, and followers, implement **local single-flight**:

```text
Single JVM, same key K:

A miss -> becomes leader -> loads source -> cache.put(K, result)
B miss -> sees flight K active -> awaits A
C miss -> sees flight K active -> awaits A

A completes:
B and C receive the same result.
Flight K is removed from memory.
```

However, local single-flight coordinates **only within one process**. Another pod has its own `ConcurrentHashMap` and can load concurrently. Treat this as local load reduction, not cluster-wide exactly-once execution.

### 9.1. Per-Key Coordinator

Java 17 example using `CompletableFuture` so followers share the result. `CategorySummary` is typed explicitly so different read models never accidentally share a flight:

```java
package com.example.catalog.cache;

import java.util.concurrent.Callable;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import com.example.catalog.CategorySummary;
import org.springframework.stereotype.Component;

@Component
public final class CategorySingleFlight {

    private final ConcurrentHashMap<String,
            CompletableFuture<CategorySummary>> inFlight =
            new ConcurrentHashMap<>();

    public CategorySummary load(
            String key, Callable<CategorySummary> loader) {

        var mine = new CompletableFuture<CategorySummary>();
        var existing = inFlight.putIfAbsent(key, mine);

        if (existing != null) {
            return awaitExisting(existing);
        }

        try {
            CategorySummary value = loader.call();
            mine.complete(value);
            return value;
        } catch (Exception e) {
            mine.completeExceptionally(e);
            throw new IllegalStateException(
                    "Category loader failed", e);
        } catch (Error error) {
            mine.completeExceptionally(error);
            throw error;
        } finally {
            // Only remove the flight created by this call.
            inFlight.remove(key, mine);
        }
    }

    private CategorySummary awaitExisting(
            CompletableFuture<CategorySummary> future) {

        try {
            return future.get(2, TimeUnit.SECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                    "Follower interrupted while awaiting cache", e);
        } catch (TimeoutException e) {
            throw new IllegalStateException(
                    "Follower timed out awaiting loader", e);
        } catch (ExecutionException e) {
            throw new IllegalStateException(
                    "Leader failed loading source", e.getCause());
        }
    }
}
```

Strengths of this pattern:

- `putIfAbsent` elects **one leader per key** inside the JVM.
- Followers await the leader's `CompletableFuture` instead of hitting the source.
- The future completes both on success and failure so waiters never hang indefinitely on errors.
- `finally remove(key, mine)` removes only this exact flight, preventing deleting a subsequent key's flight.
- Followers time out after two seconds rather than waiting forever.
- Distinct keys load concurrently.

**Limitations:**

1. The leader's `loader.call()` still needs SQL++/SDK timeouts; follower timeouts **do not cancel the leader**.
2. Never treat the shared map as a security boundary; authenticate tenant and permissions **before** cache access.
3. When the leader fails, all followers fail together; subsequent requests start a new flight and retry. Add retry/backoff/bulkheads to avoid error storms.
4. `CompletableFuture.get(...)` blocks—never run it on a WebFlux event loop. Reactive flows need non-blocking coordination.
5. The map holds one entry per active key: unbounded arbitrary keys from attackers risk **in-flight key explosion**. Enforce rate limits and a global bulkhead.
6. This is a simplified illustration; production requires metrics, aligned TTL/wait deadlines, and lifecycle testing.

### 9.2. Collision-Free Keys for Tenant and Category

Never concatenate `tenant + "::" + category` blindly if inputs can contain delimiters. Encode each segment with URL-safe Base64:

```java
package com.example.catalog.cache;

import java.nio.charset.StandardCharsets;
import java.util.Base64;

public final class CategoryCacheKeys {

    private CategoryCacheKeys() {}

    public static String summary(String tenant, String category) {
        return "v1.t." + component(tenant) +
                ".c." + component(category);
    }

    private static String component(String text) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException(
                    "Cache key component is blank");
        }
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(
                        text.getBytes(StandardCharsets.UTF_8));
    }
}
```

In production, apply business canonicalization rules to tenant/category, check physical Couchbase document ID byte limits including prefixes/cache names, and exclude PII/secrets from raw keys. Base64 is encoding, not encryption.

### 9.3. Cache-Aside Service Using Double-Check Inside the Flight

Place both source load and `cache.put` inside the leader's loader so followers receive the DTO after caching completes without performing redundant puts:

```java
package com.example.catalog;

import com.example.catalog.cache.CategoryCacheKeys;
import com.example.catalog.cache.CategorySingleFlight;
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.stereotype.Service;

@Service
public class CategorySummaryService {

    private static final String NAME =
            "catalog.category-summary.v1";

    private final CacheManager manager;
    private final CategorySingleFlight flight;
    private final CategorySummarySource source;
    private final CatalogSecurity security;

    public CategorySummaryService(
            CacheManager manager,
            CategorySingleFlight flight,
            CategorySummarySource source,
            CatalogSecurity security) {
        this.manager = manager;
        this.flight = flight;
        this.source = source;
        this.security = security;
    }

    public CategorySummary get(
            String authenticatedTenant, String categoryId) {

        security.requireCatalogRead(authenticatedTenant);

        String key = CategoryCacheKeys.summary(
                authenticatedTenant, categoryId);

        Cache cache = manager.getCache(NAME);
        if (cache == null) {
            throw new IllegalStateException(
                    "Cache is not configured");
        }

        CategorySummary cached =
                cache.get(key, CategorySummary.class);
        if (cached != null) {
            return cached;
        }

        return flight.load(key, () -> {
            // Double-check: did an earlier leader put
            // after this request's outer GET?
            CategorySummary again =
                    cache.get(key, CategorySummary.class);
            if (again != null) {
                return again;
            }

            CategorySummary loaded = source.compute(
                    authenticatedTenant, categoryId);

            cache.put(key, loaded);
            return loaded;
        });
    }
}
```

Supporting interfaces:

```java
package com.example.catalog;

public interface CategorySummarySource {
    CategorySummary compute(String tenantId, String categoryId);
}

public interface CatalogSecurity {
    // Caller must supply the authenticated tenant from security context.
    void requireCatalogRead(String authenticatedTenantId);
}
```

*In real code, place each public type in its own `.java` file and provide concrete implementations. `CategorySummarySource` can use `CouchbaseTemplate`/repository/SQL++ projections. Always call this method behind a proper authentication boundary.*

**Policy warning:** This implements **manual cache-aside**. Do not also put `@Cacheable` onto `CategorySummaryService.get`, which would double-get/put. Programmatic cache access also **skips the annotation interceptor's `CacheErrorHandler`**; wrap calls in an explicit policy adapter if fail-open on cache GET/PUT errors is needed.

### 9.4. What Does the Double-Check Solve?

Multiple requests may miss at the outer `cache.get`, yet an earlier leader finishes `cache.put` before a latecomer enters the flight. Rechecking inside the flight prevents pointless source reloads. It does not create a distributed lock, stop invalidation races, or ensure cross-pod exactly-once execution.

### 9.5. Return Result or Error When `cache.put` Fails?

Above, if `cache.put` throws, the leader completes exceptionally and followers receive the failure—**fail-closed on cache put**. For recomputable read models, a service may intentionally fail open: log metrics and return the valid source value, accepting that the next request will miss again.

Never catch all exceptions (including source timeouts or authorization errors) to return default DTOs or 404s. `cache.get`, `cache.put`, `cache.evict`, and `source.compute` each need distinct error policies.

## 10. Limiting Total Concurrent Loaders vs. Single-Flight

Single-flight coalesces requests sharing **the same key**. If 5,000 distinct keys miss simultaneously, per-key single-flight still allows 5,000 concurrent source calls. You need an independent **bulkhead / concurrency limit**.

### 10.1. Semaphore for Blocking Source Loads

Component capping concurrent source computations at 16 within the JVM:

```java
package com.example.catalog.cache;

import java.util.concurrent.Callable;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.RejectedExecutionException;

import org.springframework.stereotype.Component;

@Component
public final class SourceLoadBulkhead {

    private final Semaphore permits = new Semaphore(16);

    public <T> T execute(Callable<T> task) {
        boolean acquired;
        try {
            acquired = permits.tryAcquire(
                    150, TimeUnit.MILLISECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                    "Interrupted while awaiting source capacity", e);
        }

        if (!acquired) {
            throw new RejectedExecutionException(
                    "Source load capacity exhausted");
        }

        try {
            return task.call();
        } catch (Exception e) {
            throw new IllegalStateException(
                    "Source computation failed", e);
        } finally {
            permits.release();
        }
    }
}
```

Use the bulkhead **inside the leader loader**:

```java
return flight.load(key, () -> {
    CategorySummary value = cache.get(key, CategorySummary.class);
    if (value != null) {
        return value;
    }

    CategorySummary loaded = bulkhead.execute(
            () -> source.compute(tenant, categoryId));

    cache.put(key, loaded);
    return loaded;
});
```

*This snippet assumes `flight`, `cache`, `bulkhead`, `source`, `tenant`, and `categoryId` are fields/variables in the service.*

### 10.2. Bulkheads Do Not Make Rejected Requests Succeed Automatically

When the semaphore runs out of permits, define an explicit rejection policy:

- Return 429/503 with retry guidance when appropriate.
- Serve **bounded stale** data if the read model allows and an adapter supports it.
- Enqueue into a strictly bounded queue with a total timeout if SLA allows.
- Never create unbounded queues; that merely trades stampedes for memory exhaustion and tail latency collapse.
- Never allow tight immediate retries: apply exponential backoff, jitter, and retry budgets.

16 permits and a 150ms wait are **illustrative values**. Size them from Query Service capacity, source latency, and SLOs rather than arbitrary CPU core multipliers.

### 10.3. Control Both Concurrency and Rate

A semaphore caps **in-flight** calls, not start rates per second. If 16 calls run continuously under saturation, add rate limiters, admission control, and circuit breakers when dependencies degrade.

**Prefer bounded graceful degradation** over letting every request queue until HTTP timeouts trigger synchronized client retry storms.

## 11. Distributed Leases with Couchbase KV: An Advanced Option

When multiple pods run and you genuinely need to drive cluster-wide loads toward one per key, you can build a **distributed lease**. This is custom coordination, **not provided out of the box by `@Cacheable(sync=true)`**.

One Couchbase KV pattern:

1. Each hot cache key maps to a dedicated **lock document ID** in collection `appdata.cache_locks.leases`.
2. A pod attempting to lead executes an **insert-only** lock document with a short TTL.
3. Only one insert succeeds when absent; contenders receiving `DocumentExistsException` do not lead.
4. The leader **re-checks the cache** after acquiring the lock; if a prior leader just completed `put`, skip loading.
5. If still missing, the leader loads the source and puts the cache entry.
6. The leader removes the lock using the **CAS from its insert result** so it never deletes another leader's new lock after lease expiry.
7. Contenders poll the cache with jittered backoff and a hard deadline—never busy-loop—and apply fallback/failure policies at the deadline.
8. If a leader crashes, lease TTL lets contenders take over.

### 11.1. Java SDK Snippet Illustrating Leader Claim

```java
import java.time.Duration;

import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.MutationResult;

import static com.couchbase.client.java.kv.InsertOptions.insertOptions;
import static com.couchbase.client.java.kv.RemoveOptions.removeOptions;

// lockCollection: SDK handle to the dedicated lock collection.
// lockId: canonicalized/hashed ID per key containing no secrets.
MutationResult lease = lockCollection.insert(
        lockId,
        JsonObject.create().put("holder", instanceId),
        insertOptions().expiry(Duration.ofSeconds(5)));

try {
    // Runs only on the pod that inserted the lock.
    // Double-check cache after acquiring lease.
    // If still missing, load source and cache.put.
} finally {
    try {
        lockCollection.remove(
                lockId,
                removeOptions().cas(lease.cas()));
    } catch (RuntimeException releaseError) {
        // Lock TTL may have expired / another owner holds a new lock.
        // Log metric; NEVER remove unconditionally.
    }
}
```

*This covers the **leader-only branch** after insert succeeds, not a complete distributed-locking library. You must also handle `DocumentExistsException` on contenders, timeouts, network partitions, lease renewal, cleanup, and CAS mismatches with unit/integration tests.*

**Never release with `collection.remove(lockId)` without CAS**: if your lease expired and a contender inserted a new lock under the same ID, an unconditional remove deletes the new leader's lock, allowing two simultaneous leaders. CAS-checked removal prevents this bug.

### 11.2. Lease TTL Must Cover Loads, Yet Is Never Absolute

Suppose lease TTL is 5 seconds while a source query stalls for 10 seconds:

```text
T0: A inserts lock, 5s TTL, starts loading
T5: Lock A expires
T6: B inserts new lock, becomes leader
T8: B loads and PUTs cache
T10: A finishes loading and PUTs stale cache
```

Two leaders overlap, causing out-of-order puts or stale overwrites. **TTL locks do not guarantee exactly-once execution.** When strict correctness matters, add fencing tokens/version checks on writes or treat caches as soft state and read the source as authority.

### 11.3. Lock CAS Differs from Source Document CAS

- CAS on the **lock document** ensures release only removes your own lease.
- CAS on **source `ProductDocument`** guards optimistic locking on business writes.
- CAS on a **cache entry** can guard conditional cache writes if an adapter is explicitly built for it.
- These three CAS values do not link into a single transaction.

Never treat CAS values as a **globally monotonic version clock** to compare older vs. newer leaders. True fencing tokens require meaningful monotonic ordering enforced by the target resource—typically a dedicated counter/sequence with explicit contracts.

### 11.4. Distributed Locks Carry Their Own Cost and Failure Modes

Every miss adds multiple KV operations (insert lock, re-check cache, release lock, contender polls). When the source is already a fast `repository.findById` and the cache also lives in Couchbase, distributed locking can cost **more** than tolerating a few duplicate loads. Reserve distributed leases for expensive SQL++ aggregations or rate-limited external dependencies after benchmarking.

Locks stored in the same Couchbase cluster also fail right when that cluster degrades—precisely during emergencies. Always design fallbacks and bounded retries, and never treat cache locks as security or transactional guarantees.

### 11.5. Never Use `@Cacheable` on Side-Effecting Commands

A per-key distributed lease is **solely a recomputation optimization**. It never replaces idempotency keys, transactional outboxes, CAS, or business transactions. Never rely on it to guarantee a payment is charged only once.

## 12. TTL, Jitter, and Prewarming to Smooth Miss Spikes

### 12.1. Fixed TTLs Cause Periodic Hot-Key Expirations

When every cache entry shares a 5-minute TTL and thousands populate together at deploy time, they expire together roughly 5 minutes later. Increasing the fixed TTL only shifts the spike later while increasing staleness.

### 12.2. Per-Entry Jitter — Only When Supported by an Adapter

One strategy varies each entry's TTL slightly within an allowed band:

```text
Target TTL: 300 seconds
Jitter:       ±15%
Effective TTL: 255–345 seconds
```

This spreads expirations across **distinct** keys. However, for **one single hot key**, there is only one entry, so jitter **never prevents concurrent misses on that same key**.

**Important:** Spring Data Couchbase `CouchbaseCacheConfiguration.entryExpiry(Duration)` sets TTL **per cache name**, not with automatic per-entry jitter. True jitter requires an adapter/writer supporting dynamic per-entry expiration and live tests—never claim setting `entryExpiry(Duration.ofMinutes(5))` adds jitter.

Jitter must stay within the data's staleness SLA. Never stretch TTL excessively just to make hit-ratio charts look good.

### 12.3. Controlled Prewarming

Ahead of major sales or a v2 cache rollout, prewarm **measured hot keys** (e.g., top 100 tenant/category keys):

- Cap prewarm concurrency and QPS so prewarming itself does not cause a stampede.
- Use the exact cache name, key format, and DTO schema as live readers.
- Never prewarm sensitive/personal data without proper authorization boundaries.
- In multi-pod deployments, run prewarming from a single coordinator/job rather than every pod warming identical keys.
- Stagger expirations so prewarmed keys do not expire in one synchronized wave later.
- Emit metrics for succeeded/failed warms and source load generated.

Prewarming addresses predictable cold starts; sudden evictions from source updates can still trigger misses.

## 13. Stale-While-Revalidate (SWR): Serving Bounded Stale Data

Instead of making **every reader block for refresh** when an entry passes its "fresh window", you can serve the slightly stale cached copy during a short "stale window" while triggering exactly one background refresh for that key.

Example:

```text
freshUntil  = T+45s
staleUntil  = T+75s
physical TTL in Couchbase >= 75s

Request T+50s:
  -> Stale entry exists within the stale window.
  -> Return stale copy (if business rules permit).
  -> Trigger async refresh with single-flight/bulkhead.

Request T+80s:
  -> Stale copy exceeded hard limit; do not serve.
  -> Force source refresh or fail per policy.
```

**This is not automatic with `entryExpiry(Duration)`.** Couchbase Server hides expired documents from clients; serving a **stale value** requires a custom envelope carrying `freshUntil`/`staleUntil` with a **physical TTL longer than the fresh window**. Plain `@Cacheable` neither understands such envelopes nor triggers background refreshes.

### 13.1. Example Envelope

```java
package com.example.catalog.cache;

import java.time.Instant;

import com.example.catalog.CategorySummary;

public record TimedSummary(
        CategorySummary value,
        Instant freshUntil,
        Instant staleUntil,
        String schemaVersion) {

    public boolean fresh(Instant now) {
        return now.isBefore(freshUntil);
    }

    public boolean serveStale(Instant now) {
        return !now.isBefore(freshUntil)
                && now.isBefore(staleUntil);
    }
}
```

Adapter responsibilities:

1. Read the envelope from cache.
2. If `fresh`: return immediately.
3. If `serveStale`: only when business rules allow, return the stale value and schedule **one bounded refresh**.
4. Past `staleUntil` or absent: refresh synchronously with deadlines and bulkheads.
5. On refresh success: store a new envelope with matching physical expiry.
6. On refresh failure: emit metrics; serve stale only while inside the hard limit.
7. On critical source mutations: invalidate/ban stale serving so outdated prices are not returned.

### 13.2. When Must Stale Data NEVER Be Served?

- Final checkout prices, credit limits, payment statuses.
- Access permissions or sensitive publish/unpublish states.
- Documents deleted under legal or security mandates.
- Results requiring strict read-after-write SLAs.
- Data driving irreversible actions.

SWR trades **defined staleness** for **availability and tail latency**. It is never a universal default for every read model.

### 13.3. Stale-If-Error

If the source fails transiently, an adapter can serve stale values up to `staleUntil`, emitting `stale_served_total` and obeying security checks. Never present stale values after source errors as guaranteed-fresh, and never extend `staleUntil` endlessly across consecutive refresh failures.

## 14. Cache Misses and Invalidation Can Race Even with Single-Flight

In-JVM single-flight shares one loader among concurrent readers. Yet when a writer updates the source mid-flight:

```mermaid
sequenceDiagram
    participant A as Leader reader
    participant F as Follower
    participant S as Couchbase source
    participant W as Writer
    participant K as Cache
    A->>K: miss
    F->>K: miss
    F->>A: join flight
    A->>S: read old summary
    S-->>A: value V1
    W->>S: commit V2
    W->>K: evict(key)
    A->>K: put V1 after eviction
    A-->>F: return V1
    Note over K: Stale V1 can persist until TTL
```

This is **stale repopulation**. Good single-flight ensures only 1 old loader runs instead of 100, yet still cannot make an in-flight read become the newest post-commit snapshot.

### 14.1. Options When Correctness Is Paramount

| Mechanism | Helps | Does Not Solve Automatically |
| --- | --- | --- |
| Local single-flight | Reduces source loads in one JVM | Cross-pod loaders, mutation races |
| Distributed lease | Reduces cross-pod loads while lease holds | Exactly-once, source transactions |
| Short TTL | Caps stale lifetime | Staleness inside TTL window |
| Post-commit eviction | Stops misses from loading pre-commit values after eviction | Earlier in-flight readers |
| Outbox event | Retries invalidations after crashes | Event lag and in-flight puts |
| Source revision fencing | Rejects stale snapshot puts via domain version | Requires designed & tested protocol |
| Cache bypass | Readers always check source | Higher source cost; best for strict decisions |

### 14.2. Source CAS vs. Cache Entry CAS

`@Version`/CAS on `ProductDocument` helps writers detect conflicting edits. It does not prevent an older cache loader from putting a DTO after eviction. Implementing conditional cache puts requires using the **cache entry's** CAS or a domain-defined version fence—never assume source CAS orders cache writes.

### 14.3. `@Cacheable(sync=true)` Does Not Make Loaders Transactional

A `@Cacheable(sync=true)` method running SQL++ may execute inside or outside a transaction depending on caller, advice, and configuration. Synchronized caching never grants snapshot or transaction isolation automatically. Financial and write decisions need dedicated consistency contracts.

## 15. Failed Cache Misses: Retry Storms and Negative Caching

### 15.1. When the Leader Fails, Followers Can Retry Together

If a single-flight leader times out, every awaiting follower receives the exception. If all clients retry the key immediately, a new flight spawns, fails, and triggers a **retry storm**.

Mitigate with:

- End-to-end request timeouts and retry budgets.
- Exponential backoff with jitter so clients never retry in lockstep.
- Circuit breakers when Query Service / sources degrade.
- Bulkheads bounding source concurrency.
- Bounded queues/wait deadlines for followers.
- Metrics for failure rates and wait times, not merely miss ratios.
- Never caching infrastructure errors as "not found" DTOs.

### 15.2. Negative Caching Is Not a Cache for Timeouts

When the source confirms a document ID genuinely does not exist, caching a `NOT_FOUND` marker for 3–10 seconds per SLA can absorb repeated misses. However:

- Negative keys must include the authenticated tenant.
- Evict the marker when the document is created or published.
- Never cache 403/401, Query Service timeouts, KV timeouts, or decode errors as `NOT_FOUND`.
- With SQL++ eventual scan consistency, temporarily empty results from index lag **must not** populate long negative caches.
- Random SKU probes can explode key counts; enforce rate limits and key-cardinality budgets.

### 15.3. When Zero / Empty Is a Valid Result

A category can legitimately contain 0 products. `CategorySummary(categoryId, 0, 0)` is a **valid value**, distinct from `null` or an exception. Caching empty summaries prevents repeated SQL++ hits while requiring eviction/update once products appear.

Never combine `@Cacheable(unless="#result == null")` with `sync=true`: Spring explicitly forbids combining them. When methods may return absent results under sync caching, use typed wrappers or provider-level null policies.

## 16. Reactive and Async: Never Block Event Loops Waiting on Single-Flight

With `ReactiveCouchbaseOperations`, reactive repositories, or WebFlux, never block on `CompletableFuture.get()` like traditional blocking Java code.

### 16.1. `@Cacheable` with `Mono`/`Flux` Depends on Spring and Provider Versions

Modern Spring Framework supports `@Cacheable` on `CompletableFuture`, `Mono`, and `Flux` under specific conditions. For `Mono`, emitted values can be cached; for `Flux`, Spring may materialize all elements into a `List` before caching.

**Illustrative annotation example**, valid only if your provider supports the required async contract:

```java
@Cacheable(
    cacheNames = "catalog.category-summary.v1",
    key = "#p0 + '::' + #p1",
    sync = true)
public reactor.core.publisher.Mono<CategorySummary> getReactive(
        String tenantId, String categoryId) {

    return reactiveSource.compute(tenantId, categoryId);
}
```

`reactiveSource` is an injected reactive service. This snippet **does not prove** every Spring Data version's `CouchbaseCacheManager` supports synchronized `CompletableFuture` retrieval—verify against your exact dependencies.

**Critical caveat in Spring docs:** With `@Cacheable(sync=true)` on reactive methods, caching can subscribe to the publisher internally to coordinate computation; **individual callers' Reactor Context does not propagate normally** into computation. Methods relying on security or transaction context inside Reactor Context can break severely. Authenticate tenants, permissions, and all output-affecting inputs **before caching** and encode them in keys—never share caller A's publisher with caller B solely because they share an SKU.

### 16.2. Never Cache Unbounded Streams Directly

An infinite or huge `Flux` cannot safely be collected into a list and cached without causing memory growth, latency spikes, and backpressure stalls. Materialize bounded read models (capped pages/slices) before caching with explicit TTLs and schemas.

### 16.3. Non-Blocking Reactive Single-Flight

A local reactive single-flight pattern can retain an in-flight `Mono<T>` per key and share subscriptions:

```java
package com.example.catalog.cache;

import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Supplier;

import com.example.catalog.CategorySummary;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;

@Component
public final class ReactiveCategoryFlights {

    private final ConcurrentHashMap<String, Mono<CategorySummary>>
            inFlight = new ConcurrentHashMap<>();

    public Mono<CategorySummary> load(
            String key,
            Supplier<Mono<CategorySummary>> supplier) {

        return inFlight.computeIfAbsent(key, k ->
                Mono.defer(supplier)
                    .doFinally(signal -> inFlight.remove(k))
                    .cache());
    }
}
```

**How it works:** Inside **one JVM**, concurrent subscribers share the leader's publisher. `Mono.defer(supplier)` delays execution until subscription; `Mono.cache()` shares the result or error across subscribers in that flight. Upon completion, `doFinally` removes the map entry so future misses can initiate fresh flights.

**Caveats requiring tests:**

- Place **cache re-checks and reactive cache PUTs** inside the supplier **before the `Mono` completes**, or followers observe values while the cache remains empty.
- `Mono.cache()` can keep running upstream even after downstream subscribers cancel, wasting queries if HTTP requests abort. Add explicit timeout and cancellation policies.
- Never share a source `Mono` reading caller A's security context with caller B if outputs or permissions differ. Authorize before lookup and capture authenticated tenant/visibility in keys and suppliers.
- Cap `inFlight` key counts, apply timeouts, and emit metrics. `computeIfAbsent` here **is not** a distributed lock.
- `cache()` also memoizes errors for **that `Mono` instance**; once removed from the map, the next call starts a new flight. Test lifecycle behavior to prevent error storms.
- Never call `block()` or `Thread.sleep` on Reactor event loops; use reactive SDK calls with bounded concurrency and backpressure.

This is a **coordination sketch**, not a full reactive Spring Cache adapter. Depending on business SLAs, layer `timeout`, categorized `onErrorResume`, and tested async cache APIs.

## 17. L1/L2 Caching and Multi-Instance Implications

Another architecture uses two tiers:

```text
Request
  |
  v
L1 local cache (per pod, e.g., Caffeine)
  |
  +-- hit -> return DTO
  |
  +-- miss -> L2 shared cache (Couchbase)
                 |
                 +-- hit -> warm L1 / return DTO
                 |
                 +-- miss -> source recompute -> put L2/L1
```

**Benefits:** L1 avoids KV round trips to the shared cache, cutting latency and network traffic on hot keys. Per-pod single-flight at L1 coalesces intra-pod misses.

**Risks:** When a writer evicts L2, other pods' L1 caches **do not automatically clear**. Long L1 TTLs keep serving stale DTOs regardless of proper L2 invalidation. Mitigate via invalidation pub/sub fanout, much shorter L1 TTLs, or revision checks.

### 17.1. Never Mistake L1/L2 for Stampede-Proof

When both L1 and L2 start cold, multiple pods still hit the source simultaneously. Synchronized L1 expirations across pods trigger L2 GET bursts; synchronized L2 expirations hit the source. Test both tiers together as a coupled system.

### 17.2. Distinguishing Local Locks, Distributed Leases, and Distributed Caches

| Component | Scope | Do Not Assume |
| --- | --- | --- |
| `synchronized` / local monitor | One object/JVM | Pods share monitors |
| `ConcurrentHashMap<key, Future>` | One JVM | Other JVMs share the future |
| Caffeine local cache | One JVM | Auto-invalidation across pods |
| Couchbase shared cache | Multiple JVMs via KV backend | Built-in single-flight |
| `@Cacheable(sync=true)` | Depends on cache provider | Cluster-wide locking by default |
| Couchbase KV lock/lease | Cluster-wide if protocol sound | Exactly-once or transactional guarantees |
| Service-side request coalescing | Depends on proxy/gateway | Tenant/security isolation without explicit keys |

## 18. Concurrency Test Suite and Effectiveness Evaluation

### 18.1. Scenario 1 — Single JVM, Same Hot Key

Using `SlowCategorySummaryReader` from Section 8, a real `CacheManager`, and a dedicated test key isolated from production.

Example JUnit 5 integration test:

```java
package com.example.catalog;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;

@SpringBootTest
class CacheStampedeIntegrationTest {

    @Autowired
    SlowCategorySummaryReader reader;

    @Autowired
    CacheManager cacheManager;

    @Test
    void concurrentMissCountsSourceLoads() throws Exception {

        Cache cache = cacheManager.getCache(
                "catalog.category-summary.v1");
        assertThat(cache).isNotNull();

        String tenant = "test-tenant";
        String category = "hot-category";
        String key = tenant + "::" + category;

        cache.evict(key);
        reader.resetCounter();

        int concurrency = 24;
        var pool = Executors.newFixedThreadPool(concurrency);
        var ready = new CountDownLatch(concurrency);
        var start = new CountDownLatch(1);
        List<Future<CategorySummary>> futures = new ArrayList<>();

        try {
            for (int i = 0; i < concurrency; i++) {
                futures.add(pool.submit(() -> {
                    ready.countDown();
                    start.await();
                    return reader.get(tenant, category);
                }));
            }

            assertTrue(ready.await(5, TimeUnit.SECONDS));
            start.countDown();

            for (Future<CategorySummary> future : futures) {
                assertThat(future.get(10, TimeUnit.SECONDS))
                        .isEqualTo(new CategorySummary(
                                category, 10, 1599000));
            }

            // Acceptance criterion if the provider
            // genuinely supports synchronized loading within a JVM.
            assertThat(reader.loadCount()).isEqualTo(1);

        } finally {
            start.countDown();
            pool.shutdownNow();
            cache.evict(key);
        }
    }
}
```

**Important:** `loadCount() == 1` is an **acceptance criterion to verify**, not a guaranteed contract of the Couchbase provider. The test can fail precisely because `sync=true` is only a hint. When that happens, record actual load counts and upgrade your design rather than relaxing the assertion.

Thread scheduling still introduces variability; for deterministic tests, add barriers in the loader and coordinator ensuring all threads enter the miss window before the leader completes PUT. `Thread.sleep(300)` in the demo simulates load only; never sleep in production.

### 18.2. Scenario 2 — Many Keys in Parallel

Run 24 concurrent requests for **24 distinct categories**. Expectations:

- Requests for different categories are not globally serialized.
- Per-key in-flight loads stay bounded while total concurrency stays within the bulkhead.
- Slow source queries never deadlock unrelated keys.
- Keys include full tenant/category identity so DTOs never leak across categories.

### 18.3. Scenario 3 — Two to Eight Pods Sharing One Couchbase Cache

Launch N Spring Boot processes targeting the same bucket/scope/collection and cache name. Synchronize requests for an uncached hot key:

1. Evict the test key beforehand.
2. Send 20 concurrent requests to each pod using a load generator.
3. Record source computation counts in centralized metrics tagged by pod.
4. Compare `sync=false`, `sync=true`, local single-flight, and distributed leases (if used).
5. Verify resulting cache values/TTLs, eviction error counts, and p95/p99 latencies.
6. Repeat while killing a pod mid-load or letting a lease expire.

**Never** inspect a single pod's `AtomicInteger` and assume cluster-wide load count was 1. Aggregate centralized source metrics across all pods.

### 18.4. Scenario 4 — Leader Fails While Followers Wait

Simulate a source read timeout after followers enter the flight:

- Every follower has a finite deadline; no thread hangs forever.
- In-flight map entries or leases clean up or expire safely.
- Subsequent requests retry with backoff without sparking a retry storm.
- Exceptions are never cached as positive DTOs or `NOT_FOUND`.
- Blocking threads preserve `InterruptedException` status.
- Cache provider errors never silently convert into source not-found.

### 18.5. Scenario 5 — Eviction Happens Before Loader Finishes PUT

Coordinate with latches/barriers:

```text
A: miss, reads source version V1, pauses before PUT
B: commits source V2, evicts exact cache key
A: resumes, PUTs V1
C: cache hit V1 -> stale
```

This demonstrates the limits of both single-flight and post-commit eviction, not a defect in `@CacheEvict`. When staleness is unacceptable, add version fencing, read source at decision points, or bypass caching on that path.

### 18.6. Scenario 6 — TTL Expiry and Cache Avalanche

Run two passes:

- Populate 100 keys in one burst with a 45-second TTL; observe miss rates and source QPS when TTL expires.
- Apply staggered prewarming or adapter-driven dynamic TTL jitter; compare peak QPS, p95/p99, CPU, and staleness windows.

**Never** claim TTL jitter on paper only; verify actual Couchbase physical expirations including bucket/collection `maxExpiry`.

### 18.7. Scenario 7 — Cache Outage and Fail-Open

Simulate Couchbase cache GET timeouts while source SQL++ remains healthy (using fault injection that isolates cache failures when both share a cluster):

- Under fail-open, bound source load concurrency strictly.
- Keep GET errors separated from normal misses in metrics.
- If the source also degrades, bulkheads and circuit breakers protect it.
- Never fire thousands of unjittered retries.

### 18.8. Test Outcome Matrix

| Context | Expected Metric | Verification Insight |
| --- | --- | --- |
| `sync=false`, 1 pod | Load count can exceed 1 | Default Spring Cache lacks single-flight |
| `sync=true`, 1 pod | Measure live count; drops if provider supports | Hint is not a guarantee |
| Local single-flight, 1 pod | 1 loader per overlapping key flight | In-JVM coordinator works |
| Local single-flight, 8 pods | Up to 1 loader per pod | Local is not distributed |
| Distributed lease, 8 pods | Cuts cross-pod loads | Still test TTL/lock failures |
| Multi-key burst | Total source concurrency capped | Bulkhead complements per-key sync |
| Leader failure | No deadlocks; bounded retries | Clean error hygiene |
| Mutation during load window | Stale repopulation still possible | Consistency is separate from stampedes |
| Cache outage | Source protected from overload | Fail-open requires bulkheads/rate limits |

## 19. Observability and Hot-Key Spike Runbook

Group metrics by cache name/schema version and operation—never expose raw tenant, SKU, or physical keys as labels.

| Metric / Signal | Why Needed |
| --- | --- |
| `cache_request_total{cache_name,outcome}` | Hit/miss/error; keep provider errors distinct |
| `cache_miss_rate` | Spot spikes after expiry, evictions, deploys |
| `source_load_started_total` | Count real recomputations |
| `source_load_inflight` | Track active source calls per JVM/cluster |
| `singleflight_leader_total` | How many requests led flights |
| `singleflight_follower_total` | How many requests coalesced |
| `singleflight_wait_seconds` | Follower wait duration p95/p99 |
| `singleflight_timeout_total` | Waits exceeding follower deadline |
| `bulkhead_rejected_total` | Source capacity rejections |
| `lease_acquire_success_total` / conflict | Distributed coordination efficiency |
| `lease_expired_while_loading_total` | Detects insufficient lock TTLs |
| `cache_put_error_total` / `cache_evict_error_total` | Successful loads that failed caching/evicting |
| `source_query_duration_seconds` | Actual SQL++/KV load cost |
| `sdk_request_queue_depth` or pending ops | Pinpoint SDK/cluster bottlenecks |
| `stale_served_total` and stale age | Monitor SWR / stale-if-error |
| `negative_cache_hit_total` | Verify load shed on repeated 404s |
| `outbox_oldest_pending_age_seconds` | Track post-commit invalidation backlog |
| API p95/p99 latency and source QPS | Balance performance vs. correctness |

These metric names are **suggestions**, not automatically emitted by Spring Data Couchbase. Instrument loaders, flights, and leases via Micrometer/tracing, and use Couchbase telemetry for Query Service and KV metrics.

### 19.1. Identifying Stampedes by Event Shape

Typical signature:

```text
T0: hot key expires
T0+0.1s: cache miss count spike
T0+0.2s: source load inflight rises sharply
T0+0.4s: SQL++ p99 rises, retries/errors appear
T0+1.0s: first cache PUT succeeds
T0+1.2s: miss count drops, source load returns toward baseline
```

When you observe this pattern, do not blindly raise cache TTLs. Verify whether traffic hit one key or many keys, and rule out provider errors, synchronized expirations, or cache prefix mismatches.

### 19.2. Runbook for Cache Miss Spikes

1. Confirm affected cache names/keyspaces and key counts; distinguish **one hot key** from **many cold keys**.
2. Check recent rollouts, eviction storms, cache clears, TTL edits, collection `maxExpiry`, and outages.
3. Compare cache misses against source load counts: if one key spawns many loads, evaluate `sync=true`/single-flight.
4. Inspect Query Service CPU, index scans, SDK pending operations, and source latency.
5. If the source is saturating, tighten concurrency/admission limits and throttle retries—never spawn unbounded background jobs.
6. If the cache provider is erroring, distinguish fail-open from normal misses and bound fallback traffic.
7. For a single hot key, apply local coalescing first; add distributed leases only when cluster-wide measurements justify them.
8. When many keys expire together, stagger prewarming or apply per-entry jitter via a capable adapter.
9. If serving stale responses, verify hard bounds, security policies, and freshness SLAs.
10. Post-incident, add automated tests for hot-key expiry, leader timeouts, multi-pod races, and mutations.

### 19.3. Never Use Distributed Locks to Mask Broken Cache Keys

If `tenant A` and `tenant B` sharing an SKU map to one key, distributed locks will synchronize cleanly—just to serve **the wrong tenant's value** to everyone. Authorization, tenant isolation, canonical key encoding, and read-model schemas remain prerequisites.

### 19.4. Do Not Over-Engineer Caches Beyond Operability

Combining L1, L2, distributed leases, SWR, prewarming, bulkheads, outboxes, and retries introduces many interacting state machines. Add complexity only after measuring bottlenecks and writing failure tests. When the source is already a fast KV lookup, adding Couchbase caching plus distributed KV locks can perform worse than reading the source directly.

## 20. Implementation Checklist and Hands-On Lab

### 20.1. Production Checklist

- [ ] Identify hot keys and measure source recomputation latency/CPU cost.
- [ ] Separate cache misses, provider errors, expired entries, cached nulls, and negative markers.
- [ ] Keys isolate tenant, category, locale/visibility as needed; auth runs **before cache hits**.
- [ ] Cached values are recomputable read models; loaders contain zero non-idempotent side effects.
- [ ] Verified active `CacheManager` is Couchbase-backed with proper TTL, prefix, and collection.
- [ ] `@Cacheable(sync=true)` targets one cache only without `unless` or incompatible operations.
- [ ] Measured actual per-key loader counts in one JVM and across pods rather than assuming from annotations.
- [ ] Local single-flight (if used) cleans up flights on errors/cancellations and enforces follower deadlines.
- [ ] Source loaders have timeouts; callers never block indefinitely.
- [ ] Global bulkheads/rate limits protect against multi-key bursts and cache outages.
- [ ] Distributed leases (if used) enforce TTLs, CAS-based releases, contender wait limits, crash tests, and fencing reviews.
- [ ] Distributed leases are never treated as transactions, authorization, or exactly-once guarantees.
- [ ] Per-entry TTL/jitter is genuinely implemented at the entry level if claimed—never assumed from static `entryExpiry`.
- [ ] Prewarming caps QPS/concurrency so it does not trigger its own cold-load storm.
- [ ] SWR (if used) defines fresh/stale windows, physical expirations, error policies, and business sign-off.
- [ ] Evictions after source mutations target exact keys while accounting for possible stale repopulation.
- [ ] Negative caching never masks 403/timeouts/index lag as `NOT_FOUND`.
- [ ] Reactive implementations never block event loops and handle Reactor Context/security safely.
- [ ] L1/L2 eviction is coordinated rather than assuming L2 evictions clear pod-local L1 caches.
- [ ] Metrics track leaders, followers, wait times, source QPS, inflight loads, retries, errors, and p95/p99.
- [ ] Tests cover multi-pod runs, rollbacks, expiry bursts, and fault injection.

### 20.2. Hands-On Lab

Use a Couchbase test cluster only with bucket `appdata`, scopes `catalog` and `cache`, and dedicated source/cache/lease collections. Never run locking tests, clears, or fault injection in production.

1. **Reproduce stampede:** Have 50 threads call an uncached key with `sync=false`; count source loads.
2. **Enable synchronized cache:** Switch to `sync=true`; re-measure load counts and document provider version and observed guarantees.
3. **Annotation limits:** Deliberately pair `sync=true` with `unless` in an isolated test; observe the error and fix the policy.
4. **Multiple keys:** Miss 24 distinct categories concurrently and measure total in-flight executions.
5. **Local single-flight:** Implement `CategorySingleFlight` and prove concurrent same-key requests share one loader in a JVM.
6. **Double-check:** Arrange for an entry to be put right before a thread enters the flight; confirm the source does not reload.
7. **Follower timeout:** Make the leader slower than the follower deadline; verify followers fail cleanly without hanging.
8. **Leader error:** Throw an exception from the source; verify flight cleanup and retry budgets.
9. **Bulkhead:** Cap concurrent source calls at 16; send bursts across many unique keys and measure rejections/queuing.
10. **Tenant isolation:** Ensure two tenants sharing a category ID never share flights or cached values when results differ.
11. **Prefix/TTL:** Verify physical cache keyspaces and actual expirations in the Couchbase test cluster.
12. **Cross-pod:** Run 3–8 app instances against the same hot key and sum loader counts cluster-wide.
13. **Distributed lease:** Build an insert-only lease with TTL and CAS release in `cache_locks.leases`.
14. **Leader crash:** Kill a leader mid-load; verify contenders retry safely after lease TTL without busy-spinning.
15. **Lease expiry mid-load:** Let leader A exceed the lease TTL so B acquires after expiry; observe duplicate loads.
16. **CAS release:** Verify leader A cannot delete B's newer lock after A's lease expired.
17. **Jitter:** Using an adapter supporting dynamic expiry, compare peak QPS of 100 keys sharing a TTL vs. jittered TTLs.
18. **Prewarm:** Warm top keys via a concurrency-limited job and ensure it avoids creating a new avalanche later.
19. **SWR:** Build an envelope with `freshUntil`/`staleUntil` and verify stale responses serve only inside the hard window.
20. **Stale-if-error:** Force a source timeout and allow stale fallback only for approved read models, never checkout or auth.
21. **Negative caching:** Store short-TTL markers for absent SKUs, evict on create, and never cache 403/500.
22. **Mutation race:** Leader reads V1, writer commits V2 and evicts, leader puts V1; confirm stampede control does not prevent stale repopulation.
23. **Reactive:** Test `Mono`-based single-flight, error/cancellation handling, Reactor Context, and backpressure without `block()` on event loops.
24. **L1/L2:** Combine a local cache with Couchbase L2; evict L2 and prove L1 requires separate invalidation.
25. **Outage:** Fail cache GETs while the source remains up; measure fail-open concurrency and bulkhead behavior.
26. **SLO report:** Report hit ratio, source loads/miss, leaders/followers, p95/p99 latency, CPU, and error rates before vs. after.
27. **Design review:** For a single ultra-fast KV lookup, compare costs of local locks, distributed leases, and **not caching at all**.
28. **Runbook:** Write an operational runbook for multi-instance hot-key stampedes including rollback steps.

### Self-Check Questions

1. How does a cache stampede differ from a normal cache miss?
2. Why can a hot key with a 45-second TTL still trigger hundreds of duplicate source queries?
3. Why does rising source latency make stampedes self-amplify?
4. Which API backs `@Cacheable(sync=true)`, and what are its restrictions?
5. Why does `CouchbaseCache.get(key, Callable)` not prove distributed locking?
6. Why do cluster-wide loader counts matter more than a single pod's counter?
7. How does local single-flight use `putIfAbsent` and futures to share results?
8. Why is a cache double-check needed after entering a flight?
9. What cleanup must run when a leader fails or times out?
10. If 5,000 distinct keys miss at once, is per-key single-flight enough to protect the source?
11. How does a bulkhead differ from a rate limiter and a circuit breaker?
12. What do insert-only writes, TTLs, and CAS releases each protect in a distributed lease?
13. What goes wrong if a lease expires while the leader is still loading?
14. Why is a lock's CAS not a globally ordered fencing token?
15. Does TTL jitter help many distinct keys or one single hot key?
16. Does `entryExpiry(Duration)` support per-entry jitter out of the box?
17. How do SWR's two time windows and physical expiry relate?
18. Why must stale checkout prices or authorization state never be served?
19. Does single-flight solve stale repopulation after `@CacheEvict` on its own?
20. What risk does reactive `sync=true` carry regarding Reactor Context?
21. Does an L1 local cache automatically invalidate when L2 Couchbase is evicted?
22. What happens if a source timeout is negative-cached as `NOT_FOUND`?
23. When cache and source share a cluster, how can distributed locking worsen performance?
24. Which metrics prove a stampede mitigation is genuinely effective?

## Official References

- [Spring Framework — Declarative Annotation-based Caching and Synchronized Caching](https://docs.spring.io/spring-framework/reference/integration/cache/annotations.html).
- [Spring Framework — `Cacheable.sync` Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/cache/annotation/Cacheable.html).
- [Spring Framework — Cache API `get(key, Callable)`](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/cache/Cache.html).
- [Spring Data Couchbase — Caching](https://docs.spring.io/spring-data/couchbase/reference/couchbase/caching.html).
- [Spring Data Couchbase — `CouchbaseCache` Javadoc](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/cache/CouchbaseCache.html).
- [Spring Data Couchbase — `CouchbaseCacheConfiguration` Javadoc](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/cache/CouchbaseCacheConfiguration.html).
- [Spring Data Couchbase — `CouchbaseCacheManager` Builder](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/cache/CouchbaseCacheManager.CouchbaseCacheManagerBuilder.html).
- [Spring Boot — Caching and Couchbase Cache Manager](https://docs.spring.io/spring-boot/reference/io/caching.html).
- [Couchbase Java SDK — Key/Value operations, expiry, CAS](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html).
- [Couchbase Java SDK — `Collection.insert` and `Collection.remove`](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/Collection.html).
- [Couchbase Java SDK — SQL++ queries, consistency](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html).
- [Project Reactor — `Mono.cache` and reactive composition](https://projectreactor.io/docs/core/release/reference/).

> **Scope and version note:** `@Cacheable(sync=true)`, exact `CouchbaseCache.get(key, Callable)` synchronization behavior, async/reactive support, and cache write ordering depend on Spring Framework, Spring Data Couchbase, and SDK versions. Coordinator and lease code here is educational and **not a production-ready distributed locking library**; run multi-JVM integration tests, crash/retry tests, and security reviews before production. This lesson completes **STEP 4** authoring and does not replace **Content QA STEP 6** or load/consistency testing in a representative environment.
