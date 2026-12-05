# Designing Cache Keys, Cache Names, and Avoiding Collisions

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **business document ID**, **cache name**, **logical cache key**, and the **physical document ID** Couchbase uses to store a cache entry.
2. Understand how Spring Cache generates default keys with `SimpleKeyGenerator`, and when to use SpEL `key` or a custom `KeyGenerator`.
3. Name caches consistently by read model, value type, and schema version; avoid sharing a single cache name across incompatible regions.
4. Construct keys distinguishing tenant, SKU, locale, currency, permissions, and other dimensions affecting output; detect collisions caused by delimiters, canonicalization, or `toString()`.
5. Configure prefixes via `CouchbaseCacheConfiguration`, scopes/collections via `CouchbaseClientFactory`, and account for document ID limits in **UTF-8 bytes**.
6. Apply the exact same key rules across `@Cacheable`, `@CachePut`, `@CacheEvict`, and `Cache.evict(key)` so invalidation never misses entries.
7. Test multi-tenancy, rolling deployments, stale caches, transactions, authorization, and operational observability.

**Context:** The `SPRING_DATA_COUCHBASE` module builds a Couchbase access layer using Spring Data document mapping, repositories, `CouchbaseTemplate`, and SQL++. Learners also cover buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs. In the **Caching** chapter, a cache key bug can serve one tenant's data to another even when source queries are completely accurate. This topic focuses on the **identity of cached results**, without equating cache entries with source documents.

> **Core principle:** Two calls may share a cache key if and only if they are entitled to receive the **exact same value and the same permission to view it**. Different tenants or different output-affecting attributes require distinct cache identities.

## 1. Four Identifiers You Must Distinguish

Suppose an application has bucket `appdata`, scope `catalog`, and collection `products` storing products for tenant `tenant-42` with SKU `P1001`. A small read model `ProductCard` is cached in scope `cache`, collection `entries`.

```text
Business document:
  keyspace: appdata.catalog.products
  ID:       product::tenant-42::P1001

Spring Cache:
  cache name:  catalog.product-card.v2
  logical key: v2.t.<tenant-encoded>.s.<sku-encoded>

Couchbase cache entry:
  keyspace: appdata.cache.entries
  physical ID may be:
  prod:catalog:catalog.product-card.v2::v2.t.<...>.s.<...>
```

| Term | What Determines It? | Role |
| --- | --- | --- |
| Source document ID | Domain/persistence design | Accessing documents via `findById` or KV SDK |
| Cache name | Read model architecture, annotations | Logical partitioning and cache policy |
| Logical key | `SimpleKeyGenerator`, SpEL, or `KeyGenerator` | Identifies the result of a specific invocation |
| Prefix and physical ID | `CouchbaseCacheConfiguration` + key converter | Distinguishes entries inside the Couchbase collection |
| Bucket, scope, collection | Couchbase client factory configuration | Physical storage space, RBAC, and TTL |

A cache name is not a collection. `catalog.product-card.v2` can store entries in `cache.entries` alongside another cache as long as prefixes keep them separate. `Cache.evict(key)` accepts a **logical key**, not the source document ID or a prefixed physical ID.

```mermaid
flowchart TD
    A["Service call"] --> B["Spring Cache interceptor"]
    B --> C["Cache name"]
    B --> D["Logical key from input"]
    C --> E["CouchbaseCacheConfiguration"]
    D --> E
    E --> F["Prefix + key conversion"]
    F --> G["Couchbase cache collection"]
    G --> H{"Hit?"}
    H -- "Yes" --> I["Return stored DTO"]
    H -- "No" --> J["Execute method + read source"]
    J --> K["Repository / Template"]
    J --> L["Put DTO with TTL"]
    L --> G
```

## 2. How Does Collision Differ from a Stale Cache?

**Collision** occurs when two semantically different invocations are assigned the same cache identity. **Staleness** occurs when an entry has the right key, yet its value lags behind source data.

| Phenomenon | Example | What Must Be Fixed? |
| --- | --- | --- |
| Cross-tenant collision | Key is only SKU; tenants A and B share `P1` | Tenant must be in identity and authorized |
| Locale collision | Vietnamese and English product names share key | Add locale to key or split caches |
| Currency collision | VND and USD prices share key | Add currency/price list code |
| Schema collision | Methods returning card and detail share cache name + key | Separate cache names per read model |
| Prefix collision | Two caches share a collection with overlapping prefixes | Distinct cache-name prefixes |
| Hash collision | Two strings share the same `hashCode` | Never use `hashCode()` as sole key |
| Key-matched staleness | Source price changes while cache TTL remains | Evict, shorten TTL, version, or skip cache |
| Stale race | Miss writes old copy after writer evicts | Additional consistency/invalidation strategy |

### 2.1. Collisions from Unescaped String Concatenation

```text
tenant = "a:b", sku = "P1"   -> "a:b:P1"
tenant = "a",   sku = "b:P1" -> "a:b:P1"

Two distinct input pairs produce the same key.
```

If the domain guarantees tenant IDs and SKUs never contain the delimiter, `tenant + ":" + sku` may be acceptable. Without that guarantee, use unambiguous boundary encoding such as URL-safe Base64 per **individual** segment, or length-prefixing.

### 2.2. Collisions from `hashCode`

```java
String left = "FB";
String right = "Ea";

System.out.println(left.equals(right));    // false
System.out.println(left.hashCode() == right.hashCode()); // true
```

`String.hashCode()` does not guarantee uniqueness. Never use `key="#p0.hashCode()"`. If you need a digest to shorten IDs, use SHA-256 or HMAC-SHA-256 over canonical input, evaluate collision risk, and protect sensitive identifiers.

### 2.3. Semantic Collisions Between Two Methods

```java
// NOT RECOMMENDED: two DTOs with different schemas sharing cache name and key.
@Cacheable(cacheNames = "products", key = "#p0")
public ProductCard card(String sku) { /* ... */ }

@Cacheable(cacheNames = "products", key = "#p0")
public ProductDetail detail(String sku) { /* ... */ }
```

Once one method populates a value, the other can receive the wrong type or missing fields. Source document CAS does not solve this. Separate cache names cleanly per read model or namespace/type.

## 3. Cache Naming Conventions

A manageable format is:

```text
<domain>.<read-model>.<version>

catalog.product-card.v2
catalog.product-detail.v3
catalog.category-summary.v1
pricing.public-quote.v4
```

Cache names should reflect the **value contract**. Do not name them after controller methods that are easy to rename, and never generate dynamic cache names per user or request.

Questions to answer before naming:

1. Does the serialized value share one schema across every caller?
2. Across how many apps, instances, and deployments does this cache live?
3. When the schema or policy changes, how are old entries isolated?
4. Which TTL, security rules, and invalidation paths govern this read model?
5. Could another cache sharing the same collection produce the same physical ID?

Use constants to avoid typos:

```java
package com.example.catalog.cache;

public final class CacheNames {
    public static final String PRODUCT_CARD =
            "catalog.product-card.v2";
    public static final String PRODUCT_DETAIL =
            "catalog.product-detail.v3";
    public static final String CATEGORY_SUMMARY =
            "catalog.category-summary.v1";

    private CacheNames() {}
}
```

These `public static final String` constants can be shared across annotations and `CouchbaseCacheManager.withCacheConfiguration(...)`.

### 3.1. Environment-Specific Cache Names/Prefixes

If production and staging share a cluster/keyspace, a prefix like `prod:catalog:` avoids colliding with `stg:catalog:`. However, this is purely a **technical** namespace, not a security boundary. For sensitive data, isolate via separate buckets/collections, accounts, and RBAC.

### 3.2. Why Not Create One Cache Name per Tenant?

```java
// Hard-to-manage design:
String cacheName = "productCards-" + tenantId;
```

This creates an unbounded set of cache names, complicating TTLs, metrics, configuration, and cleanup. Normally, pick one fixed cache name per read model and put the tenant inside the **logical key**. Only isolate physical keyspaces per tenant when your architecture explicitly requires tenant-level physical separation.

### 3.3. Versioning by Schema

For instance, `ProductCardV1(String sku, String title)` differs from `ProductCardV2(String sku, String title, long priceCents)`. If both versions share a cache name and key, new readers may receive old payloads lacking the price or fail deserialization. Use `catalog.product-card.v1` and `catalog.product-card.v2` to prevent payload conflicts during rolling deployments.

## 4. Spring's Default `SimpleKeyGenerator`

When an annotation specifies neither `key` nor `keyGenerator`, Spring Cache uses `SimpleKeyGenerator`.

| Parameters | Generated Logical Key |
| --- | --- |
| None | `SimpleKey.EMPTY` |
| One parameter | That parameter itself |
| Multiple parameters | A `SimpleKey` containing the parameters |

Example:

```java
@Cacheable(cacheNames = CacheNames.PRODUCT_CARD)
public ProductCard getCard(String tenantId, String sku) {
    // ...
}
```

The default logical key wraps both tenant and SKU inside a `SimpleKey`. It is a Java object with `equals`/`hashCode` semantics; a Couchbase-backed cache still has to convert that object into a String/bytes to form a physical ID.

**Note:** Modern `SimpleKeyGenerator` does not simply sum parameter hashes. Nonetheless, custom key objects, mutable inputs, and arbitrary converters can break stability.

### 4.1. When Can the Default Key Go Wrong?

- The method reads the tenant from a security context while only accepting SKU as an argument → cache fails to isolate tenants.
- The method accepts `traceId` or `requestId` that do not affect the result → fragmented keys and low hit rates.
- Complex/mutable parameters have unstable `equals`/`hashCode`.
- Two methods share a cache name with identical inputs yet return different types.
- Currency, locale, permissions, or feature flags affect the output without being parameters.
- The provider converts a key object to String via a custom converter that changes across versions.

### 4.2. Never Treat `toString` as Stable Serialization

`someObject.toString()` may include class names, identity hash codes, field ordering, or representations that shift across releases. Never rely on it as a durable distributed cache ID unless a tested domain contract guarantees stability.

If using a custom converter on `CouchbaseCacheConfiguration`, ensure two distinct Java keys never map to the same physical String, and test identical conversion across all instances and deployments.

## 5. SpEL Keys: Simple, Explicit, with Limits

Annotations support SpEL for defining keys:

```java
@Cacheable(cacheNames = CacheNames.PRODUCT_CARD,
           key = "#p0 + ':' + #p1")
public ProductCard getCard(String tenantId, String sku) {
    return loadProductCard(tenantId, sku);
}
```

This applies only to **inputs validated to contain no delimiters**. If tenant or SKU can contain `:`, this suffers from the Section 2 collision.

Spring supports:

```text
#p0, #a0, #root.args[0]  → first parameter
#p1, #a1, #root.args[1]  → second parameter
#tenantId, #sku           → parameter names when metadata is available
#root.methodName          → method name
#root.targetClass         → proxied target class
```

`#p0`/`#p1` do not depend on whether the compiler preserves Java parameter names; `#tenantId` may require `-parameters` metadata or framework configuration.

Never specify both `key` and `keyGenerator` on the same annotation: they are mutually exclusive.

### 5.1. Selecting Every Dimension That Affects Output

| Data | If It Affects Output | Key Decision |
| --- | --- | --- |
| Authenticated tenant | Different prices/catalogs/rights | Always isolate by tenant |
| SKU | Product identifier | Mandatory |
| Currency/price list | Different monetary amounts | Yes |
| Locale | Different names and formatting | Yes |
| Permissions/visibility | Different exposed fields | Separate read models/caches or add role dimension |
| Time bucket | Daily pricing/quotas | Key by bucket with explicit timezone |
| Filter/sort/page | Different list contents or ordering | Encode all filters, sort, page/cursor |
| Feature flag/schema version | Different formatting or logic | Include or separate cache names |
| Request ID / trace ID | Tracing only | Normally exclude |
| Input containing PII/secrets | Affects output | Use safe identifiers; never log/expose raw keys |

If a method accepts `locale` yet always returns the same numeric code regardless of language, `locale` may be omitted from the key. Conversely, if display names vary by locale, it must be included.

### 5.2. `condition` and `unless` Do Not Fix a Missing Key Dimension

`@Cacheable(condition=...)` decides whether to use caching before the method runs; `unless=...` decides whether to store the result afterward. Neither adds tenant or currency to the key. A broken key stays broken even with `unless="#result == null"`.

## 6. A `KeyGenerator` with Unambiguous Boundaries

When multiple services share keys, create a segment-encoding utility and a `KeyGenerator` bean. Goal: distinct logical identities can never collapse into the same key through ambiguous concatenation.

### 6.1. Choosing a Logical Key Format

```text
v2.t.<base64url(tenant UTF-8)>.s.<base64url(sku UTF-8)>
```

Unpadded URL-safe Base64 uses only letters, digits, `-`, and `_`—**never a period**. Using `.` as the segment separator guarantees unambiguous boundaries. Note that this is encoding, **not encryption**: anyone with the key can decode tenant and SKU.

### 6.2. A Single Utility Across All Access Paths

```java
package com.example.catalog.cache;

import java.nio.charset.StandardCharsets;
import java.util.Base64;

public final class ProductCacheKeys {

    private ProductCacheKeys() {}

    public static String forProduct(String tenantId, String sku) {
        return "v2.t." + encode(tenantId)
                + ".s." + encode(sku);
    }

    private static String encode(String component) {
        if (component == null || component.isBlank()) {
            throw new IllegalArgumentException(
                    "Cache key component must not be blank");
        }
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(
                        component.getBytes(StandardCharsets.UTF_8));
    }
}
```

For valid Java String inputs, this clearly separates every segment. It does **not** automatically know whether `P1001` and `p1001` are equivalent; canonicalization is a separate business rule covered in Section 9.

### 6.3. Registering the `KeyGenerator` Bean

```java
package com.example.catalog.cache;

import org.springframework.cache.interceptor.KeyGenerator;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ProductCacheKeyConfiguration {

    @Bean("productCacheKey")
    public KeyGenerator productCacheKey() {
        return (target, method, args) -> {
            if (args.length < 2
                    || !(args[0] instanceof String tenant)
                    || !(args[1] instanceof String sku)) {
                throw new IllegalArgumentException(
                        "First two parameters must be tenantId and sku");
            }
            return ProductCacheKeys.forProduct(tenant, sku);
        };
    }
}
```

**Contract:** Every method using this generator takes `tenantId` and `sku` as its first two arguments. When `changePrice(tenantId, sku, newPrice)` takes a third argument for writing, it is excluded from the product key.

Do not reuse this generator for queries parameterized by `(tenantId, sku, locale, currency)` if locale or currency alters the DTO. Use a generator capturing all dimensions or a separate cache name.

### 6.4. Using the Same Key for Read, Refresh, and Evict

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.cache.annotation.CachePut;
import org.springframework.cache.annotation.CacheEvict;

@Cacheable(
    cacheNames = CacheNames.PRODUCT_CARD,
    keyGenerator = "productCacheKey")
public ProductCard getCard(String tenantId, String sku) {
    return loadProductCardFromSource(tenantId, sku);
}

@CachePut(
    cacheNames = CacheNames.PRODUCT_CARD,
    keyGenerator = "productCacheKey")
public ProductCard refreshCard(String tenantId, String sku) {
    return loadProductCardFromSource(tenantId, sku);
}

@CacheEvict(
    cacheNames = CacheNames.PRODUCT_CARD,
    keyGenerator = "productCacheKey")
public void changePrice(String tenantId, String sku,
                        long newPriceCents) {
    // Check permissions, load entity with CAS, update source.
}
```

These are **method templates inside a Spring service** with an injected repository and a `loadProductCardFromSource` helper. Call them through the Spring proxy. `@Cacheable` skips the body on hits; `@CachePut` always runs the body; `@CacheEvict` defaults to running after normal method completion.

### 6.5. Manual Eviction Must Call the Utility, Not the Source ID

```java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;

public void invalidate(CacheManager manager,
                       String tenantId, String sku) {

    Cache cache = manager.getCache(CacheNames.PRODUCT_CARD);
    if (cache == null) {
        throw new IllegalStateException(
                "Cache is not configured");
    }

    cache.evict(ProductCacheKeys.forProduct(tenantId, sku));
}
```

`Cache.evict(key)` **does not automatically invoke the annotation's `KeyGenerator`**. Passing `"P1001"`, `"product::tenant-42::P1001"`, or a prefixed physical ID will fail to match the reader's logical key.

## 7. Cache Key Prefixes in `CouchbaseCacheConfiguration`

A Couchbase-backed Spring Cache converts logical keys into physical document IDs. `CouchbaseCacheConfiguration` offers `prefixCacheNameWith(String)` and `computePrefixWith(CacheKeyPrefix)` for prefix customization.

Example storing cache entries in bucket `appdata`, scope `cache`, collection `entries`, separate from source documents in `appdata.catalog.products`:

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
public class CacheBackendConfiguration {

    @Bean
    public CouchbaseCacheManager cacheManager(
            CouchbaseOperations operations) {

        var factory = operations
                .getCouchbaseClientFactory()
                .withScope("cache");

        var config = CouchbaseCacheConfiguration.defaultCacheConfig()
                .collection("entries")
                .entryExpiry(Duration.ofMinutes(5))
                .prefixCacheNameWith("prod:catalog:")
                .disableCachingNullValues();

        return CouchbaseCacheManager.builder(factory)
                .withCacheConfiguration(CacheNames.PRODUCT_CARD, config)
                .disableCreateOnMissingCache()
                .transactionAware()
                .build();
    }
}
```

This is a **manual configuration** instead of a Spring Boot auto-configured bean. Never register a duplicate `CacheManager` without verifying bean selection. `withScope("cache")` selects the scope inside the factory's bucket without changing the bucket. The scope/collection must pre-exist and the account must hold appropriate RBAC privileges.

### 7.1. Default Prefixes Include the Cache Name

Under `CacheKeyPrefix.simple()`, the default prefix has the form:

```text
<cacheName>::
```

With `prefixCacheNameWith("prod:catalog:")`, the prefix becomes:

```text
prod:catalog:catalog.product-card.v2::
```

And the expected physical key becomes:

```text
prod:catalog:catalog.product-card.v2::v2.t.<...>.s.<...>
```

Exact formatting depends on provider version and key conversion. Callers of `Cache.get/put/evict` must pass the **logical key** without prepending prefixes manually.

### 7.2. `computePrefixWith` for Custom Policies

```java
var config = CouchbaseCacheConfiguration.defaultCacheConfig()
        .collection("entries")
        .computePrefixWith(
                cacheName -> "prod:catalog:" + cacheName + "::");
```

`computePrefixWith` receives the cache name and returns the prefix. It knows nothing about invocation tenant/SKU, so the tenant belongs in the logical key. If two caches share a collection and a custom prefix omits the cache name, physical collision risk rises.

### 7.3. Separating Collections and Prefixes Are Different Mechanisms

- `collection("entries")` selects the physical cache collection inside the configured scope.
- `prefixCacheNameWith(...)` controls the namespace inside **that collection's document IDs**.
- `cacheNames` identifies the logical read model type.
- `KeyGenerator` identifies the invocation within that cache name.

These layers complement one another. Separating collections does not automatically separate two tenants within the same cache; prefixes do not replace collection-level RBAC.

## 8. Designing Keys for Tenant, Locale, Currency, and Permissions

One product may have multiple representations depending on tenant, language, currency, and role. No single parameter tuple fits every domain.

```text
getCard(tenant, sku)
getLocalizedCard(tenant, sku, locale)
getQuote(tenant, sku, currency, priceList)
getStockView(tenant, sku, warehouse)
getPage(tenant, filter, sort, page, size)
```

### 8.1. Tenants Must Come from the Security Context

If a controller accepts a client-supplied `tenantId` and calls a cached method without verifying ownership, users can hit another tenant's keys. `@Cacheable` can return from the cache **without executing the method body**, so checking the tenant solely inside the body is insufficient.

```mermaid
flowchart LR
    A["Caller"] --> B["Security guard"]
    B --> C{"Valid tenant and permissions?"}
    C -- "No" --> D["401/403"]
    C -- "Yes" --> E["@Cacheable bean"]
    E --> F["Key from authenticated tenant"]
    F --> G["Couchbase cache"]
```

### 8.2. Users Within the Same Tenant Can Have Different Permissions

If internal staff see cost prices while customers only see retail prices, do not share a `ProductCard` containing internal fields under a public cache name. Separate read models/cache names or include the required security scope in the identity—while always **authenticating/authorizing before cache hits**.

### 8.3. List Queries Require Complete Keys

A filtered, sorted, paginated product list differs from a single-SKU lookup. Its key must capture:

- Filter values, tenant/visibility constraints, and rule versions.
- Sort field, direction, and tie-breakers if order is affected.
- Page number/size or cursor.
- Locale/currency when presentation varies.
- Schema/read model version.

If filters form a **set**, sort/canonicalize them so parameter ordering does not fragment keys. If filter order is semantically significant, preserve it. Never cache an unbounded list or serve the wrong page/cursor because the key only included the tenant.

## 9. Canonicalization: Which Two Inputs Are Considered Equivalent?

Encoding does not understand business rules. Two bytewise-different strings might denote the same code by business rule, or completely different codes.

Questions to settle **before** constructing keys:

1. Are SKUs case-sensitive?
2. Is leading/trailing whitespace valid or should it be trimmed?
3. Are two visually equivalent Unicode strings treated as the same identifier?
4. Are currencies normalized to uppercase ISO 4217?
5. Are locales normalized via `Locale.toLanguageTag()`?
6. Are filter sets canonically sorted, or is input order meaningful?
7. For dates/times, are timezones and precision fixed?
8. Are null, empty, and default values genuinely equivalent in business semantics?

### 9.1. Normalize Intentionally, Never Force Lowercase/Uppercase Blindly

If the domain defines SKUs as case-insensitive:

```java
import java.util.Locale;

public static String canonicalSku(String sku) {
    if (sku == null || sku.isBlank()) {
        throw new IllegalArgumentException("SKU is blank");
    }
    return sku.trim().toUpperCase(Locale.ROOT);
}
```

Then pass the canonical SKU into `ProductCacheKeys.forProduct(...)`. However, if SKUs are case-sensitive, `p1001` and `P1001` must yield distinct keys; forcing uppercase would **cause a collision**.

Unicode normalization is likewise a domain decision. For example, `Normalizer.normalize(text, Normalizer.Form.NFC)` suits identifiers with defined Unicode rules, but must not arbitrarily transform IDs that the database treats as distinct.

### 9.2. Currency and Locale

```java
import java.util.Currency;
import java.util.Locale;

String currency =
        Currency.getInstance("vnd".toUpperCase(Locale.ROOT))
                .getCurrencyCode();

String localeTag =
        Locale.forLanguageTag("vi-VN").toLanguageTag();
```

A method returning `ProductCard` with translated names and converted prices needs both dimensions in its key whenever output varies. In checkout flows, cached prices must never substitute for source data verified with CAS/transactions.

### 9.3. Separating Identity from Representation

Multiple display DTOs can originate from the same source document:

```text
ProductDocument (source) -> ProductCardViVn
                         -> ProductCardEnUs
                         -> InternalCostView
```

When representations differ semantically, choose one of two designs:

- Use separate cache names, e.g., `catalog.product-card-i18n.v2` and `catalog.internal-cost.v1`.
- Use one read model whose key includes locale/visibility to keep entries distinct.

For authorization-sensitive data, separate cache names/read models are usually far easier to audit than an overly complex key encoding every role.

## 10. Key Size Limits in UTF-8 Bytes, Not Java String Length

Couchbase document IDs have a maximum size measured in UTF-8 bytes. Current Couchbase Java SDK documentation specifies **246 bytes** for document IDs. Verify against your specific Server/SDK version before deploying.

With a cache provider, the physical ID consists of:

```text
<environment/domain prefix>
+ <cache name>
+ "::"
+ <converted logical key>
```

If your utility emits a 200-byte logical key while the prefix and cache name take 60 bytes, the physical ID exceeds the limit. Unicode characters can also occupy multiple bytes each; `String.length()` counts UTF-16 code units, not UTF-8 bytes.

### 10.1. Checking Estimated Physical ID Size

```java
import java.nio.charset.StandardCharsets;

String logicalKey =
        ProductCacheKeys.forProduct(tenantId, sku);

String physicalIdEstimate =
        "prod:catalog:" + CacheNames.PRODUCT_CARD
                + "::" + logicalKey;

int bytes = physicalIdEstimate
        .getBytes(StandardCharsets.UTF_8).length;

if (bytes > 246) {
    throw new IllegalArgumentException(
            "Cache key exceeds UTF-8 limit: " + bytes);
}
```

This checks an **estimate using the configured prefix**, rather than reading the internal physical ID directly from the provider. Update tests if you change `computePrefixWith`, conversion services, or naming strategies. Test long and Unicode keys directly against the real cache provider.

### 10.2. Handling Potentially Long Keys with Versioned Digests

For multi-field search filters, long query strings, or large ID lists, canonicalize the criteria and compute a stable digest:

```text
Canonical input:
  tenant=tenant-42
  filter=...
  sort=...
  page=...
  schema=v3

Logical key:
  v3.sha256.<base64url(SHA256(canonical-input))>
```

Java example:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Base64;

public static String sha256Key(String canonicalInput) {
    if (canonicalInput == null) {
        throw new IllegalArgumentException("Input null");
    }
    try {
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(canonicalInput.getBytes(
                        StandardCharsets.UTF_8));
        return "v3.sha256."
                + Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(digest);
    } catch (NoSuchAlgorithmException e) {
        throw new IllegalStateException(
                "Runtime does not support SHA-256", e);
    }
}
```

**Warning:** Hashing does not make raw inputs canonical. If inputs are joined with an ambiguous delimiter, two parameter sets can produce the same canonical string and thus the same digest. Encode individual fields, use length prefixes, or serialize canonically with a strict schema.

SHA-256 carries an infinitesimally small collision probability rather than mathematical bijection; assess impact and reconciliation needs for highly sensitive domains. Never substitute `String.hashCode()`.

### 10.3. Key Security: Base64 and SHA-256 Are Not Encryption

- URL-safe Base64 is trivially decoded. Never rely on it to hide emails, phone numbers, tokens, or passwords.
- Unsalted SHA-256 can be brute-forced if the input domain is small or predictable.
- When you need stable keys that obscure sensitive identifiers, consider HMAC-SHA-256 with managed secrets and a rotation plan.
- Hashing/HMAC **never replaces authentication, authorization, or RBAC** prior to cache hits.
- Never place raw cache keys in metric labels: doing so explodes cardinality and risks leaking data. Log safe attributes like cache name, operation, error category, and request ID instead of private keys or values.

## 11. Versioning and Rolling Deployments Without Schema Conflicts

A cache region survives across application deployments. If you alter a DTO, converter, or canonicalization rule while keeping the same cache name and key format, stale entries can:

- Fail deserialization.
- Lack newly added fields while still appearing valid.
- Carry outdated semantics for `priceCents`, status, or permissions.
- Be re-populated by a v1 writer after a v2 service evicted them.

### 11.1. Version Cache Names by Read-Model Schema

```text
V1: catalog.product-card.v1
V2: catalog.product-card.v2
```

When prefixes include the cache name, both versions coexist in the `entries` collection without overwriting each other's physical IDs. This lets v1 and v2 readers coexist smoothly during rolling deployments until TTL or cleanup removes v1 entries.

### 11.2. Version Keys When Changing Semantic Identity

Suppose v2 keys only contain tenant and SKU, whereas v3 requires currency:

```text
v2.t.<tenant>.s.<sku>
v3.t.<tenant>.s.<sku>.c.<currency>
```

When value schemas change significantly, version both the cache name and logical key so old entries are never misinterpreted. Conversely, do not bump versions needlessly for pure code refactors that preserve the data contract, as that hurts cluster-wide hit ratios.

### 11.3. Controlled Rollout Procedure

1. Define the v2 read model, cache name, logical key, TTL, prefix, and permissions.
2. Identify every reader, writer, admin job, and event consumer touching the old cache region.
3. Deploy new code targeting namespace v2; never silently parse v1 entries as v2.
4. While v1 and v2 run concurrently, source mutations must invalidate active reader versions or satisfy an accepted staleness SLA.
5. Monitor hit/miss rates, deserialization errors, staleness, and cache traffic as v2 warms up.
6. Once no v1 readers remain, let TTL expire old entries or run a controlled cleanup.
7. Never drop a shared collection holding multiple cache regions just to clean up one version.

### 11.4. Multiple Services Sharing a Cache

If services A and B share `catalog.product-card.v2`, both must agree on:

- Cache name and storage location.
- Key normalization, encoding, version, converter, and prefix.
- Value schema/transcoder and null-value handling.
- TTLs and which source mutations trigger eviction.
- All assumptions around tenants, permissions, and business semantics.

Sharing a cache name where one service stores **list price** and another stores **discounted price** is a semantic collision even if key encoding is bug-free.

## 12. Invalidation Must Use the Exact Same Logical Key

Readers, refreshers, and writers must obey one key contract. A frequent bug:

```java
// Reader: key includes encoded tenant and SKU.
@Cacheable(
    cacheNames = CacheNames.PRODUCT_CARD,
    keyGenerator = "productCacheKey")
public ProductCard getCard(String tenantId, String sku) {
    return loadProductCardFromSource(tenantId, sku);
}

// WRONG Writer: evicts only by raw SKU.
@CacheEvict(
    cacheNames = CacheNames.PRODUCT_CARD,
    key = "#p1")
public void changePrice(
        String tenantId, String sku, long newPriceCents) {
    // ...
}
```

The source document updates, yet the cache entry created under `v2.t.…s.…` stays untouched because the writer evicted `"P1001"`. The fix is reusing `keyGenerator="productCacheKey"` or `ProductCacheKeys.forProduct(...)` as in Section 6.

**Other update paths must also be accounted for:**

- Primary service repository `save`/`delete` calls.
- Batch imports or cleanup jobs.
- Direct Couchbase Java SDK mutations.
- Message consumers applying price feeds from external systems.
- Product administration tools.
- Secondary services sharing the bucket without running this app's Spring Cache annotations.

Spring Cache does not automatically observe all Couchbase mutations. When updates originate outside the app, use an event/outbox/invalidation consumer with retries and idempotency. TTL acts as a safety net, not a replacement for event delivery.

### 12.1. One Source Affecting Multiple Read Models

When a product price changes, both product cards and category summaries or paginated lists can go stale:

```java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.Caching;

@Caching(evict = {
    @CacheEvict(
        cacheNames = CacheNames.PRODUCT_CARD,
        keyGenerator = "productCacheKey"),
    @CacheEvict(
        cacheNames = CacheNames.CATEGORY_SUMMARY,
        key = "#p0 + '::' + #p3")
})
public void updatePriceAndInvalidate(
        String tenantId, String sku, long newPriceCents,
        String categoryId) {
    // Validation, tenant authorization, and repository.save(...).
}
```

This illustrates a category summary keyed by `tenant::category`. In production, `categoryId` must be verified against source data, and when a product moves categories, both old and new categories need eviction. Never trust a client-supplied category to determine eviction keys.

### 12.2. Programmatic Eviction Does Not Invoke `KeyGenerator`

`Cache.evict(...)` accepts the logical key directly. Any background job evicting without an annotated method must invoke `ProductCacheKeys.forProduct(tenant, sku)` directly—**never** pass a prefixed physical ID or source document ID.

## 13. Cache Hits, Authorization, and Consistency Limits

`@Cacheable` can return values **without running the method body**. If validation/authorization resides solely inside the body, cache hits skip it. Even with tenant-scoped keys, callers could probe another tenant's key if inputs are not authenticated.

Boundary example:

```java
import org.springframework.stereotype.Service;

@Service
public class AuthorizedCatalogFacade {

    private final ProductCardReader reader;

    public AuthorizedCatalogFacade(ProductCardReader reader) {
        this.reader = reader;
    }

    public ProductCard readForTenant(
            String authenticatedTenant,
            boolean hasCatalogReadPermission,
            String sku) {

        if (!hasCatalogReadPermission
                || authenticatedTenant == null
                || authenticatedTenant.isBlank()) {
            throw new SecurityException("Not authorized");
        }

        return reader.getCard(authenticatedTenant, sku);
    }
}
```

`authenticatedTenant` and permissions must come from a **server-side security context**, not client-supplied Booleans or tenant IDs. `reader` is a separate Spring bean so calls pass through the cache proxy; avoid `new` or self-invocation when annotations are expected to run.

### 13.1. CAS Does Not Keep Caches Fresh

`@Version`/CAS enforces optimistic locking on source document updates; it never clears cache entries. SQL++ `REQUEST_PLUS` waits for indexes to catch up when queries execute, yet a cache hit skips the query entirely.

### 13.2. Even the Right Key Can Go Stale via Races

```text
A: Cache miss, starts reading source price 159900
B: Updates source to 149900, then evicts the right key
A: Stale read finishes, puts 159900 after eviction
C: Cache hit receives 159900 again
```

This is stale repopulation, **not a key collision**. Short TTLs, event-driven invalidation, versioned keys, or avoiding caching on critical paths mitigate this risk. `@Cacheable(sync = true)` is not automatically a distributed lock across all JVMs.

### 13.3. Transaction-Aware Caches Are Not Atomic DB/Cache Transactions

`CouchbaseCacheManager.builder(factory).transactionAware()` aligns cache puts/evicts with active Spring transactions, yet does not fuse source mutations and cache entries into one atomic commit. Post-commit evictions can fail and concurrent readers can repopulate stale entries. Critical commit paths must inspect source data under CAS/transactions whenever strong consistency is required.

## 14. Testing Against Key Collisions

Write unit tests for **key identity** before running Couchbase integration tests.

### 14.1. Unit Tests for the Key Utility

```java
package com.example.catalog.cache;

import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class ProductCacheKeysTest {

    @Test
    void equalInputsProduceEqualKeys() {
        assertEquals(
                ProductCacheKeys.forProduct("tenant-42", "P1001"),
                ProductCacheKeys.forProduct("tenant-42", "P1001"));
    }

    @Test
    void tenantsDoNotShareKeys() {
        assertNotEquals(
                ProductCacheKeys.forProduct("tenant-A", "P1001"),
                ProductCacheKeys.forProduct("tenant-B", "P1001"));
    }

    @Test
    void delimiterCannotCauseCollision() {
        assertNotEquals(
                ProductCacheKeys.forProduct("a:b", "P1"),
                ProductCacheKeys.forProduct("a", "b:P1"));
    }

    @Test
    void rejectsInvalidSegments() {
        assertThrows(IllegalArgumentException.class,
                () -> ProductCacheKeys.forProduct(null, "P1001"));

        assertThrows(IllegalArgumentException.class,
                () -> ProductCacheKeys.forProduct("tenant", " "));
    }

    @Test
    void caseIsDistinctWithoutDomainCanonicalization() {
        assertNotEquals(
                ProductCacheKeys.forProduct("tenant", "P1001"),
                ProductCacheKeys.forProduct("tenant", "p1001"));
    }
}
```

If your domain defines SKUs as case-insensitive, canonicalize beforehand and invert that final test to assert both variants map to the **same** key per contract. Never confuse collision avoidance with refusing to normalize genuinely equivalent inputs.

### 14.2. Testing Physical Prefixes

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.data.couchbase.cache.CouchbaseCacheConfiguration;

class CachePrefixTest {

    @Test
    void prefixIncludesCacheName() {
        var config = CouchbaseCacheConfiguration.defaultCacheConfig()
                .prefixCacheNameWith("prod:catalog:");

        assertEquals(
                "prod:catalog:catalog.product-card.v2::",
                config.getKeyPrefixFor(CacheNames.PRODUCT_CARD));
    }
}
```

This verifies configuration contract, **not** actual physical key writes inside a collection. Re-test whenever you introduce custom `computePrefixWith` or converters.

### 14.3. End-to-End Tests with Spring Proxies and Couchbase

| Scenario | What to Verify |
| --- | --- |
| Configured cache name | `CacheManager.getCache(CacheNames.PRODUCT_CARD)` is non-null |
| Cache name typo | With `disableCreateOnMissingCache()`, unknown caches are not auto-created |
| Miss → hit | Reader hits repository on miss, skips body on hit |
| Tenants A/B same SKU | Independent keys, zero cross-tenant DTO leakage |
| Input containing `:` | Pairs ambiguous under naive concatenation keep distinct keys |
| Reader/refresher/writer | Share the exact logical key despite differing signatures |
| Programmatic eviction | Key utility evicts entries created by annotations |
| Schema v1/v2 | Old payloads are never deserialized into new DTOs |
| TTL | Cache entry expires while source document remains |
| Unicode/length | Physical IDs stay within UTF-8 byte limits |
| Unauthorized cache hit | Guard rejects **before** reaching cache proxy |
| External writer | Invalidation fires or documented staleness SLA holds |
| Miss/update race | Reproduces stale repopulation and tests mitigation |
| Multi-instance | Identical names/prefixes/converters across pods in rollout |
| Cache clear | Never wipes unrelated namespaces or source documents |

Never instantiate `new ProductCardReader(...)` in cache annotation tests and assume Spring Cache is broken; invoke via the Spring-proxied bean. Run whole-cache clear tests strictly in test collections after verifying index/permission requirements for your provider version.

## 15. Operating and Monitoring Key Contracts

A key format acts like a wire protocol across all instances reading and writing the cache. Document a **cache contract** in code/reviews covering:

- Cache name, schema/version, and DTO type.
- Input dimensions determining identity and canonicalization rules.
- Key generator/encoder and physical prefix.
- Bucket/scope/collection, TTL, and access controls.
- All invalidation paths and recovery steps when eviction fails.
- Key length bounds, digest policy, and disallowed sensitive data.
- Deployment versioning and migration plan.
- Acceptable staleness bounds and operations forbidden from trusting cached decisions.

### 15.1. Useful Metrics

| Metric | Purpose |
| --- | --- |
| Hit/miss per cache name | Spot fragmented keys or ineffective caches |
| Evict/put errors | Detect failed invalidations |
| Deserialization errors | Detect version/schema mismatches |
| Key-too-long & conversion errors | Detect invalid physical IDs |
| TTL and data age | Track staleness duration |
| Source queries on misses | Measure cold-cache or stampede impact |
| Latency p95/p99 | Compare cached vs. uncached workloads |
| Metrics by schema version | Track rolling migration progress |
| Cross-tenant security checks | Guarantee zero cross-tenant leaks |

Never create metric labels from individual SKUs, tenant IDs, or raw cache keys. That causes high cardinality and risks exposing private data.

### 15.2. Couchbase Cache Hits Still Carry a Cost

When the source is a fast KV `findById`, a cache hit on the same Couchbase cluster still executes a KV round trip—plus deserialization and invalidation overhead. Caching yields clearer wins when avoiding heavy SQL++ queries, multi-source aggregations, or external service calls. Measure before caching every CRUD endpoint.

## 16. Common Pitfalls and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Key contains only SKU | Cross-tenant cache hits | Include authenticated tenant in key |
| Unescaped delimiter concatenation | Two input tuples map to one key | Validate or encode each segment |
| Using `hashCode()` as key | Hash collisions | Use real identity or cryptographic digest |
| Different DTOs sharing a cache name | Deserialization failures, missing fields | Split caches by read model/schema |
| Mutable objects / unstable `toString` | Missed hits/evictions after mutation/deploy | Canonical keys and stable converters |
| Omitting currency/locale from key | Wrong prices or translations served | Include every output-affecting dimension |
| Putting `traceId` in key | Low hit rate | Exclude non-semantic inputs |
| Domain-inconsistent SKU case folding | Collapses distinct SKUs into one | Canonicalize per business rules |
| Prefix omits cache name in shared collection | Physical collisions across caches | Unique prefixes or separate collections |
| Changing schema without versioning cache/key | Misreading old payloads | Versioned names/keys and controlled rollout |
| Evicting with source document ID | Fails to drop annotated entries | Use the logical key utility |
| Reader and writer use different keys | Stale data after updates | Shared `KeyGenerator` |
| Treating Base64 as secrecy | Easy decoding of tenants/IDs | Omit secrets; use HMAC if appropriate |
| Keys exceeding UTF-8 byte limit | KV errors on cache get/put | Budget prefix length, digest, or bound inputs |
| Checking permissions only inside `@Cacheable` body | Hits bypass authorization | Place guards before the cache proxy |
| Treating prefixes as security boundaries | Environment leakage | Enforce RBAC and separate buckets/scopes/collections |
| Expecting `REQUEST_PLUS` to refresh cache hits | Cache stays stale | Separate TTL/evict/versioning |
| Clearing whole cache to drop one entry | Stampedes and broad impact | Evict exact keys with controlled tooling |

## 17. Hands-On Lab

Use a test environment only with bucket `appdata`, scopes `catalog` and `cache`, and collections `products` and `entries`.

1. **Classification:** Diagram source document ID, cache name, logical key, physical ID, and bucket/scope/collection; explain which layer governs each collision type.
2. **Cache names:** Define constants for `product-card.v2`, `product-detail.v3`, and `category-summary.v1`. Demonstrate why two DTOs should not share a cache name.
3. **Default keys:** Test `SimpleKeyGenerator` with 0, 1, and multiple parameters; observe `SimpleKey` and converter handling.
4. **Delimiter collisions:** Compare `("a:b","P1")` vs. `("a","b:P1")` with raw concatenation, then prove the key encoder prevents collisions.
5. **Generator:** Create `productCacheKey`; apply it to `@Cacheable`, `@CachePut`, `@CacheEvict`, and a writer signature carrying `newPriceCents`.
6. **Manual eviction:** Call `Cache.evict(ProductCacheKeys.forProduct(tenant, sku))`; verify you do not pass the source ID or physical ID.
7. **Prefixes:** Configure `prefixCacheNameWith` and `computePrefixWith` in separate tests; inspect `getKeyPrefixFor` and the target collection.
8. **Tenants:** Seed two products sharing an SKU across two tenants; verify cache hits never cross tenants.
9. **Security:** Move tenant/permission guards to a facade in front of the `@Cacheable` bean; test an unauthorized caller against a warmed key.
10. **Locale/currency:** Build a DTO varying by language and currency, include both dimensions in keys, and verify non-equivalent results are isolated.
11. **Canonicalization:** Decide whether SKUs are case-sensitive; test whitespace, Unicode, and letter casing per contract.
12. **Key length:** Generate a long logical key, measure physical ID bytes in UTF-8, and implement rejection or digesting per policy.
13. **Schema versioning:** Run v1 and v2 cache names concurrently; practice rolling deployment and safe v1 cleanup.
14. **External writers:** Modify source documents via SDK/batch and design an event-driven eviction targeting exact keys.
15. **Races:** Simulate reader miss, writer update/evict, and stale repopulation; propose a staleness SLA or versioning/invalidation mitigation.
16. **Observability:** Measure hit/miss counts, conversion errors, cache get/put/evict latency, p95/p99, and entry sizes without logging raw PII keys.

### Self-Check Questions

- How does a source document ID differ from a cache name, logical key, and physical cache document ID?
- Why should two DTOs with different schemas not share a cache name and key?
- What does `SimpleKeyGenerator` produce for zero, one, and multiple parameters?
- Why does `"FB".hashCode() == "Ea".hashCode()` not make those two Strings equal?
- Why can concatenating `tenant + ":" + sku` collide?
- Can `KeyGenerator` and SpEL `key` be used together on one annotation?
- When a writer takes `newPriceCents`, why should that parameter stay out of the product key?
- Does `Cache.evict(key)` automatically invoke an annotation's `KeyGenerator`?
- Is a cache name the same as a Couchbase collection name?
- How does `prefixCacheNameWith` differ from `withScope` and `collection`?
- Why can cache hits bypass authorization checks inside the method body?
- How do Base64, SHA-256, and HMAC differ regarding hiding key contents?
- Why must document ID limits be calculated in UTF-8 bytes including the prefix?
- During a rolling deployment that changes a DTO or key format, what must be done to avoid misreading old entries?
- Do CAS, `REQUEST_PLUS`, and transaction-aware caching eliminate stale repopulation on their own?

## Official References

- [Spring Framework — Declarative Annotation-based Caching](https://docs.spring.io/spring-framework/reference/integration/cache/annotations.html).
- [Spring Framework — Cache Abstraction](https://docs.spring.io/spring-framework/reference/integration/cache.html).
- [Spring Data Couchbase — Caching](https://docs.spring.io/spring-data/couchbase/reference/couchbase/caching.html).
- [Spring Data Couchbase — CouchbaseCacheConfiguration Javadoc](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/cache/CouchbaseCacheConfiguration.html).
- [Spring Data Couchbase — CacheKeyPrefix Javadoc](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/cache/CacheKeyPrefix.html).
- [Spring Data Couchbase — CouchbaseCacheManager Builder Javadoc](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/cache/CouchbaseCacheManager.CouchbaseCacheManagerBuilder.html).
- [Spring Boot — Caching](https://docs.spring.io/spring-boot/reference/io/caching.html).
- [Couchbase Java SDK — Document IDs and UTF-8 limits](https://docs.couchbase.com/java-sdk/current/concept-docs/documents.html).
- [Couchbase Java SDK — Key/Value operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html).

> **Version note:** Examples reflect common APIs of modern Spring Framework, Spring Data Couchbase, and the Couchbase Java SDK. Before deploying, verify exact Javadoc for pinned dependencies, physical key converters/prefixes, document ID limits, cache serialization, and transaction behavior. This document completes the **STEP 4** authoring phase and does not replace specialized Content QA in **STEP 6** or integration/security testing in a representative environment.
