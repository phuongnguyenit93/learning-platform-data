# Cache Value Formats and Cross-Version Application Compatibility

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **logical cache key**, **physical document ID**, **cache value**, **serialized bytes**, and the format flags stored and returned by the Couchbase Java SDK.
2. Explain the chain **Spring Cache interceptor → CouchbaseCacheManager → CouchbaseCacheConfiguration → Transcoder/Serializer → Couchbase KV**, and how it differs from Spring Data entity converters.
3. Choose appropriate read-model DTOs for caching; avoid storing entities carrying CAS, mutable objects, objects containing secrets, or Java types that break decoding across upgrades.
4. Recognize compatible vs. incompatible JSON changes: adding/removing/renaming fields, type changes, `enum`, timestamps, monetary amounts, collections/generics, and class packages.
5. Configure `CouchbaseCacheConfiguration.valueTranscoder(...)` intentionally and consistently across instances; understand JSON/binary tradeoffs and the risks of Java native serialization.
6. Design **schema versions** for cache names, payloads, and keys; plan rolling/blue-green deployments, invalidation, TTLs, and fallbacks when older cache entries cannot be read.
7. Test round-trips with the real serializer, cross-version reads between old and new releases, multi-instance behavior, deserialization errors, security, and operational telemetry.

**Context:** The `SPRING_DATA_COUCHBASE` module teaches document mapping, repositories, `CouchbaseTemplate`, and SQL++, along with bucket/scope/collection design, indexes, TTL, CAS, transactions, and reactive APIs. In the **Caching** chapter, we use the Spring Cache abstraction to store **computed or read results** in Couchbase. Because cached entries can outlive a single application process across upgrades, **the cache value format is a cross-version contract**, not a private detail of current Java classes.

> **Core principle:** A cache hit is only useful when the entry **has the right identity, decodes cleanly, passes authorization, and remains valid for business use**. Cache entries are not the source of truth: when schemas diverge incompatibly, the safest path is a new cache name/version recomputed from source rather than coercing old bytes into the wrong type.

## 1. A Cache Entry Has Both Identity and Value

Suppose a catalog service stores source products in:

```text
Bucket: appdata
Scope: catalog
Collection: products
Source ID: product::tenant-42::P1001
```

Method `getCard("tenant-42", "P1001")` returns a DTO:

```java
public record ProductCardV1(
        String sku,
        String title,
        long priceCents) {
}
```

Spring Cache applies:

```java
@Cacheable(
    cacheNames = "catalog.product-card.v1",
    key = "#p0 + '::' + #p1")
public ProductCardV1 getCard(
        String tenantId, String sku) {
    // Read source, map to DTO.
    return loadFromSource(tenantId, sku);
}
```

A Couchbase-backed cache can store this copy in `appdata.cache.entries`. That entry comprises:

| Component | Example | Who Determines It? |
| --- | --- | --- |
| Cache name | `catalog.product-card.v1` | Read model architecture |
| Logical key | `tenant-42::P1001` | SpEL / `KeyGenerator` |
| Physical ID | `catalog.product-card.v1::tenant-42::P1001` | Cache provider, prefix, and key conversion |
| Value object | `ProductCardV1` | Application service |
| Encoded bytes | JSON or binary format | Configured `Transcoder`/serializer |
| Common flags | Marks JSON/binary/non-JSON | SDK transcoder |
| Expiry | e.g., 5 minutes | Cache configuration + Couchbase expiry policy |
| Source CAS | CAS on the `catalog.products` document | Couchbase source document, **not automatically included in cache entries** |

**Do not conflate them:** `@Document`/`@Field`/`@Version` are metadata used by Spring Data when mapping **source entities**. Spring Cache values are not automatically mapped by your repository's entity converter. Even inside the same Couchbase cluster, they can use distinct serialization pipelines.

### 1.1. A Cache Hit Is Not Necessarily a Human-Readable JSON Object

Couchbase Server can store both JSON and non-JSON/binary values. The database UI may display JSON entries neatly, yet that does not guarantee every cache entry is readable as a JSON document or shares the layout of `ProductDocument`.

In particular, entries written with a custom `Transcoder` can carry different format flags. Never read a cache entry with the raw SDK and blindly call `contentAs(ProductDocument.class)`, or edit cache entries through a business repository.

### 1.2. Encoding and Decoding Diagram

```mermaid
flowchart TD
    A["App invokes @Cacheable"] --> B["Spring CacheInterceptor"]
    B --> C["CacheManager.getCache(name)"]
    C --> D["CouchbaseCache"]
    D --> E["Key conversion + cache-name prefix"]
    E --> F["Couchbase KV get / put"]
    F --> G["Bytes + common flags"]
    G --> H["Transcoder"]
    H --> I["Java object / DTO"]
    I --> J{"Decodable and valid schema?"}
    J -- "Yes" --> K["Return cached result"]
    J -- "No" --> L["Handle decode error / version policy"]
    L --> M["Controlled: evict/reload from source"]
```

Always separate a **cache miss** (no entry exists) from a **deserialization failure** (an entry exists but fails decoding into the expected object). The latter indicates a compatibility or data issue and should never be silently masked as a business 404.

## 2. Key Conversion vs. Value Transcoding

`CouchbaseCacheConfiguration` separates two distinct option groups:

| Group | API / Component | Responsibility |
| --- | --- | --- |
| **Key** | `getConversionService()`, default converters, `prefixCacheNameWith(...)`, `computePrefixWith(...)` | Builds the physical document ID from logical key and cache name |
| **Value** | `getValueTranscoder()`, `valueTranscoder(Transcoder)` | Encodes/decodes **value bytes and format flags** |
| **Keyspace** | `collection("entries")`, factory scope | Target collection storing cache entries |
| **Expiry** | `entryExpiry(Duration)` | Cache entry retention window |
| **Null** | `disableCachingNullValues()` | Whether null values may be cached |

Spring Data Couchbase Javadoc documents default key converters for `String` and `SimpleKey`. However, key converters are **not** DTO value serializers. Changing key formatting causes mass misses; changing value transcoders causes decode errors on the **exact same key**.

### 2.1. Spring Data Entity Converters Are Not Cache Transcoders

Consider a mapped entity:

```java
@Document
@Scope("catalog")
@Collection("products")
public class ProductDocument {

    @Id
    private String id;

    @Field("display_name")
    private String displayName;

    @Version
    private Long version;
}
```

When saving via repository/Template, Spring Data honors `@Field("display_name")`, ID mapping, and CAS. When caching `ProductCardV1`, verify which field names the cache transcoder/serializer **actually** writes; never assume `@Field("display_name")` on the source entity controls the cached DTO's JSON.

Conversely, `@JsonProperty("title")` on a DTO (with Jackson) controls Jackson JSON serialization without changing the source document schema or CAS.

### 2.2. Generic Return Types Require Dedicated Testing

A method might return:

```java
List<ProductCardV1>
Map<String, ProductCardV1>
Optional<ProductCardV1>
Page<ProductCardV1>
```

At compile time, Java type erasure removes generic parameters at runtime. Without sufficient type metadata or an explicit target type, a serializer may decode `List<Map>` instead of `List<ProductCardV1>`. Never assume `List<ProductCardV1>` round-trips cleanly merely because `put` succeeded without errors.

Prefer a **stable typed wrapper DTO**, such as `ProductCardPageV2` holding the list and pagination metadata, instead of caching framework types like `PageImpl` whose internal fields can shift across framework versions.

## 3. Couchbase Java SDK Transcoders and Serializers

The Couchbase Java SDK uses a `Transcoder` to convert objects to `byte[]` plus common flags on KV writes, and back into objects on reads. For JSON, transcoders typically delegate to an underlying `JsonSerializer`.

Common SDK transcoders:

| Type | Purpose | Notes |
| --- | --- | --- |
| `JsonTranscoder` | JSON objects/strings/numbers and POJOs | Depends on JSON serializer, Jackson config, and target decode type |
| `RawJsonTranscoder` | Bytes or Strings that are already valid JSON | Does not map POJOs; caller owns JSON content |
| `RawStringTranscoder` | Non-JSON string values | Not identical to JSON strings (JSON includes quotes) |
| `RawBinaryTranscoder` | Raw binary payloads | Fields cannot be queried arbitrarily via SQL++ |
| `SerializableTranscoder` | Java objects implementing `Serializable` | Sensitive to Java classes, `serialVersionUID`, and deserialization risks |

The SDK typically defines a default JSON transcoder in `ClusterEnvironment`. However, `CouchbaseCacheConfiguration.valueTranscoder(...)` can override it **per cache**; when left unset, exact behavior depends on the running writer and SDK environment version.

**Never assume every cache entry is JSON or that Java serialization is always the default.** Inspect `getValueTranscoder()`, your SDK environment, how the writer invokes the transcoder, and run real read–write integration tests. SDK documentation clearly distinguishes `JsonTranscoder` from `SerializableTranscoder`; their wire formats are not interchangeable.

### 3.1. Why Switching Transcoders Breaks Older Entries

Suppose version A wrote cache entries with Java binary serialization, and version B switches to a JSON transcoder while keeping the **same cache name and logical key**:

```text
A: cache[key] = Java-serialized bytes + binary flags
B: cache[key] -> JSON decode via new serializer
                   |
                   +-> format mismatch / decode exception
```

Even when Java DTO classes look identical, the byte layout changed. Stay safe by separating cache names/prefixes or building a tested dual-reader. Never swap transcoders in the same keyspace during a rolling deployment without a migration plan.

### 3.2. Avoid Java Native Serialization as a Long-Term Wire Contract

Java object serialization binds tightly to class names, `serialVersionUID`, classpath contents, field types, and JVM compatibility. Furthermore, deserializing tampered bytes poses security risks.

In a distributed cache shared across services or languages, explicit-schema JSON or a schema-first format is much easier to govern. If you inherit legacy binary caches, enforce strict access controls, short TTLs, and a retirement plan; never deserialize untrusted bytes.

## 4. Spring Boot and `CouchbaseCacheManager`: Establishing the Value Contract

Enable Spring Cache and Spring Data Couchbase:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
    implementation 'org.springframework.boot:spring-boot-starter-cache'
    implementation 'org.springframework.boot:spring-boot-starter-web'
}
```

`spring-boot-starter-web` is only for REST examples; Spring Cache works in non-HTTP services.

Connection configuration:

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
    cache-names: catalog.product-card.v2
    couchbase:
      expiration: 5m
```

Enable interception:

```java
package com.example.catalog;

import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableCaching
public class CacheEnablementConfiguration {
}
```

Spring Boot auto-configures `CouchbaseCacheManager` when dependencies and Couchbase properties are valid. Never assume Couchbase is the active cache provider solely because Couchbase is your database; verify the active `CacheManager` bean and Spring proxy call paths.

### 4.1. Manual `CacheManager` Configuration with `valueTranscoder`

When you want to pin the JSON contract via a custom Jackson serializer, configure it on the **cache configuration**:

```java
package com.example.catalog.cache;

import java.time.Duration;

import com.couchbase.client.java.codec.JacksonJsonSerializer;
import com.couchbase.client.java.codec.JsonTranscoder;
import com.couchbase.client.java.json.JsonValueModule;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.cache.CouchbaseCacheConfiguration;
import org.springframework.data.couchbase.cache.CouchbaseCacheManager;
import org.springframework.data.couchbase.core.CouchbaseOperations;

@Configuration(proxyBeanMethods = false)
public class CatalogCacheValueConfiguration {

    @Bean
    CouchbaseCacheManager cacheManager(
            CouchbaseOperations operations) {

        ObjectMapper mapper = new ObjectMapper()
                .registerModule(new JsonValueModule())
                .configure(
                        DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
                        false);

        var jsonTranscoder = JsonTranscoder.create(
                JacksonJsonSerializer.create(mapper));

        var cacheFactory = operations
                .getCouchbaseClientFactory()
                .withScope("cache");

        var cardConfig = CouchbaseCacheConfiguration
                .defaultCacheConfig()
                .collection("entries")
                .entryExpiry(Duration.ofMinutes(5))
                .prefixCacheNameWith("app:catalog:")
                .disableCachingNullValues()
                .valueTranscoder(jsonTranscoder);

        return CouchbaseCacheManager.builder(cacheFactory)
                .withCacheConfiguration(
                        "catalog.product-card.v2", cardConfig)
                .disableCreateOnMissingCache()
                .transactionAware()
                .build();
    }
}
```

**Scope note:** This example uses Couchbase Java SDK `JsonTranscoder.create(JsonSerializer)` and `JacksonJsonSerializer.create(ObjectMapper)` with Jackson 2 present. If your project uses Jackson 3 / newer Spring Boot branches, select the matching SDK serializer rather than copying Jackson 2 imports blindly.

Key considerations:

1. `valueTranscoder(jsonTranscoder)` governs **encoding and decoding cache values** for this cache name. It does not change repository entity converters.
2. `FAIL_ON_UNKNOWN_PROPERTIES=false` lets v1 readers ignore fields added by v2; it **does not** automatically handle renames, type changes, or missing required fields.
3. The `ObjectMapper` passed to the SDK cache config is not automatically Spring MVC's `ObjectMapper`; it does not include `JavaTimeModule` or custom modules unless registered. Register and test modules when DTOs use `Instant`/`LocalDateTime`.
4. Never change key prefixes, value transcoders, and DTO schemas simultaneously without a rollout/versioning plan.
5. Scope `cache` and collection `entries` must pre-exist with proper RBAC permissions; `withScope` does not change buckets.
6. This is a **manual `CacheManager` declaration**, replacing Boot's auto-configured manager. If using a Boot builder customizer instead, apply the same policy there for your Boot version.

### 4.2. Verifying Configuration Before Writing Live Data

```java
var config = CouchbaseCacheConfiguration.defaultCacheConfig()
        .collection("entries")
        .valueTranscoder(jsonTranscoder);

assert config.getValueTranscoder() == jsonTranscoder;
assert "entries".equals(config.getCollectionName());
```

This only checks the Java configuration object; it **does not** prove `ProductCardV2` decodes properly through the cache reader. Add serializer unit tests and real `CacheManager` integration tests as shown later.

### 4.3. Key Transcoding and Value Transcoding Are Not Interchangeable

Choosing `JsonTranscoder` for cache values does not alter `SimpleKeyGenerator` or `cacheName::` prefixes. When misses result from key changes, fix the key contract. When keys match yet decoding fails, fix the value contract/version. Both produce distinct symptoms and should never be hidden behind `catch (Exception) { return null; }`.

## 5. Modeling Cache DTOs: Simple, Immutable, Minimal Framework Coupling

Example business source entity:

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

    @Version
    private Long version;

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

    public Long getVersion() { return version; }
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

Version 2 read DTO for caching:

```java
package com.example.catalog.cache;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;

@JsonIgnoreProperties(ignoreUnknown = true)
public record ProductCardV2(
        @JsonProperty("sku") String sku,
        @JsonProperty("title") String title,
        @JsonProperty("price_cents") long priceCents,
        @JsonProperty("currency") String currency) {
}
```

The DTO omits `@Id` and `@Version` because it is not a source entity. With Java 17+ and record-capable Jackson, immutable DTOs declare explicit schemas. Pinning wire names like `price_cents` lets you refactor Java property names intentionally without silently altering JSON field names.

**Never cache mutable `ProductDocument` entities and pass cached instances back to `save`:** across TTL windows or version hits, `@Version` CAS can be stale and fields may be missing. Mutations must reload fresh source documents with CAS/transactions.

### 5.1. `@Cacheable` Caches DTOs, Not the "Source of Truth"

```java
package com.example.catalog;

import java.util.NoSuchElementException;

import com.example.catalog.cache.ProductCardV2;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductCardReader {

    private final ProductRepository repository;

    public ProductCardReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
            cacheNames = "catalog.product-card.v2",
            key = "#p0 + '::' + #p1",
            unless = "#result == null")
    public ProductCardV2 readCard(
            String tenantId, String sku) {

        ProductDocument doc = repository
                .findById("product::" + tenantId + "::" + sku)
                .orElseThrow(() -> new NoSuchElementException(
                        "Product not found"));

        if (!tenantId.equals(doc.getTenantId())) {
            throw new SecurityException("Tenant mismatch");
        }

        if (!doc.isPublished()) {
            throw new NoSuchElementException(
                    "Product is not published");
        }

        return new ProductCardV2(
                doc.getSku(),
                doc.getTitle(),
                doc.getPriceCents(),
                doc.getCurrency());
    }
}
```

Remember:

- Cache hits **skip the method body**, including tenant and published checks. Place authorization guards before the cache proxy and invalidate whenever `published` changes.
- Key example `tenantId + "::" + sku` is only safe if both components are validated against delimiter collisions; production code should use canonical key encoding.
- `ProductCardV2` is a recomputable read model; if cache decoding fails, recover from the source document—never repair source documents from cached data.
- Methods with `@Cacheable` must be invoked via the Spring bean/proxy, never self-invoked.

## 6. Data Compatibility Rules: Beyond Java Class Names

Consider cache JSON value v1:

```json
{
  "sku": "P1001",
  "title": "Mechanical keyboard",
  "price_cents": 159900
}
```

Version 2 adds currency:

```json
{
  "sku": "P1001",
  "title": "Mechanical keyboard",
  "price_cents": 159900,
  "currency": "VND"
}
```

Cross-read compatibility matrix:

| Change from V1 to V2 | V1 Reader Reads V2? | V2 Reader Reads V1? | Analysis |
| --- | --- | --- | --- |
| Add optional field `subtitle` | Possible if unknowns ignored | Possible if optional/defaulted | Only after serializer testing |
| Add required field `currency` | V1 can ignore it | **Unsafe** if V1 lacks currency | Needs meaningful default or separate v2 cache |
| Rename `price_cents` to `price` | Can lose data | Can read wrong 0/null | Bump version or write bridge converter |
| Change units cents → major | Both may parse numbers | **Semantically broken** despite valid decode | Mandatory version bump; syntax tests aren't enough |
| `long` to `String` | Depends on serializer coercion | Depends on serializer coercion | Never rely on implicit coercion |
| Add new enum constant | V1 may throw exception | V2 can read | Use explicit unknown fallback if business allows |
| Rename Java package | Pure JSON usually unaffected | Binary Java serialization can break | Do not put class names in wire contract unless needed |
| Change `List<ProductCard>` to `Map<String, ...>` | Incompatible | Incompatible | Bump schema/cache name |
| Switch JSON transcoder to binary transcoder | Format/flags error | Format/flags error | Separate namespace or migrate |

**Compatibility is bidirectional:** During deployments, old and new instances coexist. Ask not only "can new code read old cache entries?" but also "can old code read new entries written by new code?".

### 6.1. Unknown Fields vs. Missing Required Fields

`@JsonIgnoreProperties(ignoreUnknown = true)` only handles **extra** fields encountered by a reader. It cannot synthesize `currency="VND"` when a payload omits a required field.

With a Java record:

```java
public record ProductCardV2(
        String sku, String title,
        long priceCents, String currency) {}
```

Depending on Jackson settings, if `priceCents` is missing, a primitive `long` can default to `0`. That is dangerous: **decoding succeeds yet serves a zero price**. Validate invariants after decoding or use immutable DTOs with explicit required-field validation and versioned cache names; never accept a missing wire field as a valid "0 price".

### 6.2. Renaming Java Fields While Keeping Wire Keys Stable

When refactoring `priceCents` to `amountInMinorUnits`, preserve the JSON property with `@JsonProperty("price_cents")` if the underlying semantics did not change. Conversely, if business semantics changed, bump the version/schema even if the wire key stayed the same.

**Field name stability ≠ field meaning stability.**

### 6.3. Money, Floating-Point, Timestamps, and Timezones

- Money: store integer `priceCents` or minor units paired with `currency`. Never convert casually to `double` and lose precision.
- Timestamps: use ISO-8601 strings or epoch values with explicit timezone and precision; never store timezone-less `LocalDateTime` assuming every node interprets it identically.
- Enums: plan unknown-value fallbacks; never encode business state as numeric ordinals like `status=2` when enum declaration order can shift.
- Decimals: with `BigDecimal`, verify string vs. numeric representation, scale/rounding, and equality semantics across serializers.
- Booleans/nullables: distinguish `false` from "field absent" to prevent silent defaults.
- Collections: clarify whether list order matters and whether serializers support your `Map` key/value types.

Verify all of these with **byte/value round-trip tests using the real serializer**, not merely Java getter unit tests.

## 7. Where Do Schema Versions Live and How Are They Used?

Three versioning layers serve distinct scopes:

1. **Cache name version:** `catalog.product-card.v1` → `catalog.product-card.v2`. Simplest way to isolate incompatible entries while two app releases run concurrently.
2. **Logical key version:** e.g., `v2.t.<tenant>.s.<sku>`. Needed when changing key canonicalization or adding output-affecting dimensions.
3. **Payload schema version:** a data field like `"schemaVersion": 2` or an explicit envelope. Helps readers detect/validate formats when one adapter handles multiple schemas.

Not every change requires bumping all three:

| Change | Cache Name | Logical Key | Payload Version |
| --- | --- | --- | --- |
| Tested backward/forward-compatible optional field | May keep | Keep | Bump if convention requires |
| Incompatible DTO change | **Bump** | May keep | **Bump** |
| Change in tenant canonicalization | Usually bump for isolation | **Bump** | Optional |
| TTL change 5m → 2m, schema unchanged | May keep | Keep | Not required |
| Switch JSON ↔ binary transcoder | **Bump** | May keep | **Bump** if using envelope |
| Change currency minor units to major units | **Bump** | Consider | **Bump** |
| Java package move with identical JSON wire schema | May keep if fully tested | Keep | Optional |

**Default recommendation:** Whenever compatibility is uncertain, bump the **cache name version** so old and new readers never misinterpret each other's payloads. Refilling a cold cache from the source is a bounded cost; serving wrong prices or cross-tenant data is unacceptable.

### 7.1. Self-Describing Envelope for Shared Read Models

When multiple apps read the same cache or an adapter handles migrations, wrap values in an envelope carrying schema version and source metadata:

```json
{
  "schemaVersion": 2,
  "tenantId": "tenant-42",
  "sku": "P1001",
  "cachedAtEpochMillis": 1795587600000,
  "sourceRevision": "opaque-revision-token",
  "value": {
    "title": "Mechanical keyboard",
    "price_cents": 159900,
    "currency": "VND"
  }
}
```

This is an **illustrative wire schema**. `sourceRevision` is a domain token; if populated from Couchbase CAS, never treat CAS numbers as timestamps or monotonic counters. Use CAS strictly for equality comparisons per contract rather than ordering revisions numerically.

Matching Java model:

```java
package com.example.catalog.cache;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;

@JsonIgnoreProperties(ignoreUnknown = true)
public record CachedProductCardV2(
        int schemaVersion,
        String tenantId,
        String sku,
        long cachedAtEpochMillis,
        String sourceRevision,
        ProductCardPayloadV2 value) {
}

@JsonIgnoreProperties(ignoreUnknown = true)
record ProductCardPayloadV2(
        String title,
        @JsonProperty("price_cents") long priceCents,
        String currency) {
}
```

**Java note:** Here `CachedProductCardV2` is a `public record` and `ProductCardPayloadV2` is package-private; in real projects place public types in separate files and ensure your Jackson version supports record constructors. This model **does not change Spring Cache's writer automatically**: to store the envelope, `@Cacheable` must return the envelope, or an adapter must wrap the DTO before `Cache.put`.

### 7.2. Validators at the Cache Read Boundary

Succeeding at JSON decoding is not enough. Validate:

- `schemaVersion` belongs to versions supported by the reader.
- `tenantId` and `sku` in the payload **match** the authenticated identity and requested key.
- `value` is non-null, prices are valid, and currency is allowed.
- `cachedAtEpochMillis` is neither absurdly in the future nor older than policy permits.
- If exact source revision freshness is mandatory, compare against the source (accepting the extra read cost) or rely on stronger invalidation guarantees.

Plain Java validator example:

```java
public final class ProductCardValidator {

    private ProductCardValidator() {}

    public static CachedProductCardV2 requireValid(
            CachedProductCardV2 cached,
            String tenantId,
            String sku) {

        if (cached == null || cached.schemaVersion() != 2) {
            throw new IllegalArgumentException(
                    "Unsupported cache schema");
        }
        if (!tenantId.equals(cached.tenantId())
                || !sku.equals(cached.sku())) {
            throw new SecurityException(
                    "Cache identity does not match request");
        }
        if (cached.value() == null
                || cached.value().priceCents() < 0
                || cached.value().currency() == null
                || cached.value().currency().isBlank()) {
            throw new IllegalArgumentException(
                    "Invalid cache payload");
        }
        return cached;
    }
}
```

*This validator targets an explicit adapter consuming `CachedProductCardV2`, not an automatic hook invoked by `@Cacheable`. Define business rules for whether zero prices are allowed. Cache value formatting does not enforce authorization; verify identity and permissions before cache hits.*

### 7.3. Payload Version Fields Do Not Make Spring Cache Decode Multiple Schemas Automatically

If the transcoder always decodes into `ProductCardV2.class` while stored bytes follow an incompatible v1 layout, decoding can fail **before** application code ever sees `schemaVersion`. A true dual-reader requires an adapter reading an intermediate representation like `JsonObject`/tree or raw bytes, branching on schema, and converting to the target DTO—far more complex than standard `@Cacheable`.

Therefore, **bumping the cache name on breaking changes** is usually more reliable and testable than teaching one cache to parse every legacy payload.

## 8. Nullables, `Optional`, Collections, and Surprising Types

### 8.1. Null Is Not the Same as a Cache Miss

Spring Cache distinguishes **no entry** from **an entry holding null** when supported by the provider. Spring Data Couchbase offers:

```java
CouchbaseCacheConfiguration config =
        CouchbaseCacheConfiguration.defaultCacheConfig()
                .disableCachingNullValues();
```

Javadoc notes that when null caching is disabled, calling `Cache.put(key, null)` can raise an error without deleting any prior entry. Use `Cache.evict(key)` to delete.

In annotations:

```java
@Cacheable(
    cacheNames = "catalog.product-card.v2",
    key = "#p0 + '::' + #p1",
    unless = "#result == null")
public ProductCardV2 findCardOrNull(
        String tenantId, String sku) {
    // Return null if source is absent.
    return findFromSourceOrNull(tenantId, sku);
}
```

`findFromSourceOrNull` is a hypothetical helper. If business logic throws 404 when absent, no value is returned to cache. Never convert a Couchbase timeout into null and cache it as "product does not exist".

### 8.2. `Optional` and Unwrapped Values

Spring Cache applies special handling to `Optional<T>`; in `@Cacheable.unless`, `#result` typically represents the **unwrapped contents** when present, while `Optional.empty()` maps to null for caching purposes.

```java
@Cacheable(
    cacheNames = "catalog.product-card.v2",
    key = "#p0 + '::' + #p1",
    unless = "#result == null")
public java.util.Optional<ProductCardV2> findCard(
        String tenantId, String sku) {
    return lookupSource(tenantId, sku);
}
```

*`lookupSource` is application-defined.* Integration tests should verify:

1. Cache miss with source data → populated `Optional`.
2. Cache hit with source data → matching `Optional` per method contract.
3. Missing source data → null/empty is not cached when policy forbids it.
4. Value serializer does not turn `Optional` into an unexpected POJO or `LinkedHashMap`.

### 8.3. Avoid Caching Complex Framework Objects Directly

Types like `PageImpl<ProductDocument>`, `ResponseEntity<?>`, `Flux<T>`, `InputStream`, domain objects with lazy references, or lifecycle-bound resource handles rarely make good cache payloads.

Safer alternative:

```java
public record ProductCardPageV2(
        int schemaVersion,
        int page,
        int size,
        long total,
        java.util.List<ProductCardV2> items) {
}
```

This DTO is independent of Spring Data's pagination implementation. If you only need a `Slice` without total count, do not fabricate a fake `total`. Explicit DTOs shield caches from framework upgrades shifting internal fields and keep contracts small.

### 8.4. Avoid Caching Mutable Objects Shared by JVM Reference

With in-memory caches, callers mutating a returned object can corrupt cached state for other callers. While a Couchbase-backed cache typically deserializes a fresh instance per read, never rely on that as a universal provider guarantee. Immutable DTOs/records and defensive copies remain best practice.

## 9. Rolling Deployment Workflow When Cached Data Outlives One Process

Real scenario: release A is running; release B adds fields and updates JSON mapping. Both may serve traffic concurrently for minutes or hours while sharing one Couchbase cache collection.

```mermaid
flowchart TD
    A["Running V1<br/>cache: product-card.v1"] --> B["Define DTO/Wire V2"]
    B --> C{"Can V1 safely read values written by V2?"}
    C -- "No or untested" --> D["Split cache name .v2"]
    C -- "Yes, tested bidirectionally" --> E["Can keep namespace if SLA permits"]
    D --> F["Deploy V2 canary"]
    E --> F
    F --> G["Monitor decode errors, hit/miss"]
    G --> H{"Will V1 rollback misread cache?"}
    H -- "No, v1/v2 isolated" --> I["Ramp up V2 traffic"]
    H -- "Risk exists" --> J["Revisit namespace design"]
    I --> K["No V1 readers left → TTL/cleanup V1"]
```

### 9.1. A/B Cross-Read Matrix

| Writer → Reader | V1 Reader | V2 Reader |
| --- | --- | --- |
| **V1 Writer** | Baseline must PASS | Test V1 payload under V2 decoder |
| **V2 Writer** | Test V2 payload under V1 decoder | Baseline must PASS |

On breaking changes, the two cross-version cells rarely both pass. That is why versioned namespaces exist—never reuse one key/cache name across incompatible schemas merely to reduce cold starts.

### 9.2. Versioned Cache-Name Rollout Example

```text
Release A:
  @Cacheable("catalog.product-card.v1")
  key: tenant-42::P1001
  value: ProductCardV1

Release B:
  @Cacheable("catalog.product-card.v2")
  key: tenant-42::P1001
  value: ProductCardV2

Same "cache.entries" collection, prefixed with cache name.
Result: two isolated physical entries.
```

Cost: during rollout, two copies live in the cache, new hit ratios start cold, and source load can increase temporarily. Benefit: zero cross-version payload decode crashes. Size source capacity for cold caches and prewarm hot keys if appropriate.

### 9.3. Rollback Must Be Planned Up Front

If B fails in production and traffic shifts back to A, A must still read v1 entries cleanly or reload from the source. If B overwrote v1 keys with incompatible JSON or binary payloads, rolling back to A will continue failing even though A's code never changed.

**Safe rollback invariant:** A new writer must never write incompatible payloads into an old namespace that active readers still consume.

### 9.4. Dual-Write / Dual-Read: Only with Clear Justification

Occasionally a service supports both v1 and v2 during transition. You can write both cache names or dual-read the old namespace to warm the new one, at the cost of extra complexity:

- The two entries can hold slightly different snapshots.
- Source updates must invalidate both v1 and v2.
- Dual-write does not create an atomic transaction across both cache entries.
- Dual-read/dual-write windows must be strictly time-boxed.
- Never build a "read old cache → convert → write v2" loop when v1 lacks required fields; load from the source instead.

**Never stack conflicting `@Cacheable` and `@CachePut` annotations on the same method** to fake dual-writes. Use explicit, tested orchestration or let the new cache warm naturally via miss → source load.

## 10. Migration: Adding Fields, Renaming, Switching Formats

Three primary strategies:

| Strategy | When to Use | Pros / Cons |
| --- | --- | --- |
| **Versioned cache name + cold refill** | Default for breaking changes | Simple, safe, no entry migration; adds source load |
| **Backward-compatible reader** | Adding optional fields or minor tweaks | Preserves hit ratio; requires bidirectional tests and validation |
| **Migrate-on-read adapter** | Source is extremely costly to recompute and schema transforms cleanly | Complex, error-prone on corrupt data, needs metrics |

### 10.1. Adding an Optional Field

V1:

```json
{"sku":"P1001","title":"Mechanical keyboard"}
```

V2:

```json
{"sku":"P1001","title":"Mechanical keyboard","subtitle":null}
```

If v1 readers ignore unknown fields and v2 readers tolerate missing `subtitle`, both versions can interoperate. Still, compatibility **depends on your mapper/serializer**; test with bytes produced by the actual writer.

### 10.2. Renaming Fields: Bridge Only When Equivalent

V1:

```json
{"sku":"P1001","displayName":"Mechanical keyboard"}
```

V2:

```json
{"sku":"P1001","title":"Mechanical keyboard"}
```

During migration, an adapter can check `title` and fall back to `displayName` if absent. If both appear with conflicting values, define an explicit precedence rule and emit metrics—never pick arbitrarily in silence.

For caches easily recomputed from source, bumping to namespace v2 is almost always simpler than maintaining migration adapters.

### 10.3. Switching from JSON to Binary Formats

If you switch to binary for payload size or speed, version the cache namespace; never write binary bytes to physical keys still read by JSON readers. Weigh operational costs including debugging visibility, tooling, cross-language interoperability, and library upgrades.

### 10.4. Migrating from Jackson 2 to Jackson 3

Upgrading Spring Boot/SDKs can switch Jackson major versions. Do not equate serializer Java class names with identical JSON wire contracts. Two serializers can produce **equivalent JSON** under matching rules, yet can also alter:

- Record constructor/deserialization behavior.
- Enum representations.
- Java Time modules and timezone formatting.
- Unknown-field / required-null handling.
- Numeric precision and polymorphic metadata.
- Naming strategies and custom annotations.

Maintain **golden JSON fixtures** for v1/v2 and run cross-read tests prior to rollout; when in doubt, bump the cache name version.

## 11. Cache Decode Errors: Should They Be Treated as Misses?

A cache decode failure **differs from an absent entry** and from a source-read exception. Safe handling steps:

1. Log cache name, expected schema version, error type, and a safe request ID; never log sensitive raw payloads.
2. Confirm the failure is deserialization, not an authorization or business error.
3. Only for **recomputable** read models, consider evicting the corrupt entry and reloading from source with bounded concurrency/retries.
4. If the source is also unavailable, return an appropriate error or approved fallback—never guess a DTO.
5. Never swallow `put`/`evict` errors unchecked: failed eviction after a source update leaves stale data behind.
6. Monitor metrics to spot decode storms caused by rolling deployments mixing incompatible nodes.

### 11.1. Spring `CacheErrorHandler`

Spring provides `CacheErrorHandler` to handle exceptions across `get`/`put`/`evict`/`clear` interception. Policies should match each operation:

| Cache Operation | Policy to Consider |
| --- | --- |
| `get` error on reloadable read-only data | May fail open to the method, emitting metrics |
| `put` error after method returned valid DTO | Emit metrics and let request return the valid result |
| `evict` error after source mutation | Alert/retry/reconcile; never silently ignore |
| `clear` error | Do not assume the entire cache cleared; verify scope |
| `get` error on sensitive data | Never bypass permission checks; fail per security policy |

**Caution:** Not every decode failure is guaranteed to surface cleanly inside `CacheErrorHandler.handleCacheGetError` across all frameworks/providers; exceptions can occur during interceptor type casting or consumer usage. Run integration tests on your target stack before claiming complete fail-open coverage.

### 11.2. Distinguish Cache Recovery Retries from Source Write Retries

When cache `get` fails to decode yet reading the source succeeds, rebuilding the DTO is straightforward. Conversely, if a source mutation times out, never retry writes blindly just because a cache step failed—transaction/CAS/idempotency rules govern source retries separately.

Never wrap both cache and repository calls in one `catch (RuntimeException e) { return null; }`, turning infrastructure failures into "product not found".

## 12. Serialization Security and Multi-Tenant Caching

Cached values can span multiple tenants and privilege levels. Key risks include:

1. **Missing tenant in keys** or unverified client-supplied tenant IDs causing cross-tenant hits.
2. **Validation/authorization placed solely inside `@Cacheable` bodies**, skipped on cache hits.
3. Cached DTOs retaining sensitive fields unnecessary for the response (cost price, personal email, tokens, internal roles).
4. Serialized bytes over-trusting class metadata embedded in payloads.
5. Using Java native object deserialization on potentially tampered data.
6. Enabling unrestricted Jackson polymorphic default typing across arbitrary subtypes, expanding attack surface.
7. Logging full payloads or physical cache keys containing PII, or losing redaction after refactors.

### 12.1. Avoid Unrestricted Default Typing

With JSON, allowing payloads to specify arbitrary Java classes to instantiate poses security risks if cache entries can be tampered with. Bind deserialization to concrete DTOs or explicit code-defined subtype allowlists—never enable unrestricted polymorphic default typing on untrusted inputs.

Couchbase KV flags indicate **data format**, not a cryptographic signature guaranteeing authenticity or business validity. Cache-collection RBAC and pre-hit authorization guards remain essential defenses.

### 12.2. Isolating Keys and Values by Tenant

Build cache keys from an authenticated tenant and all output-affecting parameters. When payloads also carry `tenantId`, adapters can cross-check it on read; however, Spring annotations do not invoke payload validators automatically unless you wrap them in an explicit layer.

**Tenant-isolated keys are necessary, yet insufficient to replace authorization.** Place guards in HTTP filters or authorized facades/services **in front of `@Cacheable` beans**.

### 12.3. Minimize Cached Payloads

- Cache only fields required by the UI/query consumer.
- Exclude passwords, access tokens, encryption keys, card numbers, and internal secrets.
- Cache PII only with explicit purpose, TTLs, RBAC, and deletion workflows.
- Never treat `Base64` encoding of logical keys as encryption.
- If a cache entry leaks cross-tenant data, rotate namespaces, invalidate, and follow incident response procedures rather than waiting out TTL.

## 13. TTL, CAS, and Consistency: Valid Schema Does Not Mean Fresh Value

A properly versioned cache value still goes stale without invalidation:

```text
10:00  Source price=159900
10:01  Cache ProductCardV2(price=159900), TTL=5 minutes
10:02  Writer uses CAS to update source price=149900
10:03  Reader hits V2 cache -> still returns 159900 if not evicted
```

Each mechanism covers a distinct boundary:

| Mechanism | Guarantees | Does Not Guarantee |
| --- | --- | --- |
| Value schema version | Decodes matching structure and semantics | Freshness relative to source |
| Cache name/key version | Isolates breaking changes across namespaces | Immunity to staleness after source updates |
| Cache TTL | Entry expires after configured duration | Immediate visibility of updates on subsequent reads |
| `@CacheEvict` | Deletes cache key per policy | Strict atomicity with source writes |
| Source `@Version`/CAS | Detects concurrent updates using stale CAS | Auto-eviction of dependent cache entries |
| SQL++ `REQUEST_PLUS` | Source query waits for indexes to reach consistency | Refreshing cache hits |
| Transaction-aware cache | Defers puts/evicts to match active Spring transactions | Wrapping cache and source into one atomic transaction |

A classic race: reader misses and begins loading old price; writer updates source and evicts; reader finishes and writes old price back into the cache. **Right key and right schema can still be stale.** Schema versioning never replaces TTLs, invalidation, or consistency design.

### 13.1. Be Careful with `sourceRevision` and CAS

If an envelope records the source document's CAS, you could compare it against a KV read to detect mismatches—though doing so adds an extra KV trip and erodes caching gains. Never treat Couchbase CAS numbers as wall-clock timestamps or monotonically ordered counters to decide which value is "newer".

If you need business version ordering, maintain an explicit domain version/sequence field updated transactionally or via a well-defined event sequence—never infer ordering from CAS tokens.

## 14. Performance and Operability of Value Formats

Format choices affect far more than deserialization:

| Criterion | JSON | Binary / Native |
| --- | --- | --- |
| Debuggability | Easy to inspect JSON payloads | May require dedicated tooling/decoders |
| Cross-language support | Strong with explicit schemas | Depends on format and libraries |
| Size | Often larger than compact schema-first binary | Can be smaller; verify empirically |
| Serialization CPU | Depends on Jackson modules/config | Depends on codec; can be faster or heavier |
| Schema evolution | Flexible with optional fields + validators | Format-dependent; Java serialization is brittle |
| Security | Avoid unsafe polymorphism and PII | Avoid unsafe deserialization and raw tampering |
| SQL++ introspection | Possible on JSON with proper permissions/indexes | Fields cannot be queried like JSON |
| Rolling upgrades | Manageable via named fields and schema versions | Requires versioned wire format and libraries |

**Never choose binary merely on a hunch that it is faster.** Benchmark real payloads: network bytes, encode/decode latency, p95/p99, memory, KV throughput, source reload cost, and operational tooling.

Cached results may be read many times while a KV source document is only read once; if both cache and source live in the same Couchbase cluster, cache hits still execute KV operations. Caching delivers real value by eliminating expensive SQL++ queries, multi-document aggregations, or remote calls—not by switching JSON to binary.

### 14.1. Size Limits and Boundaries

Couchbase enforces limits on document/value sizes and document IDs. Never cache giant responses, unbounded `List<ProductDocument>`, or entire `PageImpl` objects when callers only need a handful of fields.

- Enforce pagination/limits and keep cached DTOs compact.
- Consider compression only for large payloads, factoring in CPU overhead and explicit codec versioning.
- Track bytes/entry and total entry counts per cache name.
- Never dump raw serialized payloads into production logs.
- For streams/reactive types, avoid serializing resource handles or unsubscribed publishers; cache materialized values per your Spring/provider contract.

## 15. Testing Formats and Compatibility

Verify cache quality across **multiple layers**:

1. **Serializer unit tests:** Java object → bytes/JSON → object; assert fields and invariants.
2. **Cross-version fixtures:** v1 reader reading v2 writer payloads and vice versa when compatibility is claimed.
3. **Spring Cache integration tests:** real `CacheManager` with production-like transcoder, keyspace, and TTL; typed put/get.
4. **Annotation/proxy tests:** invoke `@Cacheable` twice via the Spring bean and verify the hit returns the expected DTO.
5. **Rolling deployment tests:** two app versions sharing a cluster with separated or shared namespaces per design.
6. **Failure tests:** malformed entries, unknown fields, missing currency, incompatible enums, timeouts.
7. **Security tests:** cross-tenant hits rejected; payloads free of secrets.
8. **Performance tests:** measure serialization overhead, value bytes, source query reduction, and cluster load.

### 15.1. Jackson JSON Round-Trip Unit Test

```java
package com.example.catalog.cache;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class CacheValueJsonTest {

    private final ObjectMapper mapper =
            new ObjectMapper().configure(
                    DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
                    false);

    @Test
    void productCardV2RoundTrips() throws Exception {
        ProductCardV2 original = new ProductCardV2(
                "P1001", "Mechanical keyboard", 159900, "VND");

        byte[] json = mapper.writeValueAsBytes(original);
        ProductCardV2 restored =
                mapper.readValue(json, ProductCardV2.class);

        assertThat(restored).isEqualTo(original);
    }

    @Test
    void missingCurrencyMustBeRejectedByDomainValidation()
            throws Exception {

        String v1Json =
                "{\"sku\":\"P1001\",\"title\":\"Mechanical keyboard\","
                + "\"price_cents\":159900}";

        ProductCardV2 decoded =
                mapper.readValue(v1Json, ProductCardV2.class);

        // Successful decode does not mean valid data!
        assertThat(decoded.currency()).isNull();
    }
}
```

In the second test, the assertion highlights **what must be caught**: if v2 requires `currency`, never return that payload via the API. Add domain validation or isolate cache namespaces. This test must not be mistaken as proving "v1 is fully compatible with v2".

### 15.2. Golden Fixtures Across Two Versions

Store JSON fixtures in your **real project's test resources** (no need to create extra files inside this STEP 4 lesson):

```text
fixtures/cache/product-card-v1.json
fixtures/cache/product-card-v2.json
fixtures/cache/product-card-v2-missing-currency.json
fixtures/cache/product-card-v2-extra-field.json
```

For each fixture, verify:

- Deserialization with the target object reader.
- Schema version and required-field validation.
- Encode → decode preserves semantics (currency and minor units).
- Older readers handle new fields per contract without guessing.
- Payloads declaring unallowlisted classes/types are rejected.

Update fixture documentation whenever codec or Jackson versions change, since compatibility applies to the **byte-level wire representation**, not just record declarations.

### 15.3. Integration Test for Cache Values via Real `CacheManager`

```java
package com.example.catalog.cache;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.data.couchbase.cache.CouchbaseCacheManager;

@SpringBootTest
class CouchbaseCacheValueIntegrationTest {

    @Autowired
    CacheManager cacheManager;

    @Test
    void cacheRoundTripUsesExpectedTypeAndFields() {
        assertThat(cacheManager)
                .isInstanceOf(CouchbaseCacheManager.class);

        Cache cache = cacheManager.getCache(
                "catalog.product-card.v2");
        assertThat(cache).isNotNull();

        String key = "test-tenant::test-sku";
        ProductCardV2 expected = new ProductCardV2(
                "test-sku", "Keyboard", 125000, "VND");

        cache.put(key, expected);

        ProductCardV2 actual =
                cache.get(key, ProductCardV2.class);

        assertThat(actual).isEqualTo(expected);
        cache.evict(key);
    }
}
```

Run against a Couchbase **test cluster** matching production's collection and transcoder settings. This catches cases where the provider decodes a `Map` instead of `ProductCardV2`. If it fails, never paper over it with blind casts—fix the codec/value contract or use a strongly typed adapter.

Passing `Cache.get(key, Class<T>)` still does not replace **annotation hit testing**, because the cache interceptor may invoke untyped lookups. Invoke `ProductCardReader.readCard` through the Spring bean and verify the cached hit returns the expected class and fields.

### 15.4. Controlled Format Fault Testing

In a test environment, you can intentionally insert a malformed entry into a **dedicated test cache collection** and test `Cache.get`:

```text
1. Using SDK/test helper, write bytes/JSON violating the contract.
2. Access the cache via Spring CacheManager.
3. Record the exception type and CacheErrorHandler behavior.
4. If fail-open is permitted, verify the source method runs and returns a valid DTO.
5. Verify the corrupt entry is evicted/does not linger; never retry infinitely.
```

**Never run cache-corruption tests in production.** When using the raw SDK, remember physical keys are prefixed and codec flags may differ; this is fault-injection testing, not normal application usage.

### 15.5. Deployment Matrix to Run in CI or Canary

| Test Case | Goal |
| --- | --- |
| Writer A → Reader A | Baseline A |
| Writer A → Reader B | Can B read old entries? |
| Writer B → Reader A | Can A survive B's entries on rollback? |
| Writer B → Reader B | Baseline B |
| B on same cluster using v2 cache name | Ensures v1 entries are never misread |
| A/B different mappers, same JSON schema | Verifies byte/object semantic equivalence |
| A/B different transcoders | Catches flags/format mismatches; enforces separate namespaces |
| Corrupt cache value | Reloads cleanly from source when policy permits |
| Two-tenant keys | Zero cross-tenant value leakage |
| TTL/migration | v1 entries expire or clean up without touching source |

## 16. Observability and Incident Runbook

Monitor at minimum:

| Metric / Event | Purpose |
| --- | --- |
| `cache_get_total{cache_name, outcome=hit/miss/error}` | Distinguish misses from decode errors |
| `cache_decode_error_total{cache_name, expected_schema}` | Detect schema/wire format mismatches |
| `cache_put_error_total`, `cache_evict_error_total` | Detect write/eviction failures |
| `cache_value_bytes` histogram | Track payload size and growth |
| `cache_entry_age_seconds` when metadata available | Monitor staleness/lifecycle |
| `cache_hit_ratio` by app version | Track canary/rollout warmup |
| `source_load_total` on cache misses | Measure source impact post-migration |
| `cache_codec_version` by deployment | Verify codec consistency across instances |
| p95/p99 encode/decode/get/put | Identify serialization bottlenecks |
| Cross-tenant security regressions | Verify zero unauthorized cache hits |

Never put raw SKUs, tenant IDs, or user IDs into metric labels; cardinality explodes and data leaks. Log error types, cache names, schemas, app versions, and safe correlation IDs—never sensitive JSON payloads.

### 16.1. Playbook for Spiking Decode Errors

1. Inspect recent deployment changes: DTOs, package names, Jackson versions, `Transcoder`, cache names/prefixes.
2. Check which cache names/keyspaces both A and B touch and whether mixed writer versions coexist.
3. Reproduce a failing fixture on a test cluster against the reader's serializer/decoder (never copy production PII into public debug environments).
4. On breaking changes, move new readers/writers to namespace v2 and stop reading old payloads.
5. Verify the source remains healthy and has capacity for a cold cache.
6. Selectively invalidate corrupt entries or wait out TTL; weigh indexes/permissions/stampedes before using `cache.clear()`.
7. Once stabilized, add regression tests and review rules to prevent recurrence.

### 16.2. Fail-Open Has a Cost

If every cache `get` hits a decode error and falls back to the source, the cluster can experience a stampede right in the middle of deployment. Apply rate limiting/bounded concurrency, TTLs, backpressure, and a rollback plan. Never silence error logs just to keep dashboards "green" while compatibility is broken.

## 17. Cache Value Contract Checklist

- [ ] Cached read models are recomputable DTOs; source data remains in dedicated repositories/Templates.
- [ ] Cache names embed schema versions whenever value formats change incompatibly.
- [ ] Logical keys isolate tenant/locale/currency/permissions as needed without delimiter collisions.
- [ ] Physical prefixes, collections, and value transcoders are managed from unified configuration.
- [ ] Actual `CouchbaseCacheConfiguration.getValueTranscoder()` and SDK codec are verified rather than guessed.
- [ ] DTOs exclude resource handles, passwords, access tokens, and unnecessary private fields.
- [ ] JSON field names and semantics are explicitly defined; monetary amounts use minor units + currency.
- [ ] Compatibility matrix covers added/renamed/retyped fields and unknown/required/null handling.
- [ ] Golden fixtures and round-trip tests exist for the exact pinned serializer version.
- [ ] Real `CacheManager.put/get` tests and Spring-proxy `@Cacheable` hit tests pass.
- [ ] Generic lists/pages/`Optional` have dedicated tests if cached.
- [ ] Schema and tenant validation run at appropriate boundaries; auth runs before cache hits.
- [ ] New transcoders never overwrite old namespaces while old readers remain active.
- [ ] Rolling deployment and rollback are tested bidirectionally; versioned cache names are used for breaking changes.
- [ ] TTLs and invalidation for coexisting versions are defined; `@Version`/CAS is never treated as auto-refresh.
- [ ] Cache decode errors are separated from misses, tracked via metrics, and governed by fail-open/fail-closed policies.
- [ ] Cold-cache capacity, canary checks, rollback, and v1 cleanup plans are ready.
- [ ] Payload bytes, serialization p95/p99, and cluster load are measured.

## 18. Hands-On Lab

Set up an isolated test environment with bucket `appdata`, source `catalog.products`, cache `cache.entries`, and Spring Boot with `@EnableCaching` and `CouchbaseCacheManager`. Never run fault injection or `cache.clear()` against production data.

1. **Pipeline:** Diagram key conversion, value transcoder, JSON serializer, Couchbase KV flags, TTL, and source document mapping separately.
2. **Source:** Create `ProductDocument` with `@Id`, `@Version`, and a repository; verify source document keys and fields differ from cached DTOs.
3. **Cache value v1:** Build `ProductCardV1`, cache it via `@Cacheable`, and verify hit/miss behavior and typed returns.
4. **Cache value v2:** Add `currency`; build `ProductCardV2` with `@JsonProperty("price_cents")`.
5. **Serializer:** Configure a custom Jackson 2 `ObjectMapper`/`JacksonJsonSerializer` inside `JsonTranscoder` on the cache config; verify the active serializer and decoder.
6. **Round-trip:** Write JSON bytes ↔ DTO tests covering prices, currency, Unicode titles, null/unknown properties, and Java Time (if used).
7. **Breaking change:** Rename `price_cents` to `price` while keeping the same cache name to observe the failure, then fix it with a v2 namespace.
8. **Semantic break:** Change monetary units while keeping JSON numbers valid; verify a domain validator catches semantic bugs that decoding alone misses.
9. **Generics:** Cache `List<ProductCardV2>` and `ProductCardPageV2`, confirming you do not accidentally receive `List<Map>`.
10. **Null/Optional:** Test disabled null caching and `Optional.empty()`; ensure provider errors are never collapsed into 404.
11. **Rolling A/B:** Write cache entries with version A, read with B, and vice versa; record PASS/FAIL for both cross-version cells.
12. **Versioned names:** For the same source SKU, configure V1 and V2 with separate cache names in the same collection; prove physical entries do not overwrite each other.
13. **Rollback:** Shut down B and fall back to A; confirm A never reads incompatible V2 payloads.
14. **Decode fault:** Write a corrupt entry into the test cache collection, verify error handler/fallback behavior, evict the corrupt entry, and reload from source.
15. **Security:** Test two tenants sharing an SKU with an unauthorized caller against a warmed cache; confirm the guard executes before the proxy.
16. **TTL:** Set a short cache TTL and verify v1 entries expire while the source document persists.
17. **Performance:** Measure JSON encode/decode time, payload bytes, cache hit p95/p99, and source load when a version migration creates a cold cache.
18. **Operations:** Draft a runbook for decode storms, canary rollback, namespace migration, and legacy cache cleanup.

### Self-Check Questions

- What different targets do cache key conversion and value transcoding operate on?
- Why does `@Field`/`@Version` on a source document not mean cached DTOs use that same converter?
- What do common flags tell the SDK? Do they guarantee schema safety or authorization?
- How do `JsonTranscoder`, `RawBinaryTranscoder`, and `SerializableTranscoder` differ?
- Does `valueTranscoder(...)` change the JSON stored for `ProductDocument` via the repository?
- Why can `@JsonIgnoreProperties(ignoreUnknown=true)` not fix a missing `currency` field?
- Why can a decoder successfully parse `price_cents` yet still return the wrong price when business units change?
- When adding a required field, why must you test both Writer V1 → Reader V2 and Writer V2 → Reader V1?
- For breaking changes, why is a v2 cache name usually simpler than dual-read/dual-write?
- Does passing `Cache.get(key, Class<T>)` prove `@Cacheable` hits return the exact expected class?
- How do `Optional.empty()`/null caches differ from cache misses and cache get errors?
- When upgrading Jackson 2 to Jackson 3, what must be checked beyond class names?
- Do cache hits run authorization checks placed inside the method body?
- Does a change in source CAS automatically evict a schema-valid JSON cache entry?
- Why should you avoid caching `PageImpl<ProductDocument>` or serialized Java objects as a multi-service wire contract?
- If a canary spikes decode errors and source load, what order of rollback/migration steps should you take?

## Official References

- [Spring Data Couchbase — Caching](https://docs.spring.io/spring-data/couchbase/reference/couchbase/caching.html).
- [Spring Data Couchbase — CouchbaseCacheConfiguration Javadoc (`getValueTranscoder`/`valueTranscoder`)](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/cache/CouchbaseCacheConfiguration.html).
- [Spring Data Couchbase — CouchbaseCacheWriter Javadoc](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/cache/CouchbaseCacheWriter.html).
- [Spring Data Couchbase — CouchbaseCacheManager Builder Javadoc](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/cache/CouchbaseCacheManager.CouchbaseCacheManagerBuilder.html).
- [Spring Framework — Cache Abstraction](https://docs.spring.io/spring-framework/reference/integration/cache.html).
- [Spring Framework — Annotation-based Caching](https://docs.spring.io/spring-framework/reference/integration/cache/annotations.html).
- [Spring Boot — Caching and Couchbase Cache Provider](https://docs.spring.io/spring-boot/reference/io/caching.html).
- [Couchbase Java SDK — Transcoders and Non-JSON Documents](https://docs.couchbase.com/java-sdk/current/howtos/transcoders-nonjson.html).
- [Couchbase Java SDK — Working with JSON](https://docs.couchbase.com/java-sdk/current/howtos/json.html).
- [Couchbase Java SDK — JsonTranscoder Javadoc](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/codec/JsonTranscoder.html).
- [Couchbase Java SDK — JacksonJsonSerializer Javadoc](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/codec/JacksonJsonSerializer.html).
- [Couchbase Java SDK — SerializableTranscoder Javadoc](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/codec/SerializableTranscoder.html).

> **Version and scope note:** Code examples use modern Spring Data Couchbase, Spring Cache, and Couchbase Java SDK APIs; default transcoder selection, target types on cache reads, Jackson 2/3 support, null/`Optional` handling, and how Spring Cache interceptors retrieve values may vary across dependency versions. Before production use, check Javadoc for your pinned versions and run unit/integration tests on a representative cluster. This lesson completes the **STEP 4** Knowledge authoring stage and does not replace specialized **Content QA STEP 6**, security testing, or live rollout compatibility testing.
