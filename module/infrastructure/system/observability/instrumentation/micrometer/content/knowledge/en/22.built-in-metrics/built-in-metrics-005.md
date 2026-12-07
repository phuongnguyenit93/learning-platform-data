# Monitoring Caches: Hit Ratio, Capacity, and Entry Eviction

Caches reduce latency and load on backing databases or downstream services by retaining results for reuse. Cache effectiveness depends on workload, storage policies, and how the application accesses keys. A cache with a low hit ratio can increase backend queries; a cache that grows continuously can exceed memory budgets; rapidly rising evictions can indicate that the working set exceeds capacity or that expiration policies are poorly tuned.

Micrometer provides binders to observe cache behavior. The baseline metric set typically includes hit/miss counts, current entry count, and evicted entry count. From hits and misses, you can calculate the hit ratio over a time window. Size indicates current entries if supported by the provider; eviction count shows how many entries were evicted under the cache's mechanisms. Read these measurements together and understand each cache provider's limitations.

## Objectives

After this lesson, you can:

- Explain common cache metrics produced by Micrometer binders.
- Enable cache provider statistics and register caches with a `MeterRegistry`.
- Calculate hit ratio and miss ratio from hits and misses over a time interval.
- Monitor current entry counts and eviction rates.
- Distinguish between eviction, expiration, invalidation, and explicit removal.
- Understand why some providers do not expose full size, miss, or eviction statistics.
- Integrate cache metrics with Spring Boot Actuator.
- Use metrics to evaluate cache effectiveness without introducing high tag cardinality.

## What Questions Do Cache Metrics Answer?

A cache typically needs to be observed across three dimensions:

1. **Access efficiency:** how many lookups return an existing entry (hit), and how many require loading or recomputing the value (miss)?
2. **Current capacity:** how many entries is the cache holding? Is this approaching the configured limit?
3. **Entry eviction:** how many entries has the cache evicted, and is the eviction rate rising abnormally?

Micrometer provides a common baseline metric set across many cache implementations. Some providers also expose provider-specific metrics such as load duration, eviction weight, transactions, or storage capacity.

| Canonical Meter | Common Type | Meaning |
|---|---|---|
| `cache.gets` | Function-tracking counter | Number of lookups, tagged with `result=hit` or `result=miss` |
| `cache.puts` | Function-tracking counter | Number of entries added according to statistics exposed by the provider |
| `cache.evictions` | Function-tracking counter | Number of evicted entries |
| `cache.size` | Gauge | Current or estimated entry count |
| Provider-specific metrics | Varies by provider | Load duration, eviction weight, storage capacity, or additional statistics |

Meters are tagged to identify the cache, typically including the cache name and potentially the `CacheManager` name. Exact names and tag sets depend on the binder, Spring Boot, and provider. Check the registry or Actuator endpoint to see the available tags.

### Understanding hits and misses accurately

- **Hit:** a lookup operation that finds a usable entry in the cache.
- **Miss:** a lookup operation that does not find an entry; the application typically must load data from the source or recompute it.
- **Hit ratio:** proportion of successful lookups out of total lookups over an interval.
- **Miss ratio:** proportion of failed lookups out of total lookups over an interval.

Formulas:

\[
\text{hit ratio} = \frac{\text{hits}}{\text{hits}+\text{misses}}
\]

\[
\text{miss ratio} = \frac{\text{misses}}{\text{hits}+\text{misses}}
\]

If there are 900 hits and 100 misses in the same interval, the hit ratio is 90% and the miss ratio is 10%.

Hit ratio should be calculated over a time window, such as 5 minutes, to reflect recent behavior. Using total hits/misses since process startup can mask recent degradation. Micrometer uses function-tracking counters for cumulative statistics; backends can compute their rate of change within each window.

## Micrometer Cache Binders

Micrometer includes binders for popular caches such as Caffeine, Ehcache, Guava, Hazelcast, and JCache. Spring Boot also provides auto-configuration to register metrics for caches compatible with your Boot version. Supported providers and level of detail vary by provider, Micrometer version, and Spring Boot version.

Current Spring Boot documentation lists Cache2k, Caffeine, Hazelcast, JCache, and Redis for cache metrics auto-configuration. Micrometer's direct binder list may differ—for example, including Ehcache and Guava. Always verify against the exact list for the integration your project uses; a provider appearing in Micrometer does not automatically mean Spring Boot auto-binds it in every version.

Binders extend the common model from `CacheMeterBinder`. A binder reads statistics from the cache provider and exposes cumulative values to the registry. Certain values may not be supported by a provider; in those cases, the corresponding meter may not be created or may lack useful measurements.

### Caffeine Example

Caffeine requires enabling statistics before building the cache. If `recordStats()` is omitted, hit/miss statistics may not be recorded and Micrometer cannot report accurate metrics:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.cache.CaffeineCacheMetrics;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

public class CacheMetricsDemo {

    public static void main(String[] args) {
        MeterRegistry registry = new SimpleMeterRegistry();

        Cache<String, String> cache = Caffeine.newBuilder()
            .maximumSize(10_000)
            .recordStats()
            .build();

        try {
            CaffeineCacheMetrics.monitor(
                registry,
                cache,
                "products"
            );

            cache.getIfPresent("p-100"); // miss
            cache.put("p-100", "Keyboard");
            cache.getIfPresent("p-100"); // hit
            cache.getIfPresent("p-404"); // miss

            System.out.println(
                "Hit count: "
                    + registry.get("cache.gets")
                        .tag("cache", "products")
                        .tag("result", "hit")
                        .functionCounter()
                        .count()
            );

            System.out.println(
                "Miss count: "
                    + registry.get("cache.gets")
                        .tag("cache", "products")
                        .tag("result", "miss")
                        .functionCounter()
                        .count()
            );

            System.out.println(
                "Size: "
                    + registry.get("cache.size")
                        .tag("cache", "products")
                        .gauge()
                        .value()
            );
        } finally {
            registry.close();
        }
    }
}
~~~

`CaffeineCacheMetrics.monitor(...)` registers meters for an existing cache and returns that same cache instance. It does not wrap the cache in a proxy or alter how the application invokes the cache. The binder reads statistics exposed by Caffeine.

In the example, the first two lookups are misses and the lookup after `put` is a hit. Caffeine tracks operations based on the API called; if your application uses loading caches, async caches, or other methods, verify exactly how the provider classifies a lookup.

If you prefer to construct the binder separately and call `bindTo(registry)`, you can use the `CaffeineCacheMetrics` constructor. The static `monitor` method is usually more concise when registering a single cache.

### CaffeineStatsCounter

Micrometer also provides `CaffeineStatsCounter` as an option to wire statistics directly into Caffeine's `StatsCounter`. This is helpful when you want Caffeine's stats mechanism connected to the registry right from cache construction. Pick one explicit instrumentation approach so the same cache is not registered twice.

## Cache Capacity: size Does Not Equal Bytes of Memory

`cache.size` typically represents the number of entries currently in the cache. By default, it does not report how many bytes of heap the cache consumes.

For example, two caches each holding 10,000 entries can have vastly different value sizes. A cache of country codes and a cache of large search result objects cannot be compared for memory consumption by entry count alone.

| Measurement | Meaning |
|---|---|
| Entry count | Number of items currently held by the cache |
| Maximum size | Configured entry count limit, if the provider uses entry-based bounds |
| Weighted size | Total entry weight under provider policy, if applicable |
| Heap/storage bytes | Actual memory or storage footprint; requires provider-specific metrics or external tools |

With Caffeine, `estimatedSize()` returns an estimated entry count. Size retrieval can be approximate depending on the implementation and update timing. For some distributed caches or JCache implementations, size may be unsupported or carry different semantics across providers.

Do not interpret a missing gauge or a constant zero as proving the cache is empty. Check provider documentation and actual runtime data before using size in alerts.

### Comparing size against capacity

If a cache has `maximumSize=10_000` and `cache.size` is around 9,500, the cache is near its entry limit. However, you can only compute percentage utilization when actual capacity is known and `size` shares the same semantics:

\[
\text{capacity utilization} =
\frac{\text{current entries}}{\text{maximum entries}}\times 100\%
\]

Do not apply this formula to weight-bounded caches when the size gauge counts entries. Nor should you apply it to caches without a hard limit.

## Eviction and Entry Removal Types

Eviction occurs when the cache automatically removes entries under its capacity management policy or algorithm. For instance, Caffeine may evict entries when exceeding maximum size/weight or when an expiration policy requires removing expired entries during maintenance.

Distinguish these operations:

- **Eviction:** the cache automatically removes entries under its management policy.
- **Expiration:** an entry exceeds its configured TTL/TTI; the provider may remove it immediately or during maintenance cycles.
- **Invalidation:** the application explicitly invalidates a key or group of keys.
- **Removal:** explicit deletion requested by the application or cache API.

Not all providers roll all of these operations into the same counter. `cache.evictions` does not necessarily equal the total number of entries removed for all reasons. If you need to distinguish expiration, invalidation, and removal, use provider-specific metrics or appropriate business instrumentation.

Eviction count is typically a cumulative counter. Measuring eviction rate over a window helps spot behavioral shifts:

- Rising evictions while size hits capacity and miss ratio climbs: the working set may exceed cache capacity.
- Rising evictions while hit ratio stays high: the cache may simply be rotating out infrequently used entries without hurting the workload.
- Rising evictions alongside load duration or backend latency: many requests may be forced to reload data.
- Sudden spike in evictions after deployment: check changes to maximum size, expiration, key distribution, or traffic.

High eviction rates do not automatically indicate misconfiguration. A bounded cache relies on eviction to stay within its capacity limit. Evaluate evictions alongside hits/misses, size, load latency, and backend query cost.

## Reading Metrics in Spring Boot

When using Spring Boot Actuator with a supported cache provider, auto-configuration can automatically register metrics for caches that exist at startup. Metrics are normalized at a baseline level and may include provider-specific statistics.

Example Spring Cache configuration using Caffeine:

~~~yaml
spring:
  cache:
    type: caffeine
    cache-names: products, product-details
    caffeine:
      spec: maximumSize=10000,expireAfterWrite=10m,recordStats
~~~

`recordStats` in the Caffeine spec enables statistics so the binder can read hits/misses. `cache-names` declares pre-created caches; auto-configuration can detect and bind them during startup.

A service can use the Spring Cache abstraction:

~~~java
@Service
public class ProductService {

    @Cacheable(cacheNames = "products", key = "#productId")
    public Product findProduct(String productId) {
        return productRepository.findById(productId)
            .orElseThrow();
    }
}
~~~

When the method is called with the same key, Spring Cache checks the configured cache. The binder observes the cache provider's statistics; it does not need to modify each annotated method.

### Caches created dynamically after startup

Spring Boot generally binds caches discoverable at startup. Caches created dynamically or programmatically after auto-configuration finishes may need explicit registration.

Spring Boot provides `CacheMetricsRegistrar` to bind compatible caches to the registry. The method remains `bindCacheToRegistry(cache, tags...)`, though its package may vary across major Spring Boot versions. Example:

~~~java
boolean bound = cacheMetricsRegistrar.bindCacheToRegistry(
    cache,
    Tag.of("tier", "runtime")
);
~~~

The return value indicates whether the cache is supported and bound successfully. Use the package import matching your project's Spring Boot version. For cache providers without a corresponding binder, integrate a Micrometer binder directly or write custom instrumentation.

## Inspecting Cache Metrics via Actuator

Spring Boot's metrics endpoint is useful for diagnosing registered meters. Example:

~~~bash
curl -s http://localhost:8080/actuator/metrics/cache.gets
~~~

The response provides the metric name, description, measurements, and available tags for drilling down. Inspect the tag list before querying a specific cache; tag keys may be `cache`, `name`, `cacheManager`, or others depending on configuration and provider.

Example querying by tag after confirming the actual tag key:

~~~bash
curl -s "http://localhost:8080/actuator/metrics/cache.gets?tag=result:hit"
~~~

You can use the caches endpoint to inspect cache managers and cache names:

~~~bash
curl -s http://localhost:8080/actuator/caches
~~~

The `metrics` and `caches` endpoints are for application diagnostics. In production, monitoring systems should ingest from registry exports such as Prometheus or OTLP rather than scraping diagnostic endpoints as a metrics backend.

## Calculating Hit Ratio and Miss Ratio in Prometheus

Assuming the cache binder exports `cache.gets` as counter `cache_gets_total`, tagged with `result=hit` or `result=miss`. Five-minute hit ratio:

~~~promql
sum by (cache) (
  rate(cache_gets_total{result="hit"}[5m])
)
/
sum by (cache) (
  rate(cache_gets_total{result=~"hit|miss"}[5m])
)
~~~

Miss ratio:

~~~promql
sum by (cache) (
  rate(cache_gets_total{result="miss"}[5m])
)
/
sum by (cache) (
  rate(cache_gets_total{result=~"hit|miss"}[5m])
)
~~~

The `cache` label name is illustrative only. With Spring Boot or another provider, the label name may differ; substitute according to actual endpoint and backend output.

Use `rate` to compute each counter's rate of increase over the window, then divide hit rate by total lookup rate. This gives the recent window's hit ratio rather than a cumulative ratio since application startup.

When there are no lookups in the window, the denominator is 0 and the expression may produce no usable value. Do not interpret no traffic as a 0% or 100% hit ratio. Dashboards may show no data; alerts should handle idle periods separately from high miss ratios.

### Counting eviction rate

Eviction rate by cache:

~~~promql
sum by (cache) (
  rate(cache_evictions_total[5m])
)
~~~

The result indicates entries evicted per second. It can be compared against lookup or put rates, keeping provider semantics and cache policies in mind.

### Monitoring size

If the provider exports `cache.size` as gauge `cache_size`:

~~~promql
cache_size
~~~

To compare against a fixed capacity of 10,000 entries:

~~~promql
cache_size / 10000
~~~

This expression is appropriate only when size is actually an entry count and configured capacity is 10,000 for that cache. When multiple caches have different capacities, use separate metrics/configurations to avoid applying the wrong constant across all of them.

## Meaningful Dashboards and Alerts

A cache dashboard should present quantities that can be interpreted together:

| Panel | Metric or Calculation | Question |
|---|---|---|
| Hit ratio | Hit rate / total lookup rate | Is the cache reusing data effectively? |
| Miss rate | Miss rate / total lookup rate | How often must data be fetched from the origin? |
| Lookup throughput | Rate of `cache.gets` | How many lookups is the cache receiving? |
| Current size | `cache.size` | How many entries is the cache holding? |
| Eviction rate | Rate of `cache.evictions` | How quickly are entries being evicted? |
| Load duration/failure | Provider-specific metric | Are misses slowing requests or failing loads? |

No single hit ratio threshold fits every cache. Caches holding stable reference data may expect a high hit ratio; caches storing query results by unique keys or short-lived data may have a low hit ratio by design.

Consider alerting when:

- Miss ratio exceeds a threshold over an interval with sufficient traffic.
- Eviction rate spikes simultaneously with miss rate or load latency.
- Size stays pinned near capacity while workload continues growing.
- Load failures increase or load duration exceeds target.
- Cache metrics disappear from the backend, indicating binder/provider or collection pipeline issues.

Prefer alerting on high miss ratio rather than low hit ratio when trying to detect increased backend load. However, both must account for zero-traffic periods. A rarely accessed cache should not fire efficiency alerts simply because hit ratio is undefined.

## Cache Cardinality and Tags

Cache name is a useful analytical dimension and typically has a bounded set of values. Additional tags should describe cache role or tier, such as `tier=local` or `purpose=product-catalog`, provided values are controlled.

Do not place the following into tags:

- Cache keys.
- User IDs or session IDs.
- Request IDs.
- Product IDs or order IDs.
- URLs or dynamic query strings.

Every new tag value can create a new meter ID/time series. Cache keys are typically vast in number; putting keys in tags explodes cardinality and can expose business data.

When multiple `CacheManager` instances exist, keep a tag identifying the manager to distinguish caches sharing the same name. Before adding a new tag, clarify the dashboard question it answers and estimate the total combinations.

## Limitations and Differences Between Cache Providers

Do not assume every provider exposes the exact same set of statistics:

| Statistic | Supportability |
|---|---|
| Hit count | Supported by many providers; semantics depend on lookup operation |
| Miss count | May be unavailable on some distributed caches |
| Put count | Some providers count only entries added via loading mechanisms; manual puts may not be counted |
| Eviction count | May not be supported by the provider or may not distinguish all removal causes |
| Size | May be an estimate, unsupported, or carry provider-specific semantics |
| Load duration | Typically a provider-specific metric where loading statistics exist |
| Eviction weight | Meaningful only for weight-based providers/policies |

For example, `CacheMeterBinder` documentation notes that `missCount`, `evictionCount`, and `size` may be absent if the implementation does not provide them. With Guava and Caffeine, put count does not necessarily count manual put calls; it reflects entries added via loading mechanisms per binder/provider semantics.

Some distributed caches cannot determine exact cluster-wide misses or sizes without incurring extra overhead. If a metric is missing, confirm whether the provider supports it before treating it as an instrumentation bug.

## Testing Instrumentation with SimpleMeterRegistry

You can test cache binders without a metrics backend:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.cache.CaffeineCacheMetrics;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

public class CacheMetricsTest {

    public static void main(String[] args) {
        MeterRegistry registry = new SimpleMeterRegistry();

        Cache<String, String> cache = Caffeine.newBuilder()
            .maximumSize(10)
            .recordStats()
            .build();

        try {
            CaffeineCacheMetrics.monitor(registry, cache, "products");

            cache.getIfPresent("p-1"); // miss
            cache.put("p-1", "Keyboard");
            cache.getIfPresent("p-1"); // hit
            cache.getIfPresent("p-2"); // miss

            double hits = registry.get("cache.gets")
                .tag("cache", "products")
                .tag("result", "hit")
                .functionCounter()
                .count();

            double misses = registry.get("cache.gets")
                .tag("cache", "products")
                .tag("result", "miss")
                .functionCounter()
                .count();

            if (hits != 1.0) {
                throw new AssertionError("Expected one hit but got " + hits);
            }
            if (misses != 2.0) {
                throw new AssertionError("Expected two misses but got " + misses);
            }
        } finally {
            registry.close();
        }
    }
}
~~~

This test verifies that the binder reads hit/miss statistics from Caffeine after enabling `recordStats()`. When using JUnit, convert the assertion checks to your framework's assertions so the test runner manages results.

To test eviction, construct a cache with a small maximum size, insert multiple keys, and trigger the provider's maintenance operation before reading eviction count. Eviction can run asynchronously or on maintenance cycles; do not assume the count updates synchronously immediately upon `put`.

`SimpleMeterRegistry` verifies instrumentation logic in-process. Separate integration tests are needed to confirm metric names, tags, units, and exported payloads on Prometheus or OTLP.

## Investigation Workflow When Cache Performance Degrades

When hit ratio drops or evictions climb, investigate in order:

1. **Verify telemetry:** are `cache.gets`, `size`, and eviction metrics present, updating, and carrying the expected tags?
2. **Check traffic:** did lookup rate spike or did distribution shift across caches?
3. **Check misses:** which cache saw rising misses, when did it start, and did backend/database load increase?
4. **Check size/capacity:** is the cache hitting maximum size/weight? Does the size gauge have the expected semantics?
5. **Check evictions:** are evictions driven by capacity limits, expiration, or another provider action?
6. **Check loads:** did load duration or load failures increase?
7. **Review configuration:** did TTL, maximum size, maximum weight, refresh policy, or key distribution change?
8. **Evaluate correctness:** does invalidation keep data sufficiently fresh? A high hit ratio does not prove data is always fresh.

Do not increase cache capacity simply because evictions rise. If the working set is huge, raising capacity can burn memory without meaningfully improving hit ratio. Measure impact on backend load, latency, heap, and data freshness before tuning.

## Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Hits/misses stay at 0 | Caffeine missing `recordStats()` or provider does not supply stats | Enable statistics before building cache; check provider support |
| Cache metrics missing | Cache not bound, created after startup, or incompatible provider | Check auto-configuration and explicit registration |
| Size is 0 despite cached data | Provider does not support size or metric has different semantics | Check provider docs and native API |
| Put count lower than `put` calls | Binder counts only entries added via loading mechanism | Verify provider semantics |
| Evictions rise while hit ratio is steady | Cache is rotating out entries no longer useful | Read together with miss rate, load latency, and capacity |
| Hit ratio shows no data | Zero lookups in window or missing hit/miss meters | Distinguish no traffic from collection failure |
| Dashboard has too many series | Dynamic tags or uncontrolled cache names | Use cache name and bounded tags |
| High hit ratio yet stale data | Invalidation/expiration misconfigured | Monitor freshness and test correctness separately |

## Takeaways

- Cache metrics provide visibility into lookup efficiency, current entry counts, and eviction rates.
- `cache.gets` typically carries `result=hit` or `result=miss`; compute ratios using rates over the same window.
- `cache.size` is an entry count or estimate, not memory bytes by default.
- `cache.evictions` reflects provider-reported evictions and does not necessarily include every expiration, invalidation, or removal.
- With Caffeine, enable `recordStats()` before building the cache.
- `CaffeineCacheMetrics.monitor(...)` registers meters for an existing cache without wrapping it.
- Spring Boot auto-binds compatible caches discovered at startup; dynamically created caches may require `CacheMetricsRegistrar`.
- Put, miss, size, and eviction statistics can vary or be unsupported across providers.
- Never use cache keys, user IDs, or request IDs as tags.
- Read hits/misses, size, evictions, load latency, and backend load together before changing capacity or TTL.

By combining hit ratio, size, and eviction metrics with lookup throughput and load duration, teams can evaluate whether a cache is genuinely offloading downstream systems or merely shifting cost to memory and entry refreshes. These measurements ground configuration decisions in the actual runtime behavior of the cache provider.

## References

- [Micrometer: Cache Instrumentations](https://docs.micrometer.io/micrometer/reference/reference/cache.html) — binders for Caffeine, Ehcache, Guava, Hazelcast, and JCache; calculating hit ratio over a time interval.
- [Micrometer Core: CacheMeterBinder API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/binder/cache/CacheMeterBinder.html) — common statistics, potential lack of size/miss/eviction support, and put count semantics.
- [Micrometer Core: CaffeineCacheMetrics API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/binder/cache/CaffeineCacheMetrics.html) — registering metrics for Caffeine and `recordStats()` requirement.
- [Spring Boot: Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — cache auto-configuration, supported providers, cache manager tags, and dynamic cache registration.
- [Spring Boot: Metrics endpoint](https://docs.spring.io/spring-boot/api/rest/actuator/metrics.html) — inspecting meter names, measurements, base units, and available tags.
