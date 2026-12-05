# Observing Cache Hit Ratios and Testing for Stale Data

## Learning Objectives

After this lesson, you will be able to:

1. Define **cache hit**, **cache miss**, **cached null**, **bypass**, **provider error**, **source load**, and **stale hit**, distinguishing each across the layers of Spring Cache.
2. Compute **cache hit ratio** over a time window, understand the denominator, handle zero-traffic windows, and explain why a high hit ratio **does not guarantee correct data** or low latency.
3. Design Micrometer/Actuator metrics for lookups, puts/evictions, errors, source calls, latencies, stampedes, and freshness probes; distinguish application metrics from Couchbase SDK/Server metrics.
4. Configure Spring Cache with `CouchbaseCacheManager` and measure `@Cacheable` or manual cache-aside paths accurately without assuming Spring Boot auto-binds Couchbase hit/miss metrics.
5. Define a business **freshness contract**: source revision, commit timing, invalidation lag, acceptable staleness window, and when stale data must never be served.
6. Write deterministic tests for annotation hits/misses, TTL, `@CacheEvict`, source updates, document deletes/creates, transaction commits/rollbacks, and **stale repopulation** races.
7. Test multi-thread/multi-pod setups, cache outages, cold caches, schema migrations, negative caches, tenant isolation, and performance under load.
8. Build dashboards, alert thresholds, runbooks for **dropping hit ratios** or **rising stale results**, and production acceptance criteria.

**Module context:** `SPRING_DATA_COUCHBASE` teaches how to build a Couchbase access layer using document mapping, repositories, `CouchbaseTemplate`, and SQL++, covering bucket/scope/collection design, indexes, TTL, CAS, transactions, and reactive APIs to ensure performance, consistency, and operability. In the **Caching** chapter, read results are stored via Spring Cache on Couchbase. Because cached copies can outlive source document mutations, you must monitor **both performance and correctness**.

> **Key message:** A cache achieving a **99% hit ratio** can still return outdated product prices or cross-tenant data. Every performance metric must be paired with **freshness/consistency and security** measurements aligned with business requirements.

## 1. Understanding Exact Outcomes of a Cache Read

Suppose `ProductCardReader.read(tenantId, sku)` returns a product DTO:

```java
public record ProductCard(
        String sku,
        String title,
        long priceCents,
        String currency,
        long sourceRevision) {
}
```

Cache entries reside in `appdata.cache.entries`, and source documents in `appdata.catalog.products`.

| Outcome | What Happened | Source Queried? | What to Record |
| --- | --- | --- | --- |
| **HIT_VALUE** | Key exists and decodes into a valid DTO | Normally no | Lookup hit |
| **MISS** | No mapping / entry TTL expired | Yes, if caller needs result | Lookup miss |
| **HIT_NULL** | Cache holds a `null` entry if provider allows | Normally no | Hit-null; review negative caching policy |
| **BYPASS** | `@Cacheable(condition=false)` or caller intentionally skips cache | Yes, if business calls source | Bypass request; **never** count as cache miss |
| **CACHE_ERROR** | KV GET timeout, disconnect, decode/type mismatch | Depends on fail-open/closed | Dedicated error; never merge into misses |
| **SOURCE_ERROR** | Cache miss followed by repository/SQL++ timeout or auth failure | Attempted | Source error; no new DTO cached |
| **STALE_HIT** | Hit occurred, yet value diverges from source at verification time | Not on normal read path | Freshness violation in sample/probe |
| **NEGATIVE_HIT** | Valid `NOT_FOUND` marker cached separately | No | Negative hit; keep separate from `HIT_VALUE` |
| **PUT_ERROR / EVICT_ERROR** | Writing or deleting cached copy failed | Indeterminate | Alert because it impacts future misses/staleness |

**Crucial distinction:** `Cache.get(key)` returns a `null` wrapper on a **miss**. When the provider supports cached nulls, `Cache.get(key)` returns a non-null `ValueWrapper` whose `wrapper.get() == null` on a **hit-null**. `Cache.get(key, ProductCard.class) == null` cannot tell those two states apart.

### 1.1. Diagram of a Cache Lookup

```mermaid
flowchart TD
    A["Authenticated request"] --> B{"Caching allowed?"}
    B -- "No" --> C["BYPASS -> source"]
    B -- "Yes" --> D["Cache.get(key)"]
    D --> E{"Lookup outcome"}
    E -- "Value present" --> F["HIT -> DTO"]
    E -- "No entry" --> G["MISS"]
    E -- "Provider error" --> H["CACHE_ERROR + fallback policy"]
    E -- "Cached null" --> I["HIT_NULL / negative policy"]
    G --> J["Read source via repository / SQL++"]
    J --> K{"Source readable?"}
    K -- "Yes" --> L["PUT cache / return DTO"]
    K -- "Error" --> M["SOURCE_ERROR"]
    F --> N["Verify freshness via sampling/async probe"]
    N --> O["Fresh / Stale / Unknown"]
```

Never conflate "source load started" with "cache miss": under `@Cacheable(sync=true)` or single-flight, **multiple misses can coalesce onto one load**, making source calls lower than cache misses. Under a fail-open `CacheErrorHandler`, **source calls rise** even though the initial lookup was an error rather than a normal miss.

### 1.2. A Cache Hit Says Nothing About Authorization or Schema

A hit merely confirms an entry was returned along that path. It **does not** prove the DTO fits a newer schema version, the caller is authorized, or the value is fresh.

- Authorization must execute **before cache hits**, because `@Cacheable` skips the method body on hits.
- Cache keys must capture tenant, currency, locale, permission scope, and every output-affecting dimension.
- Value schemas can become incompatible during rolling deployments; decode errors are errors, not not-found.
- TTL only bounds copy retention per policy—never infer from TTL that the source stayed unchanged.

## 2. Hit Ratio Formula: Which Denominator Is Correct?

Let:

- \(H\) = number of **lookup hits** in the observation window.
- \(M\) = number of **lookup misses** in the same window.
- \(E\) = number of **lookup errors**.
- \(B\) = number of **bypasses**.

When measuring **valid lookup** efficiency, define:

\[
\text{Hit Ratio} = \frac{H}{H+M}\times 100\%
\]

\[
\text{Miss Ratio} = \frac{M}{H+M}\times 100\%
\]

When \(H+M=0\), **no meaningful hit ratio exists in that window**: display `N/A` or omit zero-denominator points—never report 100%.

Report **error rate** separately:

\[
\text{Cache Error Rate}
  = \frac{E}{H+M+E}\times 100\%
\]

This convention measures **cache lookup attempts**. If your system counts hit-nulls or negative hits inside \(H\), document it explicitly; if one logical request queries two caches (positive then negative), that generates **two lookup events**, not one user request.

### 2.1. Five-Minute Calculation Example

Suppose `catalog.product-card.v1` records over 5 minutes:

| Metric | Count |
| --- | ---: |
| HIT_VALUE | 8,100 |
| MISS | 1,500 |
| CACHE_ERROR | 200 |
| BYPASS | 200 |
| Total observed application requests | 10,000 |

With \(H = 8{,}100\) and \(M = 1{,}500\):

\[
\text{Hit Ratio}=\frac{8100}{8100+1500}=84.375\%
\]

\[
\text{Cache Error Rate}=\frac{200}{8100+1500+200}\approx2.04\%
\]

**Never** count the 200 bypasses as misses, because callers deliberately skipped cache lookup. Showing `(H)/(total requests) = 81%` represents the **served-from-cache fraction**, not lookup hit ratio. Both metrics can be useful as long as they carry distinct names and identical time windows.

### 2.2. Metrics Table to Prevent Misinterpretation

| Metric | Formula / Signal | Question Answered |
| --- | --- | --- |
| Lookup hit ratio | `H / (H + M)` | How often do valid cache lookups succeed? |
| Served-from-cache fraction | Requests served from cache / total eligible requests | What share of user requests avoided source reads? |
| Source loads per miss | Source computations / misses | Are stampedes or single-flight occurring? |
| Error rate | Cache errors / cache attempts | Is the cache provider healthy? |
| Stale-hit rate (sampled) | Sampled stale / sampled verifiable hits | Do cached hits diverge from source in samples? |
| Invalidation lag | Time from source commit to completed eviction | How wide is the post-update stale window? |
| Stale age | Estimated time a served value was outdated | Severity of freshness SLA violation |
| Hit latency p95/p99 | Latency of cache hits | Are hits genuinely fast? |
| Miss latency p95/p99 | Latency of miss + source load | User penalty on cold/expired entries |

### 2.3. High Hit Ratio Does Not Automatically Mean "Caching Is Beneficial"

A cache can hit 99% of the time yet still:

- Perform slower on Couchbase cache GETs than a simple direct source KV read on the same cluster.
- Spend excessive CPU and network bandwidth serializing/decoding huge payloads.
- Serve stale prices after source commits.
- Serve fast hits across tenants because keys omit tenant isolation.
- Mask an unindexed source query until expiration triggers a severe stampede.

**Always monitor endpoint p95/p99 latency, source SQL++/KV load, cache memory footprint, and freshness SLOs alongside hit ratio.**

## 3. Measurement Scopes: Method, Cache Key, Provider, and SDK Differ

Three distinct observability layers exist:

| Layer | Observes | Does Not Automatically Observe |
| --- | --- | --- |
| **Spring Cache annotation/interceptor** | `@Cacheable` hit/miss path, `@CacheEvict`, conditions, cache names | Raw SDK operations or external writers |
| **Cache API/provider** | `Cache.get/put/evict`, lookup/decode time, provider errors | Source freshness or authorization without an adapter |
| **Couchbase SDK/Server** | KV/query request latency, errors/retries, Query/Data Service resources | Whether a KV GET is a business "cache hit" vs. "source read" without extra context |

An app may invoke both `repository.findById` and `Cache.get` against the same Couchbase cluster. SDK metrics see both as KV operations; it cannot **automatically** tag them as "product card cache hit" vs. "product source read".

### 3.1. Does Spring Boot Actuator Auto-Provide `cache.hit` for Couchbase?

Spring Boot exports auto-bound cache metrics for several supported providers—such as Caffeine, Hazelcast, Redis, Cache2k, and JCache. **In current Spring Boot cache metrics documentation, Couchbase is not listed among auto-instrumented cache libraries.**

Therefore, **never assume** adding `spring-boot-starter-actuator` with `CouchbaseCacheManager` creates `cache.gets{result=hit/miss}` dashboards automatically. Verify live:

1. Which concrete `CacheManager` bean is active?
2. Which meters appear under `/actuator/metrics` in your running version?
3. Are cache instances pre-created at startup or created dynamically later?
4. If metrics appear, do they record hits/misses or only generic cache info?
5. If absent, add **explicit custom instrumentation** with clear contracts at your cache lookup boundary or cache decorator.

Micrometer `CacheMetricsRegistrar` only binds meters for providers with a compatible binder; **it cannot invent hit/miss counts if the provider lacks instrumentation or you have not instrumented calls**.

### 3.2. SDK Metrics Serve a Different Purpose

The Couchbase Java SDK provides `LoggingMeter`, OpenTelemetry, or Micrometer integrations to measure KV and SQL++ operation timings. Those metrics diagnose:

- Are KV cache GET/PUT/REMOVE calls slowing down?
- Does SQL++ source aggregation p99 spike when caches expire?
- Are SDK requests retrying or timing out?
- Are Query Service CPU, index scans, or queues saturating?
- Are specific Couchbase nodes exhibiting latency spikes?

They **do not prove** a cached read model DTO matches the latest source revision. Dedicated application-level freshness probes are required.

### 3.3. Dynamically Created Cache Names

Spring Boot notes that cache metric auto-binding covers caches present at startup for supported providers; dynamically created caches may require explicit registration. With Couchbase—whether static or dynamic cache names—**first check whether any compatible binder exists**. When instrumenting directly via `MeterRegistry` at API boundaries, your code records every cache name immediately without waiting on provider binders.

## 4. Base Configuration: Spring Data Couchbase + Actuator

Gradle example:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
    implementation 'org.springframework.boot:spring-boot-starter-cache'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'io.micrometer:micrometer-registry-prometheus'

    // Add only if the example exposes REST endpoints.
    implementation 'org.springframework.boot:spring-boot-starter-web'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.awaitility:awaitility'
}
```

Rely on Spring Boot dependency management/BOM for compatible versions rather than pinning mismatched SDK/Actuator/Micrometer versions arbitrarily.

### 4.1. Connection, Cache Manager, and Management Endpoints

```yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
    username: app_user
    password: ${COUCHBASE_PASSWORD}
  data:
    couchbase:
      bucket-name: appdata
  cache:
    type: couchbase
    cache-names: "catalog.product-card.v1,catalog.category-summary.v1"
    couchbase:
      expiration: 5m

management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus"
```

**Production deployment:** Restrict `/actuator/metrics` and `/actuator/prometheus` via network policy, authentication, and authorization; never expose management ports openly. Exposing endpoints **does not** automatically emit Couchbase hit/miss semantics without instrumentation.

### 4.2. `@EnableCaching` and the Cache Manager Bean

```java
package com.example.catalog;

import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableCaching
public class CacheEnablementConfiguration {
}
```

Under Boot auto-configuration, `spring.cache.type=couchbase` plus Couchbase settings builds a `CouchbaseCacheManager`. When you need a dedicated scope/collection and per-cache TTLs, replace it with a manual bean:

```java
package com.example.catalog.cache;

import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.cache.CouchbaseCacheConfiguration;
import org.springframework.data.couchbase.cache.CouchbaseCacheManager;
import org.springframework.data.couchbase.core.CouchbaseOperations;

@Configuration(proxyBeanMethods = false)
public class ExplicitCacheConfiguration {

    @Bean
    public CouchbaseCacheManager cacheManager(
            CouchbaseOperations operations) {

        var factory = operations.getCouchbaseClientFactory()
                .withScope("cache");

        var base = CouchbaseCacheConfiguration
                .defaultCacheConfig()
                .collection("entries")
                .prefixCacheNameWith("app:catalog:")
                .disableCachingNullValues();

        return CouchbaseCacheManager.builder(factory)
                .withCacheConfiguration(
                        "catalog.product-card.v1",
                        base.entryExpiry(Duration.ofMinutes(5)))
                .withCacheConfiguration(
                        "catalog.category-summary.v1",
                        base.entryExpiry(Duration.ofSeconds(45)))
                .disableCreateOnMissingCache()
                .transactionAware()
                .build();
    }
}
```

**Configuration choice:** This manual bean replaces Boot's default manager—do not leave two competing beans without explicit selection. Scope `cache` and collection `entries` must exist beforehand with proper RBAC, separate from source `catalog.products`.

### 4.3. Verifying Your Observability Environment

Run these steps only in an **authorized test environment**:

1. Confirm the active `CacheManager` bean in the application context is `CouchbaseCacheManager`.
2. Check `/actuator/health` and Couchbase connectivity under monitoring privileges.
3. Inspect `/actuator/metrics` to see which cache meters exist; if none appear, **do not conclude caching is broken**.
4. Add the custom `catalog.cache.lookup` counter in code and invoke the endpoint several times.
5. Inspect `/actuator/metrics/catalog.cache.lookup` with tags `cache`/`outcome`; Prometheus exports typically normalize names to snake_case with suffixes.
6. Check SDK metrics/tracing separately for KV and SQL++ latency.
7. Never count backend GET timeouts as fake cache misses in ratio calculations.

## 5. Source Entities and Revisions: How to Detect Stale Caches

Example source document:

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
    private String sku;

    @Field
    private String title;

    @Field
    private long priceCents;

    @Field
    private String currency;

    @Field
    private boolean published;

    // Domain version: any change affecting ProductCard
    // must increment this value under a unified write protocol.
    @Field
    private long businessRevision;

    @Version
    private Long cas;

    public ProductDocument() {}

    public String getId() { return id; }
    public void setId(String value) { id = value; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String value) { tenantId = value; }

    public String getSku() { return sku; }
    public void setSku(String value) { sku = value; }

    public String getTitle() { return title; }
    public void setTitle(String value) { title = value; }

    public long getPriceCents() { return priceCents; }
    public void setPriceCents(long value) { priceCents = value; }

    public String getCurrency() { return currency; }
    public void setCurrency(String value) { currency = value; }

    public boolean isPublished() { return published; }
    public void setPublished(boolean value) { published = value; }

    public long getBusinessRevision() { return businessRevision; }
    public void setBusinessRevision(long value) {
        businessRevision = value;
    }

    public Long getCas() { return cas; }
}
```

Repository:

```java
package com.example.catalog;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository
        extends CouchbaseRepository<ProductDocument, String> {
}
```

Cached DTO:

```java
package com.example.catalog;

public record ProductCard(
        String sku,
        String title,
        long priceCents,
        String currency,
        long sourceRevision) {
}
```

Here `businessRevision` is an **application-managed domain field**, distinct from CAS. `@Version Long cas` maps Couchbase CAS to catch stale-version mutations; **CAS is not a globally monotonic wall clock or sequence for ordering "older" vs. "newer"**.

### 5.1. Conditions for `businessRevision` to Be Trustworthy

- Every write path affecting cached fields (title, price, currency, published/visibility) must increment `businessRevision` under one protocol.
- Updates must use CAS or transactions so lost updates never regress revisions.
- External writers (SDK/batch) must follow the exact same protocol; otherwise revision checks produce **false-fresh** results.
- When category moves alter aggregate summaries, define a revision on the **summary/domain aggregate** too—a single product's revision is insufficient for multi-document summaries.
- Across multiple regions or async replication, define version ordering and query the source at the required consistency level.

### 5.2. Schema-Valid Cache Entries Can Still Be Stale

```text
T0: ProductDocument(price=159900, businessRevision=41)
T1: Cache ProductCard(price=159900, sourceRevision=41)
T2: Writer commits ProductDocument(price=149900, revision=42)
T3: Reader hits cache ProductCard(revision=41)
```

A raw `cache_hit_total` counter increments at T3, yet **`sourceRevision != businessRevision`** proves the entry was stale at probe time.

Measuring staleness requires comparing cached values against the **source of truth**. Obviously you cannot probe every hit—checking the source on every cache hit defeats caching entirely.

## 6. Define a Freshness Contract Before Collecting Metrics

"Stale data" has no single universal definition; align it with use cases and SLAs.

| Read Model | Example Freshness Requirement | Risk When Stale | Approach |
| --- | --- | --- | --- |
| Product card title/image | Seconds to a few minutes tolerable | Outdated display details | TTL + invalidate on update |
| Indicative price preview | Short, per pricing SLA | User temporarily sees old price | Short TTL + eviction |
| Final checkout price | Must verify source at decision time | Incorrect charge | **Never rely on cache as authority** |
| SQL++ category aggregate | Bounded lag tolerable | Miscounts around publish/unpublish | TTL + events/evict + index consistency |
| Permissions/visibility | Very strict per security policy | Unauthorized exposure | Pre-cache guard, strong invalidation/bypass |
| Country codes / reference | Long lifetimes acceptable | Missing newly added code | Long TTL + versioning |

### 6.1. Freshness Metrics

| Metric | Definition | Prerequisite |
| --- | --- | --- |
| **Revision mismatch** | `cached.sourceRevision != source.businessRevision` | All writers obey revision protocol |
| **Value mismatch** | Compare normalized cached DTO with freshly built source DTO | Ignore harmless formatting/order diffs |
| **Stale age** | Elapsed time from source commit of new version until stale cache was served | Reliable commit timestamps with consistent timezone |
| **Invalidation lag** | `evict_completed_at - source_commit_at` | Telemetry from both events + correlation |
| **Post-write visibility delay** | Time from commit until first reader sees new version | Controlled synthetic test/probe |
| **Stale-hit ratio** | Probed stale hits / verifiable probed hits | Sampling can bias; always report sample size |

**Distinction:** An entry written 5 minutes ago is **not stale** if the source never changed. Conversely, an entry written 10 ms ago can already be stale if an in-flight loader read old source data and put it after a writer committed and evicted.

### 6.2. Fresh, Stale, and Unknown Are Three Distinct States

A probe may be unable to determine freshness if the Couchbase source times out, schemas mismatch, a transaction is mid-flight, or revision protocols are absent:

- **FRESH:** Evidence confirms cached value matches source state at probe time.
- **STALE:** Evidence confirms cached value diverges from source at probe time.
- **UNKNOWN:** Cannot compare reliably; **never lump into FRESH** to inflate dashboards.

Because probes run slightly after cache hits, a source mutation occurring **between serving the response and probing** can look like a mismatch even though the response was fresh at delivery time. Strictly proving stale delivery requires stronger temporal ordering; sampled mismatches serve as indicators rather than exact proof of every individual response.

## 7. Observing Hits/Misses with Micrometer: A Directly Verifiable Programmatic Path

Spring Cache annotations do not automatically bind Couchbase hit/miss meters; the cleanest proactive approach is **instrumenting directly inside your own cache-aside adapter**. Keep this separate from `@Cacheable`: **never** stack `@Cacheable` onto the same method, which double-reads and double-counts.

### 7.1. Metric Contract and Cardinality

Illustrative meter names:

```text
catalog.cache.lookup{cache="catalog.product-card.v1",outcome="hit|miss|error"}
catalog.cache.load{cache="catalog.product-card.v1",outcome="success|error"}
catalog.cache.source.load{cache="catalog.product-card.v1"}  (Timer)
catalog.cache.put{cache="catalog.product-card.v1",outcome="success|error"}
catalog.cache.evict{cache="catalog.product-card.v1",outcome="success|error"}
catalog.cache.stale.probe{cache="catalog.product-card.v1",outcome="fresh|stale|unknown"}
```

When exported to Prometheus, registries normalize names and append suffixes. **Never put raw `tenantId`, `sku`, document IDs, user IDs, or reversible key hashes into labels.** Restrict labels to bounded sets: cache name/schema version, operation, and outcome. Scrape infrastructure supplies instance/pod tags automatically.

### 7.2. Lightweight Metrics Helper

```java
package com.example.catalog.cache;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public final class CatalogCacheMetrics {

    private final MeterRegistry meters;

    public CatalogCacheMetrics(MeterRegistry meters) {
        this.meters = meters;
    }

    public void lookup(String cacheName, String outcome) {
        meters.counter(
                "catalog.cache.lookup",
                "cache", cacheName,
                "outcome", outcome
        ).increment();
    }

    public void put(String cacheName, String outcome) {
        meters.counter(
                "catalog.cache.put",
                "cache", cacheName,
                "outcome", outcome
        ).increment();
    }

    public void sourceLoad(String cacheName, String outcome) {
        meters.counter(
                "catalog.cache.load",
                "cache", cacheName,
                "outcome", outcome
        ).increment();
    }

    public Timer sourceLoadTimer(String cacheName) {
        return meters.timer(
                "catalog.cache.source.load",
                "cache", cacheName
        );
    }

    public void staleProbe(String cacheName, String outcome) {
        meters.counter(
                "catalog.cache.stale.probe",
                "cache", cacheName,
                "outcome", outcome
        ).increment();
    }
}
```

Ensure `cacheName` and `outcome` come strictly from controlled constants/enums. Passing raw exception messages into tags explodes time-series cardinality. Even though metrics avoid DTOs/PII, apply RBAC and retention controls to your observability backend.

### 7.3. Separate Source Load Timers from Cache Lookup Timers

Request latency spans multiple stages:

```text
API request
  |
  +-- Authorization / argument validation
  +-- Cache GET (KV latency + decode)
  +-- If miss: Source read (KV / SQL++ / remote call)
  +-- If miss: Cache PUT (KV latency + encode)
  +-- Response serialization / network
```

If you only time source loads without timing cache GETs and API endpoints, slow cache hits caused by Couchbase networking or JSON decoding go unnoticed. Time cache GET/PUT, source computation, and end-to-end API separately. Never average pod-level p95 values; publish histograms and compute percentiles in your metrics backend.

### 7.4. Actuator Does Not Invent Custom Meter Names

`catalog.cache.*` meters appear **only when your code invokes the helper**. Spring Boot does not auto-create them. Verify increments in integration tests with `SimpleMeterRegistry` and confirm live increments in production. If you later adopt a native cache binder, avoid double-counting overlapping metrics with differing semantics.

## 8. Instrumented Cache-Aside Service Example

In this example, the application **coordinates `Cache.get`/`put` directly** via Spring `CacheManager`, so `lookup(hit/miss/error)` corresponds one-to-one with service calls. This does **not** automatically instrument other `@Cacheable` methods elsewhere.

### 8.1. Authorizing Tenants Outside the Cache

```java
package com.example.catalog;

public interface CatalogAuthorization {

    /**
     * Accepts only a server-authenticated tenant.
     * Throws an exception if the caller lacks read permission.
     */
    void requireRead(String authenticatedTenantId);
}
```

Production implementations must read from a trusted server-side security context—never trust a client-supplied string. Because `@Cacheable` skips method bodies on hits, our explicit cache-aside service checks permissions **before** `Cache.get`.

### 8.2. Service Recording Hits, Misses, and Source Loads

```java
package com.example.catalog;

import java.util.NoSuchElementException;
import java.util.Optional;

import com.example.catalog.cache.CatalogCacheMetrics;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.stereotype.Service;

@Service
public class MeteredProductCardService {

    private static final String CACHE =
            "catalog.product-card.v1";

    private final CatalogAuthorization authorization;
    private final ProductRepository repository;
    private final CacheManager cacheManager;
    private final CatalogCacheMetrics metrics;
    private final MeterRegistry meterRegistry;

    public MeteredProductCardService(
            CatalogAuthorization authorization,
            ProductRepository repository,
            CacheManager cacheManager,
            CatalogCacheMetrics metrics,
            MeterRegistry meterRegistry) {
        this.authorization = authorization;
        this.repository = repository;
        this.cacheManager = cacheManager;
        this.metrics = metrics;
        this.meterRegistry = meterRegistry;
    }

    public ProductCard read(
            String authenticatedTenantId, String sku) {

        authorization.requireRead(authenticatedTenantId);

        Cache cache = cacheManager.getCache(CACHE);
        if (cache == null) {
            throw new IllegalStateException(
                    "Cache is not configured: " + CACHE);
        }

        String key = authenticatedTenantId + "::" + sku;
        // Demo: validate that tenant/SKU cannot contain "::"
        // or encode each segment in production.

        Cache.ValueWrapper wrapper;
        try {
            wrapper = cache.get(key);
        } catch (RuntimeException cacheError) {
            metrics.lookup(CACHE, "error");
            // Demo: fail-closed. Fail-open, if desired, must
            // be an explicit policy with dedicated metrics.
            throw cacheError;
        }

        if (wrapper != null) {
            Object cached = wrapper.get();

            if (cached == null) {
                metrics.lookup(CACHE, "hit_null");
                throw new IllegalStateException(
                        "product-card cache must not contain null");
            }

            if (!(cached instanceof ProductCard card)) {
                metrics.lookup(CACHE, "error");
                throw new IllegalStateException(
                        "Unexpected cache value type: " +
                        cached.getClass().getName());
            }

            metrics.lookup(CACHE, "hit");
            return card;
        }

        metrics.lookup(CACHE, "miss");

        Timer.Sample sample = Timer.start(meterRegistry);
        Optional<ProductDocument> source;
        try {
            source = repository.findById(
                    "product::" + authenticatedTenantId +
                    "::" + sku);
        } catch (RuntimeException sourceError) {
            metrics.sourceLoad(CACHE, "error");
            throw sourceError;
        } finally {
            sample.stop(metrics.sourceLoadTimer(CACHE));
        }

        if (source.isEmpty()) {
            metrics.sourceLoad(CACHE, "not_found");
            // Do not negative-cache exceptions/404.
            throw new NoSuchElementException(
                    "Product does not exist");
        }

        ProductDocument doc = source.get();

        if (!authenticatedTenantId.equals(doc.getTenantId())
                || !doc.isPublished()) {
            metrics.sourceLoad(CACHE, "invalid_source");
            throw new SecurityException(
                    "Product not eligible to serve");
        }

        metrics.sourceLoad(CACHE, "success");

        ProductCard card = new ProductCard(
                doc.getSku(),
                doc.getTitle(),
                doc.getPriceCents(),
                doc.getCurrency(),
                doc.getBusinessRevision());

        try {
            cache.put(key, card);
            metrics.put(CACHE, "success");
        } catch (RuntimeException putError) {
            metrics.put(CACHE, "error");
            // Demo: fail-closed so failures remain visible.
            // Production may fail-open after loading source,
            // while emitting metrics/traces and bounding retries.
            throw putError;
        }

        return card;
    }
}
```

**Scope of example:** This demo covers a single cache without full HTTP validation, segment encoding, or distributed locking. Under concurrent misses, multiple requests still query the repository and call `put`; instrumentation **exposes** stampedes rather than preventing them.

### 8.3. Why Use `Cache.ValueWrapper`?

- `cache.get(key) == null` denotes a **miss** per Spring Cache contract.
- `wrapper != null && wrapper.get() == null` denotes a **hit-null** when permitted by the provider.
- `cache.get(key, ProductCard.class) == null` blurs both cases together.
- Values decoding to the wrong type after schema/serializer changes are **errors**, never misses.
- `NoSuchElementException` from an absent source record is a **source not-found**, not a cache get error.

Section 4 configured `disableCachingNullValues()`, so `hit_null` signals an anomaly worth investigating—especially if an older namespace allowed cached nulls.

### 8.4. Recording Exact Metric Sequences

On a cache miss with a successful source read and cache put:

```text
catalog.cache.lookup{outcome=miss}        +1
catalog.cache.load{outcome=success}       +1
catalog.cache.source.load Timer           +1 sample
catalog.cache.put{outcome=success}        +1
```

On a cache hit:

```text
catalog.cache.lookup{outcome=hit}         +1
source load                                +0
cache put                                  +0
```

On a cache GET timeout (fail-closed, source unread):

```text
catalog.cache.lookup{outcome=error}       +1
source load                                +0
```

A fail-open adapter records `cache.lookup(error)` and `source.load(success)` **within the same request**. Never disguise errors as misses to inflate hit ratios; track source fallback counts explicitly.

### 8.5. Where to Count "Bypass"?

When requests intentionally skip caching—such as read-your-writes immediately after mutation—record `catalog.cache.access{outcome=bypass}` at the caller boundary or track served-from-cache fractions separately. Never increment `metrics.lookup(..., "miss")` when no cache lookup happened.

With `@Cacheable(condition=false)`, the underlying method runs without a cache lookup. Placing an AOP timer solely around the method body cannot reconstruct hit/miss counts, because hits bypass the body.

## 9. If Using `@Cacheable`, Which Layer Should Be Instrumented?

If your app relies on:

```java
@Cacheable(
    cacheNames = "catalog.product-card.v1",
    key = "#p0 + '::' + #p1",
    unless = "#result == null")
public ProductCard read(String tenantId, String sku) {
    return source.load(tenantId, sku);
}
```

the service in Section 8 is **not** on that execution path, so its `catalog.cache.lookup` counters will not fire.

Available strategies:

| Strategy | Measures | Caveats |
| --- | --- | --- |
| **Cache decorator** wrapping the manager's `Cache.get`/`put`/`evict` | Physical cache operations for both annotations and programmatic calls | Must wrap all overloads: `get(key)`, `get(key, Class)`, `get(key, Callable)`, async APIs, and writes |
| **Instrument `CacheWriter`/adapter** if version allows | KV read/write errors and latency | May not know if method bypassed or caller consumed result |
| **Caller & loader AOP interceptors** | End-to-end requests and source invocations | Source method skips on hits; hard to prove every hit without cache outcome |
| **Programmatic cache-aside** | Explicit logical hit/miss/error | Does not cover `@Cacheable` methods elsewhere |
| **Boot/provider-native binder** where supported | Per binder capabilities | Couchbase is not listed as auto-instrumented in current Boot docs |

**Never mechanically equate "source method ran = miss" and "source method skipped = hit".** Skips can result from uncalled paths, auth rejections, `condition`, async wrappers, or middleware; runs can result from bypasses, provider errors, sync, or retries. Pick an explicit measurement point with a clear contract.

### 9.1. Cache Decorators Must Handle Null Caching and `sync`

If writing a custom decorator:

- `Cache.get(key)`: null wrapper = miss; non-null wrapper = hit (potentially cached null).
- `Cache.get(key, Class<T>)`: a null return **cannot distinguish** miss from cached-null; never guess.
- `Cache.get(key, Callable<T>)`: combined lookup + loader used by `sync=true`; detect whether the loader ran to classify misses without double-counting.
- `Cache.retrieve(...)` (if supported by framework/provider): async completion; record outcome on completion rather than when the future is created.
- `Cache.putIfAbsent`: never count `putIfAbsent` as a fresh write when an entry already existed.
- `Cache.evict`/`clear`: separate **requested** from **completed KV operation**, especially when transaction-aware caching defers until `afterCommit`.
- Raw SDK calls bypass any `Cache` decorator unless routed through it.

A decorator must preserve provider semantics—`transactionAware()`, key conversion, TTLs, value types, and exceptions. Naive decorators distort metrics and break caching behavior; test every overload's contract.

### 9.2. `CacheErrorHandler` Is Not a Hit/Miss Counter

Spring's `CacheErrorHandler` intercepts `get`/`put`/`evict`/`clear` exceptions inside the caching interceptor. It helps classify errors, yet **never receives callbacks on successful hits or misses** to compute hit ratios.

With `@Cacheable(sync=true)`, Spring invokes `Cache.get(key, Callable)`, whose error path differs from non-sync mode; test instrumentation under both modes. Direct `CacheManager.getCache(...).get` calls also bypass the interceptor's error handler.

Never silently swallow `evictError`: committed sources can leave stale entries behind. On fail-open gets, keep security guards active and enforce bulkheads protecting the source.

## 10. Prometheus/Actuator: Reading Hit Ratios Rigorously

Once the app records `catalog.cache.lookup`, Micrometer's Prometheus registry exports counters like:

```text
catalog_cache_lookup_total{cache="catalog.product-card.v1",outcome="hit"} 8100
catalog_cache_lookup_total{cache="catalog.product-card.v1",outcome="miss"} 1500
catalog_cache_lookup_total{cache="catalog.product-card.v1",outcome="error"} 200
```

Exact series names depend on registry versions and naming conventions; verify live on `/actuator/prometheus` before copying queries.

### 10.1. Five-Minute Hit Ratio per Cache Name

```promql
100 *
sum by (cache) (
  rate(catalog_cache_lookup_total{outcome="hit"}[5m])
)
/
clamp_min(
  sum by (cache) (
    rate(catalog_cache_lookup_total{outcome=~"hit|miss"}[5m])
  ),
  1e-9
)
```

This calculates **5-minute lookup hit %**. Pair it with a **lookup volume** panel marking `N/A / insufficient traffic` when the denominator nears zero; `clamp_min` merely avoids division by zero and **does not turn zero-traffic windows into valid measurements**.

### 10.2. Provider Error Rate per Cache Name

```promql
100 *
sum by (cache) (
  rate(catalog_cache_lookup_total{outcome="error"}[5m])
)
/
clamp_min(
  sum by (cache) (
    rate(catalog_cache_lookup_total{outcome=~"hit|miss|error"}[5m])
  ),
  1e-9
)
```

During a cache disconnect, hit ratio among the few surviving lookups can still look "healthy" while **error rate spikes** and fail-open traffic overwhelms the source. Always display these charts side by side.

### 10.3. Counting Source Loads

```promql
sum by (cache) (
  rate(catalog_cache_load_total{outcome="success"}[5m])
)
```

To catch stampedes, also track `source_load_started_total` and `source_load_inflight` inside the actual loader. Counting only `success` misses hundreds of timing-out SQL++ calls.

### 10.4. Source Load p95/p99

With Micrometer Timer histograms exported to Prometheus (histogram publishing enabled):

```promql
histogram_quantile(
  0.95,
  sum by (le, cache) (
    rate(catalog_cache_source_load_seconds_bucket[5m])
  )
)
```

Never average per-pod p95 numbers to estimate cluster p95. If histograms are off and only count/sum exist, percentiles cannot be reconstructed—enable histograms/SLOs intentionally while budgeting cardinality.

### 10.5. Five-Minute vs. Long Windows Answer Different Questions

- 1–5 minutes: quickly spot stampedes, provider outages, and mass evictions.
- 30–60 minutes: track trends after rollouts or traffic shifts.
- 24 hours: observe warm/cold cycles, TTL patterns, and batch job impacts.

A dashboard showing an aggregate 95% hit ratio can hide one cache sitting at 40% or a freshness-critical slice. Group by **cache name, read model, and app version** rather than collapsing all regions into one blended ratio.

## 11. Measuring "Stale Hits" via Sampled Source Revisions

Checking the source on **every** cache hit pays a KV/SQL++ read per request, negating caching. Use **bounded sampling** or isolated synthetic tests to measure freshness instead.

### 11.1. Probe Classifying `FRESH` / `STALE` / `UNKNOWN`

Example for an authorized `ProductCard`. Invoke only when **you know a positive cache hit just occurred** in Section 8's adapter; pure `@Cacheable` facades do not know whether a call hit or missed.

```java
package com.example.catalog.cache;

import java.util.Optional;
import java.util.concurrent.ThreadLocalRandom;

import com.example.catalog.ProductCard;
import com.example.catalog.ProductDocument;
import com.example.catalog.ProductRepository;
import org.springframework.stereotype.Component;

@Component
public final class ProductFreshnessProbe {

    private static final String CACHE =
            "catalog.product-card.v1";

    private final ProductRepository repository;
    private final CatalogCacheMetrics metrics;

    public ProductFreshnessProbe(
            ProductRepository repository,
            CatalogCacheMetrics metrics) {
        this.repository = repository;
        this.metrics = metrics;
    }

    public void maybeCheckHit(
            String authenticatedTenantId,
            String sku,
            ProductCard cached) {

        // 1% sample; production must configure explicit budgets.
        if (ThreadLocalRandom.current().nextInt(100) != 0) {
            return;
        }

        try {
            Optional<ProductDocument> source =
                    repository.findById(
                            "product::" + authenticatedTenantId
                            + "::" + sku);

            if (source.isEmpty()) {
                metrics.staleProbe(CACHE, "stale");
                return;
            }

            ProductDocument doc = source.get();

            if (!authenticatedTenantId.equals(doc.getTenantId())
                    || !doc.isPublished()) {
                metrics.staleProbe(CACHE, "stale");
                return;
            }

            boolean sameRevision =
                    cached.sourceRevision()
                    == doc.getBusinessRevision();

            boolean sameFields =
                    cached.sku().equals(doc.getSku())
                    && cached.title().equals(doc.getTitle())
                    && cached.priceCents() == doc.getPriceCents()
                    && cached.currency().equals(doc.getCurrency());

            metrics.staleProbe(
                    CACHE,
                    sameRevision && sameFields ? "fresh" : "stale");

        } catch (RuntimeException sourceError) {
            // A failed probe never proves the cache is fresh.
            metrics.staleProbe(CACHE, "unknown");
        }
    }
}
```

**Never use this snippet for authorization:** Authenticate and authorize callers **before** cache hits. Run probes on a **bounded executor** if synchronous 1% checks risk adding tail latency. Enforce QPS/timeout budgets on probes; simple uniform sampling above is illustrative only.

### 11.2. Calling the Probe Inside the Cache-Aside Service

In Section 8's cache-hit branch, after validating the type:

```java
metrics.lookup(CACHE, "hit");
freshnessProbe.maybeCheckHit(
        authenticatedTenantId, sku, card);
return card;
```

*Assumes `freshnessProbe` is injected into the service.* If run asynchronously, never reuse an expired request's security context for sensitive background work; capture only minimal verified context and restrict probe permissions.

### 11.3. Measurement Caveats to Document

1. Source revision can increment **between serving the hit and reading the probe**, yielding a mismatch even though the response was fresh at delivery time.
2. SQL++ probes hitting lagging indexes may miss KV updates; prefer KV lookups by product ID.
3. If external writers omit `businessRevision` increments, revision-only checks yield false positives; cross-checking fields helps catch drift.
4. Probes reading replicas/other regions may observe different consistency levels.
5. Uniform 1% sampling gets dominated by hot keys; use stratified sampling and sufficient volume for domain-wide views.
6. Retrying failed probes amplifies source load—never let freshness observability trigger its own stampede.
7. When source reads fail, record **UNKNOWN**—never default to fresh.

### 11.4. Estimated Stale-Hit Ratio

From probe metrics:

```promql
100 *
sum by (cache) (
  rate(catalog_cache_stale_probe_total{outcome="stale"}[30m])
)
/
clamp_min(
  sum by (cache) (
    rate(catalog_cache_stale_probe_total{outcome=~"fresh|stale"}[30m])
  ),
  1e-9
)
```

This reflects **verified probe outcomes**, not an exact percentage across all user requests. Display sample counts, unknown rates, and sampling notes; never trigger pages from a handful of hourly samples.

### 11.5. When No Reliable Source Revision Exists

Never invent fake version numbers just to populate dashboards:

- For SQL++ aggregates, compare hashes/canonical DTOs recomputed on a bounded sample with matching scan consistency (costly).
- For single documents, compare projected fields from a KV source read.
- When caches carry `generatedAt` without source `updatedAt`, measure **cache age** only, without claiming staleness.
- For time-windowed queries, encode request time/filters/locale/tenant in keys and compare with identical parameters.
- For checkout prices, inventory, and permissions, production sampling never replaces source verification at decision time.

## 12. Invalidation Lag and Source Commits: Measure Both Events

Suppose a price command runs at T0, the source commits at T1, and cache eviction completes at T2:

\[
\text{Invalidation Lag} = T2 - T1
\]

SLAs may require p99 invalidation lag below a threshold. However, T2 may never occur when evictions fail to fire, KV times out, processes crash, or external writers lack events. Track **missing events** via counts, backlogs, and timeouts—never drop missing completions from p99 and report "eviction is fast".

### 12.1. Separate Eviction Requested from Eviction Completed

- Default `@CacheEvict` requests deletion after normal method return.
- `CouchbaseCacheManager.transactionAware()` defers `put`/`evict`/`clear` until `afterCommit` in Spring-managed transactions.
- `Cache.evictIfPresent` follows an immediate contract unlike `evict`.
- Transaction commit can succeed while cache eviction times out; there is no atomic source+cache commit.
- External SDK/batch writers bypass local annotations and require outbox/events/TTLs.

Log and meter `source_committed`, `eviction_requested`, `eviction_succeeded`, `eviction_failed`, and `outbox_replayed` with their latencies separately. Counting `@CacheEvict` method calls alone never proves keys vanished.

### 12.2. Race: Stale Data Repopulated After Proper Eviction

```mermaid
sequenceDiagram
    participant R as Reader A
    participant C as Cache
    participant S as Source
    participant W as Writer B
    R->>C: GET key -> miss
    R->>S: READ -> revision 41
    S-->>R: DTO revision 41
    W->>S: COMMIT revision 42
    W->>C: EVICT key
    C-->>W: evict success
    R->>C: PUT DTO revision 41
    Note over C: Cache stale despite successful eviction
```

**Must test:** A successful eviction **does not** guarantee every future lookup sees the new revision if an older loader was already in flight. TTL, transaction-aware eviction, source CAS, and outboxes tighten control without eliminating this race. When staleness is forbidden, use version fencing, reader bypasses, or skip caching on that path.

### 12.3. Track Stale-Serve Windows Instead of Hit Ratio Alone

If a product's price changes at T1 and a user receives the old price at T3, the stale window lasted at least until T3; without continuous probing, exact end times remain bounded estimates. Dashboards should distinguish:

- When eviction completed.
- When responses first observed the new version.
- Count of stale responses caught by sampling.
- Cases where source commit or invalidation status could not be proven.
- Per-read-model freshness SLOs rather than module-wide averages.

## 13. TTL: Testing Against Real Servers vs. Fake Clocks for Policy

### 13.1. Cache Entry Expiry Is Managed by Couchbase

`CouchbaseCacheConfiguration.entryExpiry(Duration)` sets expiration at put time. There is no millisecond-exact Java scheduler sweeping entries in the application. Bucket/collection `maxExpiry` can cap effective lifetimes; verify on a matching test cluster.

Use short test-specific TTLs such as 2 seconds:

```java
CouchbaseCacheConfiguration testConfig =
        CouchbaseCacheConfiguration.defaultCacheConfig()
                .entryExpiry(java.time.Duration.ofSeconds(2))
                .collection("entries");
```

Never leave a 5-minute production TTL and write `Thread.sleep(5000)` tests; they are slow, flaky, and vulnerable to clock/rounding skew.

### 13.2. TTL Integration Test with Awaitility

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import org.springframework.cache.Cache;

// Snippet inside @Test: cache "fastTtlProbe" has TTL = 2s
// and is configured on the Couchbase test collection.
Cache cache = cacheManager.getCache("fastTtlProbe");
assertThat(cache).isNotNull();

String key = "ttl-test-key";
cache.put(key, "value");

assertThat(cache.get(key)).isNotNull();

await()
        .atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(250))
        .until(() -> cache.get(key) == null);
```

Your test profile must actually configure `fastTtlProbe` with a 2-second expiry while allowing that cache name; this snippet **does not create the cache configuration itself**.

**Pass condition:** The cache entry disappears/misses after TTL within the time budget while the source document remains intact. This tests server TTL enforcement, not post-mutation staleness.

### 13.3. Never Use Fake `Clock`s to Drive Couchbase Server Expiry

Injecting `Clock` into application code cleanly tests custom envelope **`freshUntil`/`staleUntil` policies**, yet `Clock.fixed(...)` inside the JVM **never expires entries on Couchbase Server**. Distinguish:

| Test Type | Fake Clock Useful? | Real Couchbase Needed? |
| --- | --- | --- |
| Read-model stale window policy | Yes | Not strictly required |
| Computing cache age from metadata | Yes | Not strictly required |
| Actual `entryExpiry(Duration)` | Does not advance server time | Yes |
| CAS / transactions / invalidation | Insufficient | Yes |
| SQL++ index consistency | Insufficient | Yes |
| Cross-pod hit/miss | Insufficient | Multi-process required |

### 13.4. TTL Does Not Prove Freshness

A test showing misses after 2 seconds **does not** prove "a price edited at T0 appears immediately". Freshness tests must update the source, evict, re-read, and assert the post-commit revision. Conversely, reloading the identical DTO after TTL when the source never changed is normal, not staleness.

## 14. Functional Tests: Hits/Misses, Nulls, Negative Markers, Source Updates

### 14.1. Testing the Metrics Helper with `SimpleMeterRegistry`

This unit test needs no Couchbase because it verifies only the **metric recording behavior** of `CatalogCacheMetrics`:

```java
package com.example.catalog.cache;

import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class CatalogCacheMetricsTest {

    @Test
    void recordsHitAndMissSeparately() {
        try (var registry = new SimpleMeterRegistry()) {
            var metrics = new CatalogCacheMetrics(registry);

            metrics.lookup("catalog.product-card.v1", "hit");
            metrics.lookup("catalog.product-card.v1", "hit");
            metrics.lookup("catalog.product-card.v1", "miss");

            assertThat(registry.counter(
                    "catalog.cache.lookup",
                    "cache", "catalog.product-card.v1",
                    "outcome", "hit"
            ).count()).isEqualTo(2.0);

            assertThat(registry.counter(
                    "catalog.cache.lookup",
                    "cache", "catalog.product-card.v1",
                    "outcome", "miss"
            ).count()).isEqualTo(1.0);
        }
    }
}
```

This alone does not prove live lookups call the helper. Pair it with integration tests calling `MeteredProductCardService` via the Spring context and asserting counter increments.

### 14.2. Unit Testing the `Cache.ValueWrapper` Contract

Use an in-memory cache **to verify the Spring Cache interface**—do not infer Couchbase supports cached nulls identically:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.cache.Cache;
import org.springframework.cache.concurrent.ConcurrentMapCache;

class CacheValueWrapperContractTest {

    @Test
    void missAndCachedNullAreDifferentStates() {
        Cache cache = new ConcurrentMapCache("unitTest");

        assertNull(cache.get("absent"));

        cache.put("cachedNull", null);

        Cache.ValueWrapper wrapper = cache.get("cachedNull");
        assertNotNull(wrapper);
        assertNull(wrapper.get());

        // Typed-get does not distinguish MISS from cached-null.
        assertNull(cache.get("absent", String.class));
        assertNull(cache.get("cachedNull", String.class));
    }
}
```

With `disableCachingNullValues()`, test `put(key, null)` against your Couchbase test backend: the operation can fail and **must never be used as eviction**. Use `cache.evict(key)` to delete.

### 14.3. Spring `@Cacheable` Hit/Miss Through the Proxy

Create a source-reading bean:

```java
package com.example.catalog;

import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CountingCardLoader {

    private final AtomicInteger loads = new AtomicInteger();

    @Cacheable(
        cacheNames = "catalog.product-card.v1",
        key = "#p0 + '::' + #p1")
    public ProductCard load(String tenant, String sku) {
        loads.incrementAndGet();

        // Simple test DTO; no source writes here.
        return new ProductCard(sku, "Test", 10000, "VND", 1);
    }

    public int loadCount() {
        return loads.get();
    }
}
```

Integration test flow:

```text
1. Cache.evict("testTenant::testSku") before test.
2. Inject CountingCardLoader from Spring context.
3. Call load(testTenant, testSku) first time -> source method runs.
4. Call exact same key second time -> method body skips.
5. Verify loads incremented by 1 within the measured window.
6. Evict key and call third time -> loads increments by 1.
```

**Never** instantiate `new CountingCardLoader()` in tests and conclude `@Cacheable` is broken: manually constructed objects bypass Spring proxies. Isolate test keyspaces and measure counter deltas cleanly.

### 14.4. Testing After Source Mutations

Starting with `ProductDocument` revision 41 and cached `ProductCard` revision 41:

1. First read → miss, source call, and cache put.
2. Second read → hits revision 41.
3. Writer uses `@Version`/CAS to update price and `businessRevision = 42`, committing cleanly.
4. Evict the exact cache key **post-commit** per policy.
5. Next read → misses, loads DTO revision 42.
6. Sample probe after the new hit → `FRESH`.
7. Verify `lookup miss/hit`, `source load`, and `evict result` metrics match.

This tests **invalidation and freshness**, distinct from TTL tests. Verify writers pass through Spring proxies, or test outbox/event/SDK invalidation for external writers.

### 14.5. Testing Create and Delete Operations

- **Delete:** Evict the positive cache so deleted records stop serving; un-evicted hits detect staleness.
- **Create:** When negative-caching `NOT_FOUND`, evict the negative marker after creation to avoid stale 404s.
- **Publish/unpublish:** Positive caches can keep serving public DTOs after unpublishing; test security guards and eviction.
- **External writers:** SDK/batch edits skip local `@CacheEvict`; test outbox/event consumers or documented staleness windows.
- **Source timeouts:** Never cache exceptions as `NOT_FOUND` or count cache errors as normal misses.
- **Tenants:** Identical SKUs across two tenants must never share keys/values; security checks must precede hits.

### 14.6. Testing Null and Cached Not-Found Semantics

When `@Cacheable` returns `Optional.empty()` with `unless="#result == null"`, empty results are **not cached**, causing repeated misses for missing IDs. If negative caching is desired, use a dedicated marker/cache name, short TTL, and eviction on create.

Never merge `negative_hit` into `positive_hit` on dashboards reporting "requests served a DTO from cache". You may separately compute total lookups that avoided source reads if defined transparently.

## 15. Transactions and Testing Stale Data After Commit/Rollback

### 15.1. Boundary Between `after-method` and `after-commit`

Default `@CacheEvict` runs **after normal method return**. Inside an active enclosing transaction, method return precedes actual commit.

`CouchbaseCacheManager.builder(factory).transactionAware()` defers `Cache.put`/`evict`/`clear` until `afterCommit` within a Spring-managed transaction. Still:

- Outside a transaction → operations run immediately.
- `Cache.evictIfPresent` and `Cache.invalidate` follow immediate contracts distinct from `evict`/`clear`.
- Post-commit cache eviction can still fail even after the source committed.
- An earlier in-flight miss can still write old values **after eviction**.
- Transaction-aware decorators never fuse cache and source into one atomic transaction.

### 15.2. Commit and Rollback Tests

In an integration test with a real Couchbase `PlatformTransactionManager` and transaction-aware cache manager:

```text
A. Rollback:
  - Seed source revision 41 + cache revision 41.
  - Start transaction.
  - Update source to revision 42 inside transaction.
  - Request cache.evict(key).
  - Rollback.
  - Source stays at revision 41; cache remains when eviction defers properly.

B. Commit:
  - Seed source revision 41 + cache revision 41.
  - Start transaction.
  - Update source to revision 42 inside transaction.
  - Request cache.evict(key).
  - Commit succeeds.
  - Cache key is evicted; next read loads revision 42.

C. Eviction failure:
  - Source committed revision 42.
  - Cache EVICT timeout.
  - Metrics/alerts must flag the error; never report source rollback.
  - Outbox/retries/TTL bound staleness duration.
```

Run this against a **real transaction manager and operations**, never mocking repositories and claiming atomicity. Verify all source KV/Template operations enlist properly per your Couchbase Transactions version.

### 15.3. Timing Checks Between Commit and Fresh Reads

Measure and record:

- When did the source commit succeed?
- When was eviction requested?
- When did KV removal/clear complete?
- When did a reader first observe the new revision?
- Did any post-commit read receive the old revision?
- Did an in-flight reader put revision 41 after eviction?

For deterministic ordering, coordinate in-flight readers with latches/barriers rather than `Thread.sleep`; wall-clock jitter cannot prove event ordering.

## 16. Concurrency and Stale Repopulation: Testing with Synchronization Barriers

Sequential tests (**miss → put → hit → evict → miss**) miss common concurrency races. Force two concurrent requests to expose stale repopulation:

```mermaid
sequenceDiagram
    participant A as Reader A
    participant C as Couchbase cache
    participant S as Product source
    participant W as Writer B
    A->>C: GET(key) -> MISS
    A->>S: READ revision 41
    S-->>A: ProductCard revision 41
    Note over A: Pause before cache PUT
    W->>S: UPDATE + COMMIT revision 42
    W->>C: EVICT(key)
    C-->>W: success
    A->>C: PUT revision 41
    Note over C: Stale entry revision 41
    A-->>A: Returns old value
```

**Conclusion:** Evicting the exact key—even post-commit—cannot stop an **in-flight reader** from writing stale data back afterward.

### 16.1. Latch-Coordinated Test Pattern

Pseudo-Java illustrating execution order:

```java
CountDownLatch oldValueRead = new CountDownLatch(1);
CountDownLatch allowCachePut = new CountDownLatch(1);

// Reader A on another thread:
// 1. Cache GET => MISS
// 2. Source READ => revision 41
oldValueRead.countDown();
allowCachePut.await();
// 3. PUT revision 41 into cache

// Writer B on test thread:
oldValueRead.await();
// 4. UPDATE source revision 42, commit
// 5. EVICT cache key, verify success
allowCachePut.countDown();

// Join Reader A.
// A subsequent lookup may HIT revision 41 (stale).
```

In real tests, inject latches inside a **test double/hook** between source read and cache put rather than putting pause hooks into production services. Assert **both source and cached DTO revisions**, not merely HTTP 200 or hit counts.

### 16.2. `@Cacheable(sync=true)` Reduces Stampedes, Not Staleness

`@Cacheable(sync=true)` asks the provider to synchronize concurrent loaders for **the same key**. Where supported, it cuts redundant loads. Yet if the leader read revision 41 before the writer committed revision 42, every awaiting follower also receives revision 41.

Never run a "source load count == 1" test and conclude "the cache is always fresh". Always maintain **independent stale-race tests**.

### 16.3. Two Writers and Out-of-Order `@CachePut`

Suppose writer A commits revision 42 and writer B commits revision 43, yet B's cache put lands before A's:

```text
Source: revision 43 is newest
Cache PUT from B: revision 43
Cache PUT from A: revision 42
Final cache value: revision 42 (stale)
```

Source document CAS does not guard cache entries automatically. Ordered write-through requires explicit cache-side version fencing or conditional writes; a simpler alternative is **evicting** and letting the next read reload from source within your race/TTL tolerance.

### 16.4. Multi-Tenant and Permission Tests

Warm the cache for tenant A, then test tenant B with the same SKU and unauthorized caller C:

1. Cache keys isolate tenant and every output-affecting dimension.
2. Tenant A's cached hit never leaks to tenant B.
3. Caller C is rejected **before cache lookup** at the security boundary, never relying on `@Cacheable` body checks.
4. Hits after permission revocation respect security policy; never use long TTLs to mask permission changes.
5. Metrics/logs never record raw tenant IDs as high-cardinality labels or leak payloads.

**Correctness and security testing outrank hit-ratio optimization.**

## 17. Load Testing: Proving Caching Improves Performance Without Increasing Staleness

Load suites can use Gatling, JMeter, k6, or your organization's approved load generator. Never run stress tests against production Couchbase clusters or shared environments without capacity approval.

### 17.1. Recommended Load Matrix

| Scenario | Test Setup | What to Measure |
| --- | --- | --- |
| Cold cache, 1 key | Evict key before test | How many times was source called? Miss p95/p99? |
| Warm hot key | One pre-warmed key, high traffic | Hit ratio, cache GET p99, source calls |
| Many unique keys | 5,000 keys, low repetition | Low hit ratio is **expected for the workload**, not necessarily a bug |
| Hot key TTL expiry | Short TTL, concurrent bursts | Stampedes, in-flight source calls, Query Service latency |
| Mass key expiry | Bulk prewarm together | Cache avalanche, source load, retries |
| Concurrent updates while reading | Source revisions advance under load | Stale samples, invalidation lag, races |
| Multi-pod exact-key eviction | 2–8 app instances sharing cache | Do other pods miss immediately after eviction? |
| Cache GET timeout | Controlled cache backend fault | Error rates and bounded fail-open source load |
| Slow SQL++ source | Index/query bottleneck | Miss amplification and tail latency |
| Rolling deployment v1/v2 | Cache name/value schema changed | Cold-cache load, decode errors, cross-version staleness |
| Negative cache | Repeated missing SKUs | Negative hits, stale 404s after create |
| Unauthorized requests | Warm cache belonging to another tenant | Denied cleanly, zero leakage |

### 17.2. Standardized Benchmark Steps

1. **Uncached baseline:** Identical request mix and dataset; record p50/p95/p99 latency and Couchbase KV/SQL++ load.
2. **Cold cache:** Use a fresh test namespace/keys—never run broad `clear()` calls on shared environments.
3. **Warm cache:** Run an explicit warmup window, then measure steady state once hot keys are populated.
4. **Update/evict mix:** Include realistic write traffic; read-only benchmarks artificially inflate hit ratios.
5. **Expirations:** Match TTLs to the test window so expirations actually occur—do not run 1-minute tests on 5-minute TTLs.
6. **Outages:** Fault-inject cache get/put/evict independently of source; verify fallbacks stay within capacity.
7. **Concurrency:** Measure multi-pod deployments and cluster-wide source loads, not single-JVM counters.
8. **Freshness:** Compare source revisions on samples or coordinated tests alongside latency/throughput.
9. **Security:** Verify zero cross-tenant leaks or cached 403s across distinct test tenants.
10. **Rollback:** Shut down the new release and revert to old; verify v2 values never break v1 decoders.

### 17.3. Side-by-Side Comparison Example

| Before Cache | After Cache | Interpretation |
| --- | --- | --- |
| API p95 180ms | API p95 65ms | Latency improved under sample load |
| Source QPS 900 | Source QPS 170 | Source queries reduced |
| Cache hit ratio N/A | 87% | Healthy for workload; inspect per cache name |
| Cache errors 0 | Cache errors 0.3% | Track fail-open/error budgets |
| Stale samples N/A | 0.8% | **Must not be ignored** despite good latency |
| Eviction failures N/A | 5 events/hour | Post-mutation staleness risk |
| Cache bytes N/A | +2 GiB | Account for cluster resource footprint |

These numbers are **hypothetical illustrations**, not module benchmarks. Optimal design balances **latency, resource footprint, and freshness/security SLAs** rather than maximizing hit ratio alone.

### 17.4. Source Load Amplification

When 1,000 requests simultaneously miss a hot key and launch 1,000 concurrent SQL++ queries, short-term hit ratios plunge and cluster load spikes. Enabling `sync=true` reduces duplicate loads within provider limits; local single-flight curbs loads per JVM; distributed leases/queues curb loads cluster-wide at added complexity.

Track **source loads started/completed/inflight** to spot stampedes—do not watch only cache puts or misses.

### 17.5. Cache Hits Still Consume Couchbase Resources

Because `CouchbaseCacheManager` stores entries in Couchbase, cache hits still incur KV GETs and decoding. If the source is a simple KV `findById` on the same cluster, caching may yield minimal speedups or savings. Caching shines when replacing costly SQL++ aggregations, remote APIs, or heavy serialization/assembly.

Set targets **per read model** rather than applying one uniform hit-ratio goal to category summaries and KV product lookups alike.

## 18. Dashboards, SLOs, and Alerting

No single hit-ratio threshold fits every cache. Define SLOs per access pattern and mutation frequency.

### 18.1. Example Operational Targets Table

| Read Model | Key Metrics | Initial Example Target (Tune Per App) |
| --- | --- | --- |
| Product card | Lookup hits, cache GET p95, stale probes | Steady hit ratio, zero stale beyond published SLA |
| Category summary | Hits, SQL++ source QPS, source p99, stampedes | Meaningful query reduction without avalanches |
| Price preview | Invalidation lag, source revision mismatch | Tight business freshness; checkout always verifies source |
| Negative not-found | Marker hits, stale 404 after create | Short TTL, evicted on create, zero cached 403/5xx |
| Cache backend | GET/PUT/EVICT errors and p99 | Zero silent eviction failures |
| Outbox invalidation | Pending count, oldest age, retry failures | Bounded backlog; consumer replay works |
| Multi-tenant | Unauthorized cache responses | **Zero cross-tenant data exposure** |

Never set "SLO 0 stale samples" and claim staleness is impossible; finite sampling can miss concurrency races. Combine **deterministic synthetic tests** with incident audits.

### 18.2. Essential Dashboard Panels

1. **Per-cache lookup hit ratio (5m/1h)** paired with lookup volume to validate denominator size.

2. **Cache error rates** split across GET, PUT, EVICT, decode/type mismatches, and timeouts.

3. **Cache hit/miss latency p95/p99**, source read p95/p99, and API p95/p99—never replace percentiles with averages.

4. **Source loads started/inflight/QPS**, Query Service CPU/index scans, KV latency, and SDK retries.

5. **Freshness probes:** fresh, stale, unknown counts, sample sizes, and methodology notes.

6. **Source commit → eviction lag** and pending invalidation events / outbox backlog.

7. **Keyspace footprint:** entry counts/bytes, TTL policies, versioned namespaces, warm/cold curves.

8. **Security signals:** boundary denials, tenant key-isolation checks, and schema mismatch alarms.

### 18.3. Alerts Should Require Minimum Traffic Thresholds

A cache queried twice an hour can hit 0% without anything being broken. Conversely, a hot cache dropping from 98% to 60% in 5 minutes can overload SQL++. Alert conditions should combine:

- Low hit ratio **with** sufficient lookup volume.
- Source QPS/latency rising above baseline.
- Rising error rates or persistent eviction backlogs.
- Stale probe breaches backed by sufficient sample size.
- Recent deploys changing cache keys, versions, or schemas.
- Expected post-rollout warmup intervals.

Never page directly on a denominator-less ratio or one isolated stale probe; classify severity by business risk—especially pricing and authorization.

### 18.4. Alerts That Outrank Hit Ratio

- **Cross-tenant leak:** Treat any verified incident as high severity immediately without waiting for hit metrics.
- **Cache eviction failure after source commit:** Alert and retry immediately, especially for sensitive data.
- **Stale checkout prices:** Checkout must never use cache as authority; any violation is a correctness incident.
- **Post-rollout decode/type mismatches:** Can fail every hit or trigger fail-open stampedes.
- **Unknown freshness spike:** Source probes are failing; never assume data is fresh.

## 19. Runbook: When Hit Ratio Drops or Stale Results Rise

### 19.1. Sudden Drop in Hit Ratio

1. **Check the denominator first:** Is traffic sufficient, and are bypasses or errors being miscounted as misses?
2. Compare which cache names dropped vs. newly introduced post-rollout caches.
3. Verify whether TTLs shortened or bucket/collection `maxExpiry` capped lifetimes early.
4. Check if cache keys, prefixes, or schema versions changed, creating a cold cache.
5. Confirm `@Cacheable` still executes through Spring proxies without self-invocation or conditional bypasses.
6. Check for runaway `@CacheEvict(allEntries=true)` or frequent clear jobs.
7. Inspect cache GET timeouts, missing collections, RBAC denials, and decoder errors—**errors are not misses**.
8. Compare source load/QPS/CPU against misses to distinguish a single hot-key stampede from high unique-key traffic.
9. For legitimate cold caches, use bounded prewarming rather than unleashing thousands of simultaneous queries.
10. Evaluate hit ratio alongside latency and freshness; never stretch TTLs blindly just to "make dashboards green".

### 19.2. High Hit Ratio with Rising Stale Results

1. Read the **source of truth** directly via KV in the exact bucket/scope/collection.
2. Check `businessRevision` and field diffs; verify external writers follow the revision protocol.
3. Verify readers use exact keys (tenant, currency, locale) and matching DTO schemas.
4. Confirm writers genuinely committed rather than merely returning from methods inside outer transactions.
5. Inspect eviction requests, completions, errors, outbox queues/replays, and event delivery.
6. When `transactionAware()` is active, verify transaction synchronization and advice ordering on your version.
7. Look for in-flight readers loading stale source data and putting after eviction.
8. Check cache TTLs, cached nulls, negative markers, and updates occurring right after hits.
9. For sensitive or security-critical data, **bypass the cache** per runbook until root cause is resolved.
10. Add a regression test reproducing the exact race or failure—never wipe one entry and mark the bug fixed.

### 19.3. Signs Your Measurements Are Untrustworthy

Warning signs:

- Hit ratio stays 100% while the cache database returns zero values.
- Cache errors climb while hit/miss ratios barely budge.
- Metrics increment on only one pod even though 8 pods serve traffic.
- Source load counters read 0 while SQL++ executes thousands of queries.
- Stale-probe series shows "0.00% stale" confidently based on three hourly samples.
- One metric explodes to millions of series due to raw SKU/tenant labels.
- Dashboards average per-pod p95s to report cluster-wide p95.
- Cache health shows green while source queries fail due to mismatched collection privileges.

Fix via **instrumentation contract tests**, verifying collection points, tag cardinality, scraping, and end-to-end tracing of sample requests before tuning TTLs from dashboards.

### 19.4. Never Start Runbooks with Whole-Cache Clears

`Cache.clear()` on a Couchbase cache backend loads Query Service/KV, demands indexes/RBAC, and causes simultaneous mass misses. When one key is wrong, evict that exact logical key or roll a versioned namespace carefully. For critical data, restore security and consistency first before optimizing hit ratios.

## 20. Checklists and Hands-On Lab

### 20.1. Metrics Design Checklist

- [ ] Defined hit, miss, cached null, bypass, error, and negative hit with explicit contracts.
- [ ] Hit ratio uses denominator `H + M`, error rate is tracked separately, and zero-denominator windows never display 100%.
- [ ] Metrics instrument the actual cache path rather than inferring hits by counting skipped source methods.
- [ ] Never assumed Boot auto-binds Couchbase hit/miss metrics; verified active `MeterRegistry` contents.
- [ ] Every cache metric keeps bounded label cardinality—never raw SKUs, tenants, users, or keys.
- [ ] Separate timers cover GET/PUT/EVICT, source loads, and end-to-end APIs using histograms for p95/p99.
- [ ] Track source loads/miss, inflight counts, leaders/followers, or stampede signals.
- [ ] Separate cache GET errors from source errors with reviewed fail-open/closed policies.
- [ ] Separate eviction **requested** from **completed**, especially for `afterCommit`.
- [ ] Freshness probes track sample sizes and separate `UNKNOWN` outcomes.
- [ ] Track invalidation lag, outbox backlogs, and missing completion events with alerts.
- [ ] Dashboards break down metrics by cache name, app version, time window, and traffic volume.

### 20.2. Freshness Testing Checklist

- [ ] Cached read models have explicit schemas and are recomputable from source.
- [ ] `businessRevision`/`updatedAt` follows a strict protocol; CAS is never used as a global sequence number.
- [ ] All writers affecting cached models obey the revision and invalidation protocol.
- [ ] Keys isolate tenant, currency, locale, and permissions when output varies; auth runs before hits.
- [ ] Unit tests cover `Cache.ValueWrapper`, cached nulls, null-disabled mode, and annotation proxies.
- [ ] Integration tests run against real `CouchbaseCacheManager` with target scope, collection, and transcoder.
- [ ] TTL tests use Awaitility/polling on test profiles—never conflating JVM `Clock` with server expiry.
- [ ] Tests cover source update/commit/evict/reload, delete/create/unpublish, and negative markers.
- [ ] Tests verify transaction commit/rollback with deferred/`afterCommit` cache operations.
- [ ] Tests cover cache eviction failures post-commit with retry/alert handling.
- [ ] Deterministic latch/barrier tests reproduce miss/commit/evict/put stale races.
- [ ] Multi-thread and multi-pod tests cover concurrent misses and cold-cache performance.
- [ ] Tests verify Spring Data / SQL++ index scan consistency on cache misses.
- [ ] Rollout tests cover v1/v2 schemas, decode errors, expirations, and rollbacks.
- [ ] Synthetic/security tests verify cross-tenant isolation, permissions, and checkout authority.
- [ ] Load tests measure p95/p99, source QPS, and freshness in a representative environment.

### 20.3. Comprehensive Lab

Provision a test Couchbase cluster with bucket `appdata`, scopes `catalog`/`cache`, and collections `products`/`entries`. Never run clears or fault injection in production.

1. **Definitions:** Build a truth table for `Cache.get` across miss, hit-null, hit-value, and provider-error, noting when the source runs.
2. **Calculations:** Given 8,100 hits, 1,500 misses, 200 errors, and 200 bypasses, compute hit ratio, cache error rate, and served-from-cache fraction.
3. **Actuator:** Enable `spring-boot-starter-actuator`, inspect `/actuator/metrics`, and confirm whether native Couchbase cache meters exist.
4. **Micrometer:** Implement `CatalogCacheMetrics` with hit/miss/error outcomes and unit-test via `SimpleMeterRegistry`.
5. **Manual cache-aside:** Implement a reader checking `Cache.ValueWrapper`; confirm hits skip the repository while misses load and put.
6. **Null/negative:** Contrast cached nulls against uncached `Optional.empty()`; build short-TTL negative markers evicted on create.
7. **DTO revisions:** Add `businessRevision` to `ProductDocument` and `sourceRevision` to `ProductCard`; guard source updates with CAS.
8. **Freshness sampling:** Sample 1% of hits, recording fresh/stale/unknown; explain sampling bias and QPS cost.
9. **PromQL:** Create a 5-minute per-cache hit-ratio panel with lookup volume showing `N/A` on zero denominator.
10. **Error rate:** Simulate cache GET timeouts without counting them as misses; plot on a separate panel.
11. **Metric accuracy:** Send 100 bypass-only requests and confirm hit/miss counters remain unchanged.
12. **Timers:** Measure source load p95 using histograms; explain why pod p95s must not be averaged.
13. **TTL:** Test a 2-second entry against real Couchbase using Awaitility and confirm the source document remains intact.
14. **Clock:** Test a custom stale window with `Clock.fixed`; explain why it does not expire Couchbase entries.
15. **Updates:** Update price and revision in a writer, evict post-commit, and verify subsequent reads load the new revision.
16. **Delete/unpublish:** Evict positive caches and test security guards before hits.
17. **Negative 404:** Create a product right after a cached `NOT_FOUND`, evict the marker, and measure stale 404 windows.
18. **Transactions:** Verify rollbacks retain cached entries under deferred eviction while commits execute eviction.
19. **Eviction failure:** Succeed on source commit yet time out eviction; verify error metrics and outbox/retry policies.
20. **Races:** Coordinate reader V1, writer commit V2 + evict, and reader put V1; verify stale repopulation.
21. **Hot keys:** Send 50 concurrent requests to one uncached key; compare source loads vs. misses and test `sync=true` if supported.
22. **Multi-pod:** Run 2–8 pods against one shared cache and compare per-pod counters with total source queries.
23. **Cold deploy:** Bump cache name v1 → v2, observe post-rollout QPS/hit ratios, and design bounded prewarming.
24. **SQL++:** Cache category summaries; toggle publish/category and verify old and new category keys invalidate.
25. **Cross-tenant:** Test identical SKUs across two tenants and an unauthorized caller; guarantee zero cross-tenant leakage.
26. **Codec mismatch:** Swap value transcoders in test, separate decode errors from misses/404s, and plan versioning.
27. **Outages:** Fail open on cache GETs while bounding source concurrency; measure p99, errors, and rollback readiness.
28. **Dashboards:** Build the 8 panels from Section 18 with sample sizes, lookup volumes, lag, and error alerts.
29. **Runbooks:** Simulate a 99% hit ratio accompanied by rising stale prices; write a correctness-first remediation runbook.
30. **Evaluation:** Compare caching vs. direct source KV reads on the same Couchbase cluster; recommend removing caches where they do not pay off.

### Self-Check Questions

1. What denominator defines cache hit ratio, and why are bypasses excluded?
2. Should cache errors count as misses when failing open? Why track separate metrics?
3. How do `Cache.get(key)` and `Cache.get(key, ProductCard.class)` differ for cached nulls?
4. Why can a 99% hit ratio coexist with stale prices?
5. Does Spring Boot guarantee `CouchbaseCacheManager` auto-registers cache hit/miss meters?
6. Can SDK KV GET metrics tell whether a call was a business cache hit or a source read?
7. Why can instrumenting only source method invocations not count all `@Cacheable` hits?
8. Which overloads and async semantics must a cache decorator handle to count accurately?
9. Can hit ratios from two cache names be summed naively without considering traffic mix?
10. How does `businessRevision` differ from Couchbase CAS and commit timestamps?
11. Why can an entry written 10 ms ago already be stale?
12. How does probing the source on every cache hit undermine caching?
13. Why must stale sampling report `UNKNOWN` separately alongside sample counts?
14. Does `REQUEST_PLUS` make cache hits fresher?
15. When `@CacheEvict` runs after a method, why must you still verify transaction commit timing?
16. Does transaction-aware eviction eliminate stale repopulation?
17. Why must TTL tests run against a real Couchbase server instead of only `Clock.fixed`?
18. Why must create/delete/unpublish and negative not-found flows be tested explicitly?
19. Which metrics should you inspect when a hot key expires and triggers a stampede?
20. Why must pod-level p95 latencies never be averaged into cluster p95?
21. When cache and source share a Couchbase cluster, when can caching fail to improve performance?
22. When hit ratio falls while error rate rises, in what order should you investigate?
23. When hit ratio is high yet stale-hit samples increase, is lengthening TTL the fix?
24. Why must security guards run prior to cache hits, and why must raw tenants/SKUs stay out of metric labels?

## Official References

- [Spring Data Couchbase — Caching](https://docs.spring.io/spring-data/couchbase/reference/couchbase/caching.html).
- [Spring Data Couchbase — `CouchbaseCacheConfiguration`](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/cache/CouchbaseCacheConfiguration.html).
- [Spring Data Couchbase — `CouchbaseCacheManager.Builder`](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/cache/CouchbaseCacheManager.CouchbaseCacheManagerBuilder.html).
- [Spring Framework — Cache API and `ValueWrapper`](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/cache/Cache.html).
- [Spring Framework — Annotation-based Caching, `sync`, `unless`, and eviction](https://docs.spring.io/spring-framework/reference/integration/cache/annotations.html).
- [Spring Framework — `CacheErrorHandler` Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/cache/interceptor/CacheErrorHandler.html).
- [Spring Framework — `TransactionAwareCacheDecorator`](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/cache/transaction/TransactionAwareCacheDecorator.html).
- [Spring Boot — Caching and Couchbase provider](https://docs.spring.io/spring-boot/reference/io/caching.html).
- [Spring Boot — Production-ready Metrics and instrumented cache libraries](https://docs.spring.io/spring-boot/reference/actuator/metrics.html).
- [Spring Boot — Actuator Endpoints and exposure security](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).
- [Micrometer — Cache Instrumentation](https://docs.micrometer.io/micrometer/reference/reference/cache.html).
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html).
- [Couchbase Java SDK — Metrics Reporting](https://docs.couchbase.com/java-sdk/current/howtos/observability-metrics.html).
- [Couchbase Java SDK — KV operations, expiry, and CAS](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html).
- [Couchbase Java SDK — SQL++ queries and query consistency](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html).

> **Version and scope note:** `CouchbaseCacheManager` behavior, `@Cacheable(sync=true)`, null/`Optional` handling, transaction-aware eviction, cache metrics auto-binding, Spring Actuator endpoints, and Micrometer naming depend on your pinned Spring Framework, Spring Boot, Spring Data Couchbase, and SDK versions. Compile, verify APIs, and test Java/PromQL snippets against your project's **test cluster**. This lesson was authored in **STEP 4**; **Content QA STEP 6**, Gradle builds, integration tests, and load tests were not executed in this worker scope.
