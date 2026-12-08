# TTL, Key Prefixes, and RedisCacheManager Configuration

## 1. Cache Policy Covers Lifetime, Identity, and Format

An application adds `@Cacheable("products")` and sees data appear in Redis. That alone leaves three critical questions unanswered:

1. How long is an entry retained, and do reads extend its lifetime?
2. Could two environments or two methods write to the same key?
3. Can the application still read existing entries after changing a DTO or serializer?

`RedisCacheManager` creates Spring Cache instances backed by Redis. `RedisCacheConfiguration` defines the policy of a cache; `RedisCacheWriter` executes reads, writes, and cleanup according to configuration. Treat these components as a data and operational contract, not merely a bean to stop annotation errors.

This lesson uses Java 17 and APIs from the Spring Data Redis 3.5.x branch as the example baseline, with Jackson 2.x. When a project uses another Spring Data/Boot generation, pick APIs and serializers compatible with that project's dependency set. Never copy property names or snippets from one generation and assume they remain unchanged across all versions.

After this lesson, you will be able to configure default and per-cache TTLs, design key prefixes, select serializers, restrict cache names, distinguish TTL from TTI, and verify policies against real Redis.

## 2. Flow of a Call Through Spring Cache

```text
Call via Spring proxy
    ↓
@Cacheable: select CacheManager → select cacheName → compute logical key
    ↓
RedisCache: convert key to String, prepend prefix, serialize key/value
    ↓
RedisCacheWriter → connection factory → driver → Redis
```

On a cache hit, the cached method may not execute. On a miss, the method runs to produce a result, which is then stored per cache policy unless excluded by a condition.

`@Cacheable` has no standard parameter to specify per-annotation TTL directly. TTL is resolved by the provider/configuration or a suitable dynamic TTL policy. Prefixes likewise belong to how the provider builds physical keys, not to an inherent attribute of the Java method name.

Annotations take effect when caching infrastructure is active and calls pass through the corresponding interception path. In standard proxy mode, calling a cached method from inside the same object bypasses the proxy. Key generation rules and cache conditions are covered in [Spring Framework: caching annotations](https://docs.spring.io/spring-framework/reference/integration/cache/annotations.html).

A cache named `productById` in these examples is not a Redis Hash named `productById` holding all products. Each entry is typically a separate Redis String key formed by prefix plus logical key. The cache name lets Spring identify the policy group and namespace.

## 3. TTL Answers "When Does Cached Evidence Expire?"

TTL is the lifetime of an entry following a write with an expiration. With a 5-minute TTL:

```text
12:00:00 write entry → deadline around 12:05:00
12:02:00 read hit    → deadline does not change in normal TTL mode
12:04:00 rewrite     → may assign a new deadline around 12:09:00 per write policy
```

Important implications:

- A normal cache read hit does not extend the TTL.
- Rewriting an entry can refresh its expiration per configured TTL.
- Explicit deletion, eviction, or data errors can cause a cache miss before the expected TTL elapses.
- TTL is not a cap on total Redis memory usage.

Inspecting remaining lifetime in a test environment:

```redis
TTL local:catalog:v1:productById::42
PTTL local:catalog:v1:productById::42
```

`TTL` returns seconds; `PTTL` returns milliseconds. `-1` means the key exists with no expiration; `-2` means the key did not exist at the time of the check. A positive TTL is remaining time, not always equal to the configured value because time has elapsed. See the [TTL command](https://redis.io/docs/latest/commands/ttl/).

### 3.1. Do Not Use TTL to Promise Strong Consistency

A 5-minute TTL does not guarantee every reader sees database changes within 5 minutes under all conditions. A cache fill might read from a lagging replica, use a stale snapshot, or finish after a long processing delay and write stale data into cache.

How long stale data can be served depends on when source data was read, when the write landed, update/invalidation ordering, and read routing. TTL bounds a written entry under that model; if immediate freshness is required, use an invalidation/version protocol or read from the authoritative source.

### 3.2. No TTL vs. Zero TTL Must Be Understood per API

In Spring Data Redis 3.5.x configuration, `Duration.ZERO` represents an entry that does not expire automatically—not "skip caching" or "delete immediately." A dynamic TTL returning a duration shorter than one millisecond can also trigger persistent-entry behavior in the writer. Never return zero when the intent is to decline caching an already-expired result. Rules are documented in [TtlFunction of RedisCacheWriter](https://raw.githubusercontent.com/spring-projects/spring-data-redis/3.5.x/src/main/java/org/springframework/data/redis/cache/RedisCacheWriter.java).

To skip caching a result, use a condition or exclusion policy. To delete, use eviction. Keep the three intents—"do not write," "write without expiration," and "delete"—strictly separate.

## 4. Prefix and Logical Key Together Form the Physical Key

Example:

```text
Deployment namespace: local:catalog:v1:
Cache name:           productById
Separator:            ::
Logical key:          42

Redis key: local:catalog:v1:productById::42
```

Prefixes prevent collisions across caches and help scope cleanup operations. By default, the provider prefixes with the cache name followed by `::`; you can prepend a namespace or compute custom prefixes. See [CacheKeyPrefix](https://raw.githubusercontent.com/spring-projects/spring-data-redis/3.5.x/src/main/java/org/springframework/data/redis/cache/CacheKeyPrefix.java).

A real-world namespace often includes environment, service, and contract version, such as:

```text
prod:catalog:v1:productById::42
staging:catalog:v1:productById::42
prod:pricing:v1:productById::42
```

Prefixes do not replace ACLs, tenant isolation, or Redis resource isolation. An over-privileged Redis account can still access keys outside its prefix. Two environments sharing one instance also share memory and CPU capacity even if their keys never collide.

### 4.1. Include All Parameters Affecting the Result in the Logical Key

If product prices vary by tenant, currency, or locale, using only `productId` can serve data from another context. Keys must encode every input determining the output:

```text
productId=42, locale=vi-VN
productId=42, locale=en-US
```

Encode/escape values or use a well-defined key generator; concatenating arbitrary strings with `:` does not guarantee collision-free keys. Avoid relying on a mutable object's `toString()` as a long-term key contract.

Do not create a distinct cache name per user or per query just to hold context. That proliferates cache objects and metrics inside the JVM. Keep cache names finite and place variable identifiers in the logical key.

### 4.2. Beware of Prefixes in Redis Cluster

A prefix like `{catalog}:productById::...` places the same hash tag on every product, concentrating them all onto one slot. Never add curly braces merely to make keys look structured.

If multi-key same-slot operations are required, design hash tags around those data boundaries. Independent cache entries rarely need one cluster-wide shared tag.

## 5. Design Example: Two Caches for the Same DTO Type

Suppose an application has two read paths returning `ProductSummary`:

| Cache | TTL | Nulls | Illustrative Purpose |
|---|---|---|---|
| `productById` | 5 minutes | Do not cache nulls | Rarely changing product summary |
| `productBrief` | 30 seconds | Do not cache nulls | Summary path needing fresher refreshes |

Both caches share the same value schema and policy prefix. They share logical IDs, while the cache name keeps them from overwriting each other.

A simple DTO placed in its own Java file:

```java
public record ProductSummary(
    String productId,
    String displayName,
    long priceMinor,
    String currency,
    long revision
) {}
```

`priceMinor` is an integer in the smallest currency unit per the example's currency contract. Do not cache ORM entities with lazy relations or entire persistence object graphs simply because a serializer might attempt to traverse them.

TTL values in this lesson are illustrative parameters. Choose them from freshness requirements, source cost, update frequency, payload size, and actual miss load.

## 6. Explicit RedisCacheManager Configuration

This example uses Lettuce as the driver behind the connection factory and scan-based cleanup. The `RedisConnectionFactory` bean lives in infrastructure configuration; this class only creates the cache manager and never recreates clients per request.

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.BatchStrategies;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.cache.RedisCacheWriter;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.serializer.Jackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.RedisSerializationContext.SerializationPair;
import org.springframework.data.redis.serializer.StringRedisSerializer;

import java.time.Duration;
import java.util.Map;

@Configuration(proxyBeanMethods = false)
@EnableCaching
public class CatalogCacheConfiguration {

    @Bean("catalogCacheManager")
    RedisCacheManager catalogCacheManager(
            RedisConnectionFactory factory,
            @Value("${app.cache.namespace:local:catalog:v1}") String namespace) {

        if (!namespace.matches("[A-Za-z0-9:_-]+")) {
            throw new IllegalArgumentException("Invalid cache namespace");
        }

        Jackson2JsonRedisSerializer<ProductSummary> valueSerializer =
            new Jackson2JsonRedisSerializer<>(ProductSummary.class);

        RedisCacheConfiguration base = RedisCacheConfiguration.defaultCacheConfig()
            .entryTtl(Duration.ofMinutes(5))
            .disableCachingNullValues()
            .computePrefixWith(cacheName -> namespace + ":" + cacheName + "::")
            .serializeKeysWith(SerializationPair.fromSerializer(
                new StringRedisSerializer()
            ))
            .serializeValuesWith(SerializationPair.fromSerializer(
                valueSerializer
            ));

        Map<String, RedisCacheConfiguration> caches = Map.of(
            "productById", base,
            "productBrief", base.entryTtl(Duration.ofSeconds(30))
        );

        RedisCacheWriter writer = RedisCacheWriter.nonLockingRedisCacheWriter(
            factory, BatchStrategies.scan(1000)
        );

        return RedisCacheManager.builder(writer)
            .cacheDefaults(base)
            .withInitialCacheConfigurations(caches)
            .disableCreateOnMissingCache()
            .enableStatistics()
            .build();
    }
}
```

Key design choices in this configuration:

- Put shared TTL, prefix, and serializers into a shared `base`.
- Derive `productBrief` from `base` and override only its TTL, preserving all remaining policies.
- Declare cache names upfront and disallow creating undeclared caches.
- Select a non-locking writer and batched scan for clear operations.
- Enable statistics for cache-instance observability.

`RedisCacheConfiguration` is immutable per API design: builder-like methods return a new configuration instance. Calling `base.entryTtl(...)` does not mutate `base` elsewhere. Customization details can be checked in [RedisCacheConfiguration 3.5.x](https://raw.githubusercontent.com/spring-projects/spring-data-redis/3.5.x/src/main/java/org/springframework/data/redis/cache/RedisCacheConfiguration.java).

This setup is dedicated to `ProductSummary`; do not reuse that default configuration to store arbitrary Strings, Lists, or other DTOs. To support multiple types, configure per-cache serializers/schemas or pick an appropriate envelope contract.

## 7. Why Restrict Cache Names and Inherit Configuration Properly?

By default, a manager may create missing caches dynamically at runtime. If code typos `productsById` instead of `productById`, the manager could silently create a new cache using default settings rather than catching the naming error right away.

`disableCreateOnMissingCache()` stops the manager from creating undeclared caches. In the example, an annotation pointing to a misspelled name will fail to resolve on that manager, forcing a fix rather than silently spawning another namespace. Builder options are documented in [RedisCacheManager 3.5.x](https://raw.githubusercontent.com/spring-projects/spring-data-redis/3.5.x/src/main/java/org/springframework/data/redis/cache/RedisCacheManager.java).

Another common configuration mistake:

```java
Map.of("productBrief",
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofSeconds(30))
);
```

This standalone configuration does not automatically inherit prefix, serializer, or null policy from `cacheDefaults(base)`. It builds from the library's default configuration instead. Always derive via `base.entryTtl(...)` when the intent is only to change TTL.

Declaring a cache name in the manager also does not create an empty placeholder key in Redis. Seeing no keys before the first write is normal.

## 8. Specifying the Right Cache Manager on Methods

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductQueryService {
    private final ProductCatalog catalog;

    public ProductQueryService(ProductCatalog catalog) {
        this.catalog = catalog;
    }

    @Cacheable(
        cacheNames = "productById",
        cacheManager = "catalogCacheManager",
        key = "#root.args[0]",
        unless = "#result == null"
    )
    public ProductSummary findById(String productId) {
        return catalog.findSummary(productId);
    }

    @Cacheable(
        cacheNames = "productBrief",
        cacheManager = "catalogCacheManager",
        key = "#root.args[0]",
        unless = "#result == null"
    )
    public ProductSummary findBrief(String productId) {
        return catalog.findSummary(productId);
    }
}
```

`ProductCatalog` is the application's source query dependency, returning `ProductSummary` or `null` per this example's contract. Both methods must be invoked through the Spring bean/proxy for cache interception to apply.

`#root.args[0]` selects the first argument without relying on parameter names retained in bytecode. Identifiers must be non-null and validated at the request boundary.

With the example's default namespace, `findById("42")` writes key:

```text
local:catalog:v1:productById::42
```

When multiple managers exist, specify `cacheManager` or `cacheResolver` explicitly to avoid accidentally hitting a local cache or another manager. `cacheManager` and `cacheResolver` serve different roles; do not configure both on the same operation expecting them to merge.

## 9. Null Policy: Disallowing Nulls vs. Skipping Nulls

`disableCachingNullValues()` configures the cache to reject nulls. It does not turn annotations into "if null, silently skip all writes." That is why the example also adds `unless = "#result == null"` so null returns are never passed to the cache.

Calling `cache.put(key, null)` directly on a cache that disallows nulls can raise an error. Distinguish:

- No cache entry present.
- Entry representing a "not found" result.
- Redis error preventing reads.
- Deserialization or schema failure.

When negative caching is desired, model an explicit typed result such as `found=false` with an appropriate short TTL. Ensure the serializer handles its schema and invalidate it when the object is later created. Never use `null` to represent network errors, missing items, and permission denials alike.

You also cannot simply re-enable null caching without checking how the value serializer represents placeholders. A generic serializer and a DTO-typed serializer do not necessarily share the same null-placeholder contract.

## 10. Serializers Determine Readability Across the Next Deployment

The example uses UTF-8 keys and typed `ProductSummary` JSON. In the selected API branch, the Jackson serializer provides a constructor accepting the target class; see [Jackson2JsonRedisSerializer 3.5.x](https://raw.githubusercontent.com/spring-projects/spring-data-redis/3.5.x/src/main/java/org/springframework/data/redis/serializer/Jackson2JsonRedisSerializer.java).

Practical considerations:

- Generic types on a `RedisTemplate` do not control a separate `RedisCacheManager`'s serializers.
- Changing a cache serializer does not rewrite existing bytes in Redis.
- Renaming packages or classes on entities/internal types can break class-coupled formats.
- Even with typed JSON, adding, removing, or changing field types still requires schema compatibility rules.
- Never allow arbitrary payload-specified class names just to read mixed types.

For incompatible contract changes, introduce a `v2` namespace with clear rollout and rollback windows. Changing prefixes starts the new cache cold and can trigger a wave of misses; size database capacity and apply bounded warm-up plans.

Old keys do not vanish when a new manager adopts a new prefix. Keys with TTL expire on their old deadlines; keys without TTL require scoped cleanup under proper ownership. Never run `FLUSHDB` as a routine cache migration step if other data shares the logical database.

## 11. Default TTL and Dynamic TTL

A fixed cache TTL works well when all entries share the same staleness tolerance. Starting in Spring Data Redis 3.2, `RedisCacheWriter.TtlFunction` lets you compute TTL per logical key/value when the writer resolves policy.

Example spreading expiration between 240 and 300 seconds for a TTL-only cache without TTI:

```java
import org.springframework.data.redis.cache.RedisCacheWriter;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

enum ProductJitterTtl implements RedisCacheWriter.TtlFunction {
    INSTANCE;

    @Override
    public Duration getTimeToLive(Object key, Object value) {
        long seconds = ThreadLocalRandom.current().nextLong(240, 301);
        return Duration.ofSeconds(seconds);
    }
}

// Configuration variant; replaces fixed TTL on the selected cache.
RedisCacheConfiguration jittered = base.entryTtl(ProductJitterTtl.INSTANCE);
```

This bounds the maximum at 300 seconds rather than adding jitter past 5 minutes when policy requires that ceiling. Jitter prevents batches of entries from expiring at the exact same instant, though it does not guarantee single-flight regeneration per key.

TTL functions must be fast, never make database/HTTP/Redis calls, and hold no unsafe request state in singletons. Account for `value` potentially being missing on certain provider read/load paths; never unconditionally cast `value` assuming every call provides a DTO.

If TTL derives from a business deadline that has already passed, never return `Duration.ZERO` to mean "do not cache." Block caching with a proper condition or custom adapter instead. When a hard absolute deadline must never be extended, verify every write and renewal path rather than merely subtracting two timestamps and passing a potentially zero duration into the function.

## 12. TTI: Reads Can Refresh Lifetime

TTI (Time-To-Idle) expires entries based on idle duration. Spring Data Redis supports similar behavior by reading and extending TTL together:

```java
RedisCacheConfiguration idleBased = base
    .entryTtl(Duration.ofMinutes(5))
    .enableTimeToIdle();
```

Example:

```text
12:00 write → expected expiry 12:05
12:04 read via TTI path → expected expiry 12:09
12:08 read via TTI path → expected expiry 12:13
```

This read path uses `GETEX`, requiring Redis 6.2 or later and matching command ACLs. Because `GETEX` both reads the value and modifies its expiration, Redis classifies it as a write command; do not treat it like a read-only `GET` when configuring ACLs or replica routing. See [GETEX](https://redis.io/docs/latest/commands/getex/).

TTI does not ensure data is reloaded every 5 minutes. An actively read entry can keep extending indefinitely and continue serving stale content unless invalidation or another freshness rule applies.

For consistent idle semantics, all access paths must share the same policy. A direct `GET` via `StringRedisTemplate` or CLI does not extend TTL, and a write without TTL can alter the entire contract. TTL/TTI behavior and limitations are documented in [Spring Data Redis: Redis Cache](https://docs.spring.io/spring-data/redis/reference/3.5/redis/redis-cache.html).

With a value-dependent TTL function, TTI reads may invoke TTL computation when the value is absent. Ensure your function behaves validly on that path rather than accidentally returning 0 and making the key persistent. Inspect `lookup` and TTL resolution in [RedisCache 3.5.x](https://raw.githubusercontent.com/spring-projects/spring-data-redis/3.5.x/src/main/java/org/springframework/data/redis/cache/RedisCache.java).

## 13. Spring Boot Configuration vs. Manual Manager Configuration

When using Boot's auto-configured manager, Redis cache properties can be set via configuration:

```yaml
spring:
  cache:
    type: redis
    cache-names:
      - productById
      - productBrief
    redis:
      time-to-live: 5m
      cache-null-values: false
      use-key-prefix: true
      key-prefix: "local:catalog:v1:"
```

This is an alternative approach for common settings, not a promise that YAML automatically applies to manually constructed managers. These default properties also cannot express the separate 30-second TTL for `productBrief` on their own.

With a Boot-created manager, a version-compatible builder customizer can add per-cache configurations. With a manually declared manager as shown in this lesson, bind configuration directly in the bean or read from an explicit config source.

Once an application declares its own `CacheManager` bean, auto-configuration conditions change. Editing `spring.cache.redis.time-to-live` without seeing TTLs change often means the active manager ignores those properties. [Spring Boot 3.5: Caching](https://docs.spring.io/spring-boot/3.5/reference/io/caching.html) explains auto-configuration and customization hooks.

`spring.data.redis.*` configures connectivity, whereas `spring.cache.redis.*` configures cache policy. Reaching the right Redis endpoint does not prove the right TTL or prefix is active, and setting cache properties does not prove the Redis provider is active.

## 14. Configuration Changes Do Not Retroactively Fix Existing Entries

Suppose the app ran with a 30-minute TTL and then deploys a 5-minute TTL. Existing entries can keep their prior deadlines until rewritten, refreshed, evicted, or expired under current mechanisms.

Distinguish:

| Change | Typical Impact to Consider |
|---|---|
| Changing TTL for new writes | New or rewritten entries adopt the new policy |
| Enabling TTI | Matching read paths can reset remaining lifetime |
| Changing prefix | Reads/writes move to a different namespace |
| Changing value serializer | New readers may fail to decode old bytes |
| Changing cache name | May create a different cache/namespace or fail if creation is disabled |

Do not blindly scan and rewrite TTLs across all keys during peak traffic just to align old entries with the new config. If deadline migration is mandatory, execute it in rate-limited, namespace-scoped batches while preserving true deadline semantics.

During rolling deployments, old instances may still write old TTLs or prefixes. Plan for the coexistence window instead of treating a single-instance deploy as an instant global data switch.

## 15. Deleting One Entry vs. Clearing an Entire Cache Have Different Costs

Deleting a known key is narrowly scoped compared to clearing an entire cache. `@CacheEvict(allEntries=true)` requires the provider to discover and clear matching keys; prefixes act as the critical boundary keeping unrelated groups untouched.

The example writer uses `BatchStrategies.scan(1000)`. That number is an illustrative batch size, not an absolute bound on duration or keys per scan cycle. Verify driver and topology support; the 3.5 guide notes differences in scan support between Lettuce and Jedis across deployment modes.

Scan-based clearing does not execute an atomic snapshot or pause concurrent writers. New entries can appear mid-clear. A non-locking writer lowers overhead, yet does not make multi-step operations or concurrent loads atomic; inspect [DefaultRedisCacheWriter 3.5.x](https://raw.githubusercontent.com/spring-projects/spring-data-redis/3.5.x/src/main/java/org/springframework/data/redis/cache/DefaultRedisCacheWriter.java).

Never disable prefixes on a shared keyspace without reviewing clear behavior. Overly broad clear patterns can wipe unrelated data. A locking writer likewise does not replace distributed single-flight loading per key or cross-system transactions.

## 16. Database Updates, Transaction-Aware Caching, and Invalidation

When the database is authoritative, the cache should reflect committed state. `RedisCacheManager` offers `transactionAware()` to coordinate supported cache operations with Spring transaction lifecycles.

This differs from `RedisTemplate.setEnableTransactionSupport(true)`, and it still does not create an atomic commit spanning the database and Redis. After the database commits, the cache call can still fail or the JVM can crash before running it.

For critical invalidations, state requirements explicitly:

- Accept bounded staleness and regenerate afterward.
- Persist invalidation/event intent durably via an outbox or equivalent relay.
- Use revisions to detect stale cached entries or reject late cache fills.
- Protect backing stores from miss storms after clears or prefix swaps.

TTLs do not immediately repair corrupted cache entries, and `transactionAware()` does not eliminate all races. Choose policies based on freshness requirements rather than toggling every option and assuming strong consistency.

## 17. Memory, Hit Rate, and Real Metrics

Finite TTLs can still consume significant memory when distinct key creation rates are high. With a distinct key write rate $\lambda$, average retention time $T$, and average entry size $b$, a rough capacity estimate is:

```text
retained entries ≈ λ × T
approximate data memory ≈ λ × T × b
```

This first-order model assumes steady rates and distribution; also account for metadata overhead, buffers, retries, large payloads, and non-cache keys. TTL does not cap instantaneous cardinality during traffic bursts.

Track hits/misses, read/write errors, latency, payload sizes, key counts/memory per namespace, evictions, and post-miss database load. A high hit rate does not prove data correctness; overly long TTLs or TTI can inflate hit rates while lengthening staleness.

`enableStatistics()` collects metrics per manager instance inside the application; it does not automatically aggregate across clusters or JVMs. Aggregate thoughtfully and avoid putting user IDs or full keys into metric tags.

When Redis fails, never blindly convert every exception into a miss without assessing whether the database can survive fallback traffic. Continuing without cache on errors may suit regenerable caches, provided you enforce rate limits and timeouts.

## 18. Practice Verifying Policies Against Real Data

Use a dedicated test environment and short TTLs for quick observation; never alter production settings merely for exercises.

1. Start the configured manager and invoke the method via a Spring bean to populate an entry.
2. Invoke the same ID again and confirm the backing source is not called on hit.
3. Inspect the actual Redis key and TTL via CLI or `StringRedisTemplate`.
4. Read again in standard TTL mode and confirm remaining TTL counts down rather than resetting.
5. Compare TTLs across two caches sharing the same logical ID.
6. Return `null` from the source and verify `unless` skips caching without raising a null-value error.
7. Misspell a cache name in a test call and confirm the policy rejects undeclared caches.
8. Switch the namespace in a separate test run, observing cache misses while old keys remain under prior deadlines.
9. Switch a test cache to TTI on a supported server and compare TTL after reads via cache vs. direct `GET`.
10. Feed a schema-mismatched payload to the reader and verify the error is classified rather than masked as valid data.

Example inspection commands, adjusting the key to your namespace:

```redis
TYPE local:catalog:v1:productById::42
GET local:catalog:v1:productById::42
PTTL local:catalog:v1:productById::42
```

Never use direct `GET` as final proof of TTI renewal: direct `GET` bypasses the cache provider. Observe `PTTL` before and after via the actual read path under test.

TTL tests should use bounded polling deadlines rather than asserting exact millisecond equality. Mocking the cache manager verifies call flow, not key bytes, serializers, or actual server expiration.

## 19. Quick Diagnostic Reference

| Symptom | What to Check |
|---|---|
| TTL is always `-1` | Persistent/zero configuration, another manager, or direct writes without TTL |
| TTL shorter than configured | Elapsed time, per-cache override, or another writer |
| Read hits increase TTL | TTI/`GETEX` enabled or custom renewing read path |
| Property changes leave old keys' TTLs unchanged | Existing entries were not rewritten; manual managers may ignore Boot properties |
| Misspelled cache names still succeed | Runtime cache creation is enabled or another manager was selected |
| Key has right ID but fails to read | Different prefix, serializer, cache name, logical database, or endpoint |
| Decode errors after deploy | New DTO/serializer incompatible with existing bytes |
| Clearing one cache affects another | Prefix/pattern or cache name lacks proper isolation |
| Database load spikes after prefix change | New namespace started cold; bounded warm-up needed |
| High cache hit rate yet stale data | TTL/TTI and invalidation do not meet freshness requirements |

## 20. Self-Check Questions

1. Does `cacheDefaults(base)` automatically inject its prefix and serializers into a per-cache configuration created from another default?
2. In the Spring Data Redis policy covered here, does TTL 0 mean skip caching or never expire?
3. What distinct roles do prefixes and logical keys play?
4. Why does `disableCachingNullValues()` usually need to pair with an annotation condition excluding null results?
5. Does changing configured TTL update all already-stored entries automatically?
6. Does TTI guarantee data is refreshed from the database on a fixed interval?
7. Why can dynamic per-user cache names increase JVM overhead even though Redis handles many keys easily?
8. Does `transactionAware()` make the database and Redis commit atomically together?

A complete `RedisCacheManager` configuration defines lifetimes, key construction, value schemas, and acceptable failure modes. When policies are declared per cache and verified against real keys and bytes, TTLs and prefixes become observable boundaries rather than hidden assumptions behind annotations.
