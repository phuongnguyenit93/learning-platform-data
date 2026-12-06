# Configuring TTL, Key Prefixes, and Serializers Per Cache Region

## 1. One `CacheManager` Does Not Mean All Data Shares One Policy

Suppose a Spring Boot e-commerce application serves three types of data:

- **Public catalog information** changes a few times a day and can be cached for around 30 minutes.
- **Product price details** change frequently and require tighter staleness control, cached for only 2 minutes.
- **Access permission information** must not return wrong results after revocation, requiring a very short TTL or bypassing standard cache-aside altogether.

If you configure a single 30-minute TTL across all regions, prices and permissions risk becoming stale. If you set 10 seconds across all regions, the database/origin API suffers unnecessary cache misses. Meanwhile, if all values are serialized with an unversioned default Java mechanism, a new deployment may fail to read entries written by the prior release. And a key prefix that does not distinguish application and environment can let two services accidentally share Redis keys.

Three decisions must be **separated yet designed together**:

1. **TTL/expiration:** How long is an entry considered valid under cache policy?
2. **Key prefix/namespace:** Which application, environment, version, and cache region does a key belong to?
3. **Serializer:** How are keys and values converted into bytes or objects, and are they compatible across deployments?

This lesson belongs to the **Spring Integration** chapter of the **DATA_CACHING** module. The module aims to reduce latency and origin load while controlling correctness, freshness, and capacity; practicing cache keys, TTL, eviction, invalidation, stampede prevention, distributed caching, Caffeine, Redis, and Spring Cache, then measuring operational impact.

After this lesson, you will:

- Understand the relationship among `@Cacheable`, `CacheManager`, cache regions, and physical keys in Redis.
- Configure **`RedisCacheManager` with per-cache-name `RedisCacheConfiguration`**, including TTL, prefix, and value serializer.
- Configure **`CaffeineCacheManager`** with distinct expiration/maximum-size rules per cache.
- Distinguish **key** serializers, **value** serializers, and DTO/schema contracts across rolling deployments.
- Design null/negative caching, region clearing, versioned namespaces, and safe migrations.
- Write integration tests verifying TTL, byte keys, serialization, eviction, startup behavior, and origin impact.

## 2. Architecture: From Spring Method Call to Provider Key/Value

```mermaid
flowchart TD
    A["ProductService.getView(tenant, sku, locale)"] --> B["Spring Cache interceptor"]
    B --> C["Select cache region: productViewV3"]
    C --> D["Build logical key via key / SpEL / KeyGenerator"]
    D --> E["CacheManager + Cache provider"]
    E --> F["RedisCache: key prefix + key serialization"]
    E --> G["CaffeineCache: object key in JVM"]
    F --> H["Redis stores key/value bytes + expiration"]
    G --> I["Caffeine holds object reference + expiration"]
```

Annotation example:

```java
@Cacheable(cacheNames = "productViewV3", key = "#p0 + ':' + #p1")
public ProductView findProduct(String tenantId, String sku) {
    return repository.loadView(tenantId, sku);
}
```

This call identifies the **logical region** `productViewV3` and the **logical key** computed by SpEL. Then:

- With **Caffeine**, keys and values are typically kept as Java objects in one JVM heap; Caffeine controls expiration.
- With **Spring Data Redis**, `RedisCache` typically builds keys from cache name + prefix + logical key, encodes key/value through serializers, and writes a TTL if configured for that region.

**Distinguish three names:** a Java method name is not automatically the cache name; a cache name is not automatically the full Redis key; and `key = ...` in an annotation is not automatically the entire byte key sent to Redis.

### 2.1. Logical Key vs. Physical Key Example

Suppose:

```text
cacheName       = productViewV3
logical key     = tenant-A:SKU-42
prefix function = name -> "commerce:prod:v3:" + name + "::"
key serializer  = UTF-8 string

Redis key:
commerce:prod:v3:productViewV3::tenant-A:SKU-42
```

This is an **illustrative contract**. Changing `StringRedisSerializer` to another serializer or changing the cache-name prefix changes the actual byte key. Verify against the real provider rather than inferring byte keys from logged strings.

### 2.2. Region as the Policy Unit

| Cache Region | Value | Example TTL | Prefix/Version | Example Serializer |
| --- | --- | --- | --- | --- |
| `productViewV3` | Tenant/SKU `ProductView` | 2 minutes | `commerce:prod:v3:productViewV3::` | Typed JSON `ProductView` |
| `catalogSummaryV2` | Public `CatalogSummary` | 30 minutes | `commerce:prod:v3:catalogSummaryV2::` | Typed JSON `CatalogSummary` |
| `promotionRuleV4` | Conditional `PromotionRule` | 30 seconds | `commerce:prod:v3:promotionRuleV4::` | Typed JSON `PromotionRule` |

These TTLs are **examples to illustrate configuration**, not universal defaults. Choose TTLs based on tolerable staleness, update frequency, miss cost, capacity, and invalidation mechanisms.

## 3. Spring Cache Does Not Provide TTL Directly in Annotations

`@Cacheable` mainly specifies **cache region, key, and conditions**:

```java
@Cacheable(
    cacheNames = "productViewV3",
    key = "#p0 + ':' + #p1",
    unless = "#result == null"
)
public ProductView getView(String tenantId, String sku) {
    return repository.loadView(tenantId, sku);
}
```

In the standard Spring Cache abstraction, **there is no standard per-entry TTL attribute on `@Cacheable`** equivalent to `ttl = "2m"`. TTL is governed by the cache provider's configuration and capabilities (Redis, Caffeine, etc.), or by a custom adapter with an explicit contract.

**Do not confuse:**

- `unless = "#result == null"`: skips caching null results after the method runs; **not a TTL**.
- `condition = ...`: decides whether caching applies to the call; **does not extend TTL**.
- `@CacheEvict`: deletes mappings per policy; **does not set expiration**.
- `@CachePut`: executes the method and updates the cache; on TTL-configured Redis caches, updating typically **starts a new lifetime** per the write policy.

To use different TTLs per region, configure **per-cache-name policies** instead of having controllers manually call `EXPIRE` after `@Cacheable`.

## 4. Distinguishing TTL, TTI, Invalidation, and Eviction

| Concept | When Does It Trigger? | Example |
| --- | --- | --- |
| **Time-to-live (TTL)** / expire after write | Measured from entry write/creation per provider | Value expires 120 seconds after put |
| **Time-to-idle (TTI)** / expire after access | Measured from last access on supported policies | Infrequently read entry is dropped after 5 minutes idle |
| **Explicit invalidation** | App knows the origin changed and deletes or bumps generation | After DB commit, invalidate the matching `productViewV3` key |
| **Size/weight eviction** | Provider removes entries to respect RAM budget | Caffeine `maximumSize`, Redis `maxmemory-policy` |
| **Version/fencing** | Rejects cached entries below current revision or generation | Refuse to publish revision 41 after revision 42 is known |

**TTL is not an absolute freshness guarantee.** A product price entry with a 2-minute TTL can become wrong 10 ms after a database price commit without invalidation. Conversely, raising TTL improves hit rates while widening the maximum stale window when invalidations fail.

### 4.1. Expiration Time Is Not Always Physical Cleanup Time

Redis may detect expired keys lazily on access or via background cleanup; Caffeine likewise performs maintenance. A key **no longer valid to return** may not be physically reclaimed at the exact microsecond TTL elapses. Never rely on raw key counts in metrics to assume entries are still readable.

## 5. Spring Data Redis Defaults: Know Them Before Tuning

Across many current Spring Data Redis versions, `RedisCacheConfiguration.defaultCacheConfig()` establishes common defaults such as:

| Aspect | Common Default Meaning | What to Verify |
| --- | --- | --- |
| TTL | No automatic expiration set per entry | Should a TTL be set to prevent keys living forever? |
| Null caching | May allow storing nulls via internal representation | Should nulls be blocked or handled by separate negative caching? |
| Key prefix | Prefixes by cache name, often `cacheName::` | Are app/environment/version isolated? |
| Key serializer | Usually string representation for keys | Are keys canonicalized and encoded consistently? |
| Value serializer | May default to JDK serialization | Is it safe, compatible, and inspectable? |

**Treat this as a reference baseline, not an immutable guarantee across every Spring Boot/Spring Data Redis version.** Auto-configuration, custom beans, classpath entries, and library versions can alter defaults. Never deploy assuming "the framework surely sets a 5-minute TTL" without inspecting the actual `RedisCacheManager` bean.

### 5.1. Why Not Leave Infinite TTL as the Default for Every Cache?

A region keyed by tenant, locale, and page can grow unboundedly as users access new combinations. Although Redis `maxmemory` evicts entries, relying on it delegates lifecycle control to memory pressure; the cache may evict hot entries to make room for cold keys that never expire.

TTLs bound lifetimes, though you still need:

- TTLs aligned with business freshness.
- Limits on capacity, key cardinality, and payload size.
- Invalidation on writes.
- Loader limits so synchronized TTL expirations do not trigger stampedes.
- Monitoring for `used_memory`, `evicted_keys`, hit/miss rates, and origin QPS.

## 6. Configuring Multiple Redis Cache Regions with `RedisCacheManager`

The following example intentionally uses **region-specific typed serializers**; domain classes `ProductView`, `CatalogSummary`, and `PromotionRule` are immutable application DTOs readable/writable by Jackson. Assumes a Spring Data Redis version providing the illustrated APIs.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Duration;
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.serializer.Jackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.RedisSerializationContext;
import org.springframework.data.redis.serializer.StringRedisSerializer;

@Configuration
public class RedisCacheRegionsConfig {
    private static final String PREFIX = "commerce:prod:v3:";

    @Bean("redisCacheManager")
    RedisCacheManager redisCacheManager(
            RedisConnectionFactory factory,
            ObjectMapper objectMapper) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .disableCachingNullValues()
                .serializeKeysWith(
                    RedisSerializationContext.SerializationPair
                        .fromSerializer(new StringRedisSerializer()))
                .computePrefixWith(name -> PREFIX + name + "::");

        RedisCacheConfiguration products = defaults
            .entryTtl(Duration.ofMinutes(2))
            .serializeValuesWith(jsonPair(objectMapper, ProductView.class));

        RedisCacheConfiguration catalog = defaults
            .entryTtl(Duration.ofMinutes(30))
            .serializeValuesWith(jsonPair(objectMapper, CatalogSummary.class));

        RedisCacheConfiguration promotions = defaults
            .entryTtl(Duration.ofSeconds(30))
            .serializeValuesWith(jsonPair(objectMapper, PromotionRule.class));

        return RedisCacheManager.builder(factory)
            .cacheDefaults(defaults.entryTtl(Duration.ofMinutes(5)))
            .withInitialCacheConfigurations(Map.of(
                "productViewV3", products,
                "catalogSummaryV2", catalog,
                "promotionRuleV4", promotions))
            .disableCreateOnMissingCache()
            .build();
    }

    private static <T>
    RedisSerializationContext.SerializationPair<T> jsonPair(
            ObjectMapper objectMapper, Class<T> type) {
        Jackson2JsonRedisSerializer<T> serializer =
            new Jackson2JsonRedisSerializer<>(
                objectMapper.copy(), type);
        return RedisSerializationContext.SerializationPair
            .fromSerializer(serializer);
    }
}
```

This configuration uses `StringRedisSerializer` for keys, typed Jackson JSON per value type, region prefixes, distinct TTLs, and rejects dynamically creating regions from typos. In real applications, inject the environment namespace from **validated deployment configuration** rather than hardcoding `prod` in source.

**Key details of the example:**

1. `cacheDefaults(...)` configures defaults for uncustomized caches; however, `disableCreateOnMissingCache()` prevents new cache names from being created dynamically. Typos in `@Cacheable(cacheNames=...)` will not silently create a region with an unintended TTL/serializer.
2. `withInitialCacheConfigurations(...)` maps each **cache name** to its `RedisCacheConfiguration`.
3. Calling `entryTtl(Duration)` on one region does not affect other regions.
4. `computePrefixWith` incorporates the region name so logical keys in `productViewV3` and `catalogSummaryV2` never collide.
5. Per-region `serializeValuesWith` ensures `ProductView` loaders do not try to deserialize using the `PromotionRule` serializer when properly configured.
6. `disableCachingNullValues()` avoids storing null as an ordinary hit; design negative caching separately if needed.
7. `ObjectMapper` must be configured for actual field types (Java time, records, `BigDecimal`, enums, controlled polymorphism). Typed serializers do not automatically keep DTOs compatible across schema changes.

### 6.1. Why Choose Typed Serializers in This Example?

When a cache region serves a single stable DTO type, typed JSON makes schema control easier than enabling global polymorphic typing across arbitrary Java classes.

Still, typed JSON **is not self-migrating across all changes**:

- Sharing a region key when a writer stores `ProductViewV2` and a reader expects `ProductViewV3` can be incompatible.
- Java time fields or sealed types may require dedicated Jackson modules/config.
- Renamed fields, new enum values, required fields, or missing defaults can break cache reads.
- Never consider JSON inherently safe just because it is "human-readable"; never construct dangerous classes from untrusted bytes.

In newer Spring Data Redis releases, serializer classes/APIs may evolve or be superseded; **preserve the typed/schema-bound principle while verifying APIs against your project's dependencies**.

### 6.2. Annotation Example Targeting the Right Region

```java
@Service
public class CatalogReader {
    private final CatalogRepository repository;

    public CatalogReader(CatalogRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheManager = "redisCacheManager",
        cacheNames = "catalogSummaryV2",
        key = "'home:' + #p0",
        unless = "#result == null"
    )
    public CatalogSummary homeCatalog(String localeTag) {
        return repository.loadHome(localeTag);
    }
}
```

Domain types and repository are assumed defined. The 30-minute TTL applies to `catalogSummaryV2` **even though the annotation specifies no TTL**. Likewise, methods targeting `productViewV3` receive 2 minutes and `ProductView` serialization.

### 6.3. Why Restrict Dynamic Cache Names?

If code misspells `"productViewV3"` as `"productViewsV3"`, a dynamically creating manager provisions a region using **default policies** instead of the intended policy. Consequences include:

- Wrong serializer for the data type;
- Longer TTL than intended;
- Uninvalidated key namespaces;
- Blind dashboards missing the typo region;
- Higher key cardinality and memory usage.

Restricting cache names makes such bugs **fail fast**, though it should only be enabled when region names are known ahead of time. If an architecture requires per-tenant dynamic cache names, enforce strict controls over namespaces, TTLs, region counts, and cardinality.

## 7. Key Prefixes: Avoiding Collisions Is Necessary

Multiple apps or environments may share a Redis instance. If two apps both store:

```text
productView::SKU-42
```

they can **read and overwrite** each other's data even when `@Cacheable` looks right at the method level. A key namespace should reflect required isolation boundaries:

```text
<application>:<environment>:<key-schema-version>:<cache-region>::<logical-key>

commerce:staging:v3:productViewV3::tenant-A:SKU-42
commerce:prod:v3:productViewV3::tenant-A:SKU-42
```

**Never share production and staging Redis for sensitive data relying solely on prefixes**: network isolation, ACLs, credentials, operational policies, and blast-radius limits are also required. Prefixes provide naming separation, not access control.

### 7.1. `computePrefixWith` and `prefixCacheNameWith`

Spring Data Redis offers different ways to customize prefixes:

```java
RedisCacheConfiguration base =
    RedisCacheConfiguration.defaultCacheConfig()
        .prefixCacheNameWith("commerce:prod:v3:");
```

With common defaults, this yields keys resembling `commerce:prod:v3:<cacheName>::<key>`.

When defining the full rule explicitly:

```java
RedisCacheConfiguration base =
    RedisCacheConfiguration.defaultCacheConfig()
        .computePrefixWith(cacheName ->
            "commerce:prod:v3:" + cacheName + "::");
```

**Do not append `cacheName::` twice across layers and create unintended double prefixes.** Write tests inspecting the **actual physical byte keys** produced by `RedisCache`, especially after changing prefix functions.

### 7.2. Why Not Rush to `disableKeyPrefix()`?

Disabling prefixes allows two regions with different payload types and the same logical key `SKU-42` to collide in Redis. Beyond corrupted reads, calling `cache.clear()` on one region can wipe a broader scope than intended depending on writer/clear behavior.

Only disable prefixes when you have a **verified, sufficiently partitioned alternative naming scheme**. For multi-region, multi-service setups, keeping cache-name prefixes is usually easier to govern.

### 7.3. Redis Prefix vs. SpEL `key` Content

```java
@Cacheable(cacheNames = "productViewV3", key = "#p0")
public ProductView getView(String sku) { ... }
```

Here `#p0` remains the **logical** key. When configuration adds `commerce:prod:v3:productViewV3::`, do not rewrite SpEL to `"commerce:prod:v3:..." + #p0` unless deliberately designed that way. Duplicating prefixes often causes key mismatches between reads and evictions.

### 7.4. Never Forget Business Dimensions in Keys

Region prefixes **do not automatically add tenant, currency, or locale**. If `ProductView` depends on tenant and locale, `key = "#sku"` still lacks key dimensions even with `commerce:prod:v3:`.

An example logical key produced by a `KeyGenerator`:

```text
tenant-A | SKU-42 | vi-VN | VND
```

Canonicalize/encode against delimiter collisions, use immutable keys, and enforce tenant authorization. Prefixes partition **region/environment/schema**, whereas logical keys partition **business inputs**.

## 8. Key Serializers and Value Serializers Have Distinct Jobs

| Component | Job | Common Bug |
| --- | --- | --- |
| Key serializer | Converts logical keys into Redis key bytes | Keys unfindable after deploy; region collisions; hard-to-debug characters |
| Value serializer | Converts DTOs into bytes and restores objects | Type mismatch, missing fields, JavaTime/record errors, deserialization risks |
| Cache prefix | Separates regions and namespaces | Apps/environments/schemas overwriting each other's keys |
| DTO schema | Defines structure and version compatibility | Newer app cannot decode older app's values |

**Every code path must use the exact same key serializer contract across get, put, and evict.** Writing with `StringRedisSerializer` and reading with `JdkSerializationRedisSerializer` turns the same logical key `SKU-42` into **different byte sequences**, causing perpetual misses and leaked keys.

### 8.1. Keep Key Formats Simple and Stable

```java
.serializeKeysWith(
    RedisSerializationContext.SerializationPair
        .fromSerializer(new StringRedisSerializer()))
```

Returning `String` from `KeyGenerator` keeps keys inspectable and compatible across releases. Never rely on arbitrary DTO `Object.toString()` as a serialization contract, since output can change across classes/versions or expose private data.

### 8.2. Why Do Values Need Stricter Policies Than Keys?

A `ProductView` value may contain `BigDecimal`, `Instant`, `List<Tier>`, enums, nullable fields, and nested DTOs. The serializer must understand **the entire data graph**. Avoid untyped `Map<String, Object>` across all regions relying on runtime casts in services, especially when multiple pods/versions share Redis.

### 8.3. JSON or JDK Serialization?

| Approach | Pros | Cons / Caveats |
| --- | --- | --- |
| JDK native serialization | Works with `Serializable` Java objects | Tight class/schema coupling, opaque bytes, security risks on untrusted data, poor interoperability |
| Typed JSON | Inspectable, explicit DTO schema, interoperable | Needs Jackson modules, versioning, type setup, parsing CPU |
| Generic/polymorphic JSON | Supports multiple subtypes in one region | Carries type metadata; needs strict allowlists to avoid deserialization exploits |
| Protobuf/Avro/CBOR or custom codecs | Compactness/speed/schema features per design | Requires schema tooling/registry and migration discipline |

**There is no universal "fastest and safest" serializer for all workloads.** Base the decision on DTO schemas, app versions, Redis access boundaries, observability needs, payload sizes, and realistic benchmarks.

## 9. Per-Region Typed JSON: Benefits and Boundaries

If `productViewV3` always stores `ProductView`, typed JSON is clean to configure:

```java
Jackson2JsonRedisSerializer<ProductView> productJson =
    new Jackson2JsonRedisSerializer<>(
        objectMapper.copy(), ProductView.class);

RedisCacheConfiguration productCache =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofMinutes(2))
        .serializeValuesWith(
            RedisSerializationContext.SerializationPair
                .fromSerializer(productJson));
```

**Strength:** on reads, the serializer knows the exact target type. You can write dedicated integration tests for `ProductView` and fail fast on malformed structures.

**Boundaries:**

- Not automatically compatible across all `ProductView` versions.
- If a single region holds multiple subtypes, use explicit **allowlisted** polymorphism/schemas.
- If DTOs are records containing `Instant`, configure the `ObjectMapper` with Java Time support.
- If `ProductView` holds mutable collections, JSON deserialization produces Java objects that may **still be mutable**; when promoting into Caffeine L1, ensure immutable snapshots or defensive copies.
- JSON stores readable fields; protect Redis with ACLs, TLS, network isolation, redacted logs, and strict operational access.

### 9.1. Never Enable Unrestricted Default Typing on ObjectMapper

Enabling global polymorphic default typing so `ObjectMapper` can "deserialize any class" expands the deserialization attack surface if an attacker can write bytes to Redis. Allow only explicitly validated schema types/allowlists and domain codecs; **never turn on permissive typing to patch deployment format errors**.

### 9.2. Each Cache Name Should Have One Value Contract

Never store `ProductView` today and `byte[]` or `Map<String, Object>` tomorrow in `productViewV3` without versioning. Identical key bytes decoded with an incompatible target type trigger runtime deserialization failures on every hit—potentially persisting for a long TTL.

For breaking type changes, create a new namespace/version, plan the rollout, and clean up old-region TTLs deliberately.

## 10. Caffeine: Configuring Expiration and Size Per Cache

Spring's Cache abstraction does not force every provider to share identical TTL semantics. Caffeine configures `expireAfterWrite`, `expireAfterAccess`, and `maximumSize`/`maximumWeight` per native cache.

Example registering two regions with distinct policies via `CaffeineCacheManager.registerCustomCache`:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.List;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CaffeineRegionsConfig {
    @Bean("caffeineCacheManager")
    CacheManager caffeineCacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager();
        manager.setAllowNullValues(false);

        // Declare known regions; prevent arbitrary dynamic cache names.
        manager.setCacheNames(List.of(
            "productViewV3", "catalogSummaryV2"));

        manager.registerCustomCache(
            "productViewV3",
            Caffeine.newBuilder()
                .maximumSize(5_000)
                .expireAfterWrite(Duration.ofSeconds(45))
                .recordStats()
                .build());

        manager.registerCustomCache(
            "catalogSummaryV2",
            Caffeine.newBuilder()
                .maximumSize(200)
                .expireAfterWrite(Duration.ofMinutes(10))
                .recordStats()
                .build());

        return manager;
    }
}
```

Shorter L1 TTLs here are **illustrative**; there is no universal rule that "L1 must always be shorter than L2". Values depend on invalidation, JVM capacity, staleness tolerance, and origin load.

**Caffeine differs from Redis in three key ways:**

1. Caffeine stores Java objects **by reference**; there is no default serialize/deserialize step as in Redis.
2. Caffeine manages expiration inside **one JVM** via clock/maintenance, whereas Redis server enforces Redis key expiration.
3. Caffeine on Pod A is independent of Pod B; deleting a Redis key does not automatically evict L1 across JVMs.

### 10.1. `expireAfterAccess` Is Not Default Redis TTL

Caffeine's `expireAfterAccess(5m)` keeps frequently read entries alive longer, whereas Redis `entryTtl(5m)` ordinarily counts from **write/update** and **plain `GET` does not extend TTL**.

To achieve time-to-idle in Redis, use a read path that updates expiration (e.g., Spring Data Redis versions supporting TTI via appropriate Redis commands) rather than assuming configuring any TTL gives both providers identical semantics.

## 11. Selecting a CacheManager When Both Redis and Caffeine Exist

An application may declare two `CacheManager` beans. Always specify **which manager serves which region** rather than relying on fragile bean-default assumptions.

Explicit selection example:

```java
@Cacheable(
    cacheManager = "redisCacheManager",
    cacheNames = "productViewV3",
    key = "#p0 + ':' + #p1"
)
public ProductView product(String tenant, String sku) {
    return productRepository.load(tenant, sku);
}

@Cacheable(
    cacheManager = "caffeineCacheManager",
    cacheNames = "catalogSummaryV2",
    key = "#p0"
)
public CatalogSummary catalog(String localeTag) {
    return catalogRepository.load(localeTag);
}
```

This assigns **one manager per method**; it does **not** create "read Caffeine L1, then fall back to Redis L2" simply because both beans exist.

### 11.1. `CompositeCacheManager` Is Not Automatically a Two-Tier Cache

`CompositeCacheManager` picks a single `Cache` from its list of managers in order/by region availability. It **does not automatically perform**:

```text
GET Caffeine L1 -> MISS -> GET Redis L2 -> MISS -> DB
while populating L1/L2 and handling cross-pod invalidation.
```

For true two-tier caching, implement a cache adapter with an explicit read-through/fill/invalidation contract or dedicated service orchestration; control consistency, single-flight, per-tier TTLs, and serialization.

### 11.2. Prevent Both Managers from Dynamically Creating Overlapping Regions

If both Redis and Caffeine managers dynamically create arbitrary cache names, a `CompositeCacheManager` may always resolve the region from the first manager; the app thinks it uses Redis with a 2-minute TTL while silently hitting default Caffeine. Declare regions explicitly, select managers deliberately, and verify which backend actually receives calls.

## 12. Null Caching, Missing Values, and Negative TTLs

Not finding a product can mean two very different things:

1. The origin **confirmed no record exists**.
2. The origin **failed to answer** due to timeout, connection failure, or load shedding.

If both turn into `null` and get cached, a transient origin failure becomes a cached "not found" served for minutes. Null-caching config must align with **domain semantics**.

### 12.1. Do Not Cache Nulls by Default Without a Negative Policy

```java
RedisCacheConfiguration products =
    RedisCacheConfiguration.defaultCacheConfig()
        .disableCachingNullValues()
        .entryTtl(Duration.ofMinutes(2));
```

In the service:

```java
@Cacheable(
    cacheManager = "redisCacheManager",
    cacheNames = "productViewV3",
    key = "#p0",
    unless = "#result == null"
)
public ProductView find(String sku) {
    return repository.findViewOrNull(sku);
}
```

Both null guards express the intent **not to cache absent results**. If the repository returns `null` on a DB timeout instead of throwing, that is a modeling bug: the cache manager cannot guess which `null` means "genuinely not found".

### 12.2. Negative Caching Helps, but Needs Its Own TTL

If requests frequently query non-existent SKUs, omitting negative caching hits the origin repeatedly. Design a dedicated region:

```text
cache region: missingProductV1
key: tenant + sku
value: MissingProductMarker (confirmed absent)
TTL: 15-30 seconds illustrative
```

**Rules:** write the marker only after an authoritative source confirms absence. When a record is created, invalidate its negative key after commit. Shorter TTLs shrink visibility lag for newly created items at the expense of more misses/origin load.

### 12.3. `Optional.empty()` Is Not Automatically a Portable Solution

Spring Cache unwraps `Optional` per framework rules. Still, serializers, cache managers, and absent-value handling differ across Redis and Caffeine APIs. Never assume `Optional.empty()` automatically round-trips as a negative entry with a custom TTL. Write integration tests on real providers, or use an **explicit marker DTO with its own schema** for a clear contract.

### 12.4. Negative TTL Does Not Replace Rate Limiting

An attacker can generate endless random SKUs:

```text
GET /products/unknown-001
GET /products/unknown-002
GET /products/unknown-003
...
```

Each unique key still misses even with negative caching. Combine validation, admission control, quotas, TTLs, and cardinality limits; caching never replaces origin protection.

## 13. How Redis TTL Behaves Across Writes, Reads, and Restarts

Suppose an entry is stored at `t0` with a 120-second TTL:

```text
t0       Cache put(K, V41) -> Redis stores key with expiration
t0+30s   Cache get(K)      -> ~90s remaining (expire-after-write TTL)
t0+90s   Cache get(K)      -> ~30s remaining
t0+120s  Key expires in wall time
t0+130s  Cache miss; loader may run again
```

**A plain Redis `GET` does not reset TTL.** When `@CachePut` or `Cache.put` overwrites an entry, per-region policy sets a fresh expiration from the new write, replacing the old value and restarting its TTL.

### 13.1. Inspecting TTL in Redis

These commands illustrate inspection when connected to the right Redis instance and key:

```redis
TTL commerce:prod:v3:productViewV3::tenant-A:SKU-42
PTTL commerce:prod:v3:productViewV3::tenant-A:SKU-42
```

Interpreting results:

| Result | Meaning |
| --- | --- |
| Non-negative integer | Remaining lifetime (seconds for `TTL`, milliseconds for `PTTL`) |
| `-1` | Key exists **with no expiration** |
| `-2` | Key does not exist at check time |

If a region configured with `entryTtl(2m)` reports `TTL = -1` after a verified cache put, investigate:

- Did the write actually go through that `RedisCacheManager`?
- Did manual `SET` code overwrite the key without setting TTL?
- Did the region config match the exact cache name?
- Did another service write the same physical key without expiration?
- Does the inspected key use the expected prefix, version, and serializer?

### 13.2. TTL Does Not Reset Across Redis Restarts

In Redis, expirations track absolute expiration timestamps. After downtime longer than the TTL, even if persistence restores RDB/AOF files, expired keys **are not revived with fresh TTLs**. This leaves the cache cold after recovery and can push traffic onto the origin.

**Successful persistence recovery does not guarantee a warm cache**; size the DB/API for cold caches and use bounded warmup plus single-flight.

## 14. Time-to-Idle (TTI) and Avoiding Misconfiguration

In Caffeine:

```java
Caffeine.newBuilder()
    .expireAfterAccess(Duration.ofMinutes(5))
    .maximumSize(1_000)
    .build();
```

This is an in-JVM **expire-after-access** policy: actively read entries stay cached longer.

In Redis, `entryTtl(Duration.ofMinutes(5))` **does not create TTI** despite similar naming. Refreshing expiration on reads requires a read path using an appropriate command or capability.

### 14.1. Redis GETEX and Spring Data Redis TTI Support

Redis versions supporting `GETEX` retrieve a value and update its TTL **in a single command**:

```redis
GETEX commerce:prod:v3:productViewV3::tenant-A:SKU-42 EX 300
```

Some Spring Data Redis versions offer `RedisCacheConfiguration.enableTimeToIdle()`, configuring `RedisCache` to refresh expiration on reads. **Verify your Spring Data Redis and Redis server versions** and ensure all read paths follow the same policy; other callers issuing plain `GET` will not extend TTL.

### 14.2. Why TTI Can Fail Freshness-Sensitive Data

If an entry is read continuously and each read adds another 5 minutes, it can live indefinitely after the origin changed if invalidation was missed. TTI preserves **hot entries** but does not guarantee freshness. For prices or permissions, pair it with **hard maximum age**, revisions/generations, or reliable invalidation.

### 14.3. TTI Makes Reads "Non-Read-Only"

Using `GETEX` mutates expiration metadata on reads. This affects:

- Write/replication load and read-replica routing;
- Command-type monitoring and Redis server cost;
- Entry lifetimes when multiple apps read the same key under differing policies;
- Ability to serve reads from read-only replicas (depending on topology and permissions).

Never randomly mix `GET` and `GETEX` readers expecting consistent time-to-idle semantics.

## 15. Per-Entry Variable TTL and Jitter

A fixed per-region TTL is usually enough and simple to test. Some caches need TTLs varying by:

- Product category or data risk tier;
- Return value: shorter negative cache, longer positive cache;
- Hard expiration timestamps dictated by an origin contract;
- Preventing synchronized expiration (*expiration herds*).

Modern Spring Data Redis versions provide dynamic TTL resolution (e.g., via a `TtlFunction` evaluated on entry creation/update, depending on API version). **Never mistake a fixed `entryTtl(Duration)` for a per-request re-evaluated expression.**

### 15.1. Adding Jitter Properly

An illustrative policy:

```text
Base TTL = 120 seconds
Jitter   = random 0 to 20 seconds
Entry creation TTL = 120 + jitter seconds
```

Jitter prevents 10,000 keys created together from expiring simultaneously. However:

- If the **hard freshness limit is 120 seconds**, positive jitter exceeds the bound; use bounded negative jitter or another distribution respecting the hard ceiling.
- Randomizing TTL per read creates unpredictable behavior when expire-after-write is intended.
- Deterministic hash-based jitter per key can be easier to test than pure randomness, while still choosing a suitable distribution.
- When changing key schemas/versions globally, jittered TTLs do not stop new keys from missing together—the origin still needs quotas.

### 15.2. Do Not Split TTL Updates Into Two Non-Atomic Commands

Never translate cached writes into:

```text
SET key value
EXPIRE key 120
```

assuming no failure occurs between commands. `RedisCache` writes values with TTLs per provider policy; in manual Redis code, prefer atomic commands like `SET key value EX 120` when semantics permit.

## 16. Serializers and Schema Evolution Across Rolling Deploys

This is one of the highest risks when **multiple Spring Boot versions share Redis**.

Suppose app A stores:

```json
{
  "sku": "SKU-42",
  "priceVnd": 1590000,
  "revision": 41
}
```

Then app B updates the DTO to:

```json
{
  "sku": "SKU-42",
  "currency": "VND",
  "amount": "1590000",
  "dataRevision": 41
}
```

If B tries to deserialize the old key into the new class without migration or compatibility mapping, errors happen **only on cache hits**:

```text
GET old cache entry -> deserialization exception
Service skips loader method because error occurred during cache read
Request returns 500 or falls back depending on CacheErrorHandler
```

Do not count on TTL clearing old entries quickly if TTLs are long or keys lack expiration. Deployment plans must address schemas.

### 16.1. Namespace Versioning Strategy

```text
App A:
  region = productViewV2
  prefix = commerce:prod:cache-schema-v2:

App B:
  region = productViewV3
  prefix = commerce:prod:cache-schema-v3:
```

During rolling deployments, both versions run concurrently without decoding each other's payloads. Trade-offs:

- App B starts **cold**, raising miss rates.
- V2 keys continue occupying RAM until TTL/cleanup.
- DB/API capacity must sustain loading both generations during transition.
- Writer invalidations may need to target both V2 and V3 while both serve traffic.

**Versioned prefixes solve representation compatibility, not freshness.** A V3 cache can still hold revision 41 when the DB is already at 42.

### 16.2. Backward-Compatible Reader Strategy

To avoid changing namespaces, use serializers capable of reading **both old and new formats** with migration logic, requiring:

1. Explicit schema identification (version field, header, or unambiguous format detection).
2. Tested old-to-new mapping preserving business semantics.
3. Writers emitting the canonical format.
4. Side-by-side testing across both app versions, including downgrades/rollbacks.
5. Cleanup of migrated keys to avoid keyspace bloat.

Use this only when reducing cold-start impact truly justifies the added complexity over versioned regions.

### 16.3. Standardizing ObjectMapper

Example DTO record:

```java
import java.math.BigDecimal;
import java.time.Instant;

record ProductView(
    String sku,
    BigDecimal priceVnd,
    long dataRevision,
    Instant updatedAt
) {}
```

If Jackson lacks support for `Instant`, caching/deserializing fails. In Spring Boot, copy an `ObjectMapper` already configured with the Jackson Java Time module for region-specific serializers so **global `ObjectMapper` settings are not unintentionally mutated**. Integration tests must exercise the real **`RedisCache`**, not merely call `objectMapper.writeValueAsString(...)` and assume cache compatibility.

## 17. Cache Clear: Key Prefixes Govern Deletion Scope

Example:

```java
@CacheEvict(
    cacheManager = "redisCacheManager",
    cacheNames = "productViewV3",
    allEntries = true
)
public void clearProductViewRegion() { }
```

`allEntries = true` clears the entire **cache region**, not just one SKU. On Redis, the provider finds and deletes keys matching the region's prefix. If prefix configuration is wrong or disabled, blast radius can be wide and unpredictable.

**Never assume region clearing is $O(1)$ in Redis across implementations.** Locating and deleting many keys may scan the keyspace or execute batches, incurring CPU/IO/network cost and triggering widespread cold misses.

### 17.1. `KEYS` vs. `SCAN` During Clear

Some `RedisCache` clear implementations match patterns using `KEYS`; on large keyspaces, `KEYS` can stall Redis by scanning synchronously. Some Spring Data Redis versions let the writer use batched `SCAN` to reduce per-step impact:

```java
import org.springframework.data.redis.cache.BatchStrategies;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.cache.RedisCacheWriter;

RedisCacheWriter writer = RedisCacheWriter.nonLockingRedisCacheWriter(
    connectionFactory,
    BatchStrategies.scan(1_000)
);

RedisCacheManager manager = RedisCacheManager.builder(writer)
    .cacheDefaults(redisCacheDefaults)
    .build();
```

`connectionFactory` and `redisCacheDefaults` are assumed beans/variables. `SCAN` support and behavior depend on driver (Lettuce/Jedis), topology (standalone/Cluster), and library version; verify against your runtime. `SCAN` runs across batches and **is not an atomic snapshot**: other clients can create or delete keys mid-scan.

### 17.2. Non-Locking Cache Writers and Clear Races

Non-locking cache writers can issue multiple Redis commands during `Cache.clear()`, while concurrent loaders continue populating keys in the region:

```text
T1: starts scanning old keys in productViewV3
T2: new loader PUTs key K
T1: batch-scans/deletes; K may be deleted or missed depending on timing
```

**Clear is not an automatic barrier against stale fills.** When retiring an entire cache generation before serving new traffic, consider:

- A new versioned region/prefix instead of clearing a hot keyspace.
- Generation markers checked at publish time.
- Read/write fencing by source revision.
- Controlled traffic cutover between generations.

In multi-pod distributed caches, clearing Redis L2 does not automatically clear Caffeine L1 across pods without dedicated invalidation/generations.

### 17.3. Evicting One Entry vs. Clearing a Whole Region

```java
@CacheEvict(
    cacheManager = "redisCacheManager",
    cacheNames = "productViewV3",
    key = "#tenantId + ':' + #sku"
)
public void invalidateProduct(String tenantId, String sku) { }
```

This deletes only **one logical key** computed by SpEL. If a product spans multiple locales or currencies, identify every affected key or structure keys/values to avoid unmanageable variant fan-out. Never mistake `allEntries` for "all translations of this one SKU".

## 18. Cache Updates and Database Transactions: Independent of TTL/Prefix

Suppose a service writes the DB and updates Redis:

```text
T1  UPDATE products SET price=1690000, revision=42
T2  Spring @CachePut/Cache.evict performs cache side effect
T3  DB COMMIT (or rollback)
```

If the cache updates **before the transaction commits** and the DB rolls back, Redis holds data that never existed in the origin. If the DB commits and Redis fails, stale entries survive until TTL expires.

### 18.1. Do Not Infer a Distributed Transaction from Colocated Annotations

Spring `@Transactional` does not automatically create XA/two-phase commits between a database and Redis/Caffeine. A transaction-aware cache manager can **defer supported cache operations until after commit**, yet still cannot guarantee DB commit + cache update cannot lose updates or roll back both sides.

To protect consistency:

1. Time invalidations **after DB commit** using transaction synchronization or after-commit listeners.
2. When invalidation events must not be lost, use a **transactional outbox** and idempotent consumers.
3. Guard against slow loaders using revision/generation fencing at publish time.
4. Treat TTL as a **final staleness backstop**, not the primary synchronization mechanism.

### 18.2. Different Serializers Do Not Fix Transaction Races

Switching from JDK serialization to JSON or changing `prefix` does not stop Redis from updating before DB commit. Short TTLs only shrink some stale windows; when business rules disallow stale reads immediately after writes, add explicit consistency mechanisms.

## 19. Redis Cluster and Prefixes: Partitioning Names Does Not Mean Same Hash Slot

In Redis Cluster, keys distribute across hash slots. A prefix like:

```text
commerce:prod:v3:productViewV3::tenant-A:SKU-42
```

separates namespaces but **does not force related keys for the same SKU onto the same slot**. When a Lua script or transaction operates atomically on multiple keys, they must satisfy slot/node constraints—typically via hash tags:

```text
product:{tenant-A:SKU-42}:entry
product:{tenant-A:SKU-42}:revisionFloor
```

Keys sharing `{tenant-A:SKU-42}` hash to the same slot. However, **never share a single hash tag like `{all-products}` across millions of keys** just to simplify scripting, as it funnels load onto one shard.

When combining `RedisCache` prefixes with `KeyGenerator` hash tags, test **actual physical key bytes**. An accidental `{...}` inside a prefix can pin an entire cache region to one slot.

### 19.1. Cache Keys vs. Metadata Keys

If adding Redis keys for revision floors, locks, generations, or auxiliary TTLs, plan namespaces and slots explicitly:

```text
commerce:prod:v3:product:{tenant-A:SKU-42}:entry
commerce:prod:v3:product:{tenant-A:SKU-42}:floor
commerce:prod:v3:product:{tenant-A:SKU-42}:lock
```

Do not assume `@Cacheable` knows about auxiliary metadata keys. A Lua/CAS adapter must manage its own contract and concurrency tests; Spring Cache only handles region/key reads and writes per provider.

## 20. Protecting Namespaces and Serializers Against Security Bugs

Three risks remain even with perfect TTLs:

**1. Reading another tenant's data.** If keys omit tenant or permission context, hits leak cross-tenant data. App/region prefixes never replace authorization checks.

**2. Deserializing untrusted data.** When Redis is shared with untrusted components or write access is compromised, permissive Java serializers or overly broad polymorphic deserializers introduce security vulnerabilities. Use typed DTOs, schema validation, restricted write access, ACLs/TLS, and disable open default typing.

**3. Leaking sensitive data in Redis keys/logs.** Keys containing raw emails, access tokens, or sensitive queries appear in traces, slowlogs, admin tools, and metrics. Use opaque scopes/IDs and appropriate data protection rules; hashing keys does not replace authorization.

| Protection Layer | Required Practice |
| --- | --- |
| Application | Authorize tenant/user before cache access; never let callers pick namespaces arbitrarily |
| Cache key | Canonical encoding, no tokens/secrets, all required dimensions included |
| Redis | ACLs, TLS, private network, environment isolation where needed |
| Serializer | Explicit allowed schemas/types; avoid arbitrary deserialization |
| Logs/metrics | Never tag/log full raw keys, payloads, or PII |
| Invalidation | Scope clears per region/environment; verify blast radius |

## 21. Measuring Hit Rate, TTL, Eviction, and Serializer Cost Per Region

A service-level dashboard showing only "95% Redis hit rate" can hide:

- `productViewV3` hitting 50%, generating 800 DB queries/s;
- `catalogSummaryV2` hitting 99.9%, dominating traffic and making totals look great;
- `promotionRuleV4` throwing serializer errors after a deploy, unmeasured separately.

Measure per **cache name / provider / service**, comparing deltas over consistent windows:

| Suggested Metric | Meaning |
| --- | --- |
| `cache_hits_total{cache=...}` / `cache_misses_total` | Hit ratio per region |
| `cache_load_total` / `cache_load_errors_total` | Real loader runs and origin errors on miss |
| `cache_deserialize_errors_total` | Readers failing to decode stored values |
| `cache_ttl_missing_total` | Sampled keys expected to have TTL yet showing `TTL=-1` |
| `cache_evictions_total` | Capacity policy removing entries |
| `cache_clear_total` | Region clears by authorized cause |
| `cache_key_bytes` / `cache_value_bytes` | Key/value sizes impacting RAM and network |
| `redis_commands_duration_seconds` | Redis latency, especially get/put/clear |
| `jvm_allocation_rate`, GC pauses | JSON encode/decode and DTO copy cost per hit |
| `db_origin_qps` / source p95, p99 | Are misses pushing load onto the origin? |
| `cache_revision_mismatch_total` | Hits failing required freshness |

These names are **design suggestions**, not all automatically emitted by Spring Cache/Redis/Micrometer. Never create metric labels per SKU, user ID, or raw key: cardinality will explode.

### 21.1. How Does TTL Affect Performance and Capacity?

Suppose 10,000 requests/s target a dataset with 95% hits:

```text
Miss rate = 5% -> 500 missed requests/s
Assuming 1 DB load per miss: ~500 DB loads/s

If a longer TTL raises hit rate to 99%:
Miss rate = 1% -> ~100 DB loads/s
```

This is a **hypothetical model**; stampedes, L1/L2 tiers, key distributions, and loader coalescing alter actual DB queries. Hit-rate gains can be large, yet never raise TTL past data freshness limits.

### 21.2. Serializers Can Shift Bottlenecks Without Changing Hit Rate

Two regions both achieve 99% hits, yet:

- Region A caches a 1 KiB DTO, JSON deserialization 0.1 ms;
- Region B caches a 500 KiB object graph, deserialization 5 ms with heavy allocations.

Numbers are **illustrative**, not benchmarks. Even at identical hit rates, CPU, GC, and network costs differ dramatically. Measure payload sizes, Micrometer timers, and profilers/JMH rather than counting Redis GETs alone.

## 22. Runbook When Changing TTL/Prefix/Serializer Configuration

| Change | Rollout Risk | Control |
| --- | --- | --- |
| Shorter TTL | Higher misses, sudden origin load | Load test, traffic ramp, single-flight, quotas |
| Longer TTL | Longer staleness, lingering keys | Invalidation/versioning, freshness metrics |
| Changed env prefix | Cold cache, old keys occupy RAM | Versioned namespaces, paced warmup, old TTLs |
| Prefix removed | Region/service key collisions | Avoid unless a tested alternative contract exists |
| Changed key serializer | New app misses old keys, evicts fail | Check byte keys, migration/versioning |
| Changed value serializer | Deserialization exceptions or wrong DTOs | Typed/schema/versioned rollout, canary integration |
| Negative caching enabled | Newly created records take time to appear | Short negative TTL, invalidate on create |
| TTI enabled | Hot keys live indefinitely | Hard freshness/version, measure write amplification |
| `allEntries=true` under high load | Cold-cache stampede | Narrower invalidation, generation/quota warmup |
| Caffeine L1 added | Cross-pod staleness, JVM RAM | L1 invalidation, TTL caps, version guards |

### Risk-Controlled Deployment Sequence

1. **Pre-deploy:** lock down per-region contracts, value schemas/versions, prefixes, and TTLs; verify in integration tests.
2. **Canary:** route a small traffic slice to the new release; watch deserialization errors, misses, DB QPS, and p99.
3. **Rolling:** keep old and new namespaces separate when schemas differ; invalidate both if needed.
4. **Warm-up:** rate-limit hot-set loading; avoid preloading the entire DB unnecessarily.
5. **Rollback:** verify older versions are never forced to decode incompatible new values.
6. **Cleanup:** let TTL reclaim most old keys or run bounded, verified namespace cleanup—never `FLUSHALL`.
7. **Post-deploy:** compare hits/misses, origin load, value sizes, serializer errors, and staleness against baseline.

**Never treat successful application startup as proof of serializer compatibility.** Errors often appear only on the first cache hit reading a key written by the previous version.

## 23. Per-Region Integration Testing

Verify TTLs, prefixes, and serializers against a dedicated test Redis instance, never production.

### 23.1. Testing TTL and Physical Keys in Redis

JUnit 5 + Spring Boot Test example, assuming `redisCacheManager` from Section 6 is loaded, `ProductView` matches Section 16.3, and test Redis uses the matching illustrative namespace:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.data.redis.core.StringRedisTemplate;

@SpringBootTest
class RedisRegionIntegrationTest {
    @Autowired
    @Qualifier("redisCacheManager")
    CacheManager manager;

    @Autowired
    StringRedisTemplate redis;

    @Test
    void productRegionHasTtlPrefixAndTypedJson() {
        Cache cache = Objects.requireNonNull(
            manager.getCache("productViewV3"));

        String logicalKey = "test-tenant:SKU-42";
        String physicalKey =
            "commerce:prod:v3:productViewV3::" + logicalKey;
        ProductView value = new ProductView(
            "SKU-42",
            new BigDecimal("1590000"),
            41L,
            Instant.parse("2026-12-05T03:00:00Z"));

        try {
            cache.put(logicalKey, value);
            assertTrue(Boolean.TRUE.equals(redis.hasKey(physicalKey)));

            Long ttl = redis.getExpire(physicalKey, TimeUnit.SECONDS);
            assertNotNull(ttl);
            assertTrue(ttl > 0 && ttl <= 120);

            String rawJson = redis.opsForValue().get(physicalKey);
            assertNotNull(rawJson);
            assertTrue(rawJson.contains("SKU-42"));

            ProductView readBack =
                cache.get(logicalKey, ProductView.class);
            assertNotNull(readBack);
            assertEquals(value.sku(), readBack.sku());
            assertEquals(value.priceVnd(), readBack.priceVnd());
            assertEquals(value.dataRevision(),
                readBack.dataRevision());
            assertEquals(value.updatedAt(), readBack.updatedAt());
        } finally {
            cache.evict(logicalKey);
        }
    }
}
```

**Never point integration tests at production Redis.** Use an isolated test instance/namespace, proper credentials, and cleanup. The `prod` prefix here merely matches the demo config; real projects should inject test namespaces via configuration.

Avoid `assertEquals(120, ttl)`: elapsed time between `put` and `TTL`, second-level rounding, and network delay make exact checks flaky. Checking `0 < ttl <= 120` is reliable. Reading back **via `Cache.get`** proves typed JSON deserializes into the DTO, not just that raw JSON contains the SKU string.

### 23.2. Testing TTL of `catalogSummaryV2`

Add to the same test class, assuming a `sampleCatalogSummary()` fixture exists:

```java
@Test
void catalogRegionHasIndependentTtl() {
    Cache cache = Objects.requireNonNull(
        manager.getCache("catalogSummaryV2"));
    String key = "home:vi-VN";
    String physical =
        "commerce:prod:v3:catalogSummaryV2::" + key;

    CatalogSummary fixture = sampleCatalogSummary();
    try {
        cache.put(key, fixture);
        Long ttl = redis.getExpire(physical, TimeUnit.SECONDS);
        assertNotNull(ttl);
        assertTrue(ttl > 0 && ttl <= 1800);

        CatalogSummary readBack =
            cache.get(key, CatalogSummary.class);
        assertNotNull(readBack);
        assertEquals(fixture, readBack);
    } finally {
        cache.evict(key);
    }
}
```

`assertEquals(fixture, readBack)` assumes value equality on the DTO; otherwise compare individual fields. Also assert `manager.getCache("productViewsV3") == null` when `disableCreateOnMissingCache()` is enabled to verify misspelled region names fail fast rather than silently falling back to default TTL/serializer.

### 23.3. Testing Nulls, Schema Errors, and Invalidation

```text
Test A:
  @Cacheable has unless="#result == null";
  cache sets disableCachingNullValues.
  Source returns null -> no new Redis key created.

Test B:
  Test writes malformed-schema JSON directly into test Redis,
  calls Cache.get(key, ProductView.class).
  Verify error handling; never fabricate valid-looking data.

Test C:
  New app reads value written by old app during rolling deploy.
  Verify compatible migration or separated version namespace.

Test D:
  Spring @CacheEvict called through proxy deletes exact physical key,
  leaving keys in other regions untouched.
```

**Never convert all deserialization exceptions into cache misses with unbounded DB fallbacks.** A region full of incompatible payloads can flood the origin and trigger a secondary outage; add error metrics, origin quotas, and fail-safe policies per business rules.

## 24. Testing Caffeine Expiration with a Fake Clock

Caffeine supports custom tickers so TTL tests do not need `Thread.sleep`:

```java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

@Test
void productL1ExpiresAfterWrite() {
    AtomicLong clock = new AtomicLong();
    Cache<String, String> l1 = Caffeine.newBuilder()
        .ticker(clock::get)
        .expireAfterWrite(Duration.ofSeconds(45))
        .maximumSize(100)
        .build();

    l1.put("tenant-A:SKU-42", "revision-41");
    assertEquals("revision-41",
        l1.getIfPresent("tenant-A:SKU-42"));

    clock.addAndGet(TimeUnit.SECONDS.toNanos(46));
    assertNull(l1.getIfPresent("tenant-A:SKU-42"));
}
```

This is a **native Caffeine** unit test and does not verify `@Cacheable` proxy interception. To test annotations, boot a Spring context and call the cache-intercepted bean.

### 24.1. Two Tiers of TTL Do Not Synchronize Automatically

```text
t0       L1 Caffeine + L2 Redis hold revision 41
t0+45s   L1 expires; Redis L2 may still HIT 41
t0+120s  Redis L2 expires absent new writes/TTI
```

If the database commits revision 42 at `t0+10s` and invalidation fails, **both tiers can remain stale**. You need an explicit version/invalidation contract, not merely a shorter L1 TTL than L2.

## 25. Failure-Test Matrix for TTL, Prefix, and Serializer Changes

| Scenario | What Must Be Verified |
| --- | --- |
| App A writes JSON V2, App B reads same prefix as V3 | B migrates cleanly or fails safely, never returning malformed objects |
| App B bumps prefix/region to V3 | B neither misreads V2 nor deletes V2 unintentionally |
| Rollback from B to A | A continues reading its valid namespace |
| Caffeine L1 holds mutable DTO | Mutating returned objects does not corrupt other requests |
| Clearing a large Redis region | Redis p99, DB miss spikes, and source quotas stay within limits |
| TTI enabled while another client uses plain GET | TTL behavior remains consistent across all read paths |
| DB commit followed by Redis outage | Invalidations replay and slow loaders are fenced |
| 20 pods switch namespaces together | Single-flight and rate/concurrency limits protect origin |
| Negative caching | Newly created records become visible per event/TTL expectations |
| Tenant A and B share an SKU | Zero collisions or cross-tenant leakage |

### 25.1. Canary When Changing TTL

```text
Baseline:
  productView TTL = 5 minutes
  hit rate = 98%
  DB origin = 100 queries/s

Canary:
  productView TTL = 1 minute
  hit rate may drop, DB QPS may rise

Decision:
  if freshness demands a shorter TTL, honor the requirement;
  add invalidation, single-flight, and source quotas.
  Never raise TTL merely to make dashboards look prettier.
```

Numbers are **illustrative**. Real workloads, hot-key skew, negative caching, jitter, Caffeine L1, and Redis L2 alter observed figures significantly.

### 25.2. Prefixes Containing Redis Cluster Hash Tags

```text
commerce:{all-products}:prod:productViewV3::SKU-1
commerce:{all-products}:prod:productViewV3::SKU-2
```

Both keys map to the same slot because of `{all-products}`. A namespace-clean prefix can still be **broken for load distribution**. Test slot distribution and avoid funneling all products onto one hot shard.

## 26. Policy Decision Table by Data Type

| Data Type | Illustrative TTL | Cache Region | Serializer | Invalidation / Notes |
| --- | --- | --- | --- | --- |
| Public catalog | 30 minutes | `catalogSummaryV2` | Typed `CatalogSummary` JSON | After publish; optional bounded warmup |
| Product details | 2–5 minutes | `productViewV3` | Typed `ProductView` JSON | After DB commit, with data revision |
| Tenant-specific pricing | 30–120 seconds | `priceViewV4` | Typed `PriceView` JSON | Key includes tenant, currency, tier |
| Negative product lookup | 10–30 seconds | `missingProductV1` | Typed marker | Confirmed absent only; evict on create |
| Search/filter results | Domain-dependent | `searchV2` | Query-scoped DTO/schema | Canonicalize filters, page/sort |
| Authorization/permissions | Very short or uncached | Explicit scope/version | Restricted typed DTO | Revocation needs stronger guarantees than TTL |
| Caffeine L1 hot products | 30–60 seconds | Per-JVM region | Immutable Java object | RAM-bounded, invalidation/generation |

**Never copy these table TTLs blindly into production.** Correct TTLs derive from staleness limits, miss cost, measured source capacity, access patterns, and invalidation reliability.

## 27. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "`@Cacheable` defaults to a 5-minute TTL." | TTL is governed by provider/region configuration, not a standard annotation attribute. |
| "One `RedisCacheManager` can only set one TTL." | Distinct `RedisCacheConfiguration` instances can be bound per cache name. |
| "An application prefix protects multi-tenant data." | Prefixes do not replace authorization or automatically add tenant to logical keys. |
| "SpEL `key` is the exact Redis key." | `RedisCache` typically prepends region prefixes and serializes keys to bytes. |
| "Redis GET automatically renews TTL." | Standard GET leaves TTL unchanged; TTI requires commands like `GETEX`. |
| "TTLs reset after a Redis restart." | Expiration tracks target expiry times; downtime does not grant fresh TTLs. |
| "Typed JSON stays compatible across DTO refactors." | Schema, enum, or field changes can break deserialization. |
| "Any JSON deserialization is safe." | Polymorphism and untrusted Redis bytes require strict type/class allowlists. |
| "Caffeine and Redis share identical object semantics." | Caffeine commonly holds references; Redis serializes/deserializes bytes. |
| "Declaring two `CacheManager`s gives working L1 + L2." | Requires an adapter implementing read-through, fill, and invalidation—not just composite lookup. |
| "Disabling prefixes merely saves a few bytes." | Can cause cross-region key collisions and broaden `clear()` scope. |
| "`allEntries=true` deletes all translations of one SKU." | It clears **the entire target cache region**. |
| "`SCAN` takes an atomic snapshot for clearing." | Keys can still be added or removed while scanning. |
| "Null means no record exists." | Timeouts and origin errors must be distinguished from confirmed absence. |
| "Changing namespaces is enough to stop staleness." | Requires invalidation, revision/generation fencing, and race handling. |
| "Lowering TTL doesn't affect the database." | Shorter TTLs can raise misses and spike origin QPS sharply. |
| "Changing key serializer won't break evictions." | Different key bytes cause get/evict to miss previously written entries. |
| "If the app starts up, old JSON will deserialize fine." | Errors often trigger only on a live cache hit. |

## 28. Self-Test Questions

**Q1.** An app handles catalog, product prices, and permissions. Why is a 30-minute TTL for all three likely wrong?

**Q2.** Does `@Cacheable(cacheNames="products", key="#p0")` automatically produce a physical Redis key equal solely to `#p0`?

**Q3.** Can we assume `RedisCacheConfiguration.defaultCacheConfig()` sets a 2-minute TTL for all caches? Why verify the actual `RedisCacheManager` bean?

**Q4.** How do you give `productViewV3` a 2-minute TTL and `catalogSummaryV2` a 30-minute TTL within one manager?

**Q5.** After switching key serializers from String to JDK serialization, why might `@CacheEvict` fail to remove previously written entries?

**Q6.** What does `StringRedisSerializer` do? Does it make `ProductView` immutable or schema-compatible?

**Q7.** What states do `-1` and `-2` from Redis `TTL key` represent?

**Q8.** A hot key is read continuously; how do expire-after-write and time-to-idle produce different lifetimes?

**Q9.** Why is TTI insufficient to protect freshness of prices or permissions if invalidation fails?

**Q10.** After a rolling deploy, new app instances try reading old JSON into a DTO with renamed fields. What two compatibility strategies can be used?

**Q11.** Why does `CompositeCacheManager` not automatically implement Caffeine L1 → Redis L2 → database?

**Q12.** Why can `@CacheEvict(allEntries=true)` on Redis spike database queries/s and Redis p99?

**Q13.** Should a Redis timeout be cached as `MissingProductMarker` like a confirmed non-existence?

**Q14.** What risk arises from a prefix with a shared hash tag `{all-products}` for all products in Redis Cluster?

**Q15.** Do `@Transactional` and `@CachePut` together create an atomic transaction across the database and Redis?

**Q16.** After lowering product TTL from 5 minutes to 1 minute, which metric groups must the dashboard monitor at minimum?

**Q17.** A `Cache.put` should set a 2-minute TTL, yet `TTL` on the physical key returns `-1`. Give three possible causes.

**Q18.** App A uses `RedisCache` with typed JSON, while App B uses `CaffeineCache` for the same region. How can `get` results differ in object reference/identity?

**Q19.** When writing TTL integration tests, why is `assertEquals(120, ttlSeconds)` flakier than a range assertion?

**Q20.** Why use versioned namespaces/schemas and canary deployments when changing a serializer in Redis shared across pods?

### Suggested Answers

1. Freshness and miss costs differ. Long TTLs make permissions stale; short TTLs overload catalog reads unnecessarily.
2. **Not necessarily.** `#p0` builds the logical key; `RedisCache` may prepend a region prefix and serialize it.
3. **No.** Provider defaults vary across versions and configurations; many Spring Data Redis setups configure no TTL by default. Inspect the live bean.
4. Create distinct `RedisCacheConfiguration` instances with `entryTtl(...)` per region and register them via `withInitialCacheConfigurations(...)`.
5. Previously written keys use different byte encodings than post-change evictions; old entries are missed.
6. Encodes **keys** as string bytes; it governs neither DTO immutability nor value schemas.
7. `-1`: key exists with no expiration. `-2`: key does not exist.
8. Expire-after-write expires regardless of reads; TTI extends lifetime on reads through supported paths.
9. Hot entries can keep renewing indefinitely after DB updates; hard freshness, invalidation, or versioning is required.
10. New versioned region/prefix, or migration/compatibility serializers supporting both old and new schemas, tested for both rollout and rollback.
11. Composite selects one manager/cache by region and order; it does not implement multi-tier fill/invalidation protocols.
12. Clearing scans/deletes bulk keys and induces mass simultaneous cache misses, risking origin overload.
13. **No.** Timeouts do not prove absence; handle as errors/bounded fallback.
14. Concentrates keys onto a single slot/shard, creating a hot shard and defeating sharding.
15. **No.** DB and Redis commit separately; use after-commit/outbox/versioning when required.
16. Per-region hit/miss, origin QPS/errors, Redis p99, API p95/p99, evictions, memory, and stale/version mismatches.
17. Manual writes outside cache manager without TTL; wrong manager/config selected; checking the wrong physical key; or dynamic cache name falling back to default policy.
18. Caffeine may return the **same object reference** until replaced; Redis typically deserializes bytes into a fresh Java object on each read.
19. Network/execution time ticks down TTL and Redis rounds seconds; asserting `0 < ttl <= 120` reliably checks the policy.
20. Multiple app versions may share keys concurrently; namespaces isolate formats and canaries surface deserialization/hit-rate/origin-load issues before full rollout.

## 29. Pre-Production Checklist

- [ ] Every region documents its **TTL, key prefix, serializer, null policy, and capacity limit**.
- [ ] TTLs are derived from freshness budgets and measured origin capacity, never copied from example values.
- [ ] Annotations target exact cache names and managers; tests catch misspelled regions.
- [ ] Prefixes include app/environment/schema version without replacing security or tenant authorization.
- [ ] Logical keys include tenant/locale/currency/permission scope whenever outputs vary by those dimensions.
- [ ] Key and value serializers are explicitly configured and consistent across read, put, and evict paths.
- [ ] Value schemas/types are explicit and required Jackson modules verified; unrestricted polymorphic typing is disabled.
- [ ] Deserialization tests verify compatibility with prior release formats across rolling upgrades and rollbacks.
- [ ] Namespace transitions include warmup plans and safe TTL/cleanup of legacy keys.
- [ ] Nulls and negative caches reflect only confirmed absence, with dedicated TTLs and invalidation.
- [ ] Redis TTL, Redis TTI, and Caffeine expire-after-access are never conflated.
- [ ] Real Redis integration tests verify physical prefixes, `TTL/PTTL`, JSON payloads, and deserialized readbacks.
- [ ] Caffeine expiration tests use fake tickers rather than `Thread.sleep`.
- [ ] Deserialization error and cache outage policies exist alongside origin fallback quotas.
- [ ] `allEntries=true` and region clears are strictly controlled to prevent DB stampedes.
- [ ] Redis Cluster hash tags and prefixes do not pin all keys onto a single slot.
- [ ] If combining Caffeine L1 + Redis L2, an explicit adapter handles coordination/invalidation/versioning rather than stacking CacheManagers.
- [ ] After-DB-commit invalidation uses outbox/replay/fencing where guaranteed delivery is required.
- [ ] Per-region dashboards track hit/miss, origin QPS, p95/p99, TTL anomalies, serializer errors, evictions, and memory.
- [ ] Rollback plans cover cold caches or schema read errors after changing serializers/prefixes.

**Conclusion:** In **DATA_CACHING**, configuring Spring Cache per region balances **freshness, latency, origin cost, and capacity**. `RedisCacheManager` with `RedisCacheConfiguration` assigns independent **TTLs, key prefixes, and value serializers** per region; Caffeine sets expiration and sizing per native JVM cache. Correct implementation demands separating **logical keys**, **physical Redis keys**, and **value schemas**, modeling nulls explicitly, versioning namespaces/serializers for rolling deployments, and never mistaking TTLs for invalidation or database transactions. Only by testing against real providers, bounding origin load, and preparing recovery paths for cold caches and serializer faults does each cache region cut latency without sacrificing correctness.
